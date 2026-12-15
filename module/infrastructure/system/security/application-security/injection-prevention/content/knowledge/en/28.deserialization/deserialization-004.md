# Polymorphic Type Risk: Object Type Selection Risks During Deserialization

> **Chapter:** Deserialization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Polymorphic type risk — when a data format allows input to decide the class/type instantiated in memory. This lesson focuses on the **data -> type/capability selection -> object instantiation** boundary, abuse of type metadata mechanisms, designing permitted type lists, DTO mapping, controlling side effects, and context-specific testing.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **plain-data** deserialization from **polymorphic** deserialization that selects subtypes, instantiates objects, or invokes constructors/setters.
2. Explain why letting clients pick class names through fields like `@class`, `$type`, `__type`, or YAML tags can escalate authority from data to **runtime classes and behavior**.
3. Identify potential consequences: type confusion, broken business logic, gadget-chain side effects, resource access, data integrity loss, and under specific conditions, code execution.
4. Use **DTOs, small discriminators, and enum/registry allowlists** instead of accepting free-form class names or enabling global default typing.
5. Safely configure relevant mechanisms in **Java/Jackson**, **.NET Newtonsoft.Json**, **System.Text.Json**, **Python/PyYAML/Pydantic**, and TypeScript.
6. Understand the limitations of schema validation, type allowlists, sealed classes, data signatures, sandboxes, and API authentication.
7. Build test suites proving **unknown types are never instantiated**, input causes no side effects before authorization, and legacy data does not force enabling dangerous deserializers.
8. Review indirect input sources such as message queues, databases, caches, job payloads, audit records, and file imports.

## 1. From Deserializing Data to Instantiating Objects

**Serialization** transforms a value/object into JSON, YAML, XML, binary, or another format for storage and transmission. **Deserialization** reads that representation back into runtime values.

A data-only JSON example:

```json
{
  "orderId": "ord-1001",
  "amountCents": 250000,
  "currency": "VND"
}
```

The application can parse it into a map/dictionary and validate those three fields. However, many languages support polymorphism: a base class/interface like `PaymentMethod` has multiple subtypes. The deserializer must decide **which concrete object** to instantiate.

Example with a business discriminator:

```json
{
  "kind": "bank_transfer",
  "reference": "TRX-1001"
}
```

The `kind` field can serve as an **enum value** to select one of several pre-designed data variants. This is a legitimate use of polymorphism.

Risk emerges when that same role is elevated to **an arbitrary class name or a request to instantiate object types with capabilities exceeding the API's needs**:

```json
{
  "@class": "com.example.internal.SomePrivilegedProcessor",
  "properties": {
    "example": "demo"
  }
}
```

This payload **only illustrates the type metadata concept**, not an execution exploit. The problem lies in the fact that if a deserializer lets data choose an arbitrary class, it can instantiate a class **outside the endpoint's business schema**.

### 1.1. A Data Field Becomes Runtime Control Authority

```mermaid
flowchart TD
    A["HTTP/queue/file: untrusted JSON or YAML"] --> B["Deserializer reads type metadata"]
    B --> C{"How is the type chosen?"}
    C -->|"Arbitrary class name"| D["Class loading/constructor/setter/runtime hooks"]
    C -->|"Enum + small allowlist"| E["Approved DTO subtype"]
    D --> F["Gadget/side effect/unintended privileged logic"]
    E --> G["Field schema + authorization + business logic"]
```

This is a **capability boundary**: ordinary data should only supply values. A free-form type field can cause the system to select **the application code and side effects** that run during object construction.

### 1.2. Do Not Equate All Polymorphism with a Vulnerability

Polymorphism is not inherently dangerous. For example, a structure permitting only `card` and `bank_transfer` variants, with static field types, depth limits, and zero side effects during parsing, can be built safely.

Evaluating vulnerability requires examining **input control**, **the set of instantiable classes**, **class behavior**, **instantiation process**, and **downstream actions**. Saying "uses an interface" or "has a kind field" is insufficient to conclude whether risk exists.

## 2. Through Which Mechanisms Does Polymorphic Deserialization Operate?

Some libraries allow:

- **Discriminator/property:** reading `kind` to choose a declared subtype.
- **Type metadata:** reading a class/assembly/module name in `@class`, `@type`, `$type`, or a similar property.
- **Default typing:** automatically adding/reading type information for fields declared as `Object`, abstract classes, or interfaces.
- **YAML tags/object constructors:** tags specifying the constructor or object type to create.
- **XML type hints:** type information in `xsi:type` or known-type/resolver mechanisms.
- **Binary object graphs:** formats containing metadata about classes, versions, and reference graphs.
- **Framework-specific mappers:** dynamic rules mapping a field to a class looked up by name.

The exact same JSON string can be processed **very differently** by `JSON.parse` (returning a plain data object) versus an object mapper with arbitrary class instantiation enabled. Never judge risk from JSON alone without knowing **the actual parser/deserializer**.

### 2.1. Is Type Metadata Data or an Instruction?

`{"kind":"card"}` in a fixed DTO schema is **data**; server code decides the permitted branches. `{"@class":"..." }` used to look up a class via reflection and instantiate any class is an **executable structural directive**.

The dangerous boundary commonly appears in code as:

```text
deserialize(rawInput, Object.class)
  -> read class name from rawInput
  -> look up class in classpath/assembly/module
  -> instantiate + invoke setter/constructor/hook
  -> application trusts constructed object as valid data
```

Harm can occur **before** the final business validation step because object instantiation has already taken place.

### 2.2. Easily Overlooked Point: Overly Broad Declared Types

A field declared as `Object`, `Any`, `Serializable`, `interface`, or a base class does not always mean a vulnerability exists. However, overly broad fields often force the deserializer to rely on mechanisms that **determine concrete types**, leading developers to enable global polymorphic metadata.

Example of a model to avoid for request bodies:

```java
// AVOID for untrusted request JSON:
public final class JobRequest {
    public Object payload;
}
```

A DTO can declare explicitly:

```java
public record PaymentRequest(
    String kind,
    String reference,
    long amountCents
) {}
```

Subsequent mapping selects only server-defined actions/subtypes. Complex polymorphism can still use sealed hierarchies/known subtypes without opening arbitrary runtime type resolution.

## 3. Threat Model: Factors That Increase Risk

Risk does not come from a special character in JSON; it comes from combining **untrusted input + dynamic type construction + capability**.

| Factor | Audit Question | Potential Consequence |
|---|---|---|
| Input source | Are any sources from clients, partners, queues, DB imports, or caches? | Data cannot be considered trusted based on storage location. |
| Library | Are default typing, type name handling, or object tags enabled? | Expands the set of instantiable types. |
| Type selector | Does input choose an enum or a class/module/assembly name? | Arbitrary type selection or allowlist bypass. |
| Classpath/assembly | Which classes exist in the runtime? | Gadget surface depends on dependencies. |
| Constructors/setters | Does the deserializer run hooks with side effects? | I/O, behavior execution, or resource modification before validation. |
| Downstream dispatch | Is `process()`/`execute()` called on a data-selected object? | Data selects business capabilities. |
| Process privileges | What file/network/DB permissions does the service hold? | Increases impact if unintended actions occur. |
| Authentication | Is the caller logged in? | Authenticated users can still send dangerous inputs. |
| Resource limits | Are bytes, object graph, depth, and cycles bounded? | DoS/resource exhaustion. |
| Logging/errors | Are type names/classpaths/stack traces reflected? | Leaks structure and aids reconnaissance. |

### 3.1. Gadget Chains and Side Effects

A **gadget** is an existing class/method in the application or a dependency that, in an unsafe deserialization context, can be used to produce unintended behavior. A **gadget chain** combines multiple behaviors and, under specific conditions, can cause major impact.

You do not need a specific exploit payload to identify the design flaw: **whenever input is allowed to pick business-unrelated classes and invoke their initializers/hooks, the surface exceeds the API contract**.

Not every class is a gadget, and not every deserialization of type metadata leads to RCE. Impact must be evaluated against **library/version, dependency graph, privileges, and real execution paths**.

### 3.2. Side Effects Can Occur Before Business Logic

```mermaid
flowchart LR
    A["Input JSON"] --> B["Type resolver"]
    B --> C["Constructor/setters/hook"]
    C --> D["Business validate()"]
    D --> E["Authorize + execute"]
    C --> F["Side effect before checking?"]
```

If a side effect already occurred at C, a `validate()` error at D **cannot undo** that action. Therefore, defenses must sit **before type resolution/instantiation**.

### 3.3. Object-Type Confusion Differs from Business Authorization

Even if the deserializer permits only valid subtypes, one variant may represent a sensitive action like issuing a refund, deleting data, or sending a notification. An **allowed subtype** does not mean the caller is authorized to perform the action.

Verify **authentication, object-level authorization, tenant, role, scope, and business state** after parsing into plain data, **before executing side effects**.

## 4. Code/Config Signs to Inspect

### 4.1. Arbitrary Class Names from JSON

```json
{
  "@class": "com.example.jobs.InternalMaintenanceJob",
  "taskId": "demo"
}
```

If the framework treats `@class` as the class name to instantiate, this is a risk area. However, if the parser treats it only as an unused text field or the schema rejects it, the payload above **does not execute on its own**.

### 4.2. Global Type Metadata

APIs/configs commonly worth auditing:

- Jackson `activateDefaultTyping(...)`, `enableDefaultTyping(...)` (legacy API), `@JsonTypeInfo(use = Id.CLASS)`.
- Newtonsoft.Json `TypeNameHandling` other than `None`, especially with untrusted input.
- YAML loaders with broad object tags/constructors, unlike safe scalar/map loaders.
- Java native `ObjectInputStream`, Python `pickle.loads`, and many binary object serializers.
- Custom serialization binders/resolvers using reflection or client-supplied class names.
- XML serializers with overly broad dynamic/known-type rules or extension points instantiating arbitrary objects.

**Inspect the actual deserialization path.** A codebase might use a safe JSON parser at the HTTP layer while a worker/caching component later deserializes into an object graph with type metadata.

### 4.3. Data in DB, Queue, or Cache Does Not Mean Trusted

Example flow:

```text
Request -> save raw job payload to database
        -> job worker reads payload hours later
        -> deserialize into base interface
        -> type metadata selects implementation
        -> worker runs with stronger privileges than HTTP server
```

This is a form of **second-order unsafe deserialization**. Stored data retains its untrusted provenance. The worker needs the same input policy—or even stricter if it holds higher capabilities.

## 5. Defense Principle: Data-First, Not Class-First

### 5.1. Design the Input Schema as Data

Suppose a domain has two display command types; there is no need to instantiate executable classes from JSON:

```json
{
  "kind": "email",
  "targetId": "contact-1001",
  "templateId": "welcome",
  "parameters": {
    "displayName": "Mai"
  }
}
```

Here `kind` can only be a small enum, `targetId` must be an identifier, `templateId` must be chosen from a template registry, and `parameters` has a schema/limits. **Do not let raw input choose handler classes, method names, or template source.**

### 5.2. Explicit Mapping from Discriminator to DTO

```text
1. Receive bytes within limits.
2. Parse into map/JSON tree without auto-instantiating arbitrary classes.
3. Validate root object and discriminator: allowed enum.
4. Validate per-variant schema.
5. Convert to side-effect-free DTO.
6. Check permissions/quotas/state for current identity.
7. Dispatch to statically declared application handler.
8. Record audit/event after valid transaction.
```

This makes it auditable **exactly how many types/behaviors** can pass through the API.

### 5.3. Deny Unknown Types; No "Fallback Class"

If input contains an unknown `kind`, return a contract error such as `UNSUPPORTED_KIND`. Do not automatically look up a similarly named class or use a broader-privilege `defaultImpl`. If versioning is needed, use explicit schema versions/compatibility mappings.

### 5.4. Do Not Accept Class/Assembly Names Directly

An allowlist like `allowedPackages = ["com.myapp."]` can be too broad when the package also contains privileged classes. **Allowlists should bind to lists of concrete DTO types and exact business behaviors**, rather than using a large namespace as a proxy for trust.

### 5.5. Separate "Parse" from "Execute"

Do not invoke job handlers immediately when the deserializer creates an object. A safe pipeline should have:

- **Parse**: extract plain values, no unexpected I/O.
- **Validate**: check schema, field limits, enums, subtypes.
- **Authorize**: check roles, tenants, object-specific permissions.
- **Execute**: server-owned handler performs actions with logging/quotas.

This also aligns with the general principle of injection prevention: data must not turn into commands, queries, code, or **class-selection capabilities**.

## 6. Distinguishing Polymorphic Type Risk from Adjacent Flaws

| Issue | Characteristic | Example |
|---|---|---|
| Polymorphic unsafe deserialization | Input decides concrete type/constructor or chain | `@class`/`$type` decides class |
| Mass assignment | Input writes unintended fields on **an already chosen object type** | `isAdmin=true` or `status=approved` |
| Type confusion | System misinterprets shape/type or contract across components | Object treated as wrong subtype |
| Command injection | Data becomes shell syntax/command structure | Concatenating raw strings into `sh -c` |
| Template injection | Data is compiled as template expression | `render_template_string(user_input)` |
| JSON parser DoS | Document too large/deep or too many cycles/objects | Huge nested arrays |
| Business authorization bypass | User operates on out-of-scope object/action | `refund` on another tenant's transaction |

These flaws can **co-occur**. For instance, a payload uses a type selector to invoke a schema-permitted action while also trying to set `isAdmin`. Control **variant allowlists**, **field schemas**, **business permissions**, and **side effects** together.


## 7. Java/Jackson: Do Not Enable Default Typing for Untrusted JSON

Jackson supports polymorphic deserialization via annotations, type identifiers, default typing, and polymorphic type validators. The defensive goal is not only "having a secure serializer," but **preventing input from selecting arbitrary classes on the classpath**.

### 7.1. Anti-Pattern: Global Default Typing

Pattern to avoid for untrusted request/queue inputs:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

// AVOID: enabling broad default typing for external data.
// ObjectMapper mapper = new ObjectMapper();
// mapper.activateDefaultTyping(
//     permissivePolymorphicTypeValidator,
//     ObjectMapper.DefaultTyping.NON_FINAL
// );
// Object value = mapper.readValue(untrustedJson, Object.class);
```

When default typing permits type metadata to specify many concrete classes, the instantiable class set expands sharply with the classpath/dependencies. The issue is not merely the method name: **permitted types and constructed objects** form the boundary to control.

Jackson had `enableDefaultTyping(...)` in older releases and `activateDefaultTyping(...)` with `PolymorphicTypeValidator` in newer ones. Do not guess versions and behavior from the snippet above; audit the actual configuration and corresponding documentation during implementation.

### 7.2. When Only a JSON DTO Is Needed: No Type Metadata

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public record NotificationRequest(
    String kind,
    String contactId,
    String templateId
) {}

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Input cannot choose runtime class; creates only this exact DTO.
NotificationRequest input =
    mapper.readValue(requestJson, NotificationRequest.class);
```

In the next step:

- `kind` must belong to a server-declared enum, such as `email` or `sms`.
- `contactId` is an ID requiring existence and authorization checks, not letting callers pick arbitrary recipients.
- `templateId` must come from an approved template registry, never compiling input as template source.
- Limit field lengths, JSON bytes/depth, and request rate.
- Ensure record constructors/custom deserializers are never used for side effects; DTOs should be pure values.

**Note:** `FAIL_ON_UNKNOWN_PROPERTIES` rejects extra fields per contract, but does not prevent arbitrary type loading if another mapper in the pipeline enables global default typing.

### 7.3. When Polymorphism Is Truly Needed: Explicit Subtype Allowlist

Example interface with exactly two application-defined variants:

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
        value = EmailInput.class, name = "email"
    ),
    @JsonSubTypes.Type(
        value = SmsInput.class, name = "sms"
    )
})
public sealed interface NotificationInput
    permits EmailInput, SmsInput {
}

public record EmailInput(
    String contactId,
    String templateId
) implements NotificationInput {
}

public record SmsInput(
    String contactId,
    String message
) implements NotificationInput {
}
```

Use a mapper **without default typing enabled**:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);

NotificationInput input =
    mapper.readValue(requestJson, NotificationInput.class);
```

JSON:

```json
{
  "kind": "email",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

This design makes the type resolver choose **only classes registered by business name**. JSON containing `"kind":"com.example.internal.AdminJob"` will not become a request to load a class by name: that value **is not in the supported discriminator set**.

**Key review points:**

1. `Id.NAME` with concrete subtype registration differs from `Id.CLASS` or `Id.MINIMAL_CLASS`, which embed class names in the data representation.
2. `@JsonSubTypes`/sealed hierarchies narrow the choice; **they do not verify** field values, tenants, roles, or downstream operations.
3. Never declare a subtype whose constructor, setter, or custom deserializer performs network/file/DB actions while input is unvalidated/unauthorized.
4. The subtype set must be **small enough for the specific endpoint**, not every class in the application namespace.
5. Test unknown discriminators, missing discriminators, object shape mismatches, unknown fields, and default implementation behavior.
6. If a polymorphic type appears across multiple APIs, check every place using that base type; being permitted on one route does not mean permitted on all routes.

### 7.4. Configurations That Easily Break the Allowlist

Patterns to watch out for:

- `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` with untrusted data.
- `@JsonTypeInfo(use = JsonTypeInfo.Id.MINIMAL_CLASS)`, which despite shorter metadata can still involve class names.
- Pointing `Id.NAME` to a custom resolver that reflects over arbitrary classes or resolves classes from input strings.
- Enabling default typing globally while hoping a few DTO annotations block everything.
- Setting an overly broad `defaultImpl` subtype just to "parse successfully" on unfamiliar kinds.
- Registering subtypes with side-effecting constructors/setters.
- Using `PolymorphicTypeValidator` with overly broad regex/package prefixes and treating it as equivalent to a concrete type list.

### 7.5. When Legacy Requires Some Type Metadata

Legacy systems may have stored JSON alongside class types. Safe migration can:

1. Identify **the exact set of legacy types** ever stored.
2. Read the data using a migration parser with restricted privileges, without broad privileged DB/network access.
3. Map **each exact legacy discriminator** to a new DTO via a static table.
4. Validate records before conversion/writing.
5. Rewrite under a new schema version containing business discriminators, not FQCNs.
6. After migration, disable general type-name resolution.
7. Test that payloads with unknown types are rejected **before instantiating any out-of-allowlist class**.

Never elevate production deserializer privileges merely because some historical records contain type metadata.

## 8. Newtonsoft.Json (.NET): Avoid `TypeNameHandling` on External Data

`Newtonsoft.Json` (Json.NET) offers the `TypeNameHandling` setting for serializing/deserializing type metadata. For untrusted JSON input, **avoid modes other than `None` unless a very tight, verified type restriction is in place**.

### 8.1. Simple DTO Deserialization Path

```csharp
using Newtonsoft.Json;

public sealed class NotificationRequest
{
    public string Kind { get; set; } = "";
    public string ContactId { get; set; } = "";
    public string TemplateId { get; set; } = "";
}

var settings = new JsonSerializerSettings
{
    TypeNameHandling = TypeNameHandling.None,
    MissingMemberHandling = MissingMemberHandling.Error,
    MaxDepth = 32
};

NotificationRequest? value =
    JsonConvert.DeserializeObject<NotificationRequest>(
        requestJson, settings
    );

if (value is null)
{
    throw new ArgumentException("Invalid request");
}

// Still validate enums, lengths, and object-level authorization.
```

`TypeNameHandling.None` prevents Json.NET's type-name metadata mechanism from selecting arbitrary types in general settings. Still check:

- Property-level settings or attributes may override behavior in some cases.
- Custom converters/resolvers may perform type selection based on input.
- DTO fields remain exposed to mass assignment; `MissingMemberHandling.Error` is only a shape control.
- Limit request bytes before parsing; `MaxDepth` is a parser-only limit and does not replace body limits.
- Deserializing into a specific type does not replace business authorization.

### 8.2. Anti-Pattern: Enabling `TypeNameHandling.All` for Convenience

```csharp
// AVOID with untrusted request payloads:
// var settings = new JsonSerializerSettings
// {
//     TypeNameHandling = TypeNameHandling.All
// };
// var obj = JsonConvert.DeserializeObject<object>(
//     incomingJson, settings
// );
```

A serializer permitted to resolve types via `$type` can instantiate classes outside domain DTOs if configuration is not strictly constrained. Depending on assembly classes and versions, the outcome can be severe.

### 8.3. A Binder Is Not a Free Pass for Arbitrary Type Resolution

A custom `ISerializationBinder` can map legacy type metadata names to an approved set of types, but must:

- Return only an **exact class allowlist**, never looking up types by arbitrary namespace prefix.
- Never load assemblies/modules dynamically from input.
- Never apply `Type.GetType(userString)` freely.
- Inspect generic/nested types and subtype registrations too.
- Ensure approved types have no side-effecting deserialization hooks.
- Test missing/unknown types, version mismatches, and fallback behavior.

For new APIs, the simplest choice remains `TypeNameHandling.None` + DTOs/explicit discriminator mapping.

## 9. System.Text.Json: Polymorphism via Declared Metadata

`System.Text.Json` parses objects into concrete target types by default and does not automatically pick arbitrary CLR classes simply because JSON contains a `$type` string. On .NET versions supporting polymorphism annotations (such as .NET 7+), concrete derived types can be declared.

### 9.1. Type Registry Example Using Attributes

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

[JsonPolymorphic(TypeDiscriminatorPropertyName = "kind")]
[JsonDerivedType(typeof(EmailNotification), "email")]
[JsonDerivedType(typeof(SmsNotification), "sms")]
public abstract class NotificationInput
{
    public string ContactId { get; set; } = "";
}

public sealed class EmailNotification : NotificationInput
{
    public string TemplateId { get; set; } = "";
}

public sealed class SmsNotification : NotificationInput
{
    public string Message { get; set; } = "";
}

var options = new JsonSerializerOptions
{
    PropertyNameCaseInsensitive = false,
    MaxDepth = 32
};

NotificationInput? item =
    JsonSerializer.Deserialize<NotificationInput>(
        requestJson, options
    );

if (item is null)
{
    throw new JsonException("Empty notification");
}
```

This is **known-subtype mapping**; `"kind":"email"` and `"kind":"sms"` correspond to declared classes. There is no automatic rule interpreting an arbitrary value as a CLR class name to look up.

**Practical notes:**

- Unknown/missing discriminator behavior, unregistered derived types, and fallbacks can be customized via options/attributes/converters; test **the exact deployed config and version**.
- Deserialization should only construct DTOs; never send email/SMS inside setters, constructors, or custom converters.
- Validate `ContactId`/`TemplateId`/`Message` after parsing; bound lengths and verify the proper recipient/tenant.
- If a custom `JsonConverter` uses reflection to instantiate arbitrary types from `kind`, it can **bypass the benefits** of known derived-type annotations.
- Bound depth and request bytes; do not treat typed deserialization as immunity to all DoS.

### 9.2. For APIs with Few Variants, a Manual Switch Is Often Easier to Audit

An endpoint with just two command types can parse `JsonDocument`/`JsonElement`, inspect the discriminator, and deserialize into **two fixed concrete DTO classes**. This reduces reliance on reflection/complex polymorphic configurations and lets you define exact schemas per variant.

You are not required to use framework polymorphism features simply because the domain has a base interface.

## 10. TypeScript/JavaScript: `JSON.parse` Differs from Dynamic Class Construction

Ordinary `JSON.parse` returns plain JavaScript data objects/arrays/primitives. A `"className"` field in JSON **does not instantiate that class automatically**.

Risk arises when code turns strings into constructor or method selections:

```ts
// AVOID: user input decides class/constructor.
const value = JSON.parse(inputJson);
const Constructor = (globalThis as any)[value.className];
const task = new Constructor(value.options);
task.run();
```

The snippet shows **capability selection from the global object**, not `JSON.parse` causing code execution by itself. Issues also include prototype pollution/mass assignment if subsequent code merges input arbitrarily, which is a separate risk class.

### 10.1. Parse JSON as unknown, Then Validate

In TypeScript, writing `const value = JSON.parse(raw) as TrustedRequest` **performs no runtime validation**. `as` only affects the type checker, controlling neither bytes nor classes.

A straightforward design:

```ts
type EmailInput = {
  kind: "email";
  contactId: string;
  templateId: string;
};

type SmsInput = {
  kind: "sms";
  contactId: string;
  message: string;
};

type NotificationInput = EmailInput | SmsInput;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseNotification(rawJson: string): NotificationInput {
  const raw: unknown = JSON.parse(rawJson);

  if (!isRecord(raw)) {
    throw new Error("Invalid request");
  }

  if (typeof raw.contactId !== "string" ||
      raw.contactId.length < 1 ||
      raw.contactId.length > 80) {
    throw new Error("Invalid contact ID");
  }

  if (raw.kind === "email") {
    if (typeof raw.templateId !== "string" ||
        raw.templateId.length > 80 ||
        raw.templateId.length === 0) {
      throw new Error("Invalid template ID");
    }
    return {
      kind: "email",
      contactId: raw.contactId,
      templateId: raw.templateId,
    };
  }

  if (raw.kind === "sms") {
    if (typeof raw.message !== "string" ||
        raw.message.length > 500 ||
        raw.message.length === 0) {
      throw new Error("Invalid message");
    }
    return {
      kind: "sms",
      contactId: raw.contactId,
      message: raw.message,
    };
  }

  throw new Error("Unsupported kind");
}
```

### 10.2. Dispatch Handlers via a Fixed Switch/Registry

```ts
async function executeNotification(
  input: NotificationInput,
  identity: Identity
): Promise<void> {
  // Check actor and permission for this contact before side effects.
  const contact = await requireAuthorizedContact(
    identity,
    input.contactId
  );

  switch (input.kind) {
    case "email":
      await sendApprovedEmailTemplate(contact, input.templateId);
      return;
    case "sms":
      await sendMessageWithQuota(contact, input.message);
      return;
  }
}
```

`Identity` and `requireAuthorizedContact`/`sendApprovedEmailTemplate`/`sendMessageWithQuota` are abstractions illustrating **validation -> authorization -> execute**, not complete copy-paste runnable code.

Note that `contactId` is not proof of authorization; even though `kind` is in the allowlist, the backend must verify permissions to avoid notifying another tenant's contact.

### 10.3. Do Not Access `handlers[input.kind]` Before Validating the Key

An object registry with known keys is often useful, yet JavaScript object/property lookup also involves the prototype chain and special keys. When using a registry:

- Ensure `kind` has been **enum-validated**.
- Use a `switch` or a `Map` with static keys; avoid looking up constructors from `globalThis`, `window`, or DI containers.
- Never `Object.assign` raw JSON onto objects holding methods/capabilities.
- Never use `eval`, `new Function`, or dynamic imports driven by user type strings.
- Never treat "already parsed JSON" as proof that an object has been runtime-validated.

## 11. Type Selection Capability Must Be Scoped to the Endpoint

Even if the application as a whole defines many subtypes, **each endpoint may permit only a small subset**.

Example flows:

| Flow | Valid Variants | Variants to Reject Despite Existing in Codebase |
|---|---|---|
| User-triggered notification | `email`, `sms` within quota | `system_broadcast`, `admin_job` |
| Scheduled internal worker | Signed and registered tasks | Class name from raw queue payload |
| Report import | `csv`, `xlsx` per permissions | Plugin loader or executable job |
| Admin settings | Dedicated set of settings DTOs | Arbitrary application service object |

Designing a single shared `Job` base class for both `UserNotification` and `PrivilegedMaintenance`, then letting all APIs deserialize into `Job`, enlarges the blast radius. A **per-route/role/source subtype allowlist** is much easier to control than a global registry containing every job type.


## 12. Python: Distinguish YAML Data from Object Graphs

Python supports formats capable of building arbitrary objects. Key principle: **external input must become validated data values only**, not instructions to restore runtime classes/hooks.

### 12.1. `yaml.safe_load` and Its Limits

```yaml
kind: email
contactId: contact-1001
templateId: welcome
```

Can be parsed into a mapping and checked against a schema:

```python
import yaml

VALID_KINDS = {"email", "sms"}

def parse_notification_yaml(text: str) -> dict:
    if not isinstance(text, str) or len(text) > 100_000:
        raise ValueError("Invalid input length")

    # Do not use an unsafe object-capable loader.
    data = yaml.safe_load(text)

    if not isinstance(data, dict):
        raise ValueError("Expected a mapping")
    if data.get("kind") not in VALID_KINDS:
        raise ValueError("Unsupported notification kind")
    return data
```

`yaml.safe_load` avoids Python-specific object constructors of unsafe loaders, yet **does not automatically** verify field schemas, object-level authorization, depth/complexity limits, or downstream logic. A YAML parser can also consume significant resources on deep/large inputs; quotas and tests are needed.

### 12.2. Avoid Broad Object Tags/Constructors

A YAML tag can describe an object type rather than a data scalar/map:

```yaml
# Tag syntax example, not an exploit payload.
kind: !!python/name:example.module.SomeClass
```

Do not use loaders that allow senders to request instantiating arbitrary Python classes. With `yaml.load`, behavior depends on the `Loader` argument and version, so audit **the actual loader** rather than judging by function name. If a business YAML tag is needed, map tags via a registry of **exact safe DTO types** with zero side effects during parsing.

### 12.3. `pickle` Is More Dangerous Than JSON Metadata

`pickle` is a Python object serialization protocol, not a safe data interchange format for clients. Unpickling untrusted bytes can execute unintended hooks/behaviors.

```python
import pickle

# AVOID:
# obj = pickle.loads(request_body)
```

There is no universal regex solution to strip a few class names/opcodes from pickle. Use JSON/Protobuf or a schema-driven data protocol for external data, and restrict worker capabilities. A pickle from a DB/cache/queue is also not automatically trusted if the source is controlled by users or another producer.

### 12.4. Pydantic v2 Discriminated Unions

A way to select between two data variants via `Literal` instead of input class names:

```python
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

class EmailInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["email"]
    contact_id: str = Field(min_length=1, max_length=80)
    template_id: str = Field(min_length=1, max_length=80)

class SmsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["sms"]
    contact_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=500)

Input = Annotated[
    Union[EmailInput, SmsInput],
    Field(discriminator="kind"),
]

validated = TypeAdapter(Input).validate_python({
    "kind": "email",
    "contact_id": "contact-1001",
    "template_id": "welcome",
})
```

The framework picks developer-declared DTOs rather than looking up classes from raw user strings. However, validators and custom types still execute code; avoid network/DB access or business actions inside validation, especially **before authenticating sender permissions**.

## 13. XML, Java Native, and .NET Binary Serialization

### 13.1. XML `xsi:type` Has Schema Semantics

```xml
<notification
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="EmailNotification">
  <contactId>contact-1001</contactId>
</notification>
```

`xsi:type` can be used by an XML schema/serializer to identify a known derived type. Not every XML parser instantiates arbitrary runtime classes from this value. Risk depends on **known-type registries, custom type resolvers, XML schemas**, and subsequent application code.

Inspect both boundaries **independently**:

- **XXE/XML resource resolution:** DTDs, external entities, XInclude/XSLT/XSD URI loading.
- **Polymorphic deserialization:** which types/constructors/converters or handlers input selects.

Disabling DTDs does not restrict `xsi:type` on its own; restricting derived types does not prevent XXE on its own.

### 13.2. Java Native `ObjectInputStream`

Java object serialization can restore object graphs, references, and class-specific callbacks/hooks. Do not use `ObjectInputStream` on untrusted bytes when a schema-driven data protocol can be chosen.

In legacy systems, `ObjectInputFilter` can bound classes/depth/references/bytes when configured correctly; it is a **risk-reduction layer**, not a reason to pass arbitrary classes through the filter. Do not use a broad package allowlist merely because several classes share a namespace.

### 13.3. .NET Legacy Object Serializers

Some older .NET binary serializers can construct CLR object graphs from type metadata. `BinaryFormatter` is an example of legacy technology unsuitable for untrusted data that has been restricted/removed in modern .NET depending on the runtime. Do not re-enable it to fix compatibility errors; migrate to JSON/Protobuf/data-only formats with schemas and security reviews.

### 13.4. Protobuf, Avro, and Schema-Driven Protocols

A Protobuf `oneof` or schema union can restrict selection to **data variants**. This is superior to arbitrary class names, yet does not replace:

- Authentication and object/tenant authorization.
- Field length/range validation.
- Rate, byte/depth/collection limits.
- Checking handlers for side effects.
- Restricting dynamic type URLs/registries if supported by the protocol or code.

Do not confuse "parsed valid schema" with "action authorized."

## 14. Trust Boundaries Across Queues, Databases, Caches, and SDKs

Data stored or transported through infrastructure is not automatically fully trusted. A queue message may hold content collected by another API, then processed by a worker with broader privileges.

```mermaid
flowchart TD
    A["Untrusted HTTP client"] --> B["Store raw payload"]
    B --> C["Database / queue / cache"]
    C --> D["Worker deserializes with type metadata"]
    D --> E{"Which type set is selected?"}
    E -->|"Arbitrary class names"| F["Constructor/hook with capabilities"]
    E -->|"Schema + allowlist"| G["DTO, validate, authorize"]
    G --> H["Server-owned handler"]
```

### 14.1. Each Deserialization Path Needs Its Own Policy

- An HTTP endpoint may parse JSON into a DTO while a worker enables default typing.
- A cache loader may deserialize objects using class names stored in the record.
- An integration SDK may provide converters for custom `type` or `class` fields that dynamically instantiate handlers.
- A plugin system may extend the registry when new plugins are installed; control **who can register types**.
- Log/event replay may use legacy serializers already removed from HTTP paths.

Do not conclude a system is safe solely because **one** `ObjectMapper` is tightly configured. Inventory every place object graphs are parsed.

### 14.2. Webhook Signatures/Queue ACLs Do Not Replace Type Allowlists

Webhook HMAC verification can prove a payload was sent by a partner holding the key and unmodified in transit; it **does not grant the partner authority to instantiate arbitrary application objects**. Queue ACLs similarly restrict who can publish, without automatically controlling subtypes/capabilities inside payloads.

### 14.3. Dead-Letter Instead of Fallback

When a worker encounters an unknown `kind`, do not retry with a deserializer that permits global type names. Send to a dead-letter queue with an error code/schema version and minimal metadata, without logging sensitive raw content or retrying infinitely.

A pipeline should be designed as:

```text
Parse data-only event
  -> validate schema version + type discriminator
  -> reject unknown subtype
  -> recheck tenant / object permissions
  -> idempotency + quota
  -> execute known handler
  -> audit minimal metadata
```

### 14.4. Deserializer Side Effects Cannot Be Undone by the Controller

If a constructor or custom converter already sent a network request during deserialization, the controller returning 400 afterward cannot retract that side effect. **Never place business actions in object creation/validation hooks**, and run serializers in restricted environments when forced to process legacy data.

## 15. Versioning and Migration Without Enabling Arbitrary Class Loading

### 15.1. Use Schema Versions and Business Discriminators

```json
{
  "schemaVersion": 2,
  "kind": "email",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

`schemaVersion` and `kind` should be server-supported values, not FQCNs. Class/assembly names change easily during code refactoring and create pressure to open **reflective fallback resolvers**.

### 15.2. Migrate Legacy Data via Exact Mappings

Example legacy record:

```json
{
  "@class": "com.example.v1.EmailJob",
  "contactId": "contact-1001",
  "template": "welcome"
}
```

Do not deserialize `com.example.v1.EmailJob` into a class. Parse a plain JSON tree/data, then match the literal string against an approved mapping table:

```text
"com.example.v1.EmailJob" -> { schemaVersion: 2, kind: "email" }
"com.example.v1.SmsJob"   -> { schemaVersion: 2, kind: "sms" }
any other class name      -> reject/quarantine
```

Data fields are revalidated and converted into the new DTO. Migration tools should run with minimal file/network/DB privileges, with auditing, unknown-type tests, quotas, and rollback. **String mapping is not dynamic class loading**.

### 15.3. Unknown Subtypes Must Have Consistent Behavior

- HTTP API: 400/422 with a code like `UNSUPPORTED_KIND`.
- Queue: dead-letter and alert metadata, never execute.
- Database migration: quarantine record, never instantiate unfamiliar classes.
- Cache: safe cache miss/invalidation, never switch to an unsafe decoder.
- SDK: adapter rejects out-of-contract types.

Do not use `defaultImpl` or broad-privilege fallback handlers to "make all old data run."

### 15.4. Changing Libraries Changes the Boundary

Upgrading Jackson/Newtonsoft/Pydantic, swapping serializers, or adding custom converters or plugins can alter the set of accepted subtypes. On every update, verify:

1. Unknown types are still blocked.
2. No undeclared class/assembly names appear in the public protocol.
3. No unintended global default typing is introduced.
4. No new validators/constructors introduce side effects.
5. Subtypes are not accidentally opened on lower-privilege endpoints.
6. Schema versions and compatibility mappings match the contract.


## 16. Case Study: Multi-Channel Notifications Received by API and Queued to Workers

An application supports sending notifications to contacts within the same tenant. The endpoint accepts JSON and writes a job to a queue. There are two valid job types:

- `email`: uses an allowlisted template ID.
- `sms`: uses length-bounded message text.

The system also contains internal classes such as `AdminMaintenanceJob`, `ExportAllCustomersJob`, and `WebhookSyncJob`, yet **these are not job types a user API may launch**.

### 16.1. Dangerous Design

```java
// Unsafe pseudocode:
Object job = mapperWithBroadDefaultTyping.readValue(
    requestBody, Object.class
);
queue.send(job);
```

Worker:

```java
// Unsafe pseudocode:
Object job = legacyDeserialize(messageBytes);
((Runnable) job).run();
```

If type metadata from the request chooses the class and the worker runs with broader privileges than the HTTP server, a user can influence which code is instantiated/dispatched. Even without a gadget chain leading to RCE, selecting an **out-of-contract job class** can still cause privilege and business integrity flaws.

### 16.2. Proposed Safe Layered Architecture

```mermaid
flowchart TD
    A["Request JSON + auth"] --> B["Body size/rate limit"]
    B --> C["Parse data-only JSON tree"]
    C --> D["Schema version + kind enum"]
    D --> E["Validate variant DTO"]
    E --> F["Authorize contact/template/tenant"]
    F --> G["Publish bounded data-only event"]
    G --> H["Worker revalidates schema + kind"]
    H --> I["Idempotency + rate quota"]
    I --> J["Fixed handler registry"]
    D --> X["Unknown type: 4xx with no side effects"]
    H --> Y["Bad event: dead letter"]
```

Do not serialize a class instance carrying DB connections, methods, injected services, or runtime hooks into the queue. Messages should contain **only the required data fields**.

### 16.3. Permitted Event Contract

```json
{
  "schemaVersion": 1,
  "kind": "email",
  "jobId": "job-1001",
  "tenantId": "tenant-42",
  "contactId": "contact-1001",
  "templateId": "welcome"
}
```

**Privilege warning:** `tenantId` in the event must originate from a verified trusted identity/producer, not blindly copied from the request. The consumer must authenticate the producer/trust boundary and may need to recheck permission scopes, especially when multiple producers share a queue.

### 16.4. Rules Inside the DTO

| Variant | Permitted Fields | Validation Conditions |
|---|---|---|
| `email` | `kind`, `contactId`, `templateId` | Literal `kind`; contact belongs to tenant; allowlisted template ID; quota. |
| `sms` | `kind`, `contactId`, `message` | Text length/charset policy; contact belongs to tenant; quota. |
| Anything else | None | Reject; never look up classes by name. |

Distinguish **a schema-valid `kind` field** from **permission to execute the action**. For example, a user permitted to view a contact may lack permission to send SMS; the handler must still enforce roles/feature flags/quotas.

### 16.5. Never Run Side Effects in Constructors

Some code tries to be "convenient" by sending email inside the constructor:

```java
// AVOID in DTOs received from a deserializer:
public final class EmailCommand {
    public EmailCommand(String target, String template) {
        // Do not send email immediately in the constructor.
        // mailService.send(target, template);
    }
}
```

Create only a data object during parsing. Actions execute after **field validation, authorization, idempotency, and rate limits** complete. A side-effecting constructor can run before the server even knows whether the subtype is valid.

### 16.6. Errors and Logging

Input with an unknown type should return a public error:

```json
{
  "code": "UNSUPPORTED_NOTIFICATION_KIND",
  "message": "Notification kind is not supported.",
  "requestId": "req-demo-001"
}
```

Never return classpaths, assembly names, lists of "gadgets," or raw exception stack traces. Privileged logs/audits can record `requestId`, schema version, actor ID, phase, and code; avoid logging entire payloads containing message text, tokens, or contact PII unnecessarily.

## 17. Polymorphic Type Risk Testing Matrix

The goal of testing is proving **unknown/unapproved types are not instantiated, execute no side effects, do not break permission boundaries, and do not cause DoS**. Use harmless dummy subtypes in the test harness; OS-executing exploit payloads are unnecessary.

| Category | Input or Configuration | Expected Outcome |
|---|---|---|
| Valid email subtype | `kind=email` with valid schema | Email DTO created, zero side effects before authz. |
| Valid SMS subtype | `kind=sms` with valid schema | SMS DTO created, within field limits. |
| Missing discriminator | Missing `kind` | 4xx/validation error; no privileged default. |
| Unknown discriminator | `kind=admin_job` | Reject; no fallback/dynamic class lookup. |
| Fully qualified class name | `kind=com.example.AdminJob` | Does not load class from this string. |
| Jackson `@class` | Input containing arbitrary `@class` | Does not trigger default typing on hardened API. |
| Newtonsoft `$type` | Field specifying out-of-contract CLR type | Does not instantiate type from metadata. |
| Nested type metadata | Nested object containing `@class`/`$type` | Cannot bypass via nested fields. |
| Extra fields | `isAdmin`, `overrideTenant` | Rejected or safely ignored; no mass assignment. |
| Wrong field type | Array instead of string or object instead of ID | Rejected by parser/schema validation. |
| Null/empty | `null`, empty object, empty string | Does not run default handler. |
| Duplicate discriminator | Two different `kind` properties | Parser/policy handles consistently; tested on target library. |
| Case variant | `Email`, `EMAIL` | Does not accidentally widen allowlist due to casing. |
| Numeric discriminator | `kind=1` | Accepted only if explicitly contracted; avoid implicit coercion. |
| Version mismatch | Unsupported `schemaVersion` | 4xx/dead-letter, no unsafe legacy fallback. |
| Constructor side effect | Instrumented test subtype | I/O counter stays 0 prior to authorization. |
| Custom converter | Converter resolving arbitrary types | Only exact DTO registry permitted. |
| Package-prefix allowlist | New class added to package | Does not automatically become a user-endpoint subtype. |
| Worker queue | Data arriving from another producer | Consumer revalidates; no trust in arbitrary types. |
| Cache record | Cache holding unfamiliar object metadata | Reject/invalidate; no unpickle/unsafe decode. |
| YAML tag | Object tag outside `safe_load` | Does not instantiate Python objects. |
| Python pickle | Untrusted serialized bytes | Never calls `pickle.loads` on external path. |
| XML type hint | `xsi:type` outside known schema | Does not create arbitrary classes/types. |
| XML XXE | XML with external DOCTYPE/entity | Independent resource policy; no file/URL resolution. |
| Oversized JSON/YAML | Bytes over limit | Rejected before parsing; no unbounded buffering. |
| Deep/large graph | Many nested objects/collections | Depth/node/CPU/RAM/timeout quotas enforced. |
| Cross-tenant contact | Contact ID from another tenant | Rejected by authorization; no notification sent. |
| Unauthorized SMS | User only permitted email | Does not dispatch SMS handler. |
| Double submit/replay | Same `jobId` multiple times | Idempotency and quotas work. |
| Logging/error | Type metadata with paths/PII | Public response reflects no sensitive data. |

### 17.1. Testing Unknown Types with Jackson (JUnit)

Assuming `NotificationInput` declares only `email` and `sms` as in section 7:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.InvalidTypeIdException;

class NotificationTypeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void unknownDiscriminatorIsRejected() {
        String json = """
            {
              "kind": "admin_job",
              "contactId": "contact-1001"
            }
            """;

        assertThrows(
            InvalidTypeIdException.class,
            () -> mapper.readValue(json, NotificationInput.class)
        );
    }
}
```

This test verifies one behavior of the chosen mapper/annotations. It **does not prove** another mapper with default typing enabled does not exist, nor does it confirm subtype constructors or the worker pipeline lack side effects. Full application integration testing is needed.

### 17.2. TypeScript Test for Non-Execution of Handlers

```ts
import assert from "node:assert/strict";

let executed = 0;

function dispatchForTest(raw: string) {
  const value = parseNotification(raw); // data-only validator

  switch (value.kind) {
    case "email":
    case "sms":
      executed += 1;
      break;
  }
}

assert.throws(() => {
  dispatchForTest(JSON.stringify({
    kind: "admin_job",
    className: "ExamplePrivilegedClass",
    contactId: "contact-1001"
  }));
});

assert.equal(executed, 0);
```

If real tests involve queues or networks, mock/expose counters for **constructors, DB writes, HTTP calls, and email/SMS sends**. Checking only HTTP 400 status is insufficient when side effects can occur early.

### 17.3. Library- and Version-Specific Tests

- **Jackson:** verify `Id.CLASS`/default typing is disabled on request mappers, test unknown discriminators, nested type metadata, and subtype sets when dependencies are added.
- **Json.NET:** verify `TypeNameHandling.None` across both global and per-property settings, custom converters/binders, and `$type` in nested objects.
- **System.Text.Json:** verify unknown discriminators, type registries, behavior when `kind` is missing, and custom converters.
- **PyYAML:** test `safe_load` rejecting unsupported object tags; never run unsafe loaders.
- **Pydantic:** unknown `Literal`, wrong field types, extra fields forbidden, zero-I/O validators.
- **Java/Python native object formats:** external input paths **must not invoke** dangerous object deserializers.

Do not write a test that only asserts "the JSON `$type` field is present" and deduce it loaded a class. Test **the actual deserializer's behavior**.

## 18. Testing Side Effects, Quotas, and Authorization

### 18.1. Experimenting in an Authorized Sandbox

A test environment can provide fake file/network/DB/email services. When an unknown type is sent:

1. The request is rejected at the schema/type boundary.
2. No constructor outside the DTO allowlist is invoked.
3. No network/file/DB side effect occurs prior to authorization.
4. No queue job is published or worker action dispatched.
5. No raw type/path/stack trace appears in the public response.
6. If audited, only permitted metadata appears.

### 18.2. Data Quotas

A subtype allowlist **does not solve DoS by itself**. JSON/YAML/XML can contain many list items, nested objects, long strings, or object references/aliases depending on format.

Limits to consider:

| Surface | Control |
|---|---|
| HTTP body bytes | Reverse proxy/framework/request streaming cap. |
| Nesting depth | Parser depth limits and schemas. |
| Collections | Maximum item counts; reject oversized arrays/maps. |
| Strings | Per-field length and Unicode/format policies. |
| Type metadata | Discriminator/field counts; reject unknown/duplicate per policy. |
| CPU/memory | Request/job limits and concurrency. |
| Queue messages | Max message bytes, max retries, dead-letter. |
| Version/schema | Fixed supported versions; never auto-load schema URLs/assemblies. |
| Downstream actions | Rate limits, idempotency, transactions/outbox. |

If a parser lacks a necessary quota, consider wrapper/streaming validation, enforcing limits at another layer, or swapping libraries. Even a parser with a safe type registry can be overwhelmed by huge inputs.

### 18.3. Testing Permissions and Job Types Together

Create two identities in the sandbox:

- User A may only email contacts in tenant A.
- User B holds different permissions and contacts belonging to tenant B.

Key cases:

- A sends `kind=email` to B's contact: reject.
- A sends `kind=sms` without SMS permission: reject.
- A sends `kind=admin_job` even though the class exists: reject immediately at the type boundary.
- A sends `kind=email` with an out-of-allowlist template ID: reject.
- A replays the same job ID repeatedly: no duplicate sends where idempotency is required.

**Allowed type != allowed operation != allowed object.** All three must pass before any action executes.

## 19. Self-Assessment Exercises

### Exercise A — Class Name from `@class`

A JSON API accepts:

```json
{
  "@class": "com.example.internal.MaintenanceTask",
  "taskId": "demo"
}
```

Then the deserializer uses `@class` to look up a Java class on the classpath.

**Question:** What flaw is this and what is the preferred fix?

**Answer:** Polymorphic unsafe deserialization risk because data is granted authority to choose runtime classes. Fix by using concrete DTOs or a `kind` enum with an explicit subtype allowlist; never use `Id.CLASS` or global default typing for untrusted input.

### Exercise B — Does Using `Id.NAME` Guarantee Safety?

Jackson uses `@JsonTypeInfo(use=Id.NAME)` yet the registry includes both `EmailInput` and `PrivilegedMaintenance`.

**Answer:** Not yet. A short name does not guarantee authorization. The registry must be **scoped per endpoint** and include only suitable data-only DTOs; verify action permissions, object/tenant ownership, and side effects.

### Exercise C — Json.NET `TypeNameHandling.All` for Legacy Data Compatibility

An application wants to enable `TypeNameHandling.All` across the entire HTTP API because the DB holds old records containing `$type`.

**Answer:** Do not widen the API serializer. The migration should parse plain data-only JSON trees, map **exact legacy type values** to new DTOs, and quarantine unknown types; run the migration under restricted privileges.

### Exercise D — Is a Pydantic Discriminated Union Sufficient?

A Pydantic validator confirms `kind="sms"`, yet the service subsequently sends SMS to any `contact_id`.

**Answer:** No. The discriminator and schema control type/shape. The backend must still verify identity, tenant, send permissions, rate limits, opt-in/business rules, and idempotency.

### Exercise E — Is an Internal Queue Trusted?

The HTTP frontend validates JSON before publishing to a queue; the worker assumes the queue is trusted and uses an object serializer with dynamic classes.

**Answer:** Avoid this. Queues can hold messages from other producers, stale records, or tampered data; workers must parse allowlisted DTOs per schema version and restrict capabilities.

### Exercise F — YAML Already Used `safe_load`

YAML is parsed via `safe_load` into a mapping. Code takes `data["kind"]` and runs `getattr(module, kind)(data)`.

**Answer:** `safe_load` creates no arbitrary objects, yet **downstream code turned the string into a dynamic constructor**. Use an enum/switch or exact data-only registry, never reflection on user strings.

### Exercise G — DTO Constructor Sends Email Itself

A subtype is registered exclusively under `kind="email"` yet its constructor sends mail before the service checks permissions.

**Answer:** Even though the subtype is in the allowlist, the side effect runs too early. Constructors/validators must perform zero I/O; authorize first, then call the handler.


## 20. Code Review Checklist: Polymorphic Type Risk

### Data Sources and Object Construction

- [ ] Inventoried all places deserializing HTTP JSON/YAML/XML, queues, caches, databases, file imports, webhooks, and SDKs.
- [ ] Identified **the exact serializer/provider/version and actual configuration** for each flow, rather than guessing from format names.
- [ ] Never accept class/assembly/module names from input as requests to instantiate arbitrary objects.
- [ ] Jackson does not enable broad default typing on requests/workers and does not use `Id.CLASS`/`Id.MINIMAL_CLASS` with untrusted data.
- [ ] Json.NET does not enable broad `TypeNameHandling` on external input; checked global settings, per-property attributes, and custom converters/binders.
- [ ] System.Text.Json uses known-subtype mapping with tested unknown-discriminator rejection behavior.
- [ ] Python YAML uses a safe loader for external input, avoiding unsafe object tags or `pickle.loads` on untrusted bytes.
- [ ] Java native object serialization and legacy binary serializers are kept off external input paths wherever typed data protocols can be used.
- [ ] Never turn `kind`/`className` into dynamic constructors, method names, `eval`, reflection, or dynamic imports.

### Schema and Type Allowlist

- [ ] `kind`/`type` is a **business enum/discriminator**, not a class name in the public contract.
- [ ] Subtype sets are explicit, small, and **scoped per endpoint/actor**, avoiding broad package-prefix allowlists.
- [ ] Unknown/missing/duplicate discriminators fail closed; no fallback to privileged default implementations.
- [ ] Structure, field names, unknown properties, types, lengths, and cardinality are validated per variant.
- [ ] Raw input is never mass-assigned onto objects carrying privilege fields or sensitive capabilities.
- [ ] DTO constructors, setters, custom converters, and validators produce no network/file/DB side effects prior to authorization.
- [ ] Nested object polymorphism and container types do not open an unintended type-selection channel.
- [ ] Schema versions are explicitly supported; legacy migrations use exact mappings rather than loading class names.

### Permissions and Limits

- [ ] Authentication and object-level authorization are independent of subtype allowlists.
- [ ] For each action, verify role, tenant, resource ID, quota, feature flag, and business state appropriately.
- [ ] Handlers are statically registered by the application; never dispatched arbitrarily from input.
- [ ] Worker consumers verify provenance/contracts and schemas rather than implicitly trusting queues/databases/caches.
- [ ] Data-processing processes and SDKs hold minimal file/network/DB permissions.
- [ ] Input byte/depth/collection-length/time/concurrency quotas prevent resource exhaustion.
- [ ] Requests/jobs enforce idempotency/transactions or outbox patterns where required by business logic.
- [ ] Public errors never leak classpaths, assembly/module names, raw type metadata, or stack traces.
- [ ] Logs record only minimal metadata; never feed raw payloads containing PII/secrets into SIEMs, dashboards, or AI prompts.

### Testing and Operations

- [ ] Test valid types, invalid types, undeclared types, wrong data types, and unknown fields.
- [ ] Test type metadata via properties such as `@class`, `$type`, nested lists/objects, and package/assembly names.
- [ ] Test that constructors/custom converters have no unintended side effects prior to validation and authorization.
- [ ] Test that privileged classes on the classpath **cannot be selected by user endpoints**.
- [ ] Test cross-tenant resources, differing roles, quotas, and duplicate requests.
- [ ] Test negative cases against the **real runtime/library**, not solely mocked serializers.
- [ ] Test queue workers/dead-letters, cache invalidation, schema evolution, and migration.
- [ ] Test that no legacy unsafe fallback runs on unknown types or version mismatches.
- [ ] When adding new dependencies/plugins/subtypes, verify allowlists do not silently expand beyond policy.
- [ ] Parser/validator errors are categorized, return stable responses, and never inadvertently downgrade system policy.

## 21. Quick Design Decision Table

| Real Need | Recommended Choice | Avoid |
|---|---|---|
| API accepting one concrete request type | Deserialize into a single fixed DTO + validation | `Object`/`Any` + global default typing |
| API accepting several request types | `kind` enum + switch or known subtype registry | Raw FQCN as discriminator |
| Java/Jackson polymorphism | `Id.NAME` + exact `@JsonSubTypes` + no default typing | `Id.CLASS` or package wildcards |
| Json.NET | `TypeNameHandling.None` + DTO + validator | `TypeNameHandling.All` on external input |
| System.Text.Json | Explicit `JsonDerivedType`/bounded converter | Custom resolver looking up arbitrary CLR types |
| Python YAML | `safe_load` + schema validation | Unsafe object constructors |
| Python object cache from unclear source | Data protocol like JSON/Protobuf | `pickle.loads` on modifiable data |
| Legacy serialized payloads | Offline migration via literal type map | Enabling unrestricted deserializers in production |
| Multi-variant queue jobs | Data-only events, known handlers, consumer validation | Directly serializing service/job instances |
| Types with side effects | Separate DTO, authorize before executing | Constructors/validators calling I/O |
| Handling unfamiliar messages | Reject/dead-letter + metadata | Fallback dynamic class loading |
| Multiple teams/plugins registering types | Scoped registry with review and ownership | Auto-accepting all modules/classes |
| Runtime with many dependencies | Least privilege, quotas, exact allowlists | Assuming new classpath items add no risk |

## 22. Connection to Injection Prevention Principles

Polymorphic deserialization shares a core trait with SQL/NoSQL, OS command, LDAP, XPath, template, and XSS vulnerabilities: **a data value is granted power to influence the syntax, behavior, or capabilities used by the program**.

However, defenses must fit each context:

| Boundary | What Is Data Interpreted As? | Primary Defense |
|---|---|---|
| SQL/NoSQL | Query structure, operators, or expressions | Query parameterization, structural allowlists, schemas |
| OS command | Executable, argv/options, or shell syntax | Avoid shell strings; fixed executable/args |
| LDAP/XPath | Filter/expression syntax | Context-safe binding/encoding, static structure |
| Template/XSS | Template/HTML/JS source | Do not compile input as source; contextual output encoding |
| **Polymorphic deserialization** | Concrete runtime types, object graphs, constructors/hooks | DTOs + known subtype registries; no arbitrary type metadata |
| Path traversal | Filesystem resource selection | Opaque IDs, path containment, handle APIs |
| Prompt/tool injection | Tool actions/assistant instructions | Separate data/instructions, allowlisted tools + authorization |

**Output encoding cannot fix a deserializer that permits instantiating arbitrary classes.** Likewise, a solid subtype allowlist does not automatically parameterize SQL or prevent XSS if text from the object later flows into another sink.

For example: after deserializing into a valid `EmailInput`, `templateId` must still pass through a **template allowlist**, `contactId` must still be checked for tenant ownership, and message text rendered into HTML must still be **output-encoded**.

## Key Takeaways

**Polymorphic type risk arises when untrusted data is granted authority to choose concrete classes, constructors, or deserializer behavior beyond the variants the application actually needs.** Properties like `@class` or `$type` do not cause exploitation on their own; risk depends on **which objects the serializer loads/instantiates from them**, whether hooks have side effects, and the process's privileges.

The preferred design is **data-first**: parse plain data, validate schemas and `kind` enums, select from **a scoped concrete subtype allowlist**, and only then check authorization and invoke a server-defined handler. Avoid global default typing, unrestricted class names, unsafe YAML/pickle/object serializers, and legacy fallbacks when input is rejected.

Elements such as type allowlists, schema validation, authentication, object-level authorization, resource limits, and least privilege are **independent defensive layers**. Input belonging to a valid subtype can still request an unauthorized action; a small object graph can still carry a harmful constructor if out-of-policy types are allowed.

**Invariant to verify:** no `kind`, `@class`, `$type`, or type tag from an untrusted source may decide **executable code/classes**, access resources, or cause side effects before the program has verified the schema, permissions, and permitted action.
