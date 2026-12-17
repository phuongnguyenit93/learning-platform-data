# Server-side template injection

Applications often use templates to render HTML pages, emails, PDF documents, or personalized notifications. Normally, the **template is structure controlled by the application**, while usernames, order titles, and API-supplied content are purely **data**. Risk arises when developers concatenate untrusted data into the **template source prior to compilation or evaluation**. Symbols meant to display as plain text can then be interpreted as expressions by the template engine.

That is **Server-Side Template Injection (SSTI)**—a vulnerability class covered under **Input Validation Testing** in the **DEVSECOPS_SAST_DAST** module. This lesson shows how to find, verify, and remediate SSTI by combining **SAST static analysis (Semgrep, CodeQL)** with **DAST dynamic testing (OWASP ZAP)** in authorized environments. The emphasis is on **trust boundaries** and **technical evidence**, not attempting out-of-scope system exploitation.

> **Core principle:** User data **must never become template source code compiled by the server**. HTML escaping or string filtering cannot replace separating trusted templates from untrusted data.

## Learning objectives

After this lesson, you can:

1. Describe SSTI, the conditions required for it to occur, and how it differs from XSS, malformed template syntax, and other injection types.
2. Identify **sources**, **data paths**, **template compilation/evaluation sinks**, and **trust boundaries** in code.
3. Recognize common template integration patterns across Python/Jinja2/Flask, Java/Spring/Thymeleaf/FreeMarker, PHP/Twig, and JavaScript/Nunjucks without assuming they behave identically.
4. Build a harmless SSTI lab with controlled "vulnerable" and "fixed" comparisons, and interpret results accurately.
5. Use DAST to test **harmless expressions**, distinguishing server-side evaluation from plain text reflection or client-side evaluation.
6. Write heuristic Semgrep rules and use CodeQL/code-flow analysis to trace paths from untrusted input to template compilation points.
7. Propose high-confidence remediations, add regression tests, and integrate checks into CI/CD.
8. Assess risk, document false positives/inconclusive outcomes, and protect test data and sessions during testing.

## 1. What is SSTI and why does it relate to input handling?

**SSTI** happens when data controlled by a lower-trust actor is **inserted into server-side template code/syntax**, causing the template engine to parse or execute expressions beyond the application's intent.

A very simple structural example:

```text
Intended behavior:
  Trusted template: "Hello {{ name }}"
  Untrusted data: name = "Alice"
  Output: "Hello Alice"

Risky design:
  Concatenate data into template source before compiling
  → engine sees the user string as part of template source
  → {{ ... }} inside input can be evaluated
```

Inputs that may be involved:
- Query parameters, form fields, JSON bodies, or HTTP headers.
- Display names, addresses, organization names, product names, report contents.
- Email/notification templates saved in a database by users or tenant admins.
- CMS content, templates synced from external repos, uploaded files.
- Data passing through queues/workers before reaching an email or PDF renderer.

**Data containing curly braces is not automatically SSTI.** There must be a data path reaching a point where a **template engine genuinely parses it as syntax**.

### 1.1. Why can impact extend beyond an HTML page?

A server-side template engine can receive a **context** holding variables, helpers, objects, or APIs used for rendering. Depending on the engine, configuration, and process privileges, evaluating untrusted expressions can cause:
- Incorrect rendered output altering reports or emails.
- Disclosure of variables/objects exposed in the template context.
- Unauthorized access to data readable by the rendering process.
- Application-level or deeper side effects **if** the expression language and environment permit them.
- Service disruption when expressions or rendering consume excessive resources.

**Do not conclude every SSTI leads to OS command execution.** Actual impact depends on engine capabilities, exposed variables/functions, sandboxing, OS privileges, network access, and deployment architecture.

### 1.2. Classification label

SSTI is commonly tagged **CWE-1336 — Improper Neutralization of Special Elements Used in a Template Engine**. With additional evidence of specific mechanics, related CWEs for code injection or data exposure may also apply. **CWE is a weakness category**, not a CVE, CVSS score, or proof of severity.

## 2. Boundary between template source and data

Compare two ways of generating the same greeting.

```mermaid
flowchart LR
    U["Value from HTTP request"] --> A["Application"]
    A --> B{"Where is the value used?"}
    B -- "Data variable" --> C["Fixed server-controlled template"]
    C --> D["Render value as data"]
    B -- "Concatenated into template source" --> E["Compile template containing input"]
    E --> F["Engine may interpret user-supplied syntax"]
    F --> G["SSTI if trust boundary crossed"]
```

| Design | Who controls template source? | How is user input used? | Notes |
| --- | --- | --- | --- |
| Fixed template file + data model | Application/developer | A value inside context | Preferred design pattern |
| Fixed template string + variables passed to `render` | Application | Variable value | Can be safe from SSTI if data is never recompiled |
| Template string concatenated from input then compiled | User influences template structure | Part of source | Strong SSTI indicator |
| DB-stored template editable by tenant admin | Actor with template-edit rights | Entire/partial template | Must evaluate trust boundary of "edit template" privilege |
| Select template by ID from allowlist | Application picks from fixed list | Selection ID | Generally safer than arbitrary template text |
| User picks arbitrary template file path | User controls filename/path | Filename or location | May be **template path/file inclusion**; analyze separately |

**Review question:** "Is the input used as a *variable value* or does it become *source parsed by the template engine*?" That question matters far more than merely spotting a `render` function name.

## 3. Distinguishing SSTI from XSS and adjacent flaws

| Concept | Processing engine/component | Boundary crossed | Observed symptom |
| --- | --- | --- | --- |
| **SSTI** | **Server-side** template engine | Untrusted data becomes template syntax | Expressions in input are evaluated by server before response is sent |
| **XSS** | **Client-side** browser/DOM | Untrusted data becomes active HTML/JavaScript | Content renders as unsafe HTML/script |
| **Client-side template injection** | Template engine running in browser | Data becomes client template syntax | Expressions evaluated by browser framework |
| **SQL injection** | Database SQL parser | Data becomes SQL syntax | Query conditions change |
| **OS command injection** | Shell/command interpreter | Data becomes command syntax | OS operations affected |
| **Template path injection** | Template loader/file resolver | Input affects selected template/file | App loads template outside allowlist |
| **Plain reflection** | HTTP response | No interpreter boundary necessarily crossed | Response echoes literal `{{ ... }}` |

An application can have **both SSTI and XSS on the same flow**, yet their fixes differ. Context-appropriate output escaping helps defend against XSS; **it does not guarantee template source is not compiled with user-supplied expressions**.

### 3.1. Do not confuse browser evaluation with server evaluation

If a request returns literal `{{ 7 * 7 }}` and a client-side JavaScript framework turns it into a number, that is **not proof of SSTI**. Check:
- What does the **raw response** returned by the server contain?
- Was the expression evaluated before browser JavaScript executed?
- Does the data pass through a server template engine or the client DOM?
- Does an intermediate proxy/cache/renderer transform the response?

DAST or browser tests observe multiple layers; reports must specify which layer produced the result.

## 4. Template engines and syntax indicators

One probe expression cannot be used across every ecosystem.

| Technology | Common engine/render style | Syntax examples | What to verify |
| --- | --- | --- | --- |
| **Python** | Jinja2 (Flask or direct usage) | `{{ variable }}`, `{% ... %}` | Are `from_string`/`render_template_string` called with untrusted template text? |
| **Python** | Django Templates | `{{ variable }}`, template tags | Restricted expression language unlike Jinja2; do not blindly apply Jinja arithmetic probes |
| **PHP** | Twig | `{{ expression }}` | Context, sandbox, and where templates originate |
| **Java/Kotlin** | FreeMarker | `${variable}`, directives | Source of `Template`/`StringReader`, object wrapper, config, and context |
| **Java/Spring** | Thymeleaf | `th:text="${name}"` in server markup | Template files/resolvers, dynamically built or evaluated expressions |
| **Java** | Velocity | Commonly `$name` references and directives | Origin of template content and exposed introspection capabilities |
| **JavaScript/Node** | Nunjucks | `{{ expression }}` | Is `renderString` invoked on untrusted input? |
| **JavaScript/Node** | EJS/Handlebars and others | Engine-specific syntax | Never assume all engines share expression capabilities and APIs |

Some template engines intentionally restrict syntax, run sandboxed, or use different expression languages. **Never conclude "did not return 49" means safe** if the engine does not evaluate multiplication with that syntax. Conversely, a valid template containing `{{...}}` does not prove a bug; it may be developer-authored template syntax.

### 4.1. A technology name alone does not create a vulnerability

Consider a static Thymeleaf template containing `th:text="${displayName}"`, where the controller passes `displayName` from the request into the model. That is **not automatically SSTI**: request data is only a variable value, never becoming an expression string compiled by the engine. Only paths involving **concatenation, preprocessing, or dynamic evaluation** warrant suspicion.

## 5. Python/Jinja2 lab: minimal controlled comparison

We will use **Python 3 + Jinja2** to demonstrate the boundary between template source and data. Code runs strictly locally without network, database, or credentials. The sample expression uses harmless arithmetic and **does not attempt to read files, environment variables, or run commands**.

Assume Jinja2 is installed in an isolated lab environment; if not, install it via your test project's dependency manager. **This lesson provides illustrative code and does not execute code itself.**

### 5.1. Wrong function: compiling user-supplied content

```python
# lab_ssti.py -- demonstration in an isolated learning environment
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

def greet_unsafe(display_name: str) -> str:
    # BUG: display_name enters template SOURCE before compilation.
    template_source = "Xin chào " + display_name
    return env.from_string(template_source).render()
```

Here, `env.from_string(template_source)` is the **template compilation sink**. Data from `display_name` directly alters template structure.

Example inputs:
- Normal value: `Alice`.
- Harmless test probe: `{{ 7 * 7 }}`.

In the Jinja2 lab, the second string evaluates to `49` when input is compiled as a template. **Do not jump from this observation to claiming arbitrary code execution in every case.**

### 5.2. Right function: fixed template, input passed via data context

```python
def greet_safe(display_name: str) -> str:
    # Fixed template SOURCE controlled by the developer.
    trusted_template = env.from_string("Xin chào {{ display_name }}")

    # display_name is a VALUE, not new source to compile.
    return trusted_template.render(display_name=display_name)
```

When `display_name = "{{ 7 * 7 }}"`, the safe function **renders the literal value** (subject to appropriate context output escaping), rather than evaluating the multiplication. This is the core remediation mechanism.

### 5.3. Complete comparative test suite

Put both functions above together with the following tests in `lab_ssti.py`:

```python
import unittest

class SSTIIsolationTests(unittest.TestCase):
    def test_normal_input_still_works(self):
        self.assertEqual(greet_safe("Alice"), "Xin chào Alice")

    def test_unsafe_variant_interprets_template_expression(self):
        # Demo PROVING the buggy behavior of the unsafe variant.
        probe = "{{ 7 * 7 }}"
        self.assertEqual(greet_unsafe(probe), "Xin chào 49")

    def test_safe_variant_keeps_expression_as_data(self):
        # Regression: user content must not become template syntax.
        probe = "{{ 7 * 7 }}"
        self.assertEqual(greet_safe(probe), "Xin chào {{ 7 * 7 }}")

    def test_safe_variant_escapes_html_for_html_context(self):
        # Autoescape is an XSS defense for context, DISTINCT from SSTI.
        value = "<em>Alice</em>"
        actual = greet_safe(value)
        self.assertIn("&lt;em&gt;Alice&lt;/em&gt;", actual)

    def test_safe_variant_accepts_literal_braces(self):
        text = "Tên hiển thị: {{ không phải cú pháp }}"
        self.assertEqual(greet_safe(text), "Xin chào " + text)


if __name__ == "__main__":
    unittest.main()
```

When practicing in the lab after assembling the full file:

```bash
python -m unittest -v lab_ssti
```

**Expected behavior per the illustrative model:** tests pass if the Jinja2 version and environment creation match. Do not treat this as verification across all versions or template engines.

### 5.4. Interpreting PASS for both test types

| Test | Result when passing | Meaning |
| --- | --- | --- |
| `unsafe_variant_interprets_template_expression` | Engine evaluates harmless probe | **Bug demonstration**: reproduction condition exists |
| `safe_variant_keeps_expression_as_data` | Probe remains a data string | **Beneficial regression** for fixed-template design |
| `normal_input_still_works` | Normal names render properly | Fix does not break valid functionality |
| `escapes_html_for_html_context` | Special HTML is escaped | Verifies one **XSS** requirement, does not prove all contexts safe |
| `accepts_literal_braces` | Braces render literally | Reduces risk of recurring input-compilation defects |

**Crucial note:** A demo test can **pass precisely when code is vulnerable**. CI gates protecting production code must enforce the **security invariants of the fix**, never turning "demo proved the bug" into a release gate pass condition.

## 6. Flask: distinguishing two ways to call render

Flask provides `render_template_string` to render from a template string. This function is **not inherently wrong** if the template source is trusted, yet becomes suspect when the source originates from untrusted input.

### 6.1. Risky usage

```python
# Flask pseudocode intentionally illustrating a risky path.
from flask import request, render_template_string

@app.get("/greeting")
def greeting_bad():
    name = request.args.get("name", "")
    template_source = "Xin chào " + name
    return render_template_string(template_source)
```

Source → sink path:
- **Source:** `request.args.get("name")`.
- **Propagation:** concatenated into `template_source`.
- **Sink:** `render_template_string(template_source)`.
- **Condition:** input actually reaches the route and the engine compiles the concatenated string.

### 6.2. Safer usage

```python
@app.get("/greeting")
def greeting_good():
    name = request.args.get("name", "")
    return render_template_string(
        "Xin chào {{ name }}",
        name=name,
    )
```

Here the template source is developer-controlled; `name` is a context value.

Even better in larger projects is managing **trusted template files**:

```python
from flask import render_template

@app.get("/profile")
def profile():
    name = request.args.get("name", "")
    return render_template("profile.html", display_name=name)
```

With an application-owned `profile.html` containing:

```html
<p>Xin chào {{ display_name }}</p>
```

Fixed template files simplify review and version control. **Never casually add `|safe` or disable autoescape** just to preserve HTML in user input; that introduces a separate output-encoding/XSS concern.

## 7. Java/Spring: Thymeleaf and FreeMarker

### 7.1. Thymeleaf: model variables do not equal template expression injection

Example Spring MVC controller:

```java
@Controller
class ProfileController {

    @GetMapping("/profile")
    String profile(@RequestParam String displayName, Model model) {
        model.addAttribute("displayName", displayName);
        return "profile"; // Fixed application template name.
    }
}
```

Trusted template content:

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <p th:text="${displayName}">Default</p>
</body>
</html>
```

`th:text` reads the model value and renders according to Thymeleaf semantics; there is no evidence input is **re-parsed as a template expression**. Continue assessing **XSS/output encoding**, but do not label this SSTI merely upon seeing `${displayName}`.

Paths that **do require close inspection** include:
- The application constructs an expression/fragment string from input and asks the engine to parse it.
- Template source is loaded from a database or source editable by low-privilege users.
- Code uses dynamic expressions/preprocessing where input affects **syntax evaluated by the engine**.
- A template resolver lets users pick files/paths outside a trusted list.

**Never assume** a `${...}` string in Java will be executed by Thymeleaf. Verify the evaluator API, template resolver, and how expressions are invoked in the exact app version.

### 7.2. FreeMarker: difference between trusted templates and user-supplied source

A design using fixed template files might call `Configuration.getTemplate("receipt.ftl")` and pass a model to `process`. The template name must come from an **allowlist or trusted app logic**.

Risky path to review, shown structurally:

```java
// Code-review illustration only; not a complete runnable example.
String suppliedTemplateText = requestBody.getTemplateText();

// Do not compile template content controlled by low-privilege users.
Template template = new Template(
    "runtime-template",
    new StringReader(suppliedTemplateText),
    freemarkerConfig
);
template.process(dataModel, writer);
```

What matters is the origin of `suppliedTemplateText` and the capabilities granted during `process`. If a product intentionally lets tenants author dynamic templates, design a **restricted language subset, sandbox/capability limits, minimal context data, and strong isolation**; do not rely on blocking a few special characters.

### 7.3. Why payloads cannot be assumed portable across engines

Jinja2, Thymeleaf, FreeMarker, and Twig differ in **expression languages, data types, object access, and restrictions**. Syntax active in one engine may be inert plain text in another. An SSTI test must:
1. Confirm the actual engine in use and where templates are compiled.
2. Use a **harmless probe** supported by that engine in the **project's lab**.
3. Compare raw responses and control cases.
4. Never send expressions reading the system, secrets, or running commands.

## 8. Where SSTI hides in multi-step flows

Not every flaw surfaces directly in an immediate HTTP request/response.

### 8.1. Stored SSTI

```mermaid
sequenceDiagram
    autonumber
    actor U as User or tenant editor
    participant A as API
    participant DB as Database
    participant W as Email/PDF worker
    U->>A: Save notification text containing template syntax
    A->>DB: Persist data
    Note over DB,W: At a later time
    W->>DB: Read content
    DB-->>W: User-controlled string
    W->>W: Compile string as template source
    W-->>A: Rendered output / artifact
```

If the flaw sits in an email/PDF rendering worker, DAST hitting only the save API **may observe nothing**. Scenarios must cover triggering the worker and inspecting safe outputs (sandbox mailbox, test PDF), followed by cleanup.

### 8.2. Environments commonly requiring inspection

| Location | Potential source | Sink to trace | Key condition |
| --- | --- | --- | --- |
| Personalized greeting | Query/name | `from_string` or equivalent | Is data compiled as source? |
| Transactional email | Profile fields, notification body | Email template renderer | Synthetic email, sandbox mailbox, worker queue |
| Invoice PDF | Customer name, line-item description | HTML/template before PDF renderer | Where output renders, worker/file permissions |
| CMS/custom pages | HTML blocks, themes, tenant config | Template loader/compiler | Who edits source, cross-tenant isolation |
| Event notifications | Webhook payload, event metadata | Notification template | Async delays, retries, and error handling |
| Custom error pages | Header/path/query | Error template builder | Error path differs from normal pages |
| Report exports | Title/filter from request | PDF/CSV/HTML template | Format specifics and trust boundaries |
| Localization/i18n | Translated strings from external source | Message formatting/templating | Expression compilation vs. simple placeholder substitution? |

Do not label every **string formatting** mechanism as SSTI. `String.format`, Python f-strings, or simple placeholder replacement are not expression-capable template engines like Jinja2 by default. Only conclude SSTI when an **actual expression/template evaluation mechanism** exists.

## 9. Threat model: who can edit templates?

A template editable by an "admin" is not automatically fully trusted. Distinguish:

- **Developer/operator:** authorized to modify code and templates inside a controlled pipeline.
- **Tenant A administrator:** may author email templates for their tenant, yet must not read secrets or Tenant B's data.
- **Content editor:** authorized to edit copy/formatting, not application code.
- **Buyer/public user:** submits names or feedback; low trust level.
- **Third-party integration:** sends event/webhook data; not automatically trusted merely because it is server-to-server.

### 9.1. Boundary model

```text
High-trust source: templates reviewed and deployed alongside application code
Limited-trust source: templates entered by tenant admins/content editors
Untrusted source: query, form, JSON, webhooks, files, and user data

Sink: TemplateEngine.compile / renderString / fromString / evaluateExpression

Risk arises when a lower-trust source
is interpreted by the engine with broader privileges/context than that source holds.
```

SSTI can be a **cross-tenant privilege-boundary issue**, even when only "authenticated" users edit templates. To assess impact, ask what privileges the author holds and which objects/helpers the template can access.

## 10. DAST methodology: verifying with harmless probes

DAST can produce evidence that **the server evaluates template syntax passed via input**, using an impact-bounded workflow.

### 10.1. Standard steps

1. **Confirm scope:** authorized local/staging hostname, routes, accounts, and testing window.
2. **Confirm technology:** project docs/source identify the rendering engine. Never guess solely from brace counts.
3. **Select a safe input:** one reaching the renderer without unwanted data mutations.
4. **Send a normal control value:** e.g., `hello-abc` to observe baseline reflection.
5. **Send a harmless arithmetic expression matching the verified engine:** in the **Jinja2 lab**, `{{ 7 * 7 }}`.
6. **Inspect the raw HTTP response:** look for differences between literal text and evaluated output.
7. **Rule out noise:** caching, client-side JavaScript, non-template server transformations, escaping, WAF, error rendering.
8. **Correlate with code:** locate the source→template compilation sink and confirm runtime conditions.
9. **Record scoped conclusion:** confirmed-in-lab, suspected, inconclusive, or justified false positive.
10. **Remediate, add regression tests, and re-run**; remove test fixtures/tokens.

### 10.2. Why controls are essential

Suppose the response shows `49`. Possibilities to distinguish:
- Server template engine actually evaluated `{{ 7 * 7 }}`.
- Data already contained `49` from another source.
- Client-side JavaScript transformed the DOM after page load.
- The app performs a non-template string transformation.
- A cache returned an earlier request's response.
- A proxy or downstream service re-rendered the content.

Looking only at a final UI screenshot **is insufficient**. Compare **raw responses**, request IDs, session state, and code paths against normal controls.

### 10.3. Safe scenario example for the Jinja2 lab

```text
Target:        localhost or authorized staging
Endpoint:      GET /greeting?name=...
Control:       name = "Alice"
Harmless test: name = "{{ 7 * 7 }}"
Expectation:
  Safe design: braced string stays data.
  SSTI design: engine evaluates arithmetic expression inside server template.
Evidence:
  Request ID, status, redacted response, source path, and commit.
Limitations:
  Result applies only to tested engine/path.
```

Never send expressions that read files, environment variables, secret objects, or OS commands to "boost confidence" outside a dedicated authorized program. **An arithmetic probe suffices to teach trust boundaries**; higher impact should be assessed via source, config, and known defenses.

## 11. ZAP: from initial alerts to context-aware verification

**OWASP ZAP** can observe traffic, aid route/API discovery, and run passive/active checks depending on version, rules, and add-ons. Never **assume** every ZAP build ships with or enables SSTI rules for every engine.

### 11.1. Passive scanning does not actively test SSTI

Passive scanning inspects existing traffic; if requests carry no template syntax or errors never surface in responses, it may produce zero evidence. A baseline report with no SSTI alerts **does not disprove** a bug in `render_template_string`.

### 11.2. Active checks require rule and scope verification

Before enabling any active checks:
- Verify **which rules/add-ons actually exist** in your ZAP version rather than relying on generic category names.
- Confirm host/path/method and safe test data.
- Understand what inputs active rules send and whether they mutate state.
- Enable only approved checks; never fire probes at payments, real email, production files, or external partners.
- Cap request rate, duration, parallelism, and configure stop conditions.
- If custom scripts are needed, use harmless probes only and review beforehand.

### 11.3. Constrained baseline example

```bash
# Illustrative only; replace hostname with staging you own or are authorized to test.
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

The baseline command performs passive checks over collected traffic. It is **not a comprehensive SSTI test**, does not replace code review, and does not prove coverage of email/PDF workers.

### 11.4. When multi-step workflows are needed

If the source is an organization name saved in a profile and the sink is an email template triggered on order creation:
1. Use a test account authorized to edit profiles.
2. Submit a **harmless value** to the profile on staging.
3. Trigger the email flow into a sandbox mailbox, never real addresses.
4. Inspect rendered emails and redacted logs.
5. Correlate findings with worker/template source in the repository.
6. Clean up profiles/test emails upon completion.

Scanners help dispatch HTTP requests, yet **result oracles and worker flows** usually need scripted tests or manual review.

## 12. Why "not seeing 49" does not prove safety

A negative result has many possible causes.

| Observation | Plausible explanation | Permitted conclusion |
| --- | --- | --- |
| Server returns literal `{{ 7 * 7 }}` | Input stays data; or engine doesn't use that syntax; or never reached sink | **Inconclusive** without inspecting code/context |
| `403` response | Authorization/CSRF/WAF blocked before render | **Sink not tested** |
| `302` redirect to login | Scanner session invalid | **Auth coverage gap** |
| `500` response | Template error, validation error, or unrelated fault | Needs logs/source correlation; **does not prove SSTI** |
| Empty response | Async job, redirect, filtered output | Inspect operation and output artifacts |
| Browser shows `49`, raw HTTP does not | Client-side evaluation likely occurred | Do not call server-side unless proven |
| Raw HTTP returns `49` | Indicates server-side engine or transformation | Check code and rule out other value sources |
| No ZAP alert | Rule disabled, wrong scope, or preconditions unmet | Never conclude "safe" |
| Same request fluctuates | Caching, load balancer, state, retries, auth | Triage environment first |

**"Not reproduced"** differs from **false positive**. A false positive requires evidence that the flagged path does not evaluate input as template source or enforces proper controls.

## 13. Lab preparation and test coverage

### 13.1. Matrix to maintain

| Scenario | Data source | Render point | Session/context | Expectation |
| --- | --- | --- | --- | --- |
| Local greeting | Function parameter | Intentionally unsafe Jinja2 `from_string` | Local lab | Demonstrates harmless expression evaluation |
| Fixed greeting | Function parameter | Fixed Jinja2 template | Local lab | Input stays data, not evaluated |
| Web profile | `displayName` | HTML page | Test buyer | User expressions not interpreted |
| Email notice | DB-saved profile content | Mail worker | Mail sandbox | Data rendered as text |
| Invoice PDF | Customer/item name | PDF renderer | Test order/tenant | Data not recompiled |
| Tenant-managed template | Template text in DB | Multi-tenant renderer | Test tenant editor | Only granted capabilities, minimal context |
| Error page | Harmless anomalous path/query | Error template | Anonymous | Input never used as source |
| Admin export | Title/filter | Report generator | Test admin | Within authorized scope only |

If the scanner only hit `/greeting`, you cannot claim coverage of mail workers, error pages, or PDFs. Mark **not tested** wherever inputs or outputs were not exercised.

### 13.2. Browsers, caches, and raw HTTP

An SSTI verification record should retain:
- Raw request (credentials redacted).
- Raw response, HTTP status, and request ID.
- Timestamp, deploy revision, and template engine version if known.
- Source/sink notes from code review.
- Control/remediation results.
- Reasons if stopped due to authorization or side effects.

Avoid exporting full proxy history if it contains session cookies, bearer tokens, PII, or customer data.

## 14. SAST: tracing sources to template compilers

SAST tools help locate **dangerous data paths**, even when DAST cannot reach background workers or trigger code branches.

### 14.1. Sources to inspect

- `request.args`, `request.form`, `request.json`, headers, URL paths.
- Request-bound DTO/model objects passed through services.
- DB columns updatable by users/editors/tenants.
- Event payloads, queue messages, or webhooks.
- Files or configurations users can edit.
- Data returned from third-party systems outside the same trust boundary.

**Do not treat all sources as equally dangerous.** Template files committed with source and reviewed differ fundamentally from tenant-uploaded templates.

### 14.2. Sinks to check by technology

| Platform | Suspect point | Review question |
| --- | --- | --- |
| Python/Jinja2 | `Environment.from_string`, `Template` constructor | Does template source contain untrusted data? |
| Flask/Jinja2 | `render_template_string` | Is the template argument a trusted constant/file or request-built? |
| Node/Nunjucks | `renderString` or equivalent API | Where does template text originate, and what is in context? |
| Java/FreeMarker | Constructing `Template` from `Reader/String` | Does the user control source or only the model? |
| Java/Spring/Thymeleaf | Dynamic expressions, preprocessing, custom template resolvers | Is input turned into expression/template syntax? |
| PHP/Twig | `createTemplate` or version-specific string compilers | Is template text untrusted, and what privileges does the engine have? |
| Email/PDF wrappers | Internal `renderEmail`/`renderDocument` helpers | Does the wrapper recompile data or pass it into a fixed template? |

API names are only **signals**. For example, `from_string("Hello {{ name }}")` with a constant source may be completely safe. Use **taint/dataflow** to check whether user input influences template source.

### 14.3. Source-to-sink diagram

```mermaid
flowchart TD
    R["HTTP input / DB editable text / event"] --> S["Controller / service"]
    S --> W["Wrapper: buildMessage(), renderNotice()"]
    W --> Q{"Where does input go?"}
    Q -- "Template model parameter" --> SAFE["Data variable in fixed template"]
    Q -- "Concatenate into template source" --> BAD["Compiler: from_string / renderString / Template"]
    BAD --> ENGINE["Server template engine evaluates"]
    ENGINE --> OUTPUT["HTML / email / PDF / response"]
```

Fixes belong at the **"input → template source"** edge, not merely in one controller. If the defect sits inside a shared wrapper, guarding a single route leaves other entrypoints exposed.

## 15. Semgrep: heuristic rules to spot review points

Semgrep can find API calls via patterns and, depending on mode/rules, trace untrusted data. The example below **only locates `render_template_string` calls** and cannot prove SSTI alone.

```yaml
rules:
  - id: training.flask.review-render-template-string
    languages: [python]
    severity: WARNING
    message: >-
      Review template source at render_template_string:
      verify whether user data affects compiled template content
      or is only passed into context.
    metadata:
      category: security
      cwe:
        - "CWE-1336"
      confidence: LOW
    pattern: render_template_string($TEMPLATE, ...)
```

**Technical note:** the pattern illustrates a call with optional extra arguments; verify matching behavior on your Semgrep version against project samples. This rule **surfaces locations to inspect** without distinguishing trusted from untrusted sources, so false positives are expected.

For instance, the scanner will also flag:

```python
render_template_string(
    "Chào {{ name }}",
    name=request.args.get("name", ""),
)
```

This warrants review, yet the template source is a constant and input stays in the data context; **never conclude SSTI from this rule match alone**.

### 15.1. Running in a test repository

Assuming the rule is saved at `security/ssti-review.yml`:

```bash
semgrep scan \
  --config security/ssti-review.yml \
  --json --output semgrep-ssti.json .
```

After scanning, verify:
- Was the rule YAML valid and actually loaded?
- Did the parser process all expected Python files?
- Were any files ignored or source roots misconfigured?
- Were calls via wrappers, import aliases, or custom frameworks missed?
- Did the rule flag constant template sources?
- Are flagged code paths reachable by low-privilege users?

For a reliable security gate, build **taint rules** with engine/app-specific sources, sinks, and positive/negative tests. Never treat the broad structural rule above as a complete SSTI detector.

### 15.2. Sample suite for checking rule quality

| Case | Description | Expectation for source→sink rule |
| --- | --- | --- |
| P1 | Query parameter concatenated into template source, then compiled | Flag |
| P2 | User DB field inserted into email template source | Flag if cross-service/DB dataflow is modeled |
| P3 | Controller passes input to helper and helper compiles | Flag if engine tracks through wrappers |
| N1 | `render_template_string` takes constant template and `name` in context | Do not flag SSTI |
| N2 | Trusted template file with user-valued model | Do not flag SSTI |
| N3 | `{{ ... }}` only in comments or logs | Do not flag SSTI |
| N4 | Template ID picked from fixed allowlist | Do not flag SSTI absent other injection paths |
| R1 | Tenant editor controls template yet runs sandboxed/isolated per policy | Review design/privilege limits; do not call FP blindly |

Use P1/N1 to build a small rule test suite before enabling gates. If the rule misses P2/P3, publish the **analysis limitations**.

## 16. CodeQL: analyzing data flow across frameworks and wrappers

CodeQL queries relationships across variables, calls, types, and data flows inside a code database. SSTI coverage depends on **language, query pack, specific query, libraries, and modeling support**; do not assume every built-in security suite ships an SSTI query covering every engine.

Reference CLI example for a Python project when CodeQL CLI and the corresponding query pack are present:

```bash
codeql database create ./codeql-db \
  --language=python \
  --source-root=.

codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest \
  --output=codeql-ssti-review.sarif
```

These commands **build and analyze a database with a query pack**; they do not guarantee SSTI findings will appear. Check which queries the suite actually includes and which sinks are modeled.

### 16.1. When reviewing a finding

Capture:
1. **Source:** which field can users alter? Query, form, DB profile, or message?
2. **Propagation:** which helpers/mappers/queues/databases carry it?
3. **Sink:** which API compiles template text?
4. **Security barrier:** is there a fixed template source, allowlist, or trusted restriction model?
5. **Reachability:** what role is required and is the feature active in the running release?
6. **Engine configuration:** what context/functions are exposed, and how are sandboxing/isolation and process privileges configured?
7. **Evidence:** harmless tests, redacted logs, control comparison, and code fix.
8. **Limitations:** unextracted modules, unmodeled frameworks, untested routes.

If the scanner lacks a matching rule, use **custom queries, code review, or targeted tests**. Never conclude "no SSTI" simply because SARIF lacks CWE-1336.

## 17. Remediating SSTI in priority order

### 17.1. Priority 1: never compile data as template source

**Best approach:** application/code controls the template; all user data goes into the **context**.

```python
# Avoid:
compiled = env.from_string("Báo cáo: " + user_supplied_text)
result = compiled.render()

# Prefer:
compiled = env.from_string("Báo cáo: {{ report_title }}")
result = compiled.render(report_title=user_supplied_text)
```

This changes the **underlying mechanism**, not a blocklist of forbidden words.

### 17.2. Priority 2: select trusted templates via allowlist

When users pick an email type:

```python
# Template name is always an application-managed constant.
ALLOWED_TEMPLATES = {
    "welcome": "mail/welcome.html",
    "receipt": "mail/receipt.html",
}

def select_template_name(user_choice):
    name = ALLOWED_TEMPLATES.get(user_choice)
    if name is None:
        raise ValueError("Unsupported template")
    return name
```

Then render the trusted template file with an authorized model. **Never let users pass arbitrary template paths** hoping the engine loader will isolate files on its own.

### 17.3. Priority 3: if product requirements mandate user-customizable templates

Some products legitimately allow users to design emails, invoices, or themes. In that case:
- Define precisely **who may author templates** and what privilege level templates execute under.
- Prefer a **restricted placeholder language** over an engine capable of arbitrary object/method access.
- Expose only an **allowlisted data model**: name, order ID, and necessary fields; never pass full request/session/DB connections into context.
- Evaluate engine-supported sandboxes/capability restrictions, while **never treating a sandbox as an absolute guarantee**, especially given version or config edge cases.
- Isolate the rendering process/container if sources are truly untrusted; restrict filesystem, network, CPU, memory, and execution time.
- Enforce quotas, timeouts, template size caps, loop depth limits, and output size caps.
- Enforce cross-tenant access control, audit logs, approvals, and version history for templates.
- Maintain security tests and incident procedures for invalid templates.

### 17.4. Why escaping and blocklists fail

Unreliable approaches include:
- Blocking `{{` while leaving other engine syntax active.
- Replacing special characters with regex without understanding parse/render stages.
- Enabling `autoescape` while still concatenating input into template source.
- Calling `escapeHtml(userInput)` before feeding input to an expression evaluator.
- Suppressing exceptions/logs so DAST sees no errors.
- Relying on a WAF without fixing the data→template-compiler path.

**HTML escaping operates at the output layer**, whereas SSTI occurs at **server-side template parsing/evaluation**. Both controls may be necessary, yet they are not interchangeable.

## 18. What does "sandbox" mean in a template context?

A sandbox can restrict expressions, attribute access, or function calls inside the engine depending on configuration. For example, Jinja2 offers `SandboxedEnvironment`, yet you must assess:

- Which attributes/functions are supplied in context?
- Which macros, filters, tests, or custom extensions can templates call?
- Are there custom helpers with side effects?
- Can loops or constructs exhaust resources?
- Can the process read secrets, sensitive files, or internal networks?
- Are the engine/version and plugins kept updated and security-tested?
- If tenant A edits a template, could the data model inadvertently hold tenant B's data?

**Sandboxing does not replace separating templates from data**, especially in use cases where users have no business writing template logic. When untrusted templates must run, apply **defense in depth**, never relying on a single configuration flag.

### 18.1. Editor privilege is not renderer privilege

A content editor may only be meant to tweak email wording, while the renderer holds access to order/customer records. If an editor can inject expressions evaluated by a privileged renderer, **impact escalates**. Include the **template author's privileges** in the threat model, not just those of the HTTP request triggering rendering.

## 19. Regression tests to prevent SSTI from returning

A strong test suite proves **design invariants**.

| Test group | Input | Expected |
| --- | --- | --- |
| Normal value | `Alice` | Renders accurately |
| Jinja2 template syntax | `{{ 7 * 7 }}` | Renders literally, not evaluated in fixed code |
| Text with braces | `Tên: {{ bất kỳ }}` | Never compiled as an expression |
| HTML metacharacters | `<b>Alice</b>` | Properly escaped for HTML context when required |
| Stored data | Harmless test string saved in test DB | Mail/worker does not recompile input |
| Template selection | ID outside allowlist | Rejected |
| Cross-tenant editor | Tenant A modifies B's template | Blocked by authorization |
| Resource limits | Overly long/complex custom template | Rejected/bounded per policy |
| Scanner rule tests | Vulnerable vs. fixed code | Rule distinguishes accurately within supported scope |

Passing "without error" on a **single input value** does not prove every context is safe. For apps with email/PDF/worker flows, include at least one integration test exercising the **real rendering pipeline**.

### 19.1. Test boundaries rather than one fixed string

Beyond illustrative arithmetic probes, test principles:
- Input cannot influence the template AST/source at compile time.
- Render APIs accept only trusted template IDs and allowlisted model fields.
- Renderers never receive whole request/session/DB clients in template context.
- Data is escaped appropriately for the output context (HTML text, attribute, URL, etc.).
- Data fields from tenant A never turn into templates executed with tenant B's context.

**Design-invariant tests** remain durable far longer than checking one specific payload.

## 20. Triaging SSTI findings: confirmed, false positive, and insufficient evidence

A quality finding clearly documents status.

### 20.1. False positive scenario

Suppose a scanner flags `render_template_string`, yet the source is actually constant:

```python
return render_template_string(
    "<h1>{{ title }}</h1>",
    title=request.args.get("title", ""),
)
```

If `title` is never recompiled and stays solely in the data context, a "dynamic template source" finding from a broad structural rule may be a **false positive for SSTI**. Still inspect output context/XSS and other paths if needed.

### 20.2. Confirmed scenario

Suppose an endpoint constructs `"Xin chào " + request.args["name"]` and calls Jinja2 `from_string`; in the local lab a harmless probe evaluates, and code review confirms the source→sink flow. You may conclude **SSTI confirmed within the tested lab/endpoint scope**. Severity/impact must still be assessed independently from configuration and privileges—never jump straight to OS execution claims.

### 20.3. Inconclusive scenarios

- Route requires auth, yet scanner only saw 401.
- Tool misidentified the template engine, making probes incompatible.
- Rendering runs asynchronously and output was not observed.
- App WAF/validation blocked the probe before the sink.
- Source resides in a module not extracted by CodeQL.
- Template auto-escapes or normalizes strings before concatenation, requiring closer logic review.
- Effect appears only in browser DOM while raw response lacks indicators.

In these cases, do not close as a false positive merely because reproduction failed. Explicitly state **the missing conditions**.

### 20.4. Sample finding record

```yaml
# Illustrative triage data, not a mandatory schema for Semgrep/CodeQL/ZAP.
finding:
  id: SSTI-TRAINING-005
  category: server-side-template-injection
  cwe: CWE-1336
  rule_id: example.flask.dynamic-template-source
  source_revision: "record-actual-commit"
  source: "request query parameter: name"
  sink: "Jinja2 Environment.from_string"
  location: "src/greeting.py"
  scope:
    environment: "local-isolated-lab"
    principal: "test-user"
  test:
    input_type: "harmless arithmetic expression"
    control_case: "normal text"
    result: "evaluated in deliberately unsafe lab variant"
  status: "confirmed-in-lab"
  limitations:
    - "Production impact not assessed"
    - "All email/PDF renderers not tested"
  remediation:
    - "Compile trusted template source only"
    - "Pass untrusted text as render context value"
    - "Add security regression test"
  evidence: "sanitized test output and source reference"
```

Real reports must never say "confirmed-in-lab" unless actually executed with evidence. Never place secrets, cookies, bearer tokens, PII, or sensitive documents into reports.

## 21. Assessing severity and remediation priority

An SSTI finding can be critical, yet **severity must reflect reachability and real impact**.

| Factor | Question |
| --- | --- |
| **Input control** | Who can edit templates/data? Public user, buyer, or tenant editor? |
| **Reachability** | Is the render path invoked by a live route/worker? Are feature flags involved? |
| **Engine capabilities** | What do the expression language and context expose? |
| **Isolation** | Under what privileges does the template process run? What sandbox, filesystem/network restrictions apply? |
| **Sensitive data** | Does context hold secrets, PII, or cross-tenant data? |
| **Business impact** | Forged emails/PDFs, corrupted data, data exposure, workflow disruption? |
| **Exposure** | Is the code deployed or only experimental? |
| **Controls** | Are template allowlists, validation, policies, or secondary checks genuinely enforced? |
| **Remediation** | Can architecture switch to fixed templates plus data context? |

Never rate severity solely by whether `{{ 7 * 7 }}` returns `49`. That probe demonstrates a **single evaluation step**, not maximum impact.

## 22. Integrating SSTI detection and verification into CI/CD

A sound pipeline separates **early SAST**, **invariant tests**, **scoped staging DAST**, and **manual review** of complex flows.

```mermaid
flowchart TD
    A["PR / commit"] --> B["Semgrep / CodeQL: source → template sink"]
    B --> C["Rule tests + unit security regressions"]
    C --> D["Build/deploy isolated staging"]
    D --> E["DAST: baseline + scoped harmless input probes"]
    E --> F["Integration tests for email/PDF/workers if applicable"]
    F --> G{"Sufficient evidence?"}
    G -- "Bug found" --> H["Remediate + retest"]
    G -- "None/insufficient" --> I["Justified FP or inconclusive/coverage gap"]
    H --> J["Correlate patch with artifact and report"]
    I --> J
```

### 22.1. Separating three failure modes

| Type | Example | Action |
| --- | --- | --- |
| **Scanner failure** | Semgrep rule failed to load, CodeQL DB missing modules | Report analysis incomplete; never report "0 vulnerabilities" |
| **Test failure** | Regression test shows input is still compiled | Fix code; do not waive because pipeline had 0 alerts |
| **Environment/fixture failure** | Session expired, email sandbox missed event | Mark inconclusive, fix environment, and retest |

### 22.2. Conceptual CI policy proposal

```yaml
# Workflow pseudocode, NOT runnable ZAP/CI configuration.
security_pipeline:
  pull_request:
    required:
      - sast_source_to_template_sink_checks
      - unit_regression_for_untrusted_template_data
      - approved_rule_positive_and_negative_tests
    report:
      - scanner_errors
      - rule_and_tool_versions
      - new_findings

  staging:
    require:
      - approved_host_and_operations
      - correct_deployment_revision
      - isolated_accounts_and_data
    dast:
      harmless_ssti_probe_only: true
      active_checks_require_approval: true
      no_sensitive_file_or_command_payloads: true
      authenticated_session_healthcheck: true
    worker_tests:
      mailbox_sandbox: true
      document_fixture: "fake-data-only"
    cleanup:
      - test_records
      - temporary_artifacts
      - credentials_and_sessions

  release:
    review:
      - confirmed_ssti_findings
      - unresolved_high_risk_paths
      - untested_renderers
      - evidence_matches_release_artifact
```

This is a **policy describing intent**, not literal ZAP Automation Framework options. Guardrails must be enforced via CI, test harnesses, network policies, context/scan policies, and real monitoring.

### 22.3. Do not treat passive scans as complete SSTI tests

A valid DAST baseline inspects traffic that passed through it. To claim SSTI was tested, you need:
- Knowledge of the template engine and relevant compilation/evaluation points.
- Input paths reaching those points.
- Harmless probes with observable responses/outputs.
- Scenarios preserving required sessions and business states.
- Source review and regression tests separating keywords from real bugs.

## 23. Case-study exercises

### Case A — User supplies a display name

```python
def profile(request):
    display_name = request.args.get("name", "")
    return render_template_string(
        "<p>{{ display_name }}</p>",
        display_name=display_name,
    )
```

**Question:** Can you conclude SSTI simply because input contains `{{ 7 * 7 }}`?

**Hint:** No. The template source is a constant string; input passes through data context. Inspect other paths for recompilation and verify XSS/output escaping for HTML context.

### Case B — User string concatenated into template

```python
def greeting(request):
    name = request.args.get("name", "")
    return render_template_string("<p>Chào " + name + "</p>")
```

**Hint:** There is an input → template source path. Refactor to a constant template and context variable; run harmless lab before/after tests to verify.

### Case C — CMS letting tenants edit emails

Tenant A writes custom email templates; the renderer receives a shared data model containing broad customer details.

**Hint:** Evaluate editor permissions, restrict template language capabilities, and allowlist/tenant-scope the data model. Never trust tenant editors as equivalent to developers. Consider a restricted DSL and renderer isolation.

### Case D — Flask autoescape enabled

A developer claims code has no SSTI because `autoescape=True`.

**Hint:** Autoescape handles specific characters in HTML output; if user data enters template source before `from_string`, expressions can still evaluate. Fix the compile/data boundary directly.

### Case E — Browser displays number, raw HTTP does not

ZAP/browser sees a number in the DOM after JavaScript runs, yet the server response contains the literal template string.

**Hint:** Likely client-side template evaluation rather than SSTI. Locate the real rendering point and classify accurately.

### Case F — Arithmetic probe fails on Django templates

The app uses an engine without Jinja2 expression semantics, so `{{ 7 * 7 }}` does not return `49`.

**Hint:** Do not assume safety. Locate compile APIs, syntax, sandbox policies, and user-controlled data in the actual engine; use engine-compatible harmless tests in the lab if needed.

### Case G — Email worker returns nothing over HTTP

The API accepts a notification request and returns `202 Accepted`; any defect triggers later in a worker.

**Hint:** Single-step HTTP DAST may miss the sink. Set up a mail sandbox and integration tests, tracing DB/queue/source→sink flows; never send emails externally.

### Case H — Semgrep rule flags every `render_template_string`

One file uses a constant template with context; another concatenates input into the template.

**Hint:** Triage differently: the first may be a false positive for SSTI; the second indicates a defect. Improve the rule with taint/dataflow and positive/negative tests.

### Case I — Data read from database is "trusted"

An organization name was entered by a user last month, and now a worker puts it into template source.

**Hint:** DB-stored data still originates from the user. Trust boundaries do not vanish upon storage. This is **stored/second-order SSTI**.

### Case J — Scanner reports 0 alerts, API always returns 401

DAST failed to authenticate into the private report-rendering feature.

**Hint:** Scan incomplete. Provide test accounts and session health checks; never use "0 alerts" to rule out defects.

### Case K — Curly braces blocklisted

The app blocks `{{` while still allowing dynamic template construction in an engine with alternate syntax.

**Hint:** Blocklists are frequently incomplete. Separate template source from data or design a constrained DSL; do not rely on a few forbidden tokens.

### Case L — MRE evaluates math, yet impact unknown

The Jinja2 lab test evaluates `{{ 7 * 7 }}`, and the team wants to label it "critical RCE" immediately.

**Hint:** That confirms template expression evaluation in the lab, which is insufficient to claim maximum impact. Assess engine capabilities, context, isolation, privileges, and real reachability without running dangerous exploits.

## 24. SSTI testing checklist

### Identification and planning

- [ ] Identified where the server uses template engines (HTML/email/PDF/worker/CMS).
- [ ] Confirmed engine and version from reliable docs/code.
- [ ] Mapped source → propagation → compile/evaluate sink.
- [ ] Distinguished template source, model/data, and template name/path.
- [ ] Considered stored inputs, tenant editors, and non-HTTP entrypoints.
- [ ] Distinguished SSTI from XSS/client-side templating/SQL injection.
- [ ] Authorized scope, principal, and test environment secured.
- [ ] Output sandbox ready if email/PDF/workers are involved.

### Verification

- [ ] Used only arithmetic or harmless engine-appropriate probes—never secret-reading or command payloads.
- [ ] Included normal-input controls and remediated comparisons.
- [ ] Inspected raw responses, not solely post-JavaScript UI.
- [ ] Verified auth, CSRF, routes, feature flags, and business state.
- [ ] Did not mistake `500`, `403`, or "no response" for SSTI proof.
- [ ] Recorded scanner rules, warnings, skipped files, scope, and coverage.
- [ ] Kept cookies/tokens/PII out of proxy history and exported reports.
- [ ] Stopped if tests went out of scope or triggered unintended side effects.

### Remediation and handoff

- [ ] Template source is trusted; user data enters context only.
- [ ] Template names/paths come from allowlists where needed.
- [ ] Output escaping suits XSS and is not mistaken for an SSTI fix.
- [ ] If custom templates are allowed, capability/data allowlists, quotas, and isolation exist.
- [ ] Unit/integration regressions exist for both direct and stored inputs.
- [ ] Re-scanned SAST on exact revision and verified DAST on fixed deployment when needed.
- [ ] Recorded confirmed/false positive/inconclusive per evidence, not severity alone.
- [ ] Documented limitations and any untested renderers.
- [ ] Cleaned up test data, email/PDF artifacts, and revoked credentials per policy.

### Takeaways

- **SSTI** is **untrusted data being interpreted as server-side template syntax**, not every occurrence of `{{...}}`.
- The **priority fix** is **never concatenating input into template source**—use fixed templates and pass data via model/context.
- **Autoescape, blocklists, WAFs, and sandboxes** do not replace defending the data–template-code boundary.
- **Capabilities and impact** depend on engine, context, privileges, and environment; never assume every SSTI equals OS code execution.
- **Semgrep/CodeQL** help locate source→sink paths and review points; **ZAP/DAST** provide scoped runtime evidence when endpoints, sessions, and probes are valid.
- **Good evidence** includes controls, harmless tests, raw responses, code revision, limitations, and regressions; "0 alerts" does not mean zero bugs.
- **Controlled testing** requires synthetic accounts/data, clear scope, no internal file/secret access, and post-run cleanup.
