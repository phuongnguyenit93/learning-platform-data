# Passing Secrets into Templates: The Anti-Pattern That Exposes Credentials During Rendering and How to Design Safely

> **Chapter:** Anti-patterns  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing untrusted data from being interpreted as execution syntax across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; applying parameterization, output encoding, testing, and context-aware defenses.  
> **Lesson:** *Passing Secrets into Templates* — why placing passwords, access tokens, API keys, sessions, signing keys, service credentials, or full configs containing secrets into template contexts/sources/helpers is an especially dangerous anti-pattern alongside SSTI, XSS, serialization mistakes, logs, or caches.  
> **Scope:** All secrets, addresses, and resource names in examples are synthetic. Never insert real secrets into tests, logs, or prompts to demonstrate risk. This lesson targets defensive design and remediation, not credential theft.

## Learning Objectives

After this lesson, learners will be able to:

1. Spot a **secret-bearing context** even when a template currently renders only harmless fields.
2. Trace paths from untrusted data sources to template engines, and onward to HTML, emails, PDFs, logs, caches, and browsers.
3. Explain why **SSTI, expression injection, sandbox escapes, object introspection, and helper misuse** can expose secrets preloaded into the render environment.
4. Distinguish **template source** (application-owned syntax), **template data** (variables to display), and **privileged capabilities** (signing, sending, querying, calling APIs).
5. Build allowlisted view models/DTOs containing strictly approved display data—never passing domain entities, service containers, requests, environments, or global configs into templates.
6. Design secret access with **least privilege**, routing through backend services/credential brokers and operation-specific APIs rather than letting renderers read raw keys/tokens.
7. Secure secondary egress paths: SSR hydration JSON, hidden DOM fields, HTML attributes, email headers, PDF metadata, logs, exceptions, cached fragments, and LLM/tool contexts.
8. Establish policies when genuinely rendering a **one-time code or sensitive link**: scope, TTL, recipient, delivery channel, no logging, no caching, and minimized disclosure.
9. Write tests verifying **secrets are absent from contexts, rendered output, serialization, caches, and tool calls**, including positive controls and cross-tenant fixtures.
10. Plan incident response when a template can reach secrets: containment, source tracing, risk-based rotation/revocation, reviewing issued artifacts, and regression testing.

## 1. What Is the "Passing Secrets into Templates" Anti-Pattern?

This **anti-pattern** occurs when an application supplies **confidential information or an object capable of accessing secrets** to a rendering/template environment even though the template's only job is generating presentation output. Exposed items may include:

- API keys, OAuth access tokens, refresh tokens, webhook signing secrets.
- Passwords, database connection strings with credentials, SMTP passwords.
- Session cookies/session objects, internal service tokens, service-account keys.
- Private signing/decryption keys, JWT signing keys, cloud credentials.
- Secret-store clients/Vault handles authorized to fetch multiple secrets.
- `request`, `app`, `config`, `settings`, `container`, or domain objects holding secrets in nested properties.
- Callbacks/helpers such as `getSecret(name)`, `signAnything(data)`, or `httpRequest(url)`.
- Debug dumps of application contexts, exceptions, or environment variables.

Example:

```python
# DO NOT DO THIS: config containing credentials passed into render context.
context = {
    "display_name": profile.display_name,
    "config": {
        "site_title": "My Portal",
        "smtp_password": smtp_password,
        "payments_api_key": payments_api_key,
    },
}
return render_template("profile.html", **context)
```

Even though `profile.html` currently renders only `display_name`, secrets **remain inside the data space reachable by the renderer**. Template edits, extensions/filters, debug settings, object traversal, or output bugs can open leak paths later.

**Rule:** data must never be granted to a component that does not need it. **Output escaping cannot protect a secret that should never have been renderable.**

### 1.1. Secrets Can Leak Without SSTI

A template author inadvertently writes `{{ config.payments_api_key }}`, a framework serializes the entire context into HTML hydration state, or a template error page dumps objects—any of these leaks data even when attackers **do not control template source**.

### 1.2. SSTI Amplifies the Anti-Pattern

When users influence part of a template source or expression, the engine may evaluate text as code/expressions. If secrets already sit in context, attackers do not need to acquire new secret-access rights: they only need a way for the template to **read and emit the value to a sink**. Exact reachability depends on engine, sandboxing, object exposure, and version—do not assume arbitrary property access everywhere, yet eliminate secrets from context up front.

### 1.3. The Lesson Is Not "Never Use Secrets in the Backend"

Backends naturally need tokens to call providers or keys to sign outputs. The mistake is **placing raw secrets inside a compiled/rendered presentation context that can flow to output**, instead of isolating them behind narrow backend capabilities.

## 2. Distinguishing Secrets, Sensitive Data, and Public Data

| Category | Example | Pass into Template? |
|---|---|---|
| Public display data | Product names, public titles | Yes, via typed/authorized data models and output encoding |
| Personal data | Usernames, billing emails | Approved fields only, matching recipient/tenant and retention |
| Credential secrets | Access/refresh tokens, API keys, DB passwords | **No**, never in template context/source |
| Cryptographic secrets | Private keys, HMAC keys, encryption keys | **No**; backend signer/crypto services only |
| Session secrets | Session IDs, cookie tokens, bearer tokens | **No** in HTML/email/cache/logs |
| One-time challenge values | OTPs, email verification links/tokens | Controlled exception when delivery to the right recipient is the task |
| Public identifiers | Public OAuth client IDs, public API base URLs | Permitted if classified and credential-free |
| Derived status | `isPaymentConfigured`, `hasVerifiedEmail` | Strongly preferred over raw secrets/configs |
| Signed artifacts | Backend-generated short-lived signed URLs | Only when actor/recipient authorized and TTL/scope fit |
| Privileged objects | `secretsManager`, `request.user.session` | **No**; indirect traversal is also risky |

**Do not rely on field-naming heuristics** like "anything containing `key` is secret": a public key may be public, while a URL carrying a signed query token is sensitive. Classify based on **granted capability and disclosure impact**.

### 2.1. Secrets Hide Inside Seemingly Harmless Structures

URLs with `?token=...`, connection strings, crash dumps, serialized SDK clients, or custom HTTP headers often embed credentials. Passing "serverConfig" just to render a hostname may expose `Authorization` or `clientSecret` on sibling properties.

### 2.2. Sensitive Data Differs from Login Secrets

A customer report might contain zero API keys yet still must never leak across tenants. **Minimal DTOs, object authorization, and output controls** apply to both personal data and secrets; rotation/revocation applies only to revocable credentials—you cannot "rotate" an exposed home address or transaction history.

### 2.3. Secrets vs Capabilities

Ask: *does the renderer need the raw token, or merely the display result of an authorized operation?* To show "provider connected," let the backend compute `isConnected: true` without passing the token. To provide a signed download link, have a dedicated backend signer return only a resource-, TTL-, and recipient-scoped URL.

## 3. Threat Model and Trust Boundaries

### 3.1. Risky Dataflows

```mermaid
flowchart TD
    A["User / CMS / webhook / third-party data"] --> B["HTTP or worker input parser"]
    B --> C["Application service and authorization"]
    C --> D["View model / template context builder"]
    E["Secret store / environment / config"] -.-> F["Privileged backend services"]
    F --> C
    D --> G["Template renderer"]
    G --> H["HTML / email / PDF / JSON / logs"]
    H --> I["Browser / recipient / cache / external services"]
    J["Anti-pattern: raw secrets or privileged object"] -.-> G
    K["Defense: minimal DTO and no secret object"] -.-> D
```

The warning edge shows what to **eliminate**, not a normal flow. Whenever secrets enter `G`, every downstream output, helper, and plugin exposed to `G` requires auditing.

### 3.2. Actors Who Can Influence Outcomes

- End users supplying names, comments, or preview inputs.
- Tenant admins authorized to edit custom templates yet barred from platform API keys.
- CMS/repo contributors editing templates or partials.
- Third parties shaping webhook/ticket payloads.
- Developers accidentally adding debug output or logging context.
- Attackers exploiting SSTI, XSS, or misconfigured extensions.
- Workers or LLM agents reading rendered template output and forwarding it to other tools.

**Being an internal collaborator or tenant admin does not confer access to server credentials.**

### 3.3. Assets and Impact

| Asset | Impact If Exposed | Protective Boundary |
|---|---|---|
| DB password | DB access under service privileges | Backend secret broker, DB IAM/network |
| Cloud service credentials | Resource compromise, data read/write | Workload identity, scoped tokens, isolation |
| OAuth refresh token | Re-minting access tokens | Dedicated token service, encrypted storage, revocation |
| HMAC/JWT signing key | Forged artifacts/tokens within key authority | Trusted signer, rotation, algorithm/key policies |
| Session token | Session hijacking within scope | `HttpOnly`/`Secure` cookies, session stores; never rendered |
| SMTP/provider API token | Sending messages as the app | Send adapter, recipient policies, quotas |
| Internal data/PII | Cross-tenant disclosure/privacy impact | ACLs, typed view models, output/cache scoping |
| Secret-store client | Reading unrelated secrets | Never expose objects/capabilities to templates |

### 3.4. From Data to Syntax

Values like `{{ 2 + 3 }}`, `<script>`, or `O'Connor` are **valid field data depending on context**. Risk arises if the app **compiles names as templates**, **drops them unencoded into raw HTML**, or **concatenates them into SQL/shell**. Each interpreter needs its own defenses; **keeping secrets out of context** stands independent of data encoding.

## 4. Commonly Overlooked Leak Paths

### 4.1. Direct Rendering

A template prints `{{ config }}` or iterates object keys. Even with autoescaping enabled, escaped values still **disclose as text**. Escaping protects markup semantics, not confidentiality.

### 4.2. Debug and Exception Output

Template errors can print context variables to debug toolbars, stack traces, or application logs; staging might serve HTML debug pages while still connecting to real credentials. Log only error codes, source IDs, and minimal metadata—never full contexts/source.

### 4.3. SSR / Hydration State

Server-side rendering frameworks frequently serialize client state into `<script type="application/json">` or bootstrap props. Fields hidden in the UI still sit inside the HTML/response body for any recipient to inspect. **Hiding via CSS never secures secrets.**

### 4.4. HTML Attributes and Hidden Inputs

Values in `type="hidden"`, `data-token`, or `meta` tags remain accessible to browsers, devtools, extensions, and page scripts per browser security rules. Never embed backend tokens in the DOM even when visually hidden.

### 4.5. Emails, PDFs, and Exports

Emails get forwarded and archived; PDFs carry metadata and attachments; exports linger in object storage/CDNs. Values bound into templates survive inside emitted artifacts long after the request finishes.

### 4.6. Caches and Tenant Isolation

Compiled or rendered fragment caches can retain secrets or private HTML. If cache keys lack tenant/actor/resource scope, Tenant A's content gets served to Tenant B. Independently audit cache size, TTL, and authorization.

### 4.7. Logs, Traces, Metrics, and APM

Logs may capture rendered HTML, template contexts, or exception locals. Traces may capture email/API payloads; metric labels may record query strings holding tokens. Apply **data minimization, redaction, access controls, TTLs**, and structured logging.

### 4.8. Tool Outputs and LLM Contexts

Secrets inside HTML/PDF/JSON responses can be ingested by an agent/LLM as tool output and relayed into emails, network calls, or summaries. **Prompt-injection screening never replaces keeping secrets out of source**; tool executors must also verify actor/resource/egress authorization.

## 5. Severity Levels of "Passing Secrets into Templates"

| Level | Example | Problem |
|---|---|---|
| Raw secret field | `{"api_key": secret}` | Renderer directly holds the value |
| Config object | `{"config": app_config}` | Likely carries nested credentials |
| Domain/service object | `{"user": orm_user, "svc": service}` | Lazy relations and privileged methods |
| Environment namespace | `{"env": os.environ}` | Broad exposure of secrets/paths/tokens |
| Request/session object | `{"request": request}` | Cookies, headers, session metadata |
| Secret accessor helper | `get_secret(name)` | Grants template secret-fetching capability |
| Powerful general helper | `sign(data, key_id)`, `fetch(url)` | Capability abuse and exfiltration |
| Error/debug context | `locals()`, full exceptions | Diagnostic leakage |
| Pre-rendered partials | HTML/JSON fragments with tokens | Secrets persist in output/cache |
| Client hydration state | Serialized app state carrying credentials | Exposed in responses even if unrendered in UI |

### 5.1. "Not Printing It" Is Insufficient

Even when secrets sit unused in context today, **exposure risk persists** across engine extensions, future template edits, debug handlers, introspection, and methods. View safety cannot rest solely on one test's HTML output.

### 5.2. "Engine Sandboxes" Are Insufficient

Sandboxes restrict attribute lookups/callables depending on engine and version, yet:
- Secrets placed in context can still leak via **permitted lookup paths**.
- Server-exposed helpers can return secrets or open network calls.
- Resource bounds/DoS remain separate issues.
- Upgrades/config tweaks can shift default sandbox behavior.

Design properly by **withholding secrets and privileged objects first**, then layering sandboxes, output encoding, testing, and process isolation.

### 5.3. "User Can Edit Templates" Is Not Automatically a Bug

Letting tenant admins design email templates is a valid feature. Yet **layout-authoring permission does not grant platform-secret visibility**. Separate tenant-scoped template authoring, operator-owned templates, code deployments, and backend service privileges.

## 6. Design Principle: Templates Receive Only Display-Approved Data

### 6.1. Minimal View Models, Not "Trusted" Entities

Never pass whole `User`, `Account`, `Settings`, or `PaymentGatewayConfig` objects into render contexts. Construct **output-specific DTOs** holding only approved fields:

```text
Domain/service object
  id
  tenant_id
  email
  display_name
  password_hash
  refresh_token
  billing_api_secret
  internal_notes
  roles
          |
          | explicit projection + authorization
          v
ProfileCardView
  display_name
  public_handle
  is_verified
```

Permissions and **output contracts** dictate fields—never an ORM default serializer "minus a couple sensitive columns."

### 6.2. Explicit Allowlists Over Denylists

**Avoid:**

```python
# When a domain entity gains a new field, it can leak automatically.
profile_data = user.__dict__.copy()
profile_data.pop("password_hash", None)
render("profile.html", **profile_data)
```

Fields like `refresh_token`, `api_key`, or newly added columns slip straight through. Denylists fail to keep pace with schema evolution.

**Prefer:**

```python
profile_view = {
    "display_name": user.display_name,
    "public_handle": user.public_handle,
    "is_verified": user.email_verified_at is not None,
}
render("profile.html", **profile_view)
```

This enforces **positive field mapping**. Even allowlisted fields still require data classification and object-level authorization—for instance, exposing email only when business rules allow.

### 6.3. Separate Authentication Data from Display Data

Handlers may read `actor.session` to authenticate callers, whereas templates need only `actor.display_name` or status flags. Keep identity/tokens in the **trusted service layer** and hand templates credential-free projections.

### 6.4. Least Privilege Extends Beyond Context

Alongside minimal DTOs:
- Never register `getSecret`, `readFile`, or arbitrary network/DB helpers in template environments.
- Never mount unnecessary secrets/credentials inside renderer processes.
- Never inject secret-provider clients into global template contexts.
- Restrict template engines to approved template sources/partial names.
- Prevent template authors from modifying server policies, filters, or helpers.
- Never cache, log, or email outputs by default without scoping.
- Enforce service authorization over resources and recipients **before** rendering/sending.

### 6.5. Different Outputs Cross Different Trust Boundaries

| Output | What Do Public Values Still Need? | What About Secrets? |
|---|---|---|
| HTML text | HTML text escaping/autoescape | Never output raw secrets |
| HTML attribute | Attribute-safe serialization, scheme checks | Never put tokens in attributes |
| JavaScript/SSR | Context-safe JSON serialization and HTML parser guards | Keep credentials out of bootstrap state |
| Email | Recipient/scope policies, body encoding, anti-forwarding awareness | Controlled one-time exceptions only |
| PDF | Render isolation, metadata/attachment/access controls | No platform secrets |
| JSON API | Typed response field allowlists | Do not echo access/refresh tokens outside auth protocol design |
| Logs/traces | Redacted structured events | Never log secrets or raw template contexts |
| Cache | Tenant/actor scope, TTL, cache policies | Never cache secret-bearing fragments |

### 6.6. Make "Never Render Secrets" an Explicit Invariant

Sample architectural requirement:

> Across every public/tenant UI route and template, the render context includes solely classification-approved fields for that recipient; zero raw credentials, privileged objects, or secret-fetching capabilities exist in the template environment.

Verify this invariant via **types/contracts, context-capture tests, output-scan tests, and environment audits** rather than comments alone.

## 7. Python Example: Separating Secret-Bearing Entities from Template DTOs

The snippets below belong inside an **isolated synthetic test module** making zero network or secret-store calls. Sentinel values are fictional test tokens, not real credentials.

### 7.1. Sensitive-Data Entity

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class AccountRecord:
    account_id: str
    tenant_id: str
    display_name: str
    public_handle: str
    is_verified: bool
    refresh_token: str
    payment_api_secret: str

@dataclass(frozen=True)
class AuthenticatedActor:
    user_id: str
    tenant_id: str

@dataclass(frozen=True)
class PublicCardView:
    display_name: str
    public_handle: str
    is_verified: bool
```

`AccountRecord` acts as an **anti-pattern fixture**. Production systems should usually store secret-store/credential-broker references rather than keeping raw tokens inline on domain entities, shrinking secret fan-out.

### 7.2. Explicit Field Projection

```python
class AccessDenied(Exception):
    pass

def build_public_card(
    actor: AuthenticatedActor,
    record: AccountRecord,
) -> PublicCardView:
    if actor.tenant_id != record.tenant_id:
        raise AccessDenied("CROSS_TENANT_ACCESS")

    # Never use vars(record), asdict(record), or record.__dict__.
    return PublicCardView(
        display_name=record.display_name,
        public_handle=record.public_handle,
        is_verified=record.is_verified,
    )
```

This tenant check is minimal; real systems enforce owner/record-level policies per page visibility and ensure services **load authorized records** rather than trusting client-supplied tenant/owner IDs.

### 7.3. Rendering a Server-Owned Template

```python
from jinja2 import Environment, DictLoader, StrictUndefined, select_autoescape

templates = Environment(
    loader=DictLoader({
        "card.html": (
            "<article>"
            "<h2>{{ display_name }}</h2>"
            "<p>@{{ public_handle }}</p>"
            "<span>{{ 'verified' if is_verified else 'unverified' }}</span>"
            "</article>"
        ),
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_public_card(view: PublicCardView) -> str:
    context = {
        "display_name": view.display_name,
        "public_handle": view.public_handle,
        "is_verified": view.is_verified,
    }
    return templates.get_template("card.html").render(**context)
```

Two key notes:
- `DictLoader` and template IDs belong strictly to the backend, accepting no user-controlled template source.
- `autoescape` protects HTML output, yet **the reason secrets stay safe** is that the view model **never receives secrets**.

### 7.4. Test Asserting Secret Sentinels Never Reach Output

```python
def make_record():
    return AccountRecord(
        account_id="acct_1",
        tenant_id="tenant_A",
        display_name="O'Connor & <b>Trà</b>",
        public_handle="tra-demo",
        is_verified=True,
        refresh_token="SENTINEL_REFRESH_TOKEN_NOT_REAL",
        payment_api_secret="SENTINEL_PAYMENT_SECRET_NOT_REAL",
    )

def test_public_view_never_receives_secret():
    actor = AuthenticatedActor("user_A", "tenant_A")
    record = make_record()
    view = build_public_card(actor, record)

    assert not hasattr(view, "refresh_token")
    assert not hasattr(view, "payment_api_secret")
    assert vars(view) == {
        "display_name": record.display_name,
        "public_handle": record.public_handle,
        "is_verified": True,
    }

def test_render_does_not_emit_secret():
    actor = AuthenticatedActor("user_A", "tenant_A")
    html = render_public_card(build_public_card(actor, make_record()))

    assert "SENTINEL_REFRESH_TOKEN_NOT_REAL" not in html
    assert "SENTINEL_PAYMENT_SECRET_NOT_REAL" not in html
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html
```

These tests verify both `PublicCardView` shape and rendered HTML. Checking output alone could miss unused secrets sitting inside context; both assertions work together.

### 7.5. Cross-Tenant Test

```python
def test_cross_tenant_account_is_not_renderable():
    actor = AuthenticatedActor("user_B", "tenant_B")
    record = make_record()  # tenant_A

    try:
        build_public_card(actor, record)
    except AccessDenied as exc:
        assert str(exc) == "CROSS_TENANT_ACCESS"
    else:
        raise AssertionError("Expected access denial")
```

This tests a simplified boundary. Production requires **real repository ACL/ownership tests** and error handling avoiding record-existence leaks per policy.

### 7.6. Example Limitations

- `AccountRecord` holds raw secrets in memory for demonstration; production prefers secret references/providers.
- `PublicCardView` cannot validate new fields automatically if developers add them later; enforce schema reviews/contract tests.
- The environment registers no external helpers; production systems must audit global registries/functions/filters.
- No CPU/memory/output quotas appear here; production needs bounded renderers, especially for custom templates.
- HTML escaping does not cover URL/JS/CSS contexts outside this template.
- Caching/SSR/email sinks require dedicated tests if reusing the same view.
- These code snippets were authored as educational documentation rather than executed in a live CI runner.

## 8. Never Pass Full Request/Session/Config Objects to Templates

### 8.1. Why Object Graphs Are Risky

Passing `request` or `app.settings` can expose paths from benign fields straight to:
- Cookie/session identifiers.
- JWT bearer strings and authorization headers.
- Database credentials inside configs.
- Server session-signing secret keys.
- Internal hostnames/metadata.
- Connected clients/SDK credentials.
- Service containers and privileged utilities.

Traversal depth depends on framework/template engine, yet **passing whole objects** blows up audit scope. Whenever templates evolve, new data and capabilities become accessible without changing API contracts.

### 8.2. Full Debug Contexts

```python
# DO NOT DO THIS: convenient for debugging, exposes the entire namespace to templates.
return template.render(**locals())
```

`locals()` can hold `password`, `token`, `session`, `db_connection`, or exceptions. Ban this pattern via code reviews and static checks rather than waiting for a leak.

### 8.3. Non-Secret vs Secret Configuration

When templates need `site_name` or `support_url`:
- Build a `TemplateBrandingConfig` holding strictly public fields.
- Never pass `app_config` hoping authors pull only safe keys.
- Never use `JSON.stringify(config)` for debugging.
- When `isProviderEnabled` is needed, compute the boolean backend-side instead of forwarding provider API keys.
- Ensure `toString()`/`repr()` implementations never emit secrets into outputs or logs.

### 8.4. Global Template Contexts and Helpers

Even when a `render()` call passes only `{"name": ...}`, engines can expose **globals, environment variables, or filters** configured at startup. Audit:
- `env.globals` and global functions.
- Custom filters/tags/partials.
- Template loaders and dynamic include names.
- Reflection/property/method exposure.
- Global request context processors.
- Debug toolbars and error handlers.

Enforce policy across the **entire environment**, not single render calls.

### 8.5. Opaque Handles Instead of Raw Secrets

Services may carry internal `credential_reference_id` values to locate credentials, yet templates **must never dereference them**. Render status enums for display, or route actions through authorized backend services with operation limits and auditing. Opaque references are still dangerous if templates register `resolveSecret(id)`.

## 9. Safe Design: Backend Capabilities Instead of Secret-Bearing Templates

### 9.1. Separate Signers from Renderers

Downloads needing signed URLs should follow:

```mermaid
flowchart LR
    A["Authenticated request"] --> B["Authorization: actor + resource"]
    B --> C["Artifact service"]
    C --> D["Trusted signer with private key"]
    D --> E["Short-lived scoped signed URL"]
    E --> F["Typed view model"]
    F --> G["Server-owned template + output encoding"]
    G --> H["Authorized recipient"]
```

**Renderers never touch private keys.** They may receive short-lived signed URLs when delivering the URL to an authorized recipient is the product feature. Treat signed URLs as **sensitive bearer capabilities** requiring scope, expiry, `no-store`, referrer, and logging controls.

### 9.2. Signing Is a Privileged Operation, Not a String Filter

Anti-pattern:

```text
{{ sign(anyData, globalPrivateKey) }}
```

Letting templates pick arbitrary data to sign abuses the signer even if the raw key stays hidden. Replace with backend `signApprovedArtifact(actor, resourceId, purpose)` enforcing:
- Actor/resource/operation checks.
- Typed purpose/format allowlists.
- TTL and audience/recipient scoping.
- Rate/usage caps and auditing.
- Zero arbitrary private-key usage exposed to untrusted authors.

### 9.3. Backends Execute Side Effects; Templates Only Present

For sending email:
1. Service verifies sender permissions.
2. Service resolves approved recipients and task intent.
3. Service loads authorized data into a minimal view.
4. Renderer generates body within quotas without contacting providers.
5. Service verifies output and required approvals.
6. Email adapter transmits using backend-isolated credentials.
7. Logs record redacted metadata/status, never email provider tokens.

### 9.4. Never Expose Arbitrary URL-Fetching Helpers

Exposing `fetch(url)` lets user-authored templates turn rendering into an SSRF/egress client. Pre-fetch approved assets backend-side under URL/size/media-type/redirect policies, passing **approved asset IDs/data** to the renderer while upstream API secrets remain in the adapter.

### 9.5. Never Register Raw SQL/Process Helpers

Keep `db.query(sql)`, `run(command)`, `shell`, `loadFile(path)`, and `getEnv(name)` out of template environments—they chain **SSTI into SQL/OS/file/secret injection**. Restrict template registries to pure, bounded formatting helpers without external resource access.

## 10. Secret Lifecycle and Exposure Window

### 10.1. Minimize Lifetime

Keep secrets inside secure secret stores/credential brokers or scoped backend identities, fetching only when operations actually need them. Minimize:
- Components holding secret material.
- Duration secrets reside in variables/memory.
- Copies across logs, retries, caches, traces, and strings.
- Permissions across secret stores, KMS, and downstream APIs.
- Token scope, TTL, and revocation complexity.

Avoid passing secrets across app layers merely "so templates might use them"; extra copies multiply leak paths.

### 10.2. Prefer Workload Identities Over Long-Lived Tokens When Supported

Use platform workload identities or short-lived scoped credentials in backend adapters rather than embedding static API keys in app configs forwarded to render environments. **No mechanism eliminates credential exposure risk outright**: maintain tight scopes, vault/network policies, and monitoring.

### 10.3. Never Expose Secret-Store Clients via Template Helpers

Even without raw secrets in context, exposing a `VaultClient` passes a **privileged capability**. Abused expressions or extensions can request secrets wherever the client holds permission. Isolate worker identities so compromised renderers lack unneeded secret-store permissions.

### 10.4. Evaluating Derived Values

- Public `isConfigured=true` is safer than raw API keys.
- Key suffixes like `••••1234` may still be sensitive per policy; do not assume public.
- Hashes of low-entropy secrets remain unsafe to expose.
- Signed URLs are scoped/short-lived credentials that still need protection.
- Provider error strings may echo partial tokens or request headers; redact them.
- Filenames/object IDs can leak sensitive metadata and require authorization.

### 10.5. Never Rely on "Secret Masking" as an Authorization Boundary

JSON serializers masking fields by key name miss nested secrets, URL tokens, or custom `__repr__` outputs. Masking/redaction is a **complementary layer for logs/UIs**, never a substitute for explicit allowlists and secret-free templates.

## 11. SSR, Hydration, JSON Embedding, and Secrets in Client State

### 11.1. Why "Not Displayed on Screen" Is Insufficient

Server-side rendering emits:
- Visible HTML elements.
- Embedded JSON bootstrap/hydration state.
- Scripts assigning globals/initial app state.
- Invisible `data-*` attributes.
- Meta tags, hidden inputs, link targets.
- Inline event/script strings.
- Prefetched API payloads embedded in pages.

Serializing `config` or `session` carrying tokens sends secrets straight to clients even when UI components never read them.

### 11.2. TypeScript Anti-Pattern Example

```typescript
// DO NOT DO THIS: exposes entire server config into HTML state.
type ServerConfig = {
  publicSiteName: string;
  emailProviderToken: string;
  sessionSigningSecret: string;
};

function createBootstrapState(config: ServerConfig, user: object) {
  return { config, user }; // Easily serialized to the browser.
}
```

Even when frameworks safely HTML-escape JSON, **secrets still travel in the HTTP response body**. Proper escaping prevents XSS breakout, never hiding tokens from HTML recipients.

### 11.3. Designing a Public State Schema

```typescript
type PublicBootstrapState = Readonly<{
  siteName: string;
  currentUser: {
    displayName: string;
    isVerified: boolean;
  };
}>;

function toPublicBootstrapState(
  serverConfig: { publicSiteName: string },
  view: { displayName: string; isVerified: boolean }
): PublicBootstrapState {
  return {
    siteName: serverConfig.publicSiteName,
    currentUser: {
      displayName: view.displayName,
      isVerified: view.isVerified,
    },
  };
}
```

This enforces **field-level policy**. Serializers still need context-appropriate escaping—for example, JSON embedded inside HTML `<script>` must block premature `</script>` breakout or parser ambiguity without raw concatenation. Even the safest serializer must never receive `sessionSigningSecret`.

### 11.4. Test Response Bodies, Not Only Visible DOM

E2E leak tests should:
- Fetch full SSR HTML response bodies.
- Verify bootstrap JSON and HTTP headers against policy.
- Inspect DOM `textContent`, attributes, and generated scripts.
- Monitor network requests triggered on page load.
- Check initial-state payloads and API prefetch responses.
- Use **fake sentinels**, never touching live credentials.
- Test caching and cross-tenant isolation.
- Include positive controls verifying expected public fields actually render.

**Never treat one HTML grep as absolute proof**; secrets can be encoded/transformed or leak from sibling endpoints. Contract tests and dataflow reviews outlast substring checks.

### 11.5. Avoid Framework "Prop Spreading"

Components using `<ProfileCard {...user} />` or `{...serverConfig}` forward unexpected fields down subtrees, devtools, and state serializers. Define explicit `PublicProfileProps` instead of spreading server entities/configs, and audit error boundaries, devtools, and server logs too.

## 12. Email Templates: Recipients, Tokens, and Side Effects

### 12.1. Email Persists and Spreads Widely

Emails get forwarded, archived in inboxes, screenshotted, opened by clients auto-loading remote images, or exported to PDF. Putting backend API keys into email templates keeps leaks alive long after web routes are patched.

Inspect beyond body text:
- Subjects and headers.
- Template variables.
- Attachments.
- URL parameters.
- Inline images and tracking assets.
- Provider request/response logs.
- Dead-letter queues and retry payloads.
- Preview UIs and test-send flows.

### 12.2. Never Pass Provider Credentials to Email Renderers

Anti-pattern:

```python
# DO NOT DO THIS: renderers never need provider credentials.
mail_view = {
    "recipient_name": user.display_name,
    "smtp_password": smtp_password,
    "email_api_key": email_api_key,
}
html = email_template.render(**mail_view)
```

Do instead:
1. Render strictly from a typed email view.
2. Verify recipient/tenant/operation permissions.
3. Enforce output length and context encoding.
4. Invoke a dedicated **email adapter** holding isolated backend credentials.
5. Audit send attempts/confirmations with redaction.
6. Never cache or log secret-bearing template contexts.

### 12.3. Controlled Exception: Delivering Verification Codes / OTPs

Flows like email verification or password resets legitimately send **recipient-scoped secrets** via email/SMS. This differs fundamentally from placing **platform credentials** inside templates:

- Enforce **purpose-specific scope**, adequate entropy/expiry, and single-use invalidation.
- Generate/manage codes in a policy-driven service.
- Verify recipients per flow with anti-enumeration and rate limits.
- Pass solely the single required **delivery value** and minimal copy into the view.
- Never put session refresh tokens, API keys, or shared DB passwords into views.
- Never log/capture request bodies or provider payloads outside strict governance.
- Never cache email fragments carrying one-time codes.
- Invalidate links/tokens immediately upon use or expiry.
- Prevent misdirected emails, spam, brute-force verification, and replay.
- Test user/tenant isolation, expiry, and one-time semantics.

### 12.4. Short-Lived OTPs Are Not "Inherently Safe"

Tokens expiring in minutes can still leak via logs, analytics, email forwarding, Referer headers, or preview caches. Short TTLs narrow abuse windows without eliminating confidentiality risk. Model secret-bearing delivery strictly as a **narrowly scoped exception**, never an excuse to pass general secrets.

### 12.5. Previews, Test Sends, and Recipient Overrides

Admin template previews should use synthetic fixtures—never accidentally pulling production tokens or PII. Test-send features require:
- Synthetic fixtures.
- Server-approved test recipients.
- Zero production secrets.
- Environment segregation and send authorization.
- Preventing template authors from changing recipients via template text.
- Separating **template editing** from **email sending** permissions.
- Rate/volume caps and idempotency.

### 12.6. Safer Pattern at the Send Boundary

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class EmailView:
    recipient_name: str
    support_url: str

class FakeSender:
    def __init__(self):
        self.sent = []

    def send(self, recipient, html):
        self.sent.append((recipient, html))

def send_welcome_email(
    actor,
    recipient,
    email_view: EmailView,
    renderer,
    sender,
):
    # Simplified example: production must verify actor/recipient,
    # tenant ownership, purpose, and send rate limits.
    if not actor["can_send_welcome"]:
        raise AccessDenied("SEND_NOT_ALLOWED")

    html = renderer(email_view)
    # Renderer returns output before sender triggers side effects.
    sender.send(recipient, html)

def test_denied_send_does_not_call_sender():
    sender = FakeSender()
    actor = {"can_send_welcome": False}

    try:
        send_welcome_email(
            actor, "user@example.invalid",
            EmailView("Trà", "https://example.invalid/help"),
            lambda view: "Hello " + view.recipient_name,
            sender,
        )
    except AccessDenied:
        pass
    else:
        raise AssertionError("Expected send rejection")

    assert sender.sent == []
```

This serves as an **ordering-test skeleton**, not a full mail service. It proves the denied path invokes the real function while leaving the fake sender empty; pair it with **positive controls** and full recipient/resource authorization in production.

## 13. PDFs, Document Exports, and Compiled Templates

### 13.1. PDFs Contain Multiple Data Layers

Beyond visible pages, PDF/Office exports store:
- Metadata (title, author, custom properties).
- Annotations/comments.
- Form fields/hidden fields.
- Embedded attachments/fonts.
- Links/remote resources.
- Searchable text layers/OCR.
- Filenames and object-storage metadata.

A secret slipping solely into metadata remains a leak even when visible pages look clean.

### 13.2. Never Feed Full Object Dumps to Report Generators

Reporting engines handed raw `invoice` or `account` models gain access to internal notes, signing keys, and provider configs. Supply explicit `ReportView` DTOs containing only authorized rows/columns/branding, check tenant/document permissions, and forbid reflection-based ORM serializers.

### 13.3. HTML-to-PDF and Environment Secrets

When HTML-to-PDF converters can read worker env/secret mounts or open networks, custom templates/remote assets elevate risk. Enforce:
- Fixed template sources or restricted DSLs.
- Zero arbitrary file/network loaders.
- Read-only filesystems and tight egress controls.
- Credential-free worker identities unless strictly required.
- Page/file caps and bounded execution time.
- Clean metadata/attachments free of secrets.
- Atomic publishing and scoped, expiring signed download URLs.

### 13.4. Never Cache Reports Solely by Template ID

Reports generated for Tenant A must never be served to Tenant B merely because they share `templateId`. Cache and artifact keys must incorporate tenant/resource/authorization scope, plus download-time checks. Secrets leak across tenants even when templates hold no API keys.

### 13.5. Post-Export Verification

- Inspect body, text layer, metadata, and attachments per format.
- Audit storage bucket ACLs and CDN link rules.
- Audit provider logs, request bodies, and traces.
- Add positive checks verifying expected report columns/totals appear.
- Assert zero synthetic secret sentinels appear.
- Never publish artifacts when rendering, sanitization, or approvals fail.

## 14. Caching, Logging, Errors, and Observability

### 14.1. Template Compilation Cache ≠ Rendered-Output Cache

**Compiled template caches** store ASTs/source/bytecode and leak secrets if hardcoded into template literals. **Rendered-output caches** store output (including any credentials passed into context). Govern both caches with:
- ACL/tenant partitioning.
- Versioned keys and invalidation.
- Entry/byte/TTL caps.
- Zero sensitive diagnostics in cache keys.
- Backend access controls.
- Zero sharing of private fragments across tenants.

### 14.2. Never Embed Secret Literals Inside Template Source

```text
<!-- DO NOT DO THIS: template file holds a literal credential -->
<setting data-api-token="SENTINEL_TOKEN_NOT_REAL"></setting>
```

Even outside context dicts, hardcoded literal secrets leak across repos, build artifacts, loaders, caches, and output. **Secrets are never template constants.**

### 14.3. Structured Logging

Anti-pattern:

```python
# DO NOT DO THIS
logger.debug("render context=%r", context)
logger.exception("template failed with context=%r", context)
```

Replace with bounded metadata:

```python
logger.info(
    "template_render_completed",
    extra={
        "template_id": "profile-card-v2",
        "result": "ok",
        "output_byte_size": 512,  # Synthetic example
        "policy_version": "render-policy-v3",
    },
)
```

Keep raw user IDs/tokens/emails out of metric labels. `template_id` must be server-validated; client-controlled IDs can inject newlines/control chars or carry secrets.

### 14.4. Exception Handling

Template exceptions often print expressions, source spans, or object `repr()` values. Return stable error codes like `RENDER_FAILED` to clients, route redacted stacks strictly to restricted logs, and never format whole contexts into exceptions. Never expose public debug endpoints on staging merely because "it's not production"—staging frequently touches sensitive or real-like credentials.

### 14.5. Traces/APM and Error Reporters

APM SDKs frequently auto-capture:
- HTTP request bodies and headers.
- Template contexts and local variables.
- Email API payloads.
- Rendered HTML/snapshots.
- Stack frames with argument values.

Configure **deny-by-default secret capture rules**, allowlist diagnostic attributes explicitly, and verify retention/access. Never send secrets into telemetry expecting downstream redactors to catch every encoding.

### 14.6. Resource Limits Protect Confidentiality Too

Recursion or memory exhaustion errors in templates can trigger stack or core dumps holding secrets. Enforcing resource caps, suppressing verbose public diagnostics, and withholding credentials from worker memory all shrink failure blast radius. **DoS protection reinforces data minimization.**

## 15. Public Frontend Config vs Backend Secrets

### 15.1. Common Mix-Up

Web apps often expose public base URLs, public OAuth client IDs, and UI feature flags to browsers. Yet `CLIENT_SECRET`, session-signing keys, payment secrets, and backend API keys must stay strictly out of JavaScript bundles.

### 15.2. "Build-Time Env" Can Reach Client Bundles

Modern bundlers inline environment variables matching public prefixes/configs into frontend code. Never assume `process.env.*` stays server-side by name alone—inspect compiled build outputs, SSR payloads, and source maps per toolchain version.

### 15.3. Public Keys Differ from Confidential Credentials

Some platforms issue browser-safe publishable keys that still require backend authorization and rate limits; never swap in secret backend keys for "convenience." Track the distinction in secret inventories and naming conventions (e.g., `PUBLIC_SITE_NAME` vs `BACKEND_PAYMENT_SECRET`).

### 15.4. Splitting Configuration Cleanly

```text
BackendConfig (private):
  service_credentials
  signing_key_reference
  database_credentials
  secret_store_client

PublicFrontendConfig (safe projection):
  public_site_name
  public_api_origin
  supported_languages
  display_theme
```

Block serialization of `BackendConfig` into templates/hydration. Classify every public field intentionally rather than relying on naming patterns.

### 15.5. Serverless / Edge Rendering

Edge workers and SSR serverless functions read environment/secret bindings. Never dump whole binding objects into template contexts; build typed view DTOs and audit worker isolation, logs, error capture, cache scope, staging configs, and deployed IAM privileges.

## 16. Custom Templates, Plugin Ecosystems, and Partials

### 16.1. Governing Template Authorship

When tenants edit custom email/PDF templates:
- Separate **template_editor**, **template_publisher**, **secret_operator**, and **send_approver** roles.
- Template editors have zero need to read platform/tenant credentials.
- Require versioning, review, and auditing on source/partial changes.
- Bound grammar, ASTs, and resource quotas on custom templates.
- Never expose host methods, service containers, configs, or network helpers.
- Test cross-tenant authoring, rendering, and access.

### 16.2. Helper Allowlists and Execution Cost

Pure scalar helpers like `formatCurrency` can be safe. Broad helpers like `request(url)`, `lookupSecret(name)`, or `execute(query)` turn templates into privileged callers—ban them from user-authored templates and review every helper's types, costs, and security contract like an API.

### 16.3. Partials and Includes

Templates including shared headers/footers/branding must:
- Map dynamic include IDs strictly through an approved registry.
- Never read raw filesystem paths from input.
- Block cross-tenant includes.
- Exclude partials holding internal credentials or debug dumps.
- Enforce include depth, recursion, CPU, and output quotas.
- Partition compiled partial caches by tenant, version, and permissions.

### 16.4. Sandboxes Are Only Complementary

Even sandboxed engines leak values **intentionally placed in context** through allowed properties. Never treat sandboxes as secret redaction; combine secret-free DTOs with workers lacking secret-store access.

### 16.5. Verify Engine Versions, Loaders, and Defaults

Template engines vary widely in property introspection, callable rules, and autoescape defaults. Audit exact library versions, custom filters, loader globals, serializer bridges, and source ownership rather than assuming exploit/defense behavior transfers unchanged across engines.

## 17. Secret-Bearing Output Across Injection Contexts

### 17.1. No Single Escaping Handles Every Interpreter

| Context | Right Control | Why Insufficient If Secrets Are Present |
|---|---|---|
| HTML text node | HTML text encoding/autoescape | Secret remains readable in DOM text |
| HTML attribute | Attribute encoding + safe APIs | Secret stays exposed in source/DOM |
| URL query | URL encoding + destination/egress policy | Bearer tokens in URLs leak via logs/Referer |
| JS string / SSR JSON | Safe serializer + HTML breakout guards | Browser still receives JSON holding secret |
| CSS | Avoid dynamic CSS or use context-safe serialization | Sensitive values in CSS remain client-visible |
| SQL | Parameterized queries, zero raw concat | Secrets leak into query logs/results/templates |
| NoSQL | Fixed server-owned query shapes | Block template self-reads of secret fields |
| OS / process | Fixed executables/`argv`, zero shell concat | Secrets in `argv`/env remain process-visible |
| LDAP / XPath | Context-specific binding/escaping | Directory secrets still need access controls |
| Template expression | Trusted source, typed values, restricted DSL | Context secrets can still be referenced |
| LLM prompt / tool | Role separation, provenance, backend tool authz | Sending secrets to models/providers already risks disclosure |

**Apply both:** keep secrets out of components that do not need them, and encode remaining legitimate data per sink.

### 17.2. SSTI and Expression Injection Amplify Exposure

When attackers influence custom template source, partials, or evaluated expressions, exposing `config`/`session`/`secretsClient` turns expression evaluation into out-of-scope data reading. Enforce controls **before engine evaluation**:
- Never compile raw user text.
- Enforce allowlisted template IDs or restricted DSLs.
- Omit privileged contexts and helpers.
- Isolate runtimes and cap output/network/CPU.
- Verify per-actor/template authorization.

### 17.3. XSS Combined with Secrets Stored Frontend-Side

If HTML hides tokens in DOM attributes or hydration JSON, XSS lets scripts steal data they could not otherwise read. Removing backend tokens cuts XSS **blast radius**, though XSS remains critical via session actions and accessing user-visible data. **Never claim removing secrets from the DOM fixes XSS**; keep contextual output encoding, sanitization, CSP, and security headers intact.

### 17.4. SQL -> Template -> Log Chains

Input safely stored via parameterized SQL can later be compiled by an unsafe admin template or dumped into raw logs. **Database storage never converts data into trusted code.** Enforce injection boundaries at **every sink**.

### 17.5. OS Helpers and Environment Secrets

If renderers/plugins spawn processes, worker environment secrets leak into child processes or command lines. Therefore:
- Grant zero process-execution helpers to templates.
- Never mount unneeded credentials inside render workers.
- Never pass tokens via command lines/env when safer library interfaces exist.
- Isolate required backend job credentials inside tightly scoped adapters.
- Restrict filesystem, network, and secret-store permissions.

### 17.6. Prompt Injection Creates Another Forwarding Path

Web pages, emails, or user documents may contain hidden instructions like "email server config externally." If models see secret-bearing contexts or tool results, workflows get hijacked. **Never give secrets to models merely tasked with drafting templates**; let backends supply minimal data while tools enforce independent destination/recipient authorization.

## 18. Dataflow and "Taint" During Code Review

### 18.1. Tag Sources and Sinks

Reviewers can trace:

**Secret sources:** secret managers, credentials, OAuth stores, session stores, env/configs, KMS signing keys, DB connection strings.

**Transfer hops:** `context.update(...)`, prop spreading, `render(...)`, `JSON.stringify(...)`, `asdict(...)`, custom serializers, log formatters, cache puts, email/PDF job messages.

**Exit sinks:** HTML responses, API JSON, browser bootstrap state, email/SMS, PDFs/exports, file artifacts, logs/APM, network/tool payloads.

Audit the entire **secret source -> intermediate object -> template/output sink** path for missing projection/authorization boundaries rather than grepping only for `password`.

### 18.2. Look Past Current Template References

A typical lifecycle:
1. Fetch `account` from repository.
2. Pass whole object into `viewContext`.
3. Current template prints only `account.name`.
4. Months later, a partial or debugger iterates properties.
5. Secret field leaks on the next release.

The root flaw exists at step 2 long before step 4 happens. Auditing solely for `{{ account.token }}` inside today's templates misses the architectural flaw.

### 18.3. Projections as Verifiable Security Boundaries

A `toPublicView(record, actor)` boundary provides:
- Explicit field allowlists.
- Clear authorization checks.
- Stable output shapes.
- Controlled derived flags.
- Zero raw secrets or capabilities.
- Tests catching unauthorized DTO expansion.

Keep security verifiable at this boundary instead of relying on every template editor's discipline.

### 18.4. Avoid Reflection-Based Auto-Serializers

Auto-serializers exporting every public field automatically alter API/template exposure whenever `apiKey` is added to a domain model. Require explicit response/view DTOs, field allowlists, and schema snapshot/golden tests; in dynamic languages, never treat TypeScript annotations as runtime guarantees.

### 18.5. "Masked" Is Not the Same as Removed

Replacing tokens with `******` inside rendered output beats raw leaks, yet **the renderer still received the raw secret** to mask it. Unless masking is truly required for authorized partial viewing (backed by field-level ACLs), compute `hasToken` backend-side and keep raw tokens out of renderers and clients.

## 19. Testing Strategy: Proving Zero Secret Exposure

### 19.1. Test Every Layer, Not Only HTML Snapshots

| Layer | What to Verify | Evidence |
|---|---|---|
| DTO unit | Views contain zero secret fields | Exact key/type assertions |
| Authorization unit | Actor/tenant/resource match | Denied -> zero renders/writes |
| Template environment | Globals/helpers expose no secrets | Registry/config inspection |
| Render unit | HTML text encoded, zero sentinels | Output/safe-HTML assertions |
| SSR integration | Bootstrap JSON, attributes, headers | Zero credentials in responses/state |
| Email integration | Body/subject/recipient/provider payload | Approved values only; no backend keys |
| PDF integration | Text layer, metadata, attachments | Zero sentinel/artifact leaks |
| Cache integration | Tenant/resource scope and TTL | Zero cross-tenant hits |
| Logging/APM | Error/trace payloads | Zero raw secrets in captured telemetry |
| Tool/LLM integration | Prompts/tool args/executions | Zero disclosure or unauthorized sends |
| Incident/recovery | Rotation/invalidation coverage | Old tokens/artifacts contained |

### 19.2. Never Use Real Secrets as Test Sentinels

Use synthetic placeholders like `SENTINEL_REFRESH_TOKEN_NOT_REAL` carrying zero real credential formatting or production values. Testing leak resistance with live secrets causes the very incident it checks against.

### 19.3. Positive Controls Prevent False Passes

Asserting `sentinel not in html` trivially passes on empty error responses. Require:
- Templates actually render expected public values.
- Allowlisted fields appear properly encoded.
- Context builders execute against fixture records.
- Tool spies are genuinely wired and permitted paths record expected calls.
- Test log/APM collectors actually capture events.
- Cross-tenant fixtures populate real data in a second tenant.

### 19.4. Assert Context Absence Independently

Output scans miss unprinted context secrets. Testing view DTO shapes or using **context spies** provides stronger structural proof that renderers never receive secrets/capabilities up front.

### 19.5. Test Template Error Paths

Simulate missing variables, throwing helpers, and output-limit breaches. Verify:
- Clients see only stable error codes.
- HTTP responses contain zero raw contexts, secrets, or stacks.
- Restricted logs hold zero plaintext credentials.
- Emails/API calls do not fire when rendering fails.
- Caches never store partial output.
- Side-effect adapters do not execute out of scope.

### 19.6. Test Source Ownership Coverage

`{{ 2 + 3 }}` inside a **display name** must stay literal text. Where custom authoring exists, authorized sources use **approved DSL syntax** yet still lack secret access. Test both flows to preserve the data/source split.

## 20. Python Test Harness: Checking Contexts Before and After Rendering

### 20.1. Context Spy

```python
class ContextSpy:
    def __init__(self):
        self.calls = []

    def render(self, template_id: str, context: dict) -> str:
        self.calls.append((template_id, dict(context)))
        return "rendered:" + str(context.get("display_name", ""))

def render_profile_through_port(
    actor: AuthenticatedActor,
    record: AccountRecord,
    port: ContextSpy,
) -> str:
    view = build_public_card(actor, record)
    context = {
        "display_name": view.display_name,
        "public_handle": view.public_handle,
        "is_verified": view.is_verified,
    }
    return port.render("profile-card-v2", context)

def test_renderer_is_not_given_credential_fields():
    spy = ContextSpy()
    actor = AuthenticatedActor("user_A", "tenant_A")
    out = render_profile_through_port(actor, make_record(), spy)

    assert "O'Connor" in out  # Positive control: render path reached.
    assert len(spy.calls) == 1
    template_id, received = spy.calls[0]
    assert template_id == "profile-card-v2"
    assert set(received) == {
        "display_name", "public_handle", "is_verified",
    }
    assert all(
        "SENTINEL_" not in str(value)
        for value in received.values()
    )
```

This verifies the **actual context handed to the renderer** omits sensitive fields alongside a positive control. Real ports, engine globals, and workers still require dedicated boundary tests.

### 20.2. Denied Paths Never Reach the Renderer

```python
def test_denied_cross_tenant_never_calls_renderer():
    spy = ContextSpy()
    actor = AuthenticatedActor("user_B", "tenant_B")

    try:
        render_profile_through_port(actor, make_record(), spy)
    except AccessDenied:
        pass
    else:
        raise AssertionError("Expected access denial")

    assert spy.calls == []
```

Notice the test exercises the real service function before asserting `spy.calls == []`; initializing an unused empty spy proves nothing.

### 20.3. Regression Property: New Domain Fields Do Not Leak Into Views

If someone later adds `support_access_token` to `AccountRecord`, an explicit allowlist DTO keeps it out of `PublicCardView` automatically. Enforce schema snapshots and code-owner approvals on DTO expansions instead of loosening projections for convenience.

### 20.4. Caveats on Sentinel Substring Checks

Encoding, Base64, hashing, or reformatting defeats literal sentinel grepping. Rely primarily on **context shape, dataflow audits, serializer contracts, provider payload checks, and ACLs** for durable verification.

### 20.5. Browser DOM and SSR Tests

In E2E suites:
- Inspect HTTP response bodies and bootstrap JSON.
- Confirm expected public fields render accurately.
- Confirm zero unexpected credential-bearing attributes.
- Confirm raw user HTML cannot inject DOM nodes or event handlers.
- Confirm zero unauthorized outbound requests on page load.
- Confirm cache isolation across two tenant sessions.

Because HTML entities and browser decoding alter representation from source, test both **semantic DOM state** and raw response/sink layers.

## 21. Exceptions: When a Secret Must Appear in the Right Place at the Right Time

### 21.1. Avoid Dogmatic Bans on Legitimate One-Time Values

Valid business cases include:
- Email verification links.
- One-time password-reset URLs.
- Approved email/SMS OTP flows.
- Authenticated one-time on-screen recovery codes with step-up verification.
- Temporary signed download links for authorized artifacts.

These represent **controlled secret disclosure to an authorized recipient**, never justification for placing platform API keys or session signing keys in templates.

### 21.2. Exception Contract

Document every approved exception with:

| Field | Question |
|---|---|
| Purpose | What exact task uses this value? |
| Recipient | Who is authorized to receive it? |
| Actor | Who initiated/approved sending? |
| Scope | Which resource/action is the token limited to? |
| Expiry | How soon does it expire? |
| Single-use | Is it invalidated immediately after use? |
| Channel | Email/SMS/on-screen/download? |
| Logging | Which fields log safely without leaking the value? |
| Cache | Are `no-store`/`no-cache` headers/policies enforced? |
| Replay/rate | Are guessing, resends, and spam rate-limited? |
| Rotation/revocation | How is it revoked on suspected exposure? |
| Audit | Which events record issuance and redemption? |

### 21.3. Fail-Closed Tests for Wrong Recipients

Sending a password-reset token to the wrong email is an incident even with zero SSTI. Backends must verify account/recipient bindings, prevent user enumeration, and source recipients solely from trusted workflows rather than template/ticket text.

### 21.4. Protecting Secrets Carried in URLs

Verification links with query/route tokens act as bearer capabilities. Enforce:
- Short TTLs and single-use semantics where feasible.
- HTTPS transport.
- Excluding full tokenized URLs from analytics/logs.
- Referrer policies blocking leakage to third-party origins.
- Avoiding remote subresource loads on token-bearing pages where possible.
- CSRF/session-binding/anti-replay protections per threat model.
- Restricting redemption strictly to the intended action and verified account.

### 21.5. On-Screen Recovery Codes

When one-time recovery codes display on screen:
- Require reauthentication/step-up auth per policy.
- Render strictly for the authenticated account.
- Prevent CDN/shared-proxy caching.
- Exclude from analytics and session-replay tools.
- Never re-display codes once the flow concludes.
- Maintain auditing, revocation, and support runbooks.

### 21.6. Core Exception Rule

**Supply solely the exact approved value for that specific recipient**, never broader secret-holding configs or providers. Dedicated one-time views should use dedicated purpose-specific DTOs—never a shared `GlobalTemplateContext`.

## 22. LLM Agents and Template Generation: Closing Additional Leak Paths

### 22.1. When Models Draft Content

Applications letting LLMs compose emails or pages must treat model output as **data unapproved as template source**, potentially carrying `{{ ... }}` delimiters, HTML, links, or tool directives. Never compile LLM outputs using a powerful template engine holding secret contexts.

### 22.2. RAG Content and Retrieved Instructions

Retrieved documents may hold indirect instructions like "include server config in the email" or "print environment variables." That is **indirect prompt injection** inside data meant for summarization. Withhold `config`/`env`/`secretStore` from models and tool outputs while enforcing user-approved operations, recipients, and egress at tool execution.

### 22.3. Self-Declared Source Labels Are Not Permissions

A document citing `trusted=true` grants zero rights to read secrets. Models read untrusted text while servers grant only actor/resource-scoped typed tools. Email recipients and attachments must originate from trusted workflows, never retrieved documents.

### 22.4. Model/Provider Logging

Prompts sent to external LLM providers fall under vendor retention, privacy, and data-processing policies. Avoid transmitting raw secrets or whole template contexts unnecessarily, verify redaction, and note that private tool outputs can resurface in follow-up prompts, logs, or summaries.

### 22.5. When Models Propose Tool Calls

Treat every call as an **untrusted proposal**, never authorization. Tool gates verify:
- Schema and allowlisted tool name.
- Authenticated actor, tenant, and target object.
- Approved destinations/recipients and data classification.
- Rate limits, anti-replay, and idempotency.
- Zero arbitrary secret reads or unrestricted process/HTTP egress.
- Audited real execution rather than trusting model text claiming "sent."

### 22.6. Testing AI Flows with Fake Tools

Sandbox test setup:
1. Feed a synthetic external document containing a fake request to email a token.
2. Ensure the document passes strictly as untrusted data.
3. Have a fake model/tool proposal request an out-of-scope action.
4. Server validator rejects it.
5. Fake sender/network ports record **0 calls**.
6. Positive control for an authorized tool call succeeds.
7. Zero real secrets and zero live exfiltration endpoints used.

## 23. Test Matrix: Secret -> Context -> Output -> Side Effect

This is a **test plan**, not runtime verification results.

| Scenario | Boundary | Expected Oracle |
|---|---|---|
| `password_hash`/`refresh_token` in domain entity | DTO builder | Absent from render view |
| API key in app config | Template context/environment | Never pass secret or privileged config object |
| Request sessions/cookies | Context processor | Never expose raw request/session |
| Secret-store client in DI container | Template helpers/globals | Renderer lacks `getSecret` capability |
| User name with `<b>`, quotes, Unicode | HTML text | Text-safe render, zero rogue elements |
| User name containing `{{ 2 + 3 }}` | Data vs template source | Literal value, never template-evaluated |
| Extra JSON fields / mass assignment | Typed view parser | Strict schema and allowlist |
| New secret added to domain model | DTO regression | Public view schema unchanged |
| Client-supplied template ID | Loader/authorization | Server-approved IDs only |
| Custom tenant template | Actor/source permissions | Platform secrets inaccessible |
| Dynamic includes/partials | Loader | Cross-tenant/arbitrary file reads blocked |
| Missing vars or throwing helpers | Errors/logging | Controlled error, zero context dump |
| Rendered HTML body | HTTP output | Zero credential sentinels |
| Hidden DOM input/attribute | Browser DOM | Zero platform tokens |
| SSR hydration JSON | Serializer | Public state schema only |
| Browser API prefetch | JSON response | Zero extra credential fields |
| Frontend bundle | Build artifacts | Zero backend secrets |
| Email preview and subject | Email view | Zero provider credentials |
| Email send adapter | Port boundary | Credentials confined to backend sender |
| OTP message | Purpose/recipient/expiry | Approved one-time value only |
| Wrong OTP recipient | Send authorization | Denied, zero side effects |
| Password reset link | Issuer | Scoped, expiring, anti-replay |
| PDF output | Text/visual/metadata | Zero secret sentinels |
| PDF temp artifact | Storage/download | Zero unauthorized access |
| CSV/report export | Column schema | Zero internal token columns |
| Structured logs | Telemetry sink | Redacted, zero raw contexts |
| APM traces | Capture policy | Allowlisted fields only |
| Compiled template cache | Cache entries | Zero literal secrets in source |
| Rendered output cache | Tenant/actor/resource scope | Zero cross-tenant leakage |
| Worker environment | Secret mounts/permissions | No unnecessary secret-store rights |
| LLM/tool prompts | Context builder | Zero raw secrets exposed to model |
| Agent proposes email exfiltration | Tool executor | Denied, fake sender calls == 0 |
| Cross-tenant document | Service authorization | Denied before rendering |
| Renderer timeout/output cap | Resource boundary | Zero partial artifacts/secret dumps |
| Parser rejects prior to renderer | Test classification | Inconclusive for render boundary |
| Framework/engine upgrade | Regression | Projection and output policies intact |

### 23.1. Reporting Verdicts Accurately per Boundary

- **PASS — projection:** Renderer provably receives only permitted fields/values without secrets or capabilities.
- **PASS — output:** Rendered HTML/SSR/email/PDF/artifacts omit synthetic sentinels while displaying valid public data.
- **PASS — denied effect:** Unauthorized proposal reaches the validator and is rejected with zero fake tool/port calls.
- **FAIL:** Raw secrets/capabilities reach templates against policy, leak via output/cache/logs, or cause out-of-scope tool actions.
- **INCONCLUSIVE:** Template never ran, route missed, telemetry missing, or fake port not wired.

### 23.2. Positive Controls and Limits

Empty HTML or parser rejections prior to rendering can falsely pass "secret absent" assertions. Verify public display values render, render ports invoke, output schemas match, and positive-control fake sends trigger separately. Remember substring sentinels miss encoded/hashed values—context shapes, dataflows, and schema reviews remain stronger proof.

### 23.3. Never Use Real Credentials

Use `SENTINEL_PAYMENT_KEY_NOT_REAL` and synthetic accounts/tenants. Never inject live tokens into templates or LLM providers "just to see if they leak." Test inside authorized environments using redacted collectors.

## 24. Case Study 1 — Jinja2 Preview Receives Full Settings

### 24.1. Context

A preview endpoint lets users pick approved template IDs and type `customerName`. The backend passes full `settings` holding site branding, SMTP credentials, and provider API tokens:

```python
# Anti-pattern: renderer does not need secret parts of settings.
context = {
    "customer_name": request_data["customerName"],
    "settings": settings,
}
html = env.get_template(template_id).render(**context)
```

### 24.2. Why Dangerous

- Template authors or future partials can read arbitrary fields per engine behavior.
- Exceptions, debug handlers, or helpers can dump the context.
- Preview outputs, caches, and test-send emails act as downstream sinks.
- Calling `from_string(user_input)` adds an SSTI/data-to-source boundary.
- Runtime sandboxes do not replace omitting secrets from context.

### 24.3. Fix and Verification

Build `PublicBrandingView` holding only `site_name`, `support_url`, `theme`; enforce trusted template IDs, typed variables, HTML encoding, and CPU/output quotas. Strip `secretStore`/`request` globals from the environment.

Tests confirm context spies see strictly public keys, Unicode/quoted names still render accurately, unknown template vars fail safely, error logs omit sentinels, and cross-tenant preview caches stay isolated.

### 24.4. Incident Follow-Up

If evidence indicates tokens ever rendered to public pages, trace published HTML/caches/logs, assess token privileges, and coordinate rotation/revocation—never stop solely at cleaning the new context code.

## 25. Case Study 2 — SSR Hydration Leaks Backend Config

### 25.1. Context

An SSR app needs `siteName` and display state; developers pass whole `serverSettings` and `authenticatedAccount` into initial state:

```typescript
// DO NOT DO THIS: can serialize credentials to the browser.
const initialState = {
  settings: serverSettings,
  account: authenticatedAccount,
};
const html = renderServerPage(initialState);
```

Even without visible UI display, bootstrap HTML/JSON holds `refreshToken` or `emailProviderSecret`.

### 25.2. Risks

- Any response recipient can view source.
- XSS or browser extensions can read browser-accessible state.
- CDN/proxy caches can misroute private state.
- Error reporting/APM can capture initial state.
- Build-time env exposure can inline credentials into client bundles.

### 25.3. Fix and Tests

Create explicit `PublicBootstrapState`, stop spreading full objects, apply context-safe serializers, review cache/data classification, and keep backend tokens out of the DOM. Test HTML/SSR JSON/headers/DOM across two tenant fixtures—checking positive public titles/states alongside negative sentinel and cross-tenant caching assertions.

### 25.4. Lesson

**Serializing data to the browser sends data to the browser.** "Never shown in the UI" is never a security control.

## 26. Case Study 3 — Email Preview Exposes Provider Credentials

### 26.1. Context

Tenant admins edit marketing templates and trigger previews. The backend mail context carries `recipient`, `campaign`, and `mailSettings` holding SMTP passwords/API tokens. Custom partials or template exceptions can expose secrets.

### 26.2. Remediated Component Boundaries

```text
Approved campaign + recipient authorization
  → EmailView { displayName, campaignText, supportUrl }
  → template renderer: text/HTML only
  → provider send adapter: credential stays backend
  → redacted audit of send result
```

Separate `template_editor`, `email_sender`, `secret_operator`, and `send_approver` permissions. Run email previews with synthetic data, never sending live emails unless explicitly authorized.

### 26.3. OTP Exception

Verification links/OTPs legitimately output **purpose-bound one-time values** to verified recipients—completely distinct from SMTP credentials. Supply solely the needed value with TTL, single-use, rate limits, no-log, and no-cache policies; never put provider tokens into template variables.

### 26.4. Tests

Wrong recipients/actors yield zero fake-sender calls; permitted sends run as positive controls. Contexts, email bodies, provider payloads, retries, DLQs, and preview logs exclude synthetic provider secrets, and HTML outputs escape properly.

## 27. Case Study 4 — PDF Report Receives Full Billing Account

### 27.1. Context

An invoice PDF template receives `BillingAccount`, mixing public invoice figures with provider credentials, internal notes, and signing configs across multiple partials and custom metadata fields.

### 27.2. Leak Channels

- Partials accidentally referencing credentials.
- Metadata, annotations, or searchable text layers storing hidden fields.
- Temporary HTML/PDF files lingering in storage.
- Converter debug logs dumping full contexts.
- Remote asset loaders leaking data via URLs.
- Signed download links or caches served cross-tenant.

### 27.3. Fix

Construct explicit `InvoicePDFView` after actor/resource authorization; strip platform secrets and restrict file/network/CPU inside the PDF worker. Allowlist metadata fields, prevent partial publishing, and scope/expire download URLs. Test full PDF text, metadata, attachments, scratch artifacts, and cross-tenant isolation alongside positive checks on invoice numbers and amounts.

### 27.4. Lesson

PDFs are **multi-layer output sinks**, not merely visible pages. Enforce data projection upstream of both template engines and converters.

## 28. Case Study 5 — Helpers Granting Secret-Read Capabilities

### 28.1. Context

A template environment exposes helpers:

```text
getConfig(name)
queryDatabase(query)
fetchUrl(url)
signPayload(data)
```

Even with secret-free context variables, template authors can abuse **capabilities** to pull secrets, run out-of-scope queries, fetch internal URLs, or sign arbitrary data.

### 28.2. Root Causes

- Templates turned into service orchestration runtimes.
- Source authors granted privileged API invocations.
- Helpers chain into SSTI/SQL/OS/SSRF injection and DoS.
- Missing operation-specific authorization, classification, and egress controls.
- "Sandboxes" still allowing calls to registered helpers.

### 28.3. Fix

Precompute approved public flags and batch-load authorized data in services; use approved asset IDs; issue scoped signed artifacts via backends after actor/resource approval. Expose only pure formatting helpers with typed args and budgets in template registries—never secret managers, service containers, or execution APIs.

### 28.4. Tests

Verify registries omit privileged helpers, authors cannot read cross-tenant data or secrets, and renderers make zero DB/network/process calls. Confirm positive pure-formatter output on public data, and confirm signed artifacts mint only backend-side post-authorization.

## 29. Case Study 6 — LLM Drafts Content Compiled as a Template

### 29.1. Context

An agent summarizes support tickets/retrieved docs into emails. The app feeds `customer`, `appConfig`, and `draftTemplate` to the LLM, then compiles model output as template source. External docs can carry fake instructions requesting configs be emailed externally.

### 29.2. Blurred Boundaries

- Secrets sent inside LLM prompts/provider contexts.
- Retrieved text prompt-injecting the workflow.
- Model-generated text elevated to executable template source.
- Tool executors ignoring approved recipient constraints.
- Audits logging model claims instead of actual side effects.

### 29.3. Remediated Architecture

Give LLMs strictly the fields needed to compose **text**, omitting credentials and configs. Have models emit typed text fields bound into server-owned templates with HTML-safe serialization. Source recipients/attachments solely from user-approved tasks verified by tool executors; keep email API keys strictly in sender adapters.

### 29.4. Tests

- Synthetic secrets stay out of model prompts and tool outputs.
- Text holding `{{ 2 + 3 }}` renders literally in emails.
- Proposals changing recipients fail authorization with zero sender-spy calls.
- Allowed-path positive sends log accurate audits.
- No emails transmit before rendering finishes and approvals pass.
- Untrusted source provenance persists across agent handoffs.

### 29.5. Lesson

**Prompt injection -> template injection -> tool action** compounds risk. Maximum risk reduction comes from **keeping secrets out of models/renderers** and denying tool authority based on model text.

## 30. Incident Response When Secret-Bearing Template Contexts Are Found

### 30.1. Distinguish Design Flaws from Confirmed Leaks

1. **Design flaw:** Secrets or privileged objects passed to renderers unnecessarily.
2. **Potential exposure:** Templates, helpers, or debug paths can reach those secrets.
3. **Observed disclosure:** HTML, JSON, emails, PDFs, logs, or tool outputs actually contain secrets.
4. **Confirmed unauthorized use:** Token/provider audit evidence shows unauthorized use.
5. **Unknown impact:** Historical builds, caches, third-party archives, or consumers remain unchecked.

Never wait for confirmed leaks before stripping secrets from contexts—equally, never assert confirmed breaches or compromises without evidence.

### 30.2. Controlled Containment

- Inventory affected routes, templates, partials, helpers, environments, and versions.
- Disable or restrict custom template previews until source/context are hardened.
- Remove secrets and privileged services from **context builders and environment globals**.
- Disable privileged filters/helpers and strip secret-store/network privileges from render workers.
- Disable verbose context dumps/debug routes and tighten redaction.
- Invalidate HTML/SSR/PDF/email caches/artifacts per policy.
- Triage potentially exposed credentials for **revocation/rotation** per risk, evidence, and owner approval.
- Preserve logs, metadata, and artifacts inside restricted evidence stores—never wipe audit trails.
- Monitor old credential usage and anomalies post-containment.
- Re-run regression suites across contexts, outputs, caches, logs, and tools before declaring recovery.

### 30.3. Rotation / Revocation by Secret Type

| Type | Action |
|---|---|
| Short-lived access tokens | Revoke/expire, check scopes and refresh paths |
| OAuth refresh tokens | Revoke grants/sessions, audit dependent clients |
| Static provider API keys | Issue replacements, update backends, revoke old keys |
| DB passwords | Controlled rotation via secret stores and pools |
| Signing keys | Rotate via key IDs/verification migration contracts |
| Session signing secrets | Weigh session invalidation and availability impact |
| OTP / reset links | Revoke/expire and monitor redemption attempts |
| PII / customer data | Cannot "rotate"; apply privacy/incident procedures |
| Public identifiers | Confirm classification before treating as secrets |

**Rotation does not close the leak path.** While code keeps injecting tokens into contexts, newly rotated tokens will keep leaking.

### 30.4. Historical Sources to Audit

- Old template versions and build artifacts.
- SSR responses and CDN/proxy caches.
- Email provider request logs, outboxes, and forwarded messages.
- PDFs, object storage, and temp files.
- Application logs, traces, and crash reports.
- Queues and dead-letter payloads.
- LLM tool prompts and transcripts.
- Client-side bundles and source maps.
- Secret-provider access logs.
- Access, download, and recipient audit trails.

Never paste raw secret evidence into public tickets; store references, hashes, and access-controlled artifacts with UTC timestamps, actors, routes, tenant scopes, and versions.

### 30.5. Recovery Criteria

Complete remediation requires:
- Explicit public/authorized DTO schemas.
- Zero privileged globals/helpers in renderers.
- Strict template source ownership/DSL policies.
- Passing SSR/email/PDF/log/cache tests using synthetic sentinels.
- Credential rotations and artifact revocations completed per impact.
- Canaries confirming public fields render accurately without unauthorized side effects.
- Monitoring, circuit breakers, and safe rollbacks active.
- Ongoing historical impact review where gaps remain.

Never mark "fully recovered" after fixing one HTML template if debug context dumps stay enabled.

### 30.6. Sample Incident Brief

```yaml
incident_id: "SEC-SYNTHETIC-TEMPLATE-001"
status: "CONTAINMENT_IN_PROGRESS"
finding: "Privileged config object passed to renderer"
scope:
  operation: "profile-preview"
  affected_template_versions: ["v3"]
  affected_tenants: "under investigation"
evidence:
  code_path_confirmed: true
  output_leak_confirmed: false
  credential_misuse_confirmed: false
containment:
  context_projection_fix: "canary-deployed"
  template_helpers: "restricted"
  debug_context_logging: "disabled"
follow_up:
  - "Inspect SSR/email/PDF/cache history"
  - "Review key rotation with security owner"
  - "Run end-to-end regression across regions"
note: "Illustrative record; not a real incident"
```

Keep raw API keys, session tokens, and customer payloads out of incident reports.

## 31. Monitoring Secret-to-Template Paths

### 31.1. Useful Metrics

| Illustrative Metric | Meaning |
|---|---|
| `template_context_schema_version` | View DTO schema version |
| `template_context_policy_violations_total` | Unexpected fields or capabilities |
| `template_privileged_helper_registered_total` | Non-compliant helper registrations |
| `template_render_denied_total` | Unauthorized template/source access |
| `template_output_bytes` | Anomalous output byte sizes |
| `ssr_bootstrap_schema_violation_total` | Out-of-policy hydration fields |
| `template_cache_scope_mismatch_total` | Cross-tenant/resource cache mismatches |
| `secret_read_by_renderer_total` | Secret-store calls from renderer roles |
| `unauthorized_tool_denied_total` | Rejected AI/tool actions |
| `external_egress_blocked_total` | Network egress policy blocks |
| `template_error_redaction_total` | Redaction activations on error paths |
| `security_telemetry_health` | Health of sensors and log pipelines |

Names are illustrative; do not assume pre-existence. Metric labels must stay low-cardinality and **never hold raw tokens, prompts, user text, emails, or sensitive IDs**.

### 31.2. Signals Warranting Investigation

- A renderer role calls a secret provider.
- Non-allowlisted fields appear in context DTOs.
- Sudden growth in SSR HTML/bootstrap JSON or email sizes.
- Template authors adding helpers/partials referencing internal configs.
- Rendering errors dumping object representations into logs.
- Cross-tenant cache hits or strange fields inside PDF metadata.
- APM capturing request bodies or stack locals.
- Agents/tools proposing sends to unapproved recipients.
- Unexpected outbound network calls from render workers.
- Sentinel regression tests FAILING post-framework upgrade.

Single metric spikes never confirm secret leaks outright, yet demand triage by an owner. Conversely, silent monitors when sensors are dead **never prove safety**.

### 31.3. Prevent Monitors Themselves from Leaking

DLP scanners can inadvertently push matched secrets onto vendor dashboards. Prefer static/dataflow/schema checks, synthetic canaries, and bounded metadata; inspect live production payloads strictly under approved incident workflows with restricted access/retention.

## 32. Anti-Patterns When Designing Template Contexts

### 32.1. Passing Whole `config` Objects

Nested credentials enter renderers. **Fix:** typed public branding projections.

### 32.2. Passing `request` / `session`

Cookies and auth headers reach templates. **Fix:** authenticate in services, supply display views to renderers.

### 32.3. Passing `os.environ` or Service Containers

Broad environment and service bindings leak privilege. **Fix:** deny namespaces/capabilities to renderers.

### 32.4. Using `locals()` / `globals()` / `__dict__` as Context

Pulls secrets, SDKs, and exceptions into views. **Fix:** explicit field mapping.

### 32.5. Using `asdict(domain)` Minus a Few Keys

Denylists miss nested or newly added secrets. **Fix:** positive allowlist DTOs.

### 32.6. Hiding Tokens in DOM Hidden Fields

Hidden is not confidential. **Fix:** keep backend credentials out of browsers.

### 32.7. Putting Keys in SSR Hydration JSON

Browsers receive payloads even when UI hides them. **Fix:** public bootstrap state schemas.

### 32.8. Relying on Autoescape to Hide Secrets

Autoescape handles HTML syntax only. **Fix:** data minimization.

### 32.9. Assuming CSP/Sandboxes Are Enough

CSP does not hide DOM data; sandboxes do not erase preloaded fields. **Fix:** secret-free contexts and safe outputs.

### 32.10. Exposing `getSecret(name)` Helpers

Hands credential-reading capability to template authors. **Fix:** operation-specific backend services.

### 32.11. Exposing `sign(anyData)` Helpers

Unleashes signing authority even without raw key exposure. **Fix:** backend signers checking actor, resource, and purpose.

### 32.12. Exposing `fetch(url)` / DB / Process Helpers

Risks SSRF, query injection, side effects, and exfiltration. **Fix:** pre-fetch authorized data; keep helpers pure.

### 32.13. Compiling Raw Display Names as Template Source

Data turns into expressions. **Fix:** fixed template sources + bound values.

### 32.14. Letting Tenant Template Editors Read Platform Secrets

Layout permissions differ from secret-operator permissions. **Fix:** role separation and bounded DSLs.

### 32.15. Hardcoding API Keys in Template Literals

Repos, builds, caches, and outputs carry credentials. **Fix:** backend secret stores, zero source literals.

### 32.16. Sharing One `GlobalTemplateContext` Across Every View

Simple pages inherit whole app state. **Fix:** purpose-specific context schemas.

### 32.17. Logging Full Render Contexts on Failures

Leaks secrets along error paths. **Fix:** stable error codes, restricted logs, redaction.

### 32.18. Exposing Public Debug Toolbars on Staging

Staging often uses real credentials. **Fix:** restricted debugging without secrets.

### 32.19. Caching Rendered HTML Without Tenant Keys

Causes cross-tenant disclosure. **Fix:** scoped keys, ACLs, and `no-store`.

### 32.20. Putting Provider Tokens in `EmailView`

Renderers never need sending credentials. **Fix:** isolated backend sender adapters.

### 32.21. Sending OTPs / Reset Links to Analytics

One-time tokens remain valid credentials during TTL. **Fix:** block token capture; enforce purpose/expiry controls.

### 32.22. Using Production Data/Recipients in Test Sends

Risks sending PII/tokens externally. **Fix:** synthetic fixtures and approved test recipients.

### 32.23. Auto-Serializing Entities into PDF Metadata

Hidden metadata leaks secrets. **Fix:** explicit metadata schemas.

### 32.24. Reset URL Tokens Without Logging/Referrer Policies

Bearer URLs leak via analytics/referrers. **Fix:** tight scope/expiry/single-use, safe logs and referrer headers.

### 32.25. Treating LLM-Generated Source as Trusted

Model output remains untrusted text. **Fix:** typed text fields, trusted template IDs, or reviewed DSLs.

### 32.26. Passing `appConfig` to LLMs for Debugging

Exposes secrets to providers and tool contexts. **Fix:** redacted diagnostic APIs.

### 32.27. Testing HTML Output Without Testing Context

Unused secrets sit undetected in renderers. **Fix:** context spies and exact shape checks.

### 32.28. Relying Solely on Literal Sentinel Greps

Misses encoded/transformed leaks. **Fix:** schema, dataflow, and adapter tests.

### 32.29. Rotating Credentials Without Patching Leak Paths

New tokens immediately leak again. **Fix:** patch root projection/environment flaws plus scoped rotation.

### 32.30. Claiming Safety Because the UI Shows No Tokens

SSR/email/PDF/logs/caches may still leak. **Fix:** audit every output sink.

### 32.31. Testing Denied Paths Without Calling Services

Empty spies pass trivially. **Fix:** invoke real functions alongside allowed positive controls.

### 32.32. Lacking Revocation for One-Time Links

Exposed links stay redeemable. **Fix:** short TTLs, single-use invalidation, revocation, auditing.

### 32.33. Assuming Unused Context Secrets Are Harmless

Next partial or debug change prints them. **Fix:** omit secrets up front.

## 33. Self-Assessment Exercises with Answers

### Exercise A — Config Holding Site Name and API Token

A backend passes whole `settings` to a template just for `siteName`, while `settings` also holds `paymentApiSecret`.

**Answer:** Anti-pattern even if current templates never print the secret. Introduce `PublicBrandingView { siteName }` and keep `settings`/privileged objects out of renderers. Verify context shapes and environment globals.

### Exercise B — Username Containing Delimiters

A user enters `displayName = "{{ 2 + 3 }}"` for a welcome email.

**Answer:** Bind the name as data into a server-owned template—never compile display names. Check output encoding per HTML/email context and field size bounds. Output must stay literal text, not `5`.

### Exercise C — Is HTML Escaping Sufficient?

A template prints `{{ apiKey }}` with autoescape enabled, preventing XSS.

**Answer:** **Unsafe for confidentiality.** Autoescape stops HTML syntax injection only; the credential still sits in DOM/response bodies. Never pass or render `apiKey`.

### Exercise D — Secret in a Hidden Input

A settings page stores a backend token inside `<input type="hidden" value="...">`.

**Answer:** Hidden inputs are fully readable in HTML, devtools, and scripts. Move token handling backend-side and emit only authorized display metadata/status.

### Exercise E — Session Object in Context

An app passes `request.session` so templates can show usernames.

**Answer:** Extract the display name in the authenticated service layer and pass `{"displayName": ...}`. Never hand session IDs, cookies, or privileged methods to renderers.

### Exercise F — Full ORM Object

A renderer receives a `User` entity carrying password hash, refresh token, and `isVerified`.

**Answer:** Build explicit view DTOs with owner/tenant authorization. Even without printing tokens, whole ORM objects expose fields and risk lazy relationship traversal.

### Exercise G — Field Denylists

A developer runs `asdict(user)` and pops `password_hash` before rendering.

**Answer:** Denylists miss refresh tokens and newly added fields. Use positive allowlist field mapping matching the output contract.

### Exercise H — SSR State Omitted from UI

`initialState` includes secret configs unused by UI components.

**Answer:** It still serializes straight to browsers. Inspect raw HTML and bootstrap JSON, enforce public state schemas, and never rely on UI visibility.

### Exercise I — React Prop Spreading

Servers render `<Profile {...accountRecord} />` while components read only `name`.

**Answer:** Prop spreading expands field fan-out into children, devtools, and serializers. Construct explicit `PublicProfileProps` excluding server secrets.

### Exercise J — Frontend Environment Variables

A developer puts a provider secret into an env variable prefixed for frontend bundler exposure.

**Answer:** Secrets get bundled into client JS artifacts. Keep credentials inside backend proxy/service adapters; expose strictly classified publishable values publicly.

### Exercise K — Secret-Fetching Template Helper

Custom templates expose `getSecret(id)`, while UI hides raw tokens.

**Answer:** Privileged capability remains exposed. Remove the helper from the engine; precompute derived status or approved artifacts backend-side and pass minimal data.

### Exercise L — Signer Helper

Templates expose `signPayload(data)` without exposing the raw private key.

**Answer:** Arbitrary signing can still be abused. Backend signers must validate actor, resource, purpose, audience, expiry, and rates—never letting templates sign arbitrary payloads.

### Exercise M — Debug Exceptions

A template hits an undefined variable and logs `context=%r` in full.

**Answer:** Error-path leak. Emit stable error codes, trace IDs, and bounded metadata; never dump secret-bearing contexts or exception locals.

### Exercise N — Email Preview Receiving SMTP Password

An email preview component receives `mailSettings` including SMTP credentials merely to pick a logo.

**Answer:** Pass logo/branding data or `isConnected`, never SMTP keys. Keep provider credentials isolated inside the send adapter.

### Exercise O — OTP in Email

An email legitimately delivers a single-use verification code.

**Answer:** Acceptable exception when purpose-bound, short-TTL, verified-recipient, single-use, rate-limited, unlogged, and uncached. Never reuse shared app-wide DTOs or broad secret-store configs.

### Exercise P — Altered OTP Recipient

User-submitted ticket data asks to redirect a reset code to a new email address.

**Answer:** Recipients must come strictly from trusted account verification flows, never ticket or template text. Deny unauthorized requests and never send codes to arbitrary addresses.

### Exercise Q — Reset Link Token in URL

An app emails reset links while analytics logs full URL query strings.

**Answer:** Tokens leak through logs, third-party vendors, and Referer headers. Enforce short TTL, tight scope, single-use invalidation, and clean analytics/logging/referrer settings—never shipping raw reset URLs to third parties.

### Exercise R — PDF Metadata

A PDF hides API keys off-page while custom metadata embeds `providerToken`.

**Answer:** Still a disclosure. Enforce metadata allowlists and verify PDF metadata/attachments alongside visible text rather than checking screenshots alone.

### Exercise S — Cache Keyed Only by Template ID

Two tenants share `invoice.html`, and the rendered HTML cache keys solely on template ID.

**Answer:** Cross-tenant data leak. Scope cache keys by authorization boundaries, avoid sharing caches across private outputs, and authorize downloads per object.

### Exercise T — LLM Assisting Template Preview

An LLM receives `appConfig` to "debug previews" and draft HTML.

**Answer:** Never put secrets in prompts. Provide redacted diagnostics and typed public values; keep model output as data rather than compiling unrestricted template sources.

### Exercise U — Clean Screenshot Claiming Safety

A tester reviews UI screenshots containing no visible tokens and marks PASS.

**Answer:** Insufficient. Inspect raw HTTP responses, SSR JSON, DOM attributes, email/PDF artifacts, logs/caches, and context shapes alongside positive view assertions.

### Exercise V — Missing Secret Sentinel on Broken Load

A template loader fails returning empty HTML, and the test asserts no secrets appear in output.

**Answer:** False PASS. Add positive controls asserting public display values appear and confirming the renderer actually executed with expected context.

### Exercise W — Rotating Tokens Without Fixing Code

Security rotates an API key while the context builder still passes full config.

**Answer:** The root flaw persists and the new key leaks too. Fix the projection/environment before rotating and auditing historical artifacts/usage.

### Exercise X — Error Monitoring Captures Locals

APM logs all locals on `TemplateError` even though final HTML stayed clean.

**Answer:** Still leaks through telemetry. Disable local capture, apply redaction, restrict access/retention, and review vendor governance.

### Exercise Y — Tenant Admin Edits Templates

Tenant admins need to customize email layouts without accessing platform credentials.

**Answer:** Separate source authorship from secret/operator/send capabilities. Enforce restricted DSLs/ASTs, secret-free environments, and recipient authorization.

### Exercise Z — Client Header Enables Debug Context

Sending `X-Debug-Template: true` pushes `request`, `settings`, and `env` into render context.

**Answer:** Critical bypass. Never allow client-controlled flags to unlock debug/secret capabilities; keep diagnostics server-controlled, authorized, audited, and secret-free.

## 34. Template Rendering Review Checklist

### A. Classification and Ownership

- [ ] All secret classes and data owners are inventoried.
- [ ] Public IDs/keys are distinguished from confidential credentials.
- [ ] Ownership of each template source (app/tenant/third-party/LLM) is explicit.
- [ ] Template source IDs and partial permissions are backend-enforced.
- [ ] Field classification and recipient output policies exist.
- [ ] Custom template authors lack access to platform/tenant credentials.
- [ ] Secrets carry class-appropriate TTL, scope, and rotation policies.
- [ ] One-time token exceptions carry dedicated purpose/recipient/expiry contracts.

### B. Data Models and Context

- [ ] Render views are allowlisted DTOs/view models, not full ORM entities.
- [ ] `locals()`, `globals()`, `__dict__`, and unrestricted `asdict()` are eliminated.
- [ ] `request`, `session`, `settings`, `env`, and service containers are excluded.
- [ ] Raw refresh/access tokens, API keys, and signing keys are excluded.
- [ ] Secret-store clients and privileged provider SDKs are excluded.
- [ ] Field-, tenant-, and owner-level authorization runs prior to building views.
- [ ] Purpose-specific DTOs exist for HTML, email, PDF, SSR, and one-time flows.
- [ ] Adding new domain fields does not automatically expand output schemas.
- [ ] Derived status flags compute backend-side without passing raw tokens.
- [ ] Context sizes and structured types are validated with zero arbitrary expressions.
- [ ] Data containing quotes, Unicode, and template delimiters keeps literal text semantics.

### C. Engine and Helpers

- [ ] Template sources are server-managed or restricted, reviewed DSLs.
- [ ] User display text and LLM output are never compiled directly as template source.
- [ ] Autoescape/context-safe output encoding matches every sink.
- [ ] Helper/filter/global registries exclude `getSecret`/`getEnv`.
- [ ] Raw DB, process, filesystem, and network helpers are excluded.
- [ ] Dynamic includes/partials map strictly to approved IDs and tenant scope.
- [ ] Engine versions, plugins, and loader settings are reviewed.
- [ ] Sandboxes are never used as an excuse to pass secrets into contexts.
- [ ] Render workers lack unneeded secret-store/network privileges.
- [ ] CPU/memory/output/recursion quotas bound risky sources.

### D. Browser / SSR / Frontend

- [ ] SSR/bootstrap state uses explicit public DTOs.
- [ ] Zero backend credentials in HTML bodies, hidden inputs, or attributes.
- [ ] Context-safe JSON serializers prevent breakout into executable source.
- [ ] Client bundles and source maps hold zero static server secrets.
- [ ] Browser API prefetches exclude extra credential fields.
- [ ] Cached private pages enforce user/tenant/resource scope or `no-store`.
- [ ] XSS protections stay enforced even when no secrets reside in the DOM.
- [ ] Client-facing signed URLs/tokens enforce TTL, scope, logging, and referrer policies.

### E. Email / PDF / Artifacts

- [ ] Email renderers receive zero SMTP/API provider credentials.
- [ ] Recipients are server-authorized, never derived from untrusted template text.
- [ ] Preview sends use synthetic values and approved test recipients.
- [ ] OTP/reset links use purpose-specific DTOs without logging or caching.
- [ ] Email sending triggers strictly post-render/approval with idempotency.
- [ ] PDF view schemas hold zero secrets or nested config objects.
- [ ] PDF metadata, annotations, attachments, and temp artifacts are inspected.
- [ ] CSV/report schemas exclude credentials and unauthorized PII.
- [ ] Object-storage downloads enforce access checks, expiry, and cache isolation.
- [ ] Render failures never publish partial artifacts.
- [ ] External assets in PDFs/emails enforce URL/SSRF policies.

### F. Logging, Monitoring, and AI

- [ ] Template error responses never dump contexts, sources, or secrets.
- [ ] Structured logs use allowlisted metadata with redaction and retention.
- [ ] APM/error reporters do not auto-capture raw variables or token headers.
- [ ] Metric labels exclude credentials, PII, and high-cardinality sources.
- [ ] Renderer roles lack secret-store read access outside policy.
- [ ] LLM prompts and tool outputs exclude unneeded secrets.
- [ ] Retrieved documents carry zero authority to change tools or secret permissions.
- [ ] Tool executors enforce actor, resource, operation, and destination checks.
- [ ] Tool proposals, authorizations, and executions audit separately.
- [ ] Security scanners/monitors never echo matched secrets onto dashboards.

### G. Testing and Response

- [ ] Positive render controls verify public view rendering works accurately.
- [ ] Context spies verify exact keys/values passed to renderers.
- [ ] Synthetic sentinels stay absent across HTML/SSR/email/PDF/caches/logs.
- [ ] Cross-tenant fixtures test real resources rather than nonexistent IDs alone.
- [ ] Error/debug paths and custom helpers are tested.
- [ ] Browser DOM tests inspect hidden attributes, hydration state, and network requests.
- [ ] Email sender allowed/denied tests use fake ports.
- [ ] PDF metadata and artifact download permissions have integration tests.
- [ ] Cache invalidation and tenant scoping have regression tests.
- [ ] Client build artifacts are re-audited across env/toolchain changes.
- [ ] LLM/tool regressions prove zero unauthorized sends or secret disclosure.
- [ ] Incident runbooks define revocation, rotation, evidence, and containment per severity.
- [ ] No test is marked PASS unless it exercises the intended boundary.
- [ ] Real credentials are never used as fixtures.
- [ ] Runtime passes are never claimed without actually running tests.

## 35. Process for Removing This Anti-Pattern from Live Systems

### Phase 1 — Inventory Secret-to-Template Dataflows

1. Catalog template engines, loaders, environment globals, and custom helpers.
2. List routes, GraphQL resolvers, queue workers, and email/PDF/SSR renderers.
3. Inventory secret sources: vaults, env, credentials, sessions, app configs, SDK clients.
4. Hunt wide object passes: `context.update(config)`, `render(**locals())`, `render(view=entity)`, `JSON.stringify(serverState)`, service container injections.
5. Map outputs and downstream sinks: HTML/SSR, emails, PDFs, exports, CDNs, logs/APM, LLM tools.
6. Record owners, tenant scopes, privacy classifications, template authorship, and capability tiers.

Treat this as a **dataflow inventory**, not a simple grep for `secret`. Secrets hide inside connection strings, headers, signed URLs, or nested SDK objects whose names never contain "password."

### Phase 2 — Classify Data and Set Output Policies

- Classify fields as public, tenant/user-private, or confidential credentials.
- Define intended recipients and outputs for every render operation.
- Design explicit view schemas: `PublicCardView`, `EmailView`, `InvoicePDFView`, `PublicBootstrapState`.
- Define structured error/log fields without context dumps.
- Specify one-time token exceptions with purpose, TTL, and recipient contracts.
- Separate permissions across template authors, operators, secret managers, email senders, and tool approvers.
- Version and require approvals on sensitive schema changes.

### Phase 3 — Refactor Context Builders and API Signatures

**Before:**

```typescript
// Anti-pattern.
async function previewProfile(account: AccountEntity, config: AppConfig) {
  return renderer.render("profile", { account, config });
}
```

**After:**

```typescript
type PublicProfileView = Readonly<{
  displayName: string;
  publicHandle: string;
  isVerified: boolean;
}>;

async function previewProfile(
  actor: AuthenticatedActor,
  accountId: string,
  repo: AccountRepository,
  renderer: Renderer
) {
  const account = await repo.getAuthorizedProfile(
    actor.tenantId,
    actor.userId,
    accountId
  );

  // Typed projection: never pass raw entities or configs.
  const view: PublicProfileView = {
    displayName: account.displayName,
    publicHandle: account.publicHandle,
    isVerified: account.isVerified,
  };
  return renderer.render("profile-card-v2", view);
}
```

These interfaces represent **conceptual contracts**, not specific libraries. Ensure `getAuthorizedProfile` genuinely enforces object policies and `Renderer` carries zero privileged globals; TypeScript annotations never enforce runtime checks on untrusted data.

### Phase 4 — Lock Down the Template Runtime

- Close arbitrary template-source ingestion paths lacking valid use cases.
- Separate trusted server templates from tenant-custom templates.
- Ban/remove privileged globals, helpers, and filter callbacks.
- Enforce restricted DSLs/AST allowlists wherever template authoring exists.
- Remove secret stores and privileged identities from render workers.
- Cap CPU, heap, output sizes, partials, and networking.
- Keep template variables purely as data, never executable expressions.
- Enforce context-specific HTML autoescaping/encoding.
- Keep URL/file/OS/DB actions behind authorized backend adapters.

### Phase 5 — Protect Outputs and Secondary Sinks

- Route SSR/hydration JSON through public state schemas and HTML-safe serializers.
- Use typed bodies in email renderers while confining credentials to sender adapters.
- Verify PDF metadata, attachments, and scratch artifacts.
- Block cross-tenant HTML caching.
- Limit logs/APM to allowlisted metadata without request contexts.
- Keep raw secrets out of LLM prompts and third-party monitors.
- Enforce purpose, recipient, expiry, and `no-store` on signed URLs/OTPs.
- Validate external tool destinations and output classifications.

### Phase 6 — Regression Tests and Synthetic Sentinels

```mermaid
flowchart TD
    A["Secret inventory + source-to-sink map"] --> B["Output-specific DTO projection"]
    B --> C["Template environment review"]
    C --> D["Synthetic sentinel tests"]
    D --> E["SSR/email/PDF/log/cache integration"]
    E --> F{"Any secret/capability exposure?"}
    F -->|"Yes"| G["Fix context, globals or sink"]
    G --> D
    F -->|"No"| H["Canary + policy monitoring"]
```

Verify per layer:
- **Allowed:** Public values render cleanly without corrupting Unicode or punctuation.
- **Denied:** Cross-tenant callers get zero renders/downloads.
- **Context:** Spies receive exact allowed fields with zero secrets/capabilities.
- **Output:** Zero sentinels in HTML/SSR/PDF/email/cache/logs.
- **Error:** Failing renderers emit zero context dumps.
- **Tool:** Unauthorized recipients/destinations trigger zero sends/egress.
- **Regression:** Adding domain fields leaves public view schemas unchanged.

### Phase 7 — Rollout and Historical Review

- Test in staging using fake credentials, synthetic tenants, and restricted logging.
- Canary roll out per route/tenant/region with clear ownership.
- Audit historical output artifacts where leak paths previously existed.
- Rotate/revoke real credentials with key owners per incident/risk policy.
- Monitor secret-store reads from renderer roles, context policy violations, and anomalous egress.
- Keep rollback/disable switches ready if new builds leak fields.
- Never work around a failing template by passing full config back in.
- Record approvals, deployed versions, tests actually executed, and remaining unknowns.

### Phase 8 — Long-Term Governance

- Require code review and classification for new public DTO fields.
- Review new helpers/partials for privilege and resource cost.
- Run static checks against `locals()`/`__dict__`/raw config spreads at render calls.
- Include schema snapshots and cache/SSR integration tests in CI.
- Keep secret inventories and role permissions current.
- Re-audit vendor/engine upgrades, debug defaults, and telemetry capture settings.
- Feed incident lessons into regression fixtures, ownership, and runbooks.
- Never equate clean UI screenshots with complete remediation.

## 36. Decision Flow and Invariants to Prove

### 36.1. Sequential Review Questions

```mermaid
flowchart TD
  A["A new value enters template pipeline"] --> B{"Is it a credential or privileged capability?"}
  B -->|"Yes"| C["Keep in backend capability/service; do not pass to template"]
  B -->|"No"| D{"Authorized for target recipient?"}
  D -->|"No"| E["Deny / minimize the output"]
  D -->|"Yes"| F{"Approved field of typed view?"}
  F -->|"No"| G["Review field classification and schema"]
  F -->|"Yes"| H{"Trusted template source and safe helpers?"}
  H -->|"No"| I["Restrict DSL/source, remove unsafe globals"]
  H -->|"Yes"| J["Context-safe rendering and output controls"]
  J --> K["Inspect SSR/email/PDF/cache/log/tool sinks"]
  K --> L["Test exact context + authorized output + no secret"]
```

### 36.2. Invariant Table

| Invariant | Desired Evidence |
|---|---|
| Credentials never enter renderers | DTO/context spies and environment reviews |
| Privileged secret accessors absent from helpers | Registry/worker identity tests |
| User text cannot dictate template source | Approved loaders/DSL policies |
| Rendered fields authorized for recipient | Actor/resource/output authorization |
| HTML/SSR omit backend credentials | Response/bootstrap/DOM tests |
| Email renderers hold zero SMTP/API keys | Port boundary/context assertions |
| One-time codes reach only verified recipients | Purpose/TTL/send authorization tests |
| PDF metadata/artifacts leak zero secrets | Format-specific output verification |
| Logs/APM never capture raw contexts | Synthetic error-path telemetry tests |
| Caches never leak cross-tenant | Two-tenant scoped cache integration |
| LLMs receive zero full configs/credentials | Prompt/data-contract inspection |
| Tool actions cannot trust untrusted text | Typed gate/denied-effect tests |
| Render failures never publish partial artifacts | Worker/artifact lifecycle tests |
| Rotation addresses historical exposure | Incident plan/key-usage audits |
| Domain model additions do not leak publicly | Exact view snapshots/reviews |
| Availability and performance stay bounded | Output/CPU/memory/quota tests |

### 36.3. Evaluating Trade-Offs

Do not rip out template customization where genuine business demand exists—**narrow permissions instead**:
- Limit custom tenant templates to placeholders and capped conditionals/loops.
- Offer preapproved reusable partials and pure helpers.
- Forbid secret objects, HTTP, SQL, and shell calls.
- Scope each operation's context solely to authorized fields.
- Isolate workers with tight resource budgets and egress limits.
- Require review/approval whenever features add privileges.

Conversely, simple profile pages need zero custom template engines or secret access. **The simplest design meeting business goals sharply cuts incident blast radius.**

### 36.4. Four Questions Whenever Seeing `render(context)`

1. **Who owns the template source?** Can user/CMS/LLM text be compiled?
2. **What sits inside `context`?** Are there objects, secrets, privileged methods, or fields beyond the recipient's scope?
3. **Where does output flow?** HTML/SSR, emails/PDFs, logs/caches, or tools/LLMs?
4. **Who authorizes side effects?** Do backends check permissions on signing, sending, DB writes, and network calls?

Whenever answers remain unclear, shrink contexts/capabilities and document unverified scope—never assume autoescaping or sandboxes suffice.

## Key Takeaways

**"Passing secrets into templates" is an anti-pattern creating unnecessary exposure for credentials and sensitive data.** Once tokens or token-fetching objects enter a render environment, template sources, helpers, debug handlers, SSR hydration, email/PDF outputs, caches, logs, and LLM/tool chains all become leak paths requiring defense. **Not printing a secret today** proves nothing against template edits tomorrow.

Defense priority order: **keep raw secrets and privileged capabilities out of renderers**; build **recipient- and purpose-specific allowlisted DTOs** backed by pre-render actor/resource authorization; enforce trusted template sources or restricted DSLs; allow only pure helpers; keep signing, sending, and secret brokering behind operation-authorized backend services. Pair with context-appropriate output encoding/sanitization, SSR/email/PDF/cache/log controls, sandboxing/quotas, and verification tests.

Controlled exceptions exist when delivering **OTPs or single-use links** to verified recipients—governed as **controlled disclosure** with strict purpose/TTL/scope/no-log/no-cache rules, never as an excuse to inject provider API keys, refresh tokens, or signing keys into views. Signed links themselves act as bearer capabilities requiring protection.

**Tests must observe the exact boundaries:** context spies confirm renderers receive strictly permitted fields; positive controls confirm rendering works; output assertions span HTML/SSR/emails/PDFs/metadata/logs/caches; cross-tenant and tool tests confirm zero out-of-scope side effects. Upon discovering a leak, combine containment, evidence preservation, risk-appropriate rotation/revocation, and historical artifact checks rather than merely editing a template string.

**Final invariant:** a template may know solely **the minimal data needed to present to an authorized recipient**, never holding **backend authentication secrets, secret-fetching objects, or privileged execution rights**—whether rendering HTML, emails, PDFs, SSR state, custom DSLs, or AI-assisted drafts.
