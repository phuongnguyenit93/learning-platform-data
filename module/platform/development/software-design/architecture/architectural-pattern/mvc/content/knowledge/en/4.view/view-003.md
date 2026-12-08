# Distinguishing Display Formatting from Business Calculations

In the **Model–View–Controller (MVC)** pattern, the View is responsible for presenting data so users can understand and interact with the application. The View can format dates and times, currency amounts, quantities, percentages, text, and display statuses. However, the View should not decide selling prices, discount amounts, taxes due, purchasing eligibility, or order state transition conditions. Those decisions belong to the Model and the business components it uses.

These two kinds of work can look similar at times because both may involve arithmetic operations or data transformations. For instance, formatting a number as a string with thousand separators is presentation work; calculating the amount a customer must pay after applying a discount policy is business work. Distinguishing them properly allows multiple screens and access channels to share the same results while preventing the UI from becoming the place where critical rules are enforced.

## 1. Where Do Display Formatting and Business Calculations Differ?

**Display formatting** converts an existing value into a representation suited for the viewer or communication channel. It answers the question: *How should this value be presented?*

For example:

- Displaying `1234567.5` as `1.234.567,50 ₫` according to Vietnamese conventions.
- Displaying a timestamp as `19/11/2026 14:30` in the user's time zone and language.
- Displaying the internal status `PENDING_PAYMENT` as the label “Pending payment”.
- Displaying an already-computed ratio of `0,15` as `15%`.
- Truncating a long title to fit a UI card's width.

**Business calculation** determines a result according to application rules. It answers the question: *What must happen, or what is the authoritative business value?*

For example:

- Calculating the payable price after applying a valid discount code.
- Determining taxes, shipping fees, or commissions according to policy.
- Checking whether ordered quantity exceeds available inventory.
- Determining whether a user is eligible for a promotion.
- Determining whether an order may transition from pending payment to confirmed.

| Criterion | Display formatting | Business calculation |
|---|---|---|
| Goal | Help users read and understand data | Determine an application result or decision |
| Primary dependencies | Locale, display time zone, device type, presentation conventions | Policies, state, business domain data |
| Typical output | Strings, labels, display structures | Business values, results, decisions, or business errors |
| Appropriate place | View, formatter, presenter, or presentation data preparation layer | Model, domain object, domain service, or application service |
| Reason for change | Usually driven by UI or language requirements | May affect pricing, entitlements, state, or persisted data |

A transformation involving math is not necessarily a business calculation. Dividing or multiplying a ratio to display a percentage may just be formatting. Conversely, a short `if` statement deciding whether a customer qualifies for free shipping is still a business rule.

## 2. Why Shouldn't the View Perform Business Calculations?

Because the View sits close to displayed data, putting formulas into templates or components can seem convenient. Doing so, however, creates several problems.

### 2.1. The Same Rule May Produce Different Results

An e-commerce application might display the total on the cart page, confirmation page, invoice email, and mobile API. If each View calculates discounts or shipping fees on its own, the formulas can diverge after a few edits.

For example, the cart page applies the discount code before adding shipping, whereas the confirmation page subtracts the discount after adding shipping. Users see two different totals for the same order. The root cause is duplicating the rule across multiple presentation sites.

### 2.2. Rules Become Hard to Reuse Outside the Current UI

Business logic may be invoked from many entry points:

- Traditional web pages.
- APIs for mobile applications.
- Background jobs processing orders.
- Internal staff tools.
- Data import pipelines or partner integrations.

If the calculation lives only inside an HTML template, other channels cannot naturally reuse it. The team may end up copying the formula or building a special workaround, breaking consistency.

### 2.3. Testing Business Logic Becomes Harder

If you want to test a discount policy whose formula sits in the View, test authors may have to initialize the template engine, construct a display model, and assert against HTML strings. Testing then becomes coupled to UI structure.

When the calculation lives in a business component, you can pass input data and verify the result directly. The View only needs to be tested to confirm it renders the supplied result properly.

### 2.4. The UI Can Become an Untrusted Source of Decisions

The browser and display data are not the place to enforce rules. Users can alter HTML or JavaScript, or send requests directly. Hiding a purchase button, disabling an input field, or calculating a price in JavaScript does not stop forged requests.

The server must recalculate and verify prices, permissions, state, and business conditions when handling operations. The View only helps users understand results and interact smoothly.

### 2.5. UI Changes Can Accidentally Alter Business Outcomes

When formulas live in templates, someone adjusting layout could inadvertently change operation order, conditions, or rounding behavior. This makes switching themes, moving from HTML to JSON, or adding a new language riskier.

## 3. Identifying Transformations That Belong in the View

A transformation generally belongs to presentation if it only changes how an already-determined result is represented without changing business meaning or application state.

### 3.1. Formatting Numbers and Currency

The same numeric value can be presented across multiple locales:

| Numeric value | Locale or convention | Illustrative display |
|---:|---|---|
| 1234567.5 | Vietnam | 1.234.567,50 |
| 1234567.5 | United States | 1,234,567.50 |
| 1234567.5 | Germany | 1.234.567,50 |

The View can select decimal separators, grouping separators, currency symbols, and displayed digit counts based on locale. It should not determine the payable amount itself by applying discounts or taxes.

### 3.2. Formatting Dates and Times

A point in time can be stored as an `Instant` and displayed in the user's time zone. For example, the same instant can be shown in Vietnam time or UTC.

Converting an instant to “19/11/2026 21:30” is display work. Yet deciding whether a transaction is past due must rely on business time rules, the business-designated time zone, and a trusted server clock.

### 3.3. Readable Labels, Text, and Statuses

The Model may return status code `PENDING_PAYMENT`. The View maps that code to “Pending payment” or a translated label in the current language.

The View can also choose an icon, color, or styling corresponding to the status. A green badge does not make an order valid; it merely expresses a status already determined by business logic.

### 3.4. Layout and Experience-Oriented Transformations

The following operations typically belong to the View:

- Truncating long text with an ellipsis.
- Grouping or paginating a list for easier reading.
- Displaying relative dates like “3 hours ago” from an existing timestamp.
- Choosing the display order of columns in a table.
- Showing or hiding help sections based on server-provided data and permissions.

However, consider the purpose of the operation. Paginating a list for presentation usually belongs to the UI. Selecting the top 10 eligible records under a priority policy to grant benefits is business logic. Both operations may sort and limit items, yet their meanings differ.

## 4. Identifying Calculations That Belong to Business Logic

A calculation belongs to business logic if its result affects decisions, entitlements, obligations, state, or data managed by the application.

### 4.1. Prices, Discounts, Taxes, and Fees

For instance, an order total may be derived from item unit prices, quantities, discount policies, taxes, and shipping fees. This is a financially significant result and must be computed consistently on the server.

The View can display a breakdown table:

| Line item | Value provided by business logic |
|---|---:|
| Merchandise subtotal | 500,000 ₫ |
| Discount | -50,000 ₫ |
| Shipping fee | 20,000 ₫ |
| Tax | 0 ₫ |
| **Total due** | **470,000 ₫** |

The View formats each value. It does not infer a 10% discount or decide the shipping fee is 0 on its own. The numbers in the table are example outputs; the application must compute them from real policies and data.

### 4.2. Eligibility and Entitlements

The following questions all require answers from business logic:

- Is the customer eligible to use a promo code?
- Is the product sold in this region?
- Can the user cancel the order in its current state?
- Does the customer qualify for free shipping?
- Does the transaction exceed the credit limit?

The View can render `eligible = false` as an understandable message. It should not determine eligibility itself by inspecting fields and inventing its own rules.

### 4.3. State Transitions and Data-Altering Calculations

If an operation alters order state, inventory stock, loyalty points, or account balance, the decision must live on the business side. The View only dispatches action intent and displays the outcome.

### 4.4. Calculations Impacting Reports or Commitments

A metric displayed on a dashboard can be a business calculation if it serves as the basis for bonuses, quotas, alerts, or management decisions. Do not put such formulas in a template simply because the output appears in a chart.

## 5. Subtle Boundaries: Rounding and Unit Conversion

Some cases are easy to confuse because they involve both numbers and presentation. Examine whether the rule affects business meaning and outcomes.

### 5.1. Rounding Money

There are two distinct tasks:

- **Financial-policy rounding:** For example, stipulating whether tax is calculated and rounded to two decimal places per line item or on the invoice total. This is a business rule because it affects the payable or recorded amount.
- **Display digit limiting:** For example, displaying a statistical metric with many decimals rounded to two digits for readability. This can be display formatting if the underlying value and business meaning remain unchanged.

Do not use `double` for monetary calculations requiring decimal precision. In Java, `BigDecimal` is usually more suitable, with scale and rounding mode selected according to business policy. The View receives the accurately computed result and formats it.

### 5.2. Unit Conversion

Converting 1,500 meters into “1.5 km” purely for display typically belongs to the View. But if the application calculates delivery fees per kilometer, checks shipping limits, or applies safety rules by unit of measure, conversion and rounding can be part of business logic.

### 5.3. Time Zones and Deadlines

Formatting an `Instant` in the user's display time zone belongs to the View. Computing a voucher's expiration time belongs to business logic and must follow the time zone or timing convention defined for that policy.

### 5.4. Percentages

Multiplying a rate of `0.15` by 100 to display “15%” is usually formatting. Deciding whether a customer gets a 15% discount and computing the corresponding discount amount, however, is business logic.

The practical rule is: if rounding, conversion, or value selection can alter entitlements, obligations, eligibility, or persisted data, handle it in business logic. If it only alters the representation of an already-determined result, let the View or formatter handle it.

## 6. Anti-Pattern: View Calculating Order Totals

Suppose a Thymeleaf template renders an order by multiplying unit price by quantity and subtracting a discount itself:

~~~html
<table>
    <tr th:each="item : ${order.items}">
        <td th:text="${item.name}">Product</td>
        <td th:text="${item.unitPrice}">Unit price</td>
        <td th:text="${item.quantity}">Quantity</td>
        <td th:text="${item.unitPrice * item.quantity}">
            Line total
        </td>
    </tr>
</table>

<p th:text="${order.subtotal * 0.9}">
    Discounted total
</p>
~~~

The template is implicitly assuming every item gets a 10% discount. It also fails to reflect line-level policies, maximum discount caps, expired promo codes, taxes, or rounding rules. When the confirmation page or API needs the same result, the team may copy this formula.

Multiplying unit price by quantity can occasionally be mere display math in a trivial app. Yet once line totals are used for payment, order recording, or pricing policies, they become business results. Do not draw the boundary solely by whether a formula is short or long.

## 7. Proper Organization: Business Calculates, View Formats

The Model or business service should supply determined values. The Controller prepares data for the View, and the View formats those values according to the current language and presentation style.

### 7.1. Structured Business Output

The following example illustrates data types that business logic can return:

~~~java
public record Money(BigDecimal amount, Currency currency) {}

public record OrderLineSummary(
        String productName,
        int quantity,
        Money unitPrice,
        Money lineTotal
) {}

public record OrderSummary(
        String orderNumber,
        List<OrderLineSummary> lines,
        Money subtotal,
        Money discount,
        Money shippingFee,
        Money tax,
        Money total,
        Instant createdAt,
        OrderStatus status
) {}
~~~

`lineTotal`, `discount`, `tax`, and `total` are determined in business logic according to pricing policies. The returned result preserves meaningful types such as `Money`, rather than returning only a string with a currency symbol attached.

### 7.2. Business Service Computes Results

~~~java
public class OrderPricingService {
    private final DiscountPolicy discountPolicy;
    private final TaxPolicy taxPolicy;

    public OrderSummary calculate(Order order) {
        Money subtotal = calculateSubtotal(order);
        Money discount = discountPolicy.calculate(order, subtotal);
        Money taxableAmount = subtotal.subtract(discount);
        Money tax = taxPolicy.calculate(order, taxableAmount);
        Money shippingFee = calculateShippingFee(order);

        Money total = taxableAmount
                .add(tax)
                .add(shippingFee);

        return new OrderSummary(
                order.getNumber(),
                buildLineSummaries(order),
                subtotal,
                discount,
                shippingFee,
                tax,
                total,
                order.getCreatedAt(),
                order.getStatus()
        );
    }
}
~~~

This is a sketch of responsibility separation. In a real application, `Money.add` and `subtract` must verify matching currencies. Tax rules, discount application order, and rounding behavior must be explicitly defined by business requirements; they cannot be inferred solely from this illustrative snippet.

### 7.3. Controller Passes Results to View

~~~java
@GetMapping("/orders/{orderNumber}")
public String detail(
        @PathVariable String orderNumber,
        Model model
) {
    OrderSummary summary = orderQueryService.getSummary(orderNumber);
    model.addAttribute("order", summary);
    return "orders/detail";
}
~~~

The Controller receives data from the query service and puts it into the framework's model for the View to use. The Controller does not recalculate the total itself.

### 7.4. View Only Formats and Presents

The View can use a formatter to display monetary values by locale:

~~~java
@Component
public class MoneyFormatter {
    public String format(Money money, Locale locale) {
        NumberFormat format = NumberFormat.getCurrencyInstance(locale);
        format.setCurrency(money.currency());
        format.setMinimumFractionDigits(
                Math.max(0, money.currency().getDefaultFractionDigits())
        );
        format.setMaximumFractionDigits(
                Math.max(0, money.currency().getDefaultFractionDigits())
        );
        return format.format(money.amount());
    }
}
~~~

This formatter is responsible for representing monetary amounts. It does not apply discounts, compute taxes, or decide the total due. In a real application, display-digit rules must align with the currency and product requirements; display configuration must never replace calculation rounding policies.

The View can present the supplied data:

~~~html
<h1>Order <span th:text="${order.orderNumber}">ORD-001</span></h1>

<table>
    <tr th:each="line : ${order.lines}">
        <td th:text="${line.productName}">Product</td>
        <td th:text="${line.quantity}">1</td>
        <td th:text="${@moneyFormatter.format(line.unitPrice, #locale)}">
            Unit price
        </td>
        <td th:text="${@moneyFormatter.format(line.lineTotal, #locale)}">
            Line total
        </td>
    </tr>
</table>

<p>
    Subtotal:
    <span th:text="${@moneyFormatter.format(order.subtotal, #locale)}">
        0
    </span>
</p>
<p>
    Discount:
    <span th:text="${@moneyFormatter.format(order.discount, #locale)}">
        0
    </span>
</p>
<p>
    Total due:
    <strong th:text="${@moneyFormatter.format(order.total, #locale)}">
        0
    </strong>
</p>
~~~

The template only picks fields to display and calls the formatter. Dynamic data must still be escaped according to output context. If using a template engine with default escaping, keep escaping enabled rather than inserting user content as raw HTML.

## 8. Separating Responsibilities Across Multiple Channels

One business rule can serve multiple channels. Each channel has its own formatting, but must rely on the same business results.

| Channel | Business result | Presentation |
|---|---|---|
| Web page | Total, tax, discount, and order status | Locale-formatted currency string, status label, HTML |
| Mobile app | Same values and status codes | JSON, formatted as defined by the API |
| Confirmation email | Same totals and order info | Email template and appropriate currency formatting |
| Background job | Same calculation rules and decisions | May require no UI formatting |
| Internal report | Business-calculated values | Tables, charts, number formatting suited for readers |

APIs should consider returning structured values rather than strings pre-formatted for a specific user's locale. For example, returning `amount` and `currency` lets the client format according to its conventions while keeping the data contract clear. If an API specifies a particular display string, that format becomes part of the API contract and must be managed accordingly.

## 9. Testing Business Logic and Display Formatting Separately

When the two responsibilities are separated, each type of test can verify what it is meant to protect.

### 9.1. Testing Business Calculations

Test the pricing service with scenarios such as:

- Order with no discount.
- Valid discount code.
- Expired or ineligible discount code.
- Discount value exceeding the maximum cap.
- Tax calculated on the correct tax base.
- Rounding rules for financial results.
- Order with multiple items of varying quantities.

Tests should compare `BigDecimal` values and currencies against defined policies. Do not compare only formatted display strings, since strings also depend on locale and formatter behavior.

### 9.2. Testing Formatters and Views

Formatting tests can verify:

- The same value renders properly under Vietnamese and US locales.
- Dates and times convert to the desired display time zone.
- Status codes map to translated labels.
- The View displays the supplied values accurately.
- Dynamic data is escaped and not interpreted as unsafe HTML.

### 9.3. Integration Testing

Integration tests verify that the Controller retrieves the correct business result, passes data to the View or response, and does not recalculate results. For APIs, check JSON structure and monetary contracts.

A business bug should not only be caught by comparing HTML content. Conversely, a date format or number separator issue should not cause business tests to depend on locale.

## 10. Common Design Mistakes

### Putting Formulas in Templates

Templates contain expressions calculating prices, taxes, or entitlements. Move calculations with business meaning into the Model or service, then supply results to the View.

### Returning Formatted Strings from the Model

The Model returns `"1.234.500 ₫"` instead of a structured monetary value. This binds business logic to one locale and makes it hard for APIs or reports to reuse the value. Preserve types like `Money` and format at the presentation boundary.

An exception exists when a string itself is defined business content, such as a reference code or official message. Even then, do not turn every value into a string solely for display convenience.

### Using Browser JavaScript as the Pricing Authority

JavaScript can compute a provisional total so users get quick feedback. That is an experience enhancement. The server must still recalculate and confirm results before creating an order or charging payment.

### Using Floating-Point Numbers for Money

`float` and `double` represent certain decimals approximately due to binary representation. For currency, use an exact decimal type like `BigDecimal` with explicit scale and rounding policies.

### Mixing Display Time Zones with Deadline Rules

If the View changes time zones or date formats, displayed values may change. That must not alter the expiration instant determined by business logic. Store canonical instants and apply display time zones separately.

### Using Display Labels as Business Data

Do not store or compare the string “Processing” to determine order state. Use stable codes or enums like `PROCESSING`, then map them to localized labels.

## 11. Decision Workflow for Placing a Calculation

When encountering an expression in a Controller, template, or UI component, ask yourself:

1. Does the result affect money amounts, entitlements, obligations, access rights, or state?
2. Must the result be identical across Web, API, email, and background jobs?
3. Does the rule depend on business domain data or policies that change over time?
4. If locale, theme, or display style changes, must the business outcome stay the same?
5. Can the calculation be tested without rendering UI?

If the outcome affects application behavior or state, place it in the Model or business service. If it only transforms how an existing result is represented, place it in the View or formatter. For mixed cases, separate the business decision from the formatting step.

## 12. View Review Checklist

- [ ] The View receives values already determined by business logic.
- [ ] The View does not apply pricing, tax, discount, or fee policies itself.
- [ ] The View does not determine permissions or operation validity itself.
- [ ] Dates and times are formatted according to the appropriate locale and display time zone.
- [ ] Numbers and currencies are formatted without altering business values.
- [ ] Financial rounding rules are executed on the business side.
- [ ] Stable status codes are mapped to presentation labels.
- [ ] Dynamic data is escaped appropriately for its context.
- [ ] Multiple communication channels share the same business results.
- [ ] Separate tests exist for business calculations and display formatting.

## Conclusion

Display formatting answers how data is presented; business calculation answers which result or decision the application must produce. The View can format currency, dates and times, percentages, status labels, and layouts. The Model or business service must own calculations affecting pricing, taxes, entitlements, eligibility, and state. When business logic supplies structured results and the View only formats those results, the application reuses rules across channels more easily, tests cleanly, and makes UI changes safer.
