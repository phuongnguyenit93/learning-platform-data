# Selecting a Converter per Binding When Needed

In Spring Web Flow, browser input enters a `view-state` model through data binding. HTML values arrive as strings, whereas model properties may be numbers, dates, enums, or specialized domain types. The framework must convert between these two forms before the application runs business logic and when rendering data back to the view.

The conversion service can automatically choose an appropriate converter based on source and target types. However, some properties require bespoke conversion: a locally formatted date, a monetary amount with specific separators, a system-specific status code, or a structured identifier string. In those cases, Spring Web Flow allows specifying a converter directly on individual bindings inside the `view-state`'s binder.

This lesson belongs to the **Conversion and Formatting** chapter of the **Spring Web Flow** module. The module teaches modeling multi-step web journeys using states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery.

## 1. Binding and Conversion in a view-state

Binding connects UI form fields to model properties. For example, an invoice form includes:

- Quantity: user enters a string like 3.
- Unit price: user enters a string like 1.250,50.
- Invoice date: user enters a string like 25/11/2026.
- Status: user picks a value from a list.

The model can define corresponding properties as **Integer**, **BigDecimal**, **LocalDate**, or an enum. Before calling business services, the app must convert received strings into the right types. Upon rendering, some data types must also be formatted back into readable strings.

You can picture the workflow like this:

~~~mermaid
flowchart LR
    A["Value from HTML<br/>String"] --> B["view-state Binder"]
    B --> C["Select converter"]
    C --> D["Model property<br/>Java type"]
    D --> E["Validation"]
    E --> F["Action / business service"]
    F --> G["Model and view"]
    G --> H["Converter / formatting"]
    H --> I["Displayed value"]
~~~

Converters handle representation and type conversion. Validation checks whether the converted value complies with application rules. The two responsibilities are related, yet neither replaces the other.

For example, the string 1.250,50 can convert to **BigDecimal** with value 1250.50. Successful conversion does not mean the amount is authorized for payment; the service must still check positivity, limits, currency, and execution permissions.

## 2. Default Converters vs. Binding-Specific Converters

When no converter is specified on a binding, Web Flow's conversion service selects a converter matching the source and target types. This works well for common conversions with uniform meaning across the app, such as converting strings to numbers or booleans using registered rules.

When a specific property needs custom conversion, you can declare an explicit converter in the binder:

~~~xml
<view-state id="editInvoice" view="invoice/edit"
            model="invoiceForm">
    <binder>
        <binding property="quantity" />
        <binding property="unitPrice" converter="localizedDecimal" />
        <binding property="invoiceDate" converter="localizedDate" />
        <binding property="status" converter="invoiceStatus" />
    </binder>

    <transition on="save" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>
~~~

In this example:

- quantity specifies no custom converter, so the conversion service chooses one matching the property type.
- unitPrice uses the converter identified as localizedDecimal.
- invoiceDate uses the localizedDate converter.
- status uses the invoiceStatus converter, if the form's status code conventions differ from default conversion.

The value in the converter attribute is a converter identifier registered in the conversion service used by the flow builder. The names localizedDecimal, localizedDate, and invoiceStatus here are illustrative; the application must register those converters properly before building the flow.

Specify a converter only when there is a concrete reason. If all Integer properties follow the app's standard conversion, letting the conversion service auto-select keeps configuration concise. If two properties share the same Java type yet have different input formats, specifying converters per binding makes each field's rule explicit.

## 3. Distinguishing Binding-Specific Converters from Shared Converters

Converters can be selected in two ways:

| Selection mode | Scope | When to use |
|---|---|---|
| Auto-selected by source and target type | All bindings matching the data types and registered converter | Common, consistent conversions |
| Specified via binding's converter attribute | A single property inside a view-state binder | Field-specific format or convention |

Suppose two fields are both modeled as String yet represent different formats:

- customerCode must follow the system's customer code pattern.
- externalReference may hold an arbitrary partner-issued reference string.

If the app needs to validate or normalize the two values under distinct rules, use dedicated per-binding converters or keep them as strings and validate in a service. Never register a global converter for all strings just because one screen has a special format.

Conversely, if the same date format is used across many flows, a shared converter is sensible. General rules belong in the conversion service; single-field exceptions belong in the view-state binder.

## 4. Registering Converters in Web Flow's Conversion Service

Any converter referenced in a binder must exist in the conversion service used by the flow builder. With XML configuration, the app links the conversion service into flow builder services:

~~~xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-builder-services
        conversion-service="webFlowConversionService" />
</webflow:flow-registry>
~~~

webFlowConversionService is the application-configured conversion service bean. It must contain both default converters and any custom converters used by flows. The bean name in the example is application-chosen; exact initialization and registration APIs depend on your Spring Web Flow and Spring Binding versions.

Configuration steps:

1. Identify the source data type from the request and target type on the model.
2. Define conversion rules, including locale, null handling, and parse error rules.
3. Implement the converter matching the active conversion service's contract.
4. Register the converter under a stable identifier, e.g., localizedDate.
5. Configure the flow builder to use that conversion service.
6. Specify the converter identifier on the target binding.
7. Boot the application and verify the converter is resolved when flows are built.

Do not confuse Spring Web Flow's conversion service with arbitrary beans named conversionService in the Spring application context. An application can have multiple binding layers. Ensure the bean is wired to the right FlowBuilderServices or equivalent configuration point for your version.

## 5. Example: Selecting Converters for Dates and Monetary Amounts

An invoice form may accept dates in dd/MM/yyyy format and monetary amounts using a locale's comma decimal convention. Both fields need explicit converters so inputs are interpreted consistently.

Binder:

~~~xml
<view-state id="editInvoice" view="invoice/edit"
            model="invoiceForm">
    <binder>
        <binding property="invoiceDate" converter="localizedDate" />
        <binding property="unitPrice" converter="localizedDecimal" />
        <binding property="quantity" />
    </binder>

    <transition on="save" to="review" />
</view-state>
~~~

JSP view:

~~~jsp
<form:form modelAttribute="invoiceForm"
           action="${flowExecutionUrl}"
           method="post">
    <label for="invoiceDate">Invoice date</label>
    <form:input path="invoiceDate" id="invoiceDate" />

    <label for="unitPrice">Unit price</label>
    <form:input path="unitPrice" id="unitPrice" />

    <label for="quantity">Quantity</label>
    <form:input path="quantity" id="quantity" />

    <button type="submit" name="_eventId_save">Save</button>
</form:form>
~~~

Suppose the user enters:

| Field | String from browser | Expected model value |
|---|---|---|
| Invoice date | 25/11/2026 | November 25, 2026 |
| Unit price | 1.250,50 | BigDecimal with value 1250.50 |
| Quantity | 3 | Integer with value 3 |

The date converter must know the exact accepted date format. The money converter must know the locale and separator conventions. Never guess locale from dots or commas inside the string, because the exact same string means different values in different regions.

For money, use BigDecimal to avoid double binary rounding errors. If business rules support multiple currencies, store the currency code in the model as well and specify clear rounding rules. A converter that merely turns a string into a decimal cannot safely infer the currency unit on its own.

## 6. One-Way Converters vs. Bidirectional Conversion

Binding usually converts request data into the model. When rendering views, the app may also need to represent model values as strings. Therefore, decide whether a converter must support one or both directions.

| Conversion direction | Example | Question to resolve |
|---|---|---|
| String to model | 25/11/2026 to date | Which string formats are accepted? |
| Model to string | Date to 25/11/2026 | Which format should be rendered? |
| Bidirectional | 1.250,50 to BigDecimal and back | Can the rendered string be re-parsed consistently? |

A bidirectional converter needs clear rules for both parsing and formatting. If a rendered string cannot be parsed back, users will hit errors when re-submitting the form without even editing that field.

Conceptual example of money conversion logic:

~~~java
BigDecimal parseAmount(String text, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    format.setParseBigDecimal(true);

    ParsePosition position = new ParsePosition(0);
    String input = text.trim();
    Number parsed = format.parse(input, position);

    if (!(parsed instanceof BigDecimal) || position.getIndex() != input.length()) {
        throw new IllegalArgumentException("Invalid monetary amount format");
    }

    return (BigDecimal) parsed;
}

String formatAmount(BigDecimal amount, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    format.setMinimumFractionDigits(2);
    format.setMaximumFractionDigits(2);
    return format.format(amount);
}
~~~

This illustrates parse and format logic; wrap it in the converter contract required by your application's conversion service. The snippet is not a direct implementation of a specific converter interface across all Spring Web Flow versions.

In production code, explicitly handle empty strings, whitespace, negative signs, fractional digit counts, overflow, and trailing characters. Never accept a string with unparseable trailing characters merely because its prefix formed a valid number.

## 7. Locale, Time Zones, and Formatting Conventions

Dates and numbers are two data groups easily misinterpreted when serving users across multiple locales.

**For numbers:**

- A dot can be a thousands separator or a decimal mark depending on locale.
- A comma can likewise carry either meaning.
- Negative signs, percentages, and currency symbols follow locale-specific rules.
- Models should store exact numeric types; format only for display.

**For dates and times:**

- Calendar dates like birth dates or invoice dates normally need no time zone.
- Instants such as payment timestamps or event logs require a defined time zone or storage convention, usually stored in a unified standard and converted on display.
- Date strings should use a clearly published format rather than relying on the server's default locale.
- Invalid calendar dates—such as the 31st of a 30-day month—must be rejected.

If the application allows users to select a language or locale, converters must read the locale from the appropriate request context rather than holding a fixed global locale. For converters shared across requests, never store mutable per-user state in a shared instance.

## 8. Conversion Errors Differ from Validation Errors

Conversion errors happen when an input representation cannot be transformed into the target data type. Validation errors happen when a value converts cleanly yet violates business rules.

Examples:

| Input | Conversion | Validation |
|---|---|---|
| abc for amount field | Fails because string cannot parse as number | Never reaches limit checks |
| -10,00 for amount field | Can convert to BigDecimal | Fails because amount must exceed 0 |
| 31/02/2026 for date | Fails because date does not exist | Never reaches billing-period check |
| Valid date outside allowed period | Conversion succeeds | Fails business rule validation |

When conversion fails, the view must display a field-bound message so the user can fix the input. When conversion succeeds yet validation fails, the app displays the corresponding business error. Never catch all errors and substitute defaults like 0 or today's date, as that masks invalid user input.

A good converter provides enough error context for clear UI messages without exposing stack traces or internal details. When user-friendly messages are needed, map conversion errors to message codes and resource bundles configured for the app.

## 9. When Should You Choose a Dedicated Converter for a Binding?

Specify a dedicated converter whenever a property's conversion differs from default rules or differs from other properties of the same type.

Common scenarios:

- One date field accepts dd/MM/yyyy while another accepts ISO format.
- One monetary field requires a specific locale while a percentage field follows different rules.
- Enum codes in forms use stable tokens like PENDING while the UI displays localized labels.
- A structured value must be parsed according to a published domain format.
- Two properties share the same Java type yet require distinct input normalization rules.

Do not declare a dedicated converter if the conversion service already provides a suitable default converter. Likewise, never put complex business logic inside a converter. For instance, a converter can parse a customer code into a structured value, while checking whether that customer is allowed to view an invoice belongs in a business service.

Converters should focus on representation transformation—avoiding per-field database hits, creating transactions, or triggering business side effects. That keeps converters easy to test, reusable, and free of surprises when the framework binds or renders views.

## 10. Common Design Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Specifying an unregistered converter ID | Flow cannot find the converter during binding | Register the converter in the active conversion service |
| Using one converter for fields with different rules | Wrong parsing or inconsistent display | Select a dedicated converter per binding |
| Parsing without checking remaining characters | Accepts inputs with trailing garbage | Verify the entire string was consumed |
| Using double for money | Rounding precision errors | Use BigDecimal and explicit scale rules |
| Relying on server default locale | Behavior varies across environments | Pass locale intentionally |
| Using converters to check permissions or business state | Mixes responsibilities and hides side effects | Let business services enforce rules |
| Shared converter holding mutable request state | Concurrent requests corrupt one another | Design converters to be stateless or thread-safe |
| Arbitrarily turning blank strings into defaults | Masks missing input mistakes | Define explicit null/empty policies and report errors properly |
| Skipping format-direction tests | Rendered values cannot be re-submitted | Test bidirectional round-trips |

## 11. Testing Converters and Bindings

Converters must be tested in isolation first, then tested through a flow to confirm the binder actually invokes the configured converter.

| Test category | Coverage |
|---|---|
| Valid parsing | Properly formatted strings convert to expected model types |
| Invalid parsing | Malformed, incomplete, trailing-char strings, or non-existent dates fail clearly |
| Formatting | Model values render in the expected locale and format |
| Round-trip | parse(format(value)) preserves value within defined precision |
| Null and empty | Empty strings, nulls, and whitespace follow a consistent policy |
| Locale | Decimal and grouping marks work across all supported locales |
| Per-property binding | Each binding invokes its configured converter |
| Validation | Syntactically parsed values violating business rules are still rejected |
| Concurrent requests | Shared converters leak no state across concurrent requests |

Sample unit tests for the monetary converter:

~~~java
@Test
void parsesVietnameseDecimal() {
    BigDecimal amount = parseAmount("1.250,50", Locale.forLanguageTag("vi-VN"));

    assertEquals(new BigDecimal("1250.50"), amount);
}

@Test
void rejectsTrailingCharacters() {
    assertThrows(
        IllegalArgumentException.class,
        () -> parseAmount("1250,50abc", Locale.forLanguageTag("vi-VN"))
    );
}
~~~

These unit tests exercise the illustrative helper functions above. For real converters, test through the adapter and conversion service used by Spring Web Flow, then run a flow test confirming binding errors return to the proper `view-state`.

An integration test should submit a form with one valid field and one invalid field, verify errors attach to the right property, confirm the view still renders, and verify the user can edit and resubmit. Also test missing converter registrations so configuration errors surface immediately on application or flow startup.

## 12. Decision Workflow for Selecting a Binding Converter

When configuring a `view-state` binder, answer these questions in order:

1. What are the source data type from the request and target type on the model?
2. Does the active conversion service already have a suitable converter?
3. Does this property have formatting or conversion rules that differ from other properties of the same type?
4. If a dedicated converter is needed, which converter ID is registered in `FlowBuilderServices`'s conversion service?
5. Must the converter support both parsing and formatting?
6. How are locale, time zone, null, empty strings, and precision handled?
7. How are conversion errors displayed and where does business validation run?
8. Have valid cases, invalid cases, round-trips, and concurrent requests been tested?

Specifying a converter on a binding lets a `view-state` express each property's conversion cleanly while the conversion service continues supplying shared rules. Separating conversion from validation, handling locales deliberately, and testing both directions keeps Spring Web Flow form binding predictable, maintainable, and resistant to data bugs.
