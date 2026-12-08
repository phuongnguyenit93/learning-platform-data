# Validating Data by Value Domain and Usage Context

## Learning Objectives

After this lesson, you will be able to:

1. Explain why data of the **right type** can still be invalid or unsafe for a specific operation.
2. Distinguish **syntax validation, value domains, business rules, and usage context**; identify trust boundaries requiring checks.
3. Design a pipeline of **parsing → purposeful normalization → validation → safe use** without silently altering data meaning.
4. Distinguish input validation from **parameterized queries, contextual output encoding, and authorization checks**.
5. Write and test a Java validation suite with clear boundary conditions, while explaining its limitations.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the qualities that determine whether source code is **reliable, understandable, and maintainable**. Security is an essential quality dimension: programs must reject data that violates contracts, prevent untrusted data from altering command semantics, and protect actions the caller is not permitted to perform.

A common mistake is asking only: **"Is this string valid?"**. A more accurate question is: **"Is this value valid for this specific field, business operation, and usage location?"**. The same string might be appropriate to display as a customer note, yet inappropriate as a product SKU, file path, or SQL table name.

## 1. Why Validate by Context?

Suppose an API receives three fields:

~~~json
{
  "sku": "SP-001",
  "quantity": 2,
  "note": "Deliver after 6 PM"
}
~~~

Both **sku** and **note** are strings, yet their contracts differ:

- **sku** is a product code: it may allow only unaccented Latin letters, digits, and hyphens, with a length limit; it must exist in the product catalog.
- **quantity** is an order quantity: it must be an integer within an allowed range, such as 1 to 100 per line item.
- **note** is a free-form message: it may contain Vietnamese, punctuation, mathematical symbols, and even **<** and **>** characters as literal text. However, when rendering note into an HTML page, the application must output it as **text**, not let the browser interpret it as HTML markup.

Simply checking that **quantity is an int**, **sku is a String**, or **note is non-null** is not enough. Conversely, banning all special characters in note to "prevent XSS" both corrupts valid data and fails to replace proper encoding during rendering.

### Four Layers of Questions

| Validation Layer | Question | Example |
| --- | --- | --- |
| **Type and structure** | Can the data be parsed according to the schema? | quantity is an integer, fields have expected types |
| **Value domain** | Does the value belong to the allowed set for this field? | quantity between 1–100, SKU matches published format |
| **Business rules and state** | Is the value valid for the product, account, time, and current state? | SKU exists, is still for sale, quantity does not exceed current limits |
| **Usage context** | When passing the value to a database, HTML, URL, shell, or file, is it handled safely under the target's grammar? | Parameterized SQL, contextually escaped HTML, restricted target URL |

A field can pass the first three layers and still pose danger if the last layer uses the wrong mechanism. For example, a completely valid customer note concatenated directly into unescaped HTML can cause the browser to interpret it as markup.

## 2. Value Domains Are More Than Length and Regex

A **value domain** is the set of meaningful values defined by a contract. It can be specified by data type, numeric range, enumeration, format, cross-field relationships, or reference data.

| Data | Potentially Appropriate Checks | What Must Be Clarified |
| --- | --- | --- |
| Item quantity | Positive integer with an upper bound | Is the limit per line, per order, or based on inventory? |
| Price | Non-negative, currency unit, allowed precision, reasonable bound | Does the server decide the price, or can the client submit one? |
| Product code | Character set, length, case rules, exists in catalog | Is the code case-sensitive? Are international codes allowed? |
| Delivery date | Valid date within supported window | Which timezone? Are there holidays or order cutoff times? |
| Order status | One of the defined states | Is transitioning from current status to new status allowed? |
| Email address | Structure and length per contract, consistent storage/comparison | How is ownership verified? Is internationalization supported? |
| Note | Length and appropriate control-character rules | Are newlines, emojis, or punctuation accepted? |
| Document access path | Document ID or valid path within granted scope | Can this path escape the permitted directory? |
| URL fetched by server | Scheme, host, port, network destination, and redirect policy | Is there a risk of unintended access to internal services? |

For example, both **0** and **-1** are valid **int** values, yet invalid when quantity must be positive. **999999999** is also an int, yet can exceed business processing capacity. Therefore, valid syntax is only the first step.

### Length Must Also Have a Unit

In Java, **String.length()** counts **UTF-16 code units**, not necessarily the number of characters a user sees. **String.codePointCount(...)** counts Unicode code points, yet a single displayed character (grapheme cluster) may comprise multiple code points.

When setting limits, know what you are protecting:
- Limit **bytes** to protect protocols, storage, or payloads.
- Limit **code units/code points** according to the field's contract.
- Limit **displayed characters** when closely matching input experience matters.

Never assume **100 characters** always occupy the same byte size, or that one visible character always corresponds to one code point. Rules affecting internationalized data should be clarified and tested with real examples.

## 3. Trust Boundaries: Where Does Data Come From?

Data does not become trustworthy simply because it passed through a Java layer or sits in a database. Origin and intended use determine trust.

~~~mermaid
flowchart LR
    A[Client or external system] --> B[Parse and validate structure]
    B --> C[Normalize per contract]
    C --> D[Validate domain and business rules]
    D --> E[Check permissions and state]
    E --> F[Application logic]
    F --> G[Database or external system]
    F --> H[HTML, JSON, or reports]
    G --> I[Re-read data when needed]
    I --> D
~~~

Notable boundaries include:

1. **HTTP requests, messages, imported files:** externally supplied data must be parsed against a schema and validated before causing side effects.
2. **Database:** data stored by older versions, migrations, or integrations may not satisfy current invariants. Do not assume every database record is unconditionally valid.
3. **Cache:** data may be stale or contain formats from an earlier application version.
4. **Configuration and environment:** misconfiguration can cause the application to call the wrong URL, apply wrong limits, or operate outside intended boundaries.
5. **Output to external systems:** the receiver's contract may differ; validate or map according to the destination's semantics.

Validation can occur across multiple layers with distinct roles:
- The intake layer rejects invalid **schemas** and formats.
- Domain models protect **invariants** close to the data.
- Application services check **context, permissions, and state transitions** before acting.
- Adapters perform **safe communication** with databases, HTML renderers, URL clients, or filesystems.

**Do not trust the client to self-assert facts only the server knows**, such as account balance, permission to update an order, or the official price at checkout. The client may send a value for reference or display, but the server must apply authoritative sources and business contracts when creating transactions.

## 4. Parsing, Normalizing, and Validating in a Clear Order

A sound input-handling pipeline typically includes:

1. **Parse:** read JSON, form, or protocol into data types; reject malformed structure, excessive size, or invalid format.
2. **Canonicalize/normalize when allowed by contract:** produce a uniform representation for checking and storage, such as trimming surrounding whitespace from a code or uppercasing a case-insensitive code.
3. **Validate value domain:** check character sets, length, numeric ranges, and cross-field invariants.
4. **Validate business context and permissions:** check existence, state, ownership, user limits, or current policy.
5. **Use safely at destination:** use parameterized APIs and encode according to the destination's exact grammar.
6. **Controlled response:** return clear errors without leaking secrets or sensitive internal strings.

### Normalization Must Be Purposeful

Suppose SKU codes are **case-insensitive** by rule: **" sp-01 "** can be normalized to **"SP-01"**. However, for passwords, digital signatures, one-time codes, or case-sensitive identifiers, arbitrarily trimming or changing case alters meaning.

**There is no single "sanitize string" step suitable for every field.** Some fields must remain untouched, some are normalized under explicit rules, and some should be rejected immediately if invalid.

### Be Careful with Multiple Representations

Unicode can represent the same visual character using different code point sequences. URLs and paths can also contain encoded characters, separators, or **..** segments that carry special meaning after decoding/normalization.

For data where representational equivalence affects permissions or identity, establish the **canonical representation at the right layer**, validate against that representation, and avoid "decode once to check, decode again to use" pipelines. Two components interpreting data differently can create validation bypasses.

Not all Unicode data needs NFC/NFKC normalization: **NFKC** can collapse compatibility characters into the same representation and alter intended meaning. Codes, person names, passwords, or signatures require explicit normalization contracts.

## 5. Java Example: Constructing Valid Business Input Before Pricing

Suppose an ordering API accepts **SKU**, **quantity**, and **note**. Illustrative contract:

- SKU consists of ASCII Latin letters, digits, hyphens, or underscores; the first character must be a letter or digit; max 32 characters. The system defines SKUs as case-insensitive and allows stripping surrounding whitespace.
- Quantity is an integer between **1–100**.
- Note is optional, at most **500 Unicode code points**, disallowing ISO control characters in this example. Punctuation, Vietnamese characters, **<**, and **>** are not banned just because they might appear in HTML.
- **Unit price must not be taken from the request as the source of truth**; the application looks up a trusted price table before calculating.

These are **hypothetical rules for learning**, not universal standards for every e-commerce system.

### Request Model and Domain Object

~~~java
import java.util.Locale;
import java.util.regex.Pattern;

public final class OrderInputValidation {
    private static final Pattern SKU =
            Pattern.compile("[A-Z0-9][A-Z0-9_-]{0,31}");
    private static final int MAX_QUANTITY = 100;
    private static final int MAX_NOTE_CODE_POINTS = 500;

    private OrderInputValidation() {}

    // Freshly parsed data at the HTTP boundary, not yet trusted.
    public record IncomingOrder(String sku, int quantity, String note) {}

    // Domain object protecting invariants even if constructed directly.
    public record OrderCommand(String sku, int quantity, String note) {
        public OrderCommand {
            if (sku == null || !SKU.matcher(sku).matches()) {
                throw new IllegalArgumentException("invalid normalized SKU");
            }
            if (quantity < 1 || quantity > MAX_QUANTITY) {
                throw new IllegalArgumentException("invalid quantity");
            }
            if (note == null
                    || note.codePointCount(0, note.length())
                            > MAX_NOTE_CODE_POINTS
                    || note.codePoints()
                            .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException("invalid note");
            }
        }
    }

    public static OrderCommand validate(IncomingOrder request) {
        if (request == null || request.sku() == null) {
            throw new IllegalArgumentException("missing order data");
        }

        // Only normalize SKU because the contract permits it.
        String sku = request.sku()
                .strip()
                .toUpperCase(Locale.ROOT);

        // Preserve note semantics; null means no note.
        String note = request.note() == null ? "" : request.note();

        return new OrderCommand(sku, request.quantity(), note);
    }
}
~~~

**Key points:**

- **IncomingOrder** represents freshly parsed data; **OrderCommand** represents only contract-compliant data.
- **OrderCommand**'s constructor protects invariants, so code creating the object directly cannot easily bypass checks.
- **Pattern.matcher(...).matches()** checks the **entire** SKU, not just a substring matching the regex.
- **Locale.ROOT** avoids machine-locale-dependent uppercasing; this is appropriate for ASCII codes defined as case-insensitive.
- For **note**, the code does not strip **<** and **>**. When displayed in HTML, the renderer must output note as contextually encoded text.
- Disallowing **ISO control** characters in note is an illustrative policy. A system supporting newlines/tabs may need a different policy while still handling output safely.

**Limitation:** In Java, some control or bidirectional display code points do not belong to the ISO control category. When an identifier or display field faces visual spoofing risks, additional context-appropriate Unicode/format-character policies are needed; the snippet above should not be treated as a complete defense against all deceptive character classes.

### Do Not Use Buyer-Submitted Unit Price as Source of Truth

The valid code above **does not confirm the SKU exists or that the customer is allowed to buy the product**. The application layer must check current state and authoritative data sources.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record PriceQuoteVnd(BigDecimal unitPrice) {
    PriceQuoteVnd {
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0
                || unitPrice.stripTrailingZeros().scale() > 0
                || unitPrice.compareTo(new BigDecimal("1000000000")) > 0) {
            throw new IllegalArgumentException("invalid VND unit price");
        }
    }
}

final class OrderPricing {
    static BigDecimal subtotal(
            OrderInputValidation.OrderCommand order,
            PriceQuoteVnd trustedQuote) {

        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(trustedQuote, "trustedQuote");

        return trustedQuote.unitPrice()
                .multiply(BigDecimal.valueOf(order.quantity()));
    }
}
~~~

**PriceQuoteVnd** should only be constructed from a trusted price list or service and subjected to data quality checks. In this example contract, VND amounts have no fractional part; using **BigDecimal** avoids binary floating-point inaccuracies of **double**. Real-world rules for limits, taxes, rounding, and multi-currency support must be defined separately.

If the client sends **unitPrice = 1000** while the server catalog says **120000**, the application must use the price confirmed by policy. The fact that input is a valid number does not prove **the client is authorized to decide the payment amount**.

## 6. Validation and Safe Handling at the Sink Are Two Different Things

A program can validate input strictly and still suffer from **SQL injection**, **XSS**, or unauthorized resource access if values are placed into the wrong context.

### 6.1. SQL: Use Parameterized Queries

The example below uses **PreparedStatement**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class ProductRepository {
    static Optional<String> findName(
            Connection connection, String sku) throws SQLException {

        String sql = "SELECT product_name FROM products WHERE sku = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, sku);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                        ? Optional.of(rows.getString("product_name"))
                        : Optional.empty();
            }
        }
    }
}
~~~

Here, **sku** is passed as a **value** separate from the SQL structure. Never concatenate input strings into part of a SQL statement.

**Even when SKU has passed regex validation**, still use parameterized queries. SKU formats can change, data may arrive via another path, and parameterized queries are the dedicated mechanism for SQL contexts.

Note: **?** parameters are generally for **values**, not directly replacing table names, column names, or SQL keywords. If part of the SQL structure must be chosen dynamically, select from an **allowlist of trusted identifiers**, rather than inserting a client-sent table name straight into SQL.

### 6.2. HTML: Encode Output Based on Insertion Position

Suppose a note is:

~~~text
Deliver to recipient <Floor 2>
~~~

This can be a valid note. If HTML is built by concatenation:

~~~java
// WRONG: concatenating untrusted text directly into HTML.
String html = "<p>" + note + "</p>";
~~~

the browser may interpret **<** and **>** as markup. The proper approach is using a **template engine with auto-escaping** or an output encoder designed for the **HTML text context**.

Not every position in HTML shares the same encoding rule:
- Text between HTML tags needs HTML text encoding.
- HTML attribute values need insertion and encoding tailored to attributes.
- URLs inside attributes also need policies for allowed schemes and destinations.
- Placing untrusted data directly into JavaScript, CSS, or script bodies requires specialized handling and is usually best avoided via safe APIs/templates.
- In the DOM, setting text with **textContent** differs fundamentally from **innerHTML**, which browsers parse as markup.

**Do not write a custom function replacing a few characters and treat it as XSS protection for all contexts.** Use APIs/frameworks with clear escaping contracts and prioritize separating data from code.

### 6.3. URLs: Parameter Encoding Is Not Enough to Protect Destinations

When inserting a value into a **query parameter**, use proper URL builders or component encoding. For example, Java's **URLEncoder** is intended for the **application/x-www-form-urlencoded** format, not as a universal encoder for entire URLs or paths.

More importantly, if the server accepts a client-supplied URL and fetches that resource itself, checking valid URL syntax or an **https://** prefix is insufficient. This poses **SSRF** risk: the application may be directed to internal network addresses or disallowed services.

A URL-fetching policy should consider:
- Allow only the **scheme, host, port, and purpose** truly needed.
- Validate resolved addresses and block disallowed network targets; account for both IPv4/IPv6 and DNS resolution changes.
- Handle redirects under strict control; never let redirects bypass host checks.
- Enforce timeouts, maximum downloaded size, and redirect counts.
- Never forward tokens or secret headers to untrusted destinations.

For an API that only needs a resource ID, the simpler and safer solution is usually **accepting the ID and letting the server pick the URL from trusted configuration**, instead of accepting arbitrary URLs.

### 6.4. File Paths: Avoid Naive String Checks

When a user selects a file, banning **"../"** strings is insufficient across all operating systems and encodings. If the business flow grants access to a set of files, prefer **application-managed file IDs** looked up within authorized scope.

When path composition is unavoidable, normalize and verify containment within the permitted directory, accounting for symbolic links, file changes between check and open (TOCTOU), OS permissions, and how the file-opening API behaves. Path validation still does not replace **checking the user's permission for that file**.

### 6.5. Shell, Search Expressions, and Templates

An input value may become a **command argument**, **regex pattern**, **search syntax**, or **template expression**. Safety rules depend on that destination:
- When running external processes, use APIs taking an **argument list** rather than concatenating strings into a shell command; avoid invoking a shell if unnecessary.
- When using user input as a **literal search string in regex**, consider **Pattern.quote(...)** or a restricted query interface instead of treating it as arbitrary regex.
- Limit size and complexity when accepting user-controlled expressions; a regex with excessive backtracking can exhaust CPU.
- With templates, separate data from executable expressions; do not evaluate user-submitted text as template source code.

**A generic "dangerous character" filter cannot protect all these contexts.** Using safe mechanisms at the **sink** is what matters.

## 7. Validation Differs from Authorization and Business Invariants

Consider a request:

~~~json
{
  "orderId": "O-2026-015",
  "newStatus": "CANCELLED"
}
~~~

Both fields may be structurally sound and validly formatted. Yet the system still needs to verify:

- Does the caller have permission to cancel **this specific order**?
- Does the order exist?
- Does the current status allow transitioning to **CANCELLED**?
- Does a shipped or paid order require a separate refund workflow?
- Is another request updating the same order concurrently?

These questions **cannot be solved with regex**. The application/domain layer must check ownership, permissions, and invariants at execution time, with appropriate concurrency controls.

### Do Not Trust Objects Validated Long Ago

A successful inventory check at time A does not guarantee stock remains available when saving the order at time B. Between the two steps, another transaction may have decremented inventory.

When correctness requires protecting state at update time, use **transactions, optimistic locking, conditional updates, or database constraints** depending on architecture. Initial validation provides fast feedback but does not handle concurrent conflicts on its own.

### Tie Permission Checks to Resources

A validly formatted user ID or order ID does not prove the caller can view or modify the target resource. Check **caller, action, and resource** together in the same context; this is a security boundary distinct from input validation.

## 8. Input Size, Count, and Complexity Must Also Be Bounded

Data can satisfy every format constraint yet still overload the system if it is too large or deeply nested.

Examples:
- JSON containing millions of elements.
- A valid string tens of megabytes long.
- A list of allowed IDs with unbounded item count.
- Search filters with deeply nested expressions.
- A small compressed archive expanding into massive data.
- A user-supplied regex causing abnormal processing time.
- Unbounded integers subsequently used to allocate arrays or loop.

Limits are needed at multiple points based on requirements:

| Boundary | Limits That May Be Needed |
| --- | --- |
| HTTP / message | Body size, field count, element count, nesting depth |
| Parser | Time, memory, and allowed parser features |
| Domain model | Length, numeric range, max item count, cross-field constraints |
| Database | Batch size, records per request, query limits |
| External service calls | Timeout, concurrency, response size, retry budget |
| Files / archives | File size, total decompressed size, actual content type |
| Search results | Pagination, cap on total returned data |

For instance, bounding **quantity** to 1–100 protects a single line item's rule. Yet a request can still carry millions of lines if the **line count** is unbounded. Limits must coordinate around the total work budget the system accepts.

### Be Careful with Numeric Operations

When parsing into **int** or **long**, the parser must reject out-of-range values rather than overflowing or silently wrapping to another number. When adding or multiplying integers, consider **Math.addExact**/**Math.multiplyExact** to detect overflow where business rules require. For monetary amounts, use models with clear units and rounding policies.

Not every "numeric-looking" value should be read into a **double**. A long all-digit order code is an **identifier** and should not be implicitly converted into a number lest leading zeros be lost; decimal money values should be modeled with exact precision requirements.

## 9. Write Clear and Safe Error Messages

Validation errors should tell the caller **which field is invalid** and **how to fix it**, without disclosing sensitive details.

Hypothetical response example:

~~~json
{
  "code": "INVALID_QUANTITY",
  "field": "quantity",
  "message": "Quantity must be between 1 and 100",
  "requestId": "req-abc123"
}
~~~

Guiding principles:

1. **Consistent error schema** across related APIs; clients should not have to parse message text to identify errors.
2. **Never return stack traces**, SQL, internal config, secrets, or entire requests on error.
3. **Do not reflect unencoded input** into HTML pages or public logs.
4. **Distinguish input errors from business/state errors** per the API contract; HTTP 400, 403, 404, or 409 carry distinct meanings depending on the case.
5. **Consider information-disclosure risks in detailed errors**, e.g., stating exactly which account/email exists may enable account enumeration in certain authentication flows.
6. **Do not silently fix invalid data with defaults** unless confirmed by business rules; silent failures are usually harder to investigate than explicit errors.

For an internal validator, throwing exceptions can be appropriate. At the HTTP boundary, translate exceptions into **controlled responses** with stable error codes. Avoid sending raw exception class names or environment details to callers.

## 10. Unit Tests: Protecting Value Domains and Boundaries

From the **OrderInputValidation** example, JUnit Jupiter (JUnit 5) tests can verify valid inputs, boundary values, and rejected inputs.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderInputValidationTest {

    @Test
    void normalizesAllowedSkuAndPreservesFreeText() {
        var input = new OrderInputValidation.IncomingOrder(
                " sp-01 ", 2, "Deliver to <Floor 2>");

        var command = OrderInputValidation.validate(input);

        assertEquals("SP-01", command.sku());
        assertEquals(2, command.quantity());
        assertEquals("Deliver to <Floor 2>", command.note());
    }

    @Test
    void acceptsQuantityAtBothBoundaries() {
        assertEquals(
                1,
                OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SKU-1", 1, null)).quantity());

        assertEquals(
                100,
                OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SKU-1", 100, "")).quantity());
    }

    @Test
    void rejectsQuantityOutsideTheDomain() {
        assertThrows(
                IllegalArgumentException.class,
                () -> OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SKU-1", 0, "")));

        assertThrows(
                IllegalArgumentException.class,
                () -> OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SKU-1", 101, "")));
    }

    @Test
    void rejectsSkuOutsideAsciiIdentifierContract() {
        assertThrows(
                IllegalArgumentException.class,
                () -> OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SẢN-PHẨM", 1, "")));
    }

    @Test
    void rejectsControlCharactersInNote() {
        assertThrows(
                IllegalArgumentException.class,
                () -> OrderInputValidation.validate(
                        new OrderInputValidation.IncomingOrder(
                                "SKU-1", 1, "\u0000")));
    }

    @Test
    void domainObjectCannotBypassInvariants() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderInputValidation.OrderCommand(
                        "SKU-1", -1, ""));
    }
}
~~~

Testing a **note containing < and >** is intentional: text data is allowed through business validation. HTML renderer tests at another layer must verify that content is **safely rendered** as text. Stripping special punctuation directly in the validator can lose valid data while still failing to prove safe rendering.

### Table of Cases to Consider

| Field | Typical Valid | Valid Boundary | Invalid | Context Scenarios |
| --- | --- | --- | --- | --- |
| SKU | **SP-01** | Exactly 32 characters | Empty, disallowed characters, length 33 | Well-formed SKU that does not exist |
| Quantity | 2 | 1 and 100 | 0, -1, 101, out-of-type-range numbers | Quantity exceeds inventory or account limit |
| Note | Vietnamese text | Exactly 500 code points | Exceeds limit, disallowed control chars | Rendered in HTML, JSON, PDF, or logs |
| Catalog price | 120,000 VND | 0 or max limit if allowed by contract | Negative, invalid fractions, over threshold | Historical pricing, tax, discounts, applicability permissions |
| Delivery date | Valid date | Earliest/latest supported date | Nonexistent date | Holidays, timezone, order cutoff time |

Unit tests verify validation logic; **integration tests** are needed for HTTP parsers, payload length, numeric binding, databases, HTML templates, or URL clients because those boundaries interpret data differently.

## 11. Security Testing Does Not Stop at "Input Rejected"

A test may prove that a **SKU containing a quote** is rejected. Yet if quotes are allowed in another field, that field must still be handled safely when entering SQL. Testing only "malicious" strings and asserting 400 does not prove the system prevents SQL injection in all cases.

Verification responsibilities should be split:

| Risk | Appropriate Test/Check |
| --- | --- |
| Negative or out-of-range quantity | Unit tests checking value domains |
| Syntactically valid SKU that does not exist | Application tests with stub catalog and integration tests with real catalog |
| Validly formatted order ID belonging to someone else | Authorization tests at application/API layer |
| Free text containing HTML markup | Render tests: output as escaped text, not executed as code |
| Values passed into SQL | Check parameterized adapters and query integration tests |
| Server fetching user-chosen URLs | Destination policy, resolution, redirect, and blocked-network tests |
| Many elements or oversized payloads | Limit checks at gateway/parser/application; suitable load tests |
| Two requests racing to update status | Concurrency tests and transaction/database constraints |
| Request price differs from server price | Tests ensuring price comes from trusted catalog |
| Do invalid inputs cause side effects? | Verify no order saved / no payment sent when validation fails |

Avoid concluding "validated enough, so every sink is safe." **Validation is a necessary condition in many flows, while safety at the point of use requires dedicated mechanisms**.

## 12. Common Validation Design Mistakes

### 12.1. Denylisting Keywords Instead of Defining Valid Data

For example, an API accepts a product ID and only blocks quotes, semicolons, or the word **SELECT**. That approach fails to express what a **valid product ID** is and easily misses other variants.

If an ID has a finite character set, a **contract-based allowlist** is usually clearer. However, do not force a rigid ASCII allowlist onto every string; person names and notes must support users' real languages.

### 12.2. Using the Same Regex for Every Field

A generic "safe" regex can accept semantically wrong values (an email used as a quantity) and reject valid data (accented names or punctuation). Bind validators to specific **domain types and usage points**.

### 12.3. Trying to Fix Every Input to Make It Valid

Automatically stripping unusual characters, truncating strings, or clamping negative numbers to 0 can hide bugs and create transactions the user never intended. Normalize only when **permitted by contract**; for genuine violations, report an error.

### 12.4. Validating Once in the UI and Trusting on the Server

UI validation gives fast feedback, yet clients can send requests directly, run outdated versions, or be modified. The server must enforce its own **contracts and permissions**.

### 12.5. Checking Format While Skipping Ownership Permissions

A validly formatted ID can still point to someone else's resource. Always verify **caller + action + resource** per policy, not just the ID string.

### 12.6. Decoding/Normalizing at Two Different Layers

One layer checks an unnormalized path or URL; the next layer decodes further and resolves to a different target. Unify where canonical representations are produced and ensure the exact checked semantics are what gets used.

### 12.7. Allowing Unbounded Data Sizes

A regex matching a string millions of characters long can still exhaust CPU/memory. Add **size, element count, depth, and processing cost** limits at the appropriate boundaries.

### 12.8. Treating a "Sanitized" String as Safe for All Destinations

Data safe to store as text in a database is not automatically safe to embed in HTML, URLs, JavaScript, or shell commands. Choose protections **according to the sink's grammar**.

### 12.9. Checking Only in Constructors While Deserialization Bypasses Invariants

Some frameworks/ORMs can take alternative instantiation paths or map legacy data. Never assume every value in the system was created through a validated constructor. Identify verification boundaries and test actual load/binding paths.

## 13. Practical Scenario: Order Creation API and Invoice Printing URL

A team builds an ordering API accepting:

~~~json
{
  "sku": "SP-01",
  "quantity": 2,
  "unitPriceVnd": 1000,
  "note": "Deliver to <Floor 2>",
  "invoiceUrl": "https://example.invalid/invoice"
}
~~~

The current flow performs:
1. Checks **quantity > 0** and **sku non-empty**.
2. Uses **unitPriceVnd** from the client to compute the total.
3. Saves note in the database and concatenates note directly into the confirmation email's HTML.
4. Server fetches **invoiceUrl** directly from the client-sent URL.
5. Does not check whether the user is allowed to purchase the product or apply a promotion.

### Questions to Analyze

1. Are the current checks sufficient for the value domains of SKU and quantity?
2. Should the client-supplied price be used for the transaction? Which data source has authority?
3. Does note need to ban **<** and **>** to prevent XSS?
4. What is the risk of **invoiceUrl**, even when it starts with **https://**?
5. At which steps must the system check permissions and state?
6. What tests would you write to verify results without creating real orders or sending real emails?

### Analysis Guide

**SKU and quantity:** define SKU character set/length, valid quantity range, nonexistent-SKU handling, and inventory rules. Validate when building the request and protect invariants at the business layer.

**Unit price:** the server must confirm prices against the active price table/policy. Client-supplied price may only serve for comparison or display if the product requires it, and should not be trusted for the payable total.

**Note:** store text per contract, then use an HTML template with appropriate **output encoding** to render it safely as text. Stripping punctuation can corrupt valid content without protecting other insertion contexts.

**URL:** consider removing the free-form URL field altogether; replace it with **invoiceId** and have the server retrieve the invoice from a trusted location. If fetching URLs is mandatory, SSRF policy must control scheme, host, resolved address, redirects, and resource limits.

**Permissions:** verify caller, resource, and action per policy. Before triggering side effects, check business invariants and state-transition conditions; concurrent writes may require transaction/locking constraints.

**Testing:** unit tests for boundary conditions; catalog-fake tests confirming only server prices are used; API tests checking permissions; renderer tests confirming note renders as text; HTTP client tests restricting destinations; database integration tests and parser limits. No single test type covers every risk.

## 14. Practice Exercises

### Exercise 1 — Choosing Value Domains

For **couponCode**, **customerName**, **deliveryDate**, **quantity**, and **note**, propose:
- Constraints checkable immediately during parsing.
- Constraints depending on business state.
- Places needing output-context handling.

*Hint:* Do not apply a single ASCII regex across coupon codes, person names, and notes; define value sets per each field's contract.

### Exercise 2 — Fixing a Flawed Validator

Consider the illustrative snippet:

~~~java
String sanitize(String input) {
    return input.replace("'", "")
                .replace("<", "")
                .replace(">", "");
}
~~~

A teammate wants to call **sanitize(...)** on every field before using it in SQL, HTML, and URLs.

Explain:
1. Why does the function above corrupt valid data?
2. Why cannot it replace parameterized SQL queries?
3. Why is the result not automatically safe for every HTML position?
4. How would you design validation and usage for **SKU**, **note**, and **URL**?

*Hint:* Define domain values separately and apply safe mechanisms at each **sink**. There is no "universally clean string" safe everywhere.

### Exercise 3 — Checking Boundaries and Counts

An API accepts **List<Integer> quantities**. Each element is 1–100, yet the API does not bound the list length. State the risks and propose tests for counts **0, 1, N, N+1**, along with element values **0, 1, 100, 101** per the chosen contract.

*Hint:* Bounding element domains does not replace bounding list size and total work. Choose N based on capacity and business needs.

### Exercise 4 — Normalization Can Introduce Bugs

System A treats customer codes **abC** and **ABC** as two distinct codes. System B uppercases all IDs before lookup.

Analyze what failures can occur, why **Locale.ROOT** does not fix this contract mismatch, and what needs testing at integration.

*Hint:* The issue lies in **whether identifiers are case-sensitive**, not just locale choice. Normalization is only right when domain policy allows it.

### Exercise 5 — Validation and Authorization

An API **GET /orders/{id}** only verifies that the ID is alphanumeric and exists in the database. Customer A sends customer B's ID and receives the data.

Explain why a valid ID is still unsafe and write pseudocode verifying **the caller has permission to read the corresponding order**. List tests for valid, nonexistent, and another user's requests.

## 15. Self-Check Questions

**Question 1.** If a value parses as an **int**, is it valid to use as quantity?

*Answer:* Not yet. Numeric range, business maximums, and contextual conditions like stock or limits are also needed.

**Question 2.** Is a note containing **<** and **>** inherently dangerous and required to be stripped?

*Answer:* No. If it is valid text, preserve the data per contract and encode it contextually when rendering into HTML.

**Question 3.** Is a SKU regex sufficient to prevent SQL injection?

*Answer:* No. SQL requires parameterized queries at the usage point; SKU validation protects business format.

**Question 4.** If the server checks that a URL has an HTTPS scheme, is it safe to fetch?

*Answer:* No. Host, resolved network destination, redirects, DNS, resources, and access permissions must still be controlled under SSRF policy.

**Question 5.** Does data validated on the frontend still need server-side validation?

*Answer:* Yes. The server is the boundary protecting actions and business data; the client is not a trusted source for contract compliance.

**Question 6.** Why is permission checking separate from format validation?

*Answer:* A resource with a validly formatted ID can still belong to someone else. Permissions depend on caller, action, resource, and state.

**Question 7.** Does Unicode normalization or case folding always make a system safer?

*Answer:* No. If identifier rules do not allow altering representation, normalization can change meaning or cause value collisions. An explicit contract is required.

## Key Takeaways

**Safe data validation must be grounded in value domains and usage context**. Define valid value sets per field, parse and normalize according to the contract, protect business invariants, and enforce permissions at appropriate boundaries. When passing data to SQL, HTML, URLs, shells, or filesystems, use **destination-specific safe mechanisms** rather than a generic string filter. Test boundary values, malformed data, input sizes, permissions, and side effects. This approach makes source code more reliable, easier to investigate when errors happen, and easier to change while preserving users' data semantics.
