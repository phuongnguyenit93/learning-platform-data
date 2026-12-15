# Input from Mobile App: Identifying Trust Boundaries and Preventing Injection

## Learning Objectives

After this lesson, learners will be able to:

1. Point out untrusted data sources passing through an Android/iOS application, even when they do not appear in text input fields.
2. Distinguish mobile-side validation from server-side security checks and decisions.
3. Trace data flows from devices to APIs, services, and interpreters such as SQL, NoSQL, shell, templates, or AI systems.
4. Apply data validation, authentication, authorization, parameterized queries, and context-appropriate defenses.
5. Design test cases proving the API remains secure when requests are crafted outside the official app.

## 1. Why Is Input from a Mobile App Outside the Trust Zone?

Mobile apps often have controlled UIs: date pickers, numeric keypads, purchase buttons, registration forms, or fixed value lists. However, **the UI is not a server security boundary**. Request senders can use a modified device, an altered app binary, HTTP client tools, or custom scripts to craft requests that the normal UI would not allow.

For example, an order screen only allows entering a quantity from 1 to 10. That **does not prove** the server will only receive quantities in that range. The API might receive `quantity: -1`, a string instead of a number, an extra field `role: "admin"`, or a value containing query syntax. Mobile-side checks help users enter valid data and reduce accidental errors; the API must still independently verify data used for business processing.

In *injection prevention*, problems arise when data from a less-trusted zone enters a position with authority to interpret it as **control syntax**: SQL statements, NoSQL expressions, OS commands, LDAP/XPath, templates, HTML/JavaScript content, or instructions to a language model. The fact that data came from an app published on an app store does not eliminate that risk.

## 2. Identifying Boundaries and Data Handoff Points

```mermaid
flowchart LR
    A["User / QR / deep link / file / notification"] --> B["Mobile app"]
    B --> C["Public API"]
    C --> D["Authentication and authorization"]
    D --> E["Data validation / business logic"]
    E --> F["SQL / NoSQL / shell / template / AI"]
    F --> G["Data or output effects"]
    X["Custom client / modified request"] --> C
    classDef danger fill:#fff2e8,stroke:#dd7a42,color:#542b13
    class A,B,X,C danger
```

The diagram highlights three boundaries:

- **External source → app:** data from users, deep links, QR codes, clipboard, WebViews, downloaded files, and notifications may be controlled by another party. The app must treat them as input data.
- **App/device → API:** the server cannot implicitly trust body, query string, headers, cookies, filenames, submission timestamps, or device information. This is the most critical boundary for business controls.
- **Service → interpreter:** even after a request is authenticated, a data field must never automatically become part of a command, query, dynamic property name, or privileged instruction.

**Identity authentication does not equal trusting the data.** A legitimate account can still send malicious strings, attempt to access another user's resources, alter prices, or inadvertently upload injection-tainted content.

### Frequently Overlooked Input Sources

| Source | Examples | What to Check at the Boundary |
| --- | --- | --- |
| Input fields, pickers, filters | Keywords, quantity, date, `sort`, `page` | Type, size, value set; limit record count |
| JSON sent to API | `userId`, `orderId`, `price`, `role` | Schema, extra fields, user permission on the object |
| URLs and deep links | `https://app.example.com/redeem?code=...` | URL origin, parameter format; verify transaction on server |
| QR, NFC, clipboard, cross-app sharing | Promo code, URL, search text | Treat content as externally supplied |
| Push notifications and remote config | Campaign code, path, navigation params | Validate data before use; do not grant permissions based on notification content |
| Files and media | Filename, images, CSV, PDF, EXIF metadata | Size, actual type, content, access permissions, storage name |
| WebView and JavaScript bridge | JS messages calling native functions | Restrict page origin, bridge APIs, and passed data |
| Locally stored data, offline sync | Shopping cart, drafts, action queues | Can be modified before sync; re-verify on the server |
| Headers and device identifiers | `X-User-Id`, `X-Device-Id`, locale | Arbitrary headers do not prove identity or permissions |

A data location inside a component labeled "internal" does not create trust either. For instance, a deep link handed to the app by the OS, or a filename read by an upload library, can still carry content controlled by someone else.

## 3. Scenario 1: Modifying an API Request to Cause SQL Injection

Suppose the mobile app displays order history and calls `GET /orders/123`. A hastily written backend might build the query by concatenating the parameter into SQL:

```js
// UNSAFE: orderId is concatenated directly into SQL syntax.
app.get("/orders/:orderId", async (req, res) => {
  const sql =
    "SELECT id, owner_id, total FROM orders WHERE id = '" +
    req.params.orderId +
    "'";
  const result = await db.query(sql);
  res.json(result.rows);
});
```

The official app may only pass numbers, but another API caller can send a value like `' OR '1'='1`. When concatenated, the input alters the meaning of the query condition. Besides injection, the example above also lacks a check verifying whether the order belongs to the caller.

A safer approach combines **format validation**, **parameterized queries**, and **object-level authorization**:

```js
// Express + PostgreSQL example; requireAuth has verified
// token/session on the server and provides req.user.id.
app.get("/orders/:orderId", requireAuth, async (req, res, next) => {
  const rawId = req.params.orderId;

  // Assume order ID is a positive integer, up to 15 digits.
  if (!/^[1-9][0-9]{0,14}$/.test(rawId)) {
    return res.status(400).json({ error: "Invalid orderId" });
  }

  try {
    const result = await db.query(
      "SELECT id, owner_id, total FROM orders " +
        "WHERE id = $1 AND owner_id = $2",
      [Number(rawId), req.user.id]
    );

    if (result.rows.length === 0) {
      return res.sendStatus(404);
    }

    return res.json({
      id: result.rows[0].id,
      total: result.rows[0].total
    });
  } catch (error) {
    return next(error);
  }
});
```

In the safe code, `$1` and `$2` are placeholders handled by the PostgreSQL driver. The `rawId` value cannot become an SQL operator. The `owner_id = $2` condition is tied to the server-authenticated identity; the backend does not take `ownerId` from mobile-sent JSON or headers to decide order viewing permissions.

Format checking `orderId` helps produce clear error messages, but **does not replace** parameterization. Likewise, parameterization protects SQL syntax, but **does not replace** object-access permission checks. Both controls solve different problems.

## 4. Scenario 2: Valid JSON Can Still Carry NoSQL Operators

Phones sending JSON does not mean every value inside JSON is a simple string or number. For example, a login or account lookup API might have a dangerous query pattern:

```js
// UNSAFE if username is an object.
const account = await users.findOne({
  username: req.body.username
});
```

If the JSON parser accepts `{"username":{"$ne":null}}`, the `username` value becomes an object expressing a MongoDB query operator. This is **NoSQL operator injection**: the server allowed client-chosen data to alter the query structure.

For an endpoint expecting `username` to be a string, check the type before building the query:

```js
const username = req.body.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64 ||
  !/^[A-Za-z0-9_.-]+$/.test(username)
) {
  return res.status(400).json({ error: "Invalid username" });
}

const account = await users.findOne({ username });
```

Here the regex is an **illustrative domain rule** for a username allowing only certain characters; the same regex should not be applied to personal names, addresses, or free text. When building NoSQL queries, avoid passing raw `req.body`, condition objects, or client operators directly into query APIs. If the client sends filters, map each allowed field to a server-controlled query expression.

## 5. Scenario 3: Mobile Values Becoming Dynamic Syntax

Parameterization is generally used for **values** in SQL; placeholders cannot be relied upon to arbitrarily pick column names, table names, or `ORDER BY` directions. For instance, if the mobile app lets users choose `newest` or `oldest`, but the backend concatenates `sort` directly into SQL, the client can control part of the syntax.

Map external values to a fixed set of expressions:

```js
const allowedSort = {
  newest: "created_at DESC",
  oldest: "created_at ASC"
};

const sort = typeof req.query.sort === "string"
  ? req.query.sort
  : "newest";
const orderBy = Object.prototype.hasOwnProperty.call(allowedSort, sort)
  ? allowedSort[sort]
  : allowedSort.newest;

const result = await db.query(
  "SELECT id, total FROM orders WHERE owner_id = $1 " +
    "ORDER BY " + orderBy + " LIMIT $2",
  [req.user.id, 20]
);
```

The string concatenated into `ORDER BY` in this example always comes from two server-defined constants. The client merely picks a **business key**. Similarly, template names, paths, command options, LDAP attribute names, NoSQL sort fields, and report types must be mapped via an allowlist rather than directly using strings from the device.

## 6. Scenario 4: Deep Links and Data Passed from Other Apps

A user taps `https://app.example.com/redeem?code=SUMMER24`; the OS opens the app and passes the URL to an Activity. Even when using domain-verified Android App Links or iOS Universal Links, **the `code` parameter value is still external input**. Anyone can craft or share the link.

Android/Kotlin example allowing only the expected path and code format:

```kotlin
val uri = intent?.data ?: return
if (
    uri.scheme != "https" ||
    uri.host != "app.example.com" ||
    uri.path != "/redeem"
) return

val code = uri.getQueryParameter("code") ?: return
if (code.length !in 1..64 || !code.matches(Regex("[A-Za-z0-9_-]+"))) {
    return
}

// Forward code to the API. The backend must still verify:
// code exists, is not expired, applies to this account, and has remaining uses.
```

This is an app-side input filtering step to avoid processing malformed links or bad data. The server must check redemption eligibility, prevent duplicate use, and enforce permission rules. Never use `code` to concatenate SQL statements, open arbitrary file paths, or construct template names.

On Android, data from `Intent`, `extras`, deep links, and `exported` components must be checked according to the component's permissions and purpose. On iOS, data from URL schemes, Universal Links, pasteboards, and extensions must be treated the same way. For WebViews, expose only necessary content and JavaScript bridges; avoid letting untrusted pages invoke privileged native functions directly. Do not rely solely on domain name checks to decide whether page content is allowed to invoke all operations.

## 7. Avoid Confusing Channel, Device, and Data Trust

The following mechanisms are valuable, yet serve different goals:

| Mechanism | What Does It Protect? | What Does It Not Guarantee? |
| --- | --- | --- |
| HTTPS/TLS | Protects communication from eavesdropping or tampering in transit within its threat model | That the caller sends business-valid data |
| Token/session authentication | Identifies the session per server-verified authentication flows | That the caller has permissions for every `orderId` or `userId` sent |
| Certificate pinning | Strengthens resistance against certain HTTPS interception/tampering scenarios | That requests from a tampered device or app are trustworthy |
| Root/jailbreak detection, app attestation | Provides signals about device posture or app integrity | That all inputs are safe; API checks cannot be skipped |
| UI validation | Improves input UX and reduces accidental errors | That no one can send requests outside the UI |
| WAF/API gateway | Filters certain attack patterns and applies generic policies | Replacing parameterized queries or service-level authorization |

Do not delegate decisions about prices, permissions, quotas, resource ownership, or payment outcomes to mobile-asserted data. For instance, the client can send `productId` and `quantity`, while the server should look up the product price from an authoritative source, compute the total, and confirm payment status through a trustworthy process.

## 8. Designing Defenses at Each Consumption Point

A request-handling flow can be organized in this order:

1. **Limit requests at the edge:** set limits on body size, item count, JSON depth, file size, and request rate. Early limits prevent abnormal data from exhausting resources.
2. **Parse against schema and check types:** distinguish strings, numbers, booleans, arrays, and objects; check `null`, missing fields, duplicate fields (if parser permits), undeclared fields, and value ranges. Do not rely on implicit coercion such as `"0"`, `0`, and `false`.
3. **Normalize intentionally:** normalize only fields with clear rules. If paths or Unicode require normalization, validate the normalized value and avoid multiple decodes that cause checked values to differ from used values.
4. **Authenticate and authorize per operation:** verify identity server-side, check permissions for each resource, editable fields, and business state. Do not use client-declared `role`, `isAdmin`, `price`, or `ownerId` as decision sources.
5. **Protect the right sink:** use prepared statements for SQL; build NoSQL filters from schema; avoid shells when library APIs exist; if running processes, pass parameters as an argument list with shell disabled and an allowed command list; use context-safe LDAP/XPath/templating APIs.
6. **Protect outputs:** when text from mobile is displayed back, encode output for HTML/attribute/JavaScript/URL contexts; avoid `innerHTML` or disabling autoescape just because the source is mobile. For content passed to LLMs, separate user data from privileged instructions and control callable tools.
7. **Monitor and respond safely:** return consistent error codes without leaking queries or stack traces; log structured metadata needed to detect anomalies while restricting logging of tokens, passwords, sensitive data, or raw uncontrolled payloads.

**Validation and output encoding are not two names for the same control.** Validation decides whether a data field meets the input contract; parameterization keeps data from being interpreted as query syntax; output encoding protects when placing data into another display or execution context.

### Business Example: Submitting an Order from Mobile

Suppose the device sends:

```json
{
  "productId": "sku-42",
  "quantity": 2,
  "unitPrice": 1000,
  "userId": "another-user",
  "isAdmin": true
}
```

A well-designed API accepts only required fields like `productId` and `quantity`, rejects or ignores out-of-schema fields per explicit policy, obtains `userId` from the authenticated session, fetches `unitPrice` from the database, and calculates the total itself. Even if `productId` is a valid string, it must still be used as a **bound parameter value** in queries and checked for purchasability. If the client sends a negative, oversized, or mistyped `quantity`, the server must reject it before performing business processing.

For offline-synced data, the principle is unchanged. An order stored in SQLite on the phone can be modified before sending; the local storage timestamp is not proof of price, inventory, permissions, or transaction time. The server must re-evaluate conditions upon receipt or completion.

## 9. Testing by Bypassing the UI

Testing only through the mobile screen will not catch all trust boundary bugs. Use an authorized test environment, send requests directly to the API with appropriate test tokens and data, and observe both status codes and data impact.

| Test | Test Input | Expected Outcome |
| --- | --- | --- |
| Wrong type | `quantity: "2"`, `quantity: null`, `username: {"$ne":null}` | Schema enforces contract; objects do not become NoSQL operators |
| Out of range | `quantity: -1`, limit-exceeding values, very long strings | Returns validation error; does not record invalid transactions |
| Injection syntax | Strings with quotes and operators in `orderId` or search keywords | Treated as data or rejected by schema; query syntax unchanged |
| Owner tampering | Changing `ownerId`/`userId` or accessing another account's resource ID | Server uses real identity and blocks unauthorized access |
| Extra fields | Adding `role`, `isAdmin`, `discount`, `unitPrice` | Does not change privileges or authoritative values |
| Filter/sort | `sort` value or field name not in allowlist | Rejected or falls back to safe default |
| Deep link/file | URL with wrong host/path, long params, abnormal filenames | Client checks; server still rejects invalid actions |
| Request replay | Resending payment/redemption operations with same transaction ID | No duplicate recording if business logic requires uniqueness/idempotency |
| Resource control | Deep JSON, many items, large files, high request rate | Limits trigger and return appropriate errors |

When testing for injection, do not look only for error strings. An altered query returning HTTP 200 can still be a vulnerability. Also confirm that returned row counts, accessible resources, and database state are unaffected by unintended data. Testing should include endpoints invoked by deep links, notifications, WebViews, and offline sync, as they are often tested less thoroughly than main forms.

## 10. Scenario Exercise

A food delivery app sends `POST /coupons/apply` with JSON:

```json
{
  "cartId": "cart-831",
  "couponCode": "WELCOME",
  "discountPercent": 90,
  "customerId": "user-42"
}
```

Identify at least three trust boundaries and propose backend handling before calculating totals.

**Suggested Answer:** (1) Coupon codes can come from deep links or QR codes, so they are external input; validate format then verify the code on the server. (2) The entire body crossing from mobile to API is untrusted; take customer identity from the authenticated session and check permissions on `cartId`. (3) Queries for promotion data must be parameterized and schema-compliant; never pass the `couponCode` string directly into SQL/NoSQL. (4) `discountPercent` must be computed by the server from promotion rules, never taken from the client-sent value. (5) If business rules allow only one-time redemption, enforce concurrency control and replay protection.

## Takeaways

Input from a mobile app is **data passing through a device that the server does not fully control**. Every public API must be designed to hold up when requests bypass the official UI. Authentication identifies who sent the request; authorization decides which resources they can act upon; validation checks the data contract; and sink-specific controls prevent data from being interpreted as commands. Effective defense requires combining all of these layers at the exact trust boundaries.
