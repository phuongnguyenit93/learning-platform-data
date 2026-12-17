# Validating Decoded Data Before Business Use

> **Chapter:** Contracts and Data  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integrations, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network conditions.  
> **Context:** A Java/Spring client calls a partner REST API to fetch orders, inventory, prices, and transaction statuses. Examples target Java 17+, Spring Framework 6.1+, Jackson 2.x, Jakarta Bean Validation, and Reactor. Always verify exact library versions, configurations, and the **specific API contract** before production use.

## 1. Why Are HTTP 200 and Successful JSON Decoding Still Untrustworthy?

Suppose `OrderService` fetches order details from a partner API:

```http
GET /v1/orders/ord-104 HTTP/1.1
Host: orders.partner.example
Accept: application/json
Authorization: Bearer <scoped-token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-104",
  "tenantId": "tenant-B",
  "currency": "USD",
  "subtotal": 19.90,
  "discount": 0,
  "tax": 1.99,
  "total": -999999.00,
  "status": "PAID",
  "lines": [
    {"sku": "P-42", "quantity": 2, "unitPrice": 9.95}
  ]
}
```

This JSON is **syntactically valid**. When a Java DTO uses matching `String`, `BigDecimal`, and `List` fields, Jackson instantiates the object cleanly. Yet:

- `tenantId` does not match the tenant the caller is authorized to read.
- `total` is negative even though this is a standard paid order.
- `subtotal - discount + tax` does not equal `total`.
- Status `PAID` may conflict with an unconfirmed payment event.
- The provider may have changed what `status` means without updating the client.

If the application immediately writes to the database, emits a shipment event, or issues a refund based on the decoded DTO, **external data has crossed the trust boundary unverified**.

### 1.1. Four distinct outcomes

| Step | What is actually guaranteed | What is not guaranteed |
| --- | --- | --- |
| TLS/HTTPS succeeded | Protected connection with peer verified per trust configuration | Server returned valid data, or caller is authorized to use it |
| HTTP status `200` | Origin/proxy returned a success-class response | Body matches schema/contract and is consistent |
| JSON deserialization succeeded | Body parsed and mapped into declared Java types | Values are in range, right tenant, math is correct |
| Domain validation + trusted mapping | Chosen invariants were verified | Does not prove the provider is truthful or events hold in other systems |

An HTTP client requires transport correctness, parsing safety, contract validation, and business authorization/consistency.

### 1.2. Learning objectives

After this lesson, you will be able to:

1. Define the trust boundary across **HTTP response → decoded DTO → validated external representation → domain model → business logic**.
2. Distinguish parse errors, structural schema errors, constraint violations, cross-field contradictions, and business rule violations.
3. Validate required fields, `null`, types, lengths, ranges, cardinality, precision, enums, timestamps, and identity.
4. Use Jakarta Bean Validation by **explicitly invoking `Validator.validate`** on HTTP client DTOs; never mistake `@Valid` for automatic response validation.
5. Enforce multi-field invariants and safely convert to domain objects that cannot be constructed in invalid states.
6. Design JDK HttpClient/Jackson, Spring RestClient, and WebClient integrations that never use data before validation passes.
7. Treat `200` with corrupted data as an **upstream contract/data failure**, avoiding blind retries or silent default repairs.
8. Bound response size and depth, avoid parser leniency, and protect PII and data provenance.
9. Test boundary values, unknown fields, duplicate JSON keys, new enums, truncated responses, wrong-tenant data, and invalid amounts.
10. Design metrics, dead-letter/quarantine workflows, alerts, compatibility, and rollouts for API contract changes.

## 2. Data Boundaries: Deserialization Is Not Validation

```mermaid
flowchart LR
    A["Untrusted HTTP response<br/>status + headers + body bytes"] --> B{"Transport, size,<br/>media type"}
    B -- "Fail" --> X["Reject + classified error"]
    B -- "Pass" --> C["JSON parser / DTO deserializer"]
    C -- "Fail" --> X
    C -- "Pass" --> D["Schema/Bean Validation"]
    D -- "Fail" --> Y["Invalid upstream data"]
    D -- "Pass" --> E["Cross-field / semantic invariants"]
    E -- "Fail" --> Y
    E -- "Pass" --> F{"Expected identity,<br/>authorization context"}
    F -- "Fail" --> Z["Security / isolation failure"]
    F -- "Pass" --> G["Map to trusted domain value"]
    G --> H["Persist, publish, calculate, decide"]
```

**Core choke point:** only validated domain values may enter business processing. Never pass a provider DTO across multiple layers as if it were a trusted domain entity.

### 2.1. Terms to distinguish

| Term | Example | Failure type |
| --- | --- | --- |
| Syntax validation | JSON missing a closing brace | Malformed payload |
| Deserialization/type validation | `"quantity": {"x":1}` when DTO expects integer | Parse/mapping failure |
| Structural schema | Missing `orderId`, `lines` is not an array | Contract/shape violation |
| Field constraints | `quantity=-1`, `currency=""` | Constraint violation |
| Cross-field invariants | Total does not equal sum of lines | Semantic inconsistency |
| Contextual identity | `tenantId` differs from authenticated tenant | Isolation/security violation |
| Referential integrity | SKU no longer exists in trusted catalog | Business consistency failure |
| Business authorization | Operation disallowed in current state | Domain rejection |
| Provenance trust | Response did not originate from approved upstream | Security/transport boundary failure |

Multiple categories can fail together. A client should produce **observable classifications** while returning safe errors to callers without exposing body contents or credentials.

### 2.2. DTO, validated representation, and domain object

```text
Provider JSON
    ↓ decode
ExternalOrderDto (untrusted)
    ↓ Bean Validation
StructurallyValidExternalOrder
    ↓ cross-field, tenant, money, time rules
ValidatedOrderSnapshot
    ↓ mapping/anti-corruption layer
InternalOrder (trusted value; business logic can use)
```

`ValidatedOrderSnapshot` can be a dedicated wrapper/value type or simply the **output of a validation function returning a domain value only when valid**. Purpose: prevent business methods from accidentally accepting unvalidated objects.

### 2.3. Validation cannot turn an untrusted server into a source of truth

A payload with `subtotal=19.90`, `total=21.89`, and the right tenant can still disagree with the payment processor. Validation guarantees **checkable invariants and conditions**, not that every external claim is true. For critical decisions, applications may need authoritative status checks, signatures, or reconciliation per contract.

### 2.4. Fail closed in the right places

If an API returns an account from another tenant or nonsensical totals, never use that record silently. Depending on the use case:

- Abort the entire operation and report an upstream contract error.
- Quarantine a single invalid record **only if** the contract permits partial processing.
- Record sync status as `PARTIAL` and require reconciliation.
- Serve stale cached data only when cache/fallback policies permit and callers know it is stale.

**There is no universal safe default fallback.** Substituting `0`, an empty list, or `UNKNOWN` for corrupted contract data can trigger severe misbehavior.

## 3. A Response Contract Covers More Than JSON Schema

Example contract for an order-read endpoint:

| Component | Applicable contract rules |
| --- | --- |
| HTTP | GET, `200` with body, `404` when not found, `429` when quota exceeded |
| Content-Type | `application/json` or approved versioned media type |
| Body envelope | Contains `orderId`, `tenantId`, `currency`, `total`, `lines` |
| Money | Exact decimal, non-negative, aligned with ISO currency minor units |
| Collection | At least 1 line, within business upper bound |
| Identity | `orderId` matches path, tenant matches authenticated context |
| Enum | Only supported statuses or explicit compatibility mapping |
| Time | ISO-8601 timestamp with explicit offset/time zone |
| Correlation | Trace/provider request ID per contract; never used for authorization |
| Caching | Private/no-store or explicit sensitivity policy |
| Pagination | `nextCursor` consistent with `hasMore` when paginated |
| Version | Schema/representation version and change-compatibility policy |

### 3.1. A success status does not guarantee a valid body

A provider might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":"temporary backend unavailable"}
```

The JSON parses, yet fails the `Order` response schema. Never treat an error payload as an empty order because HTTP returned 200; classify it as a **provider contract violation** or vendor-specific error envelope if the contract specifies that pattern.

### 3.2. `Content-Type` must also be checked

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html>login page</html>
```

The client may have been redirected to an HTML login page or proxy error page. Never "try parsing JSON anyway" ignoring `Content-Type` and blame "invalid provider JSON" while missing the routing/auth cause. Check status, redirects, media type, charset, and body limits before decoding.

### 3.3. `Content-Length` is not an adequate body-size defense

Responses may omit `Content-Length`, use chunked framing, arrive compressed, or declare an untrustworthy length. **Bound actual bytes received** and decoder structural complexity (depth, string length, array length, property count), even when `Content-Length` looks small.

### 3.4. Constraints include both hard invariants and soft rules

| Kind | Example | Handling |
| --- | --- | --- |
| Hard invariant | Different tenant or negative total | Reject/quarantine, alert |
| Protocol requirement | Missing required `orderId` | Reject |
| Compatibility rule | Unknown optional JSON property | May ignore in a controlled way |
| Business soft limit | Name too long for UI | May sanitize presentation; **never alter raw business identity** |
| Suspicious signal | Provider returns 100k lines unexpectedly | Reject per resource/size policy, investigate incident |

Avoid turning everything into "log a warning and proceed", and avoid overly strict rules that break the entire integration whenever an optional field is added.

## 4. Illustrative Data Model: Provider Order DTO

A **valid** sample response for this lesson:

```json
{
  "orderId": "ord-104",
  "tenantId": "tenant-A",
  "currency": "USD",
  "subtotal": 19.90,
  "discount": 0.00,
  "tax": 1.99,
  "total": 21.89,
  "status": "PAID",
  "createdAt": "2026-12-11T02:59:00Z",
  "lines": [
    {"sku": "P-42", "quantity": 2, "unitPrice": 9.95}
  ]
}
```

Layered breakdown:

- **Shape:** fields have proper JSON types; `lines` holds objects.
- **Fields:** IDs non-blank; quantity from 1 to upper bound; currency properly formatted.
- **Arithmetic:** 2 × 9.95 = 19.90; 19.90 − 0 + 1.99 = 21.89.
- **Context:** request asked for `ord-104` in `tenant-A`; response must match both identities.
- **Domain state:** `PAID` carries meaning only per API contract; may require verification against the payment ledger before fulfillment.

### 4.1. Why choose `BigDecimal` over `double`?

In Java, binary floating-point cannot represent all decimals accurately:

```java
double a = 0.1 + 0.2; // Not exactly 0.3 in binary float.
```

For money, parse JSON numeric tokens into `BigDecimal`, enforce explicit rounding and currency scale rules, and never convert totals to `double` and compare with `==`.

### 4.2. Null, missing fields, and empty values differ

```json
{"orderId": null}
```

```json
{}
```

```json
{"orderId": ""}
```

These can carry distinct meanings under a contract. With Java records, Jackson can map both missing and explicit null to `null` unless strictness is configured; Bean Validation `@NotBlank` catches both null and blank, yet **does not distinguish missing from explicit null**. When the contract requires that distinction, inspect the JSON tree/parser or use a custom deserializer before mapping.

### 4.3. Booleans and primitive defaults

```java
record BadExternalFlag(boolean paid) {}
```

If `paid` is absent, primitive `boolean` can become `false` depending on deserialization/configuration. This **masks a missing required field**, easily corrupting logic. In external DTOs, prefer `Boolean` with `@NotNull` or configure Jackson to require creator properties; convert to primitives inside domain objects **only after validation**.

### 4.4. Optional does not mean "skip validation"

An optional `discountCode` field can be:

- Absent → no discount applied.
- `null` → per contract, equivalent to absent or disallowed.
- Non-empty string → validate length, charset, and pattern.

Never treat `@Nullable` as "any value is fine"; define constraints on the value **when present** and its impact on related fields.

## 5. Java Records + Jakarta Bean Validation for Core Constraints

In Spring Boot/frameworks supporting Jakarta Validation, use `jakarta.validation` with a provider such as Hibernate Validator. Annotations **only declare constraints** until a `Validator` or framework integration executes them.

### 5.1. External DTO with constraints

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record ExternalOrderDto(
        @NotBlank @Size(max = 80) String orderId,
        @NotBlank @Size(max = 80) String tenantId,
        @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal subtotal,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal discount,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal tax,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal total,
        @NotBlank String status,
        @NotNull Instant createdAt,
        @NotEmpty @Size(max = 500)
        List<@NotNull @Valid ExternalLineDto> lines
) {}

public record ExternalLineDto(
        @NotBlank @Size(max = 100) String sku,
        @NotNull @Min(1) @Max(1_000_000) Integer quantity,
        @NotNull @DecimalMin("0.00")
        @Digits(integer = 12, fraction = 3) BigDecimal unitPrice
) {}
```

Annotations on record components are enforced by Bean Validation with a **supported provider**; `@Valid` cascades validation into every item of `lines`. For JSON numbers mapped to `BigDecimal`, Jackson preserves lexical decimals (avoiding intermediate `double` when properly configured); avoid pipelines that parse to `double` and convert afterward.

### 5.2. These constraints alone are not enough

This DTO still accepts:

- `currency="ZZZ"`, which passes a three-uppercase-letter regex despite not being a valid ISO currency.
- `status="TELEPORTED"`, since it is non-blank.
- `subtotal=10` when the sum of line prices is 30.
- `discount>subtotal` (negative `tax` is blocked by `@DecimalMin`, yet cross-field logic is still needed).
- `tenantId` and `orderId` differing from the request context.
- `createdAt` far in the future or outside the business time window.
- `lines` containing the same SKU twice when the contract forbids duplicates.

Those belong to **semantic/domain validation**, not a shortcoming of Bean Validation.

### 5.3. Actually invoking `Validator`

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

public final class ExternalDtoValidator {
    private final Validator validator;

    public ExternalDtoValidator(Validator validator) {
        this.validator = validator;
    }

    public void requireValid(ExternalOrderDto dto) {
        if (dto == null) {
            throw new InvalidUpstreamDataException(
                    "External order is null");
        }

        Set<ConstraintViolation<ExternalOrderDto>> errors =
                validator.validate(dto);
        if (!errors.isEmpty()) {
            // Do not log raw rejected values: they may contain PII.
            throw new InvalidUpstreamDataException(
                    "External order violates "
                    + errors.size() + " structural constraints");
        }
    }
}

public final class InvalidUpstreamDataException
        extends RuntimeException {
    public InvalidUpstreamDataException(String message) {
        super(message);
    }
    public InvalidUpstreamDataException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

In Spring Boot, when a Bean Validation provider is configured, inject `jakarta.validation.Validator` into beans/services. In standalone setups, construct a `ValidatorFactory` via `Validation.buildDefaultValidatorFactory()`, managing factory and provider lifecycles properly.

**Core point:** `RestClient.retrieve().body(ExternalOrderDto.class)` and `WebClient.bodyToMono(ExternalOrderDto.class)` **do not automatically execute Bean Validation annotations** on response DTOs. Invoke the validator explicitly at the data boundary.

### 5.4. Identifying "which field failed" without leaking data

Log violations by **property path and constraint type**:

```text
external_contract_violation:
  provider = orders-partner
  schema_version = v1
  field = lines[2].quantity
  rule = Min
  response_id = sanitized-trace-id
```

Never log raw `invalidValue` when fields may hold emails, addresses, tokens, sensitive order IDs, or account numbers. Cap metric cardinality: normalize indexed paths like `lines[2].quantity` to `lines[*].quantity` or fixed field groups.

## 6. Validating Numbers, Currencies, and Cross-Field Invariants

### 6.1. Money has units, not just `BigDecimal`

Currencies differ in decimal places under ISO/currency provider rules:

| Currency | Typical minor units |
| --- | --- |
| USD | 2 |
| JPY | 0 |
| KWD | 3 |

Never hardcode two decimal places for all currencies. When providers send minor units (integer cents), apply converters per contract; never guess that `1999` means `19.99`.

### 6.2. Exact numeric comparisons

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;

public final class MoneyRules {
    private MoneyRules() {}

    public static BigDecimal moneyInCurrencyScale(
        BigDecimal amount, Currency currency) {
    if (amount == null) {
        throw new InvalidUpstreamDataException(
                "Missing monetary amount");
    }
    int digits = currency.getDefaultFractionDigits();
    if (digits < 0) {
        throw new InvalidUpstreamDataException(
                "Unsupported currency fraction digits");
    }
    try {
        return amount.setScale(
                digits, RoundingMode.UNNECESSARY);
    } catch (ArithmeticException ex) {
        throw new InvalidUpstreamDataException(
                "Amount has excess non-zero fractions", ex);
    }
}
}
```

`RoundingMode.UNNECESSARY` rejects silent rounding when a number cannot be represented at the target scale. It **does not by itself enforce** overall precision, extreme bounds, or provider tax/discount rules; apply magnitude bounds and business contracts separately.

### 6.3. Cross-field validation: order totals

Let:

\[
subtotal = \sum_{line \in lines}(quantity_{line}\times unitPrice_{line})
\]

\[
total = subtotal-discount+tax
\]

These equations **hold only if the API contract defines them that way**—with no shipping fees, tips, rounding adjustments, handling fees, tax-included pricing, or allocated promotions. When providers include other components, follow the exact contract rather than assuming every order follows the simplest formula.

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.HashSet;
import java.util.Set;

public final class OrderSemantics {
    private OrderSemantics() {}

    public static Currency requireCurrency(String code) {
        try {
            Currency value = Currency.getInstance(code);
            if (value == null) {
                throw new IllegalArgumentException(
                        "Currency unavailable");
            }
            return value;
        } catch (IllegalArgumentException ex) {
            throw new InvalidUpstreamDataException(
                    "Unsupported ISO currency code", ex);
        }
    }

    public static void requireTotals(
            ExternalOrderDto dto, Currency currency) {
        BigDecimal sumOfLines = BigDecimal.ZERO;
        Set<String> seenSku = new HashSet<>();

        for (ExternalLineDto line : dto.lines()) {
            // Precondition: DTO and nested records passed Bean Validation.
            if (!seenSku.add(line.sku())) {
                throw new InvalidUpstreamDataException(
                        "Duplicate SKU in order");
            }
            BigDecimal extended =
                    line.unitPrice().multiply(
                            BigDecimal.valueOf(line.quantity()));
            sumOfLines = sumOfLines.add(extended);
        }

        BigDecimal subtotal =
                MoneyRules.moneyInCurrencyScale(dto.subtotal(), currency);
        BigDecimal discount =
                MoneyRules.moneyInCurrencyScale(dto.discount(), currency);
        BigDecimal tax =
                MoneyRules.moneyInCurrencyScale(dto.tax(), currency);
        BigDecimal total =
                MoneyRules.moneyInCurrencyScale(dto.total(), currency);

        if (subtotal.compareTo(sumOfLines) != 0) {
            throw new InvalidUpstreamDataException(
                    "Subtotal differs from line items");
        }
        if (discount.compareTo(subtotal) > 0) {
            throw new InvalidUpstreamDataException(
                    "Discount exceeds subtotal");
        }
        if (subtotal.subtract(discount).add(tax)
                .compareTo(total) != 0) {
            throw new InvalidUpstreamDataException(
                    "Order total is inconsistent");
        }
    }
}
```

In this example, line price 9.95 × quantity 2 = 19.90, and total 19.90 − 0 + 1.99 = 21.89. Use `compareTo` because `BigDecimal.equals` compares scale too (`19.9` is not `equals` to `19.90` despite equal mathematical value). Bound quantities and array sizes via validation beforehand to prevent excessive work or denial of service.

### 6.4. Risk of silent rounding

```java
// Anti-pattern if the contract forbids self-repairing data.
BigDecimal repaired = externalTotal.setScale(
        2, RoundingMode.HALF_UP);
```

If a provider sends `total=12.345` USD and the contract defines no rounding step, silently forcing 12.35 and moving money **alters business data**. Reject and have the provider fix it, or apply a rounding algorithm explicitly published in the contract.

### 6.5. Huge numeric values

`BigDecimal` can hold massive numbers. Before using values for money, quantities, allocations, or pagination offsets, enforce `@Digits`, min/max bounds, total caps, and parser complexity limits. Never call `toBigIntegerExact` or convert to `long` without checking for overflow.

## 7. Validating Identity, Tenant, and Access Scope

An API returning a valid JSON structure **does not prove the data belongs to the requester**.

### 7.1. Match against the request context; never trust self-reported response fields

The caller requests:

```text
authenticated tenant: tenant-A
requested orderId:    ord-104
downstream token aud: orders-api
expected provider:    orders-partner
```

The response contains:

```json
{
  "orderId": "ord-104",
  "tenantId": "tenant-B"
}
```

Never take `tenantId` from the response and treat `tenant-B` as authorized. Compare against the **expected context authenticated within your application**, never against fields inside the same untrusted JSON.

### 7.2. Immutable request context

```java
public record OrderRequestContext(
        String expectedTenantId,
        String expectedOrderId,
        String providerAlias) {
    public OrderRequestContext {
        if (expectedTenantId == null
                || expectedTenantId.isBlank()
                || expectedOrderId == null
                || expectedOrderId.isBlank()) {
            throw new IllegalArgumentException(
                    "Expected identity is required");
        }
    }
}
```

This context must originate from verified authorization layers, trusted tenant resolution, and approved route configuration. Never accept a raw unverified `X-Tenant-ID` sent by an external client.

### 7.3. Verify identity before entering the domain

```java
static void requireIdentity(
        ExternalOrderDto dto, OrderRequestContext ctx) {
    if (!ctx.expectedTenantId().equals(dto.tenantId())) {
        throw new InvalidUpstreamDataException(
                "Cross-tenant order response");
    }
    if (!ctx.expectedOrderId().equals(dto.orderId())) {
        throw new InvalidUpstreamDataException(
                "Order ID mismatch");
    }
}
```

Treat a cross-tenant mismatch as a **high-priority isolation/security incident rather than an ordinary data error**; never cache the payload and never log the body. Include redacted provider request IDs and correlation IDs in the incident record.

### 7.4. Content keys, ETag, and tenants

`ETag`, cursors, cache keys, and provider object IDs are not proof of authorization. Matching validators across tenants do not make `tenant-A`'s body safe for `tenant-B`. If caching is used, partition by security context and honor `Vary`/`Cache-Control` per contract.

### 7.5. Avoid security downgrades during fallback

On a tenant mismatch, **never** fall back to a global cache entry keyed solely by `orderId`. That creates a cross-tenant data leak even when validation properly blocked the fresh response.

## 8. Enums, States, and Contract Versions

### 8.1. Avoid turning unknown values into broad-privilege states

A provider can send statuses:

```text
NEW
PAID
CANCELLED
```

After an upgrade, the provider adds `PENDING_REVIEW`. If a client silently maps any unknown value to `PAID` or `APPROVED`, a compatibility mismatch turns into a severe business defect.

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}

public final class OrderStatusRules {
    private OrderStatusRules() {}

    public static OrderStatus parse(String external) {
        return switch (external) {
            case "NEW" -> OrderStatus.NEW;
            case "PAID" -> OrderStatus.PAID;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new InvalidUpstreamDataException(
                    "Unsupported order status");
        };
    }
}
```

**When is `UNKNOWN` allowed?** When the business contract permits displaying an unsupported status while **forbidding sensitive business execution**, you may model an `UNKNOWN` state with fail-safe behavior. For instance, the UI renders "Pending update" while blocking fulfillment, capture, refunds, or cancellation. Never use `UNKNOWN` fallback as a blanket excuse to ignore schema drift.

### 8.2. Strictness and leniency depend on field nature

| Provider change | Usually appropriate handling |
| --- | --- |
| Adds optional field not altering old contract | Controlled ignore + observe schema drift |
| Removes required field | Reject or activate version-specific adapter |
| Changes `total` type from number to array | Reject |
| Adds workflow-affecting enum status | Quarantine/fail-safe + upgrade mapping |
| Adds display-only enum | Unknown display state if contract permits |
| Changes `currency`/`amount` semantics | Breaking, requires versioned contract |
| Changes money unit from dollars to cents | Breaking, never guess |
| Adds optional metadata dictionary | Preserve/ignore depending on storage/rules |

Do not mechanically enable strict unknown-field failures everywhere if the API promises additive fields; conversely, do not silently ignore unknown fields that alter data semantics.

### 8.3. Versioned adapters

```text
provider media type / schemaVersion
    ├─ v1 -> ExternalOrderV1Dto -> V1Validator -> TrustedOrder
    └─ v2 -> ExternalOrderV2Dto -> V2Validator -> TrustedOrder
```

Each adapter preserves one contract version's semantics. Avoid mixing JSON variants inside a single DTO full of `null` checks and `if` branches that open validation gaps. Never take `schemaVersion` from an unverified body to switch endpoints or bypass authorization; versions only select among an approved set of parsers/validators.

### 8.4. Backward, forward, and semantic compatibility

- **Backward compatible:** new consumers still process old data per contract.
- **Forward compatible:** old consumers handle certain extensions without breaking semantics.
- **Semantic compatibility:** fields with identical names and types preserve identical business meaning.

A `total` field remaining a JSON number yet switching from "pre-tax" to "post-tax" is **semantically breaking**, even though the OpenAPI schema did not change. Schema diffs and integration contract tests must therefore accompany rule tests.

## 9. Date-Time, Time Zones, and Event Ordering

### 9.1. Require timestamps with explicit offsets

```json
{
  "createdAt": "2026-12-11T02:59:00Z",
  "paidAt": "2026-12-11T03:02:00+00:00"
}
```

`Instant` fits absolute points in time, whereas `LocalDateTime` **carries no offset or time zone**. Never treat a zone-less local datetime as UTC unless the contract specifies it.

### 9.2. Validate temporal business rules

Example invariants depending on contract:

- `createdAt` is not earlier than when the provider started operating (if governed by policy).
- `paidAt` is not before `createdAt` if business requires.
- `cancelledAt` and `paidAt` do not coexist if states are mutually exclusive.
- Timestamps do not lie unreasonably far in the future relative to the clock.
- API epoch units (milliseconds vs. seconds) are explicitly configured, never guessed by digit count.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class OrderTimeRules {
    private OrderTimeRules() {}

    public static void requireReasonableCreationTime(
            Instant createdAt, Clock clock) {
        Instant now = clock.instant();
        Instant latest = now.plus(Duration.ofMinutes(5));
        if (createdAt.isAfter(latest)) {
            throw new InvalidUpstreamDataException(
                    "Creation timestamp is too far in the future");
        }
    }
}
```

Allowing 5 minutes of clock skew here is **purely illustrative**. In production, pick bounds based on provider clock skew/SLA without blocking valid historical records during backfills. Inject `Clock` for deterministic tests.

### 9.3. Watch out for DST and local dates

An order with a local `billingDate` requires `LocalDate` plus the business context's time zone; converting every timestamp to UTC and deriving the billing date in UTC can shift dates across time-zone boundaries or DST transitions. Field types must reflect semantics: instant, local date, local time, or zoned event.

### 9.4. Event ordering and late-arriving data

Under eventual consistency, a payload with an `updatedAt` older than the persisted snapshot may be a late-arriving stale event; never overwrite newer domain state by default. Require provider versions/sequences, ETags, event IDs, ordering rules, and reconciliation policies. Per-response validation alone cannot solve concurrency/update-ordering without a versioning strategy.

## 10. Beyond Scalars: Nested Objects, Arrays, and Pagination

### 10.1. Empty vs. absent collections

```json
{"items":[],"hasMore":false}
```

is not equivalent to:

```json
{"hasMore":true}
```

In the second case, `items` is missing; parsers may assign `null`. In paginated APIs, termination must follow the contract (e.g., `hasMore=false` or `nextCursor=null`); **never convert a page decoding failure into an empty list and mark the job complete**.

### 10.2. Cross-field pagination invariants

Suppose a response is:

```json
{
  "items": [{"id":"A"}],
  "hasMore": true,
  "nextCursor": null
}
```

If the contract states `hasMore=true` requires a next cursor:

```java
record ExternalPage<T>(
        java.util.List<T> items,
        Boolean hasMore,
        String nextCursor) {}

static void requirePageConsistent(ExternalPage<?> page) {
    if (page == null
            || page.items() == null
            || page.hasMore() == null) {
        throw new InvalidUpstreamDataException(
                "Page missing required fields");
    }
    if (page.hasMore()
            && (page.nextCursor() == null
                || page.nextCursor().isBlank())) {
        throw new InvalidUpstreamDataException(
                "nextCursor required when hasMore");
    }
}
```

For APIs returning an empty page alongside a next cursor, **do not** terminate solely because `items.isEmpty()`; for APIs using `total` instead of `hasMore`, enforce the matching logic.

### 10.3. Links returned inside responses are untrusted data

```json
{"next":"https://unapproved.example.test/collect"}
```

If a client immediately GETs `next` and forwards a Bearer token, untrusted response data becomes an unvalidated **outbound destination** → SSRF and credential leaks. Prefer fixed approved base URIs with opaque cursors where the API allows; if following `Link` URLs is required, validate scheme, host, port, origin, redirect policy, and egress network boundaries.

### 10.4. Bound nesting depth and record counts

JSON nested 20,000 levels deep, strings hundreds of MB long, or arrays with millions of elements can trigger memory, CPU, or stack exhaustion. Relying solely on `@Size(max=500)` fails because validation runs **after** the entire JSON document has been parsed into objects. Apply parser constraints and response byte limits **prior to decoding**.

## 11. String Handling: Format, Canonicalization, and Dangerous Data

### 11.1. Trimming and normalization are not always permitted

For display names, trimming whitespace may make sense. For order IDs, API keys, SKUs, or signed identifiers, blindly calling `trim()`, lowercasing, or Unicode-normalizing can change identity:

```text
"SKU-01" != "sku-01" when provider IDs are case-sensitive
" A-001" may be an invalid value, not "A-001"
```

Verify the contract before normalizing. If a provider mandates uppercase ASCII SKUs, it is better to **validate and reject** invalid strings than quietly mutate them and look up the wrong resource.

### 11.2. Regexes must bound length and complexity

`@Pattern` works for simple codes like `[A-Z0-9-]{1,64}`, whereas complex regexes run against huge strings risk ReDoS. Enforce length caps at the parser and via `@Size` before running complex regexes, and use patterns with predictable execution time.

### 11.3. Unicode, confusables, and identity

Visually identical strings can consist of different Unicode code points. For security-sensitive identifiers, enforce provider-defined canonical formats such as ASCII UUID/ULID/tokens; never apply Unicode normalization to opaque IDs unless the server guarantees it.

### 11.4. Never use "sanitization" as a replacement for validation

An upstream string may enter:

- HTML/UI: encode for the **HTML context**.
- SQL: bind parameters; never concatenate strings.
- URLs: encode query/path segments properly and allowlist destinations.
- Logs: structured logging and redaction.
- Shell/filesystem: avoid passing raw strings into commands or paths.

Input validation and **context-aware output encoding** complement each other rather than replacing one another. A string passing `@NotBlank` can still contain payloads dangerous in HTML or SQL.

## 12. Configuring Jackson Safely for Untrusted Upstreams

### 12.1. Select a mapper profile per contract

Jackson exposes multiple permissive vs. strict settings, such as:

- Unknown fields: skip or fail per compatibility policy.
- Float-to-integer coercion: should `1.7` become `1`?
- String-to-number coercion: should `"19.90"` parse into `BigDecimal`?
- Missing creator properties: fail immediately or defer to Bean Validation?
- Duplicate JSON keys: reject or accept "last value wins"?
- Date/time modules and timezone defaults.
- Maximum nesting depth, string length, number length, and document bytes.

**Never use one global permissive ObjectMapper** assuming every API shares the same contract. Create dedicated mappers/configs at external adapters or use explicit DTO deserializers.

### 12.2. Bounding parser complexity (Jackson 2.15+)

Illustrative parser hardening with `StreamReadConstraints` (APIs may vary by Jackson release):

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonFactory jsonFactory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(40)
                        .maxStringLength(100_000)
                        .maxNumberLength(100)
                        .build())
        .build();

ObjectMapper mapper = new ObjectMapper(jsonFactory);
mapper.registerModule(new JavaTimeModule());
mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
```

This is one layer of hardening, **not a complete JSON schema policy**. On Jackson releases prior to 2.15, `StreamReadConstraints` may not exist or may differ; choose patched versions and consult release docs. Spring Boot manages Jackson versions and modules via its BOM; custom mappers must retain compatible Java time, naming, and serialization/deserialization settings.

### 12.3. Duplicate keys need an explicit rule

```json
{
  "tenantId": "tenant-A",
  "tenantId": "tenant-B"
}
```

Duplicate JSON property names can be resolved differently across parsers and consumers (first-wins, last-wins, or error). If a security layer inspects one value while the application acts on another, that creates a dangerous parser differential. For sensitive identifiers and monetary fields, **reject duplicate keys** at the parser instead of guessing precedence.

### 12.4. Disable coercions that mutate values silently

```json
{"quantity": 1.9}
```

If a DTO declares `Integer quantity`, do not let `1.9` truncate to `1`. `FAIL_ON_UNKNOWN_PROPERTIES` or `FAIL_ON_MISSING_CREATOR_PROPERTIES` may fit specific contracts, though optional fields and forward compatibility should be evaluated before enabling broadly.

### 12.5. Never enable polymorphic default typing for untrusted JSON

Avoid unsafe Jackson default typing or deserializing arbitrary Java types driven by fields like `@class` controlled by providers or attackers. If polymorphism is genuinely part of the contract, use explicit subtypes, a type-discriminator allowlist, and per-subtype validators; never let payloads choose arbitrary Java classes.

### 12.6. Block trailing content and ambiguity

```text
{"orderId":"ord-104"} {"orderId":"different"}
```

A decoder that parses only the first JSON object and ignores trailing tokens can diverge from gateways or audit logs. `FAIL_ON_TRAILING_TOKENS` catches data appended past a single expected JSON document. Likewise, parse media types and charsets per contract instead of silently accepting arbitrary content.

### 12.7. Cap response bytes at transport before parsing

Parser constraints protect against overly complex structures **once bytes reach the parser**, yet the HTTP layer can still load huge or heavily compressed responses onto the heap if using full-buffering body handlers. Bound total bytes received **even when `Content-Length` is absent**; for compressed responses, enforce *decompressed* size limits separately to defend against decompression bombs.

### 12.8. Keep error payloads on a boundary separate from success payloads

`application/problem+json` or vendor-specific error envelopes must be parsed via **error DTOs** with explicit status mapping, never into `ExternalOrderDto`. If HTTP 200 carries an error envelope violating the contract, never treat it as an order with all-null fields; emit a dedicated contract failure.

## 13. Ideal Data Flow: Decode → Validate → Map

### 13.1. Never run business logic directly on external DTOs

Anti-pattern:

```java
ExternalOrderDto dto = httpClient.fetchOrder(orderId);
paymentService.capture(dto.total()); // Wrong: unvalidated!
shipmentService.enqueue(dto.orderId(), dto.lines());
```

Better:

```text
HTTP response
  -> ExternalOrderDto
  -> Bean Validation
  -> Money/time/status/context invariants
  -> TrustedOrder
  -> business handler
```

### 13.2. Trusted domain model never exposes raw external DTOs

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.List;

public record TrustedOrder(
        String id,
        String tenantId,
        Currency currency,
        BigDecimal total,
        OrderStatus status,
        Instant createdAt,
        List<TrustedLine> lines
) {
    public TrustedOrder {
        if (id == null || id.isBlank()
                || tenantId == null || tenantId.isBlank()
                || currency == null || total == null
                || status == null || createdAt == null
                || lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "TrustedOrder invariant violated");
        }
        lines = List.copyOf(lines);
    }
}

public record TrustedLine(
        String sku, int quantity, BigDecimal unitPrice) {}
```

Once a `TrustedOrder` emerges from the pipeline, business services receive values with verified invariants; they must still perform operation-specific **business permission checks** and decisions.

### 13.3. Single boundary service producing trusted values

```java
import jakarta.validation.Validator;
import java.time.Clock;
import java.util.Currency;
import java.util.List;

public final class OrderBoundary {
    private final ExternalDtoValidator structure;
    private final Clock clock;

    public OrderBoundary(Validator validator, Clock clock) {
        this.structure = new ExternalDtoValidator(validator);
        this.clock = clock;
    }

    public TrustedOrder accept(
            ExternalOrderDto dto, OrderRequestContext context) {
        structure.requireValid(dto);
        requireIdentity(dto, context);

        Currency currency =
                OrderSemantics.requireCurrency(dto.currency());
        OrderStatus status = OrderStatusRules.parse(dto.status());
        OrderSemantics.requireTotals(dto, currency);
        OrderTimeRules.requireReasonableCreationTime(
                dto.createdAt(), clock);

        List<TrustedLine> lines = dto.lines().stream()
                .map(line -> new TrustedLine(
                        line.sku(),
                        line.quantity(),
                        MoneyRules.moneyInCurrencyScale(
                                line.unitPrice(), currency)))
                .toList();

        return new TrustedOrder(
                dto.orderId(),
                dto.tenantId(),
                currency,
                MoneyRules.moneyInCurrencyScale(
                        dto.total(), currency),
                status,
                dto.createdAt(),
                lines);
    }

    private static void requireIdentity(
            ExternalOrderDto dto, OrderRequestContext context) {
        if (!context.expectedTenantId().equals(dto.tenantId())
                || !context.expectedOrderId().equals(dto.orderId())) {
            throw new InvalidUpstreamDataException(
                    "Order identity mismatch");
        }
    }
}
```

`requireIdentity` in `OrderBoundary` implements the check from Section 7; real projects can extract a shared `OrderIdentityRules` helper. Place each public class in its own Java file per project conventions.

**Precondition:** `structure.requireValid(dto)` must run **before** dereferencing nested lines, quantity, currency, or BigDecimal fields; otherwise nulls can cause NPEs instead of classified upstream contract errors.

### 13.4. One place to change when the provider updates the contract

When a provider adds fees or changes quantity semantics, update `ExternalOrderDto`, `OrderSemantics`, and `OrderBoundary`/versioned adapters per contract. The business domain remains stable. That is an **anti-corruption layer**: keeping vendor field names and quirks from spreading through the application.

## 14. JDK HttpClient: Return Domain Values Only After Validation

JDK `java.net.http.HttpClient` executes the HTTP exchange, unaware of order contracts. Calling code must separate:

1. Status/headers/transport.
2. Actual bytes received and resource bounds.
3. JSON deserialization.
4. Bean Validation + semantic/context validation.
5. Trusted domain result.

### 14.1. Avoid unbounded buffering with `BodyHandlers.ofString()`

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`ofString()` is handy for small payloads yet buffers the full body in memory; checking `Content-Length` before reading is **insufficient** when the header is absent, heavily compressed, or endlessly streamed. For untrusted responses, enforce transport/gateway byte caps and decoder size/complexity limits.

### 14.2. Reading streams with a byte cap

Example utility reading at most 2 MiB from a JDK `InputStream` (units and cap are illustrative):

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedResponseBody {
    private BoundedResponseBody() {}

    public static byte[] readAtMost(
            InputStream input, int maxBytes) throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(
                        Math.min(maxBytes, 8192));
        byte[] buffer = new byte[8192];
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - out.size()) {
                throw new IOException(
                        "Upstream response exceeds byte limit");
            }
            out.write(buffer, 0, count);
        }
        return out.toByteArray();
    }
}
```

Call this inside `try-with-resources` so the body stream closes on both success and failure; when the cap is exceeded, stop reading and close. The `InputStream` comes from the JDK HTTP handler; never assume it is automatically released merely after reading headers.

### 14.3. Verify media type before parsing

```java
import java.util.Locale;

public final class ProviderMediaTypes {
    private ProviderMediaTypes() {}

    public static void requireOrderJson(String contentType) {
        if (contentType == null) {
            throw new InvalidUpstreamDataException(
                    "Missing response Content-Type");
        }

        String type = contentType.split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!type.equals("application/json")
                && !type.equals(
                        "application/vnd.partner.order+json")) {
            throw new InvalidUpstreamDataException(
                    "Unexpected media type from order provider");
        }
    }
}
```

Avoid `contentType.startsWith("application/json")`, which accidentally matches `application/jsonp`. When media types include parameters or quoted strings, production should use a standards-compliant media-type parser while still enforcing exact allowed types.

### 14.4. Single-call client

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkPartnerOrderGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final OrderBoundary boundary;
    private final URI approvedBaseUri;

    public JdkPartnerOrderGateway(
            HttpClient http,
            ObjectMapper mapper,
            OrderBoundary boundary,
            URI approvedBaseUri) {
        this.http = http;
        this.mapper = mapper;
        this.boundary = boundary;
        this.approvedBaseUri = approvedBaseUri;
    }

    public TrustedOrder read(OrderRequestContext ctx)
            throws IOException, InterruptedException {
        // Domain ID has already passed contract validation/canonicalization.
        URI uri = approvedBaseUri.resolve(
                "/v1/orders/" + encodeOrderId(ctx.expectedOrderId()));
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new UpstreamHttpStatusException(
                        response.statusCode());
            }

            ProviderMediaTypes.requireOrderJson(
                    response.headers()
                            .firstValue("Content-Type")
                            .orElse(null));
            byte[] bytes = BoundedResponseBody.readAtMost(
                    body, 2 * 1024 * 1024);
            ExternalOrderDto external;
            try {
                external = mapper.readValue(
                        bytes, ExternalOrderDto.class);
            } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
                throw new InvalidUpstreamDataException(
                        "Malformed order representation", ex);
            }
            return boundary.accept(external, ctx);
        }
    }

    private static String encodeOrderId(String id) {
        if (!id.matches("[A-Za-z0-9-]{1,80}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return id; // Already safe in a single URI path segment.
    }
}

public final class UpstreamHttpStatusException
        extends RuntimeException {
    private final int status;
    public UpstreamHttpStatusException(int status) {
        super("Upstream HTTP status " + status);
        this.status = status;
    }
    public int status() { return status; }
}
```

**Key points:**

- `approvedBaseUri` comes from vetted configuration enforcing scheme/host/port and TLS/egress security profiles; `resolve` on a `/`-prefixed path preserves the trusted origin per URI rules. Enforce allowlists and redirect policies at the transport/network layers; never treat `URI.resolve` as an SSRF guard.
- This `encodeOrderId` restricts to ASCII alphanumerics and hyphens; do not use it for opaque identifiers lacking that contract. If IDs can carry other characters, use a standard URI path-segment builder/percent-encoder.
- `BodyHandlers.ofInputStream()` hands the stream to the caller to consume; it must be closed. JDK's request timeout does not automatically act as an **overall deadline across every byte read from the stream after headers arrive**; configure deadlines, cancellation, and transport timeouts accordingly.
- When status is not 200, the body is still closed; parse error envelopes separately (bounded) when status details are needed.
- `mapper.readValue` runs only after size capping and media-type checks; `boundary.accept` establishes domain trust.
- Auth bearer tokens, proxies, TLS, retries, trace context, and circuit breakers are configured at the client/transport layer; never hardcode secrets.

### 14.5. Avoid this response-returning anti-pattern

```java
// Wrong: DTO goes straight into business logic upon decoding.
ExternalOrderDto dto = mapper.readValue(bytes, ExternalOrderDto.class);
businessService.process(dto);
```

Gateways should return `TrustedOrder`, never `ExternalOrderDto`, so business code cannot accidentally bypass validation.

## 15. Spring `RestClient`: Validate After Decode, Before Returning

Synchronous `RestClient` can use `.retrieve().body(...)` for small cases, yet untrusted upstreams require explicit status and metadata handling:

### 15.1. Simple case: decoded object

```java
public TrustedOrder getOrder(
        RestClient rest,
        OrderBoundary boundary,
        OrderRequestContext ctx) {
    ExternalOrderDto dto = rest.get()
            .uri("/v1/orders/{id}", ctx.expectedOrderId())
            .retrieve()
            .body(ExternalOrderDto.class);

    // Call explicitly: Spring response decoding != Bean Validation.
    return boundary.accept(dto, ctx);
}
```

`boundary.accept(null, ...)` must reject empty or no-content responses that violate the contract. `retrieve` throws exceptions by default for most 4xx/5xx responses; add provider-specific mappings (401, 403, 404, 429, 5xx). This pattern **does not check body byte caps or `Content-Type` contracts**, making it appropriate only when the request factory, gateway, or codec already enforces those bounds.

### 15.2. `exchange` when status, `Content-Type`, and byte limits must be enforced

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestPartnerOrderGateway {
    private final RestClient rest;
    private final ObjectMapper mapper;
    private final OrderBoundary boundary;

    public RestPartnerOrderGateway(
            RestClient rest,
            ObjectMapper mapper,
            OrderBoundary boundary) {
        this.rest = rest;
        this.mapper = mapper;
        this.boundary = boundary;
    }

    public TrustedOrder read(OrderRequestContext ctx) {
        return rest.get()
                .uri("/v1/orders/{id}", ctx.expectedOrderId())
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    if (response.getStatusCode().value() != 200) {
                        throw new UpstreamHttpStatusException(
                                response.getStatusCode().value());
                    }
                    MediaType media =
                            response.getHeaders().getContentType();
                    ProviderMediaTypes.requireOrderJson(
                            media == null ? null : media.toString());

                    byte[] bytes;
                    try {
                        bytes = BoundedResponseBody.readAtMost(
                                response.getBody(), 2 * 1024 * 1024);
                        ExternalOrderDto external = mapper.readValue(
                                bytes, ExternalOrderDto.class);
                        return boundary.accept(external, ctx);
                    } catch (IOException ex) {
                        throw new InvalidUpstreamDataException(
                                "Unreadable upstream response", ex);
                    }
                });
    }
}
```

`exchange` gives the client callback control over response handling. Per the Spring RestClient API, **`retrieve`'s default status handlers do not run automatically under `exchange`**; code must classify statuses explicitly. `ProviderMediaTypes` checks an approved media-type list; if complex media-type syntax is needed, replace simple splitting with a standard parser while still matching exact allowlisted types.

### 15.3. Pitfall with `@Validated`

`@Validated` on a class/service can enable method validation under the right Spring/AOP setup, yet **JSON responses deserialized inside `bodyToMono`/`body(...)` are not automatically validated by controller request annotations**. For upstream DTOs, call `Validator.validate` at the adapter instead of relying on method interceptors.

### 15.4. Custom error handlers must not "repair" invalid data

A `ResponseErrorHandler` or RestClient status handler can map 404/429/503 to typed errors. However:

- Invalid `200` bodies **are not status errors** and must be validated after decoding.
- If 404 means "not found", distinguish it from an API returning `200 {"items":[]}` per contract.
- Never return an all-null DTO as a default after a parsing failure.
- Never retry invalid 200 JSON in an unbounded network loop.

## 16. Spring `WebClient`: Validate Inside the Reactive Chain

Reactive pipelines do not alter the trust boundary. `bodyToMono(ExternalOrderDto.class)` decodes, while structural and domain validation must be invoked explicitly.

### 16.1. Basic pipeline with empty-body guard

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactivePartnerOrderGateway {
    private final WebClient webClient;
    private final OrderBoundary boundary;

    public ReactivePartnerOrderGateway(
            WebClient webClient, OrderBoundary boundary) {
        this.webClient = webClient;
        this.boundary = boundary;
    }

    public Mono<TrustedOrder> read(OrderRequestContext ctx) {
        return webClient.get()
                .uri("/v1/orders/{id}", ctx.expectedOrderId())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(ExternalOrderDto.class)
                .switchIfEmpty(Mono.error(
                        new InvalidUpstreamDataException(
                                "Successful response has no order body")))
                .map(dto -> boundary.accept(dto, ctx));
    }
}
```

Flow:

```text
subscribe -> HTTP exchange -> decode body
  -> if empty: contract error
  -> if decoded: structural + semantic + identity validation
  -> emit TrustedOrder
  -> downstream business processing
```

`.switchIfEmpty(...)` is critical: if HTTP `200` has no body and the `Mono` completes empty, downstream may interpret it as "order does not exist" instead of a **contract failure**. `map` runs validation before emitting `TrustedOrder`.

### 16.2. Branching on status and media type

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public Mono<TrustedOrder> readStrict(
        WebClient client,
        OrderBoundary boundary,
        OrderRequestContext ctx) {
    return client.get()
            .uri("/v1/orders/{id}", ctx.expectedOrderId())
            .exchangeToMono(response -> {
                int status = response.statusCode().value();
                if (status != 200) {
                    return response.createException()
                            .flatMap(Mono::error);
                }

                boolean validMedia =
                        response.headers().contentType()
                                .map(type -> type.isCompatibleWith(
                                        MediaType.APPLICATION_JSON))
                                .orElse(false);
                if (!validMedia) {
                    return Mono.error(
                            new InvalidUpstreamDataException(
                                    "Unapproved response media type"));
                }

                return response.bodyToMono(ExternalOrderDto.class)
                        .switchIfEmpty(Mono.error(
                                new InvalidUpstreamDataException(
                                        "Empty successful response")))
                        .map(dto -> boundary.accept(dto, ctx));
            });
}
```

With `exchangeToMono`, code handles status explicitly; any unconsumed response body on error branches must be cleaned up per WebClient semantics once the returned `Mono` terminates. If vendor JSON media types (`application/vnd.partner.order+json`) are required, widen the **exact allowlist** and codec rather than dropping the check.

### 16.3. Bounding response buffering in WebClient

Spring WebClient builder example:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.ExchangeStrategies;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(1024 * 1024))
        .build();

WebClient client = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .exchangeStrategies(strategies)
        .build();
```

`maxInMemorySize` caps decode/buffering paths used by codecs (typically raising `DataBufferLimitException` when exceeded). It is **not** an absolute total byte limit for all streaming paths or protection against all parser complexities; combine it with response/gateway caps, JSON constraints, and transport timeouts. Use fixed `baseUrl` plus URI allowlists; an absolute URI can override `baseUrl`.

### 16.4. Heavy synchronous validation can block the event loop

`map(dto -> boundary.accept(dto, ctx))` executes on the thread carrying the upstream signal, potentially a Reactor Netty event-loop thread. For small line counts, lightweight validation fits cleanly; for tens of thousands of records, heavy regexes, summations, or database calls, never block the event loop.

Offload CPU/blocking work deliberately:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<TrustedOrder> result = decodeOrderMono
        .flatMap(dto -> Mono.fromCallable(
                        () -> boundary.accept(dto, ctx))
                .subscribeOn(Schedulers.boundedElastic()));
```

`decodeOrderMono` is the already-decoded `Mono<ExternalOrderDto>`. `boundedElastic` provides threads for blocking work; it does not make data inherently safe or resources unlimited. For CPU-heavy computation, use a dedicated bounded scheduler, concurrency limits, and batching; for very large datasets, bound sizes and stream validation. **Never call `block()` on a WebFlux event loop.**

### 16.5. The error channel is not a form of empty data

When validation throws `InvalidUpstreamDataException` inside `map`/`fromCallable`, Reactor turns it into an **error signal**. This stops downstream `flatMap(order -> ...)` from executing with invalid data. Never add:

```java
// Anti-pattern when data integrity is required.
onErrorResume(ex -> Mono.just(emptyTrustedOrder));
```

...merely to "get a result". If a fallback is permitted by business rules, it must be an explicit domain decision carrying provenance/quality markers, not a forged valid `TrustedOrder`.

## 17. Validating Paginated and Aggregated Data

A sync job may fetch 200 pages of 100 records each. When a single record is corrupted:

- **All-or-nothing job:** abort before committing and report failed; appropriate when the entire snapshot must be consistent.
- **Per-page atomic commit:** validate the entire page before writing, quarantine failing pages, mark sync `PARTIAL`; never advance the cursor as completed.
- **Per-record quarantine:** persist only valid records, record invalid counts and reconciliation status when the contract allows partial ingestion.

### 17.1. Never let a parser error terminate pagination cleanly

Anti-pattern:

```java
try {
    PageDto page = decode(json);
    return page.items();
} catch (Exception ex) {
    return java.util.List.of(); // Wrong: turns failing page into empty page.
}
```

If page 18 fails, returning an empty list and stopping loses every remaining page. Payload errors must be classified and the job marked `PARTIAL`/`FAILED`/`THROTTLED` accordingly, never `completed`.

### 17.2. Validate before persisting and checkpointing

```mermaid
flowchart LR
    A["GET page"] --> B["Decode with limits"]
    B --> C{"Validate page envelope"}
    C -- "Fail" --> X["Stop / quarantine"]
    C -- "Pass" --> D["Validate each record"]
    D -- "Fail" --> X
    D -- "Pass" --> E["Map all to trusted records"]
    E --> F["Atomic/idempotent persist"]
    F --> G["Durable nextCursor checkpoint"]
    G --> H["Fetch next page"]
```

Never checkpoint a cursor before records are committed. If a crash occurs after commit but before checkpointing, re-reading the page must be idempotent (upserts by stable ID/version) to avoid duplicates. Per-record validation checks individual entries; add snapshot/window consistency and high-water marks for mutating paginations.

### 17.3. Detecting duplicate IDs across pages

If a provider returns ID `A` on both page 1 and page 2, pagination drift may be occurring. Never silently deduplicate and report "everything is normal" when the contract promises a unique snapshot. Track `duplicateIdCount` and dedupe, reconcile, or fail per contract.

### 17.4. Byte/record budgets

For each page, set:

```text
maxResponseBytes     = 2 MiB
maxRecordsPerPage    = 500
maxRecordStringSize  = per schema field bounds
maxPagesPerJob       = per provider quota/SLA
maxOverallJobBytes   = per storage/backpressure capacity
```

Numbers are illustrative only. JSON sizes can grow due to metadata; never hardcode one universal limit for every API. On breach, raise an explicit contract/resource violation rather than silently truncating and treating the data as complete.

## 18. Should Contract Errors Be Retried?

A `200 OK` with invalid data is not automatically equivalent to `503 Service Unavailable`.

| Failure | Automatic HTTP retry? | Reason |
| --- | --- | --- |
| Temporary DNS failure | Conditional | Request may not have been sent; transient error |
| Connect timeout | Conditional | May be transient; requires deadline/budget |
| TLS hostname mismatch | No | Fix trust/config; never bypass |
| HTTP 429 | Conditional after `Retry-After` | Requires fresh quota admission |
| HTTP 503 | Conditional | Backoff/jitter and attempt cap |
| HTTP 200 with malformed JSON | Usually no | Provider/transport sent bad payload; assess transient truncation |
| HTTP 200 with wrong `tenantId` | **No** | Security/isolation failure |
| HTTP 200 with negative amount | Usually no | Contract violation; retries likely repeat bad data |
| HTTP 200 with new enum status | No blind retries | Needs mapping/contract review |
| HTTP 200 with out-of-bounds timestamp | No blind retries | Verify provider clock/semantics |
| HTTP 200 missing required field | No blind retries | Breaking/invalid schema |
| HTTP 200 oversized body | No auto-retry | Repeating increases cost/risk |
| Expected HTTP 404 | No | Not found is a domain outcome, not invalid payload |

### 18.1. Explicit failure classification

```java
sealed interface UpstreamFailure
        permits TransportFailure,
                HttpStatusFailure,
                ContractFailure,
                IsolationFailure {}

record TransportFailure(String className)
        implements UpstreamFailure {}

record HttpStatusFailure(int status)
        implements UpstreamFailure {}

record ContractFailure(String safeReasonCode)
        implements UpstreamFailure {}

record IsolationFailure(String safeReasonCode)
        implements UpstreamFailure {}
```

This is a failure-classification data model, not a mandate to use sealed interfaces as exceptions. In Java implementations, use a typed exception hierarchy mapped to appropriate audits and metrics. Crucially: never retry `ContractFailure` under the same policy as `TransportFailure`.

### 18.2. When might a corrupted response be retried?

Edge nodes can occasionally deliver a truncated response while the next attempt returns valid JSON. If the contract/platform permits retrying **idempotent GETs** for an investigated subset of parse failures:

- Keep attempt limits very small.
- Ensure deadline and quota remain.
- Emit a dedicated `invalid_response_retry` metric.
- Never retry isolation/tenant mismatches, wrong currencies, new statuses, or severe business invariant violations.
- Never use retries to mask ongoing provider errors; alert and open an incident.
- Never treat parse failures as a signal to redirect or try unapproved origins.

**By default, treat invalid data as an upstream contract failure**, unless a narrow, proven-safe policy says otherwise.

### 18.3. Mapping errors for callers

In your own API gateway or service, a provider returning invalid JSON should not become `400 Bad Request` to the end user when the user's request was valid. Depending on your API contract, map to:

- `502 Bad Gateway`: invalid response received from upstream.
- `503 Service Unavailable`: upstream unusable and policy permits.
- Domain-specific integration error if running as a background job (no direct HTTP response).

Never leak raw provider responses, rejected field values, other tenants, secrets, or stack traces to callers.

## 19. OpenAPI and JSON Schema: Machine-Readable Contracts Do Not Replace Business Logic

### 19.1. What do schemas help with?

When a provider publishes OpenAPI 3.x or JSON Schema, schemas can express:

- `type`, `required`, `nullable`/`null` per OpenAPI/JSON Schema version.
- `minLength`/`maxLength`, `minimum`/`maximum`, `pattern`.
- `minItems`/`maxItems`, `uniqueItems`.
- Object properties, nested structures, `oneOf`/`anyOf`, and discriminators.
- Enum values and serialization formats (`date-time`, URI, UUID).
- Status codes, media types, and sample payloads.

Schema validators can validate JSON structure **before Java DTO mapping**. However:

- `format` in JSON Schema can be an annotation or an assertion depending on dialect/configuration; never assume every `date-time` has been fully parsed and verified.
- OpenAPI tools generate DTOs, yet do not automatically execute validation on **outbound responses**.
- Cross-field arithmetic, tenant authorization, status transitions, and source-of-truth checks usually require custom semantic rules.
- A provider's schema is only **documentation/a contract**; real implementations can still return bugs.

### 19.2. Small schema example for an external line

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "quantity", "unitPrice"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000000
    },
    "unitPrice": {
      "type": "number",
      "minimum": 0
    }
  },
  "additionalProperties": false
}
```

This schema applies to a **single line** and demonstrates strict `additionalProperties=false`. For APIs with forward-compatible optional fields, forbidding extra properties can cause unnecessary breaking changes. Pick schema policies per version/contract rather than copying one setting across all providers.

### 19.3. JSON Schema cannot express full monetary semantics

`unitPrice.minimum=0` does not know whether currency is USD, JPY, or KWD, nor does it evaluate quantity, tax, discount, product category, or resource ownership. You still need:

```text
JSON Schema validation
   -> External DTO Bean Validation
   -> Semantic MoneyRules + Currency policy
   -> Identity/tenant authorization context
   -> TrustedOrder
```

You do not have to run both JSON Schema and Bean Validation if checks duplicate at high cost; choose an efficient architecture **as long as every critical invariant is enforced**.

### 19.4. Contracts as a controlled source of change

When a provider updates OpenAPI:

1. Diff endpoints, methods, statuses, media types, fields, and constraints.
2. Assess breaking changes in types, nullability, requiredness, and enums.
3. Assess **semantic changes** even when the schema appears unchanged.
4. Update external DTOs/versioned adapters.
5. Run producer/consumer contract tests with fixtures and staging.
6. Audit historical data, caches, persisted payloads, and replay jobs.
7. Canary roll out, monitor violation rates, and keep rollback/feature flags ready.

`openapi-generator` or code generation saves typing, yet **never guarantees generated code enforces every check on HTTP responses**.

## 20. Testing Bean Validation and Cross-Field Rules Without HTTP

Boundary unit tests should start from contract-valid data and **vary exactly one factor** per test so you know which constraint fired.

### 20.1. Valid JSON fixture

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

// In test setup:
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());

ValidatorFactory factory =
        Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();
Clock fixed = Clock.fixed(
        Instant.parse("2026-12-11T03:10:00Z"),
        ZoneOffset.UTC);
OrderBoundary boundary = new OrderBoundary(validator, fixed);

String validJson = """
    {
      "orderId":"ord-104",
      "tenantId":"tenant-A",
      "currency":"USD",
      "subtotal":19.90,
      "discount":0.00,
      "tax":1.99,
      "total":21.89,
      "status":"PAID",
      "createdAt":"2026-12-11T02:59:00Z",
      "lines":[
        {"sku":"P-42","quantity":2,"unitPrice":9.95}
      ]
    }
    """;
```

This is a test setup snippet; production tests should use `@BeforeEach` or fixture helpers, close `ValidatorFactory` at the end of the test lifecycle, and align dependencies with Java/Jakarta/Spring/Jackson versions.

### 20.2. JUnit verifying acceptance and rejection

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderBoundaryTest {
    private static final Clock FIXED = Clock.fixed(
            Instant.parse("2026-12-11T03:10:00Z"),
            ZoneOffset.UTC);

    private final ValidatorFactory factory =
            Validation.buildDefaultValidatorFactory();
    private final OrderBoundary boundary =
            new OrderBoundary(factory.getValidator(), FIXED);

    private ExternalOrderDto validOrder() {
        return new ExternalOrderDto(
                "ord-104", "tenant-A", "USD",
                new BigDecimal("19.90"),
                new BigDecimal("0.00"),
                new BigDecimal("1.99"),
                new BigDecimal("21.89"),
                "PAID",
                Instant.parse("2026-12-11T02:59:00Z"),
                List.of(new ExternalLineDto(
                        "P-42", 2, new BigDecimal("9.95"))));
    }

    private OrderRequestContext context() {
        return new OrderRequestContext(
                "tenant-A", "ord-104", "orders-partner");
    }

    @Test
    void validPayloadProducesTrustedOrder() {
        TrustedOrder trusted =
                boundary.accept(validOrder(), context());
        assertEquals("ord-104", trusted.id());
        assertEquals("tenant-A", trusted.tenantId());
        assertEquals(0, trusted.total()
                .compareTo(new BigDecimal("21.89")));
    }

    @Test
    void rejectsNegativeQuantityBeforeBusinessUse() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                original.status(), original.createdAt(),
                List.of(new ExternalLineDto(
                        "P-42", -1, new BigDecimal("9.95"))));
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsBadTotalEvenIfAllFieldsHaveValidTypes() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(),
                new BigDecimal("99.99"),
                original.status(), original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsCrossTenantResponse() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), "tenant-B",
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                original.status(), original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }

    @Test
    void rejectsUnsupportedStatus() {
        ExternalOrderDto original = validOrder();
        ExternalOrderDto bad = new ExternalOrderDto(
                original.orderId(), original.tenantId(),
                original.currency(), original.subtotal(),
                original.discount(), original.tax(), original.total(),
                "PENDING_REVIEW", original.createdAt(),
                original.lines());
        assertThrows(InvalidUpstreamDataException.class,
                () -> boundary.accept(bad, context()));
    }
}
```

This illustrative snippet holds `ValidatorFactory` as a test field; in real test suites, use `@AfterEach`/`@AfterAll` to `close()` the factory or manage its lifecycle via a JUnit extension/test context. Ensure Hibernate Validator or a Jakarta Validation provider is on the test runtime classpath, not just the annotation API dependency.

### 20.3. Testing `BigDecimal` bounds and currencies

Key cases:

| Input | Expectation |
| --- | --- |
| USD `19.90` | Accept |
| USD `19.900` | May canonicalize to 19.90 since trailing fractional zero; policy must be explicit |
| USD `19.901` | Reject if rounding is disallowed |
| JPY `100` | Accept |
| JPY `100.5` | Reject |
| KWD `10.125` | Accept |
| `currency="ZZZ"` | Reject if code is unsupported by currency registry |
| `quantity=0` | Reject |
| `quantity=-1` | Reject |
| `total=-0.01` | Reject |
| `total=1e100000` | Block via parser constraints/size/precision budget |

`BigDecimal.stripTrailingZeros()` can help normalize numeric representations, yet **never lose units or currency context**; validate digits, scale, and magnitude per contract before persisting.

### 20.4. Testing missing and null data

| Payload variant | Expectation |
| --- | --- |
| Missing `orderId` | Structural failure |
| `orderId: null` | Structural failure |
| `orderId: ""` | Structural failure |
| Missing `lines` | Structural failure |
| `lines: []` | Structural failure if ≥1 line required |
| `lines: [null]` | Structural failure |
| `quantity: null` | Structural failure |
| `quantity: 1.5` | Mapping failure when float-to-int coercion is disabled |
| `createdAt: "bad-date"` | Parse failure |
| `status: "UNKNOWN_NEW_VALUE"` | Contract/enum failure |
| `tenantId` differs from expected tenant | Isolation failure |

### 20.5. Property-based / mutation testing

Starting from a valid fixture, generate mutations:

- Remove a field.
- Set a field to null.
- Set a number to negative, 0, or max+1.
- Add duplicate SKUs or exceed max list elements.
- Supply unusually long Strings, Unicode edge cases, or control chars.
- Change a field's JSON type.
- Offset totals by ±0.01.
- Switch currency from USD to JPY/KWD.
- Move timestamps outside the allowed window.
- Alter tenant or order identity.

Every invalid mutation must be **incapable of constructing `TrustedOrder`**. If the gateway drives sink side effects, assert the sink was never invoked.

## 21. Mock HTTP Server: HTTP 200 with Invalid Payloads Must Never Reach Business Logic

To test **from HTTP bytes to the domain boundary**, run a local server. The snippet below uses JDK `HttpServer` with zero Internet calls:

### 21.1. JUnit + JDK `HttpServer` test

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.sun.net.httpserver.HttpServer;
import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class JdkOrderValidationHttpTest {

    @Test
    void http200CannotBypassTenantValidation() throws Exception {
        String badTenantJson = """
            {
              "orderId":"ord-104",
              "tenantId":"tenant-B",
              "currency":"USD",
              "subtotal":19.90,"discount":0.00,
              "tax":1.99,"total":21.89,
              "status":"PAID",
              "createdAt":"2026-12-11T02:59:00Z",
              "lines":[
                {"sku":"P-42","quantity":2,"unitPrice":9.95}
              ]
            }
            """;

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger requests = new AtomicInteger();

        server.createContext("/v1/orders/ord-104", exchange -> {
            try {
                requests.incrementAndGet();
                byte[] bytes = badTenantJson
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "application/json");
                exchange.sendResponseHeaders(200, bytes.length);
                exchange.getResponseBody().write(bytes);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            ObjectMapper mapper = new ObjectMapper()
                    .registerModule(new JavaTimeModule());
            Clock fixed = Clock.fixed(
                    Instant.parse("2026-12-11T03:10:00Z"),
                    ZoneOffset.UTC);
            OrderBoundary boundary = new OrderBoundary(
                    factory.getValidator(), fixed);

            URI base = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort());
            JdkPartnerOrderGateway gateway =
                    new JdkPartnerOrderGateway(
                            HttpClient.newHttpClient(),
                            mapper, boundary, base);

            OrderRequestContext ctx = new OrderRequestContext(
                    "tenant-A", "ord-104", "orders-partner");
            assertThrows(InvalidUpstreamDataException.class,
                    () -> gateway.read(ctx));
            assertEquals(1, requests.get());
        } finally {
            server.stop(0);
        }
    }
}
```

The test intentionally uses **loopback HTTP** and a test-only URL instead of HTTPS for simple local mocking. Never configure `http://127.0.0.1` as a production destination or relax egress allowlists. In production, `JdkPartnerOrderGateway` must use HTTPS with TLS verification, approved proxy/network routes, scoped tokens, and fail-closed redirects.

**What the test proves:** HTTP 200 and successful JSON parsing cannot bypass tenant verification. **What it does not prove:** TLS/mTLS, token auth, size limits on compressed bodies, full production circuit breakers, or provider-side correctness.

### 21.2. Testing malformed JSON or wrong media types

Additional fixtures:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html>proxy error page</html>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":
```

Expect:

- Wrong media type → `InvalidUpstreamDataException` or typed contract exception.
- Malformed JSON → safely mapped parse failure.
- No domain value created.
- Nothing persisted, no events published, no downstream business logic invoked.
- No raw HTML/body containing credentials or PII logged.

### 21.3. Testing oversized bodies even without `Content-Length`

Have the HTTP mock server send a chunked stream exceeding 2 MiB **without declaring length**. `BoundedResponseBody` must abort upon hitting the cap and close the stream. For compressed responses, test **decompressed** sizes per codec/gateway and measure memory behavior.

### 21.4. Testing duplicate keys

```json
{"orderId":"ord-104","tenantId":"tenant-A","tenantId":"tenant-B"}
```

With `JsonParser.Feature.STRICT_DUPLICATE_DETECTION`, assert the parser rejects. Never write tests accepting "tenant-A wins", as behavior varies across parsers and security layers.

### 21.5. Separating integration assertions from HTTP status assertions

A test asserting "client received 200" verifies only status. A test asserting "client decoded DTO" is still insufficient. On critical tests, assert:

```text
HTTP status = 200
JSON decoder = success
Bean validation = pass/fail expected
Semantic validation = pass/fail expected
Tenant identity check = pass/fail expected
Domain object emitted = yes only if all pass
Business side effect count = 0 if any validation fails
```

## 22. WebClient and `StepVerifier`: Turning Failures into Error Signals

When a provider sends syntactically valid JSON with the wrong `tenantId`, validation inside `map` must emit an error signal:

### 22.1. Pipeline unit test without a server

```java
import static org.junit.jupiter.api.Assertions.*;

import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveBoundaryTest {
    @Test
    void invalidTenantCannotTriggerBusinessEffect() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            OrderBoundary boundary = new OrderBoundary(
                    factory.getValidator(),
                    Clock.fixed(
                            Instant.parse("2026-12-11T03:10:00Z"),
                            ZoneOffset.UTC));

            ExternalOrderDto external = new ExternalOrderDto(
                    "ord-104", "tenant-B", "USD",
                    new BigDecimal("19.90"),
                    new BigDecimal("0"),
                    new BigDecimal("1.99"),
                    new BigDecimal("21.89"),
                    "PAID",
                    Instant.parse("2026-12-11T02:59:00Z"),
                    List.of(new ExternalLineDto(
                            "P-42", 2, new BigDecimal("9.95"))));

            OrderRequestContext context =
                    new OrderRequestContext(
                            "tenant-A", "ord-104", "orders-partner");
            AtomicInteger sideEffects = new AtomicInteger();

            Mono<Void> pipeline = Mono.just(external)
                    .map(dto -> boundary.accept(dto, context))
                    .flatMap(trusted -> {
                        sideEffects.incrementAndGet();
                        return Mono.<Void>empty();
                    });

            StepVerifier.create(pipeline)
                    .expectError(InvalidUpstreamDataException.class)
                    .verify();
            assertEquals(0, sideEffects.get());
        }
    }
}
```

This is a **signal-chain unit test**; it does not verify WebClient's HTTP connector. Add integration tests with MockWebServer/WireMock and a real WebClient to test statuses, media types, codecs, headers, timeouts, and single-exchange behavior.

### 22.2. Testing `200` empty responses

```text
Origin: HTTP 200, Content-Type: application/json, no bytes
Expected:  InvalidUpstreamDataException
Not:       Mono.empty() tricking the caller into assuming the order does not exist
```

For APIs where `204 No Content` is valid success, model that operation's contract and typed result explicitly; never force every endpoint into an Order DTO.

### 22.3. Testing JSON arrays when the contract requires an object

```json
[
  {"orderId":"ord-104"}
]
```

Valid JSON, wrong root type. Expect a deserialization/shape error rather than picking the first item to "keep things running" when the contract mandates an object.

### 22.4. Never mix client cancellation with data failures

When a caller cancels a `Mono` before the response completes, that is cancellation/timeout, not a schema violation. Track separately:

```text
UPSTREAM_TRANSPORT_FAILURE
UPSTREAM_HTTP_STATUS_FAILURE
UPSTREAM_DECODING_FAILURE
UPSTREAM_CONTRACT_FAILURE
UPSTREAM_ISOLATION_FAILURE
CALLER_CANCELLED
```

Metrics, retries, and circuit breakers must separate these so a provider is not penalized as broken because callers cancelled or sent domain-unacceptable data.

## 23. Contract Tests and Consumer-Driven Compatibility

### 23.1. Provider contract tests

Verify that the provider emits responses matching schemas and examples:

- Status codes match documented behavior.
- `Content-Type` and version headers match.
- Required fields are present and constraints respected.
- Cross-field values are consistent.
- Error envelopes and `application/problem+json` match expected shapes.
- Unknown optional fields/new enums follow the compatibility policy.
- Pagination next cursors, duplicate IDs, and total counts remain consistent.

**Where possible**, collaborate with providers to run contract tests against staging/sandbox environments using test data; never store real production credentials in test artifacts.

### 23.2. Consumer-driven contract tests

Applications can specify the exact expectations they **actually rely on**:

```text
Consumer OrderService expects:
 - GET /v1/orders/{id}
 - 200 application/json contains orderId, tenantId, currency,
   subtotal/discount/tax/total, status, createdAt, lines.
 - Numeric amounts are exact decimal values.
 - paid status may only occur for internally consistent totals.
 - 404 has defined not-found semantics.
 - 429 supplies quota/retry behavior according to provider contract.
```

Pact or contract-testing tools are options, yet shape-matching alone misses **semantic invariants**. Sample fixtures must exercise quality rules too.

### 23.3. Breaking changes and blast radius

If a provider switches `"quantity": 2` to `"quantity": "2"` and permissive Jackson defaults parse it anyway, production may miss the breaking change. To detect it:

- Enforce strict coercion or schema checks distinguishing numbers from strings.
- Emit canary metrics for decode/contract violations.
- Run contract tests against real provider sample payloads.
- Have each adapter accept only explicitly published versions.

Never let serializer defaults silently dictate your compatibility policy.

### 23.4. Testing semantically wrong yet schema-valid payloads

Two cases sharing identical OpenAPI shapes:

```json
{"subtotal":19.90,"discount":0,"tax":1.99,"total":21.89}
```

```json
{"subtotal":19.90,"discount":0,"tax":1.99,"total":1000.00}
```

A schema requiring only non-negative decimals accepts both; `OrderSemantics` must reject the second. That is why **schema tests and domain-invariant tests are two distinct test classes**.

## 24. Observing and Handling Contract Violations in Production

### 24.1. Never swallow exceptions silently

Upstream returning invalid data becomes visible only if the application records it accurately:

```text
GET /v1/orders/ord-104
  -> HTTP 200
  -> JSON decode PASS
  -> Bean Validation PASS
  -> Cross-field validation FAIL (TOTAL_MISMATCH)
  -> No business side effect
  -> Contract violation metric + alert
```

If a service catches all exceptions and returns an empty object, HTTP dashboards stay green at 200 while QA never sees the broken contract.

### 24.2. Define low-cardinality failure reason codes

| Reason code | Meaning | Action |
| --- | --- | --- |
| `WRONG_MEDIA_TYPE` | Response is not the contracted representation | Inspect redirects/auth/proxy/provider |
| `BODY_TOO_LARGE` | Response exceeded byte/codec limit | Check provider/page size/resource controls |
| `MALFORMED_JSON` | Unparseable JSON | Check truncation/parser/provider |
| `DUPLICATE_JSON_PROPERTY` | Duplicate key in document | Reject, notify provider |
| `MISSING_REQUIRED_FIELD` | Missing mandatory field | Contract change/bug |
| `FIELD_RANGE_VIOLATION` | Quantity/amount/size out of bounds | Reject/quarantine |
| `UNKNOWN_ENUM` | Unsupported status | Adapter version review |
| `TOTAL_MISMATCH` | Monetary fields inconsistent | Block ledger/payment execution |
| `INVALID_CURRENCY` | Invalid currency code/scale | Contract review |
| `TIMESTAMP_INCONSISTENT` | Temporal invariant violated | Clock/schema/sequence review |
| `IDENTITY_MISMATCH` | Order ID differs from request | Security/data quality alert |
| `TENANT_ISOLATION_FAILURE` | Data belongs to another tenant | High-severity incident |
| `PAGE_ENVELOPE_INVALID` | Cursor/hasMore/list inconsistent | Pause sync, do not skip pages |

These reason codes are **design patterns**, not built-in Spring/Jackson error codes. Map exceptions to stable codes and retain only what is needed for investigation.

### 24.3. Metrics scoped by endpoint, never raw IDs

Example:

```text
upstream_contract_validation_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}",
  rule="TOTAL_MISMATCH",
  outcome="rejected"
}

upstream_decoding_failure_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}",
  reason="MALFORMED_JSON"
}

upstream_isolation_failure_total{
  provider="orders-partner",
  endpoint="GET /v1/orders/{id}"
}
```

Never put `orderId`, `tenantId`, raw `sku`, access tokens, JSON bodies, or user-data exception messages into metric labels. They explode cardinality and leak PII.

### 24.4. Quarantining corrupted data

When ingestion workflows support partial processing, store a quarantine record:

```json
{
  "providerAlias": "orders-partner",
  "operation": "order.read",
  "schemaVersion": "v1",
  "validationRule": "TOTAL_MISMATCH",
  "receivedAt": "2026-12-11T03:10:00Z",
  "correlationRef": "safe-correlation-token",
  "payloadDigest": "sha256:example-redacted-digest",
  "status": "AWAITING_RECONCILIATION"
}
```

Raw payloads **do not have to be stored by default**. When retention is needed for forensics:

- Encrypt, apply role-based access control, and enforce retention TTLs.
- Redact/minimize PII and secrets per legal/corporate policy.
- Never allow other business apps to read quarantine tables as valid data.
- Maintain a versioned, audited replay workflow after updating schemas/validators.
- Guarantee idempotency so reviewed records never trigger duplicate side effects.

### 24.5. Quarantine and dead-letter queues do not replace validation

Messages in dead-letter queues can still be malicious, cross-tenant, or oversized. Replays must pass through the **same or updated validation boundary**, never straight into business handlers as trusted data.

### 24.6. Canarying provider version changes

For a v2 adapter:

1. Parse/validate permitted staging sample traffic.
2. Shadow-validate v1/v2 on privacy-compliant data (zero double side effects).
3. Compare violation rates across fields and versions.
4. Enable v2 for a small percentage of requests or a test tenant.
5. Watch mismatches, HTTP errors, latency, memory, and retry counts.
6. Roll back the adapter on regressions; if corrupted data was persisted, perform data remediation rather than merely reverting code.

### 24.7. When upstream numbers look valid yet anomalous

Valid schemas and consistent totals still miss:

```text
Typical order total: 20–200 USD
Sudden valid-looking total: 2,000,000 USD
```

This may represent fraud, an unusual bulk order, or a provider bug. An **anomaly detector** or business threshold can flag it for review, yet should not silently override hard rules if business allows exceptions. Distinguish hard invalid invariants from statistical anomalies.

## 25. Checklist for Validating Data After Decoding

### Protocol and transport

- [ ] Check status codes per endpoint contract before deserializing success DTOs.
- [ ] Verify `Content-Type`/media type and version belong to an approved set.
- [ ] Bound actual received bytes rather than trusting `Content-Length`.
- [ ] Enforce parser limits for nesting depth, string length, number length, array size, or resource budgets.
- [ ] Inspect compressed responses and decompression/resource limits.
- [ ] Never follow cross-origin redirects carrying credentials or untrusted URLs.
- [ ] Enforce HTTPS/TLS verification and service-specific token audiences/scopes.
- [ ] Close response streams/bodies and release connections and `DataBuffer`s on success/error/cancel.
- [ ] Configure connect, response, body, and overall deadlines with distinct error mapping.

### Data structure

- [ ] Parse JSON with a trusted, patched library/config; never enable unsafe polymorphic default typing.
- [ ] Write tests for missing required fields, null, blank, and wrong types.
- [ ] Never mask missing booleans/ints with primitive defaults when fields are required.
- [ ] Align numeric/string coercions with contract; never silently truncate decimals.
- [ ] Define duplicate JSON key rules, preferring rejection for sensitive fields.
- [ ] Handle extra unknown fields per compatibility policy, never ignoring unconditionally.
- [ ] Validate list/map cardinality and nested object constraints.
- [ ] Never decode error payloads into success DTOs for business use.
- [ ] Verify supported contract version, media type, or field discriminators.

### Bean Validation and domain semantics

- [ ] Explicitly call Jakarta `Validator.validate` on external response DTOs at the trust boundary.
- [ ] Cascade validation to nested DTOs and list elements via `@Valid`.
- [ ] Define field ranges, lengths, precision/scale, and regexes per provider contract.
- [ ] Explicitly verify currency codes, minor units, and rounding rules.
- [ ] Verify cross-field totals/subtotals/discounts/taxes per contract using `BigDecimal`.
- [ ] Enforce offset/zone semantics on timestamps; never assume UTC for local wall time.
- [ ] Handle unknown enum statuses fail-safely; never map to broad-privilege states.
- [ ] Match order ID, tenant ID, and expected resources against the authenticated request context.
- [ ] Enforce duplicate SKU/record and pagination invariants per contract.
- [ ] Convert validated DTOs into invariant-enforcing domain values; never pass raw external DTOs into business layers.

### Errors and retries

- [ ] Classify invalid 200 bodies separately from HTTP 429/503, transport failures, and caller cancellations.
- [ ] Never blindly retry tenant mismatches, invalid currencies, total mismatches, or unknown statuses.
- [ ] If retrying transient GET parse failures, keep a narrow policy with attempt/deadline/quota caps.
- [ ] Never turn invalid data into `null`/0/empty lists and report success.
- [ ] Never fall back to caches shared across principals/tenants when validation fails.
- [ ] Return safe error responses to callers (no raw provider payloads or PII).
- [ ] Under partial ingestion, mark job status `PARTIAL`/`QUARANTINED`, never `COMPLETED`.

### Testing and operations

- [ ] Unit tests covering valid, null/missing, negative, oversized, duplicate, and new enum inputs.
- [ ] Tests for cross-field arithmetic, currency minor units, and timestamp edge cases.
- [ ] Tests proving cross-tenant order responses trigger zero side effects.
- [ ] HTTP integration tests: 200 valid, 200 malformed, wrong content type, 204/4xx/429/5xx.
- [ ] JDK HttpClient, RestClient, and WebClient adapters each enforce validation boundaries.
- [ ] Reactive tests verifying invalid DTOs emit error signals rather than `TrustedOrder`.
- [ ] Contract/consumer-driven tests catching breaking schema and semantic changes.
- [ ] Low-cardinality metrics for decode, constraint, semantic, and isolation failures.
- [ ] Quarantine/replay backed by encryption, retention, authorization, and audits.
- [ ] Versioned adapters supported by canary, rollback, and data remediation plans.

## 26. Common Anti-Patterns and Fixes

### 26.1. Calling `body(MyDto.class)` and treating the result as valid

**Wrong:** Successful deserialization means every field satisfies the business contract.  
**Fix:** Explicitly invoke `Validator.validate`, cross-field checks, and map to a trusted domain value.

### 26.2. Using primitives in DTOs for required/nullable fields

**Wrong:** Absent `boolean paid` becomes `false` and is treated as provider truth.  
**Fix:** Use `Boolean` + `@NotNull`/strict creator properties; inspect missing vs. null when contracted.

### 26.3. Treating valid JSON as valid business data

**Wrong:** `{"total": -1000}` parses cleanly; HTTP 200 means business success.  
**Fix:** Validate ranges, money, currency, and totals before processing.

### 26.4. Using `double` for monetary checks

**Wrong:** Computing amounts in binary floating point and comparing with `==`.  
**Fix:** Use `BigDecimal`, currency scale, explicit rounding policy, and `compareTo`.

### 26.5. Silent rounding to "fix" provider data

**Wrong:** Coercing `USD 19.999` to `20.00` without contract permission.  
**Fix:** Reject data with excess non-zero fractional digits or apply a contract-specified rounding algorithm.

### 26.6. Substituting defaults for missing fields

**Wrong:** Replacing `lines=null` with an empty list and computing order total as 0.  
**Fix:** Distinguish missing/empty per contract; fail or quarantine required fields.

### 26.7. Mapping unknown enums to success states

**Wrong:** Defaulting any unrecognized status to `PAID`/`APPROVED`.  
**Fix:** Fail safe or use a typed `UNKNOWN` that blocks dangerous side effects.

### 26.8. Validating against `tenantId` inside the response rather than the request context

**Wrong:** Trusting `tenant-B` returned by the provider during a `tenant-A` request.  
**Fix:** Compare against authenticated identity and raise an isolation failure.

### 26.9. Unbounded body reads with `ofString()`

**Wrong:** Letting any `200` load hundreds of megabytes of JSON into the heap.  
**Fix:** Enforce byte caps, codec `maxInMemorySize`, parser constraints, and bounded streaming.

### 26.10. Catching all exceptions and returning an empty list

**Wrong:** An invalid page terminates pagination cleanly.  
**Fix:** Propagate typed errors; checkpoint valid data and mark `PARTIAL`/`FAILED`.

### 26.11. Ignoring all unknown fields in the name of "forward compatibility"

**Wrong:** Provider adds `taxIncluded`, altering total math, while the client ignores it and miscalculates money.  
**Fix:** Per-field/version compatibility policies, contract diffs, and semantic tests.

### 26.12. Failing unnecessarily on every unknown optional field

**Wrong:** Provider adds harmless optional metadata and old consumers break due to global strict unknown-property checks.  
**Fix:** Enforce strictness where schemas demand it; maintain versioned adapters and drift alerts.

### 26.13. Expecting `@Valid` to trigger automatically on outbound DTOs

**Wrong:** Assuming annotations on a record cause `RestClient.body(...)` or `WebClient.bodyToMono(...)` to validate automatically.  
**Fix:** Call `Validator.validate` at the boundary or prove via tests that method-validation interception actually fires.

### 26.14. Passing raw external DTOs across the application

**Wrong:** Business handlers call `dto.total()` or `dto.status()` directly, bypassing validation.  
**Fix:** Adapters expose only `TrustedOrder`/validated values; keep external types inside integration packages.

### 26.15. Validating after persisting or publishing

**Wrong:** Writing to the database or emitting events before running validation.  
**Fix:** Decode → validate → trusted mapping → side effects; use transactional outboxes/idempotent sinks where needed.

### 26.16. Using a cache key without tenant partitioning

**Wrong:** A validated response for `tenant-A` is served from cache to `tenant-B` because the key is just `orderId`.  
**Fix:** Never share sensitive caches across tenants; partition by identity/tenant/scope and follow HTTP caching semantics.

### 26.17. Retrying invalid 200 responses infinitely

**Wrong:** Validation failure triggers immediate HTTP retries with no attempt or deadline caps.  
**Fix:** Do not retry contract failures by default; investigate root cause, and keep any transient GET retry policy bounded.

### 26.18. Logging raw rejected values

**Wrong:** Logging `ConstraintViolation.getInvalidValue()` containing emails, tenant IDs, tokens, or payloads.  
**Fix:** Log safe rule codes, sanitized property paths, redacted correlation IDs, and use access-controlled incident storage.

### 26.19. Treating ETags or cursors as proof of authorization

**Wrong:** Assuming a valid ETag means the user is authorized, or following arbitrary `nextCursor` URLs blindly.  
**Fix:** Enforce independent authorization, URI allowlists, and validated contexts; validators verify representations, not callers.

### 26.20. Conflating data/status mismatches with transport failures

**Wrong:** Counting wrong currency/tenant data alongside connect timeouts, distorting retries and circuit breakers.  
**Fix:** Classify `TRANSPORT`, `HTTP_STATUS`, `DECODING`, `CONTRACT`, `ISOLATION`, and `CANCELLED` separately.

## 27. Scenario Exercises and Guided Answers

### A — HTTP 200, JSON parses cleanly, yet amount is negative

The provider returns `{"total": -100}`. The mapper decodes `BigDecimal`, yet the system forbids negative order totals.

**Guidance:** `@DecimalMin("0")` and semantic validators must reject before persistence or payment. Never treat HTTP 200 or parse success as domain validity. Never repair to 0.

### B — Response belongs to another tenant

Authenticated `tenant-A` requests an order; the provider returns the matching `orderId` with `tenantId=tenant-B`.

**Guidance:** Cross-tenant isolation failure—reject, do not cache, do not log body; alert and investigate as a security incident. Compare against the authenticated context, never trusting the JSON's `tenantId` for authorization.

### C — Jackson skips a missing `quantity` field

The DTO declares `int quantity`. The provider omits the field, the decoder produces `quantity=0`, and an upper layer interprets 0 as "out of stock".

**Guidance:** Use `Integer` + `@NotNull`/`@Min(1)` or strict creator-property config; test missing/null so contract violations are never masked.

### D — Currency switches from USD to JPY

The provider sends `currency=JPY` with `total=20.50`; a three-letter regex passes.

**Guidance:** Verify ISO currency codes, currency minor units, and rounding rules. JPY normally has zero fractional digits; reject unless the contract explicitly permits fractional JPY.

### E — Order total is wrong even though every number is individually valid

`subtotal=19.90, discount=0, tax=1.99, total=50`. Every field is non-negative.

**Guidance:** Field-level Bean Validation is insufficient; enforce cross-field `subtotal - discount + tax == total` using `BigDecimal` when specified by contract.

### F — A new status enum value appears

API v2 adds `ON_HOLD`, whereas consumer v1 knows only `NEW`/`PAID`/`CANCELLED`.

**Guidance:** Never map `ON_HOLD` to `PAID`. Fail safe, alert on breaking semantic change, deploy versioned adapters and transition rules; use `UNKNOWN` only in flows without dangerous side effects.

### G — HTTP 200 returns HTML instead of JSON

An SSO proxy returns an HTML login page with HTTP 200; the body decoder reports a parse error.

**Guidance:** Inspect status, `Content-Type`, redirect history, and auth/proxy routing prior to parsing; classify as wrong media type/unauthorized routing. Never disable TLS or redirect guards to "make it work".

### H — Provider adds an optional metadata field

The API adds `"displayColor":"blue"` to catalog responses while the consumer uses only SKU and name.

**Guidance:** If the contract permits additive optional fields, ignore in a controlled manner and track schema drift. Do not turn every additive field into an outage; stay strict on required and security-critical fields.

### I — Provider changes semantics without changing schema

`total` remains a JSON number, yet shifts from "tax-inclusive" to "pre-tax".

**Guidance:** OpenAPI diffs may miss this. Rely on consumer-driven semantic contract tests, versioned adapters/explicit policies, and business reconciliation rather than checking JSON types alone.

### J — Two `tenantId` keys in the same JSON

Payload contains `tenantId=tenant-A` followed by `tenantId=tenant-B`; one parser reads first, another reads last.

**Guidance:** Enable duplicate-property detection on sensitive JSON and reject ambiguous inputs. Never rely on "last wins".

### K — HTTP 200 with empty body in WebClient

`bodyToMono(ExternalOrderDto.class)` emits `Mono.empty()`. A caller uses `switchIfEmpty` to report "order not found".

**Guidance:** When `200` requires an order body, this is a contract failure. Use `switchIfEmpty(Mono.error(...))` at the boundary; reserve `404` for not-found if specified by the API.

### L — 304 without a matching cached entry

The HTTP client sends `If-None-Match`, origin returns `304`, yet the local cache body was evicted.

**Guidance:** `304` carries no new representation; never fabricate an empty DTO. Follow HTTP caching semantics, issue an unconditional GET if needed, and preserve authorization/tenant partitioning.

### M — `createdAt` lacks a time zone

The provider sends `"2026-12-11T03:05:00"` with no `Z` or offset. The client assumes UTC while the provider used local business time.

**Guidance:** Never guess time zones; clarify the contract and select `Instant`/`OffsetDateTime`/`LocalDateTime` appropriately. Test zone/DST boundaries and avoid lossy conversions.

### N — Page 18 has malformed JSON

A job committed 17 pages. Page 18 returns JSON missing `nextCursor` despite `hasMore=true`.

**Guidance:** Emit a typed page contract failure, mark the job `PARTIAL`, and keep the checkpoint prior to the failed page; never mark `COMPLETED` or treat page 18 as empty. Resume/reconcile per provider policy.

### O — WebClient validation on the event loop spikes CPU

A response contains 500,000 records; `map(boundary::accept)` runs summations and heavy regexes on the Reactor Netty event loop.

**Guidance:** Enforce record and body byte limits and switch to streaming/batching; offload blocking or CPU-heavy validation to bounded schedulers/workers with backpressure. Never offload unboundedly or call `block()` on the event loop.

### P — SDK logs raw rejected values on failure

A Hibernate Validator violation hits `customer.email`, and the logger records `getInvalidValue()` along with the raw body.

**Guidance:** Log safe rule codes, sanitized property paths, and provider aliases; use redaction, auditing, and retention for encrypted incident evidence. Never use raw field values as metric tags.

### Q — Data contains strings resembling SQL injection

An external response carries `"customerName": "O'Reilly"`. A developer wants to strip all single quotes to prevent injection.

**Guidance:** Validate per domain contract (length, type, business rules), use parameterized SQL queries, and apply context-appropriate output encoding for HTML. Arbitrarily stripping characters corrupts valid data; never substitute "strip strings" for parameterized queries.

### R — Amount `0.1 + 0.2` loses precision

A service uses `double` for discounts and totals, and an equality check against `0.3` fails.

**Guidance:** Use `BigDecimal` from decimal text/JSON numbers, currency scale, `compareTo`, and contract-defined rounding. Never construct `BigDecimal` directly from binary float arithmetic results when exact decimals are required.

### S — API returns a next-page URL pointing to a metadata service

A response's `next` field contains an absolute URL into a private network. A WebClient calls the URI verbatim and forwards tokens.

**Guidance:** SSRF and credential forwarding. Use opaque cursors against a fixed base URI or validate every destination/hop, TLS, proxies, and network egress. Never trust URLs inside JSON merely because the body passed field validation.

### T — Corrupted data already persisted during an incident

A release bypassed the tenant check for 10 minutes; several orders were saved and invoiced.

**Guidance:** Rolling back code is not enough. Halt downstream side effects, locate affected records via audits/correlation IDs, quarantine/reconcile and remediate data, assess the security incident, add regression tests, and tighten rollout controls.

## 28. Flowchart for Processing Any Response

```mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Transport/status matches contract?"}
    B -- "No" --> X["Map HTTP/transport failure"]
    B -- "Yes" --> C{"Media type & body size valid?"}
    C -- "No" --> Y["Reject: resource/media violation"]
    C -- "Yes" --> D{"Parse/deserialize succeeded?"}
    D -- "No" --> Z["Reject: decoding failure"]
    D -- "Yes" --> E{"Required fields, types, ranges?"}
    E -- "No" --> F["Reject: structural violation"]
    E -- "Yes" --> G{"Cross-field semantic invariants?"}
    G -- "No" --> H["Reject: contract inconsistency"]
    G -- "Yes" --> I{"Expected tenant, order ID, identity?"}
    I -- "No" --> J["Reject + isolation incident"]
    I -- "Yes" --> K["Map to TrustedDomainValue"]
    K --> L{"Business authorization/state valid?"}
    L -- "No" --> M["Domain rejection"]
    L -- "Yes" --> N["Safe persist/publish/compute"]
```

**Important:** Every arrow flowing to `Reject` must produce **zero** side effects, return typed errors, and emit safe observations. When partial-record ingestion is allowed, isolate a dedicated path with quarantine/partial statuses rather than shortcutting invalid records into `TrustedDomainValue`.

## 29. Capstone Lab: Building an "Order Response Boundary"

### Requirements

A Java/Spring service currently does:

```text
GET /v1/orders/{orderId}
   -> .body(ExternalOrderDto.class)
   -> database.save(dto)
   -> eventBus.publish("ORDER_READY", dto)
```

Improve it through these steps:

1. **Define the response contract:** status/media types, required fields, numeric formats, currency units, enum values, timestamps, and size limits.
2. **Create external DTOs:** declare Bean Validation; use nullable wrapper types for required decoded fields; cascade nested checks with `@Valid`.
3. **Create a strict decoder profile:** bound JSON size/depth, enable duplicate key detection, tighten numeric coercion, and register `JavaTimeModule`.
4. **Implement semantic validators:** subtotal/discount/tax/total, status, currency, duplicate lines, and timestamps.
5. **Verify identity:** check expected order ID and authenticated tenant ID independently of response fields.
6. **Create the domain model:** immutable `TrustedOrder`, never exposing external DTOs.
7. **Implement adapters:** one JDK HttpClient or RestClient implementation, and one WebClient implementation if reactive.
8. **Classify errors:** transport, status, decoding, contract, isolation, and cancellation, each with its own retry policy.
9. **Write tests:** 200 valid, 200 malformed, wrong media type, missing/null, negative quantity, money mismatch, wrong tenant, new enum, and oversized body.
10. **Guard side effects:** persist and publish only after the validation pipeline passes, with proper idempotency/transactions.
11. **Observability:** low-cardinality rule-code metrics, alerts, and TTL-governed quarantine with correlation.
12. **Rollout:** contract tests, v1/v2 canarying, and a data remediation plan.

### Acceptance criteria

| Criterion | Evidence |
| --- | --- |
| HTTP success cannot bypass validation | Mock server returns invalid 200; gateway throws typed exception |
| External DTOs never used directly | Business APIs accept `TrustedOrder`, not `ExternalOrderDto` |
| Bean Validation runs | Tests covering missing, blank, null, quantity ≤ 0 |
| Semantic checks active | Tests for total mismatch, discount > subtotal, invalid scale |
| Tenant isolation enforced | Tenant-B responses produce zero domain values or side effects for tenant-A |
| Parser hardened | Duplicate keys, wrong types, and oversized bodies blocked |
| WebClient reactive safety | Invalid DTOs emit error signals; event loop never blocked |
| Conditional retries | Invalid 200s never auto-retry infinitely; 429/503 follow policy |
| Safe observability | Logs record rule codes/property paths without raw credentials or PII |
| Contract evolution | Unknown optional fields and breaking statuses tested differently |

## 30. Conclusion

**An HTTP response is not trustworthy simply because it passed TLS, returned 200, or deserialized into JSON.** Deserialization establishes a **typed Java object**, not a **verified business fact**. To keep Java/Spring HTTP clients safe and maintainable, enforce a clear trust boundary:

```text
HTTP status/headers/bytes
    -> Bounded parser
    -> External DTO
    -> Structural validation
    -> Semantic & cross-field validation
    -> Expected tenant/resource identity
    -> Trusted domain value
    -> Authorized business operation
```

Money fields must use accurate decimals and currency rules; timestamps require explicit temporal semantics; new enums must fail safe; cross-tenant responses must be blocked as security violations; broken pagination pages must never masquerade as empty pages. Jakarta Bean Validation validates DTO constraints **only when invoked rather than automatically on `body(...)`**; domain validators and mapping layers must be called deliberately.

Finally, **never repair corrupted data with defaults, never retry blindly, and never trigger side effects prior to validation**. Verify with JUnit/StepVerifier, mock HTTP responses, contract compatibility tests, and contract-violation metrics, separating transport, HTTP status, decoding, semantic validation, and authorization failures. The essence of validating decoded data before business use is ensuring external data **cannot drive internal decisions until all verified conditions hold**.
