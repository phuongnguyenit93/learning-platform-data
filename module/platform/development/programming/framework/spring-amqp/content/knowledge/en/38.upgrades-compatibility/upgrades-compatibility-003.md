# Migrating Jackson 2 Converters to Jackson 3 by Version Line

In a **Spring AMQP** application, producers typically call `RabbitTemplate.convertAndSend(...)` to send DTOs to RabbitMQ, while consumers receive DTOs with `@RabbitListener`. To serialize Java objects as JSON, many Spring Boot 3.x / Spring AMQP 3.x projects configured `Jackson2JsonMessageConverter`. When moving to the **Spring Boot 4.x and Spring AMQP 4.x** line, Jackson 3 becomes the new integration path, alongside **`JacksonJsonMessageConverter`**.

Renaming the class is only the first step. A real deployment may have old-version producers, new-version consumers, legacy messages sitting in queues, retry queues, and dead-letter queues. If changing the mapper alters the JSON, `__TypeId__`, content type, enum/date format, or how missing fields are decoded, the system may encounter `MessageConversionException`, infinite retries, or valid messages wrongly routed to the DLQ.

This lesson belongs to the **Upgrades and Compatibility** chapter of the **SPRING_AMQP** module: learning RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, routing, publish confirms/ACKs, retries, dead-lettering, transactions, and monitoring. We will cover the **version-line roadmap**, dependency/API changes, converter configuration on **both producers and listeners**, keeping JSON contracts stable, writing bidirectional compatibility tests, and rolling out without message loss.

**Lesson goal:** Be able to read a dependency graph to tell whether the system uses Jackson 2 or 3, choose the right `MessageConverter`, migrate `ObjectMapper`/type mappers accurately per version, and deploy the new application to production without forcing old messages to be rewritten.

## 1. Distinguishing Three Layers: Jackson, Spring AMQP, and RabbitMQ

~~~mermaid
flowchart LR
    P["Producer Java DTO"] --> MC["Spring AMQP MessageConverter"]
    MC --> JSON["JSON bytes + AMQP properties"]
    JSON --> EX["RabbitMQ exchange"]
    EX --> Q["Queue / retry / DLQ"]
    Q --> RC["Consumer MessageConverter"]
    RC --> L["@RabbitListener DTO"]
    L --> DB["Business transaction + ACK"]
~~~

| Layer | Responsibility | What Does **Not** Change Automatically on Jackson Upgrade |
|---|---|---|
| **Jackson 2/3** | Maps Java objects ↔ JSON; annotations, modules, serializers/deserializers | Does not manage RabbitMQ connections/channels |
| **Spring AMQP `MessageConverter`** | Maps DTO ↔ `org.springframework.amqp.core.Message`; handles content type, encoding, and type headers | Does not define exchanges, queues, bindings, or retry policies |
| **RabbitMQ** | Stores and routes bytes + headers, deliveries, publisher confirms, and consumer ACK/NACK | The broker **does not** know whether JSON bytes were produced by Jackson 2 or 3 |
| **Business layer** | Schema validation, DB writes, idempotency, and error handling | Does not automatically get exactly-once just because the converter parsed successfully |

Changing the converter **does not require changing the RabbitMQ queue type**, nor does it automatically alter routing keys. However, a consumer parsing failure directly affects ACK/NACK, retry, and DLQ behavior, because the exception typically happens **before the business method is invoked**.

## 2. Roadmap by Spring AMQP and Spring Boot Version

The guidance below shows the migration path across **version branches**, without recommending ad-hoc mixing of JAR versions:

| Application Line | Default/Preferred JSON in Spring Ecosystem | Typical Spring AMQP Converter | Migration Action |
|---|---|---|---|
| **Spring Boot 3.x** with Spring AMQP 3.x (e.g., 3.2) | **Jackson 2** | `Jackson2JsonMessageConverter` | Keep producers/consumers stable; prepare golden messages and API inventory |
| **Spring AMQP 4.0+** | Introduces the new **Jackson 3** converter | `JacksonJsonMessageConverter`; Jackson 2 APIs marked deprecated for removal starting **4.0** | Migrate code to the new converter, new type mapper, and Jackson 3 mapper |
| **Spring Boot 4.0+** (based on Spring Framework 7) | **Jackson 3** is the preferred auto-configuration path | Use the Jackson 3 converter for RabbitMQ integration | Upgrade platform dependencies together and test serialization differences |
| **Boot 4 transition phase** | Jackson 2 may coexist **alongside** Jackson 3 on the classpath | Temporary Jackson 2 support may be used if the branch still provides it | Treat only as a planned bridge for removal, not a long-term target |
| **Subsequent patches/branches** | Features and removal dates may change by release | Verify target branch Javadoc/BOM | Never assume deprecated APIs stay around forever |

**Exact milestones to remember:**

- In **Spring AMQP 3.2**, `Jackson2JsonMessageConverter` uses `com.fasterxml.jackson.databind.ObjectMapper` from Jackson 2.
- Starting in **Spring AMQP 4.0**, `JacksonJsonMessageConverter` uses Jackson 3; `AbstractJackson2MessageConverter`, `Jackson2JsonMessageConverter`, `Jackson2JavaTypeMapper`, and related APIs are **marked deprecated for removal** — *which does not mean immediately deleted in 4.0*.
- **Spring Boot 4** prefers `tools.jackson.databind.json.JsonMapper`/Jackson 3. Boot provides temporary Jackson 2 compatibility mechanisms, but projects should plan a full migration.

For major upgrades, first upgrade to an **appropriate latest patch of the old line**, read the migration guides of both **Spring Boot and Spring AMQP**, and then select the target version from a **consistent BOM**. Never upgrade a standalone `spring-amqp` JAR to 4.x inside a Boot 3.x application just to get the new converter.

### 2.1. Class Rename Map

| Jackson 2 Line | Jackson 3 Line | Remarks |
|---|---|---|
| `Jackson2JsonMessageConverter` | **`JacksonJsonMessageConverter`** | JSON converter for Spring AMQP |
| `AbstractJackson2MessageConverter` | `AbstractJacksonMessageConverter` | Base class, usually not used directly |
| `Jackson2XmlMessageConverter` | `JacksonXmlMessageConverter` | If the app uses XML, migrate this too |
| `Jackson2JavaTypeMapper` | `JacksonJavaTypeMapper` | Type metadata management API |
| `DefaultJackson2JavaTypeMapper` | `DefaultJacksonJavaTypeMapper` | Type mapper used with Jackson 3 |
| `com.fasterxml.jackson.databind.ObjectMapper` | `tools.jackson.databind.json.JsonMapper` or Jackson 3 `tools.jackson.databind.ObjectMapper` depending on API | **Different package and binary type**; cannot pass old mapper into the new converter |
| Jackson 2 modules/serializers | Corresponding Jackson 3 modules/serializers | Check APIs, signatures, and compatible modules before switching |

**Important exception to remember:** Jackson 3 moved many group IDs and packages from `com.fasterxml.jackson` to `tools.jackson`, **but the annotations module keeps the `com.fasterxml.jackson.annotation` namespace** per the Spring Boot 4 migration guide. Do not replace all `@JsonProperty` or `@JsonIgnore` imports with a fictional `tools.jackson.annotation` package.

## 3. Inventory Configuration and Dependencies Before Editing

### 3.1. Trace Every JSON Usage in the Application

Do not look in just one `@Configuration` class. Places to inventory:

- Producer `RabbitTemplate` and custom-named `RabbitTemplate` beans.
- `SimpleRabbitListenerContainerFactory` / `DirectRabbitListenerContainerFactory` and `@RabbitListener(messageConverter=...)` overrides if any.
- `RabbitMessagingTemplate`, message adapters, Spring Integration AMQP gateways, stream converters, or batch listeners.
- Manually declared `ObjectMapper`/`JsonMapper` beans, Java Time modules, Kotlin modules, and custom serializers/deserializers.
- `DefaultClassMapper`, `DefaultJackson2JavaTypeMapper`, `__TypeId__`, `__ContentTypeId__`, `__KeyTypeId__`, and enum/type discriminators.
- Headers/bodies from non-Java producers, messages still in **retry/DLQ**, outbox archives, and request/reply flows.

An application may currently use **different converters for producer and consumer**. If you only swap the producer bean, `@RabbitListener` might still fall back to `SimpleMessageConverter`, causing the method to receive `byte[]` or throw a conversion error instead of the expected DTO.

### 3.2. Inspect Resolved Dependencies

Maven example (to run in your own project):

~~~bash
mvn dependency:tree \
  -Dincludes=org.springframework.amqp:*,com.fasterxml.jackson.core:*,tools.jackson.core:*

# When you need to see the full source pulling in dependencies:
mvn dependency:tree
~~~

Gradle example:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind \
  --configuration runtimeClasspath

./gradlew dependencyInsight --dependency spring-amqp \
  --configuration runtimeClasspath
~~~

These commands **illustrate the workflow**, not commands already executed against a repository. Inspect the runtime classpath of the packaged artifact as well, not only directly declared dependencies. **Both Jackson 2 and 3 may coexist** during the transition; because their packages differ, coexisting does not mean code automatically picks the right mapper.

### 3.3. Use the BOM Instead of Patching Individual Versions

Maven example in a Spring Boot project (do not pin versions for BOM-managed dependencies):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <!-- Ensure Jackson 3 is on the classpath via
         the appropriate starter or application dependency management. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
</dependencies>
~~~

`spring-boot-starter-json` illustrates adding JSON support to a Boot app; it does not mean every microservice must declare these exact two starters. Verify the Spring Boot/AMQP/Framework combination and Java runtime supported by your target branch. For multi-module or Gradle projects, unify dependency management so one module does not pull an old `spring-rabbit` while another uses the new converter.

## 4. Before and After: Swap the Converter While Keeping the JSON Contract

Suppose two services exchange a stable DTO:

~~~java
package com.example.messaging.dto;

// DTO sent over the message bus, not a JPA entity.
public record OrderCreated(
        String eventId,
        String orderId,
        int schemaVersion) {
}
~~~

On the wire, the application expects a JSON record:

~~~json
{
  "eventId": "event-7",
  "orderId": "order-42",
  "schemaVersion": 1
}
~~~

**The contract lives in bytes + metadata, not in the Java converter class name.** If both DTOs yield compatible JSON and the consumer safely resolves types, a Jackson 2 producer and a Jackson 3 consumer can communicate over RabbitMQ. However, this is a **capability you must test**, not a blind guarantee for every serializer, module, or polymorphic case.

### 4.1. Old Configuration: Spring AMQP 3.x and Jackson 2

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LegacyRabbitJsonConfig {

    @Bean
    MessageConverter rabbitJsonConverter() {
        // Defines the class packages allowed to deserialize from type headers.
        return new Jackson2JsonMessageConverter(
                "com.example.messaging.dto");
    }
}
~~~

In the legacy branch, a custom mapper was typically `com.fasterxml.jackson.databind.ObjectMapper` passed to `Jackson2JsonMessageConverter(ObjectMapper, String...)`. When upgrading to Spring AMQP 4.x, old code may still compile if that branch **still** keeps deprecated APIs and Jackson 2 dependencies, but that is a **transitional bridge**, not the target upgrade end state.

### 4.2. New Configuration: Spring AMQP 4.x and Jackson 3

Example of a **Spring Boot 4** application with a Boot-configured `JsonMapper` bean (with JSON support on the classpath):

~~~java
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import tools.jackson.databind.json.JsonMapper;
import com.example.messaging.dto.OrderCreated;

@Configuration
class RabbitJson3Config {

    @Bean("rabbitJsonConverter")
    JacksonJsonMessageConverter rabbitJsonConverter(JsonMapper jsonMapper) {
        DefaultClassMapper classMapper = new DefaultClassMapper();
        classMapper.setTrustedPackages("com.example.messaging.dto");
        classMapper.setIdClassMapping(Map.of(
                "order.created.v1", OrderCreated.class));

        // DefaultClassMapper is instantiated manually, not as a separate Spring bean.
        classMapper.afterPropertiesSet();

        JacksonJsonMessageConverter converter =
                new JacksonJsonMessageConverter(
                        jsonMapper, "com.example.messaging.dto");
        converter.setClassMapper(classMapper);
        return converter;
    }
}
~~~

Here:

- `JacksonJsonMessageConverter` is in `org.springframework.amqp.support.converter`, **with no `2` in the name**.
- `JsonMapper` is in package **`tools.jackson.databind.json`**, not `com.fasterxml.jackson.databind`.
- `DefaultClassMapper` maps a **stable type ID** `order.created.v1` to the DTO. When publishing through the converter, `__TypeId__` metadata can carry this alias instead of the full class name; when receiving, the alias keeps decoding working even if Java packages change.
- `setTrustedPackages(...)` restricts the resolver to load classes only from allowed packages. **Never use `"*"` to trust all packages** in systems receiving untrusted messages.
- `afterPropertiesSet()` builds the class → type ID map. When `DefaultClassMapper` is managed by Spring as a standalone bean, Spring invokes lifecycle callbacks; when instantiated manually as shown, call it explicitly.

**Limitation:** if you call `new JacksonJsonMessageConverter()` with an internal mapper, it **does not automatically inherit all settings** from the Spring Boot-managed `JsonMapper`. If your application uses Java Time modules, Kotlin, custom serializers, naming strategies, or date/time formats, inject the properly configured mapper and verify the output. Do not assume `spring.jackson.*` applies to manually instantiated mappers.

### 4.3. Wiring the Converter on Both Paths

In Spring AMQP setups not relying entirely on auto-configuration, wire the converter into both the producer and the listener factory:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitJson3Wiring {

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("rabbitJsonConverter")
            JacksonJsonMessageConverter converter) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(converter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("rabbitJsonConverter")
            JacksonJsonMessageConverter converter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        return factory;
    }
}
~~~

This complements `RabbitJson3Config` above and assumes a `ConnectionFactory` bean already exists. In Spring Boot, auto-configuration may create `RabbitTemplate` and the listener factory; **do not let Boot auto-create them while also registering duplicate beans of the same name**. Pick either letting Boot auto-wire your converter bean **or** explicitly configuring the factory/template as above, and verify the actual injected beans via an integration test.

Consumer:

~~~java
import com.example.messaging.dto.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {
    private final OrderService service;

    OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onOrderCreated(OrderCreated event) {
        service.applyIdempotently(event);
    }
}
~~~

`OrderService` and `applyIdempotently(...)` represent hypothetical business code; duplicate event handling must be guarded at the database/side-effect level. When the converter fails **before the listener is called**, the exception may be classified as a conversion error and take a different handler/recoverer path than business errors; test that separately.

### 4.4. Two Conversion Stages in @RabbitListener

When Spring invokes a listener method, there can be **two stages**:

1. The Spring AMQP `MessageConverter` converts `org.springframework.amqp.core.Message` (bytes + properties) into a payload object.
2. The Spring Messaging argument converter selects/coerces the payload to match the `@RabbitListener` method parameter.

Consequently, misconfiguring the stage-1 converter can cause the listener to receive `byte[]` instead of a DTO, while certain errors only surface during argument conversion. If a method accepts `Message` or raw bytes for debugging, the fact that it works **does not prove** a typed listener can decode the same message.

When declaring `@RabbitListener` at the method level with a **concrete** DTO parameter, Spring often infers the type from the parameter and may prioritize it over the `__TypeId__` header. When declaring a **class-level** listener with multiple `@RabbitHandler` methods, handler selection relies more heavily on the post-conversion type. Test both patterns during migration.

## 5. Type Metadata and Type Mappers Are the Most Fragile Area

The JSON bytes themselves may be compatible, yet Spring AMQP also places type metadata in `MessageProperties`:

| Header / Property | Purpose | Upgrade Risk |
|---|---|---|
| `contentType` | Identifies JSON, e.g., `application/json` or vendor `application/*+json` | Converter may return raw `byte[]` if content type is unrecognized |
| `contentEncoding` or `charset` in media type | Determines decoding charset | Unicode strings corrupt if producer/consumer use different encodings |
| `__TypeId__` | Identifies payload type | Class/package name changed; class absent on new consumer |
| `__ContentTypeId__` | Collection element type (when used) | `List<OrderCreated>` becomes list of maps or type error |
| `__KeyTypeId__` | Map key type (when used) | Key type info lost or unresolvable |
| `inferredArgumentType` | Type Spring infers from `@RabbitListener` method | Method signature may override `__TypeId__` metadata |
| Custom headers `eventType`/`schemaVersion` | Business contract independent of Java packages | Must maintain explicit versioning and mapping |

### 5.1. Prefer Stable Aliases Over Java Class FQNs

**Fragile** example:

~~~text
__TypeId__ = com.oldcompany.order.messages.OrderCreated
~~~

After splitting modules or renaming packages to `com.example.messaging.dto.OrderCreated`, the consumer may fail to find the old class. During migration, support aliases or map legacy FQNs to the new DTO **via an explicit allowlist**, never allowing arbitrary classes to be loaded from headers.

**More stable** example:

~~~text
contentType   = application/json
__TypeId__    = order.created.v1
eventType     = order.created
schemaVersion = 1
eventId       = event-7
~~~

Type aliases can be configured with `DefaultClassMapper.setIdClassMapping(...)` or `DefaultJacksonJavaTypeMapper.setIdClassMapping(...)` depending on your chosen type mapper strategy. If the old converter emitted FQNs for days, do not switch to publishing a new alias without verifying that legacy consumers still understand it.

### 5.2. INFERRED or TYPE_ID?

By default, the **inferred** type of a concrete parameter on a method-level `@RabbitListener` can take precedence over the type header. This helps when a producer sends a DTO from another Java package while the consumer binds to its own DTO.

When you need to deserialize a **subclass** based on `__TypeId__` (e.g., a listener accepting a base class or event hierarchy), you can change precedence:

~~~java
import org.springframework.amqp.support.converter.JacksonJavaTypeMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

JacksonJsonMessageConverter converter =
        new JacksonJsonMessageConverter("com.example.messaging.dto");
converter.setTypePrecedence(
        JacksonJavaTypeMapper.TypePrecedence.TYPE_ID);
~~~

**Do not enable `TYPE_ID` globally out of habit.** It lets message headers override the method's parameter type, creating security and mapping risks if producers are untrusted. If using a custom `DefaultJacksonJavaTypeMapper`, configure precedence on the mapper or verify the converter's setter is not ignored.

### 5.3. Class Mapper and Java Type Mapper Are Not Blindly Interchangeable

`DefaultClassMapper` fits simple alias → DTO class mappings; `DefaultJacksonJavaTypeMapper` also represents `JavaType` for collections and generic types. Although both handle type metadata, **they are not equivalent in all cases**:

- For simple DTOs, a class alias is usually sufficient.
- For `List<OrderCreated>`, `Map<String, OrderCreated>`, nested generics, or polymorphic events, test element/key headers and generic type resolution.
- When migrating `DefaultJackson2JavaTypeMapper` to `DefaultJacksonJavaTypeMapper`, custom types returned/accepted use **Jackson 3 `tools.jackson.databind.JavaType`**, not `com.fasterxml.jackson.databind.JavaType`.
- If the system sends events to non-Java consumers, rely on **explicit `schema`/`eventType`/`version` headers** instead of expecting consumers to interpret Spring Java class headers.

### 5.4. Trusted Packages: Avoid Broad Wildcards

Mappers provide `trustedPackages` to restrict which classes can be resolved from type headers. Setting `"*"` means **trust all**, not "enable a required Jackson 3 feature". An external producer could spoof Java type headers; trusting every package widens the deserialization surface.

For known message types, prefer an allowlisted alias mapping. Test messages carrying a `__TypeId__` header pointing to a disallowed class: the consumer must **reject safely**, log enough metadata to identify the message (without leaking sensitive payloads), and route to the error channel per policy.

## 6. JSON Differences to Compare Against Real Data

**Jackson 3 does not guarantee byte-for-byte identical output to Jackson 2** when the two sides use different settings and modules. Even when deserializing into the same DTO, formatting changes can break external consumers, payload digital signatures, or logic using raw JSON strings as idempotency keys.

| Data Category | Example | What to Check on Migration |
|---|---|---|
| **Dates & times** | `Instant`, `LocalDateTime`, offset/timezone | ISO-8601 vs. timestamp, milliseconds/nanoseconds, timezones, and active modules |
| **Decimals** | `BigDecimal("10.00")` | Precision/scale, scientific notation, rounding, money serialized as string vs. number |
| **Enums** | `PAID`, `paid`, renamed constants | Case sensitivity, unknown enum values, legacy values |
| **Field names** | `orderId` vs. `order_id` | Naming strategy, `@JsonProperty`, aliases, and versioning |
| **Null/missing** | `couponCode: null` or omitted field | Default values, null handling, primitive `0` vs. missing |
| **Unknown fields** | New producer adds `campaignId` | How legacy consumers handle unknown properties |
| **Polymorphism** | `PaymentEvent` with multiple subtypes | Discriminator, `__TypeId__`, `@JsonTypeInfo`, and trust allowlist |
| **Collections/generics** | `List<OrderItem>`, `Map<String, Long>` | Type headers, element types, and inferred method parameters |
| **Binary/Unicode** | Vietnamese text, emoji, base64, escaping | UTF-8, `contentEncoding`, escaping, and downstream default charsets |
| **Custom serializers** | A field formatted per company convention | Module migrated to Jackson 3 and producing identical output |
| **Mix-ins / views** | Hiding fields via JSON Views | Mapping differences caused by defaults or unconfigured mix-ins |
| **Signed/hashed payloads** | Signatures computed over bytes or canonical JSON | Field ordering/whitespace may change; define explicit canonicalization |

### 6.1. Do Not Rely on Byte Equality Alone

The following two JSON payloads **can carry identical data meaning** without having identical bytes:

~~~json
{"eventId":"e42","amount":10.00}
~~~

~~~json
{"amount":10.0,"eventId":"e42"}
~~~

For ordinary JSON consumers, you can assert **semantic equality** after deserialization. However, if your system hashes or signs the body, different bytes break the contract: implement canonical serialization or strict schema definitions rather than hoping Jackson 2 and 3 "happen" to emit keys in the same order.

### 6.2. Jackson 3 Defaults and Boot's Compatibility Mode

Spring Boot 4 introduces the following property to bring **Boot-auto-configured** mappers closer to the Jackson 2 defaults used in Boot 3:

~~~yaml
spring:
  jackson:
    use-jackson2-defaults: true
~~~

This is a **transitional aid**, not a magic switch turning Jackson 3 into Jackson 2, and it does not guarantee every module or custom serializer emits identical bytes. More importantly, this property applies to the **Boot-configured `JsonMapper`**; if the app calls `new JacksonJsonMessageConverter()` or `JsonMapper.builder().build()` directly, configure and test that mapper yourself rather than assuming the property propagates everywhere.

Per the Boot 4 migration guide, Jackson auto-configuration also:

- Prefers `JsonMapper` for JSON (and `XmlMapper` for XML); declaring a `com.fasterxml.jackson.databind.ObjectMapper` bean does not automatically replace the new `JsonMapper`.
- May discover/register Jackson modules on the classpath differently from Boot 3. If output changes, verify which modules are actually loaded, not just mapper features.
- Moves some JSON read/write properties and renames customizer classes. Check the migration guide before copying old `spring.jackson.*` properties.

If you need to keep Jackson 2 temporarily, **Spring Boot 4.0** provides the deprecated `spring-boot-jackson2` module with `spring.jackson2.*` properties. This is a **short-term workaround** when dependencies have not migrated yet, not a long-term strategy. It also **does not automatically change the Spring AMQP converter you declared**: you still must select the Jackson 2 converter and provide the matching dependencies.

### 6.3. Jackson 3 Serializer APIs and Annotations

Changes may go beyond `ObjectMapper` → `JsonMapper`:

- Custom Jackson 2 serializers/deserializers may need to migrate to `tools.jackson.databind.ValueSerializer` / `ValueDeserializer`, with corresponding method signatures.
- JSON parsers/generators, codecs, `JsonNode`, and module APIs use `tools.jackson.*` in Jackson 3.
- Common annotations like `@JsonProperty`, `@JsonIgnore`, and `@JsonCreator` remain in `com.fasterxml.jackson.annotation` per the migration guide; **do not regex-rename every annotation package**.
- External framework modules (Kotlin, Hibernate, Spring Security, Java Time, or third-party libraries) must be checked for Jackson 3-compatible releases. Never cast or force a legacy Jackson 2 module into the new `tools.jackson` API.

For custom code, create **golden input/output tests** for every serializer before upgrading libraries; afterward, re-run the same fixtures to spot intentional differences vs. bugs.

## 7. Content Type, Charset, and Missing Type Headers

A JSON message should include at minimum:

~~~text
contentType = application/json
body        = UTF-8 JSON bytes
__TypeId__  = order.created.v1      (if using Spring type mapping)
eventType   = order.created        (business contract)
schemaVersion = 1
~~~

In Spring AMQP, `JacksonJsonMessageConverter` emits the corresponding JSON metadata when `convertAndSend(dto)` is called with the converter wired into the template. If the producer is a non-Spring system or sends raw bytes, **explicitly set `contentType`** along with the agreed headers.

### 7.1. Why Does the Consumer Receive byte[]?

A converter may not recognize a content type as JSON (for example `application/octet-stream` or an unrecognized custom media type). Depending on settings and version, it may:

- Assume JSON when content type is missing or matches a specific default.
- Return the raw `byte[]` body when the content type is unsupported.
- Throw an exception on invalid JSON, type headers, or charsets.

Do not rely on fallback defaults as a permanent contract. Spring AMQP exposes `setAssumeSupportedContentType(boolean)` and `setSupportedContentType(...)` on Jackson converters, but whether to loosen or tighten them should be decided from **real producers and validation policy**.

### 7.2. Charset and Unicode

Prefer **UTF-8** and declare the content type explicitly when multiple languages publish messages. If a legacy producer sends UTF-16 or another `contentEncoding`, tests must include Vietnamese customer names, emojis, and special characters to prevent a patch from corrupting valid text.

Spring AMQP documentation describes exact precedence rules for how converters inspect `contentEncoding`, `charset` in `contentType`, and the default charset. Check your version branch: precedence and supported MIME types can evolve across releases.

### 7.3. Missing __TypeId__ Does Not Always Mean DTO Parsing Succeeds

When a method-level `@RabbitListener` accepts a concrete DTO parameter, Spring can infer the target class for deserialization even without `__TypeId__`. However, when calling `converter.fromMessage(message)` directly or accepting an interface, generic collection, or class-level handler, type inference may be insufficient: the result may be a `Map` or a mapping failure.

Therefore, write **both kinds of tests**: test the converter directly against plain `MessageProperties`, and test the real listener after adapter/argument conversion. Passing one does not guarantee the other passes.

## 8. Bidirectional Compatibility Tests Without a Broker

During the **transition period when deprecated Jackson 2 classes still exist in your Spring AMQP 4.x branch**, you can test both converters in the same test classpath (with compatible Jackson 2/3 dependencies). The test below verifies both sides exchanging the same DTO and type alias:

~~~java
package com.example.messaging.dto;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

class JacksonMigrationContractTest {

    @Test
    @SuppressWarnings("removal") // For the migration test bridge only.
    void oldAndNewConvertersReadEachOthersMessages() {
        DefaultClassMapper aliases = new DefaultClassMapper();
        aliases.setTrustedPackages("com.example.messaging.dto");
        aliases.setIdClassMapping(Map.of(
                "order.created.v1", OrderCreated.class));
        aliases.afterPropertiesSet();

        Jackson2JsonMessageConverter oldConverter =
                new Jackson2JsonMessageConverter("com.example.messaging.dto");
        oldConverter.setClassMapper(aliases);

        JacksonJsonMessageConverter newConverter =
                new JacksonJsonMessageConverter("com.example.messaging.dto");
        newConverter.setClassMapper(aliases);

        OrderCreated event = new OrderCreated("e-7", "order-42", 1);

        Message oldWire =
                oldConverter.toMessage(event, new MessageProperties());
        assertEquals("application/json",
                oldWire.getMessageProperties().getContentType());
        assertEquals("order.created.v1",
                oldWire.getMessageProperties().getHeaders().get("__TypeId__"));
        assertEquals(event, newConverter.fromMessage(oldWire));

        Message newWire =
                newConverter.toMessage(event, new MessageProperties());
        assertEquals(event, oldConverter.fromMessage(newWire));
    }
}
~~~

**Execution prerequisites:** the `OrderCreated` DTO from Section 4 resides in the same package as the test; JUnit 5 and both Jackson 2 and 3 must be present. `Jackson2JsonMessageConverter` is used **only in this bridge test**, not as advice to keep deprecated code in production. This test **does not yet** verify queue routing, ACKs, DLQs, or differences between two independent deployments.

When a future Spring AMQP release **removes** Jackson 2 classes, you can still maintain contract tests using **golden message fixtures** captured from the old service, or by running the old producer and new consumer in separate processes/test containers. Never retain obsolete dependencies solely for one test when safer wire-contract verification exists.

### 8.1. What Should Golden Messages Store?

A fixture should record:

~~~text
event id / schema version
body bytes (UTF-8 JSON, optionally encoded to preserve exact bytes)
contentType / contentEncoding
__TypeId__ / __ContentTypeId__ / __KeyTypeId__
business headers and expected DTO
expected result for missing fields, unknown enums, null, or invalid schema
~~~

Create cases covering at least: *old producer → new consumer*, *new producer → old consumer*, *message without type header*, *different type alias*, *legacy FQN header*, *date/time*, *BigDecimal*, *unknown field*, *Unicode*, *polymorphism*, *collections*, and *invalid payloads*.

**Important:** compare **parsed values, contract/version, and side effects**, not merely whether `newConverter.fromMessage` completes without throwing. A DTO getting `amount=0` from a missing field still deserializes "successfully" while breaking business logic.

## 9. Integration Testing with a Real RabbitMQ Broker

Converter unit tests do not prove `RabbitTemplate` and `@RabbitListener` use the same mapper. Integration tests must run against **real RabbitMQ** (a staging broker or Testcontainers) using isolated topology, never production queues.

### 9.1. Dual-Version Test Architecture

~~~mermaid
flowchart TD
    OLD["Producer Jackson 2"] --> EX["orders.events.x"]
    NEW["Producer Jackson 3"] --> EX
    EX --> Q1["queue test-old-consumer"]
    EX --> Q2["queue test-new-consumer"]
    Q1 --> C2["Consumer Jackson 2"]
    Q2 --> C3["Consumer Jackson 3"]
    C2 --> A["Assertions: idempotent DB effect"]
    C3 --> A
    C2 --> PARK["DLQ / quarantine"]
    C3 --> PARK
~~~

So each independent consumer receives the same event in tests, bind **two separate queues** to the exchange; do not point two consumers at one queue and expect both to get every message. When testing a **rolling upgrade on a real competing-consumer queue**, write a separate test where both old and new pods can receive any delivery during the rollout window.

### 9.2. End-to-End Test Steps

1. Start the broker and create dedicated test exchange/queues/bindings and parking/DLX topology.
2. Start the Jackson 2 and Jackson 3 listeners with explicitly configured converters.
3. Publish golden events from both the Jackson 2 and Jackson 3 producers, preserving `eventId` and `schemaVersion`.
4. Wait for **business state** to commit at the consumer, not merely for `RabbitTemplate.convertAndSend(...)` to return.
5. Verify both listeners decode payloads, type aliases, and Unicode/date/time correctly; compare outcomes.
6. Test a malformed JSON event and an untrusted type header; observe error handling and DLQ/parking routing.
7. Restart a consumer while unacked messages exist; verify redelivery and idempotency.
8. Test publisher confirms + mandatory returns for misconfigured exchanges/bindings, as converter swaps can coincide with topology changes.

Example sending a message in a test with configured topology and `RabbitTemplate`:

~~~java
OrderCreated event =
        new OrderCreated("e-7", "order-42", 1);

rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.created",
        event,
        message -> {
            message.getMessageProperties()
                    .setHeader("eventType", "order.created");
            message.getMessageProperties()
                    .setHeader("schemaVersion", 1);
            return message;
        });
~~~

If `RabbitTemplate` does not have `JacksonJsonMessageConverter` wired, the call above **does not** guarantee a contract-compliant JSON record is sent. Assert `contentType` and `__TypeId__` via producer tests alongside consumer state rather than relying solely on local conversion.

### 9.3. Why Testing Only with the Old Broker or Only with the New Converter Is Incomplete

In a real deployment, there are often:

- Old messages already published and waiting in queues.
- Messages in retry queues with long TTLs returning to the main queue hours or days later.
- Messages sent to the DLQ and replayed manually after code changes.
- Legacy-version producers or partner systems that have not upgraded Jackson yet.
- Events in an outbox whose payloads were stored before the upgrade and published by a relay afterward.

If your test suite only sends **new** events from the new producer to the new consumer, those sources become **missed production bugs**.

### 9.4. Distinguishing Conversion Failures from Business Errors

With `@RabbitListener`, a message can fail **before the method executes**: malformed JSON, untrusted types, or schema mismatches. No business transaction has started yet, yet the listener container must still decide whether to reject, requeue, or recover.

Spring AMQP commonly uses `ConditionalRejectingErrorHandler` to recognize certain **fatal** exceptions such as conversion errors and avoid infinite requeuing in default setups, though actual behavior depends on version, `defaultRequeueRejected`, recoverers, retry advice, manual ACKs, and topology. **Do not assume every `MessageConversionException` automatically lands in the right DLQ.**

Tests should verify:

- Permanent schema errors do not cause a **hot requeue loop**.
- Failed messages are durably quarantined when required by policy.
- The DLX, routing key, and parking queue exist; messages must not vanish due to an unroutable DLX.
- Failed messages retain enough metadata for controlled repair and replay, without logging credentials or PII.
- Unprocessable payloads are never falsely ACKed because a handler caught an exception and returned normally.

## 10. Rolling Migration Plan for Multiple Producers/Consumers

When deploying multiple pods, you can simultaneously have:

~~~text
Producer Jackson 2  ─┐
                     ├── RabbitMQ queue ───┬── Consumer Jackson 2
Producer Jackson 3  ─┘                     └── Consumer Jackson 3
~~~

On a single queue with competing consumers, **there is no guarantee that old messages only go to old consumers** or new messages only to new consumers. Therefore you need an **overlap window of read compatibility**, rather than upgrading everything and hoping pod routing distributes by version.

### 10.1. Risk-Reducing Deployment Order

**Phase 0 — Inventory and freeze the wire contract.** Lock down event names, DTO schemas, `contentType`, type aliases, and date/enum policies; save golden fixtures from legacy traffic; record active retry/DLQ contents.

**Phase 1 — New consumers read old messages.** Deploy a canary Jackson 3 consumer capable of reading **both legacy and new JSON and type metadata**. Producers continue emitting the old payload. Watch conversion errors, duplicate rates, and DLQ depth.

**Phase 2 — All required consumers are compatible.** Roll out remaining consumers while keeping old producers. If both consumer versions share one queue, the canary must handle every remaining backlog message; never assume version-based routing.

**Phase 3 — Enable Jackson 3 producers with a compatible wire format.** Keep the old schema/aliases first, changing only the library; compare p95/p99, bytes/headers, and parse errors. If an incompatible `schemaVersion=2` must be emitted, split into **two separate changes**: library migration first, schema evolution second.

**Phase 4 — Remove legacy dependencies/bridges.** Remove Jackson 2 converters/temporary mappings only after no legacy producers, queued backlogs, retry/DLQ messages, or archives need reading under the old contract. For long-lived DLQs, keep an **offline repair tool** that understands legacy schemas instead of keeping Jackson 2 in the main app.

~~~mermaid
flowchart LR
    BASE["Lock contract & golden tests"] --> C3["Upgrade consumers to read legacy + new"]
    C3 --> COK{"Conversion/DLQ/DB healthy?"}
    COK -->|No| STOP["Halt rollout; roll back consumers"]
    COK -->|Yes| ALL["Upgrade all consumers"]
    ALL --> P3["Upgrade producers; keep wire compatible"]
    P3 --> POK{"Metrics stable?"}
    POK -->|No| REST["Revert to old producers"]
    POK -->|Yes| CLEAN["Remove bridge; evolve schema later"]
~~~

**Rule:** verifying **producer compatibility** and **consumer compatibility** are two distinct checks. If legacy consumers do not understand new headers/fields, do not turn on new producers while legacy consumers still compete on the same queue.

### 10.2. If the New Producer Needs to Send Schema v2

Do not bundle a converter upgrade with a breaking schema change in one irreversible release. Prefer one of these strategies:

- **Expand/contract:** consumers accept both v1 and v2 first, then producers emit v2; remove v1 only after legacy data is gone.
- **Versioned events:** use explicit `eventType` and `schemaVersion`, with upcasters or per-version mappers. Avoid relying on FQNs in `__TypeId__`.
- **Controlled parallel routing:** dedicated v1/v2 queues/bindings or routing keys when incompatible consumers must be isolated, while solving dual publication and idempotency.
- **Adapter separation:** a dedicated translator converting legacy messages into the new format with logging/metrics, a rollback plan, and bounded retries.

Adding a field with a safe default to a v2 DTO does not automatically guarantee backward compatibility: v1 consumers may enable `FAIL_ON_UNKNOWN_PROPERTIES` or use strict enums, custom mappers, and different signatures. Test against the **actual v1 consumer binary**.

### 10.3. Rollback Does Not Mean Restoring Failed Messages

If a new producer emits incompatible messages, rolling back the container image **does not erase those messages** from queues, DLQs, or outboxes. An old producer may also re-emit events in the old schema when an outbox relay restarts. The rollback runbook must answer:

1. Which event IDs were emitted under the new schema?
2. Which events are sitting in ready, unacked, retry, or DLQ states?
3. Can the old consumer read all pending messages after rollback?
4. Do we need to pause consumers, quarantine messages, or deploy a temporary adapter?
5. Is idempotency protection active if the same events are replayed again?

If rollback safety cannot be guaranteed, perform a **controlled roll-forward** or repair with a version capable of reading both formats. Never purge a queue to "clean up" a migration error.

## 11. Common Troubleshooting Matrix

| Post-Migration Symptom | Likely Cause | How to Verify | Remediation |
|---|---|---|---|
| `ClassNotFoundException` for `com.old...OrderCreated` | `__TypeId__` still carries legacy Java FQN | Inspect type header on failed message | Allowlist-map legacy alias/FQN → new DTO |
| `MessageConversionException` when new consumer reads old message | Different content type, type mapping, custom serializer, or JSON shape | Replay golden fixture through new converter | Preserve contract; enable compatible reader before producer |
| `ClassCastException` `byte[]` → DTO | Converter not wired to listener or unsupported content type | Check listener factory/`@RabbitListener` and raw properties | Configure matching `MessageConverter` and `contentType` |
| `NoSuchMethodError` / `NoClassDefFoundError` in Jackson | Mixed Jackson 2/3 APIs or mismatched BOM | Dependency tree, classloader, resolved artifacts | Align Boot/AMQP/Jackson; avoid forcing transitive versions |
| DTO parses, but `Instant` or `BigDecimal` changed | Mismatched mapper features/modules/formats | Compare semantic and JSON bytes against golden fixtures | Configure compatible `JsonMapper` and explicit schema |
| Unknown enum causes listener failure | Producer emitted new value not supported by consumer | Test old consumer binary against new payload | Expand/contract or versioning |
| `@RabbitHandler` not selected | Class-level handler relies on post-conversion type | Inspect headers/type mapping and method signatures | Test polymorphism, mappings, and factory |
| `__TypeId__` header untrusted | Missing trusted packages/alias mapping | Inspect exception logs and allowlist | Add exact DTO/package; **never** open `"*"` |
| Surge of DLQ messages after deploy | Consumer fails on legacy payload or error handler rejects | Correlate deploy time with conversion failures | Halt rollout, fix mapper, replay DLQ safely |
| Hot retry loop, rising CPU/broker load | Permanent parse error with `requeue=true` | Check `redelivered`, listener errors, and queue rates | Classify as fatal, bound retries, route to DLX/parking |
| Payload decoded as `Map` instead of DTO | Target type could not be inferred or missing type header | Test `converter.fromMessage` and typed listener | Configure class mapper or explicit type contract |
| `@JsonProperty` import not found | Wrongly renamed annotations to `tools.jackson.annotation` | Compile/check dependency Javadocs | Keep `com.fasterxml.jackson.annotation` per migration guide |
| Boot 4 property set, yet AMQP JSON unchanged | Converter built an internal `JsonMapper` bypassing Boot | Compare injected mapper identity/configuration | Inject Boot's auto-configured `JsonMapper` into converter |
| Deprecation warnings on Jackson 2 converter | Code still uses transitional APIs on Spring AMQP 4.x | Compiler deprecation report and code search | Migrate to `JacksonJsonMessageConverter`; schedule bridge removal |
| Message sent, yet DB not updated | Listener failed parsing before method or business exception | Trace eventId → publish → conversion → DB → ACK | Never equate publisher confirms with consumer success |

### 11.1. Failures That Surface in Unexpected Places

**Producer healthy while consumers fail:** the producer emits valid JSON, the broker sends publisher confirm ACK, and the exchange routes to the queue. `MessageConversionException` happens *later* at the listener. Dashboards tracking only publisher confirms will miss this migration failure.

**Old messages returning days later:** a TTL retry queue or parking queue may hold events created by Jackson 2. Renaming classes/packages breaks those old events on redrive even when live traffic looks healthy. Always test **redrive and aged backlogs**.

**Multiple converters in one service:** an HTTP API producer may use Jackson 3 `JsonMapper`, while a RabbitMQ listener still uses `SimpleMessageConverter` or `Jackson2JsonMessageConverter` configured on a separate factory. Verify the **exact bean active at runtime**, not only source imports.

**No immediate data loss, yet severe congestion:** infinite requeuing forces consumers to process the same bad message thousands of times, burning CPU, churning channels, and starving valid messages. Recovery policies must depend on error classification.

## 12. Preserving Reliability While Switching Converters

Although this lesson focuses on JSON, the ultimate goal remains reliable **routing, processing, ACK/retry, and DB writes**.

### 12.1. Publisher Confirms Do Not Prove Successful Deserialization

~~~mermaid
sequenceDiagram
    participant P as RabbitTemplate + JSON converter
    participant B as RabbitMQ
    participant C as @RabbitListener + JSON converter
    participant DB as Database
    P->>B: Publish JSON + headers
    B-->>P: Publisher confirm ACK
    B->>C: Delivery
    alt Valid JSON / type metadata
        C->>DB: Business COMMIT (idempotent)
        C-->>B: Consumer ACK
    else Cannot parse
        C-->>B: Reject / retry / DLQ per policy
    end
~~~

A producer missing a publisher confirm may retry and publish a duplicate. A consumer that commits to the DB and loses its connection before sending ACK may receive a redelivery. **Migrating Jackson 2 → 3 does not eliminate these failure windows**.

Keep in place:

- Stable `eventId`/`commandId` across retries and both producer versions.
- Transactional outbox when events originate from DB transactions and publish intent must not be lost.
- Consumer inbox/unique constraints or equivalent idempotency mechanisms.
- Bounded retries, backoff, and parking queues for permanent failures.
- Publisher confirms and mandatory returns to distinguish broker acceptance from actual queue routing.
- End-to-end monitoring from producer through business commit/ACK.

### 12.2. Do Not Blindly Replay the DLQ After Fixing the Converter

After fixing a class mapper, you can redrive old messages from the DLQ; however, events that entered the DLQ due to business validation failures should not be unconditionally re-sent.

Controlled redrive procedure:

1. Separate failures caused by **converter** vs. **business validation**.
2. Verify the new consumer code can parse failed payloads using golden tests.
3. Preserve `eventId`, `schemaVersion`, original payload, and correlation metadata.
4. Select a small batch and redrive through an authorized route.
5. Monitor committed effects, duplicate detection, and new DLQ entries.
6. Ramp speed gradually to avoid retry storms or overwhelming downstream capacity.

If a message is redriven weeks later, the new schema/DTO must understand the old format or have an **upcaster/version adapter**; do not rely on old classes happening to remain on the classpath.

## 13. Observability, Early Detection, and Rollout Halt Criteria

| Metric Group | What to Monitor | Why |
|---|---|---|
| **Converter** | `MessageConversionException` by queue/eventType/schemaVersion; unsupported contentType; forbidden type headers | Catch JSON/type mapper mismatches immediately in canary |
| **Publisher** | Confirm ACK/NACK/timeout, mandatory returns, outbox pending | Separate JSON encoding bugs from broker/routing issues |
| **Consumer** | Delivery/ACK/NACK, redelivery, unacked count, listener invocations | Detect consumers failing before business logic |
| **Retry/DLQ** | Retry attempts, parking queue depth, and message age | Spot poison records after deployment |
| **Business** | Committed event IDs, dedup hits, invoice/order update counts | Ensure no lost or duplicated data |
| **Runtime** | Classloading errors, Jackson2/Jackson3 warnings, heap/GC, CPU | Spot dependency drift or abnormal mapper overhead |
| **Deployment** | Version per pod, canary traffic share, % consumers upgraded | Know the exact mixed-version window |

**Never print entire payloads** on JSON errors, especially if they contain personal or payment data. Logging `eventId`, `schemaVersion`, queue, sanitized type ID, exception class, and deployment version is sufficient for most investigations.

### 13.1. Suggested Halt Thresholds

Exact thresholds depend on your SLOs, but rollouts should **stop immediately** when:

- JSON/type mapping errors spike sharply above baseline.
- DLQ/parking queue depth grows with canary traffic without a valid business reason.
- Committed event IDs fall below successful deliveries over an appropriate reconciliation window.
- Amounts, timezones, enums, or critical fields diverge between old and new consumers.
- Evidence shows consumers ACKing before completing business side effects.
- New producers emit schemas that legacy consumers still sharing a competing queue cannot parse.

An upgrade that "does not crash pods" can still **fail on data correctness**. Require business assertions and reconciled logs/metrics—not just HTTP health checks—before expanding rollout.

## 14. End-to-End Practical Exercise

**Problem:** an order service runs Spring AMQP 3.x and Jackson 2. We want to upgrade to Spring Boot 4 / Spring AMQP 4 with Jackson 3, while new consumers and old producers will coexist for several hours. Queue `orders.created.q` has a backlog, and a retry queue retains messages for up to 24 hours.

### Step 1: Capture the Old Contract

From a running producer, capture test messages **free of sensitive production data**:

~~~text
contentType: application/json
__TypeId__: com.legacy.order.events.OrderCreated
eventId: e-100
schemaVersion: 1
body: {"eventId":"e-100","orderId":"o-10","schemaVersion":1}
~~~

Include samples covering dates/times, `BigDecimal`, nulls, enums, and Unicode. Confirm real application custom serializers/modules before defining target output.

### Step 2: Build the Jackson 3 Consumer to Read Legacy Messages

Choose how to handle legacy headers:

- On a listener accepting a **concrete DTO**, inferred typing may work even when `__TypeId__` holds a different class name; **still test it**.
- With a class mapper, add an **explicit mapping** from allowed legacy tokens to the new DTO. Example:

~~~java
DefaultClassMapper mapper = new DefaultClassMapper();
mapper.setTrustedPackages("com.example.messaging.dto");
mapper.setIdClassMapping(java.util.Map.of(
        "com.legacy.order.events.OrderCreated",
        OrderCreated.class,
        "order.created.v1",
        OrderCreated.class));
mapper.afterPropertiesSet();

JacksonJsonMessageConverter converter =
        new JacksonJsonMessageConverter("com.example.messaging.dto");
converter.setClassMapper(mapper);
~~~

Because two IDs map to the same class, **do not guess via reverse mapping which alias the converter will emit** without testing. When a publisher must emit one canonical alias, use a dedicated producer mapping/serializer and assert `__TypeId__` on actual emitted messages.

### Step 3: Test Backward/Forward Compatibility

| Direction | Test | Expected Result |
|---|---|---|
| Old producer → new consumer | JSON + legacy FQN header | New consumer parses and processes accurately |
| New producer → old consumer | Defined alias or header/JSON | Enable only if old consumers truly parse it |
| Old retry/DLQ → new consumer | Payloads aged 24 hours | Redrives and deduplicates cleanly |
| New consumer → DB | Valid/duplicate events | Exactly one business effect per `eventId` |
| Malformed JSON → handler | Broken JSON structure | Error classified; no infinite retry |
| Forbidden type → handler | Untrusted `__TypeId__` | Safely rejected/quarantined |

### Step 4: Canary Deployment

Keep old producers running; deploy one new consumer in a controlled environment and watch mapping failures and the DLQ. Once verified that new consumers handle backlog/legacy messages, roll out to all consumers. **Only afterward** switch producers to Jackson 3 with a compatible wire schema.

### Step 5: Remove the Bridge

Only after no old producers remain, retry/DLQ/backups are resolved, and no legacy FQNs appear on the live path should you remove compatibility mappers/dependencies. Record a review date and owner in the ADR/upgrade log.

## 15. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "Just change the import from `Jackson2JsonMessageConverter` to `JacksonJsonMessageConverter` and you're done" | You must also handle mapper types, runtime dependencies, JSON defaults, consumer wiring, and wire compatibility |
| "Spring AMQP 4.0 already deleted all Jackson 2 APIs" | Starting in 4.0 they are **deprecated for removal**; check your target patch/branch to see whether they remain |
| "Jackson 3 keeps every class in `com.fasterxml.jackson` as before" | Many modules moved to `tools.jackson`; annotations are a key exception |
| "Boot 4's `JsonMapper` auto-configures every manually created converter" | Manually instantiated mappers can have different defaults; inject the configured mapper |
| "`spring.jackson.use-jackson2-defaults` guarantees identical JSON" | Only assists Boot mapper defaults; custom code/modules must still be tested |
| "If a message is JSON, every consumer can read it" | Content type, charset, schema, type headers, and custom converters all matter |
| "`__TypeId__` should contain the FQN for easier debugging" | FQNs couple services to Java packages; aliases/schema versions are far more stable |
| "With `@RabbitListener(OrderCreated)`, type headers don't matter" | Inferred typing is conditional; direct converters, interfaces, and class-level handlers behave differently |
| "Trust all `*` to fix type errors" | Widens the deserialization attack surface; allowlist mappings are safer |
| "Seeing confirm ACK means the Jackson 3 migration succeeded" | Broker publish ACK does not prove consumer deserialization or DB commit |
| "A 1-pod canary on 1 queue only reads messages from the canary producer" | Competing consumers pull from the shared queue regardless of version |
| "Rolling back the image restores all messages" | New messages are already in queues/outboxes/DLQs; you need contract rollback and a repair plan |
| "Keeping Jackson 2 indefinitely on Boot 4 is a standard strategy" | Deprecated bridges are temporary migration aids only |

## 16. Pre-Closure Upgrade Checklist

1. **Version line:** Spring Boot, Spring AMQP, Framework, and Java are aligned per BOM/release notes.
2. **Resolved dependencies:** Actual runtime classpath verified for Jackson 2/3, module versions, and zero conflicts.
3. **Producer converter:** `RabbitTemplate` uses `JacksonJsonMessageConverter` with a properly configured `JsonMapper`.
4. **Consumer converter:** `@RabbitListener` factories/overrides use the right bean; no unintended `SimpleMessageConverter` remains.
5. **Type mapping:** `__TypeId__`/collection headers use aliases and trusted packages; legacy FQNs have a support/removal plan.
6. **Wire contract:** UTF-8, `contentType`, `schemaVersion`, `eventId`, null/enum/date/decimal, and field naming pass golden tests.
7. **Custom Jackson modules:** All required serializers/deserializers/mix-ins migrated and registered properly.
8. **Mixed-version tests:** Old → new and new → old pass when required by rollout; aged backlog/DLQ payloads tested too.
9. **Integration tests:** Real broker verifies exchange/queue/binding, listener conversion, business commit, and ACK.
10. **Failure handling:** Malformed/untrusted messages do not hot-requeue; DLQ has a safe recovery path.
11. **Idempotency:** Duplicates from timeouts/redeliveries never double-write DB state or repeat business API calls.
12. **Observability:** Conversion failure rates, type headers, `schemaVersion`, publisher outcomes, retry/DLQ, and business outcomes have dashboards/alerts.
13. **Rollout:** Consumer-first order, canary metrics, feature flags, and a rollback/roll-forward playbook with an owner.
14. **Cleanup:** Remove Jackson 2 compatibility modules and mapper bridges once legacy data is gone to avoid lingering deprecated debt.

### Official Documentation for Exact Version Cross-Checking

- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): Jackson 2 converter, type inference, and headers.
- [Spring AMQP 4.0 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): Jackson 3 converter and Jackson 2 API deprecation.
- [Spring AMQP — JacksonJsonMessageConverter Javadoc](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/converter/JacksonJsonMessageConverter.html): constructors with `JsonMapper`, trusted packages.
- [Spring AMQP — DefaultJacksonJavaTypeMapper Javadoc](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/converter/DefaultJacksonJavaTypeMapper.html): type ID mapping, type precedence, and trusted packages.
- [Spring AMQP — DefaultClassMapper Javadoc](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/converter/DefaultClassMapper.html): alias → class, default type, `afterPropertiesSet`.
- [Spring Boot 4.0 Migration Guide — Jackson](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide#upgrading-jackson): `tools.jackson`, compatibility properties, `spring-boot-jackson2` bridge.
- [Spring Boot — JSON](https://docs.spring.io/spring-boot/reference/features/json.html): auto-configured `JsonMapper`, modules, and Jackson 2 compatibility.
- [Jackson 3 Support in Spring](https://spring.io/blog/2025/10/07/introducing-jackson-3-support-in-spring/): principles for Jackson 2/3 coexistence and migration direction.

**Conclusion:** Migrating Jackson 2 → Jackson 3 converters is not just swapping a class name. Identify your exact **Spring AMQP 3.x/4.x and Spring Boot 3.x/4.x line**, replace `Jackson2JsonMessageConverter` with `JacksonJsonMessageConverter` backed by a properly configured Jackson 3 `JsonMapper`, treat **JSON bytes + `contentType` + type aliases/`schemaVersion`** as a stable contract, and test **bidirectionally** while producers/consumers run mixed versions. Deploy compatible consumers before producers, account for backlogs/retry/DLQ, safeguard trusted packages and idempotency, and retire the Jackson 2 bridge once legacy data is proven safely handled.
