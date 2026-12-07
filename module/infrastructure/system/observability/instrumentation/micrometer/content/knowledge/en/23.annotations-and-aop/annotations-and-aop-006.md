# Argument Tags with `@MeterTag` and Supported Resolution Mechanisms

`@MeterTag` lets you extract tag values from the arguments of a method instrumented with annotations such as `@Timed` or `@Counted`. Instead of attaching a fixed tag value, the aspect reads the parameter when the method is called, converts the parameter into a string via the configured resolution mechanism, and adds that key-value pair to the meter.

For this mechanism to work, the annotation must be processed by the corresponding aspect and the aspect must be registered in the Spring context. `@MeterTag` by itself neither creates a meter nor triggers AOP. When using dynamic tags, map arguments to a small, stable set of values; do not put user IDs, emails, request IDs, or free-form data into tags because cardinality can grow with every invocation.

## 1. What Need Does `@MeterTag` Address?

A metric may need to be broken down by an attribute of an input parameter. For example, a customer lookup method receives a `Customer` object; you want to measure processing time separately by customer type such as `retail`, `business`, or `partner`.

If you use `@Timed` with fixed tags, every call to the same method carries the same tags. `@MeterTag` lets you derive a value from a parameter:

```java
import io.micrometer.core.annotation.MeterTag;
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    @Timed(value = "shop.customer.lookup", description = "Customer lookup duration")
    public Customer findCustomer(
            @MeterTag("customerType") Customer customer) {
        // Perform lookup using customer information.
        return customer;
    }
}
```

In this example, `customerType` is the tag key. The tag value is extracted from the `customer` parameter via the active resolver. With the default resolver, the value is typically converted from the parameter object to a string; if the object's `toString()` contains unsuitable or overly detailed data, supply a custom resolver.

## 2. `@MeterTag` Requires an Aspect to Process Annotations

Micrometer provides aspects to process method-level annotations:

- `TimedAspect` processes `@Timed` and creates a timer for method execution.
- `CountedAspect` processes `@Counted` and creates a counter for invocation counts.
- `MeterTagAnnotationHandler` reads `@MeterTag` on parameters and resolves tag values.

In Spring Boot, you need AOP support and an aspect bean registration. Example with `@Timed`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

```java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsAopConfiguration {
    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
```

If using `@Counted`, register `CountedAspect` accordingly:

```java
import io.micrometer.core.aop.CountedAspect;

@Bean
CountedAspect countedAspect(MeterRegistry registry) {
    return new CountedAspect(registry);
}
```

Package names and aspect APIs must match the Micrometer version managed by Spring Boot. Simply adding `spring-boot-starter-actuator` does not mean every method annotated with `@Timed` or `@Counted` is automatically processed by an aspect; verify that the aspect bean and AOP proxy are actually created.

## 3. `@MeterTag` Operates on Annotated Parameters

`@MeterTag` is placed on the parameter you want to turn into a tag. For example:

```java
@Timed("shop.payment.authorize")
public PaymentResult authorize(
        PaymentCommand command,
        @MeterTag("paymentChannel") PaymentChannel channel) {
    // Call payment gateway.
    return paymentGateway.authorize(command, channel);
}
```

Only parameters annotated with `@MeterTag` are processed as dynamic tags. Other parameters are passed to the method normally and do not automatically become tags.

When a method has multiple annotated parameters, each parameter can produce a separate tag. Limit the number of parameters used as tags and ensure keys are distinct with clear meanings.

Example:

```java
@Timed("shop.payment.authorize")
public PaymentResult authorize(
        @MeterTag("channel") PaymentChannel channel,
        @MeterTag("region") Region region) {
    return paymentGateway.authorize(channel, region);
}
```

The meter can be broken down by `channel` and `region`. If each tag has 3 and 5 valid values respectively, the maximum combination is 3 × 5 = 15 series for this metric, excluding other tags added by the aspect or registry.

## 4. Default Resolver and the Limitations of `toString()`

A resolver is the component that converts a parameter object into a string tag value. The default mechanism may rely on the parameter's string representation. This is convenient for simple types like enums or normalized strings, but unsuitable for arbitrary objects.

Do not let a domain object's `toString()` return the entire object contents and use that output as a tag. For example, `Customer.toString()` might contain names, emails, or IDs. Beyond the risk of exposing sensitive data, every customer could create a new tag value.

For types with a finite set of values such as enums, string values can remain stable:

```java
public enum PaymentChannel {
    CARD,
    BANK_TRANSFER,
    WALLET
}
```

When you need to map an object to a business category, use a `ValueResolver` to return only permitted, normalized attributes.

## 5. Writing a `ValueResolver` to Map Objects to Tag Values

`ValueResolver` is an extension point for defining how to convert an argument into a string. The following example extracts only the customer type and maps it to a fixed set of values:

```java
import io.micrometer.core.aop.ValueResolver;
import java.util.Locale;

public final class CustomerTypeTagResolver implements ValueResolver {
    @Override
    public String resolve(Object parameter) {
        if (!(parameter instanceof Customer)) {
            return "unknown";
        }

        Customer customer = (Customer) parameter;
        if (customer.getType() == null) {
            return "unknown";
        }

        return customer.getType().name().toLowerCase(Locale.ROOT);
    }
}
```

Attach the resolver to the parameter:

```java
@Timed("shop.customer.lookup")
public Customer findCustomer(
        @MeterTag(value = "customerType", resolver = CustomerTypeTagResolver.class)
        Customer customer) {
    return customer;
}
```

A resolver can be reused across many methods. Keep it stateless, fast, and free of I/O. Do not query a database or call external services during tag resolution, because the resolver runs on the method call path and can increase the latency of the very operation being measured.

### 5.1. Resolvers Need Stable Outputs

A well-designed resolver has the following characteristics:

- Returns a non-null string following a clear convention.
- Maps invalid inputs to a fallback value such as `unknown` or `other`.
- Never returns IDs or personal data.
- Never generates random values or includes timestamps.
- Does not depend on mutable state unrelated to the parameter's meaning.
- Has low computational cost and no side effects.

If a resolver returns `null`, an empty string, or inconsistent values, meter results can become difficult to analyze and create unexpected extra series. Explicitly define how `null` and unrecognized inputs are handled.

## 6. `ValueExpressionResolver` and Expression-Based Resolution

Beyond resolvers that map objects directly, Micrometer supports the `ValueExpressionResolver` extension point to compute tag values from a configured expression. This mechanism is useful when you want to extract a nested property or combine several fields of a parameter without writing a separate resolver for each type.

`MeterTagAnnotationHandler` is the component that connects the annotation to the resolution mechanism. The handler can be configured with a regular resolver and an expression resolver; the aspect uses that handler when processing annotated parameters. Expression syntax, parameter access, and resolver instantiation depend on the implementation configured by the application, such as a SpEL-based resolver or an internal expression engine.

When using expressions, keep in mind:

- Expressions must be controlled by the development team, never taken from requests or users.
- Access only the properties needed to build the tag.
- Do not invoke methods that perform I/O or heavy business logic.
- Normalize the result to a finite set of values.
- Test `null` cases, objects missing fields, and invalid expressions.

There is no single mandatory expression language across all Micrometer applications. If you choose an expression resolver, explicitly configure the handler used by `TimedAspect` or `CountedAspect` and verify syntax according to the integrated implementation. When the logic is simply mapping an enum or a single simple field, `ValueResolver` is usually easier to read and control.

## 7. Configuring `MeterTagAnnotationHandler` for Aspects

`MeterTagAnnotationHandler` is the central configuration point for resolving annotations on parameters. When you need custom resolution across multiple annotation types or expressions, create an appropriate handler and pass it to the aspect using the constructor/API of your Micrometer version.

In terms of responsibilities, configuration consists of three parts:

1. **Annotation metadata**: identifies the tag key and the type of resolver to apply.
2. **ValueResolver**: converts a parameter object into a tag value string.
3. **ValueExpressionResolver**: evaluates expressions to produce tag values when expression-based resolution is chosen.

The aspect then invokes the handler during method execution and attaches the resolved tags to the meter. Do not create meters inside a resolver; a resolver should only return the tag value.

If the project uses the default configuration, verify whether the default handler supports your parameter types. If using a custom resolver, confirm that the aspect actually receives that handler; creating a separate handler bean without wiring it into the aspect will not change behavior.

## 8. Combining `@MeterTag` with `@Counted`

`@MeterTag` can also be used with methods counted by `@Counted`, provided the aspect supports parameter tags in your version:

```java
import io.micrometer.core.annotation.Counted;
import io.micrometer.core.annotation.MeterTag;
import org.springframework.stereotype.Service;

@Service
public class MessageHandler {
    @Counted(value = "shop.messages.processed")
    public void process(
            @MeterTag("messageType") MessageType messageType) {
        // Process message.
    }
}
```

Each time the method is intercepted by the aspect, the counter corresponding to the tag value is incremented. `@Counted` measures method invocation counts according to the aspect's semantics; it does not automatically indicate the number of successfully processed messages if the method can fail.

If you need to count successes and failures separately, choose an appropriate instrumentation point or use explicit counters with a bounded `result` tag. Do not label an entire method `success` merely because it carries `@Counted`.

## 9. AOP Proxies and Unintercepted Calls

Annotation-based metrics rely on AOP aspects. With Spring proxy-based AOP, methods must be called through a Spring-managed proxy. An internal call from one method to another within the same object (self-invocation) generally bypasses the proxy, so the aspect does not run.

Example:

```java
@Service
public class ReportService {
    public void generate() {
        measuredOperation("daily"); // self-invocation: usually bypasses the proxy.
    }

    @Timed("shop.report.operation")
    public void measuredOperation(
            @MeterTag("reportType") String reportType) {
        // Generate report.
    }
}
```

If `generate()` calls `measuredOperation()` directly on the same instance, the Spring AOP proxy usually will not intercept that internal call. You can move the instrumented method into another bean and inject that bean, or call the method through a proxy by explicit design.

Additionally, check the proxy and method limitations of your framework/version. `private`, `final` methods, or `final` classes may not be proxied under CGLIB/JDK mechanisms respectively. Do not conclude that an annotation is broken before verifying whether the method is actually intercepted.

## 10. Controlling Cardinality and Protecting Data

Tags derived from parameters are dynamic tags. Each distinct value can create a separate meter identity. If a method receives `customerId` and passes it straight into `@MeterTag`, the number of series can grow with every customer ever called.

Do not use the following values directly as tags:

- User ID, customer ID, order ID, or session ID.
- Email, phone number, address, or username.
- Request ID, trace ID, or correlation ID.
- Full URL, query string, or free-form text.
- Exception messages or arbitrary external input data.

Map values to bounded categories instead:

| Input Value | Recommended Tag Value |
| --- | --- |
| Customer with any ID, type `RETAIL` | `customerType=retail` |
| Customer with any ID, type `BUSINESS` | `customerType=business` |
| Unrecognized channel | `channel=other` |
| Region from supported list | `region=apac`, `region=emea`, or another valid value |

Bounding cardinality before registering meters is far better than relying on the backend to drop series after they have already been created. A resolver should normalize domain data without turning into a home for complex business logic.

## 11. Testing `@MeterTag`

You should verify three separate things:

1. The resolver maps objects to the expected tag values.
2. The aspect intercepts the method and creates a meter with the expected tags.
3. The meter updates properly when the method succeeds or throws an exception according to the annotation's semantics.

A resolver can be tested as a simple unit test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class CustomerTypeTagResolverTest {
    private final CustomerTypeTagResolver resolver =
            new CustomerTypeTagResolver();

    @Test
    void resolvesCustomerTypeToBoundedValue() {
        Customer customer = new Customer(CustomerType.BUSINESS);

        assertThat(resolver.resolve(customer)).isEqualTo("business");
        assertThat(resolver.resolve(null)).isEqualTo("unknown");
    }
}
```

For integration tests, create a Spring context containing `MeterRegistry`, `TimedAspect`, and the proxied service bean. Invoke the method via the context-injected bean, then look up the timer with the resolved tag:

```java
Timer timer = registry.find("shop.customer.lookup")
        .tag("customerType", "business")
        .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(1);
```

This is an illustrative assertion snippet; ensure the method was invoked through the proxy and the timer name matches the annotation. Do not instantiate the service with `new` in tests aimed at verifying AOP, as that object is not proxied by Spring.

## 12. Reasons Tags Fail to Appear

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Method runs but no timer exists | `TimedAspect` not registered or AOP inactive | Check aspect bean and AOP dependency. |
| Timer exists but tag is missing | Parameter lacks `@MeterTag` or handler not wired into aspect | Check annotation and `MeterTagAnnotationHandler`. |
| Incorrect tag value | Default resolver unsuitable for domain object | Write a `ValueResolver` and unit-test mapping. |
| Self-invocation creates no meter | Internal call bypasses Spring proxy | Extract method to another bean or call via proxy. |
| Metric name differs from expected | `@Timed`/`@Counted` uses another name or export naming convention changes it | Check `/actuator/metrics` and registry output. |
| Cardinality grows rapidly | Resolver returns IDs or dynamic strings | Normalize to enums/bounded categories. |
| Expression not applied | `ValueExpressionResolver` not configured in handler | Check the handler used by the aspect. |
| Tag rejected | `MeterFilter` or registry rule drops meter/tag | Check filters and configuration logs. |

## 13. `@MeterTag` Design Checklist

- [ ] Use `@MeterTag` on the exact parameter of a method handled by `@Timed` or `@Counted`.
- [ ] Register the aspect bean and enable AOP support.
- [ ] Call the method through a Spring proxy; avoid self-invocation when interception is required.
- [ ] Use the default resolver only when the parameter's string representation is already safe and stable.
- [ ] Use `ValueResolver` to map domain objects to meaningful tag values.
- [ ] Use `ValueExpressionResolver` only when expression resolution is truly needed and the corresponding handler is configured.
- [ ] Keep resolvers stateless, fast, and free of I/O.
- [ ] Normalize `null` and invalid values to fallback groups.
- [ ] Never put IDs, personal data, or free-form strings into tags.
- [ ] Calculate the cardinality of dynamic tags and tag combinations in advance.
- [ ] Unit-test the resolver and integration-test the aspect with a meter registry.
- [ ] Verify actual tags via `/actuator/metrics` or the export backend.

`@MeterTag` attaches classification dimensions derived from method arguments to meters created by aspects. To keep metrics reliable, ensure the aspect actually intercepts the method, pick the right resolver for the parameter type, and constrain outputs to a stable set of tag values. Resolvers should only transform existing data; cardinality control and data protection must be enforced right at the instrumentation boundary.
