# JSON Type Metadata: Controlling Type Information During Deserialization So Data Cannot Become Object Instantiation Authority

## 1. What Is JSON Type Metadata and Why Can It Be Dangerous?

An API may accept JSON to send notifications, process payments, execute tasks, or configure workflows. JSON defines data types such as **object, array, string, number, boolean, and null**. The JSON format itself **has no standard mechanism requiring a field named `@class` or `$type` to become a class in a program**.

Example of an ordinary JSON object:

```json
{
  "id": "N-42",
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Order notification"
}
```

The `kind` field is string data. However, an application might use it as a **type discriminator** to choose among predefined business types, such as `EmailNotification` or `SmsNotification`.

Danger starts when the application replaces that bounded decision with an overly broad rule:

> **"Whatever type JSON says it is, look up and instantiate that type."**

Some **polymorphic deserialization** mechanisms encode type information under names such as `@class`, `$type`, `__type`, or a custom field. If the library is configured to trust this value to pick the **actual runtime class/type**, untrusted data can influence:
- Class and constructor selection.
- Setters, property accessors, or converters invoked during binding.
- Object restoration methods, lifecycle hooks, or post-processing logic.
- Inheritance relationships and accepted subtypes.
- Privileges, resources, and side effects executable by that class or library inside the process.

This is an **unsafe deserialization** surface. In environments containing **gadget classes/chains** and vulnerable configurations, consequences can be severe—ranging from state modification, data reads, and network requests to executing unintended behavior. Yet **not every JSON containing `$type` or `@class` causes RCE**, and **ordinary `JSON.parse` does not run constructors of classes named in strings**. You must inspect **the deserializer, configuration, type hierarchy, classpath, and post-parse processing steps**.

This lesson belongs to the **Deserialization** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module focuses on vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses. For this topic, the boundary to protect is **JSON data -> type resolver -> object construction and business actions**.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish **JSON data**, **type discriminators**, **class-name metadata**, and **polymorphic binding**.
2. Identify paths allowing input to control runtime types in Jackson, Json.NET, or custom deserializers.
3. Understand **gadgets/side effects**, without assuming every subtype can execute arbitrary code.
4. Evaluate the benefits and limits of `@JsonTypeInfo`, Jackson Default Typing, `PolymorphicTypeValidator`, Json.NET `TypeNameHandling`, and .NET `System.Text.Json`.
5. Design **discriminator allowlists** using stable business names like `"email"` and `"sms"` rather than client-chosen class names.
6. Use **data-only DTOs** and invoke business handlers only after authentication, authorization, validation, and quota checks.
7. Handle unknown kinds, duplicate keys, nested metadata, subtype expansion, and parse errors in a **fail-closed** manner.
8. Write unit/integration tests covering allowed/forbidden types, resource limits, and side-effect-free rejection.
9. Distinguish unsafe deserialization from mass assignment, prototype pollution, prompt injection, and ordinary JSON parsing.

## 2. JSON Has No "Classes" Like a Programming Language

Syntactically, JSON looks like:

```json
{
  "name": "Lan",
  "age": 27,
  "active": true,
  "tags": ["support", "vip"],
  "metadata": null
}
```

Member names are strings. The JSON specification does not say `name` is a Java field, `age` is a C# property, or `tags` must become a specific implementation class. That is decided by **application code or the binding library**.

Comparison:

| Layer | What Does It Know? | Risk When Granted Excessive Authority |
| --- | --- | --- |
| **JSON parser** | Object, array, key, string, number, boolean, null | Parsing resource exhaustion, duplicate-key ambiguity |
| **Object binder** | Mapping JSON fields onto classes/DTOs | Mass assignment, validation bypass |
| **Type resolver** | Discriminator choosing subtype | User controls out-of-allowlist classes/types |
| **Constructor/converter/hook** | How to create or restore objects | Side effects, gadget behavior if implementation contains it |
| **Business service** | Permissions, state, actions | IDOR/BOLA, workflow abuse if authorization is missing |
| **Serializer/output** | HTML/SQL/log/HTTP or JSON responses | Injection at subsequent sinks, information disclosure |

**Data that appears harmless at the JSON parser can become a directive at the type resolver.** That is the trust boundary to analyze.

### 2.1. "Sensitive-Looking" Field Names Are Not Automatically Dangerous

Fields such as:

```json
{"@type": "Product"}
```

```json
{"$type": "Invoice"}
```

```json
{"__typename": "User"}
```

may simply be **business metadata**, JSON-LD annotations, GraphQL response metadata, or ordinary fields. Only when a component **interprets these strings as authority to pick a runtime type** does the possibility of unsafe deserialization arise.

Do not scan for the string `$type` and conclude an application is vulnerable to RCE. Locate **the callsite consuming the metadata, the deserializer configuration, and the classes allowed to be instantiated**.

### 2.2. A Valid Type Discriminator Does Not Mean Class-Name Metadata

Here is a business discriminator:

```json
{
  "kind": "sms",
  "phone": "+84123456789",
  "message": "Shipment updated"
}
```

The application can explicitly define:

```text
"email" -> EmailNotificationDto
"sms"   -> SmsNotificationDto
```

The two names `"email"` and `"sms"` **are not FQCNs**, and are never passed to `Class.forName`, `Type.GetType`, or dynamic module imports. Every other value is rejected.

By contrast, dangerous metadata is typically a **fully qualified class name or identifier dynamically resolvable from the runtime environment**. The danger does not lie in `@`/`$` characters, but in **the resolution mechanism and level of authority granted to input**.

## 3. What Need Does Polymorphic Deserialization Solve?

A system has a general notification type:

```text
Notification
  ├─ EmailNotification
  └─ SmsNotification
```

Each subtype carries different fields:
- Email requires recipient email and subject.
- SMS requires phone number and message.
- A webhook type has a URL and payload.
- A push notification has a device token and content.

If an API always binds into the abstract `Notification`, the deserializer must know the concrete subtype to instantiate. This is a **legitimate** requirement.

The design question is **who has the authority to choose the subtype**:

**Controlled design:** the server publishes a finite set of business kinds; the client chooses only from that set; the server maps to safe DTOs.

**Dangerous design:** the client supplies a class/type name; the framework looks up the class across all visible packages/assemblies and tries to deserialize it.

### 3.1. Why Do Many Frameworks Provide Type Metadata?

Legitimate purposes:
- Serializing/deserializing a collection containing mixed subclasses.
- Writing/reading object graphs in caching or message buses.
- Supporting plugin types in trusted systems.
- Storing event payloads across multiple formats.
- Maintaining compatibility with legacy APIs using polymorphic object models.

These features are useful when **the JSON source is trusted and the subtype set is controlled**. They become risky when the exact same configuration is applied to **requests, webhooks, user-controlled files, or queue messages from external tenants**.

### 3.2. DTOs and Domain Objects Are Different

DTOs (*Data Transfer Objects*) should carry **plain data**, never performing actions such as:
- Opening files in a constructor.
- Issuing network requests when a setter runs.
- Sending emails while the object is bound.
- Spawning processes or running shell commands.
- Modifying the database immediately upon deserialization.
- Decrypting secrets or initializing privileged services.
- Configuring a dependency container from a class-name string.

Domain and service objects may carry richer logic. **Do not deserialize untrusted JSON directly into privileged object graphs** simply because the JSON structure resembles the class structure.

## 4. Attack Path: Type Metadata Becomes Class Instantiation Authority

```mermaid
flowchart TD
    A["HTTP request / webhook / message / upload"] --> B["JSON parser"]
    B --> C["Type metadata read"]
    C --> D{"What does the type resolver select from?"}
    D -->|"Client-supplied class name"| E["Dynamic class lookup"]
    D -->|"Business kind allowlist"| F["Controlled DTO subtype"]
    E --> G["Constructor / setter / converter / hooks"]
    G --> H{"Does class have side effects/gadgets?"}
    H -->|"Yes"| I["Unintended behavior"]
    H -->|"No"| J["Still check type/field/rights"]
    F --> K["Schema + semantic validation"]
    K --> L["Authentication/authorization"]
    L --> M["Server-selected handler"]
```

The dangerous path requires multiple conditions:

1. JSON comes from a **low-trust** source.
2. The deserializer reads **metadata** to select a type.
3. The resolver permits an **overly broad** or uncontrolled type set.
4. The runtime contains classes/converters/hooks with significant behaviors when objects are created, bound, or post-processed.
5. Input or the environment can trigger the corresponding side effect/gadget.

**Conditions are not met** if the parser only constructs a map/dictionary and ignores `$type`, or if the resolver only accepts `"email"`/`"sms"` and constructs schema-compliant plain DTOs.

### 4.1. What Is a Gadget?

In deserialization security, a **gadget** is typically an existing class/method in the application or a dependency that, when invoked in a sequence of operations, can cause an unintended side effect. Combining multiple classes/methods can form a **gadget chain**.

Key points:
- Gadgets do not have to be uploaded by the attacker.
- Exploitability depends on classpath/assemblies and versions.
- Not every class with a constructor is a gadget.
- Not every metadata hint reaches a constructor.
- A framework may reject that type upfront.
- Impact must be verified in an authorized environment; do not extrapolate from generic CVE names.

Defensive exercises only require **a harmless dummy/spy class** to ensure unauthorized types **are never instantiated**. There is no need to build gadget chains that execute commands or read secrets.

## 5. Common Type Metadata Indicators

| Name/Representation | Where Encountered | Safe Interpretation to Verify |
| --- | --- | --- |
| `@class` | Some Jackson default typing configs | Is it mapped to a Java class? |
| `@type` | Some JSON/Java tools or custom metadata | Is it used as a type resolver? |
| `$type` | Some .NET/Json.NET configs | What is `TypeNameHandling`? |
| `__type` | Some legacy serializers | Is there dynamic class lookup? |
| `kind` | Business discriminator | Is there a finite allowlist? |
| `type` | Generic business field | Does it affect classes or handlers? |
| `__typename` | GraphQL response metadata | Usually descriptive info, does not instantiate |
| `@type` in JSON-LD | Semantic annotation | Not inherently a runtime class |
| `$schema`, `$ref` | Schema/reference context | Not synonymous with polymorphic class selection |

This key set **is not exhaustive**. Libraries may use wrapper arrays, external type-ID fields, dedicated properties, or custom converters. Conversely, a string matching one of these names is not proof of a vulnerability.

### 5.1. Wrapper-Object and Wrapper-Array Metadata

Some serializers place the type ID outside the data object:

```json
{
  "email": {
    "recipient": "user@example.com",
    "subject": "New order"
  }
}
```

or use an array holding a type hint and data per internal conventions. The representation format **does not determine safety by itself**. Check whether the hint value belongs to a **business enum** or can resolve to arbitrary classes.

### 5.2. Nested Metadata

A top-level DTO may be safe yet contain a nested field typed as `Object`, `Any`, an interface, or an extension map. If the mapper has broad polymorphic default typing enabled, data inside a nested field can trigger type resolution even when the top-level route looks like "just reading NotificationDto."

Therefore review **the entire object graph**, not only the root `kind` field.

## 6. Data Sources That May Carry Metadata

- HTTP JSON bodies in REST APIs.
- Webhooks from unauthenticated partners, or authenticated partners whose content remains untrusted.
- Message queues shared by multiple publishers or tenants.
- JSON inside file uploads/backups/imports.
- JSON strings stored in a database and re-read by background workers.
- Cached objects originating from past requests.
- Configuration fragments uploaded by users/admins.
- Event payloads or plugin manifests.
- JSON inside email attachments.
- Responses from external services bound into internal classes.

This is also a **second-order deserialization risk**: data may be stored safely in a database earlier and only deserialized into objects in a worker at another time.

**Protect where data is consumed**, even if it is already inside "internal systems."

## 7. Distinguish JSON Parsing, Object Binding, and Execution Behavior

A commonly misleading statement:

> "JSON contains `@class`, so the JSON parser will run that class."

This is **generally incorrect**.

In many runtimes:

```javascript
const obj = JSON.parse('{"$type":"Example","value":42}');

// obj is a plain JavaScript object per JSON.parse semantics.
// No automatic lookup of class Example or call to constructor Example occurs.
```

`JSON.parse` by itself does not interpret `"$type"` as a runtime class. Risk arises when **application code** goes on to use `obj.$type` to pick constructors/modules/handlers, or when a specialized deserializer is enabled.

In Java, C#, and runtimes with object-binding frameworks, libraries may support type metadata. **That capability must be examined per library/configuration.**

### 7.1. Do Not Confuse with Prototype Pollution

In JavaScript, JSON data with keys like `__proto__` or `constructor` can participate in a different flaw if code **merges objects** or assigns properties dangerously. That is **prototype pollution / unsafe object merge**, not inherently polymorphic class instantiation.

Both flaws can coexist if an application:
1. Parses JSON into a plain object.
2. Merges raw keys into a privileged object.
3. Uses a key to dynamically pick a class/handler.

However, **defenses against type metadata do not automatically fix prototype pollution**. When handling untrusted objects, allowlist field names, avoid merging into privileged objects, and inspect merge libraries.

### 7.2. Do Not Confuse with Mass Assignment

Mass assignment happens when a binder assigns fields that the client should not control, such as:

```json
{
  "displayName": "Lan",
  "isAdmin": true
}
```

Even without type metadata, a mapper binding directly into a domain model with an `isAdmin` property can modify unauthorized state.

**Unsafe polymorphic deserialization** is authority to choose **classes/subtypes**; **mass assignment** is authority to control **an object's fields**. Defend against both: subtype allowlists, DTO field allowlists, and authorization.

## 8. Java/Jackson: Risks of Enabling Overly Broad Default Typing

Jackson supports polymorphic deserialization. Some legacy programs used default typing to serialize object graphs containing many subtypes without annotating each class.

The problem is that **if default typing is broadly enabled and untrusted input is bound to an overly general target type**, type metadata in JSON can influence class selection.

Illustrative anti-pattern, solely indicating a configuration **not to use with untrusted JSON**:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.impl.LaissezFaireSubTypeValidator;

ObjectMapper mapper = new ObjectMapper();

// AVOID for untrusted JSON: virtually unconstrained subtype policy.
mapper.activateDefaultTyping(
    LaissezFaireSubTypeValidator.instance,
    ObjectMapper.DefaultTyping.NON_FINAL,
    JsonTypeInfo.As.PROPERTY
);

// AVOID: binding an untrusted payload into Object.class
// when the global mapper has broad default typing enabled.
Object result = mapper.readValue(untrustedJson, Object.class);
```

The snippet shows a **configuration risk**; it contains no exploit payload. Specific APIs depend on the Jackson version, and `LaissezFaireSubTypeValidator` is aptly named because it represents an overly permissive choice.

**Do not conclude every call to `readValue(json, Object.class)` is dangerous.** Risk emerges when specialized polymorphic/type-resolution configs, subtype surfaces, and suitable environments align. With a default mapper without risky polymorphism enabled, handling `Object.class` behaves differently.

### 8.1. Why Does `DefaultTyping.NON_FINAL` Require Careful Inspection?

In some configurations, it can apply type resolution across many locations with non-final declared types, such as interfaces, abstract classes, or other classes. When used on a multi-field object graph, the affected scope can be much wider than a single root object.

When valid polymorphism is needed, it is better to **declare it only at data points that genuinely have multiple variants** and explicitly bound subtypes.

### 8.2. Default Typing APIs and Compatibility History

Some older Jackson default typing APIs have been deprecated/changed, and subtype validation mechanisms were introduced across releases. Having "upgraded Jackson to a newer version" helps, yet **does not prove the current configuration is safe**.

Verify:
- Where is the mapper created and across which routes is it shared?
- Do any modules/plugins register new subtypes?
- Are there `@JsonTypeInfo` annotations on base types?
- Are `Id.CLASS` or `Id.MINIMAL_CLASS` used?
- Does code bind into `Object`, generic maps, interfaces, or nested polymorphic fields?
- Does legacy code bypass the mapper/validator?
- Are other serialization frameworks/dependencies used in queues/caches?

## 9. Jackson `@JsonTypeInfo`: Choose Stable Logical Names, Not Class Names

A polymorphic DTO can use server-defined **logical type IDs**:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = EmailNotificationDto.class,
        name = "email"
    ),
    @JsonSubTypes.Type(
        value = SmsNotificationDto.class,
        name = "sms"
    )
})
public sealed interface NotificationDto
    permits EmailNotificationDto, SmsNotificationDto {
}
```

The DTOs:

```java
public record EmailNotificationDto(
    String recipient,
    String subject
) implements NotificationDto {
}

public record SmsNotificationDto(
    String phone,
    String message
) implements NotificationDto {
}
```

Contract-compliant JSON:

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Delivery notification"
}
```

**Core differences:**
- The client chooses `"email"` or `"sms"`, **not a Java class name**.
- The subtype set is decided by server annotations/configuration.
- Any `kind` outside the map must **be rejected**.
- DTOs are data containers with zero side effects in constructors/setters.
- Never use `defaultImpl` to silently swallow invalid type values.
- When other modules can call `registerSubtypes`, review the actual subtype set — **annotation allowlists are insufficient if runtime configuration silently expands them**.

### 9.1. Why Avoid `JsonTypeInfo.Id.CLASS` with Untrusted JSON?

`Id.CLASS` uses actual class information as the type ID. If the resolver has an overly broad scope, metadata can make the caller attempt to instantiate classes named by the client.

When designing a public API, **type identity is a business contract**, not a runtime class name. A logical name `"email"` stays stable across package refactors, whereas an FQCN inadvertently exposes and couples the API to internal implementation structure.

### 9.2. Do Not Forget Validation After Selecting the Subtype

For instance, `EmailNotificationDto` is validly selected yet has:
- Empty `recipient`.
- Overly long `subject`.
- Disallowed email recipient.
- Extra fields like `adminOnly`.
- A request with millions of elements in a nested list.
- Too many notifications for the tenant's quota.

A subtype allowlist **only limits which classes can be constructed**, not the validity or permissions of values.

Proper order:
1. Limit byte size, depth, and input rate.
2. Parse type discriminator per grammar.
3. Choose DTO from allowlist.
4. Validate types/fields/limits.
5. Check principal/tenant/action/recipient.
6. Choose server-owned handler.
7. Only then trigger side effects such as sending email or writing DB.

## 10. Stronger Defense: Explicit Dispatch Before Binding

When an API does not need dynamic object polymorphism at every level, **parse the JSON tree first, choose one of the two final DTOs, and bind explicitly**.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class NotificationParser {
    private final ObjectMapper mapper;

    public NotificationParser() {
        mapper = new ObjectMapper();
        mapper.enable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
        mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

        // Do not enable default typing on this mapper.
    }

    public NotificationCommand parse(String raw) throws Exception {
        if (raw == null || raw.length() > 20_000) {
            throw new IllegalArgumentException("Request size invalid");
        }

        JsonNode root = mapper.readTree(raw);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected object");
        }

        JsonNode kind = root.get("kind");
        if (kind == null || !kind.isTextual()) {
            throw new IllegalArgumentException("Missing kind");
        }

        switch (kind.textValue()) {
            case "email":
                return mapper.treeToValue(
                    root, EmailCommand.class
                );
            case "sms":
                return mapper.treeToValue(
                    root, SmsCommand.class
                );
            default:
                throw new IllegalArgumentException(
                    "Unsupported notification kind"
                );
        }
    }
}
```

In this example, `NotificationCommand` is a business interface and `EmailCommand`/`SmsCommand` are **separate DTOs** with a `kind` property matching the schema. Each DTO should be a final/record data class with side-effect-free constructors. For classes carrying polymorphism-related annotations, avoid passing them directly to the reader at the final step so another type resolver is not inadvertently triggered.

**Notable points:**
- `switch` is an explicit allowlist; zero reflection from client strings.
- `FAIL_ON_UNKNOWN_PROPERTIES` rejects fields not belonging to the DTO when effective on those classes.
- `STRICT_DUPLICATE_DETECTION` detects duplicate JSON object keys in the parser path.
- Never deserialize JSON into a bean with privileged setters.
- Never execute handlers before validation/authorization.

**Technical note:** this example illustrates architecture. `EmailCommand`, `SmsCommand`, and `NotificationCommand` must be defined in the application; real controllers must also check JSON bytes after charset decoding, nesting limits, constraint validation, and business rules. For a public API, using `byte[]`/streams with a transport-layer body limit is clearer than checking `String.length()` alone.

### 10.1. Why Use Separate DTOs Instead of Database Entities?

Database entities may contain:
- `id`, `tenantId`, and `ownerId`.
- `role`, `permissions`, or `isVerified`.
- Fields serving migrations and domain invariants.
- ORM lazy proxies or callbacks.
- Relations to other object graphs.

If raw JSON binds directly into an entity, the client can attempt to set unauthorized fields. A better approach:

```text
Untrusted JSON
    -> typed DTO
    -> validate
    -> authorize
    -> service constructs/updates domain entity
    -> persist
```

Type metadata must never become a shortcut to bypass the service layer.

## 11. `PolymorphicTypeValidator`: Useful Guardrail, Not a Blanket License

Jackson provides **PolymorphicTypeValidator (PTV)** to control subtype resolution in applicable polymorphic modes.

An allowlist by package or base class can **narrow the scope** compared to accepting all subtypes. Still, distinguish:

- **Package allowlists** can become overly broad as new dependencies/modules are added.
- **Interface/base-type allowlists** are safe only when all implementations are truly controlled and side-effect-free.
- A loose validator or policy permitting `Object` can expand beyond expectations.
- Another mapper or custom deserializer might use a different mechanism not subject to the same policy.
- Subtype control does not replace **field validation and authorization**.

**Architectural recommendation:** for public/untrusted JSON, prefer **a logical discriminator with a concrete map or explicit switch**, using PTV as **defense in depth** where polymorphic class binding must be supported.

### 11.1. Fail Closed When Type Is Unrecognized

If a client sends an unfamiliar `kind`:
- Never try `Class.forName(kind)`.
- Never probe packages using approximate names.
- Never fall back to a broad-privilege `Object.class`.
- Never try a "legacy unsafe" deserializer after the safe mapper rejects it.
- Never log full payloads or stack traces into the response.

The system returns a clear input error such as `unsupported notification kind`, logging an event ID and minimal metadata.

## 12. .NET Newtonsoft.Json/Json.NET: `TypeNameHandling` Requires Review

In the .NET ecosystem, **Json.NET (Newtonsoft.Json)** supports type-name handling to restore subtypes. When options like `TypeNameHandling.All`, `Auto`, or `Objects` are used with untrusted JSON, **type metadata can be consumed by the framework to resolve .NET runtime types** in certain contexts.

Illustrative anti-pattern:

```csharp
using Newtonsoft.Json;

var settings = new JsonSerializerSettings
{
    // AVOID with untrusted JSON.
    TypeNameHandling = TypeNameHandling.All
};

object? value = JsonConvert.DeserializeObject<object>(
    untrustedJson,
    settings
);
```

**No gadget payload is required** to spot the dangerous boundary: clients can influence object types via metadata if deserializer settings permit it.

### 12.1. Safer Policy: `TypeNameHandling.None`

```csharp
using Newtonsoft.Json;

var settings = new JsonSerializerSettings
{
    TypeNameHandling = TypeNameHandling.None,
    MaxDepth = 32
};

// DTO is an explicitly typed data structure, not a generic Object.
EmailCommand? command =
    JsonConvert.DeserializeObject<EmailCommand>(
        untrustedJson,
        settings
    );
```

This:
- Prevents Json.NET from using type names in JSON under `TypeNameHandling`.
- Bounds one class of deserialization resource exhaustion via `MaxDepth`.
- Binds into a concrete DTO type defined by the application.

**Two steps still remain:** select the DTO via a discriminator allowlist if the API is polymorphic, and validate fields/business authorization. `TypeNameHandling.None` may **ignore** an unrecognized `$type` field rather than actively raising an error; if the contract requires rejecting unfamiliar metadata, check unknown properties/schemas separately.

### 12.2. `SerializationBinder` Should Not Be Used as "Prefix-Based Class Name Filtering"

For legacy code unable to drop type-name handling immediately, Json.NET can use `ISerializationBinder` to limit resolved types. However, a binder checking `typeName.StartsWith("MyCompany.")` can be too broad, and package/assembly names do not form a security boundary by themselves.

If forced to keep it:
1. Use an **exact allowlist** of safe DTO types.
2. Restrict both **type and assembly identity** per contract.
3. Never use dynamic assembly scanning/arbitrary `Type.GetType`.
4. Reject out-of-allowlist nested types, not only root.
5. Never bind into domain/service/ORM objects.
6. Maintain side-effect-free tests for out-of-allowlist metadata.
7. Plan the removal of type-name handling from public input.

**The strongest method remains not resolving type names from untrusted JSON.** A binder is only a conditional risk reduction, not proof that no gadgets exist.

## 13. System.Text.Json: Explicit Polymorphism via Allowed Derived Types

`System.Text.Json` is a distinct JSON library from Newtonsoft.Json. By default, it **does not turn an arbitrary JSON `$type` into a CLR type via dynamic class lookup** like Json.NET's `TypeNameHandling.All`.

From .NET 7 onward, explicit polymorphism can be declared with attributes:

```csharp
using System.Text.Json.Serialization;

[JsonPolymorphic(
    TypeDiscriminatorPropertyName = "kind",
    IgnoreUnrecognizedTypeDiscriminators = false
)]
[JsonDerivedType(typeof(EmailNotification), "email")]
[JsonDerivedType(typeof(SmsNotification), "sms")]
public abstract record Notification;

public sealed record EmailNotification(
    string Recipient,
    string Subject
) : Notification;

public sealed record SmsNotification(
    string Phone,
    string Message
) : Notification;
```

Reading input:

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

var options = new JsonSerializerOptions
{
    PropertyNameCaseInsensitive = false,
    MaxDepth = 32,
    UnmappedMemberHandling =
        JsonUnmappedMemberHandling.Disallow
};

Notification? notification =
    JsonSerializer.Deserialize<Notification>(
        untrustedJson,
        options
    );
```

**Version note:** `JsonUnmappedMemberHandling` and its corresponding option are available in modern .NET versions (e.g., .NET 8+); verify your actual target framework. The polymorphism attributes require supporting versions, and **tests must confirm unknown type IDs** are rejected per contract.

**Principles:**
- Only `"email"` and `"sms"` are mapped.
- JSON cannot supply an arbitrary `typeof(SomeInternalService)`.
- DTOs are data-only.
- Unknown discriminators are never silently converted into another class.
- Unrecognized fields are handled according to the server-chosen schema.
- Type mappings and converter options are reviewed on framework upgrades.

### 13.1. Custom Converters Must Be Inspected Separately

If an application writes a custom `JsonConverter` containing:

```csharp
// AVOID: dynamic type selection pseudocode.
Type runtimeType = Type.GetType(inputTypeName, throwOnError: true)!;
// Deserialize into runtimeType based on client metadata.
```

then the **custom converter itself** reintroduces the risk, even though `System.Text.Json` is safer by default regarding arbitrary type metadata.

**Do not equate the library with the entire configuration.** A single converter, callback, or reflection helper can break the boundary even when the base serializer disables type-name handling.

## 14. Python: Discriminated Unions and Strict DTO Validation

Python `json.loads` returns `dict`/`list`/`str`/`int`... and never automatically instantiates a class named in a JSON field.

```python
import json

data = json.loads('{"kind": "email", "subject": "Hello"}')
assert type(data) is dict
assert data["kind"] == "email"
```

Risk arises when applications write code like:

```python
# AVOID: JSON data picks an arbitrary class.
class_name = payload["class"]
target_class = lookup_any_class_by_name(class_name)
obj = target_class(**payload["params"])
```

Here `lookup_any_class_by_name` is an abstraction describing unsafe code, not a standard function. It could rely on dynamic imports, globals, or an overly broad registry. **Do not let untrusted strings select arbitrary Python types.**

### 14.1. Pydantic v2 Discriminated Union

With Pydantic v2, an explicit design uses `Literal` and a discriminator:

```python
from typing import Annotated, Literal, Union
import json
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
)

class EmailDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["email"]
    recipient: str
    subject: str

class SmsDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["sms"]
    phone: str
    message: str

NotificationDto = Annotated[
    Union[EmailDto, SmsDto],
    Field(discriminator="kind"),
]

adapter = TypeAdapter(NotificationDto)

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_notification(raw: bytes):
    if type(raw) is not bytes or len(raw) > 20_000:
        raise ValueError("Request too large")

    data = json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
    )

    return adapter.validate_python(data)
```

Strengths:
- The `kind` set contains only `"email"` and `"sms"`.
- `extra="forbid"` rejects fields not declared in the DTO.
- `object_pairs_hook` rejects duplicate JSON keys in all parser-read objects.
- `TypeAdapter` selects the subtype from a code-defined discriminator rather than an input class name.
- Body has a byte limit prior to parsing.

What is still missing for production:
- Email/phone formats, text lengths, Unicode, and semantic constraints.
- Quotas on nesting and object/content counts.
- Authentication/tenant/recipient authorization.
- Standardized input parser and exception mapping for responses.
- Zero side effects in validation hooks.
- Never using Pydantic models as service objects holding network/file access.

**Pydantic v1 and v2 differ in APIs**; do not copy the code above into another version without checking.

## 15. JavaScript/Node.js: `JSON.parse` Does Not Instantiate Classes Automatically

Example:

```javascript
const input = '{"kind":"email","recipient":"user@example.com"}';
const data = JSON.parse(input);

console.log(data.kind); // "email"
```

This is a plain object. Risk usually comes from **subsequent logic**, such as:

```javascript
// AVOID: typeName from input fed into a dynamic loader.
const typeName = parsed.type;
const Constructor = dynamicResolveClass(typeName);
const object = new Constructor(parsed.options);
```

`dynamicResolveClass` is just an illustrative name; the flaw is **dynamic resolution** driven by external values.

### 15.1. Use an Explicit Handler Allowlist

```javascript
const HANDLERS = new Map([
  ["email", handleEmail],
  ["sms", handleSms],
]);

function parseNotification(raw) {
  if (typeof raw !== "string" ||
      Buffer.byteLength(raw, "utf8") > 20_000) {
    throw new TypeError("Invalid JSON size");
  }

  const input = JSON.parse(raw);

  if (
    input === null ||
    Array.isArray(input) ||
    typeof input !== "object"
  ) {
    throw new TypeError("Expected JSON object");
  }

  const kind = input.kind;
  if (typeof kind !== "string" || !HANDLERS.has(kind)) {
    throw new TypeError("Unknown kind");
  }

  const allowedFields = kind === "email"
    ? new Set(["kind", "recipient", "subject"])
    : new Set(["kind", "phone", "message"]);

  for (const key of Object.keys(input)) {
    if (!allowedFields.has(key)) {
      throw new TypeError("Unexpected field");
    }
  }

  // Per-field checks and permissions run before the handler.
  return input;
}

async function dispatch(raw, principal) {
  const dto = parseNotification(raw);
  validateFields(dto);
  await authorizeNotification(principal, dto);
  const handler = HANDLERS.get(dto.kind);
  return handler(dto);
}
```

`handleEmail`, `handleSms`, `validateFields`, and `authorizeNotification` are server-defined functions. **Never let clients register new handlers or dictate module/class names** via JSON.

Keep in mind:
- Standard `JSON.parse` does not reject JSON duplicate keys; if the contract forbids duplicates, choose a parser with duplicate detection.
- `Object.keys`/`Set` is only part of schema validation; verify types and lengths for every field.
- Avoid `Object.assign(privilegedObject, input)` or unsafe deep merges.
- Never invoke the handler if authorization fails.
- Never pass raw JSON directly into templates/shells/SQL downstream.

## 16. Go `encoding/json`: Select Typed Structs by Discriminator

Go has no built-in equivalent to "take a JSON string and instantiate any Java class" in standard `encoding/json`. However, application code can still build an arbitrary factory registry or turn untrusted metadata into uncontrolled handler selection.

A clear design:

```go
package notifications

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
)

type Envelope struct {
    Kind string `json:"kind"`
}

type Email struct {
    Kind      string `json:"kind"`
    Recipient string `json:"recipient"`
    Subject   string `json:"subject"`
}

type SMS struct {
    Kind    string `json:"kind"`
    Phone   string `json:"phone"`
    Message string `json:"message"`
}

func decodeStrict[T any](raw []byte, dest *T) error {
    decoder := json.NewDecoder(bytes.NewReader(raw))
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(dest); err != nil {
        return err
    }

    // Do not accept two concatenated JSON values.
    var extra any
    if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
        return errors.New("unexpected trailing JSON")
    }
    return nil
}

func Parse(raw []byte) (any, error) {
    if len(raw) == 0 || len(raw) > 20_000 {
        return nil, errors.New("invalid size")
    }

    var envelope Envelope
    if err := json.Unmarshal(raw, &envelope); err != nil {
        return nil, err
    }

    switch envelope.Kind {
    case "email":
        var item Email
        if err := decodeStrict(raw, &item); err != nil {
            return nil, err
        }
        if item.Kind != "email" {
            return nil, errors.New("invalid kind")
        }
        return item, nil

    case "sms":
        var item SMS
        if err := decodeStrict(raw, &item); err != nil {
            return nil, err
        }
        if item.Kind != "sms" {
            return nil, errors.New("invalid kind")
        }
        return item, nil

    default:
        return nil, errors.New("unsupported kind")
    }
}
```

**Scope of example:**
- `switch` chooses only between two server-declared types.
- `DisallowUnknownFields` helps reject unfamiliar fields on the final bind.
- The second `Decode` detects trailing JSON data appended after the first object.
- Email/phone/subject validation and authorization are not yet included.
- **`encoding/json` may accept duplicate member names and specific field-matching rules**; `DisallowUnknownFields` does not reject duplicates on its own. If uniqueness is a required invariant, use a suitable parser/validator.
- Having `any` as the return type does not mean the client can instantiate an object outside the `switch`; only fixed code-defined structs are created.
- Byte limits do not replace depth/memory/concurrency quotas.

## 17. Why Do Multiple Languages Share the Same Trust Boundary?

| Runtime | Simple Input Representation | What to Avoid | Preferred Approach |
| --- | --- | --- | --- |
| Java/Jackson | `JsonNode` or typed DTO | Broad default typing, unintended `Id.CLASS` | `Id.NAME` + known subtypes or explicit switch |
| .NET Json.NET | Typed DTO | `TypeNameHandling.All/Auto` on untrusted JSON | `None` + explicit discriminator/bounded binder |
| .NET System.Text.Json | `JsonDocument`/typed record | Custom converters using arbitrary `Type.GetType` | `JsonDerivedType` allowlist |
| Python | `dict`/Pydantic model | Dynamic imports/class lookups from JSON fields | Discriminated union with `Literal` |
| JavaScript | Plain object from `JSON.parse` | Dynamic loaders/constructor maps/unsafe merges | Fixed handler map and schema |
| Go | Typed structs/maps | Untrusted registry lookups/handler mappings | `switch`/typed decode, strict schema |
| Other serializers | Library-dependent | Class metadata resolution, unsafe constructors | DTOs, stable logical IDs, deny unknown |

A universal rule: **separate "sender selects a business operation in a published API" from "sender selects an implementation class running in the process."**

## 18. Authentication and Authorization Cannot Be Embedded in Type Names

Suppose an endpoint receives:

```json
{
  "kind": "email",
  "recipient": "finance@example.com",
  "subject": "Report",
  "reportId": "R-42"
}
```

Even though `"email"` is allowlisted and the DTO is valid, the sender **does not automatically have permission to send report R-42 to an arbitrary address**.

Verify:
1. Principal is authenticated.
2. Principal's tenant/workspace/role originates from a trusted source.
3. Principal has permission to read report `R-42`.
4. Principal has permission to **send/share** content to that recipient.
5. Recipient and outbound channel comply with policy.
6. Rates/quotas/consent/approvals are verified.
7. Only then does the handler perform sending.

A valid JSON type is not itself a **capability**.

### 18.1. Subtype Allowlist Differs from Action Allowlist

An application may permit both `"email"` and `"sms"` at the schema level, while a specific tenant is only authorized to send emails. **Type is valid** and **action is authorized** are two separate decisions.

Putting roles like `"admin"` or `"internal"` into JSON type metadata and trusting it is authority confusion: user input must never elevate handler privileges.

## 19. Constructors, Setters, and Deserialization Hooks: Do as Little Work as Possible

An object instantiated during deserialization can invoke constructors, property setters, converters, validator hooks, or other callbacks depending on the framework.

Do not design DTOs with behaviors like:

```java
// AVOID: illustrates a side-effectful constructor.
public final class NotificationDto {
    public NotificationDto(String targetUrl) {
        // Do not issue network requests inside a DTO constructor.
        // networkClient.fetch(targetUrl);  // Pseudocode only.
    }
}
```

Reasons:
- Input has not finished validation when constructors/hooks may execute.
- Authorization may not have run yet.
- An exception after a side effect does not undo the action.
- The class may inadvertently become part of a gadget surface.
- Unit tests asserting "throws on bad JSON" can miss side effects that occurred before the throw.

**Good pattern:** the deserializer creates only a data-only DTO; the service layer validates/authorizes and then invokes intentional actions.

### 19.1. Validate Before Use, but Do Not Forget Bind-Time Behavior

The advice "deserialize first, then validate immediately after" **is insufficient** if the deserializer itself can instantiate out-of-allowlist classes and trigger side effects during binding. Therefore:
1. Constrain type resolution **before instantiation**.
2. Use DTOs without privileged behaviors.
3. Have no custom hooks performing network/file/process actions while parsing.
4. Post-bind, validate fields and authorization **before the business handler**.

## 20. Duplicate Keys and Disagreement Between Parse Steps

JSON text can contain duplicate object member names. Some parsers pick the last value, some pick the first, and some error; behavior is not always uniform.

Example illustrating policy ambiguity:

```json
{
  "kind": "email",
  "kind": "sms",
  "message": "hello"
}
```

If a gateway inspects the first value while the backend uses the last value, policy decisions can diverge.

**Recommendations for sensitive input control:**
- Use a parser capable of rejecting duplicate keys, or run a reliable validation step.
- Avoid parsing JSON twice with **two libraries that have differing semantics**.
- Never let a schema validator evaluate data differently from the final object binder.
- Test repeated keys at root and in nested objects.
- Never rely on property ordering when the contract does not specify it.
- If legacy formats contain duplicate keys, perform a controlled migration.

**Blocking duplicate keys does not replace subtype allowlists.** It primarily reduces parsing ambiguity.

### 20.1. Case Sensitivity and Aliases

Some binders support case-insensitive property matching, aliases, or naming policies. Inputs with `Kind`, `kind`, or equivalent field names can be processed differently across validators.

When a type discriminator field is security-sensitive:
- Pick one canonical name.
- Specify case sensitivity explicitly.
- Do not accept multiple aliases beyond compatibility needs.
- Test property collision/casing cases.
- Ensure all layers use the same subtype decision.

## 21. Nested Object Graphs and Collections: Where Default Typing Can Over-Expand

A route may bind safely into a DTO:

```json
{
  "kind": "email",
  "metadata": {
    "campaign": "november"
  }
}
```

Yet if `metadata` is declared as `Object`/`Any` or a collection of generic objects, and the global mapper enables type metadata resolution, **subobjects** can be deserialized into runtime types chosen by external data.

Review:
- Polymorphic annotations on nested fields.
- Collection elements declared as `Object` or interfaces.
- Unwrapped/wrapped type IDs.
- Custom converters for maps and nested values.
- Default typing on shared mappers.
- Global modules registering subtypes.
- Caching/queue serializer options differing from HTTP mappers.
- DTOs with properties accepting arbitrary object graphs without business justification.

**Alternative design:** if metadata is only a dictionary of primitive values, declare `Map<String, String>` or a concrete schema object; do not use "deserialize into anything" merely for flexibility.

## 22. Resource Exhaustion Can Still Occur Without Gadgets

A JSON payload can harm availability without any class metadata:
- Extremely large bodies.
- Deeply nested objects/arrays.
- Huge element counts.
- Abnormally long strings/numbers.
- Repeated parsing or deep copies.
- Expensive type resolution/compilation/annotation inspection.
- Recursive object mapping or large graph allocations.
- Queue workers processing too many messages simultaneously.

Therefore enforce:
1. Body byte limits **before parsing**.
2. Parser max nesting/depth.
3. Field lengths and collection cardinality per schema.
4. Request/job concurrency and timeouts.
5. Worker memory/CPU limits.
6. Numeric precision/range bounds.
7. Retry caps; dead-letter policies.
8. Metrics on rejections, parse latency, memory, and error rates.

**A strong type allowlist is not complete DoS protection.**

### 22.1. Do Not Only Check `string.length` After Buffering the Whole Body

If the HTTP framework reads the entire request into RAM before checking `raw.length`, the service has already paid the memory cost of oversized input.

Use server/proxy limits or bounded streaming readers before constructing JSON strings/objects. Enforce both **compressed and decompressed size limits** if request compression is supported.

## 23. Field Validation: Accept Only Necessary Values

For `EmailNotificationDto`:
- `recipient` is a valid email per schema/domain policy.
- `subject` has maximum length and Unicode policies.
- `kind` equals `"email"`.
- Reject client-asserted `isAdmin`, `tenantId`.
- Reject nested `handlerClass` or `callbackType`.
- Reject unknown fields unless a clear extension policy exists.

For `SmsNotificationDto`:
- `phone` must be parsed/normalized per country policy.
- `message` has byte/character quotas.
- Sender must be permitted to message that number.
- Do not let payloads specify an internal SMS provider class.

### 23.1. Separate Business Data from Operational Data

Avoid letting users send:

```json
{
  "kind": "email",
  "transportClass": "com.example.internal.FastMailTransport",
  "retryPolicyClass": "com.example.internal.NoLimit",
  "recipient": "user@example.com"
}
```

Even if `transportClass` is just a string, if the service later uses reflection to pick implementations, the type-selection boundary has merely shifted to another layer.

**Operations must be decided by the server** via trusted policies/feature configs, not class names requested in payloads.

## 24. Type Names That Evolve Across Versions

An API publishing an FQCN like:

```text
com.company.notifications.EmailNotification
```

inadvertently couples clients to server package/class names. Refactoring code can break old JSON messages; to preserve compatibility, teams might enable dynamic class-resolution fallbacks or register too many legacy types.

A more sustainable approach is **logical versioned type IDs**:

```json
{
  "schemaVersion": 2,
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Order delivered"
}
```

On the server:

```text
schemaVersion 1, kind "email" -> EmailV1Dto
schemaVersion 2, kind "email" -> EmailV2Dto
schemaVersion 2, kind "sms"   -> SmsV2Dto
anything else                -> reject
```

**Version and type ID are contract data**, not class names, reflection hints, or requests to load new modules.

### 24.1. Migrating Legacy JSON Containing `$type`

If the system previously stored messages containing class names:
1. Inventory data sources and existing type IDs.
2. Build an **explicit migration mapping** from old type names to new logical IDs.
3. Run migration in a privilege-restricted process using a data-only parser or DTO mapping, without enabling broad dynamic deserialization "for convenience."
4. Reject unfamiliar entries and route them to a review queue.
5. Migrate new consumers to versioned DTO schemas.
6. Remove the load-by-class-name fallback after the migration deadline.
7. Maintain regression tests with valid samples and invalid metadata.

**Do not turn historical data into an excuse to enable global unsafe typing for all HTTP requests.**

## 25. Queues, Caches, and Internal APIs: Authenticated Does Not Mean Trusted

An internal producer may generate a JSON event and send it to a queue. However:
- Multiple services may publish to the same topic.
- Another tenant may influence data inside the event.
- Events may be stored long-term and replayed after code changes.
- A compromised service may emit out-of-schema payloads.
- A cache may hold records derived from user input.
- Retry/dead-letter workers may use a different serializer than HTTP endpoints.

**Authenticating a producer identifies the source**; it does not grant the producer authority to pick arbitrary runtime classes inside the consumer.

### 25.1. Versioned, Schema-Validated Event Envelopes

```json
{
  "eventType": "notification.requested",
  "version": 1,
  "eventId": "EVT-42",
  "tenantId": "tenant-17",
  "payload": {
    "kind": "email",
    "recipient": "user@example.com",
    "subject": "Welcome"
  }
}
```

Consumers must:
- Authenticate the producer or transport identity.
- Enforce schema version and event-type allowlists.
- Derive tenant provenance from a trusted source, not only a JSON field.
- Parse payloads into corresponding DTOs.
- Enforce authorization/ownership at action time.
- Enforce idempotency/replay protection.
- Enforce rate/memory limits.
- Never globally deserialize into arbitrary object graphs.
- Ensure logs/metrics contain no raw secrets.

## 26. Accurately Assessing Security Impact

A report spotting `@class` in a request raises a **lead**, yet conclusions must verify:

1. **Which deserializer** consumes the input?
2. **What is the target type**—is it abstract/interface/`Object`?
3. **Which polymorphism settings** are enabled?
4. **Where is type metadata accepted**—root or nested?
5. **Are class names client-controlled?**
6. **Which classes does the resolver permit?**
7. **Are there side effects** during instantiation/binding or post-processing?
8. **What permissions/secrets/network access** exist in the process?
9. **Are sandboxes, class allowlists, or version mitigations** present?
10. **Can unintended impact be triggered** without assuming a non-existent gadget?

Do not use an arbitrary class example to declare RCE without proving an execution path. Conversely, do not dismiss a flaw just because one sample payload fails to execute: **an unauthorized class-selection path** remains an architectural defect requiring remediation.

### 26.1. Severity Depends on Environment

| Condition | Assessment Meaning |
| --- | --- |
| Plain JSON parsed into map only | Insufficient to prove polymorphic deserialization |
| Explicit discriminator into two DTOs | Good subtype control; still test nested/fields |
| Broad default typing + untrusted JSON | Prioritize review due to wide type resolution |
| Type resolver bounded by exact allowlist | Reduces surface; still review class behavior |
| Classpath has relevant gadgets | Can raise impact; verify conditions |
| Constructor/setter has privileged side effects | Should not execute during DTO bind stage |
| Process has broad FS/network/secret privileges | Larger blast radius |
| Server has least privilege and quotas | Reduces impact; does not replace code fixes |
| Unknown type rejected before instantiation | Good fail-closed control signal |
| Nested JSON fields have dynamic typing | Can provide a bypass around top-level policies |

## 27. Testing: Prove Out-of-Allowlist Types Are Never Instantiated

Testing principle:

> **Every out-of-contract type ID must be rejected before instantiating objects or triggering side effects of any unauthorized class.**

Asserting HTTP returns 400 is insufficient: a constructor may have already executed before validation rejects the request. For risky code, use harmless **spies/indicators** to verify unintended code paths are never called.

### 27.1. Harmless JSON Test Suite

**Valid:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Unknown type:**

```json
{
  "kind": "unsupported_kind",
  "recipient": "user@example.com"
}
```

**Out-of-contract class-name metadata:**

```json
{
  "kind": "email",
  "@class": "example.test.UnregisteredDto",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Undeclared Json.NET-style metadata:**

```json
{
  "$type": "Example.Test.UnregisteredDto",
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello"
}
```

**Duplicate discriminator:**

```json
{
  "kind": "email",
  "kind": "sms",
  "message": "Hello"
}
```

**Nested metadata:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Hello",
  "metadata": {
    "$type": "Example.Test.UnregisteredDto"
  }
}
```

These examples use only **hypothetical class names**. Shell-executing or filesystem-reading payloads are unnecessary to test policy.

### 27.2. Positive and Negative Tests Must Go Together

If all JSON is rejected, negative tests might still pass despite broken configuration. Therefore always include:
- Positive tests for each allowed kind.
- Negative test for unknown kind.
- Negative test for class-name metadata.
- Negative test for nested unexpected fields.
- Duplicate-key test.
- Oversized/deep JSON test.
- Authorization test.
- No-side-effect-before-validation test.

## 28. Python/Pydantic Unit Tests

Using `parse_notification` from section 14:

```python
import json
import pytest
from pydantic import ValidationError

def test_email_kind_is_allowed():
    payload = b'''{
      "kind": "email",
      "recipient": "user@example.com",
      "subject": "Hello"
    }'''
    value = parse_notification(payload)
    assert isinstance(value, EmailDto)

def test_sms_kind_is_allowed():
    payload = b'''{
      "kind": "sms",
      "phone": "+84123456789",
      "message": "Hello"
    }'''
    value = parse_notification(payload)
    assert isinstance(value, SmsDto)

def test_unknown_kind_is_rejected():
    payload = b'{"kind":"unknown","value":"data"}'
    with pytest.raises(ValidationError):
        parse_notification(payload)

def test_class_metadata_is_not_allowed():
    payload = b'''{
      "kind": "email",
      "@class": "example.test.UnregisteredDto",
      "recipient": "user@example.com",
      "subject": "Hello"
    }'''
    with pytest.raises(ValidationError):
        parse_notification(payload)

def test_duplicate_kind_is_rejected():
    payload = b'{"kind":"email","kind":"sms"}'
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        parse_notification(payload)

def test_oversized_body_is_rejected():
    with pytest.raises(ValueError):
        parse_notification(b" " * 20_001)
```

These tests verify **the subtype set and DTO structure**. They do not verify actual email validity or send permissions, which require separate validators and authorization tests.

### 28.1. Side-Effect-Free Test

In a notification service, use a fake mailer/SMS sender with counters:

```python
class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, recipient, subject):
        self.sent.append((recipient, subject))

def test_invalid_kind_never_calls_mailer():
    mailer = FakeMailer()

    def dispatch_for_test(raw):
        dto = parse_notification(raw)
        # Real application must authorize before calling mailer.
        if isinstance(dto, EmailDto):
            mailer.send(dto.recipient, dto.subject)

    with pytest.raises(ValidationError):
        dispatch_for_test(b'{"kind":"unsupported"}')

    assert mailer.sent == []
```

`dispatch_for_test` is merely a minimal test dispatcher; real services must verify authorization and quotas before calling the mailer. The test catches the **specific validation error** while confirming the mailer was never called on invalid JSON types. Focus on the invariant: **zero actions on rejected data**.

## 29. Java/Jackson Unit Tests

Using the DTOs with `@JsonTypeInfo(Id.NAME)` from section 9:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class NotificationTypeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsEmailSubtype() throws Exception {
        String json = """
            {
              "kind":"email",
              "recipient":"user@example.com",
              "subject":"Hello"
            }
            """;

        NotificationDto dto =
            mapper.readValue(json, NotificationDto.class);
        assertInstanceOf(EmailNotificationDto.class, dto);
    }

    @Test
    void rejectsUnrecognizedKind() {
        String json = """
            {"kind":"unregistered","value":"data"}
            """;

        assertThrows(
            Exception.class,
            () -> mapper.readValue(json, NotificationDto.class)
        );
    }

    @Test
    void rejectsUnregisteredClassAsKind() {
        String json = """
            {"kind":"example.test.UnregisteredDto"}
            """;

        assertThrows(
            Exception.class,
            () -> mapper.readValue(json, NotificationDto.class)
        );
    }
}
```

**Note:** `assertThrows(Exception.class)` only illustrates a general acceptance criterion. In production test suites, assert the **specific deserialization exception type** and include positive tests proving the mapper works. If the application registers global modules/`registerSubtypes`, tests must instantiate **the exact production mapper** rather than a clean `new ObjectMapper()` as in the snippet.

### 29.1. Nested Types and Unfamiliar Metadata

Test:
- Valid `kind` combined with out-of-schema `@class` or `$type`.
- Nested maps containing type hints.
- Collections declaring element type `Object`.
- Subtypes carrying extra fields such as `ownerId`, `isAdmin`.
- Duplicate `kind` with two different values.
- Invalid enum/casing.
- Out-of-allowlist type IDs after dependencies register modules.
- Unknown types rejected before any side-effecting constructor/hook runs.

Do not test only two simple DTOs in a mapper environment lacking the runtime's real options/modules.

## 30. Integration Tests: End-to-End Across HTTP, Queues, and Workers

Testing matrix:

| Scenario | Boundary | Expected Outcome |
| --- | --- | --- |
| Valid `kind=email` | HTTP parse/dispatch | Binds properly to EmailDto |
| Valid `kind=sms` | HTTP parse/dispatch | Binds properly to SmsDto |
| Missing `kind` | Schema | Reject |
| `kind` is number/array | Type validation | Reject |
| Unknown `kind` | Type allowlist | Reject |
| `kind` is Java/.NET class name | Type resolver | Reject |
| JSON with unfamiliar `@class` | Unknown field policy | Reject if forbidden by contract |
| JSON with unfamiliar `$type` | Unknown field policy | Reject if forbidden by contract |
| Duplicate `kind` | JSON parsing | Reject or demonstrate defined behavior |
| Mixed-case `Kind` | Field naming policy | Consistent, no bypass |
| Nested type metadata | Nested object graph | Does not instantiate unapproved types |
| Polymorphic collection | Element type policy | Allowlisted DTOs only |
| Mapper default typing enabled | Config regression | Tests catch misconfiguration |
| External module registers subtype | Runtime config | Allowed type set does not silently grow |
| Json.NET `TypeNameHandling.All` | Config check | Never used on external input |
| System.Text.Json custom converter | Type resolution | No arbitrary reflection calls |
| Python dynamic import from kind | Application logic | Code path does not exist |
| JS dynamic constructor registry | Application logic | Map allowlist only |
| DTO with side-effecting setter | Construction stage | Unused or verified non-occurring |
| Unknown JSON fields | Schema | Reject if strict contract |
| Oversized body | Transport/parse budget | Reject before parsing |
| Overly deep JSON | Parser depth | Reject |
| List with too many items | Resource budget | Reject |
| User A sends to tenant B | Authorization | Reject |
| Out-of-policy recipient | Business authorization | Reject |
| Legacy queue message with FQCN | Migration | Explicit mapping or quarantine |
| Retry non-idempotent event | Worker behavior | No unintended duplicate sends |
| Log raw payload with secret | Observability | Does not log secrets |
| Framework upgrade | Regression | Tests pass with real mapper |

### 30.1. Test Evidence Stronger Than an HTTP 400

A 400 can come from:
- Misconfigured parser causing **all requests to fail**.
- Malformed JSON failing before reaching the type resolver.
- A constructor executing side effects before the binder throws.
- Middleware rejecting a field before the mapper runs.
- Authorization layer running too late.

Therefore:
1. Include positive tests with allowed kinds.
2. Track handler/constructor spy counters.
3. Verify zero unauthorized network/file/DB actions.
4. Use exact production mappers/options/modules.
5. Compare behavior across HTTP, queues, caches, and background workers.
6. Never run real gadget exploit payloads in production environments.

## 31. Logging, Errors, and Operations

An unsafe deserialization attempt can produce:
- Unfamiliar class/assembly names.
- Exception stack traces.
- Huge or deeply nested inputs.
- Repeated errors per tenant/IP.
- Worker crashes or OOMs.
- Elevated request latency.
- Sensitive data embedded in JSON.

Log **minimal metadata**:
- System-assigned correlation/request ID.
- Endpoint/operation.
- Schema version.
- Sanitized/allowlisted `kind` value or event reason, not raw payload.
- Body length bucket.
- Mapper/config version.
- Rejection reason code.
- Tenant/principal ID per policy.
- Parse duration and rejection rate.

Do not log entire JSON bodies if they contain emails, tokens, API keys, or PII. Never return stack traces, classpaths, assembly names, or file paths to clients.

### 31.1. Metrics and Alerts

| Metric | Why Needed | Interpretation Limits |
| --- | --- | --- |
| Unknown type ID rejects | Detect out-of-contract input | Could also be client version bugs |
| Duplicate-key rejects | Spot ambiguity | Not synonymous with exploitation |
| Parse latency | Detect high cost | Could be large bodies or CPU work |
| Max-depth/size rejects | Resource protection | Must tune per workload |
| Unexpected constructor errors | Suggests mapping/config problems | Does not prove gadgets by itself |
| Queue DLQ/retries | Spot poison messages | Check idempotency and configs |
| Unauthorized action attempts | Business policy | Separate from schema errors |
| Type registration changes | Detect subtype expansion | Review intentional changes |

Elevated rejection rates must be investigated using safe logs; never auto-return raw JSON as a debug response.

## 32. Least Privilege and Process Isolation

Even when the application restricts DTOs, still enforce:
- Grant no unnecessary filesystem or network access to parsers/workers.
- Never place secrets in a global object registry readable by converters.
- Restrict queue consumer permissions to their exact tasks.
- Restrict process execution/shell access for data ingestion components.
- Use least-privileged database credentials.
- Isolate risky converters/legacy parsers into separate processes until removed.
- Ensure retry/timeout/memory quotas.
- Keep serialization libraries updated and review configs after upgrades.

**Sandboxing/least privilege mitigates impact, yet does not replace fixing the type resolver.** Blocking attackers from picking arbitrary classes remains the core control.

## 33. Realistic Scenario: Multi-Channel Notification System

Suppose an e-commerce platform exposes:

```text
POST /notifications
```

Clients send email or SMS notifications. The old API used a `className` field for the backend to instantiate any `NotificationHandler` via reflection.

### 33.1. Legacy Design

```java
// AVOID: illustrative pseudocode.
String className = incoming.get("className");
Class<?> type = Class.forName(className);
Object handler = type.getDeclaredConstructor().newInstance();
handlerService.execute(handler, incoming);
```

Problems:
1. Clients can propose runtime class names.
2. Class lookup scope is not a public API contract.
3. Objects are created before business constraints are fully verified.
4. Dependencies can alter the set of loaded classes.
5. Role/tenant/channel boundaries can be bypassed.
6. Class names leak and couple the API to internal implementations.
7. No per-channel schema exists.
8. A new handler class with side effects can accidentally become an input surface.
9. Queue workers may reuse the same reflection logic.
10. No clear type allowlist testing exists.

### 33.2. Recommended Design

**Step 1 — Decouple API from runtime classes:**

```json
{
  "kind": "email",
  "recipient": "user@example.com",
  "subject": "Order confirmed"
}
```

**Step 2 — DTO allowlist:**

```text
"email" -> EmailNotificationDto
"sms"   -> SmsNotificationDto
other   -> 400 unsupported kind
```

**Step 3 — Schema validation:**
- Email and SMS have separate fields.
- Unknown fields are rejected.
- Text, recipients, metadata, and collections have limits.
- Duplicate keys are rejected whenever possible.
- Nested values hold no arbitrary type metadata.

**Step 4 — Authorization:**
- Which channels is the principal permitted to send?
- Is the recipient within permitted scope?
- May that document/order be attached?
- Are consent/rate/replay/idempotency policies satisfied?

**Step 5 — Server-controlled service dispatch:**
- Handlers are server-registered dependencies, not classes selected by JSON.
- Zero network/file side effects inside DTO constructors.
- Send command runs after validation and authorization.
- Logs record only safe metadata.

**Step 6 — Testing and operations:**
- Positive email/SMS tests.
- Unknown kinds, class-name metadata, nested metadata, duplicate keys.
- Zero emails/SMS sent when requests are rejected.
- Queues/workers use identical DTO mappings.
- Ability to disable channels/handlers under risk.
- Mapper libraries kept updated with regression testing.

### 33.3. Safe Flow Diagram

```mermaid
flowchart TD
    A["Client sends JSON"] --> B["Byte/depth limit + JSON parse"]
    B --> C["Explicit discriminator allowlist"]
    C --> D["Data-only typed DTO"]
    D --> E["Schema + semantic validation"]
    E --> F["Authentication + authorization + quotas"]
    F --> G{"Channel permitted?"}
    G -->|"No"| H["Reject, minimal audit"]
    G -->|"Yes"| I["Server-managed email/SMS service"]
    I --> J["Idempotent job + bounded processing"]
    K["No dynamic Class.forName / Type.GetType"] --- C
```

### 33.4. Scenario Review Questions

- Why is `kind="email"` a valid API choice whereas `className="..."` should not be public API?
- If JSON contains `@class` yet the mapper ignores it, how should the schema still respond?
- What flaw can an already allowlisted subtype still cause if its DTO constructor has side effects?
- Why does `TypeNameHandling.None` not solve recipient authorization by itself?
- For queue workers, why is the same policy needed even when the producer is authenticated?
- Can XSS/SQL escaping prevent runtime type resolution?
- When adding a new subtype, which tests/regressions must run?
- If a parse error happens after sending an email, at which boundary did the system fail?
- If the mapper supports aliases/case-insensitive field matching, what must be tested?
- Why does a 400 response not prove zero side effects occurred?

## 34. Anti-Patterns to Avoid

| Anti-Pattern | Why Is It Wrong? | Replacement |
| --- | --- | --- |
| Enabling broad Jackson default typing | Untrusted metadata can choose classes | Explicit DTOs and logical IDs |
| Using `LaissezFaireSubTypeValidator` for external input | Subtype policy is far too broad | Exact allowlist / avoid class metadata |
| `@JsonTypeInfo(Id.CLASS)` on public DTO graphs | Turns runtime FQCNs into input contracts | `Id.NAME` / explicit switch |
| Json.NET `TypeNameHandling.All` on requests | Type names can be resolved | `TypeNameHandling.None` |
| Binder checking only package prefix | Class scope can grow with dependencies | Exact type map and data-only DTOs |
| Custom converter using `Type.GetType` | User strings influence runtime types | Fixed discriminator switch |
| JavaScript dynamic require/constructor | Input dictates code paths/classes | Static Map of trusted handlers |
| Python dynamic import from `type` | Input selects arbitrary classes | `Literal` discriminated union |
| Using domain entities as request DTOs | Mass assignment and hooks | Dedicated DTOs + services |
| Validating after side-effectful object bind | Behavior may already have run | Restrict types pre-bind; data-only objects |
| Ignoring unknown kind and falling back | Fails open | Reject |
| Accepting unbounded unknown fields | Field escalation/nested metadata | Strict schema |
| Safe root yet nested `Object` | Subtype resolution in child fields | Explicit nested DTO schemas |
| Trusting DB/queue data implicitly | Stored untrusted content | Validate at deserialization sink |
| Using class names as schema versions | Leaks internals, complicates migration | Stable logical versioned type IDs |
| Treating `@class` as automatic RCE | Lacks mapper/gadget verification | Review actual resolvers and effects |
| Relying solely on gadget-name denylists | Misses full classpath surface | Remove unsafe class-name resolution |
| Limiting body size only after parsing | RAM already consumed | Transport/body bounds before parsing |
| Checking JSON schema only, no authz | Valid types can violate permissions | Principal/action/resource checks |
| Logging raw JSON on error | Leaks PII/secrets, log amplification | Minimal structured logs |
| Relying on HTTP timeouts to kill workers | May fail to cancel parse/job | Real resource quotas and cancellation |

## 35. Code Review Checklist: JSON Type Metadata

When reviewing an endpoint/worker that deserializes JSON, answer:

1. Is the **input source** HTTP, webhook, queue, cache, DB, upload, or config?
2. What are the producer's **trust level** and authentication? Are there user-controlled fields?
3. Does the **JSON parser** enforce body/depth/number/collection limits prior to allocation?
4. Is the **deserializer** Jackson, Json.NET, System.Text.Json, Gson, Fastjson, custom, or another framework?
5. Is **global default typing** or type-name handling enabled?
6. Are `@JsonTypeInfo`, `JsonDerivedType`, or custom converters involved?
7. Are **type IDs** stable logical names or runtime class/assembly names?
8. Can clients influence **subtype resolution** outside approved types?
9. Is the **allowlist** exact and protected from accidental expansion by modules/plugins?
10. Are there **nested polymorphic `Object`/`Any`/interface fields**?
11. Are there custom **`Class.forName`**, `Type.GetType`, dynamic imports, or reflection factories driven by JSON?
12. Do bound classes have **constructors/setters/hooks** with side effects?
13. Are dedicated request DTOs used rather than domain/entity/service objects?
14. Do unknown types/fields **reject fail-closed** rather than falling back?
15. Could duplicate keys and mixed-case aliases cause policy disagreement?
16. Is there schema/type/length/cardinality validation per subtype?
17. Are **authentication and tenant/owner/action/recipient authorization** enforced after binding and before side effects?
18. Are mass assignment and forbidden fields like `role`, `isAdmin`, `ownerId` prevented?
19. Do outbound URL/file/script fields flow onward into other sinks?
20. Are rate, CPU/RAM, and queue retry/idempotency limits enforced?
21. Is side-effect-free rejection verified in unit/integration tests?
22. Are there tests for unregistered class-name metadata, nested metadata, and unknown discriminators?
23. Do HTTP mappers and background worker mappers enforce the same policy?
24. On dependency upgrades, are type registrations and gadget surfaces reviewed?
25. Have unsafe legacy deserialization fallbacks been removed?
26. Do logs/errors avoid raw payloads, classpaths, secrets, and stack traces?
27. Are there metrics for unknown-type rejects, parse latency, queue failures, and policy changes?
28. Is **schema versioning** documented without depending on runtime class names?

**Do not conclude "safe" merely because JSON is valid and passes initial schema checks.** Verify *who picks runtime types*, *which classes can instantiate*, *when side effects occur*, and *which privileges are used*.

## 36. Self-Assessment Questions

1. Does the JSON specification define `$type` as a class loader?
2. Does JavaScript `JSON.parse` look up classes from `@class` automatically?
3. How does a logical `kind` type discriminator differ from an FQCN?
4. Why is polymorphic deserialization a valid feature that still requires an allowlist?
5. How does the "fixed type vs. class-name metadata" model change the security boundary?
6. What is a gadget, and why does not all type metadata create RCE?
7. How does Jackson Default Typing differ from bounded `@JsonTypeInfo(Id.NAME)`?
8. Why is `LaissezFaireSubTypeValidator` unsuitable for untrusted JSON?
9. Does `PolymorphicTypeValidator` replace authorization?
10. What does Json.NET `TypeNameHandling.None` help with, and what does it not solve alone?
11. Does `System.Text.Json` behave like Json.NET `TypeNameHandling.All` by default?
12. How can a custom converter using `Type.GetType` reintroduce risk?
13. Why does a Python discriminated union with `Literal` restrict subtypes?
14. If Go uses `switch` on `kind`, can an attacker choose arbitrary structs?
15. Why can duplicate `kind` keys cause disagreement between gateway and backend?
16. Why do nested `Object` fields need review even when the top-level DTO is safe?
17. What problem does a DTO constructor with side effects cause if validation runs post-bind?
18. Does a valid type ID grant permission to email or view another tenant's report?
19. How does type metadata relate to mass assignment yet differ from it?
20. Why is a 400 parse error insufficient to prove zero gadget side effects?
21. When migrating legacy FQCN JSON, why use an explicit mapping?
22. Why can input already inside a database or queue remain untrusted?
23. Does limiting request body size after buffering the full body protect memory well?
24. If a library changes mapper defaults on upgrade, what tests must run?
25. To block arbitrary class selection, is a class-name regex blacklist enough?
26. If a business handler receives a URL from a DTO, what other risks must be controlled?
27. Can SQL parameterization or HTML escaping prevent runtime type resolution?
28. During code review, what constitutes strong evidence that **unknown types are never instantiated**?

## 37. Summary

**JSON type metadata** is information an application or serializer uses to distinguish data variants and perform **polymorphic deserialization**. **Plain JSON does not instantiate classes on its own**, yet an overly permissive object binder can turn client strings into **authority to select runtime types**. When runtime classes, converters, or hooks have side effects, that boundary can create unsafe deserialization with impact depending on configuration and environment.

The core control is **never letting untrusted input pick arbitrary class/assembly names**. For public APIs and workers processing external data, prefer **allowlisted logical discriminators, data-only DTOs, strict schemas, rejecting unknown kinds/fields, and decoupling business handlers from deserialization**. Carefully review Jackson default typing/`@JsonTypeInfo`, Json.NET `TypeNameHandling`, System.Text.Json converters, and reflection-based factories. Test nested object graphs as well as queue/cache/legacy migration paths.

And just like other injection topics in this module, **deserialization safety does not replace authorization, resource limits, output encoding, and secret hygiene**. A valid `kind` can still request an unauthorized operation, and a properly bound object can still carry dangerous data toward downstream SQL, shell, URL, HTML, or prompt sinks.

The single most important review question: **"When JSON declares a data type, is it merely choosing a *server-published DTO variant*, or does it hold authority to make the runtime *locate and instantiate a sender-specified class* — and have we proven out-of-allowlist classes cannot be constructed or cause side effects?"**
