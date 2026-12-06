# Principal Mapping and Distinguishing Authentication from Authorization

Kafka protects brokers with two layers that carry distinct responsibilities. Authentication determines who the client is; authorization decides which operations that identity is permitted to perform on topics, consumer groups, the cluster, or other resources. Between those two layers sits the step of mapping the identity into the principal that Kafka uses in ACLs and audit logs.

Principal mapping is crucial when Kafka employs multiple security mechanisms. A client may authenticate via SASL/SCRAM, Kerberos, an OAuth bearer token, or a TLS client certificate. Each mechanism yields a different input identity format. Brokers must normalize them into consistent principals, such as `User:orders-service`, so ACLs apply properly.

## 1. Identity Processing Pipeline in Kafka

A Kafka request passes through these high-level steps:

~~~mermaid
flowchart LR
    A[Client connection] --> B[Authentication]
    B --> C[Authenticated identity]
    C --> D[Principal builder / mapping]
    D --> E[KafkaPrincipal]
    E --> F[Authorizer]
    F -->|Allowed| G[Execute request]
    F -->|Denied| H[AuthorizationException]
~~~

| Step | Question | Examples |
|---|---|---|
| Authentication | How does the client prove its identity? | SCRAM username/password, Kerberos ticket, OAuth token, TLS certificate |
| Authenticated identity | Which identity does the authentication mechanism return? | `orders-prod`, Kerberos principal, token subject, X.500 DN |
| Principal mapping | What principal name is the identity normalized to? | `User:orders-prod` |
| Authorization | What permissions does the principal have on the resource? | `User:orders-prod` is allowed `WRITE` on topic `orders.events` |
| Audit | Which requests were allowed/denied? | Principal, operation, resource, client address, and outcome |

Successful authentication does not mean the request is permitted. A client with valid credentials can still receive `TopicAuthorizationException` if its principal lacks a `WRITE` ACL on the target topic.

## 2. What Is `KafkaPrincipal`?

Kafka represents an authenticated identity with a principal object. By default, a principal has two parts:

- **Principal type:** category of identity, typically `User`.
- **Principal name:** normalized name, such as `orders-service-prod`.

In CLI tools and ACLs, principals are typically written as `User:<name>`, for example:

~~~text
User:orders-service-prod
User:payments-consumer-prod
User:kafka-platform-admin
~~~

A principal name is not a Kafka topic, consumer group, or a username carried inside a payload. It is the identity produced by the connection's security layer and used by the broker to check permissions.

### Principals Must Be Stable

The principal is the linking key across authentication, ACLs, auditing, and operations. If the same service sometimes maps to `User:orders-prod` and other times to `User:CN=orders-prod,OU=Apps,O=Example`, ACLs may no longer match.

Standardize a naming convention:

- Namespace by application or workload.
- Distinguish environments such as `dev`, `staging`, and `prod`.
- Do not use human operator names for service identities.
- Do not include confidential information inside principal names.
- Avoid changing the principal name when rotating passwords or certificates.

Credentials can be replaced while the principal remains unchanged. That enables rotating secrets without recreating every ACL.

## 3. Authentication: Common Mechanisms

Kafka supports multiple authentication mechanisms. The chosen mechanism must match the listener, client library, and identity infrastructure.

| Mechanism | How the client proves identity | Typical input identity |
|---|---|---|
| TLS mutual authentication | Client certificate signed by a trusted CA | X.500 Distinguished Name (DN) of the certificate |
| `SASL/PLAIN` | Username/password | Username |
| `SASL/SCRAM` | Challenge-response based on username/password and SCRAM secret | Username |
| `SASL/GSSAPI` | Kerberos ticket | Kerberos principal |
| `SASL/OAUTHBEARER` | OAuth 2.0 bearer token | Token principal/subject per validator and builder |
| `PLAINTEXT` | No Kafka-layer authentication | Anonymous principal by default configuration |

`PLAINTEXT` provides neither authentication nor transport encryption. Never use it for listeners accessible from untrusted networks. Using SASL without TLS may also leave traffic and data unprotected in transit against security requirements.

### SASL Username

With `SASL/PLAIN` or `SASL/SCRAM`, the username is the authenticated identity. Using the default principal builder, the username typically becomes a `User` principal with that name.

Example:

~~~text
SASL username: orders-service-prod
Kafka principal: User:orders-service-prod
~~~

A password or SCRAM credential only proves the client possesses the credential. It does not determine topic read/write permissions. ACLs are still evaluated against the principal after authentication.

### TLS Client Certificate

With mutual TLS, the client sends a certificate during the TLS handshake. The broker checks the certificate chain against its truststore and TLS policy. After authentication, the certificate's subject DN serves as the input identity to the default principal builder, which can be shortened via SSL principal mapping rules.

Certificates must carry a stable identity, be issued by a CA trusted by the broker, and be rotated under a controlled process. Do not use a single person's certificate to run multiple services, as audits will not be able to distinguish workloads.

### Kerberos

`SASL/GSSAPI` uses a Kerberos principal, typically formatted as:

~~~text
orders/worker-01@EXAMPLE.COM
~~~

The principal contains a service component, host component, and realm. Kafka can map Kerberos principals to local names via `sasl.kerberos.principal.to.local.rules`. This is useful when applying ACLs by stable service name rather than individual worker hostnames.

### OAuth Bearer Token

With `SASL/OAUTHBEARER`, the token is verified via a configured validator/introspection or JWT mechanism. The principal name is extracted from token information according to the configuration and implementation used. For JWTs, the `sub` claim often represents the subject identifier, though you should not assume every token validator or custom builder uses the same claim.

Claims such as `groups`, `roles`, or `scope` do not automatically become Kafka ACLs in every configuration. If you need to map claims to principals or permissions, you must deploy an appropriate principal builder/authorizer or map identities at the token-issuing system. Do not treat a token containing `groups=admins` as proof that Kafka automatically grants admin privileges.

## 4. Principal Mapping Is Not Authentication

Principal mapping only normalizes the identity after the client has been authenticated. It does not check passwords, verify certificate chains, or validate token signatures.

Example:

~~~text
Certificate subject:
CN=orders-prod,OU=KafkaServices,O=Example Corp

After SSL principal mapping:
User:orders-prod

ACL:
User:orders-prod is granted WRITE on topic orders.events
~~~

If the certificate is invalid, the TLS handshake fails before ACLs are ever checked. If the certificate is valid but mapping produces a different principal from the ACL, the request is denied during authorization.

Distinguishing the two layers speeds up troubleshooting:

| Error | Layer | Example |
|---|---|---|
| TLS handshake failed | TLS/authentication | Expired certificate or untrusted CA |
| SASL authentication failed | Authentication | Wrong password, mechanism mismatch |
| OAuth token validation failed | Authentication | Expired token, invalid issuer/audience |
| `TopicAuthorizationException` | Authorization | Principal lacks `READ`/`WRITE` on topic |
| `GroupAuthorizationException` | Authorization | Principal lacks permission on consumer group |

## 5. SSL Principal Mapping Rules

With TLS client authentication, `ssl.principal.mapping.rules` transforms a subject DN into a manageable principal name. Rules are evaluated in order; the first matching rule wins. If no rule matches, `DEFAULT` preserves the DN in its default representation.

Example certificate DN:

~~~text
CN=orders-service,OU=KafkaApps,O=Example Corp
~~~

Rule:

~~~properties
ssl.principal.mapping.rules=RULE:^CN=([^,]+),OU=KafkaApps.*$/$1/L,DEFAULT
~~~

Expected result:

~~~text
User:orders-service
~~~

Rule components:

| Component | Meaning |
|---|---|
| `RULE:` | Starts a regex rule |
| `^CN=([^,]+),OU=KafkaApps.*$` | Regex matching the DN and capturing the CN value |
| `$1` | Substitutes the first capture group |
| `L` | Converts the result to lowercase |
| `DEFAULT` | Fallback rule if no prior rule matches |

### Why Inspect the Actual DN?

An X.500 DN can contain many attributes, and display order depends on normalization/formatting. Commas, plus signs, escape characters, and attribute names can cause simple regexes to miss.

Before applying a rule:

1. Extract the actual subject DN from the certificate used by the client.
2. Determine the exact DN string format received by Kafka's principal builder.
3. Write a regex matching the observed structure.
4. Test across multiple certificates: services, admins, old certificates, and new certificates.
5. Verify the resulting principal in broker logs/audits.
6. Run negative tests with certificates outside the allowed namespace.

Do not write an overly broad regex such as capturing everything after `CN=` if the CA issues certificates for multiple entity types. Two distinct certificates could map to the same principal and accidentally share ACLs.

### Rule Order and Fallback

Rules are evaluated from left to right. A broad rule placed before a specific rule can match certificates unintentionally. Put specific rules first and the fallback rule last.

Do not omit `DEFAULT` if policy requires unrecognized certificates to still resolve to a deterministic principal so they can be denied by ACLs. Mapping to the full DN generally distinguishes identities better than collapsing all unfamiliar certificates into one shared principal.

## 6. Kerberos Principal-to-Local Mapping

Kerberos principals often contain a hostname and realm:

~~~text
orders/worker-01@EXAMPLE.COM
orders/worker-02@EXAMPLE.COM
~~~

If ACLs should apply uniformly to the `orders` service, `sasl.kerberos.principal.to.local.rules` can map both identities to the same local name according to a designed rule.

Illustrative configuration example:

~~~properties
sasl.kerberos.principal.to.local.rules=DEFAULT
~~~

`DEFAULT` applies the default local-name rule of Kerberos integration. If you need to strip the host component or realm, declare rules using the Hadoop/Kerberos principal mapping syntax supported by Kafka. Exact syntax depends on principal component counts and regexes; test with real principals before deploying to brokers.

Do not strip realms or hosts indiscriminately. If two different realms or two different services map to the same local name, they will share a principal and may inherit the same ACLs.

## 7. Default Principal Builder

Kafka uses a principal builder to construct `KafkaPrincipal` from the authentication context. The default builder is `org.apache.kafka.common.security.authenticator.DefaultKafkaPrincipalBuilder`.

For common mechanisms:

- SASL identities use the authenticated identity as the principal name.
- SSL client identities are built from the certificate DN, optionally transformed by SSL mapping rules.
- Kerberos can apply local name rules.
- OAuth bearer uses the principal name provided by the token/validator per implementation.
- Unauthenticated connections can be represented as an anonymous principal.

Exact names and behavior must be confirmed against your Kafka version and authentication mechanism. When using the default principal builder, prefer built-in mapping properties rather than writing unnecessary custom builders.

### When Do You Need a Custom `KafkaPrincipalBuilder`?

Consider a custom builder only when default mapping cannot represent your identity model, for example:

- Normalizing subjects from tokens using internal claims.
- Creating custom principal types per workload or tenant.
- Standardizing identities from multiple authentication providers into one naming convention.
- Adding complex mapping logic requiring programmatic control.

A custom builder is security-critical code running inside the broker. A bug in the builder can break authentication for all clients or map requests to the wrong principal. Test thoroughly, version-manage the plugin, and deploy uniformly across brokers.

Configuration skeleton example:

~~~properties
principal.builder.class=com.example.kafka.security.WorkloadPrincipalBuilder
~~~

The builder must implement the `KafkaPrincipalBuilder` interface and return a principal with the proper type/name. In broker topologies that serialize principals when forwarding requests, the implementation must also satisfy the principal serialization requirements of that Kafka version. Do not copy an example class while ignoring the contract of the running broker release.

### Responsibilities of a Custom Builder

- Do not authenticate passwords or tokens itself in place of the authentication provider.
- Do not trust client-supplied usernames/headers unless bound by the authentication mechanism.
- Do not map distinct identities to the same principal unless sharing permissions is an explicit decision.
- Normalize case and Unicode consistently.
- Fail clearly when identity data is missing or invalid.
- Include unit tests for every supported authentication context.
- Include integration tests against a real broker and authorizer.

## 8. Authorizer: Enforcing Permissions per Principal

Once the principal is constructed, the authorizer checks ACLs or policies. In KRaft, the standard authorizer is `org.apache.kafka.metadata.authorizer.StandardAuthorizer`. Legacy ZooKeeper clusters may use `AclAuthorizer` depending on the Kafka version.

KRaft configuration example:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false
super.users=User:kafka-platform-admin
~~~

`allow.everyone.if.no.acl.found=false` establishes deny-by-default for resources lacking matching ACLs. `super.users` lists principals exempt from ACL checks; never place runtime application principals in this list.

Principal mapping and the authorizer are two separate stages:

1. Mapping decides which principal the client becomes.
2. ACLs decide what that principal may do.

If mapping is wrong, valid ACLs can still deny requests. If mapping merges multiple services into one principal, ACLs can grant broader access than intended to all of those services.

## 9. ACLs Must Use the Post-Mapping Principal

Suppose the Order Service certificate has DN:

~~~text
CN=orders-service-prod,OU=KafkaApps,O=Example Corp
~~~

SSL mapping shortens it to:

~~~text
User:orders-service-prod
~~~

When granting ACLs, use the mapped principal:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service-prod \
  --operation Write \
  --topic orders.events
~~~

If the ACL is granted to the full DN while the effective principal is the short name, or vice versa, requests will not match the ACL as intended.

### Producer and Consumer Permission Examples

~~~bash
# Producer only writes to topic orders.events
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-service-prod \
  --operation Write \
  --topic orders.events

# Consumer reads topic orders.events
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:payments-reader-prod \
  --operation Read \
  --topic orders.events

# Consumer uses group payments-service-prod
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:payments-reader-prod \
  --operation Read \
  --group payments-service-prod
~~~

Commands must be run using an ACL administration principal. `admin.properties` holds dedicated administrative credentials; never use these credentials in runtime producers/consumers.

## 10. Principal Mapping in Multi-Listener Environments

A Kafka broker can expose multiple listeners with different security protocols. For example:

~~~properties
listeners=INTERNAL://:9092,EXTERNAL://:9093
listener.security.protocol.map=INTERNAL:SASL_PLAINTEXT,EXTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL

listener.name.external.ssl.client.auth=required
listener.name.external.sasl.enabled.mechanisms=SCRAM-SHA-512
~~~

The example illustrates two listeners; a real configuration also needs appropriate SASL/SSL properties, truststores/keystores, and inter-broker authentication. Never use `SASL_PLAINTEXT` on untrusted networks.

Mapping rules are broker configurations affecting the principal created for connections. In multi-listener clusters, verify properties apply to the right listener and mechanism. Kafka supports listener-prefixed broker configs for many properties; exact syntax must match your version and supported settings.

Do not assume clients connecting to different listeners share the same authentication mechanism. Internal replication, controller/broker communication, and external clients can all use different identities.

## 11. SASL/SCRAM Client Configuration

Example producer using SCRAM over TLS:

~~~properties
bootstrap.servers=kafka-1:9093,kafka-2:9093
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-service-prod" password="KAFKA_PASSWORD_FROM_SECRET";
ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.password=TRUSTSTORE_PASSWORD_FROM_SECRET
~~~

Username `orders-service-prod` is the input identity; with the default principal builder, ACLs typically use `User:orders-service-prod`. SSL principal mapping is not needed for SASL usernames unless a custom principal builder alters mapping behavior.

Kafka clients do not automatically interpolate environment variables in all execution modes. The snippet above is a template; production must render secrets via a secret manager/config provider and never commit passwords into repositories, container images, or logs.

## 12. Mutual TLS Client Configuration

Example client using certificates:

~~~properties
bootstrap.servers=kafka-1:9094,kafka-2:9094
security.protocol=SSL
ssl.truststore.location=/etc/kafka/secrets/ca-truststore.p12
ssl.truststore.password=TRUSTSTORE_PASSWORD_FROM_SECRET
ssl.keystore.location=/etc/kafka/secrets/orders-client.p12
ssl.keystore.password=KEYSTORE_PASSWORD_FROM_SECRET
ssl.key.password=PRIVATE_KEY_PASSWORD_FROM_SECRET
~~~

The broker listener must require client authentication and trust the CA issuing the certificate:

~~~properties
listener.name.external.ssl.client.auth=required
ssl.client.auth=required
ssl.principal.mapping.rules=RULE:^CN=([^,]+),OU=KafkaApps.*$/$1/L,DEFAULT
~~~

Both `ssl.client.auth` and its listener-prefixed form should be configured per listener/version; avoid duplicate declarations or scope confusion. With a single listener, global properties may suffice. With multiple listeners, inspect the resolved broker config to confirm the client auth policy applies to the intended endpoint.

After the handshake, the subject DN is mapped to a principal. If mapping extracts `CN`, ensure the CA enforces unique `CN` values inside the `KafkaApps` namespace; otherwise, two certificates could collide on the same principal.

## 13. OAuth: Subject, Groups, and Roles

An OAuth token can carry many claims:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "orders-service-prod",
  "aud": "kafka-cluster",
  "scope": "orders.write",
  "groups": ["commerce-services"],
  "exp": 1795179000
}
~~~

In the example:

- `iss` identifies the issuer.
- `sub` typically identifies the subject/client identity.
- `aud` identifies the intended audience for the token.
- `scope` describes token scopes.
- `groups` can be an identity provider-specific claim.
- `exp` is the expiration timestamp.

Kafka needs a validator that checks signature/issuer/audience/expiry according to the deployed mechanism. The principal name comes from the token principal/validator or a custom builder. The default authorizer still checks ACLs by principal and does not automatically interpret every group/role claim as RBAC.

If you want to grant permissions using groups/roles, you can:

- Issue tokens whose subject corresponds to a service account with a stable principal.
- Map groups/roles at the identity provider into principal names following a clear policy.
- Use a custom authorizer if claim-based authorization is genuinely required.

Never construct a principal like `User:admin` merely because a token carries an `admin` scope without verifying issuer, audience, token validation, and mapping policy.

## 14. Principal Mapping and Multi-Tenancy

In a multi-tenant cluster, principals should reflect tenant and service boundaries. For example:

~~~text
User:tenant-a.orders-api.prod
User:tenant-a.payments-worker.prod
User:tenant-b.orders-api.prod
~~~

ACLs can grant topic prefixes per tenant:

~~~text
tenant-a.orders.*
tenant-b.orders.*
~~~

However, simply putting the tenant in the principal name does not isolate data on its own. Combine it with:

- ACLs restricting topics, groups, and transactional IDs per tenant.
- Principal mapping that prevents tenants from choosing arbitrary principal names.
- Identity providers issuing separate credentials per workload.
- Preventing tenants from creating principals matching platform admins.
- Managing prefix/resource patterns to avoid unintended overlaps.
- Auditing ACL and mapping creations/modifications.

If wildcards or overly broad prefixes are used, one tenant principal can access another tenant's data. Test negative access across tenants.

## 15. `super.users` and Administrative Principals

`super.users` lists principals exempt from ACL checks. For example:

~~~properties
super.users=User:kafka-platform-admin;User:kafka-breakglass
~~~

Only include controlled platform administration or break-glass principals in this list. Never place runtime application principals in `super.users`; doing so eliminates ACL limits on topics/groups as an effective boundary for that principal.

Names in `super.users` must match the effective principal after mapping. If an admin certificate maps to `User:kafka-admin` while the broker declares `User:CN=kafka-admin,OU=Admins,O=Example`, the principal may not be recognized as expected.

Break-glass credentials must be stored in a secret manager with clear ownership, auditing, and rotation procedures. Never share admin credentials with application pipelines.

## 16. Audit Logs and Principal Investigation

When authorization fails, identify the final principal observed by the broker. Do not look only at the username in client configs or the subject DN on the certificate.

Useful information:

- Listener receiving the connection.
- Authentication mechanism.
- Principal type and principal name.
- Client address/host.
- Requested operation.
- Resource type and resource name.
- ACL decision: allow/deny.
- Request correlation ID and timestamp.

For example, logs may show principal `User:orders-service-prod` was denied `WRITE` on topic `payments.events`. That indicates authentication succeeded and the issue lies in authorization/resource scope.

Do not log passwords, SCRAM secrets, OAuth bearer tokens, private keys, or decrypted JAAS strings. Log subject DNs or principal names according to organizational data policies.

### Inspecting Existing ACLs

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --list \
  --principal User:orders-service-prod
~~~

Listing ACLs by topic:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1:9093 \
  --command-config admin.properties \
  --list \
  --topic orders.events
~~~

ACL listings show configured policies; broker logs/audits reveal the actual principal and denied requests. Use both when investigating.

## 17. Layered Troubleshooting

| Symptom | Layer to inspect | Possible causes |
|---|---|---|
| TLS handshake failure | TLS/authentication | Truststore, certificate chain, hostname verification, expired certificate |
| Client certificate not sent | Client TLS config | Wrong keystore or listener does not request/accept mTLS as expected |
| SASL authentication failed | Authentication | Username/password, mechanism, JAAS config, SCRAM credential |
| Kerberos login failed | Authentication | Keytab, principal, ticket cache, clock skew, service principal |
| OAuth token rejected | Authentication | Issuer, audience, signature, expiry, JWKS/introspection endpoint |
| Request principal differs from expected | Principal mapping | SSL rules, Kerberos local rules, custom builder, case/regex |
| `TopicAuthorizationException` | Authorization | Missing ACL or mismatched principal mapping |
| `GroupAuthorizationException` | Authorization | Missing `GROUP` resource ACL or different group ID |
| `ClusterAuthorizationException` | Authorization | Missing `CLUSTER` ACL for operation |
| Admin CLI shows ACL yet request still fails | Mapping/ACL evaluation | ACL uses different principal, `DENY` matches, host/pattern mismatch |
| Some listeners work, others fail | Listener configuration | Inconsistent security protocol, mechanism, truststore, or mapping config |

### Recommended Investigation Order

1. Confirm the client connects to the right bootstrap/listener.
2. Identify the security protocol and SASL mechanism or TLS client-auth.
3. Check authentication errors first; if handshake/login fails, ACL evaluation has not been reached.
4. Retrieve the final principal from broker logs/audits.
5. Compare the principal against `ssl.principal.mapping.rules`, Kerberos local rules, or custom builders.
6. List ACLs by principal/resource and check `DENY` rules, hosts, and literal/prefix patterns.
7. Run the minimal permitted operation and an out-of-scope operation to verify policy.
8. Record the mapping rule/config version along with test results.

Never resolve authorization errors by switching an application to admin credentials or adding runtime principals to `super.users`.

## 18. Credential Rotation and Mapping Changes

Rotating a password or certificate does not require changing the principal. This is the benefit of stable principal mapping:

- The old credential is replaced with a new credential.
- The new credential authenticates to the same principal.
- ACLs continue to apply without recreation.
- Once rollout completes, the old credential is revoked.

Changing a mapping rule is different: the same certificate can become a different principal. Before making changes:

1. Determine the old and new principals for each identity.
2. Create ACLs for the new principal if a transition period is required.
3. Deploy mapping rules consistently across brokers.
4. Verify real clients map correctly.
5. Revoke old ACLs once no clients use the old principal.

A faulty mapping rule can disrupt all TLS connections. Maintain a rollback config and test on staging with real certificates before production.

## 19. Testing Principal Mapping

A test suite should verify both valid identities and denied cases:

| Test | Expected result |
|---|---|
| SCRAM user `orders-service-prod` logs in | Principal is `User:orders-service-prod` under default builder |
| Certificate CN `orders-service-prod` matches rule | Principal maps to `User:orders-service-prod` |
| Certificate does not match specific rule | Falls back to `DEFAULT`; not collapsed into a shared runtime principal |
| Two different service certificates | Produce two distinct principals |
| Kerberos `worker-01` and `worker-02` for same service | Map to the same local principal only if policy intentionally designs for it |
| Expired token | Authentication fails |
| Different token subject | Different principal per mapping policy |
| Valid principal writes to granted topic | Succeeds |
| Valid principal writes to out-of-scope topic | Authorization denied |
| Tenant A accesses Tenant B's topic | Authorization denied |
| Runtime principal invokes admin operation | Authorization denied |

For custom builders, write unit tests for regex/claim mapping and integration tests against brokers. Inspect both principal logs and ACL outcomes; do not merely verify the client connects.

## 20. Production Checklist

- Choose authentication mechanisms based on workloads and trust boundaries.
- Use TLS for connections over untrusted networks.
- Issue distinct identities per service/environment.
- Determine final principal names before creating ACLs.
- Use SSL principal mapping rules for certificate DNs when needed.
- Use controlled Kerberos local rules if shortening principals is required.
- Implement custom `KafkaPrincipalBuilder` only when default mapping cannot meet requirements.
- Do not assume OAuth group/scope claims automatically act as ACL roles.
- Keep principals stable across credential rotations.
- Ensure ACLs use the exact post-mapping principal.
- Audit `super.users` and never add runtime principals to it.
- Use deny-by-default if aligned with policy.
- Verify listener-specific authentication and mapping configs.
- Audit principals, resources, operations, and authorization decisions.
- Never log passwords, tokens, private keys, or JAAS secrets.
- Test negative access, multi-tenant isolation, and admin boundaries.
- Keep a rollback plan when modifying mapping rules or principal builders.

## 21. Common Misconceptions

- **Successful authentication means permission to write topics:** authentication only establishes identity; the authorizer decides permissions.
- **Username is always the final principal:** SSL, Kerberos, OAuth, or custom builders can yield different principals.
- **SSL principal mapping validates certificates:** TLS trust validation verifies certificates; mapping only rewrites the principal name after authentication.
- **Principal mapping is role mapping:** mapping produces an identity; ACLs grant permissions per resource/operation.
- **OAuth groups automatically become Kafka ACLs:** the default authorizer checks principals and does not automatically interpret arbitrary claims as roles.
- **Two certificates with the same CN are always safe:** if mapped by CN alone, they share a principal and ACLs.
- **Changing a mapping rule only affects logs:** the new principal may stop matching existing ACLs.
- **SASL/SCRAM needs SSL principal mapping:** SSL mapping applies to certificate DNs; SASL usernames are handled by the principal builder.
- **A custom principal builder is the way to fix missing ACLs:** builders change identity; never use them to bypass authorization policies.
- **`super.users` is just an admin ACL:** it is a list of principals that bypass ACL checks entirely, carrying broad power.
- **You can debug by granting `ALL`:** overly broad permissions mask principal/resource mismatches and introduce risk.

Authentication proves who the client is; principal mapping normalizes that identity into a `KafkaPrincipal`; authorization evaluates ACLs against the final principal. When designing your setup, keep principals stable, map certificates/Kerberos/tokens using tested rules, and grant ACLs using the exact post-mapping name. Separating these three stages makes troubleshooting clear, limits per-workload permissions, and prevents a credential or mapping change from unintentionally widening access.
