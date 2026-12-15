# Method name allowlist — controlling which methods are invoked from untrusted data

> **Chapter:** Code injection  
> **Lesson:** Method name allowlist  
> **Scope:** Application Security — Injection Prevention

## Learning objectives

After this lesson, you will be able to:

1. Explain why a **method name** can become a form of **execution-flow-controlling data**, rather than simply a string.
2. Identify danger points where applications use client-supplied names to call `getattr`, `getMethod`, `send`, `public_send`, bracket property access, or reflection.
3. Design a **method name allowlist**: mapping a business **operation key** to an approved handler, never letting clients select arbitrary methods on an object.
4. Combine allowlists with **parameter type checking**, **per-operation and per-object authorization**, side-effect containment, timeouts, and auditing.
5. Write examples in Python, JavaScript/TypeScript, Java, and Ruby; distinguish static registries from automatic method enumeration.
6. Test rejection of unknown methods, internal methods, inherited methods, special names, off-schema parameters, permission changes, and stored data.
7. Understand limitations: method name allowlists are one part of code injection prevention, but do not replace authorization policies, sandboxes, or downstream sink controls.

## 1. Why is a method name a security boundary?

In a normal system, **the developer** decides which method is called:

```python
service.get_report_summary(report_id)
```

Yet many APIs are designed to be "flexible" by reading a string from JSON and using that string as the method name:

```python
# Unsafe if the client controls method_name arbitrarily.
method_name = request_json["method"]
handler = getattr(service, method_name)
result = handler(request_json.get("args"))
```

With this design, input is no longer mere data. It can decide **the execution path inside the service**. New methods added to the class in the future can also be called unintentionally, even when written strictly for internal use.

Specific risks depend on the object and the methods it holds:

- Reading data outside the caller's scope.
- Invoking data-modification/deletion actions instead of read-only ones.
- Altering state, configuration, or security flags.
- Triggering workflows that spawn processes, make network calls, or call other interpreters.
- Accessing helper/debug methods or methods with side effects.
- Causing overload via a resource-intensive method.
- Exposing details about code structure via "method not found" errors or logs.

**Classification note:** Invoking a different method is not automatically "arbitrary code execution" or RCE. It is typically **unrestricted method invocation / unsafe dynamic dispatch**; it can lead to code injection or unauthorized actions when callable methods have dangerous execution capabilities. Impact assessment must rely on **which actual methods are reachable and process privileges**.

## 2. From request to method invocation

```mermaid
flowchart TD
    A[HTTP / WebSocket / queue / saved job / AI tool] --> B[client-supplied operation]
    B --> C{How does the app select a handler?}
    C -->|direct getattr / reflection / send| D[Unintended methods may be invoked]
    D --> E[Side effects / data leak / privilege escalation]
    C -->|Schema + static registry| F[Approved operation keys only]
    F --> G[Check permissions and parameters]
    G --> H[Explicitly defined handler]
    H --> I[Control object scope, resources, and audit]
```

To analyze an endpoint, follow four steps:

1. **Source:** Who determines the `method` or `action` string? It can come from a request, stored data, integration partners, or AI output.
2. **Target object selection:** On which object is the method looked up? Is it a privileged service object or one holding many internal actions?
3. **Dispatch mechanism:** Is the name mapped to known handlers or fed directly into reflection/property lookup?
4. **Impact:** What read, write, delete, request, command, or code-interpreter privileges does the invoked method have?

The best blocking point usually sits **before dynamic dispatch**, where an **operation key** is translated into an application handler.

## 3. Structure of a method name allowlist

A **method name allowlist** is a **closed, intentional** set of actions published by the application. Clients can select only a **business key**, and the backend maps that key to a reviewed handler.

Example:

```text
Client operation       Server handler
-----------------      -------------------------
report.preview         preview_report()
report.list_recent     list_recent_reports()
report.export          export_report()    [extra permission]

No mapping for:
service._reset_cache
service.delete_everything
object.__dict__
debug_execute
```

Distinguish three components:

- **Operation key**: public API name, e.g., `report.preview`; this is untrusted data used to query a map.
- **Handler**: actual function/method, selected **from a server-owned registry**.
- **Policy**: rules governing who may call that handler, with which parameters, resources, and rates.

The registry may be a `dict`, `Map`, `switch`/`match` table, route declaration, or structured command registry. **What matters is not the container type, but who owns and approves its entries.**

### Example API contract

```json
{
  "operation": "report.preview",
  "params": {
    "reportId": "report-481"
  }
}
```

Ordinary user APIs should not accept:

```json
{
  "class": "InternalReportService",
  "method": "_purgeAllReports",
  "args": ["tenant-a"]
}
```

The second payload lets callers choose **class, method, and argument shape**, sharply increasing external control.

## 4. Comparing anti-patterns and safe designs

| Approach | Example | Problem |
| --- | --- | --- |
| Direct call by name | `getattr(service, user_method)(...)` | Does not constrain executable method set |
| Reflection from client name | `getMethod(userName, ...)` | Public/inherited methods do not equal permitted |
| Auto-discovery of all methods | `dir(service)` to build registry | New features accidentally open endpoints |
| Blacklisting a few names | Blocking `delete`, `eval`, `__class__` | Incomplete, error-prone across classes/languages/versions |
| Prefix checks only | `method.startswith("get")` | Read-sounding names can still have side effects |
| Checking `callable` only | Method exists and is callable | Does not prove permission to use |
| Name regex only | `[a-zA-Z_]+` | Does not prove it is a valid operation |
| **Explicit registry** | `"report.preview" → preview_report` | Exposes only approved handlers |
| Registry + policy + schema | Map handlers and check permissions/params | Controls both permissions and impact |

**A syntactically valid method name is not necessarily an authorized method.** Format validation is an auxiliary layer, not a substitute for a semantic allowlist.

## 5. Python: risks from getattr and internal methods

`getattr(object, name)` is a valid Python introspection API. The problem arises when `name` is untrusted input and the object contains more capabilities than the client is permitted to use.

```python
class ReportService:
    def preview(self, report_id: str) -> dict:
        return {"reportId": report_id, "preview": "..."}

    def export(self, report_id: str) -> bytes:
        return b"example"

    def _reset_internal_state(self) -> None:
        # Intended for internal operations only.
        pass

def unsafe_dispatch(service: ReportService, payload: dict):
    method = getattr(service, payload["method"])
    return method(payload.get("reportId"))
```

Developers might assume the leading underscore in `_reset_internal_state` provides protection. In Python, however, this is primarily a **naming convention**, not an access-control mechanism blocking `getattr`.

Besides developer-written methods, objects can have **dunder/special attributes**, descriptors, or inherited methods. The result of `getattr` is not always a simple function: accessing an attribute can also trigger property/descriptor logic in some classes.

**Do not "patch" by blocking names starting with underscores**, because other public methods can still cause side effects or violate authorization.

## 6. Python: static registry with pre-selected callables

A safer design builds the registry **directly from approved callables**, without taking the raw method name to look up on the service again.

```python
from collections.abc import Callable
from dataclasses import dataclass

@dataclass(frozen=True)
class OperationSpec:
    handler: Callable
    required_permission: str

def build_registry(service):
    return {
        "report.preview": OperationSpec(
            handler=service.preview,
            required_permission="report:read",
        ),
        "report.export": OperationSpec(
            handler=service.export,
            required_permission="report:export",
        ),
    }
```

The registry omits `_reset_internal_state`, because it is **not a published feature**.

Illustrative dispatcher:

```python
def dispatch(payload: object, principal, service):
    if not isinstance(payload, dict) or set(payload) != {
        "operation", "params"
    }:
        raise ValueError("Invalid request schema")

    operation = payload["operation"]
    params = payload["params"]

    if not isinstance(operation, str):
        raise ValueError("operation must be a string")

    registry = build_registry(service)
    spec = registry.get(operation)
    if spec is None:
        raise ValueError("Unsupported operation")

    if not isinstance(params, dict) or set(params) != {"reportId"}:
        raise ValueError("Invalid params schema")

    report_id = params["reportId"]
    if not isinstance(report_id, str) or not (
        1 <= len(report_id) <= 64
    ):
        raise ValueError("Invalid reportId")

    if not principal.has_permission(spec.required_permission):
        raise PermissionError("Not authorized for operation")

    # Check permission on the EXACT resource before handler runs.
    if not principal.can_access_report(report_id):
        raise PermissionError("Not authorized to access report")

    return spec.handler(report_id)
```

**Invariants:**

- Input is only used for **static dictionary key lookup**.
- No `getattr(service, operation)` or `eval(operation)`.
- Only two handlers are registered.
- Each operation has its **own permission**; `report.export` differs from `report.preview`.
- `reportId` must be properly typed and owned by the principal before invocation.
- Operation names do not determine arbitrary method arguments.

The example assumes `service` implements proper data control logic. In real applications, the service/repository should also **re-verify resource permissions** to avoid depending on a single check easily missed in another route.

## 7. Selecting a method does not mean allowing arbitrary arguments

A restricted registry can still be abused if callers pass schema-less `*args` and `**kwargs`.

```python
# Still risks mass assignment or semantic misuse.
handler = registry[payload["operation"]]
return handler(**payload["params"])
```

If a handler has internal parameters such as `admin_mode`, `force`, `delete_related`, or `skip_auth`, forwarding a raw client object can trigger unintended behavior.

### Prefer handlers with dedicated contracts

```python
def handle_preview(params: dict, principal, service):
    if set(params) != {"reportId"}:
        raise ValueError("Invalid params schema")
    report_id = params["reportId"]
    if not isinstance(report_id, str) or len(report_id) > 64:
        raise ValueError("Invalid reportId")

    if not principal.can_access_report(report_id):
        raise PermissionError("Forbidden")

    return service.preview(report_id)
```

The registry can map `"report.preview"` to `handle_preview`, instead of mapping directly to a method with many internal parameters. This creates a clear place to enforce **per-operation input validation and authorization**.

**Do not auto-bind JSON keys to method arguments** merely because a framework supports reflection or dependency injection. The API contract must be a **designed field set**, not an accidental reflection of internal method signatures.

## 8. JavaScript: bracket property access is not an allowlist

JavaScript allows dynamic property access:

```javascript
// UNSAFE on privileged objects.
const name = req.body.method;
const handler = service[name];
const result = await handler(req.body.params);
```

An object can inherit numerous properties, have getters, proxies, or unintended helper methods. Special names like `constructor`, `prototype`, or `__proto__` carry special semantics in JavaScript's object model.

Do not treat `typeof handler === "function"` as access control: it only checks whether the value is callable, not whether it is an **action the caller is permitted to perform**.

### Registry using Map

```javascript
const OPERATIONS = new Map([
  ["report.preview", {
    permission: "report:read",
    handler: async (params, context) =>
      previewReport(params.reportId, context)
  }],
  ["report.export", {
    permission: "report:export",
    handler: async (params, context) =>
      exportReport(params.reportId, context)
  }]
]);

async function dispatchOperation(body, context) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    Object.keys(body).sort().join(",") !== "operation,params"
  ) {
    throw new Error("Invalid request schema");
  }

  if (typeof body.operation !== "string") {
    throw new Error("Invalid operation type");
  }
  const spec = OPERATIONS.get(body.operation);
  if (!spec) throw new Error("Unsupported operation");

  const params = body.params;
  if (
    params === null ||
    typeof params !== "object" ||
    Array.isArray(params) ||
    Object.keys(params).join(",") !== "reportId" ||
    typeof params.reportId !== "string" ||
    params.reportId.length < 1 ||
    params.reportId.length > 64
  ) {
    throw new Error("Invalid params");
  }

  if (!context.permissions.has(spec.permission)) {
    throw new Error("Forbidden");
  }
  if (!await context.canAccessReport(params.reportId)) {
    throw new Error("Forbidden for report");
  }
  return spec.handler(params, context);
}
```

Here `Map` holds only published operations; client names are not used to access properties of a service object. In production, use a trusted schema library (Zod, Valibot, or equivalent) instead of manual validation, enforce request body limits, consistent public errors, safe telemetry, and output limits.

**JavaScript-specific note:** If using a plain object as a registry instead of `Map`, check **own properties** and consider using a prototype-less object. Yet even a safer-lookup `Object.create(null)` **does not replace** putting strictly approved handlers into the registry.

## 9. Prototype pollution and method dispatch: related yet distinct issues

In JavaScript, **prototype pollution** occurs when untrusted data is used to modify prototypes/object graphs, affecting property lookups or behavior of other objects.

**Unsafe method dispatch** occurs when a client-selected name is looked up on an object containing multiple methods.

The two issues can compound one another, yet they are not identical:

- Object-backed registries with prototypes can pick up unexpected inherited properties.
- A polluted object or configuration can alter lookup values.
- A dispatcher checking `in` rather than own properties can accept keys from the prototype.
- Conversely, an explicit `Map` registry eliminates many special-key traps **yet does not fix prototype pollution in other components**.

Do not merely blacklist `__proto__` or `constructor` and consider the dispatcher safe. **Define a closed operation set** and validate object inputs by schema.

## 10. Java: reflection is not authorization

Java Reflection provides APIs to look up methods by name and parameter types. Example to avoid when clients control methods:

```java
// Unsafe if users can pick an arbitrary methodName.
String methodName = request.getParameter("method");
Method method = service.getClass().getMethod(
    methodName, String.class
);
Object result = method.invoke(service, request.getParameter("value"));
```

`getMethod` retrieves matching public methods and can include inherited methods. **Public in the Java language** does not mean **permitted to invoke from the network**.

Other issues:

- Newly added methods later may accidentally become callable.
- Authorization logic may be skipped if a method was originally meant for internal use.
- `Method.invoke` can wrap errors inside reflection exceptions; never return raw exceptions to the API.
- Checking a `String.class` type does not prove the argument fits the business contract.
- Never use `setAccessible`/private access paths to be "more flexible" with user input.

### Use enum/switch

```java
public enum ReportOperation {
    PREVIEW,
    EXPORT
}

public final class ReportDispatcher {
    private final ReportService service;

    public ReportDispatcher(ReportService service) {
        this.service = service;
    }

    public Object dispatch(
            ReportOperation operation,
            String reportId,
            Principal principal) {

        if (operation == null || reportId == null ||
                reportId.isBlank() || reportId.length() > 64) {
            throw new IllegalArgumentException("Invalid input");
        }

        if (!principal.canAccessReport(reportId)) {
            throw new SecurityException("Not authorized for report");
        }

        return switch (operation) {
            case PREVIEW -> {
                principal.requirePermission("report:read");
                yield service.preview(reportId);
            }
            case EXPORT -> {
                principal.requirePermission("report:export");
                yield service.export(reportId);
            }
        };
    }
}
```

In a REST controller, map request strings to the enum by **rejecting unknown values**, never automatically falling back to a privileged action. `Principal` and `ReportService` are illustrative types; permissions/inputs must be implemented per real business logic.

The advantage of `switch` is that reviewers see every callable action without inferring from the class's public method list.

## 11. Ruby: send and public_send still require policy

Ruby can invoke methods dynamically:

```ruby
# Unsafe if action comes from the client.
service.public_send(params[:action], params[:report_id])
```

`public_send` restricts calls only by **Ruby visibility**, not business actions. A public method can still edit/delete data or invoke internal tasks. `send` has even broader visibility behavior, making it even more unsuitable as a method-invocation gateway for untrusted input.

Explicit registry:

```ruby
HANDLERS = {
  "report.preview" => :preview,
  "report.export" => :export
}.freeze

def dispatch(service, operation, report_id, principal)
  method = HANDLERS.fetch(operation) do
    raise ArgumentError, "Unsupported operation"
  end

  raise ArgumentError, "Invalid reportId" unless
    report_id.is_a?(String) &&
    !report_id.empty? &&
    report_id.length <= 64

  principal.require_report_access!(report_id)
  case operation
  when "report.preview"
    principal.require_permission!("report:read")
  when "report.export"
    principal.require_permission!("report:export")
  end

  service.public_send(method, report_id)
end
```

The example maps keys to a **code-fixed** list of method symbols, rather than passing raw client strings to `public_send`. In complex systems, map directly to **separate callables/lambdas/command objects** for clarity and to avoid depending on other public methods of the service.

## 12. Why method name prefixes are not safe enough

Regexes or rules like:

```text
method.startsWith("get")
method.startsWith("find")
method in names ending with "Safe"
method matches /^[a-zA-Z_]+$/
```

are not security policies. Names are just labels. A method named `getCredentials` can return sensitive data; `findAll` can execute an expensive query; `preview` can send emails or cause side effects if implemented that way.

Conclusion:

1. **Method lists must be manually approved** by capability and privilege.
2. Handlers must be reviewed by **actual behavior**, not just by name.
3. Whenever adding or changing handlers, review the contract and tests.
4. Never automatically expand a registry by scanning names with a given prefix.

An allowlist inferred from naming conventions is not truly a closed set selected by reviewers.

## 13. Parameter schemas must be operation-specific

Different operations need their own parameter **types, counts, and bounds**.

Example:

| Operation | Accepted params | Permission |
| --- | --- | --- |
| `report.preview` | `reportId`: string 1–64 | `report:read` + permission on report |
| `report.export` | `reportId`, `format`: `pdf`/`csv` | `report:export` + permission on report |
| `report.list_recent` | `limit`: integer 1–50 | `report:list` |
| `report.rename` | `reportId`, `newName`: bounded string | `report:write` + permission on report |
| `admin.flush_cache` | Not in regular user API | Internal admin/service API only |

Do not use an open `params: object` for every action. Unpacking keyword arguments from an arbitrary object into handlers can create **mass assignment** or let callers touch internal-only parameters like `force`, `skipAudit`, or `isAdmin`.

### Example schema for an operation

```json
{
  "operation": "report.export",
  "params": {
    "reportId": "report-481",
    "format": "pdf"
  }
}
```

The validation layer must reject unknown `format`, mistyped `reportId`, extra off-contract fields, and unnecessary nested structures.

**Validation and authorization are two independent checks.** A schema-valid `reportId` can still belong to another tenant.

## 14. Method allowlist and authorization: two separate boundaries

If an operation is in the registry, that only means **the application publishes that capability in a certain context**.

To know whether a request may execute, additionally check:

- Is the user authenticated?
- Does their role/permission allow the operation?
- Which tenant/owner does the resource belong to?
- Is the object in a business state permitting the operation?
- Are there time, call-count, quota, or approval limits?
- Does the method have irreversible side effects or require auditing?

Example of a registry allowing `report.export` without a tenant check:

```python
# Has an allowlist yet STILL can violate object authorization.
if operation == "report.export":
    return service.export(report_id_from_client)
```

Checking the method name alone does not stop calling `export` on someone else's report.

### Defense in depth

A better approach:

1. Controller accepts a valid operation key.
2. Dispatcher checks permission **for the operation**.
3. Handler/service/repository checks permission **on the specific object**.
4. Database/storage queries enforce tenant scope.
5. Output filters fields by policy and audits sensitive actions.

If the same handler can be called from HTTP, cron, queues, or AI tools, checking permissions at the **service layer** prevents missing checks in another caller.

## 15. Do not confuse "public method" with "public API"

In programming languages, a method may be `public` for unit testing, frameworks, interfaces, or dependency injection. That **does not mean the method was designed for RPC exposure**.

A service class might contain:

```text
public:
  preview()
  export()
  loadInternalConfig()
  repairIndex()
  deleteExpiredData()
  sendDiagnosticEmail()
```

If the application automatically exposes all public methods, operational capabilities can turn into APIs available to ordinary users.

The set of **public operations** must be independent of the language's **public methods**. Treat the operation registry as a **security boundary reviewed like routing and authorization**, not an automatic programming convenience.

## 16. Plugin systems, command buses, and framework reflection

In large systems, dynamic dispatch may hide behind:

- Plugin managers dynamically loading methods by name from metadata.
- RPC endpoints mapping `serviceName.methodName` to objects.
- Command buses receiving `commandType` and looking up handlers.
- Framework routes generated by reflection or decorators.
- Workflow engines storing `action` and `params` in a database.
- Deserializers instantiating objects and calling methods based on received fields.
- Automation/AI tools picking actions by name from a tool list.

These mechanisms are not inherently dangerous if backed by **trusted manifests and registries**. During review, answer:

1. Who can **register a new handler**?
2. Can clients or tenants alter method/class/module values in the manifest/registry?
3. Are **operation names and argument schemas** checked before dispatch?
4. Are **principal permissions** and resource types checked?
5. How far do OS/DB/network privileges of plugins/handlers reach?
6. Are paths to modules, scripts, or expressions accepted?
7. Are there version/migration tests when an operation is renamed or removed from the API?

An **allowlist stored in a database where ordinary users can edit mappings** can be bypassed. Handler/module values must be managed as **privileged code or configuration**, with review and auditing.

## 17. Avoid eval, exec, and dynamic imports from method names

An even more dangerous anti-pattern than `getattr` is turning input into code:

```python
# NEVER use for operations from requests.
result = eval(request_json["expression"])
```

Or building code strings and using `exec`, dynamic module/script loaders, or compilers when a feature only needs a few known actions.

A method name allowlist **cannot protect** if another code path still accepts free-form expressions and sends them into an interpreter. Right direction:

```python
OPERATIONS = {
    "report.preview": handle_preview,
    "report.export": handle_export,
}
handler = OPERATIONS.get(operation)
if handler is None:
    raise ValueError("Unsupported operation")
```

If an application genuinely offers **arbitrary code execution**, that is a distinct feature from an allowlisted RPC and requires **sandboxing, capability restrictions, quotas, and dedicated permissions**. Never describe it as an ordinary `method` field being "sanitized."

## 18. Unknown methods: fail closed and handle versioning

When a client sends an operation outside the registry:

```json
{
  "operation": "report.rebuild_index",
  "params": {"reportId": "report-481"}
}
```

The dispatcher must **explicitly reject**, never:

- Search for similar methods via fuzzy matching.
- Fall back to a higher-privilege default method.
- Call reflection fallback for unfound names.
- Load handlers from modules named by the received string.
- Probe another service to find a same-named method.

Errors can carry stable codes:

```json
{
  "error": {
    "code": "UNSUPPORTED_OPERATION",
    "message": "Operation is not supported.",
    "requestId": "req-21ce"
  }
}
```

If backward API compatibility is needed, declare **explicit aliases in the registry**:

```python
REGISTRY = {
    "report.preview": handle_preview,
    "report.get_preview_v1": handle_preview,  # Reviewed alias.
}
```

Do not infer aliases automatically by stripping underscores, changing casing, or converting class method names to API names. Deprecating an operation requires migration and version notices, not automatic fallback.

## 19. Method names from JSON, query strings, and data types

An API may receive:

```json
{"operation": ["report.preview"], "params": {}}
```

or:

```json
{"operation": {"name": "report.preview"}, "params": {}}
```

If the contract requires `operation` to be a string, **reject arrays/objects**. Never use `str(value)` or `String(value)` to "normalize" arbitrary types, because converted values can produce unexpected behavior.

Also watch for:

- Duplicate query parameters, e.g., `?operation=a&operation=b`.
- JSON with duplicate object keys across parsers handling them differently.
- Unicode normalization and case folding if operation keys could be written in multiple forms.
- Extremely long strings increasing lookup/logging costs.
- Inputs containing control characters disrupting logging or telemetry.

A simple policy is usually best: operation keys are **ASCII strings** from a defined enum; do not apply ambiguous automatic normalization. If aliases exist, declare each approved alias explicitly.

## 20. Stored data and second-order method invocation

Dynamic dispatch can occur in background workers:

```text
Client creates scheduled job
      |
      v
DB stores {"operation": "...", "params": {...}}
      |
      v
Worker loads job hours later
      |
      v
Looks up handler by method name
      |
      v
Executes with broad-privilege service account
```

Datasets stored in the DB **do not naturally become trusted**. In particular, workers may hold higher privileges than the initial request.

Defenses:

1. Store **registry operation keys**, never raw method/class/script names.
2. Validate schemas **on creation** and **on execution** of the job.
3. Bind the job to a trusted principal/tenant, never letting the payload pick the privilege context.
4. Check current permissions at runtime; revoked permissions must be handled per policy.
5. Restrict which operations can be scheduled, especially destructive ones.
6. Audit outcomes, enforce idempotency, and bound retries for side-effecting actions.
7. Version schemas; do not automatically accept new methods simply because code was updated.

**Second-order injection** here is when data looks harmless when stored yet becomes a **method name interpreted when the worker executes**.

## 21. AI tool calling: tool names also require allowlists and permissions

An AI assistant may propose action names based on chats, emails, or documents. Such content has uneven trustworthiness.

Do not create generic tools like:

```json
{
  "tool": "invoke_any_method",
  "arguments": {
    "class": "ReportService",
    "method": "someMethod",
    "params": {}
  }
}
```

Safer contract:

```json
{
  "tool": "preview_report",
  "arguments": {
    "reportId": "report-481"
  }
}
```

The tool server defines and verifies:

- **Tool name** belongs to the published capability list.
- `reportId` matches schema and belongs to the requester's permissions.
- Prompts or documents cannot enable `adminMode`, `skipAuth`, or choose service accounts.
- Sensitive actions have appropriate confirmation/approval steps, auditing, and impact bounds.
- Text from web pages/files/emails remains **data**, without authority to add new operations.

Method name allowlists solve **code-path selection**, yet **prompt injection** can still cause a valid tool to be asked to perform unintended work. Authorization, scoping, and side-effect controls must operate **inside the tool itself**, independently of prompts.

## 22. Rate limits and resource bounds per method

An allowlisted operation can still be resource-heavy or produce side effects:

- `list_recent` with an overly large `limit`.
- `export` generating huge files.
- `search` using inefficient regexes or queries.
- `send_notification` invoked repeatedly.
- `recalculate` scanning data across tenants.
- `trigger_webhook` generating many network requests.

Required controls:

| Layer | Measure |
| --- | --- |
| Input | Limit lengths, element counts, depth, and cardinality |
| Operation | Different rate limits/quotas for preview, export, write |
| Execution | Timeouts, cancellation, concurrency, and circuit breakers |
| Data | Tenant/owner scope, result counts, field permissions |
| Side effects | Idempotency keys, auditing, approval for sensitive actions |
| OS/network | Least privilege, egress and file access limits |
| Output | Never return secrets, stack traces, or unauthorized data |

**An allowed method does not mean its cost and impact are always permitted.** Registries should pair handlers with policies rather than holding bare function references.

## 23. Testing allowlists: from keys to execution outcomes

Tests should prove these invariants:

1. Unknown methods/operations cannot trigger handler calls.
2. There is no reflection or `eval` fallback when a key is unrecognized.
3. Internal or inherited method names cannot be selected.
4. Two valid operations have distinct permissions checked independently.
5. Mistyped, off-schema, or unauthorized parameters are rejected before calling handlers.
6. Handlers are never called if the principal lacks permissions on the target object.
7. Side effects and outputs stay strictly within tenant scope.
8. Stored jobs are revalidated at runtime.
9. Returned data and errors do not leak internal method/class details.

### Test case table

| Input/scenario | Expected outcome |
| --- | --- |
| `report.preview` with valid params & permissions | Runs preview handler |
| `report.export` missing export permission | Rejected before exporting |
| `_reset_internal_state` | Not in registry |
| `__class__` or `__dict__` | Not in registry |
| `constructor` or `__proto__` | Not in registry |
| `toString` | Not in registry |
| `report.delete_all` | Unsupported unless published |
| Extremely long method name string | Rejected by limits/schema |
| `operation` is array/object | Rejected for wrong type |
| Params include unknown `adminMode` | Rejected as off-contract field |
| Params include `reportId` from another tenant | Rejected by object authorization |
| Boolean sent as string | Rejected if contract requires boolean |
| DB-stored operation since revoked | Rejected in worker |
| New method added to registry | Exposed only after review/tests |
| Handler error | Public response leaks no stack/internal methods |
| Concurrent requests | No mixing of principals and tenants |

## 24. Pytest: verifying the dispatcher never calls unlisted methods

Standalone test example using a fake service with a business-dangerous method to verify **it cannot be selected**.

```python
import pytest

class FakeReportService:
    def __init__(self):
        self.calls = []

    def preview(self, report_id):
        self.calls.append(("preview", report_id))
        return {"reportId": report_id}

    def export(self, report_id):
        self.calls.append(("export", report_id))
        return b"example"

    def _reset_internal_state(self, report_id=None):
        self.calls.append(("reset", report_id))

class FakePrincipal:
    def __init__(self, permissions, allowed_ids):
        self.permissions = set(permissions)
        self.allowed_ids = set(allowed_ids)

    def has_permission(self, permission):
        return permission in self.permissions

    def can_access_report(self, report_id):
        return report_id in self.allowed_ids

def payload(operation, report_id="report-1"):
    return {
        "operation": operation,
        "params": {"reportId": report_id},
    }

def test_preview_calls_only_allowed_handler():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    result = dispatch(payload("report.preview"), principal, svc)

    assert result == {"reportId": "report-1"}
    assert svc.calls == [("preview", "report-1")]

@pytest.mark.parametrize("operation", [
    "_reset_internal_state",
    "__class__",
    "__dict__",
    "constructor",
    "toString",
    "report.delete_all",
    "",
])
def test_unregistered_method_is_rejected(operation):
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    with pytest.raises(ValueError):
        dispatch(payload(operation), principal, svc)

    assert svc.calls == []

def test_export_requires_extra_permission():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    with pytest.raises(PermissionError):
        dispatch(payload("report.export"), principal, svc)

    assert svc.calls == []

def test_cross_tenant_report_is_rejected():
    svc = FakeReportService()
    principal = FakePrincipal(
        {"report:read", "report:export"},
        {"report-1"},
    )
    with pytest.raises(PermissionError):
        dispatch(payload("report.preview", "report-2"), principal, svc)
    assert svc.calls == []

def test_extra_argument_cannot_reach_handler():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})
    request = payload("report.preview")
    request["params"]["skipAuth"] = True

    with pytest.raises(ValueError):
        dispatch(request, principal, svc)
    assert svc.calls == []
```

The illustrative test verifies **handler selection, permissions, and argument schemas**. It does not verify actual database permissions; integration tests across multiple tenants and real services/repositories are still needed.

## 25. Integration testing and production-like observability

For a real RPC/HTTP service, verify:

- Calling valid operations with an authorized role succeeds accurately.
- Calling the same operation with insufficient permissions produces zero side effects.
- Tenant B objects cannot be read/written by a tenant A principal.
- Only the published registry is callable; other public methods are unreachable via the endpoint.
- Renaming internal methods in code does not accidentally alter the public API surface.
- Data from queues/databases is revalidated before worker execution.
- Reflection/dispatch errors, stack traces, and module names never leak externally.
- Limits, timeouts, retries, idempotency, and auditing work on sensitive operations.
- New plugins or handlers cannot be added by ordinary users through a configuration API.
- AI tool endpoints enforce server-side identity and policy.

### Observability and auditing

Logs should record the **approved operation key**, request/job ID, principal/tenant ID per policy, authorization status, duration, and outcome code. Avoid logging sensitive raw params or entire service objects.

Unknown operation strings do not need to be echoed verbatim into responses. Record event codes and rejected metrics, along with bounded/redacted details in authorized operational channels.

## 26. Common mistakes

| Misconception | Accurate understanding |
| --- | --- |
| "Method names are just strings so there is no code injection." | When used in dynamic dispatch, they control code paths. |
| "Checking `callable` is enough." | Callable does not prove the caller is authorized to execute it. |
| "`getMethod` returns only public methods so it is safe." | Language-level public differs from public APIs and authorization. |
| "Names starting with `get` only read data." | Names do not guarantee absence of side effects or data leaks. |
| "Blocking `__class__` and `__proto__` is sufficient." | Other methods can still trigger dangerous actions. |
| "Registries can be auto-generated from all methods of a class." | Auto-discovery can accidentally expose new methods. |
| "If an operation is allowlisted, any user can call it." | Roles/permissions and object/tenant checks remain necessary. |
| "If a method is allowed, any params are allowed." | Dedicated schemas are needed to prevent mass assignment. |
| "Public methods already handle errors so input validation isn't needed." | Boundary validation is still essential, even if errors are masked. |
| "Data sitting in DB/queues is trustworthy." | Can cause second-order dispatch when workers reuse it. |
| "AI is permitted to call any tool if the prompt says so." | Tool servers must enforce registries, authorization, and action limits. |
| "A method-name regex suffices to protect the dispatcher." | Format validation differs from semantic allowlisting. |
| "Controller-level authorization covers all callers." | Services may be called by jobs/RPC/tools; defense in depth is needed. |
| "An operation registry prevents DoS on its own." | Valid handlers can still be expensive; bound resources. |
| "Any unintended method invocation is RCE." | Impact depends on the method and privileges; classify based on evidence. |

## 27. Comprehensive scenario: report task dispatch hub

An application has multiple interfaces: web, mobile, scheduled jobs, and an AI assistant; all need to preview or export reports.

### Contract

```json
{
  "operation": "report.export",
  "params": {
    "reportId": "report-481",
    "format": "pdf"
  }
}
```

### Control steps

1. **Input schema:** `operation` is a string belonging to the registry; `params` matches the operation's shape; never accept raw method/class/script names.
2. **Operation registry:** `report.preview` and `report.export` map to explicit command handlers. Normal APIs do not register `report.admin_cleanup`.
3. **Authorization:** principal's `report:export` permission and access to the report are checked prior to invocation.
4. **Method arguments:** `format` is enum `pdf/csv`, `reportId` is a properly typed ID; no `skipAuth` or `force` exists in the public contract.
5. **Service layer:** queries/storage continue enforcing tenant scope; do not trust the controller alone.
6. **Processes/tools:** if exporting files requires external converters, executables, argv, CWD, and OS privileges are controlled independently.
7. **Queue:** jobs store operations and parameters by schema; workers revalidate permissions and contracts at execution time.
8. **AI:** tools permit only published operations; documents and prompts cannot add new methods.
9. **Output:** return files per permissions, check MIME/size, and leak no internals.
10. **Audit/QA:** test unknown methods, differing roles, cross-tenant checks, stale jobs, new handlers, and limits.

```mermaid
flowchart LR
    A[Web / mobile / job / AI] --> B[Input schema]
    B --> C[Operation registry]
    C --> D[AuthZ + object scope]
    D --> E[Command handler]
    E --> F[DB / storage / converter]
    F --> G[Output policy + audit]
    H[Raw class/method] --> I[Reject]
```

**Goal:** every caller uses the same **approved operation contract**, while permissions and data scope are evaluated against the actual principal/context.

## 28. Method name allowlist review checklist

- [ ] Are method/class/property/function names taken directly from HTTP, queues, DB, or AI tools anywhere?
- [ ] Are `getattr`, reflection, `send`, `public_send`, `service[name]`, or dynamic imports used with untrusted input?
- [ ] Is the operation set declared **explicitly** rather than auto-scanning all public methods?
- [ ] Are keys **stable business keys**, avoiding unnecessarily exposing or mirroring internal method names?
- [ ] Do unknown operations **fail closed**, without falling back to reflection or fuzzy matching?
- [ ] Is the registry managed by privileged code/configuration with review/auditing?
- [ ] Are `operation` type, length limits, normalization, and duplicate inputs checked?
- [ ] Does each operation have its own parameter schema rejecting extra fields and wrong types?
- [ ] Are raw `**kwargs`, raw objects, or argument arrays avoided when calling internal methods?
- [ ] Are permissions enforced separately per operation and per resource/tenant?
- [ ] Have side effects, sensitive data, and cost of each handler been evaluated?
- [ ] Are timeouts, rate limits, quotas, concurrency, idempotency, and retries enforced where needed?
- [ ] Do tests cover special names, internal/inherited method names, and newly added handlers?
- [ ] In JS, are prototype lookups avoided and prototype pollution mitigated?
- [ ] In Java/Ruby/Python, is inferring safety from visibility or name prefixes avoided in favor of policy?
- [ ] Do workers and plugins revalidate operations when reusing stored data?
- [ ] Do AI tools check permissions independently of prompts or external documents?
- [ ] If a handler invokes SQL, shell, templates, LDAP, XPath, or HTML downstream, is **that sink** properly defended?
- [ ] Do responses, logs, and telemetry avoid leaking internal method/class names, sensitive params, and stack traces?

## 29. Key takeaways

**Method name allowlists** keep the decision of **which method is called** on the application side. Clients submit only an **operation key** belonging to a published set; the server maps keys to **reviewed handlers**. Never let untrusted data sources pick methods via `getattr`, reflection, `send`, dynamic property lookup, or `eval`.

A safe registry must be paired with **per-operation parameter schemas, action- and object-level authorization, side-effect/resource limits, auditing, testing, and fail-closed behavior**. Avoid method auto-discovery, special-name blacklists, and fallbacks for unknown names.

**Most important invariant:** Untrusted data may request **an authorized business action**, yet must never become **the power to route execution to arbitrary code paths reachable by the process**.
