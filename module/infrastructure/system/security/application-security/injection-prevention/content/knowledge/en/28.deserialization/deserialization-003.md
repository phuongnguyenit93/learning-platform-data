# Type Allowlist

## Learning Objectives

After this lesson, you will be able to:

- Explain a **type allowlist** in deserialization: converting external data only into types **pre-declared by the application**, rejecting all others by default.
- Distinguish **data format**, **schema**, **type discriminator**, **class name**, **runtime object**, **object graph**, and **gadget**; understand why automatically restoring objects from client-supplied class names creates a dangerous execution boundary.
- Design **fixed DTOs**, explicit mappings from business tags to concrete types, and policies that reject unrecognized types.
- Understand the limitations of **denylists**, package-prefix allowlists, parser safe modes, custom deserializers, and native serialization filters; never treat an allowlist as a silver bullet.
- Read safer examples across Java/Jackson, Java native serialization, Python JSON/PyYAML/pickle, .NET, and JavaScript without confusing one mechanism for another.
- Inspect **nested types, collections, polymorphic fields, type aliases, schema versioning, recursion, and payload size** as well as indirect data sources such as queues, caches, databases, and files.
- Build tests that reject unknown type IDs, unexpected object graphs, malformed input, and resource exhaustion, and verify **authorization** after parsing.

This lesson belongs to the **Deserialization** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module investigates injection flaws where untrusted data is interpreted as commands, queries, or executable syntax (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection). Here, the specific boundary is **serialized data -> runtime types/object graph**: when a parser is permitted to select classes, constructors, converters, or hooks based on input, data can be elevated into behavior. There is no additional SPECIAL_NOTE.

## 1. From Data to Objects: Where Is the Risk Point?

Suppose an API receives a request to send a notification:

~~~json
{
  "channel": "email",
  "recipient": "user@example.test",
  "message": "Hello"
}
~~~

The backend needs to create **a controlled business command** such as `EmailNotification`, without letting the caller pick any library's class name.

A dangerous design arises when input is used like this:

~~~json
{
  "@class": "some.runtime.ClassName",
  "properties": {
    "arbitrary": "data"
  }
}
~~~

If the deserializer **automatically instantiates the class named in the payload**, it can expand the set of objects the sender is allowed to materialize at runtime. Special classes and mechanisms such as constructors, setters, type converters, magic methods, or callbacks can cause side effects depending on the language, library, and configuration.

Not every deserialized object leads to code execution. However, to prevent **runtime type selection authority**, the application needs a clear answer: **which exact list of types is permitted to be formed across an untrusted boundary?**

## 2. Concept: What Is a Type Allowlist?

A **type allowlist** is a finite set of types that a deserialization path is permitted to instantiate or bind at a given position. This set is defined by **trusted code or configuration**, never appended to by the payload itself.

Example:

~~~text
Business element: NotificationCommand
Accept only:
  - email  -> EmailNotificationDto
  - sms    -> SmsNotificationDto

Reject:
  - arbitrary Java class name
  - unknown discriminator
  - arbitrary plugin implementation
  - any subtype merely because it inherits from a base class
~~~

**Default deny** principle:

1. Expected types are predetermined.
2. If polymorphism is required, the discriminator is a **stable business enum/tag**, not a fully qualified class name.
3. Each tag maps to **exactly one reviewed DTO/converter**.
4. Unmapped types must be rejected, never falling back to reflection, a class loader, or a general type resolver.
5. After parsing a valid type, still check **schema, values, action permissions, and resource limits**.

An allowlist addresses **the set of types that can be created**, rather than replacing the remaining layers of defense.

## 3. Why Is This an Injection at the Type Boundary?

A normal data payload:

~~~text
Serialized string/bytes
     ↓
Parser reads JSON/XML/YAML/binary syntax
     ↓
Object materializer constructs runtime value
     ↓
Business logic uses value
~~~

If the caller can choose the runtime class:

~~~mermaid
flowchart TD
  U["Untrusted bytes / JSON / YAML / binary"] --> P["Parser"]
  P --> D{"Who chooses the runtime type?"}
  D -->|"Code defines fixed DTO"| F["Known DTO + schema validation"]
  D -->|"Payload controls class name"| X["Dynamic class resolver"]
  X --> R["Arbitrary permitted classes / hooks / gadgets"]
  F --> B["Authorization + business logic"]
  R --> B
  B --> O["Side effects under application privileges"]
~~~

In the dangerous branch, the sender **not only selects data**, but also influences **the entity/behavior** that the runtime must instantiate or process. That is a trust-boundary violation similar in spirit to injection, even though the mechanism differs from SQL or shell commands.

A class name in a payload is not always dangerous if it is merely read as text. Risk arises when code **resolves and instantiates** it or interacts with hooks that have side effects.

## 4. Commonly Confused Concepts

| Concept | Meaning | Sufficient Protection by Itself? |
| --- | --- | --- |
| **Parser** | Reads input syntax | No, it may just build maps or complex objects |
| **Fixed DTO** | Output type specified by code | Good for narrowing the surface; still needs schema and permissions |
| **Type discriminator** | Tag such as `kind:"email"` | Safe only if the mapping is finite and trusted |
| **Class name** | Runtime name such as package + class | Should not be accepted from outside as authority to instantiate |
| **Type allowlist** | Set of permitted types | Reduces type surface; does not block all side effects |
| **Value validation** | Checks range/format/enum | Needed additionally after choosing the type |
| **Object graph** | Entire tree/graph of nested objects | Must inspect nested types as well, not only root |
| **Gadget** | Class/method capable of causing side effects in a deserialization chain | Safety cannot be inferred solely from class name |
| **Authorization** | Checks which actions a principal may perform | Cannot be replaced by an allowed type |
| **Resource limits** | Max bytes/depth/array/refs/time | Needed against DoS and parser abuse |

For example: a `DeleteFileCommand` DTO may be in the allowlist, yet **the caller is not authorized to delete that file**. A valid type does not prove a valid action.

## 5. Source -> Trust Boundary -> Sink Model

Untrusted sources include:

- JSON APIs, webhooks, forms, or multipart metadata.
- Queue messages delivered by another tenant, another microservice, or a compromised producer.
- Cache entries and database records modifiable by users or partners.
- Uploaded YAML/JSON configs, backup/import files.
- Cookies/session data if client-modifiable or if signatures are not properly verified.
- Object storage, archive contents, XML/SOAP, and serialized binary blobs.
- AI or tool/agent outputs derived from untrusted text.

**Do not treat data as trusted simply because it passed through a database or queue.** If another actor controls the bytes, then at the point of deserialization it remains untrusted data.

Risky sinks:

- `ObjectInputStream.readObject()` on serialized Java objects.
- Python `pickle.loads()` or similar on untrusted data.
- Ruby `Marshal.load` or PHP `unserialize` with object hooks when used indiscriminately.
- YAML loaders allowing instantiation of application-specific objects.
- JSON/XML libraries enabling **polymorphic type resolution** from uncontrolled type IDs or class names.
- Dynamic reflection/plugin loading from a `type`, `class`, or `module` field.
- Converters with arbitrary logic selected via data.

A parser that only creates strings/lists/maps **is not itself a gadget instantiator**, but business code can still go wrong by using the result to call dynamic methods, build expressions, or mutate object prototypes.

## 6. Design Principle: Schema-First, Type-Second, Action-Last

~~~text
Input bytes
   ↓
Request size / content type / transport policy
   ↓
Syntax parser -> JSON primitives / fixed DTO
   ↓
Type allowlist (only when a union is genuinely needed)
   ↓
Validate nested schema + enum + length + range
   ↓
Map to a domain command with server-defined types
   ↓
Authenticate + authorize principal / resource / action
   ↓
Run statically registered business handler
~~~

Separate three questions:

1. **Does the data belong to a supported type?**
2. **Are the values of that type valid?**
3. **Is the current principal authorized to perform the corresponding action?**

Do not use a request's `type` field to directly select a method name, bean, module, shell command, or runtime class. Do not use deserialization as a **general-purpose factory** for any class loaded in the process.

## 7. Fixing the Root DTO Is Often Better Than Polymorphic Deserialization

If an API only accepts one structure:

~~~json
{
  "recipient": "user@example.test",
  "message": "Hello"
}
~~~

parse directly into an `EmailRequest` DTO type, without needing `@class`, `__type`, `$type`, or a polymorphic resolver.

A good data design:

~~~text
EmailRequest
  recipient: string
  message: string
  scheduleAt: ISO date-time (optional)
~~~

After parsing:

- Validate email/length and reject inappropriate characters.
- Check whether the account is authorized to notify the recipient.
- Apply quotas/rate limits and anti-spam controls.
- Handle side effects through a fixed service.
- Do not let the client choose the implementation of `EmailService`, `TemplateEngine`, or `FileWriter`.

**If the problem does not genuinely need subtypes**, avoid enabling polymorphic deserialization globally. Reducing the number of permitted classes is usually more effective than writing a very large allowlist.

## 8. When Polymorphism Is Needed: Use Business Tags Instead of Class Names

A request has two forms:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Hello"
}
~~~

or:

~~~json
{
  "kind": "sms",
  "phone": "+84900000000",
  "message": "Reminder"
}
~~~

A code-managed registry:

~~~text
email  -> EmailRequestDto
sms    -> SmsRequestDto
other  -> reject
~~~

Advantages:

- Wire protocol does not depend on package/class names.
- Refactoring class names during deployment does not break the API contract.
- Classes outside the registry cannot be selected by declaring `@class`.
- Each kind has its own schema, quotas, and authorization.
- Easy to test unsupported tags and document versions.

**Do not use a tag as an indirect class name:** calling `Class.forName(kind)`, `import_module(kind)`, or looking up service names from raw strings preserves the dynamic type-selection risk.

## 9. JavaScript: JSON.parse Does Not Automatically Instantiate Arbitrary Classes

JavaScript can read JSON into plain objects:

~~~js
const raw = '{"kind":"email","recipient":"user@example.test","message":"Hi"}';
const data = JSON.parse(raw);
~~~

`JSON.parse` **does not execute JavaScript** and does not automatically construct an instance of an application class simply because the object has a `"kind"` or `"@class"` property.

However, a flaw can arise if code continues with:

~~~js
// AVOID: type field controls dynamic module loading.
const Type = require("./types/" + data.kind);
const instance = new Type(data);
~~~

or uses method/constructor names from input without control.

An allowlisted approach:

~~~js
const HANDLERS = Object.freeze({
  email: validateAndHandleEmail,
  sms: validateAndHandleSms
});

function dispatchMessage(input, principal) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      typeof input.kind !== "string" ||
      !Object.hasOwn(HANDLERS, input.kind)) {
    throw new Error("Unsupported message kind");
  }

  // Each handler performs schema validation and authorization.
  return HANDLERS[input.kind](input, principal);
}
~~~

The snippet assumes handlers are developer-written functions, not dynamic module paths. Using `Object.hasOwn` avoids querying inherited properties; for complex maps, a `Map` with fixed keys can be used.

## 10. JavaScript: Type Allowlist Defense Does Not Replace Prototype Protection

JSON data may contain keys like:

~~~json
{
  "kind": "email",
  "__proto__": {"isAdmin": true},
  "message": "Hi"
}
~~~

That `JSON.parse` does not alter `Object.prototype` on its own means parsing itself is not yet prototype pollution. However, subsequent code performing an **unsafe deep merge** into a target object can cause vulnerabilities depending on the library and version.

Control measures:

- Do not merge raw objects onto configurations, users/sessions, or privileged instances.
- Construct a new DTO from **known keys**, rather than copying all fields.
- Reject unexpected properties per contract when appropriate.
- If an arbitrary dictionary is needed, explicitly define forbidden keys or use a prototype-less map per API.
- Do not trust `kind`/`role`/`constructor` fields as business privileges.
- Keep serialization/merge libraries updated and test special keys inside nested objects.

A type allowlist solves **dynamic type selection**, whereas prototype pollution involves **object property semantics**; protect each boundary properly.

## 11. Explicit Mapping in JavaScript: Creating a Narrow DTO

~~~js
function expectPlainObject(v) {
  if (v === null || typeof v !== "object" ||
      Array.isArray(v)) {
    throw new Error("Expected object");
  }
  return v;
}

function requireText(v, min, max) {
  if (typeof v !== "string" ||
      v.length < min || v.length > max ||
      /[\u0000-\u001F\u007F]/u.test(v)) {
    throw new Error("Invalid text");
  }
  return v;
}

function parseNotification(input) {
  const root = expectPlainObject(input);

  if (root.kind === "email") {
    for (const key of Object.keys(root)) {
      if (!["kind", "recipient", "message"].includes(key)) {
        throw new Error("Unexpected field");
      }
    }

    return Object.freeze({
      kind: "email",
      recipient: requireText(root.recipient, 3, 254),
      message: requireText(root.message, 1, 500)
    });
  }

  if (root.kind === "sms") {
    for (const key of Object.keys(root)) {
      if (!["kind", "phone", "message"].includes(key)) {
        throw new Error("Unexpected field");
      }
    }

    return Object.freeze({
      kind: "sms",
      phone: requireText(root.phone, 8, 20),
      message: requireText(root.message, 1, 160)
    });
  }

  throw new Error("Unsupported kind");
}
~~~

This is an **illustration of a two-type/shape allowlist**, not a complete email/phone validator. Arbitrary objects sent by input are **not** used directly as domain commands; the parser constructs a new object containing only approved fields. The business handler still needs to verify the principal, quotas, recipient policy, and side effects.

## 12. A Type Allowlist Must Be "Default Deny," Not a Denylist

A denylist typically looks like:

~~~text
Disallow class A
Disallow class B
Disallow class C
Allow every other class
~~~

It easily fails because:

- New dependencies can introduce classes with sensitive behavior.
- Many aliases, inner classes, proxies, arrays, or wrappers exist.
- A class harmless in isolation can participate in a complex **object graph**.
- The type resolver may normalize class names differently from the validator.
- Class loaders/plugins can load classes at runtime.
- Security patches or library upgrades can alter behavior.
- Enumerating every gadget/hook path is exceedingly difficult.

A proper allowlist:

~~~text
From external sources, accept only:
  EmailRequestDto
  SmsRequestDto

Every other type:
  Reject
~~~

**Avoid overly broad allowlists** like `com.company.*` if that package also contains services, configs, helpers, file/network handlers, or arbitrary subtypes. "Belonging to our own package" does not prove a class is safe to deserialize.

## 13. Java/Jackson: Fixed DTOs Need No Dynamic Class Names

For a JSON API with a single shape, prefer defining a fixed record/DTO:

~~~java
public record EmailRequest(
    String recipient,
    String message
) {}
~~~

And deserialize directly:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
);

EmailRequest dto = mapper.readValue(jsonBytes, EmailRequest.class);
~~~

In this example:

- The target type `EmailRequest.class` is decided by code.
- No `@class`, `$type`, or user-supplied fully qualified class name is needed.
- Unknown fields are rejected per the chosen configuration.
- Post-parse validation must still verify non-null, email format, length, quotas, and caller permissions.
- **Do not enable default typing or global polymorphic type resolvers** just to deserialize this DTO.

If an API requires authentication and multiple command types, define separate concrete DTOs per endpoint; do not let one generic deserialization endpoint instantiate any domain service from input.

## 14. Jackson: Explicit Mapping from Kind to DTO

If polymorphism is truly needed, use **two stages**: read the JSON tree, then select from a code-owned registry.

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public record EmailDto(String kind, String recipient, String message) {}
public record SmsDto(String kind, String phone, String message) {}

public Object parseKnownNotification(byte[] jsonBytes) throws Exception {
    ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

    JsonNode root = mapper.readTree(jsonBytes);
    if (root == null || !root.isObject()) {
        throw new IllegalArgumentException("Expected JSON object");
    }

    JsonNode tag = root.get("kind");
    if (tag == null || !tag.isTextual()) {
        throw new IllegalArgumentException("Missing kind");
    }

    return switch (tag.asText()) {
        case "email" -> mapper.treeToValue(root, EmailDto.class);
        case "sms"   -> mapper.treeToValue(root, SmsDto.class);
        default -> throw new IllegalArgumentException("Unknown kind");
    };
}
~~~

`Object` is the return type in the example to focus on mapping; in a real application define an **interface/sealed domain result** and separate request DTOs from domain entities. The example DTOs use Java records and a Jackson version supporting records.

Additional requirements:

1. Enforce an **input byte limit before calling `readTree`**.
2. Apply **nesting/number/length constraints** appropriate to the Jackson version.
3. Validate the contents of each DTO: knowing it is an `EmailDto` is not enough.
4. Check authorization in the corresponding handler; `kind="sms"` does not grant permission to send SMS.
5. Every case outside the registry must be rejected, with no `Class.forName(tag)` fallback.

This approach lets code review show the exact **two types that can be created**.

## 15. Jackson Polymorphism: Register Only Concrete Subtypes

Jackson supports type discriminators using **business names**, without requiring type IDs to be class names. Example:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = EmailCommand.class, name = "email"),
    @JsonSubTypes.Type(value = SmsCommand.class, name = "sms")
})
public interface NotificationCommand {}

public record EmailCommand(String recipient, String message)
    implements NotificationCommand {}

public record SmsCommand(String phone, String message)
    implements NotificationCommand {}
~~~

Here `kind` is mapped according to **names defined in code**. If a type ID is undeclared, the deserializer must **fail closed**; avoid configuring a fallback to an overly broad default class or ignoring unknown subtypes and treating them as success.

Principles:

- Prefer `JsonTypeInfo.Id.NAME` with a **finite set of names**, rather than `Id.CLASS`/`Id.MINIMAL_CLASS` from untrusted payloads.
- Do not call `activateDefaultTyping(...)` on untrusted JSON merely to support a few subtypes.
- Do not let classpath scanning/plugin registries auto-register all subtypes without review.
- If using `PolymorphicTypeValidator`, understand exactly which types it checks and where; overly broad package prefixes or base-type predicates can admit unintended classes.
- Test **nested polymorphic fields** and unknown type names with regression tests.
- Do not treat annotations as sufficient data security: validate values and permissions after parsing.

## 16. Why Must Jackson Default Typing Be Strictly Controlled?

A codebase might enable global polymorphic typing to conveniently store/restore object graphs. The major risk is that external data can influence **the runtime class name or subtype** selected by the resolver.

Design anti-pattern:

~~~text
Input JSON containing type metadata
    ↓
Global polymorphic type resolution
    ↓
Instantiate class across broad package/classpath
    ↓
Deserialization hooks or unintended behavior
~~~

Reduce risk by **not accepting arbitrary class names** and using finite DTOs/unions. When a legacy system must deserialize polymorphic objects:

1. Isolate into endpoints/fields with the smallest possible set of DTOs.
2. Use code-defined type tags; never trust raw class names.
3. Enable an explicit subtype allowlist + validator for the specific library/version.
4. Verify enforcement on arrays/lists/maps and nested objects, not just root.
5. Limit depth, token count, string length, numeric length, and bytes.
6. Test unknown type IDs, out-of-allowlist classes, and version migrations.
7. Monitor dependency vulnerabilities and minimize the runtime classpath.

You cannot claim a string prefix like `com.company.safe` always guarantees safety: child classes, proxies, subclasses, and dependency changes can expand the object graph unintentionally.

## 17. Java Native Serialization: ObjectInputFilter Is a Risk-Reduction Layer

Java `ObjectInputStream` can construct an **object graph** from a binary serialized stream. For untrusted sources, prefer **not using Java native serialization**; choose JSON/CBOR/Protobuf with fixed DTOs/schemas.

When legacy stream support is unavoidable, filters like `ObjectInputFilter` (on supporting Java versions) can restrict classes and complexity.

Illustrative policy pattern:

~~~java
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.util.Set;

final Set<Class<?>> allowedTypes = Set.of(
    SafeMessage.class,
    String.class,
    Integer.class
);

ObjectInputFilter filter = info -> {
    if (info.depth() > 20 ||
        info.references() > 1000 ||
        info.streamBytes() > 1_048_576 ||
        info.arrayLength() > 1000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> c = info.serialClass();
    if (c == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }

    while (c.isArray()) {
        c = c.getComponentType();
    }

    if (c.isPrimitive() || allowedTypes.contains(c)) {
        return ObjectInputFilter.Status.ALLOWED;
    }
    return ObjectInputFilter.Status.REJECTED;
};

try (ObjectInputStream in = new ObjectInputStream(inputStream)) {
    in.setObjectInputFilter(filter);
    Object value = in.readObject();
    // Still verify root type, schema, and business permissions.
}
~~~

**Extremely important limitations:**

- This is an **educational example**, not a complete production filter for arbitrary object graphs. Library classes, proxies, arrays, recursion, references, and custom serialization hooks must be analyzed for each real stream.
- `serialClass()==null` and primitive/array metadata must be understood per JDK documentation; `UNDECIDED` does not equate to a sufficiently strict overall allowlist policy.
- Being in the allowlist **does not guarantee `readObject`, `readResolve`, or related hooks are side-effect-free**.
- Class filtering and quotas are only **defense in depth** for a format with an inherently large surface; **migrating the protocol off Java native object serialization** is safer.

Do not arbitrarily use broad package wildcard patterns just to make tests pass easily.

## 18. Python JSON: Strict Discriminator Mapping

Python can use `json.loads` to read primitive structures, then convert them into registered dataclasses.

~~~python
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class EmailDto:
    recipient: str
    message: str

@dataclass(frozen=True)
class SmsDto:
    phone: str
    message: str

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_notification(raw: str):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 16_384:
        raise ValueError("Payload too large")

    data = json.loads(
        raw,
        object_pairs_hook=no_duplicate_keys,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("Non-standard number")
        ),
    )

    if not isinstance(data, dict):
        raise ValueError("Expected object")

    kind = data.get("kind")

    if kind == "email":
        if set(data) != {"kind", "recipient", "message"}:
            raise ValueError("Unexpected fields")
        if not isinstance(data["recipient"], str):
            raise ValueError("Invalid recipient")
        if not isinstance(data["message"], str):
            raise ValueError("Invalid message")
        return EmailDto(data["recipient"], data["message"])

    if kind == "sms":
        if set(data) != {"kind", "phone", "message"}:
            raise ValueError("Unexpected fields")
        if not isinstance(data["phone"], str):
            raise ValueError("Invalid phone")
        if not isinstance(data["message"], str):
            raise ValueError("Invalid message")
        return SmsDto(data["phone"], data["message"])

    raise ValueError("Unknown kind")
~~~

The example blocks unknown tags and unexpected fields, preventing input from choosing a Python class via `module.ClassName`.

**Not yet sufficient for production:** Email/phone format, message length, recursion/depth/time/resource constraints, server authorization, and error handling must still be enforced. JSON can hold a large nested tree even when bytes are bounded; do not rely solely on `len` and skip all other limits. `parse_constant` in the example only illustrates rejecting non-standard `NaN`/`Infinity` rather than silently accepting them.

## 19. PyYAML: SafeLoader Differs from a Business Allowlist

YAML supports richer representations than JSON, including **tags, anchors, and aliases**. Some loaders can instantiate Python objects by class/tag; do not use arbitrary loaders for untrusted YAML.

~~~python
import yaml

raw = """
kind: email
recipient: user@example.test
message: Hello
"""

data = yaml.safe_load(raw)
~~~

`safe_load` uses a loader aimed at basic YAML data types, without permission to instantiate arbitrary Python classes via unsafe tags. However, **it does not tell you** whether `kind` is in the business allowlist, how long `message` is, whether duplicate keys exist, or whether nested aliases fit within quotas.

For untrusted YAML:

1. Prefer JSON if YAML features are unnecessary.
2. Use a safe loader and keep the library updated.
3. Set limits on bytes, nesting, aliases, and time/memory.
4. Reject application-specific object tags if disallowed by the contract.
5. After constructing maps/lists/scalars, **run schema/type allowlists** just as with JSON.
6. Never invoke dynamic imports or class constructors driven by YAML tags.

**SafeLoader restricts parser capabilities**; it does not replace business type policies and action permissions.

## 20. Python Pickle: Do Not Treat a Restricted Class List as "Safe Pickle"

Python `pickle` is a serialization format capable of reconstructing object graphs and invoking many Python runtime mechanisms. **Untrusted pickle data should not be passed into `pickle.loads`/`Unpickler.load`**.

Pattern to avoid:

~~~python
import pickle

# UNSAFE with data from requests, partners, or untrusted files.
object_from_client = pickle.loads(untrusted_bytes)
~~~

For legacy systems, overriding `Unpickler.find_class` to allow only a few globals is sometimes proposed. **Do not claim this is a general-purpose sandbox for external pickle data**: allowed object/hook types, callables, extensions, graph complexity, semantics, and dependency changes still require analysis. Even an "allowed" class may exhibit behavior unsuitable for construction from attacker-chosen bytes.

Preferences:

- Reject pickle from untrusted parties.
- Migrate payloads to JSON/typed schemas or an appropriate data-only format.
- If legacy migration is needed, process in an isolated environment with authenticated data sources, quotas, and dedicated verification procedures.
- Never use a signature/secret as an excuse to skip graph, version, and resource policy checks.
- For persisted pickle files on local disk, still analyze who has write access to that file/cache/backup.

**The strongest boundary is refusing to decode native executable serialization from external parties**, rather than trying to make all Python classes "safe" via a denylist.

## 21. .NET: System.Text.Json Polymorphism with Declared Subtypes

A C# example using explicit derived-type metadata for `System.Text.Json` on supporting .NET versions:

~~~csharp
using System.Text.Json;
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "$kind")]
[JsonDerivedType(typeof(EmailDto), "email")]
[JsonDerivedType(typeof(SmsDto), "sms")]
public abstract record NotificationDto;

public sealed record EmailDto(string Recipient, string Message)
    : NotificationDto;

public sealed record SmsDto(string Phone, string Message)
    : NotificationDto;

// json must stay within size and schema limits.
NotificationDto? dto =
    JsonSerializer.Deserialize<NotificationDto>(json);
~~~

Derived types are **registered in code**, rather than taking assembly/type names from untrusted JSON. Fallback/unknown discriminator handling can vary across versions/options: **test that unknown `$kind` is rejected** under the exact deployed configuration; do not auto-expand the registry via assembly scanning.

Also required:

- Check field types, required fields, ranges/lengths, and unknown keys.
- Enforce depth/byte limits and request quotas.
- Enforce principal and action authorization once the kind is known.
- Do not enable polymorphic deserialization across all domain entities just for one union request.
- Avoid returning full exception/type names to the client.

If using **Newtonsoft.Json**, do not enable `TypeNameHandling.All` or similar dynamic type metadata modes for untrusted JSON. Custom serialization binders/known types are only part of a policy; prefer fixed DTOs and explicit mapping.

## 22. PHP, Ruby, and Other Native Object Formats

Several ecosystems have native serialization tied to object lifecycles:

- PHP `unserialize`: object instantiation and magic methods like `__wakeup`/`__destruct` can have side effects depending on the class.
- Ruby `Marshal.load`: should not be called on untrusted input.
- Java native `ObjectInputStream`: broader than a fixed data schema.
- Python pickle: not a data-only parser.
- XML object serializers capable of creating known/derived types depending on configuration.

PHP offers options like `allowed_classes`, yet this **does not turn a native object format into a solid sandbox** for external data; magic methods, nested structures, and resource exhaustion still matter.

Cross-language preference: **JSON/CBOR/Protobuf or data-only formats + fixed types/schemas + validation + authorization**. These formats also require limits and maintained parser implementations; "data-only" does not exempt them from DoS or business logic abuse.

## 23. XML, SOAP, and Known Types

With XML serialization, an application may accept a fixed DTO or a **known-types collection**. When XML/schema permits a type discriminator, do not let client-supplied raw class names/namespaces select arbitrary implementations.

Distinguish clearly:

- **Type allowlist**: which classes/contracts may be materialized?
- **XML parser policy**: are external entities/DTDs/XXE allowed?
- **Schema validation**: do XML elements and attributes match the contract?
- **Resource limits**: nesting, entity expansion, bytes, and time.
- **Authorization**: what is the caller permitted to do after parsing?

An XML serializer with known types still does not solve **XXE** if the underlying XML parser is configured insecurely. Conversely, disabling XXE does not restrict the type graph on its own.

## 24. Nested Polymorphism: Root-Level Allowlist Is Not Enough

A payload may have a valid top-level shape:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Hi",
  "attachments": [
    {"type": "file", "id": "f_123"}
  ]
}
~~~

If `attachments` can hold arbitrary objects and the library uses `List<Object>`, dynamic type metadata, or generic converters, allowlisting the root `EmailDto` **does not guarantee nested types are safe**.

At every field:

- Are subtypes needed? If not, use a **concrete DTO**.
- If there is a union, define the tag/value set for that union.
- Parse all list/map elements against concrete schemas.
- Do not allow object graphs with arbitrary `Class`, `Object`, interfaces, or plugin type resolvers.
- Nested discriminators do not inherit authority from the root type; verify them individually.
- Check total nodes, depth, list lengths, and reference counts if the format supports graphs.

An API claiming to "accept only EmailDto" while leaving `options: Map<String,Object>` and loading plugins from values can still reopen dynamic behavior downstream.

## 25. Object Graphs and Pathways to Side Effects

Serialization is not merely extracting individual field values. Some runtime formats can construct an **object graph** involving references, subtypes, collections, custom constructors, and lifecycle hooks.

Example areas to evaluate:

~~~text
Root: MessageDto
 ├── recipient: String
 ├── context: ConfigDto
 │    ├── headers: Map<String, String>
 │    └── retryPolicy: RetryPolicyDto
 └── attachments: List<AttachmentDto>
      ├── FileAttachmentDto
      └── LinkAttachmentDto
~~~

If a library instantiates nested objects from class names inside the payload, an allowlist checking only the **root class** fails to stop unwanted subtypes inside `context`, `retryPolicy`, or `attachments`.

**Inspect every node/field**:

1. Is it the expected type?
2. Does it belong to the reviewed subtype set?
3. Are there getters/setters/callbacks/constructors with side effects?
4. Is there an abnormal reference graph such as cycles or excessive object counts?
5. Could it create an unintended capability like a filesystem/network handle?
6. Are any tools using reflection or dynamic dispatch after parsing?

A class safe only with code-constructed objects is not necessarily safe with **arbitrary attacker-controlled field state**.

## 26. Why Package Prefixes and Base-Class Inheritance Can Be Too Broad

Two seemingly reasonable allowlists that may not be tight enough:

~~~text
Allow every class under com.example.application
Allow every subtype of BaseCommand
~~~

Within the same package/base type there may exist:

- Internal-only subclasses that the API should never expose.
- Experimental or backward-compatibility types still sitting on the classpath.
- Framework-generated proxies/adapters.
- Domain entities carrying lifecycle hooks, callbacks, or service references.
- A new type added during a dependency upgrade without threat-model review.

A safer registry:

~~~text
wire kind="email"  -> com.example.api.EmailRequestDto
wire kind="sms"    -> com.example.api.SmsRequestDto
other wire kind    -> REJECT
~~~

If a runtime subtype validator must be used, verify **exact permitted types**, not merely a predicate checking whether a class subclasses a very broad base class. With dynamic plugins, separate **permission to install plugins** from **permission to submit data**; client data cannot add new implementations into the allowlist.

## 27. A Type in the Allowlist Does Not Mean the Object Is Authorized

Suppose two command types are both allowed:

~~~text
CreateReportDto
DeleteReportDto
~~~

A regular user may be permitted to create reports yet **prohibited from deleting** someone else's report.

After deserialization:

~~~mermaid
flowchart TD
  A["Known DTO type"] --> B["Validate data and resource IDs"]
  B --> C{"Is caller authorized for this action?"}
  C -->|"No"| D["Reject / audit safe metadata"]
  C -->|"Yes"| E["Execute fixed business handler"]
~~~

Defenses needed:

- Authenticate the request or verify producer identity.
- Authorize by `principal + tenant + resource + action`.
- Never take role/owner from input and trust it as server authority.
- Never treat a valid class/tag value as proof that the user holds the capability.
- Never let a DTO trigger side effects in its constructor; execute only in the post-authorization handler.
- Apply per-action rate limits and quotas.

**A type allowlist restricts which object classes can be instantiated, not a list of commands everyone is allowed to execute.**

## 28. Mass Assignment, Unknown Fields, and Nullable Values

A valid DTO type can still contain fields that the client should not modify:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "Hello",
  "ownerId": "other-user",
  "approved": true
}
~~~

If the deserializer pours all fields into a **domain entity** and saves it to the database, that can constitute **mass assignment/overposting**, not only type injection.

Defenses:

1. **Request DTOs differ from domain entities**; map only editable fields.
2. Reject or ignore unknown fields per an intentional contract; for security-sensitive APIs, failing closed is usually easier to audit.
3. Check required fields, `null`, empty strings, enums, and numeric ranges.
4. Never trust client-supplied `ownerId`, `role`, `permissions`, `approved`.
5. Server-managed fields must be computed only after authentication/authorization.
6. Check nested objects, not only root fields.

An allowlist can be very short and still suffer dangerous mass-assignment logic if the DTO includes unchecked privileged fields.

## 29. Duplicate Keys, Aliases, and Type Discriminator Ambiguity

JSON parsers can have differing policies for **duplicate keys**:

~~~json
{
  "kind": "email",
  "kind": "sms",
  "message": "Hello"
}
~~~

If the gateway, validator, logger, and deserializer pick **different values** for the same key, inconsistencies can arise between what was checked and what executes.

Policies should define:

- Reject duplicate keys in the parser when input is untrusted and the contract requires unique keys.
- The `kind` discriminator has **one canonical representation**.
- Enum values have explicit case sensitivity; do not auto-trim/normalize after checking.
- Do not trust loose aliases such as `type`, `$type`, `@class`, `class` unless part of the protocol.
- No fallback from an unknown kind to a "similar" concrete class.
- If using JSON Schema or Protobuf `oneof`, verify policies for **unknown fields/variants** and exact versions.

**The same byte stream must be interpreted with identical semantics across all defense layers.**

## 30. Versioning: Evolving the Allowlist with the API Contract

An API may support:

~~~json
{"schemaVersion": 1, "kind": "email", "recipient": "...", "message": "..."}
~~~

Later adding a new subtype:

~~~json
{"schemaVersion": 2, "kind": "push", "deviceId": "...", "message": "..."}
~~~

Do not automatically allow all classes when a new version appears. Safe process:

1. Document **version -> kind -> DTO schema**.
2. Add new types only after code review, security review, owner sign-off, and tests.
3. If API v1 does not accept `push`, continue rejecting it in v1.
4. Do not use a broad `defaultImpl` to "support all future types."
5. When producers/consumers differ in version, maintain explicit migration logic and fail closed where unknown.
6. Sunset old types after the compatibility window and remove them from the allowlist once unused.
7. Log unknown tags with **bounded error codes and type labels**, without dumping sensitive payloads.

Stable type aliases allow refactoring internal classes without forcing public payloads to carry package/class names.

## 31. Resource Limits: An Allowlist Does Not Prevent Deserialization DoS

Even valid objects can consume massive resources:

~~~json
{
  "kind": "email",
  "recipient": "user@example.test",
  "message": "very many characters..."
}
~~~

Cases to examine:

- Oversized payload bytes or deep JSON nesting.
- Lists with millions of elements even when element types are valid.
- References/cycles in native object graphs.
- YAML aliases/anchors producing hard-to-process structures.
- Overly long strings/numbers, expensive regex validation.
- Recursive schemas or custom validators lacking depth limits.
- Many concurrent requests leading to memory/CPU exhaustion.
- Pre-parse compression/decompression causing size inflation.

A multi-layered policy:

| Layer | Example Limits |
| --- | --- |
| Gateway/HTTP | Content-Length/body bytes/timeouts |
| Parser | Depth, token count, string/number lengths |
| Deserializer | Array length, node/ref count, allowed types |
| DTO validator | Field max lengths, item counts, regex complexity |
| Business handler | Rate limits, quotas, processing time |
| Queue consumer | Message size, retry budget, dead-letter policy |
| Logs | Do not log raw payloads/tokens; bound lengths |

Thresholds must match business needs and infrastructure, rather than copying a fixed number across every API. **Reject early** before allocating large objects whenever possible.

## 32. Serialization Formats and Data Signatures

Signed/HMAC payloads or TLS transport can protect **origin/integrity** at certain boundaries, yet they do not by themselves guarantee:

- The type is in the allowlist.
- The sender is authorized to perform that action.
- The content is valid under the current schema version.
- The object graph will not cause resource exhaustion.
- Libraries/dependencies are free of vulnerabilities.
- Message replay is prevented when business logic requires it.

When a trusted microservice is compromised, a service-identity signature still does not make arbitrary serialized objects safe. The type allowlist should be tied to **the receiver's contract**, not merely trust in the transport channel.

For direct user data, avoid trying to use signed native serialization in place of a simple JSON API. **Avoiding capability-rich formats is an architectural choice**, not merely a filter.

## 33. Queues, Caches, and Stored Deserialization: Second-Order Risks

An easily missed chain:

~~~text
User-controlled JSON
   ↓
API performs relatively broad validation
   ↓
Message queue / DB / cache / object storage
   ↓
Worker uses generic deserializer
   ↓
Worker holds broader filesystem/network privileges than the API
~~~

Intermediate stored data **does not become trusted**. For each consumer:

- Define a schema and allowlist **specific to the message types that consumer accepts**.
- Do not deserialize binary objects from a queue shared by multiple tenants/producers.
- Authenticate producers if applicable; still apply schema/permission checks at the consumer.
- Separate high-privilege workers from external data parsing through appropriate architecture.
- Never use a `kind` field directly as a job class name or dynamic module import.
- Maintain retry budgets and quarantine/dead-letter queues for unknown types and malformed messages.
- During schema version upgrades, deploy/migrate systematically; never open wildcard types to silence queue errors.

This is an example of **second-order injection**, not merely a flaw in the initial request handler.

## 34. Failure Mode: Parser Errors Must Fail Closed

An implementation must not do:

~~~text
Unknown type
    ↓
Fallback to Object / any
    ↓
Try reflection / instantiate by name
    ↓
Proceed anyway
~~~

A clearer approach:

~~~text
Unknown kind / invalid schema / resource limit
    ↓
Reject request or quarantine message
    ↓
Return generic error
    ↓
Log bounded metadata and correlate trace
    ↓
No object side effects, no partial business action
~~~

In real applications:

- Deserialization exceptions must not return raw stack traces/class names to clients.
- Do not log full payloads containing PII, secrets, or malicious data.
- Do not infinitely retry messages with invalid schemas.
- If using transactions, roll back state/side effects on validation failure.
- For batches, explicitly define whether to reject the entire batch or individual records; avoid silent partial processing.
- Never treat `null`, default-constructed instances, or unknown enums as valid commands.

## 35. Evaluating Package/Plugin Registries During Dependency Upgrades

When adding a library or plugin:

1. Does it automatically register new subtypes or type aliases?
2. Does it alter default typing, deserializer hooks, or module discovery?
3. Does an allowlisted base class gain new concrete subclasses?
4. Do classes containing file/network/process/reflective side effects appear in the graph?
5. Do JSON/YAML/XML/parser dependencies have advisories requiring updates?
6. Is `ObjectInputFilter` or a custom converter still applied across all code paths?
7. Is there a bypass when switching to arrays/maps/nullable fields?
8. Does legacy data version migration open an unexpected type fallback?
9. Do other workers read the same payload using differently configured libraries?
10. Do tests confirm unknown types are still rejected on the deployed runtime version?

**A type allowlist is a contract that must be maintained**, not a list written once and permanently safe.

## 36. JavaScript Unit Tests: Accepting Only Two Types

Using `parseNotification` from section 11:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts only the two registered kinds", () => {
  const email = JSON.parse(
    '{"kind":"email","recipient":"u@example.test","message":"Hi"}'
  );

  assert.deepEqual(parseNotification(email), {
    kind: "email",
    recipient: "u@example.test",
    message: "Hi"
  });

  const sms = JSON.parse(
    '{"kind":"sms","phone":"+84900000000","message":"Hello"}'
  );

  assert.deepEqual(parseNotification(sms), {
    kind: "sms",
    phone: "+84900000000",
    message: "Hello"
  });
});

test("rejects unknown kind", () => {
  for (const kind of [
    "", "file", "process", "Email", "EMAIL", "../plugin"
  ]) {
    assert.throws(() =>
      parseNotification({kind, recipient: "x", message: "Hi"})
    );
  }
});

test("rejects non-object and wrong field types", () => {
  for (const input of [
    null,
    [],
    "email",
    {kind: "email", recipient: 123, message: "Hi"},
    {kind: "sms", phone: {}, message: "Hi"}
  ]) {
    assert.throws(() => parseNotification(input));
  }
});

test("rejects extra fields", () => {
  assert.throws(() => parseNotification({
    kind: "email",
    recipient: "u@example.test",
    message: "Hi",
    approved: true
  }));
});
~~~

These are **shape/type allowlist** tests. Production also requires tests for email/phone validation, authorization, quotas, and very large or deeply nested data.

## 37. Regression Tests: Class-Like Metadata and Prototype Keys

Tests should verify input cannot trigger dynamic type lookup:

~~~js
test("does not trust class names in payload", () => {
  const input = JSON.parse(
    '{"kind":"email","recipient":"u@example.test",' +
    '"message":"Hi","@class":"other.Class"}'
  );
  assert.throws(() => parseNotification(input));
});

test("does not accept unexpected prototype-like keys", () => {
  const input = JSON.parse(
    '{"kind":"email","recipient":"u@example.test",' +
    '"message":"Hi","__proto__":{"isAdmin":true}}'
  );
  assert.throws(() => parseNotification(input));
});

test("does not dynamic-import unknown kinds", () => {
  const input = {
    kind: "../internal",
    recipient: "u@example.test",
    message: "Hi"
  };
  assert.throws(() => parseNotification(input));
});
~~~

Here the string `@class` is merely a data field; danger begins if code delegates authority to resolve/instantiate based on that field. There is no need to use real gadget classes or harmful payloads to verify rejection logic.

For Java/Python/.NET, an equivalent test suite must run against the **actual running serializer/deserializer**, rather than extrapolating from JavaScript tests.

## 38. Type Allowlist Testing Matrix

| Category | Input / Condition | Expected Outcome |
| --- | --- | --- |
| Fixed DTO | Schema-valid JSON | Creates only expected DTO |
| Known tag | `kind=email` | Creates only Email DTO |
| Known tag | `kind=sms` | Creates only SMS DTO |
| Unknown tag | `kind=file` | Reject |
| Type case | `Email` differs from `email` | Do not auto-alias unless allowed by contract |
| Class metadata | `@class=other.Class` | No arbitrary class resolution |
| Class metadata | `$type=other.Assembly` | No dynamic instantiation |
| Fallback | Unknown subtype | Reject, no `Object/any` |
| Nested type | Known root, unknown attachment type | Reject |
| Collection | List item of wrong type | Reject |
| Unexpected fields | `isAdmin`, `approved`, `ownerId` | No mass assignment |
| Wrong fields | Object instead of string | Reject |
| Null | Missing/nullable fields | Enforce required/optional contract |
| Duplicate keys | Two `kind` fields | Reject or enforce consistent policy |
| Prototype keys | `__proto__`, `constructor` | Do not merge causing prototype pollution |
| Unknown enum | Unsupported value | Reject |
| Bytes | Oversized payload | Reject before parsing |
| Depth | Overly deep nesting | Bounded |
| Array length | Overly long list | Reject |
| Graph refs | Too many references/cycles | Bounded if format supports graphs |
| Native serialization | Out-of-allowlist class | Reject or refuse format |
| YAML | Unsafe object tags | No arbitrary object instantiation |
| Versioning | v2 tag on v1 API | Reject or explicit migration |
| Queue | Unknown type in message | Quarantine/dead-letter, no infinite retries |
| Authorization | User lacks permission for known command | Reject action |
| Library update | Registry/typing changes | Regression tests PASS |

This table shows that **a type allowlist is just one pillar among many boundaries**. Checking types accurately while neglecting permissions, quotas, or nested data still leaves vulnerabilities.

## 39. Anti-Patterns to Detect

| Anti-Pattern | Risk |
| --- | --- |
| `Class.forName(request.type)` | Raw input controls runtime class |
| `import_module(payload.module)` | Data-driven dynamic import |
| `pickle.loads(untrusted)` | Native object graph/hook execution risk |
| `ObjectInputStream.readObject()` from request | Untrusted Java native serialization |
| Global Jackson default typing | Opens class selection beyond the few needed DTOs |
| Newtonsoft `TypeNameHandling.All` on external JSON | Dynamic type metadata |
| YAML unsafe loader on external input | Object tag instantiation |
| `com.company.*` allowlist | Too many classes permitted |
| Accepting all subclasses of a broad base class | May admit subtypes outside the business contract |
| Checking only root type | Nested polymorphic types remain overlooked |
| Unknown kind falls back to default class | Fails open |
| Domain entity used directly as request DTO | Mass assignment |
| Allowing user-supplied `ownerId` | Authorization bypass |
| No depth/byte checks | Resource exhaustion |
| Producer signed so schema validation skipped | Trusted channel does not verify data semantics |
| Parse unknown type then merely log warning | Side effects may already occur before rejection |
| Falling back to generic reflection factory on error | Loses default-deny |

## 40. Self-Analysis Scenarios

**Scenario A — API only needs EmailRequest yet enables global default typing.**

*Analysis:* Subtype selection authority is unnecessary; deserialize into a fixed DTO, disable dynamic type resolvers, and validate values.

**Scenario B — Kind is used as a package/class name.**

*Analysis:* Even if the tag "looks like an enum," dynamic `Class.forName` still lets input pick the type. Use a finite mapping `email -> EmailDto`, `sms -> SmsDto`.

**Scenario C — Allowlisting only `BaseCommand`.**

*Analysis:* Can accidentally admit every subclass, including internal ones; require exact approved concrete types per API contract.

**Scenario D — Root DTO is valid, yet nested `options` is an arbitrary object.**

*Analysis:* The object graph still allows polymorphism or dynamic dispatch in the nested field. Enforce nested schema/type allowlists.

**Scenario E — Python pickle comes from cache.**

*Analysis:* Cache may be writable by others or compromised. Do not treat storage location as proof that a payload is safe to deserialize; prefer a data-only format.

**Scenario F — YAML `safe_load` produces a dict containing `kind=delete`.**

*Analysis:* Safe loader restricts Python object tags; it does not block unauthorized business commands. Use schema + type allowlist + authorization.

**Scenario G — Jackson `@JsonSubTypes` locks down two tags, yet a user sends an unauthorized SMS.**

*Analysis:* Valid type, unauthorized action. The backend must check principal/recipient/quotas.

**Scenario H — Signed message from a partner.**

*Analysis:* The signature authenticates the source, yet the consumer still needs schema, allowlist, version, permission, and resource-limit checks.

**Scenario I — Software is upgraded and gains a new subtype.**

*Analysis:* The registry must not auto-expand without review; run unknown-type regression tests and update mappings deliberately.

**Scenario J — Duplicate `kind` keys.**

*Analysis:* Parsers/validators may interpret differently. Reject duplicates or use one canonical parse result as the source for both validation and execution.

**Scenario K — Payload has 200 levels of nested objects, all of valid types.**

*Analysis:* An allowlist does not stop DoS. Depth, byte, node, array-length, and timeout limits are needed.

**Scenario L — Deserialize then assign all fields onto a User entity.**

*Analysis:* This is mass assignment. Map from reviewed DTOs and keep privileged fields server-managed.

## 41. Implementation and Review Checklist

- [ ] Separate data input from authority to instantiate runtime classes.
- [ ] If only one shape is needed, use a **fixed DTO** and do not enable polymorphic typing.
- [ ] If a union is needed, the type discriminator is a **stable enum tag**, not a class name.
- [ ] Allowlist contains **exact approved concrete types**, rejecting unknown ones by default.
- [ ] Do not let untrusted input load modules/classes/plugins or pick constructors.
- [ ] Do not substitute denylists or broad package prefixes for an allowlist.
- [ ] Check all nested polymorphic fields, arrays, maps, and references.
- [ ] Unknown tags, wrong case, undeclared aliases, and invalid nullables fail closed.
- [ ] Schema defines required/optional fields, unknown keys, duplicate keys, lengths, and ranges.
- [ ] Request DTOs are separated from domain entities; do not mass-assign roles/owners/permissions.
- [ ] Enforce byte/depth/node/ref/array limits and per-action quotas.
- [ ] Native object formats such as pickle, Java ObjectInputStream, and PHP unserialize are avoided for untrusted data wherever possible.
- [ ] If legacy mandates native object formats, filters are **defense in depth**, requiring isolation, class graph review, and a migration plan.
- [ ] Safe YAML/XML parsers are configured properly, yet business type allowlists remain separate.
- [ ] .NET/Java/Python/JS serializers maintain registries/known types per API contract.
- [ ] When upgrading dependencies, inspect subtype discovery, type metadata, and default typing.
- [ ] Do not trust queue/cache/DB/partner/AI outputs solely because they reside in internal infrastructure.
- [ ] Verify producer identity/signatures when applicable without skipping schema/permission checks.
- [ ] Backend checks principal, tenant, resource, and action **after parsing**.
- [ ] Handlers with side effects execute only after validation/authorization.
- [ ] Test known types, unknown types, nested unknowns, class-like metadata, and mass assignment.
- [ ] Test duplicate tags, non-standard numbers, nulls, control characters, and Unicode.
- [ ] Test resource exhaustion, malformed input, and failure without side effects.
- [ ] Log errors using bounded metadata, without dumping raw secrets/payloads.
- [ ] Maintain clear versioning/migration without wildcard fallbacks for compatibility.
- [ ] Maintain regression tests on production serializer/runtime/framework versions.

## 42. Key Takeaways

- **A type allowlist in deserialization** is a code-controlled set of **types permitted to be created from external data**, not a list of "safe-looking classes" suggested by the payload.
- **Prefer fixed DTOs.** When polymorphism is genuinely needed, map **business discriminator -> exact approved subtype**; unknown types must be rejected.
- **Denylists, package prefixes, and broad base-class predicates are insufficient:** nested graphs, new classes, hooks, and dependency updates can exceed the allowlist's intent.
- **Avoid native executable serialization for untrusted bytes** whenever a data-only format is viable; class filters are defense in depth, not a sandbox.
- **Right type is not enough:** continue checking schema, required fields, unknown fields, quotas, principal, resource, and authorization.
- **Parser, type resolver, object graph, business handler, and transport** are distinct boundaries. Defenses must be applied **exactly where data is interpreted**.
- **The permitted type set must be tested and maintained** whenever API versions, libraries, plugins, queue consumers, or domain models change.
