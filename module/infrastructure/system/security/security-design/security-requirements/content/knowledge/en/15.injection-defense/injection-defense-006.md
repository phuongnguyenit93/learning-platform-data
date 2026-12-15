# Template injection

## 1. When data becomes instructions for a template engine

Template injection occurs when externally modifiable data is placed into the role of template syntax or expressions, causing the engine to interpret that data as instructions rather than keeping it as data.

A rendering system typically combines three components:

```text
Application-selected template source
    + Model containing data
    + Engine configuration and capabilities
    -> Render output
```

The boundary to protect lies between the template source and the model. For instance, a user's display name can be a value in the model. If the application concatenates that name into the source before compiling, the user gets a chance to influence the language the engine parses.

In security requirements design, the question is not just “does the input contain special characters?” You must determine who creates source, who selects templates, what data the engine can access, whether multi-pass rendering occurs, and what privileges the rendering environment actually holds.

A foundational requirement can be written as follows:

> Request data, profile content, and partner data must only be passed into the model of approved templates. They must not be used to construct or compile template sources, expression names, macros, or an additional rendering pass.

This requirement must be verified across every rendering path, including emails, reports, preview pages, background jobs, and integrations using template engines.

## 2. Distinguishing related risk types

### 2.1. Server-side template injection

Server-side template injection, commonly known as SSTI, occurs when templates or expressions are interpreted on the server side. Consequences depend on the engine, configuration, objects placed in the model, and process privileges.

Consequences can include altering render outputs, reading out-of-scope data, invoking unintended functionality, or exhausting resources. Some environments can lead to executing more dangerous actions, yet one should not claim every SSTI flaw automatically carries the same impact level.

Requirements must link the injection path to real assets: customer data, service credentials, configuration files, network capabilities, or business tasks reachable by the rendering environment.

### 2.2. Client-side template injection and XSS

If a client-side framework compiles user-controlled content as a template, the risk can lie in browser-side processing. This is a different boundary from a server-running engine.

Cross-site scripting involves the browser interpreting data as unintended executable content. Template injection and XSS can relate within a single flow, but they are not the same security property.

| Situation | Primary security question | Control to specify |
| --- | --- | --- |
| Data becomes server engine source | Who controls the language the server interprets? | Separate source and model, restrict engine capabilities |
| Data becomes client engine source | Does the browser compile data as a template? | Compile only controlled sources, use proper binding mechanisms |
| Data output into HTML | In which context does the browser interpret data? | Context-appropriate output encoding or sanitization |
| User selects an existing template | Is that user authorized to use that specific template? | ID mapping and checks for permission, scope, version |

HTML escaping does not prove SSTI is prevented. If the engine interprets source before producing HTML, escaping the result afterward does not stop the engine from performing actions in the earlier step. Conversely, properly separating source and model does not prove HTML output is encoded for the right context.

## 3. Data paths that easily turn into template source

### 3.1. String concatenation prior to compiling

The following pseudocode shows an unprotected boundary:

```text
source = "Hello " + request.displayName
compiled = engine.compile(source)
output = compiled.render(model)
```

The issue is that `displayName` was placed into source. It is not solved merely by renaming the variable to `safeName` or running character deletions without a contract with the engine.

The architectural pattern to aim for is:

```text
compiled = approvedCatalog.get(WELCOME_TEMPLATE)
output = compiled.render({ displayName: request.displayName })
```

In the second pattern, the catalog and rendering implementation must genuinely ensure source stays controlled. If `render()` silently concatenates the model into source and recompiles, the API shape creates no real guarantee.

### 3.2. Second-pass rendering

A flow can render a fixed template properly on the first pass, then take the result as source for the next pass. User data that entered the first pass output can become syntax on the subsequent pass.

```mermaid
flowchart LR
    A[Approved template] --> C[First-pass render]
    B[Model with untrusted data] --> C
    C --> D[Output contains inserted data]
    D --> E[Recompile output]
    E --> F[Data may be interpreted as syntax]
```

Requirements must examine the entire transformation chain, not just a single render call. Steps like “additional variable substitution,” “processing remaining expressions,” or “final layout rendering” must all be reviewed against the source–data boundary.

### 3.3. Data stored in the database

A description field, email draft, or CMS content can be stored first and later used as source in a downstream job. Having stored the data does not change its trust origin.

This is an example of injection risk through stored data: impact does not necessarily occur at the endpoint receiving the data. It can surface when a staff member opens a preview, when a scheduler sends emails, or when another service reads that content.

If the product allows only text data, the database must not become a pathway feeding arbitrary source to the engine. If the product intentionally lets authors write templates, that must be a capability with its own authorization model and isolation level.

### 3.4. Choosing templates or expressions via arbitrary strings

A request might not contain source directly yet still control template names, loader paths, includes, layouts, or expression names. That can expand the set of templates or resources a caller can access.

Requirements should map business IDs to permitted templates. Do not use request-sent filenames or URLs as template locations unless the feature requires it and has corresponding controls.

Even a well-formed template ID requires authorization checks. A tenant A user must not render tenant B's private template simply by guessing the ID.

## 4. Threat model for a rendering flow

Before writing requirements, identify at least the following elements:

1. Source authoring origins: repository, configuration, CMS, partners, or users.
2. Principals who can select sources, edit sources, or publish new versions.
3. Provenance of every model value and whether it can mutate after storage.
4. Where the engine compiles and renders, including previews and background jobs.
5. Objects, global variables, extension functions, and resources visible to the engine.
6. Which files, networks, or namespaces the loader can access.
7. Process privileges, outbound network capabilities, and credentials in the environment.
8. Sinks receiving the output: HTML, email, PDF, plain text, files, or another engine.

A repository-controlled template and a customer-authored template do not share the same trust level. Do not use the same full-capability engine configuration for both solely because they share a file extension.

Threats also do not come only from anonymous users. Content-editing accounts, integration partners, or a service with write rights to a template table can still produce bad sources or exceed their granted scope.

## 5. Translating risks into security requirements

### 5.1. Template sources and template selection

```text
SEC-TPL-01: Notification flow compiles sources only from an application-managed catalog.
SEC-TPL-02: Requests select only business keys from the published template set.
SEC-TPL-03: Request, profile, or partner data is never used as source or expressions.
SEC-TPL-04: Do not recompile render outputs or data taken from the model.
SEC-TPL-05: Every template selection is checked for scope, permissions, and version where applicable.
```

A catalog is not merely a filename map. It must have a managed data source, clear ownership, and proper loading mechanics. If another endpoint can overwrite resources compiled by the catalog, the trust boundary is still broken.

For multi-tenant catalogs, define full keys for lookup and caching. Caching solely by a template name when content depends on tenant can mix up sources or data across tenants.

### 5.2. Model and engine capabilities

```text
SEC-TPL-06: Model contains only minimal data needed for the notification.
SEC-TPL-07: Do not place services, repositories, request contexts, or privileged objects in the model.
SEC-TPL-08: Extension functions and member access are restricted per policy.
SEC-TPL-09: Loader accesses only resources permitted for that template type.
SEC-TPL-10: Render errors do not return stack traces, configs, or secrets to callers.
```

Putting an entity or a large object graph into the model can expand visible data and trigger behavior from getters, lazy loading, or methods the engine permits calling. A narrow view model shrinks this surface.

A String-only model is still insufficient if the engine itself supplies global variables, helpers, or runtime access capabilities. Actual configuration must be inspected, rather than inferring engine privileges solely from the passed-in map.

### 5.3. Resource limits and outputs

```text
SEC-TPL-11: Rendering flow enforces limits on model, source, output size, and execution cost.
SEC-TPL-12: Engine holds no resource privileges exceeding the rendering flow's needs.
SEC-TPL-13: Output is handled safely for the receiving context, independent of source protection.
SEC-TPL-14: Failed render jobs must not be reported as successfully sent notifications.
```

Specific thresholds must be chosen per business needs and load testing. A loop or expansion operation can produce huge output even from a small model. Limiting input size alone is insufficient to protect rendering resources.

If an engine capability cannot be reliably stopped within the same thread, setting a timeout on a Future does not prove the work halted. Architecture may require different isolation levels and resource-limiting mechanisms depending on whether untrusted source is accepted.

## 6. Java illustration: facade selecting only approved templates

The example below shows an API boundary for a notification-sending flow. It does not depend on a specific template library and is not a complete engine.

Sources are mapped via a code-managed enum. Callers of the facade supply only display data; there are no arbitrary source, expression, or template path parameters.

```java
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class NotificationTemplates {
    private static final Pattern ORDER_REFERENCE =
            Pattern.compile("[A-Z0-9-]{3,32}");

    private final ApprovedRenderer renderer;

    public NotificationTemplates(ApprovedRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    public String welcome(String displayName) {
        String name = requireDisplayName(displayName);
        return renderer.render(
                TemplateId.WELCOME,
                Map.of("displayName", name));
    }

    public String orderReady(String displayName, String orderReference) {
        String name = requireDisplayName(displayName);
        if (orderReference == null
                || orderReference.length() < 3
                || orderReference.length() > 32
                || !ORDER_REFERENCE.matcher(orderReference).matches()) {
            throw new IllegalArgumentException("INVALID_ORDER_REFERENCE");
        }

        return renderer.render(
                TemplateId.ORDER_READY,
                Map.of(
                        "displayName", name,
                        "orderReference", orderReference));
    }

    private static String requireDisplayName(String value) {
        if (value == null || value.isBlank() || value.length() > 256) {
            throw new IllegalArgumentException("INVALID_DISPLAY_NAME");
        }
        return value;
    }

    public enum TemplateId {
        WELCOME("mail/welcome.html"),
        ORDER_READY("mail/order-ready.html");

        private final String resource;

        TemplateId(String resource) {
            this.resource = resource;
        }

        public String resource() {
            return resource;
        }
    }

    public interface ApprovedRenderer {
        String render(TemplateId template, Map<String, String> model);
    }
}
```

The contract for the `ApprovedRenderer` implementation must be stated separately:

- Load source from a controllable catalog, by `TemplateId` and fixed resource.
- Do not concatenate model values into source and do not compile the model into expressions.
- Do not recompile render results.
- Restrict loaders, global variables, and extensions per policy.
- Use output handling appropriate to the template's HTML context.
- Enforce resource limits and published error handling.

An enum and interface establish a narrow API, but do not automatically enforce all these requirements. A flawed implementation can still turn the model into source. Evidence must cover the implementation and integration tests with the real engine.

The `displayName.length() <= 256` limit in the example is a Java UTF-16 code unit limit, not a complete person-name policy. Other Unicode and business length conditions must be specified at the appropriate data boundary.

If `displayName` contains text resembling template syntax, such as `{{ 7 * 7 }}`, the facade need not turn it into an expression or try to guess intent. It remains model data. Output must keep it in the role of data, with context-appropriate output encoding.

## 7. Why character filtering or HTML escaping is not enough

### 7.1. Template languages have more than one pair of delimiters

An engine can have expressions, directives, macros, includes, and custom extensions. A blocklist of certain brackets or keywords does not define the full set of template programs the parser can interpret.

A specification saying “strip dangerous delimiters then compile content” still puts untrusted content into the source slot. It can also corrupt valid data or miss other engine syntax.

For a field genuinely needing a narrow character domain, a field allowlist remains useful. Yet the goal is protecting the field's business contract, not using it as substitute evidence for separating source and model across all render flows.

### 7.2. HTML escaping protects a different interpretation layer

The template engine runs before the browser receives HTML. If source already contains expressions executed by the engine, escaping HTML post-render does not reverse server-side impact.

Conversely, a properly passed model can still be output into HTML in the wrong context. Data in text nodes, attributes, URLs, or script regions carries different requirements. Approved templates must also be designed to output data in the right context and avoid unsuitable positions for untrusted content.

For features allowing users to author rich text, distinguish permitted HTML content from server template engine source. An HTML sanitization policy does not implicitly grant server template authoring rights.

### 7.3. Sandboxing is a limited control

An engine sandbox can restrict certain operations, but protection depends on features, configurations, extensions, and actual version. Do not treat a “sandbox enabled” label as proof that arbitrary source has become harmless.

Even when privileged functions are blocked, source can still consume CPU, memory, or generate excessive output. Granting template authoring rights must be designed against the overall risk model and verified on the deployed engine.

## 8. When the product intentionally lets users author templates

Some products need customers to create email or report templates. This is a different functional requirement from merely entering model data. Do not place it in the same privileged flow as application-published templates.

### 8.1. Choosing the language and needed capabilities

First determine what users actually need: substituting predefined variables, simple conditionals, iterating over bounded lists, or a language capable of broad function calls.

If only finite placeholders are needed, a mechanism with bounded semantics that does not support arbitrary expression evaluation may be more appropriate. Still, the implementation needs a clear parser contract and output handling; do not build an ad-hoc processor with an implicit language without evaluating it.

If a stronger language is needed, specify permitted features, visible objects, and resource limits. Template creation capability does not equate to access to all data or services held by the application process.

### 8.2. Separating data scope and execution privileges

A rendering environment for customer-authored templates needs a model selected per specific tenant and permissions. Do not put credentials, request objects, services, or repositories in the model letting authors decide what to read.

If process-level isolation or a separate environment is applied, restrict file, network, credential, and resource permissions per design. Isolation does not replace validating source and data, though it can limit the blast radius of undesired behavior.

A global variable or helper added for convenience can expand privileges of every template in that environment. Extension changes must be treated as security surface changes, not merely presentation utilities.

### 8.3. Previews must apply the same protection level

Preview is not a lower-risk path merely because emails aren't sent or content isn't published yet. It can still compile and execute source on the server, read the model, and consume resources.

Requirements for preview should define viewer identity, permitted templates and versions, permitted sample or real data, isolation level, and execution limits. Do not use a broad privileged account to preview data across all tenants.

### 8.4. Template lifecycle

A user-authored template may have draft, approved, active, and revoked states. Manage who can transition states, which version gets rendered, and how to roll back when a version causes failures.

Approval is not only checking that content looks nice or has proper spelling. If source can drive the engine, the workflow must evaluate used features, accessed data, and execution cost against the contract.

Caches must tie to appropriate identity and versions. Invalidation or template replacement needs clear behavior so rendering workers do not keep using a revoked version beyond the permitted window.

## 9. Loaders, includes, caches, and rendering environments

### 9.1. Loaders are part of the security boundary

Template source can reference other resources via includes, layouts, or similar mechanisms. Controlling only the root template is insufficient if auxiliary resources can be chosen or modified from out-of-scope sources.

Requirements must specify allowed namespaces, resource resolution, path handling, and read permissions. For flows using only application templates, restrict to a closed catalog and disable arbitrary URLs or paths from requests.

### 9.2. Compile caches do not alter trust levels

A compiled and cached template retains the same trust provenance as the original source. Caching does not turn untrusted source into approved source.

Cache keys must include factors altering source or compile policy, such as tenant, template identity, and version per actual architecture. Configuration changes affecting engine capabilities must also be handled when managing compiled template lifecycles.

### 9.3. Process privileges and visible data

An engine without services directly placed in the model can still be affected by available configurations or extensions. Inventory actual capabilities, not just DTO fields.

Least privilege on the rendering environment limits fallout when a control fails. This is especially needed when the system intentionally accepts source authored by another principal. Do not grant read access to the entire filesystem or arbitrary network egress simply because the renderer resides inside the same application.

## 10. Designing testing evidence

This section describes evidence needed for requirements, not an executed QA round or project test-suite run.

### 10.1. Testing the source and model boundary

Select sentinel strings suited to the deployed engine's language, with benign effects like arithmetic expressions or dummy placeholders. Pass them through data fields and verify they do not become evaluated syntax.

For example, if the display name is `{{ 7 * 7 }}`, expected output is the corresponding text in the data slot, encoded for the context. It must not turn into a computed result due to the name being recompiled.

One sentinel having no effect does not prove the engine is safe against all syntax. It tests only that specific path and case. Stronger evidence combines testing with identifying compiled sources, models, and actual engine configurations.

| Situation | Expected outcome |
| --- | --- |
| Data field contains expression-like string | Kept in data role; no expression evaluated from field |
| Stored data reused in a job | Still enters model, never becomes source by residing in DB |
| Render output contains template-like syntax | Not fed into a subsequent compile pass |
| Request sends template ID outside published set | Rejected before loader resolves arbitrary resources |
| User selects another tenant's template | Does not render out-of-scope source or data |
| Preview receives unauthorized source | Not executed using app template's privileged environment |

### 10.2. Testing engine capabilities

Verify prohibited capabilities under actual configuration: accessing objects outside the model, calling out-of-scope helpers, or resolving resources outside permitted namespaces. Tests must run in a controlled environment using dummy resources without relying on real sensitive data.

Testing a facade with a mock renderer proves only that the facade calls an API. It does not prove the implementation avoids compiling data or that the engine lacks unintended capabilities. Integration tests with the exact deployed configuration are required.

### 10.3. Resource and error testing

Test large models, templates with heavy structures within permitted features, over-cap outputs, and behavior when processing budgets expire. These cases must have deterministic stopping points and defined outcomes, not just an alert after resources are exhausted.

Verify compile or render failures do not return stack traces, internal paths, sensitive sources, or credentials to callers. For notification flows, render failures must not record a sent-successfully status or dispatch unverified content.

### 10.4. Output testing separate from template injection

For HTML outputs, include cases demonstrating data is output safely per context. When verifying a string kept as data, output bytes may differ from input bytes due to HTML encoding; compare the right property rather than demanding the raw string at all costs.

If output passes through a PDF renderer or another converter, inspect behaviors that tool can perform, such as fetching referenced resources, within permitted functional scope. Safety at the template engine does not prove downstream tools share the same limits.

## 11. Observability and change management

Render events should include template identity, version, outcome, error code, and correlation ID where appropriate. Do not log full models, customer-authored sources, or recipient data by default.

The following changes require security re-evaluation: enabling extensions, adding globals, changing object wrappers, changing loaders, allowing new includes, adding previews, enabling second-pass rendering, or permitting new data sources as templates.

Monitoring latency, output size, error rates, and resource-heavy templates helps spot both functional bugs and abuse. However, a template rendering successfully is not evidence of proper source trust level or restricted engine privileges.

If a template version or configuration is revoked, mechanisms are needed to halt usage and re-read status appropriately for the architecture. For queued jobs, specify whether they use the pinned version or re-check permitted versions at runtime.

## 12. Specifications needing clearer phrasing

| Vague phrasing | Verifiable specification |
| --- | --- |
| “Escape all input to prevent template injection” | Untrusted data enters only the model; never compiled as source or expression |
| “Templates live in the database so they're trusted” | Define creation, edit, approval rights, data provenance, and compile paths |
| “Sandboxing is enough” | List permitted capabilities, isolation level, environment rights, and resource limits |
| “Preview has no side effects” | Preview obeys the same source, model, scope, and execution policies |
| “Allow template name input as long as format is valid” | Map permitted keys and check permissions on the specific template |
| “Autoescape prevents all injection” | Separate template-interpretation defense evidence from output-safety evidence |
| “Rendered once so output is safe to render again” | Prohibit or explicitly design each compile step; never turn data-bearing output into source |

A sound template injection defense requirement protects the boundary between instructions and data throughout the rendering flow. It specifies which sources may become templates, what the engine may do, and what evidence shows user data remains data across previews, background jobs, and final outputs.
