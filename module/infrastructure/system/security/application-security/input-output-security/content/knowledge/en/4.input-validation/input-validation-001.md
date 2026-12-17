# Syntactic Validation and Semantic Validation

Data entering an application via URLs, headers, cookies, JSON bodies, forms, uploaded files, or third-party APIs can be modified by the sender. Input validation is the first line of defense to determine whether data has the right shape and makes sense within the business domain. Two distinct questions need to be answered separately: **does the value conform to the syntax specified by the input interface?** and **is that value valid in the specific context of use?**

This lesson distinguishes syntactic validation from semantic validation, explains how to coordinate both validation layers at trust boundaries, and highlights the limits to maintain when data is used in queries, file processing, APIs, logs, or HTML output.

## 1. Two validation layers answer two different questions

**Syntactic validation** determines whether data conforms to the published structure, type, format, and grammar. It checks the representation of a value.

Examples:

- An order ID must match the pattern `ORD-` followed by digits.
- The `quantity` field must be an integer, not an arbitrary string, decimal number, or `null` value.
- A date must follow the ISO 8601 format supported by the API.
- The email field must conform to the email syntax rules chosen by the application.
- A JSON request must be parseable and contain the required fields with the correct types.

**Semantic validation** determines whether the parsed value is reasonable and permitted within the data domain, business rules, and current state. It checks the meaning of a value.

Examples:

- The start date must not be after the end date.
- The order quantity must be greater than 0 and must not exceed the order limit.
- The delivery date must fall within the timeframe supported by the service.
- A currency must be supported for the transaction being performed.
- A transfer must comply with the transfer limit and available balance at the time of recording.

A value can be syntactically valid yet semantically invalid. The string `2026-02-31` may match the `YYYY-MM-DD` format expression, but it is not a valid calendar date. The integer `9000` may be syntactically valid for a quantity field, yet exceed the order limit. Conversely, a value may make sense in the business domain but fail to be represented in the exact syntax required by the API—for instance, a date written in a local format when the API only accepts ISO 8601.

| Criterion | Syntactic validation | Semantic validation |
|---|---|---|
| Question | Does the data have the right structure and format? | Does the data make sense in this context? |
| Timing | After receiving and parsing the data | After obtaining parsed values; may require looking up business state |
| Scope | Types, required fields, grammar, format, length, enum/schema | Value ranges, cross-field relationships, business rules, resource state |
| Example | `quantity` is a positive integer per the schema | Quantity does not exceed inventory or order limit |
| Error outcome | Unparseable or schema mismatch | Parseable, but fails business conditions |

The boundary between the two layers sometimes depends on the API contract. For example, a value outside an enum may be treated as a schema error or a domain-value error. What matters is that the contract is clear, all processing layers apply it consistently, and errors are classified stably.

## 2. Define the input contract before validating

You cannot validate well if the application has not defined what data is accepted. For each endpoint or feature, describe the schema for every field:

- Field name and input location: path, query, header, cookie, JSON body, form, or file.
- Whether the field is required or optional, and whether `null` or empty strings are allowed.
- Data type and representation format.
- Minimum/maximum length, element count limits, and overall size.
- Accepted value set or grammar rules.
- Relationships with other fields and associated business rules.
- Policy for unsupported fields, duplicate fields, or default values.

Example contract for an order creation API:

| Field | Syntactic contract | Semantic condition |
|---|---|---|
| `customerId` | Identifier string matching pattern, bounded length | Customer account exists and is in a state permitted to transact |
| `items` | Array with at least one element; each element has `productId` and `quantity` with correct types | Product is available for sale; quantity is within limits for each product |
| `quantity` | Integer; does not accept decimals or mixed strings | Greater than 0 and does not exceed purchase limit |
| `currency` | Currency code string per schema, such as three uppercase letters | Currency is supported for the store and payment method |
| `deliveryDate` | Valid date in the API format | Falls within the supported delivery schedule |
| `note` | String with maximum length | Content is acceptable per product policy; must be contextually encoded when displayed |

Clearly distinguish field states: missing, `null`, empty string, and default value. They do not necessarily carry the same meaning. For example, omitting `deliveryDate` may mean using a default date, whereas `deliveryDate: null` may be a schema violation. Do not automatically coerce all values into strings or numbers via loose type casting, as that can erase distinctions the contract needs to enforce.

## 3. Syntactic validation: checking structure and representation

### Parse with standard parsers

Use platform or well-maintained library parsers to handle URLs, JSON, dates, MIME multipart, and complex formats. Avoid writing custom parsers using string splitting or regexes for an entire language.

For example, a JSON body must be parsed before checking the schema:

~~~javascript
let body;

try {
  body = JSON.parse(requestBody);
} catch {
  throw new BadRequestError("Malformed JSON");
}

if (body === null || typeof body !== "object" || Array.isArray(body)) {
  throw new BadRequestError("Expected a JSON object");
}
~~~

This snippet checks JSON syntax and top-level shape. It does not yet verify which fields are required, the type of each field, or business validity. Those checks need to be performed in subsequent steps.

Limit request size and element counts before or during parsing according to platform capabilities. Valid JSON that is still very large, deeply nested arrays, or extremely long strings can consume significant resources. Input validation must be paired with appropriate body size limits, timeouts, depth limits, and rate limits.

### Strict type and format checking

Do not rely on automatic type coercion to turn input into valid values. In JavaScript, expressions such as `Number(" ")`, `parseInt("12abc")`, or loose comparisons can produce unintended results. Strictly verify the input format before parsing.

For example, an API receiving a page number as a query string parameter:

~~~javascript
const pageValues = url.searchParams.getAll("page");

if (pageValues.length > 1) {
  throw new BadRequestError("page must appear once");
}

const rawPage = pageValues[0] ?? "1";

// Syntax: decimal digits, no sign, no exponent, no leading zero.
if (!/^[1-9][0-9]{0,4}$/.test(rawPage)) {
  throw new BadRequestError("Invalid page format");
}

const page = Number(rawPage);

if (!Number.isSafeInteger(page)) {
  throw new BadRequestError("Invalid page number");
}
~~~

Regular expressions only check syntax and representation length. They do not replace business-limit checks. For example, `99999` may match the format while the service's maximum page number is `5000`; that condition belongs to semantic validation.

For identifiers, use an explicit grammar such as uppercase letters, digits, and hyphens with bounded length. Avoid "fixing" a malformed string into another string by stripping unexpected characters and continuing processing. That approach can cause two different inputs to collapse into the same identifier or alter the meaning sent by the user.

### Checking fields, types, and duplicate elements

The schema must determine:

- Are any required fields missing?
- Do any fields have the wrong type, wrong nested structure, or exceed length limits?
- Are there unsupported fields that must be rejected?
- Are single-valued parameters duplicated?
- Are arrays within element count and element size limits?

For example, the query `role=user&role=admin` may be interpreted differently by different frameworks or intermediary components. If `role` is defined as single-valued, retrieve all values and reject when more than one value is present. If a parameter is truly a list, clearly define how ordering, duplicate elements, and maximum counts are handled.

JSON can also contain duplicate property names. Many parsers keep only one value, typically the last occurrence. If a signing system, security check, or gateway interprets JSON differently from the application, the data may be understood inconsistently. For sensitive contracts, choose a parser or validation layer with a clear policy on duplicate keys, and ensure all components interpret the payload the same way.

### Dates, times, numbers, and Unicode

A date string matching a format is not necessarily a valid date. Parse with a date-time library that enforces clear rules, validating the calendar date, time zone, and precision. If an API accepts timestamps, specify clearly whether UTC or an offset is expected, whether the unit is seconds or milliseconds, and how values without a time zone are handled.

Numbers also require attention to:

- Integer overflow or exceeding the safe range of the numeric type.
- `NaN`, `Infinity`, scientific notation, and unexpected negative signs.
- Floating-point inaccuracies when handling currency.
- Locale-dependent decimal separators or grouping separators.
- Large integers exceeding the precision of the data type.

For currency, use a decimal type or the smallest currency unit (such as cents) with clear bounds; do not rely on binary floating-point numbers for exact monetary comparisons.

Unicode can represent visually identical characters using different code points. If the application needs to compare Unicode identifiers, specify a normalization policy such as NFC and apply it consistently before uniqueness checks and lookups. Do not arbitrarily normalize every type of data: policies for usernames, free-form text, passwords, and identifiers may differ. Avoid using visual character appearance to conclude that two strings are the same identifier.

## 4. Semantic validation: checking value domains and context

After parsing and confirming the schema, the application checks whether the value makes sense within the business domain. Common checks include:

**Value domain:** quantity must be positive, percentages within the allowed range, dates not outside the supported timeframe, and state belonging to a valid transition set.

**Cross-field relationships:** start date must not be after end date; quantity times unit price must fit transaction limits; shipping address must be compatible with shipping method; at least one contact method must be provided.

**Referenced resources:** the referenced product, category, currency code, or configuration code must exist and currently be supported. An ID having valid syntax does not prove the corresponding resource exists.

**State and timing:** an order can only be cancelled when it is in a cancellable state; a coupon must be active at the time of application; an account must not be locked when the transaction is recorded.

**Business limits:** maximum quantity per order, transfer limit, attempt count, total value, storage quota, or query time range.

An example of checking a date relationship:

~~~javascript
const start = parseIsoDate(input.startDate);
const end = parseIsoDate(input.endDate);

if (!start || !end) {
  throw new ValidationError("Dates must be valid ISO dates");
}

if (start > end) {
  throw new ValidationError("startDate must not be after endDate");
}

const maxRangeDays = 31;
if (daysBetween(start, end) > maxRangeDays) {
  throw new ValidationError("Date range is too large");
}
~~~

In this example, the parser determines whether the two dates are valid by format and calendar. Ordering comparison and range limit are semantic conditions. The `daysBetween` function must be defined according to the calendar and time zone used by the business; do not assume a day is always 24 hours across all time zones.

### Semantic checks may require data state

Some conditions can only be determined by looking up current data. For example, a `productId` matches the pattern but the product is discontinued; a coupon code exists but has expired; a destination account exists but does not accept this transaction type.

These checks must be performed on the server against authoritative data sources. Client-supplied data such as `available=true`, `isAdmin=true`, `balance=1000000`, or `discount=50` is not proof of actual state. Compute or read state from trusted sources.

For conditions that can change concurrently, do not check once and write data after a delay. For example, checking inventory and then creating an order can suffer from a race condition if two requests buy the last item simultaneously. Apply database constraints, transactions, appropriate locks, or conditional updates to verify and record state consistently.

## 5. Validation does not replace authorization

Semantic validation can confirm that an `orderId` is well-formed, that the order exists, and that its state allows cancellation. However, that does not prove the sender has permission to cancel that order.

**Authorization** is an independent decision based on verified identity, roles, permissions, ownership relationships, tenant, and access policies. Do not use a client-supplied value such as `userId`, `tenantId`, `ownerId`, or `role` to determine the sender's permissions.

A secure processing flow typically requires:

1. Authenticating identity via a verified session or token mechanism.
2. Parsing and syntactically validating request data.
3. Semantically validating value domains and business rules.
4. Checking authorization for the specific resource and action.
5. Executing the operation inside a transaction or consistency mechanism when state may change concurrently.
6. Returning results with properly serialized/encoded output data.

The exact ordering may vary depending on architecture and anti-enumeration policies. For example, an API may check permissions before returning detailed errors about resource state to avoid disclosing whether a resource exists. Regardless of implementation order, validation and authorization must be two distinct decisions.

## 6. Combined example: creating an order

Suppose an API receives JSON:

~~~json
{
  "items": [
    { "productId": "P-1042", "quantity": 2 }
  ],
  "currency": "VND",
  "deliveryDate": "2026-12-20",
  "note": "Deliver during business hours"
}
~~~

The checks can be divided as follows:

| Step | Check | Type |
|---|---|---|
| Parse JSON | Body is valid JSON, size limits are met | Parsing / syntactic |
| Schema | `items` is an array; `productId` matches string pattern; `quantity` is an integer; `currency` is a valid code string | Syntactic |
| Schema | `deliveryDate` is a valid date in the API format; `note` does not exceed length | Syntactic |
| Date rules | Delivery date falls within the service-supported schedule | Semantic |
| Product rules | Product is currently on sale and quantity is within limits | Semantic |
| Currency rules | Store and payment method support VND | Semantic |
| Authorization | Current user is allowed to create an order for the relevant account/tenant | Access control |
| Persistence | Calculate price from server data and update inventory/order consistently | Business logic and transaction |
| Response | Serialize JSON; when rendering `note` in HTML, encode contextually | Output handling |

Condensed illustrative code:

~~~javascript
async function createOrder(request, currentUser) {
  const rawBody = await readBodyWithLimit(request, 64 * 1024);
  const input = parseJsonObject(rawBody);

  // Syntactic validation: schema, types, format, length.
  validateOrderSchema(input);

  // Semantic validation: dates, products, quantity, currency.
  const products = await loadProducts(input.items);
  validateOrderRules(input, products);

  // Authorization is a separate check step.
  authorizeCreateOrder(currentUser, input);

  // Check and record state together to prevent race conditions.
  return database.transaction(async (tx) => {
    const currentProducts = await tx.lockProducts(input.items);
    validateAvailability(input.items, currentProducts);

    const total = calculateTotalFromTrustedPrices(input.items, currentProducts);
    return tx.insertOrder({
      customerId: currentUser.customerId,
      items: input.items,
      currency: input.currency,
      deliveryDate: input.deliveryDate,
      total
    });
  });
}
~~~

The functions in the example represent separate responsibilities. `validateOrderSchema` does not look up permissions; `validateOrderRules` checks business rules; `authorizeCreateOrder` enforces access control; the transaction re-checks state-dependent conditions at the moment of writing. The total price is calculated from trusted server data rather than accepting a client-declared total.

## 7. Common mistakes and mitigations

| Mistake | Risk | Mitigation |
|---|---|---|
| Validating with regex alone | Misses nonexistent dates, invalid cross-field relationships, or invalid business state | Parse with an appropriate library, then perform semantic validation |
| Using loose type casting | Mixed-character strings, exponents, `null`, or special values get misinterpreted | Check strict grammar before type conversion |
| Validating on the client only | Users can bypass the UI and send requests directly | Perform authoritative validation on the server |
| Using character blocklists | Misses alternative representations and corrupts valid data | Define per-field schema/allowlists and reject invalid data |
| Silently rewriting invalid data into different data | Changes meaning or creates colliding identifiers | Reject invalid values; canonicalize only per defined rules |
| Treating a pattern-valid ID as a valid resource | Resource may not exist, be deleted, or be inactive | Look up and verify state on the server |
| Treating an existing resource as authorized for the sender | IDOR or cross-tenant access | Enforce authorization on every resource and action |
| Checking then writing later without concurrency protection | Race conditions allow exceeding inventory or limits | Transactions, constraints, or conditional updates |
| Relying on validation to prevent XSS/SQL injection | Valid data can still be dangerous at sinks | Parameterize queries and apply context-aware output encoding |
| Returning detailed internal errors | Leaks schema, data, or system internals | Return stable errors, limit details, and log under control |

Do not strip quotes, brackets, or special characters from every input expecting to make data safe. Those characters may be legitimate in names, notes, or text content. Validation decides whether data fits the contract; sanitization is only appropriate when intentionally accepting structured content such as rich-text HTML; output encoding protects where the data is used.

Even data that passes validation must still be used safely. SQL must use prepared statements or parameterized query APIs. OS commands should be invoked via APIs taking an executable and separate argument list, avoiding concatenating input into shell commands. HTML and HTML attributes require appropriate output encoding; JavaScript should not be constructed by concatenating data strings; JSON requires a standard serializer. For file uploads, check size, actual content type, structure, and storage rules; client-declared file extensions or MIME types are insufficient to prove a file is safe.

## 8. Handling validation errors and logging

Error responses should help clients fix requests without disclosing internal information. You can return a list of field-level errors, stable error codes, and concise messages. Example:

~~~json
{
  "error": "VALIDATION_FAILED",
  "fields": [
    {
      "name": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be within the allowed limit."
    }
  ]
}
~~~

HTTP `400 Bad Request` is commonly used for requests with invalid syntax or schema; `422 Unprocessable Content` may be used when the payload parses cleanly but fails processing rules. Status code conventions depend on the API contract; what matters is applying them consistently and never turning validation errors into `500` server errors.

Do not return stack traces, SQL queries, system paths, internal file contents, or sensitive account-verification details. When resource enumeration must be prevented, use a generic message for both nonexistent and unauthorized resources.

Logs should record the error code, endpoint, correlation ID, failed check type, and minimized information. Do not log access tokens, session cookies, passwords, full payloads, or unnecessary personal data. If logging part of an input for investigation, bound its length, mask sensitive data, and handle CR/LF so user data cannot forge log entries.

## 9. Implementation flow across trust boundaries

A workflow applicable to APIs, forms, uploads, and other inputs:

1. **Resource limits:** cap body size, field length, element count, nesting depth, parse time, and request rate.
2. **Parse with standard parsers:** determine structure for URL, JSON, multipart, or corresponding format; reject unparseable data.
3. **Intentional normalization:** canonicalize only when the contract defines equivalent representations, and do so in one unified layer before applying policies that depend on the canonical form.
4. **Syntactic validation:** check fields, types, grammar, format, length, required values, duplicate elements, and schema.
5. **Semantic validation:** check value domains, cross-field relationships, referenced resources, timing, state, and business limits.
6. **Authorization:** determine whether the sender is permitted to perform the action on the specific resource and tenant.
7. **Consistent execution:** use transactions or data constraints for state-dependent conditions that may change concurrently.
8. **Safe handling at sinks:** parameterize SQL, invoke processes safely, validate paths, sanitize rich text when needed, and encode output contextually.
9. **Controlled responses and logging:** return stable errors without leaking secrets, and log sufficient operational context while minimizing sensitive data.

Canonicalization must be coordinated across proxies, web servers, frameworks, and applications. Do not validate one representation and then use another representation after decoding or transformation. If one layer URL-decodes first and a subsequent layer decodes again, the validated string may differ from the string actually used. Clearly designate the layer responsible for parsing/normalizing and test equivalent encoded forms.

## 10. Testing matrix

Testing should cover both valid and invalid data at every layer:

| Category | Test data | Expected outcome |
|---|---|---|
| Missing fields | Missing required field | Recognizable schema error |
| Wrong type | String instead of number, object instead of array, unexpected `null` | Rejected per schema |
| Invalid grammar | ID with unexpected characters, malformed date, unexpected sign or exponent | Rejected during syntactic validation |
| Length boundaries | Empty string, exact max length, over max, very large payload | Accepted/rejected per published limits |
| Calendar values | Nonexistent date, timestamp missing time zone when offset is required | Rejected or handled per explicit time policy |
| Domain boundaries | Quantity 0, negative, at limit, over limit | Only values within the allowed domain are accepted |
| Cross-field rules | Start date after end date; total quantity exceeding limit | Rejected during semantic validation |
| References | Pattern-valid product ID that does not exist or is discontinued | Rejected per business state |
| Concurrent state | Two requests simultaneously buying the last item | Inventory not exceeded thanks to transaction/constraints |
| Access control | Valid ID belonging to another tenant | Rejected by authorization |
| Unicode | Canonically equivalent strings or visually similar characters | Normalization and uniqueness policies applied consistently |
| Injection and XSS | Schema-valid values containing special characters | Handled safely via parameterization and output encoding |
| Logging | Input containing CR/LF or tokens | Logs are not forged and secrets are not stored |

Boundary tests must run against the server/API, not just through the UI. Integration tests must confirm that proxies, gateways, and applications interpret requests under the same rules. Concurrency tests must confirm that business constraints hold when multiple requests update the same resource simultaneously.

## 11. Implementation checklist

- [ ] Input contract clearly defines required fields, types, formats, lengths, and quantity limits.
- [ ] Standard parsers are used for JSON, URLs, dates/times, and complex formats.
- [ ] Syntactic validation enforces strict checks without relying on loose casting or regexes in place of parsers.
- [ ] Semantic validation verifies value domains, cross-field relationships, state, and business rules.
- [ ] Missing, `null`, empty string, default values, and duplicate parameters each have explicit policies.
- [ ] All authoritative checks are executed on the server.
- [ ] Authorization is performed independently for identity, tenant, resource, and action.
- [ ] State-dependent conditions are protected via transactions, constraints, or conditional updates.
- [ ] Canonicalization is clearly defined, consistent across layers, and never double-decoded.
- [ ] Validated data is still properly parameterized/encoded for SQL, shell, HTML, JavaScript, URLs, JSON, and logs.
- [ ] Returned errors are stable and do not disclose stack traces, secrets, or internal details.
- [ ] Tests cover schema errors, semantic errors, boundary values, Unicode, cross-resource access, and concurrent requests.

Syntactic validation confirms data is represented according to the contract; semantic validation confirms values fit the business domain and context. Combining both layers with authorization, consistent state handling, and sink-level protections enables applications to control untrusted data from ingestion through execution and response.
