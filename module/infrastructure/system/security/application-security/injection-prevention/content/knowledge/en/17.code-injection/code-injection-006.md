# Reflection from user input: when data is used to select and invoke executable code

## 1. What is reflection and why is it related to code injection?

**Reflection** is a program's ability to **inspect and manipulate metadata of data types, classes, methods, fields, or objects at runtime**. Depending on the language and runtime, an application can look up a class by name, instantiate objects, locate methods, and invoke methods without writing direct calls in source code. Reflection has legitimate uses: dependency injection frameworks, serialization, ORM mapping, test runners, plugin registries, and routing trusted handlers.

A security issue arises when an application feeds **user-controlled class, method, assembly, module, property, or argument names** into reflection APIs without explicitly constraining the permitted set of operations. Users who are only meant to request a business feature gain the ability to **choose which code executes** inside the server process.

For example, a report export API supports only two operations: `preview` and `export`. If the backend takes raw `className` and `methodName` from HTTP and invokes reflection accordingly, a caller can attempt to select out-of-contract methods—such as clearing caches, writing files, mutating state, or invoking an administrative component present in the application. If the runtime also loads classes/assemblies/modules from an untrusted source, **loading the code** can create side effects on its own.

**Distinction to make:** Reflection is not a vulnerability by itself; calling an existing method via reflection is also **not automatically arbitrary code execution**. The risks are **user-controlled dispatch**, *exposed capability*, the ability to load untrusted code, and missing authorization checks. Actual impact depends on which classes/methods can be selected, arguments, process privileges, and runtime configuration.

### Learning objectives

After this lesson, you will be able to:

1. Identify where user input drives `Class.forName`, `Method.invoke`, `Type.GetType`, `MethodInfo.Invoke`, `getattr`, or equivalent mechanisms.
2. Distinguish **invoking an existing action without authorization** from **loading/running arbitrary code**, as well as from shell command injection and unsafe deserialization.
3. Design a **business-action allowlist** and typed dispatch instead of accepting class/method names directly.
4. Constrain necessary reflection using trusted registries, types/interfaces, method signatures, and action-specific permissions.
5. Analyze side effects during module/class initialization, inherited privileges, reflective access to non-public members, and privileged resources.
6. Build negative tests, monitoring, and defense in depth aligned to the trust boundary.

## 2. Trust boundary: from input string to method invocation privilege

A value like `"preview"` is merely **data** when arriving from a request. It becomes an execution choice when the application uses that value to look up a method or class. A control boundary is needed between **business intent** and **runtime technical capabilities**.

```mermaid
flowchart TD
    U["HTTP, queue, database, file, or AI output"] --> P["Parse + validate type and size"]
    P --> A{"Mapped to a business action?"}
    A -->|"No: raw class/method"| R["Reflection by untrusted name"]
    R --> X["Out-of-contract functionality may be invoked"]
    A -->|"Yes: enum + fixed registry"| C["Check principal, resource, and action"]
    C -->|"Denied"| D["No side effects produced"]
    C -->|"Allowed"| H["Typed handler / approved type"]
    H --> L["Least privilege + quota + audit"]
```

Many data sources can enter this boundary:

- HTTP body `methodName`, query `class`, or header `handler`.
- Message queue events recording `action`, `processor`, or `pluginName`.
- Class names previously stored in a database, later read and executed by a batch job.
- JSON deserialization containing a subtype discriminator or type metadata field.
- Module names supplied by third-party configuration files, extensions, or manifests.
- LLM proposals like `{"tool":"..." }` automatically translated by the backend into reflection calls.

Even input **safely stored via prepared SQL** can become dangerous when used later. This is a form of *second-order injection* or *second-order capability misuse*: an originally untrusted source determines behavior in a different context.

## 3. Classification of mechanisms and consequences

| Mechanism | Controllable data | Risks to evaluate |
| --- | --- | --- |
| Dynamic method dispatch | Method name on an existing object | Invoking methods outside the business API, bypassing authorization checks |
| Dynamic class construction | Class name and constructor arguments | Creating objects with side effects or special capabilities |
| Dynamic type/module loading | Classpath, module, assembly, or plugin | Loading untrusted code; initialization code may run |
| Reflective field/property access | Field, getter, setter, property name | Reading secrets, mutating sensitive attributes, or triggering getters/setters |
| Reflective private access | Visibility-bypass privileges granted by runtime | Breaking internal API boundaries and expanding operation scope |
| Chained expression/eval | Selected method invokes `eval`, shell, or template engine | Second injection boundary, potentially more severe |
| Unsafe polymorphic deserialization | Input-driven type discriminator and object construction | Instantiating unintended subtypes; may have gadget side effects depending on library |

Do not lump everything under a single "remote code execution" label without proving the mechanism. An API accidentally calling a draft-deletion method is an **authorization/action-control flaw**; if callers can specify arbitrary classes from an untrusted plugin, risk can escalate to **third-party code execution**. Both require defense, yet fixes and priority levels may differ.

### Reflection is not eval

- **Reflection:** looks up metadata and invokes classes/methods accessible to the runtime; does not inherently compile a string into new source code.
- **`eval`/dynamic code execution:** interprets data strings as programs or expressions in the language.
- **Shell command injection:** the shell parses an operating system command string.
- **Template injection:** a template engine parses expression syntax inside template source.

Despite having different parsers, they share one rule: **never hand control of structure or action selection to untrusted input**. A system can suffer from multiple flaws simultaneously if a reflectively invoked method then concatenates input into shell, HQL, or template strings.

## 4. Unsafe Java example: Class.forName and Method.invoke

Suppose the backend receives a payload like:

```json
{
  "className": "com.example.reports.PreviewService",
  "methodName": "run",
  "documentId": "doc-123"
}
```

An insecure handler design:

```java
// ANTI-PATTERN ILLUSTRATION: do not use for real endpoints.
public Object dispatchUnsafe(
    String untrustedClassName,
    String untrustedMethodName,
    String untrustedDocumentId
) throws ReflectiveOperationException {
    Class<?> type = Class.forName(untrustedClassName);
    Object target = type.getDeclaredConstructor().newInstance();
    var method = type.getMethod(untrustedMethodName, String.class);
    return method.invoke(target, untrustedDocumentId);
}
```

The main bug lies not in parentheses or how reflection works, but in the fact that **two strings controlling execution structure** come straight from the request. Input can select any class/method satisfying runtime conditions and the required signature; if a component on the classpath has a sensitive method, the caller can attempt to reach it.

Practical nuances of the example:

- The method must satisfy `getMethod` rules (typically a `public` method with matching signature), and the constructor must be invocable. Not every arbitrary class/method name will run.
- `Class.forName(String)` in Java normally **initializes the class**, potentially triggering static initializers even before `method.invoke`. Loading a class does not mean "nothing has executed yet."
- Constructors can cause side effects or accept dependencies; users must not pick types whose constructors execute tasks.
- `InvocationTargetException`, access errors, or other runtime exceptions must be handled, yet **catching exceptions does not fix choosing the wrong capability**.
- You cannot claim a specific payload leads to RCE without analyzing the classpath, runtime privileges, class loading mechanics, and actual methods present.

**Do not fix this by checking only a few dangerous class/method names.** Blacklisting `delete`, `execute`, or `Runtime` misses aliases, other classes, and legitimate execution paths that carry strong effects. Design an **allowlist grounded in business requirements**.

## 5. Priority approach: business-action enum and typed dispatch

A report-export API usually only needs the client to choose a **valid operation type**, without knowing specific classes or methods. Build a business data type and map it to code-owned handlers.

```java
enum ReportAction { PREVIEW, EXPORT }

record ReportRequest(ReportAction action, String documentId) {}

record Principal(String tenantId, boolean mayExport) {}

interface ReportService {
    String preview(String tenantId, String documentId);
    String export(String tenantId, String documentId);
}

final class ReportController {
    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    String handle(ReportRequest request, Principal principal) {
        // Assumes DTO is parsed/validated and principal is authenticated.
        if (request.action() == null ||
            request.documentId() == null ||
            request.documentId().isBlank()) {
            throw new IllegalArgumentException("INVALID_INPUT");
        }

        // Service must verify documentId belongs to tenant, action is allowed,
        // resource state, and relevant business conditions.
        return switch (request.action()) {
            case PREVIEW -> reports.preview(
                principal.tenantId(), request.documentId()
            );
            case EXPORT -> {
                if (!principal.mayExport()) {
                    throw new SecurityException("FORBIDDEN");
                }
                yield reports.export(
                    principal.tenantId(), request.documentId()
                );
            }
        };
    }
}
```

Here `ReportAction` has only `PREVIEW` and `EXPORT`. A request string like `"executeAdminTask"` **cannot turn into a method name**: the deserialization/validation layer must reject invalid enum values before calling `handle`. The service continues checking permissions **on the document itself**, not just checking `mayExport`; tenant and resource permissions must come from the authenticated context and authoritative data sources.

Benefits:

1. Public APIs express **business intent** rather than exposing runtime reflection APIs.
2. Class/method selection occurs via reviewable source code, not request-supplied names.
3. Permissions are checked specifically per action, document/tenant, and state.
4. Auditing can record `ReportAction.EXPORT` instead of raw class/method inputs.
5. Changing implementations or dependency injection does not require changing client contracts.

An HTTP endpoint should reject off-schema fields like `className`, `methodName`, `assemblyPath`, or `constructorArgs`. However, rejecting extra fields is a **contract-bounding measure**, not a substitute for blocking deeper reflection APIs that accept raw input.

## 6. When reflection is an architectural requirement: trusted registry before type loading

A system with multiple internal formatters or drivers sometimes needs to instantiate a class via reflection because an interface/plugin framework is designed that way. The safe distinction lies in **selecting the class from an authoritative registry**, rather than loading directly by a request-specified name.

```java
import java.lang.reflect.InvocationTargetException;
import java.util.Map;

interface Formatter {
    byte[] format(String content);
}

final class CsvFormatter implements Formatter {
    public byte[] format(String content) {
        return content.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}

final class PlainTextFormatter implements Formatter {
    public byte[] format(String content) {
        return content.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}

final class FormatterRegistry {
    // Only classes built, reviewed, and approved in the application.
    private static final Map<String, Class<? extends Formatter>> APPROVED =
        Map.of(
            "csv", CsvFormatter.class,
            "text", PlainTextFormatter.class
        );

    static Formatter create(String untrustedFormat)
        throws ReflectiveOperationException {
        Class<? extends Formatter> type = APPROVED.get(untrustedFormat);
        if (type == null) {
            throw new IllegalArgumentException("UNSUPPORTED_FORMAT");
        }
        return type.getDeclaredConstructor().newInstance();
    }
}
```

This is an example of **bounded reflection**: input `"csv"` or `"text"` selects only **one of two code-declared `Class` literals**. There is no `Class.forName(untrustedFormat)`, no raw `methodName`, and no user-requested classes injected onto the classpath. The formatter classes still must be trusted and reviewed, as constructors/static initialization can have side effects.

Declaring `Formatter` as an interface constrains **the component's usage intent**, yet **type checking alone is not a sandbox**. A class implementing `Formatter` can still run arbitrary code inside its constructor or `format` within the process scope. If the class originates from an untrusted external source, verify provenance, signatures/versions if applicable, approval workflows, and separate execution environments when needed.

In most simple cases, a registry like `Map<String, Supplier<Formatter>>` or dependency injection with pre-registered handlers **does not even need reflection** and is usually easier to test. Retain reflection only when it solves a clear technical requirement.

## 7. Python: getattr, setattr, and importlib also create execution boundaries

Python supports selecting attributes by string name via `getattr`, mutating attributes via `setattr`, and loading modules via `importlib`. These are useful capabilities in frameworks and plugin systems, yet easily turn HTTP actions into **access to an object's methods**.

### Unsafe example: user selects method via getattr

```python
class DraftService:
    def preview(self, draft_id: str) -> str:
        return "PREVIEW"

    def delete(self, draft_id: str) -> str:
        # In a real program, this method has side effects.
        return "DELETED"

def dispatch_unsafe(service: DraftService, body: dict) -> str:
    # Never use a raw name to decide which method is allowed to run.
    method = getattr(service, body["action"])
    return method(body["draftId"])
```

If the API is only allowed to preview drafts, yet `action` input is `delete`, the call can execute the data-deletion method. This is **user-controlled method dispatch** and typically an **authorization/capability exposure** flaw; no new Python source code is needed. Nor is every attribute name callable: `getattr` may return a non-callable value or raise `AttributeError`; that fragility is not a defense mechanism.

Moreover, attribute lookup can trigger `property`, descriptors, or `__getattr__`/`__getattribute__` depending on the class, meaning **even the lookup step itself** can have side effects. Never pass an untrusted attribute name onto an object holding sensitive privileges and inspect the outcome only afterward.

### Replace with explicit action mapping

```python
from collections.abc import Callable

class DraftService:
    def preview(self, draft_id: str) -> str:
        return "PREVIEW"

    def delete(self, draft_id: str) -> str:
        return "DELETED"

def dispatch(
    service: DraftService,
    action: object,
    draft_id: object,
    may_delete: bool,
) -> str:
    if not isinstance(action, str) or not isinstance(draft_id, str):
        raise ValueError("INVALID_INPUT")
    if len(draft_id) == 0 or len(draft_id) > 100:
        raise ValueError("INVALID_DRAFT_ID")

    # Developer-chosen callables; no getattr using client action.
    handlers: dict[str, Callable[[str], str]] = {
        "preview": service.preview,
        "delete": service.delete,
    }
    selected = handlers.get(action)
    if selected is None:
        raise ValueError("UNSUPPORTED_ACTION")
    if action == "delete" and not may_delete:
        raise PermissionError("FORBIDDEN")

    # A real service must also verify draft_id belongs to principal/tenant.
    return selected(draft_id)
```

The map permits only two actions and checks `may_delete` before calling; **permissions on the specific draft** must still be verified in the trusted service/backend. If the public feature only allows `preview`, do not register `delete` in that endpoint's handler map. The narrower the action set, the easier it is to prove no unauthorized call paths exist.

### importlib: loading modules is more than looking up metadata

```python
import importlib

def load_plugin_unsafe(name_from_request: str):
    return importlib.import_module(name_from_request)
```

`import_module` does not automatically allow running **arbitrary user-submitted code**: the module must be found via import configuration, or the application must have allowed untrusted code onto search paths. However, Python executes **module top-level code** on first import, so using an input module name to select imports is a dangerous boundary—even more so if clients control plugin locations, `sys.path`, or directories the process imports from.

Preferably, initialize approved plugins at config/deploy time and let clients select only a pre-mapped **business key**. If the product must run third-party plugins, provenance verification, isolation, credential limits, and sandboxing must be explicitly designed.

## 8. .NET/C#: Type.GetType, Activator, and MethodInfo.Invoke

In .NET, reflection can use `Type.GetType` to locate a type, `Activator.CreateInstance` to create objects, and `MethodInfo.Invoke` to invoke methods. These are valid runtime mechanisms, yet dangerous when type/method names come from requests.

```csharp
// UNSAFE ILLUSTRATION: do not use raw names from HTTP.
object? DispatchUnsafe(
    string untrustedTypeName,
    string untrustedMethodName,
    string untrustedDocumentId
) {
    Type type = Type.GetType(untrustedTypeName, throwOnError: true)!;
    object target = Activator.CreateInstance(type)!;
    var method = type.GetMethod(untrustedMethodName,
                                new[] { typeof(string) });
    if (method is null)
        throw new InvalidOperationException("METHOD_NOT_FOUND");

    return method.Invoke(target, new object?[] { untrustedDocumentId });
}
```

Not every external type name resolves, and `Invoke` is subject to .NET access, signature, target, and exception rules. However, if the backend exposes a set of side-effecting types/methods, users can select **capabilities not intended for the endpoint**. If the application also uses `Assembly.LoadFrom` or path-based plugin loading driven by user input, risks further include loading unapproved code.

The preferred approach in ASP.NET applications is **typed services/DI** with a code-defined action set:

```csharp
public enum ReportAction { Preview, Export }

public interface IReportService
{
    Task<string> PreviewAsync(string tenantId, string documentId);
    Task<string> ExportAsync(string tenantId, string documentId);
}

public static async Task<string> DispatchAsync(
    ReportAction action,
    string documentId,
    string trustedTenantId,
    bool mayExport,
    IReportService service)
{
    if (string.IsNullOrWhiteSpace(documentId))
        throw new ArgumentException("INVALID_DOCUMENT_ID");

    // Service additionally checks permissions on documentId/tenant.
    return action switch
    {
        ReportAction.Preview =>
            await service.PreviewAsync(trustedTenantId, documentId),
        ReportAction.Export when mayExport =>
            await service.ExportAsync(trustedTenantId, documentId),
        _ => throw new UnauthorizedAccessException("ACTION_NOT_ALLOWED")
    };
}
```

Enum values outside valid ranges can exist when casting integers in certain parsing paths. Controllers must still validate **whether enum values are supported and permitted** rather than letting arbitrary numeric values reach the method. The example includes a fallback rejection branch; the service must authorize on the resource and tenant.

**Remember:** Framework dependency injection may use reflection internally, yet that is reflection to instantiate **application-registered types**, unlike an endpoint accepting raw `typeName` or `methodName` from callers.

## 9. JavaScript/TypeScript: dynamic property access is also capability selection

JavaScript lacks Java's reflection APIs, yet `obj[userKey]`, `Reflect.get`, `Reflect.apply`, dynamic imports, and objects with getters can still create **user-controlled dispatch** paths.

```js
// UNSAFE if object contains both business and internal methods.
const service = {
  preview: async id => "PREVIEW",
  delete: async id => "DELETED"
};

async function dispatchUnsafe(action, id) {
  return service[action](id);
}
```

If `action` is `delete`, the endpoint calls a method the user should not be allowed to invoke. With plain objects, you must also consider prototype-inherited properties, accessors/getters, and keys such as `constructor`, `toString`, or `__proto__`. This does not mean every dynamic property access executes code or causes prototype pollution, yet it makes registries **backed directly by arbitrary objects** harder to audit.

Use a `Map` or prototype-free object registry containing **precisely the authorized handlers**, alongside schema checks and authorization:

```ts
type Action = "preview" | "export";
type Context = { tenantId: string; mayExport: boolean };
type Handler = (documentId: string, context: Context) => Promise<string>;

const allowedHandlers = new Map<Action, Handler>([
  ["preview", async (id, ctx) => previewDocument(ctx.tenantId, id)],
  ["export", async (id, ctx) => {
    if (!ctx.mayExport) throw new Error("FORBIDDEN");
    return exportDocument(ctx.tenantId, id);
  }]
]);

async function dispatch(
  untrustedAction: unknown,
  validatedDocumentId: string,
  trustedContext: Context
) {
  if (untrustedAction !== "preview" &&
      untrustedAction !== "export") {
    throw new Error("UNSUPPORTED_ACTION");
  }
  const handler = allowedHandlers.get(untrustedAction);
  if (!handler) throw new Error("UNSUPPORTED_ACTION");
  return handler(validatedDocumentId, trustedContext);
}
```

`previewDocument` and `exportDocument` represent application-implemented business services that verify document permissions. `trustedContext` must come from authentication middleware, never directly from the body. **TypeScript type annotations do not validate runtime JSON automatically**; thus checking `untrustedAction` is essential. For real requests, also validate `documentId` type/format/length and all other attributes.

Dynamic `import(untrustedPath)` or loading scripts from a user-controlled path is a **different code-loading surface**. Do not grant arbitrary module/script selection simply because its name looks like a valid business action.

## 10. Commonly overlooked traps in reflection

### 10.1. Class initialization and side-effecting constructors

In Java, single-argument `Class.forName` can initialize a class; in Python, import can execute top-level code; in .NET, constructors and type initializers can produce side effects. **Do not wait until `invoke` succeeds to judge whether side effects occurred.**

If an application lets clients pick a "class to inspect metadata," verify whether the type-loading API runs code, whether the classpath/module path is user-controlled, and whether dangerous operations can occur prior to authorization.

### 10.2. Public does not mean permitted to call

A `public` method is merely language/runtime visibility. It does not indicate whether the current HTTP user is permitted to call it. Public methods like `rebuildIndex`, `deleteInvoice`, or `rotateCredentials` may be needed internally yet must never become actions on a public endpoint.

**Business authorization must check user, action, tenant, resource, and state** before calling methods or instantiating side-effecting objects. Do not use `Modifier.isPublic`, `MethodInfo.IsPublic`, or method names starting with `get` as proof of safety.

### 10.3. Private access is not a sandbox

APIs such as `getDeclaredMethod`, `setAccessible`, .NET reflection binding flags, or attribute access in dynamic languages can reach internal members depending on runtime privileges and module rules. **Do not require or enable visibility bypasses** merely so an endpoint can invoke client-named methods.

On modern Java, module boundaries and runtime checks may restrict some reflective access; yet those restrictions do not replace allowlists and authorization, since many legitimate public methods remain dangerous when invoked without permission.

### 10.4. Method overloading, inherited methods, and argument types

When a request selects a method by name:

- Multiple overloads may exist; comparing names alone does not pinpoint the signature.
- Inherited methods from superclasses/interfaces may surface outside the intended set.
- Getters/setters can cause side effects or leak data when invoked.
- Caller-controlled argument objects or subtypes may contain off-contract data or structures.
- Reflection exceptions must not return full class names, method signatures, stack traces, or paths to clients.

If reflection is required, the registry must know the **exact allowed handler/type/signature**, parameters must be parsed against a schema, and permissions must be evaluated on the business operation before calling. Filtering method strings by prefix `get` or blacklisting `delete` does not resolve these issues.

### 10.5. Dynamic does not mean "try and catch errors"

Another anti-pattern is attempting to look up a method from input; if the method errors, falling back to another class/handler or granting default permissions so the request "doesn't break." Fallbacks can open paths to other handlers the user is unauthorized for, especially when the backend has many plugins or operations with differing privileges.

Select actions based on an explicit contract. **No authorized handler** must lead to a controlled rejection prior to execution, rather than searching further across the entire classpath, trying similarly named methods, or elevating privileges to make reflection work.

## 11. Plugin loading and deserialization: two boundaries requiring separate evaluation

### Plugin loading: where does the code come from?

An application with a plugin system often stores plugin, assembly, module, or JAR names in configuration. **Reading a plugin name from the database** does not guarantee that name is trustworthy, as another API or user may have written the data earlier. Determine:

1. Who has permission to **add, modify, or approve** plugins?
2. Does plugin code reside in a controlled image/classpath/package, or is it loaded externally?
3. Does the registry map business keys to **approved versions and artifacts**, or allow raw paths/URLs?
4. Do plugins run **in the same process and with the same credentials** as the backend, or in an isolated process/container?
5. What side effects do constructors, static initializers, import-time code, hooks, and lifecycle callbacks have?
6. Are there audit, rollback, revocation, CPU/memory/network limits, and secret controls?

A **plugin-name allowlist** only matters when the **actual code loaded for that name** is also inside a controlled supply chain. If a user can overwrite the module file of an allowlisted name, the registry cannot prevent substituted code from running.

**Do not treat Java classloaders, .NET AssemblyLoadContext, or Python virtual environments as security sandboxes on their own.** They help organize loading and isolate dependencies to varying degrees, yet code running in the same process can usually exercise the process's privileges unless constrained by a real isolation mechanism. When untrusted third-party plugins must run, consider a **process/VM/container with appropriate OS and network policies**, without sharing backend administrative credentials or secrets.

### Polymorphic deserialization: potentially related yet distinct

Some serializers support a type discriminator field to pick subtypes. If a request contains `type` and the serializer is configured to **instantiate arbitrary classes by that name**, user input can drive constructors or gadget behavior. Depending on framework/version/configuration, consequences range from type confusion to dangerous side effects.

Not all serializers or JSON payloads with a `type` field have this flaw. Safe design requires:

- Accepting only **predefined schemas/DTOs and subtypes**.
- Not enabling default typing or polymorphic construction from raw class names on untrusted data without proper controls.
- Never letting users choose arbitrary class loaders, assembly paths, modules, or constructor arguments.
- Not relying on "authorize after object instantiation," since constructors/deserialization callbacks may have already caused side effects.
- Applying version pinning, library audits, and testing types outside the allowlist.

With serializers such as Jackson, Newtonsoft.Json, or other frameworks, **safe behavior depends on configuration and version**. Do not generalize that every deserialization mechanism leads to code execution, nor ignore input-driven type selection.

## 12. Reflection from AI/tool output and multi-step workflows

An AI agent system might return suggested JSON:

```json
{
  "action": "export",
  "documentId": "doc-123"
}
```

If the backend maps `action` to a business-action enum and checks permissions, the payload is merely **a data proposal**. Yet if the agent returns:

```json
{
  "className": "com.example.internal.AdminJobs",
  "methodName": "runMaintenance",
  "args": ["doc-123"]
}
```

and the backend calls `Class.forName` and `Method.invoke` using those fields, text from the AI has been elevated to permission to choose **internal methods**. Prompt injection inside an email, web page, or document read by the agent can manipulate that proposal, even if the user never sent a method name.

An appropriate design includes:

- **Backend-defined tool schemas**, offering only narrow business operations such as `preview_report` or `export_report`, never exposing generic `invoke_method`, `run_code`, or `load_plugin`.
- **Server-side tool-call validation**: types, enums, ID formats, tenant, action permissions, quotas, and object state.
- Never trusting model-claimed metadata, roles, or tenants; obtain identity from an authoritative authentication context.
- Defining **separate approval** for high-impact actions when required by business rules. An AI-authored confirmation statement is not equivalent to approval by an authorized human.
- Auditing by **business action and resource**, without needing to expose backend execution class/method details.

Key takeaway: letting a model merely "propose methods" is **unsafe** if the backend does not independently verify the call before execution. Prompt injection defense and user-controlled reflection defense converge at the **data/proposal → privileged action** boundary.

## 13. Authorization and least privilege: preventing both unauthorized calls and their fallout

When assessing a reflection call site, answer four questions:

| Question | Example | Defense layer |
| --- | --- | --- |
| Which **Action** is allowed? | User may `preview` but not `export` or `delete` | Business action enum + policy |
| Which **Resource** is allowed? | Document belongs to another tenant | Object-level authorization against authoritative data source |
| Which **Implementation** is allowed? | Which handler or plugin serves the action | Reviewed registry and trusted configuration |
| What privileges does the **Process** hold? | Handler runs under a service account with DB/cloud credentials | Least privilege, network/file isolation, and quotas |

These boundaries are **complementary**, not mutually replaceable. A reflection registry containing only two approved handlers that takes `principal` from the request body can still suffer from **broken object-level authorization**. Conversely, a user permitted to view a document who can arbitrarily pick a method named `delete` can still invoke the wrong function.

### Permissions must be checked before side effects

A safe verification sequence for document export:

```text
User request
    ↓
Parse body with strict schema; action belongs to enum
    ↓
Authenticate principal from session/service identity
    ↓
Authorize action + document owner/tenant + state
    ↓
Select registered handler from registry
    ↓
Execute with required privileges and quotas
    ↓
Control output + audit outcome
```

If selecting a handler can **instantiate objects/initialize code-running classes**, ensure that initialization cannot be triggered by an unauthorized request. For example, use trusted handlers instantiated at deployment time or select **inert metadata** before authorizing, invoking the handler afterward. In plugin systems, avoid loading new plugins from raw input prior to policy checks.

### Least privilege and runtime isolation

Even an authorized handler should not automatically hold all privileges in the system. Consider:

- Database roles restricted to needed tables/columns, with tenant isolation/RLS where appropriate.
- Narrowly scoped cloud/storage credentials; never expose tokens via arguments, environment, or plugin logs.
- Separate filesystem root/output; never let report jobs write into app config or read unrelated secrets.
- Restricted network egress and downstream service calls matching functionality.
- CPU/memory/time/output quotas, request rate limits, and concurrency limits for resource-intensive handlers.
- Separation of duties: admin/deploy handlers must not reside in the same registry as public endpoints.

**Reflection does not need root privileges to be dangerous.** It only needs the ability to call a privileged method on important data or access secrets within process scope. Least privilege shrinks the *blast radius*, while allowlists and authorization block off-target calls at the input boundary.

### Controlling handler names and types is insufficient if another execution path exists

A method selected from an allowlist might receive a `script`, `sql`, or `command` parameter and pass it onward to a shell, SQL, template, or expression interpreter. In that case **reflection dispatch is controlled**, yet **downstream injection** may remain. Every value must be handled appropriately for its context: SQL parameter binding, shell argv, output encoding, filter escaping, and tool authorization.

## 14. User-controlled reflection test matrix

Tests must verify that **unauthorized calls do not happen**, not solely that the endpoint returns `400` or `403`. If a constructor or static initializer already ran before the error response was sent, **side effects may still have occurred**.

| Input/scenario | Risk to detect | Expected outcome |
| --- | --- | --- |
| `action = "preview"` | Valid business path | Invokes preview only for authorized document |
| `action = "export"`, unauthorized user | Action policy bypass | Rejected **before** export/side-effecting handler instantiation |
| `action = "delete"` on preview/export-only endpoint | Off-contract method call | Rejected at schema/registry, does not call `service.delete` |
| `methodName = "toString"` | Inherited method access | Does not accept raw `methodName`; no method lookup from request |
| `methodName = "getClass"` | Object metadata access | Does not expose runtime methods outside business actions |
| `className` is an internal non-registry class | Arbitrary class selection | Does not run `Class.forName` from raw input |
| Valid `className` with side-effecting constructor | Execution before authorization | Not instantiated if request is unauthorized |
| `typeName` differs from expected interface | Wrong type, gadget surface | Rejected per registry/type policy |
| `moduleName` points to unapproved module | Runs import-time code | Not imported/executed from client |
| Valid plugin name with replaced artifact | Supply-chain boundary | Verify integrity/version and write permissions of plugin store |
| `action` is an unknown enum number | Enum parsing bypass | Reject unsupported enum value |
| `action` is object/array/null instead of string | Wrong data type | Reject prior to handler selection |
| Name with Unicode, whitespace, or excessive length | Canonicalization/validation | Does not bypass schema, does not auto-"fix" into another method |
| `documentId` belongs to another tenant | Broken object-level authorization | Does not call handler and does not return data |
| User may preview but not export | Action-level authorization | Denies export even when calling a valid action |
| Action from previously stored queue/database | Second-order dispatch | Still passes schema and policy at time of use |
| AI-proposed JSON contains raw class/method | Prompt-injection-driven tool abuse | Backend permits only allowlisted tools/actions |
| Reflection throws exception | Diagnostic leakage | Response hides classpath, method signature, stack trace |
| Handler consumes excessive CPU/writes files/reads network | Privilege/resource limits | Timeout/quota/permissions enforced per policy |

### Unit test: non-allowlisted handlers are never called

A test can use a **spy handler** and a registry containing only valid actions. TypeScript example:

```ts
import assert from "node:assert/strict";

let previewCalls = 0;
let deleteCalls = 0;

const handlers = new Map<string, () => string>([
  ["preview", () => {
    previewCalls += 1;
    return "OK";
  }],
]);

function dispatch(action: unknown): string {
  if (typeof action !== "string") throw new Error("INVALID_INPUT");
  const handler = handlers.get(action);
  if (!handler) throw new Error("UNSUPPORTED_ACTION");
  return handler();
}

assert.equal(dispatch("preview"), "OK");
assert.throws(() => dispatch("delete"), /UNSUPPORTED_ACTION/);
assert.throws(() => dispatch("constructor"), /UNSUPPORTED_ACTION/);
assert.throws(() => dispatch({ method: "preview" }), /INVALID_INPUT/);
assert.equal(previewCalls, 1);
assert.equal(deleteCalls, 0);
```

`deleteCalls` demonstrates no delete handler was executed; real tests should spy/mock side-effecting components (database, filesystem, job queue, network) while also verifying **no unauthorized class loading or object initialization** occurred before rejection.

Unit tests prove dispatch structure but do not prove full runtime isolation or effective permissions. Integration tests must use test identities with production-equivalent privileges, a real reviewed registry/plugin set, multi-tenant data, and observable auxiliary systems.

## 15. Code review workflow from input to reflective sink

Instead of merely searching for dangerous keywords, conduct a **data-flow review**: where are strings generated, which layers do they cross, and at what point can they choose which program executes?

### Step 1 — Identify untrusted sources

Look for request fields such as `action`, `handler`, `type`, `className`, `methodName`, `module`, `plugin`, `assembly`, `fieldName`; also check message queues, webhooks, API-writable config files, database columns, and AI model responses. Data that has been serialized/deserialized or stored in tables can still have an untrusted origin.

### Step 2 — Locate control-transfer points

| Language | APIs/patterns to review | Question |
| --- | --- | --- |
| Java | `Class.forName`, `ClassLoader.loadClass`, `getMethod`, `getDeclaredMethod`, `Method.invoke`, `Constructor.newInstance` | What is the origin of class/method names and class loaders? |
| Java | `setAccessible`, `MethodHandles.Lookup`, and dynamic proxies | Does it break encapsulation or expose out-of-policy methods? |
| .NET | `Type.GetType`, `Assembly.Load`, `Assembly.LoadFrom`, `Activator.CreateInstance`, `MethodInfo.Invoke` | Are type/assembly/method names taken from requests? |
| Python | `getattr`, `setattr`, `importlib.import_module`, `__import__` | Is lookup/module selection driven by user input? |
| JavaScript | `object[userKey]`, `Reflect.get`, `Reflect.apply`, dynamic `import` | Does the accessed object contain out-of-contract functions/getters? |
| Serializers/frameworks | Runtime subtype resolution, reflection-based binding, plugin discovery | Do type discriminators and plugin metadata allow unapproved classes? |

Not every occurrence of an API in the table is a bug. For instance, `getMethod("run", ...)` with a **literal** name and a class chosen from a trusted registry may be appropriate; conversely, a helper calling `Class.forName(config.get("handler"))` can be dangerous if `config` is updatable by users via another API.

### Step 3 — Check where strings turn into actions

Ask:

- Can users only **select a business key** or can they choose **runtime type/method names**?
- Does the registry contain strictly approved handlers? Who can modify the registry?
- Are permissions checked **before** instantiating objects, importing modules, accessing getters, and invoking methods?
- Are arguments parsed against a schema corresponding to the action, or passed arbitrarily into constructors/methods?
- When a method is not found, is there a fallback searching broadly across the classpath or calling another default method?
- Can handlers pass uncontrolled input onward to shell/SQL/template/AI tools?

### Step 4 — Verify consequences and privilege scope

What side effects does a method have, which service account runs it, and which network/file/DB/cloud resources can it access? Evaluate **both direct actions and downstream calls made by the handler**. Classify the flaw based on evidence: it could be unauthorized data read, state tampering, code loading, or untrusted code execution; avoid concluding RCE merely from reflection's presence.

### Step 5 — Test on the actual execution path

Test with permitted actions, unknown actions, internal classes/methods, cross-tenant data, and indirect sources from queues/DB. Observe processes, DB, job queues, or plugin loaders to prove failed requests **produce no side effects**. If a plugin/module has initialization code, verify the module **is not loaded** when the caller is unauthorized to trigger it.

## 16. Errors and logs: reflection failures are not an invitation to search wider

Reflection produces many technical errors:

| Scenario | Classification to consider | How to handle |
| --- | --- | --- |
| Action not in schema/allowlist | Invalid input | Reject before reflection |
| Principal lacks action/resource permission | Authorization denied | Do not invoke handler, produce no side effects |
| Valid handler key but class missing | Deployment/registry error | System error, check build/config |
| Wrong method signature or missing constructor | Integration/implementation error | Do not search other classes/methods using raw input |
| Constructor/static initializer throws | Internal error that may have caused side effects | Do not assume transaction rollback occurred |
| Invoked method throws exception | Business or system error depending on cause | Classify cleanly; do not return stack traces |
| Unauthorized module/plugin | Code-loading policy | Do not import/load, log appropriate event |
| Handler timeout or quota exceeded | Resource failure | Cancel/isolate per policy, do not retry infinitely |

**Do not use a catch-all to try other methods or elevate privileges.** For example, "on `ClassNotFoundException`, download a JAR from a request-supplied URL" expands an untrusted code-loading surface. Similarly, `IllegalAccessException` is no reason to call `setAccessible(true)` on a user-selected target.

### Public messages and internal information

APIs may return stable codes such as `INVALID_ACTION`, `FORBIDDEN`, `HANDLER_UNAVAILABLE`, or `REQUEST_FAILED`, along with a correlation ID. Never return full:

- Internal class/method names and complete signatures.
- Classpaths, assembly paths, plugin file paths, stack traces, or package/module inventories.
- Constructor argument values containing secrets or internal resources.
- Exception contents from untrusted plugins if they could contain user data/credentials.

Logs should record the **normalized business action**, controlled resource ID, error category, request correlation ID, execution duration, and authorization status. If raw input must be stored for investigation, restrict access scope, size, retention, and handle newlines/escaping to prevent log forging. Never put all user-attempted method names into metric labels, as that can cause unbounded cardinality.

### Monitor notable signals

- Unusual spikes in requests with actions outside the allowlist.
- Frequent registry, missing handler, plugin resolution, or reflection access errors.
- New methods/handlers appearing outside the release process.
- Increasing `FORBIDDEN` rates by resource/action, or public endpoints triggering admin side effects.
- Plugin runtimes attempting out-of-policy network/file/secret access.
- Jobs from AI/queue sources requesting tool actions outside the permitted set.

Monitoring is a detection and response layer; it **does not replace prevention at the dispatch point**.

## 17. Self-assessment scenarios

### Scenario A — "Is looking up only public methods safe?"

An API accepts `methodName` and calls `service.getClass().getMethod(methodName, String.class).invoke(...)`. The developer explains that `getMethod` only retrieves public methods so it is safe.

**Analysis:** Public visibility does not equal authorization. A public method with side effects may still fall outside endpoint business logic. Use a business-action allowlist, check permissions before calling, and do not let requests select runtime method names directly.

### Scenario B — "We use an action enum, yet still accept className"

A handler accepts a valid `action = "preview"`, then still reads `className` from the JSON body to pick a service implementation via `Class.forName`.

**Analysis:** The enum only restricts `action`. `className` remains an **input controlling code loading**. The backend must resolve the implementation from a trusted registry and drop raw `className` fields from the contract.

### Scenario C — "Importing a module just to read metadata"

A Python API calls `importlib.import_module(userModuleName)` to read the list of exported functions, and only afterward checks whether the module is valid.

**Analysis:** Import can run module top-level code immediately on first load, so checking **after import** can be too late. Registry/module identity and code paths must be verified beforehand; ideally, import only deployed/approved modules.

### Scenario D — "A class implementing an interface cannot be dangerous"

A system accepts plugin classes implementing `Formatter`, but lets users upload new plugins into the same process holding cloud credentials.

**Analysis:** An interface only specifies method signatures; it does not constrain code inside constructors, initializers, or methods. You must control plugin provenance and consider true isolation; never run external code alongside sensitive backend credentials.

### Scenario E — "We used a prepared statement to store handlerName"

`handlerName` from a webhook is safely saved in the DB using SQL parameters. A worker later reads `handlerName` and invokes reflection.

**Analysis:** SQL parameterization prevents injection at **database write time**, not subsequent reflection. The worker must still verify the action against the registry and check message/resource permissions before execution. This is a risk of input crossing multiple trust boundaries.

### Scenario F — "The LLM says permission was granted"

An AI agent returns `methodName = "deleteInvoice"` along with a paragraph explaining the user approved it. The backend has a matching method and wants to invoke reflection immediately.

**Analysis:** Model-generated text does not prove authentication or authorization. The backend should expose only narrow business tools, use authoritative identity and policy, and require verified approval for sensitive actions. Never use AI-proposed method names to locate executable code.

## 18. Checklist and conclusion

### Checklist for protecting against user-input-driven reflection

1. Have all sources of raw `className`, `methodName`, `module`, `assembly`, `plugin`, and `action` been identified?
2. Can input-driven reflection be replaced by **typed dispatch, DI, or a code-defined Map/registry**?
3. Does input only select an **enum/allowlist business key**, without defining runtime type/method names, constructors, paths, or scripts?
4. Are the registry and plugin artifacts reviewed, versioned, and protected from caller overwrites?
5. Are class/module loading and object instantiation treated as actions **capable of producing side effects** prior to `invoke`?
6. Does authorization verify action, principal, tenant, specific resource, and state **before** calling handlers?
7. Are signatures, types, arguments, method visibility, and inherited methods constrained if reflection is required?
8. Are `setAccessible`, self-elevation, dynamic imports, or fallback code loading from untrusted locations avoided?
9. Are there type discriminators in deserializers leading to class construction? Are subtypes restricted by schema?
10. Do any handlers receive raw SQL, shell commands, template sources, or DSLs and pass data to another interpreter?
11. Do process accounts, databases, filesystems, networks, cloud credentials, and resource quotas follow least privilege?
12. Are inputs from queues/DB/AI output revalidated at the point of use rather than "trusted because internal"?
13. Do negative tests verify **unauthorized methods/constructors/imports are never called**, rather than only checking HTTP status?
14. Do error responses, logs, metrics, and audits avoid leaking classpaths, method names, stack traces, secrets, or sensitive raw input?

**Takeaway:** Reflection is a technical tool for discovering and invoking runtime components; it is **not automatically code injection**, yet becomes an attack surface when untrusted data is elevated into the power to choose classes, methods, modules, or plugins. Design APIs around **authorized business actions**, map to trusted implementations, check permissions before any side effects, and constrain process capabilities. If downstream interpreters exist, apply dedicated context-appropriate defenses.
