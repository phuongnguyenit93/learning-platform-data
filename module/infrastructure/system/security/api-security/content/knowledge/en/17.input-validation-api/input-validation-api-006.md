# Never rely on regex alone to prevent injection

## 1. Why cannot regex be the sole barrier against injection?

Injection occurs when user-controlled data is interpreted as part of a statement or expression executed by the application. For example, input strings are concatenated directly into SQL, OS commands, LDAP filters, HTML, or templates. Attackers can then alter the statement's meaning rather than merely supplying a data value.

Regular expressions (regexes) are useful for validating input formats such as postal codes, usernames, or reference codes. However, regexes cannot replace mechanisms that maintain a strict boundary between **code** and **data**. A regex searching for `SELECT`, quotes, or `OR 1=1` can be bypassed via alternative syntax, encodings, whitespace, comments, nested constructs, or quirks of the target parser.

For example, a rule blocking `OR 1=1` cannot represent the full SQL grammar. Attackers can use equivalent expressions, comments, mixed casing, functions, alternate literal forms, or payloads that do not contain that string at all. Even when a regex catches certain payloads, filtering strings risks corrupting valid data or missing variants.

The defense principle is to use the mechanism suited to where the data is consumed:

- SQL/JPQL: parameterized queries or prepared statements.
- NoSQL: structured query APIs; never turn arbitrary JSON into query operators.
- Shell/OS: avoid shell invocations; pass executable and arguments separately, validated against an allowlist.
- HTML: context-aware output encoding; use auto-escaping template engines.
- LDAP: use filter APIs with proper escaping or parameterization.
- URL/network: validate destinations under SSRF policies; simple URL regexes are insufficient.
- Templates: never concatenate untrusted data into executable template code or expressions.

## 2. How do validation, sanitization, escaping, and parameterization differ?

These controls solve distinct problems and cannot be swapped arbitrarily:

| Control | Goal | Example | Limitation |
|---|---|---|---|
| Validation | Determine whether data conforms to the input contract. | `pageSize` is an integer from 1 to 100. | Format-valid data can still be dangerous if concatenated into statements. |
| Canonicalization | Convert data to a standard form before comparisons/policies. | Unicode normalization, decoding under one clear rule. | Wrong order or repeated decoding can create bypasses. |
| Sanitization | Strip or transform content per a specific policy. | Stripping disallowed HTML tags from rich text using a dedicated parser. | Can corrupt data; not a general solution for SQL/shell. |
| Escaping/encoding | Represent data safely in a specific output context. | HTML attribute encoding or LDAP filter escaping. | Encoding for one context is unsafe in another context. |
| Parameterization | Separate statement structure from data values. | `WHERE email = ?`. | Usually cannot bind table names, column names, or dynamic syntax; those need allowlists. |

Validation answers "does the value match the contract?". Parameterization answers "can the value be mistaken for syntax by the parser?". A secure API usually requires both: validate types/domains at the request boundary, then use safe query APIs at the execution sink.

## 3. Use regexes within their proper scope

Regexes fit small, stable, well-bounded grammars. For example, validating an order code formatted as `ORD-` followed by 8 digits:

```java
private static final Pattern ORDER_CODE =
    Pattern.compile("\\AORD-[0-9]{8}\\z");

boolean isValidOrderCode(String value) {
    return value != null && ORDER_CODE.matcher(value).matches();
}
```

`\A` and `\z` anchor to the beginning and end of the entire input in Java regex; `matches()` also requires matching the entire string. Avoid `find()` when validating the whole value, as it succeeds on a partial substring match.

As another example, email validation should not rely on hand-writing a regex trying to cover the entire email specification. Use battle-tested libraries or validate per product contract, bound length, and perform email verification if business logic requires proving ownership.

Regexes can enforce character allowlists and lengths, but do not use regexes to "strip all dangerous characters" before running SQL or shell commands. Which characters are dangerous depends on the parser and context. Input with apostrophes may be completely valid in a person's name, whereas a purely alphanumeric string can still act as a dangerous flag when passed to an OS program.

### Beware of ReDoS

Complex regexes can cause Regular Expression Denial of Service (ReDoS) if a pattern triggers heavy backtracking and an attacker sends input crafted to keep the matcher busy. Nested quantifiers or ambiguous alternations should be scrutinized carefully.

- Limit input size before running any regex.
- Prefer simple patterns with minimal backtracking; avoid unnecessary nested repetitions.
- Set timeouts or use engines/patterns with bounded execution guarantees if supported.
- Test with long strings and near-match strings that fail near the end.
- Never execute user-supplied regexes over large inputs without sandboxing and quotas.

## 4. Safe input processing order

A validation pipeline should follow a clear order:

1. **Ingress limits:** cap request body size, field count, string lengths, array item counts, upload sizes, and processing time.
2. **Parse with standard parsers:** parse JSON/XML/forms using compliant libraries; never split strings with regexes to mimic a parser.
3. **Controlled canonicalization:** decode/normalize only per the defined contract; avoid repeated decoding across layers.
4. **Validate schema and value domains:** data types, required fields, lengths, enums, ranges, formats, and cross-field constraints.
5. **Authorize:** verify the principal has permission to operate on the corresponding function, object, and tenant.
6. **Use safe sink APIs:** parameterized queries, context-aware escaping, shell-free process invocation, or specialized libraries.
7. **Bound side effects and observe:** quotas, timeouts, auditing, and logs stripped of sensitive data.

There should be no universal `sanitizeInput()` applied to every input. Values going into SQL, HTML, shells, LDAP, and URLs obey different rules. Keep parsed data intact, apply domain validation, and encode/parameterize at each consumption point.

## 5. SQL injection: use parameterized queries

### Vulnerable pattern

```java
String sql = "SELECT id, email FROM account WHERE email = '"
        + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

If `email` contains SQL syntax, the data can alter the query structure. Blocking quotes with a regex is not the proper fix: SQL supports many syntax forms, encodings, and literal contexts.

### Using PreparedStatement

```java
String sql = "SELECT id, email FROM account WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Read queried data.
        }
    }
}
```

The driver sends bound values separately as data rather than splicing them into SQL syntax. Length/format validation, authorization, and result limits are still required. Parameterization does not prevent cross-tenant data access if the query omits authorization filters.

### Spring JDBC and JPA

```java
List<Account> findByEmail(String email) {
    return jdbcTemplate.query(
        "SELECT id, email FROM account WHERE email = ?",
        accountRowMapper,
        email
    );
}
```

With JPA, use parameters:

```java
TypedQuery<Account> query = entityManager.createQuery(
    "select a from Account a where a.email = :email",
    Account.class
);
query.setParameter("email", email);
List<Account> accounts = query.getResultList();
```

An ORM does not automatically protect you if the application concatenates strings into JPQL/HQL or native SQL. Dynamic query string construction must always be audited.

### Column names and ORDER BY require allowlists

Parameter placeholders typically bind values only, not table names, column names, or `ASC`/`DESC` keywords. Never do this:

```java
// Unsafe: sortField is concatenated directly into SQL.
String sql = "SELECT id, email FROM account ORDER BY " + sortField;
```

Instead, use an allowlist mapping from public choices to fixed identifiers:

```java
private static final Map<String, String> SORT_COLUMNS = Map.of(
    "email", "email",
    "created", "created_at",
    "name", "display_name"
);

String column = SORT_COLUMNS.get(requestedSort);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, email FROM account ORDER BY "
        + column + " " + direction;
```

Values interpolated into the query come strictly from server-defined allowlists. `descending` must be parsed into a boolean/enum, never concatenated directly as a client string. When multiple sort options exist, use enums or static maps instead of regexes attempting to validate arbitrary identifiers.

## 6. NoSQL injection and query operators

NoSQL does not mean injection-free. Risk arises when applications accept client-sent JSON objects and pass them directly into filters/queries, or concatenate strings into query expressions.

For example, a login endpoint receives:

```json
{
  "username": "alice",
  "password": { "$ne": null }
}
```

If the server passes the `password` object directly into a MongoDB filter, an operator like `$ne` can be evaluated as a query condition instead of a password string. A regex blocking a few operator names cannot cover the database's full syntax and operator set.

Design DTOs with concrete types and build queries from allowed fields:

```java
public record LoginRequest(
    @NotBlank @Size(max = 100) String username,
    @NotBlank @Size(max = 256) String password) {
}
```

Repositories must accept validated `String`s and use structured query APIs. Do not accept arbitrary filter JSON from clients unless the product genuinely needs a query language; in that case, build a restricted grammar, allowlist fields/operators, bound depth/condition count, and test the policy thoroughly.

Key points:

- Never bind request JSON directly into query documents or persistence objects that can interpret operators.
- Allow only fields and operators published in the API contract.
- Never let clients pick arbitrary collections, databases, aggregation stages, or JavaScript expressions.
- Bound filter depth, condition count, array sizes, and query cost.
- Use least-privilege database credentials and enforce tenant scoping in queries.

## 7. OS command injection: avoid invoking a shell

If an API converts files, compresses data, or invokes system tools, never concatenate input into a command string and pass it through a shell:

```java
// Unsafe: userInput can alter shell syntax.
Runtime.getRuntime().exec("convert " + userInput + " output.png");
```

Prefer library APIs for file processing. If invoking an external program is unavoidable, specify a fixed executable and pass each argument separately:

```java
Path input = resolveAllowedInput(uploadId); // Look up from server-side metadata.
Path output = createServerSideOutputPath();

ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/convert",
    "--",
    input.toString(),
    output.toString()
);
builder.redirectErrorStream(true);
Process process = builder.start();
```

Adapt this example to the specific tool: not every binary supports `--` to terminate option parsing. `ProcessBuilder` passes arguments separately without invoking a shell, yet you must still control the executable, file paths, options, filesystem permissions, timeouts, output sizes, and exit codes. Never pass an arbitrary client-supplied path straight into a process.

If the application genuinely needs to support an option, map the client choice to a fixed enum/flag. Verify files reside within an allowed directory after resolving canonical paths, preventing path traversal and symlink escapes per deployment model.

## 8. LDAP, HTML, templates, and other contexts

### LDAP filters

LDAP filters have special characters and dedicated escaping rules. Never concatenate usernames/emails directly into filters, and never write your own regex to strip `*`, `(`, `)`, `\\`, or `NUL`. Use filter-building libraries/APIs with compliant escaping, restrict searchable fields, and never let clients supply raw filter expressions.

### HTML and JavaScript

Valid input may still require encoding when displayed. For instance, a display name `A&B` is valid data, yet placing it into HTML requires context-aware encoding. Use template engines with auto-escaping and do not disable it unnecessarily.

- HTML text nodes: HTML entity encoding.
- HTML attributes: attribute encoding with quoted attribute values.
- URLs inside attributes: validate scheme/host per business logic and URL-encode components properly.
- JavaScript: avoid injecting data into inline scripts; pass via safe JSON serialization or DOM APIs like `textContent`.
- CSS: avoid splicing arbitrary data into selectors/styles; use safe APIs/value allowlists.

HTML encoding does not replace URL validation, and URL encoding does not replace JavaScript string encoding. Always know the exact context where data is placed.

### Template injection

Never let users supply template content or expressions executed in an engine with access to objects, files, classes, or services. If a product supports customizable templates, use a restricted sandbox engine with minimal data context, timeouts, and quotas. Regexes blocking `${...}` or `{{...}}` cannot faithfully model every template engine's grammar.

### XML and parsers

When accepting XML, configure parsers to disable external entities and external DTDs if unneeded. Bound size, depth, and node counts to mitigate XML entity expansion or resource exhaustion. A regex stripping `DOCTYPE` is no substitute for safe parser configuration.

## 9. URLs, SSRF, and structural validation

An API may accept URLs to fetch images, preview links, invoke webhooks, or import data. A URL is a structured value comprising scheme, authority, hostname, port, path, query, and fragment; simple regexes fail to handle encoding variants, IPv6, userinfo, redirects, or parser hostname interpretations accurately.

If the server accesses user-supplied URLs:

- Allow only needed schemes, typically `https` (and `http` only if genuinely required).
- Prefer hostname/destination allowlists when destinations can be enumerated.
- Parse URLs using a standard library; reject userinfo, empty hostnames, disallowed ports, and malformed formats.
- Resolve DNS and block loopback, private, link-local, multicast, reserved, and metadata addresses; account for IPv4-mapped IPv6 and multiple DNS records.
- Re-verify the destination IP at connection time to mitigate DNS rebinding/TOCTOU; restrict outbound traffic via network egress policies.
- Disable redirects or re-validate every redirect target; disallow redirects into internal networks.
- Enforce timeouts, response size limits, redirect limits, and content type checks.

A regex can enforce a simple product URL convention, but it cannot replace a URL parser, DNS/IP policy, and network egress controls. Never validate a hostname once and then let an HTTP client re-resolve and connect independently.

## 10. Validation at the API boundary with Spring

DTOs should express the data contract with explicit types and appropriate constraints:

```java
public record CreateTransferRequest(
    @NotNull UUID destinationAccountId,
    @NotNull @DecimalMin("0.01") @Digits(integer = 12, fraction = 2)
        BigDecimal amount,
    @NotBlank @Size(max = 3) @Pattern(regexp = "[A-Z]{3}")
        String currency,
    @Size(max = 140) String description
) {
}
```

Controller triggering Bean Validation:

```java
@PostMapping("/api/transfers")
public ResponseEntity<TransferDto> createTransfer(
        @Valid @RequestBody CreateTransferRequest request,
        Authentication authentication) {
    return ResponseEntity.ok(
        transferService.create(request, authentication.getName()));
}
```

Bean Validation verifies types, lengths, formats, and ranges at the API boundary. It does not prove the destination account exists, the caller is authorized to transfer funds, the balance is sufficient, or the transaction is valid in the current state. Those conditions must be checked in the service/domain layer within an appropriate transaction.

For enum-like data, use enum types instead of free-form strings. For quantities, page sizes, and nesting depths, set tight business bounds. For fields clients must never control—such as `tenantId`, `ownerId`, `role`, `balance`, or `status`—omit them from input DTOs rather than accepting and stripping them via regex.

## 11. Common pitfalls of using regex as an injection filter

| Wrong approach | Why it fails | Proper alternative |
|---|---|---|
| Stripping single quotes before SQL | SQL has many syntax rules and contexts; data can still alter queries. | Prepared statements/parameterized queries. |
| Blocking `OR 1=1` | Many equivalent expressions and encodings exist. | Separate code/data; parameterize. |
| Allowing only alphanumeric characters before SQL concatenation | Identifiers/keywords can still be dangerous; valid data does not make concatenation safe. | Bind values; allowlist identifiers. |
| Blocking `;` to stop stacked queries | Injection can occur within a single statement. | Use safe query APIs. |
| Stripping `$` or `{}` against NoSQL/template injection | Misses full grammar/operators; corrupts valid data. | Typed DTOs, allowlisted query builders, sandboxed templates. |
| Escaping HTML with regex | Unaware of text, attribute, URL, or script contexts. | Context-aware output encoding and template auto-escaping. |
| Regexing hostnames against SSRF | Misses DNS, IP notations, redirects, IPv6, and rebinding. | URL parsers, DNS/IP validation, redirect policies, and egress controls. |
| Running complex regexes on unbounded strings | Can cause ReDoS. | Bound input and use simple/efficient patterns. |

## 12. Testing injection and validation

Testing should verify whether payloads can alter statement structure or violate the data contract. Use test environments, synthetic data, and low-privilege accounts.

| Test category | Data/action | Expected result |
|---|---|---|
| Schema validation | Missing fields, wrong types, oversized strings, out-of-range numbers, unknown enums. | Request rejected clearly before business processing. |
| SQL injection | Quotes, comments, logical expressions, and SQL payloads in search fields. | Bound strictly as data; query structure unchanged. |
| Dynamic identifiers | Column/table names or sort directions outside the allowlist. | Rejected; arbitrary input never concatenated into SQL. |
| NoSQL operators | Objects instead of scalars, `$ne`, `$where`, or unknown aggregation stages. | Rejected by DTO/type validation; queries use only allowed fields/operators. |
| OS commands | Shell separators, option prefixes, path traversal, and unusual filenames. | No shell syntax executed; only allowed files/options processed. |
| LDAP | Parentheses, wildcards, backslashes, and `NUL` in search fields. | Filters built with safe escaping APIs; structure unchanged. |
| XSS/output encoding | Strings containing markup/script-like input in text, attributes, and URLs. | Rendered as data; no script execution. |
| Templates/XML | Expressions, directives, external entities, and deep nesting. | No unauthorized template execution; parsers disable external entities and enforce limits. |
| SSRF | Loopback, private IPs, IPv6, multi-record hostnames, redirects, and DNS changes. | Requests rejected or restricted to allowlisted destinations. |
| ReDoS | Long strings nearly matching the regex. | Processing time bounded; resources not exhausted. |
| Authorization | Well-formatted values pointing to unauthorized accounts/tenants. | Rejected by policy; validation does not replace authorization. |

Beyond response codes, verify side effects: queries must not read extra records, data must not be modified/deleted, no external commands must run, no outbound requests may leave the allowlist, and no abnormal CPU/time spikes may occur. Record request IDs and failed validation types without logging sensitive raw payloads.

## 13. Checklist for each input and sink

- [ ] Does the API bound body size, string lengths, element counts, and data depth?
- [ ] Are requests parsed using standard parsers instead of regexes mimicking grammars?
- [ ] Is canonicalization/decoding applied under one consistent rule without repeated decoding?
- [ ] Do DTOs define explicit types, required fields, enums, ranges, and formats?
- [ ] Are sensitive or server-owned fields excluded from input DTOs or controlled separately?
- [ ] Are all SQL/JPQL values parameterized, with dynamic identifiers mapped from allowlists?
- [ ] Are NoSQL queries built from allowed fields/operators rather than accepting arbitrary query objects?
- [ ] Do OS operations avoid shells and use fixed executables/arguments with controlled paths?
- [ ] Do HTML/templates/LDAP/XML use context-appropriate parsers, encoders, or dedicated APIs?
- [ ] Are user-supplied URLs validated via parsers, DNS/IP policies, redirect policies, and egress controls?
- [ ] Are regexes input-bounded and free from ReDoS patterns?
- [ ] Are authorization and tenant/object policies enforced independently of validation?
- [ ] Are variant payloads and sink-level side effects covered by tests?

Regexes are helpful tools for recognizing bounded input formats. They cannot replace parsers, parameterized queries, allowlists, output encoding, or network policies. Effective injection prevention starts with preserving the code/data boundary at each execution sink, validating inputs against contracts, bounding resources, and testing every sink untrusted data can reach.
