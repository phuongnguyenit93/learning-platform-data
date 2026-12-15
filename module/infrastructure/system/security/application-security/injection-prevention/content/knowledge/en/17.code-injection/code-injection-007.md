# Class name allowlist: preventing data from deciding which code class is loaded and instantiated

## Learning objectives

After this lesson, learners will be able to:

1. Explain why a **class name** or module name in a user request can become an **execution-controlling input** when an application uses reflection, dynamic imports, plugin loaders, or deserialization.
2. Distinguish an **exact allowlist** based on business keys from format checks, blacklists, package prefix limits, or concatenating class names from user strings.
3. Build a registry mapping `type`/`strategy` to **source-approved classes/factories/beans**, instead of `Class.forName(userInput)`, `Type.GetType(userInput)`, or `importlib.import_module(userInput)`.
4. Verify **interface/type compatibility**, constructors/factories, action-level permissions, binary provenance, classloaders, and side effects during loading or instantiation.
5. Apply the same principle across Java/Spring/Jackson, Python, .NET, PHP, JavaScript/TypeScript, and plugin systems.
6. Write tests proving non-allowlisted classes are never loaded/instantiated, valid requests do not lose access, stored configurations are re-checked, and errors are handled safely.

This lesson belongs to the **Code injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection) alongside parameterization, output encoding, testing, and context-aware defenses. The specific focus of this document is **Class name allowlist**: permitting only a set of classes, implementations, or factories chosen by the application, and never turning an arbitrary class name into the privilege to load and run code.

## 1. Why can a class name act as a "code selector"?

In object-oriented applications, a class name is not merely a display string. It can be passed to **reflection**, **module loaders**, **dependency injection containers**, or **deserializers** to locate compiled code and instantiate objects.

Conceptual example:

~~~text
User requests report export with format = "pdf"
        |
        v
Application selects approved PdfReportRenderer
        |
        v
Instantiates renderer and runs PDF export
~~~

This fundamentally differs from an API allowing:

~~~json
{
  "className": "com.example.anything.SomeImplementation",
  "constructorArgs": ["..."]
}
~~~

In the second case, the client participates in deciding **which code class runs inside the server process**. If the loader has access to more classes than the authorized feature set, choosing class names can cause:

- Access to an implementation reserved for internal or administrative use.
- Triggering constructors, factories, static initializers, or plugin lifecycles with side effects.
- Bypassing authorization ordering when a different class behaves differently.
- Creating objects with filesystem, network, database, or secret access the user is not permitted to use.
- Causing type confusion, denial of service, or out-of-scope operations.

**Security boundary:** clients select a published **business task**; the backend decides the specific **class/factory** executing that task.

## 2. From untrusted data to code loading

~~~mermaid
flowchart TD
    A["HTTP / JSON / queue / stored config"] --> B["Parse and schema validation"]
    B --> C{"Server checks key in allowlist?"}
    C -->|No| X["Reject; do not attempt to load class"]
    C -->|Yes| D["Registry: business key → fixed factory/class ref"]
    D --> E["Check permissions for action and resource"]
    E --> F["Instantiate approved implementation"]
    F --> G["Execute in least-privilege environment"]
    G --> H["Result validated/encoded per context"]
~~~

An incorrect approach typically flows as:

~~~text
req.body.className
  -> Class.forName / Type.GetType / importlib / dynamic import
  -> constructor or static factory
  -> code executes with backend privileges
~~~

The string here may contain no `;`, quotes, or new source code. The bug is not necessarily *injection via parser string literals*. It can also be **unsafe dynamic code selection**, **unsafe class instantiation**, or policy bypass, because untrusted input is granted the power to **specify code**.

**Important:** a class allowlist blocks only one code-control path. If the application also uses `eval`, shell commands, unsafe deserialization, or expression evaluators on user data, those require dedicated defenses.

## 3. Incorrect example: Java Class.forName taking a class name from the request

Suppose a report-processing API:

~~~java
// WRONG: execution class is selected directly from the request.
String className = request.getParameter("rendererClass");

Class<?> clazz = Class.forName(className);
Object renderer = clazz.getDeclaredConstructor().newInstance();

ReportRenderer selected = (ReportRenderer) renderer;
byte[] report = selected.render(reportData);
~~~

This code has multiple problems:

1. `className` has not been proven to belong to the permitted business list.
2. `Class.forName(String)` normally causes the class to be **initialized** per Java mechanics; static initializers can run before the type check at the cast line.
3. `getDeclaredConstructor().newInstance()` instantiates an object and can trigger side effects in the constructor; classes without a matching constructor throw exceptions.
4. Casting to `ReportRenderer` occurs **after** loading/initialization has begun; a failed cast does not undo effects that already ran.
5. The process's classloaders, dependencies, and environment determine which classes can be found.
6. A class implementing `ReportRenderer` is not necessarily **authorized** for the caller in the current action or tenant.

This example demonstrates spotting an unsafe flow; it does not imply every submitted class name triggers dangerous behavior. Actual impact depends on the classpath, runtime privileges, constructors, static initialization, and other features in the application.

### "Not everyone can guess class names" is not authorization

Package/namespace names or FQCNs are not secrets usable as protection. They can appear in stack traces, source maps, documentation, logs, dependency metadata, or bytecode. Even with unguessable names, selecting classes by client-supplied names is not a reliable **authorization model**.

## 4. Why blacklists, regexes, and package prefix limits are insufficient

Weak defenses:

~~~java
// WRONG: a "valid-looking" class name does not mean authorized.
if (className.matches("[A-Za-z0-9_.$]+")) {
    Class.forName(className);
}

// WRONG: an entire package may hold classes not meant for clients.
if (className.startsWith("com.example.reports.")) {
    Class.forName(className);
}
~~~

A regex only confirms a **naming syntax**, not that the class is safe or allowed. A package prefix can contain internal classes, test classes, admin handlers, subclasses with different behavior, or new implementations added later.

Even when allowing only one package, code falls into traps:

| Weak check | Potential failure | Correct approach |
|---|---|---|
| `startsWith("com.example.")` | Opens access to new classes in namespace | Exact-key/class registry |
| FQCN regex | Proves formatting only | Explicit allowlist policy |
| Blacklisting dangerous names | Cannot enumerate all classes and side effects | List only approved implementations |
| `endsWith("Renderer")` | Any class named Renderer can be invoked | Map business aliases to specific class refs |
| `Class.forName` then interface cast | Class may initialize before cast | Resolve class from registry before loading |
| Prepending/appending prefix/suffix to client name | Client still picks the rest of the code selector | Do not build class names from input |
| Accepting alphanumeric FQCNs only | Does not bind action/permissions | Schema + authorization + registry |

A **good allowlist** usually does not expose class names as part of the public API. Clients send `"pdf"`, `"csv"`, `"summary"`, or a business type; the server maps them to reviewed factories.

## 5. Priority approach: factory registry using class references

In many cases, reflection or dynamic class loading is unnecessary. Java example:

~~~java
import java.util.Map;
import java.util.function.Supplier;

interface ReportRenderer {
    byte[] render(ReportData data);
}

final class RendererRegistry {
    private static final Map<String, Supplier<ReportRenderer>> FACTORIES =
        Map.of(
            "csv", CsvReportRenderer::new,
            "pdf", PdfReportRenderer::new
        );

    static ReportRenderer resolve(String requestedFormat) {
        if (requestedFormat == null) {
            throw new IllegalArgumentException("Missing report format");
        }

        Supplier<ReportRenderer> factory = FACTORIES.get(requestedFormat);
        if (factory == null) {
            throw new IllegalArgumentException("Unsupported report format");
        }

        return factory.get();
    }
}
~~~

Names `ReportData`, `CsvReportRenderer`, and `PdfReportRenderer` represent project-defined types. Compiling requires corresponding actual implementations; this snippet illustrates a **strongly typed registry**, not a complete Java project.

Flow:

~~~java
String format = validatedRequest.format();  // Only "csv" or "pdf".
authz.requirePermission(authContext, "report:export", reportId);

ReportRenderer renderer = RendererRegistry.resolve(format);
byte[] data = renderer.render(authorizedReportData);
~~~

Key points:

1. **Keys** `"csv"` and `"pdf"` are API values, not client-supplied FQCNs.
2. **Factory references** are compiled alongside trusted source code.
3. Every factory produces a `ReportRenderer`; the compiler assists with type checking.
4. There is no `Class.forName(userInput)` path, so clients cannot pick classes outside the registry.
5. `Map.of` does not allow null keys; therefore validate null before lookup.
6. Export permission is checked **separately** from format selection. A user may pick valid PDF format yet lack permission to export that report.

A registry does not automatically cap the renderer's CPU/memory; when processing large documents or untrusted data, resource limits and error handling remain necessary.

### Use enums instead of raw strings when possible

~~~java
enum ReportFormat {
    CSV, PDF
}

static ReportRenderer newRenderer(ReportFormat format) {
    return switch (format) {
        case CSV -> new CsvReportRenderer();
        case PDF -> new PdfReportRenderer();
    };
}
~~~

The `switch` expression in the example suits modern Java versions (Java 14+); for older versions use a `switch` statement. The API layer must still parse `format` per contract and reject unknown values; never assume any string can pass `Enum.valueOf` and automatically authorize actions. Adding a new enum value requires policy review and tests for that value.

## 6. If reflection is needed: exact key → approved class registry

A plugin framework sometimes needs to select implementations via reflection. You can still enforce a class-name allowlist by **mapping from business aliases to server-fixed FQCNs**, instead of letting clients send FQCNs:

~~~java
import java.lang.reflect.Constructor;
import java.util.Map;

public final class RendererLoader {
    private static final Map<String, String> ALLOWED_CLASSES = Map.of(
        "csv", "com.example.reports.CsvReportRenderer",
        "pdf", "com.example.reports.PdfReportRenderer"
    );

    private final ClassLoader trustedClassLoader;

    public RendererLoader(ClassLoader trustedClassLoader) {
        this.trustedClassLoader = trustedClassLoader;
    }

    public ReportRenderer instantiate(String format) throws Exception {
        if (format == null || !ALLOWED_CLASSES.containsKey(format)) {
            throw new IllegalArgumentException("Unsupported format");
        }

        String approvedClassName = ALLOWED_CLASSES.get(format);

        // Do not request initialization immediately when obtaining Class reference.
        Class<?> loaded = Class.forName(
            approvedClassName,
            false,
            trustedClassLoader
        );

        // Prove type compatibility before calling constructor.
        Class<? extends ReportRenderer> rendererClass =
            loaded.asSubclass(ReportRenderer.class);

        Constructor<? extends ReportRenderer> constructor =
            rendererClass.getConstructor();

        return constructor.newInstance();
    }
}
~~~

**This is only an illustrative structure** using project-implemented classes, public no-arg constructors, and a safely chosen/configured trusted classloader. Replace FQCNs with actual built and verified implementations in your project.

Step-by-step explanation:

1. **Check the exact alias** before calling any class-loading API.
2. Retrieve the FQCN from a static map in code, **without concatenating or resolving further from input**.
3. `Class.forName(name, false, loader)` requests **not initializing the class during this call**; this helps verify type first, and is **not** a sandbox or guarantee against side effects across the entire lifecycle.
4. `asSubclass(ReportRenderer.class)` confirms type compatibility; exceptions must be handled safely.
5. `getConstructor().newInstance()` can still trigger **class initialization, constructors, and dependent code**. Call only after the class is approved and context/permissions are valid.
6. If the classloader can be reconfigured by others or load untrusted bytecode under the same FQCN, **an allowlisted class name is not enough**.

### Why type checking does not equal authorization

Two classes both implementing `ReportRenderer` can have different privileges and effects: one merely transforms filtered data; another queries the database directly or writes filesystem files. `asSubclass` verifies only the **Java type**, not whether the implementation fits the user's permissions.

In production code, prefer **injected factories** or a DI container where possible to avoid reflection and reduce unnecessary classloading surface.

## 7. Class initialization and constructor side effects

In Java, several operations can lead to initialization or code execution. Hence the ordering **validate → authorize → select implementation → instantiate → execute** matters.

~~~java
// WRONG: load/initialize first and only then check if it is the right type.
Class<?> candidate = Class.forName(requestedName);
Object instance = candidate.getDeclaredConstructor().newInstance();
if (!(instance instanceof ReportRenderer)) {
    throw new IllegalArgumentException("Wrong type");
}
~~~

Risks:

- Static initializers can perform I/O, load configs, or register resources.
- Constructors can access the filesystem, open network connections, spawn threads, or mutate state.
- Factory methods or dependency injection can run additional code when resolving beans.
- Exceptions do not automatically roll back file/network side effects.
- If authorization happens after the constructor, callers can trigger effects before being denied.

Even the `Class.forName(name, false, loader)` overload only defers initialization under specific Java API conditions. Subsequent instantiation still triggers class logic. `ClassLoader.loadClass` is not an authorization boundary either. Instead of trying to find "how to safely load arbitrary classes," **never let untrusted input pick classes**.

## 8. Java Spring/DI: do not turn bean names into permissions

Spring or a DI container can retrieve components by name. Pattern requiring caution:

~~~java
// WRONG API design if beanName comes directly from the client.
String beanName = request.getParameter("handler");
Object bean = applicationContext.getBean(beanName);
~~~

Bean names can match internal components registered for other purposes. Although `getBean` does not load arbitrary external bytecode, it can return or instantiate a bean not intended for clients.

Alternative design:

~~~java
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class ExportService {
    private final Map<String, ReportRenderer> publicRenderers;

    public ExportService(
            CsvReportRenderer csvRenderer,
            PdfReportRenderer pdfRenderer) {
        this.publicRenderers = Map.of(
            "csv", csvRenderer,
            "pdf", pdfRenderer
        );
    }

    public byte[] export(
            String format,
            ReportData report,
            AuthorizationContext auth) {
        if (format == null) {
            throw new IllegalArgumentException("Missing format");
        }
        auth.requireExportPermission(report.id());

        ReportRenderer renderer = publicRenderers.get(format);
        if (renderer == null) {
            throw new IllegalArgumentException("Unsupported format");
        }
        return renderer.render(report);
    }
}
~~~

The example assumes implementations are Spring beans and `AuthorizationContext` is an internal API. `Map.of` rejects null on lookup, so the example checks `format == null` before `get`; the controller/service boundary must still confirm the value belongs to the published enum. Do not expose the **entire container bean map** to a public API when only two implementations are needed.

If a resolver/mapping uses bean names from config, that config must reside in a trusted source with schemas and a review process. Never use a request property to look up arbitrary bean names or bean definitions.

## 9. Deserialization: type discriminator keys should not be FQCNs

Deserializers supporting polymorphism can construct objects from a **type indicator** in JSON/XML/YAML. If the library accepts an FQCN in the payload, it can expose off-contract type selection, depending on configuration and version.

Weak API design example:

~~~json
{
  "@class": "com.example.some.package.ArbitraryType",
  "data": {}
}
~~~

Public payloads should not allow clients to specify class names. In Jackson, polymorphic typing mechanisms such as `Id.CLASS` or default typing require special scrutiny when handling untrusted data. Do not assume every configuration/Jackson version shares identical exploits; type policies must explicitly constrain permitted classes.

### Use approved logical type names

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = ReportCsvRequest.class, name = "csv"),
    @JsonSubTypes.Type(value = ReportPdfRequest.class, name = "pdf")
})
interface ReportRequest {
}
~~~

Here `kind` uses **logical names** `csv`/`pdf` with pre-declared subtypes. This is part of a type allowlist; you still need schemas for fields inside each DTO, unknown-property policies, authorization, object mapping, and testing on the exact library version.

Do not confuse **accepting only two type names** with "both operations are authorized." For example, a user may be permitted to generate a CSV preview yet lack permission to run the full PDF export pipeline.

With other serializers/deserializers or inter-microservice object passing, avoid enabling **auto-instantiation of types from class names** on untrusted input. Public type discriminators should be stable enums/aliases decoupled from internal package structure.

## 10. Python: direct registry instead of importlib from input

Pattern to avoid at HTTP boundaries:

~~~python
import importlib

def build_handler_unsafe(request_json):
    # WRONG: client selects module and class to import/instantiate.
    module = importlib.import_module(request_json["module"])
    handler_cls = getattr(module, request_json["className"])
    return handler_cls()
~~~

`importlib.import_module` runs the Python module import process, which can execute **module-level code**. `getattr` and constructors open further code-selection paths and side effects. Checking only that input is a valid module path string does not prove authorization.

An explicit registry:

~~~python
from collections.abc import Callable


class CsvHandler:
    def export(self, report):
        return b"csv output"


class PdfHandler:
    def export(self, report):
        return b"pdf output"


HANDLER_FACTORIES: dict[str, Callable[[], object]] = {
    "csv": CsvHandler,
    "pdf": PdfHandler,
}


def make_handler(raw_format: str, auth, report_id: str):
    if type(raw_format) is not str:
        raise ValueError("Invalid format type")
    if raw_format not in HANDLER_FACTORIES:
        raise ValueError("Unsupported format")
    if not auth.can_export(report_id):
        raise PermissionError("Forbidden report")

    return HANDLER_FACTORIES[raw_format]()
~~~

`CsvHandler` and `PdfHandler` merely illustrate architecture, not full PDF/CSV engines. Real projects should declare matching interfaces/protocols and strongly typed factories. The registry maps to **statically imported class objects/callables**, never mapping input to a string passed into `importlib`.

**Do not use `eval` or `getattr(__import__(...), rawName)` to "conveniently" instantiate classes.** If dynamic plugins are needed, manifests and packages must pass through a trusted pipeline; clients only pick a plugin ID from a server-permitted catalog.

## 11. .NET: do not use Type.GetType with client-chosen names

In .NET, pattern to review:

~~~csharp
// WRONG if request.HandlerType comes directly from the client.
Type? type = Type.GetType(request.HandlerType);
object? instance = type is null
    ? null
    : Activator.CreateInstance(type);
~~~

Resolving a type from a string and invoking its constructor does not guarantee the type aligns with business permissions. Whether a type is found depends on assemblies, load contexts, and type-name resolution; do not assume any arbitrary string can load any assembly.

Registry via delegates:

~~~csharp
using System;
using System.Collections.Generic;

public interface IReportHandler {
    byte[] Export(ReportData report);
}

public static class ReportHandlers {
    private static readonly IReadOnlyDictionary<
        string, Func<IReportHandler>> Factories =
        new Dictionary<string, Func<IReportHandler>>(
            StringComparer.Ordinal
        ) {
            ["csv"] = () => new CsvReportHandler(),
            ["pdf"] = () => new PdfReportHandler()
        };

    public static IReportHandler Create(string format) {
        if (format is null ||
            !Factories.TryGetValue(format, out var factory)) {
            throw new ArgumentException("Unsupported format");
        }
        return factory();
    }
}
~~~

`ReportData`, `CsvReportHandler`, and `PdfReportHandler` are application-supplied types. If internal reflection resolution is needed, still verify an exact allowlist, assignability to `IReportHandler`, constructor, and assembly provenance before instantiating; never let clients select assembly-qualified names.

## 12. PHP and JavaScript/TypeScript: the same principle

### PHP: dynamic class names can trigger autoloading

~~~php
<?php
// WRONG if $rawClass comes directly from the request.
$rawClass = $_POST['className'] ?? '';
$service = new $rawClass();
~~~

In PHP applications, class resolution can pass through autoloaders; calling `class_exists($rawClass)` does not automatically make the class trustworthy and in common configurations can trigger autoloading. Use business aliases and code-selected factories:

~~~php
<?php
function makeRenderer(string $format): ReportRenderer {
    return match ($format) {
        'csv' => new CsvReportRenderer(),
        'pdf' => new PdfReportRenderer(),
        default => throw new InvalidArgumentException('Unsupported format'),
    };
}
~~~

`match` is supported from PHP 8.0 onward. Classes/interfaces are assumed defined by the application. Export permissions and report data must be authenticated independently before running the renderer.

### JavaScript: do not take import paths from requests

~~~javascript
// WRONG if moduleSpecifier comes directly from the client.
const moduleSpecifier = req.body.module;
const plugin = await import(moduleSpecifier);
await plugin.run();
~~~

Across bundler/Node/browser environments, dynamic import resolution depends on runtime and configuration; nevertheless, **input is still deciding which module gets loaded**.

Registry with fixed imports:

~~~javascript
import { CsvRenderer } from "./renderers/csv.js";
import { PdfRenderer } from "./renderers/pdf.js";

const RENDERERS = Object.freeze({
  csv: () => new CsvRenderer(),
  pdf: () => new PdfRenderer()
});

function createRenderer(format) {
  if (
    typeof format !== "string" ||
    !Object.prototype.hasOwnProperty.call(RENDERERS, format)
  ) {
    throw new Error("Unsupported format");
  }
  return RENDERERS[format]();
}
~~~

Even when using `Object.create(null)` or `Map`, validate input and hold only approved factories. `Object.prototype.hasOwnProperty.call` in the example avoids accidentally accessing inherited properties like `constructor`. Do not use `globalThis[rawName]`, `eval(rawName)`, or build import paths by concatenating client strings.

## 13. An approved class name does not prove trusted bytecode

An allowlist might state:

~~~text
report.pdf -> com.example.reports.PdfReportRenderer
~~~

The next question is: **where does the class with that FQCN come from?**

Selecting a policy-safe class name does not guarantee the binary actually loaded is the reviewed version. In systems supporting classloaders, plugin directories, hot reloading, or dynamic module resolution, many factors can affect class origin:

- The JAR/package containing the class may have been altered by an unauthorized party.
- A classloader/plugin loader may prioritize a different source than the developer expects.
- Code may come from a new dependency, a substituted artifact, or an uncontrolled package repository.
- A previously approved plugin may have been updated with different behavior.
- A validly named class may load dependencies or initialize components with side effects.
- In Python, `sys.path` and import resolution also depend on environment and package location; in Node.js, module resolution depends on runtime/bundler settings.

Therefore, separate two invariants:

| Invariant | Question | Mechanism |
|---|---|---|
| **Selection authorization** | Is the user permitted to select this handler type? | Exact allowlist + action-based permissions |
| **Code integrity/provenance** | Is the selected handler code from an approved source? | Build provenance, artifact/classloader and dependency control |

Static registries using class references reduce reliance on dynamic name resolution. If runtime plugins are truly needed, design additional trust mechanisms for plugin packages, download sources, versions, and load paths.

### Note on classloaders

`Class.forName(approvedName, false, trustedLoader)` is only meaningful when **trustedLoader is genuinely controlled**. Never let clients submit classloader IDs, JAR URLs, plugin directories, or code paths. Do not treat an arbitrary classloader as a "sandbox": many runtimes load classes into the same process or grant shared resource access; isolation must be explicitly designed and verified.

If the application must run low-trust third-party plugin code, consider **separate processes/containers** with schema-validated IPC protocols and restricted privileges, rather than relying solely on reflection or a Java interface.

## 14. Class allowlists differ from installed package lists

A large system may contain thousands of classes, yet the API exposes only a few public actions. Registries should be designed by **business capability**:

~~~text
API type  -> allowed implementation/factory
-------------------------------------------
"csv"     -> CsvReportRenderer
"pdf"     -> PdfReportRenderer
~~~

Not:

~~~text
Client className
  -> search across all classes on classpath
  -> if it implements interface, instantiate
~~~

Reasons:

1. An interface typically describes a **technical contract**, not who is allowed to trigger an implementation.
2. An internal class may implement the same interface to run migrations, debugging, admin tasks, or privileged processing.
3. Adding a new class in a later release must not automatically expose a new public action.
4. Package prefixes shift with code structure, and are not a stable security policy.
5. Business aliases are more stable than FQCNs; package names can be refactored without breaking the API contract.

A simple governance practice is treating every registry entry as a feature requiring code review: purpose, permitted actions, input schema, least privilege, side effects, output, and tests. Never auto-register all implementers discovered via classpath scanning for client selection without an explicit approval step.

## 15. Allowlists must be tied to action-level permissions

Suppose a registry has two completely valid options:

~~~text
previewPdf  -> PreviewPdfHandler
exportPdf   -> ExportPdfHandler
~~~

A user may be allowed to view a preview yet not download the full file. Hence `"exportPdf"` being **allowlisted** still does not mean the current user is permitted to call it.

A solid design can be expressed as:

~~~text
CLIENT_ACTION
   |
   v
Schema/allowlist: does action exist?
   |
   v
Authorization: does user have permission for action on this resource?
   |
   v
Resolve approved factory
   |
   v
Instantiate and execute with authorized data
~~~

Java example with a minimal permission table:

~~~java
import java.util.Map;
import java.util.function.Supplier;

record HandlerPolicy(
    String permission,
    Supplier<ReportHandler> factory
) {}

final class HandlerDispatcher {
    private static final Map<String, HandlerPolicy> POLICIES = Map.of(
        "previewPdf",
        new HandlerPolicy("report:preview", PreviewPdfHandler::new),
        "exportPdf",
        new HandlerPolicy("report:export", ExportPdfHandler::new)
    );

    static ReportHandler resolve(
            String action,
            String reportId,
            AuthContext auth) {

        if (action == null || !POLICIES.containsKey(action)) {
            throw new IllegalArgumentException("Unsupported action");
        }

        HandlerPolicy policy = POLICIES.get(action);
        auth.requirePermission(policy.permission(), reportId);
        return policy.factory().get();
    }
}
~~~

`ReportHandler`, `PreviewPdfHandler`, `ExportPdfHandler`, and `AuthContext` are illustrative components; the code assumes Java supporting `record` and constructor references. The crux is **checking permissions before instantiating the handler**. Passing `reportId` to `AuthContext` is only safe if it independently verifies the user against the actual resource; a regex-valid ID is not proof of permission.

### Permissions differing by tenant or data category

An action may be valid for tenant A yet disabled for tenant B, or permitted only on reports without PII. Policy must verify:

- Who the authenticated caller is; whether the token/session is valid?
- Whether active tenant membership is verified?
- Whether the action is permitted by the tenant's role and feature plan?
- Whether the resource belongs to the right scope and state?
- Whether data handed to the handler has stripped fields the caller may not read?

Never use `req.body.role` or `req.body.tenantId` to self-elevate privileges merely because the value matches a valid enum.

## 16. Precision of class names, aliases, and canonicalization

A class name, type discriminator, or plugin ID may pass through URL parsing, JSON decoding, Unicode normalization, key lookup, and one or more transformation layers. The rule is to **make decisions on the final value**:

1. Parse protocols accurately per each layer's responsibility; do not validate a raw string and decode further afterward.
2. Validate **scalar types**. Do not coerce objects, arrays, or null into class names.
3. Define length policies and permitted enums/aliases.
4. Compare **exact keys** under documented case-sensitive or case-insensitive rules, consistent across layers.
5. Never automatically prepend/append package prefixes/suffixes from input to build FQCNs.
6. Never fall back to class names, bean names, or dynamic imports if alias lookup fails.
7. When legacy aliases exist, document explicit mappings and deprecation timelines rather than using fuzzy matching.

For example, an API supporting only `"pdf"` and `"csv"` may choose **exact, case-sensitive comparison**:

~~~json
{
  "format": "pdf"
}
~~~

`"PDF"` or `" Pdf "` can be rejected per contract. If the product wants to accept differing whitespace/casing, normalize in a controlled manner **before allowlist lookup** and create only official aliases—never normalize into a new class path. Avoid applying differing Unicode normalization rules across multiple layers such that an inspected key changes meaning when used.

### Special strings that must not become class selectors

In Java, runtime representations of array types, nested/inner classes, primitive types, and descriptors follow different rules from ordinary class names. There is no need to try listing/blacklisting all such forms if the API accepts only explicitly mapped business aliases. Even a comprehensive FQCN regex cannot replace an allowlist.

## 17. Class names are not the only code source

An application may feed class names into **another interpretation system**, such as:

- Expression Languages capable of referencing types, methods, or properties.
- Bean definition configurations and dependency injection expressions.
- YAML/XML deserialization with type tags or polymorphic type identifiers.
- Template engines permitting class/helper resolution.
- Plugin manifests specifying entrypoints by module/class path.
- DSLs for automation, workflows, or scheduled jobs.

In such cases, **the vulnerability does not always lie in a directly visible `Class.forName` call**. A library or framework may perform type resolution internally.

Design-level mistake example:

~~~text
HTTP request contains expressionString
  -> framework expression evaluator
  -> expression is permitted to resolve classes/methods
  -> objects/methods have backend privileges
~~~

The fix is not merely adding a letter-only regex on `expressionString`. Identify the **actual language evaluated by the engine** and restrict its capabilities. If only selecting an action is needed, use an enum/registry. If a controlled DSL is required, parse into an AST with permitted nodes and operations; never allow direct arbitrary class/method invocation.

Likewise, never use a class-name allowlist to justify taking JavaScript/Python source code and calling `eval`: that is **another code injection sink**, requiring elimination or isolation under a dedicated execution model.

## 18. Second-order code selection: class names retrieved from the database

An API might safely store a report-type choice:

~~~json
{
  "scheduleId": "weekly-sales",
  "renderer": "pdf"
}
~~~

Later, a background worker reads the configuration and runs the report. Common mistake:

~~~java
// WRONG: previously stored data is used directly as a class name.
String className = persistedJob.getRendererClass();
Object handler = Class.forName(className)
    .getDeclaredConstructor()
    .newInstance();
~~~

The risk is **second-order injection/unsafe code selection**: the data might once have come from a user, imported file, admin tool, legacy API version, or partner system. Passing through storage once does not turn it into trusted code.

Better design:

~~~java
String format = persistedJob.getFormat();
authz.requireJobPermission(
    persistedJob.getOwnerId(),
    persistedJob.getReportId(),
    "report:export"
);
ReportRenderer renderer = RendererRegistry.resolve(format);
~~~

You must re-check:

1. `format` belongs to the **current** registry, not a value approved years earlier.
2. The user/tenant holds permission to export the report **at job runtime**; permissions may have been revoked.
3. The job does not take classloader paths, plugin URLs, output paths, or executables from raw config.
4. The input document has been scope-checked, not just permission to pick a renderer.
5. There is no fallback to `Class.forName` or `importlib` when a plugin ID no longer exists.

If the system supports jobs approved by an administrator, distinguish **configuration admin rights** from **end-user job-triggering rights**. A job running under a high-privilege service account must still enforce designed policies rather than treating all stored configuration as trusted code.

## 19. Plugin architecture: trust workflow independent of class allowlists

A plugin-based application may need to load new classes without redeploying every feature. In that scenario, class loaders cannot be eliminated, yet **roles can be separated**:

| Stakeholder | Allowed to do | Not allowed to do |
|---|---|---|
| End user | Select a plugin ID enabled for the tenant | Submit arbitrary FQCN/JAR URL/source code |
| Authorized administrator | Approve/enable plugin versions per policy | Automatically grant full OS privileges to plugins |
| Build/release pipeline | Inspect, sign/publish trusted artifacts | Accept artifacts modified after verification |
| Runtime registry | Map plugin ID/version → approved entrypoint | Fall back to arbitrarily named classes |
| Plugin worker | Execute functionality within granted scope | Read unrelated secrets/files/networks |

### Recommended control chain

~~~text
Plugin package
  -> inspect supply chain/components/version
  -> review features and permissions
  -> publish artifact with integrity metadata
  -> server registry records permitted plugin IDs
  -> tenant/admin enables per policy
  -> request selects plugin ID, not class name
  -> runtime checks permissions + resolves approved entrypoint
  -> runs in least-privilege environment
~~~

Measures such as artifact signing, checksums, SBOMs, provenance, dependency pinning, or trusted build environments verify **origin and integrity**, not that a plugin's logic is safe. Evaluate plugin functionality, accessible data, lifecycle, and update/revocation mechanisms.

For genuinely untrusted plugins, **class name allowlists do not create a sandbox**. Consider separate processes with restricted OS/network/filesystem privileges, validated IPC protocols, deadlines, quotas, and auditing. Do not rely on Java `SecurityManager` as a universal sandbox solution on modern JDKs.

## 20. Risks of constructors and dependency injection

Even an allowlisted class can produce side effects on initialization:

- Constructors querying databases or calling external services.
- Static initializers loading config, creating files, registering hooks, opening connections.
- DI containers resolving dependency graphs broader than the handler needs.
- Factories initializing shared singleton state and retaining data from one tenant for reuse by another.
- Plugins spawning threads/background tasks before permission checks.
- Lazy initialization causing code to execute for the first time at unpredictable moments.

A reliable business ordering:

~~~text
parse request
  -> schema validation
  -> action and class alias allowlist
  -> authorize user + resource + capability
  -> resolve approved entry
  -> instantiate with restricted dependencies
  -> execute with validated inputs
  -> check output and resource limits
~~~

If a DI container instantiates singletons before receiving requests, ensure constructors do not use untrusted data or perform operations needing per-request authorization. The rule "authorize before instantiate" applies when instantiation happens on the request path; for eager singletons, design **bootstrap-time side effects** separately.

Never instantiate a non-allowlisted class "to test whether it implements the right interface." A cast failure afterward does not reverse effects that occurred before the cast.

## 21. Validation, authorization, type compatibility, and integrity are distinct

| Layer | Question | Control example |
|---|---|---|
| Schema validation | Does input have the right type and format? | `format` is a string, not an array/object |
| Exact allowlist | Is the key published by the application? | `format ∈ {csv,pdf}` |
| Type compatibility | Does implementation match interface? | `asSubclass(ReportRenderer.class)` |
| Authorization | Is caller allowed the action on the resource? | `report:export` on scope-checked report ID |
| Code provenance | Is bytecode/package from a trusted source? | Controlled artifact/loader/dependencies |
| Resource isolation | How much impact is the code allowed to have? | Low-privilege account, sandbox, quotas |
| Output safety | Where does the result go and how is it interpreted? | HTML encoding, SQL binding, avoiding secret logs |

No single layer replaces all the others. A type-valid class outside permissions is an authorization flaw; an allowed class with a substituted package is a provenance/integrity flaw; a trusted class using raw SQL can still cause another injection.

## 22. Error control, logging, and observability

When an alias is not in the allowlist, **fail closed**: reject with an appropriate API error, without guessing class names or falling back to reflection.

Principle example:

~~~text
format="pdf"           -> registry hit, check permissions, execute
format="unknown"       -> validation error, do not instantiate
format=null            -> validation error, do not instantiate
format={"class":"..."} -> schema error, do not instantiate
~~~

Avoid returning stack traces containing internal class names, JAR paths, packages, assemblies, or config files. Distinguish client errors (`400`/validation) from runtime errors (`500`/server) and permission errors (`403` or policy-appropriate response), without substituting HTTP status codes for actual checks.

**Logging should prioritize:** correlation ID, normalized alias, action, anonymized resource ID if needed, registry/policy name, allowlist hit/miss status, execution duration, and error code. Do not log tokens, personal data, full payloads, or secret details processed by the handler.

If the system sees repeated invalid alias attempts, it may indicate invalid input or capability probing; track error rates reasonably, apply rate limits, and avoid disclosing internal class catalogs to unauthorized callers.

### Bounding execution cost

An allowlisted renderer can still process huge documents, open many files, consume excessive RAM/CPU, or generate oversized output. Limit input size, time, record counts, concurrent jobs, and output volume. If code runs in-process, HTTP-layer timeouts do not necessarily abort internal work; choose cancellation/isolated worker mechanisms matching the workload.

## 23. Class name allowlist test matrix

Test cases should cover **inputs**, **implementation selection**, **permissions**, **code-loading behavior**, and **execution outcomes**. Asserting only that an endpoint returns `200` or `400` is insufficient to catch classes being loaded prior to validation.

| Test case | Data or condition | Expected result |
|---|---|---|
| Valid alias | `format="csv"` | Uses exact `CsvReportRenderer` |
| Another valid alias | `format="pdf"` | Uses exact `PdfReportRenderer` |
| Unknown alias | `format="somethingElse"` | Rejected; no loader/factory invoked |
| Client-supplied FQCN | `format="com.example.SomeClass"` | Not accepted as a public alias |
| Class name in same package | Different FQCN sharing prefix | Not loaded merely due to matching prefix |
| Suffix resembling approved class | `MyPdfRenderer` | Do not use suffix/regex to permit |
| Null and wrong types | `null`, array, object, number | Schema rejects before lookup |
| Different casing | `"PDF"`, `"Pdf"` | Per canonicalization contract, no fuzzy lookup |
| Extra whitespace | `" pdf "` | Per contract, not turned into FQCN |
| Inherited properties | `"constructor"`, `"toString"` | Does not select prototype properties as factories |
| Nested structures | `{"className": "..."}` instead of string | Rejected |
| Same-interface class | Internal class implementing `ReportRenderer` | Not permitted if absent from registry |
| Different-interface class | Type not implementing interface | Not instantiated via reflection |
| Side-effecting constructor class | Test class with counter/observer | Unapproved input triggers no constructor call |
| Loader fallback | Unknown alias | Does not call `Class.forName` or `importlib` as fallback |
| Preview-only permission | User holds only `report:preview` | Export factory never called |
| Cross-tenant ID | Real report belonging to another tenant | Rejected before instantiating/reading data |
| Revoked permission | Previously saved job | Revalidated and rejected on new run |
| Obsolete config | Deprecated/removed plugin alias | Fails closed, does not resolve class from raw string |
| Substituted artifact | Same FQCN but wrong provenance package | Rejected by runtime per policy |
| Different classloader | Loader outside trusted config | Not used to load plugins |
| Sensitive output data | Valid handler with PII in response | Projection/output policy still applied |
| Resource cost | Very large input or many jobs | Quotas/timeouts take effect |
| Concurrent requests | Singleton factory/bean with shared state | No data leakage across users/tenants |

### Order check: fail before instantiating

A strong test should record events in order:

~~~text
parse -> validate alias -> authorize -> instantiate -> execute
~~~

For an invalid alias, the expected event sequence is strictly:

~~~text
parse -> validation failed
~~~

For an unauthorized user with a valid alias:

~~~text
parse -> validation passed -> authorization failed
~~~

There must be **zero** constructor, static factory, plugin load, or external I/O events prior to rejection. Verify via mocks/spies at the boundary between registry and factory; for real plugin loaders, add integration tests proving the system never loads artifacts outside the approved catalog.

## 24. Java unit tests: exact aliases and no fallback

Example with JUnit 5, assuming classes from section 5 are defined and suited to test setup:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RendererRegistryTest {
    @Test
    void csvAliasSelectsCsvRenderer() {
        ReportRenderer renderer = RendererRegistry.resolve("csv");
        assertInstanceOf(CsvReportRenderer.class, renderer);
    }

    @Test
    void pdfAliasSelectsPdfRenderer() {
        ReportRenderer renderer = RendererRegistry.resolve("pdf");
        assertInstanceOf(PdfReportRenderer.class, renderer);
    }

    @Test
    void fqcnCannotChooseArbitraryClass() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(
                "com.example.reports.SomeInternalRenderer"
            )
        );
    }

    @Test
    void prefixDoesNotAuthorizeNewImplementation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve("com.example.reports.DebugRenderer")
        );
    }

    @Test
    void unknownAndNullAliasesAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve("unknown")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(null)
        );
    }

    @Test
    void aliasesAreNotFuzzyMatched() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(" PDF ")
        );
    }
}
~~~

`assertInstanceOf` requires a compatible JUnit version. The tests above prove only that specific values map according to contract; they are **insufficient** to prove all classloader/plugin lifecycles are safe, as the registry uses static class references.

For a reflective loader, inject an **instrumented factory/classloader** and verify that:

- Invalid aliases do not call the loader.
- Valid aliases request only FQCNs from the static map, never raw `request.className`.
- Type compatibility is checked before calling constructors.
- Unauthorized users are denied before any instantiation event.
- Off-policy loaders or artifacts cannot be selected.

Do not use constructors with real harmful effects to prove a bug; use counters, mocks, or side-effect-free test doubles.

## 25. Python unit tests: registry instead of importlib

Example using `unittest` to test the Python registry from section 10. Assumes classes/functions are declared or imported from the application module:

~~~python
import unittest


class FakeAuth:
    def __init__(self, allowed_report):
        self.allowed_report = allowed_report

    def can_export(self, report_id):
        return report_id == self.allowed_report


class ClassAllowlistTests(unittest.TestCase):
    def setUp(self):
        self.auth = FakeAuth("report-42")

    def test_csv_uses_exact_class(self):
        handler = make_handler("csv", self.auth, "report-42")
        self.assertIsInstance(handler, CsvHandler)

    def test_pdf_uses_exact_class(self):
        handler = make_handler("pdf", self.auth, "report-42")
        self.assertIsInstance(handler, PdfHandler)

    def test_arbitrary_class_name_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler(
                "handlers.InternalHandler",
                self.auth,
                "report-42",
            )

    def test_non_string_type_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler({"module": "handlers"}, self.auth, "report-42")

    def test_unknown_alias_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler("internalAdmin", self.auth, "report-42")

    def test_valid_alias_cannot_bypass_report_permission(self):
        with self.assertRaises(PermissionError):
            make_handler("pdf", self.auth, "report-99")

    def test_case_change_is_not_automatic(self):
        with self.assertRaises(ValueError):
            make_handler("PDF", self.auth, "report-42")


if __name__ == "__main__":
    unittest.main()
~~~

This is conditional on test setup; running requires ensuring the functions and classes from section 10 are properly imported. The goal is verifying **exact mapping and authorization**, without executing input-selected code.

### Separate integration tests for deserialization and plugins

If the application uses Jackson/Mongoose equivalents, YAML type tags, or plugin manifests, test on the exact library/version:

1. Payloads with valid `kind` resolve into approved DTOs/handlers.
2. Payloads with FQCNs, unlisted type metadata, unknown fields, or mistyped nested objects are rejected.
3. Polymorphic typing that can auto-instantiate arbitrary classes from untrusted data is disabled.
4. Approved plugin IDs resolve only to controlled packages/versions.
5. A plugin with a matching alias but incorrect artifact provenance is rejected.
6. User/tenant permissions on resources cannot be altered via `role`/`tenantId` fields in JSON.
7. When a plugin is revoked or disabled, new requests and background jobs cannot execute that plugin.

Tests must observe the **actual created objects/classes**, loader/factory event logs, and **resource behavior**. A `400` response after a constructor already ran does not prove absence of side effects.

## 26. Code review checklist

1. Can untrusted data reach `Class.forName`, `ClassLoader.loadClass`, `Type.GetType`, `Activator.CreateInstance`, `importlib`, `getattr`, `new $className`, `dynamic import`, or an equivalent resolver?
2. Is the input a **business alias** or a class/module/assembly path?
3. Are regexes, package prefixes, class suffixes, blacklists, or FQCN concatenation used instead of an exact allowlist?
4. Does the registry have a fixed set of keys/factories, expandable only via review rather than auto-exposing all implementers?
5. Do failed lookups fail closed rather than falling back to reflection/import?
6. Are input types, null, arrays/objects, Unicode characters, and alias normalization handled consistently?
7. Are **action and resource** permissions checked before instantiating or executing?
8. Does the approved class match the expected interface/type and constructor contract?
9. Do static initializers, constructors, bean factories, or module imports have side effects?
10. Do classloaders, module paths, artifacts, and dependencies originate from trusted sources?
11. Are plugins isolated and run with least privilege when trust is low?
12. Can deserializers take FQCN/type metadata from JSON/YAML/XML? Do type discriminators have exact allowlists?
13. Are there expression evaluators or source-code execution paths in another layer?
14. Are there second-order flaws when jobs use stored class names/plugin IDs?
15. Are revoked permissions re-checked at job execution time?
16. Could adding a new class/bean/plugin accidentally auto-expose it via reflection scanning?
17. Do logs/errors expose classpaths, internal packages, stack traces, or secrets?
18. Do unit/integration tests prove **unauthorized classes are never loaded/instantiated** rather than relying solely on HTTP status?

## 27. Case study: multi-tenant document export system

A booking management platform has a document export service. The API accepts:

~~~json
{
  "documentId": "doc-2048",
  "format": "pdf",
  "mode": "full"
}
~~~

The application has implementations:

~~~text
PdfDocumentRenderer
CsvDocumentRenderer
PreviewDocumentRenderer
InternalAuditRenderer
LegacyAdminExporter
~~~

`InternalAuditRenderer` and `LegacyAdminExporter` may share the `DocumentRenderer` interface with public implementations, yet they are **not intended for end users**.

### Design requirements

1. Create a schema accepting only `documentId`, `format`, and `mode`; reject `className`, `module`, `extraArgs`, unknown fields, and non-scalar types.
2. Constrain `format` to `pdf` or `csv`; `mode` to `preview` or `full`. Disallow unsupported combinations per business rules.
3. Build an exact registry with the three approved public renderers; prevent `InternalAuditRenderer` or `LegacyAdminExporter` from appearing via prefix or auto-scanning.
4. Check permissions: caller holds `document:read` to preview, `document:export` for full export; verify `documentId` belongs to the authorized tenant.
5. If using Spring, design the alias map to **statically injected** beans, never calling `getBean(req.body.className)`.
6. If plugins are needed, specify artifact source, classloader, version, integrity, enablement, and plugin ID revocation.
7. Write unit tests with `"pdf"`, `"com.example.InternalAuditRenderer"`, `null`, objects, uppercase, constructor side effects, and unauthorized users.
8. Create integration tests for background jobs when export permissions are revoked after scheduling.
9. Select data fields each renderer is permitted to read; never hand entire documents with secrets/PII to all implementations.
10. Design error messages/observability and limit CPU/RAM/output of the export process.

### Extension question

A legacy config stored `rendererClass = "com.example.reports.PdfDocumentRenderer"`. When migrating to the new system using `format="pdf"`, should `Class.forName(rendererClass)` be kept for backward compatibility?

The proper solution is **migrating legacy data to approved aliases** while verifying configuration provenance, rather than turning arbitrary old FQCNs into class selectors. For unmappable records or missing permissions, jobs must fail closed and report a business error, rather than guessing similar class names.

## 28. Self-check questions

1. Why is a class name not merely string data when entering reflection/class loaders?
2. What is the difference between regex FQCN validation and an exact class name allowlist?
3. Why is `startsWith("com.example.reports.")` insufficient to ensure a class is authorized?
4. Why can `Class.forName(String)` have side effects before an interface cast?
5. What does the `Class.forName(name, false, loader)` overload help with and what does it **not guarantee**?
6. What does `asSubclass(ReportRenderer.class)` prove and what does it not prove?
7. Why is mapping `"pdf" → PdfReportRenderer::new` generally better than accepting raw FQCNs?
8. What issue can Spring `getBean(requestName)` introduce even though beans were created by the container?
9. In JSON polymorphism, why are logical type names and explicit subtype allowlists preferable to arbitrary class-name metadata?
10. At what moment can Python `importlib.import_module` execute code?
11. Why can a valid implementation of an interface still violate user permissions?
12. If a class is allowlisted yet its JAR/package is altered, is it still trustworthy?
13. Does an arbitrary classloader or client-chosen plugin directory render an allowlist meaningless?
14. Can an FQCN stored in the database long ago be passed directly into reflection in a new job?
15. If a plugin has been disabled, how must subsequent requests/jobs handle it?
16. Which unit test proves unlisted aliases **instantiate zero** classes?
17. Is a `400` response sufficient proof that no side effects occurred before validation?
18. If an allowlisted handler calls unsafe shell or SQL internally, has the class-name allowlist prevented that injection?

## Conclusion

**Class name allowlists** keep the decision of **which implementation is loaded and instantiated** on the application side, rather than granting untrusted data the power to select code classes. Designs should favor **business aliases → strongly typed registries/factories**, avoiding passing client class/module names into reflection, dynamic imports, or polymorphic deserialization. When dynamic class loading is mandatory, exact allowlists must still be combined with type checks, action/resource permissions, trusted classloaders and artifacts, constructor side-effect awareness, least privilege, and real-world testing. An approved class can still mishandle input or read unauthorized data; therefore protection must span **code provenance, execution time, and all downstream interpreters**. The ultimate goal is keeping data in the role of data, while **code selection and action execution privileges** always belong to the controlled backend.
