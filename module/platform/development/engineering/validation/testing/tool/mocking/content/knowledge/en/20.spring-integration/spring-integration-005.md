# Dependency Injection with Qualifiers, Bean Names, and Multiple Implementations

When a Spring application has multiple beans implementing the same interface, injecting dependencies by **type** is no longer enough to select the exact object needed. For example, both `EmailSender` and `SmsSender` implement `MessageSender`. A billing service must only send notifications by email, whereas an authentication service might prefer SMS. If the wrong bean is selected, the program may still compile and unit tests using mocks may still pass, yet runtime behavior when Spring boots the application will be wrong.

Spring supports identifying dependencies via **bean names**, `@Qualifier`, `@Primary`, and candidate selection rules. With Mockito, there is a separate question: **which mock gets injected into the class under test?** Using pure Mockito `@Mock` differs from replacing a bean inside an `ApplicationContext` with `@MockitoBean` (or `@MockBean` in older Spring Boot versions).

This lesson belongs to the **Spring Integration** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice testable design via constructor injection, configuring multiple implementations, using mocks/stubs to isolate external ports, verifying Spring wiring with context tests, applying matchers and just-enough `verify` checks, and avoiding turning tests into fragile mirrors of internal DI wiring.

## 1. Background Scenario: One Interface, Two Implementations

Suppose an application has two notification channels:

```java
interface MessageSender {
    String send(String recipient, String message);
}

final class EmailSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        // Illustrative logic: real app might call an external email service.
        return "EMAIL:" + recipient + ":" + message;
    }
}

final class SmsSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        // Illustrative logic: real app might call an SMS gateway.
        return "SMS:" + recipient + ":" + message;
    }
}
```

A service needs to send via email:

```java
final class OrderNotificationService {
    private final MessageSender sender;

    OrderNotificationService(MessageSender sender) {
        this.sender = sender;
    }

    String notifyPaid(String recipient, String orderId) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("recipient is required");
        }
        return sender.send(recipient, "Order " + orderId + " paid");
    }
}
```

`OrderNotificationService` does not care about SMTP/SMS details and is easy to unit test because it only depends on `MessageSender`. However, when Spring must instantiate it for real, it needs to know **which of the two `MessageSender` beans belongs to this service**.

Diagram:

```mermaid
flowchart TD
    A["OrderNotificationService"] --> B{"Which MessageSender does Spring pick?"}
    B --> C["emailSender : MessageSender"]
    B --> D["smsSender : MessageSender"]
    C --> E["Send email"]
    D --> F["Send SMS"]
    G["@Qualifier or @Bean configuration"] --> B
```

**Two concerns must be separated:**

1. **Selecting the dependency in Spring:** when creating `OrderNotificationService`, the container picks the right bean.
2. **Verifying behavior in tests:** once the service has its dependency, Mockito verifies the service calls the right API/arguments and returns the expected result.

A unit test instantiating `new OrderNotificationService(mockSender)` solves the second concern, but **does not prove Spring chooses the right bean for the first concern**.

## 2. How Does Spring Resolve Dependencies by Type?

In constructor injection, Spring uses the parameter type to look up a suitable bean. If there is only **one** `MessageSender` bean, Spring can usually inject it directly. If there are **two matching beans**, the selection may need additional hints.

| Situation | Typical Behavior |
| --- | --- |
| No bean matches the type | Required dependency cannot be satisfied; typically leads to `NoSuchBeanDefinitionException`/`UnsatisfiedDependencyException` during context creation |
| Exactly one matching bean | Injects that bean |
| Multiple beans with no clear disambiguation criteria | Non-unique resolution error, typically `NoUniqueBeanDefinitionException` |
| One candidate selected by a matching qualifier | Injects the selected candidate once ambiguity is resolved |
| One `@Primary` candidate for a single dependency | Can prioritize the primary bean |
| Multiple candidates injected into `List<MessageSender>` or `Map<String, MessageSender>` | Spring can collect the candidates instead of picking only one |

Spring's rules have further nuances such as `@Priority`, field/parameter name matching, and application context configuration. Therefore, **never build a design assuming an accidental variable name matching a bean name will always win**. When selecting an implementation is an important requirement, make it explicit via a qualifier or `@Bean` configuration.

## 3. Where Do Bean Names Come From?

A *bean name* is the identifier Spring uses to manage a bean definition in the `ApplicationContext`. This name is distinct from the Java type name.

### 3.1. Naming Explicitly with `@Component`

```java
import org.springframework.stereotype.Component;

@Component("emailSender")
class SpringEmailSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        return "EMAIL:" + recipient + ":" + message;
    }
}

@Component("smsSender")
class SpringSmsSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        return "SMS:" + recipient + ":" + message;
    }
}
```

If these classes fall within component scanning scope, Spring creates two beans with the declared names. There is no need to rely on default class-name-to-bean-name rules.

### 3.2. Naming with `@Bean`

When configuring in Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SenderConfiguration {
    @Bean("emailSender")
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }
}
```

Here, the bean names are explicitly assigned as `emailSender` and `smsSender`. If no name is declared on `@Bean`, the default name is usually the **factory method name**.

The `@Component` and `@Bean` approaches are **alternative configuration options** in this example. Do not place `SpringEmailSender`, `SpringSmsSender`, and `SenderConfiguration` into the same context scope if they all define beans named `emailSender` and `smsSender`; name collisions can cause errors or unintended overriding depending on configuration.

### Is a Bean Name a Qualifier?

Spring can use a bean name as a fallback qualifier match value. That is why `@Qualifier("emailSender")` typically selects the bean named `emailSender`. Conceptually, however, **a qualifier is a candidate-filtering criterion**, not just a "bean-name lookup command"; a custom qualifier can be assigned to multiple beans and still require further disambiguation.

## 4. `@Qualifier` on Constructors: Selecting the Right Implementation

With two beans sharing an interface, a clear way to express intent is placing a qualifier at the **dependency injection point**:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class QualifiedOrderNotificationService {
    private final MessageSender sender;

    // Single constructor, so @Autowired is optional in modern Spring.
    QualifiedOrderNotificationService(
        @Qualifier("emailSender") MessageSender sender
    ) {
        this.sender = sender;
    }

    String notifyPaid(String recipient, String orderId) {
        return sender.send(recipient, "Order " + orderId + " paid");
    }
}
```

In a context containing both `emailSender` and `smsSender`, Spring knows it needs the candidate matching qualifier `emailSender`. This fits when **every instance of `QualifiedOrderNotificationService` created by Spring must use email**.

**Note on annotation scope:** Spring processes `@Qualifier` when **Spring itself performs injection**. If a test writes:

```java
MessageSender senderMock = mock(MessageSender.class);
QualifiedOrderNotificationService service =
    new QualifiedOrderNotificationService(senderMock);
```

the Java constructor still accepts whatever argument is passed. The `@Qualifier` annotation does not automatically replace `senderMock` with a bean from a context, because the test did not ask Spring to instantiate the service.

### Should You Inject Dependencies via Fields?

```java
@Autowired
@Qualifier("emailSender")
private MessageSender sender;
```

Spring supports this style, yet **constructor injection** is usually easier to test: dependencies are required, visible in the constructor API, compatible with `final` fields, and require no Spring context for unit tests. In applications with multiple implementations, declaring qualifiers on the constructor makes the bean-selection policy clear right at the dependency boundary.

## 5. Using `@Bean` Methods with Qualifiers on Parameters

You do not have to annotate service classes with `@Service` and component-scan them. Objects can be wired inside a `@Configuration`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class NotificationWiring {
    @Bean("emailSender")
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }

    @Bean
    OrderNotificationService orderNotificationService(
        @Qualifier("emailSender") MessageSender sender
    ) {
        return new OrderNotificationService(sender);
    }
}
```

This is a **complete, standalone configuration** separate from `SenderConfiguration` in Section 3. In `NotificationWiring`, Spring knows precisely to pass the `emailSender` bean to the service. The `OrderNotificationService(MessageSender sender)` constructor needs no Spring annotations because bean selection lives in the `@Bean` method's parameter.

The two organizational styles carry different design implications:

- **Qualifier on the constructor:** the service class declares its own implementation-selection policy when Spring constructs it.
- **Qualifier on the `@Bean` method:** the wiring decision sits at the *composition root*; the service class stays plain Java with fewer Spring dependencies.

If you want to reuse `OrderNotificationService` outside Spring, the second style keeps the business class cleaner. What matters is choosing one clear place for the implementation-selection decision instead of relying on accidental field names.

## 6. `@Primary`: Choosing a Default for a Single Dependency

If most places needing `MessageSender` should use email, email can be marked as the preferred bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
class PrimarySenderConfiguration {
    @Bean("emailSender")
    @Primary
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }
}
```

An injection point without an explicit qualifier:

```java
OrderNotificationService service(MessageSender sender) {
    return new OrderNotificationService(sender);
}
```

causes Spring to prefer `emailSender` when there is a single matching primary bean. This illustrative snippet is the signature of a `@Bean` method (for example, inside a matching `@Configuration`), not a standalone Java method managed automatically by Spring.

**Important limitations of `@Primary`:**

1. `@Primary` mainly affects requests for **a single candidate**. If a consumer asks for all implementations as a collection, primary does not exclude the other beans.
2. `@Qualifier("smsSender")` at an injection point still requires the bean matching that qualifier; `@Primary` on email **does not override qualifiers**.
3. If multiple primary beans satisfy a single dependency, resolution can still be ambiguous.
4. `@Primary` poorly expresses the requirement "this service **must** use SMS"; an explicit `@Qualifier` is clearer there.

**Selection rule:** use `@Primary` for a truly meaningful context-wide default; use `@Qualifier` when a specific consumer needs a different implementation, or when the choice itself is part of the contract.

## 7. Custom Qualifiers Are Not Necessarily Bean Names

`@Qualifier` can describe a **group of candidates**, not just a single unique name. For example:

```java
@Bean("emailSender")
@Qualifier("external")
MessageSender emailSender() {
    return new EmailSender();
}

@Bean("smsSender")
@Qualifier("external")
MessageSender smsSender() {
    return new SmsSender();
}
```

These are two methods inside a `@Configuration` class with `@Bean` and `@Qualifier` imported. Both beans carry the `external` qualifier. If a constructor asks for:

```java
SomeService(@Qualifier("external") MessageSender sender) {
    // ...
}
```

then **two candidates still match** the `external` condition. The qualifier filtered candidates without necessarily narrowing down to one bean. You may need a more specific qualifier, an appropriate `@Primary`, or a design adjustment.

In large projects, you can define custom qualifier annotations conveying business meaning, such as `@TransactionalSender` or `@SmsChannel`, rather than repeating string literals across classes. Still, only do this when multiple injection points share the rule; there is no need to invent a new annotation for every bean.

## 8. Injecting Multiple Implementations: `List`, `Set`, and `Map`

Sometimes an application needs **all sending channels**, rather than choosing one. Spring supports injecting collections of beans of the same type:

```java
import java.util.List;
import java.util.Map;

final class SenderCatalog {
    private final List<MessageSender> senders;
    private final Map<String, MessageSender> sendersByBeanName;

    SenderCatalog(
        List<MessageSender> senders,
        Map<String, MessageSender> sendersByBeanName
    ) {
        this.senders = List.copyOf(senders);
        this.sendersByBeanName = Map.copyOf(sendersByBeanName);
    }

    int count() {
        return senders.size();
    }

    MessageSender byName(String beanName) {
        MessageSender sender = sendersByBeanName.get(beanName);
        if (sender == null) {
            throw new IllegalArgumentException("Unknown sender: " + beanName);
        }
        return sender;
    }
}
```

And configuration:

```java
@Bean
SenderCatalog senderCatalog(
    List<MessageSender> senders,
    Map<String, MessageSender> sendersByBeanName
) {
    return new SenderCatalog(senders, sendersByBeanName);
}
```

This `@Bean` method can go into `NotificationWiring` from Section 5. When both `emailSender` and `smsSender` beans exist:

- `List<MessageSender>` receives all type-matching implementations. If **ordering** is required, use mechanisms such as `@Order`/`Ordered` or sort explicitly; do not assume order based on bean names.
- `Set<MessageSender>` can also be used to collect matching beans when appropriate.
- `Map<String, MessageSender>` typically holds **bean name → bean instance** pairs, useful when logic looks up beans by configuration name.
- `@Primary` **does not collapse the list to a single bean**; it relates to choosing a single candidate.

**Design warning:** Bean names are DI configuration details. If the string `"emailSender"` is persisted into a database, message payload, or public API as a business code, renaming a bean can accidentally break contracts. For business routing, define a dedicated key type (such as an enum `DeliveryChannel.EMAIL`/`SMS`) and build a registry with explicit mappings.

## 9. Pure Mockito Unit Test: Testing Behavior, Not Spring Wiring

For `OrderNotificationService` in Section 1, a unit test needs no Spring context:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderNotificationServiceUnitTest {
    @Mock
    MessageSender sender;

    @Test
    void delegatesToSenderWithCorrectBusinessData() {
        when(sender.send("user@example.test", "Order O-42 paid"))
            .thenReturn("ACCEPTED");

        OrderNotificationService service =
            new OrderNotificationService(sender);

        assertEquals("ACCEPTED",
                     service.notifyPaid("user@example.test", "O-42"));
        verify(sender).send("user@example.test", "Order O-42 paid");
    }
}
```

This test is valuable:

- Isolates `MessageSender` with a mock.
- Verifies the service builds the right message and returns what the dependency provides.
- Opens no HTTP gateway, database, or application context.

Yet **it does not verify** that the real application injects the `emailSender` bean instead of `smsSender`. The test passed `sender` directly into the constructor, so Spring's bean selection rules never ran.

That is not a flaw: **unit tests and wiring tests protect two different contracts**. Do not force every unit test to run a Spring context just to create a mock.

## 10. How `@Mock` and `@InjectMocks` Differ from Context Mock Beans

| Tool | Who Manages It? | Should Be Used To |
| --- | --- | --- |
| `@Mock` | Mockito (e.g., via `MockitoExtension`) | Create fake dependencies in pure unit tests |
| `@InjectMocks` | Mockito attempting to inject mocks/spies into a target object | Convenient for some unit tests, though not a replacement for explicit constructor injection |
| `@Autowired` | Spring `ApplicationContext` | Retrieve a bean managed by the context |
| `@MockitoBean` | Spring Test bean-override infrastructure | Replace or create a Mockito bean in the test context per override policy |
| `@MockBean` | Spring Boot test support in versions still providing it | Legacy way to replace a bean in a Boot test context |

**Two common misconceptions:**

1. A `@Mock MessageSender sender` field does not automatically become a Spring bean. If the service is created by Spring and `@Autowired` from the context, it will not normally receive this pure Mockito mock just because the field shares a name.
2. `@InjectMocks` uses Mockito's injection rules, **not Spring's bean resolution with `@Qualifier`, `@Primary`, and bean names**. Using it in a unit test may pass while proving nothing about Spring wiring.

For a service with a single constructor, writing `new OrderNotificationService(sender)` in the test is usually more transparent than `@InjectMocks`: readers know exactly which mock is passed in.

## 11. Context Test: Replacing the **Exact Bean** with `@MockitoBean`

If the goal is to verify that `NotificationWiring` in Section 5 truly selects email, we need a test that boots a Spring context. Spring Framework **6.2 and later** includes `@MockitoBean` in package `org.springframework.test.context.bean.override.mockito`.

Example using JUnit Jupiter and Spring Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(NotificationWiring.class)
class NotificationWiringTest {
    @MockitoBean(name = "emailSender", enforceOverride = true)
    MessageSender emailSender;

    @Autowired
    OrderNotificationService service;

    @Test
    void springInjectsReplacedEmailBeanIntoService() {
        when(emailSender.send("user@example.test", "Order O-42 paid"))
            .thenReturn("ACCEPTED");

        assertEquals("ACCEPTED",
                     service.notifyPaid("user@example.test", "O-42"));

        verify(emailSender).send("user@example.test", "Order O-42 paid");
    }
}
```

Assuming `NotificationWiring` and the dependent classes from Sections 1/5 are on the test classpath. There is no need to boot an entire Spring Boot application; `@SpringJUnitConfig` loads the specified test configuration.

What this test proves:

1. `NotificationWiring` declares two beans of type `MessageSender`.
2. `@MockitoBean(name = "emailSender", enforceOverride = true)` asks to **replace the existing bean named `emailSender`** with a Mockito mock. Depending on version configuration, `enforceOverride = true` requires the target bean to exist instead of silently creating a new one.
3. Spring constructs `OrderNotificationService` via the `@Bean` method with `@Qualifier("emailSender")`.
4. The service receives the exact mock replacing the email bean; calling `notifyPaid(...)` reaches that mock.
5. `verify(emailSender)...` protects the boundary between Spring wiring and expected interaction.

This test verifies a **wiring contract**, not the behavior of a real email gateway. Mocks avoid I/O; if you need to prove SMTP/HTTP actually succeeds, write an appropriate integration/contract test at a different boundary.

### Why Specify the Bean Name Explicitly?

When a context has multiple `MessageSender` beans, a type-only override may fail to identify the target. Specifying `emailSender` clarifies which bean to replace, avoiding cases where **a test accidentally mocks SMS while thinking it is mocking email**. Setting `enforceOverride = true` also catches configuration renames that stop the override from hitting the intended target.

**Version note:** `@MockitoBean` belongs to **Spring Test** on versions supporting the bean override mechanism, not to Mockito Core. If your project uses an older Spring Framework/Spring Boot lacking this API, see the next section and verify your project's dependencies; do not assume `@MockitoBean` is on the classpath merely by adding the import.

## 12. Older Spring Boot Projects: `@MockBean` and Version Migration

In earlier generations of Spring Boot tests before `@MockitoBean`, developers commonly used:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@MockBean(name = "emailSender")
MessageSender emailSender;
```

`@MockBean` is the Spring Boot API to add/replace a Mockito mock in the context. In newer Spring Boot lines starting at **3.4**, this annotation is marked **deprecated** to point toward Spring Framework's `@MockitoBean`; in later lines, availability depends on the version the project uses.

Points to protect during migration **go beyond renaming the annotation**:

- Check the package: `org.springframework.test.context.bean.override.mockito.MockitoBean` vs. `org.springframework.boot.test.mock.mockito.MockBean`.
- Identify target beans by name/qualifier when multiple implementations exist.
- Check **replace-only** vs. **replace-or-create** semantics. `@MockitoBean` may create a new bean by default in some scenarios, whereas `enforceOverride = true` requires overriding an existing bean.
- Re-run dedicated wiring tests, because merely creating a new mock bean **does not prove** the old bean was replaced in the right spot.
- Do not use both annotations to replace **the same bean** inside the same test context, as this can cause configuration conflicts.

No single annotation snippet fits every Spring version. Choose the API matching your project's BOM and design tests verifying that the **intended target bean is actually injected into the SUT**.

## 13. `@MockitoBean` by Name, Qualifier, and Field Name

In a test context with multiple beans of the same type, prefer explicit identification:

```java
@MockitoBean(name = "smsSender", enforceOverride = true)
MessageSender smsSender;
```

Or when the test uses an explicit qualifier:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
@Qualifier("emailSender")
MessageSender emailSender;
```

Spring Test can use qualifiers and, when no other qualifier is present, the field name as a fallback criterion to select the bean to override. Still, **do not assume renaming a field variable is always harmless**: in contexts with multiple beans, field names can affect which bean is selected, and can also affect reuse of cached test contexts.

**Recommendation for multiple implementations:** use `name = "..."` or `@Qualifier("...")` consistently across tests, especially if the SUT has environment-dependent wiring paths. That way, the override target does not depend on an arbitrary field name.

### Why Is `enforceOverride = true` Important?

If a bean name changes from `emailSender` to `mailSender` while a test still declares `@MockitoBean(name = "emailSender")` with creation allowed, the test context can **gain an extra new mock** instead of replacing the expected real bean. The test might then fail due to ambiguity or, worse, mislead you about what is being tested.

With the require-existing-bean policy:

```java
@MockitoBean(name = "emailSender", enforceOverride = true)
MessageSender emailSender;
```

if the target bean does not exist or is incompatible, test context creation fails early rather than silently registering another bean. This is a very useful **fail-fast** check for wiring tests.

## 14. Proving the Right Bean Was Injected: Don't Just Assert the Mock Exists

The following test is too weak:

```java
@MockitoBean(name = "emailSender")
MessageSender emailSender;

@Test
void beanExists() {
    assertNotNull(emailSender);
}
```

It only shows that the test field received a mock; it does not tell you which bean the service is configured to use, or whether the business method invokes that mock.

**A more meaningful check:**

```java
when(emailSender.send("user@example.test", "Order O-42 paid"))
    .thenReturn("ACCEPTED");

assertEquals("ACCEPTED",
             service.notifyPaid("user@example.test", "O-42"));
verify(emailSender).send("user@example.test", "Order O-42 paid");
```

This snippet lives inside `NotificationWiringTest` after creating the context and autowiring the service. If Spring mistakenly picked `smsSender`, the service would not hit the `emailSender` stub and the test would normally fail to receive `"ACCEPTED"`; `verify` also reveals the absence of the expected email mock call.

For a test meant solely to verify a **wiring decision**, there is no need to verify every method on the service or every other bean in the context. One business path capable of distinguishing the right from the wrong implementation is enough.

## 15. Multiple Implementations and Mockito in the Same Test: Common Errors

| Error | Cause or Consequence | Resolution |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` when injecting `MessageSender` | Multiple beans of the same type without clear selection rules | Explicit `@Qualifier`, meaningful `@Primary`, or select inside `@Bean` method |
| `NoSuchBeanDefinitionException` with `@Qualifier("email")` | Desired bean/qualifier is absent from context | Check bean names, scanning/config, and qualifier annotations |
| Context test creates mock yet service calls real bean | Wrong bean mocked or service instantiates dependency with `new` | Override the exact name; use constructor/factory injection |
| `@Mock` appears in test yet `@Autowired` SUT does not use it | Mockito mock is not automatically registered in Spring context | Use appropriate `@MockitoBean`/`@MockBean`, or pure unit test with `new SUT(mock)` |
| `@InjectMocks` treated as testing `@Qualifier` | Mockito injection is not Spring bean resolution | Write a Spring context test if the qualifier is a contract to verify |
| `@Primary` used in place of all qualifiers | A consumer needing SMS receives primary email instead | Place explicit qualifiers at injection points |
| Using `@Qualifier("external")` on two beans expecting one to win | Qualifier can match multiple candidates | Use a precise identifier or refine policy |
| Test relies on field name `sender` for Spring auto-selection | Variable rename or build config changes resolution | Declare explicit `@Qualifier`/bean names |
| `@MockitoBean` missing from classpath | Spring Test version too old or wrong dependencies | Pick version-appropriate API; do not mix dependencies manually |
| New mock created instead of replacing existing bean | Replace-or-create mode defeats wiring test intent | Specify name clearly; use `enforceOverride = true` when checking an existing bean |
| Verifying every bean in `Map<String, Sender>` | Test couples to registry structure and non-contract order | Assert business routing only; avoid redundant verifications |
| Field `@Qualifier` with Lombok-generated constructor expected to propagate | Field annotations are not necessarily copied to constructor parameters | Inspect generated constructor or write explicit constructor/`@Bean` injection |

### Note on Spring Proxies and AOP

A bean may be wrapped by Spring in a proxy for transactions, caching, security, or other mechanisms. Replacing a bean with a mock for a wiring test can remove real behavior or change how advice/proxies are applied in the test. Therefore:

- Use mock beans to isolate dependencies and verify the service calls the right port.
- If the goal is to prove `@Transactional`, security, caching, or retries work for real, write tests with those real infrastructure components rather than replacing all of them with mocks.
- If you need to keep a bean's real logic and only observe/intercept part of it, `@MockitoSpyBean` can help in supported Spring versions, though unstubbed methods may execute for real; with spies, usually prefer `doReturn(...).when(spy)...` to avoid executing methods during setup.

Mocks and spies are **tools for different test contracts**; do not use a spy merely to make a "more realistic context" without understanding side effects.

## 16. When Tests Need to Choose an Implementation by Business Logic

Not every multi-implementation scenario needs a static qualifier. If users choose email or SMS per request, the service must **dispatch across multiple implementations**:

```java
enum DeliveryChannel { EMAIL, SMS }

final class MultiChannelService {
    private final MessageSender email;
    private final MessageSender sms;

    MultiChannelService(MessageSender email, MessageSender sms) {
        this.email = email;
        this.sms = sms;
    }

    String dispatch(
        DeliveryChannel channel, String recipient, String message
    ) {
        return switch (channel) {
            case EMAIL -> email.send(recipient, message);
            case SMS -> sms.send(recipient, message);
        };
    }
}
```

Spring configures each dependency explicitly:

```java
@Bean
MultiChannelService multiChannelService(
    @Qualifier("emailSender") MessageSender email,
    @Qualifier("smsSender") MessageSender sms
) {
    return new MultiChannelService(email, sms);
}
```

Place this `@Bean` method inside `NotificationWiring`, where the context has both email and SMS beans. `MultiChannelService` does not know Spring's bean names; it works with the business enum `DeliveryChannel`. That allows refactoring bean names without modifying API data or routing logic.

### Unit Test Checking Routing Without a Context

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.anyString;

class MultiChannelServiceTest {
    @Test
    void choosingEmailDoesNotSendSms() {
        MessageSender email = mock(MessageSender.class);
        MessageSender sms = mock(MessageSender.class);
        MultiChannelService service = new MultiChannelService(email, sms);

        when(email.send("user@example.test", "Paid"))
            .thenReturn("EMAIL_OK");

        assertEquals(
            "EMAIL_OK",
            service.dispatch(
                DeliveryChannel.EMAIL, "user@example.test", "Paid"
            )
        );

        verify(email).send("user@example.test", "Paid");
        verify(sms, never()).send(anyString(), anyString());
    }
}
```

This test proves **enum-based routing inside the service**. It does not prove Spring bean names/qualifiers are wired properly; a separate context test is needed if that is a risk to guard against.

In a scenario forbidding any interaction with SMS when email is chosen, `verify(sms, never()).send(...)` can be replaced by `verifyNoInteractions(sms)`. The former forbids the `send` method; the latter forbids every method on the SMS mock. Choose the exact **negative scope** belonging to the contract; do not tighten it merely because the API exists.

## 17. Sustainable Testing Strategy When Spring Has Multiple Beans

An effective test suite usually has complementary layers:

| Test Layer | Goal | Main Tools | What Not to Repeat |
| --- | --- | --- | --- |
| **Pure Java/Mockito unit test** | Service logic, data sent to dependencies, branches, exceptions | `new Service(mock)`, `@Mock`, stubbing, `verify`/`ArgumentCaptor` | No need to build an `ApplicationContext` |
| **Narrow Spring wiring test** | Which bean/qualifier/primary is actually injected; right bean overridden | `@SpringJUnitConfig` or suitable slice test, `@MockitoBean` by name | No need to re-test every business calculation |
| **Integration/contract test** | Real communication, transactions, HTTP, database, message broker | Real infrastructure or dedicated test environment | Never use mocks to claim external systems are verified |

Benefits of this split:

1. **Fast and easy to debug:** most tests only create Java objects + Mockito mocks.
2. **Catches configuration errors:** focused wiring tests catch changes to qualifiers, bean names, and `@Primary`.
3. **Resilient to refactoring:** avoids checking internal Spring details or call ordering outside requirements.
4. **No over-mocking:** runtime-related properties are verified at the proper layer.

### Pre-Completion Checklist

1. How many beans implement the interface? Are they created via `@Component` or `@Bean`?
2. Which bean names are explicit and which are defaults? Are any names colliding?
3. Does the consumer need **one** implementation or **all** as a `List`/`Map`?
4. If one is needed, is the selection rule `@Qualifier`, `@Primary`, or `@Bean` configuration?
5. If choosing dynamically by business logic at runtime, should both be injected and dispatched via enum/registry?
6. Do existing unit tests confuse passing mocks directly with Spring selecting beans?
7. If a context test is needed, does `@MockitoBean` target the exact **bean name**? Is `enforceOverride = true` needed?
8. Does the project support `@MockitoBean`, or is it using `@MockBean` on an older Spring Boot?
9. Does the test verify a behavior capable of distinguishing whether the **right or wrong bean was injected**?
10. Can any `verify`, matchers, or bean-name checks outside the contract be removed?

## 18. Self-Check Questions

**Question 1.** There are two beans, `emailSender` and `smsSender`, both implementing `MessageSender`. Why can the constructor `MyService(MessageSender sender)` prevent the context from starting?

**Answer:** Because injection by type finds two candidates without a clear unique selection rule. A qualifier, meaningful primary, or another configuration is needed to disambiguate.

**Question 2.** Does `@Primary` on `emailSender` cause `List<MessageSender>` to contain only email?

**Answer:** No. `@Primary` mainly assists in selecting a single dependency; collections can still receive all matching beans.

**Question 3.** Does a unit test creating `new OrderNotificationService(mockSender)` prove that Spring picks `@Qualifier("emailSender")` properly?

**Answer:** No. The test passes the mock directly through the constructor and does not run Spring's bean resolution. Verifying wiring requires an appropriate Spring context test.

**Question 4.** When a Spring context has two beans of the same type, why is `@MockitoBean(name = "emailSender", enforceOverride = true)` useful?

**Answer:** It targets the exact bean to replace and requires that bean to already exist. If the bean name changes or configuration breaks, the test tends to fail early rather than creating an off-target mock.

**Question 5.** Can `@Mock` and `@MockitoBean` be used completely interchangeably?

**Answer:** No. `@Mock` creates a Mockito mock for unit tests, whereas `@MockitoBean` is used by Spring Test to override a bean inside an `ApplicationContext`.

**Question 6.** Two beans both carry `@Qualifier("external")`. Does a parameter `@Qualifier("external") MessageSender sender` guarantee unique selection?

**Answer:** Not yet. The qualifier matches both beans, so ambiguity can remain. Further differentiation or more specific selection is needed.

**Question 7.** A service selects the EMAIL/SMS channel based on a request. Should the bean name string be stored in the request to look up beans by name?

**Answer:** Usually no. Use an explicit business code such as `DeliveryChannel` and a registry/dispatcher wired via DI. Bean names are configuration details, not API contracts by default.

**Question 8.** Why should you avoid enabling the full `ApplicationContext` for every Mockito unit test?

**Answer:** Because most logic can be tested quickly using constructor injection and mocks; context tests should focus on Spring wiring and integrations requiring verification, reducing execution time and refactoring fragility.

**Key takeaway:** With multiple implementations of the same interface, Spring must pick beans by **type and disambiguation rules**. Use `@Qualifier` when a consumer requires a specific bean, `@Primary` for a genuinely appropriate default, and `List`/`Map` when multiple implementations are needed; give beans explicit names whenever wiring matters. Mockito's `@Mock` tests service behavior **outside Spring**, while `@MockitoBean`/`@MockBean` belong to **test contexts** to replace Spring-managed beans. Test at the right layer, mock the right beans, and verify just enough so Java/Spring tests stay accurate and maintainable.
