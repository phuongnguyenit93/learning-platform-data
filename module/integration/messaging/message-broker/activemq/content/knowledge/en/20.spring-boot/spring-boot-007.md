# Configuring Profiles, Credentials, URLs, TLS, and Timeouts

> **Chapter:** Spring Boot  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; hands-on Java producers/consumers, acknowledgments, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Structuring Spring Boot configuration across `local`, `staging`, and `prod`, managing credentials, choosing broker URLs, configuring TLS connections, and scoping each timeout accurately. Examples use **Spring Boot 3.4.5, Java 17, Jakarta JMS, and the Artemis native client**. Differences with ActiveMQ Classic are noted separately without mixing the two client families.

## 1. Problem: one worker across three different environments

The `shipping-worker` service consumes queue `shipping.commands`. On a developer machine, Artemis runs at `127.0.0.1:61616`. In staging, the broker sits on a private network with TLS. In production, the system enforces valid certificates, dedicated accounts, controlled timeouts, and bounded retries.

Real-world mistakes:

- Production accidentally connects to `localhost` due to a default in a shared config file.
- Broker passwords are committed to Git or printed in debug logs.
- The client enables TLS, but the server certificate SAN does not match the hostname; a developer disables certificate verification as a "quick fix."
- Someone sets `spring.jms.template.receive-timeout=3s` and assumes every `@JmsListener` callback aborts after three seconds.
- A producer hits a send timeout and retries with a new ID, even though the broker already accepted the message before the response was lost.
- An application raises reconnect attempts and believes it has configured HA, despite the broker being a single node.

Distinguish **four layers**:

~~~mermaid
flowchart LR
  P["Spring profiles & configuration sources"] --> C["ConnectionFactory / Artemis native client"]
  C --> N["Netty TCP/TLS + authentication"]
  N --> B["Artemis acceptor CORE + authorization"]
  C --> J["Spring JMS template / listener container"]
  J --> W["Business logic + database"]
  B --> Q["Address / queue / redelivery"]
~~~

Profiles control **which values enter the application**; the client controls **how connections are established**; the broker controls **acceptance and authorization**; listeners control **ACK and business processing**. A property at one layer does not substitute for another layer.

## 2. Choosing the right Spring Boot starter and JMS namespace

For Artemis native JMS and Spring Boot 3.x, use the Boot-managed Artemis starter:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.5</version>
    <relativePath/>
  </parent>
  <groupId>lab</groupId>
  <artifactId>shipping-worker</artifactId>
  <version>1.0.0</version>
  <properties>
    <java.version>17</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
~~~

The Spring Boot BOM manages the corresponding Artemis JMS client version; do not arbitrarily add a different `artemis-jakarta-client` version assuming compatibility. The version shown above is illustrative and **not** a claim of being "latest"; when upgrading, test client/broker compatibility, TLS, and reconnects.

**Key distinctions:**

| Topic | Artemis native | ActiveMQ Classic |
|---|---|---|
| Spring Boot starter | `spring-boot-starter-artemis` | `spring-boot-starter-activemq` matching Boot/client version |
| Connection property group | `spring.artemis.*` | `spring.activemq.*` |
| Typical client wire protocol | Artemis **Core** | Classic **OpenWire** |
| JMS API in Boot 3 | `jakarta.jms` | Must choose a **Jakarta-compatible** Classic client; legacy Classic 5.x uses `javax.jms` |
| TLS and URL options | Artemis Netty transport options | Classic/OpenWire-specific transport options |

**Port 61616 does not determine the protocol.** An Artemis broker may expose multi-protocol acceptors, but if the code uses the Artemis native client, the acceptor must permit **CORE**. Do not swap Classic and Artemis clients merely by editing the URL.

## 3. Designing profile configuration: base, local, staging, prod

File layout:

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml
~~~

Profiles are a mechanism for selecting **configuration sources**, not a security mechanism. Separate files are still unsafe if real passwords are committed.

### 3.1. Base configuration: `application.yml`

~~~yaml
spring:
  application:
    name: shipping-worker
  artemis:
    mode: native
    user: "${ARTEMIS_USER}"
    password: "${ARTEMIS_PASSWORD}"
  jms:
    listener:
      auto-startup: true
      concurrency: 1
      max-concurrency: 3
    template:
      receive-timeout: 3s

app:
  jms:
    shipping-queue: shipping.commands
~~~

- `spring.artemis.mode=native` explicitly declares the app connects to an **external broker process**, rather than relying on an embedded server if the classpath/environment changes.
- User/password are **broker credentials** injected externally via placeholders. No defaults like `admin/admin`.
- Leave broker URL unset in the base file; each profile supplies an explicit endpoint.
- `spring.jms.listener.concurrency` and `max-concurrency` apply to Spring JMS listener containers configured via Boot or Boot's configurer; they govern consumer threads, **not** broker count or HA connections.
- `spring.jms.template.receive-timeout` affects only **synchronous receive** calls on `JmsTemplate`, not `@JmsListener` callback execution time.

### 3.2. `local` profile

`application-local.yml`:

~~~yaml
spring:
  artemis:
    broker-url: "tcp://127.0.0.1:61616"
  jms:
    listener:
      concurrency: 1
      max-concurrency: 1
~~~

Prerequisite: a local Artemis broker is listening on that endpoint. If the worker runs **inside a Docker container**, `127.0.0.1` points to the worker container itself; use the broker service's DNS name rather than loopback out of habit.

### 3.3. `staging` profile

`application-staging.yml`:

~~~yaml
spring:
  artemis:
    broker-url: "${ARTEMIS_STAGING_URL}"
  jms:
    listener:
      concurrency: 1
      max-concurrency: 2
~~~

Staging should mirror **TLS, DNS, and access permissions** from production rather than always running plaintext. `ARTEMIS_STAGING_URL` is supplied at deployment; if missing, never fall back to local.

### 3.4. `prod` profile with TLS

`application-prod.yml`:

~~~yaml
spring:
  artemis:
    broker-url: "tcp://${ARTEMIS_HOST}:${ARTEMIS_PORT:61617}?sslEnabled=true;trustStorePath=${ARTEMIS_TRUSTSTORE_PATH};trustStorePassword=${ARTEMIS_TRUSTSTORE_PASSWORD};trustStoreType=PKCS12;verifyHost=true"
  jms:
    listener:
      concurrency: 2
      max-concurrency: 6
~~~

Part-by-part breakdown:

- `ARTEMIS_HOST` must be the broker's real DNS hostname and **match a SAN** on the server certificate.
- Port **61617** is only an example **TLS acceptor** port; the actual broker must listen on the configured port.
- `sslEnabled=true` enables TLS on the Artemis Netty connector.
- `trustStorePath` and `trustStorePassword` configure client trust material, not the broker login password.
- `verifyHost=true` enforces server hostname verification; never disable it in production.
- No defaults exist for hostname/truststore/passwords; missing secrets must be treated as a deployment error.

**Security note:** a URI containing `trustStorePassword`, even when populated from an environment variable, **can still leak** in resolved URL logs, crash dumps, Actuator config, or diagnostics. Under strict security requirements, supply secrets via **native transport configuration** or an ops-managed SSL/secret mechanism rather than logging interpolated connection URIs. The URI example illustrates parameter mapping, **not** the safest secret-passing pattern for every production system.

### 3.5. Activating profiles and tracing overrides

In PowerShell for local development:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:ARTEMIS_USER = "lab"
$env:ARTEMIS_PASSWORD = "lab-broker-password"
mvn spring-boot:run
~~~

Production provides `SPRING_PROFILES_ACTIVE=prod` along with host/truststore/credential variables from a secret manager or deployment config—never development credentials.

Spring Boot merges many property sources. **Command-line arguments, environment variables, profile-specific YAML, and base YAML follow a precedence order**; typically, command-line/env values override files. For example, `SPRING_ARTEMIS_BROKER_URL` can replace the profile's value. Therefore:

1. Verify which profiles are active.
2. Verify the **final effective source** for URL/user without printing passwords.
3. Check for leftover stale environment variables in the deployment.
4. Never activate `local` and `prod` together unless override rules are explicit and tested.

`ARTEMIS_USER` is a **custom variable name** resolved via Spring placeholders; `SPRING_ARTEMIS_USER` uses relaxed binding directly into `spring.artemis.user`. If both exist, understand actual precedence rather than reading one YAML file and assuming what the app uses.

## 4. URLs, transport, and authentication: diagnose bottom-up

A connection traverses these layers:

~~~text
Spring Boot ConnectionFactory
          |
          v
DNS / TCP socket / firewall / container networking
          |
          v
TLS handshake & broker certificate validation (if enabled)
          |
          v
Artemis acceptor permitting CORE protocol
          |
          v
Broker authentication (user/password)
          |
          v
Broker authorization (send/consume/create queue...)
          |
          v
Address/queue routing
~~~

| Symptom | Which layer to inspect first? |
|---|---|
| `Connection refused` | Listener port, Docker/Kubernetes mapping, firewall |
| DNS fails to resolve | Hostname/service discovery, DNS search domain |
| TLS handshake failed | Certificates, CA, truststore, TLS version/ciphers |
| Hostname mismatch | Certificate SAN vs. URL host |
| TCP connects but protocol handshake fails | Does acceptor enable `CORE`? Does client match Artemis? |
| Authentication failed | `spring.artemis.user/password` and broker user store |
| Authorization denied | Roles and `security-setting` on the right address/queue |
| Listener connects yet queue appears empty | Routing, destination, selector, scheduled/expiry; do not rush to tweak timeouts |

**Never fix TLS errors by raising receive timeouts**, and never fix authorization errors by granting global admin rights.

### 4.1. Broker credentials vs. TLS secrets

| Secret/resource | Function |
|---|---|
| `ARTEMIS_USER` / `ARTEMIS_PASSWORD` | Broker login identity |
| Client truststore | Trusts server CA/certificate to authenticate the broker |
| Truststore password | Unlocks the truststore if required by format/config |
| Broker keystore | Server certificate + private key presented for TLS |
| Client keystore (mTLS) | Client certificate + private key presented by the client |
| Broker roles | `send`, `consume`, `browse`, and destination creation permissions |

TLS secures transport and authenticates the server; broker authentication/authorization remains a separate layer. **A successful TLS handshake does not imply the user has `consume` permission.**

### 4.2. Least-privilege permissions on the broker

XML snippet inside `<security-settings>` of Artemis `broker.xml` once roles are defined:

~~~xml
<security-setting match="shipping.#">
    <permission type="send" roles="shipping-producer"/>
    <permission type="consume" roles="shipping-consumer"/>
</security-setting>
~~~

If a service only consumes, grant `consume`; if it both publishes and consumes, grant the needed roles. Merge with existing rules without creating conflicting overlaps. Never share a broker administrator account across all services.

## 5. Broker-side and client-side TLS must align

### 5.1. Artemis CORE acceptor with TLS

Inside the **existing** `<acceptors>` section of Artemis `broker.xml`, an example dedicated acceptor:

~~~xml
<!-- Structural example: DO NOT leave REPLACE_ME in production. -->
<acceptor name="core-tls">
    tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/run/secrets/broker.p12;keyStorePassword=REPLACE_ME;keyStoreType=PKCS12;needClientAuth=false
</acceptor>
~~~

- `protocols=CORE`: the Artemis JMS native client uses the Core wire protocol.
- `sslEnabled=true`: enables TLS on the acceptor.
- `keyStorePath`: holds the server's private key and certificate.
- `needClientAuth=false`: **server-authenticated TLS**, where clients do not have to present client certs; the broker still enforces user/password per auth settings.
- `0.0.0.0`: binds the listener across broker interfaces. Protect it with firewalls/network policies; **never expose this port directly to the public Internet**.

This XML is illustrative; production passwords must use the secret/password-masking features of your broker version rather than storing plaintext in the repo. For mTLS, the broker enables client cert verification with an appropriate truststore, and the client supplies a keystore/certificate. **Do not call server-auth TLS "mTLS."**

### 5.2. Verifying SANs and truststores

Suppose the URL is `tcp://mq.internal.example:61617` and the certificate contains DNS SAN `mq.internal.example`: hostname verification can succeed.

If the URL uses IP `10.10.4.8` while the certificate only lists DNS SAN `mq.internal.example`, hostname verification **may fail** even when the CA is trusted. Fix the URL/DNS or issue a certificate with the proper SAN—**never** disable `verifyHost`.

Never use `trustAll=true`, `verifyHost=false`, "accept all certificates," or an empty/no-op truststore in production. During certificate rotation, plan a **trust overlap window**, test in staging, and prepare ConnectionFactory restarts/reloads if clients do not hot-reload truststores.

### 5.3. Never log URLs containing secrets

On app startup, you can safely log:

~~~text
profile=prod brokerHost=mq.internal.example brokerPort=61617
tlsEnabled=true jmsListenerContainers=1
~~~

Never log:

~~~text
spring.artemis.broker-url=<full URL with trustStorePassword>
spring.artemis.password=<secret>
~~~

Restrict access to `/actuator/env`, `/actuator/configprops`, and debug logs; enforce sanitization, authentication, and authorization. Avoid passing real passwords via command-line arguments when a secret manager is available, as CLI args can surface in process listings, shell history, or telemetry.

## 6. Timeouts: one word, many distinct boundaries

The table below is the most important operational reference:

| Deadline/mechanism | API or property | What does it bound? | What does it NOT bound? |
|---|---|---|---|
| **TCP connect / TLS handshake** | Artemis Netty transport-specific options | Socket setup and TLS at transport layer | JMS message processing duration |
| **Broker call timeout** | `ActiveMQConnectionFactory.setCallTimeout(...)` | Waiting for responses on certain synchronous client/provider calls | Does not prove consumer finished processing |
| **Connection liveness** | `clientFailureCheckPeriod`, `connectionTTL`, and broker policy | Detecting dead connections | How long business callbacks take |
| **Native reconnect** | `retryInterval`, `reconnectAttempts` | Interval/attempts for client recovery | Does not create broker HA |
| **Spring JMS listener receive polling** | `DefaultJmsListenerContainerFactory.setReceiveTimeout(...)` | Wait time for one internal container receive cycle | Does not kill an active business callback |
| **Spring JMS listener recovery** | `setRecoveryInterval(...)` | Interval at which Spring retries listener recovery on error | Does not fix wrong passwords/protocols |
| **JmsTemplate sync receive** | `spring.jms.template.receive-timeout` | How long `JmsTemplate.receive(...)` waits for a message | Does not apply to `@JmsListener` |
| **Message TTL** | JMS time-to-live / broker expiry | Message lifetime | Not a producer send timeout |
| **HTTP/DB timeouts** | HTTP client, JDBC driver, DB transaction | Business/downstream call deadlines | Does not settle JMS ACK without error handling |

### 6.1. Two common timeout configuration mistakes

**Mistake A — thinking 3 seconds caps listener execution.** `spring.jms.template.receive-timeout: 3s` applies only to `JmsTemplate.receive`. If `@JmsListener` makes an HTTP call taking 90 seconds without an HTTP client deadline, the callback still hangs; configure HTTP/DB timeouts and exception/rollback handling.

**Mistake B — treating a send timeout as proof the message never reached the broker.** If the broker received/committed the message but the reply was lost on the network, the client can throw a timeout. A producer retry may send a duplicate. Use a **stable `eventId`, transactional outbox when writing to DB, and idempotent consumers** to handle uncertain outcomes.

### 6.2. Recovery is not HA

`setRetryInterval(2_000)` and `setReconnectAttempts(10)` let the client retry; if the broker is a single failed node, those settings create no standby server. Broker HA requires clustering/backup/replication or shared-store topology, plus client knowledge of the failover endpoints.

Similarly, `connectionTTL` and `clientFailureCheckPeriod` are not business transaction timeouts. Setting TTL too low causes false disconnects during GC pauses or network jitter; tune against real latency and failover tests rather than cutting them blindly to a few hundred milliseconds.

## 7. Two ways to configure an Artemis ConnectionFactory

### 7.1. Option A — Spring Boot auto-configuration

When only URL, user, password, and listener/template properties are needed, use `spring.artemis.*` + `spring.jms.*` per profile as in section 3. This is the simplest option and avoids losing default customizations by overriding beans prematurely.

Spring Boot provides the necessary JMS beans whenever classpath and configuration conditions are met. Whether `spring.jms.listener.concurrency` and `max-concurrency` apply depends on the Boot-created listener container or Boot configurer.

### 7.2. Option B — native ConnectionFactory for call timeout/retry

If you need **Artemis-specific** APIs, declare an explicit bean backed by application-owned properties:

~~~yaml
app:
  artemis-client:
    url: "${ARTEMIS_BROKER_URL}"
    user: "${ARTEMIS_USER}"
    password: "${ARTEMIS_PASSWORD}"
~~~

~~~java
package lab.shipping;

import jakarta.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ArtemisNativeClientConfig {

    @Bean
    public ConnectionFactory connectionFactory(
            @Value("${app.artemis-client.url}") String url,
            @Value("${app.artemis-client.user}") String user,
            @Value("${app.artemis-client.password}") String password) {

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url, user, password);

        factory.setCallTimeout(15_000L);
        factory.setRetryInterval(2_000L);
        factory.setReconnectAttempts(10);
        return factory;
    }
}
~~~

**Do not ambiguously mix both strategies.** Once you declare a `ConnectionFactory` bean, Boot auto-configuration may back off, meaning `spring.artemis.broker-url/user/password` **do not automatically apply to your custom bean**. With Option B, `app.artemis-client.*` feeds the factory. Verify caching/pooling and lifecycle when replacing the default bean.

`setCallTimeout` is an **Artemis client** timeout, not a JMS-standard timeout and not a business processing deadline. `setReconnectAttempts(10)` is a client policy and does not guarantee failover to another broker. Idempotency on retry remains mandatory after timeouts.

**Do not skip TLS in Option B:** `url` still needs valid SSL/truststore options or secure native `TransportConfiguration` setup. When truststore passwords cannot appear in URLs or logs, supply them via an appropriate secret-aware transport configuration.

## 8. Listeners: enabling transactions and setting recovery timeouts explicitly

Add `@EnableJms` and a Spring JMS listener factory bean. To **retain listener properties from Spring Boot profiles**, apply `DefaultJmsListenerContainerFactoryConfigurer` first, then override specific settings:

~~~java
package lab.shipping;

import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
public class JmsListenerConfig {

    @Bean
    public DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            DefaultJmsListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setSessionTransacted(true);
        factory.setRecoveryInterval(5_000L);
        factory.setReceiveTimeout(1_000L);
        return factory;
    }
}
~~~

**Read each option accurately:**

- `setSessionTransacted(true)`: when the listener succeeds, the container commits the JMS transaction; qualifying errors trigger rollback/redelivery per provider/broker policy.
- `setRecoveryInterval(5000L)`: Spring's listener recovery interval; does not apply to producer calls.
- `setReceiveTimeout(1000L)`: the container's internal receive wait; does not abort a business handler after 1 second.
- `configurer.configure(...)`: preserves Boot defaults, including profile concurrency; setters called **after** the configurer override individual settings.
- To vary recovery/receive intervals by profile, replace hard-coded numbers with strongly typed, unit-explicit `app.jms.*` properties.

Spring Boot application:

~~~java
package lab.shipping;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jms.annotation.EnableJms;

@SpringBootApplication
@EnableJms
public class ShippingApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShippingApplication.class, args);
    }
}
~~~

Example listener:

~~~java
package lab.shipping;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingListener {

    @JmsListener(
        destination = "${app.jms.shipping-queue}",
        containerFactory = "jmsListenerContainerFactory")
    public void onMessage(String orderId) {
        if (orderId.startsWith("FAIL:")) {
            throw new IllegalStateException("Simulated business failure");
        }
        // Demo does not write to DB. Production needs idempotency + DB commit.
        System.out.println("BUSINESS_SIMULATED orderId=" + orderId);
    }
}
~~~

If code **catches exceptions and returns normally**, the container may **commit the JMS ACK even though business work failed**. Never swallow errors just to reduce log noise. With a real DB, commit business changes before JMS ACK; crashes between the two commits can cause redelivery, so consumers must deduplicate by `eventId`.

## 9. Spring JMS producer and differences between send, receive, and TTL

Using `JmsTemplate` for the producer:

~~~java
package lab.shipping;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShippingPublisher {

    private final JmsTemplate template;
    private final String queue;

    public ShippingPublisher(JmsTemplate template,
            @Value("${app.jms.shipping-queue}") String queue) {
        this.template = template;
        this.queue = queue;
    }

    public void publish(String eventId, String orderId) {
        template.convertAndSend(queue, orderId, message -> {
            message.setStringProperty("eventId", eventId);
            return message;
        });
    }
}
~~~

`convertAndSend` returning does not mean the consumer has finished processing. It is a **producer milestone** governed by provider/client semantics. If a timeout strikes right as the broker returns its response, the outcome may be uncertain; preserve a stable `eventId` for retries and deduplication.

`spring.jms.template.receive-timeout` applies only to calling `template.receive(queue)` and related synchronous receive methods; **it is not a timeout on `template.convertAndSend`**. Setting JMS time-to-live (TTL) on a message governs **message expiration**, not network connections, consumer duration, or producer call timeouts.

## 10. Testing and fault injection by profile

### 10.1. Local smoke test

With an Artemis broker running, queue `shipping.commands` provisioned, and an authorized user, run:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:ARTEMIS_USER = "lab"
$env:ARTEMIS_PASSWORD = "lab-password"
mvn spring-boot:run
~~~

Observe:

- Spring Boot confirms the active profile is `local`.
- The listener container starts and connects to the right broker.
- Broker management shows a consumer attached to the right queue.
- When calling `ShippingPublisher.publish(eventId, orderId)` from an authorized endpoint/test harness, the message enters the queue; the listener processes it and commits JMS on success.
- With a payload starting with `FAIL:`, the listener throws; observe redelivery/DLQ per broker policy. Never inject poison test messages into production queues.

### 10.2. Testing TLS before production

In staging, supply the TLS URI/truststore via your secret provider and verify independently:

1. Correct host and acceptor port, no cross-namespace loopback.
2. Acceptor supports Core and has TLS enabled.
3. Certificate chain is trusted by the truststore, and SAN matches DNS name.
4. Broker login succeeds.
5. `send`/`consume` permissions match the address.
6. On broker restart, the listener recovers per policy; redeliveries cause no duplicate business effects.

### 10.3. Diagnostic matrix

| Test | Expected result / classification |
|---|---|
| Missing `ARTEMIS_HOST` in prod | Property fails to form a valid URL; no fallback to local |
| Misused `localhost` inside container | TCP/DNS connection failure; fix service discovery |
| Acceptor allows only AMQP/OpenWire | Artemis native Core client protocol mismatch |
| Broker TLS, client plaintext | TLS/transport handshake error |
| Truststore lacks CA | Certificate chain validation fails |
| URL host differs from SAN | Hostname verification fails |
| Wrong broker user/password | Authentication failed |
| Valid user lacking `consume` role | Authorization denied |
| Missing queue/wrong route | Listener fails to receive or errors per broker policy |
| `spring.jms.template.receive-timeout` lowered 3s → 1s | Alters only synchronous receive wait time |
| `setCallTimeout` smaller than broker latency | Can throw timeout with uncertain send outcome |
| Broker disconnects and returns | Verify client reconnect, Spring listener recovery, redelivery |
| Downstream HTTP hangs | Requires HTTP-specific deadline; listener receive-timeout cannot fix it |

Never resolve **TLS handshake failures** by raising `receiveTimeout`. Never resolve **authentication failures** by lowering connection TTL. Never avoid duplicate messages by banning all retries.

## 11. Configuration comparison when using ActiveMQ Classic

For an application built with an **ActiveMQ Classic client** compatible with your Spring Boot version, the property namespace differs from Artemis:

~~~yaml
# For applications using the Classic starter/client;
# DO NOT merge into the main example's Artemis native config.
spring:
  activemq:
    broker-url: "tcp://classic-broker.internal:61616"
    user: "${CLASSIC_USER}"
    password: "${CLASSIC_PASSWORD}"
~~~

Differences to verify:

- The appropriate starter is `spring-boot-starter-activemq`, not the Artemis starter.
- Classic's OpenWire transport and Artemis's Core transport differ; a `tcp://` URL does not prove compatibility.
- Legacy Classic used `javax.jms`; Spring Boot 3 uses `jakarta.jms`. Pick a compatible client rather than arbitrarily rewriting packages/imports.
- Classic TLS URLs/options, reconnects, sync/async sends, prefetch, and redelivery policies have distinct names and mechanics. **Do not copy `sslEnabled`/`trustStorePath` from an Artemis URL into Classic assuming it works.**
- Shared Spring JMS APIs like `JmsTemplate` and listener containers work similarly; vendor-specific settings must match the chosen provider.

If an Artemis broker exposes an OpenWire-compatible acceptor to a Classic client, that application still uses **Classic client configuration**, never switching to `spring.artemis.*` merely because the broker is Artemis.

## 12. Subtle configuration pitfalls

### 12.1. Default passwords or wrong production endpoints

~~~yaml
# SHOULD NOT be usable defaults in production:
spring:
  artemis:
    broker-url: "tcp://localhost:61616"
    user: admin
    password: admin
~~~

Replace with explicit profiles and required variables. Never treat `application-prod.yml` as a secret store; it is usually baked into Git/JARs.

### 12.2. Disabling TLS validation

Options like `trustAll=true`, `verifyHost=false`, or skipping certificate checks may make connections "succeed" while stripping server identity verification. In production, fix the CA chain, SAN, or hostname.

### 12.3. Using one timeout variable for everything

- `JmsTemplate`'s `receive-timeout` does not bound listener callbacks.
- Spring JMS recovery interval is not the Artemis client's `reconnectAttempts`.
- Call timeout is not message TTL.
- Connection TTL is not a DB/HTTP deadline.
- TCP connect timeout does not determine business transaction status.

### 12.4. Increasing concurrency when the bottleneck is a hot group

If messages sharing a `JMSXGroupID` are pinned to a single owner to preserve ordering, raising `spring.jms.listener.max-concurrency` will not parallelize that group. If the bottleneck is the DB connection pool, adding listeners can even degrade stability.

### 12.5. Defining a custom ConnectionFactory while expecting Boot binding

Once a `@Bean ConnectionFactory` is manually declared, do not assume Boot applies `spring.artemis.broker-url` to it. Identify **the exact properties read by the custom bean** and test the effective configuration.

### 12.6. Application ready while listeners are unhealthy

A started Spring `ApplicationContext` or OK HTTP health check does not guarantee listeners are connected to the broker and processing messages. For JMS-dependent systems, monitor consumer counts, oldest message age, redelivery, and explicit health/recovery policies.

## 13. Safe deployment runbook

**Step 1 — inspect configuration sources.** Verify active profiles, environment variables, and mounted configs. Log only redacted profile/host names; never print passwords, URLs containing secrets, or truststore contents.

**Step 2 — verify broker endpoint.** DNS, service name, port, CORE acceptor protocol, firewalls, network policies, and container namespaces.

**Step 3 — verify TLS.** Truststore, SANs, CA chain, certificate expiration, server-auth vs. mTLS, TLS versions/ciphers. Never disable hostname verification.

**Step 4 — verify credentials/RBAC.** Dedicated per-service user/password, send/consume roles, secret rotation, and auth failure counts.

**Step 5 — reconcile every timeout.** Document value, unit, owner, target operation, and expected recovery. Avoid unmonitored infinite waits.

**Step 6 — test disconnections.** Broker restarts, network loss, send/commit timeouts, consumer crashes, and slow downstream calls. Verify producer uncertain-outcome handling, redelivery, and business idempotency.

**Step 7 — validate observability.** Monitor connection/listener consumer counts, queue age, enqueue/dequeue rates, redeliveries, DLQs, TLS/auth failures, and p95/p99 processing latency. Never stop at "connection succeeded."

## 14. Verification questions

**1. Does setting `spring.jms.template.receive-timeout=2s` kill a `@JmsListener` callback after 2 seconds?**  
No. That is `JmsTemplate`'s synchronous receive timeout. Business handlers need their own HTTP/DB timeouts and proper rollback/retry handling.

**2. Is it contradictory if the TLS handshake succeeds yet the listener is denied `consume`?**  
No. TLS, broker authentication, and authorization are independent layers.

**3. The client reports a timeout when the producer sends a persistent message; can you conclude the message definitely did not reach the broker?**  
No. The broker may have processed it before the response was lost. Retries must keep `eventId`, and consumers must be idempotent.

**4. A custom `ConnectionFactory` bean reads `app.artemis-client.url`. Will changing `spring.artemis.broker-url` change its endpoint?**  
No. A custom bean uses only the properties it actually reads.

**5. Does enabling `reconnectAttempts=10` give you broker HA?**  
No. You need broker topology/backups, HA/failover configuration, and real recovery testing.

**6. Why not put the truststore password straight into the URI and log the URL on startup?**  
An interpolated URI can leak credentials; use proper secret management and redaction.

**7. When running Spring Boot in a container, where does `tcp://127.0.0.1:61616` point?**  
It points to the worker container's own network namespace, not another broker container.

## 15. Pre-deployment checklist

- [ ] Correct starter/client and JMS namespace for Artemis or Classic.
- [ ] `local`/`staging`/`prod` profiles defined and activated explicitly.
- [ ] Base configuration contains no assumed production credentials or URLs.
- [ ] Broker URL uses valid DNS, port, namespace, and acceptor protocol.
- [ ] Broker user/password provided by a secret provider with least-privilege roles.
- [ ] TLS enabled on both client and server, hostname verified, truststore valid.
- [ ] Distinguished broker authentication from TLS client certs/mTLS.
- [ ] Never log URLs containing truststore passwords or expose Actuator config publicly.
- [ ] Every timeout has a clear layer, unit, and target.
- [ ] Reconnect/recovery is bounded and tested across broker restarts.
- [ ] Listener transactions/rollback configured properly; business errors are not swallowed.
- [ ] Producer retries preserve event IDs; consumers are idempotent.
- [ ] If using a custom ConnectionFactory, verified which properties are actually bound.
- [ ] Tested wrong DNS, wrong password, wrong SAN, broker outage, and consumer redelivery.
- [ ] Metrics cover consumer count, queue age, error/timeout rates, redelivery, and DLQ.

## 16. Conclusion

**Profiles decide which configuration takes effect; URLs and TLS establish the endpoint and broker identity; user/password and roles enforce permissions; timeouts bound individual operations.** Never use a single `timeout` setting to stand in for every deadline, and never mistake a successful TLS handshake for queue access rights.

With Spring Boot and Artemis, prefer standard `spring.artemis.*` and `spring.jms.*` configuration when sufficient; create a custom native `ConnectionFactory` only when provider-specific APIs are required and override behavior is controlled. Regardless of how clean configuration looks, **a successful send or reconnect still does not prove consumer business completion**: transactions, idempotency, redelivery/DLQ, and operations must be verified independently.
