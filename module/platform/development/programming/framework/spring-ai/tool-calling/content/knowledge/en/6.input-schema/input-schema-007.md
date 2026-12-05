# Describing Units, Timezones, Time Formats, and Resource Identifiers

A tool's input schema needs to help the model understand the exact meaning of every value. A numeric parameter might be meters, kilometers, seconds, or a monetary amount; a time string might be a calendar date, local clock time, or an absolute instant; an identifier string might be an asset code, customer code, or conversation ID. If descriptions only say "value", "time", or "ID", the model can produce inputs that have the right data type but the wrong meaning.

In Spring AI, `@Tool` describes a capability provided by the application and `@ToolParam` describes its parameters. The `description` content is part of the contract the model uses to generate arguments. The schema can describe types, formats, and certain bounds, while the application must still verify units, convert timestamps, validate identifiers, and enforce permissions before calling the business service.

## 1. Parameter Descriptions as Semantic Contracts

A good schema answers four questions:

1. **What does the value represent?** For example, a device ID, start timestamp, or total energy consumption.
2. **Which unit or format does it use?** For example, `kWh`, `VND`, ISO-8601 with offset, or a system-issued asset ID.
3. **What are the valid bounds?** For example, a positive number, a maximum time window of 31 days, or one of the supported unit codes.
4. **How does the application interpret the value?** For example, converting to UTC before querying, normalizing units before aggregating, or verifying resource access permissions.

Vague description:

```java
@ToolParam(description = "Start time")
String from;
```

Description with a clearer contract:

```java
@ToolParam(
        description = "Query start instant in ISO-8601 format, UTC offset required, e.g. 2026-11-27T08:00:00+07:00. The query range starts at this instant and excludes the end instant.")
String from;
```

Descriptions should be concise, direct, and consistent with how the code processes them. If the schema says `kWh` while the service treats the value as `Wh`, or the description says time with offset while the code treats it as UTC, the contract is already broken even if the JSON passes validation.

## 2. Measurement Units and Numeric Precision

Never leave a measurement standalone without a unit. A value like `12.5` could mean 12.5 meters, kilometers, degrees Celsius, or kilowatt-hours. There are two common ways to represent units.

**First approach: fix the unit in the parameter description.** This fits when a tool only supports a single unit:

```java
@ToolParam(description = "Distance in meters (m), non-negative number")
BigDecimal distanceMeters;
```

**Second approach: pass value and unit separately.** This fits when the caller may select from multiple units:

```json
{
  "distance": 2.5,
  "unit": "km"
}
```

The application must verify that `unit` belongs to the supported set, then convert to a canonical unit before performing calculations. Never rely on guessing from variable names or user language.

| Quantity | Example Units | Design Notes |
| --- | --- | --- |
| Distance | `m`, `km`, `mi` | Specify input and output units clearly; do not mix metric and imperial systems |
| Mass | `g`, `kg`, `lb` | Specify whether negative values are accepted |
| Temperature | `C`, `F`, `K` | Convert using temperature formulas, not a simple scalar multiplier |
| Energy | `Wh`, `kWh`, `J` | Clarify whether the quantity is energy or power |
| Duration | `ms`, `s`, `min`, `h` | Distinguish duration from calendar timestamps |
| Currency | `VND`, `USD`, `EUR` | Send currency code separately; define rounding rules and decimal places |

For monetary values, use `BigDecimal` in Java instead of `float` or `double` to avoid binary floating-point errors in decimal arithmetic. Pass currency codes following ISO 4217 or an application-supported code set. Do not assume all currencies have two decimal places; scale and rounding rules must depend on the currency and business logic. For example, `100000` is ambiguous unless you know whether it is VND or USD.

For measurement computations, pick an internal canonical unit, convert at input/output boundaries, and round only at the step specified by business rules. Rounding before summing or comparing can produce noticeable drift across many records.

A unit description should also state bounds:

```java
@ToolParam(
        description = "Energy threshold in kWh, must be greater than or equal to 0 and not exceed 100000")
BigDecimal minimumEnergyKwh;
```

Bounds in the description help the model generate sensible values; code must still validate `null`, numeric bounds, scale, magnitude, and business rules. For units with multiple spellings, use canonical codes such as `kWh` instead of allowing arbitrary variants like `kilowatt`, `KW hours`, or `units`.

## 3. Time Formats: Dates, Local Times, and Absolute Instants

Different time types answer different questions. Before choosing a Java type or JSON format, determine whether business logic needs a calendar date, wall-clock time, or a unique point on the timeline.

| Requirement | Example | Typically Suitable Java Type |
| --- | --- | --- |
| A calendar date without time | Birth date, holiday | `LocalDate` |
| Wall-clock time without timezone | Opening hour 09:00 | `LocalTime` |
| Local date and time requiring a separate timezone | 09:00 appointment in HCMC | `LocalDateTime` paired with `ZoneId` |
| An absolute instant | Event occurred, record creation timestamp | `Instant` |
| Date-time with UTC offset | `2026-11-27T08:00:00+07:00` | `OffsetDateTime` |

### ISO-8601 for Instants with Offsets

When a tool needs to query a point in time, require an ISO-8601 string with an offset, for example:

```text
2026-11-27T08:00:00+07:00
2026-11-27T01:00:00Z
```

Both strings above represent the exact same instant. `Z` denotes a UTC offset of zero. The offset specifies the difference from UTC at that instant. Upon receiving `OffsetDateTime`, the application can convert it to `Instant` for consistent storage and querying:

```java
OffsetDateTime suppliedTime = OffsetDateTime.parse(input);
Instant queryInstant = suppliedTime.toInstant();
```

Do not tell the model to append `Z` to local clock times on its own. If a user says "8 AM in HCMC", the application needs the `Asia/Ho_Chi_Minh` zone to resolve the appropriate offset on that date. Receiving only `2026-11-27T08:00:00` without an offset or zone does not identify an absolute instant.

### Offsets Differ from Regional Timezones

`+07:00` is an offset at a specific moment. `Asia/Ho_Chi_Minh` is a regional timezone name with historical rules and transition rules over time. In regions with Daylight Saving Time (DST), the offset can differ depending on the date. Therefore:

- Use `Instant` or ISO-8601 with offset when identifying a single point in time.
- Use `ZoneId` such as `Europe/Paris` or `America/New_York` when business logic depends on local rules, such as recurring appointments or opening hours.
- Use `LocalDate` when only a calendar date is needed. Never convert a birth date or holiday to UTC, as doing so can shift the date.
- Avoid using `LocalDateTime` alone for transactions or events requiring strict chronological ordering.

When accepting local date-time alongside a zone, define how to handle times falling into a gap or overlap during DST transitions. You can reject ambiguous inputs, require the user to specify an offset, or apply a documented business rule. Never let a library silently adjust it without documenting the behavior.

## 4. Describing Time Ranges and Query Boundaries

When a tool takes `from` and `to`, clearly document both the format and how endpoints are evaluated. A common convention is the half-open interval `[from, to)`: inclusive of the start instant and exclusive of the end instant. This convention lets adjacent ranges connect without double-counting boundary records.

Example:

```text
from = 2026-11-27T00:00:00+07:00
to   = 2026-11-28T00:00:00+07:00
```

This represents one local day at UTC+07:00 under the `[from, to)` convention. When processing it, the application should:

1. Parse both values according to the published format.
2. Normalize them to a common timeline, typically `Instant`.
3. Verify `from` is earlier than `to`.
4. Cap the range duration to prevent overly large data queries.
5. Pass query predicates matching the exact inclusive/exclusive convention to the repository or database.

Never default `to` to end-of-day with milliseconds `23:59:59.999`. That can miss higher-precision timestamps. Using a half-open interval ending at the start of the next day is far cleaner.

## 5. Resource Identifiers: Which ID and in What Scope?

A parameter like `resourceId` needs to clarify what resource type it identifies, which system issued it, and in what scope it applies. Strings like `123`, `A-123`, or `customer-01` do not by themselves indicate whether they refer to an order, customer, or device.

Descriptions should specify:

- Resource kind: `assetId`, `orderId`, `documentId`, or `conversationId`.
- Issuer: internal ID issued by the business system, public code, or partner-system ID.
- Format: UUID, opaque string, prefixed code, or a published pattern.
- Scope: tenant, organization, account, or system where the ID is valid.
- How to supply it: pass the exact ID rather than substituting a display name or similar label.

Example description:

```java
@ToolParam(
        description = "Asset identifier (assetId) issued by the asset management system. Pass the exact ID from a previous lookup result; do not pass display names, list indices, or customer codes.")
String assetId;
```

If an ID is a UUID, you can document the UUID format and validate it with `UUID.fromString`. If an ID is an opaque system-issued string, do not force a UUID regex or parse internal structure out of it. Treat the ID as an opaque key with no intrinsic meaning beyond looking up the corresponding resource.

### An ID Does Not Replace Authentication and Authorization

Knowing an `orderId` does not mean the caller is allowed to read that order. An ID sent by the model is also untrusted data. The application must retrieve the principal and tenant from the authenticated security context, then enforce authorization in the service or repository:

```java
@Tool(description = "Read asset details that the current user is authorized to access")
AssetDetails getAsset(
        @ToolParam(description = "System-issued asset identifier") String assetId,
        ToolContext toolContext) {

    String principalId = (String) toolContext.getContext().get("principalId");
    String tenantId = (String) toolContext.getContext().get("tenantId");

    if (principalId == null || tenantId == null) {
        throw new AccessDeniedException("Missing authentication context");
    }

    return assetService.findForPrincipalAndTenant(assetId, principalId, tenantId);
}
```

This illustrates the responsibility boundary; the application must check data types, presence, and trustworthiness of context before using it. `ToolContext` must be populated from an authenticated session rather than taking `principalId` or `tenantId` from the prompt. The service must query with tenant and access filters rather than fetching globally by ID and filtering at the presentation layer.

If a user only provides a name such as "pump on floor 2", use a search step to return a list of candidate matching resources. When multiple matches exist, ask the user to pick the right resource; never let the model guess an ambiguous ID and invoke a state-changing tool.

## 6. Spring AI Example Combining Units, Time, and IDs

Suppose an application has a tool to read energy data for an asset over a time window. The tool takes an asset ID, two ISO-8601 timestamps with offsets, and an output unit. It converts the timestamps to `Instant`, checks the query range, validates permissions, and only then invokes the service.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;
import org.springframework.security.access.AccessDeniedException;

@Component
class EnergyTools {

    private final EnergyQueryService energyQueryService;

    EnergyTools(EnergyQueryService energyQueryService) {
        this.energyQueryService = energyQueryService;
    }

    @Tool(description = "Read total energy consumption of an asset over a time range")
    EnergySummary getEnergy(
            @ToolParam(
                    description = "System-issued asset ID; pass the exact ID, not the display name")
            String assetId,

            @ToolParam(
                    description = "Start instant in ISO-8601 with UTC offset, e.g. 2026-11-27T00:00:00+07:00")
            String from,

            @ToolParam(
                    description = "End instant in ISO-8601 with UTC offset; query range is [from, to)")
            String to,

            @ToolParam(
                    description = "Output energy unit; accepts only Wh or kWh")
            String unit,

            ToolContext toolContext) {

        if (assetId == null || assetId.isBlank()) {
            throw new IllegalArgumentException("assetId is required");
        }

        if (toolContext == null || toolContext.getContext() == null) {
            throw new AccessDeniedException("Missing authentication context");
        }
        Object principalValue = toolContext.getContext().get("principalId");
        Object tenantValue = toolContext.getContext().get("tenantId");
        if (!(principalValue instanceof String principalId) || principalId.isBlank()
                || !(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing authentication context");
        }

        Instant start = parseInstant(from, "from");
        Instant end = parseInstant(to, "to");
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("from must be earlier than to");
        }
        if (Duration.between(start, end).compareTo(Duration.ofDays(31)) > 0) {
            throw new IllegalArgumentException("Query range must not exceed 31 days");
        }

        EnergyUnit outputUnit = EnergyUnit.fromCode(unit);
        return energyQueryService.getForPrincipal(
                assetId, principalId, tenantId, start, end, outputUnit);
    }

    private Instant parseInstant(String value, String fieldName) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(fieldName + " is required");
        }
        try {
            return OffsetDateTime.parse(value).toInstant();
        }
        catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    fieldName + " must be ISO-8601 with UTC offset", ex);
        }
    }
}
```

In this example, `EnergyUnit.fromCode` must reject any value other than `Wh` and `kWh`; `EnergyQueryService` is responsible for checking asset access permissions and converting measurements accurately. The code checks context, timestamp format, chronological order, and the 31-day limit; `EnergySummary`, `EnergyUnit`, and the service are application-defined domain types.

`OffsetDateTime.parse` requires strings with an offset or `Z`. Thus, an input like `2026-11-27T08:00:00` is rejected rather than implicitly interpreted in the server's local timezone. This is the right behavior when the tool contract requires absolute instants.

## 7. Outputs Also Need Explicit Units and Formats

Not only inputs need clear descriptions. Tool outputs should preserve units and time context so the model does not misinterpret them.

Example of a structured output:

```json
{
  "assetId": "asset-8f31",
  "from": "2026-11-26T17:00:00Z",
  "to": "2026-11-27T17:00:00Z",
  "interval": "[from,to)",
  "energy": "125.450",
  "unit": "kWh"
}
```

Use a DTO with clear field names, paired with the unit and normalized timestamps. For decimals requiring exact precision, consider representing decimals as strings if the JSON/provider contract needs to avoid unintended rounding. If results are displayed in a local timezone, also include the zone name such as `Asia/Ho_Chi_Minh`, or provide both the UTC instant and the display timestamp.

Never return a bare number like `125.45` without a unit. Likewise, avoid returning only phrases like "yesterday" or "at 8 o'clock" because interpretation depends on the current date and timezone. Return absolute timestamps and let the presentation layer render natural language.

## 8. Testing Schemas and Value Interpretation

Testing must cover both the schema generated by Spring AI and the runtime processing logic. A unit test calling the method directly does not prove the model receives the right descriptions; a schema test does not prove the service checks permissions properly.

| Test Category | Cases to Include | Expected Outcome |
| --- | --- | --- |
| Units | Valid values with `Wh`, `kWh`; unsupported unit | Valid codes accepted, unsupported codes rejected |
| Precision | Multi-decimal values, boundary values | No precision loss before business rounding step |
| Time | ISO-8601 with `Z`, with offset, missing offset, invalid format | Valid instants parsed; incomplete strings rejected per contract |
| Time ranges | `from < to`, equal, `from > to`, overly long range | Valid ranges accepted; invalid or oversized ranges rejected |
| Timezones | Two strings with different offsets representing same Instant | Queries the exact same absolute instant |
| Identifiers | Existing ID, malformed, nonexistent, belonging to another tenant | Never returns out-of-scope data |
| Context | Missing principal or tenant in `ToolContext` | Rejected before calling service |
| Schema | Description includes unit, format, and interval convention | Schema generates properly and full descriptions reach the model |

Example test for timestamp conversion:

```java
@Test
void parsesEquivalentOffsetsAsSameInstant() {
    Instant first = OffsetDateTime
            .parse("2026-11-27T08:00:00+07:00")
            .toInstant();

    Instant second = OffsetDateTime
            .parse("2026-11-27T01:00:00Z")
            .toInstant();

    assertThat(first).isEqualTo(second);
}

@Test
void rejectsDateTimeWithoutOffset() {
    assertThatThrownBy(() -> OffsetDateTime.parse("2026-11-27T08:00:00"))
            .isInstanceOf(DateTimeParseException.class);
}
```

Beyond direct unit tests, inspect the callback/tool schema sent to the model: verify whether descriptions state units, formats, offsets, ID types, and bounds. If your provider enforces strict mode or custom schema rules, run contract tests against the exact provider and model used in deployment.

## 9. Workflow for Writing Unambiguous Schemas

When designing a tool, follow these steps in order:

1. Name parameters after concrete data types, such as `assetId`, `from`, `to`, `energyUnit`, rather than ambiguous short names like `id`, `start`, `end`, `unit`.
2. State the unit in the name or description; if multiple units are allowed, accept a separate unit code and validate against an allowlist.
3. Choose time types according to business semantics: `LocalDate` for calendar dates, `Instant` for absolute instants, `OffsetDateTime` for instants with offsets, or `LocalDateTime` plus `ZoneId` for local clock times.
4. Specify formats, offsets, timezones, precision, and range boundaries.
5. Document the issuer and scope of IDs; never treat an ID as proof of authorization.
6. Retrieve principal and tenant from application-provided authentication context, then enforce authorization in the service.
7. Validate and normalize inputs at runtime; never rely solely on descriptions or schemas.
8. Test valid values, bad formats, invalid units, time boundaries, and unauthorized resource access.

A clear schema helps the model generate semantically accurate arguments, while the application remains responsible for ensuring values are valid and the caller is authorized. For units, timestamps, and resource identifiers, clear descriptions paired with server-side validation are essential for consistent and safe tool calling.
