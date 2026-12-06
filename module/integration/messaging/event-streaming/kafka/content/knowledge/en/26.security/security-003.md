# Keystores, Truststores, Certificates, and Hostname Verification

Kafka uses TLS to encrypt connections and authenticate endpoint identities during the handshake. To configure TLS properly, distinguish three things: a **keystore** holds the private key and certificate identity of the party presenting a certificate; a **truststore** contains the CAs or certificates that the connecting party trusts; and **hostname verification** confirms that the certificate was actually issued for the hostname the client is connecting to.

A connection can be encrypted successfully yet remain insecure if the client skips hostname verification. Conversely, a certificate can have the right SAN, yet the handshake still fails if the CA is missing from the truststore. In a Kafka cluster, you must also check the broker addresses in `advertised.listeners`, because clients connect directly to individual brokers after the initial bootstrap step.

## 1. How Does TLS Protect Kafka Connections?

TLS creates an encrypted channel between a Kafka client and a broker. During the handshake, the broker presents its certificate chain for the client to verify. If mutual TLS (mTLS) is enabled, the client also presents a certificate for the broker to verify.

~~~mermaid
sequenceDiagram
    participant C as Kafka client
    participant B as Kafka broker
    participant CA as Trusted CA

    C->>B: TLS ClientHello
    B-->>C: Server certificate chain
    C->>CA: Verify certificate chain
    C->>C: Verify SAN matches broker hostname
    alt mTLS enabled
        C->>B: Client certificate
        B->>B: Verify client certificate chain
    end
    B-->>C: TLS handshake complete
    C->>B: Kafka protocol requests over encrypted channel
~~~

TLS provides:

- **Confidentiality:** encrypts data in transit.
- **Integrity:** detects data tampering in transit.
- **Server authentication:** the client verifies the broker via its certificate.
- **Client authentication (optional):** the broker verifies the client certificate when using mTLS.

TLS does not automatically grant permission to read topics, write topics, or administer the cluster. After authentication, Kafka still requires authorization/ACLs or a suitable authorizer to control actions.

## 2. How Do Keystores and Truststores Differ?

The two stores serve opposite roles in certificate validation:

| Component | What does it contain? | What is it used for? |
|---|---|---|
| Keystore | The endpoint's own private key and certificate chain | Proves the endpoint owns the identity in the certificate |
| Truststore | Trusted CA certificates or certificates | Verifies certificates presented by a peer |

For example, when a Kafka client connects to a broker:

- The broker uses a keystore containing its private key and server certificate.
- The client uses a truststore containing the CA that signed the server certificate.
- If mTLS is enabled, the client has its own keystore containing its private key and client certificate.
- The broker needs a truststore that trusts the CA that signed the client certificate.

Never send private keys to peers. Truststores typically hold only public CAs/certificates; keystores are where private keys must be protected.

### Certificate Chain

A server certificate is often signed by an intermediate CA; that intermediate CA may be signed by a root CA. The server must present a complete certificate chain so the client can build a trust path back to a CA accepted by its truststore.

~~~text
Kafka client truststore
    └── Root CA (trusted)
          └── Intermediate CA
                └── Broker leaf certificate
                      └── Broker private key (keystore)
~~~

A leaf certificate does not necessarily include the root CA. When the intermediate certificate is missing, the client can report an error stating it cannot build a certification path even though the root CA is already in the truststore.

## 3. JKS, PKCS12, and PEM

Because Kafka runs on the JVM, you commonly encounter these formats:

| Format | Characteristics | When to use |
|---|---|---|
| JKS | Traditional Java KeyStore | Legacy Java systems or environments standardized on JKS |
| PKCS12 | Standard store format supporting private keys and certificates | Common choice for modern Java deployments |
| PEM | Certificates and private keys in Base64 text format | Fits certificate issuance pipelines using OpenSSL/Kubernetes/secret managers |

PKCS12 is generally convenient when moving certificates from OpenSSL tooling into the JVM. Specify the type explicitly so the runtime does not misguess the format:

~~~properties
ssl.keystore.type=PKCS12
ssl.truststore.type=PKCS12
~~~

Kafka supports PEM in modern versions, though the properties and how keys/certificates are provided differ from JKS/PKCS12 files. Support depends on Kafka version, Java runtime, and specific configuration; check the documentation for your exact version before switching from store files to PEM. Do not mix inline PEM configuration with PKCS12 keystore/truststore file paths.

### Two Passwords in a Keystore

For a keystore file, there are typically two settings:

- `ssl.keystore.password`: password to open the keystore.
- `ssl.key.password`: password protecting the private key entry.

These two passwords can be the same or different depending on how the store was created. A truststore has `ssl.truststore.password`; a truststore does not need a private key password because it does not hold the endpoint's private key.

Do not commit passwords or private keys to Git, Docker images, or public configuration files. Use a secret manager, Kubernetes `Secret`, or a suitable secret management mechanism; restrict key file read permissions to the user running Kafka/clients.

## 4. Hostname Verification and Subject Alternative Name (SAN)

When a client connects to `kafka-1.example.com`, the client needs to verify that the server certificate has a SAN matching that hostname. A SAN can include:

- DNS SAN: for example `DNS:kafka-1.example.com`.
- IP SAN: for example `IP:10.20.1.15` if clients connect directly by IP.

A certificate containing only a Common Name (CN) without an appropriate SAN should not be considered a reliable modern configuration. Include every required DNS name and IP endpoint in the SAN when issuing the certificate.

The Kafka Java client enables hostname verification by default via:

~~~properties
ssl.endpoint.identification.algorithm=https
~~~

Keep this setting in production. Setting it to an empty string disables hostname verification, allowing clients to accept a certificate from a valid CA that was issued for a different hostname. That is a temporary workaround, not a way to fix certificates.

### `advertised.listeners` Directly Affects SAN

Clients use the bootstrap server to fetch cluster metadata, then connect to the broker addresses advertised in `advertised.listeners`. Therefore, the certificate must match the hostname the client actually uses for each broker, not just the bootstrap hostname.

For example:

~~~properties
listeners=EXTERNAL://0.0.0.0:9094
advertised.listeners=EXTERNAL://kafka-1.example.com:9094
listener.security.protocol.map=EXTERNAL:SSL
~~~

If the bootstrap server is `kafka.example.com` but metadata returns `broker-1.internal` and the certificate only has SAN `kafka.example.com`, the client can bootstrap successfully and then fail when connecting to the broker. Ensure that:

1. Hostnames in the bootstrap server resolve properly.
2. Each broker advertises a hostname reachable from the client's network.
3. Each broker's certificate has a SAN containing its corresponding advertised hostname.
4. Load balancers/DNS do not cause the client to validate a different hostname than the one the certificate was issued for.

## 5. Configuring TLS on a Kafka Broker

A broker needs a server certificate in its keystore. If the broker requires client certificates or uses TLS with mTLS for inter-broker communication, it also needs a truststore containing the CA that signed client/broker certificates.

Example with an external TLS listener and an internal TLS listener:

~~~properties
listeners=INTERNAL://0.0.0.0:9093,EXTERNAL://0.0.0.0:9094
advertised.listeners=INTERNAL://broker-1.kafka.local:9093,EXTERNAL://kafka-1.example.com:9094
listener.security.protocol.map=INTERNAL:SSL,EXTERNAL:SSL
inter.broker.listener.name=INTERNAL

listener.name.internal.ssl.keystore.location=/etc/kafka/tls/broker-1.p12
listener.name.internal.ssl.keystore.type=PKCS12
listener.name.internal.ssl.keystore.password=__BROKER_KEYSTORE_PASSWORD__
listener.name.internal.ssl.key.password=__BROKER_KEY_PASSWORD__
listener.name.internal.ssl.truststore.location=/etc/kafka/tls/broker-truststore.p12
listener.name.internal.ssl.truststore.type=PKCS12
listener.name.internal.ssl.truststore.password=__INTERNAL_TRUSTSTORE_PASSWORD__
listener.name.internal.ssl.client.auth=required

listener.name.external.ssl.keystore.location=/etc/kafka/tls/broker-1.p12
listener.name.external.ssl.keystore.type=PKCS12
listener.name.external.ssl.keystore.password=__BROKER_KEYSTORE_PASSWORD__
listener.name.external.ssl.key.password=__BROKER_KEY_PASSWORD__
listener.name.external.ssl.truststore.location=/etc/kafka/tls/client-ca-truststore.p12
listener.name.external.ssl.truststore.type=PKCS12
listener.name.external.ssl.truststore.password=__CLIENT_CA_TRUSTSTORE_PASSWORD__
listener.name.external.ssl.client.auth=required
~~~

This illustrates listener-specific properties; replace hostnames, file paths, and secrets for your environment. Setting `ssl.client.auth=required` requires clients to present a certificate trusted by a CA in the truststore. If clients authenticate only via SASL over TLS, the listener should not mandate client certificates; use `SASL_SSL` and configure SASL separately.

Listener-specific settings follow the form `listener.name.<listener-name>.<ssl-property>`. The listener name in the prefix is lowercase. If configuring a single global set of SSL properties for all listeners, be sure the listeners share the same trust boundary and client authentication requirements; separating by listener is usually easier to control.

With multiple brokers, each broker typically has its own private key and a certificate whose SAN contains that broker's name. Do not copy the same server private key across the entire cluster without a clear architectural reason and risk-management process.

## 6. Server TLS and Mutual TLS (mTLS)

There are two common certificate authentication styles:

### One-Way TLS (Server-Auth TLS)

- The broker presents a server certificate.
- The client verifies the certificate using its truststore.
- The client does not need a keystore or client certificate.
- Used when authenticating users with SASL/PLAIN, SCRAM, Kerberos, or another mechanism over the TLS channel.

### Mutual TLS

- The broker presents a server certificate and the client verifies it.
- The client presents a client certificate and the broker verifies it against its truststore.
- The broker can extract the principal from the client certificate's distinguished name (DN).
- Kafka ACLs/authorizer still determine what the principal is allowed to do.

The broker can configure:

~~~properties
listener.name.external.ssl.client.auth=required
~~~

Common values are `none`, `requested`, and `required`:

| Value | Behavior |
|---|---|
| `none` | Broker does not request a client certificate |
| `requested` | Broker requests a certificate but can continue if the client sends none |
| `required` | Client must send a valid certificate |

When using mTLS, ensure the broker's truststore trusts the CA signing client certificates, and the client keystore contains the certificate chain and corresponding private key. If `required` is enabled while the client only has a truststore, the TLS handshake fails because the client has no identity certificate to present.

## 7. Configuring a Kafka Client to Use TLS

With server-auth TLS, the client only needs a truststore to verify the broker:

~~~properties
bootstrap.servers=kafka-1.example.com:9094,kafka-2.example.com:9094
security.protocol=SSL

ssl.truststore.location=/etc/app/tls/kafka-truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=__KAFKA_TRUSTSTORE_PASSWORD__

ssl.endpoint.identification.algorithm=https
~~~

With mTLS, add the client keystore:

~~~properties
ssl.keystore.location=/etc/app/tls/app-client.p12
ssl.keystore.type=PKCS12
ssl.keystore.password=__CLIENT_KEYSTORE_PASSWORD__
ssl.key.password=__CLIENT_KEY_PASSWORD__
~~~

The client keystore must hold the client certificate and private key. The truststore must trust the CA that signed the broker certificate. The two stores serve opposite authentication directions; do not swap a truststore for a keystore or vice versa.

### Using SASL over TLS

If authenticating applications with SCRAM, use `SASL_SSL`: TLS encrypts and authenticates the broker, while SASL authenticates the Kafka user. Example SASL section (secrets must come from a secret manager):

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-app" password="__SCRAM_PASSWORD__";

ssl.truststore.location=/etc/app/tls/kafka-truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=__KAFKA_TRUSTSTORE_PASSWORD__
ssl.endpoint.identification.algorithm=https
~~~

Do not put real usernames/passwords in committed files. If combining `SASL_SSL` with mTLS, add the client keystore according to the mTLS configuration. In that case, the certificate used for TLS client authentication and the SASL identity are two identity layers; which principal is used for ACLs depends on the authentication mechanism and broker configuration.

## 8. Configuring Spring Boot / Spring Kafka

Spring Kafka uses Kafka client properties underneath. You can configure SSL in `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - kafka-1.example.com:9094
      - kafka-2.example.com:9094
    properties:
      "[security.protocol]": SSL
      "[ssl.truststore.location]": /etc/app/tls/kafka-truststore.p12
      "[ssl.truststore.type]": PKCS12
      "[ssl.truststore.password]": __KAFKA_TRUSTSTORE_PASSWORD__
      "[ssl.endpoint.identification.algorithm]": https
~~~

For mTLS, add:

~~~yaml
spring:
  kafka:
    properties:
      "[ssl.keystore.location]": /etc/app/tls/app-client.p12
      "[ssl.keystore.type]": PKCS12
      "[ssl.keystore.password]": __CLIENT_KEYSTORE_PASSWORD__
      "[ssl.key.password]": __CLIENT_KEY_PASSWORD__
~~~

This example uses Spring Boot's property map to forward Kafka property names verbatim. Verify YAML binding and secret placeholders for your project's Spring Boot version; avoid declaring the same key twice across different profile files.

A Kafka Connect worker is also a Kafka client when accessing brokers. The worker needs TLS configured for bootstrap/internal topics; connector plugins may need separate truststores or TLS configs to connect to external databases/APIs. Connect-to-Kafka TLS and connector-to-source/destination TLS are two independent connections.

## 9. Issuing Certificates with Proper SANs

In production, use a centrally managed internal or enterprise CA. Each broker/client identity needs its own certificate, a reasonable validity period, and a revocation/rotation process. Do not use arbitrary self-signed certificates or a single broad wildcard certificate for all components when security policy requires distinct identities.

Example OpenSSL configuration file for a broker CSR:

~~~ini
[ req ]
distinguished_name = req_distinguished_name
req_extensions = v3_req
prompt = no

[ req_distinguished_name ]
CN = kafka-1.example.com

[ v3_req ]
subjectAltName = @alt_names
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth, clientAuth

[ alt_names ]
DNS.1 = kafka-1.example.com
DNS.2 = broker-1.kafka.local
IP.1 = 10.20.1.15
~~~

Generate the private key and CSR:

~~~bash
openssl req -new -newkey rsa:3072 \
  -keyout broker-1.key \
  -out broker-1.csr \
  -config broker-1.cnf
~~~

Send the CSR to the CA for signing. The CA must preserve the appropriate SANs and extensions in the issued certificate. The example above uses the same broker certificate for both TLS server and client roles in inter-broker mTLS, so both `serverAuth` and `clientAuth` are declared. If a certificate is used solely as a server identity, `serverAuth` is typically the required EKU; client certificates used for mTLS need `clientAuth`. CA policies may require additional key usages or extensions.

Once the CA issues the certificate, package it into PKCS12 (using the certificate chain provided by the CA):

~~~bash
openssl pkcs12 -export \
  -in broker-1.crt \
  -inkey broker-1.key \
  -certfile ca-chain.crt \
  -name broker-1 \
  -out broker-1.p12
~~~

The command will prompt for a password to protect the PKCS12 file and may prompt for the private key password. Protect temporary files, CSRs, and private keys throughout the process. Never send the private key to the CA; send only the CSR.

### Creating a Truststore from a CA

~~~bash
keytool -importcert \
  -alias kafka-root-ca \
  -file root-ca.crt \
  -keystore kafka-truststore.p12 \
  -storetype PKCS12
~~~

If the chain contains intermediate CAs, add the required CAs to the truststore or ensure the peer presents the full chain so the JVM can build a trust path. When importing, verify the certificate fingerprint from a trusted source; do not confirm a certificate simply because `keytool` prompts you.

## 10. Inspecting Keystores, Truststores, and SANs

### Viewing PKCS12 Contents

~~~bash
keytool -list -v \
  -keystore broker-1.p12 \
  -storetype PKCS12
~~~

Inspect the alias, entry type, certificate chain, issuer, validity dates, and Subject Alternative Names. A server keystore needs a `PrivateKeyEntry`; a CA truststore typically has trusted certificate entries.

### Inspecting a Certificate File

~~~bash
openssl x509 -in broker-1.crt -noout \
  -subject -issuer -dates -ext subjectAltName
~~~

Verify:

- The certificate is neither expired nor before its valid-from date.
- The SAN contains the DNS/IP addresses clients actually connect to.
- The issuer/chain was signed by the expected CA.
- The EKU matches the `serverAuth` or `clientAuth` role.
- The private key matches the certificate.

### Testing TLS Handshake and Hostname

~~~bash
openssl s_client \
  -connect kafka-1.example.com:9094 \
  -servername kafka-1.example.com \
  -verify_hostname kafka-1.example.com \
  -CAfile ca-chain.crt
~~~

`servername` sends SNI; `verify_hostname` checks the hostname on the certificate; `CAfile` supplies the trusted CA chain for the test. A result of `Verify return code: 0 (ok)` is a good sign for this TLS check, though you still need to test the Kafka protocol, authentication, and ACLs.

### Testing with the Kafka CLI

Create `client.properties` with the proper truststore and protocol, then run:

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server kafka-1.example.com:9094 \
  --command-config client.properties
~~~

If the command reaches the broker successfully, the TLS handshake and Kafka protocol are working for the tested endpoint. In a multi-broker cluster, continue verifying that clients can connect to all broker hostnames returned in metadata.

## 11. Common Errors and Troubleshooting

| Error/symptom | Common cause | What to check |
|---|---|---|
| `PKIX path building failed` | Client does not trust the CA or intermediate certificate is missing | Check truststore, issuer, and certificate chain |
| `No subject alternative DNS name matching` | Connected hostname is not in the SAN | Compare bootstrap/advertised hostname with SAN |
| `No name matching ... found` | SAN does not match DNS name | Reissue certificate with the right SAN |
| `Untrusted certificate` | CA is not trusted or certificate chain is invalid | Verify fingerprint, CA, and chain |
| `Keystore was tampered with, or password was incorrect` | Wrong password or corrupted store/wrong type | Check password, file path, and PKCS12/JKS type |
| `UnrecoverableKeyException` | Wrong key password or unreadable private key entry | Check `ssl.key.password` and alias |
| `bad_certificate` / handshake failure with mTLS | Missing client certificate, untrusted certificate, or wrong EKU | Check client keystore, broker truststore, and `clientAuth` |
| Bootstrap succeeds but produce/fetch fails | Broker advertised hostname differs from SAN or network cannot reach that broker | Check metadata, `advertised.listeners`, DNS, and firewall |
| `Certificate expired` / `not yet valid` | Expired certificate or clock skew | Check system time and rotation schedule |
| TLS protocol/cipher mismatch | Client and broker share no common protocol/cipher | Check JVM, `ssl.protocol`, and `ssl.enabled.protocols` |

Do not disable hostname verification to fix a SAN error. Do not import unfamiliar certificates into a truststore just to make a handshake succeed; verify the fingerprint and issuing authority first.

## 12. Certificate Rotation and Revocation

Certificates expire. Rotation requires coordinating the CA, brokers, clients, and deployment timing to avoid disruption.

A typical workflow:

1. Issue new CAs/certificates before old ones expire.
2. If changing CAs, deploy truststores containing both old and new CAs to all parties that verify peers.
3. Update broker certificates/keystores via an appropriate rolling procedure.
4. Update client certificates if using mTLS.
5. Verify handshakes, hostnames, ACL principals, and error logs on every listener.
6. Once all peers have migrated, remove the old CA from truststores.
7. Revoke old certificates according to CA policy and record an audit entry.

Do not remove the old CA from truststores before all brokers/clients are using the new certificates. If client certificates derive principals from their DN, changing the certificate or subject DN can affect mapping and ACLs; verify `ssl.principal.mapping.rules` and authorization before rotating.

Whether SSL material can be reloaded dynamically depends on Kafka version, property type, and deployment method. Unless you have verified that dynamic reload is supported and works properly, use a controlled rolling restart; do not assume modifying a keystore file on disk makes the broker automatically load the new certificate.

## 13. TLS, SASL, and ACLs Are Different Layers

| Mechanism | Question it answers |
|---|---|
| TLS | Is the connection encrypted and does the peer have a valid certificate? |
| mTLS | Does the client present an identity certificate trusted by the broker? |
| SASL | Does the client authenticate using username/password, SCRAM, Kerberos, or another SASL mechanism? |
| ACL/Authorizer | Which topics, groups, or cluster resources may the authenticated principal read/write? |

Examples:

- `SSL`: encryption and broker authentication via certificate.
- `SASL_SSL`: TLS protects transport, SASL authenticates the user.
- `SSL` with mTLS: TLS protects transport and the broker authenticates the client certificate.
- `SASL_SSL` + mTLS: uses both a client certificate and SASL identity; you must know clearly which principal the authorizer uses.

Do not treat a successful TLS handshake as proof that a client has permission to read a topic. After authentication, verify ACLs for the topics, consumer groups, transactional IDs, and cluster operations the application needs.

## 14. Production Checklist

- [ ] Each broker has an individually managed certificate and private key.
- [ ] Keystores hold the right private key and certificate chain; truststores hold verified CAs.
- [ ] Store type `JKS`/`PKCS12`/`PEM` matches configuration and Kafka version.
- [ ] Passwords are managed through a secret manager, never committed to Git.
- [ ] SANs contain every DNS/IP clients actually use to reach brokers.
- [ ] `advertised.listeners` advertises reachable hostnames matching SANs.
- [ ] Clients keep `ssl.endpoint.identification.algorithm=https`.
- [ ] Listeners clearly distinguish server-auth TLS, mTLS, and `SASL_SSL`.
- [ ] If mTLS, brokers trust the client CA and clients present valid certificates.
- [ ] Inter-broker listener has proper certificate/trust chain and network controls.
- [ ] ACLs/authorizer restrict permissions after clients authenticate.
- [ ] Certificate chain, EKU, validity, clocks, and protocols/ciphers are verified.
- [ ] Tested with `keytool`/`openssl` and Kafka CLI across all broker endpoints.
- [ ] Rotation schedule, CA overlap, rollback, and revocation procedures exist.
- [ ] Handshake failures, certificate expiry, and hostname verification errors are monitored.

A keystore proves an endpoint's identity using its private key and certificate; a truststore defines which CAs/certificates an endpoint trusts; and hostname verification binds the certificate to the broker address the client connects to. Configuring these three pieces properly, paired with TLS/mTLS or `SASL_SSL` and appropriate ACLs, protects Kafka traffic while maintaining clear authentication and authorization.
