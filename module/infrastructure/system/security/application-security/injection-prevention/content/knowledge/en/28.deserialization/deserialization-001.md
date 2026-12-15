# Deserialization Injection: Never Let Serialized Data Decide Objects and Execution Behavior

## 1. What Is Deserialization Injection?

**Serialization** converts data or object state into a representation that can be stored and transmitted, such as JSON, XML, YAML, or a binary object format. **Deserialization** performs the reverse operation: reading that representation and creating the data or objects used by the application.

**Deserialization injection** occurs when an untrusted source can influence **syntax that controls object creation**, such as specifying a runtime type, object graph structure, references, special properties, or object restoration mechanisms, causing the deserializer library to perform behavior beyond merely receiving data. In dangerous object-native formats, the impact can occur **during deserialization itself**, before business code has a chance to inspect the result.

For example, a service only needs to receive a report-generation request containing `reportId` and `format`, yet it accepts a client-controlled binary string and calls an API that reconstructs **an arbitrary runtime object**. At that point, the client is no longer just choosing the report's values; it can influence the object type and the methods the runtime invokes during reconstruction.

The lesson **"Deserialization injection"** belongs to the **Deserialization** chapter of the **Injection Prevention** module. It connects to the general defensive principle across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: **untrusted data must not turn itself into privileged instructions**. Here, the boundary to protect is **bytes -> parser/object constructor -> object graph -> methods/behavior**, not merely special characters within a string.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish pure data formats from formats capable of instantiating **runtime objects** and invoking hooks.
2. Understand the concepts of **gadget chain**, type metadata, polymorphic deserialization, and state restoration callbacks.
3. Identify dangerous APIs when processing untrusted data: Java native serialization, Python `pickle`, PHP `unserialize`, .NET `BinaryFormatter`, and uncontrolled polymorphic/type-binding configurations.
4. Design APIs that accept **fixed DTOs/schemas** rather than arbitrary object graphs.
5. Use type allowlists and resource filters as **supplemental layers** in legacy systems, without treating them as absolute guarantees.
6. Distinguish deserialization injection, mass assignment, prototype pollution, business authorization, and DoS.
7. Test cases involving type confusion, unknown fields, object nesting, duplicate keys, polymorphic types, and dependency changes.
8. Plan the replacement of unsuitable serialization formats at untrusted boundaries.

## 2. Serialization Is Data; Deserialization Can Be Behavior

A simple JSON string:

```json
{
  "reportId": "rpt_42",
  "format": "pdf"
}
```

can be read into a data structure and then checked field by field. **`JSON.parse`** or a basic JSON parser does not execute JavaScript simply because a field contains text that looks like code. However, that **does not mean** every operation after parsing is safe: the application might use a `type` field to select a dangerous class, use `filePath` to open an arbitrary file, or merge the object into privileged state.

A richer object serializer can encode:

- Class/runtime type names and assembly/module information.
- Graphs containing multiple linked objects, references, and cycles.
- Members not exposed through the business API.
- Collection, generic, or proxy types.
- Objects with state-restoration hooks, special constructors, or runtime-invoked callbacks.
- Data intended for custom converters or reflection.

A deserializer that creates objects with behavior from these signals is no longer comparable to plain JSON parsing.

### Comparison Table for Choosing a Format

| Format/API | Characteristics | Critical Boundary |
| --- | --- | --- |
| JSON parser to data primitives/objects | Produces string, number, boolean, array, object | Schema, size, type, duplicate keys, authorization, and subsequent processing |
| JSON bound into a fixed DTO | Creates a type specified by the application | Allowed fields, converters, constructors, validation, polymorphism |
| Polymorphic JSON with type metadata | Data can influence the concrete type instantiated | Only allow a predefined set of subtypes |
| Java `ObjectInputStream` | Java native serialized object graph | Type graph, deserialization hooks, filters, and gadget dependencies |
| Python `pickle` | Restores Python objects via the pickle protocol | Capable of executing behavior during unpickling; not intended for untrusted input |
| PHP `unserialize` | Restores PHP values and objects | Magic methods, class loading, and object injection |
| .NET `BinaryFormatter` | Legacy binary object deserialization | Unsafe API for external data; migrate away from it |
| Object-capable YAML loader | Certain tag/type constructors have their own semantics | Choose a safe loader; control tags, aliases, and limits |
| XML deserializer/binder | Can create objects from XML or load external resources depending on stack | XML parser/XXE and object type-binding are two separate boundaries |

**Do not conclude that "JSON is always safe"** or that "every JSON deserialization executes code." The risk level depends on **the library, configuration, custom converters, classpath, and how the application uses the result**.

## 3. Threat Model: Input Sources and Created Objects

```mermaid
flowchart TD
    A["HTTP / queue / cache / database / file upload"] --> B{"Does deserialization have a fixed schema?"}
    B -->|"No, type/hook from payload"| C["Type resolver / object graph / hooks"]
    C --> D["Gadget, side effect, DoS, type confusion"]
    B -->|"Yes"| E["Bounded data parser"]
    E --> F["DTO with fixed fields and types"]
    F --> G["Validate semantics and authorization"]
    G --> H["Service layer performs permitted action"]
    A --> I["Byte, depth, and time limits"]
    I --> E
```

Less-trusted sources include:

- HTTP bodies, cookies, query parameters, mobile/web clients, and webhooks.
- Queue messages sent by another service or another tenant.
- Session state stored client-side and later restored.
- File archives, documents, backups, or shared caches.
- Database data previously created by users (**second-order deserialization**).
- Messages from plugins, extensions, integrated systems, and LLM outputs.
- An "object snapshot" from a legacy system, even if the transport is encrypted.

**The trust point to determine is who can control the bytes at the time the parser consumes them**, not whether the bytes reside in HTTP, a DB, or a file. Data in internal storage remains untrusted if a user can modify it or if a publisher is compromised.

## 4. Mechanism: Gadget Chains and Hooks During Object Restoration

Some object deserialization libraries can invoke initialization mechanisms or hooks to restore state. For example, across different ecosystems there are:

- Java: `readObject`, `readResolve`, `Externalizable.readExternal`, and object handling by related libraries.
- Python: pickle opcodes and callable/object restoration mechanisms.
- PHP: magic methods such as `__wakeup` or `__unserialize` on the restored class.
- .NET legacy serializers: graph/callback restoration depending on the API and involved classes.

A **gadget** is an existing component or class in the environment that has behavior useful for an unintended chain of effects when constructed or invoked in a way not designed for adversarial input. A **gadget chain** is a combination of objects and processing steps that leads to an unauthorized side effect. The payload does not need to carry executable code directly if the runtime already has suitable classes and hooks.

```text
Untrusted serialized bytes
     |
     v
Deserializer reads type/graph
     |
     v
Restores several objects
     |
     v
Callback, converter, or method is triggered
     |
     v
Unintended side effects may occur
```

**Risk depends on the environment:** the same payload may be rejected in another version, or produce no impact if a required class or feature is absent. Conversely, failing to reproduce an issue on a dev machine **does not prove** that a general-purpose object deserialization API is safe.

### Potential Consequences

| Consequence Group | Impact Examples | Related Conditions |
| --- | --- | --- |
| Unintended behavior execution | Hook/converter/gadget performs privileged operations | Serializer allows restoring dangerous classes with suitable dependencies |
| File/network impact | Side effects from initialization or object processing logic | Filesystem/network permissions of the process |
| Type confusion | Data creates a type different from the service contract | Unrestricted type metadata/converters |
| Business manipulation | Restoring privileged fields or internal state | Direct mapping and missing validation/authorization |
| Resource exhaustion | Extremely deep graph, large collections, references, or expensive parser | Missing quotas on bytes, depth, objects, CPU |
| Information disclosure | Errors, logs, or output containing class names, paths, or secrets | Exception handling, viewers, and log permissions |

**Not every case of deserialization injection leads to RCE.** The core issue is crossing the data/syntax/behavior boundary; consequences must be evaluated according to the parser, library, domain model, and process privileges.

## 5. Anti-Pattern: Accepting Arbitrary Serialized Objects from the Client

### 5.1. Java Native Serialization

```java
import java.io.InputStream;
import java.io.ObjectInputStream;

public final class UnsafeExample {
    public static Object fromRequest(InputStream body)
            throws Exception {
        // UNSAFE with untrusted bytes.
        try (ObjectInputStream in = new ObjectInputStream(body)) {
            return in.readObject();
        }
    }
}
```

`readObject` does not merely parse a key/value table. It restores an object graph according to the Java serialization protocol, capable of instantiating classes and processing hooks of classes present in the runtime.

**Do not expose this API over HTTP or a public queue just because the server has "authenticated the user."** Being permitted to call an endpoint does not mean a user is permitted to choose the objects the server will restore.

### 5.2. Python Pickle

```python
import pickle

def unsafe_parse_request(raw_body: bytes):
    # UNSAFE if raw_body comes from an untrusted user/queue.
    return pickle.loads(raw_body)
```

Python `pickle` **is not a safe data interchange format for untrusted sources**. Unpickling can execute unintended behavior per the protocol; do not solve this by "trying to parse first and validating the object afterward."

### 5.3. PHP Unserialize

```php
<?php
// UNSAFE with a payload from a request.
$state = unserialize($_POST["state"]);
```

The risk also depends on loadable classes, magic methods, and application/dependency code. For client-submitted data, switch to an explicit data schema instead of accepting arbitrary object state.

### 5.4. .NET Legacy BinaryFormatter

```csharp
// Do not use BinaryFormatter.Deserialize for untrusted data.
// This is a legacy object-native format with design risks;
// full payloads or invocation examples are omitted to avoid encouraging its use.
```

`BinaryFormatter` has been marked obsolete and restricted or removed in modern .NET versions. **Do not try to "re-enable" it to process request input**; migrate to a serializer with fixed types and schemas. When upgrading .NET, verify the exact compatibility changes of the deployed version.

## 6. Safe Design: Accept a DTO with a Fixed Schema

The most important design point is that **the client must not send runtime type names or arbitrary-privilege object graphs**. Instead, only allow a minimal schema for the business action.

For example, an invoice creation endpoint accepts:

```json
{
  "customerId": "cus_42",
  "amountCents": 150000
}
```

The service itself should decide:

- To use **CreateInvoiceRequest** or an equivalent data structure, not a class name from the payload.
- Which fields are allowed to appear and their data types.
- Which values require format/range checks.
- Whether the user/tenant has permission to create an invoice for that customer.
- Whether the amount can be supplied by the client or must be calculated server-side from the order/price catalog.
- Which constructors or business side effects run only **after** validation and authorization succeed.

### Mass Assignment Anti-Pattern

```json
{
  "customerId": "cus_42",
  "amountCents": 150000,
  "status": "PAID",
  "isAdmin": true,
  "tenantId": "other_tenant"
}
```

The data above is **valid JSON**. A basic JSON parser can parse it without code execution. However, if the application binds every field into an internal entity and saves it, the caller can influence `status`, `isAdmin`, or `tenantId`. This is commonly called **mass assignment / over-posting**, which relates to the deserialization boundary but differs from gadget-based object injection.

**Rule:** do not bind requests directly into database entities or privileged objects; use a request DTO containing only permitted fields, then map it to the domain model in the service after permission checks.

## 7. Java and Jackson: Reading JSON into an Explicit DTO

The Java example below uses Jackson `JsonNode`, then manually constructs a DTO using only allowed fields. This makes it easy to see **what is data and what types/fields are controlled by the server**.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateInvoiceRequest(
    String customerId,
    long amountCents
) {}

public final class InvoiceRequestDecoder {
    private static final ObjectMapper MAPPER =
        createStrictMapper();

    private static ObjectMapper createStrictMapper() {
        JsonFactory factory = new JsonFactory();
        factory.enable(
            JsonParser.Feature.STRICT_DUPLICATE_DETECTION
        );
        return new ObjectMapper(factory).enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
    }

    public static CreateInvoiceRequest parse(byte[] body)
            throws Exception {
        if (body == null || body.length == 0 ||
            body.length > 16_384) {
            throw new IllegalArgumentException("INVALID_BODY_SIZE");
        }

        JsonNode root = MAPPER.readTree(body);
        if (root == null || !root.isObject() ||
            root.size() != 2) {
            throw new IllegalArgumentException("INVALID_SCHEMA");
        }

        JsonNode id = root.get("customerId");
        JsonNode amount = root.get("amountCents");

        if (id == null || !id.isTextual() ||
            !id.textValue().matches("cus_[A-Za-z0-9_-]{1,48}") ||
            amount == null || !amount.isIntegralNumber() ||
            !amount.canConvertToLong() ||
            amount.longValue() < 1 ||
            amount.longValue() > 1_000_000_000L) {
            throw new IllegalArgumentException("INVALID_FIELDS");
        }

        return new CreateInvoiceRequest(
            id.textValue(),
            amount.longValue()
        );
    }
}
```

### Analysis

1. Checks the body size before parsing.
2. The parser only builds a **JSON tree**; it does not accept `@class` or class names to automatically restore runtime objects.
3. `root.size() == 2` and checking both field names reject out-of-contract fields in this example; if the client sends two different names, the `get(...)` checks will reject them.
4. `isIntegralNumber` and `canConvertToLong` avoid ambiguous type coercion for the monetary amount.
5. `CreateInvoiceRequest` has only two fields; there is no place for the client to set `isAdmin` or `status=PAID`.
6. Enables **duplicate keys** and **trailing tokens** checks in the parser so two components do not interpret the same JSON payload differently.
7. **Authorization and price calculation** must take place in the service layer. A structurally valid DTO does not prove the customer is authorized to create an invoice or supplied an accurate monetary amount.

### A Limitation to Note: Duplicate Keys

Some JSON parsers may accept objects with **duplicate field names**, and how the first/last value is chosen can differ between the gateway, validator, and service. The example enables `STRICT_DUPLICATE_DETECTION` and `FAIL_ON_TRAILING_TOKENS`; test against the exact parser version deployed.

Depending on the Jackson version, another API might use `StreamReadFeature.STRICT_DUPLICATE_DETECTION`. Do not treat the illustrative code as a strict parser for **all resource limits**: depth, string length, and node count limits must be added according to the specific Jackson API deployed. In a real Java file, `CreateInvoiceRequest` and `InvoiceRequestDecoder` are placed in the same package; the snippet leaves the record package-private so both can reside in a single example file.

## 8. Java: Polymorphic Deserialization and Type Metadata

Some APIs need to accept **multiple variants of an object**, such as an export request in PDF or CSV format. A risky design lets the client send a **runtime class name** and has the deserializer look up the class via reflection/classpath.

An example of metadata that should not be accepted as authority to decide a class:

```json
{
  "@class": "some.runtime.TypeName",
  "payload": {"option": "value"}
}
```

This is merely an example illustrating type metadata structure, **not an exploit payload**. Fields like `@class` are only dangerous under specific type-binding mechanisms; JSON containing the string `@class` does not execute code on its own.

### Jackson and Default Typing

With Jackson, broad polymorphic configurations such as **default typing** must not be arbitrarily enabled for untrusted input. When using type validation mechanisms, control **the exact set of permitted subtypes** and prevent the payload from selecting a class outside the business model. A `PolymorphicTypeValidator` using a broad package-based allowlist can still include dangerous classes depending on dependency versions; review its scope carefully.

**A more verifiable design:** use an application-approved **discriminator enum** and map it to fixed behavior/services.

```java
public enum ExportFormat {
    PDF,
    CSV;

    public static ExportFormat parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing format");
        }
        return switch (raw) {
            case "pdf" -> PDF;
            case "csv" -> CSV;
            default -> throw new IllegalArgumentException(
                "Unsupported export format"
            );
        };
    }
}
```

The caller is allowed to choose `pdf` or `csv`, not a class name. The server selects the deployed encoder, checks permission to view the data, and limits the output size.

### When a Polymorphic DTO Is Truly Needed

If using `@JsonTypeInfo` and `@JsonSubTypes` or an equivalent mechanism, be sure to:

- Use a **business** type discriminator, not arbitrary class names.
- Register only subtypes defined by the application and required by the contract.
- Set depth/object count/size limits and check for unknown properties.
- Never let custom converters invoke scripts/templates/URLs/files specified by the payload.
- Test version compatibility and regressions when adding dependencies or subtypes.
- Separate external DTOs from internal entities that have privileged behaviors/properties.

## 9. Java Native Serialization: ObjectInputFilter Is Only a Secondary Measure

When a legacy system **cannot immediately remove** `ObjectInputStream`, Java provides **ObjectInputFilter** to restrict classes and resources during certain deserialization processes. It can help reduce the surface area, but **it does not make native serialization an appropriate choice for untrusted payloads**.

An illustrative example **for an authenticated internal legacy channel only**, with an application-controlled snapshot type:

```java
import java.io.InputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyObjectDecoder {
    public static LegacySnapshot readInternal(InputStream bytes)
            throws Exception {
        // Do not call this function with an HTTP body or untrusted queue.
        try (ObjectInputStream in = new ObjectInputStream(bytes)) {
            ObjectInputFilter filter = info -> {
                if (info.depth() > 8 ||
                    info.references() > 128 ||
                    info.streamBytes() > 65_536) {
                    return ObjectInputFilter.Status.REJECTED;
                }

                Class<?> type = info.serialClass();
                if (type == null) {
                    return ObjectInputFilter.Status.UNDECIDED;
                }
                if (type == LegacySnapshot.class ||
                    type == String.class) {
                    return ObjectInputFilter.Status.ALLOWED;
                }
                return ObjectInputFilter.Status.REJECTED;
            };

            in.setObjectInputFilter(filter);

            Object value = in.readObject();
            if (!(value instanceof LegacySnapshot)) {
                throw new IllegalArgumentException(
                    "Unexpected serialized type"
                );
            }
            return (LegacySnapshot) value;
        }
    }
}
```

`LegacySnapshot` is an **illustrative application-defined type** with a restricted structure; the example must be adapted to the real class. A real Java serialization stream may contain primitive types, arrays, collections, or references that the filter above rejects. **That is intentional fail-closed behavior**, not a reason to open up all of `java.base.*`.

### Limitations of ObjectInputFilter

- A filter **does not make an allowlisted class harmless** if that class itself has a deserialization hook that produces side effects.
- A filter does not inspect every byte or every object in the same way; understand the runtime's callback, string, reference, and array cases.
- Depth/references/stream-byte limits are **secondary defenses**, not replacements for HTTP message limits, CPU deadlines, or isolation.
- A global filter and a per-stream filter may have combination rules depending on JDK/config; test actual behavior.
- An overly broad package-based allowlist can bring new gadgets into scope when dependencies change.
- If the source is **truly untrusted**, prefer **migrating to JSON/Protocol Buffers/CBOR with an appropriate fixed schema** rather than keeping a native object stream.

**Architectural decision:** do not develop new features using native Java object deserialization directly from requests. Filters support migration and defense in depth, not a universal form of "parameterized deserialization."

## 10. Python: Avoid Pickle, Prefer JSON and Schemas

### 10.1. Do Not Deserialize Pickle from External Sources

`pickle` data should only be used in environments with **high trust in both the byte producer and the storage path**. A user token does not become safe just because it is base64-encoded or stored in a received cookie.

```python
# UNSAFE if raw comes from an untrusted request/queue:
# value = pickle.loads(raw)

# Right direction: receive JSON and construct schema-validated domain data.
```

### 10.2. Strict Python JSON Decoder Example for a DTO

```python
import json
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class ReportRequest:
    report_id: str
    output_format: str

def unique_object_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("DUPLICATE_JSON_KEY")
        obj[key] = value
    return obj

def reject_non_json_constant(value):
    # Block NaN/Infinity values that are not part of standard JSON.
    raise ValueError("INVALID_JSON_CONSTANT")

def parse_report_request(raw: bytes) -> ReportRequest:
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= 8192):
        raise ValueError("INVALID_REQUEST_SIZE")

    value = json.loads(
        raw,
        object_pairs_hook=unique_object_pairs,
        parse_constant=reject_non_json_constant,
    )

    if not isinstance(value, dict) or set(value) != {
        "reportId", "format"
    }:
        raise ValueError("INVALID_REPORT_SCHEMA")

    report_id = value["reportId"]
    output_format = value["format"]

    if not isinstance(report_id, str) or not re.fullmatch(
        r"rpt_[A-Za-z0-9_-]{1,48}", report_id
    ):
        raise ValueError("INVALID_REPORT_ID")

    if output_format not in ("pdf", "csv"):
        raise ValueError("INVALID_FORMAT")

    return ReportRequest(report_id, output_format)
```

This function:

- Does not use `pickle.loads` or restore a Python class specified by the payload.
- Rejects JSON objects with duplicate keys.
- Rejects `NaN`/`Infinity`, which are non-standard JSON constants that some Python JSON decoders accept by default.
- Uses a fixed dataclass to store the two validated fields.
- Provides no API for the caller to send a `typeName` or runtime constructor configuration.

**Note:** this is an example of a narrow contract, not a parser hardened against all DoS vectors. Very deep data or large object counts still require bounded parsers or quotas when processing beyond small JSON. If `reportId` is a real business ID, format and authorization must adhere to the database/service; illustrative ASCII logic does not replace permission checks.

### 10.3. Do Not Use Pickle Just Because Data Is Signed

A payload signed with HMAC can help verify **integrity and origin**, but it does not change pickle's dangerous semantics. If a service leaks its signing key, an endpoint signs arbitrary data, or data comes from a publisher not authorized to choose runtime objects, the risk remains.

**A signature is not a gadget chain filter.** For multi-source input, a fixed schema is easier to verify than building a permission boundary relying solely on signatures over serialized objects.

## 11. Node.js: JSON.parse Is Not Code Execution, but Merging Can Be Dangerous

### 11.1. Distinguish the Parser from Post-Parse Behavior

In JavaScript/Node.js, `JSON.parse(raw)` creates objects/arrays and primitive values according to JSON syntax. It **does not execute text like `eval`**. However, subsequent code can handle untrusted structures dangerously:

```js
// AVOID: copying all client fields into a privileged configuration object.
const requestBody = JSON.parse(rawBody);
Object.assign(internalConfig, requestBody);
```

The consequence can be **mass assignment**, altering `role`, `isAdmin`, or `approved`. With certain unsafe merge/setter/deep-merge patterns, special keys like `__proto__`, `constructor`, and `prototype` also relate to **prototype pollution**, depending on how the library applies the data. **`JSON.parse` alone does not cause prototype pollution by default**.

### 11.2. Fix Accepted Fields

```js
const FORMATS = new Set(["pdf", "csv"]);

function parseReportRequest(rawBody) {
  if (typeof rawBody !== "string" ||
      rawBody.length === 0 ||
      rawBody.length > 8192) {
    throw new Error("INVALID_BODY_SIZE");
  }

  const value = JSON.parse(rawBody);

  if (value === null || Array.isArray(value) ||
      typeof value !== "object") {
    throw new Error("INVALID_SCHEMA");
  }

  const keys = Object.keys(value);
  if (keys.length !== 2 ||
      !Object.hasOwn(value, "reportId") ||
      !Object.hasOwn(value, "format")) {
    throw new Error("INVALID_FIELDS");
  }

  const { reportId, format } = value;
  if (typeof reportId !== "string" ||
      !/^rpt_[A-Za-z0-9_-]{1,48}$/.test(reportId) ||
      typeof format !== "string" ||
      !FORMATS.has(format)) {
    throw new Error("INVALID_VALUES");
  }

  return Object.freeze({ reportId, format });
}
```

Characteristics:

- Does not use the payload as a **class name** or prototype constructor.
- Does not spread `...value` into a business object with privileged fields.
- Only creates a new object with **the two fields enumerated by code**.
- `Object.hasOwn` checks direct fields without relying on the prototype chain.
- Does not accept `isAdmin`, `tenantId`, or `type` as control commands.

### 11.3. Remaining Limitations

- The code above does not yet reject **duplicate keys** in JSON text because `JSON.parse` by default accepts the structure and chooses a value per parser semantics; if multiple components interpret differently, ensure a strict JSON contract at the gateway/parser or use a library supporting duplicate checks.
- Checking `rawBody.length` limits UTF-16 code units; the HTTP server should limit **input bytes** before parsing.
- Very deep JSON parsing or repeated requests still require resource quotas and concurrency limits.
- `Object.freeze` only freezes the surface of this object; it **does not check permissions** or sanitize data for SQL/HTML/URLs.
- If a subsequent callback uses `reportId` in a file path, file ID mapping/authorization must still be used rather than opening a raw path.

## 12. .NET: Do Not Use BinaryFormatter for Low-Trust Input

In .NET, legacy binary APIs can support object serialization that is overly powerful for client data. `BinaryFormatter` is a classic example that must be removed from untrusted trust boundaries; in modern .NET this API is marked obsolete and has support changes depending on runtime version.

A suitable alternative for JSON DTOs is `System.Text.Json` with a **concrete target type**. The example below targets .NET environments supporting `JsonUnmappedMemberHandling`:

```csharp
using System;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ReportRequest(
    string ReportId,
    string Format
);

public static class ReportJsonDecoder
{
    public static ReportRequest Parse(ReadOnlySpan<byte> raw)
    {
        if (raw.Length is < 1 or > 8192)
            throw new ArgumentException("INVALID_BODY_SIZE");

        var options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = false,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow,
            MaxDepth = 32
        };

        ReportRequest value =
            JsonSerializer.Deserialize<ReportRequest>(raw, options)
            ?? throw new ArgumentException("INVALID_BODY");

        if (value.ReportId is null ||
            !System.Text.RegularExpressions.Regex.IsMatch(
                value.ReportId, @"\Arpt_[A-Za-z0-9_-]{1,48}\z"
            ) ||
            value.Format is not ("pdf" or "csv"))
        {
            throw new ArgumentException("INVALID_FIELDS");
        }

        return value;
    }
}
```

**Limitations and Conditions:**

- `ReportRequest` is a **fixed type chosen by the server**, not a type name sent by the client.
- `UnmappedMemberHandling.Disallow` is a feature of .NET versions that support it (such as .NET 8+); verify the dependency/runtime.
- `MaxDepth` limits nesting during parser processing, not replacing byte/concurrency quotas.
- Depending on the DTO type, nullability and constructor behavior must be tested; C# nullable annotations **do not automatically guarantee** runtime JSON validation.
- Review duplicate property names, number handling, enum converters, and polymorphic configuration on the actual serializer.
- If using Newtonsoft.Json, avoid broad settings that let the payload choose types such as `TypeNameHandling.Auto`/`All` for untrusted data; only accept defined and verified subtypes when needed.

**Do not re-enable BinaryFormatter in production** just to read legacy session data; establish an isolated migration path, authenticate source/format, and remove legacy formats from public interfaces.

## 13. YAML, XML, and PHP: Structural Parsers Are Not the Same as Object Construction

### 13.1. YAML and Custom Tags

YAML can represent richer data than JSON, and some loaders support **tags/constructors** that build runtime objects. When accepting YAML from users, prefer a **safe loader** that creates only restricted data types, combined with schema validation and quotas.

Python example:

```python
import yaml

def read_simple_config(raw: str) -> dict:
    if not isinstance(raw, str) or len(raw) > 8192:
        raise ValueError("INVALID_CONFIG_SIZE")

    config = yaml.safe_load(raw)

    if not isinstance(config, dict) or set(config) != {
        "theme", "density"
    }:
        raise ValueError("INVALID_CONFIG_SCHEMA")

    if config["theme"] not in ("light", "dark") or (
        config["density"] not in ("compact", "comfortable")
    ):
        raise ValueError("INVALID_CONFIG_VALUES")

    return {
        "theme": config["theme"],
        "density": config["density"],
    }
```

`yaml.safe_load` is not a reason to ignore YAML **aliases, nesting, duplicate keys, non-string map keys**, or resource constraints. Depending on parser/version, configurations blocking aliases/size/depth may differ; test on the exact loader in use. Do not use a loader capable of invoking arbitrary Python constructors on external data.

### 13.2. XML: XXE and Object Binding Are Two Sides

An XML parser may allow loading DTD/external entities (**XXE**) before the object binder creates a domain object. Conversely, blocking XXE does not automatically make object binding safe if the binder lets the payload decide classes or map privileged fields.

```text
Untrusted XML
   -> XML parser: DTD / external entity policy
   -> XML-to-object binder: type / field allowlist
   -> DTO validation
   -> authorization / business action
```

**Both the XML parser and the binder/serializer** must be configured, especially with SOAP/JAXB, XML-to-object libraries, or frameworks that parse implicitly. If polymorphism is not needed, do not let the XML document decide runtime subtypes.

### 13.3. PHP Unserialize and allowed_classes

PHP supports the `allowed_classes` option for `unserialize` to restrict object instantiation in certain cases. However, **`allowed_classes => false` does not turn user-supplied serialized data into a recommended interchange format**, nor does it replace size limits, array/graph handling, or business logic controls.

For typical APIs, use `json_decode` (along with error checks, schema, and field allowlists) instead of `unserialize` for requests. Magic methods and class autoloading in the ecosystem still need to be reviewed when handling legacy serialized state.

## 14. Does "Signed/Encrypted Data" Make Deserialization Safe?

Digital signatures or HMACs help detect **tampering** and verify data origin according to the key model. Encryption protects **confidentiality** (and integrity if an AEAD mode is used properly), but it does not restrict the runtime types or hooks supported by the deserializer.

### Cases to Distinguish

| Mechanism | Can Protect | Does Not Protect By Itself |
| --- | --- | --- |
| HMAC on payload | Integrity/authenticity between key holders | Gadget hooks, constructor side effects, schema/authorization |
| Digital signature | Verifies the signer and unmodified data | Whether the signer has authority to choose arbitrary objects |
| Standard encryption | Contents from parties without the key | Decrypted contents may still be untrusted |
| AEAD | Confidentiality and integrity when used properly | Parsing into objects with powerful semantics |
| Base64 | Represents binary as text | Provides neither confidentiality nor authentication |
| TLS | Protects transport channel | Whether an authenticated peer may specify arbitrary runtime types |
| JSON schema | Restricts types/fields/shape at the boundary | Does not verify resource ownership by itself |
| ObjectInputFilter | Limits certain types/depth/refs | Does not prove all allowed classes are safe |

**A signed payload is not synonymous with "trusted code."** If an endpoint signs client-created data, or a signing service is abused, an attacker can still obtain a serialized payload with a valid signature. The way to avoid this design risk is not to use object deserialization capable of executing unintended behavior at this boundary.

## 15. How Does Deserialization Injection Differ from Related Issues?

| Topic | Boundary | Core Defense |
| --- | --- | --- |
| Deserialization injection | Bytes choose type/object graph/hook or behavior | Do not deserialize arbitrary objects; fixed DTO/schema |
| Mass assignment | JSON/DTO fields affect entity/privileged state | Request DTO with only allowed fields, explicit mapping |
| Prototype pollution | Object keys misapplied to prototype/shared objects | Safe merge, key allowlist, do not trust external object graphs |
| XXE | XML parser reads external DTD/entities | Disallow external resolution/DTD, harden XML parser |
| SQL/NoSQL injection | Input becomes query syntax | Parameterized queries, typed query builders |
| Template injection | Input becomes template/expression source | Trusted templates, context-appropriate data binding |
| Path traversal | Input becomes out-of-scope filesystem path | File ID mapping, canonicalization, no-follow/authorization |
| ReDoS | Regex pattern/input causes backtracking/resource exhaustion | Safe patterns, input limits, timeouts/non-backtracking |
| Resource-exhaustion deserialization | Input/graph too large/deep or complex | Byte/depth/object/time/concurrency quotas |

These issues **can occur sequentially**: valid JSON parse -> mass assignment sets client-chosen `filePath` -> file open outside root. Fixing the JSON parser does not replace file controls. Or XML has XXE before the binder processes types. Reviews must follow **data flow to the final sink**, not just library names.

## 16. Quotas: Type-Safe Deserialization Can Still Be DoS'd

Even a JSON/YAML parser that creates only pure data types can experience heavy pressure from extremely long inputs, deep nesting, large arrays/maps, or excessive parse counts.

### Types of Quotas to Consider

| Budget | Why Needed? | How to Apply |
| --- | --- | --- |
| Request bytes | Block oversized payloads before parsing | HTTP body/upload limits, stream quotas |
| Nesting depth | Reduce stack/heap usage from deeply nested data | Parser depth limits, schema constraints |
| Object/array element count | Prevent overly wide graphs | Limit key/item counts per DTO |
| String length | Avoid abnormally long fields | Schema maxLength and UTF-8 byte limits |
| Numeric range | Prevent overflow or miscalculation | Check integer bounds, decimal precision |
| Reference/alias count | Protect object/YAML graphs with references | Parser-specific graph limits |
| CPU/wall time | Prevent parsers/validators from tying up workers too long | Deadlines, cancellation, isolation |
| Concurrent parses | Prevent exhausting worker/connection pools | Rate limits, queue bounds, backpressure |
| Decompressed size | Small compressed inputs can expand significantly | Limit **after decompression**, not only compressed bytes |
| Logging/error size | Avoid leaks/DoS via error responses | Generic errors, bounded structured logs |

Do not assume **`maxDepth`** by itself solves **breadth** or object count. A completely flat array with millions of elements can still exhaust RAM. Do not let the parser read the entire body without limits only to check `body.length` afterward.

### Reasonable Defense Order

```text
HTTP/transport byte quota
  -> decompression limit (if applicable)
  -> parser configured with depth/size limits
  -> DTO/schema validation
  -> business value limits + authorization
  -> downstream operations with dedicated timeouts/quotas
```

If using background workers to parse, ensure an HTTP request timeout **does not leave the worker continuing to consume CPU/RAM**. When a format or library carries high risk, consider a separate process/container without overly broad file/network permissions.

## 17. Testing: Verify Data Cannot Select Privileged Classes or Fields

A good test must assert against **the actual production parse path**, rather than creating a separate safe JSON parser in tests and concluding the service is safe while the real endpoint still uses a native serializer.

### 17.1. Testing Matrix

| Test Case | Input/Condition | Expected Outcome |
| --- | --- | --- |
| Valid DTO | JSON with exact two fields | Parses and validates successfully |
| Unknown field | Add `isAdmin` or `status` | Rejected or ignored per policy, no privileged state change |
| Runtime type hint | Add `@class`/`$type` or assembly name | Not used to select a class |
| Type mismatch | `amountCents` is string/object | Rejected by schema |
| Integer overflow | Number exceeds type/business domain range | Rejected |
| Invalid null | Required field equals `null` | Rejected |
| Missing field | Missing `customerId` | Rejected |
| Duplicate keys | Two values for the same field name | Rejected if contract requires unique keys |
| Extra nested object | Deep object instead of string | Blocked by schema/parser |
| Overly wide array | Many elements exceeding quota | Bounded, no RAM exhaustion |
| Overly long string | Field exceeds limit | Rejected before side effects |
| Nonstandard constant | `NaN` / `Infinity` in corresponding JSON decoder | Rejected |
| Send serialized Java object | Native bytes on JSON endpoint | Never reaches `ObjectInputStream` |
| Send pickle-like bytes | Non-JSON binary input | Never calls `pickle.loads` |
| YAML custom object tag | Tag attempting to build Python/runtime object | Rejected by safe loader |
| Deep YAML aliases | Reference/alias graph exceeding quota | Rejected per parser limits |
| Unknown polymorphic subtype | Discriminator outside enum | Does not instantiate a new class |
| Allowed subtype | Valid `pdf`/`csv` | Selects verified trusted handler |
| Gadget side effect | Safe test fixture with instrumented hook | Never invoked from external input |
| System with legacy serializer | Missing or wrong provider/filter | Fails closed, no fallback |
| Very deep object graph | Input near/exceeding depth limit | Blocked and resources reclaimed |
| Compression expansion | Compressed input expands beyond quota | Limited after decompression |
| Cross-tenant | Customer/report ID belonging to tenant B | Rejected by authorization |
| Second-order | Previously stored blob re-read by background job | Uses same safe policy/DTO |
| Library upgrade | Changing Jackson/.NET/YAML/runtime | Run regression for type binding/converters |
| Logging | Parse error containing raw class/path | Does not leak secrets or stack traces |
| High concurrency | Many concurrent parses | Bounded workers and memory budget |

### 17.2. Java Unit Tests for JSON DTO

JUnit 5 example based on `InvoiceRequestDecoder` from section 7:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class InvoiceRequestDecoderTest {
    private byte[] bytes(String json) {
        return json.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsMinimalDto() throws Exception {
        var dto = InvoiceRequestDecoder.parse(bytes(
            "{\"customerId\":\"cus_42\",\"amountCents\":150000}"
        ));

        assertEquals("cus_42", dto.customerId());
        assertEquals(150000L, dto.amountCents());
    }

    @Test
    void rejectsPrivilegedField() {
        assertThrows(IllegalArgumentException.class, () ->
            InvoiceRequestDecoder.parse(bytes(
                "{\"customerId\":\"cus_42\"," +
                "\"amountCents\":150000,\"isAdmin\":true}"
            ))
        );
    }

    @Test
    void rejectsTypeMismatch() {
        assertThrows(IllegalArgumentException.class, () ->
            InvoiceRequestDecoder.parse(bytes(
                "{\"customerId\":\"cus_42\"," +
                "\"amountCents\":\"150000\"}"
            ))
        );
    }
}
```

**Note:** the example code still needs duplicate-key testing according to the deployed Jackson configuration, and exceptions may depend on parser configuration. In production, tests must connect to the real request handling path and verify no side effects occur when a DTO is rejected.

### 17.3. Pytest for Schema-Validated JSON Parser

```python
import json
import pytest

def test_valid_report_request():
    result = parse_report_request(
        b'{"reportId":"rpt_42","format":"pdf"}'
    )
    assert result.report_id == "rpt_42"
    assert result.output_format == "pdf"

def test_duplicate_keys_rejected():
    raw = b'{"reportId":"rpt_1","format":"pdf","format":"csv"}'
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        parse_report_request(raw)

def test_unknown_field_rejected():
    raw = b'{"reportId":"rpt_1","format":"pdf","isAdmin":true}'
    with pytest.raises(ValueError, match="INVALID_REPORT_SCHEMA"):
        parse_report_request(raw)

def test_non_json_constant_rejected():
    raw = b'{"reportId":"rpt_1","format":NaN}'
    with pytest.raises(ValueError, match="INVALID_JSON_CONSTANT"):
        parse_report_request(raw)
```

The examples test **schema and parser behavior**; there is no need to run a real object gadget. For legacy systems, a **harmless fixture class** that only increments a counter in a hook can be used (if appropriate) to confirm the endpoint **does not** enter an unintended object deserializer. What needs to be proven is **the absence of object restoration steps capable of producing side effects**, not the ability to execute a harmful payload.

### 17.4. Integration Tests for the Full Data Path

- Real HTTP/queue routes must invoke the proper DTO parser, with no fallback to native deserialization.
- Cache/session parsers reading client-writable data must follow the same rules.
- If YAML/XML file uploads exist, verify secondary processors do not instantiate runtime objects or read external resources.
- If polymorphic DTOs exist, test out-of-allowlist discriminators and abnormal converters.
- If message signing is used, test whether the source/publisher is permitted to emit that message type.
- If a record is stored and later re-parsed by a background job, test that exact **second-order data flow**.
- Verify errors/logs do not expose classpaths, stack traces, credentials, or raw serialized bytes.
- Measure parser memory/time under quotas and mark skipped/inconclusive tests accurately.

## 18. Process for Reviewing and Migrating Away from Dangerous Serializers

### Step 1 — Inventory Deserialization Paths

Find callsites that may process serialized data from requests/queues/databases/files/caches:

```text
Java: ObjectInputStream.readObject, unsafe polymorphic typing
Python: pickle.loads, unsafe YAML loaders
PHP: unserialize
.NET: BinaryFormatter, broad runtime type binding
JavaScript: eval or custom revive/merge after JSON.parse
Framework: XML/YAML/JSON mappers, converters, serializers
```

Do not conclude a vulnerability from an API name alone: examine **byte source, trust boundary, options, and the classes constructed by the parser**. For instance, an ordinary `JSON.parse` does not share the same gadget capabilities as `pickle.loads`.

### Step 2 — Mark Sources and Privileges

For each flow, record:

- Who produces the bytes? Could it be a user/tenant or upstream partner?
- Where are the bytes stored? Who has permission to modify/overwrite them?
- Which component reads them? What file/network permissions does it have?
- Does deserialization occur before or after authentication, authorization, and schema validation?
- Are there custom type resolvers, converters, hooks, or framework callbacks?

### Step 3 — Choose Replacements by Need

| Need | Replacement Direction |
| --- | --- |
| HTTP request/response | Explicit JSON DTO/schema |
| High-throughput RPC/messages | Protocol Buffers/Avro/CBOR with schemas and limits |
| Session state | Opaque server session ID; server stores trusted state with TTL |
| Cache | Typed cache DTO or primitive values; restrict who can write |
| Config | JSON/YAML safe loader + schema/allowlist |
| Legacy object snapshot | Isolated migration job, verified input, converted to new data format |

### Step 4 — Phased Rollout

1. Create the new DTO parser with byte/depth limits and schema validation.
2. Switch consumers to prefer reading the new format; test feature parity.
3. If legacy data must be read, run an **isolated, low-privilege** conversion job accepting only verified sources, with class/resource filters and auditing; avoid exposing the converter as a public API.
4. Gradually migrate producers to the new format and verify versioning/rollout.
5. Remove the native deserialization fallback path at the request boundary.
6. Remove dangerous dependencies/polymorphic configurations once no longer needed.
7. Verify data rollback/migration and test after runtime upgrades.

**Note:** if an endpoint accepts both JSON and serialized objects "for compatibility," attackers will typically target the weaker path. Do not treat dual support as an equivalent security posture if one branch still restores arbitrary objects.

## 19. Common Misconceptions

- **"Deserializing first and validating afterward is safe."** A hook or constructor with side effects can run **before** validation.
- **"JSON is code execution."** Ordinary JSON parsers do not execute code; risk depends on mappers, converters, and code consuming the result.
- **"JSON cannot cause security issues."** Mass assignment, type confusion, prototype pollution during merge, and DoS can still occur.
- **"Data in the DB is trusted."** If a user ever had permission to modify the bytes, when a worker reads them back they remain a low-trust source.
- **"Adding a class allowlist is enough."** Allowed classes can still have dangerous hooks/behaviors; broad allowlists shift when dependencies change.
- **"ObjectInputFilter guarantees Java native deserialization is safe."** It is only a secondary measure with clear limitations.
- **"Base64-encoded pickle is harmless."** Base64 does not alter pickle semantics.
- **"A signed token can hold any serialized object."** Signatures authenticate origin/integrity; they do not inspect gadget semantics.
- **"TLS protects the bytes, so no schema is needed."** An authenticated peer still must not decide arbitrary runtime types.
- **"No code in the payload means no RCE."** Gadget chains leverage behavior already present in the runtime.
- **"Blocking a few class names in strings is enough."** Binder/type-resolver mechanisms are more complex than string blacklists.
- **"Disabling reflection in one place protects all converters."** Frameworks and custom hooks may instantiate objects through other paths.
- **"Unknown fields should be silently copied to the domain model."** This causes over-posting and state manipulation.
- **"A typed DTO means authorization is done."** A DTO only verifies structurally valid data; authorization is a separate boundary.
- **"Byte limits stop all deserialization DoS."** Nesting, references, breadth, CPU, and request volume still matter.
- **"Not reproducing RCE in dev means the patch is complete."** Different dependencies/runtimes may have different gadgets/behaviors.
- **"Safe YAML loading means no quotas are needed."** Aliases, depth, and size can still cause resource exhaustion.
- **"Testing one helper is enough."** Background workers, caches, sessions, and framework wrappers may have separate deserializers.

## 20. Code Review Checklist: Deserialization Injection

1. Are all places deserializing bytes from HTTP, queues, caches, DBs, sessions, files, or plugins inventoried?
2. For untrusted paths, has native object deserialization such as `ObjectInputStream`, `pickle.loads`, `unserialize`, and `BinaryFormatter` been eliminated?
3. Are **fixed DTOs/schemas** chosen instead of client-supplied class names or type metadata?
4. Are necessary type discriminators mapped from a business enum to approved subtypes?
5. Are broad polymorphic typing, dynamic constructors, magic hooks, and input-driven reflection avoided?
6. Are custom converters/deserializers and side effects of instantiable classes controlled?
7. Do request DTOs contain only fields the client is allowed to send, without binding directly into domain/database entities?
8. Are duplicate keys, unknown fields, nulls, type mismatches, numeric overflows, and out-of-range values rejected or explicitly handled?
9. Are bytes limited **before parsing**, along with depth, collection sizes, alias/reference counts, and post-decompression resources?
10. If a legacy serializer remains, does the filter fail closed, restrict classes/graphs/quotas, and have a deprecation plan?
11. Is signed/encrypted input evaluated for **origin and authority to construct the payload**, rather than treated as automatically trusted?
12. Does YAML use a safe loader with tag/alias/size checks, and does XML harden external resolution and type-binding separately?
13. Does JavaScript/Node code avoid spreading/deep-merging raw JSON into privileged state/prototypes?
14. Do .NET/Jackson/Newtonsoft avoid enabling broad type-name binding for external payloads?
15. Are ID, owner/tenant, price, role, path, URL, and status fields checked for authorization/semantics after parsing?
16. Is the same policy enforced across endpoints, background jobs, caches/sessions, and second-order paths?
17. Does the parsing process have minimal file/network privileges and appropriate concurrency/CPU/RAM quotas?
18. Do tests prove unknown types/fields do not trigger hooks/side effects, rather than only checking status codes?
19. After upgrading runtimes, parsers, dependencies, or adding subtypes, are type-binding and resource-limit regression tests re-run?
20. Do errors/logs avoid exposing classpaths, raw bytes, stack traces, and secrets while preserving sufficient audit information?

**Core principle:** **deserialization must only create data according to a contract, never grant the payload authority to choose classes, object graphs, or runtime behavior**. For untrusted sources, prefer data formats and **fixed DTOs/schemas**, enforce type/field/resource limits, separate validation from authorization, and do not restore arbitrary objects. Class filters, signatures, encryption, or quotas are **supplemental defenses**, not replacements for the architectural decision to remove deserializers capable of executing behavior from external input.
