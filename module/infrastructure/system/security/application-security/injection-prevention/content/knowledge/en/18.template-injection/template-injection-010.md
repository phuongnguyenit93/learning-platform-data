# User-created template policy: Designing permissions and safety bounds for user-created templates

## 1. The problem: allowing customization does not mean allowing code execution

A **user-created template policy** is a technical and governance rulebook specifying **to what extent users may create, edit, preview, publish, and use templates**, while restricting **syntax, data, functions, resources, and actions** that a template can affect. This policy is especially critical when products offer customizable customer emails, notifications, invoices, reports, display pages, or documents.

A template may appear to be mere text with placeholders, yet template engines can support **expressions, loops, helpers, includes, macros, or object attribute access**. If an application compiles and renders **user-controlled template source** using an engine with execution capabilities beyond intent, **server-side template injection (SSTI)**, data exposure, resource access, or unauthorized actions can occur depending on the engine and context. If templates or data are inserted unsafely into HTML/JavaScript in browsers, **cross-site scripting (XSS)** risk also arises.

This lesson belongs to the **Template injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; emphasizing parameterization, output encoding, testing, and contextual defenses. In this lesson, those principles are applied to construct an **implementable and verifiable policy** for user-authored templates.

### Learning objectives

After this lesson, you can:

1. Distinguish **template source**, **template variables**, **template engines**, **output contexts**, and **actors** authorized to manage templates.
2. Design customization tiers from **plain text placeholders** to **structured layout DSLs**, avoiding granting arbitrary code execution privileges.
3. Define allowlists for **data fields, helpers, partials, components**, and permissions by tenant/role/use case.
4. Design a **draft → validate → preview → approve → publish → render → rollback** workflow with immutable versions.
5. Combine defenses against **SSTI**, **XSS**, **SSRF**, PII/secret leaks, and resource exhaustion.
6. Understand why **autoescape**, template engine sandboxes, CSP, or WAFs **are not** substitutes for authorization policies.
7. Build tests and audits proving templates can perform strictly what the contract permits.

## 2. Threat model: two untrusted sources and two interpreters

Imagine a platform letting customers author booking confirmation email templates. They edit titles, wording, layouts, and insert fields like recipient name or booking code.

There are **two inputs** to distinguish:

- **Template source:** template structure authored by a privileged user, or created by the service provider.
- **Template data:** concrete values inserted at render time, such as recipient name, note content, or booking code.

There can be at least **two interpreters**:

- **Server-side template engine:** processes placeholders, conditionals, loops, or template syntax.
- **Client-side renderer:** browser/email client processing HTML/CSS/URLs and potentially active content.

~~~mermaid
flowchart TD
    A["User/editor submits template source"] --> B["Policy: permissions, schema, syntax, capabilities"]
    B --> C["Approved and frozen version"]
    D["Order/customer data"] --> E["Data contract: field allowlist, types, tenant"]
    C --> F["Restricted renderer"]
    E --> F
    F --> G["HTML / text / email output"]
    G --> H["Contextual output encoding / sanitizer"]
    H --> I["Recipient and client renderer"]
    A -. "If raw source fed into strong engine" .-> X["SSTI / wrong permissions"]
    D -. "If interpolated unsafely into HTML/JS" .-> Y["XSS / content injection"]
~~~

**A user-written template is not inherently trusted** merely because that person logged in or is an admin of a tenant. Tenant A's admin must not view tenant B's data, read service secrets, or instruct the backend to fetch internal URLs.

### 2.1. Mandatory threat-modeling questions

| Question | Example situation | Boundary to control |
| --- | --- | --- |
| Who is the author? | Tenant A editor or operations staff | Role-based template create/edit permissions. |
| Who approves? | Tenant owner or content admin | Separate authoring and publishing roles when risk is high. |
| Where does the template run? | Email rendering backend, background worker | Runtime filesystem/network/secrets privileges. |
| What does the engine support? | Placeholders, filters, includes, expressions | Permitted grammar/capabilities. |
| What does context hold? | Customer name, address, account object | Data minimization, field-level access. |
| Where does output go? | Email, web page, PDF, SMS | Encoding and per-sink policies. |
| Who is the recipient? | Account owner, customer, internal team | Authorization for data and delivery channel. |
| Can it reach external resources? | Image URLs, partials, remote includes | SSRF, tracking, data exfiltration. |
| How much does a task consume? | Bulk rendering 1 million emails | CPU, RAM, output, loops, duration. |

## 3. Policy should start with capability tiers

Do not offer only a binary choice between "allow arbitrary templates" or "ban templates." Depending on requirements, a product can provide tiered capabilities.

| Tier | Capabilities | Suitable purpose | Risks and policies |
| --- | --- | --- | --- |
| **L0 — Plain text** | User enters text, no expressions | SMS, notes, simple emails | Escape/encode at sink; control sensitive data. |
| **L1 — Placeholder allowlist** | Insert published fields like name, order code | Notification emails, confirmation slips | Validate placeholders, no expressions/calls/includes. |
| **L2 — Structured layout DSL** | Finite components/paragraphs/tables/conditions | Layout-rich emails and reports | Schemas, field allowlists, condition/depth/quota bounds. |
| **L3 — Restricted expression/template engine** | Controlled set of filters/loops/helpers | Products needing complex expressions | Sandbox/hardening, runtime quotas, engine review, approval rights. |
| **L4 — Arbitrary code execution** | Scripts/templates able to run custom logic | Developer platforms/dedicated plugins | **Do not treat as ordinary templates**; requires dedicated isolated code-execution architecture. |

**By default, choose the lowest tier satisfying requirements.** If only `Hello, <name>` is needed, do not open a Python/Jinja2 compiler with powerful expression syntax or object-graph access.

### 3.1. Example simple feature contract

A product may declare:

> Users may edit wording and placement of fields `customerName`, `bookingCode`, `startDate`. They may not call functions, access arbitrary objects, add URLs from arbitrary origins, or write executable expressions.

Then the appropriate implementation is a **text template with placeholders** or a **JSON layout schema**, not a general-purpose template engine with implicit server privileges.

### 3.2. Why template authoring privilege is not code execution privilege

Content-authoring rights may be granted to customer support staff or store managers. **Code-execution rights** under a system account can open files, query databases, or call networks if the engine permits. These two privileges carry **vastly different trust levels**.

Even a tenant admin can have their account compromised, submit buggy content, or inadvertently enable an unintended feature. Secure design must **bound blast radius via engine capabilities and supplied data**, rather than relying solely on the author's role.

## 4. SSTI, XSS, and content injection: clear distinctions

### 4.1. Server-side template injection (SSTI)

SSTI happens when text/expressions controlled by an untrusted source are **interpreted by a server-side template engine as syntax capable of exceeding the contract**.

Design to avoid with Jinja2:

~~~python
# UNSAFE if template_source is arbitrarily client-submitted.
from jinja2 import Template

def render_unsafe(template_source, context):
    template = Template(template_source)
    return template.render(context)
~~~

`Template` in the example processes template source, not plain text. If the engine and context possess capabilities beyond requirements, authors can influence outputs or resources in ways the service never intended to permit.

**Do not claim every template source always leads to OS command execution.** Impact depends on engine/version, helpers, objects placed in context, sandbox settings, and runtime privileges.

### 4.2. XSS in output

A template may lack server-side code execution capabilities yet still generate dangerous HTML if:

- Users can enter **raw HTML** and output renders inside browsers/email clients.
- Placeholders accept strings with markup and the engine **does not escape for the exact context**.
- Templates allow inserting data into URLs, CSS, JavaScript, or HTML attributes without positional constraints.

Anti-pattern example:

~~~javascript
// UNSAFE if htmlOutput holds untrusted data.
document.getElementById("preview").innerHTML = htmlOutput;
~~~

If preview only needs text, use `textContent`. If preview needs limited HTML structure, the renderer must emit strictly **approved tags/attributes**, encode text, and validate URLs. Previews must enforce security policies equivalent to publishing, never becoming a separate execution bypass path.

### 4.3. A template can leak data without injection

Suppose the engine supports only safe placeholders, yet context contains `customerEmail`, `paymentToken`, and `internalNote`. If a template author can pick any field, they can still leak unauthorized data even **without a parser escape**.

Therefore, policy must restrict **usable fields and output recipients**, not merely block dangerous syntax.

| Issue | Root cause | Defense |
| --- | --- | --- |
| SSTI | Template source interpreted beyond business capabilities | Narrow DSL/restricted engine, capability policy, exclude sensitive objects. |
| XSS | HTML/JS/URL output from untrusted data | Contextual encoding/sanitization, safe renderer, supporting CSP. |
| Data leakage | Context holds unauthorized fields or records | Field allowlist, data minimization, actor/tenant scoping. |
| SSRF | Template/helper can make server fetch arbitrary URLs | Grant no network helpers, control URL/resource resolvers. |
| Resource exhaustion | Unbounded loops/recursion/includes/outputs | Quotas and timeouts, size/depth/node limits. |
| Unauthorized publish | Template activated by wrong actor role | RBAC/ABAC, approval, version locking, and audit. |

## 5. Policy pattern: separating structure, data, and renderer

A well-implemented policy needs at least three contracts:

1. **Authoring contract:** which structures, fields, and components may an author write?
2. **Render data contract:** exactly which values, types/lengths, and from which tenant does the renderer receive?
3. **Execution contract:** what may the engine do with structure and data, for how long, with what resources and privileges?

~~~text
User-created template
  ├── Template ID / tenant ID / use case / version
  ├── Layout or placeholder schema
  ├── List of fields used (allowlisted)
  ├── Policy/capability version
  ├── Draft/approved/published state
  └── Checksum and audit metadata

Render request
  ├── Authenticated actor and tenant
  ├── Authorized resource ID
  ├── Published template version
  └── Minimized data DTO

Renderer
  ├── No source code eval
  ├── No reading globals/secrets/filesystem
  ├── Only granted fields/components/URLs
  ├── Encode per output context
  └── Limit duration, size, and render counts
~~~

**Do not mix:** rights to create a template belonging to tenant A **do not** grant rights to use it to render tenant B's data. Every render must pull the right tenant and resource from the authenticated context or authorized task.

## 6. Designing a JSON DSL instead of accepting raw template source

A preferred approach for products needing bounded layouts is letting users submit **structured components**, not template engine source code.

Hypothetical document example:

~~~json
{
  "schemaVersion": 1,
  "purpose": "booking_confirmation",
  "blocks": [
    {
      "type": "paragraph",
      "parts": [
        {"kind": "text", "value": "Hello "},
        {"kind": "field", "name": "customerName"},
        {"kind": "text", "value": ", your booking code is "},
        {"kind": "field", "name": "bookingCode"}
      ]
    },
    {
      "type": "paragraph",
      "parts": [
        {"kind": "text", "value": "Start date: "},
        {"kind": "field", "name": "startDate"}
      ]
    }
  ]
}
~~~

This is schema-validated **JSON data**. Users write zero `for`, `if`, Python/JavaScript expressions, or arbitrary function names.

### 6.1. Defining what is permitted

| Location | Valid contract | Must reject |
| --- | --- | --- |
| `schemaVersion` | Application-supported version | Unknown numbers/versions or auto-falling back to another engine. |
| `purpose` | Use case authorized for actor | Purpose used to send data to another channel. |
| `blocks` | Array with bounded element count/depth | Unbounded nested objects, raw HTML/scripts. |
| `type` | Product enum `paragraph`, `heading`, or `table` | Unreviewed dynamic component names. |
| `parts.kind` | `text` / `field` enum | Client-added `expression`, `script` kinds. |
| `parts.value` | Bounded string | Objects or arrays in text positions. |
| `parts.name` | Field name in purpose's allowlist | Raw object paths like `account.secrets...`. |
| Field output | Text encoded in renderer | Direct string concatenation into HTML syntax. |

### 6.2. Do not turn a DSL into a Turing-complete language over time

A DSL starting with only `text` and `field` can gradually accumulate `repeat`, `if`, `include`, `helper`, `eval`. Every capability expands **attack surface and testing cost**. Policy should require security review before adding:

- Expressions or function calls;
- Loops without explicit bounds;
- Arbitrary nested attribute access;
- Includes from external URLs/files/other tenants;
- Raw HTML/CSS/JavaScript;
- Network/file/database/helpers with side effects;
- Syntax letting users define functions or load modules.

Flexibility is a product goal, yet **capabilities must be granted in a controlled manner**, never treating every customization request as a license to execute code.

## 7. Python example: rendering text and HTML via server-defined structures

The following example intentionally **avoids using a template engine capable of evaluating expressions**. The application accepts a `parts` list under a restricted schema and processes each piece.

~~~python
from html import escape

FIELD_NAMES = frozenset({
    "customerName",
    "bookingCode",
    "startDate",
})
MAX_PARTS = 32
MAX_TEXT_LEN = 500
MAX_FIELD_LEN = 300

def validate_parts(parts):
    if type(parts) is not list or not (1 <= len(parts) <= MAX_PARTS):
        raise ValueError("Invalid parts")

    clean = []
    for part in parts:
        if type(part) is not dict:
            raise ValueError("Invalid part")

        # Allow exact shape only; do not ignore unknown fields.
        if part.get("kind") == "text" and set(part) == {"kind", "value"}:
            text = part["value"]
            if type(text) is not str or len(text) > MAX_TEXT_LEN:
                raise ValueError("Invalid text part")
            clean.append({"kind": "text", "value": text})
        elif part.get("kind") == "field" and set(part) == {"kind", "name"}:
            field_name = part["name"]
            if type(field_name) is not str or field_name not in FIELD_NAMES:
                raise ValueError("Unsupported field")
            clean.append({"kind": "field", "name": field_name})
        else:
            raise ValueError("Unsupported template construct")

    return clean

def render_paragraph_html(parts, data):
    # data must be a tenant-verified DTO holding only permitted fields.
    validated = validate_parts(parts)

    pieces = []
    for part in validated:
        if part["kind"] == "text":
            value = part["value"]
        else:
            value = data[part["name"]]
            if type(value) is not str or len(value) > MAX_FIELD_LEN:
                raise ValueError("Invalid render field")

        # Every value is placed in HTML TEXT context, not URL/JS/CSS.
        pieces.append(escape(value, quote=True))

    return "<p>" + "".join(pieces) + "</p>"
~~~

**Security significance:**

1. Users pick only `kind=text` or `kind=field`; they cannot submit expressions or template source for a compiler to run.
2. Field names are checked against a server-side allowlist.
3. `data` is an **authorized and minimized** DTO, not an intact ORM model/session/request object.
4. Both user-written text and field values are encoded **for the exact HTML text context** via `html.escape`.
5. The `<p>...</p>` HTML structure is **a server-generated constant**.
6. Zero `eval`, dynamic imports, network helpers, or file includes.

This is a **single-paragraph** example, not a complete rendering system: production requires schema validation for the full document, total output caps, purpose/tenant data policies, auditing, and escaping for additional contexts if more components are added.

### 7.1. Why not render user-submitted raw HTML?

Suppose an editor submits:

~~~json
{"kind":"text","value":"<strong>Promotion</strong>"}
~~~

With the renderer above, `<` and `>` are encoded; recipients see **a literal string** rather than a client-built HTML tag. If the product needs real bold text, add a **`bold`** component to the schema and let the renderer emit defined `<strong>` tags, rather than enabling raw HTML across the entire editor.

### 7.2. Do not sanitize HTML with homemade regexes

If deciding to support rich HTML, use a **vetted HTML sanitizer**, allowlist tags/attributes/schemes, and apply it inside the proper rendering pipeline. Regexes finding/stripping a few tags cannot completely handle HTML parsing, URL schemes, CSS, or alternate encodings. Even better remains **structured editor → structured data → safe renderer**.

## 8. Another option: placeholders in plain text

If a feature only needs substituting a few field names inside **plain text**, a minimal placeholder parser can be used without needing a general-purpose template language.

Example contract:

~~~text
Hello {{customerName}},
Your booking code: {{bookingCode}}
~~~

`{{customerName}}` and `{{bookingCode}}` are treated as **placeholder tokens**, not processed by Jinja2/Twig or JavaScript evaluators. The parser must match exact grammar, verify **every** placeholder name is allowlisted, and substitute values.

### 8.1. Python example: single-pass substitution

~~~python
import re

TOKEN_RE = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_]*)\}\}")
ALLOWED = {"customerName", "bookingCode", "startDate"}

def render_plain_text(source, values):
    if type(source) is not str or len(source) > 4096:
        raise ValueError("Invalid template text")
    if type(values) is not dict:
        raise ValueError("Invalid values")

    found = TOKEN_RE.findall(source)
    if any(name not in ALLOWED for name in found):
        raise ValueError("Unsupported placeholder")

    # If {{...}} syntax appears outside grammar, reject.
    without_valid_tokens = TOKEN_RE.sub("", source)
    if "{{" in without_valid_tokens or "}}" in without_valid_tokens:
        raise ValueError("Invalid placeholder syntax")

    def replace(match):
        name = match.group(1)
        value = values[name]
        if type(value) is not str or len(value) > 300:
            raise ValueError("Invalid data value")
        return value

    result = TOKEN_RE.sub(replace, source)
    if len(result) > 12000:
        raise ValueError("Output exceeds policy")
    return result
~~~

**Important:** the result here is **plain text**, not HTML. If used inside an HTML body, you still must **HTML-encode the entire text** or use an appropriate structured renderer. For email subjects, follow email API rules and separately control CR/LF/header injection; never concatenate raw strings directly into protocol headers.

### 8.2. Do not recursively render substituted values

If `customerName` happens to contain `{{bookingCode}}`, it must be treated as **name content**, never undergoing a second substitution pass. A single `TOKEN_RE.sub` pass over the original template source mitigates **second-order template interpretation**. Never feed output back into an engine as a new template.

### 8.3. Limitations of a simple grammar

The `TOKEN_RE` example illustrates only a simple placeholder DSL, not a full parser for all conventions. Systems also need to specify how to display literal braces, escape tokens when users want to write `{{...}}` verbatim, handle Unicode, and handle missing-field policies. Do not add a "fallback to Jinja2" if the simple parser rejects a template: such a fallback breaks the entire trust model.

## 9. Role of template engines when products genuinely need expressions

Sometimes products need loops, conditionals, or complex formatting that a simple JSON DSL cannot cover. When using a template engine, treat the engine as **an interpreter with capabilities**, rather than a harmless string-concatenation function.

### 9.1. Surfaces to review

| Engine capability | Impact if author controls it | Policy to define |
| --- | --- | --- |
| Variable/property access | Reads unlisted fields, traverses object graph | Flat DTO and field allowlist. |
| Functions/filters/helpers | Can perform computations or side effects | Minimal helper catalog; pure functions when suitable. |
| Include/extends/partials | Loads other templates, may cross tenants | Include only from approved catalog within same tenant/purpose. |
| Loops/recursion | Excessive CPU/RAM/output | Limit item count/depth/time/output. |
| Dynamic lookup | Reads properties by name from template | Ban or restrict keys/fields per schema. |
| Raw/unescaped output | Easily leads to XSS | Allow only in properly encoded/sanitized output contexts. |
| File/network access | SSRF, file reads, or exfiltration | Grant zero access unless dedicated feature with policy. |
| Extensions/global objects | Can open unintended backend privileges | Never expose request, session, config, ORM, filesystem. |

### 9.2. Templates do not need system privileges to display customer names

Do not put large objects into context:

~~~python
# DO NOT: exposes more objects/capabilities than the renderer needs.
context = {
    "request": request,
    "config": app_config,
    "db": database_session,
    "user": full_user_model,
    "customer": full_customer_model,
}
~~~

Replace with a typed, narrow-field DTO:

~~~python
context = {
    "customerName": authorized_customer.display_name,
    "bookingCode": authorized_booking.public_code,
    "startDate": formatted_start_date,
}
~~~

Each field must be chosen by **purpose, tenant, recipient, and view permission**, not merely by "it exists in the database." A helper capable of re-querying the database by ID from inside a template creates **capability leakage** even when the initial context has few fields.

## 10. Jinja2 SandboxedEnvironment: supplementary layer, not license to run arbitrary templates

Jinja2 provides `SandboxedEnvironment` for contexts needing restrictions on attribute access, object calls, and engine-supported operations. However, **sandboxes still require dedicated configuration and testing**, especially when template source is controlled by untrusted parties.

Example **illustrating how to reduce engine capabilities**, not a certificate of absolute safety:

~~~python
from jinja2.sandbox import SandboxedEnvironment
from jinja2 import StrictUndefined, select_autoescape

env = SandboxedEnvironment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
        default=True,
    ),
    undefined=StrictUndefined,
)

# Add no helpers with file/network/db side effects.
# Before feeding template source into the engine, still enforce
# permission policies, syntax restrictions, and quotas.
~~~

Things to remember:

1. **Autoescape** encodes HTML output in contexts supported by the template engine; it **does not** stop template source from accessing a server-side capability if sandbox/context permits it.
2. **Sandbox** does not mean every object placed in context is safe. Objects with sensitive methods/attributes remain a risk point.
3. Do not enable `safe`/`Markup` arbitrarily on untrusted data thinking autoescape still protects everything.
4. Sandboxes do not guarantee CPU/RAM/loop/output limits; independent quotas and runtime limits are required.
5. Track engine versions, extension configs, and security changes. **Never assume any engine's sandbox is safe for all adversarial content**.

If business logic needs only a few placeholders, **the structured DSL or text substitution models in earlier sections remain easier to control**.

### 10.1. Template sandboxes and HTML autoescape address two different goals

- **Sandbox/capability policy:** who and what is allowed to execute or access inside the template engine?
- **Output encoding:** where are rendered strings placed in HTML/attributes/URLs/JS and are they encoded properly?

A system with a sandbox yet emitting raw HTML can suffer XSS. A system autoescaping HTML text properly yet exposing network-calling helpers can suffer SSRF or server-side data leaks.

## 11. HTML text, attributes, URLs, CSS, and JavaScript are different contexts

Template engines often provide autoescaping for HTML, yet one cannot rely on a single escape function to keep every context safe. Example:

~~~html
<p>Hello, {{customerName}}</p>
<a href="{{profileUrl}}">View profile</a>
<script>
  const customerName = "{{customerName}}";
</script>
<style>
  .banner { background: {{styleValue}}; }
</style>
~~~

This illustrates **positions with distinct protection requirements**, not a template recommended for users to author themselves. A value may be properly HTML-escaped inside `<p>` yet still insufficient to protect a URL scheme in `href` or a JavaScript string inside `<script>`.

### 11.1. Policy for URLs

If editors may insert links, define a URL contract:

- Allow only `https:` or approved schemes; reject `javascript:` and out-of-contract schemes.
- Pick origins/domains from allowlists if the product does not intentionally support external links.
- Resolve/normalize URLs using a trusted parser per policy, avoiding simple string prefix checks.
- For **server-fetched** resources, add SSRF protection: IP, DNS, redirects, network ACLs, and resolver behavior.
- For outbound links that may carry tokens/PII, consider anti-tracking/data-leak policies.

### 11.2. Policy for HTML and CSS

If rich text is permitted, prefer components like `paragraph`, `bold`, `link`, `list` over arbitrary CSS. The renderer creates approved tags/attributes, encodes text, and validates URLs.

Arbitrary CSS can alter layouts, enable tracking, or load external resources depending on clients. If only colors/typography are needed, let users select **theme tokens** like `primary`/`secondary` mapped to fixed values rather than accepting raw CSS source.

### 11.3. Do not insert template variables into raw JavaScript

If data must pass to frontend scripts, use **context-appropriate data serialization** and safe DOM APIs; better yet, keep template data in JSON endpoints or encoded data elements read by JS per explicit protocol. Never treat plain HTML escaping as JavaScript string escaping. For user-created templates, the default policy should **forbid scripts/styles and event-handler attributes** rather than attempting to sanitize every dangerous sink.

## 12. Resource inclusion: partials, images, attachments, and remote content

A useful feature is reusing headers/footers from other templates or adding images. Yet this is where users may attempt to cross resource boundaries.

### 12.1. Catalog-based partials/includes

~~~json
{
  "type": "include",
  "partialId": "tenantA-approved-footer-v2"
}
~~~

If includes are allowed, the renderer must verify:

- The partial exists and **belongs to the same tenant/purpose** or is a shared artifact with explicit permissions.
- The partial is in an **approved/published** state with pinned version.
- No include cycles or depth exceeding quota.
- The partial holds no broader capabilities than the parent template.
- When a partial version changes, re-evaluate impact on parent template approvals.

Never take raw file paths or template names from authors to invoke filesystem/engine file loaders. A sanitized filename does not automatically mean the user is authorized to read that file.

### 12.2. Images and attachments

Images in templates can be scanned/validated uploads or assets from a media catalog. Never let the server fetch **arbitrary URLs written in templates** by default, especially when workers have internal network access.

If uploads are needed:

- Validate file types by content, bound size/dimensions, strip/handle metadata, and guard against zip bombs if applicable.
- Store in object storage with tenant-scoped ACLs and clear lifecycles.
- Never use filenames directly as filesystem paths.
- Emit only links/attachments matching recipient permissions.

If images via URL are required, enforce URL policies and fetch/redirect controls per SSRF defenses; do not treat hostname regex checks as sufficient.

### 12.3. External resource loading in HTML-to-PDF

Systems generating PDFs from HTML may cause browsers/PDF renderers to fetch images, fonts, stylesheets, or URLs in HTML. When templates are user-authored, this is a separate **resource-loading sink** capable of reading/fetching external resources unless network/file access is locked down.

Use sandboxed renderers, asset catalogs, and network/file policies; **do not equate sanitized HTML with a PDF renderer unable to reach external resources**.

## 13. Policies by role, tenant, purpose, and capability

Asking "who may create templates?" is only the starting point. Policy must also answer **for which feature the person may create templates, which fields they may use, to whom they may send, and under what conditions they trigger**.

Example roles:

| Role | Create/edit draft | Preview with dummy data | Approve/publish | Send/render real data | Manage capabilities |
| --- | --- | --- | --- | --- | --- |
| **Viewer** | No | View approved previews only if permitted | No | No | No |
| **Template editor** | Yes, within assigned tenant/purpose | Yes | No, or depends on use-case risk | Not directly | No |
| **Template publisher** | Possibly | Yes | Yes, per approval policy | Trigger only via authorized workflow | No |
| **Tenant admin** | Per tenant policy | Yes | Yes, within tenant scope | Per sending and data permissions | Only tenant-level options |
| **Platform operator** | Per assignment | Per ops policy | Per privileged workflow | Does not view tenant PII by default | Administers engine/policy under change control |

This is an **illustrative matrix**, not a recommendation that every tenant admin should always publish. In sensitive environments, authors and approvers should be **two distinct principals**.

### 13.1. A permission decision must include full context

~~~text
allow(actor, action, template, context) when:
  actor is authenticated
  and template.tenant_id == actor.active_tenant_id
  and actor.has_permission(action, template.purpose)
  and template.policy_version is supported
  and template.capabilities subset of allowed_capabilities
  and context.data_classification <= allowed_classification
~~~

This is **policy pseudocode**, not an off-the-shelf policy language. Real conditions must be verified server-side from trusted identities; never accept self-asserted `isAdmin` or `tenantId` fields in requests as proof of authorization.

### 13.2. Permissions differ across template purposes

A **booking confirmation** template may need `customerName`, `bookingCode`, `startDate`; an **internal management report** template may need different fields. Do not build one mega-allowlist of every system field and share it across all templates.

~~~json
{
  "purpose": "booking_confirmation",
  "allowedFields": [
    "customerName",
    "bookingCode",
    "startDate"
  ],
  "allowedComponents": [
    "paragraph",
    "heading",
    "bold",
    "link"
  ],
  "allowCustomScript": false,
  "allowRawHtml": false,
  "allowNetworkHelpers": false
}
~~~

**The Policy JSON above is a conceptual example**; storage and enforcement must be controlled by the actual policy system, never allowing editors to submit a self-declared `allowedFields` object that the server blindly trusts.

### 13.3. Who is the recipient of the output?

A template may access `customerEmail` to **send an email to that specific customer**, yet must not therefore be allowed to dump an entire customer email list into output or send them to an unlisted address. Policy must separate:

- **Permission to read data** for rendering.
- **Permission to choose recipients** of notifications.
- **Permission to choose channels** such as email, SMS, PDF download, web notification.
- **Permission to embed URLs/attachments** into content.

Even with SSTI blocked, **data exfiltration via overly permissive templates** can persist. Restricting data sources and target channels is necessary.

## 14. Classifying render data by sensitivity

Do not grab `full_customer_object`, `auth_session`, `db_connection`, or `app_config` and pass them wholesale into context. Build purpose-specific DTOs.

| Classification | Example | Typical policy |
| --- | --- | --- |
| **Public** | Public company name, public event code | May render in shared templates when matching use case. |
| **Customer-specific** | Name, booking time, public transaction code for customer | Render only within right tenant/resource and send to authorized recipient. |
| **Sensitive personal** | Address, ID number, payment details | Expose only when required by purpose, with permission/consent controls and audit. |
| **Secrets** | Access tokens, session cookies, API keys, password hashes | **Never put into template context**. |
| **Internal operational** | Debug traces, connection strings, service configurations | Never expose to user-created templates; use separate ops channels if needed. |

A field named `bookingCode` can still be sensitive if it serves as an authentication or access token. **Classify based on actual usage**, not merely field names.

### 14.1. Do not let templates query arbitrary data

Avoid helpers like:

~~~text
lookupCustomer(anyId)
queryDatabase(anyQuery)
fetchUrl(anyUrl)
readFile(anyPath)
~~~

If the engine lets template authors call such helpers, template variables become a **resource-access mechanism with server privileges**. Perform queries and authorization **before rendering**, supplying a minimized DTO. If dynamic helpers are genuinely needed, each helper must enforce **explicit permissions, typed parameters, tenant scoping, timeouts, quotas, and side-effect tests**.

### 14.2. Recipient-entered data is also untrusted

For example, a customer named `<b>Test</b>` or notes containing braces resembling template syntax. These values must be treated as **text data**, never:

- re-rendered as template source in a second pass;
- trusted as safe HTML;
- turned into field/helper names;
- used as unchecked URLs/file paths;
- able to alter resource access rights.

**Never call render twice** on first-pass output merely to "substitute all remaining placeholders." That action can turn recipient data into template code in the subsequent step.

## 15. Template lifecycle: draft, validate, preview, approve, publish, render

A strong policy governs not only **template content**, but also **when a template may operate on real data**.

~~~mermaid
flowchart TD
    D["Draft / edit"] --> V["Validate schema + policy + cost limits"]
    V -->|"Fails"| R["Reject + safe error"]
    V -->|"Passes"| P["Preview with dummy / masked data"]
    P --> A{"Approval per risk tier"}
    A -->|"Rejected"| D
    A -->|"Approved"| L["Publish immutable version"]
    L --> J["Render job picks published version"]
    J --> C["Authz + DTO + tenant scoping"]
    C --> E["Isolated renderer + quotas"]
    E --> O["Encode / deliver / audit"]
    L --> B["Rollback to previously approved version"]
~~~

### 15.1. Draft

- Authors may edit content within authorized **tenant/purpose**.
- Every content change must audit who edited, when, and what kind of change.
- Drafts must not automatically become templates used for real dispatches.
- Drafts can be saved for editing, yet never rendered with production secrets or unauthorized customer data.

### 15.2. Validate

Validation should be **a deterministic and verifiable operation**, including:

1. Parse schema version.
2. Verify fields, components, helpers, partials, and URLs belong to allowlists.
3. Reject unknown keys and disallowed expressions/scripts/raw HTML.
4. Check size, depth, block/placeholder count, assets, and estimated complexity.
5. Check tenant/purpose/role.
6. Compute fingerprint of content and policy requiring approval.
7. Emit explicit error codes without leaking secrets or sensitive content.

### 15.3. Preview

Previews should use **dummy data** or controlled, authorized DTOs. If previewing with real data is required, enforce the same authorization as production rendering and mask sensitive fields where appropriate.

Never build a **less-protected preview renderer than production**. Many vulnerabilities start at `/preview` endpoints because they run unapproved drafts without quotas or with overly broad contexts.

### 15.4. Approve/publish

- Approval binds to a **specific checksum/version**, not merely template name.
- Any change to content or significant partials/capabilities **invalidates** prior approval for the new version.
- Published editions are **immutable**; edits create new versions.
- For sensitive use cases, require a reviewer distinct from the author and a two-step workflow.
- Record **approved policy version, renderer version, and capability list**.

### 15.5. Render

Workers pick only the **published version** matching the event/purpose/tenant. Before rendering, the service must:

1. Verify the actor or job identity is permitted to send/render.
2. Resolve the right tenant-owned resource.
3. Build a minimal DTO from authorized data.
4. Select the matching policy/renderer version.
5. Render with quotas and without exposing helpers with side effects.
6. Encode output for exact context; record audit, error handling, and idempotency.

### 15.6. Rollback/revoke

Provide the ability to revoke templates/versions when issues emerge:

- Never delete full audit history.
- Allow reverting to a **previously approved version**, without auto-restoring a previously rejected draft.
- Define handling for queued render jobs: whether old published versions continue or require re-checking revocation status.
- If policies change due to a critical security flaw, it may be necessary to block **even previously approved versions** until re-evaluated.

## 16. Version locking and preventing TOCTOU

**Time-of-check/time-of-use (TOCTOU)** arises if the system validates template A at one moment, yet when a worker renders it fetches **different content** under the same template ID.

Anti-pattern example:

~~~text
09:00 Validate templateId=42, content=version 7
09:01 Approve templateId=42
09:02 Editor directly modifies record templateId=42
09:03 Worker renders templateId=42 using modified content
~~~

If published content is mutable, approval no longer binds to the executed content.

### 16.1. Recommended data model

~~~text
template:
  id
  tenant_id
  purpose
  draft_id
  active_published_version_id

template_version:
  id
  template_id
  immutable_content_blob
  schema_version
  policy_version
  renderer_version
  content_hash
  approved_by
  approved_at
  published_at
  status

render_job:
  id
  tenant_id
  resource_id
  template_version_id
  purpose
  idempotency_key
  requested_by
~~~

This is a conceptual data diagram, not an official SQL schema. When workers process jobs, they use the pinned **template_version_id**, while still confirming that version has not been revoked and still meets policy. If templates reference partials or assets, lock **dependency versions** or apply dependency verification rules at render time.

### 16.2. Do not let clients select another tenant's version

Endpoints like `POST /render` accepting `templateVersionId` must check:

- Version belongs to a template/tenant/purpose the actor may use.
- Version is published/approved and unrevoked.
- Render data belongs to the right resource/tenant.
- Clients cannot swap version IDs to bypass approval by picking drafts or editions belonging to another tenant.

Missing checks here represent **broken access control**, even if the renderer is completely free of SSTI.

## 17. Service-layer policy enforcement pattern

Implementation can split into three independent layers:

- **Template repository:** stores versions, owners, statuses, and audits.
- **Policy validator:** validates schema/capability/purpose/role without rendering.
- **Renderer:** accepts only **approved AST/DSL + authorized DTO**, never raw user template strings from controllers.

Pseudo-flow:

~~~text
function publish(actor, templateId, draftVersion):
    assert authorizer.canPublish(actor, templateId)
    draft = repository.readDraft(templateId, draftVersion)
    assert draft.tenant == actor.activeTenant
    ast = policyValidator.parseAndValidate(draft.content, draft.purpose)
    assert policyValidator.dependenciesApproved(ast)
    fingerprint = hash(ast, policyVersion, dependencies)
    return repository.publishImmutableVersion(
        templateId, draftVersion, fingerprint, reviewer=actor
    )

function render(job):
    assert job.authorized
    version = repository.getPublishedVersion(job.templateVersionId)
    assert version.tenant == job.tenant
    assert not version.revoked
    assert version.purpose == job.purpose
    dto = dataProvider.getAuthorizedFields(job.resourceId, job.tenant, version)
    return renderer.render(version.ast, dto, limits=policyFor(version))
~~~

This is **architecture-oriented pseudocode**. In real implementations, permission checks/transactions/idempotency/error handling must sit at exact boundaries. Specifically, **job.authorized** must not be a raw boolean pulled from a client-writable queue; job permissions must be established/verified by the server.

### 17.1. Do not allow security options as client-declared fields

~~~json
{
  "template": "...",
  "sandbox": false,
  "allowRawHtml": true,
  "allowNetwork": true,
  "tenantId": "another-tenant"
}
~~~

These fields must never govern runtime policy. Decisions on sandboxing, allowed helpers, tenants, and render data belong to **server-side policy**, not metadata attached to templates by editors.

## 18. Quotas: from template size to render counts

Even templates without code-execution rights can cause resource issues: excessive blocks/partials, numerous valid loops, ballooning output, or bulk repeated renders.

| Cost source | Risk | Control example |
| --- | --- | --- |
| Template input | Huge content | Byte limit and block/placeholder count limit. |
| AST/DSL | High depth, nested objects | Depth/node-count limits, fail closed. |
| Loops/lists | Large item counts | Item limits per field/purpose, pagination/capping. |
| Partials/includes | Deep include chains or cycles | Depth limit, cycle detection, version pinning. |
| Output | Massive HTML/email/PDF | Output byte limits, streaming or truncation per policy. |
| Assets | Huge images/files, decompression bombs | Asset size/type/dimension quotas. |
| Engine CPU | Expensive filters or expressions | Operation counts, timeouts, CPU quotas. |
| Worker memory | Allocating many objects/strings | Memory/container limits. |
| Batch sends | Spam or excessive dispatching | Rate limits, recipient quotas, idempotency. |

**Do not hardcode one universal quota across every product**; real limits should reflect load analysis, output types, and SLAs. However, **finite bounds must exist**, especially for structures users can nest or loop.

### 18.1. Timeouts are not the sole control

A synchronous function inside the same process may not respond to mid-flight cancellation if only an external timer is set. For complex template engines, consider **killable dedicated workers**, process/container-level quotas, operation/AST limits, and error cleanup.

### 18.2. Avoid caching without tenant/policy separation

If caching compiled or rendered outputs, cache keys should account for:

- Tenant/purpose/immutable template version;
- Policy/renderer version and dependencies;
- Output type (HTML/plain text) and locale;
- Personal data if caching output too, with matching ACLs/TTLs.

Never reuse output holding tenant A's PII for tenant B merely because two templates share the same name or source text. Caching must never bypass authorization checks.

## 19. Policy testing via capability matrices

Good tests do not merely send a few expression-like strings and watch for errors. They must prove **every out-of-contract capability is denied** while permitted features continue working.

| Test case | Input or action | Invariant to verify |
| --- | --- | --- |
| Valid text | Insert text with quotes, braces, Unicode | Renders as data, unexecuted. |
| Valid placeholder | `customerName` | Pulls right granted field, context-encoded. |
| Unlisted placeholder | `internalSecret` or disallowed object path | Rejected at validation/publish, context unexposed. |
| Template expression | Syntax calling functions/attribute traversal outside DSL | Never fed into high-capability interpreter. |
| Raw HTML | Tags, event attributes from editor | Converted to text or rejected per policy, no JS execution. |
| Invalid URL | Scheme/host outside allowlist | Rejected, no link created or out-of-policy fetch. |
| Cross-tenant partial | Parent A includes partial B | Denied; reads no data/resources of B. |
| Include cycle | A → B → A | Rejected per cycle/depth policy. |
| Large loop | List exceeding quota | Halts cleanly; no resource exhaustion. |
| Draft preview | Editor lacking publish rights | Previews only dummy/authorized data, no real dispatch. |
| Approve then edit | Draft modified post-approval | New version unapproved; old published version immutable. |
| Revoked version | Worker gets job pinned to revoked version | Enforces revoke policy cleanly, never runs flawed version silently. |
| Cross-purpose template | Using internal report template for public email | Rejected due to purpose/capability mismatch. |
| Cross-tenant data | Template A renders resource B | Denied even when placeholders are valid. |
| Output with script-like text | `customerName` holds markup | Encoded as text, produces no active HTML. |
| Nested token data | Field value holds `{{anotherField}}` | Does not recursively render data as source. |
| Stored template | Template from DB/queue | Version/policy validated at sink; raw content untrusted. |
| Error handling | Template missing field or parser error | Leaks no stack traces, secrets, or PII. |

### 19.1. Unit tests for structured renderers

Based on `validate_parts` and `render_paragraph_html` in Section 7:

~~~python
def test_structured_renderer():
    parts = [
        {"kind": "text", "value": "Hello "},
        {"kind": "field", "name": "customerName"},
    ]
    data = {"customerName": "<Admin>"}

    assert render_paragraph_html(parts, data) == (
        "<p>Hello &lt;Admin&gt;</p>"
    )

    for bad_parts in (
        [{"kind": "field", "name": "secretToken"}],
        [{"kind": "script", "source": "not allowed"}],
        [{"kind": "text", "value": "", "extra": 1}],
    ):
        try:
            render_paragraph_html(bad_parts, data)
            raise AssertionError("Unexpected template accepted")
        except ValueError:
            pass
~~~

The unit test checks **blocking out-of-schema constructs** and escaping HTML text. Integration tests remain necessary for tenant auth, version publishing, workers, and real browser/PDF renderers.

### 19.2. Unit test against recursive rendering

~~~python
def test_plain_text_is_not_re_evaluated():
    source = "Customer: {{customerName}}"
    values = {
        "customerName": "{{bookingCode}}",
        "bookingCode": "B-001",
    }
    result = render_plain_text(source, values)
    assert result == "Customer: {{bookingCode}}"
~~~

This is an essential invariant: **data inserted into output does not turn into template source on a second evaluation pass**.

### 19.3. Integration test for approvals and versioning

~~~text
Arrange:
  - Tenant A has approved and published template version 1.
  - Editor has edit permission but lacks publish permission.
  - Tenant B has separate templates and data.
Act:
  - Editor A creates version 2.
  - Calls preview of version 2 with dummy data.
  - Editor tries rendering version 2 with real customer data.
  - Worker receives job for version 1.
  - Caller A tries using template version belonging to tenant B.
Assert:
  - Version 2 is not dispatched for real prior to approval.
  - Version 1 retains its approved immutable content.
  - Cross-tenant usage is denied.
  - Preview exposes no unauthorized customer data.
  - Audit logs actor, version, decision, and outcome.
~~~

### 19.4. Testing with real engines and clients

When using a third-party template engine or HTML-to-PDF renderer, run integration tests on the **exact deployed version**:

- Does the parser/engine load includes from filesystem/network?
- Do preview and production share identical sanitizer/escape policies?
- Do browser/email/PDF clients interpret output differently?
- Does the sandbox restrict attributes/helpers as expected?
- Do quotas stop templates with large loops/outputs?
- Does any "internal" render API bypass the validator?

Proving safety never requires executing dangerous payloads in production. Test in isolated environments with dummy data and observe **whether forbidden capabilities are ever reached**.

## 20. Code review: tracing template source and data provenance

A helpful review flow:

~~~text
Sources:
  editor UI / API / import / database / queue
       |
       v
  schema + author permission
       |
       v
  template version store
       |
       v
  validator / compiler / policy
       |
       v
  published version + dependency lock
       |
       v
  worker render with authorized DTO
       |
       v
  output encoding / destination authorization
~~~

Places to check in code:

1. Where are `render_template_string`, `Template(source)`, `from_string`, or equivalents called with **client-originating sources**?
2. Are there internal paths bypassing approval/sandboxes by calling the renderer directly?
3. Does template context hold `request`, `session`, `config`, `db`, ORM models, or helpers with side effects?
4. Are `safe`/`Markup`, disabled autoescaping, or raw HTML used broadly?
5. Can asset/include URLs point to cross-tenant resources or internal networks?
6. Is the template/partial version used at render time genuinely **an approved version**?
7. Is inserted data ever passed into a second render call?
8. Are there quotas for AST/depth/loops/output and can workers be terminated?
9. Do `preview`, `send-test`, and `generate-pdf` share the exact same policy as publish/render?
10. Are all permissions verified server-side, rather than trusting client-sent role/tenant metadata?
11. Can email outputs inject unintended headers/recipients?
12. Is there cross-tenant caching or logging of template sources holding sensitive data?

**Do not search solely for literal engine names.** A wrapper like `renderRichEmail(...)` might internally compile template source with broad privileges; reviewers must follow paths all the way to sinks and inspect **both data flows and actual engine configuration**.

## 21. Monitoring, auditing, and incident response

### 21.1. Events to log

- Create, edit, delete drafts;
- Validation pass/fail with policy codes;
- Preview requests (without logging raw PII);
- Approve/publish/revoke/rollback;
- Render jobs with tenant, purpose, template version, renderer/policy version;
- Delivery/receipt outcomes with error codes and limits;
- Decisions denying helpers, fields, assets, URLs, or quotas;
- Anomalous activity: bulk sends, huge outputs, repeated consecutive parser errors.

Logs must follow **data minimization**: exclude tokens/secrets, raw sensitive customer data, or full rendered HTML from ordinary logs. When viewing logs in dashboards, encode appropriately for the display context as well.

### 21.2. Alert signals

| Signal | What may need investigation |
| --- | --- |
| Abnormal surge in preview requests | Probing engine/field capabilities or resources. |
| Repeated unknown field/helper errors | Author probing policy boundaries or UI/config mismatch. |
| Cross-tenant include attempts | Authorization flaw or intent to reach another tenant's resources. |
| Output spike | Template producing content beyond expected cost. |
| Render using unpublished version | Workflow flaw or race condition. |
| Network/file access from renderer | Misgranted capability or unsealed sandbox. |
| Repeated edits post-approval | Broken version-locking workflow. |

A validation error does not by itself prove an attack; correlate actor, recent changes, and runtime events. Yet **detection** does not replace prevention at the renderer.

### 21.3. Upon detecting SSTI or template policy bypass

1. Identify affected template ID/version, tenant, actor, engine/runtime, and policies.
2. Block continued use of the **dangerous version** or suspend the abused capability.
3. Assess whether the renderer accessed the filesystem, network, secrets, or cross-tenant data.
4. Review privileges granted to template contexts/helpers and sent outputs/destinations.
5. Fix root cause: replace raw template source with restricted DSLs or isolate/narrow the engine.
6. Audit other published templates sharing the same flawed capability/partial.
7. Add regression tests for bypasses, version tampering, cross-tenant access, and side effects.
8. Restore using approved versions and patched policies; monitor anomalous events post-remediation.

If evidence suggests secrets or unauthorized resources were accessed, coordinate with the organization's incident response process to evaluate impact and handle credential/data exposure. Do not infer blast radius solely from a parser error string.

## 22. Common misconceptions

**"This template was created by a paying customer so it can be trusted."** Commercial status or login state does not mean permission to run code with backend privileges. Restrict capabilities and data.

**"Just enable autoescape and SSTI is gone."** Autoescape targets HTML output; it does not restrict server-side function/helper/property access.

**"Using Jinja2 sandbox lets us run any template."** Sandboxes reduce some capabilities yet still depend on version/context, extensions, runtime quotas, and configs. For simple placeholders, narrow DSLs remain better.

**"Blocking a few keywords like import, __class__ is enough."** Syntax blacklists on powerful engines easily miss bypasses; restrict grammar/capabilities by design.

**"Banning HTML scripts prevents templates from leaking data."** Placeholders accessing PII or unauthorized URLs/recipients can still leak data.

**"Tenant admins can view all service configs."** Tenant admin rights do not equal platform operator/backend rights; context requires data minimization.

**"Drafts can preview with real data because they aren't published yet."** Preview is an execution path; it needs permissions and policies matching rendering, preferring dummy data.

**"Once a template ID is approved, all edits remain approved."** Approval must bind to immutable versions/content hashes and dependencies.

**"Blocking raw HTML always solves all injections."** Server-side template engines, URL resource loading, expression helpers, and downstream SQL/commands remain distinct sinks.

**"A syntactically valid template is safe."** Valid schema syntax does not prove the actor has rights to publish, use fields, send to recipients, or render another tenant's resources.

**"With CSP, PDF/email renderers are protected too."** CSP is a browser policy in applicable environments; PDF/email resource loading and HTML parsing differ and need dedicated policies.

**"Limiting render duration is enough against resource abuse."** Node counts, loop depth, output bytes, memory, process limits, and batch quotas are also needed.

**"Data saved in the database is trusted."** Drafts/partials/sources from storage can still originate from users and must verify versions/policies at render time.

**"Logicless template engines carry zero risk."** Even without arbitrary code eval, partials/helpers, data fields, URLs, HTML outputs, permissions, and resources still need control.

**"If a field name is allowlisted, any recipient may view it."** Field allowlists must combine with actor, purpose, tenant, target, and destination authorization.

## 23. Pre-merge policy checklist

1. **Purpose:** What use case does the template serve? Does it need HTML or only plain text?
2. **Capability tier:** Was the lowest customization tier meeting product needs chosen?
3. **Authoring permission:** Which tenant/role does the author belong to, and are they authorized for that template ID?
4. **Schema:** Are there versioning, field/component allowlists, rejection of unknown nodes and raw code?
5. **Data contract:** Does the renderer receive strictly minimal DTOs, exposing no ORM/request/config/secrets?
6. **Field-level policy:** Does each field enforce permissions by purpose, tenant, recipient, and data classification?
7. **Helpers/filters:** Are helpers with file/network/DB side effects forbidden or strictly bounded?
8. **Partials/includes:** Are there catalogs, same-tenant checks, version locks, and cycle/depth limits?
9. **Assets/URLs:** Are scheme/origin/SSRF/file-loading controls enforced for the renderer?
10. **HTML context:** Do text, attributes, URLs, CSS, and JS have separate encoding/sanitization policies?
11. **Preview:** Does it use dummy/masked data and enforce the same policies/quotas as production?
12. **Approval:** Are draft/approved/published separated, with reviewers and audits per risk tier?
13. **Versioning:** Does approval bind immutable content hashes, policy versions, and dependency versions?
14. **TOCTOU:** Do workers render exact published versions and check revocations?
15. **Quotas:** Input bytes, AST/depth, loops/includes, output, time, CPU/RAM, batch sends?
16. **Tenant auth:** Prevented from selecting another tenant's templates/versions/resources/destinations?
17. **Sandbox:** If strong engines are needed, have sandbox/runtime/version and privilege restrictions been assessed?
18. **No second pass:** Is post-substitution data prevented from being re-interpreted as template source?
19. **No fallback:** Do DSL parser errors reject instead of auto-switching to a stronger engine?
20. **Error handling:** Do errors withhold stack traces, secrets, or raw context data?
21. **Audit:** Are actors, versions, decisions, and outcomes logged with minimal data?
22. **Tests:** Checked SSTI-like syntax, HTML/URL, cross-tenant, partial cycles, approval bypass, and side effects?
23. **Revocation:** Is there a way to disable flawed capabilities/versions and handle queued jobs?
24. **Dependencies:** Are engines, sanitizers, PDF renderers, and extensions updated/tested per version?
25. **Other sinks:** Is template output checked before entering SQL, shell, email headers, AI tools, or HTML DOM?

## 24. Self-assessment questions

**Question 1.** An editor only needs to substitute customer names in emails. Should `Template(userSource).render(fullCustomerObject)` be used?

**Answer:** No. That grants capabilities exceeding need: template source can use engine syntax and broad context holding extensive data. Use placeholders or a restricted DSL, supply a narrow DTO, and encode output per context.

**Question 2.** Does autoescape in Jinja2 stop templates from calling helpers or accessing sensitive objects?

**Answer:** No. Autoescape protects specific HTML output contexts, not engine capability policies. Sandboxing/configuration, minimal context, helper allowlists, authorization, and quotas are needed; for simple use cases drop strong engines altogether.

**Question 3.** Why must approved versions be immutable?

**Answer:** To prevent TOCTOU: content validated/approved must be the exact content workers render. Any edit creates a new version that must go through the appropriate approval flow again.

**Question 4.** A syntactically safe template inserts `customerEmail` into an email sent to an external address. Is this SSTI?

**Answer:** Not necessarily. That can be **data leakage or an authorization/destination policy flaw**. Check who may view data, purpose, and recipients independently of syntax protection.

**Question 5.** Why must placeholder values not be rendered a second time as template source?

**Answer:** Because values like `{{anotherField}}` inside a customer name must stay in their role as data. Re-rendering can turn untrusted data into template syntax at the second sink.

**Question 6.** Can previews of unapproved drafts run on production user data?

**Answer:** By default, use dummy or masked data. If viewing real data is permitted, enforce authorization and restrictions equivalent to real rendering; previews must never bypass sandboxes/quotas.

**Question 7.** A template builder allows images from arbitrary URLs, and the server fetches images to generate PDFs. What protections beyond anti-SSTI are needed?

**Answer:** SSRF defenses, URL allowlists, DNS/redirect/network controls, download quotas, asset policies, and renderer sandboxing. Encoded HTML templates can still trigger resource loading if the PDF engine allows it.

**Question 8.** When should template policy treat code execution as a separate product?

**Answer:** When requirements genuinely allow users to write scripts/templates capable of calling arbitrary functions or running general logic. Then an isolated code-execution architecture with capabilities, quotas, permissions, auditing, and release management is needed — never mixed into ordinary email template editors.

## 25. Key takeaways

**A user-created template policy is not merely filtering dangerous characters from template text.** It is a **contract bounding capabilities and privileges**: who may author, what purpose templates serve, which syntax/components/helpers are permitted, which data may be read, to whom output is sent, which versions are approved, and with what resources/privileges rendering runs.

Prefer **plain text placeholders or structured DSLs** over compiling raw template source in a powerful engine. If a template engine is needed, enforce capability allowlists, verified sandboxes/hardening, minimal context DTOs, contextual autoescape/encoding, resource policies, and quotas. Every template should flow through **draft → validate → preview → approve → immutable publish → authorized render → audit/revoke**, tested for cross-tenant access, second-order template interpretation, and side effects. Module-wide principle: **untrusted data must never independently dictate executable syntax, access privileges, or resources an interpreter is allowed to use**.
