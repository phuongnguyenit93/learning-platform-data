# Validate Before Business Logic: Checking Input at Trust Boundaries Before Executing Business Operations

## 1. Why Must You Validate Before Business Logic?

**Validate before business logic** means that data from requests, queues, webhooks, files, or external sources must be verified for **type, structure, value, size, cross-field relationships, and business contract** before becoming input to privileged operations such as writing to a database, sending email, running commands, reading documents, exporting reports, or calling other services.

Suppose an API creating a report export job receives:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Invalid input might replace `format` with an unsupported value, `include_archived` with the string `"false"`, or `report_id` with an object carrying the syntax of a NoSQL operator. If business code consumes those values immediately, the consequences can be wrong queries, exporting the wrong data, or authorization failures.

A safe pipeline is:

~~~text
Receive bytes
  -> enforce size and parser limits
  -> parse into data structure
  -> validate schema/type/range/enum/cross-field
  -> authenticate actor and check authorization/resource scope
  -> check state and business rules
  -> execute operation via safe API at sink
  -> construct response per output contract
  -> output-encode/serialize for the exact context
~~~

**Do not confuse validation with authorization or injection prevention at the sink.** A valid ID string can still point to another tenant's report; a valid `title` field must still be bound into SQL instead of concatenated into SQL source.

This lesson belongs to the **"Input and output relationship"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, which studies injection when untrusted data is interpreted as commands, queries, or executable syntax; covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses. The lesson focuses on the **ordering of boundaries input → business logic → output**, without treating validation as a filter that replaces all other protections.

### Learning Objectives

1. Distinguish parsing, input validation, canonicalization, semantic validation, authorization, and output encoding.
2. Identify where untrusted data enters business logic and side effects.
3. Use typed schemas, allowlisted fields, enums, numeric ranges, resource limits, and nested constraints.
4. Handle duplicate keys, type confusion, normalization, and parser differentials.
5. Use validated DTOs instead of raw requests; do not fall back to broad-privilege operations.
6. Design workflows with preconditions and transactions/guarded writes suited for concurrency.
7. Understand why SQL parameterization, shell argv, output encoding, and prompt/tool guards remain mandatory.
8. Write unit/integration tests proving invalid input **produces zero side effects**.

## 2. Architecture: Input Boundary, Business Boundary, Output Boundary

~~~mermaid
flowchart TD
    A["HTTP / Queue / File / Webhook / LLM"] --> B["Untrusted bytes / values"]
    B --> C["Body size, encoding, parser limits"]
    C --> D["Parse and validate schema"]
    D --> E{"Contract valid?"}
    E -->|No| X["Controlled rejection; no side effects"]
    E -->|Yes| F["Canonicalize per field contract"]
    F --> G["Validate domain constraints"]
    G --> H["Trusted actor / authorization"]
    H --> I{"Authorized?"}
    I -->|No| X
    I -->|Yes| J["Business rules / transaction"]
    J --> K["DB, command, network, file"]
    K --> L["Response DTO / allowed fields"]
    L --> M["Encode / serialize per sink"]
    M --> N["Client / downstream"]
~~~

The flow above depicts **logical dependencies**, not mandating that authentication run after body parsing. In practice, middleware can authenticate the actor before reading the entire request to save resources. The invariant is: **never execute privileged business actions before required checks complete**.

### 2.1. Two trust layers that cannot be merged

The **input boundary** determines the meaning and validity of data. The **output/sink boundary** determines **which language/syntax** receives that data: SQL, URL, HTML, CSS, shell, XPath, template, CSV, or prompt.

A title `O'Brien` is valid business data; there is no need to strip apostrophes on input. When storing, use parameterized SQL; when rendering, HTML-escape per context; when exporting CSV, apply spreadsheet formula injection policies per contract.

### 2.2. Previously validated input may still need re-checking

A message stored in a queue may have been sent by an older producer. A comment fetched from a database remains **stored user input** when sent to HTML. A resource authorized at job creation time may change tenant/state before the job runs. Every consumer must check the preconditions it depends on at the **time of use**.

## 3. Untrusted Data Sources

| Source | Example | Risk |
| --- | --- | --- |
| HTTP path/query | `?limit=50000`, `/reports/:id` | Type/range, enumeration |
| JSON/form body | Nested objects, unknown fields | Mass assignment, operator injection |
| Cookie/header | Locale, correlation ID | Spoofing, log/CRLF injection |
| Database | User-stored content | Second-order injection |
| Webhook | Payment status, resource ID | Signature/replay/schema and object scope |
| Message queue | Job type/version/arguments | Producer drift, poison event |
| File upload | Filename/MIME/content | Parse bombs, traversal, malicious formats |
| External API | URL, price, error body | Contract drift, untrusted text |
| Cache/search index | Serialized state | Stale/corrupted data |
| Plugin config | Handler type/URL | Allowlist bypass |
| AI model output | Proposed tool and arguments | Prompt injection, fabricated authorization |
| CLI/process args | Filename, flags | Option/command injection |

**"Internal" does not mean "trusted"**. Data provenance must be verified per protocol; yet even a signed message from a provider requires schema validation and correlating resources with internal data.

## 4. Five Verification Levels: From Bytes to Domain Decisions

### 4.1. Size and parser budgets

Set limits before reading the body into memory, capping nesting depth, array element counts, string lengths, parse time, and field counts. Syntactically valid JSON with millions of elements can still cause DoS. There is no need for one global threshold across all endpoints: **budgets depend on the business contract**.

### 4.2. Syntax

JSON/XML/YAML/Protobuf must be parsed strictly in the accepted format. If the parser errors, **reject** rather than trying to guess another format with broader privileges.

### 4.3. Schema

Do fields have exact types and required/optional semantics? Are unknown fields rejected? Do nested objects have their own schemas? Does the operation discriminator belong to a registered enum?

### 4.4. Value domains and cross-field relationships

`format∈{"pdf","csv"}`, `1≤limit≤100`, `start_at<end_at`, ID list within quota, valid currency enum, valid workflow state.

### 4.5. Authorization and domain invariants

Is the actor allowed to invoke the operation? Does the resource belong to the tenant? Does the current state still permit updates? Is balance/inventory still sufficient at **commit time**? These checks can live in the domain service or DB transaction and often require database state.

**Business validation and business logic are not two strictly isolated blocks.** State-dependent preconditions must be checked inside the business flow itself; the goal of "before" here is **before unauthorized side effects**, not "every rule must be verifiable offline prior to calling the service."

## 5. Strict Schema: Field Allowlist Instead of Denylist

A command API needs only:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Contract:

~~~text
report_id: string, 1..64 characters, exact ID grammar
format: exact enum "pdf" | "csv"
include_archived: optional Boolean, defaults to false
unknown top-level keys: reject
nested arbitrary objects: unsupported
~~~

Anti-pattern:

~~~javascript
// ANTI-PATTERN: only blocking a few dangerous field names.
delete body.is_admin;
delete body.tenant_id;
await db.exportJob.create({ data: body });
~~~

This approach can miss newly added privileged fields. Right direction: **copy only defined fields** after validation; `tenant_id` and `actor_id` are derived by the trusted backend from authentication context.

### 5.1. Unknown fields differ from unknown operations

An explicitly versioned event schema may ignore certain new fields. However, an **unknown action/command type** must never fall back to a generic handler or a default privileged operation.

### 5.2. Do not silently fix invalid input

`format="PDF"`, `format="pdf "`, or `format="pfd"` may be normalized/aliased only if explicitly stated in the contract. Implicitly trimming, lowercasing, or fuzzy-matching everywhere can cause gateways and backends to interpret values differently.

### 5.3. Limit counts and complexity

Validly formatted UUIDs inside an array do not mean one request should be permitted to modify 100,000 objects. Validate item counts, payload size, operation counts, uniqueness where needed, and query cost.

## 6. Canonicalization: Process in the Right Order

Values with multiple representations:

~~~text
"Admin" vs "admin"
"abc " vs "abc"
URL percent-encoded vs decoded path
Unicode composed vs decomposed text
JSON escaped code point vs original character
~~~

A `title` field may legitimately preserve whitespace; an opaque `resource_id` should be compared exact; an email/URL may require domain-specific canonicalization per contract. Never "decode/lowercase/trim everything" as a default step.

### 6.1. Execution rules

1. Identify the transport/encoding and primary parser.
2. Parse and reject ambiguous structures per contract.
3. Canonicalize **only** fields requiring identity normalization.
4. Validate canonical values and retain the exact checked instance.
5. Perform authorization/lookup on the same canonical representation.
6. Do not double-decode data after validation before using it at a sink.

### 6.2. Double decoding and parser disagreement

If a gateway checks paths before URL decoding while the backend decodes again, data can change meaning after the check. Similarly, duplicate JSON keys can cause one parser to keep the first value while another takes the last.

~~~json
{
  "format": "pdf",
  "format": "csv"
}
~~~

For sensitive commands, **reject duplicate keys** or enforce consistent parser/canonical representations across layers. Do not use regex to inspect raw JSON because escapes, nested objects, and string literals produce false results.

### 6.3. Avoid TOCTOU between validation and use

Do not validate one copy of data and then use another raw input, or allow mutable objects to be modified after validation. For database state, keep preconditions inside `UPDATE WHERE` or transactions/locking as needed.

## 7. Type Confusion: Right Text Does Not Guarantee Right Type

| Wire value | Type/meaning | Common mistake |
| --- | --- | --- |
| `"false"` | String | `Boolean("false")` evaluates to true |
| `0` | Number | `if (!value)` treats as missing |
| `"001"` | String ID | Integer parsing drops leading zeros |
| `null` | JSON null | Differs from missing field |
| `[]` | Array | Used like an object/selector |
| `{}` | Object | Can become NoSQL operators |
| `"1e309"` | String | Number conversion can yield Infinity |
| `true` | Boolean | Python `bool` is a subclass of `int` |

**Do not use arbitrary coercion when the contract specifies exact types.** In JavaScript, `Boolean("false")===true`; in Python, `isinstance(True, int)` is true. If a field must be a JSON integer, use exact type/strict validators and proper range checks.

### 7.1. Missing, null, and empty are not the same

In PATCH requests, an omitted field may mean **unchanged**, `null` may mean **clear** if permitted, and `""` is an empty string requiring a policy. Do not write `value || default` when `0` or `false` is a valid value.

## 8. After Validation, Always Use the **Validated Result**

TypeScript anti-pattern:

~~~typescript
const parsed = RequestSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ error: "INVALID_INPUT" });
}

// Wrong: service still receives the raw object.
await service.execute(req.body);
~~~

Right:

~~~typescript
const parsed = RequestSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ error: "INVALID_INPUT" });
}

await service.execute(parsed.data);
~~~

`parsed.data` is built per schema, whereas `req.body` may still hold unknown fields. If tenant/actor is needed, pass trusted context **separately** rather than merging `req.body` back in after validation.

### 8.1. A validated DTO must not become mutable shared state

Move primitives into a DTO or value object with clear ownership. If middleware can mutate the payload between check and use, validation no longer protects the data actually reaching the sink.

### 8.2. A validated DTO does not replace a DB transaction

Domain preconditions relying on inventory, balance, ACLs, or current status still must be checked at write time, not only during body parsing.

## 9. Python / Pydantic v2: From Raw JSON to Typed DTO

Example using **Pydantic v2**:

~~~python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError

class ExportRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    report_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^rpt_[A-Za-z0-9_-]+$",
    )
    format: Literal["pdf", "csv"]
    include_archived: bool = False

def parse_export_request(raw_json: bytes) -> ExportRequest:
    if type(raw_json) is not bytes or not (
        1 <= len(raw_json) <= 4096
    ):
        raise ValueError("INVALID_REQUEST_SIZE")

    try:
        return ExportRequest.model_validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError("INVALID_REQUEST") from exc
~~~

What is checked:

- `extra="forbid"` rejects unknown fields.
- `format` is an exact enum.
- `include_archived` uses Boolean under strict policy.
- `report_id` enforces format and length.
- Raw bytes have a size limit in the example (production also needs limits **before buffering the stream**).

Pydantic does not automatically protect against parser resource exhaustion, duplicate-key semantics, authorization, or SQL/HTML sinks. If the API needs `null`/missing semantics or multiple schema versions, define and test them explicitly.

### 9.1. Business service uses a trusted actor

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Actor:
    user_id: str
    tenant_id: str
    can_export_archived: bool

class Forbidden(Exception):
    pass

def start_export(request: ExportRequest, actor: Actor, repository):
    # Do not take actor from request body.
    if request.include_archived and not actor.can_export_archived:
        raise Forbidden()

    report = repository.find_report_for_tenant(
        actor.tenant_id, request.report_id
    )
    if report is None:
        # Do not disclose whether resource belongs to another tenant.
        raise Forbidden()

    if report.is_archived and not actor.can_export_archived:
        raise Forbidden()

    return repository.create_export_job(
        actor=actor,
        report=report,
        output_format=request.format,
    )
~~~

`repository.*` are hypothetical business interfaces; they are not Pydantic APIs. Before `create_export_job` triggers side effects, actor, tenant, state, and permissions have all been checked.

### 9.2. Fail closed, never fall back to broader operations

~~~python
# ANTI-PATTERN: validation fails -> automatically grants broader operation.
try:
    request = parse_export_request(raw)
except ValueError:
    request = ExportRequest(
        report_id="rpt_all",
        format="csv",
        include_archived=True,
    )
~~~

Defaults may be applied only when a field is **missing and permitted by contract**, never when an invalid value is "repaired" into a high-privilege operation.

## 10. TypeScript / Zod: Runtime Schema for HTTP

TypeScript `as SomeRequest` does not validate JSON at runtime. Zod example:

~~~typescript
import { z } from "zod";

const ExportRequestSchema = z.object({
  report_id: z.string().regex(/^rpt_[A-Za-z0-9_-]{1,60}$/),
  format: z.enum(["pdf", "csv"]),
  include_archived: z.boolean().default(false),
}).strict();

type ExportRequest = z.infer<typeof ExportRequestSchema>;

async function handleExport(body: unknown, actor: TrustedActor) {
  const parsed = ExportRequestSchema.safeParse(body);

  if (!parsed.success) {
    return { status: 422, body: { error: "INVALID_REQUEST" } };
  }

  const input: ExportRequest = parsed.data;

  if (input.include_archived && !actor.canExportArchived) {
    return { status: 403, body: { error: "FORBIDDEN" } };
  }

  const job = await startExportService(input, actor);
  return {
    status: 202,
    body: { id: job.id, status: "accepted" },
  };
}
~~~

`TrustedActor` and `startExportService` are application-defined types/functions. They are not built into Zod. Production services must still check ownership and resource state before writing data.

### 10.1. Do not use type assertions

~~~typescript
// ANTI-PATTERN: performs zero runtime checking.
const input = req.body as ExportRequest;
await startExportService(input, actor);
~~~

### 10.2. Discriminated union for multiple operations

~~~typescript
const JobSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("export_report"),
    report_id: z.string().min(1).max(64),
  }).strict(),
  z.object({
    kind: z.literal("resize_image"),
    asset_id: z.string().min(1).max(64),
    width: z.number().int().min(1).max(4096),
  }).strict(),
]);
~~~

Unknown `kind` values must be rejected; do not use client-supplied `kind` to dynamically import unregistered classes/handlers.

### 10.3. Do not pass raw objects into an ORM

~~~typescript
// ANTI-PATTERN: user chooses which fields get written.
await db.exportJobs.create({ data: { ...req.body } });
~~~

Map only allowed fields from `parsed.data`; actor/tenant/status are server-managed.

## 11. Go: Strict JSON Decoding Before Handler

~~~go
package api

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
)

type ExportInput struct {
    ReportID        string `json:"report_id"`
    Format          string `json:"format"`
    IncludeArchived bool   `json:"include_archived"`
}

func ParseExport(raw []byte) (ExportInput, error) {
    var input ExportInput

    if len(raw) == 0 || len(raw) > 4096 {
        return input, errors.New("invalid request length")
    }

    dec := json.NewDecoder(bytes.NewReader(raw))
    dec.DisallowUnknownFields()

    if err := dec.Decode(&input); err != nil {
        return input, errors.New("invalid request")
    }

    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        return input, errors.New("trailing JSON data")
    }

    if len(input.ReportID) < 5 || len(input.ReportID) > 64 {
        return input, errors.New("invalid report ID")
    }

    if input.Format != "pdf" && input.Format != "csv" {
        return input, errors.New("unsupported export format")
    }
    return input, nil
}
~~~

**Limitations to understand:**

- `DisallowUnknownFields` does not detect duplicate JSON keys.
- `encoding/json` can match struct fields case-insensitively; exact key spelling requires additional checks if mandated by the contract.
- Missing `bool` fields default to `false`; to require presence, use pointers/another presence check.
- `ReportID` only checks length here, without applying a full regex yet.
- Input should be read from a **bounded stream** before creating `[]byte`.
- The parser does not check tenant/owner or authorization.

## 12. Java: Bean Validation Must Actually Be Triggered

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ExportInput(
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "^rpt_[A-Za-z0-9_-]+$")
    String reportId,

    @NotNull
    @Pattern(regexp = "^(pdf|csv)$")
    String format,

    @NotNull
    Boolean includeArchived
) {}
~~~

- ObjectMapper/Jackson handles parsing/deserialization; unknown fields/polymorphism behaviors must be configured.
- Jakarta Validation enforces constraints when **`Validator.validate` or framework integration** executes.
- The domain service enforces actor, tenant, current status, and quotas.
- The DB/sink uses parameters, constraints, and least privilege.

Annotations do not automatically run on every constructor/serializer path. Nested DTOs must use proper cascade validation (e.g., `@Valid`) and typed schemas for nested fields instead of policy-free `Map<String,Object>`.

## 13. Cross-Field Relationships Are Part of Validation

~~~json
{
  "start_at": "2026-12-01T00:00:00Z",
  "end_at": "2026-12-15T00:00:00Z",
  "discount_percent": 15
}
~~~

Even when `start_at` and `end_at` are valid dates, you must verify **start is before end**. Or for an export, `include_archived=true` is only allowed if the role and workflow permit it.

### 13.1. Field validation differs from domain validation

- Field validator: type, range, enum, length, syntax.
- Cross-field validator: required-if, mutually exclusive, start/end relationship.
- Domain invariant: report belongs to tenant, file is scanned, non-negative balance, valid state transition.

**Some domain checks are business logic themselves.** Do not force all of them to run offline before touching the database; instead, check them properly inside transactions/guarded operations to prevent unauthorized side effects.

### 13.2. Concurrent writes alter validation outcomes

Two requests both seeing stock of 1 and ordering concurrently can drive stock negative if checks are separate. Use conditional atomic decrements, row locks/transactions, or appropriate constraints. "Validated before handler" does not protect a racy invariant.

## 14. SQL: Valid Input Must Still Use Parameterized Queries

~~~python
# ANTI-PATTERN: ID has a regex, yet SQL is still built by string concatenation.
sql = "SELECT * FROM reports WHERE id = '" + report_id + "'"
cursor.execute(sql)
~~~

Better:

~~~python
cursor.execute(
    """
    SELECT id, tenant_id, title
    FROM reports
    WHERE id = %s
      AND tenant_id = %s
    """,
    (validated.report_id, actor.tenant_id),
)
~~~

Parameter binding keeps **data values** separate from SQL syntax. It does not replace row/column authorization. Unbindable structures such as table/column/direction must use enum-to-trusted-SQL-fragment mappings.

### 14.1. Do not turn validated input into raw SQL identifiers

A field `sort_field="created_at"` may be valid yet must not be concatenated directly if business logic allows only certain column names. Use an allowlist field mapping and driver query builder/identifier quoting.

### 14.2. Database constraints remain necessary

Unique, foreign key, check constraints, transactions, and version guards protect domain invariants when multiple writers operate concurrently.

## 15. NoSQL: Avoid Letting Object Input Become a Query Operator

Anti-pattern:

~~~javascript
const user = await db.collection("users").findOne({
  username: req.body.username,
});
~~~

If `username` is an object carrying keys interpreted as operators by the database/driver, query semantics can be altered.

Right direction:

~~~javascript
function parseUsername(raw) {
  if (typeof raw !== "string" ||
      !/^[A-Za-z0-9_]{3,32}$/.test(raw)) {
    throw new Error("INVALID_USERNAME");
  }
  return raw;
}

const username = parseUsername(req.body?.username);
const user = await db.collection("users").findOne({
  username: { $eq: username },
});
~~~

`$eq` is a literal operator chosen by code. Data is strictly a validated scalar. Driver/schema/database must still be properly configured and filters scoped by permission/tenant.

If the product permits dynamic filters, build a **typed filter DSL** with field/operator allowlists and depth/cost bounds, rather than accepting arbitrary query objects.

## 16. OS Commands: Validation Does Not Replace Argv and OS Permissions

~~~python
# ANTI-PATTERN: format/path enters shell source.
os.system("archive-tool " + archive_format + " " + file_path)
~~~

Better: accept an operation enum and invoke directly via argv:

~~~python
import subprocess

ALLOWED_FORMATS = {
    "zip": ["--format=zip"],
    "tar": ["--format=tar"],
}

def archive_file(fmt: str, trusted_path: str):
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("INVALID_FORMAT")

    # This is only a hypothetical command interface.
    subprocess.run(
        [
            "/usr/local/bin/archive-tool",
            *ALLOWED_FORMATS[fmt],
            "--",
            trusted_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

The `archive-tool` utility and flags in the example are **hypothetical**; production must verify binary support for `--`, flag syntax, option-injection rules, resource/time limits, and a low-privilege OS identity.

### 16.1. File paths also need proper validation and resolution

Do not allow arbitrary absolute paths when the client only needs an asset ID. The backend resolves the asset ID to a server-managed file under an authorized directory, handling traversal/symlinks/TOCTOU with appropriate APIs without trusting `normalize(path)` to guarantee authorization.

## 17. Validation Does Not Replace Contextual Output Encoding

After business logic stores a title containing quotes or HTML characters, the display destination determines output handling:

| Sink | Safe usage |
| --- | --- |
| SQL | Prepared/parameterized query |
| NoSQL | Typed query structure, fixed operators |
| OS process | Direct API/argv, no shell |
| HTML text | Proper HTML text template autoescape or DOM `textContent` |
| HTML attribute | Contextual attribute encoding and quoted attributes |
| JavaScript string/source | Avoid dynamic source, use JSON/data bindings |
| CSS | Property/identifier/string context-specific encoders; value allowlist |
| URL | Scheme/origin/route policy, URL component encoding |
| Log | Structured logging + encoding/length bounds |
| CSV/spreadsheet | Cell serialization + formula injection policy |
| Templates | Trusted template source, untrusted data only as variables |
| Prompt/LLM tool | Untrusted text does not become instruction; typed tool schema + auth |

DOM example:

~~~javascript
// ANTI-PATTERN: input in HTML source.
node.innerHTML = validatedTitle;

// Safer when displaying plain text only.
node.textContent = validatedTitle;
~~~

`validatedTitle` can legitimately contain `<` or `"`; that does not turn it into HTML markup when using `textContent`. When content truly is rich HTML, an appropriate HTML sanitizer policy is needed, not merely string encoding.

### 17.1. Do not store "HTML-escaped" values as business identity

If `&lt;` is stored instead of `<` as original data, JSON, email, or search exports can suffer double encoding or corrupted semantics. Store the business value, and encode **at the sink** per context.

### 17.2. Input and output can have different contracts

A `price` input can be parsed into decimal/integer minor units; JSON output needs no HTML escaping, yet placing that same price into an HTML attribute or CSV cell requires its own mechanism. There is no universal "safe string."

## 18. LDAP, XPath, and Templates: Valid Input Must Not Become Arbitrary Queries

Some applications do not use SQL yet still build expressions or queries from user data. Early schema validation reduces malformed inputs, but **separating data from syntax at the sink** remains mandatory.

### 18.1. LDAP filter

Anti-pattern:

~~~text
filter = "(uid=" + username + ")"
~~~

If `username` is concatenated directly, characters like `*`, `(`, `)`, and backslash carry meaning in LDAP filter syntax. If the business accepts usernames with only alphanumeric characters and underscores, exact grammar can be validated; when values containing LDAP special characters must be preserved, **escape per LDAP filter value rules**. Distinguished Name context has **different** escaping from filter context.

Do not use HTML escaping to prevent LDAP injection.

### 18.2. XPath expression

Anti-pattern:

~~~text
xpath = "//user[name='" + username + "']"
~~~

Quotes in `username` can alter the XPath expression. Prefer the XPath engine's **variable binding** if supported by the API; otherwise, use a function serializing XPath literals per grammar and never allow users to supply entire XPath expressions. XPath literal escaping **is not SQL parameterization or HTML escaping**.

### 18.3. Template source

A template engine receiving:

~~~text
"Xin chào, " + userName
~~~

as a data string can be safe if `userName` is passed strictly as a **variable** and output is autoescaped per sink. However, if `userName` is placed into **template source** and compiled/rendered with application privileges, it can lead to template injection. Input validation on `userName` does not make an **untrusted template source** safe.

Right direction: template source from trusted code/deployment, external data enters only via variable bindings and is encoded per the HTML/URL/CSS/text output context.

## 19. GraphQL: Schema Is the First Layer; Resolvers Still Must Check Permissions

A GraphQL engine provides a type system and validation for documents/variables, yet a schema-valid mutation can still target a resource in the wrong tenant.

~~~graphql
mutation ExportReport($input: ExportInput!) {
  exportReport(input: $input) {
    jobId
    status
  }
}
~~~

When the resolver receives `input`:

1. GraphQL parser checks document syntax.
2. Schema validator checks fields, arguments, and GraphQL input types.
3. Resolver/domain layer enforces **field-level business constraints**, operation role, and tenant ownership.
4. Queue/DB writes use typed APIs with query scope and transactions.
5. GraphQL errors/results are masked/serialized per client policy.

### 19.1. GraphQL schema does not block all NoSQL/SQL injection

An argument `filter: JSON` or arbitrary scalar can accept arbitrary nested objects. If the resolver forwards raw filters into a Mongo/SQL builder, the outer GraphQL type system does not protect operator grammar. Use typed input objects, field/operator allowlists, and sink APIs.

### 19.2. Query complexity must be checked before execution

Even a schema-valid query can contain many aliases/nested fields consuming excessive resources. Enforce query depth/complexity budgets, input collection limits, pagination caps, rate limits, and resolver timeouts before causing side effects or expensive data access.

### 19.3. Error masking differs from validation

Validation errors should not leak stack traces, DB queries, private schema metadata, or out-of-policy resource existence. Yet **masking errors does not fix business logic** if the resolver already returned unauthorized data or ran an unsafe query.

## 20. Webhooks: A Valid Signature Does Not Suffice for Valid Business Data

A payment provider sends:

~~~json
{
  "event_id": "evt_123",
  "kind": "payment_succeeded",
  "external_payment_id": "pay_456",
  "amount_minor": 19900,
  "currency": "VND",
  "tenant_id": "tenant_claimed"
}
~~~

Processing flow:

1. Limit raw payload bytes, Content-Type, and timeout.
2. Verify signature **on exact raw bytes per provider contract**, before any canonicalization changes the signed bytes.
3. Check timestamp/replay window and deduplicate provider event IDs per contract.
4. Parse payload with a safe parser/schema for the exact version.
5. Reject unknown event types, invalid currency/amount types, and missing fields.
6. Resolve `external_payment_id` through an **internal mapping** to order and tenant.
7. Cross-check amount/currency/state against the order, never treating a raw tenant claim as authority.
8. Use a transaction + guarded update to transition state.
9. Ack/retry/DLQ per provider contract, audit the outcome.

### 20.1. Why not trust `tenant_id` in the body?

A valid signature may prove the payload came from the provider, but does not necessarily prove the provider is authorized to select any tenant/resource owned by the application. Tenant must be determined from the **internal payment/order mapping** and integration scope.

### 20.2. Signature verification and JSON validation have their own ordering

Some webhook protocols require HMAC over exact raw bytes. Parsing/re-serializing JSON before verifying can invalidate the signature or be affected by canonicalization. That does not contradict "validate before business logic": **signature verification is a separate precondition before domain processing**, followed by parsing/validating the business DTO.

### 20.3. Duplicates must not produce double side effects

An event with the same ID may be legitimately delivered multiple times. Use idempotency keys/unique constraints, state guards, or transactional processing; a valid `kind` does not replace replay protection.

## 21. Queue Consumers: Revalidate at Execution Time

A system has an HTTP API emitting events and a queue worker processing later:

~~~json
{
  "schema_version": 1,
  "kind": "export_report",
  "payload": {
    "report_id": "rpt_123",
    "format": "pdf"
  }
}
~~~

Do not assume the producer validated, and then unmarshal into generic types or dynamically load handlers by `kind` in the worker.

### 21.1. Safe consumer pipeline

~~~mermaid
flowchart TD
    A["Queue message"] --> B["Bounded bytes / schema version"]
    B --> C["Decode envelope"]
    C --> D{"Known kind?"}
    D -->|No| X["Quarantine / DLQ"]
    D -->|Yes| E["Validate specific payload"]
    E --> F{"Valid?"}
    F -->|No| X
    F -->|Yes| G["Verify actor/tenant/resource policy"]
    G --> H["Static handler registry"]
    H --> I["Guarded DB/file/network effects"]
    I --> J["Ack / record completion"]
~~~

### 21.2. Unknown types differ from transient errors

An unsupported `kind` is a contract/version error and typically will not resolve through immediate retries. A DB timeout may be transient. Classify errors to avoid **poison message loops**.

### 21.3. Do not restore arbitrary runtime objects

Do not deserialize pickle, Java native object graphs, unsafe YAML tags, or class names from untrusted queues and check types only after constructing the object. With unsafe object serialization, side effects can occur **during deserialization itself**. Prefer data formats and exact DTO unions.

### 21.4. Workers must also check state at runtime

An export job may have been approved when created, yet the resource's permissions changed or it was deleted before the worker ran. Depending on policy, workers must revalidate tenant, object existence, permissions, retention, or snapshot authorization, not blindly trust serialized claims.

## 22. File Uploads: Metadata Does Not Replace Checking Actual Bytes

An upload may send:

~~~text
filename = "report.pdf"
Content-Type = application/pdf
bytes = ...
~~~

Both filename and Content-Type are usually client-controlled. Do not rely solely on extension or MIME claims to decide file safety.

### 22.1. Upload pipeline

1. Enforce max bytes/streaming limits and per-actor quotas.
2. Authenticate upload permission and determine tenant.
3. Receive the file into temporary/private storage via atomic/exclusive APIs.
4. Verify format via appropriate parser/signature, not just file extension.
5. Limit archive expansion, nested depth, and parser CPU/memory.
6. Run scanning/validation appropriate to the threat model.
7. Generate a server-managed asset ID; never use client filenames as storage paths.
8. Publish/move only after passing required checks.
9. Clean up temporary storage and audit rejections/successes.
10. On download/render, check permissions and output Content-Type/headers.

### 22.2. Should heavy parsers run before or after business logic?

Some files need temporary storage and scanning—this is a **controlled technical side effect** to complete validation, not the final business operation. The design boundary is: **never publish, import records, execute macros, or grant download access before validation/scanning passes**. Use quarantine storage and cleanup rather than assuming "no temp file may ever exist."

### 22.3. Do not let archive entries choose paths

ZIP/tar entry names can contain traversal or absolute paths. Extraction requires root-scope/handle-based controls, total size caps, and symlink/hardlink protections where needed. Checking only the outer filename and trusting all inner entries is insufficient.

## 23. Prompt Injection: Model Output Must Be Validated Like External Input

A system asks an AI model to propose an action:

~~~json
{
  "kind": "export_report",
  "arguments": {
    "report_id": "rpt_123",
    "format": "pdf"
  }
}
~~~

An external document can attempt to trick the model into returning `kind="delete_all"` or another tenant's parameters. **LLM output is not an authorization token** and does not become a trusted command simply because JSON parses validly.

### 23.1. Separate instruction trust from data trust

- System/developer tool policies are controlled by the application.
- Documents, emails, web pages, search snippets, and model-generated text are **untrusted content**.
- Tool commands must be selected from a **server-owned allowlist**.
- Arguments must pass typed validation and actor/tenant authorization.
- For sensitive actions, human approval may be required before side effects.
- Separate rate/quantity/time bounds and auditing for tool calls.

### 23.2. Schema validation does not prove valid intent

A `report_id` matching the pattern yet belonging to another tenant still must not be exported. A `kind="delete_record"` present in the allowlist is not enough: does the current user have permission to delete that record, and does the action require confirmation?

### 23.3. Do not let the model define tool schemas

If the application accepts a JSON object from the model and dynamically imports modules/classes by `kind`, the typed tool boundary is broken. Registry/handler definitions must come from **trusted code/deployment**, never from prompts or retrieved documents.

## 24. Placing Validation in the Right Place in the Codebase

Responsibilities can be divided:

| Layer | Responsibility |
| --- | --- |
| Transport/gateway | Body limits, Content-Type, protocol/authentication gates |
| Parser/DTO | Types, required fields, unknown fields, enums, syntax |
| Domain service | Cross-field/domain invariants, workflows, authorization |
| Repository/DB | Scoped queries, parameter binding, constraints, transactions |
| External adapters | URL/argv/path/templating safety, timeouts, network policies |
| Output layer | Response DTO/field allowlist, contextual encoding, error masking |

### 24.1. Why not validate on the frontend only?

Client-side validation is great for UX, but attackers can send HTTP requests directly, alter browser state, or call APIs from scripts. **The backend must enforce** input contracts and permissions on its own.

### 24.2. Why not copy/paste validation in every handler?

Reusing schemas/DTOs avoids rule drift, but should not devolve into an overly broad "mega-validator" for every operation. For instance, update title, approve, and delete have **different allowed fields/permissions**; use dedicated schemas or explicit composition.

### 24.3. "Internal services" also need invariants

A domain function invoked from HTTP, CLI, queue, or job scheduler must have a clear contract. A typed value object built by an adapter can be passed in, yet invariants for permissions/state and side effects still need enforcement in the service or DB, not only in HTTP middleware.

## 25. Error Handling: Invalid Input Must Fail Controlled

Example HTTP response:

~~~json
{
  "error": "INVALID_REQUEST",
  "request_id": "req_123"
}
~~~

Status `400` or `422` depends on the API contract; there is no single mandatory mapping for all systems. What matters is:

- Do not create jobs, write to DB, or send emails before returning an invalid-input error.
- Do not return raw stack traces, SQL text, file paths, parser internals, or secrets.
- Do not insert the entire invalid payload into logs or metric labels.
- Do not treat schema failures as transient errors needing infinite retries.
- Include a correlation ID to look up redacted logs.
- If a resource belongs to another tenant, avoid messages disclosing existence against policy.

### 25.1. Parsing errors differ from business errors

| Error | Example public classification | Side effects |
| --- | --- | --- |
| Malformed JSON | `INVALID_JSON` | No business writes |
| Schema/enum violation | `INVALID_REQUEST` | No business writes |
| Missing session | `UNAUTHENTICATED` | No privileged writes |
| Unauthorized | `FORBIDDEN` or `NOT_FOUND` per privacy policy | No privileged writes |
| Stale version | `CONFLICT` | No overwrite |
| DB timeout after commit | `UNKNOWN_OUTCOME` or generic per contract | Needs idempotency/reconciliation |
| Parser overloaded | `REQUEST_TOO_LARGE` or resource limit | No publish, bounded cleanup |

### 25.2. Log invalid data as data

Untrusted values can contain CR/LF, control characters, and unusual Unicode. Use structured logging, cap lengths, and redact PII/secrets; do not concatenate `error.message` or raw bodies into plaintext logs.

### 25.3. An HTTP error does not prove zero side effects

A handler can create a job and then fail while building the response. Unit/integration tests must inspect **state/side effects**, not only status codes. For distributed operations, use idempotency/outbox patterns to avoid duplicates on client retries.

## 26. Transactions and Time-of-Check/Time-of-Use

A flawed flow:

~~~text
SELECT available_stock FROM inventory WHERE sku = ?
  -> sees 1 remaining
validate quantity=1
INSERT order
UPDATE inventory SET available_stock = available_stock - 1
~~~

Two requests can both see 1 remaining and both decrement. Pre-handler checks are right yet **insufficient to protect invariants under concurrency**.

### 26.1. Guarded write

PostgreSQL example:

~~~sql
UPDATE inventory
SET available_stock = available_stock - $1
WHERE sku = $2
  AND tenant_id = $3
  AND available_stock >= $1
RETURNING available_stock;
~~~

`$1` is the validated positive quantity; `$2` is SKU; `$3` is trusted tenant. If 0 rows are returned, do not create a completed order. Wrap steps needing atomicity in a transaction, with constraints and idempotency per workflow.

### 26.2. Input validation and database constraints complement each other

Schema checks that quantity is a positive integer below the per-order limit. The database guard checks inventory **at write time**. Neither layer replaces the other.

### 26.3. Version guards prevent lost updates

For documents:

~~~sql
UPDATE documents
SET title = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, version;
~~~

Client-supplied `version` is a concurrency token, not permission. Tenant/owner/role policies are still needed. Never automatically fall back to an unversioned update when 0 rows match.

## 27. Business Validation for Writes Differs from Reads

### 27.1. Read scope

A search request with valid `limit=20` still requires tenant scoping on filters, field permissions, and query budgets. Not every field permitted in queries is permitted to expose secret contents in results.

### 27.2. Write scope

A PATCH with a valid `title` can still modify another tenant's row or transition into a disallowed state. Requires field allowlists, row/owner predicates, state guards, transactions, and affected-row checks.

### 27.3. Indirect side effects

An update to a single row can fire triggers/outbox events sending emails or webhooks. Input and permission checks must account for **business consequences**, not only the target table.

### 27.4. Do not use validation to bypass the authorizer

A properly formatted `tenant_id` is not a trusted tenant context. Actor/tenant values come from verified sessions/tokens and membership checks; never extract them from the request body and plug them straight into SQL `WHERE`.

## 28. Versioning and Producer/Consumer Contracts

API/event schemas evolve over time:

~~~json
{
  "schema_version": 2,
  "kind": "export_report",
  "payload": {
    "report_id": "rpt_123",
    "format": "pdf",
    "compress": true
  }
}
~~~

A consumer only aware of v1 must not assume `compress` or a new `kind` can be processed like v1. Explicit version compatibility rules are required:

- Explicitly supported set of `(schema_version, kind)`.
- Unknown kinds/versions are rejected or routed to DLQ/quarantine per contract.
- If forward compatibility allows unknown fields, apply only to fields that do not alter security semantics.
- Aliases/deprecated fields are mapped explicitly, never fuzzy-matched.
- Contract tests between producer v1/v2 ↔ consumer v1/v2.
- Migrations and rollbacks must not create high-privilege fallback handlers.

### 28.1. Internal DB rows are also versioned

Schema migrations can leave older data behind. Consumers must read according to schema version/compatibility logic rather than treating raw DB objects as fully trusted DTOs for every operation.

### 28.2. Validation should not lose necessary error context

If a version is unsupported, return a stable error code and correlation ID; avoid faking success or silently dropping critical messages. For queues, have a DLQ/reprocessing strategy with appropriate retention and permissions.

## 29. Canonical Output and Response Data Minimization

Valid input can produce a domain object with many fields:

~~~json
{
  "id": "job_123",
  "tenant_id": "tenant_abc",
  "requested_by": "user_456",
  "secret_storage_path": "/internal/private/job_123",
  "status": "accepted"
}
~~~

Do not return the entire domain object merely because input passed validation. The **output contract** must select permitted fields:

~~~json
{
  "id": "job_123",
  "status": "accepted"
}
~~~

### 29.1. Validation before business logic, output mapping after business logic

- **Input DTO:** fields the user is allowed to request.
- **Domain model:** state/relations/privileged metadata.
- **Response DTO:** fields the caller is permitted to see.

Do not spread ORM objects into JSON responses or logs. A database row may hold password hashes, tokens, private file paths, or tenant metadata.

### 29.2. Encode for the exact client-side sink

If the client displays `job.description` in HTML, use text binding; if rendered in a URL component, use URL encoding; if exported to CSV, check for formula injection. JSON serialization does not automatically make a value safe when later inserted into HTML/SQL/CSS on another client.

## 30. Resource Controls Before and During Business Execution

Even valid input can cause overload:

| Stage | Example limit |
| --- | --- |
| Request ingress | Max body bytes, timeout |
| Parser | Depth/keys/array length |
| Validation | String length, regex cost |
| Business | Max items/operations per request |
| DB | Query timeout, indexes, row count/batch size |
| File | Upload size, archive expansion |
| OS command | Timeout, process privileges |
| Network | Egress allowlist, connection timeout |
| Queue | Concurrency, retry budget, DLQ |
| Output | Response size, stream cancellation |

### 30.1. Regex validation can be a source of ReDoS

An input validator using complex backtracking regexes on long strings can exhaust CPU before rejecting the request. Choose simple regexes, enforce length bounds first, and consider parsers/engines with predictable runtimes.

### 30.2. Overly deep validation is not automatically safe

Recursive schemas on deeply nested data can still exhaust stack/CPU if the parser imposes no limits. Manage total resource budgets, not just per-field caps.

### 30.3. A valid request must not run unbounded

A valid report export can still be resource-intensive. Quotas, job priorities, progress/timeouts, and cancellation policies are needed. Validity does not mean cost-free.

## 31. Case Study: Multi-Tenant Report Export Platform

A SaaS platform allows users of tenants A and B to request report exports. The actual path is **HTTP API → database → queue → worker → object storage → download endpoint**.

### 31.1. Flawed initial design

~~~javascript
// ANTI-PATTERN: no validation before creating the job.
app.post("/export", async (req, res) => {
  const job = await db.exportJobs.create({
    data: { ...req.body },
  });

  await queue.publish({
    kind: req.body.kind,
    payload: req.body,
  });

  res.json(job);
});
~~~

Vulnerabilities or unsafe assumptions:

1. Unknown properties from the body can map to writable ORM columns.
2. Client-selected `kind` could be used by the worker for dynamic dispatch.
3. `format` or `include_archived` could have wrong types.
4. `tenant_id`/`requested_by` come from the body instead of actor context.
5. No check that the report belongs to the tenant or that archived export is permitted.
6. Database job is created **before any validation/authorization**.
7. Queue receives raw body with unchecked nested fields.
8. A queue publish failure can leave a job existing while the client sees an error.
9. Response returns the entire ORM object, potentially leaking internal fields.
10. Worker may use raw file paths/URLs or shell commands.

### 31.2. Redesigned API contract

Client sends exact data:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Backend authenticates the actor, gets `tenant_id` from verified session/token, and maps to a validated DTO. Schema rejects unknown fields and allows only `pdf`/`csv` enums.

### 31.3. Safe flow

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Auth actor + bounded JSON parse"]
    B --> C["Strict ExportRequest DTO"]
    C --> D["Permission + report tenant scope"]
    D --> E["Domain constraints + quota"]
    E --> F["Transaction: create job + outbox event"]
    F --> G["Queue transport"]
    G --> H["Worker: revalidate envelope/type"]
    H --> I["Recheck resource policy/state"]
    I --> J["Fixed export handler + resource limits"]
    J --> K["Server-managed artifact ID"]
    K --> L["Download endpoint rechecks authorization"]
    M["Raw tenant/path/handler supplied by client"] -. "Not used" .-> H
~~~

### 31.4. Transaction and outbox notes

To avoid "DB created job but queue publish failed," write **job row + transactional outbox event** inside one DB transaction, then let a separate publisher emit events under an idempotency policy. Workers must still handle duplicate deliveries and job retries.

### 31.5. Worker boundary

Queue messages contain only necessary fields, such as:

~~~json
{
  "schema_version": 1,
  "kind": "export_report",
  "job_id": "job_123"
}
~~~

The worker fetches the job by server-managed ID, verifies version/kind, tenant, job status, and permissions per policy. It never receives arbitrary raw modules/classes/file paths specified by the client.

### 31.6. Download boundary

A download link or artifact ID is not permanent permission. The endpoint fetches the artifact by server-managed ID, checks actor/tenant and expiration, and avoids returning raw filesystem paths. If using signed URLs, configure scope, TTL, and safe content types per threat model.

### 31.7. Acceptance criteria

- Invalid JSON, unknown fields/formats, or wrong types create no job/outbox.
- Tenant A cannot create exports for tenant B's reports.
- Regular actors cannot enable archived export permission themselves.
- Clients cannot choose internal worker classes, shell flags, or storage paths.
- Queue consumers reject unknown types/versions without executing fallbacks.
- Retries create/handle the same job under idempotency semantics, without unintended duplicate side effects.
- Clients receive only `id`/`status`, never private storage metadata.
- Downloads enforce authorization independently from creation.
- Logs include request/job correlation without secrets or dangerous raw payloads.
- Caps exist for size, concurrent exports, duration, and output bytes.

## 32. Unit Test: Invalid Input Never Invokes Business Service

Testing "it rejected" is not enough. You must prove **no side effects or privileged methods were invoked** when schema validation fails.

Python example using `pytest` and the model from Section 9:

~~~python
import json
import pytest

def test_valid_request_is_parsed():
    raw = json.dumps({
        "report_id": "rpt_123",
        "format": "pdf",
        "include_archived": False,
    }).encode("utf-8")

    request = parse_export_request(raw)

    assert request.report_id == "rpt_123"
    assert request.format == "pdf"
    assert request.include_archived is False

@pytest.mark.parametrize(
    "invalid",
    [
        {"report_id": "rpt_123", "format": "shell"},
        {"report_id": "rpt_123", "format": "pdf",
         "include_archived": "false"},
        {"report_id": {"$ne": None}, "format": "pdf"},
        {"report_id": "rpt_123", "format": "pdf",
         "tenant_id": "another-tenant"},
        {"report_id": "rpt_123", "format": "pdf",
         "unexpected": True},
    ],
)
def test_invalid_input_rejected(invalid):
    with pytest.raises(ValueError):
        parse_export_request(
            json.dumps(invalid).encode("utf-8")
        )

def test_validation_failure_does_not_call_service():
    calls = []

    def fake_service(dto):
        calls.append(dto)

    def boundary(raw, service):
        request = parse_export_request(raw)
        return service(request)

    invalid_raw = b'{"report_id":"rpt_123","format":"unknown"}'
    with pytest.raises(ValueError):
        boundary(invalid_raw, fake_service)

    assert calls == []
~~~

These tests assume `parse_export_request` and the Pydantic model from Section 9 are imported; they illustrate code review examples, **not tests actually executed during authoring**.

### 32.1. Testing semantic validation and authorization

A schema-valid input where the actor lacks archived export permission must also **create no job**:

~~~python
def test_no_export_when_actor_cannot_export_archived():
    class FakeRepo:
        def __init__(self):
            self.created = []

        def find_report_for_tenant(self, tenant_id, report_id):
            raise AssertionError("Should reject before lookup")

        def create_export_job(self, **kwargs):
            self.created.append(kwargs)

    repo = FakeRepo()
    request = ExportRequest(
        report_id="rpt_123",
        format="pdf",
        include_archived=True,
    )
    actor = Actor(
        user_id="user_a",
        tenant_id="tenant_a",
        can_export_archived=False,
    )

    with pytest.raises(Forbidden):
        start_export(request, actor, repo)

    assert repo.created == []
~~~

### 32.2. Testing SQL metacharacters as data

When a field permits quotes, verify that driver parameterization preserves the literal value and does not create a different SQL query. Use an isolated test database; **do not turn a regex denylist into your SQL injection defense**.

### 32.3. Testing invalid types inside nested objects

A valid top-level field with nested `filters` containing an un-schemed operator object must be rejected. When using Pydantic/Zod nested models, test both unknown nested fields and wrong types.

## 33. Integration Test: Verifying State and Side Effects

For the export creation endpoint, test through the real HTTP entrypoint, test database, and fake queue/outbox adapter:

| Input / state | HTTP response per contract | Expected DB/outbox/job state |
| --- | --- | --- |
| Malformed JSON | Invalid request | None created |
| Body too large | Limit error | None created |
| Missing `report_id` | Invalid request | None created |
| `format="exe"` | Invalid request | None created |
| `include_archived="false"` | Invalid request | None created |
| `report_id` is object `{$ne:...}` | Invalid request | None created |
| Unknown `tenant_id` in body | Invalid request | None created |
| Duplicate JSON keys | Reject per strict canonical policy | None created |
| Unauthenticated actor | Authentication error | None created |
| Tenant A actor, tenant B report | Not found/forbidden per policy | None created |
| Actor lacks export role | Forbidden | None created |
| Archived report, actor lacks permission | Forbidden | None created |
| Valid input, report belongs to tenant | Accepted | Exactly one job/outbox |
| Two requests with same idempotency key | Contract-defined | No duplicate beyond policy |
| Queue consumer sees unknown kind | Quarantine/DLQ | Handler not executed |
| Worker resource already deleted | Controlled failure | No unauthorized file exported |
| Download ID belongs to another tenant | Forbidden/not found | No artifact returned |
| Runtime exception | Generic public error | Redacted logs, state per transaction |
| Output title contains `<script>` text | Valid JSON | HTML consumer does not execute markup |

### 33.1. Do not assert status codes alone

A handler might return `422` after already INSERTing a job because validation ran too late. Integration tests should compare **DB state, audit/outbox rows, file artifacts, and external requests** before and after.

### 33.2. Test permissions across multiple actors

Include at least actor A in tenant A, actor B in tenant B, and a same-tenant actor missing the role. Test valid schema + wrong-tenant resource, not only unknown-field cases.

### 33.3. Test retries and concurrency

Check stale versions, duplicate webhooks, idempotent exports, transaction rollbacks, and timeout cleanup. Good input validation in a racy service can still cause double writes.

## 34. Common Misconceptions

**"The frontend already validated so the backend doesn't need to."** False. Clients can bypass the frontend, tamper with requests, or call APIs directly.

**"JSON parsing succeeded means data is valid."** False. Syntax parsing knows nothing about business schemas.

**"TypeScript interfaces protect runtime."** False. Type annotations are erased when JavaScript executes.

**"With Pydantic/Bean Validation, authorization is unnecessary."** False. Schemas do not prove the actor owns the resource.

**"Input was validated so SQL doesn't need bind parameters."** False. Sinks require injection protection matching their grammar.

**"Just block a few dangerous keywords."** False. Denylists do not define the permitted business value domain.

**"Trimming/lowercasing all fields makes everything safe."** False. Normalization depends on contracts; avoid altering opaque IDs or causing cross-layer mismatches.

**"Validating a copy and still using raw body is fine."** False. Business logic must receive the validated values.

**"Unknown fields don't matter because the ORM ignores them."** Never assume; new fields or nested writes can open write surfaces.

**"`false` in JSON and `"false"` are the same."** False. String coercion can flip logic.

**"An ID matching a regex definitely belongs to the tenant."** False. Ownership is authorization, not formatting.

**"With a webhook signature, every tenant claim is trustworthy."** False. Mapping and state/amount verification against internal records are required.

**"Messages from an internal queue don't need revalidation."** False. Producer bugs, version drift, replays, or compromised services still exist.

**"Validator runs once before SELECT so there are no races."** False. Database state can change before UPDATE; transactions/guarded writes are needed.

**"Validation error returned 422 so definitely no side effects happened."** False. Tests must inspect DB/queue/file state.

**"No need to check limits because fields all have right types."** False. Properly typed yet oversized inputs can still cause DoS.

**"Just validating input makes XSS disappear."** False. Output must be encoded/sanitized for the HTML/JS/CSS/URL context.

**"HTML-escaping on save makes it safe forever."** False. Causes broken semantics/double encoding in other JSON/CSV/URL sinks.

**"Prompts/tool arguments proposed by models are trusted."** False. LLM output requires schemas, authorization, and action constraints just like external input.

**"All validation must happen before any DB read."** False. Domain/authorization checks need DB reads; what matters is **before privileged side effects** and with proper transaction semantics.

**"Rollback alone fixes everything."** False. Outbound emails/webhooks already sent do not automatically roll back; outbox/idempotency is required.

**"Error details help debugging so return everything."** False. Raw DB/errors can leak paths/tokens; use error codes and private observability.

**"Validated input cannot be mutated."** False if using mutable shared objects or if data is re-decoded after validation.

**"The database is an absolute source of truth."** Not for user-supplied content when passed to another output sink.

**"Numeric data cannot cause injection."** False if converted into strings/raw syntax at another sink; typed APIs remain required.

## 35. Code Review Checklist — Validate Before Business Logic

1. Which entrypoints receive input: HTTP, GraphQL, queue, webhook, file, AI, or CLI?
2. Are body/file bytes, parser depth, collection sizes, and timeouts bounded before parsing?
3. Are exact Content-Type and a single parser/encoding contract enforced?
4. Is there risk of duplicate JSON keys or parser disagreements between gateway and backend?
5. Does the schema define clear required/optional/null semantics?
6. Are **exact types** checked, avoiding unexpected Boolean/string coercion?
7. Are enums, lengths, numeric ranges, and string grammars allowlisted?
8. Do nested objects have dedicated schemas rather than arbitrary maps when used for queries/commands?
9. Do unknown fields have explicit policies, and do command APIs use strict schemas?
10. Do operation discriminators/types use known allowlists, without dynamic class loading?
11. Is canonicalization/normalization applied per field contract before lookup/authorization?
12. Is there any double-decode/unescape after validation?
13. Does business logic use the **validated DTO**, not the raw body?
14. Is there risk of a mutable DTO being altered between check and use?
15. Do actor/tenant come from verified authentication context rather than the body?
16. Are operation permissions checked before side effects?
17. Are resource owner/tenant enforced directly at query/transaction level?
18. Are cross-field and domain invariants enforced?
19. Do workflow state transitions enforce preconditions inside guarded writes?
20. Do SQL query values use parameter binding, and identifiers/operators use allowlists?
21. Do NoSQL queries use typed scalar values rather than raw operator objects?
22. Do OS commands use fixed executables/argv, with server-managed filesystem paths?
23. Do LDAP/XPath expressions use context-appropriate value escaping/binding?
24. Are template sources trusted with untrusted data strictly as variables?
25. Do HTML/CSS/JS/URL/CSV outputs have dedicated encoding/sanitization at the sink?
26. Do webhooks verify raw-body signatures, replay/idempotency, and internal resource mappings?
27. Do queue consumers revalidate type/version/payload before running handlers?
28. Do file uploads enforce quarantine/parser limits, safe extraction, and cleanup?
29. Do LLM/tool outputs enforce schemas, operation allowlists, actor authorization, and approval when needed?
30. Are DB constraints, transactions/locks/version guards protecting concurrency?
31. Are side effects via outbox/triggers/external services included in authorization?
32. Do validation errors fail closed without falling back to broad privileges?
33. Do error responses use stable codes without leaking stacks/queries/secrets/resource existence?
34. Do logs use structured encoding/redaction/retention rather than arbitrary raw user payloads?
35. Do response DTOs use field allowlists rather than spreading entire ORM/domain objects?
36. Are there unit tests for invalid/unknown/missing/null/wrong type and size?
37. Do tests assert **no service calls/no DB changes** on invalid input?
38. Do tests cover cross-tenant/role cases with **schema-valid inputs**?
39. Are there integration tests for queues/outboxes/retries, race conditions, and stale states?
40. Do version/schema migrations have producer/consumer regression tests?

## 36. Practice Exercises

### Exercise 1 — Ordering processing steps

An HTTP handler currently does: create job → read token → parse JSON → validate format → check tenant.

**Task:** Redesign the pipeline so no privileged side effect occurs before necessary checks. Explain where authentication can be placed.

### Exercise 2 — Type confusion

A request has `include_archived="false"`. JavaScript code uses `Boolean(value)`.

**Task:** Explain the result, add a strict Boolean schema, and write a test showing the string is rejected.

### Exercise 3 — Schema vs. authorization

A tenant A actor sends a valid `report_id` belonging to tenant B.

**Task:** Distinguish schema errors from permission errors; write a tenant-scoped query and verify the response does not leak existence outside policy.

### Exercise 4 — Validated copy yet raw body still used

A controller calls `safeParse(req.body)`, then passes `req.body` to the service.

**Task:** Fix it to use `parsed.data`, drop unknown fields, and pass actor separately.

### Exercise 5 — NoSQL operator

A user lookup endpoint expects a scalar username, but the client sends an object containing an operator.

**Task:** Add exact string validation, query using a code-chosen literal operator, test root/nested schemas, and add negative tests.

### Exercise 6 — SQL after validation

A `search_term` field allows apostrophes, and the team plans to strip special characters to prevent SQL injection.

**Task:** Preserve business semantics, bind SQL parameters, and HTML-encode when rendering results.

### Exercise 7 — Concurrency

Two requests both validate that inventory has 1 left and simultaneously buy quantity 1.

**Task:** Use a transaction or guarded update, DB constraints, and test that only one request commits per policy.

### Exercise 8 — Webhook

A provider sends a signed payment event with amount/currency and a tenant claim.

**Task:** Verify the raw-body signature, validate the event schema, resolve the internal order/tenant, reconcile the amount, and perform an idempotent update.

### Exercise 9 — Upload

A client uploads `report.pdf` with a valid MIME type, yet the bytes do not match the format and an archive contains path traversal.

**Task:** Propose staging/quarantine, content parsing, extraction policy, quotas, and publish boundaries.

### Exercise 10 — Prompt injection

An LLM proposes JSON action `export_report` with an unauthorized report ID.

**Task:** Design a known tool schema, actor authorization, resource scope, human approval for sensitive actions, and auditing.

### Exercise 11 — Output contract

A database row contains `storage_path` and `access_token`; the API plans to return the raw row once input passes validation.

**Task:** Build a response DTO allowlist and explain where separate output encoding is required.

### Exercise 12 — Full integration test

Write a test matrix covering invalid enum, unknown field, wrong type, cross-tenant ID, stale version, duplicate webhook, and valid export.

**Task:** For each case, verify **database/outbox/file state** after processing, not just HTTP status codes.

## 37. Summary

**Validate before business logic** is the principle of placing **contract checks and necessary preconditions before external data triggers privileged actions**. It begins with input/parser limits, followed by typed schemas, allowlists, and intentional canonicalization; then semantic checks, trusted identity, tenant/role authorization, and domain invariants enforced at the right time.

The key is not manufacturing a universal "safe string," but **holding validated data in a well-defined DTO, using that exact DTO**, and continuing sink-specific protections: SQL binding, typed NoSQL filters, command argv, trusted templates, contextual HTML/CSS/URL encoding, and file/queue/network boundaries. Rules depending on database state require transactions, guarded writes, or versioning to prevent TOCTOU and concurrency bugs.

A complete design **fails closed** on invalid input, never broadens operations or privileges on error, tests **zero side effects** on rejected paths, and exposes only appropriate response fields. This is the bridge between input and output in injection prevention: **untrusted data must be verified before business logic, yet never gain authority to become out-of-contract syntax or actions at downstream sinks**.
