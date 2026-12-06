# TLS, SASL, and topic or group authorization errors

## Objectives

When a Java/Spring Kafka application fails to connect to brokers or encounters errors while producing/consuming, the root cause usually lies in one of three security layers:

1. **TLS** establishes the encrypted channel, verifies the broker's certificate, and can optionally authenticate the client via a certificate.
2. **SASL** authenticates client identity using mechanisms such as SCRAM, PLAIN, Kerberos, or OAuth.
3. **ACLs** determine which operations an authenticated principal is permitted to perform on topics, consumer groups, the cluster, or transactional IDs.

These three layers can be enabled independently or combined. For instance, `SASL_SSL` uses TLS to encrypt the transport and SASL to authenticate a username/token. SSL client authentication can use certificates to authenticate clients. ACLs represent the authorization step after the broker has established the principal.

A TLS handshake failure is not fixed by adding ACLs. A SASL authentication failure is not fixed by granting `WRITE` on a topic. An authorization error is also not fixed by swapping the truststore if the certificate chain is already valid.

After this lesson, you can:

- Distinguish TLS handshakes, SASL authentication, and ACL authorization.
- Read logs and classify errors by transport, authentication, or authorization layer.
- Diagnose truststores, keystores, certificate chains, SANs, hostname verification, and mutual TLS.
- Diagnose mismatched SASL mechanisms, JAAS login modules, username/password, SCRAM, Kerberos, and OAuth.
- Identify the actual Kafka principal seen by the broker.
- Inspect ACLs by principal, host, operation, resource, and resource pattern.
- Grant least-privilege permissions for producers, consumers, consumer groups, and transactional producers.
- Configure SSL/SASL in Java Kafka clients and Spring Boot.
- Use Kafka CLI to test connectivity and list effective ACLs.
- Build a reproducible troubleshooting workflow without over-permissive grants.

## 1. Distinguishing the three security layers

### 1.1. Connection flow

~~~mermaid
sequenceDiagram
    participant C as Kafka Client
    participant T as TLS Layer
    participant S as SASL Layer
    participant B as Kafka Broker
    participant A as Authorizer / ACL

    C->>T: TCP connect and TLS ClientHello
    T->>C: Certificate, handshake, and encrypted channel
    C->>S: SASL handshake/authenticate if SASL enabled
    S->>B: Verify credentials/token
    B->>A: Build principal and check operation/resource
    A-->>B: Allow or Deny
    B-->>C: API response or authorization error
~~~

The actual sequence depends on the security protocol:

- `PLAINTEXT`: neither TLS nor SASL.
- `SSL`: TLS encrypts the connection; the broker may require a client certificate for mTLS authentication.
- `SASL_PLAINTEXT`: SASL authentication over an unencrypted connection.
- `SASL_SSL`: TLS encrypts the connection and SASL authenticates the client.

In production, prefer `SSL` or `SASL_SSL`. SASL/PLAIN and SCRAM should be used over TLS to avoid exposing credentials or authentication material on the wire.

### 1.2. Quick classification table

| Layer | Question | Common error indicators |
|---|---|---|
| Network/listener | Does the client reach the right broker endpoint? | Connection refused, timeout, no route, wrong port |
| TLS | Does the client trust the broker certificate and hostname? | `SSLHandshakeException`, PKIX path building failed, SAN mismatch |
| SASL | Can the broker authenticate the client? | `SaslAuthenticationException`, invalid credentials, unsupported mechanism |
| ACL | Does the principal have rights on the resource and operation? | `TopicAuthorizationException`, `GroupAuthorizationException` |
| Client config | Do producer/consumer use the right security properties? | One client works while another fails; AdminClient fails separately |

### 1.3. Investigation principles

1. Record the bootstrap servers, listener/port, `security.protocol`, and SASL mechanism in use.
2. Verify DNS, routing, and TCP connectivity to every broker endpoint advertised by the cluster.
3. Verify TLS before changing SASL or ACLs.
4. Confirm the principal received by the broker after authentication.
5. List ACLs matching any applicable resource pattern, not only literal ACLs.
6. Grant the exact operations needed on the exact topics/groups.
7. Re-test with CLI using identical client properties before checking the Spring application.

Never use an admin account to test on behalf of all applications. If an admin connects while a service account fails, isolate the difference across certificates, credentials, principals, or ACLs.

## 2. Diagnosing network and listeners before TLS

### 2.1. Checking bootstrap and advertised.listeners

`bootstrap.servers` is only the initial address list for finding cluster metadata. Afterward, the client connects to the broker endpoints returned in metadata.

Hence, this scenario can occur:

- Client connects to a bootstrap broker.
- Broker returns `advertised.listeners` containing internal hostnames or IPs unreachable from the client.
- Client fails when connecting to partition leaders or coordinators on other brokers.

Check:

- DNS resolution for all advertised broker hostnames.
- Ports matching the listener the client is permitted to use.
- Firewalls/security groups permitting client access to every broker.
- `advertised.listeners` containing FQDNs/IPs covered by certificate SANs.
- Clients not pointing at the controller listener as a bootstrap endpoint for normal producer/consumer traffic.

TCP check on Linux:

~~~bash
nc -vz broker1.example.com 9093
~~~

On Windows PowerShell:

~~~powershell
Test-NetConnection broker1.example.com -Port 9093
~~~

If TCP is not reachable, do not swap truststores or add ACLs yet.

### 2.2. Recognizing wrong listener or wrong port

Different listeners can use different security protocols. For example:

| Listener | Port | Protocol |
|---|---:|---|
| `INTERNAL` | 9092 | `PLAINTEXT` or `SASL_PLAINTEXT` |
| `CLIENT` | 9093 | `SASL_SSL` |
| `CONTROLLER` | 9094 | `SSL` or `SASL_SSL` depending on cluster config |

This table is illustrative only. Cross-check `listener.security.protocol.map` and `advertised.listeners` of the actual cluster.

If a client sends a TLS ClientHello to a `PLAINTEXT` port or sends plaintext Kafka bytes to an `SSL` port, logs usually show handshake errors or invalid protocol messages. Verify the port before adjusting certificates.

## 3. Diagnosing TLS and certificates

### 3.1. Truststore vs keystore

| Component | Contents | When used |
|---|---|---|
| Truststore | CA certificates or certificates the client trusts | Client verifies the broker's certificate |
| Keystore | Client's own private key and certificate chain | Client proves identity when broker requires mTLS |
| Broker keystore | Broker's private key and certificate | Broker presents certificate during TLS handshake |
| Broker truststore | CAs used to trust client certificates | Broker verifies client when mTLS is enabled |

For standard one-way TLS, the client needs a truststore to trust the broker. The client only needs a keystore if the broker requires client certificates or the environment uses mTLS.

Never import a broker's private key into a client truststore. A truststore only needs public CA/certificates to trust; private keys must remain protected in the owner's keystore.

### 3.2. PKIX path building failed

Common error message:

~~~text
javax.net.ssl.SSLHandshakeException
sun.security.validator.ValidatorException:
PKIX path building failed
unable to find valid certification path to requested target
~~~

Common causes:

- Client truststore lacks the CA that signed the broker certificate.
- Intermediate CA is missing from the certificate chain sent by the broker.
- Client is pointing to the wrong truststore or an invalid file path.
- Incorrect truststore password/type prevented the file from loading.
- Broker certificate was signed by a new CA, yet the client truststore was not updated.
- Client truststore contains an old expired or replaced certificate.

How to check:

1. Confirm the exact truststore file read by the process.
2. List certificates in the truststore.
3. Inspect the issuer/subject of the broker certificate.
4. Verify the chain from broker certificate to a trusted root CA.
5. Update the truststore with valid CA certificates and redeploy the client.

List a PKCS12 truststore:

~~~bash
keytool -list -v -keystore client.truststore.p12 -storetype PKCS12
~~~

Inspect the server certificate:

~~~bash
openssl s_client -connect broker1.example.com:9093 -servername broker1.example.com -showcerts -verify_return_error
~~~

Never disable certificate validation to fix PKIX errors. Fix the trust chain or truststore.

### 3.3. Hostname or SAN mismatch

Example:

~~~text
SSLHandshakeException:
No subject alternative DNS name matching broker1.example.com found
~~~

TLS hostname verification checks whether the hostname the client connects with matches a Subject Alternative Name (SAN) in the broker certificate.

Causes:

- Client uses a DNS alias absent from the SAN.
- `advertised.listeners` returns a hostname different from the certificate.
- Client connects by IP while the certificate only contains DNS SANs.
- Certificate was issued before renaming the broker.
- Certificate signing request had SANs, but the CA omitted SANs in the issued certificate.

Remediation:

1. Record the exact hostname the client connects to after metadata discovery.
2. Inspect SANs in the certificate presented by the broker.
3. Re-issue the certificate with the appropriate DNS SAN / IP SAN.
4. Update `advertised.listeners` to use an endpoint covered by the certificate.
5. Verify every broker, not just the bootstrap broker.

Inspect SAN and validity dates:

~~~bash
openssl x509 -in broker.crt -noout -dates -ext subjectAltName
~~~

Hostname verification is enabled by default for Kafka clients since Kafka 2.0. Never set `ssl.endpoint.identification.algorithm` to an empty string in production to ignore SAN mismatches; doing so weakens protection against man-in-the-middle attacks.

### 3.4. Expired or not-yet-valid certificates

Symptoms:

- Certificate expired.
- Certificate not yet valid.
- TLS handshakes suddenly fail after a certificate rotation.

Check:

- `notBefore` and `notAfter`.
- System clocks and NTP on brokers/clients.
- Certificate chain after rotation.
- Whether all brokers received the new certificate.
- Whether client truststores include the new CA.

Clock skew can cause valid certificates to appear not yet valid or already expired.

### 3.5. mTLS errors: broker requires client certificate

Symptoms:

- Broker logs report client certificate required.
- TLS handshake fails with `bad_certificate` or `certificate_unknown`.
- Client connects in environments without mTLS but fails in production.

Check:

- Does the broker have `ssl.client.auth=required`?
- Does the client have the right keystore?
- Does the keystore hold a private key and certificate chain rather than only a public certificate?
- Does the client certificate have the Client Authentication Extended Key Usage if the CA profile restricts usage?
- Does the broker truststore contain the CA that signed the client certificate?
- Is the certificate unexpired and does the private key match the certificate?

Example client properties when the broker requires mTLS:

~~~properties
security.protocol=SSL
ssl.truststore.location=/etc/kafka/client.truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=${KAFKA_TRUSTSTORE_PASSWORD}

ssl.keystore.location=/etc/kafka/client.keystore.p12
ssl.keystore.type=PKCS12
ssl.keystore.password=${KAFKA_KEYSTORE_PASSWORD}
ssl.key.password=${KAFKA_KEY_PASSWORD}
~~~

If using `SASL_SSL` and mTLS together, you still need the `ssl.keystore` properties alongside `sasl.mechanism` and `sasl.jaas.config`.

### 3.6. Certificate chains and Extended Key Usage

In some enterprise environments, CAs sign certificates omitting intermediate certificates or granting Extended Key Usage only for `serverAuth`. When brokers communicate internally with each other, each broker acts as both client and server; the certificate profile must permit both intended usages.

When inter-broker TLS handshakes fail while client applications still connect, inspect the inter-broker listener, truststore, and broker certificate usage.

### 3.7. Incompatible TLS protocol or cipher

Symptoms:

- No appropriate protocol.
- No cipher suites in common.
- Protocol version alert.

Check:

- Broker `ssl.enabled.protocols` and client `ssl.protocol`/`ssl.enabled.protocols`.
- Java/JDK version and security providers.
- JVM cipher suite policies.
- Whether brokers/clients are deprecating older TLS versions.
- Whether a proxy/load balancer terminates TLS and speaks another protocol.

Prefer modern TLS versions supported by brokers, clients, and your organization. Do not downgrade to legacy SSL/TLS versions to work around errors without evaluating security impact.

## 4. Diagnosing SASL authentication

### 4.1. Client config must match broker

Kafka 4.4 supports these SASL mechanisms:

| Mechanism | Identity based on | Key checks |
|---|---|---|
| `PLAIN` | Username/password | JAAS module, credentials, and TLS |
| `SCRAM-SHA-256` | Username/password with challenge-response | Mechanism, credentials, user record |
| `SCRAM-SHA-512` | Username/password with challenge-response | Mechanism, credentials, user record |
| `GSSAPI` | Kerberos principal/ticket | KDC, keytab, SPN, service name, clock |
| `OAUTHBEARER` | OAuth bearer token/JWT | Issuer, audience, scope, expiry, signature, JWKS/callback |

Client and listener must agree on `security.protocol` and a mechanism enabled by the broker. `SASL_SSL` requires full TLS configuration in addition to SASL.

### 4.2. Unsupported mechanism errors

Symptoms:

- Unsupported SASL mechanism.
- No enabled mechanism found.
- `SaslHandshakeException`.

Check:

1. Is client `sasl.mechanism` spelled with the exact name and casing?
2. Does the listener enable that mechanism in `sasl.enabled.mechanisms`?
3. Is the client connecting to the right listener/port?
4. With multiple listeners, does the listener-specific configuration enable the mechanism?
5. Do both broker and client Kafka versions support the chosen mechanism?

Client example:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
~~~

If the broker only enables `SCRAM-SHA-256` while the client uses `SCRAM-SHA-512`, the handshake fails even if the username/password is valid.

### 4.3. Username/password or JAAS errors

Symptoms:

- `SaslAuthenticationException: Authentication failed`.
- Invalid username or password.
- Login module initialization failed.
- JAAS configuration entry not found.

For SCRAM:

- Use `ScramLoginModule`.
- Username must match the credential principal created on the broker.
- Password must match the credential stored in the cluster.
- Client mechanism must match what the credential and listener allow.

Example:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-writer" password="${KAFKA_PASSWORD}";
~~~

For PLAIN:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=PLAIN
sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required username="orders-writer" password="${KAFKA_PASSWORD}";
~~~

PLAIN transmits credentials during the SASL exchange; always wrap it in TLS in production. Never store passwords directly in repositories, Docker images, or world-readable config files.

### 4.4. JAAS precedence and multiple clients in one JVM

Kafka clients can receive JAAS from:

- `sasl.jaas.config` per producer/consumer/AdminClient.
- A static JAAS file pointed to by `java.security.auth.login.config`.

If both are configured, the client's `sasl.jaas.config` takes precedence. Per-client configuration lets producers/consumers in the same JVM use different credentials.

If a Spring application has a working producer yet a failing consumer, check whether producer and consumer override properties separately. Do not inspect only shared application-level properties.

### 4.5. SCRAM credentials in KRaft

With Kafka's default SCRAM support, credentials are stored in the KRaft metadata log. When authentication fails:

- Verify the user credential was created on the right cluster.
- Verify the credential uses the right SHA-256 or SHA-512 algorithm.
- Check whether password rotation completed across the cluster.
- Check whether the client is accidentally connecting to the wrong cluster or staging/production environment.
- Inspect metadata/controller quorum and logs when managing credentials.

Do not confuse creating an ACL for `User:orders-writer` with creating SCRAM credentials. Credentials create identity; ACLs grant permissions post-authentication.

### 4.6. Kerberos/GSSAPI

When using GSSAPI, check:

- Reachability of the Kerberos realm and KDC.
- Correct principal inside the keytab.
- Correct Kafka broker service principal name (SPN) matching service name and hostname.
- `sasl.kerberos.service.name` matching the broker service name.
- Consistent forward/reverse DNS per Kerberos policy.
- Clock skew across client, broker, and KDC within limits.
- Valid keytab containing the right principal.
- JAAS using the right `Krb5LoginModule`, `keyTab`, and `principal`.

Errors like ticket expired, clock skew, or server not found in Kerberos database are Kerberos/KDC/SPN issues, not topic ACLs.

### 4.7. OAuth/OAUTHBEARER

When using OAUTHBEARER, check:

- Client successfully retrieves a token from the token endpoint or assertion provider.
- Token has not expired when the broker verifies it.
- Issuer and audience are accepted by the broker.
- JWT signature is valid and the signing key exists in JWKS.
- Required scopes/claims are present.
- Broker has the appropriate callback handler or validation config.
- Client refreshes tokens before expiration.
- System clocks are synchronized.

If the token is valid yet the mapped principal differs from expectations, inspect which claim is used to construct `KafkaPrincipal`. After authentication, ACLs are still checked separately.

## 5. Diagnosing topic and consumer group ACLs

### 5.1. Successful authentication does not imply access

Kafka builds a `KafkaPrincipal` after authentication. The authorizer uses that principal to check operations against resources.

In KRaft, Apache Kafka provides `StandardAuthorizer`:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
super.users=User:kafka-admin
~~~

`StandardAuthorizer` must be configured consistently across all relevant KRaft nodes: brokers, controllers, or combined broker/controller nodes.

ACLs are stored in the cluster metadata log. When an authorizer is enabled and no matching ACL exists for a resource, the default behavior is deny, except for `super.users`.

### 5.2. Anatomy of an ACL

An ACL consists of:

- Principal: the authenticated broker identity, e.g., `User:orders-writer`.
- Host: source IP address allowed or denied.
- Operation: `Read`, `Write`, `Describe`, `Create`, `Delete`, `Alter`, `ClusterAction`, `IdempotentWrite`, etc.
- Resource type: `Topic`, `Group`, `Cluster`, `TransactionalId`, `DelegationToken`, or `User`.
- Resource pattern: `LITERAL`, `PREFIXED`, or wildcard.
- Permission: `ALLOW` or `DENY`.

Example:

| Principal | Operation | Resource type | Resource name | Pattern | Permission |
|---|---|---|---|---|---|
| `User:orders-writer` | `Write` | `Topic` | `orders.v1` | `LITERAL` | `ALLOW` |
| `User:orders-writer` | `Describe` | `Topic` | `orders.v1` | `LITERAL` | `ALLOW` |
| `User:orders-reader` | `Read` | `Topic` | `orders.v1` | `LITERAL` | `ALLOW` |
| `User:orders-reader` | `Read` | `Group` | `orders-consumer` | `LITERAL` | `ALLOW` |
| `User:orders-reader` | `Describe` | `Group` | `orders-consumer` | `LITERAL` | `ALLOW` |

### 5.3. What permissions does a producer need?

A standard producer needs:

- `Write` on the topic to send records.
- `Describe` on the topic for metadata operations.
- `Create` only if the application is allowed to create topics or relies on auto topic creation.

Do not grant `Create` by default to services that only publish to pre-provisioned topics.

An idempotent producer may require `IdempotentWrite` on the `Cluster` resource depending on the ACL model. A transactional producer needs permissions on `TransactionalId`, typically `Describe` and `Write` for the corresponding transactional ID.

### 5.4. What permissions does a consumer need?

A consumer group needs permissions on both the topic and the group:

- `Read` on the topic to fetch records.
- `Read` on the group to join, heartbeat, and commit offsets.
- `Describe` on the topic/group for metadata and offset fetch/describe operations depending on the APIs used.

A consumer can succeed at fetching records yet fail at committing/fetching offsets if permissions on the group or topic are missing.

Consumer group IDs are separate resources. Granting `Read` on the topic without granting group permissions is insufficient for a consumer group to operate normally.

### 5.5. Common authorization errors

| Error | Typically involved resource | Check |
|---|---|---|
| `TOPIC_AUTHORIZATION_FAILED` | Topic | Does the principal have `Read`/`Write`/`Describe` on the right topic? |
| `GROUP_AUTHORIZATION_FAILED` | Group | Does the principal have `Read`/`Describe` on the right group ID? |
| `CLUSTER_AUTHORIZATION_FAILED` | Cluster | Does an operation require cluster permissions like `IdempotentWrite` or admin ops? |
| `TRANSACTIONAL_ID_AUTHORIZATION_FAILED` | TransactionalId | Does the producer have `Describe`/`Write` on the transactional ID? |

Errors can surface in metadata requests, fetches, offset commits, group coordinators, or transaction coordinators. Record the exact denied API operation and resource instead of relying only on generic application messages.

### 5.6. When the principal differs from the username the app expects

With SASL/PLAIN or SCRAM, the default principal is usually derived from the authenticated username.

With SSL client authentication, the default principal can contain the certificate's X.500 distinguished name, for example:

~~~text
User:CN=orders-writer,OU=ServiceUsers,O=Example
~~~

The broker can transform DN mapping into short names using `ssl.principal.mapping.rules`. If an ACL is granted to `User:orders-writer` while the actual principal is `User:CN=orders-writer,...`, the ACL will not match.

Inspect broker logs to determine the actual principal. Never guess the principal from a service name or certificate filename.

### 5.7. Literal, prefixed, and wildcard ACLs

- `LITERAL`: applies to a resource with an exact name.
- `PREFIXED`: applies to resources whose names start with the declared prefix.
- Wildcard resource `*`: applies broadly to all resources of that type.

Example granting producer rights for all topics starting with `orders.`:

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-writer --operation Write --operation Describe --topic orders. --resource-pattern-type prefixed
~~~

Prefixed ACLs are convenient for multiple topics, yet carry broader scope than literals. Use them only when naming conventions and tenant/service boundaries are clear.

### 5.8. DENY ACLs and broad permissions

A `DENY` ACL can cause a principal to be rejected even when another matching `ALLOW` ACL exists. During investigations, check both allow and deny rules, host conditions, resource patterns, and principal mappings.

Never use `User:*` or topic `*` as a quick fix for production authorization failures. Never add every service to `super.users`.

### 5.9. allow.everyone.if.no.acl.found

By default `allow.everyone.if.no.acl.found` is `false`: resources without matching ACLs can only be accessed by super users.

Setting it to `true` permits any principal to access resources that have no ACLs at all. This is not a safe way to fix production authorization errors. Consider it only in dev/test or controlled rollout phases, then return to default deny.

## 6. Using kafka-acls.sh to inspect and fix permissions

### 6.1. Create admin.properties for secure connections

ACL commands require an `AdminClient` with suitable admin privileges. The command config file should specify security protocol, truststore, and admin credentials:

~~~properties
security.protocol=SASL_SSL
ssl.truststore.location=/etc/kafka/admin.truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=${KAFKA_ADMIN_TRUSTSTORE_PASSWORD}
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="kafka-admin" password="${KAFKA_ADMIN_PASSWORD}";
~~~

In production, fetch secrets from a secret manager or externalized config mechanism. Illustrative files must never contain real passwords.

### 6.2. List ACLs for a topic across all matching patterns

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --topic orders.v1 --resource-pattern-type match
~~~

`--resource-pattern-type match` reveals literal, wildcard, and prefixed ACLs affecting this topic. Listing only literal ACLs can miss active wildcard or prefixed rules.

### 6.3. List ACLs for a consumer group

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --group orders-consumer
~~~

Check the consumer's exact runtime group ID. If the application constructs group IDs by environment, tenant, or dynamic suffix, literal ACLs may not match the actual group.

### 6.4. Grant least-privilege permissions for a producer

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-writer --operation Write --operation Describe --topic orders.v1
~~~

If a service needs to create topics itself, grant `Create` intentionally and review `Topic` or `Cluster` resource permissions per deployment policy. Usually platform/admin teams should provision topics beforehand.

### 6.5. Grant permissions for consumer topic and group

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-reader --operation Read --operation Describe --topic orders.v1

kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-reader --operation Read --group orders-consumer

kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-reader --operation Describe --group orders-consumer
~~~

The final command grants `Describe` on the group to support offset fetch/describe operations when the client needs them. Inspect the exact error and API version so you grant only operations required by the workload.

Kafka CLI offers the `--consumer` convenience flag, which creates `Read`/`Describe` on the topic and `Read` on the consumer group. If logs indicate missing `Describe` on the group, add the `Describe` permission as shown above.

### 6.6. Idempotent and transactional producers

Idempotent producer:

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-writer --operation IdempotentWrite --cluster
~~~

Transactional producer:

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --add --allow-principal User:orders-transactional --operation Describe --operation Write --transactional-id orders-service-tx- --resource-pattern-type prefixed
~~~

If `transactional.id` uses a dynamic suffix, consider an appropriate prefixed resource pattern and verify prefix boundaries so you do not grant access to other workloads.

### 6.7. Verify after granting ACLs

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --topic orders.v1 --resource-pattern-type match

kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --group orders-consumer
~~~

Then test the producer/consumer with the actual service account. Do not test only with an admin account, because admins can bypass ACLs via `super.users`.

## 7. Configuring TLS/SASL in Java and Spring Boot

### 7.1. Kafka client properties

Java client example using `SASL_SSL` and `SCRAM-SHA-512`:

~~~properties
bootstrap.servers=broker1.example.com:9093,broker2.example.com:9093
security.protocol=SASL_SSL
ssl.truststore.location=/etc/kafka/client.truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=${KAFKA_TRUSTSTORE_PASSWORD}
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-reader" password="${KAFKA_PASSWORD}";
~~~

If the broker does not require mTLS, no client keystore is needed. If the broker requires mTLS, add `ssl.keystore.location`, `ssl.keystore.type`, `ssl.keystore.password`, and `ssl.key.password`.

### 7.2. Spring Boot application.properties

Spring Boot can bind security protocols, SSL properties, and additional Kafka client properties:

~~~properties
spring.kafka.bootstrap-servers=broker1.example.com:9093,broker2.example.com:9093
spring.kafka.security.protocol=SASL_SSL

spring.kafka.ssl.trust-store-location=file:/etc/kafka/client.truststore.p12
spring.kafka.ssl.trust-store-type=PKCS12
spring.kafka.ssl.trust-store-password=${KAFKA_TRUSTSTORE_PASSWORD}

spring.kafka.properties[sasl.mechanism]=SCRAM-SHA-512
spring.kafka.properties[sasl.jaas.config]=org.apache.kafka.common.security.scram.ScramLoginModule required username="${KAFKA_USERNAME}" password="${KAFKA_PASSWORD}";
~~~

Properties under `spring.kafka.properties` are forwarded as shared Kafka client properties. If producer, consumer, or `AdminClient` need separate credentials, configure the respective client's dedicated properties section.

### 7.3. Separate producer/consumer configurations

Example when producer and consumer use different service accounts:

~~~properties
spring.kafka.producer.security.protocol=SASL_SSL
spring.kafka.producer.properties[sasl.mechanism]=SCRAM-SHA-512
spring.kafka.producer.properties[sasl.jaas.config]=org.apache.kafka.common.security.scram.ScramLoginModule required username="${KAFKA_PRODUCER_USERNAME}" password="${KAFKA_PRODUCER_PASSWORD}";

spring.kafka.consumer.security.protocol=SASL_SSL
spring.kafka.consumer.properties[sasl.mechanism]=SCRAM-SHA-512
spring.kafka.consumer.properties[sasl.jaas.config]=org.apache.kafka.common.security.scram.ScramLoginModule required username="${KAFKA_CONSUMER_USERNAME}" password="${KAFKA_CONSUMER_PASSWORD}";
~~~

Ensure the SSL truststore is configured for both producer and consumer if they use separate security profiles. `AdminClient` may also need separate configuration if the application creates topics or invokes Admin APIs.

### 7.4. Verifying Spring config is actually applied

When CLI connects but the Spring application fails:

- Check which profile is active.
- Check whether environment variables are injected into the process.
- Check property precedence across `application.yml`, profile files, environment, and command line.
- Check whether producer/consumer/AdminClient override properties individually.
- Verify SSL bundles or truststore paths exist inside the container runtime.
- Verify quotes and semicolons in the JAAS string.
- Inspect `clientId` and principal in broker logs to determine which credentials the client actually presents.

Never print full effective configs if they contain `sasl.jaas.config`, passwords, or tokens. Log property names and configured status; mask secrets.

## 8. Symptom → cause → resolution table

| Symptom/log | Layer | Common cause | Resolution |
|---|---|---|---|
| Connection refused | Network/listener | Wrong host/port, listener unbound, or firewall | Check TCP, listeners, and ports |
| Timeout after bootstrap | Network/metadata | `advertised.listeners` returns unreachable endpoint | Check DNS, routing, and certificates on all brokers |
| Unsupported or unrecognized SSL message | TLS/listener | Client speaks TLS to wrong port or broker port lacks TLS | Cross-check `security.protocol` and listener map |
| PKIX path building failed | TLS | Missing CA/intermediate or wrong truststore | Check chain and import right CA |
| No subject alternative DNS name | TLS | Hostname used by client absent from SAN | Re-issue certificate or fix advertised endpoint |
| Certificate expired/not yet valid | TLS | Expired cert or clock skew | Check validity and NTP, rotate certificate |
| `bad_certificate` | TLS/mTLS | Client cert missing, untrusted, or wrong usage | Check client keystore and broker truststore |
| No common protocol/cipher | TLS | Broker/JDK share no TLS version or cipher | Align TLS versions and cipher policy |
| Unsupported SASL mechanism | SASL | Client mechanism not enabled on listener | Align `sasl.mechanism` and `sasl.enabled.mechanisms` |
| Authentication failed | SASL | Wrong username/password or missing credential | Verify credential on the right cluster |
| JAAS configuration error | SASL | Invalid login module, property syntax, or JAAS section | Check `sasl.jaas.config` and mechanism |
| Kerberos clock skew | SASL/GSSAPI | Client/broker/KDC clocks out of sync | Sync NTP, check tickets and keytabs |
| OAuth token invalid/expired | SASL/OAUTHBEARER | Invalid issuer/audience/scope/expiry/JWKS | Check token claims and broker validator |
| `TOPIC_AUTHORIZATION_FAILED` | ACL | Missing `Read`/`Write`/`Describe` or principal mismatch | Check topic ACLs and principal |
| `GROUP_AUTHORIZATION_FAILED` | ACL | Missing permissions on group ID | Check group ACLs and runtime `group.id` |
| `CLUSTER_AUTHORIZATION_FAILED` | ACL | Missing permissions on Cluster resource | Identify API requiring cluster operation |
| `TRANSACTIONAL_ID_AUTHORIZATION_FAILED` | ACL | Missing `Describe`/`Write` on transactional ID | Grant permissions on exact transactional ID |
| Producer succeeds, consumer cannot commit | ACL/group | Missing permissions on group or topic for offset API | Check `Read`/`Describe` on both group and topic |
| AdminClient fails to create topic | ACL | Missing `Create`/`Alter`/`Describe` | Identify Admin API operations and grant least privilege |
| Admin CLI succeeds, service account fails | ACL | Admin is super user or broadly privileged | Test with exact service principal and list matching ACLs |

## 9. Step-by-step troubleshooting workflow

### Step 1 — Gather information

- [ ] Bootstrap servers and ports.
- [ ] Listener/security protocol the client needs to use.
- [ ] Kafka client version and broker version.
- [ ] `security.protocol`.
- [ ] `sasl.mechanism` if using SASL.
- [ ] Actual hostnames after metadata discovery.
- [ ] Expected principal and actual principal in broker logs.
- [ ] Topic name and runtime `group.id`.
- [ ] API operation and full exception chain.
- [ ] Timestamp of failure and recent certificate, credential, or ACL changes.

Never paste passwords, private keys, tokens, or JAAS secrets into tickets/logs.

### Step 2 — Check TCP connectivity

~~~powershell
Test-NetConnection broker1.example.com -Port 9093
~~~

If TCP fails, inspect DNS, firewalls, routes, broker listeners, and ports. Do not move on to editing ACLs.

### Step 3 — Check TLS

~~~bash
openssl s_client -connect broker1.example.com:9093 -servername broker1.example.com -showcerts -verify_return_error
~~~

Verify certificate chain, expiry, and SANs. If needed, inspect the truststore with `keytool`. Keep hostname verification enabled.

### Step 4 — Test SASL with identical client properties

~~~bash
kafka-broker-api-versions.sh --bootstrap-server broker1.example.com:9093 --command-config client.properties
~~~

If TLS/SASL does not complete, the command fails before topic/group permissions are checked. Verify mechanism, JAAS, and credentials.

### Step 5 — Inspect ACLs

Use an admin client with management privileges:

~~~bash
kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --topic orders.v1 --resource-pattern-type match

kafka-acls.sh --bootstrap-server broker1.example.com:9093 --command-config admin.properties --list --group orders-consumer
~~~

Cross-check exact principal, topic, group, operation, host, and resource pattern. If the producer is idempotent or transactional, also check `Cluster` and `TransactionalId` resources.

### Step 6 — Test with the exact service account

Use the service account's command config to run a producer/consumer smoke test. If the service account works via CLI while Spring fails, focus on property binding, profiles, file paths, container mounts, and client-specific overrides.

### Step 7 — Grant least-privilege permissions and re-verify

Add ACLs for the exact principal/resource/operation. Re-run the smoke test. Once successful, document the ACL changes, owner, rationale, and revocation procedure when no longer needed.

## 10. KRaft broker configuration and secure administration

### 10.1. StandardAuthorizer

Example authorization configuration for KRaft:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
super.users=User:kafka-admin
allow.everyone.if.no.acl.found=false
~~~

This configuration must be applied consistently across relevant KRaft nodes. `super.users` are principals that bypass ACLs; restrict them to tightly controlled admin principals.

### 10.2. Listener security mapping

Abbreviated example for a client listener using `SASL_SSL`:

~~~properties
listeners=CLIENT://0.0.0.0:9093
advertised.listeners=CLIENT://broker1.example.com:9093
listener.security.protocol.map=CLIENT:SASL_SSL
sasl.enabled.mechanisms=SCRAM-SHA-512
~~~

This illustrates only the client listener portion. A real cluster configuration also needs controller listeners, inter-broker listeners, KRaft quorum settings, and credentials for broker-to-broker communication matching the deployed topology. Do not replace an entire `server.properties` with this snippet.

### 10.3. Bootstrapping super users and ACLs

When enabling `StandardAuthorizer`, ensure a valid administrative path exists:

- Configure `super.users` for a protected admin principal.
- Confirm the actual principal matches the exact string in `super.users`.
- Use `admin.properties` with matching TLS/SASL to run `kafka-acls.sh`.
- Grant ACLs to service accounts after verifying their principals.
- Never use business service accounts as super users.

In KRaft, admin requests may be forwarded by brokers to the active controller. With custom principal builders, principals must support serialization/deserialization for KRaft request forwarding.

## 11. Real-world ACL scenarios

### 11.1. Producer can write to topic A but not topic B

Check:

- Does topic B have a different prefix or literal pattern name?
- Is the ACL attached to the right principal?
- Does topic B have a `DENY` ACL or another wildcard/prefix rule?
- Is the producer using the right cluster/listener?
- If topic B does not exist yet, is auto-create disabled or `Create` missing?

Do not grant `WRITE` on all topics merely because one topic lacks an ACL.

### 11.2. Consumer can fetch, but offset commit is denied

Check:

- `Read` on the topic.
- `Read` on the consumer group.
- `Describe` on topic and group if required by the offset fetch API.
- Whether runtime group ID matches the group granted the ACL.
- Whether the application constructs group IDs per environment or tenant.

Offset commit/fetch can check permissions on both group and topic. Granting `Read` on the topic alone is not enough.

### 11.3. Consumer can subscribe, but sees no topic metadata

Check:

- `Describe` on the topic.
- Topic name spelling/casing.
- Whether literal/prefixed/wildcard ACLs match.
- Whether the topic exists and is advertised in cluster metadata.
- Whether the client can reach all broker endpoints.

If the error is metadata authorization, check `Describe`. If the error is fetch authorization, check `Read`.

### 11.4. Idempotent or transactional producer denied

Check:

- `IdempotentWrite` on `Cluster` if the producer uses idempotence and the broker requires this ACL.
- `Describe`/`Write` on `TransactionalId`.
- Whether the actual transactional ID has a different prefix/suffix than the granted ACL.
- Whether the producer uses different `transactional.id` values across environments.

### 11.5. SSL principal does not match ACL

Inspect the certificate DN received by the broker and `ssl.principal.mapping.rules`. If mapping rules change, old ACLs may stop matching new principals. List ACLs by principal and inspect broker logs after authentication.

## 12. Hardening and operations

- Use `SASL_SSL` or `SSL` for production traffic.
- Keep hostname verification enabled and issue certificates with accurate SANs.
- Rotate certificates prior to expiration; plan CA/truststore distribution.
- Use `SCRAM-SHA-256`/`512` or an identity mechanism suited to your infrastructure.
- Use `PLAIN` only when wrapped in TLS.
- Manage passwords/tokens/private keys via a secret manager or externalized configuration.
- Use separate principals for producers, consumers, Connect, Streams, and admins.
- Grant ACLs by topic/group and least-privilege operations.
- Do not enable `allow.everyone.if.no.acl.found=true` in steady-state production.
- Restrict `super.users` and audit all ACL changes.
- Inspect ACLs with `--resource-pattern-type match`, not only literal.
- Never log JAAS strings, passwords, tokens, or private keys.
- Monitor certificate expiry, authentication failures, and authorization failures.
- Keep inter-broker/controller listeners and service accounts separate from client applications.

## 13. Hands-on labs and self-check

### Lab A — TLS truststore and hostname

1. Stand up a lab broker with an SSL listener.
2. Create a lab CA and broker certificate with a DNS SAN.
3. Create a client truststore containing the CA.
4. Connect via Kafka CLI using `security.protocol=SSL`.
5. Remove the CA from the truststore and observe the PKIX error.
6. Connect using a hostname absent from the SAN and observe the hostname verification error.
7. Restore the valid truststore/certificate and reconnect.

### Lab B — SASL/SCRAM

1. Enable a `SASL_SSL` listener with mechanism `SCRAM-SHA-512`.
2. Create credentials for principals `orders-writer` and `orders-reader`.
3. Connect with valid client properties.
4. Switch mechanism to `SCRAM-SHA-256` while the broker only enables `SHA-512` and observe the error.
5. Test with an incorrect password.
6. Restore valid credentials and confirm authentication succeeds.

### Lab C — Topic and group ACLs

1. Enable `StandardAuthorizer` on a KRaft lab.
2. Create principals `orders-writer` and `orders-reader`.
3. Grant `Write`/`Describe` for the producer on `orders.v1`.
4. Grant `Read`/`Describe` for the consumer on the topic and `Read`/`Describe` on group `orders-consumer`.
5. Attempt to write to `payments.v1` and verify denial.
6. Attempt using a different group ID and verify the group ACL does not match.
7. Use `--resource-pattern-type match` to inspect effective ACLs.
8. Grant the missing ACL properly and retry.

### Lab D — Spring Boot security configuration

1. Configure Spring Kafka to use `SASL_SSL`/SCRAM.
2. Place usernames/passwords in environment variables or a secret store.
3. Configure truststore path/password/type.
4. Run producer and consumer with separate principals.
5. Intentionally misconfigure truststore, mechanism, and credentials one by one.
6. Compare Spring errors against Kafka CLI using identical client properties.
7. Verify logs do not expose secrets.

### Self-check questions

1. Which three distinct problems do TLS, SASL, and ACLs solve?
2. At which step does `SASL_SSL` differ from `SSL`?
3. What types of data do truststores and keystores hold?
4. Why is `PKIX path building failed` not an ACL error?
5. When does a SAN mismatch occur?
6. Why should hostname verification never be disabled in production?
7. When does a client need a keystore for mTLS?
8. Over what transport should `SASL/PLAIN` be used?
9. Which SASL properties must client and broker agree on?
10. How does `sasl.jaas.config` differ from a static JAAS file?
11. How do SCRAM credentials differ from Kafka ACLs?
12. What components must be checked for Kerberos GSSAPI?
13. How should issuer, audience, and expiry be checked for OAuth tokens?
14. How can a default SSL principal differ from an application's expected username?
15. What permissions does a producer need on a topic?
16. What permissions does a consumer need on a topic and a group?
17. Why can a consumer fetch records yet fail to commit offsets?
18. When does a producer need `IdempotentWrite` on `Cluster`?
19. Which resource does a transactional producer need permissions on?
20. How does a `PREFIXED` resource pattern differ from `LITERAL`?
21. Why can listing only literal ACLs miss active permissions?
22. Where does `StandardAuthorizer` store ACLs in KRaft?
23. How does `allow.everyone.if.no.acl.found=true` affect resources without ACLs?
24. Why does a successful admin CLI command not prove a service account has permissions?
25. Which investigation sequence separates TLS, SASL, and authorization most quickly?

## Conclusion

Kafka security troubleshooting must proceed in strict order: network/listener, TLS, SASL, then ACLs. TLS verifies certificate chains and hostnames; SASL authenticates credentials/tokens to establish a principal; ACLs decide whether that principal has rights on topics, groups, the cluster, or transactional IDs. When authorization fails, inspect the actual principal, operations, and resource patterns. Producers generally need `Write`/`Describe` on topics; consumers need `Read` on topics and appropriate group permissions to join, heartbeat, and commit/fetch offsets. KRaft uses `StandardAuthorizer` and stores ACLs in the metadata log. Proper configuration, least-privilege grants, and testing with the actual service account resolve failures cleanly without over-granting permissions or weakening TLS.

## References

- [Apache Kafka 4.4 — Security Overview](https://kafka.apache.org/44/security/security-overview/)
- [Apache Kafka 4.4 — Encryption and Authentication using SSL](https://kafka.apache.org/44/security/encryption-and-authentication-using-ssl/)
- [Apache Kafka 4.4 — Authentication using SASL](https://kafka.apache.org/44/security/authentication-using-sasl/)
- [Apache Kafka 4.4 — Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)
- [Apache Kafka 4.4 — Security Model](https://kafka.apache.org/44/security/security-model/)
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/)
- [Spring Cloud Stream — Kafka Binder Security Configuration](https://docs.spring.io/spring-cloud-stream/reference/kafka/kafka-binder/security-config.html)
