# Input encoding and injection

## 1. Encoding affects how systems interpret data

Injection occurs when data outside the trust boundary is interpreted by a component as unintended instructions or structure. Encoding relates directly to this risk because a value can pass through multiple representations before reaching where it is used.

For example, a name containing an apostrophe can be sent in JSON, stored in a database, and displayed in HTML. That same business value traverses different parsers and serializers. Each layer must recognize the proper role of the data; no single “encode input” step makes data safe for all layers.

In security requirements design, three separate questions must be answered:

1. Under what contract is data decoded and parsed?
2. Is the value after those steps valid for business logic?
3. When the value enters SQL, HTML, URLs, or another interpreter, which mechanism keeps it in the role of data?

A valid UTF-8 string can still be concatenated into SQL improperly. An HTML-encoded string still does not become a permitted query column name. A URL-encoded value also does not grant permission to access the resource it references.

The goal of this lesson is to accurately describe the relationship between input encoding and injection, enabling security requirements with clear enforcement points and evidence.

## 2. Distinguishing operations often lumped together as “encode input”

| Activity | Purpose | Example | What it does NOT prove |
| --- | --- | --- | --- |
| Character encoding decoding | Convert bytes to characters per charset | UTF-8 to String | Does not prove value is valid for business logic |
| Protocol escape decoding | Interpret representations within a structure | JSON escapes or percent-encoding in URL components | Does not authorize or make data safe for every sink |
| Unicode normalization | Select representation per field policy | NFC for display names | Does not replace bound parameters or output encoding |
| Input validation | Determine whether value lies in accepted domain | Quantity 1..1,000, choice in enum | Does not automatically protect all downstream interpreters |
| Contextual encoding or escaping | Represent data within target context | Outputting text in HTML | Does not carry the same effect in another context |
| Parameterization | Separate data from command structure | Binding values in prepared statements | Does not allow arbitrary SQL structure or skip authorization |
| Format-specific sanitization | Remove or adjust disallowed structures in active content | An HTML rich-text policy | Does not make content safe for all interpreter types |

Base64 and percent-encoding are representations, not cryptographic encryption or proof of trusted data. A decoded payload still requires a contract matching its data type and intended use.

Do not name a function `makeSafe()` without stating safe for which context. Such naming easily misleads subsequent layers into using the result at another sink and assuming unimplemented guarantees.

## 3. Tracing a value across multiple layers

Suppose an API receives a note title with the business value:

```text
O'Connor & Sons
```

The desired processing flow could be:

```mermaid
flowchart TD
    A[HTTP body bytes] --> B[Decode UTF-8 per error policy]
    B --> C[JSON parser handles structure and escapes]
    C --> D[Title value in domain]
    D --> E[Validation per title contract]
    E --> F[Bind parameter in query]
    F --> G[Stored or read-back value]
    G --> H[Encode at appropriate HTML output site]
    H --> I[Browser displays title as data]
```

Replacing the apostrophe with an HTML sequence before querying is unnecessary. Nor is manual URL-decoding of the title needed in the repository if the JSON adapter already produced the proper business value.

At each arrow, determine whether data changed representation or changed meaning. If the checking component sees one value while the using component sees a different value after decoding or normalization, initial checks may fail to protect the final operation.

Stored values are typically business values after contract-selected conversions, not necessarily the raw HTTP bytes. Retaining source bytes for signatures or forensics is a separate need with its own data policy.

## 4. Input-stage design flaws that enable injection

### 4.1. Checking before decoding then using after decoding

A gateway might inspect an encoded string while the backend checks or uses the decoded string. If contracts diverge, the two components evaluate different characters and actual structures.

Requirements must specify which layer decodes each part of the protocol. Business validation must operate on the representation used by business logic. Size and cost limits must still apply at early steps before excessive resources are consumed.

### 4.2. Uncontracted repeated decoding

The sequence `%25` can represent the `%` character in percent-encoding. If the system keeps decoding any string still containing `%`, a later pass can yield a different value from the earlier pass.

Do not establish a rule to “decode until unchanged” for general data. Each representation layer must be handled per defined protocol, by the responsible component. If business data genuinely is a string containing `%20`, do not turn it into a space solely because it resembles an escape sequence.

A flow can validly include multiple decode steps, such as decoding UTF-8 body bytes then parsing JSON. What is forbidden is repeatedly interpreting the same layer outside contract, not forbidding flows with more than one transformation.

### 4.3. Using the wrong decoder for the context

A form-decoding function may treat `+` as a space under form rules. That does not make it the right decoder for paths, query components, or complete URLs.

Similarly, HTML entity decoding is not a default normalization step for every API field. If a field is defined as plain text, the string `&#39;` might simply be text the user meant to store. Extra decoding alters the business value.

### 4.4. Malformed bytes silently replaced

If a decoder substitutes invalid bytes with another character, validated data may no longer preserve the source's meaning. Other components using different decode policies can yield yet another value.

For entry paths requiring preservation, contracts must specify charsets, invalid-byte handling, and a policy against arbitrary fallback guessing. Encoding validation must occur while source bytes remain available; re-encoding an already altered String cannot recover that evidence.

### 4.5. Normalizing after validation

A field may be validated in its initial representation yet stored or used after case-folding, trimming, or Unicode normalization. When transformations affect identifiers or value domains, validate the appropriate post-transformation representation.

Normalization must be per-field. Never apply it automatically to tokens, signed data, or protocol-preserved data. For signatures, verification order and canonicalization must follow the protocol itself, never inferred from a generic input rule.

## 5. Why encoding immediately on input is usually the wrong contract

### 5.1. Data has multiple points of use

A customer name might be used in queries, plain-text emails, HTML pages, and CSV files. HTML-encoding the name on input does not protect the remaining contexts and couples stored data to a single presentation format.

For instance, storing `O&#39;Connor` instead of the original name can cause a plain-text API to return entities to users. Another display layer encoding again creates double-encoded output. Later, a developer might decode to “fix the display” and inadvertently shift security boundaries elsewhere.

Specifications should store business values per chosen storage policy and apply protection at the point of use. If the system stores a pre-serialized or sanitized artifact, document artifact type, provenance, and permitted usage contexts rather than calling it a generic safe String.

### 5.2. Encoding for the wrong context fails to hold syntax boundaries

HTML text encoding is not equivalent to JavaScript string encoding. Percent-encoding a value is not equivalent to SQL parameter binding. Replacing quotes with hand-rolled escaping also fails to cover every parser mode or command structure.

What needs protection is the grammar of the target component. Preferred mechanisms are typically APIs separating data from structure, or serializers and encoders specialized for the exact context data enters.

### 5.3. Multiple layers require multiple mechanisms in clear order

If a value sits inside a URL placed inside an HTML attribute, at least two contexts apply: URL structure and HTML attribute syntax. Build the URL using component-aware mechanisms, check scheme and destination policies if relevant, then serialize it into the attribute appropriately.

This differs from HTML-encoding data twice. A sound design may need multiple serialization layers, yet each layer must correspond to a concrete structure and defined order.

If data will be embedded in a script region, serializing to JSON alone does not guarantee safety when placed verbatim into HTML. Use framework-designed data-passing and binding mechanisms for that case, or a dedicated data channel with appropriate policy.

## 6. Choosing controls per usage point

| Usage point | How to keep data in its proper role | Remaining requirements |
| --- | --- | --- |
| Values in SQL | Bind parameters via proper query API | Permissions, tenant scope, data limits, and business logic |
| Column names or sort direction | Map choices within permitted set to server-defined structure | Never treat value placeholders as column-name placeholders |
| HTML text or attributes | Context-appropriate encoder or binding | Active content policies, URLs, and special slots |
| DOM text | APIs assigning data as text | Do not turn data into HTML or script later |
| URL components | Builders or serializers per URL component | Schemes, targets, scope, and protocol decode counts |
| Template engines | Controlled source, data passed via model | Engine rights, loaders, limits, and outputs |
| OS commands | Avoid shells when unneeded; use contracted programs and arguments | Argument injection, process privileges, and resources still require control |
| Logs | Structured fields, limits, and proper control-data handling | Secrets, personal data, retention, and log volume |
| CSV files opened in spreadsheets | Proper serializer and policy for formula-capable data | Rules suited to receiving tool, not just CSV quoting |

No single universal function fills every row in the table. Each usage point has different parsers, rules, and privileges.

For the DOM, assigning text via an API like `textContent` keeps the string in the role of text at that operation. If a component later reads that string back and passes it to an HTML-parsing API, evaluate the new step separately.

For OS processes, separating arguments from shells avoids one interpretation layer, yet an option-prefixed argument can still alter the target program's behavior. Requirements must describe exact programs, permitted choices, and execution privileges.

## 7. Java illustration: keeping titles as data in queries

Suppose an API searches notes by exact title. The contract states titles are plain text, preserved verbatim after parsing, 1 to 200 Unicode code points long, and validated for Unicode validity at the boundary.

The repository performs no additional URL decoding, HTML decoding, or normalization. The title value is bound into a fixed-structure query.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class NoteRepository {
    private static final String FIND_BY_EXACT_TITLE = """
            SELECT id, title
            FROM note
            WHERE tenant_id = ? AND title = ?
            ORDER BY created_at DESC
            """;

    public List<NoteSummary> findByExactTitle(
            Connection connection,
            long authorizedTenantId,
            String title) throws SQLException {

        requireTitle(title);

        try (PreparedStatement statement =
                     connection.prepareStatement(FIND_BY_EXACT_TITLE)) {
            statement.setLong(1, authorizedTenantId);
            statement.setString(2, title);

            try (ResultSet rows = statement.executeQuery()) {
                List<NoteSummary> result = new ArrayList<>();
                while (rows.next()) {
                    result.add(new NoteSummary(
                            rows.getLong("id"),
                            rows.getString("title")));
                }
                return List.copyOf(result);
            }
        }
    }

    private static void requireTitle(String title) {
        if (title == null || title.length() > 400) {
            throw new IllegalArgumentException("INVALID_TITLE");
        }

        int codePoints = title.codePointCount(0, title.length());
        if (codePoints < 1 || codePoints > 200) {
            throw new IllegalArgumentException("INVALID_TITLE");
        }
    }

    public record NoteSummary(long id, String title) {
    }
}
```

Guarantees and limits of the example must be read accurately:

- `setString()` passes the title as a value without concatenating it into SQL structure.
- Single quotes in valid names do not need stripping to protect this query.
- Strings like `%27`, `&#39;`, or syntax-like text are kept as values received by the plain-text contract, never decoded further by the repository.
- The 400 UTF-16 code unit limit is an early cap compatible with at most 200 valid code points; checking lone surrogates belongs to the stated boundary rather than being inferred automatically from `codePointCount()`.
- `authorizedTenantId` must come from an authoritative scope determined by the application service. Parameter names do not prove authorization occurred.
- The example focuses on query value passing; a real API still needs result caps, timeouts, and permissions per contract.

Title matching results also depend on database collation and comparison policy. If the product requires case sensitivity or specific Unicode collation, specify and configure that separately. Parameterization protects the query structure boundary, without deciding collation semantics.

### 7.1. Search with wildcards

If switching from equality to `LIKE`, wildcard characters in the value can change search results per operator semantics. Bound parameters still keep data out of SQL structure, yet do not turn wildcards into literal characters.

Requirements must specify whether users search by pattern or literal text. If literal is needed, wildcard and escape handling must match the actual dialect, operator, and configuration. Do not equate “user broadened search results” with “escaped query statement structure.”

### 7.2. Dynamic query structures

Do not use `ORDER BY ?` and treat bound values as controlled dynamic column names. If the API supports `sortBy`, the application must map published choices like `createdAt` or `title` to fixed SQL expressions.

Data values and structural choices are two distinct contracts. An SQL fragment may enter a query only when it comes from code-controlled structure or a trusted query-building mechanism, not from unbounded request strings.

## 8. Storage does not erase untrusted provenance

A value passing validation and getting stored can be used in another context later. If a job concatenates a stored title into a query or compiles that content into a template, injection risk can appear on later use.

Therefore, do not mark a text column “safe” merely because it was written through the main API. Data guarantees must be described concretely: right type, right limits, which normalization policy was applied; safety at a given sink still depends on how it is used.

Import paths, legacy data, and admin tools must also be reviewed. A display layer or repository should not assume all read data traversed the current version's exact pipeline.

This does not mean re-decoding database data. Keep values in their proper role and apply the new context's controls instead of adding an out-of-contract interpretation pass.

## 9. Specifying traceable requirements

A requirement set for the title API can be written as follows:

```text
SEC-ENC-INJ-01: HTTP adapter specifies charset and rejects invalid encodings per contract.
SEC-ENC-INJ-02: JSON escapes are handled by the parser; business layers perform no extra decoding.
SEC-ENC-INJ-03: Title has explicit plain-text contract, length units, and Unicode policy.
SEC-ENC-INJ-04: Do not HTML-encode titles as a default business data storage step.
SEC-ENC-INJ-05: Title values enter SQL via bound parameters, never concatenated into statements.
SEC-ENC-INJ-06: All query structure choices are mapped from a published key set.
SEC-ENC-INJ-07: Read-back titles are output per the receiving context of each flow.
SEC-ENC-INJ-08: Do not re-render or re-parse titles as directives in downstream jobs.
SEC-ENC-INJ-09: Tenant scope and permissions are determined independently of title encoding.
SEC-ENC-INJ-10: Decode, validation, or query errors do not disclose internal data.
SEC-ENC-INJ-11: Resource limits are enforced at each read, parse, and usage step.
SEC-ENC-INJ-12: HTTP, import, and consumer paths maintain identical guarantees when using titles.
```

Each requirement should have an owner and matching evidence. The HTTP adapter protects charsets and parsers; domain protects value domains; repository protects parameter passing; renderer protects output; application service protects permissions and scope.

Writing only “input must be encoded before processing” merges these responsibilities and makes it impossible to verify which interpreter the system actually protected.

## 10. Designing verification criteria

This section describes evidence needed for requirements, not an executed QA round or project test-suite run.

### 10.1. Testing the right representation layer

| Situation | Property to verify |
| --- | --- |
| Names with accents, apostrophes, and valid `&` | Business value preserved; query structure unaltered |
| Literal `%27` string in title | Not auto-URL-decoded in repository |
| Literal `&#39;` string in plain-text title | Not auto-HTML-decoded in domain or repository |
| Same character via direct JSON and valid escape | Identical post-parse value per contract |
| Malformed UTF-8 bytes | Rejected at proper decoder, never silently repaired and continued |
| Representation exceeding byte or code point limits | Blocked at published layer and unit |
| Value containing template-like syntax | Not recompiled in data-consuming flows |

For protocol-like escapes, expected outcomes depend on the field. A URL field has a different contract from a plain-text title. Tests must follow that contract rather than applying one decode expectation across every string in the system.

### 10.2. Testing data and structure separation

For SQL, evidence must show values are bound and structural selections do not come from arbitrary strings. A unit test on an apostrophe-stripping function does not prove other repositories refrain from concatenating data into queries.

Integration tests should use controlled data and verify result scopes, not merely check that queries throw no exceptions. For tenant-scoped endpoints, data with special characters must still never leak notes outside permitted scope.

For HTML output, verify the property that data renders as text per context. Output bytes may differ from business data bytes due to proper encoding; evaluate behavior or structure appropriately rather than insisting on raw String comparison.

### 10.3. End-to-end pipeline testing

Send data through real gateways and backends to detect discrepancies in decoding, normalization, or duplicate parameters. Calling a method directly with a String skips layers that could have transformed the data earlier.

Test background jobs, exports, and previews consuming stored data. These are places that can re-decode or re-interpret data even when the initial ingestion API handled it properly.

If the same field feeds multiple sinks, evidence is needed for each critical sink. A successful SQL injection test does not prove HTML output is safe; a successful XSS test likewise does not prove an OS command split arguments properly.

### 10.4. Error and resource-limit testing

Verify invalid data produces no out-of-contract side effects, is not reprocessed under another charset, and does not take an unchecked fallback branch. Errors need stable codes without reflecting raw sensitive data or stack traces.

If supporting nested structures, decompression, or encoded payloads, bound size, depth, and cost at each step. Do not bound only the final String after all work has occurred.

## 11. Observability and governing transformations

A pipeline should have brief documentation on inputs and outputs of each layer: which bytes are read, which parser interprets them, which fields are normalized, and which sinks serialize them. This supports change reviews without guessing across similarly named utility chains.

Changes such as adding URL decoding, switching charsets, normalizing additional fields, changing template engines, or routing content to a new output type must be reviewed against interpretation boundaries. A change to “fix character display” can alter business values or open another parsing pass.

Logs can record error codes, rejecting layer, route, sink type, and correlation ID where appropriate. Avoid dumping full suspect data into unstructured text logs, as the observability channel itself can be corrupted or flooded by control characters.

Avoid storing two ambiguously named columns like `rawValue` and `safeValue` without explicitly documenting what they guarantee. If a pre-serialized representation must be stored, record context type, policy, and how to regenerate or invalidate when policy changes.

## 12. Requirements needing clearer phrasing

| Vague phrasing | Verifiable specification direction |
| --- | --- |
| “Encode input to prevent injection” | Specify input decoders, value validation, and distinct controls at each sink |
| “Decode multiple times to miss nothing” | Each representation layer has a defined owner and processing contract |
| “Forbid quotes to avoid SQL injection” | Bind values; control dynamic structure; preserve valid business data |
| “Data is HTML-encoded so usable anywhere” | Tie encoders to specific output contexts and never infer safety for other sinks |
| “Data from database is safe” | Track data guarantees and control when entering new contexts |
| “Prepared statements handle all dynamic SQL” | Separate value placeholders from structural choices requiring mappings |
| “Valid UTF-8 means input is harmless” | Separate representation validity from business rules, permissions, and sink interpretation |

Encoding is part of the data-interpretation contract. Anti-injection requirements succeed when data is consistently understood on input, preserves its business value, and enters each point of use through mechanisms separating data from instructions suited to that context.
