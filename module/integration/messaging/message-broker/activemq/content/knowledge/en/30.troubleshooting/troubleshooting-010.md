# `javax`/`jakarta` Classpath Errors and Unsupported JMS Provider Features

> **Chapter:** Troubleshooting  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis for asynchronous communication using queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgments, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Goal:** Diagnose errors caused by mixing `javax.jms` and `jakarta.jms`, API/provider mismatches, or classloader conflicts; distinguish classloading errors from unimplemented JMS 2.0/Jakarta Messaging features; choose the right client artifacts for Artemis, Classic, and Spring; verify features on the exact broker/client version before deploying to production.

## 1. Two Error Categories with Similar Symptoms Yet Different Root Causes

A Java application can compile cleanly yet fail immediately at startup or only when invoking a newer JMS method. Separate two categories:

1. **Namespace/classpath/linkage errors:** the application and provider use different binary APIs, lack an API JAR, load multiple API/provider versions, or a classloader loads the wrong class.
2. **Provider capability errors:** the method exists in the API and compiles cleanly, yet the provider/version does not implement the feature or supports only partial semantics.

For example, an application uses Spring 6, imports `jakarta.jms.ConnectionFactory`, yet at runtime loads an older Classic client implementing `javax.jms.ConnectionFactory`. That is a type compatibility error, not a broker rejecting the connection. Conversely, an app uses the right Jakarta API and connects cleanly, yet calls async send with `CompletionListener` on a Classic release that has not implemented that feature; that is a capability error.

| Symptom | Common error category | Starting point for investigation |
| --- | --- | --- |
| `package jakarta.jms does not exist` at compile time | Missing Jakarta API or wrong client dependency | Compile classpath, artifacts, and imports |
| `NoClassDefFoundError: javax/jms/ConnectionFactory` | Runtime missing Javax API | Runtime dependency tree and classloaders |
| `ClassCastException` between two `ConnectionFactory` types | Mixed namespaces or classloaders | Actual factory class and JAR source |
| `NoSuchMethodError` / `AbstractMethodError` | API/provider binary version skew | Dependency tree, duplicate JARs, provider version |
| `UnsupportedOperationException` calling a newer JMS method | Provider does not support the feature | Feature matrix for exact provider/version |
| `JMSException` / `JMSRuntimeException` | Provider, transport, auth, destination, or feature error | Error code, linked exception, broker logs |
| Connects cleanly, yet delay/async/shared consumer misbehaves | Unsupported feature or different semantics | Integration test measuring actual behavior |

**Do not treat every JMS error by swapping API versions.** If the root cause is an unsupported provider feature, adding a newer API JAR only makes the method visible at compile time; it does not add the missing implementation to the provider.

## 2. `javax.jms` and `jakarta.jms` Are Two Distinct Binary Namespaces

### 2.1. Package names are part of JVM type identity

Before Jakarta EE 9, the JMS API used package `javax.jms`. Starting with Jakarta Messaging, the package changed to `jakarta.jms`.

```text
javax.jms.ConnectionFactory
jakarta.jms.ConnectionFactory
```

These two names represent **two completely different classes/interfaces** inside the JVM. They may share similar methods and business concepts, yet cannot be cast or passed directly to each other.

Example:

```java
javax.jms.ConnectionFactory legacyFactory = obtainLegacyFactory();

// Cannot assign directly to Jakarta API:
jakarta.jms.ConnectionFactory jakartaFactory = legacyFactory;
```

This code will not compile. If a framework or reflection creates an object and casts at runtime, the equivalent failure surfaces as `ClassCastException`.

Changing `import` statements does not convert a Javax implementation into a Jakarta implementation. You must pick the **provider client artifact compiled for the matching namespace**.

### 2.2. API namespace is not the wire protocol

JMS is a Java programming API. The wire protocol spoken between client and broker can be OpenWire, Artemis Core, or another protocol.

Artemis implements a client-side JMS facade: operations on `jakarta.jms` or `javax.jms` translate into Core client operations before traveling over the wire. The Artemis broker handles protocol/core operations, not serialized Java `jakarta.jms.ConnectionFactory` objects across the network.

This explains why:

- One Artemis broker can serve multiple client types and protocols.
- Two applications using different JMS namespaces can still connect to the same broker using their respective client artifacts.
- However, inside **the same JVM/classloader graph**, you cannot pass Javax factory/session/message objects into code expecting Jakarta, or vice versa.
- Embedded brokers, in-VM transports, and remote clients have different constraints because broker and client share a classpath when embedded.

Do not assume every client version works with every broker version. Namespace compatibility and wire-protocol compatibility are two separate checks.

### 2.3. Matching API dependencies

| API | Maven coordinates | Imports |
| --- | --- | --- |
| JMS 2.0 / Java EE namespace | `javax.jms:javax.jms-api` | `javax.jms.*` |
| Jakarta Messaging 3.1 | `jakarta.jms:jakarta.jms-api` | `jakarta.jms.*` |

Normally, the provider client pulls the matching API transitively. If you declare the API explicitly, match the namespace and version supported by your provider/framework.

**Do not add both APIs "just to make it run."** Both artifacts can coexist on a classpath, yet that does not make one namespace's implementation compatible with the other. Large platforms might isolate two apps in separate classloaders; that is no reason to mix both APIs inside one application module.

## 3. Choose the Right Client Artifact for Artemis and ActiveMQ Classic

### 3.1. Apache ActiveMQ Artemis

Artemis ships separate client artifacts for each namespace:

| Artifact | API imported by app | Use case |
| --- | --- | --- |
| `org.apache.activemq:artemis-jms-client` | `javax.jms` | JMS 2.0 Javax applications |
| `org.apache.activemq:artemis-jakarta-client` | `jakarta.jms` | Jakarta Messaging applications |

Maven example for Jakarta:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.42.0</version>
</dependency>
```

Maven example for Javax:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jms-client</artifactId>
    <version>2.42.0</version>
</dependency>
```

`2.42.0` is an illustrative client documentation version; pin the version matching your running broker/server and review release notes before upgrading. **Pick one of the two artifacts per application**, never declare both together.

Jakarta imports example:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
```

Javax imports example using the same provider class name yet different API namespace:

```java
import javax.jms.ConnectionFactory;
import javax.jms.JMSContext;
import javax.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
```

Never copy Jakarta imports into a project using `artemis-jms-client` or vice versa. If using JNDI, the interface returned by lookup must also match your client API namespace.

### 3.2. ActiveMQ Classic 5.x and 6.x

Classic artifacts change by major release:

| Classic line | Common artifact | Namespace | Notes |
| --- | --- | --- | --- |
| 5.x | `activemq-client` | `javax.jms` | Traditional client; supports JMS 1.1 and partial JMS 2.0 per release |
| 5.18.1+ | `activemq-client-jakarta` | `jakarta.jms` | Transition module for Jakarta clients; remote clients only, cannot share JVM with Javax Classic broker/client |
| 6.x | `activemq-client` | `jakarta.jms` | Jakarta namespace by default; supports Jakarta Messaging/JMS 2.0 per release feature matrix |

Classic 5.x with Javax:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
```

Classic 5.18.x Jakarta transition module:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client-jakarta</artifactId>
    <version>5.18.3</version>
</dependency>
```

Classic 6.x using Jakarta:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.0.0</version>
</dependency>
```

These versions illustrate artifact selection by branch, not a recommendation for the oldest or newest release. Pick a supported release and check current compatibility matrices.

**Special constraint of `activemq-client-jakarta` on Classic 5.18.x:** this is a transition module for Jakarta clients connecting remotely to a broker. Never load it alongside Javax `activemq-client` or an embedded Javax Classic broker in the same JVM. For embedded brokers/VM transport, use the namespace combination supported by that broker itself.

### 3.3. Spring Framework and Spring Boot

Spring JMS follows namespace by major version:

| Platform | JMS namespace | Consequence |
| --- | --- | --- |
| Spring Framework 5.x / Spring Boot 2.x | `javax.jms` | Choose Javax provider client |
| Spring Framework 6.x / Spring Boot 3.x | `jakarta.jms` | Choose Jakarta provider client |
| Spring Framework 7.x | `jakarta.jms` | Continue using Jakarta API; still verify provider version |

Spring 6/Boot 3 with Artemis example:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
public class MessagingConfiguration {

    @Bean
    JmsTemplate jmsTemplate(ConnectionFactory connectionFactory) {
        return new JmsTemplate(connectionFactory);
    }
}
```

If the compiler reports it cannot convert `ActiveMQConnectionFactory` to `jakarta.jms.ConnectionFactory`, inspect the provider artifact before editing Spring code. Never try to work around it with manual casts.

In application servers, check which JMS API the container supplies. If the container already exports Jakarta Messaging, bundling an incompatible API can cause classloader conflicts. Use Maven scope `provided` only when the runtime actually supplies the matching API/provider per deployment contract.

## 4. Identify Errors by Phase: Compile, Load, and Invoke

### 4.1. Compile-time: missing package or missing method

Examples:

```text
package jakarta.jms does not exist
cannot find symbol: class JMSContext
method setDeliveryDelay(long) cannot be found
```

Check:

1. Does source code import the namespace matching the provider artifact?
2. Is the dependency on the compile classpath?
3. Did a framework/BOM exclude the dependency?
4. Does the API version include the method being called?
5. Do your IDE and Maven/Gradle share the same dependency graph?

If code uses `JMSContext` while the project only has the JMS 1.1 API, it is a compile dependency issue. If the API contains the method yet the runtime provider is older, code can compile and fail at invoke time.

### 4.2. Runtime: read the exact exception

| Exception/error | Common meaning | Remediation |
| --- | --- | --- |
| `ClassNotFoundException` | Class looked up by name, not found by classloader | Check classpath/classloaders |
| `NoClassDefFoundError` | JVM needed class during link/load, absent at runtime or static init failed | Check API/provider JARs and prior initialization errors |
| `ClassCastException` | Object does not implement target interface class; possibly different namespace or classloader | Print class name, loader, and code source |
| `NoSuchMethodError` | Bytecode calls method absent on loaded runtime class | API/provider version skew or duplicate JARs |
| `AbstractMethodError` | Runtime implementation lacks method expected by caller | API newer than implementation or binary skew |
| `UnsupportedOperationException` | Method exists in API, provider explicitly reports unsupported | Check feature matrix and pick a fallback |
| `JMSException` / `JMSRuntimeException` | General JMS/provider/runtime error | Read `errorCode`, linked exception, and broker logs |
| `InvalidDestinationException` | Destination invalid/missing per provider | Check address/queue, auto-create, and mappings |
| `JMSSecurityException` | Authentication/authorization | Check credentials and SEND/CONSUME permissions |

**`JMSRuntimeException` does not automatically mean "feature unsupported."** It can also represent network, transaction, authentication, or provider errors. Classify it as unsupported only when the exception type, error code, or provider documentation confirms it.

For `JMSException`, capture:

```java
System.err.println("message=" + exception.getMessage());
System.err.println("errorCode=" + exception.getErrorCode());
System.err.println("linked=" + exception.getLinkedException());
```

Do not log only the outer stack trace and ignore `linkedException`. The root cause may be a `NoClassDefFoundError`, a transport failure, or a server error.

### 4.3. Duplicate classloader trap

Even when two JARs contain the exact same class name, the JVM treats classes loaded by two different classloaders as incompatible types. This commonly occurs when:

- An app bundles the JMS API while the application server also exports it.
- Plugins/OSGi modules ship their own client copies.
- A fat JAR includes both a direct dependency and another copy nested inside a library.
- Containers apply differing parent-first/child-first delegation across modules.

Errors like `com.example.Foo cannot be cast to com.example.Foo` usually indicate two classloaders. Print the classloader name and code source to see where each class came from rather than randomly deleting JARs.

## 5. Inspect the Dependency Tree Before Changing Code

### 5.1. Maven

Run in the application module directory:

```bash
mvn dependency:tree -Dverbose -Dincludes=javax.jms:javax.jms-api,jakarta.jms:jakarta.jms-api,org.apache.activemq:*,org.apache.activemq.artemis:*
```

Read the output to answer:

- How many versions of `javax.jms-api` or `jakarta.jms-api` appear?
- Which provider client artifact actually resolved?
- Which dependency pulled in Classic client inside an Artemis app (or vice versa)?
- Are dependencies marked `omitted for conflict`?
- Does runtime scope differ from compile scope?

Inspect the effective POM when dependency management/exclusions come from parents/BOMs:

```bash
mvn help:effective-pom
```

If the dependency tree shows only one artifact yet errors persist, inspect the JARs packaged inside the executable/fat JAR or provided by the application server.

### 5.2. Gradle

Inspect the runtime graph:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trace a specific API:

```bash
./gradlew dependencyInsight --dependency jakarta.jms-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency javax.jms-api --configuration runtimeClasspath
```

Also inspect the configuration used by the actual execution task. `testRuntimeClasspath` can differ from `runtimeClasspath`; passing tests do not guarantee the production artifact shares the same classpath.

### 5.3. Inspect JAR contents and loaded classes

For an executable JAR or suspect archive:

```powershell
jar tf target/application.jar | Select-String 'javax/jms|jakarta/jms|activemq'
```

On JDK 17, enable class-loading logs to see where classes load from:

```powershell
java -Xlog:class+load=info -jar target/application.jar
```

Filter logs by `javax.jms`, `jakarta.jms`, or provider name. For fat JARs containing nested JARs, inspect inner libraries as well; `jar tf` on the outer archive only lists nested JAR filenames, not the contents inside each child JAR.

## 6. Print API and Provider Metadata at Runtime

`ConnectionMetaData` logs provider name/version and JMS API version for **the active connection**. It also lists supported JMSX properties. This is essential when comparing logs across local, staging, and production.

Jakarta JMS example:

```java
package example.messaging;

import java.security.CodeSource;
import java.util.Enumeration;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.ConnectionMetaData;
import jakarta.jms.JMSException;

public final class JmsRuntimeDiagnostics {

    private JmsRuntimeDiagnostics() {}

    public static void print(ConnectionFactory factory) throws JMSException {
        printClassOrigin(ConnectionFactory.class);
        printClassOrigin(factory.getClass());

        try (Connection connection = factory.createConnection()) {
            ConnectionMetaData metadata = connection.getMetaData();

            System.out.printf(
                "provider=%s providerVersion=%s jmsVersion=%s api=%d.%d%n",
                metadata.getJMSProviderName(),
                metadata.getProviderVersion(),
                metadata.getJMSVersion(),
                metadata.getJMSMajorVersion(),
                metadata.getJMSMinorVersion()
            );

            Enumeration<?> names = metadata.getJMSXPropertyNames();
            while (names.hasMoreElements()) {
                System.out.println("JMSX=" + names.nextElement());
            }
        }
    }

    private static void printClassOrigin(Class<?> type) {
        CodeSource source = type.getProtectionDomain().getCodeSource();
        String location = source == null
                ? "<container or bootstrap classloader>"
                : source.getLocation().toString();

        System.out.printf(
            "class=%s loader=%s source=%s%n",
            type.getName(),
            type.getClassLoader(),
            location
        );
    }
}
```

Invoke the helper with a configured factory:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

JmsRuntimeDiagnostics.print(factory);
```

In production code, instantiate the factory using the provider's proper constructor/API and supply credentials via secure configuration. Never print passwords or tokens to logs.

**Limitations of `ConnectionMetaData`:**

- `getJMSMajorVersion()`/`getJMSMinorVersion()` report the JMS/Jakarta Messaging version the provider declares.
- `getJMSProviderName()`/`getProviderVersion()` identify the implementation.
- `getJMSXPropertyNames()` lists only supported JMSX properties.
- Metadata **does not expose a standard `supports(DELIVERY_DELAY)` API** to query every optional feature.

Thus, a provider reporting JMS 2.0 or Jakarta Messaging 3.1 does not prove every optional feature is implemented. You must verify official support matrices and run integration tests for the exact methods and semantics your app requires.

## 7. JMS Features Present in the API Yet Potentially Unsupported by Providers

### 7.1. Which APIs were added by JMS 2.0/Jakarta Messaging?

Key capabilities added in the simplified API and newer JMS releases:

| Feature | Representative API | Purpose |
| --- | --- | --- |
| Simplified API | `JMSContext`, `JMSProducer`, `JMSConsumer` | Combines connection/session with a more concise send/receive API |
| Asynchronous send | `CompletionListener` | Receives callback when provider finishes send processing per contract |
| Delivery delay | `JMSProducer.setDeliveryDelay()` | Requests broker/provider to delay message delivery |
| Shared topic consumer | `createSharedConsumer()` | Multiple consumers share one subscription |
| Shared durable consumer | `createSharedDurableConsumer()` | Durable subscription shared across consumers |
| Typed body receive | `receiveBody(Class<T>)` | Receives body cast/converted to expected type |
| XA/simplified API additions | XA methods and related APIs | Transaction integration per provider/container support |

Several JMS operations are optional or have varying support across providers/versions. A method's presence in the API interface does not guarantee a given implementation supports it fully.

### 7.2. Classic's history of partial support

ActiveMQ Classic documented partial JMS 2.0/Jakarta Messaging support across transition branches. Official docs list examples that were historically unsupported:

- Async send with `CompletionListener`.
- Producer delivery delay.
- Shared topic consumers.
- Rarely used options such as disabling JMS message IDs.

As releases progressed, certain methods were added in later builds; therefore, never apply one blanket conclusion across all 5.x or 6.x releases. For instance, Classic's support table notes `receiveBody()` was completed in a specific release line while async send/shared topic/delivery delay had different implementation milestones. **Read the feature support matrix and release notes for your exact version** instead of treating a local dev test as a production guarantee.

### 7.3. Artemis exposes both a JMS facade and a native Core API

Artemis offers a JMS client (Javax/Jakarta) and a native Core client API. JMS is the standard API layer; the Core API exposes Artemis-specific extensions. If a feature is absent from JMS or JMS semantics are insufficient, you can consider the Core API while accepting trade-offs:

- Code couples directly to Artemis, reducing portability to other brokers.
- Separate integration tests are needed per Artemis version/protocol.
- Code using the Core API will not run against an ActiveMQ Classic JMS client.
- Never pass message/session objects arbitrarily between the JMS facade and Core API.

Prefer standard JMS for portable business code. Use extensions/Core API only when genuinely required and isolated behind a provider adapter.

## 8. Verify a Feature Safely

### 8.1. Do not check only whether the method exists

Reflection can confirm the API JAR defines a method:

```java
boolean methodExists;
try {
    jakarta.jms.JMSProducer.class.getMethod("setDeliveryDelay", long.class);
    methodExists = true;
} catch (NoSuchMethodException absentFromApi) {
    methodExists = false;
}
```

However, this proves only that **the compiled API contains the method**. It does not prove the runtime provider implements it. A provider may throw `UnsupportedOperationException`, ignore the option, or support only partial semantics.

Check three layers:

1. **API surface:** does the compiled JMS API version include the method?
2. **Provider implementation:** does the provider/version declare support?
3. **Observed behavior:** does an integration test against a real broker verify the exact semantics?

### 8.2. Delivery delay probe on a dedicated destination

Use a provisioned test queue with no business messages. Record send time and consumer receive time:

```java
import java.time.Instant;

import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

public final class DeliveryDelayProbe {

    private DeliveryDelayProbe() {}

    public static void sendProbe(
            JMSContext context, Queue probeQueue, long delayMillis) {
        TextMessage message = context.createTextMessage("compatibility-probe");
        message.setStringProperty("probeId", "delivery-delay-001");
        message.setLongProperty("sentAtEpochMs", Instant.now().toEpochMilli());

        try {
            context.createProducer()
                    .setDeliveryDelay(delayMillis)
                    .send(probeQueue, message);
        } catch (UnsupportedOperationException unsupported) {
            throw new IllegalStateException(
                "Provider does not implement JMS delivery delay", unsupported);
        }
    }
}
```

The consumer test must record `receivedAtEpochMs` and assert the message is not delivered before `sentAtEpochMs + delayMillis`, with a bounded timeout so the test does not hang. Never run against production queues. A provider might return default getter values or vary by release; **actual delivery timestamp is the decisive assertion**.

### 8.3. Async send and shared consumer probes

Async send on Jakarta JMS:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import jakarta.jms.CompletionListener;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;

CountDownLatch completed = new CountDownLatch(1);
AtomicReference<Exception> failure = new AtomicReference<>();

JMSProducer producer = context.createProducer();

try {
    producer.send(probeQueue, context.createTextMessage("async-probe"),
        new CompletionListener() {
            @Override
            public void onCompletion(Message message) {
                completed.countDown();
            }

            @Override
            public void onException(Message message, Exception exception) {
                failure.set(exception);
                completed.countDown();
            }
        });
} catch (UnsupportedOperationException unsupported) {
    throw new IllegalStateException(
        "Provider does not support CompletionListener async send", unsupported);
}

if (!completed.await(10, TimeUnit.SECONDS)) {
    throw new IllegalStateException("No async completion callback before timeout");
}
if (failure.get() != null) {
    throw new IllegalStateException("Async send failed", failure.get());
}
```

Run on a dedicated queue with timeouts and cleanup. Callback completion does not mean a database business transaction committed; interpret strictly per published JMS/provider semantics.

Shared consumers can be probed using a temporary subscription in an integration test:

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Topic;

Topic topic = context.createTopic("compat.probe.topic");

try (JMSConsumer consumer =
         context.createSharedConsumer(topic, "compat-probe-subscription")) {
    // Test registering and receiving messages with two consumers on the same subscription.
} catch (UnsupportedOperationException unsupported) {
    throw new IllegalStateException(
        "Provider does not support shared topic consumers", unsupported);
}
```

To verify load-sharing semantics, open **two consumers with the same subscription name**, send uniquely identified messages, and assert each message delivers once within the group per contract. Do not use two different subscription names: two independent subscriptions receive separate copies rather than acting as shared consumers.

If using a shared durable subscription, clean it up via `unsubscribe` once all consumers close. Do not let probes leave stray durable subscriptions on the broker.

### 8.4. Classify errors during probes

- `UnsupportedOperationException`: provider explicitly indicates the method is unsupported; record feature/version and select a fallback.
- `JMSRuntimeException`/`JMSException`: inspect error codes and linked exceptions. May be destination, authorization, network, transaction, or provider errors; do not automatically label them unsupported.
- Timeout without callback: investigate callback path, connection health, executors, and broker logs; timeout alone does not prove the feature is unsupported.
- Method returns normally with wrong behavior: provider may lack full semantics; test must fail and the feature must stay disabled in production.

## 9. Manage Compatibility Matrices by Provider/Version

There is no single checkbox saying "JMS 2.0 = all features work." Maintain a matrix per application alongside release artifacts:

| Provider/client | Namespace | Required feature | Integration test result | Decision |
| --- | --- | --- | --- | --- |
| Pinned Artemis client version | Jakarta | `JMSContext`, delay, shared consumer | PASS/FAIL per test suite | Enable/disable |
| Pinned Classic client version | Javax | Async send, delivery delay | PASS/FAIL per test suite | Enable/disable |
| Classic Jakarta transition client | Jakarta | Remote client and required features | PASS/FAIL per test suite | Enable/disable |
| Provider inside application server | Server-provided namespace | XA, MDB, shared subscription | PASS/FAIL in real container | Enable/disable |

A capability record can be stored in application config:

```yaml
messaging:
  provider: activemq-classic
  providerVersion: "5.18.3"
  apiNamespace: javax
  features:
    jmsContext: true
    completionListenerAsyncSend: false
    deliveryDelay: false
    sharedTopicConsumer: false
```

These values are an **illustrative capability profile**, not a guarantee that every patch release shares the same state. Generate profiles from official documentation and integration tests executed against the exact artifacts.

At startup, log provider name/version, namespace, feature profile, and build ID. If the runtime provider differs from the verified profile, fail fast or alert clearly; never let a critical feature fail only when the first production message arrives.

## 10. Fallbacks Must Preserve Business Semantics

| Unsupported feature | Available fallback | Differences you must accept |
| --- | --- | --- |
| `JMSContext` | Classic `Connection`/`Session`/`MessageProducer`/`MessageConsumer` APIs | More verbose code; still works with JMS 1.1 style |
| Async send with `CompletionListener` | Synchronous send; or dedicated executor calling synchronous send | Executor does not provide the same provider callback/durability contract |
| Delivery delay | Application-side scheduler/outbox; or provider-native scheduled delivery inside an isolated adapter | Must manage retries, persistence, and clocks/deadlines |
| Shared topic consumer | Separate durable subscription per subscriber; or switch to queue if business needs competing consumers | Separate subscriptions receive copies; queues have different distribution semantics than topics |
| `receiveBody(Class<T>)` | `receive()` followed by checking `TextMessage`, `BytesMessage`, or concrete body types | Code must handle type conversion explicitly |
| Disable JMS message ID | Accept provider-assigned IDs; use a dedicated application `eventId` | Do not depend on provider skipping standard headers |
| Provider-specific extension | Isolated per-provider adapter | Increases maintenance and portability testing cost |

### 10.1. Fallback for delivery delay

If the provider does not support JMS delivery delay, never invent an arbitrary property and assume the broker understands it. Options:

- Write commands to a database/outbox with an `available_at` column; workers publish only once due.
- Use a persistent scheduler with retries.
- Use the provider's native scheduled-delivery extension behind an adapter interface tested against a real broker.

If the requirement is "never deliver before time X," the fallback must survive restarts and failovers; an in-memory timer inside one JVM is insufficient for durable scheduling.

### 10.2. Fallback for shared topic consumers

Shared subscriptions and competing consumers on queues do not share identical semantics:

- **Shared topic subscription:** consumer group shares one subscription; each matching message is processed by one consumer in the group.
- **Two separate durable subscriptions:** each subscription gets an independent copy; suited for two systems needing the same event.
- **Queue:** messages distribute to one consumer in the group; suited for work queues, does not fan out copies to multiple independent subscribers.

Do not replace a topic with a queue merely to avoid `UnsupportedOperationException` if the business requires broadcasting to multiple independent subscribers.

### 10.3. Fallback for async send

If `CompletionListener` is unavailable, you can invoke synchronous sends on a worker executor to avoid blocking request threads. However:

- Bound executor size and internal queues to create backpressure.
- Handle worker exceptions rather than swallowing failures.
- Never treat a custom callback as a provider completion callback.
- Define retry/idempotency for unknown send outcomes after network failures.
- Measure latency and shutdown behavior before deploying.

## 11. Spring: Avoid Namespace Errors on `ConnectionFactory` and Listener Containers

### 11.1. Verify the exact type Spring expects

Spring 6 uses `jakarta.jms.ConnectionFactory`. If the provider factory implements only `javax.jms.ConnectionFactory`, wiring fails even though the provider class exists.

Typical error:

```text
BeanNotOfRequiredTypeException:
Bean named 'connectionFactory' is expected to be of type
'jakarta.jms.ConnectionFactory' but was actually of type
'org.apache.activemq.ActiveMQConnectionFactory'
```

Print `factory.getClass().getInterfaces()` and its code source, then verify which namespace interface it implements. Never cast or wrap with proxies to hide a mismatch.

### 11.2. Check dependency alignment

In Spring Boot projects, let the Boot BOM's dependency management align Spring modules. Avoid manually pinning `spring-jms` to a different major version than `spring-core`/`spring-context`, and avoid adding mismatched JMS APIs.

Maven inspection example:

```bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework:*,javax.jms:*,jakarta.jms:*,org.apache.activemq:*,org.apache.activemq.artemis:*
```

A Boot 3/Spring 6 app needs a Jakarta client provider. A Boot 2/Spring 5 app needs a supported Javax combination. When upgrading Boot 2 to Boot 3, update imports, provider artifacts, API namespaces, listener container integration, and internal libraries exposing JMS types.

### 11.3. Never use caches/pools to mask provider bugs

`CachingConnectionFactory`, pools, or JCA adapters invoke additional JMS methods to manage resources. A JMS 1.1 or partial JMS 2.0 provider might work for basic paths yet fail when the framework invokes `JMSContext`, shared consumers, or async send.

If stack traces originate inside Spring infrastructure:

1. Identify the last JMS method called before the exception.
2. Check Spring major/minor versions and provider client version.
3. Check Spring release notes to see if newer APIs were introduced.
4. Run an integration test without caching/pooling to isolate the provider.
5. Re-test with the exact production connection factory/pool.

Never disable caching/pooling permanently if the real issue is a missing provider method; use bypassing strictly as an isolation step.

## 12. Diagnostic Runbook from Symptom to Fix

### Step 1 — Gather environment details

Record:

- JDK/JVM version.
- Spring Framework/Boot version.
- Broker product/version and topology (remote vs. embedded).
- Provider client artifact/version.
- JMS API artifact/version and import namespace.
- Full exception, linked exception, and offending call site.
- Runtime class origin of `ConnectionFactory`, `JMSContext`, and provider factory.

Never include credentials, TLS private keys, or sensitive payloads in tickets.

### Step 2 — Verify consistent namespace

Cross-check four points:

1. Imports in source files.
2. JMS API on compile classpath.
3. Provider artifact on runtime classpath.
4. JMS types expected by Spring/application server.

All four must share the same namespace along a dependency path. If running an embedded broker, also check the broker engine's namespace.

### Step 3 — Confirm exact artifact and version

- Artemis: choose `artemis-jms-client` or `artemis-jakarta-client`.
- Classic 5.x: choose the Javax client or Jakarta transition module per deployment model.
- Classic 6.x: choose Jakarta `activemq-client`.
- Spring: pair Spring 5/Boot 2 with Javax; Spring 6/Boot 3 with Jakarta.
- Read compatibility/release notes for your exact version rather than relying on an old sample POM.

### Step 4 — Classify the exception

- Missing class → dependency/classloader.
- Linkage error → binary version skew/duplicate JAR.
- Cast error → namespace/classloader.
- Unsupported operation → capability.
- Standard JMS exception → read linked cause and broker logs before switching APIs.

### Step 5 — Run an isolated capability test

Create a `compat.probe` queue/topic prefix, test credentials, and uniquely marked messages. Test features in order:

1. Connect and print `ConnectionMetaData`.
2. Create basic queue producer/consumer.
3. Send/receive persistent message with basic ACK/transaction.
4. Test `JMSContext` if required by the app.
5. Test async send/delivery delay/shared consumers if required.
6. Close consumer/session/context and clean up probe resources.

Never run probes against business destinations or emit dummy messages that production consumers could pick up.

### Step 6 — Remediate and prevent recurrence

- Remove mismatched API/provider dependencies.
- Align BOMs and eliminate duplicate JARs.
- Pick semantics-preserving fallbacks or upgrade to a supporting provider version.
- Add CI integration tests per required feature.
- Log provider name/version and feature profile at application startup.

## 13. Symptom and Remediation Matrix

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Compile error: `jakarta.jms` not found | Using Javax client or missing Jakarta API | Select Jakarta provider artifact |
| Runtime error: missing `javax.jms` | Javax API excluded from runtime | Check transitive dependencies and packaging |
| Spring 6 rejects Classic 5 Javax factory | Spring needs Jakarta while factory implements Javax | Use Jakarta client provider or compatible branch |
| Classic 5 embedded broker fails when adding Jakarta client | Mixing Jakarta client transition module with Javax broker in one JVM | Stick to Javax namespace or move broker/client to Jakarta-supporting branch |
| `NoSuchMethodError` on `JMSContext` | API/provider version mismatch or stale class loaded | Align API and provider, remove duplicate JARs |
| `UnsupportedOperationException` on async send | Provider/version does not implement `CompletionListener` | Use sync send/executor or upgrade to supporting version |
| Delivery delay getter returns 0 or delivers immediately | Feature partially implemented or delay not enforced | Check release matrix and measure actual receive timestamp |
| Cannot create shared topic consumer | Provider lacks shared subscription support | Use separate subscriptions or queue topology matching semantics |
| Feature passes unit tests yet fails in production | Unit test used mocks/different embedded provider | Test against exact production artifact and broker version |
| Error occurs only in app server | Container exports a different API than WAR/EAR | Check module visibility, `provided` scope, and server JMS integration |

## 14. Verification Exercises

### Exercise A — Namespace mismatch

A project uses Spring 6 and imports `jakarta.jms.ConnectionFactory`. The runtime dependency tree contains only `org.apache.activemq:activemq-client:5.18.3`.

**Task:** Explain why Spring rejects the factory and choose fixes for remote vs. embedded setups.

*Guidance:* Classic 5.18.x client defaults to Javax; Spring 6 expects Jakarta. For remote-only, consider the Jakarta transition module if supported by version; an embedded Javax broker cannot share a JVM with that transition module. Alternatively, upgrade to a Jakarta-supporting Classic release.

### Exercise B — Missing API vs. missing provider feature

Code compiles with `JMSProducer.setDeliveryDelay()`, yet throws `UnsupportedOperationException` at runtime.

**Task:** Explain why adding a newer `jakarta.jms-api` will not fix it, and list what details to collect.

*Guidance:* The API method exists, yet the provider implementation lacks support. Collect provider name/version, client artifact, feature matrix, exception type, and integration test output.

### Exercise C — `NoSuchMethodError`

The app builds cleanly against JMS API 3.x, yet the runtime container loads an older provider client.

**Task:** Contrast this with `ClassNotFoundException`; which tools locate the actual JAR?

*Guidance:* The class was found, yet the method invoked by bytecode does not exist on the runtime class; use dependency trees, `-Xlog:class+load=info`, code source inspection, and nested JAR inspection.

### Exercise D — Shared topic consumer

An application wants 4 workers sharing one subscription; the provider does not support `createSharedConsumer()`.

**Task:** Can you create four differently named durable subscriptions instead? How would behavior change?

*Guidance:* Four separate subscriptions receive four copies rather than load-balancing one subscription. Consider upgrading the provider or switching to a queue if the business truly needs work distribution.

### Exercise E — `JMSContext` unsupported

A legacy provider supports JMS 1.1 while an app framework calls `ConnectionFactory.createContext()`.

**Task:** Write a fallback plan preserving transaction/ACK semantics.

*Guidance:* Use `Connection`/`Session`, choose the matching acknowledge mode or transacted session, keep equivalent lifecycle/commit/rollback boundaries, and re-test redelivery and exception handling.

### Exercise F — Provider metadata

`ConnectionMetaData` reports provider version and JMS major/minor as 2.0, yet async send remains unsupported.

**Task:** Explain why metadata does not contradict the error and how to manage capabilities.

*Guidance:* Metadata does not enumerate individual optional features. Maintain a provider/version matrix + integration tests rather than using JMS major/minor as a single capability flag.

### Exercise G — Runtime has both Javax and Jakarta APIs

A fat JAR contains both `javax.jms-api` and `jakarta.jms-api`; the app uses two separate libraries.

**Task:** When is this valid, and when does it fail?

*Guidance:* Valid only if two dependency graphs/classloaders remain strictly isolated and no objects cross the boundary. If one `ConnectionFactory` is cast/injected across framework namespaces, type/linkage errors occur.

### Exercise H — Failure inside Spring listener container

`@JmsListener` starts up yet fails creating consumers; a native JMS sample against the same broker works.

**Task:** Which layers should you compare?

*Guidance:* Spring major/version, provider artifact, connection factory wrappers/pools, exact method called by the listener container, API namespace, classloaders, and broker/client logs.

## 15. Pre-Release Checklist

- [ ] Source namespaces/imports match the provider client artifact.
- [ ] Runtime dependency tree has no conflicting API/provider versions.
- [ ] Classic 5.x `activemq-client-jakarta` is never loaded alongside an embedded Javax broker/client in one JVM.
- [ ] Spring Framework/Boot major version matches the JMS namespace.
- [ ] Provider name/version and JMS API version are logged at startup.
- [ ] Feature matrix/release notes for the exact provider version have been reviewed.
- [ ] Each critical optional feature has an integration test against a real broker.
- [ ] Fallbacks for async send, delivery delay, and shared consumers are tested if used.
- [ ] Transactions, ACKs, redelivery, and shutdown are tested after changing client artifacts.
- [ ] Packaged runtime/fat JAR/application server tested, not only compilation or unit tests.
- [ ] Credentials, secrets, and sensitive payloads excluded from diagnostic output.
- [ ] Unsupported features fail fast or use fallbacks rather than retrying infinitely like transient network errors.

## 16. Official References

1. Apache ActiveMQ Classic — [JMS 2.0 and Jakarta Messaging support](https://activemq.apache.org/components/classic/documentation/jms2): Javax/Jakarta artifacts, transition module constraints, and support status for CompletionListener, delivery delay, and shared consumers.
2. Apache ActiveMQ Classic — [New Features in 6.0](https://activemq.apache.org/components/classic/documentation/new-features-in-60): Jakarta namespace migration and API/runtime changes.
3. Apache ActiveMQ Classic — [Download and version support matrix](https://activemq.apache.org/components/classic/download/): broker/client JMS API, Java, and Spring versions by release line.
4. Apache ActiveMQ Artemis — [The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): choosing `artemis-jms-client` vs. `artemis-jakarta-client`.
5. Apache ActiveMQ Artemis — [General Concepts / Messaging APIs](https://artemis.apache.org/components/artemis/documentation/latest/): JMS facade, Core client API, and protocol-agnostic broker.
6. Jakarta Messaging — [Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): API, `ConnectionMetaData`, optional operations, exception handling, and semantics.
7. Jakarta Messaging — [ConnectionMetaData API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/connectionmetadata): provider name/version, JMS API version, and JMSX properties.
8. Spring Framework — [Spring 6 JMS connection package](https://docs.spring.io/spring-framework/docs/6.0.x/javadoc-api/org/springframework/jms/connection/package-summary.html): JMS abstractions using the Jakarta API.
9. Spring Framework — [CachingConnectionFactory](https://docs.spring.io/spring-framework/docs/6.0.23/javadoc-api/org/springframework/jms/connection/CachingConnectionFactory.html): session/cache lifecycle and runtime JMS API requirements.
10. Maven — [Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): tracing dependency graphs.
11. Gradle — [Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencyInsight` and runtime classpaths.

> **Takeaway:** `javax.jms` and `jakarta.jms` are two separate binary type systems. Align the client artifact, framework namespace, and classloaders before investigating the broker. Even after connecting cleanly, verify each feature against the exact provider/version: `ConnectionMetaData` reports API/provider versions, not a capability table. Separate classpath errors, linkage errors, and `UnsupportedOperationException`; test real behavior against the target broker; and select fallbacks that preserve business transaction, delivery, and subscription semantics.
