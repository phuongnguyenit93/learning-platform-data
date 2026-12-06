# New Enum Values and Limitations of Previously Generated JAXB Models

## 1. Scenario: The Provider Adds a Status and Old Consumers Stop Reading SOAP Responses

An order management system publishes a **contract-first** SOAP contract. Its XSD defines the `status` field as an enumeration type:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
        <xs:enumeration value="NEW"/>
        <xs:enumeration value="PROCESSING"/>
        <xs:enumeration value="SHIPPED"/>
        <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
</xs:simpleType>
```

Consumers use JAXB/XJC to generate Java models. The old model has an enum:

```java
public enum OrderStatus {
    NEW,
    PROCESSING,
    SHIPPED,
    CANCELLED
}
```

After an upgrade, the provider adds the `RETURNED` status:

```xml
<xs:enumeration value="RETURNED"/>
```

The new server returns a SOAP response:

```xml
<ord:GetOrderResponse
    xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
    <ord:status>RETURNED</ord:status>
</ord:GetOrderResponse>
```

Old consumers can hit any of these errors:

- **XSD validation** rejects the response because `RETURNED` is not in the enumeration compiled into the old consumer.
- Even without schema validation, the JAXB unmarshaller can still fail when the generated enum converter cannot find a matching value.
- A custom `XmlAdapter` or parser might convert unrecognized values into `null`, losing data and hiding the contract change.
- If the response is part of a payment or shipping workflow, unmarshalling failure leaves the client unsure whether the transaction completed.

This is a **schema evolution and consumer compatibility** problem, not merely an XML syntax error. Adding an enum value looks like widening a value set, yet for many old consumers it is an incompatible change.

This lesson belongs to the **Contract Compatibility** chapter of the `SPRING_WEB_SERVICES` module, which covers contract-first SOAP services, XSD/WSDL design, JAXB mapping, endpoints and SOAP clients, SOAP Faults/interceptors, XML security, WS-Security, certificates, and enterprise integration compatibility testing.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why adding a value to an XSD enumeration can break old consumers.
2. Distinguish XSD validation failures from failures when JAXB maps `xs:string` to a generated Java enum.
3. Recognize the limitation of XJC-generated enum classes: a closed set of constants frozen at code-generation time.
4. Choose among regenerating the model, keeping strict enums, using `String`, using an `XmlAdapter`, or modeling an "open enum" that retains raw values.
5. Design evolvable enum contracts and safe fallback rules for business logic.
6. Order schema validation, unmarshalling, mapping, and authorization properly.
7. Write provider/consumer compatibility tests covering known/unknown values, nil/missing values, and malformed values.
8. Roll out enum changes across multiple versions without unexpectedly breaking old SOAP clients.

## 2. How XSD Enums and JAXB-Generated Java Enums Differ

### 2.1. An XSD Enumeration Is a Constraint on Lexical Values

XSD describes the set of valid lexical values for a simple type:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
        <xs:enumeration value="NEW"/>
        <xs:enumeration value="PROCESSING"/>
        <xs:enumeration value="SHIPPED"/>
    </xs:restriction>
</xs:simpleType>
```

With this schema, a validator using that XSD accepts the listed lexical values and rejects another value such as `RETURNED`. Having `xs:string` as the base type **does not remove the enumeration facet**.

If the provider swaps in a schema version that adds `RETURNED`, two validators can reach opposite verdicts on the exact same XML:

| XML value | Consumer validator using old XSD | Provider validator using new XSD |
| --- | --- | --- |
| `NEW` | Valid | Valid |
| `PROCESSING` | Valid | Valid |
| `SHIPPED` | Valid | Valid |
| `RETURNED` | Invalid | Valid |

This is the first thing to check: **does the consumer validate responses against the XSD packaged with its generated model?**

### 2.2. XJC Generates a Closed Set of Java Constants

When XJC maps an enumeration to a Java enum, the generated class typically contains the constants known at code-generation time and a conversion method for lexical values:

```java
@XmlType(name = "OrderStatus")
@XmlEnum
public enum OrderStatus {
    @XmlEnumValue("NEW")
    NEW("NEW"),
    @XmlEnumValue("PROCESSING")
    PROCESSING("PROCESSING"),
    @XmlEnumValue("SHIPPED")
    SHIPPED("SHIPPED");

    private final String value;

    OrderStatus(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }

    public static OrderStatus fromValue(String value) {
        for (OrderStatus item : OrderStatus.values()) {
            if (item.value.equals(value)) {
                return item;
            }
        }
        throw new IllegalArgumentException(value);
    }
}
```

This is **an illustrative generated-code pattern**. Field names, constructors, and converter methods vary across XJC/JAXB providers, plugins, and versions. Inspect the actual generated source in your project before assuming exact error behavior.

The generated enum contains only the values known to the schema when code was generated. If XML carries `RETURNED` and the old class lacks that constant, a strict converter cannot return a matching enum constant. In JAXB implementations using generated `fromValue`, this can surface as an `IllegalArgumentException` wrapped in an `UnmarshalException` or mapping exception.

### 2.3. Java Enums Do Not Accept Unknown Values Automatically

A Java enum has a fixed set of instances:

```java
OrderStatus.valueOf("SHIPPED");  // constant exists
OrderStatus.valueOf("RETURNED"); // IllegalArgumentException
```

JAXB does not dynamically extend enum classes at runtime when the server emits a new string. Adding an enum constant to the server XSD cannot alter already-compiled bytecode/models inside consumers.

### 2.4. Two Rejection Layers That May Trigger at Different Times

```mermaid
flowchart TD
    A["SOAP XML response with status=RETURNED"] --> B["SOAP message factory / XML parser"]
    B --> C{"Is XSD validation enabled?"}
    C -->|Yes| D["Consumer uses old XSD"]
    D --> E{"Is RETURNED in old enum restriction?"}
    E -->|No| F["Validation failure before JAXB mapping"]
    E -->|Yes| G["JAXB unmarshal"]
    C -->|No| G
    G --> H{"Does generated enum know RETURNED?"}
    H -->|No| I["Enum conversion / UnmarshalException"]
    H -->|Yes| J["Java model receives enum constant"]
```

Where failure actually occurs depends on the SOAP message factory, `PayloadValidatingInterceptor`, schema configuration, `Jaxb2Marshaller`, and the generated conversion path. Do not see an `UnmarshalException` at the end and assume XSD validation did not run.

### 2.5. "Schema-Valid" Does Not Mean "Consumer Understands the Business Meaning"

If you replace the enumeration with `xs:string`, XML containing `RETURNED` may pass XML/XSD validation, yet old consumers still have to decide what to do with a status they do not recognize.

Distinguish four layers:

- **Syntactic compatibility:** the parser can read the XML, QNames, and basic data types.
- **Schema compatibility:** the XML satisfies the XSD enforced by the consumer.
- **Binding compatibility:** JAXB mapping converts the data into Java objects.
- **Semantic compatibility:** the consumer understands the meaning and handles the state properly.

A design that clears only the first three layers can still cause business errors at the final layer.

## 3. Is Adding an Enum Value a Backward-Compatible Change?

There is no single answer valid for every contract. You must evaluate **change direction**, validator/binding behavior, and consumer policy.

### 3.1. Compatibility Matrix

Suppose:

- `C1`: old consumer knowing `{NEW, PROCESSING, SHIPPED}`.
- `C2`: new consumer also knowing `RETURNED`.
- `P1`: old provider emitting only the three old values.
- `P2`: new provider capable of emitting `RETURNED`.

| Provider | Consumer | What happens | Assessment |
| --- | --- | --- | --- |
| P1 | C1 | Old values only | Baseline |
| P1 | C2 | New consumer reads old values | Usually compatible if new model keeps old constants |
| P2 not yet emitting `RETURNED` | C1 | Sees only old values | Issues remain hidden for now |
| P2 emitting `RETURNED` | Strict C1 | Validation/JAXB fails | **Risk of breaking old consumers** |
| P2 emitting `RETURNED` | C1 using tolerant string/open enum | Preserves unknown value | Depends on fallback semantics |
| P2 emitting `RETURNED` | C2 | Knows new constant | Can handle per new business rules |

### 3.2. Backward Compatibility vs. Forward Compatibility

In this lesson:

- **Backward compatibility:** a new consumer/provider continues working with old peers or old contract data.
- **Forward compatibility:** an old consumer can accept new data/values emitted by a future producer.

Organizations sometimes call an enum addition a "backward-compatible enum addition" because **adding a value does not alter existing values**. However, that conclusion does not automatically hold with generated Java enums and strict XSD validation. Always verify specific consumers.

### 3.3. Why Adding Constants Is Usually Easier Than Removing or Renaming Constants

When regenerating a consumer, the new enum keeps the old constants plus the new value. Code using `switch` over the enum may need a new branch or `default`; source compatibility depends on how `switch` is written and on compiler/language rules.

Conversely:

- Removing an enum value still emitted by old providers causes new consumers to reject old provider messages.
- Changing a lexical value breaks the wire contract even if the Java enum constant keeps the same name.
- Changing namespaces/QNames/type names breaks JAXB bindings even more deeply.

### 3.4. The Consumer Decides Its Tolerance Level

The provider can emit new values allowed by the new XSD. A consumer cannot control what the server sends, but the consumer can choose to:

1. Reject immediately upon encountering an unknown value.
2. Preserve the raw lexical string for forwarding or storage.
3. Map to an `UNKNOWN`/`OTHER` constant while keeping the raw value separately.
4. Route to a manual-review or quarantine workflow.
5. Reject unrecognized statuses for safety-critical business actions.

"Tolerant" does not mean "treat every unknown value as success." Policy depends on the field and risk.

## 4. Strategy 1 — Regenerate the JAXB Model Against the New XSD

This is the simplest option when the organization **controls the lifecycle of all consumers**.

### 4.1. When to Choose It

- Consumers can be released in sync or within a managed upgrade window.
- The provider can preserve old behavior during the rollout window.
- The new value carries crucial business semantics that consumers must understand accurately.
- Rejecting unknown values is the right policy (e.g., an action or security mode).

### 4.2. Regeneration Process

1. Obtain the reviewed XSD/WSDL version from source control with verified checksums.
2. Run XJC using the project's pinned plugin/toolchain version.
3. Review the generated diff: enum constants, `@XmlEnumValue`, packages, QNames, and adapters.
4. Compile all consumers and any `switch` statements, persistence mappings, and API mappings using the enum.
5. Run compatibility tests with all old and new lexical values.
6. Deploy the new consumers before the provider begins emitting the new value (consumer-first rollout).

Example generated enum after updating:

```java
public enum OrderStatus {
    NEW("NEW"),
    PROCESSING("PROCESSING"),
    SHIPPED("SHIPPED"),
    CANCELLED("CANCELLED"),
    RETURNED("RETURNED");

    private final String value;

    OrderStatus(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }

    public static OrderStatus fromValue(String value) {
        for (OrderStatus item : values()) {
            if (item.value.equals(value)) {
                return item;
            }
        }
        throw new IllegalArgumentException(value);
    }
}
```

Actual generated source created by XJC **should never be hand-edited** as a long-term maintenance strategy. Hand edits get overwritten on the next regeneration and leave generated source out of sync with the schema.

### 4.3. Regeneration Can Expose Hidden Dependencies

Java example:

```java
return switch (status) {
    case NEW -> "Not yet processed";
    case PROCESSING -> "In progress";
    case SHIPPED -> "Shipped";
    case CANCELLED -> "Cancelled";
};
```

Once `RETURNED` is added to the enum, exhaustive `switch` expressions must be updated or add a suitable default per language/compiler rules. Other places may not even produce compile errors:

- MapStruct mappings to internal enums.
- JPA `@Enumerated(EnumType.STRING)` and existing persisted rows.
- JSON serialization to REST clients.
- Database check constraints.
- Reporting/analytics and UI filters.

Therefore, regenerating JAXB cleanly **does not mean the application is compatible end-to-end**.

### 4.4. Consumer-First Rollout

A safe sequence:

```text
Phase 1: Deploy consumer version that understands RETURNED
Phase 2: Confirm old provider values still work
Phase 3: Enable provider to emit RETURNED for eligible cases
Phase 4: Observe metrics, SOAP errors and downstream behavior
Phase 5: Retire compatibility code only after all consumers upgraded
```

Consumer-first works only when the provider has a feature flag or rollout control to delay emitting the new value. If the provider starts emitting `RETURNED` during Phase 1, un-upgraded old consumers can still fail.

## 5. Strategy 2 — Use `String` in the Wire-Facing Model

If consumers must accept future enum values added by the provider, an explicit pattern is **not mapping extensible XSD enumerations to closed Java enums at the wire boundary**.

### 5.1. XSD for an Extensible Field

Instead of a closed enumeration:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
        <xs:enumeration value="NEW"/>
        <xs:enumeration value="PROCESSING"/>
        <xs:enumeration value="SHIPPED"/>
    </xs:restriction>
</xs:simpleType>
```

The XSD can define the field as a string with appropriate length/pattern restrictions rather than listing a closed set of values:

```xml
<xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:token">
        <xs:minLength value="1"/>
        <xs:maxLength value="32"/>
        <xs:pattern value="[A-Z][A-Z0-9_]*"/>
    </xs:restriction>
</xs:simpleType>
```

Then `RETURNED` passes schema validation if it satisfies lexical constraints. Patterns and lengths remain contract rules; values violating the pattern are still rejected.

**Trade-off:** XSD no longer enforces the exact set of enum literals. Validating allowed business values shifts to application/domain validation or controlled vocabulary metadata.

### 5.2. Wire DTO Using `String`

Example generated JAXB DTO (assuming XJC maps this simple type to `String`):

```java
public class GetOrderResponseType {

    protected String orderId;
    protected String status;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String value) {
        this.orderId = value;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String value) {
        this.status = value;
    }
}
```

When XML contains `RETURNED`, JAXB preserves the lexical value intact in `String status`. Consumers are not restricted by previously generated enum constants.

If an older generated model already has an `OrderStatus status` property, hand-editing the Java field to `String` is not sustainable. Adjust the XSD or binding customization and regenerate the DTO, or maintain a controlled wire DTO.

### 5.3. Separate Wire Values from Domain Enums

Do not pass unchecked strings throughout business services. Introduce an explicit conversion step:

```java
public enum KnownOrderStatus {
    NEW,
    PROCESSING,
    SHIPPED,
    CANCELLED
}

public record OrderStatusValue(
    KnownOrderStatus known,
    String rawValue
) {
    public boolean isKnown() {
        return known != null;
    }
}
```

Converter:

```java
public final class OrderStatusMapper {

    private OrderStatusMapper() {}

    public static OrderStatusValue fromWire(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException(
                "Order status must not be null"
            );
        }

        return switch (raw) {
            case "NEW" ->
                new OrderStatusValue(KnownOrderStatus.NEW, raw);
            case "PROCESSING" ->
                new OrderStatusValue(
                    KnownOrderStatus.PROCESSING, raw
                );
            case "SHIPPED" ->
                new OrderStatusValue(
                    KnownOrderStatus.SHIPPED, raw
                );
            case "CANCELLED" ->
                new OrderStatusValue(
                    KnownOrderStatus.CANCELLED, raw
                );
            default ->
                new OrderStatusValue(null, raw);
        };
    }
}
```

`rawValue` preserves the lexical string for forwarding, persistence, or manual handling. `known == null` means the application does not know the semantics; **never treat it as a successful status automatically**.

### 5.4. Handle Unknown Values per Operation

A display view might show the status:

```java
String displayLabel(OrderStatusValue status) {
    if (status.isKnown()) {
        return localizedLabel(status.known());
    }
    return "New status: " + sanitizeForDisplay(
        status.rawValue()
    );
}
```

Whereas a refund decision operation may require a recognized status:

```java
RefundDecision decideRefund(OrderStatusValue status) {
    if (!status.isKnown()) {
        throw new UnsupportedStatusException(
            "Cannot decide refund for unknown order status"
        );
    }

    return switch (status.known()) {
        case SHIPPED -> RefundDecision.REVIEW_REQUIRED;
        case CANCELLED -> RefundDecision.ELIGIBLE;
        case NEW, PROCESSING -> RefundDecision.NOT_ELIGIBLE;
    };
}
```

An unknown value may be safe to **read, store, or forward** in one context, yet unsafe for driving state transitions or financial actions. Policy depends on the operation.

### 5.5. Persist Raw Values with Guardrails

If raw enum values are stored in a database:

- Enforce column length limits matching the XSD.
- Preserve exact casing/lexical form per contract if forwarding is needed.
- Validate XML character sets/control characters and normalize only if the contract requires it.
- Never use raw strings as metric labels.
- Do not log raw values if they could contain sensitive data or crafted log injection content.
- Plan database migrations so legacy enum `CHECK` constraints do not reject new values.

## 6. Strategy 3 — Open Enum / Value Object Instead of a Closed Java Enum

If you want a Java API offering "known constants" while still preserving unrecognized raw values, use a value object instead of a plain Java enum.

### 6.1. Model Representing Both Known and Unknown

```java
import java.util.Optional;

public final class OpenOrderStatus {

    public static final OpenOrderStatus NEW =
        new OpenOrderStatus("NEW");
    public static final OpenOrderStatus PROCESSING =
        new OpenOrderStatus("PROCESSING");
    public static final OpenOrderStatus SHIPPED =
        new OpenOrderStatus("SHIPPED");
    public static final OpenOrderStatus CANCELLED =
        new OpenOrderStatus("CANCELLED");

    private final String wireValue;

    private OpenOrderStatus(String wireValue) {
        if (wireValue == null || wireValue.isBlank()) {
            throw new IllegalArgumentException(
                "status must not be blank"
            );
        }
        this.wireValue = wireValue;
    }

    public static OpenOrderStatus of(String wireValue) {
        return new OpenOrderStatus(wireValue);
    }

    public String value() {
        return wireValue;
    }

    public Optional<OpenOrderStatus> knownConstant() {
        return switch (wireValue) {
            case "NEW" -> Optional.of(NEW);
            case "PROCESSING" -> Optional.of(PROCESSING);
            case "SHIPPED" -> Optional.of(SHIPPED);
            case "CANCELLED" -> Optional.of(CANCELLED);
            default -> Optional.empty();
        };
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof OpenOrderStatus status
            && wireValue.equals(status.wireValue);
    }

    @Override
    public int hashCode() {
        return wireValue.hashCode();
    }

    @Override
    public String toString() {
        return wireValue;
    }
}
```

`OpenOrderStatus.of("RETURNED")` does not discard the value. `knownConstant()` lets business code check whether semantics are recognized.

### 6.2. JAXB `XmlAdapter`

An `XmlAdapter` can convert wire `String` values to `OpenOrderStatus`:

```java
import jakarta.xml.bind.annotation.adapters.XmlAdapter;

public final class OrderStatusAdapter
        extends XmlAdapter<String, OpenOrderStatus> {

    @Override
    public OpenOrderStatus unmarshal(String value) {
        return value == null ? null : OpenOrderStatus.of(value);
    }

    @Override
    public String marshal(OpenOrderStatus value) {
        return value == null ? null : value.value();
    }
}
```

The adapter preserves both known and new values. `XmlAdapter<String, OpenOrderStatus>` is natural because `ValueType` is an open `String` and `BoundType` is the custom value object.

### 6.3. Attaching the Adapter to a JAXB Property

Example when you own the wire model:

```java
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.adapters.XmlJavaTypeAdapter;

public class GetOrderResponseType {

    private OpenOrderStatus status;

    @XmlElement(required = true)
    @XmlJavaTypeAdapter(OrderStatusAdapter.class)
    public OpenOrderStatus getStatus() {
        return status;
    }

    public void setStatus(OpenOrderStatus status) {
        this.status = status;
    }
}
```

This example uses the Jakarta JAXB namespace. For JAXB 2.x use `javax.xml.bind.*`; never mix `javax` and `jakarta` annotations in the same JAXB runtime.

If the class is XJC-generated, do not hand-edit generated files. Instead:

- Use supported external binding customizations/plugins to attach the adapter and custom Java type.
- Keep the generated wire DTO using `String` and map to the open value object in the application layer.
- Maintain a separate hand-written JAXB model if schema/tooling allows.

The simplest and most transparent option is usually a **generated `String` wire property + domain open-value mapper**, avoiding plugin-specific enum customizations.

### 6.4. An Adapter Cannot Rescue Strict Schema Validation

If the active XSD still lists:

```xml
<xs:enumeration value="NEW"/>
<xs:enumeration value="PROCESSING"/>
<xs:enumeration value="SHIPPED"/>
```

the old validator may reject `RETURNED` **before `XmlAdapter.unmarshal()` ever runs**. To accept future values, the wire schema must permit that lexical value (e.g., string base type with suitable facets), and validation must use the matching schema.

### 6.5. Do Not Turn Every Enum into a `String` Unconditionally

Some enum fields belong to a **security-sensitive closed vocabulary**:

- `SignatureAlgorithm`
- `AuthenticationMode`
- `EncryptionProfile`
- `AuthorizationDecision`
- `PaymentCaptureInstruction`

For these fields, unknown values can create downgrade risks or interpretation ambiguity. Strict rejection may itself be a security requirement. Only open a vocabulary after reviewing contract semantics, fallbacks, and security policies.

## 7. Strategy 4 — An `UNKNOWN`/`OTHER` Constant and What It Does Not Solve

A common idea is adding a constant:

```java
public enum OrderStatus {
    NEW,
    PROCESSING,
    SHIPPED,
    CANCELLED,
    UNKNOWN
}
```

However, a standard generated `fromValue()` accepts only annotated/listed lexical values. Adding `UNKNOWN` in Java does not create a rule that "any unrecognized string maps to `UNKNOWN`."

### 7.1. If You Control Binding, You Need an Explicit Adapter

An adapter can map unknown values to `UNKNOWN`, but you must decide whether to retain the raw input. Returning only `UNKNOWN` loses `RETURNED`:

```java
public record MappedStatus(
    OrderStatus known,
    String rawValue
) {}
```

For auditing or forward compatibility, keeping both is usually better than returning `UNKNOWN` alone.

### 7.2. Unknown Does Not Mean `null`

Avoid:

```java
try {
    return OrderStatus.valueOf(raw);
} catch (IllegalArgumentException ex) {
    return null;
}
```

A `null` result can be confused with:

- An absent XML element.
- An element carrying `xsi:nil="true"`.
- Data dropped during mapping.
- An unknown value silently downgraded.

Keep `ABSENT`, `NIL`, `KNOWN`, and `UNKNOWN` distinct if the contract or business logic differentiates them.

### 7.3. When Is an `UNKNOWN` Fallback Appropriate?

- Displaying status lists where unrecognized values can render as "New".
- Storing messages for investigation or forwarding through a gateway.
- Analytics counting unknown statuses without making business assumptions.

Never use `UNKNOWN` to:

- Authorize payments or refunds.
- Bypass authorization checks.
- Decide whether an order has shipped.
- Bypass security policies because an algorithm or role is "unrecognized".

### 7.4. Make Fallbacks Observable

Define metrics and log categories:

```text
soap_enum_unknown_total{field="orderStatus",contractVersion="v1"}
soap_enum_unknown_rejected_total{operation="CancelOrder"}
```

Never put raw enum values or high-cardinality partner IDs into metric labels. Raw values can be stored in controlled audit records with truncation/redaction and correlation IDs.

## 8. Strategy 5 — Decouple Business Vocabularies from XSD Enums

A schema may choose a closed enumeration for strict contract control or a faceted string to allow growth. For multi-consumer systems, a durable choice is **separating the wire contract's lexical vocabulary from the internal state machine**.

### 8.1. A Wire Value Is Not Automatically a Domain State

```text
SOAP wire:
  status = "RETURNED"

Integration model:
  OrderStatusValue(rawValue="RETURNED", known=null)

Domain state:
  no matching KnownOrderStatus

Business decision:
  disallow transitions/refunds until state is understood
```

The wire model can accept new values and preserve them for forwarding or auditing. The domain model contains only states the system understands and governs.

### 8.2. State Machines Must Fail Closed on Sensitive Transitions

A state machine must never do:

```java
if (status == null || status == UNKNOWN) {
    return RefundDecision.ELIGIBLE;
}
```

This is a critical logic flaw: an unrecognized state is treated as qualifying for a refund.

Instead:

```java
public RefundDecision decideRefund(OrderStatusValue value) {
    KnownOrderStatus status = value.known();
    if (status == null) {
        return RefundDecision.MANUAL_REVIEW;
    }

    return switch (status) {
        case CANCELLED -> RefundDecision.ELIGIBLE;
        case SHIPPED -> RefundDecision.REVIEW_REQUIRED;
        case NEW, PROCESSING -> RefundDecision.NOT_ELIGIBLE;
    };
}
```

`MANUAL_REVIEW` is an **illustrative business policy**; each system must define the proper action per operation. The key rule: unknown must never default to a permissive privilege or favorable outcome.

### 8.3. Closed Vocabularies Remain Useful for Consumer-Sent Requests

Not every enum should be open. Evaluate **request and response directions separately**:

- A consumer calling `CancelOrder` may be restricted to sending `CANCELLED` or an instruction from a closed set.
- A provider returning `GetOrderResponse` may introduce new lifecycle states over time.
- A read-only query consumer may retain unknown values for display, whereas a command consumer may need to know the exact state before proceeding.

A sensible pattern is **closed enums on the request side, extensible strings on the response side**, when business semantics and WSDL/XSD permit.

### 8.4. Distinguish New Values from Bad Data

If an XSD switches from enum to string, parsers may receive inputs like:

```text
RETURNED
returned
RETURNED␠
RETURNED␀
```

Not all of these are "valid future values." Specify:

- Is casing significant?
- Is whitespace preserved, collapsed, or rejected per XSD type?
- Which character sets/control characters are allowed?
- Maximum lexical length?
- Must values belong to a registered controlled vocabulary?

Do not blindly normalize all inputs with `.toUpperCase()`/`.trim()` if the contract treats lexical values as case-sensitive; incorrect normalization can merge two distinct values into one.

### 8.5. Define Closed-Enum vs. Unknown Policies per Field

Do not convert every simpleType enumeration to `String` just so a consumer can parse extra values. For signature algorithms, authentication modes, access permissions, or payment instructions, unknown values introduce downgrade or interpretation risks. Strict rejection can be an intentional security control.

## 9. Schema Versioning and Rolling Out Enum Changes

### 9.1. Inventory Consumers Before Changing the Contract

A provider might serve:

```text
Partner A -> 2022 client (generated enum v1)
Partner B -> 2024 client (generated enum v1)
Internal service C -> generated enum v2
New UI gateway -> string-tolerant wire DTO
```

If the provider deploys the new enum and immediately emits `RETURNED`, the two v1 consumers can fail. Inventory consumers and **verify behavior by actual version**, not by guessing from partner names.

### 9.2. Provider-First or Consumer-First?

| Change | Recommended rollout order |
| --- | --- |
| Consumers regenerate to learn new enum | Consumers first, provider emits new value later |
| Consumers switch to tolerant `String`/open value | Tolerant consumers first, provider emits new value later |
| Provider only adds enum to XSD without emitting it | Publish schema, keep old behavior until consumers are ready |
| Provider must emit new value immediately | Use versioned endpoint/contract or ensure all consumers upgrade first |
| Security-sensitive enum | Strict contract/versioning; never silently fall back on unknown |

### 9.3. Namespace Version or Endpoint Version?

When semantics shift significantly, publish a new contract version:

```text
v1 namespace:
  urn:example:orders:v1

v2 namespace:
  urn:example:orders:v2

v1 endpoint:
  /ws/orders/v1

v2 endpoint:
  /ws/orders/v2
```

For example, v2 can use an extensible status string while v1 keeps a closed enum. Namespace versioning and endpoint versioning are design choices; you do not necessarily have to change both if deployment contracts provide another compatibility boundary.

**Never keep the same QName while changing semantics incompatibly and expect old JAXB models to understand.**

### 9.4. XSD Imports/Includes and Generated Model Versions

JAXB models can be generated across multiple imported/included schemas. An enum type may live in a shared XSD:

```text
orders-service.xsd
  -> common-types.xsd
       -> OrderStatus enumeration
```

Editing `common-types.xsd` can affect many operations and WSDLs, not just `GetOrderResponse`. When updating:

- Pin schema dependencies, versions, and checksums.
- Review all affected generated classes.
- Never pull XSDs from unstable remote URLs during builds.
- Manage package/name collisions when multiple namespaces generate in one project.
- Verify JAXB episode/binding files in multi-module codegen setups.

### 9.5. Generated Sources Are Toolchain Artifacts

In Maven/Gradle projects, XJC/plugin versions, binding customizations, and Java/JAXB runtimes all affect generated classes. A reproducible build should record:

```text
WSDL/XSD version or checksum
XJC/codegen plugin version
JAXB API/runtime version
Binding customization files
Generated package names
JDK/toolchain version
Generation command/task
```

Never edit generated classes directly inside `target/generated-sources` or `build/generated`. To change a Java type, update schema/binding/plugin configuration or build a separate adapter/model.

## 10. XSD Validation in Spring-WS: Ordering and Consequences

### 10.1. Request and Response Validation Are Separate Directions

`PayloadValidatingInterceptor` can validate SOAP requests and/or responses against XSD when configured. A SOAP client can also validate responses if client-side marshallers/validators/interceptors are configured.

Conceptual flow:

```text
Client request:
  JAXB marshal
  -> optional request schema validation
  -> HTTP sender

Server:
  SOAP message factory
  -> optional request PayloadValidatingInterceptor
  -> JAXB unmarshal / endpoint
  -> response creation
  -> optional response validation
  -> sender

Client response:
  SOAP message parse
  -> optional response schema validation
  -> JAXB unmarshal
  -> application mapping
```

Actual interceptor/adapter ordering depends on configuration and Spring-WS version. Do not rely on this diagram as a guarantee that a specific interceptor runs before every parser operation.

### 10.2. Provider Adds an Enum While Client Still Uses the Old Schema

If the client enables response validation with the old enum XSD:

1. Well-formed XML and the SOAP Envelope parse fine.
2. The validator inspects the payload and sees `RETURNED` is outside the old XSD restriction.
3. Validation fails, and the client may never reach JAXB unmarshalling.

Whether the generated Java enum has an adapter does not alter the old schema. You must update the schema/validation policy or have the provider keep emitting old values for that consumer.

### 10.3. Do Not Disable All Schema Validation to Hide Errors

A quick workaround is removing `PayloadValidatingInterceptor` or turning off all response validation. That may let `RETURNED` through, but you also lose enforcement of:

- Element order and cardinality.
- Required fields, namespaces, and QNames.
- Datatype bounds and lengths.
- Fault detail schemas.
- Protection against malformed or hostile XML structures constrained by the contract.

If you need an open enum, **open that specific `simpleType`** or version the contract while keeping validation enabled for everything else.

### 10.4. Separating Transport Schemas from Payload Schemas?

SOAP Envelope/Header schemas and payload XSDs can be validated at different layers. However, opening a payload enum must never cause the application to skip SOAP security or Envelope validation. Select the matching schema version per endpoint and keep XSD payload validation active for all fields outside the extensible enum.

### 10.5. Handling `UnmarshalException` Properly

On the SOAP client, distinguish:

| Failure | Cause | Handling |
| --- | --- | --- |
| Schema validation failure | Value outside old XSD enum | Check schema version / provider contract |
| JAXB enum conversion failure | Generated enum lacks lexical value | Regenerate or use tolerant wire mapping |
| Unexpected element/QName | Wrong namespace or root element | Check WSDL/XSD/JAXB element mapping |
| Missing required property | Incomplete XML or version mismatch | Contract tests / provider response |
| SOAP Fault | Server intentionally returned a Fault | Use Fault resolver / client exception handling |
| HTTP/TLS error | Never received valid SOAP response | Check transport/certificates; do not treat as enum failure |

Do not convert every `UnmarshalException` into a business `INVALID_STATUS` error: the server may not have returned a Fault at all, and the root cause may be a contract mismatch.

## 11. Examples Testing New and Old Enum Values

Tests should run against the **exact JAXB runtime, generated model, schema validator, and Spring-WS version** used by the project. The classes below are illustrative test fixtures; they do not replace interoperability tests against a real SOAP service.

### 11.1. Strict Enum: Known Value Unmarshals

Suppose the current generated class has:

```java
@XmlEnum
public enum StrictOrderStatus {
    @XmlEnumValue("NEW")
    NEW,
    @XmlEnumValue("PROCESSING")
    PROCESSING,
    @XmlEnumValue("SHIPPED")
    SHIPPED;

    public static StrictOrderStatus fromValue(String value) {
        return switch (value) {
            case "NEW" -> NEW;
            case "PROCESSING" -> PROCESSING;
            case "SHIPPED" -> SHIPPED;
            default -> throw new IllegalArgumentException(value);
        };
    }
}
```

With a generated JAXB model and matching root element:

```java
String knownXml = """
    <OrderStatus>SHIPPED</OrderStatus>
    """;

JAXBElement<StrictOrderStatus> known =
    unmarshaller.unmarshal(
        new StreamSource(new StringReader(knownXml)),
        StrictOrderStatus.class
    );

assertEquals(StrictOrderStatus.SHIPPED, known.getValue());
```

This snippet assumes the JAXB context knows the corresponding global element/type; real projects may need a root element namespace or `ObjectFactory` matching the XSD. Do not treat a namespace-less element above as a complete SOAP contract.

### 11.2. New Value Can Break Strict Enums

A test can verify the generated converter directly:

```java
assertThrows(
    IllegalArgumentException.class,
    () -> StrictOrderStatus.fromValue("RETURNED")
);
```

This tests the **generated conversion method in the example**. With a different XJC/provider version, inspect the actual method or test JAXB unmarshalling directly and assert the appropriate exception class/cause; do not hardcode identical wrapper exceptions across all runtimes.

### 11.3. XSD Validation Rejects the New Enum

With the old schema:

```java
String responseXml = """
    <ord:GetOrderResponse
        xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-100</ord:orderId>
        <ord:status>RETURNED</ord:status>
    </ord:GetOrderResponse>
    """;

assertThrows(
    SAXException.class,
    () -> oldSchema.newValidator().validate(
        new StreamSource(new StringReader(responseXml))
    )
);
```

This assumes the old XSD defines the elements/types with matching QNames and `status` only lists the old enum values. Actual exceptions may be wrapped by Spring interceptors/test harnesses; what matters is asserting that **validation fails before JAXB when the pipeline validates first**.

### 11.4. `String` Wire Model Retains New Values

```java
public class GetOrderResponseWire {
    private String status;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Mapping test:

```java
OrderStatusValue mapped =
    OrderStatusMapper.fromWire("RETURNED");

assertFalse(mapped.isKnown());
assertEquals("RETURNED", mapped.rawValue());
```

This is a unit test of the **application mapper** without needing a JAXB runtime. Write a separate JAXB test proving the response XML unmarshals into the `String` property when schema/bindings allow it.

### 11.5. Open Value Object Preserves Lexical Value on Round-Trip

```java
OpenOrderStatus unknown = OpenOrderStatus.of("RETURNED");

OrderStatusAdapter adapter = new OrderStatusAdapter();
String xmlValue = adapter.marshal(unknown);
OpenOrderStatus restored = adapter.unmarshal(xmlValue);

assertEquals("RETURNED", xmlValue);
assertEquals(unknown, restored);
assertTrue(restored.knownConstant().isEmpty());
```

This verifies adapter round-tripping of the raw value. It does not prove that the application's JAXB property annotations or binding customizations are applied by XJC/JAXB runtime.

### 11.6. Minimum Test Matrix

| Input | Strict enum / closed XSD | String / open model |
| --- | --- | --- |
| `NEW` | Accept | Accept, known |
| `PROCESSING` | Accept | Accept, known |
| `SHIPPED` | Accept | Accept, known |
| `RETURNED` | Reject if schema/generated model is old | Accept raw value, unknown |
| empty | Per XSD `minLength`/nillability | Per string constraints and mapper policy |
| Element absent | Per `minOccurs`/required property | Distinguish absent from `null` |
| `xsi:nil=true` | Per `nillable` and JAXB mapping | Distinguish `NIL` from `ABSENT`/`UNKNOWN` |
| whitespace/padding | Per XSD base type/whitespace facet | Per explicit lexical policy |
| very long | Reject per `maxLength`/transport limits | Still reject per length constraints |
| control characters | Reject per XML/schema/app policy | Do not allow just because it is a `String` |

Never use "because `String` can hold anything" as an excuse to drop XSD facets, length limits, XML parser security, or business validation.

## 12. Testing Real Spring-WS Client and Provider Contracts

### 12.1. Standalone JAXB Tests Do Not Prove the SOAP Response Path

A unit test calling JAXB `Unmarshaller` directly verifies only JAXB conversion. In Spring-WS, a response may pass through:

1. HTTP sender receiving status/headers/body.
2. SOAP message factory parsing Envelope/Header/Body.
3. Client interceptors and WS-Security validation.
4. Response schema validation if configured.
5. JAXB payload unmarshalling.
6. Exception resolvers/mapping and application service.

An earlier layer can fail before JAXB is ever invoked. Keep tests separate for **JAXB binding**, **XSD validation**, **SOAP client integration**, and **business handling**.

### 12.2. `MockWebServiceServer` for the SOAP Client

Example testing a Spring-WS client receiving a new status when the wire DTO is tolerant:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.anything;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

class GetOrderClientCompatibilityTest {

    @Test
    void preservesUnknownStatusFromResponse() {
        WebServiceTemplate template =
            TestSoapClientFactory.createStringWireTemplate();

        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource response = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-100</ord:orderId>
                <ord:status>RETURNED</ord:status>
            </ord:GetOrderResponse>
            """);

        server.expect(anything())
              .andRespond(withPayload(response));

        Object result = template.marshalSendAndReceive(
            new GetOrderRequestWire("ORD-100")
        );

        GetOrderResponseWire wire =
            (GetOrderResponseWire) result;
        assertEquals("RETURNED", wire.getStatus());

        server.verify();
    }
}
```

`TestSoapClientFactory`, `GetOrderRequestWire`, and `GetOrderResponseWire` are illustrative test fixtures. In a real project, configure the JAXB marshaller/unmarshaller, root element, namespace, SOAP version, and request payload to match your model.

**Note:** `MockWebServiceServer` replaces the transport sender and does not test real networking/TLS. If the client validates responses against the old enum XSD, this test will fail before JAXB; that is behavior to test and document, not a reason to delete validation arbitrarily.

### 12.3. Test Strict Response Validation

If the project has an interceptor/validator checking responses:

- Configure the exact old XSD fixture with the closed enum.
- Return a SOAP payload with `RETURNED`.
- Verify the response is rejected at the validation layer.
- Check the exception/cause for your actual Spring-WS version.
- Assert the business mapper never receives the response or runs further.

This test proves the old consumer is genuinely strict rather than guessing from generated source.

### 12.4. SOAP Faults and Unknown Enums Are Not the Same

A server may return a valid SOAP Fault whose Fault Detail has its own enum field. Clients must distinguish:

- Normal response with a new status.
- SOAP Fault with a known fault code/detail.
- SOAP Fault detail containing a new enum unknown to the client.
- Malformed XML or schema-invalid payload.
- HTTP/TLS transport error.

A Fault detail can also contain generated enums and hit the exact same issue. Do not assume Faults need no compatibility tests.

### 12.5. Interceptors/Logging Must Not Alter Lexical Values

SOAP logging interceptors may record payloads or re-marshal/unmarshal messages. For tolerant designs:

- Log field name, partner, contract version, and classification (known/unknown).
- Truncate and sanitize raw values.
- Do not modify casing or whitespace outside policy.
- Do not replay/unmarshal the message twice with conflicting strict and tolerant models.
- Do not log entire SOAP Bodies containing PII, tokens, or security headers just to spot unknown enums.

### 12.6. Test That Business Logic Prevents Side Effects on Unknown States

If an unknown status is preserved in read paths, test the command path separately:

```java
@Test
void unknownStatusDoesNotPermitRefund() {
    OrderStatusValue status =
        OrderStatusMapper.fromWire("RETURNED");

    assertThrows(
        UnsupportedStatusException.class,
        () -> refundService.refund(status)
    );

    verify(paymentGateway, never()).refund(any());
}
```

`refundService`, `paymentGateway`, and the mapper are illustrative fixtures. The goal is ensuring unknown enums **trigger no side effects** when business logic does not recognize the semantics.

## 13. Version Matrix and Contract Tests in CI

### 13.1. Store Fixtures for Old and New Providers

A contract fixture directory can be structured as:

```text
src/test/resources/contracts/orders/
  v1/
    get-order-response-new.xml
    get-order-response-shipped.xml
    get-order-response-cancelled.xml
    get-order-response-schema.xsd
  v2/
    get-order-response-returned.xml
    get-order-response-schema.xsd
```

This is an example structure. Fixtures should record clear provenance (provider build/version, capture date, WSDL/XSD checksum) and contain no real PII or secrets.

### 13.2. Consumer/Provider Matrix

| Consumer build | Provider fixture | Expectation |
| --- | --- | --- |
| C1 strict enum | P1 old values | Pass |
| C1 strict enum | P2 new value | Reject cleanly, no wrong side effects |
| C2 regenerated enum | P1 old values | Pass |
| C2 regenerated enum | P2 new value | Pass once semantics implemented |
| C3 tolerant string | P1 old values | Pass, known mapping |
| C3 tolerant string | P2 new value | Parse/retain raw; business policy decides |
| C3 tolerant string | malformed lexical input | Reject per XSD/validation rules |

### 13.3. When Should a Schema Compatibility Checker Run?

CI can diff XSD/WSDL and report:

- Added/removed/renamed enumeration values.
- QName/namespace/type/element changes.
- `minOccurs`/`maxOccurs`, `nillable`, and facet changes.
- Sequence/order/choice changes.
- Changed import/include locations or checksums.
- Changed SOAP bindings, `soapAction`, or addressing policies.

Not every XSD diff has a single automatic compatibility verdict. Enum additions depend heavily on consumer bindings and validators. A checker should flag them as **potentially breaking** and require tests/approval rather than blindly declaring "adding an enum is safe."

### 13.4. Provider Contract Tests

The provider should test:

1. Is every published enum value serialized with the right lexical value?
2. Does the provider emit `RETURNED` only when allowed by operation/state transitions?
3. Are WSDL/XSD published at the exact version without contract-runtime mismatch?
4. Are SOAP response namespaces, element order, and optional fields accurate?
5. Are responses/Faults validated against the provider schema?
6. Have old consumers been identified with a rollout/compatibility plan?

### 13.5. Consumer Contract Tests

The consumer should test:

1. All known values map to the right domain semantics.
2. Unknown values follow policy (reject, preserve, quarantine, or manual review).
3. Missing/nil/empty/whitespace cases stay distinct where required by the contract.
4. Is the schema validator enabled, and does it load the right schema version?
5. Unknown values never bypass authorization or state machine guards.
6. SOAP Faults and transport failures are classified separately from JAXB exceptions.

### 13.6. Never Use a Live Provider WSDL as an Unstable Build Source

Consumer builds that download the latest WSDL/XSD on every run cause generated models to change unexpectedly and break reproducibility. Pin contract artifacts, review diffs, and bump versions intentionally. Dynamic runtime WSDL discovery is suitable only with explicit design, caching, trust, and compatibility policies.

## 14. Migration Plan for Multiple Live Consumers

### 14.1. Classify Consumers

| Consumer group | Current model | Strategy |
| --- | --- | --- |
| Internal service with frequent releases | Strict generated enum | Regenerate and deploy first |
| Partner with slow release cycles | Strict generated enum | Keep provider on old values, dedicated endpoint/version, or gateway adapter |
| Read-only reporting | Custom response parsing | `String`/open value may fit |
| Financial command client | Strict enum and state machine | Strict rejection/versioning; no implicit unknown fallback |
| Integration gateway/relay | Needs to forward XML | Preserve raw lexical value without interpreting |
| Hard-to-upgrade legacy runtime | Old JAXB / missing build tools | Adapter boundary or versioned SOAP endpoint |

### 14.2. Gateway Compatibility Adapter

An integration gateway can receive new SOAP responses and translate them back to the old contract for legacy consumers:

```text
Provider v2
  -> Gateway (understands new enum value)
     -> Partner A v1: map RETURNED to agreed legacy representation
     -> Partner B v1: reject/quarantine if no safe mapping
     -> Consumer v2: forward RETURNED
```

**Map to an old value only when business semantics are equivalent.** For instance, `RETURNED` is not necessarily equivalent to `CANCELLED`; mis-mapping can corrupt reports, refunds, or shipping states.

### 14.3. Do Not Emit Unknown Values Until Consumers Are Ready

The provider can:

- Add the enum value to the schema while keeping a feature flag disabled.
- Enable per partner, tenant, or capability negotiation.
- Provide a v2 endpoint for upgraded consumers.
- Track metrics on consumers still using v1.
- Emit the new value by default only after the transition window.

Capability headers or partner registrations are metadata; authenticate the source and never let clients self-assert "I support `RETURNED`" without trusted enrollment/authorization.

### 14.4. Time-Bounded Fallback Support

```text
Fallback rule:
  input status: RETURNED
  consumer group: Partner A / contract v1
  mapped output: [only if semantically agreed]
  reason: compatibility bridge
  owner: integration team
  expiry date: [approved date]
  removal condition: all v1 consumers migrated
```

Fallbacks without an owner or expiry date easily become permanent contract behavior and make future upgrades harder.

### 14.5. Database and Downstream Contracts Must Evolve Too

When a SOAP consumer retains raw enum strings:

- Database columns must be wide enough and allow new values.
- `CHECK` constraints or native DB enum types may still reject them.
- Downstream Kafka/event schemas or REST APIs might still enforce closed enums.
- Analytics/reporting mappings need unknown buckets and retention policies.
- Search indexes and BI dimensions need updated vocabularies.

Do not swap only the generated JAXB enum and assume the whole system is forward-compatible.

### 14.6. Concrete Rollout Plan

A controlled rollout can follow:

1. **Inventory:** identify WSDL/XSD versions, JAXB model versions, and consumer owners.
2. **Classify:** mark which enum fields are closed/security-sensitive and which can be extensible.
3. **Design:** choose strict regeneration, `String` wire model, open value object, or v2 endpoint.
4. **Prepare:** update consumer models/validation and test all existing values first.
5. **Deploy consumers:** roll out tolerant/aware consumers before the provider emits new values.
6. **Enable provider:** enable emitting the new value per partner/tenant/feature flag.
7. **Observe:** monitor unknown-value metrics, unmarshalling/validation failures, and business rejections.
8. **Expand:** broaden rollout gradually as tests and metrics confirm readiness.
9. **Retire:** remove fallbacks and legacy endpoints once old consumers are gone and the agreed window expires.

### 14.7. Rollback Plan

If an unknown value breaks consumers:

- The provider can pause emitting the new value (if business rules permit).
- Revert consumers to the previous version only if the provider still emits old values.
- Gateways can quarantine or bridge responses that cannot be translated safely.
- Never alter committed data to pretend a transaction never happened.
- For operations with side effects, look up transaction state before retrying.

Rolling back an application binary does not undo an already-executed business transaction.

## 15. Diagnosing Enum/JAXB Failures After a Provider Contract Change

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| Schema validation failure at status `RETURNED` | Client validates against old XSD | Actual schema resource/validator, contract version |
| JAXB `IllegalArgumentException` from `fromValue` | Generated enum lacks lexical value | Generated source, XJC version, sanitized raw response value |
| `UnmarshalException` with unclear cause | Wrapper hides enum conversion/schema error | Nested causes and pipeline ordering |
| Valid XML yet property is `null` | Adapter maps unknown to `null`, or element is absent/nil | Adapter, JAXB annotations, nillability |
| New consumer still rejects new value | New JAXB model paired with stale XSD in validator | Schema cache, classpath resources, interceptor |
| Only one operation fails | Operation uses a different enum type/common XSD | QName/type mapping and imports/includes |
| Regeneration did not add enum constant | XJC reads old schema artifact | Resolved XSD/checksum/codegen task |
| Generated code changed outside the enum | Plugin/JAXB version or bindings changed | Review generated diff, pin toolchain |
| New value parses yet business logic fails | Domain enum/state machine still closed | Mappers, switches, DB constraints, downstream |
| All statuses turn into `UNKNOWN` | Overbroad fallback or adapter hides distinctions | Mapping rules, unknown metrics, raw value retention |
| Unknown state allows refund/action | Unsafe default fallback | Fail-closed business policy, side-effect tests |
| Old consumers suddenly fail after provider deploy | Provider started emitting new value ahead of rollout | Release timeline, provider feature flags |
| Fault detail fails to unmarshal | New enum sits inside XSD Fault schema | Fault models and compatibility fixtures |
| JAXB passes yet SOAP client test fails | Validation/interceptor/security layer fails before/after JAXB | Test each pipeline layer individually |
| One partner fails while another passes | Different contracts, versions, or capabilities | Partner-specific schemas/models/feature flags |
| Database rejects raw value | Old column `CHECK`/native enum constraint | DB migration and mapping |
| Downstream JSON rejects unknown | Downstream contract also uses a closed enum | Version downstream or map explicitly |
| Schema pattern rejects new value | New lexical value fails facet | XSD pattern/length; do not drop validation entirely |

### 15.1. Ordered Diagnostic Steps

```text
1. Did SOAP request/response HTTP/TLS transport succeed?
2. Did SOAP Envelope/Header parsing succeed?
3. Did WS-Security signature/decryption succeed?
4. Is a response XSD validator active; which schema version/checksum?
5. Which generated class does the JAXB unmarshaller use; does enum fromValue include the new value?
6. Is there an XmlAdapter or String -> domain enum mapping?
7. What unknown policy does the business service enforce; were any side effects triggered?
8. Do DB and downstream contracts accept the raw value?
```

Do not rush to disable all interceptors. Identify **the first layer that rejects** first.

### 15.2. Minimal Safe Debug Log Without Leaking Data

```text
event=SOAP_ENUM_UNRECOGNIZED
operation=GetOrder
field=status
contractNamespace=urn:example:orders:v1
consumerSchemaVersion=v1
providerVersion=...
classification=UNKNOWN_VALUE
requestId=req-42
outcome=PRESERVED_OR_REJECTED
```

This is a recommended log metadata structure. Log raw enum values only if permitted, validated/truncated, and safe against log injection. Never log raw SOAP Bodies, credentials, WS-Security tokens, or customer data.

## 16. Anti-Patterns to Avoid

### 16.1. Hand-Editing Generated Enums

Adding constant `RETURNED` to XJC-generated source without updating XSD/bindings. The next codegen run overwrites it, and the model drifts from the contract source of truth.

### 16.2. Mapping All Unknowns to Success

An unknown status does not mean success, completed, or safe. Doing so can trigger unintended downstream processing.

### 16.3. Catching Every Exception and Returning `UNKNOWN`

A JAXB exception can stem from malformed XML, wrong namespaces, security failures, or a new enum. A catch-all hides contract bugs and can turn malicious messages into "valid" objects.

### 16.4. Disabling XSD Validation Entirely

Making one enum field extensible does not justify abandoning sequence checks, required fields, lengths, namespaces, datatypes, or security constraints. Update only the target type/facets and re-test.

### 16.5. Changing XSD Without Regenerating or Checking Models

Running a new schema with an old generated model splits the contract. Likewise, reading a live remote WSDL while building models from an old local XSD creates drift.

### 16.6. Exposing Internal Java Enums Directly as Wire Contracts

Domain enums may contain internal states never meant for SOAP exposure, or lack lexical values the provider emits. Maintain an explicit mapping boundary between domain and wire.

### 16.7. Using Raw `String` for Security-Sensitive Policies

Algorithm, mode, or authorization fields should not blindly accept arbitrary unknown strings. Closed vocabularies and strict rejection are essential safeguards in many fields.

### 16.8. Skipping Tests for SOAP Faults and Error Payloads

Enums can appear inside Fault Details. Testing only happy-path responses does not prove the full SOAP contract is compatible.

## 17. Practical Exercises with Answers

### Exercise 1. Is adding an enum value guaranteed backward-compatible?

The provider adds `RETURNED` to `OrderStatus` in XSD. An old consumer uses an XJC-generated Java enum containing only `NEW`/`PROCESSING`/`SHIPPED`.

**Answer:** Not guaranteed. The consumer may fail XSD validation if the old schema is enforced; even without validation, the generated enum converter can fail because it lacks `RETURNED`. Test the actual pipeline.

### Exercise 2. How do XSD validation and the JAXB enum converter differ?

A response with status `RETURNED` is rejected.

**Answer:** The XSD validator checks whether the lexical value belongs to the schema's enumeration facet. The JAXB converter maps the lexical value to a Java enum constant. Both layers can reject independently; which fails first depends on pipeline configuration.

### Exercise 3. Do generated enums automatically update to match the server?

**Answer:** No. Generated classes come from the XSD/toolchain at build time. Adding an enum value on the server does not alter bytecode in already-compiled consumers.

### Exercise 4. If validation is turned off, will the old consumer definitely parse `RETURNED`?

**Answer:** No. The old generated enum can still throw an exception when the converter cannot find the value. Disabling validation removes only one check while forfeiting other schema protections.

### Exercise 5. Does regenerating JAXB solve all compatibility issues?

**Answer:** No. It adds the new constant to the wire model, yet `switch` statements, MapStruct mappers, database constraints, JSON APIs, and business state machines may still not understand the new state. Downstream tests are required.

### Exercise 6. When should you regenerate the consumer?

**Answer:** When consumer releases are controlled, the new value requires explicit semantics, and the consumer must act on it accurately. Deploy the new consumer before the provider begins emitting the new value.

### Exercise 7. When should you use `String` on the wire?

**Answer:** When the field represents an extensible vocabulary, the consumer must accept/forward future values, and the contract does not demand strict enumeration. Keep length/pattern/character constraints and explicit business mappings.

### Exercise 8. Is changing the Java property to `String` while keeping the XSD enumeration enough?

**Answer:** No, if the old XSD validator still runs: it can reject `RETURNED` before JAXB runs. To be tolerant, update the validation path, use an open schema, or version the contract.

### Exercise 9. Can an `XmlAdapter` fix a closed generated enum on its own?

**Answer:** No. The adapter needs a `ValueType` capable of representing unrecognized lexical values (typically `String`) and a `BoundType` such as an open value object/custom type. Wrapping a closed generated enum still cannot represent `RETURNED`.

### Exercise 10. Why does a `String` → `OpenOrderStatus` adapter work well?

**Answer:** `String` preserves any lexical value; `OpenOrderStatus` holds the raw value while providing known-constant lookup. The consumer retains new values without losing semantic checks.

### Exercise 11. Should you just add `UNKNOWN` to the generated enum and call it done?

**Answer:** No. Generated `fromValue` usually maps only annotated/listed lexical values; `UNKNOWN` does not automatically act as a wildcard. You need an explicit adapter/mapping and should keep the raw value for auditing or forwarding.

### Exercise 12. Should unknown statuses map to `null`?

**Answer:** Usually no. `null` can mean an absent field, `xsi:nil`, or lost data. Use a dedicated `UNKNOWN` state and preserve the raw lexical value to avoid losing information.

### Exercise 13. Can an unknown status be displayed in a UI?

**Answer:** Yes, if the UI merely displays it with proper sanitization and length bounds. However, never treat it as a known state to authorize payments, refunds, or state transitions.

### Exercise 14. How should unknown status be handled in a payment command?

**Answer:** Fail closed or route to manual review per business policy—never permit by default. Tests must verify zero side effects.

### Exercise 15. What about an XSD string `simpleType` with a `pattern`?

The provider adds `RETURNED`, but an old pattern only permits words starting with `NEW`/`PROCESSING`/`SHIPPED`.

**Answer:** The validator still rejects `RETURNED` because of the pattern facet. Switching enum to string does not make arbitrary lexical values valid; update facets intentionally and test.

### Exercise 16. Does `xs:token` differ from `xs:string`?

**Answer:** Yes. `xs:token` has a `collapse` whitespace facet per XSD datatype semantics, whereas `xs:string` preserves whitespace. When lexical equality or casing matters, choose the right base type and normalization rather than trimming/uppercasing arbitrarily.

### Exercise 17. What if the provider emits a new enum before consumers upgrade?

**Answer:** Strict old consumers can fail. Keep a provider feature flag off, deploy tolerant/regenerated consumers first, or expose a new versioned endpoint/namespace. For partners unable to upgrade, use a compatibility bridge only if semantic mapping is safe.

### Exercise 18. Consumer uses the new XSD but an old generated JAXB model

**Answer:** Validation may pass `RETURNED`, yet the old JAXB enum converter can still fail. Synchronize schema, generated model, and binding configs, and test the version matrix.

### Exercise 19. New generated JAXB model paired with a validator loading the old XSD

**Answer:** The JAXB model knows the new constant, yet the response validator can still reject before unmarshalling. Inspect schema resources/caches/configs and version validators alongside models.

### Exercise 20. How do you verify real SOAP responses?

**Answer:** Use pinned provider fixtures/versions, `MockWebServiceServer` for client SOAP mapping, real HTTP/SOAP integration tests when security/transport matters, and assert schema validation, JAXB mapping, and business behavior separately. Mocks do not prove TLS or real provider behavior.

### Exercise 21. Are new enums in SOAP Faults always harmless?

**Answer:** No. Fault Details are part of the XML contract and can use generated enums too. Test Fault schemas/models separately, not only happy-path responses.

### Exercise 22. Can `RETURNED` be translated to `CANCELLED` for old consumers?

**Answer:** Only if the two states are genuinely equivalent semantically and both parties approve it. Otherwise, mis-mapping corrupts refunds, shipping, and audits. Rejecting or quarantining is safer than mis-mapping.

### Exercise 23. Why must the database be checked too?

A consumer parses raw status `RETURNED` and tries to persist it into a native enum column or `CHECK` constraint allowing only `NEW`/`PROCESSING`/`SHIPPED`.

**Answer:** XML/JAXB compatibility does not automatically widen database vocabularies. Plan appropriate migrations, controlled raw status storage, or decoupled wire/domain mappings.

### Exercise 24. When should an enum NOT be made tolerant?

**Answer:** For signature algorithms, authentication modes, authorization decisions, payment instructions, or other security-sensitive fields where unknown semantics risk downgrades or ambiguity. Strict rejection and versioned contracts are safer.

## 18. Production and Acceptance Checklist

| Area | Verification question |
| --- | --- |
| Contract source | Which XSD/WSDL is the source of truth? Are versions/checksums tracked? |
| XSD enum | Is the enum field a closed vocabulary or extensible? |
| Change review | Are enum additions/removals/renames flagged as potentially breaking? |
| Consumers | Is there an inventory of all consumer versions and owners? |
| JAXB generation | Are XJC/plugin/JAXB runtime versions and binding files pinned? |
| Generated diff | Were constants, `@XmlEnumValue`, `fromValue`, packages, and QNames reviewed? |
| Validation | Which `PayloadValidatingInterceptor`/schema validators run on client/server, and with which schema version? |
| Ordering | Is validation or JAXB mapping the first layer to reject? Has this been tested? |
| Wire DTO | Are `String`/open values restricted to extensible vocabularies? |
| Adapter | Does the adapter preserve raw values and distinguish unknown/null/absent/nil? |
| Unknown semantics | Has each operation defined reject/preserve/manual-review/forward behavior? |
| Business state | Do unknown values never authorize refunds, payments, access, or transitions? |
| Security | Are closed enums for algorithms/auth modes/access policies kept strict? |
| Length/lexical | Are `maxLength`, patterns, whitespace, casing, and character sets enforced? |
| Database | Are columns, check constraints, and persistence enums compatible? |
| Downstream | Do downstream REST/events/Kafka/reporting/UI schemas use closed enums? |
| Faults | Do SOAP Fault detail enums have versioned fixtures/tests? |
| Test fixtures | Are old/new provider XMLs + XSD/WSDLs pinned? |
| Matrix | Were old-consumer/new-provider and new-consumer/old-provider pairs tested? |
| CI checks | Does the XSD diff checker flag breaking risks and require approval? |
| Rollout | Are consumer-first steps, feature flags, partner gating, and rollback clear? |
| Gateway | Are legacy mappings reviewed for semantics, owner, and expiry? |
| Observability | Do unknown-value and validation-failure metrics have low cardinality? |
| Logging | Are raw values, XML, and secrets sanitized/redacted? |
| Side effects | Do unknown/unmarshal errors avoid partial or duplicate transactions? |
| Release decision | Were integration tests executed with the exact JAXB/Spring-WS runtime/provider? |

### 18.1. Decision Template per Enum Field

```text
Contract field: OrderStatus
QName/type: {urn:example:orders:v1}OrderStatus
Direction: response / request / Fault Detail
Current XSD restriction: [...]
Current generated Java type: [...]
Validation enabled: yes/no; schema version [...]
New values proposed: [...]
Vocabulary policy: CLOSED / EXTENSIBLE
Unknown policy: REJECT / PRESERVE / QUARANTINE / MANUAL_REVIEW
Business operations allowed for unknown: none / explicitly listed
Raw value retention: location, length cap, retention [...]
Consumers affected: [...]
Rollout order: [...]
Test evidence: [...]
Owner/expiry: [...]
```

This is a review template for teams to fill out; never mark `PASS` without test evidence.

### 18.2. Workflow When Introducing a New Enum Value

1. Identify the field and the semantics of the new value.
2. Decide whether the vocabulary is closed or open; classify business/security risks.
3. Inspect deployed XSD facets and generated JAXB models.
4. Decide between regeneration, `String`/open value, adapter, or versioned contract.
5. Update validation schemas where appropriate while preserving remaining validations.
6. Run the old/new consumer–provider matrix and SOAP Fault tests.
7. Test business state machines, persistence, and downstream side effects.
8. Deploy consumers/providers according to the rollout plan.
9. Monitor unknown metrics, SOAP errors, and partner health.
10. Retire fallbacks once all consumers are ready.

## 19. Summary

**Adding an XSD enumeration value can break old consumers**, because both schema validation and JAXB-generated enums can operate on a closed set of values fixed at build time.

- XSD enumerations define the lexical values accepted by validators.
- XJC typically generates Java enums with fixed constants and a conversion method; values missing from the model cause mapping/unmarshalling failures.
- Regenerating models works when consumer rollouts are controlled and explicit semantics are needed for new values.
- Wire DTOs using `String` or open value objects suit extensible vocabularies; keep raw values and isolate them from domain state.
- `XmlAdapter` requires a `ValueType` able to hold unknown strings; adapters cannot bypass a strict XSD validator running earlier.
- `UNKNOWN` does not mean `null`, success, or authorization to execute business actions.
- Never disable all XSD validation just to accept a new value; open only the intended type/facets or version the contract.
- Request enums and security-sensitive fields often require closed vocabularies and strict rejection.
- Consumer-first rollouts, versioned fixture matrices, provider/consumer contract tests, and observability catch incompatibilities before production.
- Check database/downstream schemas and SOAP Fault details too; JAXB is not the only boundary.

### Mental Model

```text
Provider XSD v2 adds RETURNED
          |
          v
SOAP response contains RETURNED
          |
          v
Consumer XML / SOAP parsing
          |
          v
Response XSD validation?
   | yes, old closed enum -> reject
   | no / open schema
          v
JAXB binding
   | generated closed enum -> conversion may fail
   | String/open value -> retain raw lexical value
          v
Domain mapping
   | known -> known business state
   | unknown -> reject / preserve / quarantine / manual review
          v
Business authorization + state machine
          |
          v
No unsafe side effects for unknown semantics
```

**Core takeaway:** enum compatibility does not live solely in XSD or Java enums. It is the combined result of schema validation, code generation, binding, business semantics, persistence, and rollout ordering between the provider and every consumer.

### References

- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/).
- [Jakarta XML Binding API — XmlAdapter](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/annotation/adapters/XmlAdapter).
- [Eclipse JAXB RI — JAXB/XJC](https://eclipse-ee4j.github.io/jaxb-ri/).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — PayloadValidatingInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — WSDL 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
