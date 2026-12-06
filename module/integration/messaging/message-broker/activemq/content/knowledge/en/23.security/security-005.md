# TLS, mTLS, Keystores, Truststores, and Server Identity Verification

## 1. Security Goals of a JMS Connection

A Java producer sends **OrderPaid** to ActiveMQ Artemis over the network. Without TLS, TCP traffic can be read or altered in transit; if the client connects to the wrong broker due to misconfigured DNS or a proxy, business data can be delivered to an untrusted endpoint. Enabling TLS is necessary but insufficient: the client must **verify the server certificate and target name**, and the broker must enforce the right **JMS destination permissions** for the authenticated connection.

Three independent questions:

1. **Encryption and integrity**: are bytes exchanged between the Java client and broker protected by TLS?
2. **Remote identity**: is the client truly talking to the broker named in the URL, presenting a certificate issued by a trusted CA? With mTLS, does the broker also verify the client certificate?
3. **Business permissions**: does the authenticated principal have permission to **send** to the queue, **consume** from the queue/topic, or create addresses/queues?

~~~mermaid
sequenceDiagram
    participant C as Java JMS client
    participant B as ActiveMQ broker
    participant PKI as CA / Trust anchor
    C->>B: TLS ClientHello (SNI if applicable)
    B-->>C: Server certificate + chain
    C->>PKI: Verify CA, validity, EKU, SAN/hostname
    Note over C: Server identity mismatch: abort handshake
    opt mTLS
        B->>C: Request client certificate
        C-->>B: Client certificate and proof of private key
        B->>B: Verify chain/clientAuth
    end
    C->>B: JMS protocol and authentication credentials
    B->>B: Authorization by address/queue/role
    B-->>C: Allow or deny JMS operation
~~~

This lesson belongs to the **Security** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. It focuses on configuring and verifying **TLS/mTLS on ActiveMQ Artemis and Classic**, properly using **keystores/truststores**, **hostname verification**, and preventing configurations that reduce TLS to encryption without identity verification.

## 2. One-Way TLS and mTLS: Who Proves Identity to Whom?

| Mechanism | Client Verifies Broker | Broker Verifies Client Certificate | Automatically Grants JMS Send/Receive Rights? |
| --- | --- | --- | --- |
| TCP without TLS | No | No | No; JMS auth may still exist, but transport is unencrypted |
| **One-way TLS** | Yes: CA chain, SAN, validity, EKU | Does not require client certificate | **No** |
| **mTLS** | Yes: server certificate and SAN | Yes: CA chain and **clientAuth** purpose | **Not automatically**; requires identity mapping and authorization |
| TLS via proxy/LB | Depends on termination and per-hop checks | Depends on proxy/backend | Still must manage broker permissions |

**One-way TLS**: the broker holds a **private key + certificate chain**; the client holds **trust anchors** to verify the broker's certificate. The client can still send **username/password** during JMS authentication, but only over a verified TLS channel.

**mTLS**: in addition to the above, the client holds a **private key + client certificate**, and the broker holds a **truststore** trusting the CA that signed the client certificate while requiring client authentication. The client proves possession of the private key during the handshake; the private key itself is never sent over TCP.

**Do not equate mTLS with JMS authorization.** Setting **needClientAuth=true** on Artemis requires a client TLS certificate, but how the subject DN/cert identity maps to a user/role depends on the broker's authentication/JAAS/security manager configuration. Still requiring JMS username/password alongside mTLS is a valid option when policy demands two layers.

## 3. Keystores, Truststores, and Private Keys: Avoid Swapping Roles

A **keystore** contains a private key and certificate/chain so an endpoint can **prove its own identity**. A **truststore** contains CA certificates or trust anchors used to **verify the remote peer**, never the remote peer's private key.

| Component | One-Way TLS | mTLS |
| --- | --- | --- |
| Broker keystore | Broker private key + server cert + chain | **Same as one-way TLS** |
| Broker truststore | Not required for client certificates | CA/trust anchors for **client certificates** |
| Client keystore | No client certificate needed | Client private key + client cert + chain |
| Client truststore | CA/trust anchors for **server certificate** | **Same as one-way TLS** |
| JMS username/password | Per broker authentication policy | Per auth policy and certificate mapping |
| Authorization role | Must be evaluated separately | Must be evaluated separately |

Common formats: **PKCS#12 (.p12/.pfx)** and **JKS (.jks)**. PKCS#12 is a convenient choice in modern Java labs when explicitly setting **keyStoreType=PKCS12** and **trustStoreType=PKCS12**; file extensions do not replace verifying the actual store type.

**Avoid doing the following:**

- Placing the **CA private key** into a broker/client runtime. The CA private key belongs strictly inside a secured certificate issuance workflow.
- Copying the broker's private key into the client truststore to "trust the broker."
- Enabling trust-all or disabling hostname verification to work around connection errors.
- Committing keystores, passwords, private keys, or real secrets to Git.
- Sharing a single client certificate across all services when separate tracking, revocation, and permissions are needed.

### Certificate Chain

~~~text
Root CA (trust anchor in client truststore)
   └── Intermediate CA (if PKI uses intermediates)
        └── Broker leaf certificate
             SAN: DNS broker.example.internal / localhost
             EKU: serverAuth
             Private key: held only by broker
~~~

The client verifies signatures up the chain to a trusted CA, validity periods, and relevant certificate constraints. In PKIs with an intermediate CA, the server normally must present the appropriate chain; missing intermediates frequently cause handshakes to fail even when the client has the root CA.

## 4. Server Identity Verification: A Valid CA Can Still Be the Wrong Broker

Example:

~~~text
JMS URL: tcp://orders-broker.example.internal:61617
Certificate issued by a trusted CA for:
    SAN = DNS:payments-broker.example.internal
~~~

The certificate carries a valid CA signature yet **does not represent orders-broker**. The client must reject it when hostname verification is properly enforced.

Things to check:

1. **Matching SAN DNS/IP** against the hostname/IP in the URL. Do not check Subject CN alone.
2. **Valid certificate chain** to an authorized trust anchor.
3. Unexpired certificate, appropriate algorithms, and key usage/EKU matching **serverAuth**.
4. **DNS aliases/load balancers/failover hostnames** must match the SAN on the certificate actually presented by the endpoint.
5. **SNI, DNS resolution, and proxy termination** align when multiple endpoints share a TLS listener.

For URL **tcp://127.0.0.1:61617**, the certificate needs **IP:127.0.0.1** in its SAN for IP literal checking. Having only **DNS:localhost** is insufficient for literal IP connections. For URL **tcp://localhost:61617**, **DNS:localhost** is required.

### Trust-All and verifyHost=false Are Dangerous

Confirming that a certificate was signed by a trusted CA **is not enough to know you are connecting to the right broker**. Without name verification, a valid certificate issued to another service under the same CA could be used to impersonate the endpoint under an appropriate attack path.

- Enable **hostname verification on the client** and prove it with negative tests.
- Never use a **TrustManager** that accepts every certificate or a **HostnameVerifier** that always returns true.
- Never use **verifyHost=false** in production.
- When seeing **PKIX path building failed**, fix the chain/truststore/CA; never disable verification.
- When seeing **No subject alternative names matching**, fix the DNS/IP URL or reissue the certificate with the right SAN.

In Artemis Netty connectors, **verifyHost=true** enforces broker name verification. Classic clients configure hostname verification differently depending on transport/version; verify actual behavior rather than assuming **ssl://** automatically checks SANs on every release.


## 5. PKI Lab: Creating a CA, Server Certificate, and Client Certificate

Practice uses **PowerShell**, **OpenSSL 1.1.1+/3.x**, and **JDK keytool**. Generated files are strictly for **local labs**; never use this CA to issue production certificates.

### 5.1. Create a Lab CA

~~~powershell
New-Item -ItemType Directory -Force ".\tls-lab" | Out-Null
Set-Location ".\tls-lab"

openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out ca.key
openssl req -x509 -new -sha256 -days 365 -key ca.key -subj "/CN=Messaging Lab CA" -out ca.crt -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
~~~

**`ca.key` is the most sensitive private key in the lab**. Never copy it into broker images or commit it to repositories. Production CAs require PKI/HSM infrastructure and dedicated issuance, rotation, and revocation processes.

### 5.2. Broker Certificate with SAN and serverAuth

~~~powershell
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out broker.key
openssl req -new -sha256 -key broker.key -subj "/CN=broker.example.internal" -out broker.csr

@'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:broker.example.internal,DNS:localhost,IP:127.0.0.1
'@ | Set-Content -Encoding ascii ".\broker.ext"

openssl x509 -req -in broker.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out broker.crt -days 30 -sha256 -extfile broker.ext
~~~

In the lab, the SAN includes both **DNS:localhost** and **IP:127.0.0.1** to test both URLs. In production, SANs should include only managed, required endpoint names; never add broad SANs out of convenience. Use separate certificates when brokers require independent identities.

### 5.3. Client Certificate for mTLS with clientAuth

~~~powershell
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out client.key
openssl req -new -sha256 -key client.key -subj "/CN=inventory-worker" -out client.csr

@'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
subjectAltName=DNS:inventory-worker
'@ | Set-Content -Encoding ascii ".\client.ext"

openssl x509 -req -in client.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out client.crt -days 30 -sha256 -extfile client.ext
~~~

The client certificate uses **clientAuth** and does not need a SAN matching the broker. **CN=inventory-worker** does not automatically create JMS roles; certificate-auth mapping/security manager configuration or combined JMS authentication is required per policy.

### 5.4. Export PKCS#12 and Create Truststores

Passwords are for lab use only; never use these example values in real environments:

~~~powershell
$env:BROKER_KEYSTORE_PASS = "lab-only-broker-pass"
$env:CLIENT_KEYSTORE_PASS = "lab-only-client-pass"
$env:TLS_TRUSTSTORE_PASS = "lab-only-trust-pass"

openssl pkcs12 -export -inkey broker.key -in broker.crt -certfile ca.crt -name broker -out broker-keystore.p12 -passout env:BROKER_KEYSTORE_PASS
openssl pkcs12 -export -inkey client.key -in client.crt -certfile ca.crt -name inventory-worker -out client-keystore.p12 -passout env:CLIENT_KEYSTORE_PASS

keytool -importcert -noprompt -alias lab-ca -file ca.crt -keystore broker-truststore.p12 -storetype PKCS12 -storepass "$env:TLS_TRUSTSTORE_PASS"
keytool -importcert -noprompt -alias lab-ca -file ca.crt -keystore client-truststore.p12 -storetype PKCS12 -storepass "$env:TLS_TRUSTSTORE_PASS"
~~~

| File | Where Used | Contents |
| --- | --- | --- |
| **broker-keystore.p12** | Broker TLS acceptor | Broker private key and server certificate chain |
| **broker-truststore.p12** | Broker when using mTLS | CAs accepted for client certificates |
| **client-keystore.p12** | Java client when using mTLS | Client private key and client cert chain |
| **client-truststore.p12** | Java client for both TLS/mTLS | CAs accepted for broker certificates |
| **ca.crt** | Verification/trust distribution | Public CA certificate |
| **ca.key**, **broker.key**, **client.key** | Secured issuance location | Private keys; never put in images/Git |

**In Docker**, keystore/truststore paths in `broker.xml` must exist **inside the broker container**. Host machine paths do not automatically become container paths. Mount secrets with minimal permissions; clients in other containers must mount their own corresponding truststores/keystores. Never place the CA private key on the broker.

### 5.5. Inspecting Certificates and Keystores

~~~powershell
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname broker.example.internal broker.crt
openssl verify -CAfile ca.crt -purpose sslserver -verify_ip 127.0.0.1 broker.crt
openssl verify -CAfile ca.crt -purpose sslclient client.crt

openssl x509 -in broker.crt -noout -text
openssl x509 -in client.crt -noout -text

keytool -list -v -keystore broker-keystore.p12 -storetype PKCS12 -storepass "$env:BROKER_KEYSTORE_PASS"
keytool -list -v -keystore client-truststore.p12 -storetype PKCS12 -storepass "$env:TLS_TRUSTSTORE_PASS"
~~~

Verification commands should succeed for matching certs. Inspect **Subject Alternative Name, Extended Key Usage, Not Before/Not After, issuer**, and confirm `broker-keystore` contains a **PrivateKeyEntry** while the truststore contains a **trustedCertEntry**.

Negative certificate test:

~~~powershell
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname wrong.example.internal broker.crt
~~~

This command must fail due to hostname mismatch. However, offline verification **does not prove the JMS client has hostname verification enabled**; run direct connection negative tests in the following sections.

### 5.6. Trust Anchors, Chains, and Revocation

A truststore containing CA public certificates helps build chains. It does not automatically guarantee Java/the provider has **CRL/OCSP** revocation checking enabled; this must be designed and verified per PKI/TLS layer.

When a client certificate is compromised:

- Revoke/replace the client certificate and private key per PKI procedures.
- If the broker trusts a CA that signed multiple clients, removing a specific user in authorization mappings may be necessary; removing the entire CA impacts every client under that CA.
- Never rotate only the JMS password if the key/certificate still retains access under cert-based auth.
- Monitor expiry and rotate ahead of time to avoid widespread outages.


## 6. Configuring One-Way TLS and mTLS on the Artemis Broker

Artemis uses **Netty acceptors** to listen for JMS/Core/AMQP connections per configuration. In **`broker.xml`**, **`sslEnabled=true`** enables TLS on an acceptor; the broker needs **`keyStorePath`**, **`keyStorePassword`**, and the right **`keyStoreType`**.

### 6.1. One-Way TLS Acceptor

The snippet below sits inside the **`acceptors`** section of an existing `broker.xml`, not as a full file:

~~~xml
<acceptor name="secure-oneway">tcp://0.0.0.0:61617?sslEnabled=true;keyStorePath=/run/secrets/mq/broker-keystore.p12;keyStorePassword=lab-only-broker-pass;keyStoreType=PKCS12</acceptor>
~~~

This uses **inline lab password values solely for illustration**; never do this in production. Use secret injection/credential stores, OS permissions, and supported mechanisms for your actual release. When receiving certificates from production PKI, replace the example paths with the broker's actual certificate files.

Meaning:

- **0.0.0.0** is the server bind address, **not the name the client uses to verify identity**.
- **61617** is the lab TLS port; choose ports per network plan, firewalls, and container port mappings.
- **sslEnabled=true** requires a TLS handshake instead of plaintext JMS protocol.
- **keyStorePath** points to the PKCS#12 file **holding the broker's private key**.
- **keyStoreType=PKCS12** specifies the store type; the password must unlock the store/key as configured.
- **needClientAuth=true** is omitted on this acceptor, so it **does not require** client certificates.

**TLS here does not replace JMS authentication.** The broker still authenticates users and enforces send/receive permissions via its security manager/JAAS/roles.

### 6.2. mTLS Acceptor

Enable client certificate requirement and a broker truststore:

~~~xml
<acceptor name="secure-mtls">tcp://0.0.0.0:61618?sslEnabled=true;keyStorePath=/run/secrets/mq/broker-keystore.p12;keyStorePassword=lab-only-broker-pass;keyStoreType=PKCS12;trustStorePath=/run/secrets/mq/broker-truststore.p12;trustStorePassword=lab-only-trust-pass;trustStoreType=PKCS12;needClientAuth=true</acceptor>
~~~

**needClientAuth=true** requires clients to present a valid certificate trusted by the broker. If a client lacks a cert or fails chain proof, the TLS connection must fail; **wantClientAuth=true** only requests a cert if available without enforcing it, so it cannot substitute for mandatory mTLS.

For client certificates with **clientAuth**, the broker truststore trusts the issuing CA and verifies the chain via the TLS stack. **The client's CN/SAN does not automatically turn into send/consume rights.** To derive the principal from the certificate in Artemis, explicit certificate DN/authentication mapping must be configured in the security subsystem; in this lab, JMS user/password is kept on top of mTLS as an explicit authentication layer.

### 6.3. Avoiding "Half-Baked" TLS Configurations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting only **sslEnabled=true** without a broker private key | Handshake cannot establish server identity | Broker keystore must contain a PrivateKeyEntry and chain |
| Client truststore holds the wrong CA | Client does not trust the server | Import the correct issuing CA/trust anchor |
| Enabling needClientAuth without configuring a broker truststore | Cannot verify clients per policy or falls back to unwanted defaults | Dedicated broker truststore containing allowed client CAs |
| Using wantClientAuth instead of needClientAuth | Clients without certs can still connect | Use needClientAuth=true when mandatory |
| Exposing both TLS and plaintext ports across the network | Apps may fall back to unencrypted paths | Restrict plaintext to authorized environments/admin paths; prefer TLS across networks |
| Baking private keys into container images | Key leakage, hard rotation | Mount secrets read-only, protect OS permissions |
| Mapping all CA-signed certs to the same admin role | One compromised client cert gets excessive power | Principal mapping and least-privilege JMS authorization |

A TLS listener can also configure **TLS protocols/cipher suites** depending on Artemis/JDK version. Prefer **TLS 1.2/1.3** and modern suites per organizational standards; never hardcode a cipher list copied from another machine, because JDKs/providers differ and can break all handshakes. Never re-enable **TLS 1.0/1.1** to fix an outdated client; upgrade the client.

### 6.4. Traffic Through a Load Balancer or Proxy

~~~text
Client ──TLS──> Proxy/LB ──TCP or TLS──> Artemis broker
~~~

If a proxy **terminates TLS**, it is the endpoint presenting the certificate verified by the client. Between proxy and broker, maintain an explicit policy: isolated trusted network or another TLS hop (encrypt and verify identity per hop for sensitive data). **mTLS on client–proxy does not automatically become mTLS on proxy–broker.** If the broker must know the client's identity, use a trusted delegation/certificate-forwarding design—never blindly trust a client-supplied header.

With multiple brokers behind an LB, certificates on **every endpoint a client might connect to directly during failover** must be valid for the hostname used in the corresponding URI. If the URL uses an LB DNS alias, the TLS-terminating endpoint must present a certificate with a valid SAN for that alias.

## 7. Java/JMS Artemis: Enabling verifyHost and Truststore Before Connecting

Example uses **JDK 17+**, **Jakarta Messaging**, and **org.apache.activemq:artemis-jakarta-client** compatible with the broker. Practice on port **61617 for one-way TLS** or **61618 for mTLS**. The client needs:

- **One-way TLS**: client truststore trusting the broker CA, **verifyHost=true**.
- **mTLS**: add client keystore and private key; broker also needs `needClientAuth=true` + broker truststore.
- **JMS authentication**: user/password if required by the broker. Certificate validation does not implicitly confirm JMS send permissions.

### 7.1. Minimal Maven

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-tls-client-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.42.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The client version illustrates the API; in production systems, select a compatible and security-supported Artemis/JDK release. Never mix ActiveMQ Classic 5.x **`javax.jms`** clients into a project importing **`jakarta.jms`**.

### 7.2. Configuring the Default JSSE SSLContext Safely

To avoid embedding **truststorePassword/keyStorePassword** directly in a loggable URI, this example sets JVM JSSE properties **before the TLS context is initialized**, then sets **useDefaultSslContext=true** on the Artemis connector. Host/port come from **BROKER_HOST/BROKER_PORT**; mTLS is enabled via **TLS_MODE=mtls**.

Create **src/main/java/SecureJmsProbe.java**:

~~~java
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class SecureJmsProbe {
    public static void main(String[] args) {
        String host = System.getenv().getOrDefault(
                "BROKER_HOST", "localhost");
        String port = System.getenv().getOrDefault(
                "BROKER_PORT", "61617");
        String mode = System.getenv().getOrDefault(
                "TLS_MODE", "tls").toLowerCase(Locale.ROOT);

        if (!mode.equals("tls") && !mode.equals("mtls")) {
            throw new IllegalArgumentException(
                    "TLS_MODE must be tls or mtls");
        }

        // Set before JSSE default SSLContext is initialized.
        System.setProperty("javax.net.ssl.trustStore",
                required("TLS_TRUSTSTORE"));
        System.setProperty("javax.net.ssl.trustStorePassword",
                required("TLS_TRUSTSTORE_PASS"));
        System.setProperty("javax.net.ssl.trustStoreType", "PKCS12");

        if (mode.equals("mtls")) {
            System.setProperty("javax.net.ssl.keyStore",
                    required("TLS_KEYSTORE"));
            System.setProperty("javax.net.ssl.keyStorePassword",
                    required("TLS_KEYSTORE_PASS"));
            System.setProperty("javax.net.ssl.keyStoreType", "PKCS12");
        }

        // Semicolon-separated Artemis Netty connector parameters.
        String url = "tcp://" + host + ":" + port
                + "?sslEnabled=true"
                + ";verifyHost=true"
                + ";useDefaultSslContext=true";

        String brokerUser = required("BROKER_USER");
        String brokerPassword = required("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext jms = factory.createContext(
                brokerUser, brokerPassword)) {
            Queue queue = jms.createQueue("lab.secure.orders");
            String eventId = "tls-probe-" + UUID.randomUUID();

            jms.createProducer().send(
                    queue, "OrderPaid:" + eventId);

            System.out.println(
                    "TLS identity verified; JMS send succeeded; eventId="
                    + eventId + ", mode=" + mode);
        }
    }

    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing environment: " + name);
    }
}
~~~

**Parameter meanings:**

- **sslEnabled=true** requires the Artemis client to perform a TLS handshake.
- **verifyHost=true** enforces server hostname/IP verification against the configured endpoint.
- **useDefaultSslContext=true** lets the Netty connector use **`SSLContext.getDefault()`**, where the JSSE properties set above supply the truststore and, for mTLS, the client keystore.
- **TLS_MODE=tls** does not set a client keystore. The one-way TLS broker acceptor must **not require a client certificate**.
- **TLS_MODE=mtls** configures the client keystore as well. The mTLS broker acceptor must enable **needClientAuth=true** and trust the client CA.

**Important note:** The JSSE default context may be cached on first use in a JVM. This example is a **separate CLI process** setting system properties before constructing the factory; in Spring Boot or long-lived JVMs, set them during startup/secret configuration before any `SSLContext` is used, or construct a dedicated `SSLContext` via appropriate client APIs. **Never mutate JSSE system properties mid-flight in a JVM running multiple JMS consumers expecting existing/new connections to update automatically.**

This demo uses JMS username/password to separate **TLS identity** from **JMS principal**. If a broker is configured for true certificate-only authentication, adjust context creation and mappings accordingly; never assume a certificate suffices when the security manager still expects credentials.

### 7.3. Testing One-Way TLS

With broker acceptor **61617** running, copy/point `client-truststore.p12` to a path readable by the Java process. In PowerShell inside the Maven project:

~~~powershell
$env:BROKER_HOST = "localhost"
$env:BROKER_PORT = "61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-jms-password>"
$env:TLS_MODE = "tls"
$env:TLS_TRUSTSTORE = "C:/lab/activemq-tls/client-truststore.p12"
$env:TLS_TRUSTSTORE_PASS = "lab-only-trust-pass"

mvn -q compile exec:java "-Dexec.mainClass=SecureJmsProbe"
~~~

These are **example** file paths: if you generated files under **tls-lab** per Section 5, use the **actual absolute path** to that file. No client keystore is needed in one-way TLS mode.

Expected outcome: the TLS handshake succeeds because **SAN contains DNS:localhost** and the client trusts the CA; then **JMS send** succeeds only if the user has send permission on `lab.secure.orders` and the queue exists or the broker allows creation. An authorization error after TLS **does not mean the TLS handshake failed**.

### 7.4. Testing mTLS

Switch to mTLS acceptor port **61618** and add client keystore and password:

~~~powershell
$env:BROKER_PORT = "61618"
$env:TLS_MODE = "mtls"
$env:TLS_KEYSTORE = "C:/lab/activemq-tls/client-keystore.p12"
$env:TLS_KEYSTORE_PASS = "lab-only-client-pass"

mvn -q compile exec:java "-Dexec.mainClass=SecureJmsProbe"
~~~

If the broker requires a client cert and trusts the right CA, mTLS can succeed. Still, **broker JMS authorization must grant the right permissions** to the principal. When testing an mTLS client missing its keystore, launch **a fresh Java process** (without retaining an old SSLContext) to ensure missing-certificate handling is genuinely tested.

### 7.5. Spring Boot JMS Follows the Same Principles

Spring Boot with Artemis can configure the TLS broker URL in application config:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: "tcp://localhost:61617?sslEnabled=true;verifyHost=true;useDefaultSslContext=true"
~~~

This example only shows the URL portion; user/password come from environment variables or secrets per Spring Boot conventions. When running in a container, **localhost** refers to that container itself, not a separate broker. The actual hostname must match the endpoint's SAN.

With Spring JMS **`@JmsListener`**, Spring manages the connection factory, yet TLS verification still belongs to the **JMS provider/JSSE**. **`@JmsListener` does not automatically enable mTLS**, and container **`isRunning()`** status does not prove TLS handshakes succeeded; verify handshake logs and broker consumer counts.


## 8. ActiveMQ Classic: SSL Transport Differs from Artemis Netty TLS

ActiveMQ Classic 5.x uses **SSL Transport** with URLs typically prefixed **`ssl://`**, whereas the Artemis example uses **`tcp://`** plus Netty option **`sslEnabled=true`**. Never swap the two URI formats or SSL attributes between brokers.

### 8.1. Classic Broker: sslContext and SSL Connector

The snippets below go **inside the `<broker>` element of an existing `activemq.xml`**, not as a standalone config file. Classic typically uses a Spring/XBean SSL context:

~~~xml
<sslContext>
    <sslContext
        keyStore="file:/run/secrets/mq/broker-keystore.p12"
        keyStorePassword="lab-only-broker-pass"
        keyStoreType="PKCS12"
        trustStore="file:/run/secrets/mq/broker-truststore.p12"
        trustStorePassword="lab-only-trust-pass"
        trustStoreType="PKCS12"/>
</sslContext>
~~~

Define the connector inside **`transportConnectors`**:

~~~xml
<transportConnector name="ssl-mtls"
    uri="ssl://0.0.0.0:61619?needClientAuth=true"/>
~~~

**Password values are for lab use only.** Paths prefixed with **`file:`** and **`sslContext`** syntax belong to Classic/XBean configuration, unlike **`keyStorePath`** in Artemis Netty URIs. Choose compatible schema/Classic versions; if an older broker cannot read the generated store type or PKCS#12 algorithm, upgrade or generate a compatible store rather than disabling TLS verification.

For one-way TLS, use an SSL connector without requiring client certificates. For mTLS, **`needClientAuth=true`** requires a client certificate trusted by the server; **`wantClientAuth`** cannot substitute for mandatory enforcement.

### 8.2. Classic Client with javax.jms

Example method snippet in a Classic 5.x project using **`ActiveMQSslConnectionFactory`** and **`javax.jms`**; uses **`try/finally`** for compatibility with the older JMS API:

~~~java
import javax.jms.Connection;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQSslConnectionFactory;

public void sendClassicTls(
        String brokerUser, String brokerPassword,
        String trustStore, String trustStorePass,
        String keyStore, String keyStorePass) throws Exception {

    ActiveMQSslConnectionFactory factory =
            new ActiveMQSslConnectionFactory(
                    "ssl://broker.example.internal:61619");
    factory.setTrustStore(trustStore);
    factory.setTrustStorePassword(trustStorePass);

    // Skip client keystore if server only requires one-way TLS.
    if (keyStore != null) {
        factory.setKeyStore(keyStore);
        factory.setKeyStorePassword(keyStorePass);
    }

    Connection connection =
            factory.createConnection(brokerUser, brokerPassword);
    try {
        connection.start();
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue("lab.secure.orders");
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.send(
                        session.createTextMessage("OrderPaid:classic-lab"));
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    } finally {
        connection.close();
    }
}
~~~

Keystore types, JSSE defaults, and endpoint verification must be verified **on your exact Classic client/JDK release**. The snippet above demonstrates truststore/keyStore setup and **does not prove hostname verification is enabled**.

### 8.3. Classic Hostname Verification Is Mandatory

Never assume from an **`ssl://`** URI that a Classic client checks SANs in every version:

1. Check the **hostname verification/endpoint identification** option for the transport in your exact release.
2. Enable that mechanism via client-supported configuration.
3. Run a negative test with a hostname **absent from the SAN** that still resolves to the broker's IP.
4. Confirm the JMS client **rejects** the connection due to identity mismatch.
5. If your client version cannot reliably verify hostnames, upgrade the client/transport or use a TLS layer with verified endpoint verification; never accept bypassing SAN checks in production.

The **broker's** SSL context proves the broker holds its private key and certificate. **Only the client** knows which hostname it intended to reach, so the broker cannot verify server hostnames on the client's behalf.

## 9. Practical Tests: TLS Handshake Differs from JMS Permissions

OpenSSL helps verify several handshake properties; afterward, verify with the **JMS client itself**. On the one-way Artemis broker port 61617:

~~~powershell
"" | openssl s_client -connect 127.0.0.1:61617 -servername localhost -CAfile ca.crt -verify_hostname localhost -verify_return_error -brief
"" | openssl s_client -connect 127.0.0.1:61617 -CAfile ca.crt -verify_ip 127.0.0.1 -verify_return_error -brief
~~~

On mTLS acceptor port 61618:

~~~powershell
"" | openssl s_client -connect 127.0.0.1:61618 -servername localhost -cert client.crt -key client.key -CAfile ca.crt -verify_hostname localhost -verify_return_error -brief
~~~

These tests only verify TLS, **not JMS authentication or authorization**. Because OpenSSL `s_client` does not speak the JMS protocol, the server may close the connection after the handshake; examine TLS verification output and broker logs. In some TLS versions, missing-client-cert errors appear later in the exchange; verify additionally with the JMS client from Section 7.

### Test Matrix to Execute

| Test | Controlled Failure Injection | Required Outcome |
| --- | --- | --- |
| Trusted CA, matching SAN | Client uses right truststore/hostname | TLS handshake succeeds |
| Untrusted CA | Truststore lacks broker's issuing CA | PKIX/unknown CA error, no JMS send |
| **Wrong SAN** | URL host differs from SAN, yet DNS still points to broker IP | **Client rejects due to hostname mismatch** |
| Expired broker cert | Use expired leaf cert in lab | TLS rejects per validation |
| No client cert to mTLS port | `TLS_MODE=tls` to 61618 | Connection must fail |
| Client cert signed by other CA | Broker does not trust that CA | Client-auth handshake fails |
| Client cert has serverAuth only | Wrong EKU for clientAuth | Rejected per validation policy |
| Valid mTLS, user cannot send | JMS role denies destination | TLS succeeds, but JMS send is denied |
| Valid TLS, wrong JMS password | Broker auth rejects user | Authentication error **after TLS** |
| Plaintext client to TLS port | SSL disabled on client | Handshake/protocol failure |

**How to run a meaningful wrong-SAN test:** in the lab, create a DNS/hosts mapping **wrong.example.internal -> 127.0.0.1**, then run Java **`SecureJmsProbe`** with **BROKER_HOST=wrong.example.internal**. DNS must resolve and TCP must reach the broker; if DNS fails to resolve, hostname verification was never tested.

~~~powershell
$env:BROKER_HOST = "wrong.example.internal"
$env:BROKER_PORT = "61617"
$env:TLS_MODE = "tls"
mvn -q compile exec:java "-Dexec.mainClass=SecureJmsProbe"
~~~

**PASS for this negative test** means the JMS client is rejected **because of SAN mismatch**, not "no message" or "hostname did not resolve." Never flip **`verifyHost=true`** to false to "fix" the test.

### Error Classification by Layer

| Symptom | Layer | Check |
| --- | --- | --- |
| Connection refused/timeout | TCP | Host/port, firewall, broker bind, Docker mapping |
| Connection closed/immediate malformed packet | Protocol | Plaintext hitting TLS port or vice versa |
| PKIX path building failed | Trust | CA, intermediate chain, truststore, default JSSE context |
| No subject alternative names matching | Identity | Host in URL vs. DNS/IP SAN |
| Certificate expired/not yet valid | PKI | Certificate rotation, clock skew on either side |
| Certificate required / bad certificate | mTLS | Client keystore, `clientAuth` EKU, broker truststore |
| Keystore password incorrect | Local file | File, type, password, PrivateKeyEntry |
| JMS user not authorized | JMS authorization | User/role/destination permissions |
| Failure after failover | Recovery | Reconnect, SSLContext cache, transaction outcome |

For deep JVM debugging, **`javax.net.debug=ssl,handshake,trustmanager`** logs handshakes; **`java.security.debug=certpath`** adds chain validation details in supported environments. Enable only in labs or temporarily under security procedures, as logs can expose sensitive metadata and generate high volume.

## 10. Certificate Rotation and Running SSLContexts

Replacing keystore/truststore files on disk **does not mean a long-lived JVM reloads them automatically**. The JSSE default `SSLContext` or a custom context may cache `KeyManager`/`TrustManager`, and JMS Connections/Sessions may hold existing TLS sessions.

~~~text
JVM SSLContext
    └── KeyManager / TrustManager from old files
         └── Existing TLS sockets
              └── JMS Connection / Session / Consumer
~~~

Spring's DMLC can reconnect automatically, yet if the `ConnectionFactory` still uses an `SSLContext` holding old key material, reconnects **can still fail after rotation**.

Recommended workflow:

1. Issue new certificates with accurate SAN/EKU and a new private key when needed.
2. If changing CAs, distribute truststores trusting **both old and new CAs** during a controlled transition window.
3. Mount new secrets on broker/client, check file permissions and certificate chains.
4. Reload or restart the **exact SSLContext/acceptor/connection factory resources** using capabilities verified for your release; never assume replacing files takes effect on its own.
5. Canary new connections: verify TLS, mTLS, hostname mismatch, and JMS send/consume.
6. Once all endpoints have migrated, remove the old trust anchor per policy; avoid trusting retired CAs indefinitely.
7. Watch consumer counts, reconnect failures, expiry dates, queue backlogs, and TLS errors.

**Never rotate CAs/keystores across all brokers and consumers simultaneously** if the deployment requires rolling restarts. Skipping a trust-overlap phase can cause a cluster-wide outage. Meanwhile, if a private key is suspected compromised, rotation may require emergency revocation, separating identities, and restricting permissions rather than waiting for expiry.


## 11. JMS Permissions and Certificate Identities Must Be Bound Correctly

A certificate issued by a trusted CA proves certain identity attributes of the connecting peer. **It does not inherently allow reading any queue.** Artemis and Classic still enforce security policies checking identities/principals and permissions for each destination.

### Three Authorization Layers

~~~text
TLS server identity:
    Client checks broker SAN + trust chain

mTLS client identity:
    Broker checks client cert + clientAuth + trust chain

JMS security identity:
    Broker resolves principal and checks roles:
      send / consume / createDurableQueue / createAddress / manage ...
~~~

In Artemis, the security manager and authentication mechanism (e.g., an appropriate JAAS module accepting certificate identities) must be **explicitly** configured if you want the certificate subject DN to determine the user/role. If JMS username/password remains enabled, you have **two identity credentials** that must be managed consistently.

Example:

| Client | Certificate Identity | Intended Role | Permissions |
| --- | --- | --- | --- |
| order-producer | CN=order-producer | order-publisher | Send to **orders.in**, no consume |
| inventory-worker | CN=inventory-worker | inventory-consumer | Consume **orders.in**, no broker management |
| audit-consumer | CN=audit-consumer | audit-reader | Consume only the Audit queue/subscription |
| broker-operator | Separately managed admin cert/identity | broker-admin | Audited admin, never used by normal workers |

This is an **illustrative role design**, not a complete XML configuration for the Artemis security manager. Actual principal/certificate DN mapping depends on release and authentication system. **Never trust a broad CA and treat every certificate signed by that CA as an admin user.**

### TLS Principal Does Not Equal Application Tenant

A client authenticated via mTLS by the broker can still send messages with an incorrect **`tenantId`** property. Do not rely on the certificate handshake to assume payload/tenant authorization is valid. Use destination permissions, separate queues/addresses when needed, and validate tenant/business domain rights in the application.

### Dedicated Certificates per Service

Each service should have its own certificate/key when independent permission management and rotation are required. Never share **`inventory-worker.p12`** across all replicas of different business systems just to save effort: if one key leaks, every service sharing it is compromised.

## 12. Operating TLS and mTLS in Clusters, Docker, and Spring JMS

### 12.1. Connection Names and Broker Identities in HA/Failover

In an Artemis/Classic cluster with multiple brokers, clients may attempt to connect to different endpoints. Every address a client connects to must be evaluated for SANs matching the configured identity:

~~~text
tcp://broker-a.internal:61617 -> cert has DNS:broker-a.internal
tcp://broker-b.internal:61617 -> cert has DNS:broker-b.internal
tcp://mq.service.internal:61617 -> TLS endpoint has DNS:mq.service.internal
~~~

If traffic terminates TLS at an LB, the client verifies the LB's certificate. If transport connects directly to individual brokers upon failover, the client must verify **that broker's** certificate rather than reusing trust from the previous endpoint. Never disable hostname verification just for HA.

Broker-to-broker connectors also need CAs/truststores, server identity verification, and mTLS per threat model; never encrypt only client-to-broker traffic while leaving replication/cluster traffic plaintext over untrusted networks.

### 12.2. Secrets and File-System Access

- Keystores holding private keys: mount **read-only**, OS permissions restricted strictly to the required user/container.
- Truststores holding CA public certs: still protect integrity, since altering a truststore changes who is trusted.
- Never bake keystores/keys into Docker images or commit passwords to Git.
- Never log passwords in URL logs or exception traces. Artemis URIs can carry SSL passwords if supplied inline; the Java example prefers JSSE properties/secrets over embedding passwords in URIs.
- In Kubernetes, use secret volumes/CSI or a secret manager per policy, paired with verified restarts/reloads.
- Protect a worker's **`client-keystore.p12`** just as carefully as any credential capable of connecting to the broker.
- Never use the lab **`TLS_TRUSTSTORE_PASS`** in production, and never leave unencrypted lab OpenSSL private keys on shared directories.

**`System.setProperty("javax.net.ssl.*")`** in the Java example has **JVM-wide** scope. An app talking to multiple TLS destinations can unintentionally impact HTTP/DB/LDAP clients if it alters the default truststore. For larger services, prefer scoped `SSLContext` instances or `ConnectionFactory` TLS settings with a clean secret lifecycle; never mutate system properties after `SSLContext` creation.

### 12.3. Protocol Security and Performance

TLS handshakes consume CPU, yet transport protection remains mandatory. Optimize with appropriate connection reuse/pooling and measure real throughput—**never disable verification**. On modern JVMs, choose TLS 1.2/1.3, policy-compliant algorithms/cipher suites, and keep JDK/broker patches current.

**Never treat STARTTLS/HTTPS as an inappropriate substitute** for JMS Core/OpenWire/AMQP TLS ports: the application protocol inside TLS must still match the corresponding client and acceptor. OpenSSL `s_client` only verifies the handshake; it cannot send JMS messages merely because TLS succeeded.

## 13. Verification Labs and Analysis Questions

### Lab A — One-Way TLS with Valid Broker Identity

Configure Artemis acceptor **61617**; use the broker keystore and Java client truststore. Run **`SecureJmsProbe`** with **`BROKER_HOST=localhost`**, **`TLS_MODE=tls`**. Confirm:

- TLS handshake returns a server certificate with matching SAN.
- Client validates the chain to the trusted CA.
- JMS send succeeds **only when** the user holds destination permissions.
- No client keystore is needed when the broker does not require mTLS.

### Lab B — Mandatory mTLS

Configure acceptor **61618** with **`needClientAuth=true`** and broker truststore containing the client cert's CA. Run Java with **`TLS_MODE=mtls`** and the right client keystore. Then run **`TLS_MODE=tls`** against the same port 61618.

**PASS**: with a valid cert, execution proceeds to JMS auth/authorization; without a cert, the connection cannot succeed.

### Lab C — Valid CA, Wrong Broker Name

Point DNS alias **`wrong.example.internal`** to the lab broker IP while the SAN only lists **`broker.example.internal, localhost, 127.0.0.1`**. Run the client with **`verifyHost=true`**. Record the hostname mismatch error; switching `verifyHost=false` is forbidden.

**Key point to explain:** a valid certificate chain **is not enough** to verify broker identity; the SAN must match the endpoint in the URL.

### Lab D — Valid TLS, Missing JMS Permissions

Use valid mTLS and a valid JMS user lacking send permission on **`lab.secure.orders`**. Demonstrate that the TLS handshake succeeds while the JMS send operation is rejected by the broker. Inspect broker security logs without printing private keys/passwords.

### Lab E — Rotating Client Certificates and Truststores Live

Generate a new certificate with EKU `clientAuth` and a different test CA. Execute a rotation plan keeping both trust anchors during the transition window, restarting/reloading the proper SSLContext/acceptor. Verify both old/new certificates during overlap and rejection after removing the old CA. Never test on production or delete keys/volumes of real data brokers.

### Lab F — Failover Must Not Disable Identity Verification

Prepare two test brokers/endpoints with distinct SANs, optionally sharing a CA. Have the client fail over when one broker goes down. Observe each TLS handshake checking the corresponding hostname—never use a single certificate with an invalid SAN merely because brokers share a cluster.

## 14. TLS/mTLS Acceptance Checklist for ActiveMQ

| Question | Required Outcome |
| --- | --- |
| Does the broker have a valid private key and certificate chain? | Broker keystore holds a PrivateKeyEntry, EKU `serverAuth` |
| Does the client trust the right broker CA? | Curated CA truststore, chain validation succeeds |
| Does the URL host match the SAN? | **Hostname verification enabled and wrong-SAN negative test fails** |
| Do literal IP connections verify correctly? | Certificate contains the matching IP SAN; not only DNS SANs |
| Does mTLS enforce client certificates? | `needClientAuth=true`; missing-cert test fails |
| Does the broker trust the right client issuing CA? | Appropriate broker truststore, client cert has `clientAuth` |
| Do certs grant JMS rights automatically? | No; principal mapping + authorization are still enforced |
| Are keystore/truststore types accurate? | PKCS12/JKS and passwords verified |
| Are TLS endpoints behind LBs/failover verified? | Cert SAN matches the actual endpoint at each hop |
| Are unwanted plaintext listeners left open? | Firewalls and config eliminate bypass paths |
| Are secrets protected? | Keys/passwords absent from Git, images, logs |
| Was rotation tested with reload or restart? | SSLContext/ConnectionFactory picks up new material with trust overlap |
| Are Classic/Artemis configs kept distinct? | Classic `ssl://` separated from Artemis `tcp://...?sslEnabled=true` |
| Tested prior to deployment? | Both positive and negative tests for TLS, mTLS, hostname, and JMS roles |

**Conclusion:** TLS is only trustworthy when the client **verifies the exact broker**, rather than merely encrypting the socket. **Keystores** hold an endpoint's own identity and private key; **truststores** hold CAs/trust anchors to verify peers; **mTLS** adds client certificate authentication but **does not create JMS permissions**. On ActiveMQ Artemis and Classic, configure the right SSL transport, enable/verify hostname checking, issue proper SANs/EKUs, keep secrets safe, and test wrong CAs, wrong SANs, and missing client certs. A secure JMS connection must **accept legitimate endpoints, reject spoofed endpoints, and permit only authorized operations**.
