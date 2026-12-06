# Converting Strings to Numbers, Enums, and Domain Value Objects in Spring Web Flow

> **Chapter:** Conversion and Formatting  
> **Objective:** Understand how string data from HTTP forms is converted into Java types in Spring Web Flow (SWF); design conversion rules for numbers, enums, and value objects; distinguish conversion, formatting, validation, and business checks; and handle errors so multi-step flows proceed safely.

## 1. The Problem: HTTP Sends Strings, Business Logic Needs Types

A consultation booking flow consists of the following steps:

1. **chooseService**: choose a consultation package.
2. **chooseSlot**: enter the number of attendees and pick a time slot.
3. **review**: review the cost, appointment, and confirm.
4. **reserve**: the service saves the booking and completes the flow.

The browser submits values such as:

~~~http
POST /booking?execution=e1s2 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=next&tier=PRO&attendees=3&deposit=150000.00&slotId=550e8400-e29b-41d4-a716-446655440000
~~~

Every value in the URL-encoded form begins as a **character string**. In Java code, however, the application wants:

- `attendees` as an `Integer`, to compare against the maximum attendee limit.
- `deposit` as a `BigDecimal`, to avoid binary floating-point rounding errors.
- `tier` as an `enum` accepting only valid tier codes.
- `slotId` as a **value object** representing a time slot identifier instead of an arbitrary string.

**Conversion** transforms a string representation into an object type. **Formatting** defines how a value is parsed from or rendered in a format, typically depending on language and region. **Validation** checks whether the value satisfies constraints. **Business authorization/checks** decide whether the operation is permitted and whether the resource is still valid at the time of use.

~~~mermaid
flowchart LR
    A["HTTP form: strings"] --> B["Bind allowed properties"]
    B --> C["Conversion / Parsing"]
    C --> D["Validation"]
    D --> E["Flow transition"]
    E --> F["Service: business checks"]
    F --> G[("Transaction / Database")]
    C -->|"Format error"| H["Stay in view-state, report field error"]
    D -->|"Invalid value"| H
~~~

Do not lump everything into one `try/catch` block in the final action: each check has a distinct responsibility and response.

## 2. Placing Conversion in the Spring Web Flow Lifecycle

Spring Web Flow uses a **flow definition** to describe `view-state`, `event`, and `transition` elements; a **flow execution** holds the state of a single run across multiple HTTP requests. When a user submits a form on a `view-state` with a `model`, the framework can perform:

1. Retrieve the request along with the execution key and current event.
2. Identify the active view-state in the flow execution.
3. **Bind** allowed fields from the request onto the model.
4. **Convert** values to the target property types.
5. **Validate** the bound data according to the state's configuration.
6. If data is valid, execute the transition matching the event.
7. If binding/conversion/validation fails, typically re-render the view-state with error messages.

Because the flow manages multiple steps, a model converted in an earlier step can be retained in **flowScope** and reused in a later step.

For instance, when a user enters `attendees=3` at `chooseSlot` and moves to `review`, the target view can read the integer `3` from the same draft without re-parsing an old string. However, if the user edits information at an earlier step, binding and validation must run again.

### 2.1. Conversion Is Not a Transition

A conversion failure like `attendees="three"` is not a `slotUnavailable` event. It is an error in the submitted form data. When conversion fails, respond at the field level, preserve valid navigation paths, and let the user fix the input.

Conversely, if `attendees=3` is type-valid but the consultation tier permits at most two people, that is **validation or a business rule**, depending on where sufficient data is available to decide.

## 3. Four Layers to Distinguish When Designing Forms

| Layer | Core question | Example | On failure |
| --- | --- | --- | --- |
| **Binding** | Is the request allowed to write this property? | Bind only `tier`, `attendees`, `slotId` | Ignore or report invalid field per configuration |
| **Conversion / Parsing** | Can the string represent the target Java type? | `"3"` → `Integer(3)` | Conversion error |
| **Formatting** | Which locale governs reading/displaying the string? | `"1.234,50"` in Vietnamese | Formatting/locale error if unrecognized |
| **Validation** | Does the typed value satisfy constraints? | `attendees >= 1` | Input error or form rule violation |
| **Business check** | Is the data still eligible to be applied? | Slot still available, user authorized to book | Business outcome from service |

Formatting and conversion can live together inside the converter/formatter subsystem, yet from a design perspective you should clearly separate **representation** from **validity conditions**.

For example, the string `"0"` successfully converts to `Integer`, yet zero attendees may be invalid. The string `"VIP"` matching no tier is an input code error; an existing `PRO` tier that is discontinued is a business unavailability outcome.

## 4. Declaring the Model and Bindable Fields on a view-state

Suppose the application has `BookingDraft` as the model spanning multiple states:

~~~java
import java.math.BigDecimal;

public class BookingDraft {
    private Integer attendees;
    private BigDecimal deposit;
    private ServiceTier tier;
    private SlotId slotId;

    public Integer getAttendees() { return attendees; }
    public void setAttendees(Integer attendees) { this.attendees = attendees; }

    public BigDecimal getDeposit() { return deposit; }
    public void setDeposit(BigDecimal deposit) { this.deposit = deposit; }

    public ServiceTier getTier() { return tier; }
    public void setTier(ServiceTier tier) { this.tier = tier; }

    public SlotId getSlotId() { return slotId; }
    public void setSlotId(SlotId slotId) { this.slotId = slotId; }
}
~~~

This is an illustrative DTO. An XML flow definition can declare the model and view-states as follows:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="chooseService"
                view="booking/service"
                model="booking">
        <binder>
            <binding property="tier" required="true"/>
        </binder>
        <transition on="next" to="chooseSlot"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="chooseSlot"
                view="booking/slot"
                model="booking">
        <binder>
            <binding property="attendees" required="true"/>
            <binding property="deposit" required="true"/>
            <binding property="slotId" required="true"/>
        </binder>
        <transition on="back" to="chooseService" bind="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="reserve" bind="false"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.reserve(booking)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

**Important:** The XML illustrates binding and transition placement; custom converters for `ServiceTier` and `SlotId` must be registered with **Web Flow's actual conversion mechanism**. Merely declaring enum/value-object property types does not guarantee arbitrary strings will convert properly.

### 4.1. Why Use an Explicit Binder?

The `<binder>` block defines which properties each step is allowed to update. For example, at `chooseSlot`, requests should not be able to modify internal properties such as `approved`, `price`, or `ownerId` if they exist on the model.

This reduces the risk of **mass assignment**; however, the service must still independently verify authorization and trusted values. Any data arriving from a form can be tampered with on the client side.

## 5. Converting Strings to Integers

Attendee counts, retry counts, and sequence numbers commonly use `int`, `Integer`, or `long`. Basic converters can parse strings like `"3"`. The following values require special attention:

| Request value | Type conversion | Next concern |
| --- | --- | --- |
| `"3"` | Converts to integer 3 | Check attendee upper limit |
| `"0"` | Converts to integer 0 | May be invalid by business rules |
| `"-2"` | Converts to integer -2 | Requires minimum constraint |
| `"abc"` | Cannot convert to integer | Field conversion error |
| `"3.5"` | Not an integer under standard rules | Conversion error |
| Empty string | May become null or error depending on converter/config | Check required and null handling |
| Number exceeding `Integer` bounds | Type overflow | Conversion error, must not truncate |

Using wrapper `Integer` instead of primitive `int` lets you distinguish **not entered/null** from **entered 0**. That produces accurate error messages:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public class BookingDraftValidator {
    public void validateChooseSlot(
            BookingDraft booking, ValidationContext context) {

        Integer attendees = booking.getAttendees();
        if (attendees == null || attendees < 1 || attendees > 8) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("attendees")
                            .code("booking.attendees.range")
                            .defaultText("Attendees must be between 1 and 8.")
                            .build());
        }
    }
}
~~~

This is an **example of post-conversion validation**, assuming the validator is properly wired to Web Flow. For `"abc"`, the binding system already records a type conversion error; avoid adding a misleading “must be between 1 and 8” message when no numeric value exists yet.

### 5.1. Empty Strings, Null, and Default Values

Do not use `0` as a default to mask missing user input. If a field is required, configure `required="true"` and/or appropriate validation, while keeping clear feedback so the user knows what must be filled in.

Avoid silently turning `"-1"` into 1, `"3.9"` into 3, or unparseable strings into 0. Doing so turns invalid input into fake valid data.

## 6. Converting Strings to Decimals with BigDecimal

Deposits, prices, or rates requiring decimal precision should use `BigDecimal`. Never handle money by converting a string to `double` and passing it into `new BigDecimal(double)`, because binary floating-point numbers cannot represent decimals accurately.

~~~java
import java.math.BigDecimal;

BigDecimal good = new BigDecimal("150000.00");
// Avoid: new BigDecimal(0.1d) when monetary precision is required.
~~~

Choosing `BigDecimal` alone does not solve everything: strings like `"1,500.50"` or `"1.500,50"` can carry different meanings depending on locale.

### 6.1. Canonical Exchange Format vs. Display Format

Two common strategies:

1. **Canonical protocol format**: the form sends `150000.50`, using a dot as the decimal separator and no thousand separators; the service receives `BigDecimal`.
2. **Locale-aware format**: the user enters `150.000,50` in a Vietnamese UI; a formatter/parser interprets the locale and produces `BigDecimal("150000.50")`.

Do not mix both strategies without explicit declaration. If the UI displays `1.234,50` while the server always parses using English rules, values will easily be misinterpreted.

### 6.2. Strict Parser for Canonical Decimal Strings

A pure Java example, independent of framework converter registration:

~~~java
import java.math.BigDecimal;

public final class DecimalInput {
    private DecimalInput() {}

    // Accepts 1..n digits, optional decimal point, and up to 2 fractional digits.
    public static BigDecimal parseCanonicalMoney(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Required amount");
        }
        String value = raw.trim();
        if (!value.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return new BigDecimal(value);
    }
}
~~~

This example accepts `"150000"` and `"150000.50"`, rejecting `"150.000,50"`, `"1e3"`, and negative inputs. It represents one **specific input contract**, not the sole standard format for all applications.

When integrating into binding, parse exceptions must be translated into a **conversion error on the deposit field**; never leak raw technical error details to the browser. Validation must still verify minimum/maximum amounts, currency units, and business rules.

### 6.3. Locale and Display Formatting

For locale-specific user input:

~~~text
vi-VN: 1.234,50  (dot may be grouping separator, comma is decimal)
en-US: 1,234.50  (comma is grouping separator, dot is decimal)
canonical: 1234.50
~~~

Conventions must be checked against the specific locale and formatter; never infer the locale merely from which characters appear in the string. When using `NumberFormat` or `DecimalFormat`:

- Fix the locale from the resolved request/application configuration.
- Enable `BigDecimal` parse mode on `DecimalFormat` when precision must be preserved.
- Require the parser to consume the **entire** string; avoid accepting a valid prefix and silently ignoring trailing text.
- Explicitly define fractional digit counts, thousand grouping, and currency units.
- Test malformed separators, whitespace, and very large numbers.

**Display formatting** is the reverse direction: taking `BigDecimal("1234.50")` and producing locale-appropriate text without altering the stored value.

## 7. Converting Strings to Enums

A package code `"PRO"` can be converted into an enum rather than kept as an unchecked string. However, you must distinguish **Java constant names** from **codes transmitted over HTTP**.

~~~java
public enum ServiceTier {
    BASIC("BSC"),
    PRO("PRO"),
    ENTERPRISE("ENT");

    private final String code;

    ServiceTier(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static ServiceTier fromCode(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Tier is required");
        }
        String code = raw.trim();
        for (ServiceTier tier : values()) {
            if (tier.code.equals(code)) {
                return tier;
            }
        }
        throw new IllegalArgumentException("Unknown tier code");
    }
}
~~~

`ServiceTier.valueOf("PRO")` matches Java constant names; `ServiceTier.fromCode("BSC")` matches a defined **public code**. These two approaches carry different contracts. If the BASIC package renames its Java constant, the HTTP code `BSC` can remain stable.

### 7.1. Avoid Overly Permissive Enum Parsing

Avoid doing this:

~~~java
// Do not default to PRO when the request sends an unknown code.
ServiceTier tier;
try {
    tier = ServiceTier.valueOf(raw.toUpperCase());
} catch (Exception ignored) {
    tier = ServiceTier.PRO;
}
~~~

That approach can turn an unrecognized code into a more expensive or higher-privilege service tier.

Make explicit decisions on:

- Should codes be case-sensitive or case-insensitive?
- Is surrounding whitespace accepted?
- Which codes are deprecated and require migration?
- Is an unknown code an input error or a reason to halt the flow?

For example, `"pro"`, `"PRO "`, and `"PLUS"` should have documented behavior. Do not automatically accept arbitrary variants if doing so erodes identifier semantics.

### 7.2. An Existing Enum Does Not Mean It Is Always Selectable

`ServiceTier.PRO` might convert cleanly yet currently be discontinued or unavailable to the user. **A converter only validates code representation**; the service must evaluate commercial policies and access permissions when executing the booking.

## 8. Converting Strings to Domain Value Objects

Not every concept should be a `String` or an enum. A **value object** can represent a time slot code with explicit invariants and make service signatures much clearer.

~~~java
import java.util.Objects;
import java.util.UUID;

public final class SlotId {
    private final UUID value;

    private SlotId(UUID value) {
        this.value = Objects.requireNonNull(value);
    }

    public static SlotId parse(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            throw new IllegalArgumentException("Slot ID is required");
        }
        try {
            return new SlotId(UUID.fromString(raw.trim()));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid slot ID", ex);
        }
    }

    public UUID getValue() { return value; }

    @Override
    public String toString() { return value.toString(); }

    @Override
    public boolean equals(Object other) {
        return other instanceof SlotId
                && value.equals(((SlotId) other).value);
    }

    @Override
    public int hashCode() { return value.hashCode(); }
}
~~~

This example uses `UUID.fromString` to parse the identifier. If the system strictly requires canonical UUID formatting, add explicit input string checks and test shortened/non-standard UUID forms depending on JDK behavior.

This value object guarantees that service-layer code works with a **well-formed identifier**; it **does not prove** that the slot exists, has not been booked by someone else, or belongs to the user.

### 8.1. Why Shouldn't Converters Query the Database?

Separate the two concerns:

~~~text
String "550e8400-e29b-41d4-a716-446655440000"
  -> SlotId.parse(...)               : representation conversion
  -> BookingService.loadSlot(slotId) : existence/permission/validity check
~~~

If a converter queries the database itself, per-field conversion becomes expensive, introduces hidden side effects, risks network exceptions, and makes testing harder. In most cases, converters should be **lightweight, deterministic, and I/O-free**, leaving lookups and policies to services.

### 8.2. Other Value Object Examples

| Value object | HTTP string | Typical domain validation |
| --- | --- | --- |
| `SlotId` | UUID | Slot exists and is bookable |
| `OrderNumber` | Order code | Order belongs to user and is still processable |
| `Percentage` | `"12.5"` | Value falls within valid range |
| `Quantity` | `"3"` | Positive quantity, within limit |
| `CurrencyCode` | `"VND"` | Currency supported by the system |

These types should have clear construction rules, consistent value equality, and a defined string serialization contract.

## 9. Spring Converters and Integrating with Spring Web Flow

The Spring ecosystem has multiple conversion/formatting mechanisms. A **Spring Core** converter can implement `org.springframework.core.convert.converter.Converter<S, T>`:

~~~java
import org.springframework.core.convert.converter.Converter;

public final class StringToSlotIdConverter
        implements Converter<String, SlotId> {

    @Override
    public SlotId convert(String source) {
        return SlotId.parse(source);
    }
}
~~~

You can test the converter standalone using Spring Core's `DefaultConversionService`:

~~~java
import org.springframework.core.convert.support.DefaultConversionService;

DefaultConversionService service = new DefaultConversionService();
service.addConverter(new StringToSlotIdConverter());

SlotId slot = service.convert(
        "550e8400-e29b-41d4-a716-446655440000",
        SlotId.class);
~~~

**Integration warning:** Spring Web Flow has its own conversion/binding subsystem and configuration hooks (including `FlowBuilderServices`-related components); a converter registered for **Spring MVC** or a standalone Spring Core `ConversionService` is **not automatically used by Web Flow**.

When wiring a converter into a flow, you must:

1. Identify your **Web Flow version** and its actual conversion API.
2. Check which conversion service the flow uses for view-state binding.
3. Register a converter/adapter compatible with Web Flow's Spring Binding subsystem, or configure the converter referenced by the flow per your version's capabilities.
4. Ensure conversion works in both required directions: **String → Domain** on submission and **Domain → String** when displaying/re-selecting.
5. Write integration tests against a real form, because unit-testing a Spring Core converter does not prove Web Flow actually picked it up.

Do not copy a Spring MVC converter configuration into Web Flow and assume every path shares the same mechanism. Exact documentation and APIs depend on the combination of Spring Web Flow, Spring MVC, and Spring Boot versions.

### 9.1. Requiring a Bidirectional Conversion Rule

A slot selection form must be able to:

- Read `slotId` from HTTP and construct `SlotId`.
- Render an existing `SlotId` into an `<option>` `value` attribute.

If output relies solely on `toString()`, ensure that format is stable, leaks no sensitive information, and matches the inbound parser exactly.

**Round-trip invariant**:

~~~text
parse(format(value)) == value
~~~

This applies to identifiers, enum codes, and monetary values under a defined locale/contract. For rounded display values (like `1,234.5` instead of `1,234.567`), an exact round-trip cannot be expected if precision was intentionally discarded.

## 10. Sequence When a Field Fails Conversion

At `view-state chooseSlot`, a user enters:

~~~text
attendees = "three"
deposit = "1.500,00"
slotId = "not-a-uuid"
~~~

If the integer, money, and SlotId converters require canonical formats, binding fails before a valid model exists to advance to review. The application should:

- Keep the user on `chooseSlot`.
- Display a message near the corresponding field: “Attendees must be a whole number.”
- Never silently turn invalid values into 0/null and proceed.
- Preserve valid user-entered data according to binding/view mechanics.
- Never invoke the booking service merely because event `next` was submitted.

~~~mermaid
flowchart TD
    A["POST next at chooseSlot"] --> B["Bind allowed properties"]
    B --> C{"Type conversion succeeded?"}
    C -->|"No"| D["Binding error / field message"]
    D --> E["Re-render chooseSlot"]
    C -->|"Yes"| F["Validation: range, required, format policy"]
    F -->|"Failed"| E
    F -->|"Passed"| G["Transition next → review"]
~~~

### 10.1. Distinguishing Type Conversion Errors from Validator Errors

| Request | Conversion | Validation | Feedback |
| --- | --- | --- | --- |
| `attendees=abc` | Failed | No number to validate | “Enter a valid whole number” |
| `attendees=0` | Succeeded | Fails minimum of 1 | “Attendees must be between 1 and 8” |
| `tier=NOPE` | Code unrecognized | No valid enum | “Invalid service tier” |
| `tier=PRO` | Succeeded | May fail product eligibility policy | “This tier is not available for your account” |
| `slotId=bad` | Could not parse code | No valid ID for lookup | “Invalid time slot identifier” |
| Well-formed UUID that does not exist | Succeeded | Business service lookup fails | “Time slot is no longer available” |

When a converter has already reported an error, the validator should avoid emitting redundant constraint errors for the same field if no converted value is present.

## 11. MessageContext and Translatable Error Codes

Spring Web Flow integrates messages via `MessageContext`. A validator or action can add field-bound messages:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public void validateChooseSlot(
        BookingDraft draft, ValidationContext context) {
    Integer count = draft.getAttendees();
    if (count != null && (count < 1 || count > 8)) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .source("attendees")
                        .code("booking.attendees.range")
                        .defaultText("Attendees must be between 1 and 8.")
                        .build());
    }
}
~~~

This method illustrates **validation after successful conversion**; it does not replace binding errors when a string fails to parse. The validator class and registration point must be configured according to Web Flow's conventions.

In resource bundles:

~~~properties
# messages_vi.properties
booking.attendees.range=Số người phải từ 1 đến 8.
booking.attendees.type=Số người phải là số nguyên.
booking.deposit.type=Số tiền không đúng định dạng.
booking.tier.invalid=Gói dịch vụ không hợp lệ.
booking.slot.invalid=Mã khung giờ không hợp lệ.
booking.slot.unavailable=Khung giờ vừa chọn không còn trống.
~~~

~~~properties
# messages_en.properties
booking.attendees.range=Attendees must be between 1 and 8.
booking.attendees.type=Enter a whole number of attendees.
booking.deposit.type=Enter a valid amount.
booking.tier.invalid=The selected service tier is invalid.
booking.slot.invalid=The time slot identifier is invalid.
booking.slot.unavailable=The selected time slot is no longer available.
~~~

**Note:** Error codes generated by the framework for binding/conversion may differ from application-defined codes. To display localized translations accurately, check your Web Flow version's message code resolution mechanism and how views access binding errors. Do not assume every error automatically maps to `booking.attendees.type`.

## 12. Handling Locale in Multilingual Interfaces

An application with both Vietnamese and English interfaces typically needs to examine:

| Aspect | What to verify |
| --- | --- |
| Input format | Does the user enter numbers in `vi-VN` or `en-US`? |
| Output format | Which grouping and decimal separators render prices? |
| Validation text | Are conversion and validation translations provided for both locales? |
| Mid-flow locale switch | Do already-bound values retain their meaning? |
| Repopulating forms | Are previous values formatted properly before being re-submitted? |

For example, if a user enters `1.234,50` under the Vietnamese locale, the server must parse according to the published rules. When switching the interface to English, the **`BigDecimal`** value must stay numerically identical and can render as `1,234.50`.

Store **normalized values** in the model/`flowScope`, rather than storing display strings and repeatedly re-parsing them under changing locales. If the product needs to preserve the exact text the user typed when an error occurs, the view/binding layer can retain the **raw input** separately for error rendering.

## 13. Multi-Step Journeys: Where Does Each Error Return?

Suppose the user passed `chooseSlot` and is on `review`. Upon clicking `confirm`, the service discovers the slot was just taken:

~~~mermaid
flowchart LR
    A["chooseSlot"] -->|"next + valid bind"| B["review"]
    B -->|"confirm"| C["reserve action"]
    C -->|"booked"| D(("completed"))
    C -->|"slotUnavailable"| A
~~~

This case is **not a conversion error**: `SlotId` is still well-formed, but the underlying resource state changed. The action can transition the flow back to `chooseSlot` with a business message.

~~~java
public Event reserve(RequestContext context) {
    BookingDraft draft =
            (BookingDraft) context.getFlowScope().get("booking");
    BookingResult result = bookingService.reserveOnce(draft);
    if (result.isBooked()) {
        return new Event(this, "booked");
    }
    if (result.isSlotUnavailable()) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .source("slotId")
                        .code("booking.slot.unavailable")
                        .defaultText("The selected time slot is no longer available.")
                        .build());
        return new Event(this, "slotUnavailable");
    }
    throw new IllegalStateException("Unknown booking result");
}
~~~

This Java snippet illustrates the concept; `BookingResult` and `bookingService` are application-defined types, and real code must import `Event`, `RequestContext`, and `MessageBuilder` appropriately. **Unexpected exceptions do not automatically turn into a `slotUnavailable` event**.

### 13.1. Do Not Confuse Events with Form Data

`_eventId=next` or `_eventId=confirm` expresses **navigation intent**. Values like `attendees=3` and `tier=PRO` are **data**. A converter does not choose which state the flow moves to; it produces typed data for validation and transitions to evaluate.

### 13.2. Going Back with `bind="false"`

On a numeric input view-state, the `back` event can use `bind="false"` so validation does not block returning to the previous step. However, newly typed values may be discarded if not bound. Test and decide explicitly how drafts should be preserved when navigating back.

## 14. Risks of Storing Business Entities in flowScope

Once a slot ID string has been converted to `SlotId`, it can be tempting to resolve it into a JPA entity and store the entire entity in `flowScope`. That introduces risks:

- The entity may be attached to a closed persistence context.
- Flow execution serialization/snapshots may be incompatible.
- Data can become stale while the user spends time filling out the form.
- Multiple tabs can update the same record and cause race conditions.
- Flow execution/snapshot payloads grow unnecessarily large.

Usually it is better to store **IDs and compact DTOs**, letting the service perform a fresh lookup inside the required transaction. Especially for bookings, pricing, inventory, permissions, and payment status must all be re-verified at commit time.

**A converter must never turn a syntactically valid ID into proof that the user owns or is authorized to use that resource.**

## 15. Reversible Conversions and Round-Trip Testing

Testing a converter only in the `String → Type` direction is insufficient for forms with Back/Edit buttons. The UI may need to render typed model values back out.

| Type | Form input | Model | Output back to form |
| --- | --- | --- | --- |
| Integer | `"3"` | `Integer(3)` | `"3"` |
| Canonical money | `"1234.50"` | `BigDecimal("1234.50")` | `"1234.50"` or corresponding locale string |
| Enum code | `"BSC"` | `ServiceTier.BASIC` | `"BSC"` |
| Slot ID | UUID string | `SlotId` | Canonical UUID string |

When designing converters/formatters, verify:

~~~text
parse(format(value)) = value
~~~

This is a useful invariant whenever formatting does not lose information. For rounded display values, specify rounding rules and precision explicitly.

### 15.1. Pure Java Parser/Formatter Tests

~~~text
parseCanonicalMoney("1234.50") -> BigDecimal 1234.50
parseCanonicalMoney("1,234.50") -> ERROR
parseCanonicalMoney("1.234,50") -> ERROR
parseCanonicalMoney("-50") -> ERROR

ServiceTier.fromCode("BSC") -> BASIC
ServiceTier.fromCode("NOPE") -> ERROR

SlotId.parse(validUuid) -> SlotId
SlotId.parse("abc") -> ERROR
~~~

Do not test only the happy path. Nulls, empty strings, negative signs, unexpected characters, out-of-range numbers, Unicode whitespace, wrong enum casing, and mismatched locales quickly expose bugs.

## 16. Testing Real Binding in Web Flow

Pure Java converter unit tests verify conversion logic; they **do not prove** Web Flow uses the converter in a view-state.

A test suite should cover:

| Test level | Scenario | Expected outcome |
| --- | --- | --- |
| Unit | `attendees="abc"` | Converter errors, does not manufacture a dummy number |
| Unit | `attendees="0"` | Type conversion succeeds, validator rejects |
| Unit | `tier="BSC"` | Maps accurately to enum `BASIC` |
| Unit | `tier="UNKNOWN"` | Does not select a default tier |
| Unit | Malformed `slotId` | Does not construct `SlotId` |
| Flow | Submit `next` with valid numbers | State transitions to `review` |
| Flow | Submit `next` with conversion error | Remains on `chooseSlot`, field error present |
| Flow | Back/Edit across steps | Typed values re-render properly |
| MVC integration | Input in VI/EN locales | Parse/format matches conventions |
| Business integration | Well-formed Slot ID already taken | Service rejects, no duplicate write |
| Security | Client submits internal property | Not bound / cannot bypass authorization |
| Session/history | Submit form from stale snapshot | Handled via valid execution and business re-verification |

### 16.1. Flow Test Pseudocode

~~~text
flow = startFlow("booking")
assertState(flow, "chooseService")

submit(flow, event="next", tier="BSC")
assertState(flow, "chooseSlot")

submit(flow, event="next",
       attendees="abc",
       deposit="150000.00",
       slotId=validUuid)
assertState(flow, "chooseSlot")
assertFieldError("attendees")

submit(flow, event="next",
       attendees="3",
       deposit="150000.00",
       slotId=validUuid)
assertState(flow, "review")
assertModelType("booking.attendees", Integer)
assertModelType("booking.slotId", SlotId)
~~~

The snippet above is **scenario pseudocode**, not a runnable Java test API verbatim. Real tests must use your Web Flow version's test infrastructure and registered converters/formatters.

### 16.2. Testing Mid-Flow Locale Changes

An important scenario:

1. A user in `vi-VN` enters a monetary amount in the supported format.
2. Web Flow binds it to `BigDecimal` and advances to review.
3. The user switches to `en-US` or re-opens the form.
4. The view formats the same value under the new locale.
5. The user submits again without altering the numeric value.

If step 4 produces a string that step 5 fails to parse, investigate the **mismatch between the display formatter and inbound parser**.

## 17. Common Design Pitfalls and How to Avoid Them

**Merging converter and validator.** A converter should only transform representations consistently. Constraints like “attendees must not exceed 8” belong in validation or the service as required.

**Catching every exception and picking a default.** Unknown enum codes or invalid numbers must never fall back to a default tier. Users could accidentally book a different service than intended.

**Using double for money.** Parsing monetary strings directly into binary floating-point numbers introduces rounding errors; use `BigDecimal` with explicit scale and rounding rules.

**Not fixing the locale.** `1,234` can mean different things across regions. Only parse when the format contract is known.

**Letting converters query the database.** This makes binding expensive, introduces network failures, and blurs responsibilities. Convert only from string to ID/value object; let services handle lookups.

**Assuming a valid enum means permission to purchase.** Price, permissions, quotas, and tier availability must be re-checked by the service at write time.

**Registering a converter in MVC without testing Web Flow.** The two subsystems can use separate conversion services; verify Web Flow's binding configuration with integration tests.

**Omitting reverse formatting.** After Back/Edit, typed models fail to render properly in the form or produce codes different from submission.

**Storing raw UI strings in flowScope.** Locale-formatted strings become stale data if the locale changes. Store typed/canonical values instead.

**Treating a converted draft as durable truth.** An old snapshot does not prove a slot is still open. Services must verify current conditions, transactions, and idempotency.

## 18. Hands-On Exercise: Designing Converters for a Ticket Booking Flow

Build a `ticketBooking` flow with steps `chooseType → chooseQuantity → review → pay → completed`, including Back/Edit navigation and an error path when tickets sell out.

**Business requirements:**

- The ticket type selection form uses codes `STD`, `VIP`, and `STU`.
- Ticket quantity is an integer from 1 to 6.
- Deposit amount follows the published formatting contract for the current locale.
- Showtime ID is a UUID, though the showtime may sell out by checkout time.
- Users can edit the form from the review page.

**Tasks:**

1. Define a `TicketType` enum with public codes decoupled from Java constant names.
2. Create a `ShowId` value object parsed from a UUID string.
3. Use `BigDecimal` for money and clearly document input formats in `vi-VN` and `en-US`.
4. Design `TicketDraft` with typed properties; declare `<binder>` for each view-state.
5. Implement converters, formatters, and validation following proper responsibilities; do not access the database in converters.
6. Diagram the Web Flow paths for conversion errors, range errors, and the `soldOut` business outcome.
7. Write parse/format round-trip tests and flow binding tests.
8. Ensure the service re-checks pricing, permissions, ticket count, and idempotency before committing.

**Required test cases:**

| Input | Expected result |
| --- | --- |
| `quantity=3` | Converts and passes validation |
| `quantity=3.5` | Conversion error, stays on form |
| `quantity=0` | Converts to number, rejected by validation |
| `ticketType=NOPE` | Enum code error, no default type selected |
| `deposit=1.500,25` in VI locale | Accepted only if VI formatter is properly configured |
| `showId` invalid UUID | Conversion error, booking service not called |
| `showId` well-formed but sold out | Service returns `soldOut` outcome, flow sends user back to re-select |

A sound design allows reviewing and editing entered values without losing data meaning, keeps conversion errors attached to fields, and confirms success only after the service safely validates and commits business state.

## 19. Summary and Review Questions

In Spring Web Flow, **binding** maps form parameters onto a model, **conversion** turns strings into Java types, **formatting** governs input/display representations, **validation** verifies converted values, and **services** enforce business rules at execution time. Integers, `BigDecimal`, enums with public codes, and value objects each play a distinct role in multi-step data handling.

Flows use `view-state`, `event`, and `transition` to hold users on screens with errors or advance them when valid. Web Flow's conversion infrastructure must be configured directly and verified through HTTP form tests; registering a converter in Spring Core/MVC does not prove Web Flow is using it.

**Self-check questions:**

1. Why can `"0"` convert to an Integer successfully yet still be rejected?
2. If `"1.234,50"` is entered in Vietnamese, what information is needed to parse it safely?
3. What is the difference between `ServiceTier.valueOf(...)` and `ServiceTier.fromCode(...)`?
4. Why is a well-formed `SlotId` insufficient to confirm permission to book a time slot?
5. If a Spring Core converter passes its unit tests, does that guarantee Web Flow forms bind it properly?
6. How do an `attendees=abc` error and an unavailable-slot result differ in processing layer and event handling?
7. Why must multi-step forms test both parsing and formatting after Back/Edit?
