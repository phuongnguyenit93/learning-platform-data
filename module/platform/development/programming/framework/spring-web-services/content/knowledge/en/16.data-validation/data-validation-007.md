# Cross-Field Validation and Business Rules After XML Parsing

## 1. Why Is Schema-Valid XML Not Necessarily a Valid Request?

In a **contract-first** SOAP service built with **Spring Web Services (Spring-WS)**, the XSD lets systems agree on XML shape: element names, namespaces, order, datatypes, required fields, and certain value facets. JAXB/OXM reads the XML and instantiates Java objects. Yet **neither step is sufficient to verify that a request is valid from a business standpoint**.

For example, consider a shipment-creation call with these fields:

- `deliveryMode = HOME`: deliver to a street address.
- `deliveryAddress`: destination address, optional at the schema level.
- `pickupPointCode`: counter pickup location code, also optional.
- `declaredValue`: declared package value.
- `codAmount`: cash-on-delivery amount, may be omitted.
- `pickupWindowStart` and `pickupWindowEnd`: scheduled pickup time window.

The XSD may allow both `deliveryAddress` and `pickupPointCode` to be optional. Yet business rules stipulate:

1. If `HOME`, `deliveryAddress` must be present and `pickupPointCode` must be omitted.
2. If `PICKUP`, `pickupPointCode` must be present and `deliveryAddress` must be omitted.
3. If `codAmount` is provided, it must be positive and cannot exceed `declaredValue`.
4. `pickupWindowEnd` must be strictly after `pickupWindowStart`.
5. The sending account must be active, authorized to create shipments, and permitted to use the requested pickup/delivery point.

Rules 1–4 are **cross-field validation**. Rule 5 is **stateful business policy validation**; it may require querying persisted data and verifying caller identity. You should not expect an XSD validator or JAXB unmarshaller to enforce all of these.

This lesson belongs to the **Data Validation** chapter of the **SPRING_WEB_SERVICES** module, building upon XSD/WSDL design, JAXB, SOAP endpoints/clients, and placing validation, SOAP Fault handling, interceptors, XML security, WS-Security, and certificates on the right boundaries.

### Objectives

After this lesson, you will be able to:

1. Distinguish well-formed XML, SOAP protocol, XSD, object-level, cross-field, and stateful business checks.
2. Design a JAXB-independent Java command/model for post-unmarshal cross-field validation.
3. Write an error-accumulating validator using `BigDecimal` and `Instant` with proper semantics.
4. Choose among manual validation, **Jakarta Validation class-level constraints**, and rules inside domain/application services.
5. Place schema validation, mappers, validators, authorization, and transactions properly within Spring-WS.
6. Map errors to **WSDL-structured SOAP Faults** without leaking internal information.
7. Design a test matrix covering combinatorial cases, stateful errors, concurrency, SOAP security, and client interoperability.

## 2. Validation Layers Do Not Replace One Another

A SOAP request passes through multiple control layers:

```mermaid
flowchart TD
    A[HTTP(S) request bytes] --> B[Transport, TLS/mTLS, size limits]
    B --> C[SOAP Envelope/Header/Body parsing]
    C --> D[XSD payload validation if configured]
    D --> E[JAXB/OXM unmarshal into contract object]
    E --> F[Contract Mapper -> Application Command]
    F --> G[Cross-field validation]
    G --> H[Caller identity + authorization]
    H --> I[Business policy/state validation]
    I --> J[Transaction, idempotency, persistence]
    J --> K[Response/typed Fault mapping]
```

This diagram illustrates **responsibility boundaries**; the exact runtime sequence of authentication, SOAP interceptors, schema validation, and unmarshalling depends on Spring-WS configuration. For instance, WS-Security must verify signatures before the application *trusts* signed data/headers, while the SOAP parser must read the message to locate the elements to verify.

| Layer | Question | Typical Tool / Location | Example Errors |
| --- | --- | --- | --- |
| Well-formed XML | Valid open/close tags, namespaces, encoding? | XML parser/message factory | Unclosed tag, malformed namespace declaration |
| SOAP protocol | Valid Envelope, role, `mustUnderstand`, SOAP version? | SOAP stack/interceptor | SOAP 1.2 sent to SOAP 1.1-only binding |
| XSD/contract | Valid QNames, `xs:sequence`, types, cardinality? | Schema validator, `PayloadValidatingInterceptor` | Missing `requestId`, invalid `xs:decimal` |
| Mapping | Can contract XML map to a Java command? | JAXB/OXM + mapper | Missing timezone under a UTC policy |
| **Cross-field** | Are fields mutually consistent? | Command validator, class-level constraint | `HOME` combined with `pickupPointCode` |
| **Business policy/state** | Is the action allowed in current system state? | Application/domain service | Account locked; pickup point suspended |
| Security/authorization | Who is the caller and which resources may they access? | TLS/WS-Security + authorization | Caller in tenant A submits tenant B's account |
| Persistence/integrity | Do invariants hold at commit time? | Transactions, DB constraints, idempotency | Two concurrent requests creating duplicate shipment IDs |

**Key takeaway:** successful JAXB unmarshalling only proves mapping succeeded under current settings; it **does not automatically trigger** full XSD validation, Jakarta Validation, or business rules.

## 3. Single-Field, Cross-Field, and Stateful Rules

### 3.1. Single-Field Rules

Require inspecting only one value:

- `requestId` is non-empty.
- `declaredValue > 0`.
- `currency` is in the supported currency list.
- `deliveryMode` is `HOME` or `PICKUP`.

Part of this can be expressed directly via XSD facets such as `minLength`, `enumeration`, or `minInclusive`. Jakarta Validation annotations like `@NotNull`, `@DecimalMin`, and `@Pattern` can supplement in Java where needed.

### 3.2. Cross-Field Rules

Require inspecting multiple values within **the same command**:

- `HOME` requires an address and forbids a pickup point code.
- `PICKUP` requires a pickup point code and forbids an address.
- `codAmount <= declaredValue`.
- `pickupWindowStart < pickupWindowEnd`.
- If the currency is `VND`, business policy might require whole integer amounts (confirm business conventions; never assume across all currencies).

A validator attached solely to `codAmount` cannot inspect `declaredValue`, so you need a validator over the **whole object** or a method seeing both fields.

### 3.3. Rules Requiring External State

Require consulting time-varying system state:

- Is the account active?
- Does the caller have permission on the account?
- Is the pickup/delivery point open and within capacity?
- Would this exceed the customer's COD limit?
- Has this `requestId` already been processed with a different payload?

Such rules do not belong inside JAXB annotations or pure class-level bean validators when they depend on repositories, transactions, and race conditions.

### 3.4. Rules Combining Fields and State

For example:

> When `deliveryMode=PICKUP`, `pickupPointCode` must be non-empty (cross-field), and that point must be enabled for this account at intake time (stateful).

Keep the two checks **separate** for clear error reporting and performance: reject structural contradictions before querying database state, and enforce permissions and state checks before writing data.

## 4. Example XSD: `CreateShipmentRequest`

Assume contract namespace `urn:example:shipment:v1` and SOAP 1.1 document/literal. The following XSD intentionally marks several fields optional because whether they are required **depends on other fields**.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:sh="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="RequestIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="DeliveryModeType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="HOME"/>
      <xs:enumeration value="PICKUP"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="DeliveryAddressType">
    <xs:sequence>
      <xs:element name="line1" type="xs:token"/>
      <xs:element name="city" type="xs:token"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="CreateShipmentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="sh:RequestIdType"/>
        <xs:element name="accountId" type="sh:RequestIdType"/>
        <xs:element name="deliveryMode" type="sh:DeliveryModeType"/>
        <xs:element name="deliveryAddress"
                    type="sh:DeliveryAddressType" minOccurs="0"/>
        <xs:element name="pickupPointCode"
                    type="xs:token" minOccurs="0"/>
        <xs:element name="declaredValue" type="xs:decimal"/>
        <xs:element name="codAmount"
                    type="xs:decimal" minOccurs="0"/>
        <xs:element name="currency" type="xs:token"/>
        <xs:element name="pickupWindowStart" type="xs:dateTime"/>
        <xs:element name="pickupWindowEnd" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CreateShipmentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="sh:RequestIdType"/>
        <xs:element name="shipmentId" type="sh:RequestIdType"/>
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Important distinctions:

- `xs:sequence` enforces XML tag ordering; it does **not** ensure `pickupWindowEnd` is after `pickupWindowStart`.
- `minOccurs="0"` allows omitting the element. It is not synonymous with `nillable="true"`; this example does **not** allow `xsi:nil="true"` on those optional fields.
- `xs:decimal` ensures valid decimal syntax, not non-negativity or `codAmount <= declaredValue`.
- `xs:dateTime` ensures timestamp syntax, yet in XSD 1.0 **does not require a timezone by default**. If business logic compares absolute instants, define an explicit timezone policy.
- `xs:token` normalizes whitespace per schema rules, yet data conditions in Java should still be verified independently when needed.
- Generated JAXB setters/getters do not enforce the cross-field rules above.

If two delivery modes diverge drastically, you can design the XSD with `xs:choice`, typed extensions, or separate global elements. However, `xs:choice` only constrains structural branches; in XSD 1.0 it does not arbitrarily bind `deliveryMode=HOME` to the address branch.

## 5. Schema-Valid XML with Cross-Field Errors

The following request has QNames, datatypes, and order compliant with section 4's XSD, yet is internally inconsistent:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <sh:CreateShipmentRequest>
      <sh:requestId>REQ-2026-5402</sh:requestId>
      <sh:accountId>ACCT-100</sh:accountId>
      <sh:deliveryMode>HOME</sh:deliveryMode>
      <sh:deliveryAddress>
        <sh:line1>12 Nguyen Hue</sh:line1>
        <sh:city>Ho Chi Minh City</sh:city>
      </sh:deliveryAddress>
      <sh:pickupPointCode>POINT-22</sh:pickupPointCode>
      <sh:declaredValue>500000</sh:declaredValue>
      <sh:codAmount>700000</sh:codAmount>
      <sh:currency>VND</sh:currency>
      <sh:pickupWindowStart>2026-12-03T15:00:00+07:00</sh:pickupWindowStart>
      <sh:pickupWindowEnd>2026-12-03T14:00:00+07:00</sh:pickupWindowEnd>
    </sh:CreateShipmentRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

There are **three cross-field errors** here:

1. `HOME` must not include `pickupPointCode`.
2. `700000` COD exceeds `500000` declared value.
3. End time 14:00 precedes start time 15:00 (same timezone).

A validator checking only against the schema above cannot catch these three issues. If the server still creates the shipment, structurally valid XML was mistaken for a business-valid request.

### 5.1. A Content-Valid Request

```xml
<sh:CreateShipmentRequest
    xmlns:sh="urn:example:shipment:v1">
  <sh:requestId>REQ-2026-5403</sh:requestId>
  <sh:accountId>ACCT-100</sh:accountId>
  <sh:deliveryMode>HOME</sh:deliveryMode>
  <sh:deliveryAddress>
    <sh:line1>12 Nguyen Hue</sh:line1>
    <sh:city>Ho Chi Minh City</sh:city>
  </sh:deliveryAddress>
  <sh:declaredValue>500000</sh:declaredValue>
  <sh:codAmount>300000</sh:codAmount>
  <sh:currency>VND</sh:currency>
  <sh:pickupWindowStart>2026-12-03T14:00:00+07:00</sh:pickupWindowStart>
  <sh:pickupWindowEnd>2026-12-03T15:00:00+07:00</sh:pickupWindowEnd>
</sh:CreateShipmentRequest>
```

This is a **Body payload** without a SOAP Envelope; it works as a fixture in Spring-WS `MockWebServiceClient`. It satisfies all stated cross-field relationships, yet could still be rejected due to account permissions, service capacity, limits, or system state.

## 6. Post-Unmarshalling Architecture: Contract DTO → Command → Policy

Separate public JAXB objects from command/domain models:

```mermaid
flowchart TD
    A[SOAP Body XML] --> B[Spring-WS + JAXB]
    B --> C[CreateShipmentRequest: JAXB contract]
    C --> D[Contract Mapper]
    D --> E[CreateShipmentCommand]
    E --> F[Cross-field Validator]
    F --> G[Application Service]
    G --> H[Authorization + Business Policy]
    H --> I[Transaction/Repository]
    I --> J[ShipmentReceipt]
    J --> K[Response Mapper]
    K --> L[SOAP Body or SOAP Fault]
```

### 6.1. Why Not Put Every Rule Inside JAXB Classes?

Generated JAXB classes are XJC build outputs that change whenever the XSD, binding files, or generator changes. Manual edits get overwritten on regeneration. Using them as domain models couples business services to XML/QNames and makes supporting multiple contract versions harder.

Conversely, a `CreateShipmentCommand` independent of Spring-WS and JAXB lets you unit test cross-field rules **without booting the SOAP stack**.

### 6.2. Typical Execution Order

1. Parse the SOAP request safely and run XSD validation if configured.
2. Unmarshal XML elements into JAXB contract objects.
3. Map types and perform intentional normalization; reject contract-disallowed values.
4. Run the validator over cross-field relationships; return results or structured errors.
5. Authenticate the caller and enforce authorization/stateful policies at the right boundary (security verification may run earlier than steps 1–4).
6. Execute the transaction and enforce invariants in transaction/DB boundaries.
7. Map outcomes or errors to SOAP responses/Faults per the WSDL.

Never run a service making multiple database queries before catching basic cross-field errors; equally, never skip authorization simply because a request "passed step 4".

## 7. Defining a JAXB-Independent Command

One representation in Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;

public enum DeliveryMode {
    HOME, PICKUP
}

public record DeliveryAddress(
        String line1,
        String city) {}

public record CreateShipmentCommand(
        String requestId,
        String accountId,
        DeliveryMode deliveryMode,
        DeliveryAddress deliveryAddress,
        String pickupPointCode,
        BigDecimal declaredValue,
        BigDecimal codAmount,
        String currency,
        Instant pickupWindowStart,
        Instant pickupWindowEnd) {}
```

This is a **command model** at the application boundary, not an XJC-generated JAXB class. Split the `public enum` and `public record` declarations into separate Java files when used directly in a project. Fields stay nullable at this stage so the validator can collect errors in a controlled manner. After validation, the use case can construct stricter domain value objects.

### 7.1. When to Wrap Data in Value Objects?

You can construct `Money(amount, currency)` enforcing valid currency invariants, or `PickupWindow(start, end)` allowing only positive durations.

Benefits:

- Constructed domain objects always uphold internal invariants.
- No need to repeat `start < end` checks in every method.
- Business logic operates on meaningful types instead of loose `String` and `BigDecimal` values.

However, when **accumulating multiple errors at once**, validate raw input before constructing value objects that fail fast via exceptions. Never create a value object in an invalid state just to hold errors.

## 8. Mapper: From JAXB XML to Command

An illustrative mapper:

```java
import java.time.Instant;
import java.util.Locale;
import javax.xml.datatype.DatatypeConstants;
import javax.xml.datatype.XMLGregorianCalendar;

public final class CreateShipmentMapper {

    public CreateShipmentCommand toCommand(
            CreateShipmentRequest xml) {

        DeliveryAddress address = null;

        if (xml.getDeliveryAddress() != null) {
            var a = xml.getDeliveryAddress();
            address = new DeliveryAddress(
                    a.getLine1(), a.getCity());
        }

        return new CreateShipmentCommand(
                xml.getRequestId(),
                xml.getAccountId(),
                toMode(xml.getDeliveryMode()),
                address,
                xml.getPickupPointCode(),
                xml.getDeclaredValue(),
                xml.getCodAmount(),
                normalizeCurrency(xml.getCurrency()),
                toInstant(xml.getPickupWindowStart(),
                          "pickupWindowStart"),
                toInstant(xml.getPickupWindowEnd(),
                          "pickupWindowEnd"));
    }

    private DeliveryMode toMode(
            com.example.shipment.contract.DeliveryModeType mode) {
        if (mode == null) {
            return null;
        }
        return DeliveryMode.valueOf(mode.value());
    }

    private String normalizeCurrency(String currency) {
        return currency == null
                ? null
                : currency.trim().toUpperCase(Locale.ROOT);
    }

    private Instant toInstant(
            XMLGregorianCalendar value, String field) {

        if (value == null ||
                value.getTimezone() == DatatypeConstants.FIELD_UNDEFINED) {
            throw new ContractMappingException(
                    field + " must have a timezone");
        }
        return value.toGregorianCalendar()
                .toZonedDateTime()
                .toInstant();
    }
}
```

**This is an illustrative mapper**, assuming generated JAXB classes expose matching getters, `DeliveryModeType` is generated as an enum with `value()`, and `xs:dateTime` maps to `XMLGregorianCalendar`. Actual packages/getters vary with XJC/bindings. `ContractMappingException` is an application exception to define; in real projects mapping errors should carry **stable codes** and never embed sensitive XML.

Two important decisions:

- Convert to `Instant` **only when the value carries an explicit timezone**. If the contract allows offset-less `xs:dateTime`, define an explicit rule interpreting it in an agreed timezone—never silently assume the server's local timezone.
- Uppercasing currency codes at the boundary is an explicit normalization decision. Never silently normalize IDs, tenant codes, or secret tokens in ways that create collisions unless permitted by the contract.

### 8.1. Risk of a "Self-Healing Mapper"

A mapper can accidentally mask cross-field errors:

```java
// Anti-pattern: silently dropping conflicting data
if (mode == DeliveryMode.HOME) {
    pickupPointCode = null;
}
```

If a client sends `HOME` along with `pickupPointCode`, the server should reject or flag it per policy rather than silently dropping the field and returning "success" unless the contract explicitly permits that coercion. Silent repair hides client bugs and creates subtle cross-platform discrepancies.

### 8.2. When Mapping Fails Before the Cross-Field Validator

For example, an offset-less timestamp or unmappable enum can cause the mapper to throw an error with code `INVALID_DATETIME`/`INVALID_ENUM`. To accumulate multiple errors, return a mapping result containing issues instead of throwing; never build a command with guessed values.

Never catch all JAXB exceptions and turn them into business rejections: an XML parser or namespace error has different semantics from a rejected business command.

## 9. Manual Cross-Field Validator: Clear and Easy to Test

For focused rule sets, a plain Java validator is often clearer than burying logic inside annotations.

### 9.1. Error Result Format

```java
public record ValidationIssue(
        String fieldPath,
        String code) {}
```

`fieldPath` points to the public contract field name or an explicitly documented path; `code` is a machine-readable code stable across versions. Never include raw field values, SQL, stack traces, secrets, or other customers' access details in errors returned to clients.

### 9.2. Plain Java Validation Example

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class ShipmentCommandValidator {
    private static final Set<String> CURRENCIES =
            Set.of("VND", "USD");

    public List<ValidationIssue> validate(CreateShipmentCommand c) {
        List<ValidationIssue> issues = new ArrayList<>();

        if (c.deliveryMode() == null) {
            issues.add(new ValidationIssue(
                    "deliveryMode", "DELIVERY_MODE_REQUIRED"));
        } else if (c.deliveryMode() == DeliveryMode.HOME) {
            if (c.deliveryAddress() == null) {
                issues.add(new ValidationIssue(
                        "deliveryAddress", "ADDRESS_REQUIRED"));
            }
            if (c.pickupPointCode() != null) {
                issues.add(new ValidationIssue(
                        "pickupPointCode", "PICKUP_POINT_FORBIDDEN"));
            }
        } else if (c.deliveryMode() == DeliveryMode.PICKUP) {
            if (c.pickupPointCode() == null ||
                    c.pickupPointCode().isBlank()) {
                issues.add(new ValidationIssue(
                        "pickupPointCode", "PICKUP_POINT_REQUIRED"));
            }
            if (c.deliveryAddress() != null) {
                issues.add(new ValidationIssue(
                        "deliveryAddress", "ADDRESS_FORBIDDEN"));
            }
        }

        if (c.declaredValue() == null ||
                c.declaredValue().compareTo(BigDecimal.ZERO) <= 0) {
            issues.add(new ValidationIssue(
                    "declaredValue", "DECLARED_VALUE_NOT_POSITIVE"));
        }

        if (c.codAmount() != null) {
            if (c.codAmount().compareTo(BigDecimal.ZERO) <= 0) {
                issues.add(new ValidationIssue(
                        "codAmount", "COD_NOT_POSITIVE"));
            } else if (c.declaredValue() != null &&
                    c.codAmount().compareTo(c.declaredValue()) > 0) {
                issues.add(new ValidationIssue(
                        "codAmount", "COD_EXCEEDS_DECLARED_VALUE"));
            }
        }

        if (c.currency() == null ||
                !CURRENCIES.contains(c.currency())) {
            issues.add(new ValidationIssue(
                    "currency", "CURRENCY_UNSUPPORTED"));
        }

        if (c.pickupWindowStart() == null ||
                c.pickupWindowEnd() == null ||
                !c.pickupWindowEnd().isAfter(c.pickupWindowStart())) {
            issues.add(new ValidationIssue(
                    "pickupWindowEnd", "PICKUP_WINDOW_INVALID"));
        }

        return List.copyOf(issues);
    }
}
```

Imports and classes are inline for illustration; place records/enums in application packages and write tests before production use. The validator assumes the command itself is non-null; callers must not pass a null command.

**`codAmount` policy:** absence means no COD requested; if present, it must be `> 0`. If the business permits `0` to mean "no COD", update the rule and document it explicitly. That is a contract decision, not default `BigDecimal` or XSD behavior.

### 9.3. Why Use `BigDecimal.compareTo`?

`BigDecimal.equals` also checks scale:

```java
new BigDecimal("100.0").equals(
        new BigDecimal("100.00"));  // false

new BigDecimal("100.0").compareTo(
        new BigDecimal("100.00"));  // 0
```

Monetary comparisons by numeric value should use `compareTo`, with currency and rounding handled at the policy layer. Never convert `xs:decimal` to `double` when monetary precision matters.

### 9.4. Return One Error or Many?

Accumulating multiple errors lets clients fix requests in a single pass instead of playing whack-a-mole field by field. However, cap issue counts and restrict returned data to prevent abuse or information leakage.

Certain conditions should **fail fast**:

- Severe XML parser/security errors.
- Invalid tokens/signatures.
- No trusted tenant/caller identity.
- Request exceeds size limits.

Continuing cross-field checks after security failure wastes work and can leak internal business rules.

## 10. Cross-Field Rule Matrix for the Example

| `deliveryMode` | `deliveryAddress` | `pickupPointCode` | Result |
| --- | --- | --- | --- |
| HOME | Present | Absent | Valid per choice rule |
| HOME | Absent | Absent | `ADDRESS_REQUIRED` |
| HOME | Present | Present | `PICKUP_POINT_FORBIDDEN` |
| HOME | Absent | Present | Two errors: address required and pickup forbidden |
| PICKUP | Absent | Present | Valid per choice rule |
| PICKUP | Present | Present | `ADDRESS_FORBIDDEN` |
| PICKUP | Absent | Absent | `PICKUP_POINT_REQUIRED` |
| PICKUP | Present | Absent | Two errors: pickup required and address forbidden |

Test every meaningful combination, not just happy paths. If `deliveryMode` gains future enum values, define behavior for unrecognized values; never default silently to HOME or PICKUP.

| `declaredValue` | `codAmount` | Result |
| --- | --- | --- |
| 500000 | Absent | Valid if non-COD |
| 500000 | 300000 | Valid |
| 500000 | 500000 | Valid per `<=` policy |
| 500000 | 700000 | `COD_EXCEEDS_DECLARED_VALUE` |
| 500000 | 0 | `COD_NOT_POSITIVE` |
| 500000 | -1 | `COD_NOT_POSITIVE` |
| 0 | Absent | `DECLARED_VALUE_NOT_POSITIVE` |

Time windows also need a matrix: start < end, start = end, start > end; two timestamps representing the same instant with different offsets; missing timezone; times outside branch operating hours.

## 11. Jakarta Validation for Multi-Property Rules

If the application already uses **Jakarta Validation**, you can define a **class-level constraint** on the command/DTO to check fields together. Do not confuse class-level validation with **cross-parameter constraints**: the latter validates multiple parameters of *a method/constructor*, whereas here values reside in *one command object*.

### 11.1. Declaring a Class-Level Annotation

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;

import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Constraint(validatedBy = DeliveryChoiceValidator.class)
@Target(TYPE)
@Retention(RUNTIME)
public @interface ConsistentDeliveryChoice {
    String message() default "{shipment.delivery.choice.invalid}";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

### 11.2. Applying to the Command

```java
@ConsistentDeliveryChoice
public record CreateShipmentCommand(
        String requestId,
        String accountId,
        DeliveryMode deliveryMode,
        DeliveryAddress deliveryAddress,
        String pickupPointCode,
        BigDecimal declaredValue,
        BigDecimal codAmount,
        String currency,
        Instant pickupWindowStart,
        Instant pickupWindowEnd) {}
```

This is the same command from section 7 with the class-level annotation added; **do not create two duplicate records with the same name in one project**. Types and imports remain identical.

### 11.3. Implementing the Validator

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public final class DeliveryChoiceValidator
        implements ConstraintValidator<
            ConsistentDeliveryChoice, CreateShipmentCommand> {

    @Override
    public boolean isValid(
            CreateShipmentCommand value,
            ConstraintValidatorContext context) {

        if (value == null || value.deliveryMode() == null) {
            return true; // Null/required mode checked separately.
        }

        boolean addressPresent = value.deliveryAddress() != null;
        boolean pickupPresent = value.pickupPointCode() != null;

        boolean consistent = switch (value.deliveryMode()) {
            case HOME -> addressPresent && !pickupPresent;
            case PICKUP -> !addressPresent && pickupPresent;
        };

        if (!consistent) {
            context.disableDefaultConstraintViolation();
            context.buildConstraintViolationWithTemplate(
                    "{shipment.delivery.choice.invalid}")
                   .addPropertyNode("deliveryMode")
                   .addConstraintViolation();
        }
        return consistent;
    }
}
```

**Example limitation:** both the manual validator and class-level validator treat `pickupPointCode != null` as **element present** because the mapper preserves the distinction between absent and empty. In `PICKUP` mode, an empty string still needs rejection via `isBlank()` in a field-level check or manual validator. Standardize your **absent/empty/nil** policy and do not coerce empty strings to `null` if doing so hides bad input signals.

### 11.4. Triggering Validation Explicitly

Declaring an annotation **does not run validation**. Call `jakarta.validation.Validator` explicitly (or integrate verified method validation):

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

public final class BeanValidatedCommandGuard {
    private final Validator validator;

    public BeanValidatedCommandGuard(Validator validator) {
        this.validator = validator;
    }

    public void requireValid(CreateShipmentCommand command) {
        var violations = validator.validate(command);
        if (!violations.isEmpty()) {
            throw new CommandValidationException(
                    violations.stream()
                        .map(v -> new ValidationIssue(
                            v.getPropertyPath().toString(),
                            v.getMessageTemplate()))
                        .toList());
        }
    }
}
```

`CommandValidationException` is an application exception to define; when clients expect **stable error codes** rather than message templates, map validation metadata to explicit domain codes instead of treating library templates as public contracts.

In a Spring-WS `@Endpoint`, **do not assume adding `@Valid` to `@RequestPayload` automatically triggers full Jakarta Validation like a Spring MVC REST controller**. Verify your actual argument resolvers/method validation or invoke the validator explicitly after mapping.

### 11.5. When to Choose Jakarta Validation?

Good fit when:

- Many commands/DTOs share identical static constraints.
- You want consistent `@NotNull`, `@Size`, `@DecimalMin`, groups, and class-level constraints.
- A Jakarta Validation provider is configured and tested.
- Rules primarily inspect values present within one object.

Avoid abusing `ConstraintValidator` to embed database queries, network calls, or state-dependent transactions. Those belong in application/domain policies.

## 12. Stateful Business Rules: Checked After Cross-Field Validation

Even if the cross-field validator returns an empty list, a request may still be disallowed if:

- The account is locked.
- The `PICKUP` point is out of service.
- The caller lacks permission to access the account.
- The account's COD limit is exhausted.
- The request ID was reused with a different payload.
- The chosen time is outside operating hours or already in the past.

### 12.1. Illustrative Application Service

```java
public final class CreateShipmentApplicationService
        implements CreateShipmentUseCase {

    private final ShipmentCommandValidator validator;
    private final AccountRepository accounts;
    private final PickupPointRepository pickupPoints;
    private final ShipmentRepository shipments;
    private final ShipmentAuthorization authorization;

    public CreateShipmentApplicationService(
            ShipmentCommandValidator validator,
            AccountRepository accounts,
            PickupPointRepository pickupPoints,
            ShipmentRepository shipments,
            ShipmentAuthorization authorization) {
        this.validator = validator;
        this.accounts = accounts;
        this.pickupPoints = pickupPoints;
        this.shipments = shipments;
        this.authorization = authorization;
    }

    @Override
    @Transactional
    public ShipmentReceipt create(
            AuthenticatedCaller caller,
            CreateShipmentCommand command) {

        var issues = validator.validate(command);
        if (!issues.isEmpty()) {
            throw new CommandValidationException(issues);
        }

        authorization.requireCanCreateFor(
                caller, command.accountId());

        Account account = accounts.getForUpdate(
                command.accountId());
        account.requireActive();

        if (command.deliveryMode() == DeliveryMode.PICKUP) {
            PickupPoint point = pickupPoints.getForUpdate(
                    command.pickupPointCode());
            point.requireAvailableFor(account);
        }

        return shipments.createIdempotently(
                caller, account, command);
    }
}
```

This is an **architectural template**, not standalone runnable code: `AccountRepository`, `PickupPointRepository`, `ShipmentRepository`, `ShipmentAuthorization`, `AuthenticatedCaller`, `ShipmentReceipt`, and their methods are abstractions you must implement. `@Transactional` relies on Spring transaction management being configured; without an active transaction manager, the annotation alone does not guarantee atomicity.

### 12.2. Security Context Is Not a Self-Declared XML Field

`caller` must be authenticated by a trusted mechanism such as WS-Security, TLS/mTLS, or verified security integration. `accountId` inside the SOAP Body is **the target resource the caller wants to act on**, not proof of authority over that account.

A cross-field-valid request still needs authorization. Never look up an account and return "account does not exist" to an unauthorized caller if doing so leaks cross-tenant existence; error ordering and disclosure must follow your threat model.

### 12.3. "Check-Then-Write" Has Race Conditions

If you check `pickupPoint` capacity at T1 and write the shipment at T2 without concurrency control, two concurrent requests can both "see capacity available" and overbook.

Coordinate:

- Properly scoped transactions.
- Appropriate locks, optimistic versioning, or database constraints.
- Idempotency rules and unique keys.
- Conflict handling at commit time with structured application error codes.
- Avoiding holding transactions open across slow network calls whenever possible.

**Validation helps protect invariants, yet cannot replace database constraints and concurrency controls.**

## 13. Time Conditions: Comparing Two Timestamps and Current Time

The cross-field rule `end > start` should compare **absolute instants** when timestamps carry offsets:

```text
2026-12-03T14:00:00+07:00
2026-12-03T08:00:00+01:00
```

Both representations denote the **exact same `Instant`** (07:00 UTC); under a policy requiring a strictly positive duration, this is invalid even though wall-clock times differ.

### 13.1. Do Not Compare XML Strings Lexicographically

```java
// Wrong: lexicographical order does not reliably reflect chronological order.
boolean valid = startXml.compareTo(endXml) < 0;
```

Parse into `Instant` or timezone-aware temporal types and use `isAfter`/`isBefore`.

### 13.2. Rules Depending on Current Time

For example, the business requires `pickupWindowStart` to be no earlier than now and no more than 30 days out. Inject a `Clock`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class PickupWindowPolicy {
    private final Clock clock;

    public PickupWindowPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isAcceptable(Instant start) {
        Instant now = clock.instant();
        return !start.isBefore(now)
                && !start.isAfter(now.plus(Duration.ofDays(30)));
    }
}
```

Unit tests should use `Clock.fixed(...)` to avoid flakiness from wall-clock time. For rules involving local timezones and DST—such as "local operating hours 08:00–17:00"—use the location's `ZoneId` rather than global `Instant` + duration alone.

### 13.3. Time Windows Also Face Concurrency

A delivery slot valid at validation time may fill up by commit time. Policy must support reservation/locking or return `WINDOW_UNAVAILABLE` if capacity runs out. Never "pass validation" and implicitly assume the slot is already reserved.

## 14. Monetary Amounts, Currencies, and Units

A rule `codAmount <= declaredValue` is only meaningful when **both amounts share the same currency and unit**.

If the XSD defines one `currency` covering both amounts, state that explicitly in the contract. If each amount carries its own currency, you cannot compare raw numbers without defining exchange-rate conversion rules and effective timestamps.

### 14.1. Decisions to Standardize

- Use `BigDecimal` for money; avoid `double`.
- Check scale/rounding per currency policy; e.g., a system might allow only whole integers for VND, without assuming all currencies share the same decimal places.
- Decide whether `codAmount=0` is valid or the element must be omitted.
- Enforce COD limits via account policy; never hardcode one global limit for all accounts.
- Never use `BigDecimal.equals` to check numeric equality across potentially differing scales.
- Bound numeric size to prevent excessive processing cost or downstream overflow; XSD `totalDigits`/`fractionDigits` help enforce bounds at the contract layer.

### 14.2. Where Should Each Rule Live?

| Rule | Appropriate Layer |
| --- | --- |
| `declaredValue` has valid decimal syntax | XSD/JAXB parsing |
| `declaredValue > 0` | Field/domain validation |
| `codAmount <= declaredValue` | Cross-field validation |
| Is COD enabled on the account? | Stateful business policy |
| Does the account have remaining COD limit? | Stateful/transactional policy |
| Stored amount fits database column precision | Persistence constraint/conversion |

Do not collapse all of these into one opaque annotation or a single giant `if` block inside the endpoint.

## 15. Placing Validation Steps in a Spring-WS Endpoint

A lean endpoint receives the JAXB request and delegates to a command:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class CreateShipmentEndpoint {
    private static final String NS = "urn:example:shipment:v1";

    private final CreateShipmentMapper mapper;
    private final CreateShipmentUseCase useCase;
    private final CallerIdentityProvider callers;
    private final ShipmentResponseMapper responseMapper;

    public CreateShipmentEndpoint(
            CreateShipmentMapper mapper,
            CreateShipmentUseCase useCase,
            CallerIdentityProvider callers,
            ShipmentResponseMapper responseMapper) {
        this.mapper = mapper;
        this.useCase = useCase;
        this.callers = callers;
        this.responseMapper = responseMapper;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "CreateShipmentRequest")
    @ResponsePayload
    public CreateShipmentResponse create(
            @RequestPayload CreateShipmentRequest request) {

        CreateShipmentCommand command = mapper.toCommand(request);
        AuthenticatedCaller caller =
                callers.requireAuthenticatedCaller();

        ShipmentReceipt receipt = useCase.create(caller, command);
        return responseMapper.toResponse(receipt);
    }
}
```

`CreateShipmentRequest` and `CreateShipmentResponse` are assumed to be XJC-generated JAXB classes from the XSD; `JAXBElement<T>` may be needed depending on schema/codegen structure. Application/security/mapper interfaces in the snippet must be implemented in the project. Spring-WS endpoint argument/return-value adapters must support the JAXB model—declaring the XSD alone does not wire them automatically.

**The endpoint itself must not:**

- Open raw SQL connections.
- Construct a `JAXBContext` per request.
- Call stateful services while bypassing transactions/invariants.
- Hardcode HTTP 400 or concatenate SOAP Fault XML strings manually.
- Assume `@RequestPayload` automatically triggers Jakarta Validation.
- Treat an account ID in XML as caller identity.

The validator step can run inside the application use case as in section 12; to reject cross-field errors **before invoking the use case**, inject a `CreateShipmentCommandValidator` in the adapter while keeping core invariants in the application/domain layer so other entry points cannot bypass them.

## 16. Schema Validation with Spring-WS Interceptors: Important, Yet Distinct from Business Logic

Spring-WS provides `PayloadValidatingInterceptor` to validate XML payloads against a schema. Example configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class ShipmentXmlValidationConfig {

    @Bean
    public PayloadValidatingInterceptor shipmentXmlValidator() {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setSchema(
            new ClassPathResource("xsd/shipment-v1.xsd"));
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

This is **an interceptor bean**, not yet wired into the chain. Register it via `WsConfigurer.addInterceptors(...)` or equivalent Spring-WS configuration for it to execute. Exact API details can vary by framework version; test with real request and response XML.

Example registration:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapEndpointInterceptorConfig implements WsConfigurer {

    private final PayloadValidatingInterceptor xmlValidator;

    public SoapEndpointInterceptorConfig(
            PayloadValidatingInterceptor xmlValidator) {
        this.xmlValidator = xmlValidator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(xmlValidator);
    }
}
```

With multiple XSD versions, ensure the schema set/interceptor selects the right version and never validates a v1 payload against a v2 schema. When imports/includes exist, resolve dependent schemas securely.

### 16.1. What Does the Interceptor Check?

Per Spring-WS API documentation, this interceptor validates the **payload XML** against the schema and can halt processing when a payload is invalid. By default it validates requests; `setValidateResponse(true)` enables response validation (not applied to SOAP Fault responses).

However, it **does not** query accounts, check tenant permissions, verify COD limits, or enforce `end > start` if those rules are not expressed in the XSD.

### 16.2. Do Not Assume Response Validation Is Enabled by Default

To reduce the risk of server code marshalling XSD-invalid responses, enable response validation in tests/CI and in runtime when performance permits. Runtime validation adds overhead and catches broken responses late; pre-deploy contract tests remain essential.

### 16.3. Does XSD 1.1 `xs:assert` Solve Everything?

XSD 1.1 supports assertions capable of expressing certain cross-field constraints. However, validators across SOAP stacks do not uniformly support XSD 1.1. Many JAXB/XJC toolchains and enterprise clients target XSD 1.0.

When cross-platform interoperability is a priority, keep contracts in clean XSD 1.0 and enforce **business validation in the Java/application layer**, documenting rules in contract docs and partner test suites.

## 17. Structured SOAP Faults for Cross-Field Errors

A SOAP client needs to distinguish:

1. XML/schema error: message breaks the structural contract.
2. Cross-field request error: fields have valid types yet contradict one another.
3. Business rejection: state/permissions/limits disallow the command.
4. Technical failure: database, downstream, or internal failure.
5. Transport failure: TLS/connection/timeout, potentially **with no SOAP response**.

Never turn every error into `Internal Server Error` or return a "success" response with a dummy ID.

### 17.1. Machine-Readable Error Model

In the application:

```java
public record ValidationIssue(
        String fieldPath,
        String code) {}

public final class CommandValidationException
        extends RuntimeException {
    private final java.util.List<ValidationIssue> issues;

    public CommandValidationException(
            java.util.List<ValidationIssue> issues) {
        super("Shipment command validation failed");
        this.issues = java.util.List.copyOf(issues);
    }

    public java.util.List<ValidationIssue> issues() {
        return issues;
    }
}
```

This reuses the `ValidationIssue` declared in section 9; do not create a duplicate record. Cap issues and restrict exposed codes/paths; the exception message itself must contain no raw XML data.

### 17.2. Illustrative Fault Detail XSD

Place this element inside the **same v1 XSD namespace** or an explicitly published and imported fault schema namespace:

```xml
<xs:element name="ShipmentFaultDetail">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="correlationId"
                  type="xs:string" minOccurs="0"/>
      <xs:element name="violations" minOccurs="0">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="violation" minOccurs="1"
                        maxOccurs="unbounded">
              <xs:complexType>
                <xs:sequence>
                  <xs:element name="fieldPath" type="xs:string"/>
                  <xs:element name="code" type="xs:string"/>
                </xs:sequence>
              </xs:complexType>
            </xs:element>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

This is a **snippet inside `xs:schema`**, not a standalone XSD file. Declaring the element alone is insufficient: WSDL 1.1 requires a `wsdl:message` part pointing to `ShipmentFaultDetail`, `wsdl:fault` in the `portType`, and `soap:fault` in the binding. Spring-WS also needs a matching exception resolver/custom fault detail writer; typed details are not emitted automatically just because the XSD defines them.

### 17.3. Example SOAP 1.1 Fault

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid shipment request</faultstring>
      <detail>
        <sh:ShipmentFaultDetail>
          <sh:code>SHIPMENT_FIELDS_INCONSISTENT</sh:code>
          <sh:correlationId>CORR-5402</sh:correlationId>
          <sh:violations>
            <sh:violation>
              <sh:fieldPath>pickupPointCode</sh:fieldPath>
              <sh:code>PICKUP_POINT_FORBIDDEN</sh:code>
            </sh:violation>
            <sh:violation>
              <sh:fieldPath>codAmount</sh:fieldPath>
              <sh:code>COD_EXCEEDS_DECLARED_VALUE</sh:code>
            </sh:violation>
            <sh:violation>
              <sh:fieldPath>pickupWindowEnd</sh:fieldPath>
              <sh:code>PICKUP_WINDOW_INVALID</sh:code>
            </sh:violation>
          </sh:violations>
        </sh:ShipmentFaultDetail>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

SOAP 1.1 Faults use `faultcode`/`faultstring` and optional `detail`; SOAP 1.2 uses `Code`, `Reason`, and `Detail` with a different namespace and structure. Never send a raw SOAP 1.1 Fault over a SOAP 1.2 binding.

### 17.4. Which Errors Are `Client`/`Sender`, and Which Are `Server`/`Receiver`?

| Category | Example | Mapping Guidance |
| --- | --- | --- |
| Schema-invalid payload | Invalid `xs:decimal`, missing required field | SOAP 1.1 `Client` / SOAP 1.2 `Sender` if policy emits Fault |
| Cross-field invalid | HOME + pickup point, COD > declared | `Client`/`Sender` with typed detail if specified by WSDL |
| Business state conflict | Pickup point full, account locked | Depends on contract: typed business Fault or `REJECTED` response |
| Backend unavailable | DB timeout, downstream error | `Server`/`Receiver` or technical error with retry policy |
| TLS/HTTP timeout | No SOAP response | Client must classify as transport/unknown outcome |

For authorization errors, avoid revealing whether an unowned account exists. In security-sensitive scenarios, public error mapping may intentionally blur "not found" and "unauthorized".

### 17.5. Spring-WS Fault Resolvers

Use `EndpointExceptionResolver`/`SoapFaultMappingExceptionResolver` to classify exceptions into SOAP Faults, and custom logic to build XSD-compliant `detail` XML. Never let Java exceptions like `DataIntegrityViolationException` or `NullPointerException` expose raw class names or stack traces publicly.

Errors raised by the XML validation interceptor can follow a different handling path than application exceptions. Test every category with real SOAP messages, not just unit tests on mapper methods.

## 18. Validating on the Client vs. the Server

In Java/JAXB or .NET SOAP clients, pre-send validation helps reduce bad requests:

- Check against the appropriate schema/XSD.
- Check static field-level and cross-field rules.
- Surface early feedback to end users.
- Package `SOAPAction`, headers, and WS-Security per WSDL/policy.

However, **the server is the final authority**. A client may run old code, skip validation, craft raw XML, or encounter tampering in transit. The server must still validate data, authorization, and invariants.

### 18.1. Policies Not Conveyed by XSD Alone

If v1/v2 and Java/.NET/Python clients must all understand "HOME cannot include a pickup point":

1. Document the rule clearly in contract docs and version changelogs.
2. Maintain an XML test matrix covering each rule.
3. Return stable business codes and actionable client guidance.
4. Never expect WSDL-generated clients to infer rules absent from the XSD.
5. If using `xs:assert`, confirm both sides genuinely support XSD 1.1; otherwise explicit logic is still required.

## 19. Security: Valid XML Does Not Mean Trusted

Any request crossing the SOAP boundary is untrusted external input until verified.

| Risk | Mitigation |
| --- | --- |
| XML entity expansion, external entities, SSRF via schema refs | Harden parser/schema resolver, restrict DTDs/external entities, trusted imports |
| Oversized payload or extreme decimal values | Cap size/depth/length, bound inputs and resources |
| Forged WS-Security signature or expired timestamp | Security interceptor verifies signature, token, time, replay per policy |
| Authenticated caller alters `accountId` | Application authorization on the actual target resource |
| Reused idempotency key with different payload | Scoped key + payload fingerprint + unique constraint/transaction |
| Sensitive data leaked in Fault detail | Return only public codes, allowlisted paths, correlation ID; keep details in internal audit |
| SOAP Body altered after signature verification | Ensure business logic consumes the exact XML verified by WS-Security policy |

Cross-field validation **is not an authentication mechanism**. Validly signed XML can still break business rules; a signed account ID does not prove the caller is authorized to act on that account.

### 19.1. Do Not Mix Up SOAP Header and Body Validation

SOAP Headers can carry correlation IDs, tokens, WS-Addressing, or custom context. `PayloadValidatingInterceptor` primarily validates the **Body payload**; it does not automatically validate arbitrary custom Headers or WS-Security.

If a business cross-field rule combines a Header field (e.g., `tenantCode`) and a Body field (`accountId`):

- Read the Header at the SOAP boundary via `@SoapHeader`/interceptor as appropriate.
- Verify the Header's QName/schema, signature, and targeting policy.
- Transfer verified metadata into application context.
- Enforce authorization and Header–Body consistency inside the use case.
- Never trust a client-supplied Header merely because JAXB unmarshalled it.

## 20. Testing: Unit, Contract, and Live State

### 20.1. Unit Testing the Cross-Field Validator

No SOAP runtime is required:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ShipmentCommandValidatorTest {
    private final ShipmentCommandValidator validator =
            new ShipmentCommandValidator();

    @Test
    void rejectsHomeWithPickupCodeAndCodAboveDeclared() {
        var start = Instant.parse("2026-12-03T08:00:00Z");
        var end = Instant.parse("2026-12-03T07:00:00Z");

        var command = new CreateShipmentCommand(
                "REQ-5402", "ACCT-100", DeliveryMode.HOME,
                new DeliveryAddress("12 Nguyen Hue", "HCMC"),
                "POINT-22",
                new BigDecimal("500000"),
                new BigDecimal("700000"),
                "VND",
                start, end);

        var codes = validator.validate(command).stream()
                .map(ValidationIssue::code)
                .toList();

        assertTrue(codes.contains("PICKUP_POINT_FORBIDDEN"));
        assertTrue(codes.contains("COD_EXCEEDS_DECLARED_VALUE"));
        assertTrue(codes.contains("PICKUP_WINDOW_INVALID"));
    }
}
```

This test verifies that **the validator returns the expected codes** without needing JAXB or HTTP to prove cross-field logic. Add tests for HOME/PICKUP happy paths, absent vs. present fields, equal amounts, equal timestamps, and invalid currencies.

### 20.2. Unit Testing with `Clock.fixed`

For business policies referencing "current time", inject `Clock.fixed` in tests:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-12-01T00:00:00Z"),
        java.time.ZoneOffset.UTC);

PickupWindowPolicy policy = new PickupWindowPolicy(fixed);

assertTrue(policy.isAcceptable(
        Instant.parse("2026-12-03T00:00:00Z")));
assertFalse(policy.isAcceptable(
        Instant.parse("2026-11-30T23:00:00Z")));
```

Never rely on the system clock or CI machine timezone, which makes tests flaky.

### 20.3. Schema/JAXB Tests

Test XML fixtures for:

- Valid/invalid root QNames.
- Valid/invalid `xs:sequence`.
- Missing `requestId` or `accountId`.
- Non-numeric `declaredValue`.
- Negative `codAmount`: syntactically valid per XSD yet rejected by domain validation.
- Present vs. missing timezone, and differing offsets.
- `deliveryAddress` absent, empty element, or `xsi:nil` when disallowed by schema.
- Direct JAXB root class vs. `JAXBElement<T>` depending on generated model.

Java → XML → Java round-tripping is useful, yet **insufficient**; both marshalling and unmarshalling could share the same wrong assumption. Always validate against the published XSD and verify actual QNames.

### 20.4. Spring-WS Endpoint/Fault Tests

Spring-WS offers test utilities such as `MockWebServiceClient` to send SOAP payloads into the application context:

```java
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(validXmlPayload)))
      .andExpect(noFault())
      .andExpect(
        payload(new StringSource(expectedResponsePayload)));
```

This is an **integration test skeleton**, assuming the application context, `validXmlPayload`, `expectedResponsePayload`, and static imports are set up. For cross-field errors, assert the **project's mapped SOAP Fault**, inspecting `detail`/codes/paths if published in the WSDL rather than assuming every exception automatically becomes a typed Fault.

### 20.5. End-to-End Test Matrix

| Input / Scenario | Expected Detecting Layer | Expected Outcome |
| --- | --- | --- |
| Non-well-formed XML | Parser | Blocked before endpoint; use case not called |
| Wrong root namespace | SOAP mapping/schema | Never routed to wrong handler |
| `declaredValue=abc` | XSD/JAXB | XML type error; no data written |
| HOME missing address | Cross-field | `ADDRESS_REQUIRED` |
| HOME with both address and pickup code | Cross-field | `PICKUP_POINT_FORBIDDEN` |
| PICKUP missing pickup code | Cross-field | `PICKUP_POINT_REQUIRED` |
| COD > declared | Cross-field | `COD_EXCEEDS_DECLARED_VALUE` |
| Negative or zero COD when present | Cross-field | `COD_NOT_POSITIVE` |
| Start == end | Cross-field | `PICKUP_WINDOW_INVALID` |
| Different offsets representing same instant | Cross-field | `PICKUP_WINDOW_INVALID` |
| Missing timezone | Mapper/policy | Stable timestamp error code |
| Caller unauthorized for account | Authorization | Rejected without leaking cross-tenant data |
| Pickup point at capacity | Stateful/transaction | Business rejection or conflict per WSDL |
| Two concurrent requests claiming final slot | DB/transaction | One or more rejected per invariant; no overbooking |
| Retry with same request ID and payload | Idempotency | No duplicate shipment created |
| Retry with same ID, different payload | Idempotency | Conflict with stable code |
| WS-Security invalid signature/timestamp | Security | Business logic never runs |
| Java client and .NET client | Interoperability | Both understand identical XML, typed Faults, and published rules |

### 20.6. Must Every Combination Be Tested?

For three stateful dimensions with many combinations, use **table-driven tests**, boundary-value analysis, and property-based testing where helpful. Prioritize testing every side-effecting branch and security boundary; pairwise testing reduces case counts yet does not replace verifying critical invariants.

## 21. Common Design Mistakes

### 21.1. Believing Schema Validation Covers Business Rules

`minOccurs` and `xs:decimal` cannot enforce `HOME ⇒ address required` or `codAmount <= declaredValue`.

**Fix:** add a cross-field validator at the application boundary and stateful policies inside the use case; test XSD-valid XML that gets rejected for rule violations.

### 21.2. Putting Validation Inside Generated JAXB Setters

Future XJC runs overwrite edits, break unmarshalling, and tangle business logic with contract models.

**Fix:** use a mapper + validator/domain value objects; never hand-edit generated sources.

### 21.3. Using `@Valid` Without Enabling Validation

In many stacks, the annotation only fires when matching resolvers/AOP/method validation are active. SOAP endpoints do not behave like Spring MVC REST controllers out of the box.

**Fix:** invoke `Validator.validate(...)` explicitly or verify via integration tests that real invalid requests are rejected.

### 21.4. Validating in the Endpoint While Other Entry Points Bypass It

The SOAP endpoint checks cross-field rules, yet a scheduled job or message consumer calls the service directly and persists invalid data.

**Fix:** enforce core invariants inside the application/domain use case or domain value objects; boundary validation surfaces errors early, not as the sole safeguard.

### 21.5. Skipping Authorization Because Fields Passed Validation

A caller can send completely valid XML targeting someone else's account ID.

**Fix:** authenticate callers and authorize against actual resources; never trust client-declared tenant/account IDs.

### 21.6. Comparing Money with `double` or `BigDecimal.equals`

Floating-point drift or scale differences break conditions.

**Fix:** use `BigDecimal.compareTo` and currency-specific `Money` policies.

### 21.7. Comparing `xs:dateTime` as Strings

Two different offsets can represent the exact same instant.

**Fix:** parse explicit timezones, compare `Instant`s, and inject `Clock` for "now"-dependent rules.

### 21.8. Validating Then Writing Without Race Handling

A slot looks available during validation yet fills up before commit.

**Fix:** use transactions, locking/constraints, bounded conflict retries, and idempotency.

### 21.9. Returning One Generic `Server` SOAP Fault for Everything

Clients cannot tell whether to fix input or retry; the server risks exposing internal exception messages.

**Fix:** maintain an error taxonomy, WSDL typed details, stable codes, and safe internal logs.

### 21.10. Silently Repairing Contradictory Requests

The server silently clears `pickupPointCode` when `deliveryMode` is `HOME`, letting clients believe their input was valid.

**Fix:** document permitted normalizations and fail loudly on meaningful contradictions.

## 22. Recommended Implementation Workflow

1. **Design the contract**: lock XSD/WSDL global elements, QNames, datatypes, SOAP version, and typed Faults.
2. **Classify rules**: tag each rule as XSD, single-field, cross-field, context/state-dependent, or security.
3. **Generate JAXB** from XSD in Maven/Gradle builds; never edit generated classes.
4. **Configure schema validation** at the Spring-WS boundary and verify the interceptor actually runs.
5. **Write mappers** from contract models to command types, handling timezones and currencies deliberately.
6. **Write cross-field validators** returning stable error codes + field paths, accumulating errors safely.
7. **Implement domain/application policies** enforcing authorization, account status, limits, and capacity.
8. **Protect transactions/invariants** with DB constraints, locks/versions, and idempotency where needed.
9. **Map structured errors** to WSDL Faults or defined business responses; never expose raw Java exceptions.
10. **Test unit + XML contract + SOAP integration** across invalid, valid, stateful, and concurrent scenarios.
11. **Test cross-platform clients** to verify SOAP Fault details, `xsi:nil`/absent handling, decimals/timezones, and versioning.
12. **Monitor production** with metrics and correlation IDs, without logging sensitive XML or tokens by default.

## 23. Practice Exercises

### Exercise 1 — Identifying Validation Boundaries

Given fields `deliveryMode`, `deliveryAddress`, `pickupPointCode`, `codAmount`, `accountId`, and `pickupWindowEnd`, list at least 10 rules and classify them as XSD, cross-field, stateful, or security. Explain which rules cannot be guaranteed by schema validation alone.

### Exercise 2 — Writing a Plain Java Validator

Starting from `ShipmentCommandValidator` in section 9, add checks that `requestId`/`accountId` are non-blank, `HOME` addresses have a non-blank `city`, the pickup window does not exceed 4 hours, and `codAmount` is only permitted on COD-enabled accounts (placing the last rule in a stateful policy). Write table-driven tests for the combinations.

### Exercise 3 — Jakarta Class-Level Constraint

Implement `@ConsistentDeliveryChoice`, ensuring `PICKUP` has `pickupPointCode`, `HOME` has `deliveryAddress`, and both cannot appear together. Use `Validator.validate(...)` in tests; adjust it to distinguish **present-but-blank strings** from absent fields.

### Exercise 4 — Timezones and Currencies

Construct two `xs:dateTime` values with different offsets representing the same instant; prove `end.isAfter(start)` rejects equality. Compare `BigDecimal("100.0")` and `BigDecimal("100.00")` using `equals` vs. `compareTo`; explain currency and scale checks.

### Exercise 5 — Typed SOAP Fault

Add `ShipmentFaultDetail` to the XSD/WSDL, configure exception-to-Fault mapping, and test `HOME` input containing a pickup code. Clients must receive `SHIPMENT_FIELDS_INCONSISTENT` with `PICKUP_POINT_FORBIDDEN` and the field path, not a Java stack trace.

### Exercise 6 — Race Conditions, Idempotency, Authorization

Simulate two concurrent requests claiming the last slot, a post-timeout retry with the same request ID, and a caller in tenant A submitting tenant B's account. Write tests proving no overbooking occurs, no duplicate shipment is created, and no cross-tenant data leaks.

## 24. Review Checklist

- [ ] XSD/WSDL and QNames accurately reflect the contract, with explicit schema imports and versions.
- [ ] Schema validation is configured and verified, not merely an XSD file sitting on disk.
- [ ] JAXB/OXM mapping is not mistaken for business validation.
- [ ] Mappers preserve absent, empty, nil, decimal, and timezone semantics without silently repairing contradictory data.
- [ ] Cross-field rules have comprehensive examples, stable error codes, and contract-aligned field paths.
- [ ] Validators use `BigDecimal`/`Instant`, avoiding `double` and string-based timestamp comparisons.
- [ ] Jakarta Validation, if used, is explicitly triggered rather than assuming `@Valid` works automatically on SOAP.
- [ ] Stateful business policies live in application/domain layers instead of embedding DB queries in JAXB.
- [ ] Caller identity and authorization are decoupled from client-declared account/tenant IDs.
- [ ] Transactions, unique constraints, locking/versioning, and idempotency protect invariants under concurrency.
- [ ] Malformed XML, cross-field errors, business rejections, technical failures, and transport timeouts are cleanly distinguished.
- [ ] Typed SOAP Fault details have real XSD/WSDL declarations and resolvers, not just Java exceptions.
- [ ] XML parsers, WS-Security signatures/tokens, and certificate trust are tested per policy.
- [ ] Unit, contract, endpoint/Fault, and interoperability tests cover both failure and happy paths.
- [ ] No sensitive XML or stack traces leak in Faults/logs; metrics avoid high-cardinality labels.

## 25. References

- [Spring Web Services — PayloadValidatingInterceptor (official source)](https://github.com/spring-projects/spring-ws/blob/main/spring-ws-core/src/main/java/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.java): describes schema-based payload validation, request/response validation flags, and invalid-XML handling.
- [Jakarta Validation 3.1 — Official Specification](https://jakarta.ee/specifications/bean-validation/3.1/jakarta-validation-spec-3.1.html): class-level constraints, cross-parameter constraints, validation activation, groups, and validating Java objects.
- [W3C XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/): complex datatypes, elements, `xs:sequence`, `minOccurs`, and structural validation.
- [W3C SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP messages, Faults, and protocol processing rules (cross-check SOAP 1.1 separately if your service uses SOAP 1.1).

These references clarify the semantics of each layer; they do not replace the signed XSD/WSDL, business rules, and security policies agreed upon between two systems. Examples use modern Java/Jakarta idioms; verify version compatibility across your Spring-WS/JAXB/validator runtime before production deployment.

## 26. Summary

**Data validation after XML parsing does not stop at XSD or JAXB.** XSD defines structure; JAXB builds contract objects; mappers produce commands; **cross-field validation** verifies relationships across fields; and **application/domain policies** enforce permissions, state, and execution invariants. Each step answers a distinct question and must work together.

In contract-first Spring Web Services, keep `@Endpoint` thin, separate XML parsing from business logic, design rules with stable error codes, publish typed SOAP Faults where needed, and protect data with authorization, transactions, and idempotency. Testing schema-valid XML that has **cross-field errors**, alongside concurrency and cross-platform clients, proves your SOAP service satisfies its contract and operates safely in production.
