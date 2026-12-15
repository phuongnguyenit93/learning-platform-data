# Reject Unknown Type: Refusing Undefined Data Types During Deserialization

## 1. Why Reject Unknown Types?

When a system receives JSON, YAML, XML, message queue events, or serialized objects, **deserialization** converts external data into values the application processes. The question is not solely "can the bytes be parsed," but also **which data types the application is allowed to instantiate and execute logic for**.

An API may receive jobs with a classification field:

~~~json
{
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

`kind` is commonly called a **type discriminator**, **type tag**, **variant tag**, or **message type**. It indicates which schema the payload must follow and sometimes which task will run.

**Reject unknown type** means that when the discriminator **does not belong to the application-permitted set of types**, the system **rejects the message and does not attempt to instantiate a substitute object type**. This is the *fail closed* principle.

Suppose the application only supports:

~~~text
resize_image
render_report
~~~

If a message declares:

~~~json
{
  "kind": "execute_arbitrary_action",
  "payload": {}
}
~~~

then the proper behavior is **reporting an unsupported type**, never looking up a class of the same name, never auto-loading plugins, never running a broad-privilege default handler, and never proceeding by guessing a "similar intent."

Particularly dangerous is a design allowing data to select **class names, modules, methods, or constructors** for instantiation. That is the intersection between **injection** and **unsafe deserialization**: untrusted data is elevated into deciding **which program code is created or run**.

The lesson **"Reject unknown type"** belongs to the **"Deserialization"** chapter, module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection when external data is interpreted as commands, queries, or control syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, and separating data from syntax. In deserialization, the core principle is: **data may choose among published types/variants, but must never define additional executable types**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **unknown type**, **unknown field**, **invalid value**, and **unsupported schema version**.
2. Explain why type discriminators from requests or queues are untrusted data.
3. Design a **static type allowlist** paired with concrete schemas for each variant.
4. Avoid generic object deserialization, dynamic class loading, catch-all object fallbacks, and unsafe polymorphic configurations.
5. Know how to validate discriminated unions in Python, TypeScript/Node.js, Go, Java/Jackson, Kotlin, and Rust.
6. Understand the roles of duplicate fields, normalization, nested objects, event versioning, and backward compatibility.
7. Design error handling, DLQs, auditing, and authorization when a type is unsupported.
8. Write regression tests verifying unknown-type rejection and ensuring zero side effects.

## 2. What Is a Type Discriminator?

A system handling multiple object shapes often needs an indicator to pick a schema:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "rpt_456",
    "format": "pdf"
  }
}
~~~

The application can use the discriminator to pick one of two variants:

~~~text
Job
├── ResizeImage { asset_id, width }
└── RenderReport { report_id, format }
~~~

`Job` is a **sum type / tagged union**: the message must belong to exactly one variant from the known set. The `kind` field carries meaning only within the specific API contract, not as a global class name.

| Term | Meaning |
| --- | --- |
| **Envelope** | Wrapper object carrying metadata such as `kind`, `version`, `payload` |
| **Discriminator** | Variant-classification field, such as `kind` |
| **Known type** | Variant with an application-approved schema and handler |
| **Unknown type** | Discriminator absent from the permitted set |
| **Unknown field** | A property outside the schema of a **known variant** |
| **Invalid value** | Present field with wrong type/range/format |
| **Unknown version** | Schema or event version unsupported by the consumer |
| **Opaque data** | Bytes/text retained as raw data without decoding into executable objects |

### 2.1. Why Can the Word "Type" Be Misleading?

`type` can mean:

- **Wire-level variant:** `"resize_image"`.
- **Programming language construct:** `ResizeImageJob` class/struct.
- **Resource type:** `"image/png"`.
- **Business operation:** `"approve_refund"`.
- **Content encoding:** `"application/json"`.

Do not assume these concepts are equivalent. A wire tag can map to an internal DTO or handler, yet **clients must not know or choose the real class name**.

### 2.2. Unknown Type Differs from Unknown Field

The message:

~~~json
{
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640,
    "surprise": true
  }
}
~~~

has a **known type** yet an **unknown field** `surprise`. A strict system may reject unknown fields as well; another versioning system might ignore certain new fields. That is a **separate decision**.

By contrast, `kind="unknown_operation"` is an **unknown type**. Never use an "ignore unknown fields" policy to justify ignoring or guessing a completely nonexistent type.

## 3. Dangerous Mechanism: Data Selects Executable Types

An unsafe design can look like:

~~~python
# Illustrative ANTI-PATTERN; never use in real applications.
import importlib

def load_job_unsafe(message: dict):
    module_name = message["module"]  # chosen by client
    class_name = message["class"]     # chosen by client
    module = importlib.import_module(module_name)
    klass = getattr(module, class_name)
    return klass(**message.get("payload", {}))
~~~

Here, instead of picking one of the **predetermined DTOs**, the client controls **module importing** and picks the invoked **class/constructor**. That is a vastly different surface from choosing `resize_image` or `render_report`.

Similar signs across ecosystems:

- Java: data drives `Class.forName(...)` or broad polymorphic type-ID mechanisms.
- .NET: data chooses assembly-qualified type names in unsafe serializers.
- Python: `eval`, `globals()[name]`, `getattr`, or pickle object constructors on external data.
- JavaScript: `globalThis[type]`, dynamic import paths, or uncontrolled handler maps.
- YAML: object tags capable of instantiating types or calling constructors depending on loader.
- XML or binary: serializers automatically restoring object graphs with unrestricted types.

**Forbidding unknown types is an important boundary**, yet does not fix everything on its own if **a known type still has a dangerous constructor**, or if the serialization format executes code/object graphs **before checking the discriminator**.

## 4. Proper Trust-Boundary Model

~~~mermaid
flowchart TD
    A["HTTP / Queue / DB / Webhook / AI output"] --> B["Untrusted bytes"]
    B --> C["Size + encoding + safe parser"]
    C --> D["Validate envelope schema"]
    D --> E{"Are kind and version<br/>in allowlist?"}
    E -->|No| F["Reject / DLQ / error code"]
    E -->|Yes| G["Parse payload per exact variant schema"]
    G --> H{"Are fields, values,<br/>and constraints valid?"}
    H -->|No| F
    H -->|Yes| I["Authenticate + authorize actor, scope"]
    I --> J["Select code-defined handler"]
    J --> K["Execute with resource/time limits"]
    K --> L["Output encoding + audit"]
    M["Dynamic class loading / generic fallback"] -. "Never use" .-> J
~~~

Some authorization checks may need to run **before detailed payload parsing**, depending on the application. The invariant is: **never execute side effects from input that has not passed type/schema/authorization checks**.

### 4.1. "Parsed into JSON" Does Not Mean "Validated"

`JSON.parse(...)` in JavaScript or `json.loads(...)` in Python only verifies JSON syntactic rules and constructs objects/arrays/primitives. They do not know which `kind`s are permitted, whether `width` is a valid number, or which tenant owns `asset_id`.

Separate three layers:

1. **Syntax parsing:** bytes/text -> JSON structure.
2. **Schema/variant validation:** structure -> **a concrete DTO**.
3. **Business authorization/execution:** validated DTO -> permitted operation.

### 4.2. Block Early Before Side Effects

If a message carries an unsupported `kind`, never:

- Create files, directories, or network requests.
- Write database mutations.
- Spawn subprocesses.
- Start plugins/dynamic imports.
- Route the message into a broad-privilege default handler.
- Keep retrying infinitely with the same data.

Especially in queue consumers, **an unknown type is not a transient network error**. Separate permanent contract errors from transient failures for proper DLQ/alerting.

## 5. Fail-Closed Policy: Code-Managed Type Set

A minimal policy:

~~~text
Allowed kinds:
  resize_image
  render_report

All other kinds:
  reject
~~~

Never implement via a denylist:

~~~javascript
// ANTI-PATTERN: blocking only a few names deemed dangerous.
if (job.kind !== "delete_all" && job.kind !== "run_shell") {
  processByType(job.kind, job.payload);
}
~~~

A new operation, typo, or unreviewed alias can still slip through.

Right approach:

~~~javascript
const SUPPORTED_KINDS = new Set([
  "resize_image",
  "render_report",
]);

if (!SUPPORTED_KINDS.has(job.kind)) {
  throw new Error("UNSUPPORTED_JOB_TYPE");
}
~~~

**A known type does not automatically mean the actor is allowed to use that type.** Every actor might be allowed `resize_image` while only one role may submit `render_report`. The allowlist defines **what the system understands**; authorization defines **who can do what with which object**.

## 6. Exact Match: Never Guess Types or Normalize Arbitrarily

Define discriminators as an **exact ASCII string** enum, e.g.:

~~~text
resize_image
render_report
~~~

The following strings are not automatically treated as equivalent:

~~~text
Resize_Image
resize-image
resize_image<SPACE>
 resize_image
resize_image.v2
renderreport
~~~

In this example, `<SPACE>` denotes a trailing space character **at the end of the value**; literal `<` and `>` characters are not actually sent in the discriminator.

### 6.1. Why Avoid Fuzzy Matching?

If the server lower-cases, trims, strips accents, replaces hyphens, or strips unfamiliar characters across multiple steps, input can be interpreted inconsistently between the gateway and backend. When type tags govern **privileged actions**, ambiguous type guessing is risky.

Simple policy:

- Type must be a true `string`.
- Bounded in length.
- Belongs strictly to the defined enum.
- No leading/trailing whitespace.
- Reject out-of-contract aliases.
- Never add type names from requests or runtime databases.

If aliases are needed for backward compatibility, register **explicit aliases** with deprecation dates and dedicated tests, rather than normalizing arbitrarily.

### 6.2. Unicode Confusables and Case

Strings containing characters visually resembling Latin yet having different Unicode code points never match ASCII wire tags. Never use "look-alike" matching for types. If Unicode tags are genuinely needed by the business, publish exact normalization rules and enforce them uniformly across **all** producers/consumers.

## 7. Explicit Typed Envelope Design

A message can have three components:

~~~json
{
  "schema_version": 1,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

A contract can require:

| Field | Requirement |
| --- | --- |
| `schema_version` | Concrete integer, e.g., `1` only |
| `kind` | Exact enum literal |
| `payload` | Object matching the schema of the corresponding kind |
| Extra envelope properties | Reject under strict policy |
| Duplicate JSON keys | Reject if a single unambiguous interpretation is required |
| Total bytes | Hard limit prior to parsing |
| Nesting depth / element count | Bounded per parser/runtime and contract |
| Operation authorization | Check actor/tenant/role before execution |

Implement using a **discriminated union** or two-step **envelope parse -> switch kind -> specific DTO validation**. Reflection to look up classes from strings is unnecessary.

### 7.1. Why Separate the Payload?

The envelope keeps routing fields stable while the payload carries a per-type schema. Type discriminators do not mix inside arbitrary user objects and cannot be **overwritten** by another `payload.kind` during merging.

### 7.2. Discriminators Are Not Permissions

A user-sent message with `kind="render_report"` only indicates the caller **wants** to perform the task. It does not prove the caller has permission to read `report_id` or use another tenant's resources.

## 8. Python: Static Registry Instead of `importlib`/`globals`

A simple example using standard JSON and source-defined functions:

~~~python
import json
from types import MappingProxyType

ALLOWED_FORMATS = frozenset({"pdf", "csv"})

def validate_resize(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("Invalid resize payload")
    if set(payload) != {"asset_id", "width"}:
        raise ValueError("Invalid resize fields")

    asset_id = payload["asset_id"]
    width = payload["width"]

    if type(asset_id) is not str or not (
        1 <= len(asset_id) <= 64
    ):
        raise ValueError("Invalid asset ID")
    if type(width) is not int or not 1 <= width <= 4096:
        raise ValueError("Invalid width")

    return {"asset_id": asset_id, "width": width}

def validate_report(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("Invalid report payload")
    if set(payload) != {"report_id", "format"}:
        raise ValueError("Invalid report fields")

    report_id = payload["report_id"]
    fmt = payload["format"]

    if type(report_id) is not str or not (
        1 <= len(report_id) <= 64
    ):
        raise ValueError("Invalid report ID")
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("Invalid report format")

    return {"report_id": report_id, "format": fmt}

VALIDATORS = MappingProxyType({
    "resize_image": validate_resize,
    "render_report": validate_report,
})

def parse_known_job(raw_json: str) -> tuple[str, dict]:
    if type(raw_json) is not str or len(raw_json) > 4096:
        raise ValueError("Invalid message size")

    message = json.loads(raw_json)
    if type(message) is not dict or set(message) != {
        "schema_version", "kind", "payload"
    }:
        raise ValueError("Invalid message envelope")

    if type(message["schema_version"]) is not int or (
        message["schema_version"] != 1
    ):
        raise ValueError("Unsupported schema version")

    kind = message["kind"]
    if type(kind) is not str or kind not in VALIDATORS:
        raise ValueError("Unsupported job type")

    payload = VALIDATORS[kind](message["payload"])
    return kind, payload
~~~

**What is protected:**

- `VALIDATORS` is a **fixed** registry, never pointing to classes from client names.
- Unknown `kind` is rejected before instantiating domain objects or invoking handlers.
- Each payload enforces an **exact field set** and type constraints.
- `type(width) is int` rejects Booleans as integers (since `bool` subclasses `int` in Python).
- `schema_version` also uses an exact integer check.
- Functions only **parse/validate**, performing zero file/network/database side effects.

**Limitations:** this illustrates validation for small messages; character-length checks via `len(raw_json)` do not replace **byte limits at HTTP/queue boundaries**. It does not yet defend against all parser resource exhaustion, detect duplicate JSON keys, or verify asset/report permissions. Those layers must be added in real pipelines.

### 8.1. Handler Registries Should Stay Separate from Validator Registries

~~~python
def handle_resize(actor, payload, repository):
    # Check actor permission before manipulating the image.
    asset = repository.require_asset_access(
        actor, payload["asset_id"]
    )
    return {"status": "accepted", "asset_id": asset.id}

def handle_report(actor, payload, repository):
    report = repository.require_report_access(
        actor, payload["report_id"]
    )
    return {"status": "accepted", "report_id": report.id}

HANDLERS = MappingProxyType({
    "resize_image": handle_resize,
    "render_report": handle_report,
})
~~~

Only after `parse_known_job` returns a known `kind` does the system authenticate the actor and dispatch via `HANDLERS[kind]`. Registries must live in trusted code/deployments. `repository.require_*` are **hypothetical business interfaces**, not standard Python APIs.

Never accept:

~~~python
# ANTI-PATTERN: client picks type or class name.
klass = globals()[message["kind"]]
object_instance = klass(**message["payload"])
~~~

## 9. Python: Pydantic v2 Discriminated Unions

For applications using Pydantic v2, **two concrete variants** can be described with `Literal` and `Field(discriminator=...)`.

~~~python
from typing import Annotated, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
)

class ResizeImage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["resize_image"]
    asset_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    width: int = Field(ge=1, le=4096, strict=True)

class RenderReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["render_report"]
    report_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    format: Literal["pdf", "csv"]

Job = Annotated[
    Union[ResizeImage, RenderReport],
    Field(discriminator="kind"),
]

job_adapter = TypeAdapter(Job)

def decode_job(raw_json: bytes):
    if type(raw_json) is not bytes or len(raw_json) > 4096:
        raise ValueError("Invalid input length")

    try:
        return job_adapter.validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError("Invalid or unsupported job") from exc
~~~

This example uses a **flat format**: `kind` sits alongside payload fields. When an API uses an envelope `{"kind": "...", "payload": {...}}`, declare the corresponding envelope schema rather than copying these classes and assuming identical shapes.

### 9.1. Where Are Unknown Types Rejected?

A `kind` other than `"resize_image"` or `"render_report"` matches no registered union variant; Pydantic raises a validation error instead of searching for an unlisted class.

`extra="forbid"` is a separate measure to **reject unknown fields** within known variants. It does not replace discriminator allowlists. If a variant contains nested objects, define strict schemas **for every nested object** rather than permitting arbitrary dicts anywhere.

### 9.2. Validation Does Not Replace Authorization

A valid `ResizeImage` with `asset_id="asset_123"` can still target another tenant's asset. After parsing, check actor and asset ownership at the service/storage layer.

### 9.3. Library Versions Are Part of the Contract

The snippet uses **Pydantic v2** and does not automatically apply to v1. On library upgrades, run regression tests covering union discriminators, strict integers, extra fields, aliases, and JSON parse semantics.

## 10. JavaScript/TypeScript: Zod `discriminatedUnion`

In Node.js, schema libraries such as Zod provide runtime checking. TypeScript types **check only statically at build time**, never validating HTTP JSON at runtime.

Zod example with two variants:

~~~typescript
import { z } from "zod";

const ResizeImage = z.object({
  kind: z.literal("resize_image"),
  asset_id: z.string().regex(/^[A-Za-z0-9_-]{1,64}$/),
  width: z.number().int().min(1).max(4096),
}).strict();

const RenderReport = z.object({
  kind: z.literal("render_report"),
  report_id: z.string().regex(/^[A-Za-z0-9_-]{1,64}$/),
  format: z.enum(["pdf", "csv"]),
}).strict();

const JobSchema = z.discriminatedUnion("kind", [
  ResizeImage,
  RenderReport,
]);

type Job = z.infer<typeof JobSchema>;

function parseJob(body: unknown): Job {
  const result = JobSchema.safeParse(body);
  if (!result.success) {
    throw new Error("INVALID_OR_UNSUPPORTED_JOB");
  }
  return result.data;
}
~~~

**Scope:** this pattern assumes the payload was parsed by a JSON parser into an object and uses a **flat format**, not an envelope with a separate `payload`. Unknown `kind` is rejected; unknown fields inside each object are rejected by `.strict()`.

### 10.1. Never Use TypeScript Casts as Validation

~~~typescript
// ANTI-PATTERN: cast performs no runtime data check.
const job = request.body as Job;
~~~

`as Job` performs zero runtime checks and never rejects unknown types when executing JavaScript. Use runtime schemas, manual checks, or real typed parsers.

### 10.2. Never Use Client-Selected Object Constructors

~~~javascript
// ANTI-PATTERN: client picks an object property/function.
const handler = globalThis[body.kind];
handler(body.payload);
~~~

Even a dynamic generic map pulled from a module namespace or object prototype can exhibit unexpected behavior if `kind` is not allowlisted. Use a registry built from **concrete code-defined functions**, check exact keys, and reject keys like `__proto__` or `constructor`.

~~~javascript
const handlers = Object.freeze({
  resize_image: handleResizeImage,
  render_report: handleRenderReport,
});

function dispatchJob(validatedJob, actor) {
  // validatedJob already passed JobSchema.
  if (!Object.hasOwn(handlers, validatedJob.kind)) {
    throw new Error("UNSUPPORTED_JOB_TYPE");
  }
  return handlers[validatedJob.kind](validatedJob, actor);
}
~~~

`handleResizeImage` and `handleRenderReport` are application functions you define; each must still check actor permissions on payload resources.

## 11. Prototype Pollution and Object Merging

Some code merges JSON objects into configuration or prototype-bearing objects before validating:

~~~javascript
// ANTI-PATTERN: merge raw client object into config.
Object.assign(runtimeConfig, req.body);
~~~

If external data contains special property names, copying/merging onto certain object structures can cause prototype/property semantics bugs, especially with unsafe deep-merge libraries.

With tagged unions:

- Parse a **concrete schema**, never merging raw objects into configs.
- Never allow `__proto__`, `prototype`, `constructor` as type aliases or handler registry keys.
- Use `Object.hasOwn` and literal mappings during dispatch.
- Restrict nested arbitrary dictionaries; validate keys if dynamic maps are truly needed.
- Keep JSON/schema/merge libraries updated and test special keys.

**Rejecting unknown types does not automatically protect all keys in nested objects.** Protect property-name handling according to your language and libraries.

## 12. Go: `json.RawMessage` and Explicit Type Switch

Go `encoding/json` can parse the envelope first and then unmarshal `payload` into a concrete struct based on `kind`.

~~~go
package jobs

import (
    "bytes"
    "encoding/json"
    "errors"
    "fmt"
    "io"
)

type Envelope struct {
    SchemaVersion int             `json:"schema_version"`
    Kind          string          `json:"kind"`
    Payload       json.RawMessage `json:"payload"`
}

type ResizeImage struct {
    AssetID string `json:"asset_id"`
    Width   int    `json:"width"`
}

type RenderReport struct {
    ReportID string `json:"report_id"`
    Format   string `json:"format"`
}

func decodeStrict(data []byte, dest any) error {
    dec := json.NewDecoder(bytes.NewReader(data))
    dec.DisallowUnknownFields()

    if err := dec.Decode(dest); err != nil {
        return err
    }

    // Do not accept trailing JSON values.
    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        return errors.New("trailing JSON data")
    }
    return nil
}

func DecodeJob(raw []byte) (any, error) {
    if len(raw) == 0 || len(raw) > 4096 {
        return nil, errors.New("invalid message length")
    }

    var env Envelope
    if err := decodeStrict(raw, &env); err != nil {
        return nil, errors.New("invalid envelope")
    }
    if env.SchemaVersion != 1 {
        return nil, errors.New("unsupported schema version")
    }

    switch env.Kind {
    case "resize_image":
        var job ResizeImage
        if err := decodeStrict(env.Payload, &job); err != nil {
            return nil, errors.New("invalid resize payload")
        }
        if job.AssetID == "" || job.Width < 1 || job.Width > 4096 {
            return nil, errors.New("invalid resize fields")
        }
        return job, nil

    case "render_report":
        var job RenderReport
        if err := decodeStrict(env.Payload, &job); err != nil {
            return nil, errors.New("invalid report payload")
        }
        if job.ReportID == "" ||
            (job.Format != "pdf" && job.Format != "csv") {
            return nil, errors.New("invalid report fields")
        }
        return job, nil

    default:
        return nil, fmt.Errorf("unsupported job type")
    }
}
~~~

Key points:

- `switch env.Kind` contains **exact known variants**.
- Zero reflection to construct Go types from raw `kind`.
- `json.RawMessage` **defers payload parsing**, never turning bytes into code or arbitrary objects.
- `DisallowUnknownFields()` checks **unknown fields** against the destination struct, yet **does not reject unknown variants by itself**; `switch` handles that.
- Errors are handled before invoking handlers/side effects.

### 12.1. Important Limitations of `encoding/json`

- `encoding/json` by default accepts **duplicate object keys** per library semantics, typically using the last value or merging depending on destination.
- When unmarshalling into Go structs, field-name matching can be **case-insensitive** in certain cases. If the wire contract requires exact key spelling, add checks with an appropriate parser.
- `int` defaults to zero when a field is missing; this example checks domain bounds, yet some fields still require **presence verification** via pointers or separate validation.
- Do not treat `DisallowUnknownFields` as protection against all parser differentials/JSON ambiguities.
- `RawMessage` does not bound nesting depth by itself; enforce request byte limits and runtime/parser constraints.
- Returned errors are kept concise intentionally to avoid leaking raw payloads.

### 12.2. JSON Schema Evolution in Go

To add a new known variant, update the `switch` and tests. Never use the `default` branch to unmarshal into an arbitrary interface and invoke methods by type name. Unknown variants must be rejected or routed explicitly to an **unsupported event** channel without executing business logic.

## 13. Java/Jackson: Use Only Registered Logical Type Names

Jackson supports polymorphic deserialization. One pattern uses **logical type identifiers** instead of class names.

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = ResizeImageJob.class,
        name = "resize_image"
    ),
    @JsonSubTypes.Type(
        value = RenderReportJob.class,
        name = "render_report"
    )
})
interface Job {}

record ResizeImageJob(
    String assetId,
    int width
) implements Job {}

record RenderReportJob(
    String reportId,
    String format
) implements Job {}

class JobDecoder {
    private static final ObjectMapper MAPPER =
        new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    static Job parse(String raw) throws Exception {
        return MAPPER.readValue(raw, Job.class);
    }
}
~~~

**This is a conceptual example** for Jackson/Java versions supporting records. In real projects, configure appropriate naming/constructor handling and **field value validation**, such as `width` within permitted bounds, non-empty `assetId`, and asset authorization. `FAIL_ON_INVALID_SUBTYPE` requires failure when a subtype ID is invalid in this configuration; if code adds `defaultImpl` or broad fallbacks, re-review carefully.

### 13.1. Never Use Class Names in Untrusted Data

Configurations like:

~~~java
// ANTI-PATTERN for untrusted payloads if arbitrary class names are allowed.
// @JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)
~~~

can directly connect payloads to classpath/runtime types. This differs from `Id.NAME` using logical type names from a concrete list.

Be cautious of:

- Broadly enabled Jackson default typing.
- `Id.CLASS` / `Id.MINIMAL_CLASS` on external data.
- Overly general polymorphic base types like `Object`.
- Overly broad subtype validators or arbitrary default implementations.
- Libraries/plugins registering subtypes outside review.
- Known subclasses carrying lifecycle hooks or side-effecting setters.

**Do not claim every polymorphic Jackson setup has RCE.** Risk depends on versions, configs, gadget classes, and data; the goal is **never letting input pick arbitrary runtime type names**.

### 13.2. `PolymorphicTypeValidator` and Allowlists

When an application has a valid reason to use Jackson polymorphic typing, enforce a **`PolymorphicTypeValidator`** that tightly bounds allowed subtypes and constraints. Yet a broad package-prefix allowlist is not equivalent to registering exact classes; prefer logical/name types and concrete subtypes whenever the contract permits.

### 13.3. Jackson Does Not Replace Bean Validation

`ObjectMapper` can construct a known DTO with `width=-1` or `reportId=""` unless the model enforces constraints. Bean Validation (or domain logic) must run **before invoking the handler**. A type allowlist is only the first step.

## 14. Kotlinx Serialization: Sealed Polymorphism

In Kotlin, a sealed hierarchy paired with logical serial names describes a bounded set of variants.

~~~kotlin
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
sealed interface Job

@Serializable
@SerialName("resize_image")
data class ResizeImage(
    val asset_id: String,
    val width: Int
) : Job

@Serializable
@SerialName("render_report")
data class RenderReport(
    val report_id: String,
    val format: String
) : Job

val jobJson = Json {
    classDiscriminator = "kind"
    ignoreUnknownKeys = false
}

fun decodeKnownJob(raw: String): Job =
    jobJson.decodeFromString<Job>(raw)
~~~

Unknown discriminators outside the registered sealed subtypes raise a deserialization error rather than silently choosing arbitrary classes. Still, **field value checks are still needed**: `width` is merely `Int` without min/max; `format` is `String` without enum limits.

### 14.1. Never Solve Unknown Types with an Overly Broad Default Object

If an application adds an `UnknownJob` subtype to accept any tag and forwards it to a shared privileged handler, it can break the fail-closed property. A placeholder for **side-effect-free storage/observability** makes sense only when explicitly contracted and never dispatched like a known job.

### 14.2. Sealed Is Not Authorization

Compiler awareness of subclasses does not mean users are permitted to run all subclasses. Authorization belongs at the service/use-case layer per actor, tenant, and resource.

## 15. Rust Serde: Tagged Enums Reject Unfamiliar Variants

Rust Serde supports internally tagged enums:

~~~rust
use serde::Deserialize;

#[derive(Debug, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
enum Job {
    ResizeImage {
        asset_id: String,
        width: u32,
    },
    RenderReport {
        report_id: String,
        format: String,
    },
}
~~~

A JSON object with `kind="resize_image"` decodes to the `ResizeImage` variant; any `kind` outside the enum variants errors. This is the **reject unknown type** pattern enforced at the type-system + serializer level.

### 15.1. Unknown Fields and Variants Differ

Serde offers attributes like `deny_unknown_fields` for appropriate contexts; they handle **unknown fields**, not a setting making unknown variants valid. Field rejection on nested variants/structs must be tested against the exact schema.

If adding a catch-all like `#[serde(other)]` on supporting enums, treat it as a compatibility decision and **never dispatch unknown variants into privileged actions**.

### 15.2. Values Still Need Domain Checks

`width: u32` blocks negative numbers during parsing, yet permits `width` of 0 or huge numbers; enforce domain validation such as `1..=4096` and authorization on `asset_id`.

## 16. Unknown Fields, Unknown Enum Values, Unknown Types: Separate Decisions

A strict response validator might reject:

~~~json
{
  "kind": "resize_image",
  "asset_id": "asset_123",
  "width": 640,
  "extra": "unexpected"
}
~~~

because `extra` is an unknown field. Yet an event consumer requiring forward compatibility might ignore new fields. Not every API needs the exact same policy.

| Case | Default Fail-Closed for Side-Effecting Operations? | Notes |
| --- | --- | --- |
| Unknown `kind` | **Yes, reject** | Permitted schema/handler is unknown |
| Known `kind`, unknown field | Usually reject under strict contracts | May ignore in explicitly versioned event schemas |
| Known `kind`, invalid enum | Reject | Never "guess" a close action |
| Missing discriminator | Reject | Never auto-select a high-privilege handler |
| Null/array/object instead of string type | Reject | Check type before comparing |
| Unsupported version | Reject or route to DLQ | Never silently parse using another schema |
| Extra nested arbitrary object | Validate per dedicated schema | Never pass onward into configs/class loaders |
| Deprecated alias | Allow only if explicitly registered | Maintain migration and sunset policies |

### 16.1. "Ignore Unknown Properties" Must Not Become "Ignore Unknown Type"

A serializer may have an option to skip unknown fields. When simultaneously using polymorphism, code must still **reject invalid discriminators** and avoid constructing default objects with missing fields.

### 16.2. Fail Safe When Data Drives Security

If a policy object, auth role, payment operation, or job type fails schema checks, the safe choice is normally **do not execute**. A "best effort" fallback can be dangerous by turning ambiguous data into side-effecting decisions.

## 17. Duplicate Discriminators and Parser Disagreement

A JSON object can contain **two keys with the same name**:

~~~json
{
  "kind": "resize_image",
  "kind": "render_report",
  "payload": {}
}
~~~

JSON syntax permits repeated member names, yet **duplicate member names create ambiguity across consumers**; many JSON parsers pick the last value, while some pipelines pick the first, merge, or reject.

If the gateway and backend interpret duplicate keys differently, validation might approve `resize_image` while the downstream handler dispatches `render_report`. This is a **parser differential**.

### 17.1. How to Handle It

- Where the protocol requires a single unambiguous interpretation, **reject duplicate JSON object keys** during parsing.
- Use the same parser/model or guarantee a canonical representation across layers.
- Validate on **the exact object used for dispatch**, rather than validating raw text and re-decoding differently later.
- Never fix this with regex searching for `"kind"` in raw JSON: escapes, whitespace, nested objects, and string values break regex approaches.

### 17.2. Python: Illustrating Duplicate-Key Rejection During Parsing

~~~python
import json

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON property")
        result[key] = value
    return result

def parse_no_duplicate_keys(raw: str):
    return json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
    )
~~~

`object_pairs_hook` runs on every JSON object, not only the envelope. This function alone **does not enforce known types, depth, byte size, NaN/Infinity, or authorization**; it is purely a layer preventing ambiguity from duplicate names. For strict JSON spec compliance on non-finite numbers, apply corresponding parser policies (Python's `json.loads` accepts extensions like `NaN` by default).

## 18. Do Not Parse Messages via Two Different Paths

Anti-pattern:

~~~text
Gateway:
  parse JSON -> read kind -> check allowlist

Backend:
  re-parse raw JSON using a different parser
  -> dispatch based on newly parsed kind
~~~

Even when both components "validate," **differing results from duplicates, Unicode, number parsing, or casing** can create discrepancies.

Better approach:

1. Define a canonical wire contract.
2. Reject ambiguous representations commensurate with risk.
3. Validate the discriminator **right where the action executes**.
4. When forwarding across services, send a typed/canonical envelope or re-validate against an equivalent schema.
5. Never allow source/queue messages to be modified between validation check and use (TOCTOU).
6. Test with production parser versions and formats.

**Do not rely solely on gateway validation** if the backend can be invoked directly, receives queue events, or has other consumers.

## 19. Schema Versioning: Do Not Turn Unknown Types into Known Types by Guessing

As APIs evolve, adding new types is normal. However, older consumers cannot automatically understand unpublished types.

For example, v1:

~~~text
resize_image
render_report
~~~

v2 adds:

~~~text
archive_records
~~~

A v1 consumer receiving `archive_records` can:

- Return a clear **unsupported type** error code.
- In queues, route the event to a **DLQ** or unsupported state per policy.
- Alert on producer/consumer version mismatch.
- Wait for deploying a consumer with the new handler.

Avoid:

- Treating `archive_records` as `render_report` because they "look similar."
- Ignoring `kind` and running a generic handler.
- Casting the payload into a DTO with similar fields.
- Recording `success` despite not executing the operation.

### 19.1. Version Is a Separate Field from Kind

~~~json
{
  "schema_version": 2,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640,
    "quality": "high"
  }
}
~~~

The same `kind` can have different schemas across versions. **The decoder must know which `(version, kind)` pairs** are supported, or follow a published compatibility strategy. Never see a valid `kind` and blindly apply a new payload structure.

### 19.2. Registered Aliases, Not Guesses

An old alias like `resize_photo` should only map to `resize_image` via an explicit migration:

~~~python
LEGACY_KIND_ALIASES = {
    "resize_photo": "resize_image",
}
~~~

Alias policies should carry versions and usage telemetry, avoiding accidentally keeping multiple names active indefinitely. **Aliases must not expand privileges** or bypass target-type validation.

### 19.3. Backward vs. Forward Compatibility

- **Backward compatibility:** new consumers understand valid messages from older producers.
- **Forward compatibility:** older consumers handle/decline messages from newer producers deterministically.
- **Reject unknown type:** older consumers **do not execute** unknown actions, even if safely storing messages as opaque data when designed cleanly.

"Ignore if unrecognized" may suit **non-critical telemetry**, never job commands involving money, privileges, or critical state changes where ignoring yields false success.

## 20. When Can Unknown Types Be Stored as Opaque Bytes?

Some systems are **message routers, event archives, or observability pipelines**, not business executors. They may need to store unrecognized event types to forward to appropriate consumers.

Conditions:

1. Never deserialize unknown types into arbitrary runtime objects.
2. Never invoke handlers/business actions from guessed types.
3. Explicitly record `unsupported_type`/`unrecognized_version`.
4. Store data in **opaque, bounded storage** with proper retention and permissions.
5. Never mark an unprocessed event as `processed_successfully`.
6. Never retry infinitely without version upgrades or manual intervention.
7. When forwarded to another service, the destination consumer **must still validate** types, schemas, and authorization.
8. When displaying/exporting, still apply output encoding for HTML/CSV/log sinks.

**An opaque archive is not a polymorphic fallback.** The executor's set of known operations must remain closed.

## 21. YAML, XML, and Native Deserialization: Types Can Sit Outside a `kind` Field

Not every format uses an explicit JSON `kind` field.

### 21.1. YAML Tags

YAML allows **tags** in its representation. Depending on library/loader, some tags can request instantiating runtime objects or applying custom constructors. For untrusted sources, prefer a **safe loader** and simple data schemas.

Python:

~~~python
import yaml

def read_untrusted_yaml(text: str):
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid YAML length")

    # SafeLoader does not construct arbitrary Python objects from tags.
    value = yaml.safe_load(text)

    if type(value) is not dict:
        raise ValueError("Expected mapping")

    kind = value.get("kind")
    if kind not in ("resize_image", "render_report"):
        raise ValueError("Unsupported type")

    return value  # Must still validate fields per kind next.
~~~

`safe_load` restricts dangerous constructors compared to loaders allowing Python-specific objects, yet does not solve **resource exhaustion, unknown fields, duplicate YAML mapping keys, alias bombs, or authorization**. For untrusted YAML, check loader/version, size, complexity, and schema validation.

Never use loaders permitting arbitrary object construction just to "support every type tag."

### 21.2. XML Namespaces and `xsi:type`

XML provides namespaces, schemas, and `xsi:type` for specifying types in some systems. When using XML polymorphism:

- Verify QName/type against the **permitted schema set**.
- Never resolve arbitrary classes/assemblies from type names.
- Enforce XML parser features like blocking external entities/DTDs per threat model.
- Reject unknown types and out-of-contract type substitutions.
- Never let XML schema validation replace object-ID authorization.

### 21.3. XML Unknown Types Differ from XXE

**XXE** concerns external entities/DTDs and parser configuration, whereas **unknown types** concern type dispatch/schemas. Both can coexist on one XML endpoint yet demand distinct defenses.

## 22. Pickle, Java Native Serialization, and BinaryFormatter: Type Denylists Are Insufficient

Native object serialization formats can reconstruct **object graphs**, constructor hooks, callback methods, or complex runtime mechanisms.

### 22.1. Python Pickle

For untrusted sources, **never call `pickle.loads`**. Pickle is not just "typed JSON"; deserialization can invoke functions/classes via pickle opcodes, and checking types **after `loads`** can be too late.

~~~python
# ANTI-PATTERN with bytes from untrusted users/queues:
# object_value = pickle.loads(raw_bytes)
~~~

Replace with JSON/CBOR/MessagePack in data-only mode, typed schemas, and explicit variant allowlists depending on library support. Inspect each format's extensions; never assume every MessagePack/CBOR decoder lacks object hooks.

### 22.2. Java Native Serialization

`ObjectInputStream` can read object graphs carrying class behaviors. When legacy Java serialization is unavoidable, inspect **JEP 290 `ObjectInputFilter`** and limits on classes/graph depth/references/bytes, though even filters require serious review; prefer **data formats + DTO schemas** over external native serialized objects.

### 22.3. .NET BinaryFormatter

`BinaryFormatter` has long been deemed unsuitable for untrusted input and is deprecated/unsupported in modern .NET versions. Never try to "patch" it with post-deserialization typename checks. Choose safe data serializers with **known DTO types** and schema constraints.

### 22.4. Known Types with Dangerous Gadgets Remain a Problem

Even when the allowed type set is finite, a class with side effects in setters/constructors/deserialization callbacks can be hazardous. **Type allowlists narrow the surface**, yet do not replace reviewing lifecycle hooks, dependencies, privileges, and using **simple side-effect-free DTOs**.

## 23. Graph/Object References, Recursion, and Resource Exhaustion

A message with a known `kind` can still hold huge or deeply nested data, such as thousands of levels of arrays/maps. Rejecting unknown types **does not prevent**:

- Excessive nesting / parser stack overflow.
- Large strings, arrays, or maps.
- Too many fields / high cardinality.
- Object graphs with many references/cycles (on supporting formats).
- Exponential expansion from anchors/aliases in certain formats.
- Expensive validation or conversions.
- Repeated deserialization in retry loops.
- Overly large outputs or unbounded recursion.

### 23.1. Limit Layers

| Layer | Policy Example |
| --- | --- |
| Bytes before parsing | Max request/message size |
| JSON nesting | Parser/runtime depth limit |
| Array lengths | Max items per field |
| String lengths | Max bytes/code points |
| Number precision/range | Business enum/bounds |
| Variant count | Finite, code-defined set |
| Validation CPU/time | Deadlines, resource budgets |
| Handler resources | Queue, DB, file, subprocess/network quotas |
| Object graph | Max depth/references if format supports references |

**Thresholds must reflect business needs.** No universal "4,096 bytes" fits every API. Code examples use small limits to clarify contracts.

### 23.2. Parse Errors Must Be Controlled

When a parser encounters an unsupported type or oversized message, never emit raw payloads into logs/HTTP errors. Responses should carry a **stable error code**, correlation ID, and non-sensitive metadata.

## 24. Error Handling: Reject Without Side Effects or Sensitive Information Leaks

An API may return:

~~~json
{
  "error": "UNSUPPORTED_JOB_TYPE",
  "request_id": "req_123"
}
~~~

The exact HTTP status depends on contract: `400 Bad Request` or `422 Unprocessable Content` can fit depending on how schema errors are classified. Not every API must use the same status.

More important than the status code:

1. Never deserialize or dispatch a fallback.
2. Never run an unrecognized operation.
3. Never mutate persistent data.
4. Never expose stack traces, classpaths, class lists, or secrets.
5. Record a concise audit event without logging dangerous raw objects.
6. Ensure the client receives an **explicit error**, never a false success.

### 24.1. Never Return the Full Registry in Public Errors

An error saying `Unknown class: package.private.AdminExecutor. Known classes: ...` can disclose internal structure. Documenting API variant names in client documentation is separate; runtime errors should only state that the operation/schema is unsupported.

### 24.2. Log Invalid Types Strictly as Data

User-supplied `kind` can contain CR/LF, quotes, or Unicode control characters. When logging, use structured logging, max lengths, and proper encoding. Never concatenate raw `kind` into a plain-text audit log line.

## 25. Queue Consumers: Unknown Events Are Not Transient Network Errors

A queue consumer typically follows:

~~~text
Receive
  -> Deserialize
  -> Validate
  -> Dispatch
  -> Ack/Nack/Retry/DLQ
~~~

If `kind` is unsupported:

- **Never run a default handler**.
- Never ack as "business operation completed" when no action ran.
- Separate **permanent contract mismatches** from **transient errors** (network timeouts, DB unavailability).
- Route to a **dead-letter queue (DLQ)** or quarantine/unsupported state.
- Enforce retention and access controls on raw DLQ messages, as they may contain sensitive data.
- Prevent infinite retries causing poison-message loops.
- Emit alerts/metrics for unknown types to detect producer/consumer version drift.
- Support reprocessing once consumers upgrade to support the version/type, if permitted by business rules.

### 25.1. Ack and DLQ Depend on Queue Implementation

No single ACK/NACK rule fits all queues: some use transactions/offsets, some dead-letter exchanges, and some retry topics. **Policies must prevent losing critical messages while preventing infinite loops.**

### 25.2. Events Differ from Commands

A **command** demands a specific side effect, so an unknown type is almost always an error halting execution. A **telemetry event** unrelated to state might be cleanly skipped by an uninterested consumer by explicit design; however, the consumer **must never claim to have processed a critical task**.

## 26. Plugin Systems: Expanding Registries Require Administrative Authority

A platform supporting plugins may gain new types when plugins are installed. That does not mean clients can submit new `kind` values to dynamically load arbitrary plugins.

Proper design:

1. Plugins are installed/enabled via an **authorized deployment/admin workflow**.
2. Each plugin registers a finite set of **concrete logical type names**.
3. The registry is constructed at startup or along a synchronized lifecycle, with auditing/versioning.
4. Type name conflicts are detected, never silently overridden.
5. Plugin handlers execute under permission policies and resource limits.
6. Client-submitted types select **only from the approved registry**.
7. Unknown types remain rejected; never dynamically import plugins from raw strings.

### 26.1. A Registered Plugin May Still Be Unauthorized for a Tenant

The type registry answers "does the system understand this type?" Plugin licensing/tenant entitlement answers "may this tenant use it?" These are two independent checks.

### 26.2. Dynamic Discovery Is Not Free-Form Execution

Never invoke reflection, `importlib`, `ServiceLoader`, or dynamic loading directly from requests. If the runtime needs plugin discovery, drive it from **trusted configuration**, never client-supplied class names or paths.

## 27. Nested Polymorphism: Reject Unknown Types at Every Level

A message with a known `kind="render_report"` can carry nested objects in its payload:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "rpt_456",
    "output": {
      "kind": "email_delivery",
      "destination": "ops@example.org"
    }
  }
}
~~~

If `output` is also a polymorphic union, the application must validate the **nested discriminator** separately. Never check only top-level `kind` and allow nested objects to pick arbitrary delivery handlers.

Example contract:

~~~text
ReportOutput =
    DownloadLink
  | ApprovedObjectStorage

Forbid:
    EmailDelivery
    ArbitraryWebhook
    ExecuteScript
~~~

Variants outside the permitted set must be rejected or handled as unsupported data per an explicit policy. Distinguish nested `kind` inside business payloads from the top-level envelope `kind`, avoiding flawed merges/overrides.

### 27.1. Arbitrary Maps Can Hide Unknown Polymorphic Data

A field typed as `dict[str, Any]` or `Map<String, Object>` can make schema validators skip the entire nested structure. If the payload is later passed to a plugin or another serializer, unknown types may be evaluated **at a second sink**.

Use typed nested schemas. Accept arbitrary maps only when genuinely required as plain business data, with key/value limits and never dispatching any property as a class/handler name.

## 28. Multi-Tenant Authorization and Ownership

Suppose a job API accepts known type `render_report`:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "tenant_b_report",
    "format": "pdf"
  }
}
~~~

A strict schema lets this message pass if `report_id` is a valid string. Nevertheless, an actor in tenant A **must not be permitted** to view tenant B's report.

### 28.1. Verification Layers

1. Authenticate the actor via trusted session/token.
2. Validate wire type/version and payload schema.
3. Verify the actor's **operation entitlement** for `render_report`.
4. Resolve `report_id` scoped by **tenant/owner** from the database, not merely from the string.
5. Enforce resource/time/size quotas.
6. Run the code-registered handler.
7. Store artifacts under object IDs/server-managed paths; never expose raw output paths.
8. Re-verify permissions on every download access.

**Rejecting unknown types does not replace authorization.** Even a known operation can be abused to access out-of-scope resources.

### 28.2. Which Status Codes to Use?

You can distinguish:

- `UNSUPPORTED_TYPE`: out-of-contract `kind`.
- `UNSUPPORTED_VERSION`: consumer-unsupported version.
- `INVALID_PAYLOAD`: known `kind` with invalid fields.
- `FORBIDDEN_OPERATION`: actor not permitted to invoke known `kind`.
- `NOT_FOUND_OR_FORBIDDEN_RESOURCE`: resource inaccessible.

Avoid leaking whether out-of-scope resources exist; design error semantics per threat model. Crucially, never collapse all errors into one code and auto-retry.

## 29. Case Study: Background Report/Image Worker with Type Tags

A multi-tenant document processing platform accepts jobs via an HTTP API and enqueues them.

### 29.1. Flawed Design

~~~python
# ANTI-PATTERN: client-controlled classes and kwargs enter runtime.
job = request.get_json()

module = importlib.import_module(job["module"])
cls = getattr(module, job["class"])
instance = cls(**job["args"])

queue.publish(instance)
~~~

The consumer receives an object graph that can be deserialized or executed under unreviewed classes. Flaws exist at both producer and consumer:

- User-selected class/module names.
- No known job type allowlist.
- No payload schema validation.
- No tenant scoping on resource IDs.
- Queue can carry dangerous serialized objects.
- Unknown types can execute with background worker privileges.
- Retry loops can re-trigger side effects.

### 29.2. Better Design

API accepts:

~~~json
{
  "schema_version": 1,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

Producer:

1. Authenticate actor.
2. Enforce request byte limits, parse JSON.
3. Reject unknown versions/kinds and malformed envelopes.
4. Validate `ResizeImage` payload via typed schema.
5. Check actor permission on `asset_id` and quotas.
6. Publish a **JSON data envelope**, never arbitrary serialized runtime objects.
7. Attach server-managed job ID/actor reference metadata.

Consumer:

1. Verify message provenance per trust model.
2. Parse envelope with the identical contract and **revalidate known type**.
3. Resolve handler from static registry, zero dynamic imports.
4. Recheck resource authorization/trust assumptions for long-running jobs or where permissions may change.
5. Run in a low-privilege worker with resource/time quotas.
6. Write results under a server-managed asset ID.
7. Ack success upon completion, or route unknown types to DLQ/quarantine.

### 29.3. Why Must the Consumer Still Validate?

Queues can carry messages from older producers, bugs, operator tools, compromised services, or replays. "Producer already validated" is no guarantee for every message in the queue. **Every executor must enforce its own type/permission policies.**

### 29.4. Acceptance Criteria

- Unknown `kind` invokes zero handlers.
- Wrong types/versions yield controlled errors.
- Unknown fields do not pass strict variant schemas.
- Duplicate discriminators are rejected if contracted.
- Known kinds targeting cross-tenant resources are rejected.
- Unknown queue commands do not retry infinitely and are never acked as completed.
- Zero raw class/module names from requests are imported/instantiated.
- Event logs contain no secrets or dangerous raw payloads.
- Tests cover schema migrations and plugin registries.
- Side effects execute only **after** validation and authorization.

## 30. Negative Testing: Do Not Test Only the Happy Path

Sample test cases:

| Input | Expected Outcome |
| --- | --- |
| `kind="resize_image"`, valid schema | Parses exact variant |
| `kind="render_report"`, valid schema | Parses exact variant |
| `kind="unknown"` | Reject unknown type |
| Missing `kind` | Reject |
| `kind=null` | Reject |
| `kind=[]` or object | Reject |
| `kind="Resize_Image"` | Reject under exact contract |
| `kind="resize_image "` | Reject if aliases/trimming unsupported |
| `kind="__proto__"` | Reject, never map to prototype |
| Class-qualified name | Reject, no dynamic class loading |
| Unknown `schema_version` | Reject or route to unsupported DLQ |
| Known type + unknown field | Per strict field policy, typically reject |
| Known type + invalid value | Reject per domain schema |
| Duplicate `kind` keys | Reject when canonical parsing required |
| Divergent parser interpretations | Never dispatch under a different view than validator |
| Nested unknown discriminator | Reject nested variant |
| Large/recursive payload | Reject within resource bounds |
| Unauthorized actor + known type | Reject before side effects |
| Cross-tenant resource ID | Reject |
| Unknown queue command | DLQ/quarantine, never execute |
| Uninstalled/unauthorized plugin | Reject |
| AI-generated unknown type | Reject as external input |
| Error/log output | Leak no classes/secrets or cause log injection |

### 30.1. Testing Error Variants with Side Effects via Spies

An essential test verifies **zero handlers are called** when a type is unknown:

~~~python
import pytest

def dispatch_validated_job(kind, payload, handlers):
    if kind not in handlers:
        raise ValueError("Unsupported job type")
    return handlers[kind](payload)

def test_unknown_type_never_invokes_handler():
    calls = []

    def fake_handler(payload):
        calls.append(payload)

    handlers = {"resize_image": fake_handler}

    with pytest.raises(ValueError):
        dispatch_validated_job(
            "unrecognized",
            {"asset_id": "asset_123"},
            handlers,
        )

    assert calls == []
~~~

This is a simple **dispatch policy** test. Production must parse/validate messages prior to dispatch; fakes do not replace business authorization or side effects occurring in other steps.

### 30.2. Testing the Sample Python Payload Parser

~~~python
import json
import pytest

def test_unknown_kind_is_rejected():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "unknown",
        "payload": {},
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)

def test_known_kind_with_unknown_payload_field_is_rejected():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {
            "asset_id": "asset_123",
            "width": 640,
            "unexpected": True,
        },
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)

def test_known_kind_is_decoded_without_side_effects():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {"asset_id": "asset_123", "width": 640},
    })
    kind, data = parse_known_job(raw)
    assert kind == "resize_image"
    assert data == {"asset_id": "asset_123", "width": 640}

def test_bool_is_not_accepted_as_integer():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {"asset_id": "asset_123", "width": True},
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)
~~~

These tests assume `parse_known_job` from section 8 is imported. **These are illustrative code snippets not executed during lesson authoring.**

## 31. Contract Testing Between Producers and Consumers

A producer and consumer may run differing versions. Test:

1. Producer v1 -> Consumer v1: known variants work.
2. Producer v1 -> Consumer v2: backward compatibility.
3. Producer v2 emits new type -> Consumer v1: **unknown type rejected cleanly**.
4. Producer v2 sends extra field -> Consumer v1: matches unknown-field policy.
5. Producer sends invalid version -> Consumer rejects.
6. Consumer rejects arbitrary class names.
7. Queue avoids infinite retries on unsupported types.
8. Handlers enforce tenant/resource authorization.
9. Plugin registry version drift emits warnings/metrics rather than dispatching blindly.
10. Parser duplicates/casing/aliases create no divergent interpretations.
11. Raw DLQ data stays opaque with proper access controls.
12. Deployment rollbacks do not map an unknown type into a wrong known action.

### 31.1. Consumer-Driven Contracts

If using a schema registry (Avro/Protobuf/JSON Schema), managing schema IDs/versions checks compatibility. However, **a schema registry does not grant execution authority for every type**: consumers must still maintain an approved set of message types and handlers.

### 31.2. Unknown Enum Values in Protobuf

Protobuf systems have specific semantics for **unknown numeric enum values** and **unknown fields**, depending on language/runtime/schema version. Never assume parsers reject them automatically. When an enum specifies a **side-effecting operation**, the application layer must verify the enum number/variant belongs to the supported set and **never treat unrecognized values as a default action**.

## 32. JSON Schema `oneOf` and Discriminator

Variants can be expressed via JSON Schema `oneOf` using `const` on `kind`:

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "asset_id", "width"],
      "properties": {
        "kind": { "const": "resize_image" },
        "asset_id": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "width": {
          "type": "integer",
          "minimum": 1,
          "maximum": 4096
        }
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "required": ["kind", "report_id", "format"],
      "properties": {
        "kind": { "const": "render_report" },
        "report_id": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "format": {
          "enum": ["pdf", "csv"]
        }
      },
      "additionalProperties": false
    }
  ]
}
~~~

With `oneOf`, data must validate against **exactly one** schema branch. Because each branch sets a distinct `kind.const`, an unknown `kind` matches none of them.

### 32.1. Why Still Inspect Dispatch Code?

JSON Schema is only contract validation. If the application parses/validates an object and then uses raw `message["class"]` to load another runtime type later, the boundary is still broken. **The validated result must be the exact data passed to dispatch**, not an unvalidated copy altered post-check.

### 32.2. OpenAPI Discriminator

OpenAPI defines a `discriminator` keyword to document polymorphic schemas and assist code generation. However, never assume `discriminator` in API docs **automatically makes every runtime JSON validator reject unknown kinds**; verify how your codegen/validation library handles `oneOf`/`const`/mappings, especially if strict mode is disabled.

## 33. Common Mistakes

**"If JSON parses successfully, the type is valid."** No. JSON parsers do not know the list of permitted business variants.

**"`type` is a string so it cannot cause injection."** No. If the string is used to pick arbitrary constructors/modules/handlers, it becomes a syntax/execution decision.

**"Just blacklist dangerous classes."** No. Classes/libraries shift, and unknown variants can introduce new behaviors. Allowlist exact logical types.

**"For unknown types, fall back to `DefaultJob` for convenience."** Not if `DefaultJob` has side effects or broad privileges. Unknown commands must fail closed.

**"If we ignore unknown fields, ignoring unknown types is fine too."** No. Unknown fields and unknown discriminators carry completely different meanings.

**"Since the type is in the enum, anyone may execute it."** No. Role, tenant, and resource authorization are independent steps.

**"Pydantic models or TypeScript interfaces automatically block unfamiliar JSON."** Only properly configured Pydantic runtime validation checks at runtime; TypeScript types are erased at runtime.

**"JSON Schema proves everything is safe."** No. Schemas do not replace permissions, side-effect control, and resource limits.

**"Having an `ObjectMapper` means Jackson blocks all class types."** No. Polymorphic settings, default typing, and registered subtypes dictate behavior.

**"Use `Id.CLASS` for easy extensibility, then check afterward."** Risky because runtime type selection can happen during deserialization. Map logical tags to registered DTOs.

**"`json.RawMessage` in Go automatically rejects unknown types."** No. You still need a `switch`/registry and nested payload validation.

**"YAML `safe_load` validates application schemas."** No. Safe loaders restrict object construction yet know nothing about enum kinds or permissions.

**"Filtering types after `pickle.loads` is enough."** No. Dangerous behaviors can trigger during deserialization itself.

**"Duplicate JSON keys are harmless."** Not necessarily. Parsers/gateways/backends may interpret them differently.

**"A type from an internal producer is guaranteed trusted."** No. Queue messages can arrive from stale producers, bugs, replays, or unprotected sources.

**"Older versions seeing new types should guess the closest handler."** No. Fail closed or store opaquely and handle version mismatches explicitly.

**"Unknown events can retry forever."** No. Poison messages need DLQs/quarantine and finite retry policies.

**"Having a schema registry removes the need for a handler allowlist."** No. Registries define schemas, not who is authorized to run operations.

**"Installed plugins mean every tenant may use them."** No. Registry capability and tenant entitlement differ.

**"Known types are always CPU/RAM-safe."** No. Payloads can still be huge, deeply nested, or trigger expensive tasks.

**"Unknown types must return the entire payload for debugging."** No. Errors/logs must not disclose secrets or enable log injection.

## 34. Code Review Checklist — Reject Unknown Type

1. Does input originate from requests, queues, DBs, webhooks, files, AI, or storage?
2. Which format is used: JSON/YAML/XML/Protobuf/Avro/native object serialization?
3. Where is the type discriminator? Are there nested polymorphic fields?
4. Is the known type set **defined by code/trusted deployment configs**?
5. Are unknown discriminators **rejected before side effects**?
6. Are missing/null/wrong-typed discriminators rejected?
7. Does implicit case folding/trimming/aliasing alter semantics?
8. Are discriminator and version fields bounded in length/charset?
9. Is dynamic class loading, reflection, `eval`, or `globals()[type]` driven by input?
10. Do Jackson/.NET/YAML serializers allow restoring arbitrary runtime types?
11. Is pickle/native deserialization used on untrusted sources?
12. Where polymorphism is valid, are there exact subtype allowlists and explicit default/fallback policies?
13. Do known types enforce strict schemas, domain validation, and dedicated nested schemas?
14. Do unknown fields have clear policies without being confused with unknown types?
15. Is the `(version, kind)` pair verified prior to selecting a handler?
16. Are duplicate keys and parser differentials between gateway/backend handled?
17. Does validation inspect **the exact object/value** executed by the dispatcher?
18. Does the handler registry use literal functions/classes rather than dynamic imports from user strings?
19. Is merging raw JSON onto configs, prototypes, or service objects avoided?
20. Do known types check **operation authorization** per actor/role?
21. Do resource IDs in payloads check ownership/tenant?
22. Are byte/depth/array/string/CPU/output limits enforced?
23. Do error paths guarantee zero file/DB/network/subprocess side effects?
24. Do unknown queue commands route to DLQ/quarantine without poison retry loops?
25. Are audits/metrics recorded for unsupported kinds with log field encoding?
26. Do plugin registries enforce trusted installation, versioning, and zero silent overrides?
27. Are persisted messages/events revalidated when consumers change versions?
28. Do HTML/CSV/log/template sinks post-deserialization apply dedicated encoding?
29. Are there negative tests for unknown types/fields/versions, duplicates, aliases, and nested variants?
30. Are there tests proving handlers are never invoked and cross-tenant data is blocked?
31. Are there producer/consumer contract tests prior to rollout/rollback?
32. Are migration and deprecation documented for type aliases/versions?

## 35. Practice Exercises

### Exercise 1 — Distinguish Three Flaws

Given three messages:

~~~json
{"kind":"unknown","asset_id":"a1","width":100}
~~~

~~~json
{"kind":"resize_image","asset_id":"a1","width":100,"extra":true}
~~~

~~~json
{"kind":"resize_image","asset_id":"a1","width":-1}
~~~

**Task:** distinguish **unknown type**, **unknown field**, and **invalid value**. Propose appropriate error codes and rejection points.

### Exercise 2 — Replace Dynamic Imports with a Static Registry

Code:

~~~python
module = importlib.import_module(request["module"])
klass = getattr(module, request["class"])
obj = klass(**request["payload"])
~~~

**Task:** design known kinds `resize_image`/`render_report`, validate payloads per schema, check actor/tenant, and then dispatch. Never pass raw class names to runtime loaders.

### Exercise 3 — TypeScript Types Are Not Runtime Checks

A service assigns:

~~~typescript
const job = req.body as Job;
~~~

**Task:** explain why an unknown `kind` can still slip through. Write a runtime discriminated-union validator and negative test.

### Exercise 4 — Jackson Default Typing

A legacy service enabled broad polymorphic typing to accept object graphs.

**Task:** propose DTOs, logical type names, exact subtype registration, and domain checks. Distinguish changing serializer configuration from merely checking `instanceof` after deserialization.

### Exercise 5 — Duplicate Kind

A JSON message contains two `kind` properties with differing values.

**Task:** explain parser differentials, design a parser or canonicalization step rejecting duplicate keys, and ensure the dispatcher uses the exact validated object.

### Exercise 6 — Older Queue Consumer Encounters a New Event

Producer v2 sends `archive_records`, while consumer v1 knows only `resize_image` and `render_report`.

**Task:** design DLQ/quarantine, error classification, rollout compatibility tests, and reprocessing strategy; avoid generic fallbacks.

### Exercise 7 — Known Type Yet Wrong Permission

Tenant A sends known kind `render_report` with tenant B's `report_id`.

**Task:** add authentication/authorization checks and explain why a type allowlist does not prevent IDOR/BOLA.

### Exercise 8 — YAML Tags and Native Objects

A tool reads YAML text using a loader capable of instantiating Python-specific objects.

**Task:** propose a safe loader + known schema and resource limits. Explain why filtering types **after calling a dangerous native deserializer** is too late.

### Exercise 9 — Plugin Registry

A new plugin registers `external_delivery`, yet only paid tenants may use it.

**Task:** describe the two tiers—**known type** and **tenant entitlement**. Write a test ensuring a type in the registry is still rejected for an unentitled tenant.

### Exercise 10 — LLM-Generated JSON Actions

An assistant returns JSON with `kind` proposing a backend action call.

**Task:** explain why model output remains untrusted input; design a known-types enum, schema checks, human approval for sensitive operations, and authorization before execution.

## 36. Summary

**Reject unknown type** is a vital deserialization principle: data may select **one of the system's published variants**, yet must never arbitrarily name classes, modules, plugins, or actions to execute. Use **exact logical type-name allowlists**, discriminated unions/tagged enums, or static switches/registries, rejecting unknown kinds/versions **before side effects occur**.

Clearly separate **unknown type** from **unknown field**: some APIs may ignore new fields for forward compatibility, yet that never justifies letting an unknown command reach a generic handler. Handle duplicate discriminators, parser mismatches, nested polymorphism, schema evolution, and producer/consumer version discrepancies.

A type allowlist does not replace **safe parsers, simple DTOs without dangerous deserialization hooks, domain validation, actor/tenant authorization, resource limits, or output encoding at downstream sinks**. With pickle/native object deserialization or broad polymorphism, checking types after constructing objects can be too late. The module-wide injection prevention rule remains: **keep external data out of deciding system syntax and behavior; execute only operations authorized by both code and permissions**.
