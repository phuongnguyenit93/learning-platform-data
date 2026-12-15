# Gadget Chains: Dangerous Behavior Chains When Deserializing Untrusted Data

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **gadget**, **gadget chain**, **deserialization sink**, **object graph**, and **trigger**; describe why serialized data can cause a program to execute unintended behavior.
2. Distinguish **unsafe deserialization** from parsing JSON into simple data structures, and from other injection types such as SQL, OS command, template, or prompt injection.
3. Analyze trigger points in object lifecycles such as `readObject`/`readResolve`, collection callbacks, Python `pickle` hooks, and PHP magic methods **without crafting exploit payloads**.
4. Understand the roles of **classpath, dependencies, polymorphic type metadata, plugins/autoloading, and process privileges** in forming or amplifying gadget chains.
5. Design solutions that **eliminate native object deserialization from untrusted sources** using schema-driven data, strongly typed DTOs/records, and validation/authorization.
6. Apply supplemental controls such as **Java ObjectInputFilter**, class restrictions, depth/size/reference limits, sandboxing, and network/file restrictions — and understand why they **do not replace** safe design.
7. Distinguish signature/HMAC verification, authenticated data, user permissions, and the safety of an object graph during deserialization.
8. Write a test matrix covering unexpected callbacks, out-of-policy classes/types, oversized inputs, cross-tenant data, library dependencies, and downstream sinks.
9. Review data flows from HTTP, cookies, queues, sessions, caches, files, or databases to deserializers and their system impacts.

## 1. Concept: A "Gadget Chain" Is Not a Built-In Command Inside the Payload

**Serialization** converts data/objects into a storable or transmittable representation. **Deserialization** reconstructs structures/objects from that representation.

In an ideal system, when receiving configuration like:

```json
{
  "theme": "dark",
  "notifications": true
}
```

the application only wants two **values**: the theme name and the notification flag.

However, some **native object deserialization** mechanisms do more than read values. They can:

- Instantiate an instance of a **class** specified or influenced by the stream.
- Reconstruct an **object graph** with interconnected elements referencing each other.
- Invoke **lifecycle hooks/callbacks** defined by classes or the serializer.
- Indirectly trigger behavior via `hashCode`, `equals`, comparators, property accessors, lazy evaluation, or supporting libraries — depending on the runtime/execution path.
- Leverage classes or dependencies already present in the process, even without loading new code over the network.

A **gadget** is an existing piece of behavior in the codebase or a dependency that can be misused in an unintended context. A **gadget chain** is **a sequence of calls/interactions** linking those gadgets together to lead from an entry point to a sensitive side effect.

The issue is not that the stream necessarily contains raw program code; it may contain only **object types and control data**, causing existing code to run along a dangerous path.

**Definition used in this lesson:** A gadget chain is an execution path that can be triggered when untrusted data is interpreted as **object structures/behavior**, chaining gadgets to reach a **sensitive sink**. It depends on the engine, libraries, versions, runtime privileges, and actual configuration; no single chain runs automatically on every application.

## 2. Trust Boundary: Bytes -> Object Graph -> Behavior

```mermaid
flowchart TD
    A["HTTP / cookie / queue / cache / file / DB"] --> B["Bytes/serialized value"]
    B --> C{"What is the deserializer?"}
    C -- "Native object deserialization" --> D["Class resolution + object graph"]
    D --> E["Lifecycle hook / callback / method dispatch"]
    E --> F["Gadget 1 -> gadget 2 -> ..."]
    F --> G["File / process / network / secret / business action"]
    C -- "Data-only schema parser" --> H["Primitive data / typed DTO"]
    H --> I["Schema validation + authz + resource limits"]
    I --> J["Controlled business logic"]
```

Three questions must be verified independently:

1. **Who controls the serialized input?** Client, partner, tenant admin, cache writer, job queue, or only a trusted producer?
2. **What capabilities does the deserializer have?** Does it merely parse strings/numbers/arrays/maps, or can it resolve classes, instantiate objects, and invoke code?
3. **What privileges does the result hold?** Which classpaths, files, networks, credentials, cloud metadata, tenant resources, and internal APIs are within the process's reach?

If a service holds file/network/secret privileges, a gadget chain's impact can be far greater than in an isolated worker. Conversely, lacking a specific dependency may keep **one known chain** from working, yet does not prove all graphs are safe.

## 3. From Entry Point to Sink: Five Links

A straightforward way to analyze it:

```text
Untrusted serialized bytes
  -> deserialization entry point
  -> trigger during object reconstruction
  -> gadget(s) available in classpath/dependencies
  -> privileged/side-effect sink
```

| Component | Description | Conceptual Example |
| --- | --- | --- |
| **Entry point** | API that actually reads serialized bytes | Java `ObjectInputStream.readObject`, Python `pickle.loads` |
| **Control surface** | Portion of data controllable by an attacker | Object types, properties, nested graphs, references |
| **Trigger** | Event/lifecycle leading to code invocation | `readObject`, reconstruction callbacks, magic methods |
| **Gadget** | Existing behavior with abusable data/call paths | Comparator/transformer/adapter inside a library |
| **Sink** | Unintended or sensitive side effect | OS command, HTTP request, file write, secret access, state mutation |

Not every stream traverses all five links to be exploitable. The core problem is **allowing a layer of data to select/shape code invocations** that the sender should not control.

### Gadgets Usually Do Not Need to Be Written by the Attacker

An application may contain only "ordinary" classes; nevertheless, a library using reflection, comparators, or expression evaluation can become a gadget if an untrusted graph constructs a suitable call path.

This explains why **adding or upgrading a dependency** can change the gadget surface without modifying the main deserialization code.

## 4. Triggers in the Object Lifecycle

Across many ecosystems, deserialization can invoke class- or runtime-defined logic.

| Ecosystem | Hooks/Call Paths to Review | Notes |
| --- | --- | --- |
| Java native serialization | `readObject`, `readResolve`, `readExternal`, validation callbacks, class resolution | Varies by class/format; not all classes have hooks |
| Java collections | `hashCode`, `equals`, comparators, or collection reconstruction | Depends on structure, version, and implementation |
| Python `pickle` | Object reconstruction, `__reduce__`/`__reduce_ex__`, `__setstate__`, and selected callables | Pickle is for trusted environments, not untrusted interchange |
| PHP `unserialize` | Magic methods like `__wakeup`/`__unserialize`, `__destruct`, and subsequent object usage code | Not all invocations happen at the same moment |
| Dangerous .NET serializers | Type resolution, special constructors/callbacks, object graphs | Depends on serializer, framework, and loaded libraries |
| Ruby Marshal/YAML unsafe loading | Class/object restoration and corresponding hooks | Safe loaders and class policies depend on runtime |
| JavaScript libraries | Custom revivers, type hydrators, prototype assignment, or plugin lifecycles | Default `JSON.parse` differs completely from instantiating arbitrary classes |

**Important:** A piece of code invoked during deserialization **is not automatically a vulnerability**. Danger arises when **an unauthorized party** can pick data/structures that trigger sensitive behavior unexpectedly.

## 5. What Is an Object Graph and Why Can a Chain Cross Multiple Classes?

An object graph consists of objects linked by references:

```text
RootObject
 ├── configuration
 ├── attributes
 └── handler
      ├── strategy
      └── dependency
           └── callable
```

At the data level, the goal might simply be storing a configuration. Yet when the deserialization mechanism recreates each node, **a class deep inside the graph** may run a callback or be invoked by another class.

Conceptual example, **not an exploit payload**:

```text
Object graph restoration
  -> class A executes state restoration callback
  -> class A calls class B to sort/recompute
  -> B invokes a method on object C
  -> C causes an unintended side effect
```

A chain requires both **a call path** and **matching input data**. Finding a dangerous gadget in a library therefore does not suffice to conclude it is exploitable via any given endpoint; you must verify whether data can reach the right class, trigger, version, and sink.

Conversely, a test payload doing nothing **is not proof** that native deserialization is safe for every serialized graph.

## 6. How Does a Gadget Chain Differ from OS Command Injection?

Both can result in behavior such as executing commands, yet **the point where data becomes execution authority** differs.

| Issue | Typical Entry Point | Boundary Violated | Primary Defense |
| --- | --- | --- | --- |
| **OS command injection** | Shell command string | Input interpreted as shell syntax | No shell interpolation; argv/allowlist |
| **SQL injection** | Query string | Input alters SQL syntax | Parameterized SQL |
| **Template injection** | Template source | Input becomes template expression | Separate template/source and data, proper sandboxing |
| **Code injection** | Eval/compiler | Input becomes code | Never eval input; typed dispatch |
| **Gadget chain deserialization** | Object deserializer | Input shapes types/graphs/callbacks reaching existing code | Never deserialize untrusted objects; data-only schema |
| **Prototype pollution** | Object merge/assignment | Input alters prototypes/properties used later | Key/schema allowlist, safe merge, null-prototype maps |

A gadget chain can **reach an OS command sink**, yet the initial flaw does not necessarily contain attacker-written shell text. It starts when **a deserializer invokes code or restores an overly capable object graph**.

Therefore, escaping characters like `;`, `|`, or quotes **cannot fix** the root cause of unsafe deserialization. Defenses must occur **before the graph can trigger gadgets**.

## 7. Java Native Serialization: ObjectInputStream Is a Sensitive Boundary

A Java anti-pattern:

```java
// UNSAFE if bytes come from clients, cookies, queues, or untrusted storage.
try (ObjectInputStream input = new ObjectInputStream(
        new ByteArrayInputStream(untrustedBytes))) {
    Object restored = input.readObject();
    // Callbacks/behaviors may have already executed before this type check.
    if (!(restored instanceof ExpectedMessage)) {
        throw new IllegalArgumentException("Wrong type");
    }
}
```

Key point: **the `instanceof` check happens after `readObject()`**. If reading the stream already triggered class resolution, graph construction, or callbacks, checking the root object's type comes **too late** to stop those side effects.

Saying "the application casts to `ExpectedMessage` anyway" is insufficient. Input can make graph restoration execute work before returning the final object, depending on the deserializer and permitted classes.

### Notable Hooks in Java

- `private void readObject(ObjectInputStream stream)`: custom restoration logic.
- `readResolve`: logic replacing the object after restoration.
- `readExternal` when implementing `Externalizable`: custom deserialization logic.
- Validation callbacks/hooks per Java serialization.
- Code in dependent components as the graph is reconstructed.

This lesson covers boundary identification only. **You do not need to build a command-executing chain to prove risk**; in authorized environments, a dummy class that only records an in-memory event can verify whether callbacks are invoked during deserialization.

## 8. Why Do the Classpath and Dependencies Determine the Gadget Surface?

Native object deserialization commonly interacts with classes already loaded in the application. In a Java service, those classes may come from:

- The JDK/runtime and available APIs.
- Direct application dependencies.
- **Transitive dependencies** pulled in by frameworks.
- Plugins or dynamically loaded modules.
- Legacy libraries still present even when the corresponding feature is rarely called.
- Application-defined classes.

Some classes have methods performing reflection, conversion, sorting, lifecycle tasks, or internal service calls. If the deserializer can instantiate and combine them from untrusted data, a path to a **sensitive sink** may emerge.

**Exploitability depends on versions and reachability**, not merely library name strings. When updating dependencies, a gadget may disappear, change, or a new path may appear.

However, **dependency upgrades alone** are not a sufficient strategy: continuing to accept native serialized graphs from clients and allowing broad class instantiation retains a high-risk design boundary.

## 9. Python Pickle: Restored Data Can Request Callable Invocation

In Python, `pickle` is designed to serialize/deserialize Python objects in trusted environments. This format **is unsafe to load from untrusted sources**.

Anti-pattern:

```python
import pickle

def load_preferences(request_bytes: bytes):
    # UNSAFE: do not deserialize pickle from HTTP requests/cookies.
    return pickle.loads(request_bytes)
```

`pickle` does not just read dictionaries/strings/numbers. It can reconstruct objects via protocol-supported references/mechanisms involving `__reduce__`, `__reduce_ex__`, and other hooks.

A common misconception is "after `pickle.loads` finishes, I'll check whether the result is a `dict`." That **does not protect against behavior executed during loading**.

### Should You Write a Custom Unpickler Allowing Only a Few Classes?

Python lets you customize class resolution in `Unpickler`. However, writing a safe allowlist is not as simple as checking the root object: you must understand the entire graph, builtins, nested types, constructor/restore behavior, and every callable that could be invoked.

For data moving from clients/partners into APIs, the preferred solution remains **not using pickle**. Use JSON/CBOR/Protobuf with schemas, explicit types, and resource limits while avoiding arbitrary polymorphic loaders.

For ML models/job caches requiring internal pickle, treat files as **privileged code**, enforce source/ACL/integrity controls and appropriate isolated execution environments, and never treat a `.pkl` extension as proof of trust.

## 10. PHP Unserialize: Magic Methods and When Side Effects Occur

In PHP, `unserialize` can recreate objects and involve hooks such as `__wakeup`, `__unserialize`, and `__destruct`, depending on PHP version/class/lifecycle.

Risky example:

```php
<?php
// UNSAFE if payload comes from a cookie or HTTP body.
$state = unserialize($requestBody);
?>
```

Risk does not always lie in the line immediately following `unserialize`. Some behaviors occur **during restoration**; others arise **later when code uses or destroys the object**.

A secondary defensive measure:

```php
<?php
// Supplemental restriction only, not a general-purpose safe deserialization solution.
$data = unserialize($trustedLegacyBlob, [
    'allowed_classes' => false,
    'max_depth' => 32,
]);
?>
```

**Warnings:**

- Use this example only for legacy scenarios with **authenticated/controlled data sources** and evaluated formats.
- `allowed_classes => false` does not create a universal "safe unserialize." Structural, type, logic, memory, version, and other code-path risks remain.
- Depth limits provide resource protection, not authorization or integrity.
- If the business only needs arrays/configs, **switch formats** to `json_decode`, schemas, and per-field validation for easier auditing.

Do not let users tamper with serialized PHP objects in cookies just because the data is base64-encoded. Base64 is **encoding**, not integrity or authorization.

## 11. .NET: Legacy Serializers and Type Resolution

In .NET, serializers that restore **rich objects and type metadata** have a high-risk history. In particular, **BinaryFormatter** is not considered safe for untrusted input; newer .NET versions have restricted or removed its regular use.

Do not build new APIs like:

```csharp
// UNSAFE and illustrates legacy patterns only.
var formatter = new BinaryFormatter();
object result = formatter.Deserialize(untrustedStream);
```

The snippet above **is not a recommended API that still works across all .NET runtimes**. It is shown to help spot legacy code during audits. Do not fix it by "adding a small class binder" and assuming every graph is safe.

Better options depending on use case:

- `System.Text.Json` into DTOs with explicit schemas.
- Protobuf or formats with strong schemas/contracts.
- Explicit discriminators/registries when multiple message variants are needed.
- Validation, size quotas, and permissions before invoking business logic.

Even with JSON libraries supporting polymorphic type metadata, still review configurations: **switching from BinaryFormatter to JSON while letting the client pick arbitrary .NET types does not eliminate all risk**.

## 12. YAML and JSON: Format Name Does Not Guarantee "Data-Only"

**Plain JSON** has basic types: object, array, string, number, boolean, null. However, an application may add **polymorphic deserialization**, custom converters, or "type hints" to instantiate classes from metadata.

Example JSON with a type field:

```json
{
  "type": "some.runtime.ClassName",
  "data": { "value": "demo" }
}
```

If a library treats `type` as an instruction to load an arbitrary class, the class instantiation boundary can return **even though the wire format is JSON**.

**YAML** also has a major distinction between **safe loaders** and unsafe object constructors:

```python
import yaml

# Reads only ordinary YAML data types, without enabling arbitrary custom object constructors.
config = yaml.safe_load(user_yaml)
```

`yaml.safe_load` is preferable to `yaml.load` with an unsafe loader for untrusted configs, yet still requires **schema validation, size/depth limits, alias/anchor/resource policies, and authorization**. Do not assume all versions/libraries enforce the same limits.

Similarly, `json.loads` into dictionaries does not invoke arbitrary class constructors on its own, yet **custom `object_hook`s**, type registries, ORM hydration, or business dispatch driven by client-sent keys can still cause out-of-contract side effects.

**Message:** Format is one layer; **deserializer configuration and how the application uses the result** determine whether data turns into authority to instantiate objects or run code.

## 13. Polymorphic Deserialization: Type Selection Must Not Be Freely Granted to Clients

Some APIs accept multiple event types:

```json
{
  "eventType": "order.created",
  "data": { "orderId": "ord_101" }
}
```

That requirement is legitimate, yet it does not imply clients should send **full class names** for the framework to instantiate automatically.

Suitable design:

```text
eventType = "order.created"
   -> server registry looks up permitted event type
   -> parser with fixed schema for OrderCreatedDto
   -> validate / authorize
   -> dispatch to reviewed handler
```

Avoid:

```text
eventType / @type / className from request
   -> reflection: load arbitrary class
   -> instantiate object with uncontrolled graph
   -> unintended callbacks / lifecycle methods
```

With **Jackson** in Java, broad polymorphic default typing configurations on untrusted data have historically been notable risk sources. Do not enable modes allowing **arbitrary class names from JSON** just to save writing dispatch code. If the business genuinely needs polymorphism, use **a fixed set of subtypes, a discriminator enum, separate schemas, and permission checks**.

Not every JSON polymorphism usage is a gadget chain. Inspect **permitted classes, constructors/callbacks, custom deserializers, type resolvers, versions, and downstream usage**.

## 14. Why Is Checking the Root Object After Loading Insufficient?

A cross-language anti-pattern:

```text
obj = dangerousDeserialize(untrustedBytes)

if type(obj) != ExpectedType:
    reject
```

The check on line two can validate the result, yet cannot undo side effects that occurred **on line one**.

The same applies to insufficient "protections":

- Checking only byte prefixes/magic numbers for format matching.
- Confirming only that the root object is named `Preferences` or `Session`.
- Catching exceptions and treating failures as safe.
- Scanning streams to filter out a few class names by substring.
- Changing file extensions or base64-encoding data.
- Checking only that one known gadget chain fails to run.

**Defenses must sit before or directly inside the deserialization boundary**, and best of all is **eliminating the ability to deserialize arbitrary object graphs upfront**.

## 15. Gadget Chains and Dependency Upgrades: Changing the Classpath Changes Risk

A library update can:

1. Remove a known gadget or alter a lifecycle callback.
2. Change visibility/serialization support of a class.
3. Transitively pull in dependencies containing new classes.
4. Change how type metadata is deserialized.
5. Alter collection/`readResolve` behavior across runtime versions.
6. Add new flags/filters that application code has not enabled yet.
7. Make an old test gadget stop reproducing while the native deserialization sink remains exposed.

Therefore, **SCA/CVE scanning and dependency upgrades are necessary but insufficient**. They address known chains, without proving the application is safe against all serialized graphs.

Priority controls:

- **Inventory** every native deserialization sink.
- Check **reachability** of untrusted data to sinks.
- Replace with data-only schemas whenever possible.
- If legacy must remain, constrain class graphs, resources, process capabilities, and migration deadlines.
- Run regressions after updates using **benign callback probes**, invalid data, and resource-limit tests.

## 16. Potential Consequences at the End of a Chain

A gadget chain can lead to multiple impact categories depending on existing code:

| Sink/Consequence | Conceptual Example | Related Defense |
| --- | --- | --- |
| **Code execution** | A final callback invokes code/process execution APIs | Eliminate unsafe deserialization, least privilege |
| **File access** | Reads/writes paths under service permissions | Filesystem sandbox, read-only mounts |
| **Network/SSRF** | Issues HTTP requests to out-of-policy addresses | Egress restrictions, URL policy, network isolation |
| **Secrets access** | Reads credentials visible to the process | Secret minimization, environment isolation |
| **Data mutation** | Triggers out-of-workflow service/ORM operations | Authorization, transactional policies |
| **Denial of service** | Constructs deep graphs, many references, CPU-heavy callbacks | Byte/depth/reference/time quotas |
| **Authentication bypass** | Restores session/user objects without verifying validity | Server-side sessions/schema-validated claims |
| **Logging/telemetry** | Corrupts logs, exports dangerous CSVs | Structured logs, spreadsheet-aware output |

Do not make "does it run a shell command?" the sole criterion. An endpoint deserializing a cookie to corrupt tenant state, hit internal services, or exhaust RAM **can also be a severe vulnerability**.

## 17. Serialized Input Sources Commonly Mistaken for Trusted

| Source | Why Might It Be Untrusted? | Control |
| --- | --- | --- |
| HTTP body/query | Actively controlled by client | Data-only format, schema |
| Cookie/session token | Browser can modify without integrity; even when signed, evaluate carefully | Server-side session, schema-validated signed claims |
| File upload | Sender controls bytes | MIME/type inspection, no native deserialization |
| Message queue | Other producers/tenants/jobs may write or replay | Producer auth, schema, message ACL |
| Database | Field previously written by user or plugin | Trace provenance, validate at point of use |
| Cache/Redis | Cache keys or payloads can suffer poisoning/misconfiguration | ACL, scoped keys, typed payloads |
| Third-party integration | Partner may have bugs, be compromised, or differ in trust level | Contract, verification, validation |
| CI artifact/ML model | Artifact can carry serialized objects/code | Provenance, signing, isolated builds/runs |
| RPC/session replication | A node or network hop may not be fully trustworthy | mTLS, authorization, versioned schemas |

**Data stored in a DB does not automatically become safe.** One actor may adjust a value at time A, and a higher-privilege background job deserializes it at time B — a **second-order deserialization** path.

## 18. Signatures, HMACs, and Encryption: Integrity Checks Do Not Replace Safe Deserializers

A system may sign serialized bytes with HMAC before reusing them:

```text
serialized data
  + MAC/signature
  -> storage / cookie / queue
  -> verify MAC
  -> deserialize
```

**Verifying signatures/MACs before processing** is a critical integrity and origin control, yet does not prove the object graph is safe:

1. Leaked keys or overly privileged producers can yield validly signed payloads.
2. An **authenticated** producer still may not be authorized to choose class graphs or trigger consumer behavior.
3. Previously signed data can become dangerous after dependency/runtime changes.
4. Replays or old tokens may retain valid signatures after permissions/semantics expire.
5. Encryption protects byte confidentiality, without proving the data matches a valid schema.
6. A signature does not replace tenant/field/action authorization when the consumer uses the result.

If an artifact built by a trusted producer must be accepted, define contracts for **producer identity, object types, versions, expiry, replay, consumer capabilities, and resource limits**. Most client-facing flows should still use **data-only formats** rather than native object serialization.

## 19. Alternative Design: Schema-Validated Data Instead of Arbitrary Object Graphs

For an API receiving **display preferences**, a safer option is:

```json
{
  "schemaVersion": 1,
  "theme": "dark",
  "notifications": true
}
```

Desired flow:

```text
Request bytes
  -> size/encoding/content-type limit
  -> data-only JSON parser
  -> validate keys, types, enum, length
  -> authenticate/authorize action and resource
  -> construct immutable DTO/domain value
  -> business logic per reviewed flow
```

A DTO is not "gadget-free" merely because it originates from JSON; what matters is that **the parse path does not instantiate arbitrary classes or trigger arbitrary callbacks from client-controlled metadata**.

When multiple event types exist, use a **code-owned enum/registry discriminator**:

| Event ID | Fixed DTO | Required Permission |
| --- | --- | --- |
| `profile.theme.changed` | `ThemeChangedDto` | Permission to edit profile |
| `order.note.added` | `OrderNoteDto` | Permission on order |
| `notification.read` | `ReadNotificationDto` | Notification owner |

Do not let clients send strings like `"class":"com.vendor.AnyObject"` for the framework to instantiate automatically.

### Validation Differs from Authorization

A `theme` value of `dark` is schema-valid, yet user A must not update user B's profile. Check **who has permission to affect the object**. Successful parsing does not prove authorization.

## 20. Python: JSON and Dataclasses Instead of Request Pickle

Example parser accepting only three fields:

```python
import json
from dataclasses import dataclass

MAX_BYTES = 4096

@dataclass(frozen=True)
class Preferences:
    schema_version: int
    theme: str
    notifications: bool

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def reject_nonfinite(value):
    raise ValueError("Invalid JSON number")

def parse_preferences(raw: bytes) -> Preferences:
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ValueError("Payload wrong type or too large")

    obj = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonfinite,
    )

    if type(obj) is not dict or set(obj) != {
        "schemaVersion", "theme", "notifications"
    }:
        raise ValueError("Invalid schema")

    # bool is a subclass of int in Python, so use type(...) is int.
    if type(obj["schemaVersion"]) is not int or obj["schemaVersion"] != 1:
        raise ValueError("Unsupported schema version")

    theme = obj["theme"]
    notifications = obj["notifications"]
    if type(theme) is not str or theme not in {"light", "dark"}:
        raise ValueError("Invalid theme")
    if type(notifications) is not bool:
        raise ValueError("notifications must be boolean")

    return Preferences(1, theme, notifications)
```

Protective properties:

1. Input is **JSON data** only; `pickle.loads` is not used.
2. Bytes are bounded before parsing.
3. Duplicate keys are rejected, preventing two systems from interpreting objects differently.
4. Fields, types, and enums are explicitly checked.
5. `dataclass(frozen=True)` describes the contract; it is not an authorization mechanism.
6. No field lets clients choose classes or callables.

**Limitations:** Small payloads and byte caps reduce resource risks, yet JSON parsers still need appropriate resource budgets if applied to complex documents. The service must verify **principal and profile permissions** separately.

## 21. Java: Typed DTOs/Records and Jackson Without Arbitrary Typing

A Java model accepting JSON into a concrete DTO:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Set;

public final class PreferenceInput {
    private static final ObjectMapper MAPPER = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    public record Preferences(String theme, Boolean notifications) {
        public Preferences {
            if (!Set.of("light", "dark").contains(theme)) {
                throw new IllegalArgumentException("Invalid theme");
            }
            if (notifications == null) {
                throw new IllegalArgumentException("Missing notifications");
            }
        }
    }

    public static Preferences read(byte[] raw) throws Exception {
        if (raw == null || raw.length > 4096) {
            throw new IllegalArgumentException("JSON too large");
        }
        return MAPPER.readValue(raw, Preferences.class);
    }
}
```

Here `Preferences.class` is fixed by the server. Broad polymorphic default typing letting clients pick arbitrary classes is not enabled. Unknown fields are rejected; the record constructor validates values.

**Additions needed in deployment:** versioning/schema, duplicate keys, required fields, JSON nesting depth, charsets, and per-use-case authorization; how limits are configured depends on library version. A DTO whose constructor or custom deserializer performs I/O can still carry side effects, so **external-input DTOs should remain simple and perform zero I/O while parsing**.

## 22. Java ObjectInputFilter: Only a Secondary Defense for Legacy

If a legacy system must still use Java native serialization, `ObjectInputFilter` can restrict classes and stream complexity **during deserialization**, instead of only checking the root object afterward.

Skeleton example for a **controlled internal source**, with an illustrative `ApprovedEnvelope` class:

```java
import java.io.ByteArrayInputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyReader {
    private static final int MAX_BYTES = 64 * 1024;

    public static ApprovedEnvelope read(byte[] bytes) throws Exception {
        if (bytes == null || bytes.length > MAX_BYTES) {
            throw new IllegalArgumentException("Stream too large");
        }

        ObjectInputFilter filter = info -> {
            if (info.depth() > 8 || info.references() > 128 ||
                info.streamBytes() > MAX_BYTES ||
                (info.arrayLength() >= 0 && info.arrayLength() > 256)) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> candidate = info.serialClass();
            if (candidate == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }
            if (candidate == ApprovedEnvelope.class ||
                candidate == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };

        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            in.setObjectInputFilter(filter);
            Object result = in.readObject();
            if (!(result instanceof ApprovedEnvelope envelope)) {
                throw new IllegalArgumentException("Wrong type");
            }
            return envelope;
        }
    }
}
```

**Conceptual illustration only:** `ApprovedEnvelope` must be defined and reviewed. The filter above may reject valid data if the graph contains classes/arrays outside the list. Test against the **actual JDK and object graph**, rather than copying it as a universal guarantee.

Limitations:

1. Filters do not guarantee all data/class types are reported identically.
2. `serialClass() == null` and `UNDECIDED` do not imply proven safety.
3. An allowlisted class can still contain dangerous `readObject` or callback logic.
4. Apply the filter **before `readObject`**, and ensure all entry points have compatible policies.
5. `maxdepth`/references/bytes/array limits do not replace CPU, RAM, or side-effect budgets.
6. Never open large wildcards like the entire Java runtime/dependencies to silence false rejects without reviewing the graph.
7. Never use a filter as an excuse to accept arbitrary serialized bytes **from the Internet**; prefer migrating to schema-validated DTOs.

## 23. PHP: Replace Unserialize with JSON and Validation

For UI configurations, avoid accepting PHP serialized objects:

```php
<?php
function parsePreferences(string $json): array {
    if (strlen($json) > 4096) {
        throw new InvalidArgumentException("Input too large");
    }

    // Decode as object to distinguish JSON objects from JSON arrays.
    $obj = json_decode($json, false, 16, JSON_THROW_ON_ERROR);
    if (!is_object($obj)) {
        throw new InvalidArgumentException("Root must be a JSON object");
    }

    $keys = array_keys(get_object_vars($obj));
    sort($keys);
    if ($keys !== ['notifications', 'theme']) {
        throw new InvalidArgumentException("Invalid fields");
    }

    if (!in_array($obj->theme, ['light', 'dark'], true) ||
        !is_bool($obj->notifications)) {
        throw new InvalidArgumentException("Wrong type or value");
    }

    return [
        'theme' => $obj->theme,
        'notifications' => $obj->notifications,
    ];
}
?>
```

This is a **data-only** example with JSON depth and schema bounds. In production, still handle duplicate keys, UTF-8, schema versioning, resource limits, and authorization. Switching to JSON only helps when you do not add class loaders or custom constructors driven by metadata.

## 24. Formats Do Not Share the Same Capabilities

| Format/Mechanism | Core Characteristics | Must Review |
| --- | --- | --- |
| Data-only JSON | Map/array/string/number/bool/null | Polymorphism, revivers, input size, and permissions |
| Protobuf/Avro | Typed fields and schemas | Dynamic type registries, decode limits |
| CBOR/MessagePack | Binary data structures | Extensions/custom object types, quotas |
| XML | Document tree | XXE/DTD, XSLT/XInclude, object binding |
| YAML | Config, tags, aliases | Unsafe constructors and alias/resource explosion |
| Python pickle | Python object reconstruction | Do not load untrusted data |
| Java native serialization | Object graphs and lifecycle hooks | Never `readObject` from clients |
| PHP unserialize | PHP objects + magic methods | Never `unserialize` on untrusted data |
| Legacy .NET BinaryFormatter | Object graph/type resolution | Do not use for untrusted data; migrate |
| Cache snapshot/model artifact | Runtime objects/state | Provenance, trusted producers, sandboxing |

JSON or Protobuf does not automatically guarantee safety if the application lets clients define **class metadata, polymorphic dispatch, or downstream processor behavior**. What decides safety is **a typed contract and parser configuration**.

## 25. Why Is a Class Allowlist Not Enough?

A class allowlist is a useful measure to restrict reachable types, yet it does not answer:

- Does the allowlisted class have `readObject`, `readResolve`, or custom callbacks?
- Do permitted collections use comparators/`hashCode`/`equals` during restoration?
- Do DTO constructors or setters call files/networks/DBs?
- Are fields like URLs/paths/commands used by another code path afterward?
- Are there subtypes/wildcards expanding the class set?
- Can type metadata affect dispatch outside business scope?
- Have new dependency versions been re-reviewed?

An **allowed class does not mean its behavior is harmless**. Removing restoration side effects, using schemas, limiting runtime privileges, and migrating away from native formats remain the sustainable path.

## 26. Resource Limits, Process Isolation, and Least Privilege

Unsafe deserialization can also cause DoS via overly deep object graphs, excessive references, large arrays, recursive callbacks, or concurrent jobs.

| Layer | Mechanism |
| --- | --- |
| HTTP/queue/file | Byte limits, content types, provenance, rate limits |
| Deserializer | Graph depth, ref count, array/string sizes, class filters |
| Worker | CPU/RAM/time/concurrency quotas, terminability |
| Filesystem | Read-only, restricted mounts, no writing source/configs |
| Network | Deny-by-default egress or minimal allowlist |
| Secrets | Omit unnecessary credentials |
| Business | Object/tenant/action authorization |
| Output | Max DTOs, file/network effects, and result size |
| Retry | Bounded attempts, idempotency, and dead-letter queues |
| Logging | Do not print raw serialized bytes/secrets |

If a legacy flow cannot yet be removed, place it in a **low-privilege worker process/container**; emit results as **data-only DTOs**. This is defense in depth, not making native deserialization a sound design for Internet input.

**Never fail open** by trying another less-restricted deserializer when a strict parser errors. For old data, migration must be a dedicated process with provenance and isolation.

## 27. Testing Gadget Chains Safely Using Harmless Callbacks

You do not need a command-executing payload to prove a broken trust boundary. Use:

- Test classes that only increment **an in-memory counter** when a restore hook is invoked.
- Fake network/file services recording **invocation counts** without performing external I/O.
- Synthetic serialized graphs exceeding depth/reference limits.
- Out-of-registry type/class names.
- Tenant A/B fixture data without real secrets.
- Malformed inputs and retry/fallback behavior.
- Dependency updates that alter class graphs.

A unit test merely observing `deserialize` throwing an exception is not enough: side effects may happen **before the exception**. Observe that **zero unintended callbacks/DB mutations/HTTP requests/jobs** occur across the entire handling path.

## 28. Testing a Data-Only Parser in Python

Using `parse_preferences` from section 20:

```python
import pytest

def test_valid_preferences():
    raw = b'{"schemaVersion":1,"theme":"dark","notifications":true}'
    prefs = parse_preferences(raw)
    assert prefs.theme == "dark"
    assert prefs.notifications is True

@pytest.mark.parametrize("raw", [
    b'{"schemaVersion":1,"theme":"unknown","notifications":true}',
    b'{"schemaVersion":1,"theme":"dark","notifications":"yes"}',
    b'{"schemaVersion":1,"theme":"dark","notifications":true,"type":"x"}',
    b'{"schemaVersion":true,"theme":"dark","notifications":true}',
    b'{"schemaVersion":1,"theme":"dark","theme":"light","notifications":true}',
    b'[]',
])
def test_reject_invalid_data(raw):
    with pytest.raises(ValueError):
        parse_preferences(raw)
```

These tests prove a **small schema contract**, not that every deserialization sink in the service is safe. Add integration tests across APIs, cookies, sessions, queues, caches, and jobs; verify no native deserializer is invoked on invalid inputs.

## 29. Testing Matrix for Gadget Chains and Typed Data

| Case | Input/Condition | Expected Outcome |
| --- | --- | --- |
| Valid typed JSON | Schema-compliant | Parses DTO |
| Unknown metadata | Contains `@type`/`class`/`handler` | Does not instantiate arbitrary objects |
| Callback probe | In-memory marker test class | Never called via data-only API |
| Native object bytes | Client-supplied input | Endpoint unsupported/rejected |
| Different root type | Graph containing unfamiliar type | Zero side effects before rejection |
| Nested graph | Exceeds depth cap | Bounded |
| Many references | Exceeds ref count | Bounded |
| Large array | Exceeds size quota | Rejected |
| JSON duplicate keys | Two values for one field | Rejected or explicit canonical policy |
| Class filter | Out-of-allowlist class | Rejected in Java legacy path |
| Deep nested class | Valid root, deep node out of policy | Do not check root only |
| Allowed class with callback | Test-only callback | Evaluate side effects; allowlist alone is insufficient |
| Python pickle | Bytes from API | Never reaches `pickle.loads` |
| PHP object blob | Untrusted data | Never reaches `unserialize` |
| YAML object tag | Out-of-policy tag constructor | Rejected by safe loader |
| .NET legacy serializer | Arbitrary type | BinaryFormatter not used |
| Bad HMAC | Tampered blob | Blocked before deserialization |
| Valid HMAC, wrong tenant | Token signed for different scope | Rejected by authorization |
| Expired cookie | Stale/revoked token | Not accepted |
| Unfamiliar queue producer | Message failing ACL | Rejected by consumer |
| Cross-tenant cache | Colliding local A/B keys | No data cross-contamination |
| Dependency upgrade | Classpath versions change | Regression passes |
| File/network side effect | Mock client | Zero out-of-policy invocations |
| Resource exhaustion | Deep/large/concurrent jobs | Quotas hold |
| Error fallback | Strict decode fails | Never falls back to unsafe deserialization |
| Downstream HTML/SQL | DTO holding special text | Contextual encoding/parameter binding |
| Logs | Payload containing fake secret | Never prints raw secret |

### Side-Effect Observation Techniques

1. Test hooks that only record an in-memory counter.
2. Mock/fake filesystem and network clients.
3. Assert zero mutations or enqueued jobs when parsing fails.
4. Check worker runtime and CPU/RAM limits.
5. Assert DTOs hold no out-of-schema classes/types/fields.
6. Run tests on the exact deployed runtime and deserializer library.

Never test RCE gadgets on live services without authorization; a benign callback probe suffices to prove **the deserializer can invoke unintended code**.

## 30. Response Process When Unsafe Deserialization Is Discovered

If an audit uncovers an endpoint reading serialized objects from untrusted sources:

1. Identify the entry point, format, and provenance of the bytes.
2. Assess public/internal exposure and privileges of consumer processes and producers.
3. Inventory dependencies/classpaths and classes containing callbacks or capabilities.
4. When needed, temporarily block the input format or disable the high-risk feature.
5. Never merely add a blacklist of a few class names and close the incident.
6. Design a typed DTO/data-only contract and migration roadmap.
7. For legacy paths that cannot be removed immediately, apply filters, quotas, least privilege, sandboxing, and monitoring.
8. Inspect telemetry for parse failures and unexpected file/network/process activity, without concluding compromise lacking evidence.
9. Review secrets and dependencies per incident procedures if unauthorized access indicators appear.
10. Re-run malformed/deep-graph/authorization tests and confirm zero fallback.
11. Record an owner and deadline to eliminate native object deserialization.

Do not replay unfamiliar payloads into production to "see if it runs"; investigate in an isolated, authorized lab.

## 31. Case Study: State Cookie Containing an Object Graph

A legacy web app serializes `UserContext` as a native object, then base64-encodes it into a cookie:

```text
Browser cookie:
  Base64(native-serialized UserContext)

Backend:
  decode cookie
  -> native object deserialization
  -> cast UserContext
  -> read role/theme/tenant
  -> render dashboard
```

The process also has many libraries on its classpath and permissions to call internal services. A tenant A user can edit their own cookie.

### 31.1. Independent Flaws

1. Base64 is encoding, **not integrity**.
2. The deserializer can invoke hooks before casting `UserContext`.
3. Gadget reachability changes with dependencies and versions.
4. Self-declared `role`/`tenant` in a cookie does not prove authorization.
5. Stale cookies can be replayed after permissions change.
6. Deep/large graphs can cause resource exhaustion.
7. The process holds credentials/network access, increasing side-effect severity.
8. Cookies or serialized state persisted in DB/queues remain second-order sources.
9. Logging raw cookies can leak session data.
10. Switching to JSON while permitting arbitrary `@class` retains type-resolution risk.

### 31.2. New Design

Use a random session identifier and **server-side session state**:

```text
Browser:
  Session ID cookie, Secure/HttpOnly/SameSite per flow

Server:
  session lookup
  -> authenticate principal
  -> authorize tenant/action/object
  -> load preferences as typed DTO
  -> render dashboard
```

If stateless signed tokens are required, use **minimal schema-validated claims**, verify signature/algorithm/issuer/audience/expiry, support revocation/rotation as needed, and never embed arbitrary object graphs. Even a valid signature does not replace scope/authorization checks.

For preferences, a typed JSON DTO:

```json
{
  "schemaVersion": 1,
  "theme": "dark",
  "notifications": true
}
```

Never take `role`/`isAdmin`/`tenantOwner` from client preferences to grant privileges.

### 31.3. Migrate Without Falling Back to an Unsafe Parser

Avoid:

```text
try parse new JSON token
catch -> deserialize old native cookie
```

Because that keeps the dangerous entry point alive. Force users to log in again to issue new cookies, or convert **trusted artifacts** through a dedicated migration job with sandboxing/provenance/expiry, never accepting raw graphs from clients.

### 31.4. Completion Criteria

- Public endpoints do not natively deserialize cookies/bodies.
- Clients hold only random session IDs or schema-validated primitive claims.
- No arbitrary class names/type metadata appear in user data.
- Roles/tenants come from a trusted identity/authorization service.
- Deep/large/schema-invalid inputs are rejected.
- Legacy cookies are not deserialized via fallback.
- Callback probe tests do not trigger.
- Zero unexpected file/network/process operations.
- Logs contain no raw cookies/secrets.
- Dependency upgrades do not reopen the entry point.
- Session expiry/revocation and object authorization are verified.

## 32. Misconceptions to Avoid

| Misconception | Why Is It Wrong? |
| --- | --- |
| "Deserializer only reads data so it cannot call code" | Native object restoration can trigger hooks/callbacks |
| "Checking `instanceof` after load is safe enough" | Side effects can happen **before** the check |
| "Payload has no commands so RCE is impossible" | Chains leverage code already present in the process |
| "Just strip a few class names" | Blacklists miss graphs/versions/gadgets |
| "No gadget X means it's safe" | Custom code and other graphs can still be dangerous |
| "Updating dependencies fixes all deserialization bugs" | Native deserializers still keep the trust boundary open |
| "Java ObjectInputFilter allowing a class guarantees safety" | Permitted classes can still have side effects |
| "HMAC-protected blobs have harmless object graphs" | Keys, producers, replays, permissions, and graph semantics still need review |
| "Encrypting serialized blobs fixes injection" | Confidentiality differs from integrity/execution safety |
| "Base64 cookies cannot be modified" | Base64 is merely encoding |
| "JSON is automatically safe" | Arbitrary polymorphic types/custom converters can reopen type resolution |
| "JSON schema enforces tenant permissions" | Schema validity differs from object authorization |
| "Internal pickle caches are always trusted" | Caches/producers/files can be manipulated |
| "PHP allowed_classes=false is completely safe" | Only a secondary layer; resource/format/logic risks remain |
| "Firewalls stop gadget chains" | Processes still hold file, secret, and internal network capabilities |
| "One failed gadget test means no vulnerability" | Reachability depends on environment/version and specific chains |

## 33. Gadget Chain Code Review Checklist

1. Where do serialized bytes originate; who can write or modify them?
2. Can clients/cookies/queues/imports control object types/class graphs?
3. Are `ObjectInputStream.readObject`, `pickle.loads`, `unserialize`, `BinaryFormatter`, or unsafe YAML loaders used?
4. Are there custom `readObject`, `readResolve`, magic methods, constructors, or callbacks during restoration?
5. Do the classpath/dependencies contain comparators, transformers, reflection, or adapters with side effects?
6. Do type checks occur **before or after** executable callbacks?
7. Can the native format be replaced with JSON/Protobuf/CBOR **data-only schemas**?
8. Are DTOs minimal, immutable, and free of I/O during parsing?
9. Are type discriminators constant enums/registries?
10. Does the schema check versions, unknown/duplicate keys, enums, lengths, and types?
11. Are size/depth/reference/array/CPU/RAM/time/concurrency limits enforced?
12. If legacy, are Java filters/class policies applied **before `readObject`**?
13. Are filters enforced across all deserialization paths/framework integrations?
14. Do permitted classes have callbacks requiring re-review?
15. Do processes have network/filesystem isolation and least privilege?
16. Are unnecessary secrets visible to workers?
17. Are producer/integrity, expiry, and replay verified when needed?
18. Is a valid signature mistakenly treated as user/tenant authorization?
19. Are authentication and object/action/tenant authorization enforced separately?
20. Are there second-order sources from DB/cache/queue/session/legacy artifacts?
21. Is there any fallback to an unsafe loader when a typed parser fails?
22. Do tests include callback probes, unknown types, deep graphs, malformed data, and resource quotas?
23. Do tests cover cross-tenant/data leakage and downstream HTML/SQL/CLI/URL/log sinks?
24. Can dependency updates alter class graphs, filter behavior, or serializer settings?
25. Is there a migration owner/deadline rather than keeping a denylist forever?

## 34. Key Takeaways

A **gadget chain** is a sequence of behaviors exploiting **existing code** in the runtime or dependencies. It can start when untrusted data is used to restore an **object graph**, triggering lifecycle hooks/callbacks and reaching files, networks, processes, secrets, or business actions. Command syntax never needs to appear verbatim in serialized bytes.

The primary defense is **never deserializing arbitrary native object graphs from untrusted HTTP, cookies, queues, or files**. Replace with **data-only formats + schemas + simple DTOs + explicit type registries**, followed by validation, authentication, object/tenant authorization, and quotas. For legacy systems that cannot drop it immediately, apply class/resource filtering, worker isolation, network/file restrictions, and benign callback tests — strictly as a **time-boxed supplemental layer**.

Base64, encryption, HMACs, post-load root-type checks, class-name blacklists, or upgrading a single dependency **do not make untrusted object deserialization safe**. Even after parsing into a schema-valid DTO, values flowing into HTML, SQL, shells, URLs, or logs still require per-sink protection.

Maintain a clear boundary: **untrusted bytes -> data-only parser -> typed DTO -> authorization -> authorized business logic**, rather than letting bytes decide **class graphs -> callbacks -> gadget chains -> unintended side effects**.
