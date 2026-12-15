# Custom Scalar Validation: Controlling GraphQL Values at Input and Resolver Boundaries

## 1. What Is Custom Scalar Validation?

In GraphQL, a **custom scalar** is a single-value type defined by the application beyond the built-in scalars `String`, `Int`, `Float`, `Boolean`, and `ID`. Examples include `DateTime`, `UUID`, `EmailAddress`, `URL`, `Decimal`, or a domain-specific identifier with strict grammar like `SafeDocumentId`.

Illustrative schema:

```graphql
scalar SafeDocumentId

type Document {
  id: SafeDocumentId!
  title: String!
}

type Query {
  document(id: SafeDocumentId!): Document
}
```

The GraphQL server requires the `id` argument to satisfy the scalar contract before passing it into the resolver. However, **scalar validation is not a sanitizer for every downstream language**. It does not grant file read permission, replace SQL parameterization, stop SSRF when a backend fetches a URL, or protect HTML if a client inserts text unsafely into the DOM.

This lesson belongs to the **GraphQL** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. For custom scalars, the primary boundary is **GraphQL value coercion**; resolvers and downstream sinks have their own security boundaries.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish scalars, enums, input objects, document validation, and business authorization.
2. Explain `parseValue`, `parseLiteral`, and `serialize`.
3. Ensure variables and inline literals enforce the same type/value contract.
4. Write a pure, fail-closed custom scalar with length bounds and canonical form.
5. Identify cases where a scalar is the wrong place for resource lookups or network I/O.
6. Govern `URL`, `DateTime`, `ID`, `Decimal`, and `JSON` scalars per domain semantics.
7. Understand why GraphQL variables do not replace prepared SQL or typed NoSQL queries.
8. Test input/output coercion, Unicode, nullability, lists/defaults, and resource permissions.
9. Bound ReDoS, query complexity, aliases, pagination, and input sizes.
10. Review scalars across gateways, schema stitching, queues/workers, and version upgrades.

## 2. What Boundaries Exist in the GraphQL Type System?

A request using GraphQL variables:

```json
{
  "query": "query Read($id: SafeDocumentId!) { document(id: $id) { title } }",
  "variables": {"id": "DOC_42"}
}
```

A request may pass through these steps:

1. HTTP adapter bounds body bytes and decodes the JSON envelope.
2. GraphQL parser builds the document AST.
3. GraphQL validator checks schema, field names, arguments, and type compatibility.
4. Input coercion invokes custom scalars or wrapper/input-object coercion.
5. Resolver receives the coerced argument.
6. Service checks principal, action, resource, tenant, and business rules.
7. Downstream uses SQL/NoSQL/HTTP/filesystem APIs appropriate to context.
8. GraphQL serializes output (custom scalar runs `serialize`).
9. Adapter returns JSON data/errors.

| Layer | Question answered | What is not guaranteed |
| --- | --- | --- |
| Document parser | Is GraphQL source syntactically valid? | Does input have permission to access the document? |
| Schema validation | Do field/argument/type exist and match? | Is downstream SQL/URL/path safe? |
| Scalar coercion | Does the value match the scalar's grammar/type? | Owner, role, tenant, and side effects |
| Resolver/service | Is the business action valid and permitted? | Must enforce checks in code |
| Database/network/file sink | How do downstream parsers treat the input? | Needs its own parameter/builder/ACL |
| Output serialization | Does returned data match the schema type? | Does not replace HTML/DOM escaping |
| Query cost controls | Is the request within resource budgets? | Does not replace validation/authorization |

```mermaid
flowchart TD
    A["Query document + JSON variables"] --> B["Parse + document validation"]
    B --> C{"How is input provided?"}
    C -->|"Variable"| D["Custom scalar parseValue"]
    C -->|"Inline literal"| E["Custom scalar parseLiteral"]
    D --> F["Resolver receives coerced value"]
    E --> F
    F --> G["Authorization + business validation"]
    G --> H["Typed/parameterized downstream calls"]
    H --> I["Custom scalar serialize"]
    I --> J["GraphQL JSON response"]
    K["Body/complexity/rate limits"] --- B
    K --- F
```

**A value that passed a scalar is still untrusted data.** Resolvers must never treat it as safe SQL, shell, HTML, or filesystem strings.

## 3. Three Methods of a Custom Scalar

In GraphQL.js, `GraphQLScalarType` typically declares:

| Method | Where does data come from? | Responsibility |
| --- | --- | --- |
| `parseValue` | Runtime value in GraphQL variables | Validate runtime type and domain contract |
| `parseLiteral` | AST node of an inline literal in the document | Check AST `Kind` and domain contract |
| `serialize` | Value returned by a resolver | Emit representation conforming to contract |

**Variables:**

```graphql
query Read($id: SafeDocumentId!) {
  document(id: $id) {
    title
  }
}
```

```json
{"id": "DOC_42"}
```

**Inline literal:**

```graphql
{
  document(id: "DOC_42") {
    title
  }
}
```

Both input paths must accept or reject **consistently**. An app that checks `parseValue` while letting `parseLiteral` accept any AST kind behaves inconsistently between variables and literals.

### 3.1. Why check AST `Kind`?

A query:

```graphql
{
  document(id: 42) {
    title
  }
}
```

contains a GraphQL `IntValue`, not a `StringValue`. A string-only scalar must reject it rather than coercing `ast.value` into a string merely because it looks like an ID.

### 3.2. Scalars should be pure, with no side effects

GraphQL implementations may call `parseLiteral` during validation or execution; do not assume it runs exactly once. Scalars should:
- Never send emails, query DBs, or fetch URLs.
- Never mutate global state.
- Never check principal-based resource authorization here.
- Never run CPU-heavy regexes on unbounded inputs.
- Return identical outputs for identical inputs under the same policy.
- Reject invalid formats with clear errors instead of silently modifying data.

### 3.3. `serialize` is not an arbitrary formatter

If a resolver returns a number for a string-only scalar contract, `serialize` should catch it rather than calling `String(number)`. That catches backend type bugs early and avoids accidentally dropping leading zeroes from IDs.

Output `serialize` errors can generate GraphQL `errors`, null propagation, and partial data per `NonNull` semantics. Monitor such errors as **server-side contract violations**.

## 4. Defining the `SafeDocumentId` Contract

To review precisely, we define:

- Accepts and returns **strings only**.
- Length between **1 and 64 characters**.
- Contains only ASCII letters `A–Z`, `a–z`, digits `0–9`, hyphens `-`, and underscores `_`.
- No CR/LF/NUL, slashes, backslashes, dots, spaces, or non-ASCII Unicode.
- No implicit trimming, lowercasing, or percent-decoding.
- Never coerce numbers or objects into strings.
- Never check file existence, DB rows, or ownership inside the scalar.
- Reject malformed formats; never truncate.

Examples:

| Input | Expected | Reason |
| --- | --- | --- |
| `DOC_42` | Accept | Matches grammar |
| `RPT-2026` | Accept | Matches grammar |
| `../private` | Reject | Dots and slash |
| `DOC/42` | Reject | Slash |
| `DOC%2F42` | Reject | Percent not in grammar |
| `DOC 42` | Reject | Whitespace |
| `DOC\n42` | Reject | Line break |
| `42` (number) | Reject | Wrong type |
| `DÒC` | Reject | Non-ASCII |
| String longer than 64 | Reject | Exceeds length |

This is an example domain ID. For human names, titles, URLs, or emails, do not force the same grammar just because it is easy to restrict.

## 5. GraphQL.js: Implementing a Standard Scalar Across All Three Coercion Paths

```javascript
import {
  GraphQLScalarType,
  GraphQLError,
  Kind,
} from "graphql";

// Capture a valid prefix and compare against the entire string so we ensure
// the match truly ends at input end, even with trailing newlines.
const ID_PREFIX = /^[A-Za-z0-9_-]{1,64}/u;

export function coerceSafeDocumentId(value) {
  if (typeof value !== "string") {
    throw new TypeError("SafeDocumentId must be a string");
  }

  const match = ID_PREFIX.exec(value);
  if (match === null || match[0] !== value) {
    throw new TypeError("Invalid SafeDocumentId");
  }

  return value;
}

export const SafeDocumentId = new GraphQLScalarType({
  name: "SafeDocumentId",
  description: "ASCII document ID, 1-64 characters",

  serialize(value) {
    return coerceSafeDocumentId(value);
  },

  parseValue(value) {
    return coerceSafeDocumentId(value);
  },

  parseLiteral(ast) {
    if (ast.kind !== Kind.STRING) {
      throw new GraphQLError(
        "SafeDocumentId requires a string literal",
        { nodes: ast }
      );
    }
    return coerceSafeDocumentId(ast.value);
  },
});
```

Key points:

1. `typeof` rejects numbers, objects, arrays, and null instead of coercing.
2. Regex is simple and length-bounded.
3. Comparing `match[0] !== value` verifies a **full-string match**. Some engines allow `$` anchors to match right before a final newline; never rely solely on a regex that merely looks full-match.
4. `Kind.STRING` rejects numeric, enum, and object literals.
5. `parseValue` and `parseLiteral` share **the exact same policy**.
6. `serialize` enforces the output type contract too.
7. Zero file, network, or database I/O.
8. Errors do not echo raw input in responses.

This example uses modern GraphQL.js (such as v16); `GraphQLError` signatures vary across versions, so verify against your actual framework.

## 6. Wiring the Scalar into an Executable Schema

Defining the scalar object is not enough; bind it into the schema and verify resolvers receive the coerced value.

```javascript
import {
  GraphQLSchema,
  GraphQLObjectType,
  GraphQLNonNull,
  GraphQLString,
} from "graphql";
import { SafeDocumentId } from "./safe-document-id.mjs";

export const schema = new GraphQLSchema({
  query: new GraphQLObjectType({
    name: "Query",
    fields: {
      documentTitle: {
        type: GraphQLString,
        args: {
          id: { type: new GraphQLNonNull(SafeDocumentId) },
        },
        async resolve(_source, { id }, context) {
          await context.requireDocumentRead(id);
          const record = await context.documents.getById(id);
          return record?.title ?? null;
        },
      },
    },
  }),
});
```

`requireDocumentRead` and `getById` are illustrative abstractions. In production:
- Principal comes from a trusted session/token.
- Permissions are checked by **subject/action/resource/tenant**.
- DB queries use parameter binding and tenant scoping.
- Never treat a valid scalar ID as proof the user owns the resource.
- Nested resolvers, DataLoaders, and caches enforce their own permissions on sensitive data.

## 7. GraphQL Variables Do Not Replace SQL Parameterization

A GraphQL client must not concatenate user text into query source:

```javascript
// DO NOT DO THIS: user data becomes GraphQL syntax.
const query =
  'query { search(term: "' + userTerm + '") { id } }';
```

Instead, separate a fixed query and variables:

```javascript
const query =
  "query Search($term: String!) { search(term: $term) { id } }";

const variables = { term: userTerm };
const result = await graphqlClient.request(query, variables);
```

**Variables protect GraphQL syntax**, not SQL prepared statements. Inside the resolver:

```javascript
// DO NOT DO THIS:
const sql = "SELECT * FROM documents WHERE id = '" + id + "'";

// DO THIS: DB driver parameter binding using the driver's placeholder syntax.
const result = await db.query(
  "SELECT id, title FROM documents WHERE id = ?",
  [id]
);
```

The parsers sit at **two different boundaries**. A properly typed GraphQL variable string remains untrusted data for SQL, NoSQL, OS shells, XPath, templates, or URL fetches.

## 8. Scalar Input and Business Authorization Are Separate Tasks

A request:

```graphql
query {
  documentTitle(id: "DOC_42")
}
```

has a syntactically valid ID, yet the document may belong to another tenant. If the resolver omits permission checks, that is **BOLA/IDOR**, not a scalar validator bug.

Service example:

```javascript
async function getReadableDocument(principal, id) {
  const resource = await repository.findById(id);

  if (!resource || !policy.canRead(principal, resource)) {
    throw new AccessDeniedError();
  }

  return resource;
}
```

`policy`, `repository`, and `AccessDeniedError` are illustrative interfaces; production must verify account, tenant, role, resource ownership, share status, and action. Depending on security policy, avoid revealing differences between a nonexistent file and an unauthorized file.

**Scalars know formats, not caller identity or permissions.** Never run resource lookups inside `parseLiteral` and assume authorization is solved.

## 9. Nullability, List Coercion, and Defaults

GraphQL wrapper types compose with scalars:

```graphql
type Query {
  optional(id: SafeDocumentId): Document
  required(id: SafeDocumentId!): Document
  many(ids: [SafeDocumentId!]!): [Document!]!
}
```

- `SafeDocumentId!` rejects null/missing per `NonNull` semantics.
- `SafeDocumentId` can accept null via wrapper coercion, without necessarily invoking `parseValue(null)` on the scalar.
- For GraphQL input lists, a single non-list value can be coerced into a one-element list per specification rules where applicable.
- Scalars validate individual elements, **never total list length or total DB queries**.
- Default argument/input field values must also satisfy the type contract; test omitted, null, default, and provided separately.

If clients must send an actual JSON array at transport or cap batches at 50 items, check **at the appropriate boundary or resolver/service**. Never assume `[SafeDocumentId!]!` automatically enforces every desired shape or size.

## 10. Use Enums or Input Objects When They Fit Better Than Scalars

Finite sets:

```graphql
enum Priority {
  LOW
  MEDIUM
  HIGH
}
```

Multi-part structures:

```graphql
enum CurrencyCode {
  VND
  USD
  EUR
}

input MoneyInput {
  currency: CurrencyCode!
  minorUnits: BigIntString!
}
```

These express business APIs far better than a free-form scalar like `"USD:12.30"` when components need individual validation.

GraphQL `Int` is signed 32-bit. For large amounts or decimals requiring exact precision, do not rely on `Float` or JavaScript number rounding. Enforce a fixed-point/decimal policy with clear range and precision bounds.

## 11. UUIDs, IDs, and Canonical Representation

For UUIDs:

```text
550e8400-e29b-41d4-a716-446655440000
```

A scalar must specify:
- Accept only lowercase or allow uppercase too?
- Allow `urn:uuid:` or braces?
- Restrict UUID versions?
- Normalize and return a canonical string?
- Preserve original casing to prevent identity mismatches?
- Bound length and reject whitespace/control characters?

When canonicalization is used, apply it consistently **before comparisons/lookups**, and never silently alter user IDs if the contract requires exact preservation.

Built-in `ID` has different input coercion than a string-only custom scalar in some cases. When leading zeroes matter, never coerce `"00123"` into numeric `123`.

## 12. DateTime Scalars: Format Differs from Calendar Validity

A timestamp:

```text
2026-11-30T10:15:00Z
```

can parse into an instant. Yet a regex matching `YYYY-MM-DDTHH:mm:ss` does not prove a valid calendar date.

The contract must decide:
- RFC 3339 or which ISO 8601 subset?
- Require `Z`/offset, or permit local times?
- Support fractional seconds or leap seconds?
- What range limits apply?
- Normalize to UTC or preserve offsets?
- Milliseconds, microseconds, or nanoseconds?
- Prevent lenient parsers from auto-correcting invalid dates?

Follow **string + size check → strict date parser → calendar/offset validation → canonical output**. Even a well-formatted timestamp does not prove the request is allowed to book or refund in that window—that belongs to the business service.

## 13. URL Scalars and SSRF

A syntactically valid URL **is not automatically safe for backend fetching**. A URL can point to loopback, private IPs, off-policy hosts, or redirect into internal networks.

Narrow policy example:

```javascript
function parseApprovedDocsUrl(value) {
  if (
    typeof value !== "string" ||
    value.length === 0 ||
    value.length > 2048 ||
    /[\u0000-\u001F\u007F]/u.test(value)
  ) {
    throw new TypeError("Invalid URL");
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    parsed.protocol !== "https:" ||
    parsed.origin !== "https://docs.example.com" ||
    parsed.username !== "" ||
    parsed.password !== ""
  ) {
    throw new TypeError("URL outside policy");
  }

  return parsed.href;
}
```

This is an **allowed-origin URL value policy**, not complete SSRF protection. Real HTTP consumers still need DNS/IP checks at connect time, egress firewalls, redirect policies, response limits, timeouts, and credential isolation.

When an API only needs internal documents, a **resource ID** is usually a safer, more stable contract than an arbitrary URL.

## 14. EmailAddress Scalars: Valid Format Does Not Prove Permission to Send

An `EmailAddress` scalar can enforce string type, length bounds, parser validity, Unicode/IDN policy, and control-character rejection. However:
- It does not verify the mailbox exists.
- It does not prove the caller owns that email.
- It does not authorize sending sensitive info to arbitrary addresses.
- It does not replace anti-spam, recipient permission, or consent.
- It does not encode RFC 5322/MIME email headers on its own.

Enforce email verification flows and recipient authorization in the **service layer**; use mailer APIs to construct headers. Avoid complex ReDoS-prone email regexes and treating them as sufficient.

## 15. Decimal Scalars: Precision and Semantics

A decimal string contract might accept:

```text
"0.00"
"12.30"
"125000.50"
```

Specify:
- Strings only; never coerce floating-point numbers.
- Fixed decimal separator, locale-independent.
- Fixed or bounded integer/fraction digits.
- No exponents, whitespace, or out-of-contract signs.
- Decimal/fixed-point arithmetic.
- Min/max, currency units, and rounding at the business layer.

A properly formatted value can still exceed refund limits or violate transaction rules. Scalars do not approve actions.

## 16. JSON Scalars Widen the Trust Boundary

Schema:

```graphql
scalar JSON

type Query {
  orders(filter: JSON): [Order!]!
}
```

If a resolver forwards the raw JSON object as a NoSQL filter:

```javascript
// DO NOT DO THIS: user input becomes raw database query object.
async function orders(_source, { filter }, context) {
  return context.db.collection("orders")
    .find(filter)
    .toArray();
}
```

then clients can choose query keys and operators outside the business API, causing NoSQL operator injection, missing tenant scope, or heavy queries.

Replace with typed filters:

```graphql
enum OrderStatus {
  NEW
  PAID
  SHIPPED
}

input OrderFilterInput {
  status: OrderStatus
  createdAfter: DateTime
}

type Query {
  orders(filter: OrderFilterInput, first: Int = 20): [Order!]!
}
```

The resolver constructs only server-chosen operators:

```javascript
async function orders(_source, { filter, first }, context) {
  await context.requirePermission("orders:list");

  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid pagination");
  }

  const criteria = {
    tenantId: context.authenticatedTenantId,
  };

  if (filter?.status) {
    criteria.status = filter.status;
  }
  if (filter?.createdAfter) {
    criteria.createdAt = { $gte: filter.createdAfter };
  }

  return context.orders.findAuthorized(criteria, first);
}
```

`$gte` is a **server-authored operator**, never a client-supplied key. `findAuthorized` must still enforce resource scope in the repository.

If a `JSON` scalar is truly required for extension metadata:
1. Cap max bytes, depth, key count, and array length.
2. Restrict key names and value types.
3. Validate objects against a schema in the service.
4. Never deep-merge data into privileged objects.
5. Never pass directly to DB/shell/template/policy engines.
6. Enforce tenant authorization and quotas.
7. Test second-order usage across queues, caches, and workers.

## 17. Unicode, Decoding, and Canonicalization

A scalar must define **which representation is accepted**. Data may pass through JSON string decoding, GraphQL literal escape decoding, URL decoding at another layer, Unicode normalization, or DB driver conversion.

For instance, if a scalar accepts `"DOC%2F42"` and a downstream service calls `decodeURIComponent`, `/` appears and alters semantics in path/URL sinks.

Defenses:
- Never decode multiple times unconditionally.
- Choose and document a domain canonical form.
- Validate the **final value right before use**.
- Never silently trim or lowercase untrusted IDs.
- For Unicode, specify normalization, case sensitivity, and confusables policy.
- Test CR/LF, NUL, Unicode separators, and percent-encoded forms.
- Use builders/parameterization at downstream sinks.

**GraphQL does not automatically percent-decode string variables into URLs/paths.** If another step decodes after coercion, that step is responsible for upholding the contract.

## 18. ReDoS and Resource Consumption in Scalars

Scalars can run many times during validation/execution, across input lists, and via many aliases. Using regexes with ambiguous nested repetitions or heavy parsers can burn excessive CPU.

Example of a regex pattern needing scrutiny:

```regex
^(a+)+$
```

In backtracking engines, near-matching failing inputs can blow up match attempts. Do not test huge pathological inputs on production.

Mitigations:
- Use simple character classes for IDs.
- Bound length **before running regexes**.
- Use dedicated parsers for URLs, emails, and DateTime.
- Avoid side effects in `parseLiteral`/`parseValue`.
- Bound query document size, depth, field count, aliases, and total query cost.
- Bound input lists, pagination, and per-tenant request rates.
- Use timeouts or worker isolation if running user-controlled regexes.
- Monitor p95/p99 and event-loop lag in Node.js.

**Well-written scalars do not replace GraphQL DoS protections.**


## 19. GraphQL Query Complexity, Aliases, and Batching

Even when every scalar rejects malformed input, a client can send a document with many selection sets, aliases, fragments, huge pagination, or multiple operations. Example:

```graphql
query {
  first: documentTitle(id: "DOC_1")
  second: documentTitle(id: "DOC_2")
  third: documentTitle(id: "DOC_3")
}
```

Three aliases are normal. Yet **unbounded alias/field counts and downstream costs** can exhaust resources.

Controls needed:
1. Bound HTTP body bytes and GraphQL document size.
2. Enforce schema-appropriate query depth and complexity limits.
3. Enforce field/alias counts and operation batching policies.
4. Enforce pagination maximums and nesting/cyclic relationship budgets.
5. Rate/concurrency limits per principal/tenant.
6. Timeouts, cancellation, and DB query budgets.
7. Persisted operations or allowlisted documents where suitable.
8. Monitor request cost, latency, and backend calls.
9. Never use disabling introspection as a substitute for authorization.
10. Account for nested resolver cost, not merely scalar input count.

**Scalar validation is a data layer; query cost is an availability layer.**

## 20. Error Handling: Fail Closed Without Leaking Information

When a scalar rejects data, GraphQL servers typically return `errors` per schema/execution contracts. Distinguish:

- **Input coercion error:** client passed wrong type or format.
- **Document validation error:** query violates schema.
- **Authorization error:** principal lacks permission for action.
- **Output serialization error:** resolver returned invalid type.
- **Downstream error:** database/network/service failure.

Never return verbatim:
- Secrets, tokens, or PII in arguments.
- Raw GraphQL variables holding sensitive data.
- Database queries with private parameters.
- Stack traces, filesystem paths, or internal service addresses.
- Source code or internal object states.

Log minimally: request/operation ID, scalar name, error code, size bucket, tenant/principal ID per policy, latency, and query cost. A rejected input is not necessarily an attack; outdated clients or schema mismatches also trigger errors.

### 20.1. Partial `data` and `errors`

GraphQL responses can return **partial `data`** alongside `errors`, depending on `NonNull` propagation and field failures. HTTP 200 never proves every field succeeded. Tests must inspect response structure and ensure unauthorized data does not leak when authorization fails.

## 21. Python/graphql-core: Implementing `parse_value` and `parse_literal`

In Python, `graphql-core` offers an equivalent `GraphQLScalarType` API using snake_case arguments.

```python
import re
from graphql import GraphQLError, GraphQLScalarType
from graphql.language.ast import StringValueNode

SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def coerce_safe_document_id(value: object) -> str:
    if type(value) is not str:
        raise GraphQLError("SafeDocumentId requires a string")

    if SAFE_ID.fullmatch(value) is None:
        raise GraphQLError("Invalid SafeDocumentId")

    return value

def parse_safe_id_literal(node, _variables=None) -> str:
    if not isinstance(node, StringValueNode):
        raise GraphQLError(
            "SafeDocumentId requires string literal",
            nodes=[node],
        )

    return coerce_safe_document_id(node.value)

SafeDocumentId = GraphQLScalarType(
    name="SafeDocumentId",
    description="ASCII document identifier, 1-64 characters",
    serialize=coerce_safe_document_id,
    parse_value=coerce_safe_document_id,
    parse_literal=parse_safe_id_literal,
)
```

Here:
- `re.fullmatch` with `\Z` checks the entire string without letting a trailing newline slip past.
- Never call `str(value)` to coerce numbers/objects into strings.
- `StringValueNode` is required for inline literals.
- Input and output share the same contract.
- Zero DB/network/file calls in coercion.

This example uses common `graphql-core` 3 APIs; verify your version and how Graphene, Strawberry, Ariadne, or other adapters register scalars.

### 21.1. Never use `str(value)` as a sanitizer

`str(None)` yields `"None"`, `str(True)` yields `"True"`, and `str(123)` yields `"123"`. If the API specifies string-only IDs, silent coercion changes meaning and hides client bugs.

### 21.2. Assert exact error types

In production tests, assert `GraphQLError` or the specific coercion exception rather than catching overly broad `Exception`. Running tests through GraphQL execution also verifies the scalar is actually wired into the schema.

## 22. Java/graphql-java: `Coercing` and API Changes Across Versions

In Java, `graphql-java` pairs `GraphQLScalarType` with a `Coercing` implementation. The three roles match:
- `serialize` for output.
- `parseValue` for variables.
- `parseLiteral` for GraphQL AST literals.

**Version note:** `Coercing` method signatures vary across versions, adding parameters such as `GraphQLContext`, `Locale`, and `CoercedVariables`. Do not copy an implementation from another version while dropping context/variable parameters or exception types.

A data-only validation helper:

```java
// PSEUDOCODE helper; exception class is illustrative.
String parseSafeDocumentId(Object value) {
    if (!(value instanceof String text)) {
        throw new InvalidScalarValue("Expected string");
    }

    if (text.length() == 0 || text.length() > 64) {
        throw new InvalidScalarValue("Invalid length");
    }

    for (int i = 0; i < text.length(); i++) {
        char c = text.charAt(i);
        boolean valid =
            (c >= 'A' && c <= 'Z') ||
            (c >= 'a' && c <= 'z') ||
            (c >= '0' && c <= '9') ||
            c == '_' || c == '-';

        if (!valid) {
            throw new InvalidScalarValue("Invalid character");
        }
    }

    return text;
}
```

In real `Coercing`, throw the appropriate exception (`CoercingParseValueException`, `CoercingParseLiteralException`, `CoercingSerializeException`) per path. `InvalidScalarValue` is illustrative, not a graphql-java class.

A solid implementation:
1. Checks exact `String` type.
2. Checks length and every ASCII character.
3. Checks `StringValue` AST in `parseLiteral`.
4. Stays pure and synchronous.
5. Throws the matching exception.
6. Tests GraphQL execution with the scalar registered.

## 23. .NET GraphQL Frameworks: Same Contract, Different Adapters

.NET GraphQL frameworks like Hot Chocolate or GraphQL.NET have their own APIs for declaring custom scalars. Never assume a JavaScript or Python implementation's API maps directly.

Verify:
- Which CLR types does the scalar accept and serialize?
- Where are GraphQL literal ASTs versus variable values handled?
- Does value coercion have default fallbacks or implicit conversions?
- Are nullable and list wrappers handled accurately?
- Does conversion call databases or DI services inside the scalar?
- How are exceptions mapped to GraphQL errors?
- Are string dates/times/URLs parsed by an overly lenient parser?
- Does the custom scalar still work after schema stitching/federation?

**General principle:** domain values need explicit grammar, consistent literal/variable parsing, strict output contracts, and authorization in resolvers. Whenever framework APIs change, test on the real target runtime.

## 24. Federation, Gateways, and Inter-Service Boundaries

In GraphQL federation, a gateway or router may validate queries against the composed schema and forward subqueries to services. However:
- A subgraph might expose a field using a similarly named scalar with a different implementation.
- A service might accept input over REST/queues, bypassing the GraphQL scalar.
- Gateway and subgraph may handle custom scalar values differently.
- Authorization may live across layers; a single gateway check may lack resource-level context.
- Router query cost does not automatically cap every downstream DB query.
- Federation entity references may carry syntactically valid IDs belonging to the wrong tenant.

### 24.1. Never use scalars as trust markers between services

Even when the gateway sees a valid `SafeDocumentId`, the subgraph must still:
- Check principal, tenant, and action.
- Use typed repository APIs.
- Never re-decode IDs inconsistently with the contract.
- Never trust client-supplied owner, role, or tenant IDs.
- Never pass IDs to filesystems or URL parsers without sink policies.

A GraphQL schema is a **data contract**, not a substitute for service-to-service authentication and authorization.

## 25. GraphQL.js Unit Tests: Testing All Three Methods

For `SafeDocumentId` in Section 5:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { Kind } from "graphql";
import {
  SafeDocumentId,
  coerceSafeDocumentId,
} from "./safe-document-id.mjs";

test("accepts allowed IDs", () => {
  assert.equal(coerceSafeDocumentId("DOC_42"), "DOC_42");
  assert.equal(coerceSafeDocumentId("RPT-2026"), "RPT-2026");
});

test("rejects malformed variable values", () => {
  const invalid = [
    "",
    "a".repeat(65),
    "../secret",
    "DOC/42",
    "DOC%2F42",
    "DOC\n42",
    "DOC\r42",
    "DOC\u000042",
    "DOC\u2028",
    "DÒC",
    42,
    null,
    ["DOC_42"],
    { id: "DOC_42" },
  ];

  for (const value of invalid) {
    assert.throws(() => SafeDocumentId.parseValue(value));
  }
});

test("literal AST kind must be string", () => {
  assert.equal(
    SafeDocumentId.parseLiteral({
      kind: Kind.STRING,
      value: "DOC_42",
    }),
    "DOC_42"
  );

  assert.throws(() =>
    SafeDocumentId.parseLiteral({
      kind: Kind.INT,
      value: "42",
    })
  );

  assert.throws(() =>
    SafeDocumentId.parseLiteral({
      kind: Kind.STRING,
      value: "DOC/42",
    })
  );
});

test("output contract is strict", () => {
  assert.equal(SafeDocumentId.serialize("DOC_42"), "DOC_42");
  assert.throws(() => SafeDocumentId.serialize(42));
  assert.throws(() => SafeDocumentId.serialize("DOC/42"));
});
```

These are unit tests of the scalar itself; they do not yet verify that the GraphQL runtime uses this scalar on the expected fields.

### 25.1. Why include negative tests for trailing newlines?

If an app uses a regex with an end anchor without checking full-match semantics, some engines allow `$` before a trailing newline. Testing `"DOC\n"`, `"DOC\r"`, Unicode line separators, and NUL catches that bug.

### 25.2. Reject invalid values rather than mutating them

Do not write:

```javascript
// DO NOT DO THIS for identifiers: silently mutating input.
function normalizeId(raw) {
  return String(raw).trim().slice(0, 64);
}
```

`" DOC_42 "` and `"DOC_42"` would silently collapse into one another. For domain IDs tied to authorization, canonicalization must be a **deliberate contract decision**, not a generic "cleaning" hack.

## 26. Integration Tests: GraphQL Runtime with Variables

To prove resolvers are **never called** when a scalar rejects:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import {
  graphql,
  GraphQLSchema,
  GraphQLObjectType,
  GraphQLNonNull,
  GraphQLString,
} from "graphql";
import { SafeDocumentId } from "./safe-document-id.mjs";

function makeSchema(calls) {
  return new GraphQLSchema({
    query: new GraphQLObjectType({
      name: "Query",
      fields: {
        documentTitle: {
          type: GraphQLString,
          args: {
            id: { type: new GraphQLNonNull(SafeDocumentId) },
          },
          resolve(_source, { id }) {
            calls.push(id);
            return "Demo title";
          },
        },
      },
    }),
  });
}

test("valid variable reaches resolver, invalid does not", async () => {
  const calls = [];
  const schema = makeSchema(calls);
  const source =
    "query Q($id: SafeDocumentId!) { documentTitle(id: $id) }";

  const accepted = await graphql({
    schema,
    source,
    variableValues: { id: "DOC_42" },
  });

  assert.equal(accepted.errors, undefined);
  assert.equal(accepted.data.documentTitle, "Demo title");
  assert.deepEqual(calls, ["DOC_42"]);

  const rejected = await graphql({
    schema,
    source,
    variableValues: { id: "DOC/42" },
  });

  assert.ok(rejected.errors?.length);
  assert.deepEqual(calls, ["DOC_42"]);
});
```

Key check: an invalid variable never runs the resolver. This integration test lacks authorization because the resolver is only a spy; production needs separate permission tests.

## 27. Integration Tests: Inline Literals Cannot Bypass Either

```javascript
test("inline literal follows the same policy", async () => {
  const calls = [];
  const schema = makeSchema(calls);

  const invalid = await graphql({
    schema,
    source: '{ documentTitle(id: "DOC/42") }',
  });

  assert.ok(invalid.errors?.length);
  assert.deepEqual(calls, []);

  const wrongKind = await graphql({
    schema,
    source: "{ documentTitle(id: 42) }",
  });

  assert.ok(wrongKind.errors?.length);
  assert.deepEqual(calls, []);

  const valid = await graphql({
    schema,
    source: '{ documentTitle(id: "DOC_42") }',
  });

  assert.equal(valid.errors, undefined);
  assert.deepEqual(calls, ["DOC_42"]);
});
```

In real test files, share `makeSchema` and the imports from Section 26; the snippet above continues that same test module.

**Do not test only the helper.** A framework may wire schemas differently, replace a scalar with a default resolver, or use `String` instead of `SafeDocumentId` on a mutation—bugs helper tests will miss.

### 27.1. Testing output `serialize` at runtime

Add a schema field returning `SafeDocumentId` whose resolver intentionally returns a number. Expect a GraphQL error and proper `data`/null behavior per schema. This catches backend contract violations, not just invalid inputs.

### 27.2. Testing authorization independently

With two principals:
- Principal A is permitted to read `DOC_42` → succeeds.
- Principal B lacks permission for `DOC_42` despite a valid ID → denied.
- No private fields or download URLs appear in B's response.
- DataLoader/caches never serve A's result to B when permissions differ.

## 28. Python Tests: Strict String-Only Coercion

For the `graphql-core` scalar in Section 21:

```python
import pytest
from graphql import GraphQLError
from graphql.language.ast import StringValueNode, IntValueNode

@pytest.mark.parametrize("value", [
    "",
    "a" * 65,
    "../private",
    "DOC/42",
    "DOC%2F42",
    "DOC\n42",
    "DOC\r42",
    "DÒC",
    42,
    None,
    ["DOC_42"],
])
def test_invalid_variable_values(value):
    with pytest.raises(GraphQLError):
        SafeDocumentId.parse_value(value)

def test_valid_literal():
    node = StringValueNode(value="DOC_42")
    assert SafeDocumentId.parse_literal(node) == "DOC_42"

def test_literal_wrong_kind():
    node = IntValueNode(value="42")
    with pytest.raises(GraphQLError):
        SafeDocumentId.parse_literal(node)

def test_serialize_output_contract():
    assert SafeDocumentId.serialize("DOC_42") == "DOC_42"
    with pytest.raises(GraphQLError):
        SafeDocumentId.serialize(42)
```

These tests exercise only the scalar functions. Run `graphql_sync` or `graphql` with a real schema to confirm GraphQL argument coercion, null/list handling, and resolver execution paths.

## 29. Comprehensive Test Matrix

| Case | Boundary | Expected |
| --- | --- | --- |
| Variable `"DOC_42"` | `parseValue` | Accept |
| Literal `"DOC_42"` | `parseLiteral` | Accept |
| Numeric variable `42` | `parseValue` | Reject |
| Int literal `42` | AST kind | Reject |
| Boolean/enum/object literal | AST kind | Reject |
| Object/array variable | Runtime type | Reject |
| Empty string | Grammar | Reject |
| String over 64 chars | Length | Reject |
| Trailing CR/LF/Unicode separator | Exact match | Reject |
| Path-like `../` | ID grammar | Reject |
| Encoded `%2F` | Representation | Do not auto-decode |
| Unicode confusables | Character policy | Reject for ASCII-only ID |
| Missing non-null argument | GraphQL wrapper | Reject |
| Null non-null argument | GraphQL wrapper | Reject |
| Nullable argument receives null | Wrapper | Per schema contract |
| List single-value coercion | GraphQL list | Per specification |
| List of thousands of IDs | Resource budget | Bounded |
| Nested input object | GraphQL coercion | Scalar still executes properly |
| Default value | Schema default coercion | Consistent |
| Resolver output returns number | `serialize` | GraphQL error |
| DateTime invalid calendar date | Date parser | Reject |
| DateTime missing offset | Date contract | Reject if timezone required |
| URL outside origin allowlist | URL policy | Reject |
| URL redirecting to private IP | Fetch sink | Dedicated SSRF defense |
| Valid-format unverified email | Business workflow | Not treated as owned |
| Decimal overflow/rounding | Numeric contract | Reject or handle per spec |
| JSON scalar with operator-like fields | NoSQL sink | Never forward raw filter |
| GraphQL query concatenating raw user text | GraphQL syntax | Replace with variables |
| SQL concatenating raw ID | DB syntax | Use prepared/bind parameters |
| Cross-tenant ID | Authorization | Reject |
| Many aliases/fragments | GraphQL query cost | Bounded |
| Pathological regex input | Scalar CPU budget | No ReDoS |
| Error containing secret | Logging/response | Never leaked |
| Divergent gateway/subgraph policies | Federation | Consistent contract |
| Framework/scalar library upgrade | Regression | Re-run full suite |

Negative tests passing simply because the server **rejects every request** are meaningless without positive tests confirming legitimate behavior works.

## 30. Real-World Example: Multi-Tenant Document Downloads via GraphQL

A document management system lets users:
- Read metadata.
- Rename documents.
- Download contents.
- Share with time limits.
- Filter lists by status.

Schema:

```graphql
scalar SafeDocumentId

type Document {
  id: SafeDocumentId!
  title: String!
  downloadUrl: String
}

type Query {
  document(id: SafeDocumentId!): Document
}

input RenameDocumentInput {
  id: SafeDocumentId!
  title: String!
}

type Mutation {
  renameDocument(input: RenameDocumentInput!): Document!
}
```

### 30.1. Risky design

```javascript
// DO NOT DO THIS: skips authorization, concatenates ID into SQL.
async function document(_source, { id }, context) {
  const sql = "SELECT * FROM documents WHERE id = '" + id + "'";
  return context.db.raw(sql);
}
```

Flaws:
1. Scalar matches grammar yet SQL is still raw-concatenated.
2. No tenant ownership check.
3. Other users' documents can be read via guessable IDs.
4. No limit on read volume when aliases repeat.
5. Nested `downloadUrl` field can leak signed URLs.
6. Caches may not partition by permissions.
7. If `title` enters HTML, XSS can still occur.

### 30.2. Recommended design

```mermaid
flowchart TD
    A["Client: query + variables"] --> B["GraphQL parse + cost limits"]
    B --> C["SafeDocumentId parseValue/parseLiteral"]
    C --> D["Resolver"]
    D --> E["Authenticated principal + tenant"]
    E --> F["Resource/action authorization"]
    F --> G["Parameterized repository query"]
    G --> H["Server-owned storage key / policy"]
    H --> I["GraphQL serialize + JSON response"]
    J["Safe download URL and TTL"] --- H
    K["Monitoring and quotas"] --- B
```

Correct flow:
1. HTTP and query limits before execution.
2. Scalar checks ID grammar.
3. Resolver calls domain service with principal.
4. Domain service verifies read/write/share permissions.
5. Repository uses parameters/typed methods with tenant scope.
6. Storage keys are server-managed; raw IDs are never arbitrary filesystem paths.
7. Download URLs are issued with proper action, scope, and expiry.
8. `serialize` ensures output IDs conform to type.
9. Frontend uses DOM text APIs/output encoding for `title`.
10. Audits log action/resource IDs without logging raw secrets.

### 30.3. Why scalars are not enough

Even when every input has a properly formatted ID:
- User A can guess an ID belonging to User B.
- A mutation may request rename when the user holds only read access.
- A nested resolver may omit permission checks.
- A DataLoader cache may return an object from the wrong tenant.
- A GraphQL query can invoke many aliases and overload the server.
- A download URL can leak data if TTL or scope is wrong.

Each issue belongs to a boundary **separate from scalar validation**.

## 31. Stored/Second-Order Injection in GraphQL Workflows

A value accepted by a GraphQL scalar may be stored in a DB and later reused in:
- A worker generating PDFs/reports.
- Email templates.
- File paths or download filenames.
- Search indexes or query builders.
- Admin dashboard HTML.
- CSV exports.
- Prompts sent to AI services.

For example, `title: String!` holds valid text, yet when a worker passes it into a template expression or CSV cell, a new parser assigns different meaning to that data.

**Principle:** validation at GraphQL input does not prove data is safe for **subsequent sinks**. Encode/serialize properly at every sink, including data pulled from databases, queues, or caches.

## 32. Code Review and Defense-in-Depth Architecture

A well-designed protective custom scalar has these traits:

- **Meaningful name:** `SafeDocumentId` is better than generic `SafeString`.
- **Clear contract:** types, length, charset, canonical form, error behavior.
- **No implicit coercion:** reject wrong runtime/AST types.
- **Literal-variable consistency:** identical helper/logic.
- **Output checks:** `serialize` never masks backend bugs.
- **Low cost:** no I/O, simple regexes, bounded inputs.
- **Versioning:** policy changes include tests for clients and defaults.
- **Pure functions:** no side effects prior to authorization.
- **Schema fit:** use enums or input objects when the domain warrants them.
- **Sink-specific:** DB, query, URL, file, and HTML each use dedicated safe APIs.
- **Authorization:** subject/action/resource/tenant in services.
- **Operational controls:** body sizes, query complexity, rates, timeouts.
- **Observability:** metrics never leak raw user data.

### 32.1. Permission boundaries do not live inside data types

A document with a valid ID belonging to another tenant must be denied. A validly formatted email for a disallowed recipient must be denied. A valid HTTPS URL pointing to a prohibited host must not be fetched.

Keep **syntactic validity**, **semantic validity**, **authorization**, and **resource budgets** cleanly separated.

## 33. Common Anti-Patterns

| Anti-pattern | Why it is wrong | Alternative |
| --- | --- | --- |
| Implementing only `parseValue` | Literals take another path | Implement/test `parseLiteral` |
| Implementing only `parseLiteral` | Variables take another path | Implement/test `parseValue` |
| `parseLiteral = ast.value` | Skips AST kind check | Check `Kind.STRING` / expected kind |
| Coercing `String(value)` on all inputs | Violates type contract, risks collisions | Reject wrong runtime types |
| Regex with anchor without newline tests | Can match less than the full string | Compare full match / `fullmatch` |
| Massive regexes for email/URL/DateTime | ReDoS and wrong semantics | Dedicated parsers |
| Scalars querying DB or network | Side effects, unpredictable budgets | Pure coercion + services |
| `SafeString` stripping all punctuation | Corrupts data, wrong output context | Domain scalars + sink escaping |
| `JSON` scalar for all filters | Operator/config injection | Typed input objects/enums |
| Concatenating user input into GraphQL queries | Data becomes GraphQL syntax | Variables |
| Assuming variables protect SQL | Two distinct parsers | SQL bind parameters |
| Fetching a URL just because it parsed | SSRF still exists | Egress/host/IP/redirect policies |
| Skipping authz because ID matches format | BOLA/IDOR | Subject/action/resource ACLs |
| Silent trim/lowercase/decode | Alters ID meaning and enables bypasses | Explicit canonical contracts |
| Using `Int` for large monetary amounts | Range and precision issues | Decimal/BigIntString with policy |
| Output serializer coercing all types | Hides backend bugs | Strict `serialize` |
| Skipping list/null/default tests | Wrong GraphQL wrapper semantics | Execution tests |
| Unbounded query complexity | DoS despite strict scalars | Query cost/rate budgets |
| Logging raw GraphQL variables | Leaks PII/credentials | Minimal structured logs |
| Testing helper only without schema | Runtime wiring may differ | Integration `graphql` tests |

## 34. Code Review Checklist

1. Which **domain value** does the scalar define? Would an enum or input object fit better?
2. Does `parseValue` reject wrong runtime types?
3. Does `parseLiteral` check AST `Kind`?
4. Do both input methods share the exact same contract?
5. Does `serialize` validate the output type?
6. Is the length/bytes/charset contract clear?
7. Is canonicalization documented? Does any decode/trim/case-fold happen after validation?
8. Are there complex regexes vulnerable to ReDoS?
9. Is there any I/O or side effect inside coercion?
10. Are missing, null, list, and default behaviors tested per the GraphQL spec?
11. Is the scalar attached to every corresponding schema field?
12. Do any input objects contain `JSON` scalars or unrestricted nested data?
13. Are variables used instead of GraphQL query string concatenation?
14. Does SQL use parameters? Does NoSQL use typed/allowed operators?
15. Do URL/HTTP fetches enforce SSRF, egress, and redirect policies?
16. Do file/path operations enforce root confinement and authorization?
17. Do HTML/client DOM sinks apply context-aware output encoding?
18. Do resolvers check subject/action/resource/tenant permissions?
19. Do nested resolvers, DataLoaders, and caches preserve permissions?
20. Are max query depth, complexity, aliases, pagination, and body bytes enforced?
21. Do metrics and error handling avoid leaking secrets?
22. Are there positive tests for valid values?
23. Are there negative tests for wrong types, overlong inputs, CR/LF, Unicode, and encoded inputs?
24. Are literal, variable, and output paths tested inside the real GraphQL execution engine?
25. Are cross-tenant principals tested with syntactically valid IDs?
26. Are regression tests re-run after upgrading GraphQL runtimes or scalar libraries?

**A scalar named `SafeString` is no proof that input is safe.** Always inspect **the coercion contract, downstream parsers, and caller permissions**.

## 35. Self-Assessment Questions

1. How does a custom scalar differ from built-in `String`?
2. Which input path does `parseValue` handle?
3. Does `parseLiteral` receive an AST node or raw GraphQL source?
4. Why must a string-only scalar check `Kind.STRING`?
5. How does `serialize` uphold output contracts?
6. Why must literals and variables obey the same policy?
7. Why is `String(42)` not valid validation for a string-only ID?
8. Why should scalars avoid querying the database to check ownership?
9. Which language's injection does GraphQL variables help prevent?
10. Do GraphQL variables replace SQL prepared statements?
11. Why must a regex using an end anchor be tested with trailing newlines?
12. What problems can an overly broad `JSON` scalar cause in a NoSQL resolver?
13. When is an enum better than a custom scalar?
14. Does a validly formatted UUID prove the user owns the object?
15. What does `DateTime` need beyond a formatting regex?
16. Is a syntactically valid URL guaranteed safe for backend fetches?
17. Does a validly formatted email prove the mailbox is verified?
18. What limitations does GraphQL `Int` have when handling money?
19. Why is `"DOC%2F42"` not automatically percent-decoded by GraphQL?
20. Does a scalar inside a list cap the total number of elements?
21. Which layer is responsible for Nullable and NonNull?
22. Can a GraphQL output error create partial data?
23. Why are query depth/aliases/cost budgets needed even with strict scalars?
24. Can IDOR/BOLA still occur when IDs match the grammar?
25. Why do helper unit tests not replace schema integration tests?
26. If input is stored in a DB and later rendered in HTML, what protection is needed?
27. When a federation gateway and subgraph have differing scalar policies, what should be tested?
28. What proves resolvers **do not run** when scalar input is rejected?

## 36. Summary

**Custom scalar validation** lets a GraphQL schema bind domain values such as IDs, UUIDs, DateTimes, Emails, or URLs to an explicit coercion contract. In GraphQL.js, consistently implement and test **`parseValue` for variables, `parseLiteral` for inline AST literals, and `serialize` for response values**. Scalars should be **pure, lightweight, fail-closed, strictly typed, and have a documented canonical representation**.

GraphQL variables isolate input from **GraphQL document syntax**, yet **never replace SQL parameterization, typed NoSQL query builders, URL/SSRF policies, filesystem confinement, or HTML output encoding**. Scalars also do not verify owner, tenant, or action; **business authorization must run in resolvers/services**, even when IDs are well-formed.

Protecting availability requires additional body, depth, complexity, alias, pagination, and rate limits; testing must cover literals, variables, outputs, nullable/list/defaults, Unicode/control characters, downstream actions, and cross-tenant principals. When applications use `JSON` scalars or dynamic GraphQL documents, also audit for operator injection and data turning into syntax at subsequent sinks.

**The most important question during code review:** "Does this scalar force every GraphQL input path to obey the same contract, and after passing the scalar, which **authorization, resource, and downstream parser** boundaries must the resolver still enforce?"
