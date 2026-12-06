# Unable to Connect Due to URI, Port, DNS, Credentials, or TLS

## 1. Diagnose by Layer, Do Not Change Configuration Randomly

When a Java producer/consumer cannot connect to ActiveMQ, errors such as **connection refused**, **timeout**, **authentication failed**, **PKIX path building failed**, or **no subject alternative names matching** can all appear under one common symptom: the application cannot send or receive messages. However, each failure belongs to a different layer. If you change the password while DNS points to the wrong host, or disable TLS verification when the certificate lacks a SAN, the incident will not be resolved properly.

Effective diagnostic order:

1. **URI and protocol**: is the client using the broker's exact scheme, hostname, port, and query options?
2. **DNS and routing**: does the hostname resolve to the expected address, and does the client host have a route to that network?
3. **TCP/listener**: is the broker bound to the right interface/port, and do firewalls, container port mappings, and security groups allow traffic?
4. **TLS identity**: does the handshake succeed; does the client trust the CA and validate the SAN/hostname; if mTLS is used, does the broker trust the client certificate?
5. **Authentication**: are the username/password or certificate identity authenticated by the broker?
6. **Authorization/destination**: does the principal have permission to connect and send/consume the target queue/address?
7. **JMS smoke test**: can a minimal program create a connection/session, send, and receive?

~~~mermaid
flowchart TD
    START["JMS client cannot connect"] --> URI{"URI/protocol/port correct?"}
    URI -->|No| FIXURI["Fix scheme, host, port, options"]
    URI -->|Yes| DNS{"DNS resolves correctly?"}
    DNS -->|No| FIXDNS["Fix DNS/search domain/hosts"]
    DNS -->|Yes| TCP{"TCP to listener succeeds?"}
    TCP -->|No| FIXTCP["Check bind, firewall, route, Docker"]
    TCP -->|Yes| TLS{"Endpoint uses TLS?"}
    TLS -->|Yes| HANDSHAKE{"TLS handshake + SAN pass?"}
    HANDSHAKE -->|No| FIXTLS["Fix CA, chain, SAN, key/trust store"]
    HANDSHAKE -->|Yes| AUTH{"Authentication passes?"}
    TLS -->|No| AUTH
    AUTH -->|No| FIXAUTH["Check user, password, auth provider"]
    AUTH -->|Yes| ACL{"Has destination permissions?"}
    ACL -->|No| FIXACL["Check role and send/consume permission"]
    ACL -->|Yes| JMS["JMS smoke test and broker metrics"]
~~~

**Principle:** change only one layer after gathering evidence that the previous layer works. Record the URI with credentials masked, hostname/IP, timestamp, client/broker versions, root cause exception, and the last successful operation. Do not put passwords or private keys into tickets or logs.

This article belongs to the **Troubleshooting** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. Its scope covers connection failures caused by **URI, port, DNS, credentials, or TLS** on ActiveMQ Classic and Artemis, focusing on triage workflow, verification commands, and standalone runnable Java/JMS examples.

## 2. Identify the Correct Broker, Protocol, and URI

An open TCP port does not mean the client is speaking the right protocol. ActiveMQ Classic and Artemis can both use TCP, yet their native wire protocols, default ports, and URL options differ.

| Broker / client | Common URI | Protocol | Common default port |
| --- | --- | --- | ---: |
| ActiveMQ Classic JMS client | tcp://host:61616 | OpenWire | 61616 |
| ActiveMQ Classic TLS transport | ssl://host:61617 or configured port | OpenWire over TLS | Not fixed |
| ActiveMQ Classic failover client | failover:(tcp://a:61616,tcp://b:61616) | OpenWire failover transport | Per endpoint |
| Artemis Core/JMS client | tcp://host:61616 | Artemis Core protocol | 61616 |
| Artemis AMQP client | amqp://host:5672 | AMQP 1.0 | 5672 |
| Artemis MQTT client | mqtt://host:1883 | MQTT | 1883 |
| Artemis STOMP client | stomp://host:61613 | STOMP | 61613 |
| Artemis TLS Core/JMS | tcp://host:61617?sslEnabled=true | Core protocol over TLS | Per acceptor |

Default ports are only a reference point. A broker can change ports, disable protocols, or bind to a different interface. **Classic and Artemis can both use 61616**, but that does not make OpenWire and Artemis Core wire-compatible. You must use the right client provider for the right broker/protocol.

### 2.1. Check the scheme and endpoint

- Classic native JMS typically uses **tcp://** or **ssl://** with the Classic client.
- Artemis Core/JMS typically uses **tcp://**; enable TLS using the appropriate Netty option, usually **sslEnabled=true**.
- An AMQP producer will not connect to an OpenWire/Core acceptor merely because both are message brokers.
- Do not pass **http://** or **https://** to a JMS ConnectionFactory unless using a gateway/protocol bridge that actually supports HTTP.
- A **localhost** URI points only to the machine/container running the client. In Docker, `localhost` inside the app container is not `localhost` of the broker container.
- A failover URI must match the provider's syntax; do not use a Classic Failover Transport URI as an Artemis Core failover configuration without verifying the client.

### 2.2. Check query options and special characters

Example URI with query options:

~~~text
tcp://broker.internal:61616?wireFormat.maxInactivityDuration=30000
~~~

Classic transport options typically use URI query syntax; Artemis Netty connector parameters typically use semicolons in the query portion. Do not copy options verbatim from one provider to the other.

If a password contains characters such as **@, :, /, ?, #, &, ;**, do not build the URI by string concatenation. Use credential configuration overloads or secret properties. If credentials must be placed in the URI for a specific provider, URL-encode each component properly and avoid logging URIs that contain secrets.

### 2.3. Verify the actual URI used by the application

With Spring Boot, check the active profile and final configuration sources: environment variables, command line, config maps, secrets, profile YAML, or external config. Values in `application.yml` can be overridden by:

- **SPRING_ARTEMIS_BROKER_URL** or the corresponding starter property.
- **SPRING_ACTIVEMQ_BROKER_URL** with a compatible Classic starter configuration.
- JVM system properties or command-line arguments.
- Another profile activated inside the container.
- A custom ConnectionFactory bean overriding auto-configuration.

Log the URI with username/password and query secrets masked, while recording **broker type, protocol, host, and port**. Do not enable logging of all properties if they contain passwords or truststore passwords.

## 3. DNS: Does the Hostname Resolve to the Right Address?

DNS failures are often mistaken for a down broker. Run checks from **the exact host or container running the JMS client**; checking from your laptop is not sufficient if the app runs in Kubernetes, a VM, or a different Docker network.

### 3.1. Windows PowerShell

~~~powershell
Resolve-DnsName broker.example.internal
nslookup broker.example.internal
Test-NetConnection broker.example.internal -Port 61616 -InformationLevel Detailed
~~~

- **Resolve-DnsName** shows the DNS records returned by the Windows resolver.
- **nslookup** helps verify the DNS server and response.
- **Test-NetConnection** checks TCP reachability to the endpoint; it does not verify TLS or JMS authentication.

If the hostname has multiple A/AAAA records, check each address and IPv4/IPv6. There are cases where DNS returns IPv6 first while the broker binds only IPv4, causing timeouts or connection refused depending on the network.

### 3.2. Linux/container

~~~bash
getent ahosts broker.example.internal
nslookup broker.example.internal
nc -vz -w 3 broker.example.internal 61616
ip route get 10.20.30.40
~~~

Replace **10.20.30.40** with the actual IP returned by DNS. **getent** uses the OS resolver/NSS; **nc -vz** only checks TCP connect; **ip route get** shows which route the kernel selects for that address.

If the image lacks **nc** or **nslookup**, you can use **getent**, **busybox nc**, or an approved debug container tool according to policy. Do not install utilities into a production image just for testing if deployment policy forbids it.

### 3.3. Docker and Kubernetes

In Docker Compose:

~~~yaml
services:
  broker:
    image: apache/activemq-artemis:latest
    ports:
      - "61616:61616"
  app:
    environment:
      BROKER_URL: tcp://broker:61616
~~~

In this example, the app container connects using **service DNS `broker:61616`**, not `localhost:61616`. The **latest** tag only illustrates syntax; production must pin the image version/digest and configure volumes/credentials explicitly.

In Kubernetes, inspect the Service and EndpointSlice from the app's namespace:

~~~bash
kubectl get svc -n messaging
kubectl get endpointslice -n messaging
kubectl get pods -n messaging -o wide
kubectl describe svc broker -n messaging
~~~

Confirm that the Service port and targetPort match the broker's acceptor port, and that EndpointSlice has ready Pod IPs. NetworkPolicy, service mesh, or DNS policy can still block traffic even when the Service exists.

**Do not hardcode Pod IPs in application configuration** if Service DNS is designed as the stable endpoint. When broker Pods change, Service DNS updates the endpoints; the client should reconnect according to an appropriate retry policy.

## 4. TCP Port and Broker Listener: Is the Port Open on the Right Interface?

Once DNS returns the right IP, verify that the broker is actually listening on that port and bound to an interface reachable from the client.

### 4.1. Check listeners on the broker

Windows:

~~~powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 61616,61617,5672 } |
    Format-Table LocalAddress, LocalPort, State, OwningProcess

$brokerPid = 1234 # Replace with OwningProcess of the listener to inspect.
Get-Process -Id $brokerPid
~~~

Linux:

~~~bash
ss -ltnp | grep -E ':(61616|61617|5672)\b'
lsof -nP -iTCP:61616 -sTCP:LISTEN
~~~

If the listener only binds **127.0.0.1:61616**, clients on other machines cannot connect directly. If it binds **0.0.0.0:61616** or the appropriate interface IP, the listener can accept network connections; firewalls and security groups may still block them.

### 4.2. Distinguish TCP errors

| Error | Common meaning | Next check |
| --- | --- | --- |
| **Connection refused** | Host is reachable, but no listener or port rejected | Broker process, acceptor, bind address, port mapping |
| **Connect timed out** | No TCP response within timeout | Firewall, route, security group, NetworkPolicy, wrong IP |
| **No route to host / Network is unreachable** | Client host has no path to the network/host | Route table, VPN, subnet, gateway |
| **UnknownHostException** | Resolver could not find hostname | DNS, search domain, typo, container resolver |
| **Connection reset** | Peer/proxy closed socket after connect or during handshake | Protocol mismatch, broker restart, TLS, proxy timeout |
| **Connection closed** | Socket closed; cause may be protocol/TLS/server policy | Broker logs at the same timestamp and client root cause |

**Connection refused is not a password error.** Authentication normally occurs only after TCP and protocol handshakes have progressed far enough. Do not reset accounts just to treat a refused error.

### 4.3. Firewalls and network path

Check both the client → broker path and middleboxes:

- Windows Defender Firewall, Linux nftables/iptables/firewalld.
- Cloud security groups, network ACLs, load balancer listeners/targets.
- Kubernetes NetworkPolicy and service mesh egress/ingress.
- VPN, route tables, NAT, port-forwarding, and Docker published ports.
- Proxy/LB idle timeouts can close long-lived idle connections; this differs from initial connection establishment failures.

Open only the required ports and source CIDRs. Never open the entire broker port range to the Internet just to "test whether it connects."


## 5. TLS: Distinguish Handshake, Trust Chain, and Hostname Errors

When TCP opens but the JMS client still fails to connect, determine whether that port requires TLS. **Plain TCP to a TLS listener** and **TLS to a plaintext listener** can both result in connection reset, unexpected packets, or handshake failures.

### 5.1. Inspect the TLS endpoint with OpenSSL

One-way TLS listener:

~~~bash
openssl s_client -connect broker.example.internal:61617 \
  -servername broker.example.internal \
  -showcerts -verify_return_error
~~~

Explicitly check CA and hostname:

~~~bash
openssl s_client -connect broker.example.internal:61617 \
  -servername broker.example.internal \
  -CAfile company-root-ca.pem \
  -verify_hostname broker.example.internal \
  -verify_return_error
~~~

For an mTLS listener, provide the client certificate and private key:

~~~bash
openssl s_client -connect broker.example.internal:61618 \
  -servername broker.example.internal \
  -CAfile company-root-ca.pem \
  -cert inventory-worker.crt \
  -key inventory-worker.key \
  -verify_hostname broker.example.internal \
  -verify_return_error
~~~

These commands verify the **TLS handshake**, not JMS username/password, send/consume permissions, or the JMS protocol. After the handshake, OpenSSL may report EOF/connection closed because it does not send Core/OpenWire/AMQP frames. Evaluate the **Verify return code**, certificate chain, and broker logs rather than expecting `s_client` to keep a JMS session open.

### 5.2. Check SAN, chain, and expiration

The server certificate must have a **Subject Alternative Name (SAN)** matching the hostname/IP used by the client:

| Client URI host | Required SAN |
| --- | --- |
| broker.example.internal | DNS:broker.example.internal |
| localhost | DNS:localhost |
| 10.20.30.40 | IP:10.20.30.40 |
| mq.service.internal | DNS:mq.service.internal |

If the client uses a load balancer DNS alias, the certificate actually presented by the TLS endpoint must include that alias. Having only a Subject CN or a certificate signed by a trusted CA is **not enough** if the SAN does not match.

Inspect certificate:

~~~bash
openssl x509 -in broker.crt -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
~~~

Verify chain:

~~~bash
openssl verify -CAfile company-root-ca.pem -untrusted intermediate-ca.pem broker.crt
~~~

If the server does not send the intermediate CA, the client may report **PKIX path building failed** or **unable to find valid certification path** even though the root CA is imported. Fix the chain presented by the broker or the trust configuration according to your PKI; do not import random certificates and do not enable trust-all.

### 5.3. Java truststore and keystore

- **Client truststore** contains the CA/trust anchor used to verify the broker certificate.
- **Client keystore** contains the client private key and certificate chain if the broker requires mTLS.
- **Broker truststore** contains the trusted CA that signs client certificates for mTLS.
- **Broker keystore** contains the server private key and certificate.

Inspect stores:

~~~bash
keytool -list -v -keystore client-truststore.p12 -storetype PKCS12
keytool -list -v -keystore client-keystore.p12 -storetype PKCS12
~~~

Confirm the truststore has a **trustedCertEntry**, the client keystore has a **PrivateKeyEntry**, the alias is correct, and the certificate is not expired. A **keystore password was incorrect** error can be caused by a wrong password, wrong store type, or a file that is not actually the keystore the application expects.

To debug in the JVM, you can enable JSSE debug logging:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

Enable this only in a lab or during a controlled incident window because the logs are very verbose. Do not attach private keys or passwords to logs.

With ActiveMQ Classic, you can inspect client SSL configuration via its dedicated factory:

~~~java
import org.apache.activemq.ActiveMQSslConnectionFactory;

ActiveMQSslConnectionFactory factory =
        new ActiveMQSslConnectionFactory(
                "ssl://broker.example.internal:61617");
factory.setTrustStore("C:/secrets/client-truststore.p12");
factory.setTrustStorePassword(System.getenv("TLS_TRUSTSTORE_PASSWORD"));
// Only add client keystore if the broker enforces mTLS.
factory.setKeyStore("C:/secrets/client-keystore.p12");
factory.setKeyStorePassword(System.getenv("TLS_KEYSTORE_PASSWORD"));
~~~

This is an example of configuring TLS material; for one-way TLS, omit the two `setKeyStore` calls. Paths and passwords must come from secret mounts or environment variables. Verify hostname verification according to the Classic client/JDK version in use; a truststore with the right CA does not automatically guarantee SAN matching is enforced.

### 5.4. Do not disable hostname verification to fix errors

| Message | Possible cause | Proper fix |
| --- | --- | --- |
| **PKIX path building failed** | Client cannot build a chain to a trust anchor | Fix CA/intermediate/truststore |
| **No subject alternative names matching** | Host in URI does not match SAN | Use valid hostname or reissue cert with correct SAN |
| **CertificateExpiredException** | Certificate expired | Rotate certificate and properly reload SSLContext |
| **bad_certificate / certificate_required** | mTLS client cert missing, wrong chain, or wrong EKU | Client keystore, clientAuth EKU, broker truststore |
| **UnrecoverableKeyException** | Cannot open private key alias | Password/key alias/store type |
| **protocol_version / handshake_failure** | No overlapping TLS protocols/ciphers or misconfiguration | Check JDK, broker, TLS versions/ciphers |

Do not use **trustAll**, a custom TrustManager that accepts all certificates, or **verifyHost=false** in production. If TLS succeeds only when hostname verification is disabled, that proves the configuration is missing endpoint identity verification, not that the certificate is valid.

## 6. Authentication: TCP and TLS Succeed, but the Account Is Rejected

Only after transport, protocol, and TLS handshakes succeed can the broker reject **authentication**. Distinguish:

- **Authentication failed**: the broker cannot verify identity (username/password, certificate principal, JAAS/LDAP/OAuth provider depending on configuration).
- **Authorization failed**: a principal exists, but lacks permission to perform the operation.
- **Destination not found**: queue/address does not exist or broker disallows auto-create; may be masked by security policy.
- **Connection limit exceeded**: user/client exceeded connection limits or resource quotas, not necessarily a wrong password.

### 6.1. Verify credentials by configuration source

With Spring Boot, check the exact profile and environment the process is running with. Example Artemis properties:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://broker.internal:61616
~~~

Credentials can be bound via environment variables **SPRING_ARTEMIS_USER** and **SPRING_ARTEMIS_PASSWORD**. Check that the environment variables are injected into the right container/pod, spelled accurately, and the secret version has been rolled out. Never print secret values to logs.

PowerShell check for presence without printing passwords:

~~~powershell
if ([string]::IsNullOrWhiteSpace($env:SPRING_ARTEMIS_USER)) {
    Write-Error "SPRING_ARTEMIS_USER is missing"
}
if ([string]::IsNullOrWhiteSpace($env:SPRING_ARTEMIS_PASSWORD)) {
    Write-Error "SPRING_ARTEMIS_PASSWORD is missing"
}
~~~

Linux:

~~~bash
test -n "$SPRING_ARTEMIS_USER" && echo "ARTEMIS_USER is set"
test -n "$SPRING_ARTEMIS_PASSWORD" && echo "ARTEMIS_PASSWORD is set"
~~~

If credentials were just rotated, check whether the app actually restarted or reloaded the secret. An old pod may still hold the previous password in memory; updating a Kubernetes Secret does not guarantee a running process automatically re-reads it.

### 6.2. Check the authentication provider on the broker

Inspect broker logs at the exact timestamp of the client exception:

- Does the user exist in the right realm/security domain?
- Which JAAS properties, LDAP, custom login module, or certificate authentication is the broker using?
- Are there multiple brokers with different user databases/realms?
- Is anonymous access or a default user configured in a misleading way?
- With mTLS, does the broker validate the certificate chain yet still require a JMS username/password?

Do not assume **successful mTLS** means the JMS user is authenticated. TLS client certificate and JMS principal can be two separate identity layers.

## 7. Authorization and Destination: Logged In, but Cannot Send/Consume

A connection can open and `Connection.start()` can succeed, yet `send` or `createConsumer` is rejected due to permissions. Try the **minimal operation** on a test queue and inspect the broker security log.

### 7.1. Commonly confused permissions

| Operation | Permission to check |
| --- | --- |
| Open connection/session | Connect/authentication policy |
| Send to queue/address | Send permission |
| Consume queue | Consume permission |
| Create dynamic queue/address | Create address/queue permission per broker policy |
| Delete queue/address | Delete permission |
| Durable subscription/topic | Permission to create/consume subscription and corresponding policy |
| Management/JMX/console | Separate administrative permissions; should not be granted to app workers |

In Artemis, authorization is typically configured by **address match and role permissions**. Classic uses security plugins/security settings per destination. Do not apply XML from one broker to the other.

### 7.2. Isolation steps

1. Record the exact principal authenticated by the broker (do not record secrets).
2. Record the full destination, including address/queue and routing type if Artemis.
3. Identify the denied operation: send, consume, create, or management.
4. Check role mappings and destination wildcard matches.
5. Grant only least-privilege permissions for the required queue/address.
6. Reconnect with the same user and retry a message with a distinct `eventId`.

If the producer can send but the consumer does not receive, do not jump to blaming the network. The consumer may lack consume permission, the queue may have no messages, a selector may not match, or messages may be in a different queue.

### 7.3. Do not use an admin account as a "temporary verification"

Using admin can make tests pass even when the app role lacks permissions. Even if you verify connectivity with an admin account, you must repeat the check using the **actual service account** and least-privilege permissions. Never leave default admin passwords in images, compose files, or repositories.

## 8. Java/JMS Smoke Test: End-to-End Verification with the Right Provider

After DNS, TCP, TLS, and credentials are verified, run a minimal program to confirm the right protocol and destination permissions. The programs below send a message to a test queue and receive it back using a selector on **probeId**. Use a dedicated queue; never run against a production business queue.

### 8.1. ActiveMQ Classic with javax.jms

Maven dependency for the Classic client:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
~~~

Java smoke test:

~~~java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.UUID;

public class ClassicJmsProbe {
    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        String queueName = System.getenv().getOrDefault(
                "PROBE_QUEUE", "diagnostics.connection.probe");

        if (user == null || password == null) {
            throw new IllegalStateException("Missing broker credentials");
        }

        ConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        Connection connection = factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(queueName);
                MessageConsumer consumer = session.createConsumer(
                        queue, "probeId IS NOT NULL");
                MessageProducer producer = session.createProducer(queue);
                try {
                    connection.start();

                    String probeId = UUID.randomUUID().toString();
                    TextMessage sent = session.createTextMessage(
                            "connection-probe");
                    sent.setStringProperty("probeId", probeId);

                    producer.send(sent);
                    session.commit();

                    Message received = consumer.receive(10_000L);
                    if (received == null
                            || !probeId.equals(
                                    received.getStringProperty("probeId"))) {
                        session.rollback();
                        throw new IllegalStateException(
                                "Probe message was not received");
                    }

                    session.commit();
                    System.out.println(
                            "PASS Classic JMS probeId=" + probeId);
                } finally {
                    producer.close();
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

### 8.2. ActiveMQ Artemis with jakarta.jms

Maven dependency:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.42.0</version>
</dependency>
~~~

Java smoke test:

~~~java
import jakarta.jms.JMSContext;
import jakarta.jms.JMSConsumer;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public class ArtemisJmsProbe {
    public static void main(String[] args) {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        String queueName = System.getenv().getOrDefault(
                "PROBE_QUEUE", "diagnostics.connection.probe");

        if (user == null || password == null) {
            throw new IllegalStateException("Missing broker credentials");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(queueName);
            JMSConsumer consumer = context.createConsumer(
                    queue, "probeId IS NOT NULL");

            try {
                String probeId = UUID.randomUUID().toString();
                TextMessage sent =
                        context.createTextMessage("connection-probe");
                sent.setStringProperty("probeId", probeId);

                context.createProducer().send(queue, sent);
                context.commit();

                var received = consumer.receive(10_000L);
                if (received == null
                        || !probeId.equals(
                                received.getStringProperty("probeId"))) {
                    context.rollback();
                    throw new IllegalStateException(
                            "Probe message was not received");
                }

                context.commit();
                System.out.println(
                        "PASS Artemis JMS probeId=" + probeId);
            } finally {
                consumer.close();
            }
        } finally {
            factory.close();
        }
    }
}
~~~

**Smoke test prerequisites:** the queue must exist or the broker must allow auto-create; the service account has both send and consume permissions; the selector property is attached properly. The transacted test sends and commits, then receives the message by `probeId` and commits the ACK. If the queue does not support auto-create, create the test queue beforehand using an authorized administration tool.


## 9. Check TLS per Provider

TLS URLs differ between Classic and Artemis. You must verify the **actual broker acceptor**, not just tweak the client URI.

### 9.1. Artemis Core acceptor

Example in the acceptors section of `broker.xml`:

~~~xml
<acceptor name="core-plain">tcp://0.0.0.0:61616?protocols=CORE</acceptor>
<acceptor name="core-tls">tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/run/secrets/broker-keystore.p12;keyStorePassword=REPLACE_FROM_SECRET;keyStoreType=PKCS12</acceptor>
~~~

This is an example illustrating acceptor structure. In production, do not put passwords directly in `broker.xml`; use a secret/credential mechanism supported by your release. An Artemis Core/JMS client requires a matching URI:

~~~text
tcp://broker.example.internal:61617?sslEnabled=true;verifyHost=true
~~~

The client must trust the broker's CA. With mTLS, the acceptor needs a truststore and must require client certificates per proper configuration, while the client needs a keystore holding its private key/certificate. The TLS handshake can succeed and the user can still be rejected by JMS authentication/authorization.

### 9.2. ActiveMQ Classic OpenWire SSL transport

A Classic broker can declare transport connectors in `activemq.xml`:

~~~xml
<transportConnector
    name="openwire"
    uri="tcp://0.0.0.0:61616"/>
<transportConnector
    name="openwire-ssl"
    uri="ssl://0.0.0.0:61617"/>
~~~

The SSL connector requires an SSL context/keystore properly configured for the broker according to the running Classic release. The Classic client uses **ssl://broker.example.internal:61617** and an appropriate truststore; for mTLS, also configure client key material via `ActiveMQSslConnectionFactory`/JSSE.

Do not connect plaintext **tcp://** to an SSL connector or **ssl://** to a plaintext connector. Both situations can manifest as reset/handshake errors rather than password errors.

### 9.3. Spring Boot: confirm properties match the starter

With the Artemis starter:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://broker.example.internal:61616
~~~

Credentials are bound via environment variables **SPRING_ARTEMIS_USER** and **SPRING_ARTEMIS_PASSWORD**.

With a compatible Classic starter:

~~~yaml
spring:
  activemq:
    broker-url: tcp://broker.example.internal:61616
~~~

Credentials are bound via environment variables **SPRING_ACTIVEMQ_USER** and **SPRING_ACTIVEMQ_PASSWORD**. These two configurations belong to **two different starters**. Do not keep both simultaneously and assume Spring picks the right broker automatically. Check dependencies, the auto-configuration report, and the actual `ConnectionFactory` bean injected into `JmsTemplate`/listeners.

If using TLS via JSSE, the truststore must be configured before the default `SSLContext` initializes, for example via JVM options:

~~~text
-Djavax.net.ssl.trustStore=/run/secrets/client-truststore.p12
-Djavax.net.ssl.trustStorePassword=FROM_SECRET
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

For Artemis, the URI can enable **sslEnabled=true** and **verifyHost=true** per provider options. With Classic, use the SSL transport and verify hostname verification according to the client/JDK version; do not assume `ssl://` alone is sufficient. If the application connects to multiple TLS destinations, consider a dedicated `SSLContext` instead of replacing the JVM-wide default truststore.

## 10. Logs and Evidence to Collect

Diagnosis is faster when client and broker logs are correlated by **exact timestamp, hostname, connection ID, and source IP**.

### 10.1. Broker-side

Collect:

- Broker startup logs: which acceptors/transports bound successfully, and on which ports.
- Authentication/authorization logs with user/principal (without passwords).
- TLS handshake/certificate errors, truststore load, and certificate expiry.
- Connection count, remote address, consumer count.
- Broker restarts, failovers, address/queue creation, and resource limits.
- Disk full, journal/storage errors, thread starvation, and paging.

Artemis typically writes logs under the instance **log/** directory; Classic typically uses log files managed by log4j configuration. Exact locations depend on the instance, container image, and deployment. In Kubernetes:

~~~bash
kubectl logs -n messaging deploy/broker --since=15m
kubectl describe pod -n messaging -l app=broker
~~~

If there are multiple replicas, select the exact pod handling the endpoint to which the client resolves. Do not inspect only a healthy pod's logs and conclude the broker received the connection.

### 10.2. Client-side

Record:

- Root cause exception and the full cause chain.
- Sanitized URI with credentials/query secrets masked.
- Broker type, JMS client artifact/version, Java version.
- DNS answer and the actual IP connected to.
- Start time, timeout, retry count, and last failure timestamp.
- TLS peer subject/issuer/SAN (do not record private keys).
- Principal and denied destination operation.

Do not record only **JMSException: Could not connect**. Capture **linkedException**, **getCause()**, and nested SSL/socket exceptions; the root cause usually lies deeper than the JMS wrapper.

### 10.3. Decision tree by common error

| Exception / symptom | First layer to check | Confirming evidence |
| --- | --- | --- |
| UnknownHostException | DNS | Resolver returns no address |
| ConnectException: refused | TCP/listener | Host reachable but port not listening/rejecting |
| SocketTimeoutException on connect | Network path | SYN unanswered within timeout |
| No route to host | Routing/firewall | Route/interface/network policy |
| SSLHandshakeException | TLS | Cause chain, OpenSSL handshake, broker TLS log |
| PKIX path building failed | Trust chain | CA/intermediate and truststore |
| No subject alternative names | Hostname identity | URL hostname vs. certificate SAN |
| AuthenticationException / invalid credentials | Authentication | Broker security log, realm/user/secret |
| Not authorized / security exception | Authorization | Role and destination permission |
| InvalidClientIDException | JMS client identity | Duplicate ClientID or disallowed by policy |
| Destination does not exist | Destination policy | Queue/address provisioning and auto-create |
| Connection limit/resource exhausted | Capacity/quota | Connection count, max connections, broker logs |

Exact exception names can vary by provider/version. Always read the **root cause** rather than mapping solely by a generic message string.

## 11. Controlled Incident Recovery Procedure

When production loses connectivity, the sequence of actions should minimize risk and preserve evidence.

### Step 1 — Determine scope

- One instance or all app clients?
- One broker or multiple brokers?
- Only one subnet/zone or the entire system?
- Did the error start only after a deploy, secret rotation, or broker restart?
- Only the TLS port, or also a plaintext test port within the management network?

If only one pod is failing, check its environment, DNS, secret mounts, image, and node networking before changing broker-wide configuration.

### Step 2 — Inspect the endpoint without making changes

1. Retrieve the secret-masked URI from runtime config.
2. Resolve DNS from the exact runtime environment.
3. Test TCP connectivity to the port.
4. Inspect broker listeners/acceptors and logs.
5. If TLS, verify chain and SAN.
6. Test authentication using an authorized service account.
7. Run a JMS probe on a diagnostics queue.

Do not restart the broker just to "retry" before determining whether the fault is on the client or server side. Restarting can lose logs, trigger a reconnect storm, and disrupt active producers/consumers.

### Step 3 — Fix the single proven cause

| Evidence | Action |
| --- | --- |
| URI has wrong protocol/port | Fix client config or broker listener to match chosen protocol |
| Wrong DNS record | Fix DNS/service/hosts in the proper environment |
| Broker binds localhost | Bind appropriate interface and restrict via firewall |
| Container port not published | Fix port mapping/Service targetPort; do not change ports randomly |
| Missing CA/intermediate | Update truststore/chain |
| SAN mismatch | Use valid endpoint or issue new certificate with matching SAN |
| Client cert not trusted | Check clientAuth, CA, and broker truststore |
| Stale secret | Properly roll out/reload credentials |
| Role missing permission | Grant least-privilege send/consume permissions |
| Connection quota full | Find connection/consumer leaks and adjust quota based on capacity |

### Step 4 — Verify after remediation

- Connect using the exact production client/provider and service account.
- Confirm the broker receives the connection from the expected IP/principal.
- Send and receive a message with a **unique probeId** on a test destination.
- Verify the message is ACKed, with no abnormal in-flight or DLQ messages.
- For TLS, run both a positive test and a negative test with a mismatched hostname.
- Verify reconnect after broker/client restart if the incident involved recovery.
- Monitor connection count, reconnect rate, and broker logs over a sufficiently long window.

### Step 5 — Document the root cause

An incident record should capture:

~~~text
Incident ID:
Start/end time:
Affected applications/pods:
Broker type/version:
JMS client artifact/version:
Protocol and sanitized URI:
DNS result:
TCP test:
TLS result (chain/SAN/client cert):
Authentication result:
Authorization/destination:
Root cause:
Corrective change:
JMS probeId:
Recovery time:
Messages pending/redelivered/DLQ:
Follow-up action:
~~~

Do not store credentials, private keys, truststore passwords, or sensitive message payloads in incident records.

## 12. Checklist to Prevent Recurring Connection Failures

| Item | Periodic check |
| --- | --- |
| URI | Scheme, host, port, protocol, and query options match provider |
| DNS | A/AAAA records, TTL, search domains, and failover endpoints |
| TCP | Listener binds proper interface, firewall/source CIDR |
| Docker/Kubernetes | Service/targetPort, endpoints, NetworkPolicy, and in-namespace DNS |
| TLS | Certificate expiry, SAN, chain, TLS protocol, and hostname verification |
| mTLS | Client cert expiry, clientAuth EKU, broker truststore, and rotation |
| Authentication | Secret rollout, realm/JAAS/LDAP health, account lockout |
| Authorization | Send/consume permissions on exact destination, least privilege |
| Capacity | Connection/consumer count, max connections, thread/disk/resource limits |
| Recovery | Reconnect policy, broker restart, and TLS context refresh tested |
| Observability | Client root cause, broker security logs, connection metrics, and alerts |
| Smoke test | Probe queue with owner, cleanup policy, and dedicated service account |

**Conclusion:** When ActiveMQ Classic or Artemis fails to connect, systematically prove **valid URI/protocol → correct DNS → reachable TCP listener → valid TLS identity → successful authentication → authorized destination → successful JMS send/receive**. Connection refused, timeout, PKIX, SAN mismatch, and invalid credentials are distinct failure classes; fixing the exact layer speeds recovery without weakening security or over-granting permissions.
