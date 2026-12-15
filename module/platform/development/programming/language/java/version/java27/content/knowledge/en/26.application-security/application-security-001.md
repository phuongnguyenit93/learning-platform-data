# Trust Boundaries, Input Validation, and Data Limits

## 1. Why Must an Application Define Trust Boundaries?

A Java API can receive data from many sources simultaneously: JSON bodies, query parameters, HTTP headers, uploaded data, database results, queue messages, configuration, files, and responses from external services. All of them can contain abnormal, malformed, business-invalid values, or values crafted with the intent to exploit the system.

A **trust boundary** is the point where data crosses from a domain that the application **does not fully control** into a component granted authority to process it. The fact that data came over HTTPS, from an internal system, or was already stored in a database **does not by itself guarantee** that the data has the right shape and permissions for the current operation.

For example, consider an endpoint that receives an order creation request:

~~~text
POST /orders
Authorization: Bearer ...
Content-Type: application/json

{
  "productId": "PEN-01",
  "quantity": 2,
  "comment": "Deliver in the morning"
}
~~~

Before executing business logic, the system needs to know:

- Is the body within the allowed size and in the expected encoding/format?
- Do the fields have the right types, are they allowed to appear, and are they within limits?
- Does **productId** exist and belong to a product type permitted for ordering?
- Has the sender been authenticated and are they **authorized** to create an order for the requested account?
- Does the order creation operation exceed quotas, inventory conditions, or system resources?
- When displaying the comment, writing logs, or saving to the database, is the data handled according to the proper **output context**?

In Java 27, stable APIs such as **java.time**, **java.nio.charset**, **java.io**, **java.net**, **java.nio.file**, **java.util.regex**, and **java.sql** provide the foundation for building these boundaries. Practical security measures require combining multiple layers rather than relying on a single regex or a generic “sanitize” function.

## 2. Data Flow and Control Points Diagram

~~~mermaid
flowchart TD
    A["Client / service / file / message queue"] --> B["Ingress: byte limit, timeout, media type"]
    B --> C["Decode / parse in proper format"]
    C --> D["Schema + field allowlist + range/depth/count"]
    D --> E["Normalize per field policy"]
    E --> F["Business invariants"]
    F --> G["Authentication + authorization"]
    G --> H["Trusted application/domain object within contract scope"]
    H --> I["SQL / filesystem / HTTP / HTML / logs"]
    I --> J["Parameterized API / output encoding / egress limits"]
~~~

The diagram does not mean every application must place **authorization after validation** in a strict absolute order. For example, authentication should happen early to prevent unauthorized access or excessive resource usage; request size checks should be performed **before** parsing the body; object access permission checks must be applied **before** returning sensitive data.

What matters is that **each step has a clear contract**:

1. Control resources before making large allocations.
2. Parse into structured data.
3. Validate syntax, type, range, and structure.
4. Normalize **only when** business rules require it, and then re-check limits afterward.
5. Check business state and access permissions.
6. Use safe APIs for each data consumer.

Data that has been “validated” in layer A may still need to be checked again when used in context B: a filename that is valid for the UI **does not automatically become** an allowed filesystem path; a valid product name **does not automatically become** a safe SQL fragment.

## 3. Inventory of Data Sources Untrusted by Default

| Source | Examples | Typical Risks |
|---|---|---|
| HTTP request body | JSON/XML/form | Large payload, wrong types, deep nesting, extra fields |
| URL path and query | **/users/123**, **page=...** | Out-of-bounds values, differing canonicalization |
| HTTP headers | Host, Content-Type, forwarded headers | Spoofing, control characters, oversized values |
| Webhook/callback | JSON from a provider | Replay, invalid signature, schema changes |
| Database | Stored names, descriptions, configs | Stored XSS, data from legacy systems, out-of-band modifications |
| File upload | Filename, MIME, file bytes | Excessive size, spoofed format, malware, archive bomb |
| Message broker | Events and metadata | Producer out of contract, duplicate payloads, oversized payloads |
| Remote HTTP | JSON, ZIP, HTML data | Spoofed schema, SSRF, decompressed data expansion |
| Environment/config | Paths, resource limits | Misconfiguration, higher execution privileges than expected |
| CLI arguments | Commands, paths, filenames | Injection, argument confusion, abnormal workload |

“Internal” does not mean “trusted.” Data in a database or message queue may have been entered by a user earlier, written by another service version, or modified by operations staff.

**Trust is per attribute**, not a stamp applied to an entire object. For example, after validating a token, the principal identity can be trusted in the authentication context, but **quantity** sent by that very same principal must still be validated.

## 4. Writing an Acceptance Contract for Each Field

A good validator does not ask “does this string look dangerous?”, it asks **“what values are acceptable for this exact field?”**.

Example for the order creation endpoint:

| Field | Type After Parsing | Rules |
|---|---|---|
| **productId** | String | Required, 1–32 ASCII characters matching the defined ID pattern |
| **quantity** | Integer | Integer, from 1 to 100 |
| **comment** | String/null | Optional, maximum 500 Unicode code points and 2 KiB UTF-8 |
| **deliveryDate** | LocalDate | ISO date, within an allowed window |
| **deliveryType** | Enum | One of **STANDARD**, **EXPRESS** |
| **items** | List | Maximum 50 elements, each element validated independently |
| **metadata** | Object | Only declared keys allowed, with count and depth limits |

**The policy must clearly state:** whether null is valid, how whitespace-only strings are handled, which Unicode characters are allowed, which date/time ranges are valid, and the maximum limits at each layer.

Checking a string's length does not mean you need to forbid apostrophes, curly braces, or Vietnamese characters. For free-form descriptions, broad Unicode support may be needed, whereas for **technical identifiers** you can choose a small, fixed character set.

## 5. Allowlists Are Better Than Only Blocking Strings Considered Dangerous

**Allowlist validation** defines the set of acceptable inputs. **Denylist validation** tries to find and block unwanted cases, which usually lacks coverage and breaks easily when new variants appear.

For example, a product code allowing only unaccented uppercase Latin letters, digits, and hyphens:

~~~java
import java.util.regex.Pattern;

private static final Pattern PRODUCT_ID =
    Pattern.compile("[A-Z0-9](?:[A-Z0-9-]{0,30}[A-Z0-9])?");

static String requireProductId(String raw) {
    if (raw == null || raw.length() > 32
            || !PRODUCT_ID.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid product ID");
    }
    return raw;
}
~~~

**matches()** requires the entire string to match the pattern, not just a substring. Checking length **before running regex** helps reduce resource consumption on extremely long inputs.

For free-form fields like **displayName** or **comment**, a restrictive ASCII regex will reject valid data. Use appropriate rules for length, encoding, control characters, semantics, and Unicode normalization when needed.

**Validation is not a general-purpose sanitizer**: blocking single quotes in a username does not replace PreparedStatement; stripping **<** from a comment does not replace context-aware HTML output encoding.

## 6. Parsing, Validation, and Authorization Are Three Separate Concerns

Consider a request:

~~~text
GET /accounts/8021/orders
~~~

There are at least three different kinds of checks:

1. **Parse:** can segment **8021** be converted into a properly formatted account ID?
2. **Validation:** is the account ID within range and present in system data?
3. **Authorization:** does the authenticated principal **have permission** to view the orders of account 8021?

Even a completely valid account ID can belong to someone else. Validation **does not** solve **broken object-level authorization (BOLA/IDOR)**.

~~~java
long accountId = parseAccountId(rawAccountId);

// accountId is valid in type and range.
// Still must check permissions against the principal from the authenticated session:
authorization.requireCanReadOrders(principal, accountId);

// Only then query/return data within the permission scope.
~~~

The names **parseAccountId**, **authorization**, and **principal** merely illustrate the application's business layer. Do not take **userId** from the request body and treat it as the authenticated identity.

## 7. Validating Integers, Decimals, and Ranges

Do not just call **Integer.parseInt** and assume the value fits business requirements. After successful parsing, the number can still be negative, zero, or too large.

~~~java
static int requireQuantity(String raw) {
    if (raw == null || raw.length() > 3
            || !raw.matches("[1-9][0-9]{0,2}")) {
        throw new IllegalArgumentException("Invalid quantity format");
    }

    int value = Integer.parseInt(raw);

    if (value > 100) {
        throw new IllegalArgumentException("Quantity exceeds limit");
    }
    return value;
}
~~~

This example intentionally rejects signed numbers, non-ASCII digits, and numbers with leading zeros. **That is a contract choice**, not the only rule for every API.

For currency, **BigDecimal** helps avoid binary representation errors common with float/double:

~~~java
import java.math.BigDecimal;

static BigDecimal requirePrice(String raw) {
    if (raw == null || raw.length() > 12
            || !raw.matches("(?:0|[1-9][0-9]{0,7})\\.[0-9]{2}")) {
        throw new IllegalArgumentException("Invalid price");
    }

    BigDecimal value = new BigDecimal(raw);

    if (value.compareTo(new BigDecimal("1000000.00")) > 0) {
        throw new IllegalArgumentException("Price too high");
    }
    return value;
}
~~~

Some applications allow negative signs, fewer than two decimal places, or locale-specific number formatting; adjust the policy and data types rather than copying the example regex mechanically. Also check for **overflow**, magnitude, precision/scale, and out-of-range parsed data.

## 8. Dates and Times: Successful Parsing Does Not Mean Business Validity

**LocalDate.parse** checks format and calendar validity in common cases, but it cannot determine whether a delivery date satisfies business policy.

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;

static LocalDate requireDeliveryDate(
        String raw, LocalDate today) {

    if (raw == null || raw.length() != 10) {
        throw new IllegalArgumentException("Expected ISO date");
    }

    final LocalDate date;
    try {
        date = LocalDate.parse(raw);
    } catch (DateTimeParseException invalid) {
        throw new IllegalArgumentException("Invalid date", invalid);
    }

    if (date.isBefore(today) || date.isAfter(today.plusDays(30))) {
        throw new IllegalArgumentException("Date outside delivery window");
    }

    return date;
}
~~~

In the example, **today** is passed in so testing does not depend on wall-clock time. In a real service, you can inject a **Clock** and choose a **ZoneId** according to the contract.

If an *absolute timestamp* is required, use **Instant** or a type with an appropriate offset rather than accepting LocalDateTime and guessing the system time zone.

## 9. String Limits: UTF-16, Code Points, and Bytes

Java's **String.length()** returns the number of **UTF-16 code units**, not the number of UTF-8 bytes and not always the number of Unicode code points.

~~~java
import java.nio.charset.StandardCharsets;

String value = "A€😀";

System.out.println(value.length()); // 4 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 3
System.out.println(value.getBytes(StandardCharsets.UTF_8).length); // 8
~~~

Choose the right limit:

| Limit Type | How It Is Measured | Usage Example |
|---|---|---|
| UTF-16 code units | **String.length()** | Java API / specific data type constraints |
| Unicode code points | **codePointCount(0, length())** | A more meaningful text-length limit |
| UTF-8 byte length | **getBytes(UTF_8).length** | Byte-measured storage/protocol quotas |
| Grapheme clusters | Suitable Unicode segmentation library | Visible character length in UI |

**Code points do not equal user-perceived characters**: an accented letter can be formed by a base letter + combining mark; an emoji can also consist of multiple code points combined into a single rendered glyph.

For free-form text fields, it is usually best to combine **code point count** and **byte length**, rather than setting a single number and expecting it to protect memory, database columns, and UI layout all at once.

## 10. Charsets and Strict UTF-8 Decoding

If input bytes are not valid UTF-8, decoding with a *replacement* policy can substitute malformed bytes with **�**; that alters the data before validation.

For protocols requiring **valid UTF-8**, use **CharsetDecoder** configured to report errors:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] payload)
        throws CharacterCodingException {

    var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    return decoder.decode(ByteBuffer.wrap(payload)).toString();
}
~~~

~~~java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};

try {
    decodeUtf8Strict(invalid);
    throw new AssertionError("Expected invalid UTF-8 to fail");
} catch (CharacterCodingException expected) {
    System.out.println("Invalid UTF-8 rejected");
}
~~~

**Specify the charset explicitly at the byte ↔ text boundary**. Modern Java defaults to UTF-8 in many APIs, but specifying **StandardCharsets.UTF_8** makes the contract easy to verify, especially when integrating with legacy data sources or a library with different rules.

If you check byte limits before decoding, you prevent oversized payloads from being passed into a parser or decoder before enforcing limits. At the same time, note that normalized data can change in length, so some limits must be re-checked after that step.

## 11. Unicode Normalization and Canonicalization

Two strings can look identical while having different Unicode representations:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
~~~

If a **display identifier** needs consistent comparison, you can choose a **Unicode NFC** policy:

~~~java
import java.text.Normalizer;

static String normalizeDisplayName(String raw) {
    return Normalizer.normalize(raw, Normalizer.Form.NFC);
}
~~~

~~~java
String a = normalizeDisplayName(composed);
String b = normalizeDisplayName(decomposed);

System.out.println(a.equals(b)); // true
~~~

However, **normalization is not a sanitizer**. It does not protect SQL, HTML, shell, filesystem, or authorization. **NFKC** and compatibility forms can alter meaningful distinctions; do not apply them blindly to passwords, digital signatures, tokens, hash inputs, or content whose original bytes must be preserved.

**Rule:** Define the decoding/canonicalization order and normalization policy **per field**, then apply it consistently everywhere values are compared, stored, and keyed uniquely.

## 12. Why Enforce Limits Before Using Regex?

A validator that relies only on regex can be abused when given an extremely long input or a pattern with expensive backtracking. With **java.util.regex.Pattern**, you must care about both expression complexity and data size.

~~~java
import java.util.regex.Pattern;

private static final Pattern SLUG =
    Pattern.compile("[a-z0-9][a-z0-9-]{0,39}");

static String requireSlug(String raw) {
    if (raw == null || raw.length() > 40) {
        throw new IllegalArgumentException("Slug too long");
    }
    if (!SLUG.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid slug");
    }
    return raw;
}
~~~

In this example, the regex has a simple structure and is pre-bounded by character count. **Do not just add a regex timeout while keeping dangerous patterns**; design patterns to avoid overlapping alternatives that can backtrack excessively.

One anti-pattern is using nested quantifiers on unbounded input, such as **(a+)+**, when testing a very long near-matching string. This is a **Regular Expression Denial of Service (ReDoS)** risk.

Do not use regex to parse complex languages for which Java already provides standard parsers or dedicated libraries, such as **URI**, **JSON**, **HTML**, **XML**, or date/time formats.

## 13. Schemas and Limits for JSON or Structured Data

A syntactically valid JSON body can still violate the contract:

~~~json
{
  "quantity": 2,
  "items": [
    {"sku": "PEN-01", "quantity": 1}
  ],
  "role": "ADMIN",
  "unexpected": {"nested": {"more": []}}
}
~~~

Checks to define when configuring a parser or binding layer:

1. **Maximum body size** before parsing.
2. **Maximum nesting depth**, preventing deep structures that cause stack/memory exhaustion.
3. **Maximum number of array elements**.
4. **Maximum number of object properties**, where appropriate.
5. **Key and string value length limits**.
6. **Allowed field list**, required fields, and how unknown fields are handled.
7. **Exact data types**: integers must not be silently accepted as strings or floats.
8. **Behavior on duplicate keys**, such as two properties with the same name.
9. **Cross-field constraints**: total quantities, start/end dates, state.

**The JDK does not include a universal built-in JSON schema validator** for general applications. Choose a maintained parser/validator library and configure limits through the API of the exact version in use; do not guess framework method names.

**Mass assignment/overposting:** Do not bind all user-submitted fields directly into an entity containing sensitive attributes such as **role**, **ownerId**, **approved**, or **priceOverride**. Create DTOs containing only permitted input fields, and assign sensitive values from the server/domain.

## 14. Data Limits at the HTTP Ingress Layer

Before reading the entire request body into RAM, the system needs to cap the received size. Some switches may live in the load balancer, reverse proxy, web server, servlet container, or HTTP framework.

~~~text
Internet
  |
  v
Reverse proxy: total request size / header size / timeout / rate limit
  |
  v
Application server: body size / parser depth / field count / concurrency
  |
  v
Endpoint: schema / field value / business quota / authorization
~~~

Foundational rules:

- **Content-Length is sender-supplied metadata**: useful for early rejection, but it does not replace **counting the bytes actually read**, since it may be absent or fail to reflect all transfer conditions.
- Limit **HTTP headers** in both total size and individual header size.
- Set **request-read timeouts** and connection limits to prevent clients from trickling data and tying up resources for too long.
- Limit concurrent requests or queue backlogs; byte limits do not stop an overwhelming flood of small requests.
- Return statuses such as **413 Content Too Large** where appropriate at the HTTP boundary, while keeping technical details on the server side.

An API with small field limits cannot protect against a 1 GB body if the framework already buffers the entire 1 GB before running validation.

## 15. Reading an InputStream with Bounds in Standard Java

For small payloads, you can use **InputStream.readNBytes(n)** to read **at most n bytes**, rather than reading without bound.

~~~java
import java.io.IOException;
import java.io.InputStream;

static byte[] readBounded(InputStream input, int maxBytes)
        throws IOException {

    if (maxBytes < 0 || maxBytes > 1_048_576) {
        throw new IllegalArgumentException("Unsupported byte limit");
    }

    byte[] data = input.readNBytes(maxBytes + 1);

    if (data.length > maxBytes) {
        throw new IllegalArgumentException("Payload exceeds byte limit");
    }

    return data;
}
~~~

**Why read maxBytes + 1?** If you only read exactly `maxBytes`, you cannot distinguish a payload that hits the limit exactly from one that still has trailing data. The **(maxBytes + 1)**-th byte is the signal to reject.

The snippet above suits **small, checked limits**, not all large uploads:

- **readNBytes** can still block waiting for data from a slow source; **network-layer timeouts and read-rate limits** are still needed.
- It only guards byte size **before decompression/parsing**, not data that expands after decompression.
- The method does not close the InputStream: the caller must own and close the stream per contract.
- If streaming large files to disk, count **total bytes passed** and reject when the quota is exceeded instead of accumulating into a single byte[].
- Do not use a client-supplied **Integer.MAX_VALUE** to construct a limit; all quotas must be server-defined.

## 16. Counting Bytes When Streaming

When you do not want to hold the entire payload in RAM, you can use a loop with a fixed buffer:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

static long copyLimited(
        InputStream source,
        OutputStream target,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("Negative limit");
    }

    byte[] buffer = new byte[8192];
    long total = 0;

    while (true) {
        int n = source.read(buffer);
        if (n == -1) {
            return total;
        }
        if (n == 0) {
            continue;
        }

        if (n > maxBytes - total) {
            throw new IllegalArgumentException("Payload too large");
        }

        target.write(buffer, 0, n);
        total += n;
    }
}
~~~

The code checks **n > maxBytes - total** before incrementing to avoid overflow when summing the total, assuming **maxBytes** is non-negative and `total` stays within quota.

**Important regarding partially written data:** If the limit is exceeded mid-stream, part of the data may already have been written to `target`. For file uploads or data imports, use a **staging file**, and only commit/move it to the final location once all checks succeed. Ensure cleanup and transactions appropriate to the storage type.

In production systems, you must also limit **processing time, concurrent streams, temporary storage space, and decompressed output size**, not just input byte count.

## 17. Timeouts, Depth, Counts, and Computational Cost

A request that is small in byte count can still incur high cost via parameters that drive algorithmic work.

| Limit | Example | What Is Protected? |
|---|---|---|
| **Total request bytes** | 1 MiB for JSON | Memory / network ingress |
| **String length** | 500 code points | Abnormally long fields |
| **Item count** | 50 items/order | Loops and DB operations |
| **JSON nesting depth** | 20 levels | Parser/stack |
| **Page size** | 1–100 results | DB/query cost, response size |
| **Batch size** | 100 tasks | Queue / thread pool |
| **Request timeout** | Per SLO | Resources held for too long |
| **Concurrency limit** | Semaphore/pool | Saturation |
| **Decompressed bytes** | Separate quota | Zip/gzip bomb |
| **Archive entries** | Entry count cap | CPU, metadata, and file count |
| **Rate limit** | Per principal/tenant | Resource abuse over time |

These limits must be owned by the system and tuned from real measurements. **Do not treat example numbers as universal standards** for every product.

One commonly overlooked point: **a timeout only bounds how long one side waits**; it does not automatically ensure server work has stopped or side effects were rolled back. Cooperative cancellation, transactions, or idempotency are needed for write operations.

## 18. Rate Limiting and Quotas Differ from Input Validation

Validation checks whether a single request is valid in isolation; quotas and rate limits check **cumulative usage**.

For example: a request asking for 100 results is valid in page size, yet a client sending 100,000 requests/second can still overload the system.

Limits that can be applied:

- **Per request:** byte count, item count, maximum duration.
- **Per identity/tenant:** requests/minute, concurrent jobs, daily upload volume.
- **Per resource:** DB connections, queued tasks, retry attempts.
- **Global:** memory, disk, network bandwidth, and CPU.

Do not trust an IP address as a user's unique identifier: proxies, NAT, and shared environments can place many users behind one IP; conversely, one actor can use many IPs. Quotas typically need to combine **principal, tenant, API key, and infrastructure signals**.

When rejecting due to rate limits, the HTTP layer can use **429 Too Many Requests** per contract; retries/backoff must be controlled so they do not amplify load.

## 19. Protecting File Uploads

Filename, Content-Type, and file extension are all **metadata supplied by the uploader** and are insufficient to determine actual content.

Example policy for accepting images:

1. Authenticate the uploader and verify permission to use the feature.
2. Limit total request size and file size before writing.
3. Allowlist only genuinely required file types, rather than widening them arbitrarily.
4. Validate file structure with an appropriate parser/decoder; MIME headers and magic bytes are only part of the check.
5. Limit decoded dimensions and image-processing cost.
6. Generate the storage name **on the server**, rather than using the sender's filename to determine location.
7. Store in a location that is not automatically executed or publicly served by the web server.
8. Scan for malware or use scanning/sandboxing mechanisms suited to the risk level.
9. Enforce access control on stored files and set Content-Type when serving content.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

// uploadDirectory is configured by the application and protected by OS permissions.
Path target = Files.createTempFile(
    uploadDirectory,
    "upload-",
    ".bin"
);
~~~

Server-created temporary files reduce reliance on the client filename. However, you must protect the **target directory**, control access permissions, and delete the file if validation fails.

**Do not treat a .jpg extension or Content-Type: image/jpeg as proof that a file is definitely a valid image.** Polyglot files and complex parsers require appropriate defensive layers.

## 20. Zip Bombs, Decompression Bombs, and XML/Entity Expansion

A compressed payload of a few KB can decompress to hundreds of MB or more. Limiting byte size **before decompression** does not provide sufficient protection.

When processing ZIP/gzip and similar formats:

- Limit **compressed input bytes**.
- Limit **total decompressed bytes** and **bytes per entry**.
- Limit **entry count, nesting depth, and CPU time**.
- Control **entry paths** if extracting to a filesystem.
- Reject malformed, duplicate, or out-of-contract data.

~~~text
compressed bytes (limit A)
   |
   v
decompressor / parser
   |
   v
expanded bytes (limit B) + entry count + timeout
   |
   v
staging storage, commit only when valid
~~~

For XML, it is especially important to configure the parser to prevent **XXE (XML External Entity)** and entity expansion via the specific parser's API. Simply inspecting XML text with regex does not replace safe parser configuration.

Do not run uncontrolled decompression or image/PDF processing directly on request threads with broad OS privileges. For untrusted content and high-risk work, consider isolating execution and enforcing infrastructure-level resource limits.

## 21. SQL Injection: Data Must Be Parameters, Not Syntax

Length and format validation keeps data consistent, but **it is not the primary defense against SQL injection**. Data passed into SQL must be bound via **PreparedStatement**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static boolean hasOrder(
        Connection connection,
        long authenticatedAccountId,
        String orderId) throws SQLException {

    String sql = """
        SELECT 1
          FROM orders
         WHERE account_id = ?
           AND order_id = ?
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setLong(1, authenticatedAccountId);
        statement.setString(2, orderId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next();
        }
    }
}
~~~

Use **account_id** obtained from the authenticated principal, combined with business authorization checks to scope the data. Use parameter binding for **data values**, even when they have already passed validation.

Structural parts such as **table names, column names, and ASC/DESC** generally cannot be parameterized like values. If dynamic selection is needed, **map from a fixed list of choices to application-owned SQL strings**:

~~~java
static String sortColumn(String requested) {
    return switch (requested) {
        case "created" -> "created_at";
        case "total" -> "total_amount";
        default -> throw new IllegalArgumentException("Unsupported sort");
    };
}
~~~

**Do not concatenate `requested` directly into SQL**. Manually escaping quotes or blocking strings containing SQL keywords does not replace parameterization.

## 22. Path Traversal and Filesystem Boundaries

A user-supplied filename can contain **../**, OS path separators, or various encoding forms. Never let external input dictate arbitrary filesystem paths.

The simplest approach for uploads: **the server generates the filename**. If the business truly needs a **logical filename**, restrict it to an ID or basename with a fixed grammar:

~~~java
import java.nio.file.Path;
import java.util.regex.Pattern;

private static final Pattern FILE_KEY =
    Pattern.compile("[a-zA-Z0-9_-]{1,40}");

static Path resolveFileKey(Path trustedDirectory, String key) {
    if (key == null || !FILE_KEY.matcher(key).matches()) {
        throw new IllegalArgumentException("Invalid file key");
    }

    Path base = trustedDirectory.toAbsolutePath().normalize();
    Path target = base.resolve(key + ".data").normalize();

    if (!target.startsWith(base)) {
        throw new IllegalArgumentException("Outside storage root");
    }

    return target;
}
~~~

**This only illustrates a very narrow name set**. In real systems, lexical checks using `normalize`/`startsWith` do not fully protect against **symbolic links, symlink races, hard links, mount points**, or directory changes between checking and opening the file.

For sensitive operations, protect directories with OS permissions, use APIs that control symlinks and perform appropriate atomic create/move operations; where strict TOCTOU protection is required, consider **SecureDirectoryStream** when supported by the filesystem provider. Do not treat a single `Path` check as a security sandbox.

## 23. OS Command and Argument Injection

If the application must launch an external program, **do not concatenate input into a shell command string**.

~~~java
// Do not use:
// Runtime.getRuntime().exec("sh -c 'tool " + userInput + "'");
// or build "cmd /c ..." with user data concatenated directly.
~~~

For a well-defined target program, pass a **separate argument list** using `ProcessBuilder` and only invoke a reliably configured executable:

~~~java
import java.util.List;

ProcessBuilder builder = new ProcessBuilder(
    List.of(
        "/opt/app/bin/report-tool",
        "--format",
        "json",
        "--request-id",
        trustedRequestId
    )
);

// Not executed in this example.
~~~

**ProcessBuilder avoids a layer of shell tokenization when not invoking a shell**, but it does not by itself prevent **argument/option injection** if the target program interprets an argument value as an option, path, pattern, or script. Use a grammar/allowlist for each argument, the end-of-options marker **--** when supported by the program, and separate data from commands.

Restrict process privileges, resources, execution time, and which stdout/stderr contents are stored/logged. When a Java API can be called directly, it is usually safer and easier to test than invoking a shell.

## 24. SSRF: A Valid URL Is Not Necessarily an Allowed Destination

A syntactically valid HTTPS URI can still point to a disallowed host or redirect to an internal service. When the server fetches resources from a user-provided address, you must guard against **Server-Side Request Forgery (SSRF)**.

Key defensive conditions:

- Allow only necessary schemes, typically **https**, and only destinations on an **explicit allowlist** when the business allows it.
- Validate host/port against the contract rather than using unbounded suffix matching.
- Control the IPv4/IPv6 addresses actually connected to, including loopback, link-local, and private network addresses according to policy.
- Prevent **DNS rebinding** and cases where DNS is checked once but the HTTP client re-resolves on connect.
- Do not automatically follow redirects to new hosts/ports without reapplying the policy.
- Set timeouts, response byte limits, and concurrent connection limits.
- Maintain TLS hostname/certificate verification; never disable it to “get past” errors.

**Calling `InetAddress.getAllByName` beforehand and checking an IP is not enough**, because the client can re-resolve between check time and connection time. For external content fetching, use an **egress proxy/gateway or transport that enforces policy on the destination IP at connection time**.

This is why URI-layer validation must be combined with **network-layer controls**. A single API like **URI.create** is not an SSRF filter.

## 25. Output Encoding: Valid Data Can Still Cause XSS

A valid comment may contain **<**, **>**, **&**, or quotes because the user is writing natural content. When rendering the comment as HTML, the **HTML environment** has different interpretation rules than a Java String.

Therefore, when placing untrusted data into a browser:

- HTML text node → encode for HTML text context.
- HTML attribute → encode for attribute context and always quote attributes properly.
- JavaScript string / DOM → do not inject input directly into scripts; use JSON serialization / safe DOM APIs.
- URL → validate scheme and properly encode URI components.
- CSS → do not inject input into arbitrary CSS structures.

**There is no single escape function that is safe for all contexts.** Use a template engine with context-aware auto-escaping or a maintained output encoding library.

Illustrative example **only for HTML text nodes**, not to be used as a universal XSS function:

~~~java
static String escapeHtmlText(String value) {
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
~~~

~~~java
System.out.println(escapeHtmlText("<b>Hello</b>"));
// &lt;b&gt;Hello&lt;/b&gt;
~~~

Do not use this function for **href, onclick, style, JSON, or SQL**. If the product allows user-supplied rich HTML, use an **appropriate HTML sanitizer** combined with an element/attribute policy, rather than regex stripping a few tags.

## 26. Safe Logging and Avoiding Log Injection

When validation fails, a common mistake is logging the raw input and exception message verbatim. Input can contain **newlines, control characters, tokens, or personal data**.

~~~java
// Avoid logging the entire raw input directly:
// logger.warning("Bad value: " + rawRequestBody);
~~~

A log event should carry structured metadata:

~~~text
event=input_rejected
field=productId
reason=invalid_format
requestId=...
receivedLength=...
~~~

There is no need to record full **Authorization headers**, session cookies, passwords, tokens, or sensitive identifying data. If you truly must log a user-provided value, enforce a length limit and escape control characters per log format, while complying with data retention policies.

**Logs are not a free channel**: repeatedly rejected requests can also overload disk/CPU or create excessive metric label cardinality. Use sampling/rate limiting for appropriate events and monitor logging failures.

## 27. Public Error Messages vs. Internal Errors

A system should distinguish:

- **400 Bad Request:** syntax/type/field mismatch against the input contract.
- **413 Content Too Large:** body exceeds the enforced limit.
- **401/403:** authentication or authorization failure, depending on context.
- **409/422:** state conflict or business rule violation, per API contract.
- **429:** rate limit exceeded.
- **500/503:** internal error or unavailable dependency.

Do not assume every `IllegalArgumentException` from any layer means the client sent bad input. An `IllegalArgumentException` raised inside an internal algorithm can also be a bug.

Example structured response:

~~~java
record PublicError(
    String code,
    String message,
    String requestId
) {}
~~~

The API can return **code = INVALID_PRODUCT_ID** and a message helpful enough to fix the request, while **not returning stack traces, SQL statements, local paths, secrets, or parser internals** to the client.

On the server side, preserve the cause chain and safe metadata for investigation. For the HTTP Problem Details format chosen by the system, maintain stability and classify public fields properly.

## 28. Do Not Rely on a “validated = true” Flag

An object validated at the transport layer may still contain data requiring further checks before being used in a specific action.

For example:

~~~text
Input: valid product ID
   |
   v
Domain: does the product exist?
   |
   v
Authorization: is this account allowed to order that product?
   |
   v
Business: are quota and inventory sufficient?
   |
   v
Storage: PreparedStatement + transaction
~~~

Distinguish types at each stage:

- **RawRequest**: data sent by the client.
- **ValidatedCommand**: satisfies schema and input limits.
- **AuthorizedAction**: has an appropriate principal and resource scope.
- **DomainResult**: business outcome with transactions and invariants applied.

It is not necessary to create a separate class for every state in every application. What matters is **never mixing** self-declared user data with server-trusted information and never treating any validator function as granting any kind of access permission.

## 29. Designing DTOs to Accept Only Necessary Data

Records provide a concise, modern way to express request data in Java:

~~~java
import java.util.Objects;

record CreateOrderRequest(String productId, int quantity, String comment) {
    CreateOrderRequest {
        Objects.requireNonNull(productId, "productId");

        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("Quantity out of range");
        }
    }
}
~~~

However, the constructor here is **not enough** to guarantee the full security contract: you still need to check the `productId` grammar, `comment` length, permission conditions, and body limits before binding.

Separate classes should exist for **server-owned fields** such as user role, tenant ID, or approval status; do not accept them automatically from client JSON without an explicit mapping/authorization mechanism.

For immutable data, remember that records are only **shallowly immutable**. If a component holds a mutable `List`, copy it with **List.copyOf** and validate the elements to prevent external code from mutating the list after validation.

## 30. Complete Standalone Example Without Networking: Bounded UTF-8 + Command Validation

The example below uses only standard Java APIs and runs standalone on JDK 27. It demonstrates **byte limits before decoding**, **strict UTF-8**, **Unicode NFC**, **product ID allowlist**, **quantity range**, and **title limits after normalization**.

Save as **InputBoundaryDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.regex.Pattern;

public class InputBoundaryDemo {
    static final int MAX_BODY_BYTES = 1024;
    static final int MAX_TITLE_CODE_POINTS = 60;
    static final int MAX_TITLE_BYTES = 240;

    private static final Pattern PRODUCT_ID =
        Pattern.compile("[A-Z0-9](?:[A-Z0-9-]{0,30}[A-Z0-9])?");

    record OrderCommand(String productId, int quantity, String title) {}

    static byte[] readBounded(InputStream input, int maxBytes)
            throws IOException {

        if (maxBytes < 0 || maxBytes > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Invalid byte limit");
        }

        byte[] bytes = input.readNBytes(maxBytes + 1);

        if (bytes.length > maxBytes) {
            throw new IllegalArgumentException("Body too large");
        }
        return bytes;
    }

    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {

        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    }

    static String requireProductId(String raw) {
        if (raw == null || raw.length() > 32
                || !PRODUCT_ID.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        return raw;
    }

    static int requireQuantity(String raw) {
        if (raw == null || raw.length() > 3
                || !raw.matches("[1-9][0-9]{0,2}")) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        int quantity = Integer.parseInt(raw);
        if (quantity > 100) {
            throw new IllegalArgumentException("Quantity too high");
        }
        return quantity;
    }

    static String requireTitle(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing title");
        }

        String title = Normalizer.normalize(raw, Normalizer.Form.NFC);

        if (title.isBlank()
                || title.codePointCount(0, title.length())
                    > MAX_TITLE_CODE_POINTS
                || title.getBytes(StandardCharsets.UTF_8).length
                    > MAX_TITLE_BYTES
                || title.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Invalid title");
        }

        return title;
    }

    static OrderCommand validate(
            String productId, String quantity, String title) {

        return new OrderCommand(
            requireProductId(productId),
            requireQuantity(quantity),
            requireTitle(title)
        );
    }

    public static void main(String[] args) throws Exception {
        OrderCommand accepted = validate(
            "PEN-01", "12", "Ca\u0300 phê"
        );

        System.out.println(
            accepted.productId() + " x" + accepted.quantity()
                + ": " + accepted.title()
        );

        byte[] validBody = "Xin chào".getBytes(
            StandardCharsets.UTF_8
        );

        try (InputStream input = new ByteArrayInputStream(validBody)) {
            String decoded = decodeUtf8Strict(
                readBounded(input, MAX_BODY_BYTES)
            );
            System.out.println("Decoded: " + decoded);
        }

        try {
            validate("PEN-01", "101", "Sản phẩm");
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("Oversized quantity rejected");
        }

        try (InputStream input = new ByteArrayInputStream(
                new byte[] {(byte) 0xC3, (byte) 0x28})) {
            decodeUtf8Strict(readBounded(input, MAX_BODY_BYTES));
            throw new AssertionError("Expected malformed UTF-8");
        } catch (CharacterCodingException expected) {
            System.out.println("Malformed UTF-8 rejected");
        }

        try (InputStream input = new ByteArrayInputStream(
                new byte[MAX_BODY_BYTES + 1])) {
            readBounded(input, MAX_BODY_BYTES);
            throw new AssertionError("Expected byte-limit rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("Oversized body rejected");
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 InputBoundaryDemo.java
java InputBoundaryDemo
~~~

Expected output:

~~~text
PEN-01 x12: Cà phê
Decoded: Xin chào
Oversized quantity rejected
Malformed UTF-8 rejected
Oversized body rejected
~~~

**Limitations of the demo:** It does not implement an HTTP server, JSON parser, authentication, authorization, rate limiter, or storage system. It also does not bound `InputStream` read time or handle complex streaming files. In a real application, those parts must be placed at the proper infrastructure boundaries and integration-tested.

## 31. Testing Input Boundaries for Attacks and Mistakes

To avoid testing only the happy path, group tests into categories:

**Size and structure:** 0-byte body, body at exact limit, 1 byte over limit, empty array, oversized array, overly deep object, duplicate keys, unknown fields, null/missing fields, extremely long strings, multiple concurrent requests.

**Data types:** negative numbers, zero, above-max numbers, numbers exceeding `long`/`int`, decimals in integer fields, `NaN`/`Infinity` if the parser allows them, nonexistent dates, out-of-range dates, undeclared enums.

**Text/Unicode:** malformed UTF-8, unpaired surrogates, names with combining marks, NFC/NFD, multi-code-point emojis, newline/CR/LF, bidirectional control characters, and valid Vietnamese values.

**Cross-context:** quotes in SQL values, HTML strings in comments, paths with separators, URLs with redirects, arguments starting with **-**, log values containing newlines. The goal is to ensure **APIs are safe at the sink**, not merely that “the validator rejects weird strings.”

**Resource exhaustion:** large uploads, expanding zips, long near-matching regex inputs, slow-drip requests, infinite retries, multi-task fan-out, and temporary disk quotas.

**Authorization:** resources belonging to other users/tenants, tokens lacking permissions, client-modified `ownerId` fields, and operations in invalid states.

Tests should verify **explicit rejection behavior**, not merely expect an arbitrary exception. For sensitive boundaries, supplement with property-based testing, fuzz testing, and resource consumption observation in a controlled environment.

## 32. Anti-Patterns to Avoid

| Anti-pattern | Harm | Better Approach |
|---|---|---|
| “The frontend already validated it” | Clients can be modified/bypassed | Validate on the server |
| Unconditionally trusting internal data | Stored malicious data, schema drift | Validate at every ingestion boundary |
| Regex blocking a few “dangerous” words | Incomplete coverage, rejects valid data | Field-specific allowlist + safe sink API |
| Reading the whole body before checking byte count | Memory/CPU exhaustion already occurred | Limit before parse/read, with streaming quotas |
| Trusting Content-Length completely | Header may be missing/insufficient | Count actual bytes received |
| Checking only Java char count | Wrong for UTF-8, emojis | Limit code points and bytes per goal |
| Unconditionally normalizing everything | Alters meaning/signatures/tokens | Per-field Unicode policy |
| Unbounded/complex-backtracking regex | ReDoS | Bound input and use simple patterns |
| Binding requests directly to sensitive entities | Overposting | Dedicated DTOs with field allowlists |
| SQL string concatenation after validation | Injection when sink interprets syntax | PreparedStatement / binding |
| Building URLs from input then making HTTP calls | SSRF, redirects to internal networks | Host allowlist + connection-time egress control |
| Treating Path normalization alone as safe | Symlink/race issues remain | Server-owned names, OS permissions, safe file operations |
| Trusting uploaded filename/MIME | Spoofed formats or dangerous execution | Server-generated names + parser/quotas |
| Limiting only compressed ZIP bytes | Decompression bomb | Limit both compressed and expanded bytes |
| Logging full body on rejection | Secret exposure, log injection, and DoS | Structured metadata + redaction |
| Returning stack traces/SQL errors to clients | Implementation leakage | Stable public error codes |
| Using validation instead of authorization | IDOR/BOLA | Object-level authorization per principal |
| “Passed validation = safe everywhere” | Output contexts differ | Contextual encoding / parameterized APIs |
| Setting only per-request limits | Abuse via many small requests | Rate limits / concurrency / quotas per identity |

## 33. Practice Exercises

**Exercise 1 — Field contract.** Design a DTO for an order request with at most 20 products. Specify which fields come from the client, which are server-assigned, item count limits, quantity values, and business conditions.

**Exercise 2 — Unicode.** For a string containing Vietnamese text, emojis, and combining marks, print **String.length()**, **codePointCount**, and UTF-8 bytes. Set appropriate limits for a display name, and test both NFC and NFD.

**Exercise 3 — Streaming byte limit.** Write a function that accepts at most 8 KiB, rejects a payload just 1 byte longer, and decodes UTF-8 in `REPORT` mode. Explain why a network read timeout is still necessary.

**Exercise 4 — JSON parser.** With the JSON library your project uses, configure limits for nesting depth, string length, number length, and array size using the library's API. Add tests for duplicate keys and unknown fields.

**Exercise 5 — SQL.** Write a query filtering orders by authenticated account ID and request product ID using `PreparedStatement`. Allow sorting by two fixed columns; never concatenate client sort text into SQL.

**Exercise 6 — File upload.** Build a staging workflow with server-generated filenames, byte quotas, format parsing, and cleanup on failure. Consider symlinks, out-of-directory paths, and OS permissions.

**Exercise 7 — SSRF.** Design a service that downloads images from administrator-configured hosts. Describe how to handle DNS rebinding, IPv4/IPv6, redirects, size limits, timeouts, and egress policies.

**Exercise 8 — Output encoding.** Using the same comment string, demonstrate different handling when placed into HTML text, an HTML attribute, a JSON body, a SQL parameter, and a log event. Do not use a single shared escape function.

**Exercise 9 — Resource quota.** A tenant sends 5,000 valid requests per second, each only 1 KiB but spawning 100 background jobs. Design rate, concurrency, and queue limit policies that prevent unbounded system growth.

## 34. Input Boundary Security Checklist for Java 27

- [ ] Identified all sources and **trust boundaries**.
- [ ] Do not assume HTTPS, internal services, or databases certify data as fully trustworthy.
- [ ] Defined type, format, nullability, range, count, and field allowlist contracts for each input.
- [ ] Bounded **request bytes before parsing/deserializing**.
- [ ] Controlled header size, body size, read timeout, and concurrency.
- [ ] Chosen charset policies; reject malformed UTF-8 when accuracy is required.
- [ ] Do not confuse UTF-16 length, Unicode code points, graphemes, and byte length.
- [ ] Defined explicit per-field Unicode normalization policies where needed.
- [ ] Bounded length before regex and avoided ReDoS-prone structures.
- [ ] Configured parser limits for nesting depth, array/object size, and number/string length.
- [ ] Rejected disallowed fields and prevented mass assignment into sensitive entities.
- [ ] Enforced limits on total tasks, batch size, memory, disk, and post-decompression resources.
- [ ] Separated validation from **authentication and authorization** by principal/resource.
- [ ] Used **PreparedStatement** and binding for SQL data values.
- [ ] Applied context-appropriate output encoding when rendering user content.
- [ ] For filesystems, used server-owned filenames, OS permissions, and appropriate symlink/race protections.
- [ ] For command execution, avoided shell string concatenation and controlled options/arguments.
- [ ] For outbound HTTP, enforced connection-time SSRF policies, redirect revalidation, and timeouts.
- [ ] Never trusted file extensions, MIME headers, or a single magic byte check as sufficient to accept a file.
- [ ] Avoided logging tokens, passwords, full request bodies, or unnecessary sensitive data.
- [ ] Provided stable public error codes without leaking stack traces or sensitive technical details.
- [ ] Tested exact limits, 1 unit over limit, null values, unusual Unicode, and malformed inputs.
- [ ] Included integration tests for high load, timeouts, concurrency, authorization, and dangerous sinks.
- [ ] Monitored rejection rates, memory, queues, I/O, and consumed resources.

**Conclusion:** Input security in Java 27 is not about writing one function to strip dangerous characters. You must determine **who controls the data**, **what operation is about to consume it**, and **how many resources the system is allowed to spend**. Per-field validation, pre-parse quotas, authentication/authorization boundaries, and context-aware output APIs together form a defense-in-depth system. Even when data is syntactically valid, security decisions and limits at the point of consumption must still be enforced.

## References

- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): field allowlists, syntax/semantic validation, Unicode, input limits.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): request size, parser/regex complexity, timeouts, rate/concurrency limits.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): filenames, Content-Type, storage, file types, and quotas.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries and SQL identifier allowlists.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-aware output encoding and HTML sanitization.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): allowlists, IP validation, DNS rebinding.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging and data to avoid recording.
- [Java SE 27 — InputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/InputStream.html): `readNBytes` and streaming I/O.
- [Java SE 27 — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed/unmappable input and `CodingErrorAction`.
- [Java SE 27 — Pattern](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html): regex and syntax checking.
- [Java SE 27 — Normalizer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms.
- [Java SE 27 — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): binding SQL parameters.
- [Java SE 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html), [Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): filesystem operations and file boundary controls.
- [Java SE 27 — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): requests/responses and timeouts.
- [CWE-20 — Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html): definition and risks of insufficient input validation.
