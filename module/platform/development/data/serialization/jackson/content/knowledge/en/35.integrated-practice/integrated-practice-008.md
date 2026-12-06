# Designing Polymorphism with Permitted Business Type Names

An API often accepts data with multiple variants belonging to the same business group. For example, an order may be paid via a tokenized card or a bank transfer; a notification system may send email, SMS, or push; an event may be `invoice.paid`, `user.created`, or `order.cancelled`.

In Java, these variants are typically modeled by a base class or interface with multiple subtypes. When serializing/deserializing JSON, Jackson needs a signal to tell which concrete subtype an object belongs to. That signal is a **type id** — a type identifier name defined in the data contract.

For data coming from clients or external systems, use stable business names and allow only a list of subtypes registered by the application. Example:

```json
{
  "kind": "card",
  "tokenReference": "tok_7f31",
  "lastFourDigits": "4242"
}
```

The value `card` describes the business variant of the payment method. It does not leak Java packages, does not depend on class names, and does not grant clients authority to tell Jackson to instantiate arbitrary classes. Jackson maps this type id to a subtype allowlisted in configuration.

## 1. The Polymorphism Problem When Reading JSON

Suppose an order has a `paymentMethod` property. In Java, the property is declared with the parent type:

```java
public class OrderRequest {
    private PaymentMethod paymentMethod;

    public PaymentMethod getPaymentMethod() {
        return paymentMethod;
    }

    public void setPaymentMethod(PaymentMethod paymentMethod) {
        this.paymentMethod = paymentMethod;
    }
}
```

`PaymentMethod` can have multiple subtypes:

```java
public abstract class PaymentMethod {
    private String payerName;

    public String getPayerName() {
        return payerName;
    }

    public void setPayerName(String payerName) {
        this.payerName = payerName;
    }
}
```

```java
public class CardPayment extends PaymentMethod {
    private String tokenReference;
    private String lastFourDigits;
}
```

```java
public class BankTransfer extends PaymentMethod {
    private String bankCode;
    private String accountReference;
}
```

When Jackson reads JSON into `OrderRequest`, it sees the declared type of `paymentMethod` is `PaymentMethod`. Since `PaymentMethod` is abstract, Jackson cannot instantiate it directly. Without type metadata or another subtype mechanism, Jackson does not know whether to instantiate `CardPayment` or `BankTransfer`.

JSON needs to carry a type id:

```json
{
  "paymentMethod": {
    "kind": "card",
    "payerName": "An Nguyen",
    "tokenReference": "tok_7f31",
    "lastFourDigits": "4242"
  }
}
```

Jackson reads `kind`, looks up the registered subtype mapping, and constructs `CardPayment`.

## 2. Using `@JsonTypeInfo` with `Id.NAME`

`@JsonTypeInfo` defines how Jackson reads/writes polymorphic type info. For JSON APIs, the typical setup is `Id.NAME` paired with `As.PROPERTY`:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public abstract class PaymentMethod {
    // Shared properties...
}
```

Meaning of the attributes:

- `use = JsonTypeInfo.Id.NAME`: uses registered logical names as type IDs.
- `include = JsonTypeInfo.As.PROPERTY`: embeds the type id as a property inside the JSON object.
- `property = "kind"`: property name holding the type id.
- `@JsonSubTypes`: declares subtypes permitted by the base type along with their business names.

During deserialization, Jackson accepts only known type IDs for `PaymentMethod`. `card` maps to `CardPayment`, and `bank-transfer` maps to `BankTransfer`.

Example JSON for bank transfer:

```json
{
  "kind": "bank-transfer",
  "payerName": "An Nguyen",
  "bankCode": "VCB",
  "accountReference": "acct_91ab"
}
```

The type id name is part of the API contract. It must be agreed upon across clients, services, message producers, and consumers.

## 3. Setting Business Names with `@JsonTypeName`

Type IDs can be declared on each subtype using `@JsonTypeName`:

```java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public class CardPayment extends PaymentMethod {
    private String tokenReference;
    private String lastFourDigits;

    public String getTokenReference() {
        return tokenReference;
    }

    public void setTokenReference(String tokenReference) {
        this.tokenReference = tokenReference;
    }

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}
```

```java
@JsonTypeName("bank-transfer")
public class BankTransfer extends PaymentMethod {
    private String bankCode;
    private String accountReference;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getAccountReference() {
        return accountReference;
    }

    public void setAccountReference(String accountReference) {
        this.accountReference = accountReference;
    }
}
```

The base type can list child classes without repeating names:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(CardPayment.class),
        @JsonSubTypes.Type(BankTransfer.class)
})
public abstract class PaymentMethod {
}
```

Jackson reads the name from each subtype's `@JsonTypeName`. This is useful when each subtype owns its business name. Declaring names directly inside `@JsonSubTypes.Type(value = ..., name = ...)` is also valid; pick one clear convention to avoid scattered or duplicate name mappings.

Do not use Java class names like `CardPayment` as the contract if the API must remain stable across refactors. The name `card` can stay constant even if the class is renamed, moved to another package, or re-implemented internally.

## 4. Complete Example with `ObjectMapper`

Assume `PaymentMethod` already has `@JsonTypeInfo` and subtype mappings as shown above. We can deserialize:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "paymentMethod": {
            "kind": "card",
            "payerName": "An Nguyen",
            "tokenReference": "tok_7f31",
            "lastFourDigits": "4242"
          }
        }
        """;

OrderRequest request = mapper.readValue(json, OrderRequest.class);

PaymentMethod method = request.getPaymentMethod();
System.out.println(method.getClass().getSimpleName()); // CardPayment
```

It can be handled by subtype:

```java
if (method instanceof CardPayment card) {
    System.out.println(card.getTokenReference());
} else if (method instanceof BankTransfer transfer) {
    System.out.println(transfer.getBankCode());
}
```

Pattern matching for `instanceof` as shown requires Java 16 or newer. For older Java versions, check the type and cast normally.

When serializing, Jackson writes the type id together with the object:

```java
String output = mapper.writeValueAsString(request);
```

JSON will include `kind: "card"` inside `paymentMethod`, along with `CardPayment`'s properties.

If serializing a subtype directly at the root and wanting to lock the writer's declared type, you can use:

```java
String output = mapper.writerFor(PaymentMethod.class)
        .writeValueAsString(method);
```

This clarifies that the root value is written under `PaymentMethod`'s base type contract.

## 5. Registering Subtypes with `NamedType`

It is not always possible to modify the base class to add `@JsonSubTypes`. For example, the base type may belong to an external library, subtypes may be supplied by plugins, or the application may want to manage the allowlist centrally.

Jackson lets you register subtypes via `ObjectMapper.registerSubtypes()` and `NamedType`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);
```

The base type still needs to declare how type metadata is used:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
public abstract class PaymentMethod {
}
```

`NamedType` associates a Java class with a logical name. This configuration is useful when the subtype list is decided by the application at bootstrap.

### 5.1. Register Only Permitted Subtypes

Treat the subtype list as an allowlist:

```java
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);
```

Never register a set of classes taken directly from input or arbitrarily scan an entire package and treat every found class as an allowed subtype. Modules/plugins can add subtypes, but additions must go through trusted configuration and be reviewed as API contract changes.

Subtype registration should occur during mapper initialization before the mapper is used concurrently. Never mutate the allowlist on a shared mapper while requests are running.

## 6. Choosing a Single Mapping Source

There are three common ways to bind type IDs to subtypes:

| Approach | Where Declared | When Suitable |
| --- | --- | --- |
| `@JsonSubTypes.Type(value = ..., name = ...)` | Base class/interface | Small, fixed subtype list where base type can be edited |
| `@JsonTypeName("...")` | Each subtype | Subtypes should declare their own business names |
| `registerSubtypes(new NamedType(...))` | Mapper configuration | Third-party base types, plugins, or centralized allowlists |

Mechanisms can be combined, yet never let multiple places declare the same name with conflicting mappings. For example, `card` must never map to `CardPayment` in one setup and a different class depending on registered modules.

A maintainable convention:

- Base type defines `@JsonTypeInfo`.
- Subtypes use `@JsonTypeName` or an explicit mapping in a single registry.
- Bootstrap registers subtypes for each mapper.
- Tests confirm all public type IDs map to exact single classes.

## 7. Business Type Names Must Be Stable

Type IDs are data exchanged between systems. Choose names based on business concepts, not Java implementation details.

Recommended:

```text
card
bank-transfer
invoice.paid
user.created
email
sms
```

Avoid:

```text
com.example.payment.CardPayment
CardPaymentV2Impl
org.company.internal.BankTransferStrategy
```

Stable business names help:

- Refactor classes or packages without breaking JSON contracts.
- Multiple programming languages understand type IDs consistently.
- Keep API documentation readable.
- Manage compatibility between producers and consumers easily.
- Avoid exposing internal application structure.

Specify exact casing, separators, and versioning conventions. For example, `bank-transfer` and `BankTransfer` are two distinct type IDs if mapped literally. Do not perform implicit runtime name normalization.

## 8. Do Not Use `Id.CLASS` for External Data

Jackson supports several type id kinds:

| `JsonTypeInfo.Id` | Identifier Value | Notes |
| --- | --- | --- |
| `NAME` | Logical name registered by application | Fits API contracts and subtype allowlists |
| `CLASS` | Fully qualified Java class name | Couples JSON to internal packages/classes; unsuitable for untrusted input |
| `MINIMAL_CLASS` | Shortened class name relative to base package | Still coupled to class/package structure |
| `DEDUCTION` | Infers subtype from present properties | No explicit discriminator and can be ambiguous |

For APIs accepting JSON from clients, `Id.NAME` is usually the easiest to control. Clients send a business name; Jackson maps it solely to a registered class.

`Id.CLASS` puts full class names into JSON. This leaks implementation details and couples payloads to packages. More importantly, when combined with broad polymorphism or default typing on untrusted input, external data can influence which Java types get instantiated. That creates an unnecessary risk surface for business APIs.

Never replace `Id.NAME` with `Id.CLASS` just to avoid listing subtypes. Explicit allowlisting is part of security and data contract design.

## 9. Avoid Broad Default Typing

Jackson has a default typing mechanism that injects type metadata across many types via mapper-wide policies. This is a broad feature, not equivalent to declaring a specific base type with an allowlisted set of subtypes.

For untrusted data:

- Avoid enabling global default typing just to deserialize polymorphic object graphs.
- Never allow clients to supply arbitrary Java class names.
- Use `@JsonTypeInfo(use = Id.NAME)` on base types requiring polymorphism.
- Register exact valid subtypes.
- If an application genuinely needs default typing for internal data, enforce strict validators/allowlists per your Jackson version's APIs and apply it only to trusted data.

A per-base-type allowlist is narrow in scope and easier to test than an automatic type-metadata policy across the entire application.

## 10. Type IDs Select Subtypes, They Do Not Grant Business Permissions

If JSON sends:

```json
{
  "kind": "bank-transfer",
  "bankCode": "VCB",
  "accountReference": "acct_91ab"
}
```

Jackson resolves the object as `BankTransfer`. This only proves the type id is in the known subtype list. It does not prove:

- The sender is permitted to use that payment method.
- The bank account belongs to the current user.
- The bank is supported in the current country/tenant.
- The payment method is active or verified.
- The amount, status, or account satisfies domain rules.

After deserialization, the application must still validate fields and check authorization/domain logic in the service. Never treat a valid subtype as proof that the business action is permitted.

## 11. Handling Missing or Invalid Type IDs

If JSON contains an unregistered type id:

```json
{
  "kind": "crypto-wallet",
  "walletReference": "wallet_123"
}
```

Jackson cannot map `crypto-wallet` to any known subtype. Under normal settings, deserialization fails with an invalid/unresolved type id error, typically `InvalidTypeIdException`.

This is good behavior for strict APIs: unsupported variants are explicitly rejected rather than silently becoming an inappropriate default class.

You can explicitly enable rejecting invalid subtypes:

```java
mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
```

Check actual settings because features can be altered on mappers/readers. Do not disable this just to stop errors on unknown requests; if disabled, the application must clearly define how unclassified values are handled and avoid continuing business logic with null objects or incomplete states.

## 12. Be Careful with `defaultImpl`

`@JsonTypeInfo` has a `defaultImpl` attribute to specify a fallback class in some missing or unresolved type id cases:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        defaultImpl = UnknownPayment.class
)
```

An `UnknownPayment` can help when a system merely needs to retain unknown payloads for forwarding or later analysis. However, fallbacks can mask client errors, typos, or producers emitting new type IDs that the consumer does not yet support.

Never use a default subtype that can execute payments or sensitive business actions. If forward compatibility is required, design a dedicated envelope with `kind` as a string and `payload` as a `JsonNode`, letting the application layer decide how to handle unknown type IDs. This makes it explicit that the payload is unrecognized, rather than pretending it is a known business subtype.

Flexible envelope example:

```java
public record EventEnvelope(
        String kind,
        JsonNode payload
) {
}
```

Consumers can store or forward unknown `payload`s without instantiating an arbitrary business implementation. Before processing, still check whether `kind` is in the consumer version's allowlist.

## 13. `visible` Controls Whether Type ID Becomes a Normal Property

By default, Jackson uses the type id to select the subtype and does not necessarily forward it as a normal Java property.

If the subtype needs `kind` as a regular field, enable `visible = true`:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        visible = true
)
```

When `visible = true`, Jackson still uses `kind` to choose the subtype while also passing the type id into property deserialization. The subtype needs a matching property/accessor if it wants to store that value.

Enable `visible` only when the domain object actually needs to persist the discriminator. When `kind` serves purely to pick the subtype, keeping the default keeps the Java model cleaner and avoids storing two potentially inconsistent sources of truth.

## 14. Base-Type vs. Property-Level Polymorphism

Place `@JsonTypeInfo` on the base class/interface when every usage of that type shares the same discriminator contract:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
public abstract class PaymentMethod {
}
```

If only one property needs polymorphic handling, place annotations on that property:

```java
public class AuditRecord {
    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.PROPERTY,
            property = "eventType"
    )
    @JsonSubTypes({
            @JsonSubTypes.Type(value = LoginEvent.class, name = "login"),
            @JsonSubTypes.Type(value = PaymentEvent.class, name = "payment")
    })
    private AuditEvent event;
}
```

Property-level configuration is useful when the same Java type appears in multiple places yet only one site needs type metadata or needs a different discriminator. Keep configuration clear so readers know what scope the allowlist covers.

## 15. Polymorphism in Collections

A collection declared with a base type can contain mixed subtypes:

```java
public class PaymentBatch {
    private List<PaymentMethod> methods;

    public List<PaymentMethod> getMethods() {
        return methods;
    }

    public void setMethods(List<PaymentMethod> methods) {
        this.methods = methods;
    }
}
```

JSON:

```json
{
  "methods": [
    {
      "kind": "card",
      "payerName": "An",
      "tokenReference": "tok_7f31",
      "lastFourDigits": "4242"
    },
    {
      "kind": "bank-transfer",
      "payerName": "Binh",
      "bankCode": "VCB",
      "accountReference": "acct_91ab"
    }
  ]
}
```

When reading `PaymentBatch`, Jackson resolves each element by its own type id. Every element must have a valid discriminator and a registered subtype.

Do not just check that the collection is non-empty. Each subtype has its own fields and needs dedicated validation after deserialization.

## 16. Registering Subtypes via Modules

In multi-module applications, you can package the subtype registry into a `SimpleModule`:

```java
SimpleModule paymentModule = new SimpleModule("payment-types");
paymentModule.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(paymentModule);
```

The base type must still declare `@JsonTypeInfo` or have an equivalent type resolver configuration. The module only registers subtypes and their names.

Centralize the registry in one clearly named place. Avoid multiple independent modules registering the same type id for different classes. If the system supports plugins extending subtypes, plugins must be trusted and registered via controlled bootstrap; never let runtime requests load classes by name.

## 17. Versioning Business Type Names

Type IDs can outlive a single class version. When business logic changes, decide whether old type IDs remain supported.

Common strategies:

### 17.1. Keep Type IDs Stable Across Internal Changes

If `card` retains the same business meaning, you can rename classes or add optional fields without changing the type id.

### 17.2. Add a New Type ID for a Different Business Variant

If semantics change significantly, introduce a new type id such as `card-tokenized-v2` or `instant-bank-transfer`. Never silently alter the meaning of `card` if older consumers interpret it differently.

### 17.3. Maintain Aliases During Transitions

Multiple names can be registered for the same subtype during migration:

```java
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(CardPayment.class, "card-v1")
);
```

Alias support must be documented in the API contract with a retirement plan. When serializing, the application needs a single canonical name; never let output vary randomly based on which alias arrived in input.

### 17.4. Older Consumers Encountering New Type IDs

Older consumers can reject new type IDs. This is usually the safest choice when business logic requires exact handling. If a consumer must forward unknown payloads, use an envelope storing `kind` and a raw `JsonNode` instead of falling back to an incompatible business subtype.

## 18. Per-Subtype Validation

After Jackson chooses the subtype, Bean Validation can validate constraints on the concrete class. Example:

```java
public class CardPayment extends PaymentMethod {
    @NotBlank
    private String tokenReference;

    @Pattern(regexp = "\\d{4}")
    private String lastFourDigits;
}
```

```java
public class BankTransfer extends PaymentMethod {
    @NotBlank
    private String bankCode;

    @NotBlank
    private String accountReference;
}
```

In the DTO holding the payment:

```java
public class OrderRequest {
    @NotNull
    @Valid
    private PaymentMethod paymentMethod;
}
```

When Bean Validation runs on `OrderRequest`, `@Valid` cascades into the actual subtype instance and applies its constraints. Jackson only picks the class; Bean Validation checks that class's fields.

Checks such as whether the token belongs to the current user, whether the bank code is allowed, or whether the payment method is active still belong in service/domain logic. Do not push all authorization into constraint annotations.

## 19. Do Not Put Payment Secrets into Polymorphic Examples or Payloads

A payment subtype should never accept full card numbers, CVVs, or sensitive authentication data merely because JSON allows a field with that name. Use tokens/references issued by the payment provider and handle sensitive data under dedicated security requirements.

Better example:

```json
{
  "kind": "card",
  "tokenReference": "tok_7f31",
  "lastFourDigits": "4242"
}
```

The type id `card` selects the business variant. `tokenReference` references credentials managed in the payment system; `lastFourDigits` is for display only if policy permits. Never put PAN/CVV into DTO logs or error samples.

## 20. Unknown Type IDs and Forward Compatibility

When an API must reject all unknown variants, let Jackson raise a type id error and translate it into an appropriate error response. When a system must ingest new events for storage or forwarding, avoid dynamically instantiating classes from producer-supplied names.

Envelope design:

```java
public record IncomingEvent(
        String kind,
        JsonNode data,
        String schemaVersion
) {
}
```

Service dispatch:

```java
switch (event.kind()) {
    case "invoice.paid" -> handleInvoicePaid(
            mapper.treeToValue(event.data(), InvoicePaidData.class)
    );
    case "user.created" -> handleUserCreated(
            mapper.treeToValue(event.data(), UserCreatedData.class)
    );
    default -> storeForLaterOrReject(event);
}
```

The `default` branch must have an explicit policy: reject, enqueue for a newer consumer version, or store bounded payloads for investigation. Never forward unknown payloads to a privileged business handler merely because they deserialized into the envelope.

## 21. Protecting the Mapper and Subtype Registry

`ObjectMapper` should be fully configured before being shared across requests:

```java
public final class JacksonConfiguration {
    public static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();

        mapper.registerSubtypes(
                new NamedType(CardPayment.class, "card"),
                new NamedType(BankTransfer.class, "bank-transfer")
        );

        mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
        return mapper;
    }
}
```

Never mutate the subtype list on a shared mapper after the application begins serving requests. If an integration needs a different allowlist, build a dedicated pre-configured mapper or use a separate base type/envelope.

Never let untrusted plugins register classes onto mappers handling public requests. The subtype registry is part of the application's trust boundary.

## 22. Testing Allowlists and Type IDs

Test both directions:

- Serializing subtypes emits the right business names.
- Deserializing valid type IDs yields the right subtypes.
- Unregistered type IDs are rejected.
- Missing type IDs follow the defined policy.
- Wrong casing or separators are rejected if the contract is case-sensitive.
- Collections containing mixed valid subtypes read cleanly.
- New subtypes do not accidentally become enabled just by adding a class to the classpath.
- The production mapper has the exact same registry as test mappers.

JUnit test example:

```java
@Test
void readsOnlyRegisteredPaymentTypes() throws Exception {
    String json = """
            {
              "kind": "card",
              "payerName": "An",
              "tokenReference": "tok_7f31",
              "lastFourDigits": "4242"
            }
            """;

    PaymentMethod method = mapper.readValue(json, PaymentMethod.class);
    assertInstanceOf(CardPayment.class, method);
}

@Test
void rejectsUnknownPaymentType() {
    String json = """
            {
              "kind": "arbitrary-class-name",
              "value": "x"
            }
            """;

    assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, PaymentMethod.class)
    );
}
```

Depending on Jackson version and API overload, exceptions may be wrapped in higher-level mapping exceptions. In integration tests, check the cause or base exception type rather than coupling to exact full messages.

## 23. Common Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Cannot instantiate abstract base type | Missing `@JsonTypeInfo` or type id | Declare discriminator and subtype registry |
| `InvalidTypeIdException` | Type id missing or not in allowlist | Check `kind` name, `@JsonSubTypes`, `@JsonTypeName`, `NamedType` |
| Type id name changes after refactor | Used class name instead of business name | Use `Id.NAME` and stable IDs |
| New module breaks subtype recognition | Runtime mapper/registry differs from tests or has conflicting mappings | Inspect bootstrap and centralize subtype registration |
| Serialized JSON lacks discriminator | Written using concrete type or path bypassing base type metadata | Check annotations and use base-typed writer when needed |
| Subtype selected but field absent from DTO | `visible` defaults to false | Enable `visible = true` if subtype needs that property |
| Old consumer fails on new type id | Producer emitted subtype unsupported by consumer | Version contract or use forward-compatible envelope |
| Valid subtype yet request still unauthorized | Confused type id with authorization | Verify permissions and domain rules after deserialization |

## 24. Polymorphic Design Workflow Using Business Names

1. Identify the base type or interface representing the business group.
2. List the variants actually permitted in the API.
3. Assign short, stable, business-meaningful type IDs to each subtype.
4. Configure `@JsonTypeInfo(use = Id.NAME, include = As.PROPERTY, property = "kind")` on the base type or specific property.
5. Register subtypes via `@JsonSubTypes`, `@JsonTypeName`, or `NamedType` at bootstrap.
6. Never accept class names from JSON and never enable broad default typing for untrusted input.
7. Define clear behavior when type IDs are missing or unsupported.
8. Version type IDs and maintain aliases during migration if needed.
9. Validate subtype fields post-deserialization and enforce domain/authorization rules separately.
10. Test valid type IDs, invalid type IDs, missing type IDs, mixed-subtype collections, and serialized output.

## 25. Key Takeaways

- JSON polymorphism needs a type id so Jackson can pick a subtype when properties are typed as a base class/interface.
- `@JsonTypeInfo` defines the type metadata mechanism; `Id.NAME` uses registered logical names.
- `As.PROPERTY` places the discriminator inside the JSON object, such as `kind`.
- `@JsonSubTypes` lists permitted subtypes; `@JsonTypeName` sets business names on subtypes; `NamedType` registers mappings programmatically.
- Pick one clear mapping source and avoid letting the same type id point to different classes.
- Type IDs should be business-stable, independent of packages or Java class names.
- For untrusted inputs, prefer `Id.NAME` allowlists; avoid `Id.CLASS`, `MINIMAL_CLASS`, and broad default typing.
- A type id only selects an implementation; it does not prove the sender is authorized for the subtype or business action.
- Unknown type IDs should usually be rejected; use fallbacks only with an explicit forward-compatible model.
- `visible = true` passes the type id into normal property binding; by default it serves only subtype selection.
- `@Valid` cascades into the actual subtype; validation and authorization remain separate post-deserialization steps.
- Register subtypes before the mapper is shared; never allow untrusted inputs or plugins to load classes dynamically.
- Test accepted type IDs, rejected type IDs, and serialized type names.

Safe polymorphic design begins from the business contract: each variant has a stable identifier name, and the application maps only approved names to concrete subtypes. With `JsonTypeInfo.Id.NAME` and an explicit allowlist, Jackson can read multiple variants under a single base type without coupling JSON to internal class layouts or allowing clients to choose arbitrary Java types.
