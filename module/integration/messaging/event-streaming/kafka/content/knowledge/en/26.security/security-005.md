# SASL/PLAIN, SASL/SCRAM, Kerberos, and OAuthBearer

Kafka needs to authenticate clients before allowing them to use broker APIs. In production environments, producers, consumers, Kafka Connect workers, and Kafka Streams applications typically connect over listeners protected by TLS and SASL. The SASL mechanism determines how a client proves its identity; the authorizer and ACLs determine what that identity is allowed to do.

This lesson focuses on four common SASL mechanisms:

- **SASL/PLAIN:** username/password authentication, simple to configure and typically paired with TLS.
- **SASL/SCRAM:** challenge-response username/password authentication without sending the raw password during SASL authentication.
- **SASL/GSSAPI (Kerberos):** authentication using Kerberos tickets and service principals, suited to environments with an existing KDC or Active Directory.
- **SASL/OAUTHBEARER:** authentication using access tokens issued by an OAuth 2.0/OIDC identity provider.

Each mechanism differs in credential provisioning, broker/client configuration, secret lifecycle, and troubleshooting. Choose a mechanism based on existing identity infrastructure, operational capability, security requirements, and how permissions are granted to principals.

## 1. Authentication, Authorization, and TLS

These three layers solve three distinct problems:

| Layer | Question | Kafka component |
|---|---|---|
| TLS | Is the connection encrypted and the certificate verified? | SSL listener, truststore, keystore |
| Authentication | Who is the client? | SASL mechanism or client certificate |
| Authorization | What is the client allowed to do? | Authorizer, ACLs, principal |

For example, suppose a producer authenticates successfully as principal **User:orders-writer**. That does not automatically allow the producer to write to every topic. The authorizer still evaluates ACLs to decide whether this principal has `Write` permission on the `orders` topic.

Similarly, a consumer that authenticates successfully can still be denied if it lacks `Read` permission on the topic or `Read` permission on the consumer group.

### 1.1. What Is SASL?

SASL (Simple Authentication and Security Layer) is the authentication framework Kafka uses to negotiate and execute an authentication mechanism.

Common configuration values:

- **`security.protocol=SASL_SSL`:** uses SASL over a TLS connection.
- **`security.protocol=SASL_PLAINTEXT`:** uses SASL without encrypting the connection.
- **`sasl.mechanism=PLAIN`:** selects SASL/PLAIN.
- **`sasl.mechanism=SCRAM-SHA-512`:** selects SCRAM-SHA-512.
- **`sasl.mechanism=GSSAPI`:** selects Kerberos via GSSAPI.
- **`sasl.mechanism=OAUTHBEARER`:** selects OAuth bearer tokens.

In production, `SASL_SSL` is typically chosen. SASL authenticates identity, while TLS encrypts traffic, verifies the broker certificate, and protects network exchanges.

### 1.2. General Connection Flow

~~~mermaid
sequenceDiagram
    participant C as Kafka client
    participant B as Kafka broker
    participant A as Authorizer
    C->>B: Open TLS connection
    B-->>C: Broker certificate
    C->>B: SASL handshake + mechanism
    B-->>C: SASL challenge / response
    C->>B: Authentication proof / token
    B-->>C: Authentication success
    C->>B: Produce / Fetch / Metadata request
    B->>A: Check principal and ACLs
    A-->>B: Allow or Deny
    B-->>C: API result
~~~

With `SASL_SSL`, the TLS handshake occurs before the SASL exchange. Once authentication succeeds, Kafka requests are still checked for authorization per resource and operation.

### 1.3. Listeners and Security Protocols

A broker can expose multiple listeners with different policies, such as an internal listener for broker-to-broker traffic and an external listener for applications:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9093
advertised.listeners=INTERNAL://kafka-1.internal:9092,EXTERNAL://kafka-1.example.com:9093
listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL
~~~

Listener names are chosen by administrators. `advertised.listeners` must be configured so clients receive reachable addresses and certificate hostnames match broker names.

SASL mechanisms can be restricted per listener using listener-prefixed properties. This is useful when an internal listener uses SCRAM while an external-facing listener uses OAuthBearer. Verify the exact listener names and enabled mechanisms in the actual broker configuration.

Do not expose a `SASL_PLAINTEXT` listener to untrusted networks. If used for a local lab, clearly document it as a test configuration.

## 2. SASL/PLAIN

SASL/PLAIN uses a username and password to authenticate. It is straightforward and easy to integrate with existing account systems, but passwords must be strictly protected.

In SASL/PLAIN, the client sends credentials inside the SASL exchange. Always use TLS to encrypt transport. `PLAIN` does not encrypt passwords on its own.

### 2.1. When to Use PLAIN

`PLAIN` may fit when:

- The system has few service accounts and needs quick setup.
- An existing identity provider or provisioning workflow issues usernames/passwords.
- TLS is mandatory and secrets are managed securely.
- Broad compatibility with a connector or client is needed.

Consider SCRAM or OAuthBearer when you need challenge-response authentication or a better token lifecycle.

### 2.2. Broker Configuration for PLAIN

Example `EXTERNAL` listener using `SASL_SSL` and `PLAIN`:

~~~properties
listeners=EXTERNAL://0.0.0.0:9093
advertised.listeners=EXTERNAL://kafka-1.example.com:9093
listener.security.protocol.map=EXTERNAL:SASL_SSL

sasl.enabled.mechanisms=PLAIN
listener.name.external.plain.sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required \
  user_admin="replace-with-admin-secret" \
  user_orders_writer="replace-with-orders-writer-secret" \
  user_orders_reader="replace-with-orders-reader-secret";
~~~

In the server-side JAAS config of `PlainLoginModule`, options prefixed with `user_` followed by a username declare passwords accepted by the broker. For example, `user_orders_writer` corresponds to user `orders_writer`.

This default configuration stores plaintext passwords inside the broker's JAAS configuration. Restrict file read permissions and consider a custom callback handler to retrieve/verify passwords from an external identity source. Configure TLS keystores/truststores for the listener as well. Paths and passwords in the example must be managed via a secret store or Kafka `ConfigProvider`; never commit real secrets to Git.

### 2.3. Java Client Configuration

Clients use the service account's username/password:

~~~java
Properties props = new Properties();

props.put("bootstrap.servers", "kafka-1.example.com:9093");
props.put("security.protocol", "SASL_SSL");
props.put("sasl.mechanism", "PLAIN");
props.put(
    "sasl.jaas.config",
    "org.apache.kafka.common.security.plain.PlainLoginModule required "
        + "username=\"orders_writer\" "
        + "password=\"__ORDERS_WRITER_PASSWORD_FROM_SECRET_PROVIDER__\";"
);
props.put(
    "ssl.truststore.location",
    "/etc/kafka/secrets/client.truststore.p12"
);
props.put("ssl.truststore.type", "PKCS12");
~~~

Placeholder strings in the example must be replaced with secrets fetched at runtime from environment variables, a secret manager, or a `ConfigProvider` per your deployment platform. They are not syntax automatically substituted by Kafka in every environment.

Putting `sasl.jaas.config` in client properties allows each client instance to have its own identity. This is usually easier to manage than a single JAAS file shared across multiple applications.

### 2.4. JAAS File Configuration

JAAS can be declared in a Java config file via `java.security.auth.login.config`. Ensure the file is readable only by the process user and does not hold unnecessary shared secrets.

Example client JAAS:

~~~text
KafkaClient {
  org.apache.kafka.common.security.plain.PlainLoginModule required
  username="orders_writer"
  password="replace-with-secret";
};
~~~

Starting the JVM:

~~~bash
java \
  -Djava.security.auth.login.config=/etc/kafka/client-jaas.conf \
  -jar orders-producer.jar
~~~

When using a JAAS file, the Kafka client looks for the `KafkaClient` login context. If `sasl.jaas.config` is set directly, that property takes precedence for the client and avoids relying on a shared login context.

### 2.5. Pros and Cons

**Pros:**
- Easy to understand and configure.
- Supported by many Kafka clients and connectors.
- Easy to map service accounts to principals.

**Cons:**
- The broker must have access to stored accepted passwords.
- Clients must protect passwords and avoid logging them.
- Without TLS, credentials can be eavesdropped on the network.
- Password rotation requires synchronized updates across brokers and clients.

`PLAIN` fits when strong secret rotation processes exist and TLS is enforced on every connection.

## 3. SASL/SCRAM

SCRAM (Salted Challenge Response Authentication Mechanism) authenticates usernames and passwords using challenge-response. Kafka supports:

- `SCRAM-SHA-256`
- `SCRAM-SHA-512`

The client does not send the raw password during SASL authentication. Instead, the client and broker exchange a challenge and proof computed from the password, salt, and iteration count.

SCRAM reduces the risk of password exposure during the authentication exchange, but it does not replace TLS. TLS still protects all traffic, metadata, and defends against tampering in transit.

### 3.1. How SCRAM Works

At a high level:

1. The client sends the username and initial message.
2. The broker returns a challenge containing a salt and iteration count.
3. The client computes a proof from the password and challenge.
4. The broker computes and compares the proof.
5. Both sides confirm authentication success or failure.

The broker does not need to store plaintext passwords. Kafka stores SCRAM credentials consisting of derived components such as salt, stored key, and server key.

### 3.2. Broker Configuration

Enable the SCRAM mechanism:

~~~properties
listeners=EXTERNAL://0.0.0.0:9093
advertised.listeners=EXTERNAL://kafka-1.example.com:9093
listener.security.protocol.map=EXTERNAL:SASL_SSL

sasl.enabled.mechanisms=SCRAM-SHA-512
~~~

If broker-to-broker traffic also uses SCRAM, configure the inter-broker listener and corresponding mechanism. Ensure credentials for broker principals are provisioned before switching the internal listener to this mechanism.

For a new cluster, SCRAM credentials used for inter-broker authentication must be created before brokers start for the first time. `kafka-storage.sh` can add initial credentials when formatting KRaft storage; `kafka-configs.sh` creates/updates users once the cluster is running.

### 3.3. Creating SCRAM Credentials

In a KRaft cluster, SCRAM credentials are managed in Kafka metadata. You can create or update credentials with `kafka-configs.sh`:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --alter \
  --add-config 'SCRAM-SHA-512=[iterations=8192,password=replace-with-secret]' \
  --entity-type users \
  --entity-name orders_writer
~~~

This is an illustrative command. Administrative permissions must be authenticated before altering user credentials. Do not place real passwords in shell history, shared scripts, or CI/CD logs; use secret injection and controlled provisioning tools.

You can check the SCRAM config attached to a user:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --describe \
  --entity-type users \
  --entity-name orders_writer
~~~

Not every output format displays the password; SCRAM credentials are not treated as plaintext passwords that can be read back.

In older ZooKeeper-based Kafka versions, SCRAM credential storage/provisioning can differ. When migrating from ZooKeeper mode to KRaft, follow the migration guide for your exact version rather than assuming identical storage paths.

### 3.4. SCRAM Client Configuration

Clients use `ScramLoginModule`:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required \
  username="orders_writer" \
  password="replace-with-secret";
~~~

Java example:

~~~java
Properties props = new Properties();

props.put("bootstrap.servers", "kafka-1.example.com:9093");
props.put("security.protocol", "SASL_SSL");
props.put("sasl.mechanism", "SCRAM-SHA-512");
props.put(
    "sasl.jaas.config",
    "org.apache.kafka.common.security.scram.ScramLoginModule required "
        + "username=\"orders_writer\" "
        + "password=\"" + secretProvider.get("orders-writer-password") + "\";"
);
props.put("ssl.truststore.location", "/etc/kafka/client.truststore.p12");
props.put("ssl.truststore.type", "PKCS12");
~~~

`secretProvider` is an illustrative application component, not a Kafka API. Do not concatenate secrets into logs or exception messages. In real systems, prefer a `ConfigProvider` or secret injection supported by the deployment platform.

### 3.5. Choosing SHA-256 or SHA-512

| Mechanism | Characteristics |
|---|---|
| `SCRAM-SHA-256` | Based on SHA-256, broad compatibility |
| `SCRAM-SHA-512` | Based on SHA-512, commonly chosen for new deployments if all clients support it |

Broker listeners and clients must agree on the mechanism. A client configured for `SCRAM-SHA-256` cannot authenticate against a listener that only enables `SCRAM-SHA-512`.

Higher iteration counts increase proof computation cost, raising brute-force resistance while also increasing CPU usage during authentication. Choose a value based on your threat model and connection load, then benchmark and test reconnect storms.

### 3.6. Credential Rotation

You can create a new credential for a service account, update clients, confirm connectivity, and then revoke the old credential per cluster procedures. If the username stays the same, changing the password requires coordinating rollout timing so old clients and brokers do not become out of sync.

For zero-downtime requirements, use two principals during the transition phase:
1. Create the new principal.
2. Grant the minimal equivalent ACLs required.
3. Roll out clients to the new principal.
4. Verify traffic and audit logs.
5. Revoke the old principal.

Do not retain old credentials indefinitely. Attach an owner, purpose, expiration, and revocation procedure to each service account.

## 4. Kerberos via SASL/GSSAPI

Kerberos is a ticket-based authentication system. Clients authenticate with a Key Distribution Center (KDC), receive a ticket, and use a service ticket to prove identity to a Kafka broker.

Kafka uses the `GSSAPI` SASL mechanism for Kerberos integration.

Kerberos is typically suited for:
- Enterprise infrastructure already running Active Directory or MIT Kerberos.
- Hadoop/data platform environments integrated with Kerberos.
- Organizations managing centralized identities via realms and service principals.
- Systems requiring SSO without distributing Kafka-specific passwords to every application.

### 4.1. Kerberos Components

| Component | Role |
|---|---|
| KDC | Issues tickets and manages principals |
| Realm | Kerberos administrative domain |
| Principal | User/service identity |
| TGT | Ticket Granting Ticket, used to request service tickets |
| Service ticket | Ticket used to authenticate to a Kafka service |
| Keytab | File containing a principal's keys for non-interactive logins |
| `krb5.conf` | Configuration for realms, KDCs, and hostname mappings |

Example principals:

~~~text
kafka/kafka-1.example.com@EXAMPLE.COM
orders-producer@EXAMPLE.COM
orders-consumer@EXAMPLE.COM
~~~

Broker principals typically take the form `service/fully-qualified-hostname@REALM`. The service name must match `sasl.kerberos.service.name` used by clients and the principal provisioned in the KDC.

### 4.2. Kerberos Authentication Flow

~~~mermaid
sequenceDiagram
    participant C as Kafka client
    participant K as Kerberos KDC
    participant B as Kafka broker
    C->>K: AS-REQ / authenticate principal
    K-->>C: TGT
    C->>K: TGS-REQ request ticket for kafka/host
    K-->>C: Service ticket
    C->>B: SASL GSSAPI exchange
    B-->>C: GSSAPI mutual authentication
    C->>B: Kafka API request
~~~

Clients typically use a keytab or ticket cache to obtain a TGT. Then the client requests a service ticket for the broker and completes the GSSAPI exchange.

### 4.3. Broker-Side Kerberos Configuration

Example internal listener using `GSSAPI`:

~~~properties
listeners=INTERNAL://0.0.0.0:9092
advertised.listeners=INTERNAL://kafka-1.example.com:9092
listener.security.protocol.map=INTERNAL:SASL_SSL
sasl.enabled.mechanisms=GSSAPI

listener.name.internal.gssapi.sasl.jaas.config=com.sun.security.auth.module.Krb5LoginModule required \
  useKeyTab=true \
  storeKey=true \
  keyTab="/etc/security/keytabs/kafka-1.keytab" \
  principal="kafka/kafka-1.example.com@EXAMPLE.COM";

sasl.kerberos.service.name=kafka
~~~

Corresponding principals and keytabs must be created on the KDC. Each broker typically has its own principal matching its hostname. Ensure the keytab file is readable only by the user running the Kafka broker.

### 4.4. Client Kerberos Configuration

Example Java client using a keytab:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=GSSAPI
sasl.kerberos.service.name=kafka
sasl.jaas.config=com.sun.security.auth.module.Krb5LoginModule required \
  useKeyTab=true \
  storeKey=true \
  keyTab="/etc/security/keytabs/orders-producer.keytab" \
  principal="orders-producer@EXAMPLE.COM";
~~~

A ticket cache can be used instead of a keytab if the environment supplies tickets via `kinit` or SSO. For non-interactive services, keytabs are usually easier to automate, though they must be protected like sensitive credentials.

Configuring `krb5.conf` and the JVM:

~~~bash
export KRB5_CONFIG=/etc/krb5.conf
kinit -kt /etc/security/keytabs/orders-producer.keytab orders-producer@EXAMPLE.COM
klist
~~~

On Windows, paths and how Kerberos configuration is supplied differ by JVM and domain environment. Do not copy Linux paths verbatim into Windows services.

### 4.5. Common Kerberos Errors

- **Clock skew:** client, broker, and KDC clocks drift beyond allowed limits.
- **Unknown principal:** principal does not exist or wrong realm.
- **Server not found in Kerberos database:** service principal does not match hostname/service name.
- **Keytab mismatch:** stale keytab after principal key rotation.
- **DNS canonicalization:** hostname used by client differs from hostname in service principal.
- **KDC unreachable:** network, firewall, or DNS cannot reach the KDC.
- **Ticket expired:** TGT/service ticket expired or renewal failed.

Kerberos depends heavily on DNS and time synchronization. When debugging, check the actual hostname the client connects to, the broker principal, the realm, and the key version in the keytab before modifying Kafka ACLs.

## 5. OAuthBearer via SASL/OAUTHBEARER

OAuthBearer uses an access token as authentication proof. Tokens are typically issued by an OAuth 2.0 authorization server or OpenID Connect provider. Kafka brokers verify the token and map the subject/claims to a principal.

OAuthBearer is suitable when:
- The organization already has an identity provider.
- Service accounts use the OAuth client credentials flow.
- Expiring tokens with revocation/rotation capabilities are needed.
- Multiple applications share a unified identity system.
- Claims, tenants, or audiences need to map into access policies.

`SASL/OAUTHBEARER` only authenticates the token. Kafka still requires an authorizer/ACLs to check permissions on topics, groups, and clusters.

### 5.1. Access Tokens and Claims

A JWT access token commonly includes these claims:

| Claim | Meaning |
|---|---|
| `iss` | Issuer that issued the token |
| `sub` | Subject, the authenticated identity |
| `aud` | Audience, the services allowed to accept the token |
| `exp` | Token expiration time |
| `iat` | Issued-at time |
| `nbf` | Time when the token becomes valid |
| `scope` or `scp` | Permission scopes per the identity provider |
| `client_id` | OAuth client that requested the token, depending on provider |

Brokers must verify token signature, issuer, audience, expiration, and required claims per policy. Never simply decode a JWT and trust its payload; payloads can be forged without signature verification.

For opaque tokens, the broker needs introspection or an appropriate custom validator. JWKS validation applies to signed JWTs and does not replace introspection for opaque tokens.

### 5.2. OAuthBearer Flow

~~~mermaid
sequenceDiagram
    participant C as Kafka client
    participant I as OAuth identity provider
    participant B as Kafka broker
    participant A as Kafka authorizer
    C->>I: Client credentials / token request
    I-->>C: Access token
    C->>B: SASL OAUTHBEARER + bearer token
    B->>I: Fetch JWKS or introspect per config
    I-->>B: Public keys / token status
    B-->>C: Authentication success or failure
    C->>B: Kafka API request
    B->>A: Principal + resource + operation
    A-->>B: Allow or Deny
~~~

Clients obtain tokens via a configured JWT retriever; Kafka 4.4 includes a default retriever supporting the Client Credentials flow with HTTP/HTTPS token endpoints. Brokers verify tokens using a validator callback handler. Default components can be replaced with custom implementations if the identity provider requires different flows or policies.

### 5.3. OAuthBearer Client Configuration

Basic example configuration:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=OAUTHBEARER
sasl.jaas.config=org.apache.kafka.common.security.oauthbearer.OAuthBearerLoginModule required;
sasl.oauthbearer.client.credentials.client.id=orders-producer
sasl.oauthbearer.client.credentials.client.secret=replace-with-oauth-client-secret
sasl.oauthbearer.scope=orders.write
sasl.oauthbearer.token.endpoint.url=https://id.example.com/oauth2/token
~~~

In Kafka 4.4, the default JWT retriever uses the Client Credentials flow when the token endpoint is HTTP/HTTPS; a different JWT retriever can be configured if the identity provider uses another grant type. Client ID, client secret, and scope properties are separated from the JAAS module. Check your Kafka client version and identity provider requirements before deploying.

Client credentials such as the client secret must come from a secret manager or an appropriate `ConfigProvider`. Do not put secrets in source code or shared configuration files.

### 5.4. Broker Configuration for JWT Verification

Brokers can use the built-in OAuthBearer validator callback handler and JWKS endpoint to verify JWT signatures:

~~~properties
sasl.enabled.mechanisms=OAUTHBEARER
listener.name.external.oauthbearer.sasl.jaas.config=org.apache.kafka.common.security.oauthbearer.OAuthBearerLoginModule required;
listener.name.external.oauthbearer.sasl.server.callback.handler.class=org.apache.kafka.common.security.oauthbearer.OAuthBearerValidatorCallbackHandler

listener.name.external.oauthbearer.sasl.oauthbearer.jwks.endpoint.url=https://id.example.com/.well-known/jwks.json
listener.name.external.oauthbearer.sasl.oauthbearer.expected.issuer=https://id.example.com/
listener.name.external.oauthbearer.sasl.oauthbearer.expected.audience=kafka-cluster
~~~

The property names above use listener `EXTERNAL`; replace `external` with your cluster's actual listener name. The JAAS module can be placed in the listener-prefixed property or the `KafkaServer` section of a static JAAS file. The JWKS endpoint provides public keys to verify JWT signatures. Brokers can cache keys and refresh them per configuration. When the identity provider rotates signing keys, brokers must fetch new keys within an appropriate window.

When configuring a JWKS endpoint, always configure `expected.issuer` and `expected.audience`. Issuer and audience must match the real tokens. Do not enable `allow.unverified.issuer` or `allow.unverified.audience` in production, as tokens issued for other services or untrusted issuers could mistakenly be accepted by Kafka.

Some deployments use a custom callback handler to introspect opaque tokens or enforce extra policies. When using custom handlers, inspect source, version, timeouts, TLS trust, caching, and failure modes.

If the cluster uses `OAUTHBEARER` for inter-broker communication, each broker must also obtain its own access token to connect to peer brokers. Configure the JWT retriever or login callback handler appropriate for your Kafka version along with the token endpoint/client credentials on the inter-broker listener, and ensure the token carries the issuer and audience expected by other brokers. Configuring only a server-side validator is insufficient for broker-to-broker outbound connections.

### 5.5. Caution with the Unsecured OAuthBearer Handler

Kafka's default non-production OAuthBearer implementation generates and verifies unsecured JWTs based on JAAS claim options. This mode is for DEV/TEST, not for validating tokens from a real identity provider.

Do not use unsecured JWT mode in production. Self-declared token claims do not prove identity from a trusted issuer. In Kafka 4.4, use a JWT retriever for client credentials or JWT bearer grants, and a broker validator with appropriate JWKS/issuer/audience checks; if using opaque tokens, implement a dedicated validator/introspection handler.

Production must validate tokens from a trusted identity provider, verify issuer/audience/expiry/signature, and protect tokens in transit with TLS.

### 5.6. Token Expiry, Refresh, and Clock Skew

Access tokens are typically short-lived. Clients need a JWT retriever or login component capable of fetching a new token before the current one expires according to the Kafka client's refresh policy.

Brokers must handle:
- Expired tokens.
- Tokens not yet valid (`nbf`).
- Clock skew between brokers and issuer.
- JWKS key rotation.
- Temporary unavailability of the identity provider.
- Token endpoint rate limits.
- Tokens with wrong issuer/audience.

Do not issue long-lived tokens simply to avoid refreshing. Use appropriately scoped short-lived access tokens, a safe refresh flow, and monitoring for token endpoint failures.

Kafka clients include built-in token refresh before expiration. Settings such as `sasl.login.refresh.window.factor`, `sasl.login.refresh.window.jitter`, `sasl.login.refresh.min.period.seconds`, and `sasl.login.refresh.min.buffer.seconds` control the refresh schedule; tune them only after measuring and confirming defaults are unsuitable.

## 6. Comparing the Four Mechanisms

| Criterion | PLAIN | SCRAM | Kerberos/GSSAPI | OAuthBearer |
|---|---|---|---|---|
| Credential | Username/password | Username/password + SCRAM credential | Ticket and principal | Access token |
| Exchange | PLAIN authentication payload | Challenge-response | GSSAPI ticket exchange | Bearer token |
| Password sent directly | Yes in SASL exchange; requires TLS | Does not send raw password | Does not send Kafka password | Does not send Kafka password |
| Infrastructure dependency | Broker credential config | Kafka SCRAM credential store | KDC/AD, DNS, time sync | OAuth/OIDC provider |
| Lifecycle | Password rotation | SCRAM credential rotation | Keytab/ticket renewal | Token expiry/refresh |
| Strengths | Simple, easy to integrate | Challenge-response, no plaintext stored | SSO and centralized identity | Short-lived tokens, IdP integration |
| Watchouts | Protect passwords and TLS | Credential provisioning, iterations, TLS | DNS, principals, KDC, clocks | Callback handlers, token validation, JWKS/introspection |

### 6.1. Choosing a Mechanism by Environment

- **PLAIN:** labs or small systems with strict TLS and secret management.
- **SCRAM:** Kafka-native service accounts when you want challenge-response password authentication and cluster-managed credentials.
- **Kerberos:** organizations already operating Active Directory/KDC and principal/keytab governance.
- **OAuthBearer:** systems with an OAuth 2.0/OIDC identity provider needing token-based authentication.

None of these mechanisms replaces authorization. Whether using PLAIN, SCRAM, Kerberos, or OAuthBearer, least-privilege ACLs must still be granted.

## 7. Configuring Multiple Mechanisms and Listeners on a Broker

A cluster can enable multiple SASL mechanisms, though mechanisms should be restricted per listener and client group to reduce the attack surface.

Illustrative example:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9093
advertised.listeners=INTERNAL://kafka-1.internal:9092,EXTERNAL://kafka-1.example.com:9093
listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL

listener.name.internal.sasl.enabled.mechanisms=SCRAM-SHA-512
listener.name.external.sasl.enabled.mechanisms=PLAIN,OAUTHBEARER

sasl.mechanism.inter.broker.protocol=SCRAM-SHA-512
~~~

This is a directional configuration. Each mechanism requires its own credentials/JAAS/callback handlers and appropriate TLS keystores/truststores. Do not copy one JAAS stanza across all listeners if principals differ.

With Kerberos, you can configure a listener to enable only `GSSAPI` with the corresponding broker principal JAAS config. With OAuthBearer, configure callback handlers on the right listeners/brokers and trust for JWKS/token endpoints.

### 7.1. Listener-Prefixed JAAS

For mechanisms requiring JAAS, you can declare JAAS configs per listener and mechanism:

~~~properties
listener.name.external.plain.sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required \
  user_orders_writer="replace-with-secret";

listener.name.internal.gssapi.sasl.jaas.config=com.sun.security.auth.module.Krb5LoginModule required \
  useKeyTab=true \
  storeKey=true \
  keyTab="/etc/security/keytabs/kafka.keytab" \
  principal="kafka/kafka-1.example.com@EXAMPLE.COM";
~~~

The prefix must use lowercase listener and mechanism names per Kafka rules. Verify exact property names for your running Kafka version.

### 7.2. Inter-Broker Authentication

If broker-to-broker traffic uses SASL, you must configure the mechanism, principal/credentials, and protocol for the inter-broker listener. All brokers must have compatible settings.

A common mistake is when external clients connect successfully, yet brokers cannot exchange metadata/replication because the inter-broker principal was not provisioned or the internal listener did not enable the corresponding mechanism.

Roll out cluster security changes in stages following your Kafka version's documentation. Do not switch the inter-broker protocol cluster-wide before all brokers have compatible connectivity paths.

## 8. ACL Authorization After Authentication

After authentication, Kafka creates a principal. With SASL mechanisms, principals typically take the form `User:principal-name`, though this can be customized via a principal builder or mapping rules.

For example, producer `orders_writer` needs to write to topic `orders`:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders_writer \
  --operation Write \
  --operation Describe \
  --topic orders
~~~

Consumer `orders_reader` needs to read the topic and group:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders_reader \
  --operation Read \
  --operation Describe \
  --topic orders

kafka-acls.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:orders_reader \
  --operation Read \
  --group orders-consumer-group
~~~

These examples show minimal illustrative ACLs. A real application may need extra permissions on transactional IDs, consumer groups, cluster resources, or internal topics depending on functionality. Grant the exact required resources and operations; avoid granting `All` or broad wildcards without justification.

### 8.1. Principal Mapping

Kerberos principals may include service, hostname, and realm. OAuth tokens may carry URI-like subjects or long IDs. Using the full raw string as the Kafka principal makes ACLs hard to manage.

A principal builder/mapping can normalize identities, such as mapping `orders-producer@EXAMPLE.COM` to `User:orders-producer`. Mapping rules must be unambiguous and avoid collapsing two distinct identities into the same principal.

With OAuthBearer, decide which claim represents the principal: `sub`, client ID, or a custom claim. Do not use `scope` as the principal when `scope` only describes permissions; the principal should identify the actor.

## 9. TLS Configuration for `SASL_SSL`

`SASL_SSL` requires valid TLS certificates and trust chains.

Example client properties:

~~~properties
security.protocol=SASL_SSL
ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.password=replace-with-truststore-secret
ssl.truststore.type=PKCS12
ssl.endpoint.identification.algorithm=https
~~~

If brokers require mutual TLS, clients also need a keystore holding the client certificate and private key:

~~~properties
ssl.keystore.location=/etc/kafka/secrets/client.keystore.p12
ssl.keystore.password=replace-with-keystore-secret
ssl.key.password=replace-with-private-key-secret
ssl.keystore.type=PKCS12
~~~

Mutual TLS can add TLS-layer certificate authentication alongside SASL, but you must understand principal mapping and authorization behavior. Do not assume a client certificate automatically replaces the SASL username/token.

Items to verify:
- Certificates are unexpired.
- SANs include the broker hostnames in `advertised.listeners`.
- Truststore contains the right CA chain.
- Private keys are protected.
- Brokers and clients agree on TLS versions/ciphers per policy.
- Do not disable hostname verification to bypass certificate errors.

## 10. Shared Client Configuration for Producer and Consumer

Base security properties can be shared across `KafkaProducer` and `KafkaConsumer`:

~~~java
Properties securityProps = new Properties();

securityProps.put("bootstrap.servers", "kafka-1.example.com:9093");
securityProps.put("security.protocol", "SASL_SSL");
securityProps.put("sasl.mechanism", "SCRAM-SHA-512");
securityProps.put(
    "ssl.truststore.location",
    "/etc/kafka/secrets/client.truststore.p12"
);
securityProps.put("ssl.truststore.type", "PKCS12");
~~~

Producer:

~~~java
Properties producerProps = new Properties();
producerProps.putAll(securityProps);
producerProps.put(
    "sasl.jaas.config",
    "org.apache.kafka.common.security.scram.ScramLoginModule required "
        + "username=\"orders_writer\" "
        + "password=\"__ORDERS_WRITER_PASSWORD_FROM_SECRET_PROVIDER__\";"
);
producerProps.put(
    ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class
);
producerProps.put(
    ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class
);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(producerProps);
~~~

Consumer:

~~~java
Properties consumerProps = new Properties();
consumerProps.putAll(securityProps);
consumerProps.put(
    "sasl.jaas.config",
    "org.apache.kafka.common.security.scram.ScramLoginModule required "
        + "username=\"orders_reader\" "
        + "password=\"__ORDERS_READER_PASSWORD_FROM_SECRET_PROVIDER__\";"
);
consumerProps.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class
);
consumerProps.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class
);
consumerProps.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "orders-consumer-group"
);

KafkaConsumer<String, String> consumer =
    new KafkaConsumer<>(consumerProps);
~~~

In practice, producers and consumers should use separate principals because their permissions differ. Do not share one credential merely for convenience.

## 11. Protecting Credentials and Rotation

Credentials are security assets. Using the right SASL mechanism is still insecure if secrets are committed to Git, printed in logs, or granted overly broad permissions.

### 11.1. Never Hardcode Secrets

Avoid:
- Putting passwords into source code.
- Committing JAAS files containing passwords.
- Writing tokens to logs.
- Passing secrets via command-line flags in CI if process arguments are recorded.
- Sharing one service account across unrelated applications.
- Using an admin credential for ordinary producers/consumers.

Prefer:
- Using a secret manager or Kafka `ConfigProvider`.
- Restricting secret read access by workload identity.
- Restricting file permissions on keytabs, keystores, and truststores.
- Masking secrets in CI/CD logs.
- Auditing secret reads and credential modifications.
- Maintaining revocation and rotation procedures when personnel or services change.

### 11.2. Rotation by Mechanism

| Mechanism | Components to rotate |
|---|---|
| `PLAIN` | Passwords on broker and client |
| `SCRAM` | SCRAM credentials in Kafka and client passwords |
| `Kerberos` | Keytab/principal keys and ticket renewals |
| `OAuthBearer` | Client secret/certificate if using client credentials; tokens refresh per expiry; signing keys/JWKS rotate at the issuer |

With OAuthBearer, distinguish client credentials from access tokens. The client secret is used to request tokens; the access token is used during SASL authentication. Do not store long-lived tokens when fresh tokens can be retrieved safely.

### 11.3. Safe Rotation Procedure

1. Identify the owner and every client using the credential.
2. Create a new credential or new principal.
3. Grant appropriately scoped ACLs.
4. Deploy clients in batches.
5. Verify authentication and API authorization.
6. Monitor login errors, reconnects, and denied requests.
7. Revoke the old credential once no clients are using it.
8. Update inventory and schedule the next rotation.

Do not revoke the old credential before confirming the new rollout is complete, except during an incident requiring immediate revocation.

## 12. Kafka Connect and Kafka Streams Using SASL

Kafka Connect workers and Kafka Streams applications are both Kafka clients. They require security configuration for every Kafka connection they initiate.

### 12.1. Kafka Connect

Workers can use `SASL_SSL`/`SCRAM`:

~~~properties
bootstrap.servers=kafka-1.example.com:9093,kafka-2.example.com:9093
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required \
  username="connect_worker" \
  password="replace-with-connect-secret";

ssl.truststore.location=/etc/kafka/secrets/connect.truststore.p12
ssl.truststore.type=PKCS12
~~~

Connectors can create their own Kafka producers/consumers or use connector-specific client overrides. Check which connectors inherit worker security configs and which require dedicated settings.

Do not place passwords into connector configs via the REST API if configs are stored in a topic accessible by many operators. Use a `ConfigProvider`/secret management mechanism supported by your Kafka Connect deployment.

### 12.2. Kafka Streams

Kafka Streams uses similar security settings:

~~~java
Properties props = new Properties();

props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "order-analytics"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "kafka-1.example.com:9093,kafka-2.example.com:9093"
);
props.put("security.protocol", "SASL_SSL");
props.put("sasl.mechanism", "SCRAM-SHA-512");
props.put(
    "sasl.jaas.config",
    "org.apache.kafka.common.security.scram.ScramLoginModule required "
        + "username=\"streams_order_analytics\" "
        + "password=\"__STREAMS_PASSWORD_FROM_SECRET_PROVIDER__\";"
);
props.put(
    "ssl.truststore.location",
    "/etc/kafka/secrets/streams.truststore.p12"
);
~~~

A Kafka Streams principal generally needs permissions on input topics, output topics, consumer group/`application.id`, internal repartition/changelog topics, and transactional IDs if exactly-once is enabled. Apply ACLs suited to your topology and version.

## 13. Connection Testing and Troubleshooting

When SASL login fails, classify the error before changing configurations.

### 13.1. Authentication Failed

Symptoms:
- `SaslAuthenticationException`.
- Authentication failed.
- Invalid username or password.
- Unsupported SASL mechanism.

Check:
1. Is `security.protocol` properly set to `SASL_SSL`?
2. Do client and listener share the same `sasl.mechanism`?
3. Does the broker listener enable that mechanism?
4. Are the username/password or credentials accurate?
5. Does the JAAS module class match the mechanism?
6. Has the SCRAM credential been created?
7. Are the Kerberos principal/keytab/ticket still valid?
8. Does the OAuth token have a valid signature, issuer, audience, and expiry?

### 13.2. SSL Handshake Failed

Symptoms:
- `SSLHandshakeException`.
- `PKIX path building failed`.
- Hostname verification failed.
- Certificate expired.

Check:
- Does the truststore contain the right CA chain?
- Does the broker certificate SAN match the advertised hostname?
- Is the certificate expired or revoked?
- Is the client using the right truststore path/type?
- Are TLS versions and ciphers compatible?

Do not switch `security.protocol` to `SASL_PLAINTEXT` to bypass certificate errors in production.

### 13.3. Authentication Succeeds but Authorization Is Denied

Symptoms:
- `TopicAuthorizationException`.
- `GroupAuthorizationException`.
- `ClusterAuthorizationException`.
- `TransactionalIdAuthorizationException`.

This usually means SASL authentication succeeded, but the principal lacks ACLs. Inspect the effective principal, topic/group/transactional ID, and denied operation.

Do not fix this by granting `All` across the entire cluster before identifying the exact resources needed.

### 13.4. Kerberos-Specific Troubleshooting

~~~bash
klist
kvno kafka/kafka-1.example.com@EXAMPLE.COM
kinit -kt /etc/security/keytabs/orders-producer.keytab orders-producer@EXAMPLE.COM
~~~

These commands check the ticket cache, request a service ticket, and log in with a keytab. Substitute principal/hostname for your environment.

Verify forward/reverse DNS, NTP clocks, KDC reachability, `krb5.conf`, keytab permissions, and each broker's service principal.

### 13.5. OAuth-Specific Troubleshooting

Check:
- Is the token endpoint reachable from the client?
- Is the JWKS endpoint reachable from the broker?
- Is the token signature using a current key?
- Do `iss` and `aud` match?
- Are `exp` and `nbf` valid?
- Is clock skew within policy?
- Is the callback handler class/version correct?
- Is the token endpoint experiencing rate limits or TLS errors?
- Which claim constructs the principal?

Do not log raw bearer tokens for debugging. Log issuer, key ID, expiry, request correlation ID, and principal after redacting sensitive values.

## 14. Testing with the Kafka CLI

Use `--command-config` to pass client security properties to Kafka CLI tools.

Example `client-scram.properties`:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required \
  username="orders_reader" \
  password="replace-with-reader-secret";
ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.type=PKCS12
~~~

`client-scram-writer.properties` uses the same TLS/mechanism but replaces username/password with the writer principal:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required \
  username="orders_writer" \
  password="replace-with-writer-secret";
ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.type=PKCS12
~~~

Consume from a topic:

~~~bash
kafka-console-consumer.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --topic orders \
  --group orders-debug \
  --from-beginning \
  --consumer.config client-scram.properties
~~~

Produce records:

~~~bash
kafka-console-producer.sh \
  --bootstrap-server kafka-1.example.com:9093 \
  --topic orders \
  --producer.config client-scram-writer.properties
~~~

`client-scram-writer.properties` must use a principal with `Write` permission on the topic; do not reuse the reader credential from the consumer example.

Do not place production credentials in test files stored in shared folders or unmanaged personal machines. Delete/revoke files and credentials once the lab is finished.

## 15. Production Hardening Checklist

| Item | Question |
|---|---|
| Listeners | Are internal and external listeners separated? |
| Protocol | Do all untrusted listeners use `SASL_SSL`? |
| Mechanisms | Are only necessary SASL mechanisms enabled? |
| Authentication | Are credentials/tokens/keytabs issued per service identity? |
| Authorization | Do ACLs follow least privilege for topics, groups, cluster, and transactional IDs? |
| TLS | Are certificates, trust chains, hostname verification, and rotation managed? |
| Secret storage | Are passwords, client secrets, and keytabs kept out of source control? |
| `PLAIN` | Is TLS enforced and is password rotation in place? |
| `SCRAM` | Are credentials provisioned, iterations tuned, and rotation planned? |
| `Kerberos` | Are KDC, DNS, NTP, principals, and keytabs monitored? |
| `OAuth` | Are token signature, issuer, audience, expiry, and JWKS refresh verified? |
| Principal mapping | Does mapping avoid collapsing distinct identities? |
| Inter-broker | Does broker-to-broker authentication work after rollout? |
| Connect/Streams | Do internal topics, consumer groups, and transactional IDs have proper ACLs? |
| Monitoring | Are authentication failures, authorization denials, and token renewal failures monitored? |
| Incident response | Are credential revocation and audit logging procedures established? |

## 16. Common Anti-Patterns

- **Using `SASL_PLAINTEXT` on production networks:** credentials/tokens can be eavesdropped.
- **Using `PLAIN` assuming passwords are encrypted:** `PLAIN` does not encrypt its payload.
- **Sharing one account across all services:** hard to audit and impossible to revoke narrowly.
- **Granting overly broad wildcard ACLs:** compromising one service threatens the entire cluster.
- **Committing JAAS files with secrets:** credentials persist in Git history.
- **Logging bearer tokens:** anyone with log access can reuse tokens until expiration.
- **Using the unsecured OAuth handler in production:** token claims are not verified by a trusted issuer.
- **Skipping audience checks:** tokens issued for another service can be wrongly accepted.
- **Sharing one keytab across all brokers:** hard to rotate and enlarges key-compromise blast radius.
- **Ignoring DNS/time sync with Kerberos:** authentication fails even when passwords/keytabs appear right.
- **Testing only authentication:** producers/consumers can still fail due to missing ACLs.
- **Changing the inter-broker protocol everywhere without a rollout plan:** brokers can lose replication/control-plane connectivity.

## 17. SASL Selection and Deployment Workflow

1. Identify the identity provider and how workload identities are issued.
2. Identify client types: Java producers/consumers, Connect, Streams, CLI, and brokers.
3. Choose the appropriate mechanism: `PLAIN`, `SCRAM`, `GSSAPI`, or `OAUTHBEARER`.
4. Design listeners and TLS requirements.
5. Provision broker credentials, SCRAM users, Kerberos principals/keytabs, or OAuth clients/providers.
6. Configure broker listeners and inter-broker authentication if needed.
7. Configure client JAAS/callback handlers and TLS trust.
8. Grant least-privilege ACLs to principals.
9. Test authentication separately from authorization.
10. Test reconnects, rotation, broker restarts, and identity provider outages.
11. Enable monitoring and audit logging.
12. Roll out per client group while keeping a rollback plan.

Do not switch authentication mechanisms across the entire cluster at once without verifying compatibility for every broker and client type.

## 18. Conclusion

SASL/PLAIN, SASL/SCRAM, Kerberos, and OAuthBearer all enable Kafka to authenticate clients using different credentials and infrastructure. PLAIN is simple but must always pair with TLS; SCRAM uses challenge-response with Kafka-managed credentials; Kerberos relies on KDCs, principals, tickets, and keytabs; OAuthBearer uses access tokens whose signatures, issuers, audiences, and lifetimes must be verified.

After authentication, Kafka still enforces authorization via principals and ACLs. Consequently, a production deployment must design listeners, TLS, SASL mechanisms, credential lifecycles, principal mapping, ACLs, and rotation processes together.

Start from your existing identity provider, select the mechanism suited to the workload, grant least-privilege permissions, test both authentication and authorization, and monitor refresh/rotation cycles. A SASL connection is only secure when credentials are protected from issuance through revocation.

## References

- Apache Kafka Security: https://kafka.apache.org/44/security/security-overview/
- Apache Kafka SASL Authentication: https://kafka.apache.org/44/security/authentication-using-sasl/
- Apache Kafka Encryption and SSL: https://kafka.apache.org/44/security/encryption-and-authentication-using-ssl/
- Apache Kafka Authorization and ACLs: https://kafka.apache.org/44/security/authorization-and-acls/
- Apache Kafka OAuthBearer API: https://kafka.apache.org/44/javadoc/org/apache/kafka/common/security/oauthbearer/package-summary.html
