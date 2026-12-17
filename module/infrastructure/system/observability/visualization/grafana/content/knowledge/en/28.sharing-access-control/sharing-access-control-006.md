# Evaluating Panel Embedding and External Sharing Under Authentication Models

## 1. Scenario: A Chart Needs to Appear on a Customer Portal

An operations team uses Grafana to monitor a payment system. The internal dashboard shows 5xx error ratio and p95 latency from Prometheus, logs via Loki, and traces via Tempo. The product team asks to embed a "Payment Status" panel on the partner support portal, while the security team requires that Partner A users must never see Partner B's data.

There are at least four approaches that are easily confused:

- Sending a **link to the panel** in Grafana.
- Embedding an **iframe** of the panel inside another web page.
- Creating an **externally shared dashboard** with an external URL.
- Exporting a **snapshot/image/report** and sending it to viewers.

Each option relates differently to login, dashboard view permissions, datasource query permissions, data freshness, and recipient scope. The fact that a URL renders in an administrator's browser **proves neither** that external recipients will view it properly **nor** that data is safely scoped.

This lesson belongs to the **Sharing and Access Control** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module: designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Learners use **Explore, panels, variables, transformations, signal linking, access control, and provisioning** to analyze system incidents while protecting data during sharing.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **authentication**, **authorization**, login sessions, shared links, and iframes.
2. Choose among internal links, authenticated iframes, externally shared dashboards, snapshots, and images/reports by audience.
3. Verify panel embedding support in **Grafana OSS/Enterprise** and **Grafana Cloud** limitations.
4. Explain the roles of `allow_embedding`, `X-Frame-Options`, `Content-Security-Policy`, and `SameSite` cookies.
5. Describe controlled SSO/JWT or auth proxy integration without exposing credentials.
6. Assess the pros and risks of anonymous access and anyone-with-the-link sharing.
7. Know the limitations of externally shared dashboards regarding **variables, Tempo, library panels, exemplars, annotations**, and datasource plugins.
8. Check permissions across dashboards/folders, datasources, backends, and tenants.
9. Test scenarios: logged-out, Viewer, cross-tenant, expired sessions, revoked permissions, and misconfigured cookies.
10. Build a sharing/embedding approval checklist with accountable owners, traffic monitoring, and revocation plans.

> **Foundational Principle:** Decide **who can view which data, for how long, and how access is revoked** before choosing iframes, links, or snapshots. Long/unguessable URLs, short links, or iframes are delivery mechanisms; they do not turn into an authorization layer on their own.

## 2. Four Frequently Confused Concepts

| Concept | Function | Example | What it does not solve |
| --- | --- | --- | --- |
| **Authentication** | Identifies who the viewer is | Grafana login, OAuth/OIDC, SAML, proxy/JWT | Does not decide what they may read |
| **Authorization** | Permits an action on a resource | Folder/dashboard view and datasource query permissions | Does not create a login session |
| **Embedding** | Places Grafana UI inside another page | HTML `iframe` pointing to a panel | Does not bypass authentication/authorization |
| **Sharing/publication** | Grants another access mechanism | Internal link, external link, snapshot | Does not imply equal security levels |

### 2.1. Successful Authentication Does Not Grant Authorization

An employee can log into Grafana via SSO successfully yet lack permission to read `Payments / Production`. When an iframe loads that page, the proper outcome is access denied—not automatic display simply because the user logged in.

### 2.2. Difference Between a Link and Data

A standard link merely addresses a resource **governed by access controls**. Conversely, an **externally shared – Anyone with the link** URL permits access via external sharing even if the recipient has no account in the Grafana organization. Treat such a link as an asset that can be forwarded.

### 2.3. An Iframe Is Not a Security Boundary

An iframe lets a portal embed UI from another origin, yet the hosting portal page does not control Grafana's backend. **The backend must independently authenticate and authorize every request**, while embedding must pass browser and proxy protections.

## 3. Quick Decision Matrix by Audience

| Audience / goal | Mechanism to evaluate first | Key requirements | Notes |
| --- | --- | --- | --- |
| Colleague with a Grafana account | **Share internally** | Login + dashboard/datasource permissions | Link grants no extra permissions |
| Staff viewing a panel inside an internal portal | **Authenticated iframe** on self-managed Grafana | Embedding allowed, session/SSO, ACLs | Browser cookies/CSP often block |
| Customers viewing public aggregate status | **Externally shared dashboard** or dedicated status page | Data cleared for publication | No Grafana org login when anyone-with-link |
| Named partners needing restricted recipients | **Specific people** if supported by feature/plan, or custom auth portal | Identity, revocation, data isolation | Email sharing is private preview per docs |
| Sending point-in-time status | **Snapshot/PNG/PDF** | Review content before publication | Delivered copies can be duplicated |
| Dashboard with Tempo trace waterfalls and dynamic variables | **Authenticated internal link** or custom app | Preserve Explore/Tempo/variables | External share does not support all these parts |
| Embedding a Grafana Cloud panel via iframe | **Do not treat as a supported feature** | Choose links/external dashboards or custom solutions | Grafana Cloud does not support panel embedding |
| Per-tenant data, PII, or secrets | **Never public**; authenticated portal + backend isolation | Prove tenant boundaries | URL filters are not ACLs |

This matrix guides direction rather than replacing security assessments or verifying actual capabilities of your Grafana deployment.

## 4. Decision Flow from Need to Mechanism

```mermaid
flowchart TD
    A["Who needs to view?"] --> B{"Can they log into Grafana/SSO?"}
    B -->|Yes| C{"Only need to open a link?"}
    C -->|Yes| D["Share internally + ACL"]
    C -->|No, portal needed| E{"Self-managed Grafana and iframe permitted?"}
    E -->|Yes| F["Iframe with session/SSO + RBAC + browser tests"]
    E -->|No| G["Link opening outside portal or render/report"]
    B -->|No| H{"Is data cleared to be public?"}
    H -->|No| I["Design custom auth / specific people if available"]
    H -->|Yes| J{"Need live updates?"}
    J -->|Yes| K["Externally shared dashboard / status view"]
    J -->|No| L["Snapshot / image / PDF"]
```

Key point: **"cannot log in" is never a valid reason to enable anonymous access**. If data cannot be public, implement proper authentication and authorization.

## 5. Internal Link Sharing: Default Choice When Accounts Exist

Per current Grafana UI:

1. Open the dashboard and save edits.
2. Select **Share → Share internally**.
3. Pick Lock time range if the link should point to a fixed window; optionally choose theme or shortened link.
4. Copy the link for users who already hold permissions.
5. For a single panel, open panel actions → **Share link** and copy the panel link.

**Important:** Recipients **still require matching Viewer/read permissions**. A shortened link only shortens the URL; it is not a password.

### 5.1. Time Range Is Part of Data Meaning

A link with `from=now-1h` shifts based on when it is opened; a link with absolute timestamps replays the historical investigation window. Depending on the situation:

- Operational monitoring: relative range can make sense.
- Incident postmortem reports: absolute range may be essential.
- Scoped data sharing: watch out for viewers altering the time range themselves.

### 5.2. Variables Are Not Access Permissions

A URL can pass `var-service=checkout` or `var-environment=prod` to select data, yet a viewer editing parameters must never expose out-of-scope data. Block sensitive data at the backend/datasource/tenant layer rather than relying on variable defaults.

### 5.3. Test Links in Unprivileged Sessions

Do not just click the link while signed in as Admin. Test with a properly scoped Viewer account and an unauthorized account. The latter must be blocked even with the exact URL.

## 6. Panel Embedding via Iframe: Where Is It Supported?

Grafana docs describe **Share embed** to place a single panel inside another page via `iframe`. Basic prerequisites:

- Viewer is logged into Grafana **or** a self-managed instance has anonymous access permitted.
- The instance allows embedding; frame protection settings do not block it.
- The browser actually sends cookies/sessions or uses a supported auth mechanism.
- The viewer holds sufficient dashboard/panel/datasource permissions.

**Critical product distinction:**

| Product | Panel iframe embedding | Anonymous access |
| --- | --- | --- |
| Grafana Open Source (self-managed) | Supported when properly configured | Configurable; must evaluate risk |
| Grafana Enterprise (self-managed) | Supported when properly configured | Configurable; licensing implications apply |
| Grafana Cloud | **Unsupported** per current docs | **Unsupported** per current docs |

Do not cite old forum posts or screenshots from another edition as proof that Cloud can enable `allow_embedding`.

### 6.1. Use Share Embed Instead of Guessing URLs

1. Open a saved dashboard.
2. Hover over the panel and open the actions menu.
3. Select **Share embed** if supported by the instance.
4. Choose time-range locking and theme appropriately.
5. Copy the HTML generated by Grafana.
6. Place it in an authorized lab portal.
7. Log in and test with a real Viewer user and an unauthorized user.

UI labels/paths can vary across releases. If Share embed is missing, check product, permissions, and config; do not attempt to bypass by crafting URLs manually.

## 7. Iframe HTML Sample: Authorized Environments Only

A **structural example**, not a real URL:

```html
<section aria-label="Checkout status">
  <h2>Checkout error ratio</h2>
  <iframe
    title="Grafana: checkout error ratio over 60 minutes"
    src="https://grafana.internal.example/d-solo/EXAMPLE_UID/checkout-overview?orgId=1&from=now-1h&to=now&panelId=2"
    width="900"
    height="380"
    loading="lazy"
    referrerpolicy="strict-origin-when-cross-origin">
  </iframe>
  <p>
    Only users authorized in Grafana can view this chart.
  </p>
</section>
```

**Never copy dummy URLs into production.** Panel paths/identifiers vary by schema/version; obtain the URL from **Share embed** on your live instance.

### 7.1. Why Set `title`?

The iframe `title` helps assistive technologies and users understand the frame's content; it does not replace the title/Description inside Grafana.

### 7.2. Never Put Secrets in `src`

Strictly avoid embedding:

- Passwords or basic auth credentials.
- Grafana service account tokens.
- Long-lived JWTs.
- Tenant secrets.
- API keys in query strings.
- PII in URLs.

URLs can be recorded in browser history, reverse proxy logs, analytics, screenshots, and forwarded links. Use sessions/SSO or controlled backend mediation.

### 7.3. Do Not Loosen Sandbox/Allow Policies Arbitrarily

Iframe `sandbox` attributes and browser permissions can break Grafana interactivity/login flows. Never simply disable all browser restrictions to "fix" a blank frame; inspect requirements and threat models first.

## 8. `allow_embedding` and Clickjacking Protection

On self-managed Grafana, `[security] allow_embedding` defaults to `false` per docs. When false, Grafana sends `X-Frame-Options: deny`, instructing browsers not to render pages inside an iframe.

If the use case and security review permit embedding, administrators can configure:

```ini
[security]
# Deploy only after threat model approval
allow_embedding = true

# Protect cookies over HTTPS
cookie_secure = true

# Common value; verify SSO and site compatibility
cookie_samesite = lax
```

This is an **illustrative snippet explaining config keys**, not a recommendation to enable embedding organization-wide. Enabling `allow_embedding` removes a layer of **clickjacking** defense: another site could frame Grafana and trick users into unintended actions.

### 8.1. Defenses After Allowing Iframes

If internal embedding is required, consider layered controls:

- Allow only approved portal origins via application/reverse-proxy frame policies where supported.
- Add or enforce **Content-Security-Policy: frame-ancestors** appropriately.
- Protect sessions, enforce CSRF defenses, and audit cookie policies.
- Restrict Grafana to an internal domain/network or dedicated instance.
- Enforce least-privilege Viewer/read permissions and datasource isolation.
- Monitor usage and plan to disable embedding when no longer needed.

Conceptual reverse-proxy header policy example (verify compatibility with existing response headers):

```text
Content-Security-Policy: frame-ancestors 'self' https://portal.internal.example
```

`frame-ancestors` lists origins allowed to **embed** the page. It differs from `frame-src`, which controls on the parent page where iframes may load from. Never set `frame-ancestors *` or strip CSP entirely just to make a frame load.

### 8.2. Headers Can Originate from Multiple Layers

Grafana, ingress, reverse proxies, CDNs, and portals can append overlapping headers. If an iframe is blocked by `X-Frame-Options`/CSP, inspect final response headers in browser DevTools rather than looking only at `grafana.ini`.

### 8.3. Never Treat Enabling Embed as Harmless

Removing `X-Frame-Options: deny` without restricting allowed embedders expands clickjacking exposure. Permit iframes only on systems with explicitly defined origins and access controls.

## 9. Browser Sessions, `SameSite`, and Blank Iframes

An iframe involves two contexts:

- **Top-level page:** e.g., `https://portal.example.com`.
- **Embedded resource:** e.g., `https://grafana.example.com`.

They can be **cross-origin** yet **same-site** if they share scheme and registrable domain. Origin and site are **not synonymous**. `SameSite` cookies are evaluated by site, not just hostname.

### 9.1. Same-Site Case

`portal.example.com` and `grafana.example.com` share HTTPS and the site `example.com`, so `SameSite=Lax` cookies can work with embedding if remaining policies allow and the user is logged in.

However, cookie Domain/Path, CSP, login flows, and browser policies can still interfere; always test live.

### 9.2. Cross-Site Case

`portal.customer.example` embedding `grafana.internal.example` is cross-site. In this context, default `SameSite=Lax` cookies are typically withheld as third-party cookies inside the iframe. Result: login loops, 401s, or blank frames.

Switching to `SameSite=None` and `Secure` may work technically in some cases, yet weakens protections and remains blocked by browsers that block third-party cookies. **Do not treat this as a default fix.**

### 9.3. OAuth/SAML Inside an Iframe

Identity provider login flows often block rendering login screens inside iframes per IdP frame policies. A cleaner pattern is having users **log in at the top level** via portal/SSO first and then return to the embedded page, provided Grafana holds a valid session and cookie/frame policies permit it.

### 9.4. Systematic Diagnosis Steps

1. Test opening the iframe URL **outside the iframe** in a new tab.
2. Check whether the user holds a Grafana login session.
3. Open Network → inspect 200/302/401/403 statuses.
4. Open Console → inspect X-Frame-Options/CSP errors.
5. Check cookies: `SameSite`, `Secure`, `Domain`, `Path`, and browser privacy policies.
6. Check reverse proxy root URL/subpath, TLS, and redirects.
7. Test in another browser with equivalent policies.
8. Evaluate auth architecture before altering security settings.

## 10. SSO/OAuth Authentication: The Portal Does Not Automatically Log Into Grafana

Two scenarios must be separated.

**Scenario A — Users have Grafana accounts and SSO:** The portal and Grafana share an identity provider, yet a proper Grafana session must still be established. The portal authenticating the user does not automatically create cookies/sessions for Grafana's origin.

**Scenario B — Portal has its own identity system:** Requires a Grafana-supported identity federation mechanism such as OIDC/OAuth, SAML, or auth proxy/JWT depending on edition and architecture. You cannot merely pass `user_id` or `tenant` in the iframe URL and treat the user as authenticated by Grafana.

### 10.1. Why Role Mapping Matters

Viewers must map to the right Grafana organization/role/team/folder. Syncing "can log in" without syncing permissions easily produces unintended Editors/Admins or Viewers seeing more dashboards than intended.

### 10.2. Session Lifetime and Revocation

SSO sessions, Grafana sessions, and IdP entitlements have separate lifecycles. A user revoked at the IdP may still hold an active Grafana session until expiry depending on config. For sensitive data, design logout/revocation and periodic permission checks rather than relying solely on disabling a portal account.

## 11. JWT or Auth Proxy: Using Trust Boundaries Properly

Self-managed Grafana can support **JWT authentication** and **auth proxy**. In an authenticated portal architecture, a trusted reverse proxy validates identity and forwards signed/verified claims to Grafana.

```mermaid
sequenceDiagram
    actor U as Viewer
    participant P as Portal
    participant X as Trusted reverse proxy
    participant G as Grafana
    participant D as Prometheus/Loki
    U->>P: Log in via IdP/SSO
    P-->>U: Valid portal session
    U->>X: Open frame via protected endpoint
    X->>X: Verify session and tenant
    X->>G: Forward verified identity
    G->>G: Apply Grafana RBAC/authorization
    G->>D: Query per backend policy
    D-->>G: Authorized data only
    G-->>U: Panel results
```

**This diagram is a reference architecture, not automatic deployment.** Authorization is required at the proxy, Grafana, and datasources.

### 11.1. JWT Header Beats URL Token Whenever Possible

Per Grafana JWT docs, a reverse proxy can pass a JWT to Grafana in an HTTP header. Security requirements:

- Proxy trusts only authenticated sessions.
- Strip any client-supplied identity headers before injecting trusted headers.
- Protect the proxy ↔ Grafana channel; prevent clients from hitting Grafana directly and bypassing the proxy.
- Validate signature, issuer/audience, expiration, and user mapping per Grafana config.
- Never reuse an Admin account to display data to everyone.
- Use short TTLs, monitor permissions, and revoke when needed.

### 11.2. JWT in URLs Is Discouraged

Grafana supports JWT URL login options in certain setups, yet docs warn tokens can leak in logs and allow session hijacking. Lesson patterns **never** put real JWTs or secrets into URLs. For new applications, prefer mechanisms that keep bearer tokens out of query strings.

### 11.3. Never Accept Identity Headers Directly from the Internet

If `X-WEBAUTH-USER` or another identity header is configured for auth proxy, only the protected reverse proxy may supply it. Never expose the backend endpoint so browsers can spoof headers and read data under someone else's identity.

## 12. Anonymous Access: It Works, Yet Changes the Risk Model

Self-managed Grafana OSS/Enterprise allows configuring **anonymous authentication**; if enabled, unauthenticated users access resources under the anonymous organization role, commonly configured as Viewer.

Example *only to recognize the setting*:

```ini
[auth.anonymous]
enabled = false
# Never flip to true merely to fix a broken iframe login
```

Enabling anonymous access to make an iframe load can broaden who can read your Grafana instance. The `Viewer` role alone does not prove safety: inspect folder/dashboard permissions, datasource query access, and Internet exposure.

### 12.1. When to Consider It?

Only for data genuinely cleared for public release and reviewed, on a well-isolated instance/organization. For internal production data or sensitive multi-tenant data, avoid enabling anonymous access on primary operational Grafana instances.

### 12.2. Why Anonymous Differs from Externally Shared

Anonymous allows unauthenticated access into Grafana at the **instance/org level**, whereas externally shared dashboards are a **per-dashboard publication mechanism** with its own constraints. Scopes and query surfaces can differ markedly.

### 12.3. Grafana Cloud

Per current docs, Grafana Cloud does not offer anonymous access or panel embedding in this way. Never look for workarounds to bypass managed service restrictions.

## 13. Externally Shared Dashboards: Publishing a Dashboard by URL

**Externally shared dashboards** is the current name for what used to be called **Public dashboards**. The goal is allowing people outside the Grafana organization to view a published dashboard.

In **Anyone with the link** mode:

- Anyone holding the URL can access the dashboard.
- The dashboard is shared in **read-only** mode.
- Viewers cannot run arbitrary queries through this channel; only queries saved on the source dashboard execute.
- Data can still refresh via the permitted queries.
- External viewer traffic can add load to backends.

**Read-only does not mean harmless.** Saved queries can still expose total revenue, tenant names, hostnames, internal labels, or logs/annotations—even when viewers cannot edit queries.

### 13.1. Workflow to Create Anyone-with-the-Link

Per UI docs:

1. Confirm the dashboard contains only data cleared for sharing.
2. Save the dashboard and review every panel/query/annotation.
3. Select **Share → Share externally**.
4. Select **Link access: Anyone with the link** if policy allows.
5. Acknowledge that the dashboard will be public via the link.
6. Decide whether viewers may change the time range.
7. Check annotation display options and tag-based annotation risks.
8. Grab the external URL; test in an incognito session.
9. Record owner, purpose, expiry, and **Pause/Revoke** steps.

Per docs, creating a public share requires Admin or `dashboards.public:write` / equivalent fixed role; not every Editor automatically holds this permission.

### 13.2. An "Unguessable URL" Is Not Authentication

Never distribute an external URL as if it were a long-lived secret. Recipients can forward it or save it into chats, reports, or public docs. If data is unsuitable for any arbitrary holder of the link, do not use this mode.

## 14. Sharing with Specific People via Email: Check Availability

Grafana docs describe the **Only specific people** option, designating recipients by email, available in **Grafana Enterprise/Grafana Cloud**—though in **private preview** at the time referenced. Verify tenant/plan and contact support if the feature is not yet enabled.

Per the documented mechanism:

- Recipients get a **one-time link** valid for roughly **1 hour**.
- Once redeemed, viewers retain access to the shared dashboard for roughly **30 days**.
- Viewing rights bind to the browser cookie/session redeeming the link.
- Individual viewers can be revoked via administrative controls.
- A one-time link does not replace stronger identity verification beyond email/true authorization architectures.

**Do not assume every instance includes this option.** Limits and pricing/licensing can change by version. For sensitive data requiring strong auth and tenant control, carefully evaluate whether it meets requirements.

## 15. Major Limitations of Externally Shared Dashboards

Current Grafana docs list notable limitations:

| Component / feature | Status in externally shared dashboards | Observability impact |
| --- | --- | --- |
| **Prometheus** | Confirmed supported datasource | Can display metric panels when queries are valid |
| **Loki** | Confirmed supported datasource | Can display logs if content is cleared for publication |
| **Tempo** | **Unsupported** per current docs list | Do not expect trace panels/waterfalls to work |
| **Variables and queries with variables** | **Unsupported** | Dashboards using `$service`/`$environment` may fail |
| **Library panels** | **Unsupported** | Replace with standard panels before publishing |
| **Exemplars** | Omitted | Do not rely on exemplar click-through to traces |
| **Frontend data sources** | Cannot retrieve data | Check backend plugin support |
| **Grafana Live/real-time event streams** | **Unsupported** | Do not depend on streaming updates |
| **Reverse Proxy data source functionality** | **Unsupported** | Panels relying on this mechanism are unsuitable |
| **Annotations** | Only a subset supported; caveats apply | Audit tags that might expose annotations from other dashboards |

**Note:** Datasources outside the confirmed/unsupported list may fall into unverified status. Check docs and test live rather than assuming internal dashboard behavior carries over.

### 15.1. Why Variables Are an Architectural Risk

An operational dashboard might contain:

```promql
sum(rate(http_requests_total{service="${service}",environment="${environment}"}[5m]))
```

In external sharing, variables and queries using variables are unsupported per docs. The UI letting you enable a share link does not turn that query into a compatible one.

The solution is building a **dedicated publication dashboard** with fixed/reviewed queries rather than sharing dynamic internal dashboards directly. Also verify fixed queries cannot cross tenant boundaries.

### 15.2. Why Tempo Is a Key Blocker

This module teaches metrics → logs → traces linking. However, external sharing does not support Tempo per current docs. Consequently, a dashboard combining Prometheus 5xx, Loki logs, and Tempo trace details will miss the trace portion when made public.

Never promise users full cross-signal workflows will run on an externally shared dashboard. Use authenticated internal Grafana or a dedicated application with proper APIs/proxies/permissions for trace workflows.

### 15.3. Annotations Can Leak Across Dashboards

Docs warn: **tag-based annotation queries** can return annotations from all dashboards in the organization matching the tags—including dashboards that are not externally shared. Never enable Show annotations on external views without auditing actual data scope.

## 16. Snapshots: Sharing Captured Data, Not Live Query Sessions

Grafana supports **dashboard/panel snapshots**. Per docs, snapshots strip sensitive elements like query text and panel links while keeping **visible metrics and series names** so the capture can be viewed; anyone with the link can access a published snapshot.

Key points to remember:

- A snapshot is a **point-in-time artifact**, not querying new telemetry.
- Explore/data links do not remain intact.
- Values/labels/series can still reveal internal info.
- Expiration times can be set and snapshots deleted via admin areas.
- If publishing to an external snapshot service, evaluate storage location and data policy.

### 16.1. Snapshots Are Not Automatically "Safe Because Queries Were Stripped"

For example, a series name `tenant_acme_payment_failures` or a log value with a user ID can still leak. Displayed data must be reviewed beforehand even with source queries removed.

### 16.2. Expiration/Deletion vs. Copied Artifacts

Deleting a snapshot cannot recall screenshots or downloaded copies. For sensitive data, prefer anonymized reports with DLP/approval workflows.

### 16.3. Local Snapshots vs. External Services

Grafana docs describe storing snapshots on the instance or `snapshots.raintank.io` depending on config/availability. Never send sensitive data to public snapshot servers. Grafana Cloud imposes its own configuration restrictions.

## 17. PNG, PDF, and Reports: Static Exports Are Also Data Distribution

Beyond iframes/snapshots, Grafana can generate panel images, PDF exports, or scheduled reports depending on version/edition.

| Format | Updates live? | Requires login after file delivery? | Risks |
| --- | --- | --- | --- |
| Panel image PNG | No | No, recipient has the file | Can capture sensitive data |
| PDF export | No | No after receiving PDF | Can be forwarded, indexed, kept long-term |
| Email report | Per send/schedule | Depends on email channel, not Grafana ACLs | Misdelivery or retention issues |
| Snapshot URL | No | Anyone with link can usually view | Public link and persisted snapshot data |
| Authenticated iframe | Can query live | Yes, per session/permissions | Login/cookie/CSP/tenant issues |
| Externally shared dashboard | Queries stored dashboard within scope | Anyone-with-link needs no Grafana org login | Public data via link, backend load |

Certain reporting capabilities depend on Grafana Enterprise/Cloud and the image renderer. Never assume they exist in OSS.

### 17.1. Avoid the Illusion That "Having a URL Keeps the File Protected"

An image-render URL may require login, yet **once downloaded, the PNG file** is no longer checked by Grafana permissions on each open. Distinguish auth-protected URLs from copyable static artifacts.

## 18. RBAC: Three Permission Layers Must Be Passed

When embedding authenticated panels, check at least three layers:

1. **User identity/organization:** user authenticates under their own identity, not a shared Admin user.
2. **Dashboard/folder permissions:** does the user have view access to the dashboard/parent folder?
3. **Data source/backend access:** is the user allowed to query the datasource and corresponding tenant data?

Enterprise/Cloud may include **Data source permissions** or LBAC/granular controls. OSS and backend configurations vary in RBAC scope. Never claim Viewer automatically restricts per label/tenant if the backend does not enforce it.

### 18.1. Folder Permissions Inherit Downward

A dashboard inside a broadly shared folder may remain readable even if you assign a narrow permission at the dashboard level. Per docs, folder and basic org role permissions combine; verify **effective permissions** instead of reading a single ACL line.

### 18.2. Authenticated User Does Not Equal Access to All Datasources

If the Grafana backend uses broad service credentials, a viewer might read more data than intended via queries allowed by dashboards/proxies unless controls exist at the right layers. Design source-side tenant boundaries rather than merely hiding panels.

### 18.3. Test Negative Cases

- Viewer A opens dashboard A: **PASS**.
- Viewer A opens out-of-scope dashboard B: **DENY**.
- Viewer B lacks datasource permissions: query must **DENY/ERROR clearly**, never silently fall back to Admin.
- Logged-out user opens internal iframe: **LOGIN/DENY**, never showing internal data.

## 19. Tenant Isolation: Why Frontend Filters Are Insufficient

Suppose a dashboard has a `tenant` variable. If a viewer changes the URL from:

```text
var-tenant=partner-a
```

to:

```text
var-tenant=partner-b
```

while queries run under broad datasource credentials without server-side policies, Partner B's data can leak. That is an authorization failure, not an iframe bug.

### 19.1. Design at the Right Layer

- Separate tenants in Loki/Tempo via multi-tenancy and verified trusted identity/headers.
- Use datasource permissions, LBAC, or backend query controls where supported by product/edition.
- Consider dedicated datasources/instances/organizations for distinct public datasets.
- In authenticated portals, backend/proxy resolves tenant claims from verified identity rather than trusting client-supplied tenant strings.
- Run negative tests: user A cannot alter variables/URLs/API requests to read user B's data.

### 19.2. An External View May Suit Aggregates While Remaining Unfit for Per-Tenant Details

For example, you might publish "system-wide aggregated error ratio" after privacy review. Yet a Loki dashboard showing raw logs by `tenant_id` is unfit for public release if customer identifiers or PII are present.

## 20. Threat Model for Embedding and Sharing

| Risk | Surface | Evaluation control |
| --- | --- | --- |
| **Clickjacking** | Allowing iframe embedding from untrusted pages | Review `allow_embedding`, CSP `frame-ancestors`, trusted portal |
| **Session/token leak** | Tokens in URLs, logs/referrers | Keep credentials out of iframe `src`; use sessions/proxies |
| **Cross-site cookie/CSRF** | Loosening `SameSite` policy without review | Preserve safe policies, test same-site/SSO |
| **Privilege escalation by Viewer** | Misconfigured dashboard/folder ACLs | Test effective permissions |
| **Cross-tenant query** | Client-controlled URL variables/labels | Backend-enforced tenant isolation |
| **Public link forwarding** | Anyone-with-link | Publish only public content; define revoke/owner |
| **Snapshot exposing sensitive info** | Visible series/log values | Redact/review before exporting |
| **Annotation leak** | Tag-based annotation queries | Disable or audit query scope |
| **Query amplification** | Public traffic/refreshes | Caching/rate limiting/budgets |
| **Incompatible dependencies** | Tempo, library panels, variables | Build external-specific dashboards, test |
| **Stale data** | Snapshots/images | Record timestamps and validity periods |
| **Lack of access monitoring** | Public/iframe portals | Access logs, usage audits, incident procedures |
| **Wrong context** | Time range, environment, source UID | Verify data contracts, titles, and panel inspect |

A threat model must yield concrete **allow/deny decisions**, not merely a theoretical list of risks.

## 21. Evaluating What Data May Appear Externally

Do not start with "is Share enabled?"—start with data classification:

| Data type | Default recommendation |
| --- | --- |
| Publicly communicated service status | Can consider externally shared/snapshot |
| Aggregated SLIs without tenant/internal topology | Evaluate publication per policy |
| Internal host/pod/cluster names | Restrict; can expose architecture |
| Raw logs from Loki | Never public by default |
| Trace IDs/spans from Tempo | Never public by default; can expose business flows |
| User IDs, emails, IPs, request payloads | Needs PII handling/redaction/explicit policy |
| Tokens, API keys, cookies, connection strings | Never publish |
| Partner-specific financial details | Requires authorization and tenant isolation |
| Incident annotations/triage notes | Do not enable external sharing without review |

### 21.1. Internal Dashboards Are Not Default Public Sources

Build a dedicated dashboard for external audiences with fewer panels, fixed queries, approved data, and no unsupported dependencies. Never flip public sharing on an internal incident dashboard holding raw logs, trace IDs, and annotations.

### 21.2. Redaction Must Happen Before or at the Data Boundary

Hiding tooltips or using CSS is not reliable redaction. Process at the query/backend/export layer so sensitive data **is never sent to the client**.

## 22. System Load Considerations When Exposing Externally

Externally shared dashboards can still hit backends with saved queries. External viewer counts can far exceed internal dashboard traffic.

Preliminary load-model example:

```text
8 panels × 3 queries/panel = 24 logical queries/refresh
500 concurrent viewers refreshing every minute:
24 × 500 = 12,000 logical query executions/minute
```

These numbers are an illustrative model, **not** actual network requests; caching, deduplication, batching, and backend behavior depend on configuration.

Mitigations:

- Consider caching/rate limits per Grafana edition and reverse proxy.
- Use public dashboards with few panels and few series.
- Cap allowed time ranges/windows.
- Never publish overly broad LogQL queries over raw logs.
- Monitor Prometheus/Loki CPU/query rate, quotas, and costs.
- Load-test in staging with synthetic data rather than sending public traffic straight to production.

## 23. Revocation and Sharing Lifecycle

**Internal link:** Revoking user, role, folder, or datasource permissions removes access once checks take effect; verify session caches and remaining token lifetimes.

**Authenticated iframe:** Revoke the viewer's identity/session or Grafana permissions; also check proxy/IdP sessions.

**Externally shared dashboard:** Grafana provides **Pause**, **Resume**, and **Revoke** actions for external links. Specific-people mode (if available) also supports revoking individual viewers.

**Snapshot:** Published snapshots can be deleted; screenshots/copies already saved by others cannot be recalled.

**PNG/PDF:** Already-delivered files cannot be "un-permissioned" by deleting the source dashboard.

### 23.1. Recommended Governance Cycle

1. Record owner, purpose, data classification, audience, and expiry.
2. Create links or artifacts through approved channels.
3. Test outside an Admin session.
4. Record audit logs and incident contacts.
5. Schedule periodic reviews (if applicable).
6. Pause/Revoke when no longer needed.
7. Verify further access is blocked.
8. Assess whether previously exposed data warrants incident response.

## 24. Comparing Query and Interaction Capabilities

| Capability | Internal link | Authenticated iframe | Externally shared | Snapshot/PNG |
| --- | --- | --- | --- | --- |
| Grafana/SSO login | Required | Required, unless self-managed anonymous | Anyone-with-link: no | No after downloading/viewing public snapshot |
| Live queries | Yes per permissions | Yes per permissions | Stored dashboard queries only | No |
| Variables | Yes per dashboard | Yes if user/permissions/render support | Unsupported per docs | Not live variables |
| Prometheus/Loki | Per datasource | Per datasource | Confirmed support | Captured data |
| Tempo/exemplars | Per datasource | Per datasource and UI | Tempo unsupported; exemplars omitted | No live trace queries |
| Runtime revocation | Via permissions/session | Via permissions/session/proxy | Pause/Revoke | Delete snapshot; downloaded files not recalled |
| Public exposure if URL forwarded | No if ACLs valid | No if ACLs valid | **Yes**, anyone-with-link | **Yes** for public snapshots/files |
| Cloud panel embedding | Not applicable | **Unsupported** | Separate mechanism | Export/snapshot per availability |
| Interactivity | Full per role | Frame/browser dependent | Limited per docs | Limited/static |

**Caution:** The internal/iframe columns do not imply every datasource feature works across all plugins, especially when browsers or portals restrict cookies/WebSockets.

## 25. Suggested Architecture Model for a Partner Support Portal

Suppose `checkout` data has public aggregates alongside internal logs/traces.

```mermaid
flowchart TD
    A["Partner portal"] --> B{"Partner authenticated?"}
    B -->|No| C["Public status page / aggregate data"]
    B -->|Yes| D["Portal backend resolves tenant and permissions"]
    D --> E["Dedicated reporting component returning valid tenant data only"]
    D --> F["Authenticated Grafana view (if permitted)"]
    F --> G["Grafana RBAC and datasource access"]
    G --> H["Prometheus / Loki / Tempo: tenant isolation"]
    I["Internal on-call"] --> J["Grafana full Explore/logs/traces"]
    J --> H
```

### 25.1. Iframes Are Not Mandatory

If you cannot prove an iframe preserves identity/tenant boundaries, the portal can serve **custom charts from an access-controlled backend API**, or open Grafana in a separate tab after SSO. Embedding is not the only solution.

### 25.2. When to Split a Dedicated Public Dashboard?

When the public metric subset is reviewed and cleared, build a dashboard containing only compatible Prometheus aggregates/selected Loki queries without Tempo trace views, variables, or library panels. Verify permissions so external audiences cannot reach other internal dashboards.

## 26. Pre-Enablement Evaluation Checklist

A proposal should answer at least:

1. **Audience:** who views and is individual identification required?
2. **Sensitivity:** do metrics/logs/traces expose PII, tenants, or topology?
3. **Freshness:** live data or point-in-time snapshot?
4. **Interaction:** are time ranges/variables/Explore/trace links needed?
5. **Product:** Grafana OSS, Enterprise, or Cloud? Which version?
6. **Browser:** same-site or cross-site portal, cookie policies?
7. **Security:** can auth, ACLs, CSP/frame origins, and rate limits be guaranteed?
8. **Dependencies:** are Prometheus/Loki/Tempo/plugins supported in that channel?
9. **Revocation:** how can access be halted?
10. **Cost:** query load/caching/budgets?
11. **Owner:** who approves, audits, and revokes?
12. **Negative tests:** who should be blocked and has it been tested?

If anything is missing that could expose data, do not enable external sharing/embedding in production.

## 27. Lab A — Share an Internal Link and Verify Permissions

**Objective:** understand links do not grant permissions.

Preparation: Grafana lab, two accounts `viewer-allowed` and `viewer-denied`, synthetic checkout dashboard.

1. Create `Lab Checkout Internal` dashboard using public metrics in the learning environment.
2. Set folder permissions so `viewer-allowed` can view and `viewer-denied` cannot.
3. Save the dashboard.
4. Share → Share internally → Copy link.
5. Open the link while logged in as `viewer-allowed`: record results.
6. Open as `viewer-denied` or incognito session: verify data is hidden.
7. Try Shorten link and confirm permissions remain unchanged.
8. Try locking the time range and note relative vs. absolute differences.

**Pass Criteria:** learners prove URLs grant no permissions and understand time ranges in links.

## 28. Lab B — Authenticated Iframe on Self-Managed Grafana

**Objective:** separate frame rendering from viewing permissions.

Perform only in an **admin-authorized Grafana OSS/Enterprise lab**; never alter production server settings.

1. Confirm the lab supports Share embed.
2. Grab iframe HTML from the `Checkout · Error rate` panel.
3. Place it in an approved lab portal page.
4. With embedding disallowed, observe frame/`X-Frame-Options` errors if any.
5. Have an administrator configure the test environment securely and review CSP/`frame-ancestors`; never use wildcards.
6. Log into Grafana as a Viewer with dashboard permissions; test the iframe.
7. Log out and retry: must prompt login/deny without anonymous access.
8. Switch to a Viewer blocked from the folder; verify no figures leak.
9. Open DevTools to inspect cookies, HTTP status, and CSP.

**Pass Criteria:** explain auth, iframe policy, and permission layers completely. Never use tricks to strip browser protections to pass the lab.

## 29. Lab C — Diagnosing `SameSite` and SSO Issues

**Objective:** explain why an iframe loads in a standalone tab yet fails inside a portal.

1. Prepare two lab portals: one same-site with Grafana (different subdomain) and one cross-site, if supported by the lab.
2. Use the same panel and Viewer account.
3. Log into Grafana at the top level then open the iframe.
4. Observe cookies/redirect statuses in DevTools.
5. Compare behavior when browsers block third-party cookies.
6. Document root cause: cross-site cookies, IdP frame restrictions, XFO/CSP, or permissions.
7. Propose preferred fixes: same-site architecture, top-level login, appropriate SSO/proxy, or opening a link instead of an iframe.
8. **Never** change global `cookie_samesite` to `None` just to finish the lab.

**Pass Criteria:** articulate origin ≠ site and avoid misdiagnosing 401/login loops as Prometheus failures.

## 30. Lab D — Testing an Externally Shared Dashboard

**Objective:** identify which features are supported when sharing externally.

Use only a **lab dashboard with synthetic data**, cleared for publication on a test network.

1. Create a dashboard with a Prometheus Stat, Loki Table, Tempo panel, a panel using variable `service`, and a lab library panel.
2. Try selecting Share externally → Anyone with the link if lab admins allow.
3. Confirm the public-exposure warning and `dashboards.public:write` permission.
4. Open the external URL in an incognito window.
5. Record which panels work; cross-check docs for Tempo, variables, library panels, and exemplars.
6. Test the time-range toggle if available.
7. Check annotation config; exclude sensitive annotations.
8. Return to Dashboards → Shared dashboards, Pause, then Revoke the link.
9. Confirm the link is unreachable after revocation.

**Pass Criteria:** accurately identify that externally shared dashboards are **not equivalent** to internal dashboards and do not support all signals.

## 31. Lab E — Comparing Snapshots with Live Sharing

**Objective:** understand lifecycle and remaining displayed data.

1. Use a lab dashboard with non-sensitive aggregate metrics.
2. Create a short-expiry snapshot via the Grafana UI.
3. Open the snapshot in an unauthenticated browser.
4. Confirm the snapshot does not run live queries when source metrics change.
5. Check which labels/series names remain visible.
6. Try deleting the snapshot or waiting for expiry per lab workflow.
7. Export PNG (if renderer exists) and analyze why downloaded files remain viewable after revoking the original link.
8. Compare with the internal link in Lab A.

**Pass Criteria:** distinguish live queries, public snapshots, and offline files; never say "snapshots are safe because queries are stripped."

## 32. Lab F — Testing Tenant Isolation

**Objective:** verify changing filters/URLs cannot bypass permissions.

Lab environment has synthetic data for `partner-a` and `partner-b`; test accounts are strictly bounded by backend policy.

1. Log in as the `partner-a` account.
2. Open the panel/report restricted to `partner-a` data.
3. Try changing `var-tenant` or request parameters to `partner-b`.
4. Confirm the backend still denies/never returns `partner-b`.
5. Try changing the time range to check against old data leakage.
6. Try direct datasource queries under valid permissions if allowed by lab policy; never attempt to bypass real environment controls.
7. Check logs/audits for denied accesses.
8. Document proof that permissions are enforced at the source, not just the UI.

**Pass Criteria:** prove tenant isolation with negative tests, not merely a screenshot showing the right filter.

## 33. Lab G — Partner Architecture Design and Review

**Objective:** choose auth/publication models instead of starting with iframes.

Scenario: `partner-portal` must display per-partner payment error rates with a button to open incident investigation, while Grafana Cloud does not support panel embedding.

1. Separate what may be public from what must be authenticated.
2. Build an audience × datasource × sensitivity matrix.
3. Rule out Grafana Cloud iframes per docs.
4. Evaluate an aggregate external dashboard if appropriate and queries are supported.
5. Design a dedicated API/report for per-tenant data.
6. Keep Tempo traces and raw Loki logs inside authenticated Grafana, never public.
7. Propose SSO or internal permissioned links.
8. Document audit, revocation, retention, and query-cost requirements.
9. Present diagrams and approval checklists to reviewers.

**Pass Criteria:** technical decisions fit the edition and never leak data just to achieve an embedded UI experience.

## 34. Lab H — Revocation Runbook and Post-Incident Check

**Objective:** simulate an accidentally forwarded external link without real risk.

1. Create a lab external link for a dashboard with synthetic data.
2. Record owner, creation time, approver, and link management path.
3. Simulate discovering the link was forwarded outside the group.
4. Pause the link and check access.
5. Revoke the link; confirm the old URL fails to load.
6. Identify downloaded snapshots/PNG copies that could still persist.
7. Document switching to a clean dashboard and issuing a new link if needed.
8. Propose recurrence prevention: pre-publish reviews, data classification, and alerts on access logs.

**Pass Criteria:** distinguish revoking live links from data already distributed via files/snapshots.

## 35. Troubleshooting: Link Works for Admin Yet Fails for Recipients

| Symptom | Likely cause | Safe check |
| --- | --- | --- |
| Internal URL works for Admin, 403 for Viewer | Dashboard/folder permissions | Test effective ACLs as Viewer |
| Panel shows only login screen | Missing Grafana session | Top-level login/SSO before iframe |
| Iframe shows "refused to connect" | `X-Frame-Options` or CSP | Browser Console/response headers |
| Grafana Cloud lacks Share embed | Cloud does not support panel embedding | Use alternative links/external share |
| Iframe loads in tab yet blank in portal | `SameSite`/third-party cookie/IdP restriction | DevTools cookies/redirects/frame policies |
| Login loop after SSO | Grafana session not created or cookie unsent | Check auth flow, site, and browser policy |
| Auth proxy shows wrong user identity | Header trust/proxy mapping | Check trusted proxy, reject client headers |
| Viewer sees wrong tenant data | Frontend variables do not enforce tenants | Backend authorization/LBAC/datasource scope |
| Changing URL `var-tenant` shows another tenant | Missing backend boundary | Halt publication, fix policy immediately |
| Externally shared link forwarded | Anyone-with-link needs no login | Pause/Revoke; never use for private data |
| External share Tempo panel blank | Tempo unsupported | Design alternate view, keep Tempo authenticated |
| External share loses variables | Variables unsupported | Fixed queries/dedicated public dashboard |
| Library panel vanishes externally | Library panels unsupported | Convert to standard panel before publishing |
| Exemplar links missing | Exemplars omitted | Do not rely on public metrics→trace links |
| Real-time panel stops updating | Grafana Live unsupported | Pick compatible polling queries |
| Annotations leak info outside dashboard | Broad tag-based annotation query scope | Disable/review tag-based annotations |
| Public dashboard spikes Loki CPU | Many viewers/heavy queries | Limit queries, caching/rate limits |
| Snapshot deleted yet screenshots remain | Data already copied | Incident response/data minimization |
| PDF/PNG opens after offboarding | Offline files lack Grafana ACLs | Control distribution channels/retention |
| JWT token appears in access logs | Token placed in URL | Revoke token, move to headers/sessions |
| Portal CSP permits iframe yet still blocked | Grafana/proxy also enforces frame policies | Check both `frame-src` and `frame-ancestors` |
| Folder ACL looks right yet still readable | Basic role/higher effective permission | Review org/folder/dashboard inheritance |
| Changing URL time range leaks data | Overly broad queries lacking data isolation | Enforce source-side constraints |
| "No data" mistaken for access block | Broken query/retention/filter/time | Distinguish 401/403 from query No data |
| Share specific people missing | Private preview/edition/feature flag | Check support/plan, do not assume present |
| Embed leaks info via referrer | URL carries secrets/sensitive context | Keep credentials/PII out of URLs |

## 36. Approval Checklist Before Sharing or Embedding

1. Have **audience** and individual identification requirements been defined?
2. Have metrics/logs/traces data been classified?
3. Are PII, secrets, tenant names, or topology present in labels/log values?
4. Have live queries, snapshots, and offline files been distinguished?
5. Has the edition been verified: Grafana OSS, Enterprise, or Cloud?
6. Is a genuinely supported panel embedding feature being used?
7. Have internal links and externally shared dashboards been distinguished?
8. Are unguessable/short URLs NOT relied on for protection?
9. If iframe, does `allow_embedding` have security approval?
10. If iframe, were `X-Frame-Options`/CSP checked on final responses?
11. Does `frame-ancestors` allow only approved origins without wildcards?
12. Was browser same-site/cross-site cookie behavior tested?
13. Were cookie `SameSite`/CSRF protections NOT weakened as a quick fix?
14. Do OAuth/SAML login flows work outside the iframe?
15. Are user identities mapped to accurate roles/teams/orgs?
16. Are shared Admin/service accounts NOT used for all viewers?
17. Are auth proxy/JWT headers supplied solely by trusted proxies?
18. Are tokens/secrets absent from iframe `src`/URLs/query strings?
19. Are TLS/HTTPS and `Secure` cookies enabled for sessions?
20. Were dashboard/folder permissions verified as Viewer?
21. Are datasource/backend permissions enforced?
22. Does tenant isolation have negative tests?
23. Can URL variables/time ranges NOT exceed scope?
24. If externally shared, is every panel/query cleared for public release?
25. Were variables/library panels/Tempo/exemplars/Live restrictions checked?
26. Were tag-based annotations and leak risks reviewed?
27. Were query loads calculated and refresh/rate limits applied?
28. If snapshot/PNG/PDF, were visible data and retention reviewed?
29. Are owner, approver, purpose, and expiry/review dates recorded?
30. Do Pause/Revoke/disable controls and post-revocation checks exist?
31. Were incognito, expired sessions, and denied accounts tested?
32. Were dark/light themes and portal viewports tested?
33. Are stale/No data/401/403 states clearly distinguishable?
34. Were edition/version and links to matching docs recorded?
35. Were smoke tests run after provisioning/restarts?
36. Is there a fallback plan if iframes cannot operate securely?

## 37. Self-Check Questions

**Question 1.** Does Share internally grant new permissions to recipients?

*Answer:* No. Recipients need authentication and matching dashboard/datasource permissions.

**Question 2.** Does an iframe bypass Grafana login?

*Answer:* No. Viewers need a valid session/SSO or an intentionally configured anonymous mechanism on a self-managed instance.

**Question 3.** Does Grafana Cloud support panel Share embed and anonymous access per current docs?

*Answer:* No. Both capabilities are unsupported in Grafana Cloud.

**Question 4.** What does `allow_embedding=false` protect against?

*Answer:* By default Grafana sends `X-Frame-Options: deny` so browsers block rendering Grafana inside frames, reducing clickjacking risk.

**Question 5.** What is the difference between cross-origin and cross-site?

*Answer:* Different hostnames can be cross-origin while remaining same-site if sharing scheme and registrable domain; `SameSite` cookies evaluate by site.

**Question 6.** Should you put a service account token/JWT inside `iframe src` so viewers skip logging in?

*Answer:* No. URLs can leak; use sessions or trusted reverse proxy/JWT headers per supported models.

**Question 7.** Does Anyone-with-the-link external sharing require Grafana org login?

*Answer:* No. Anyone holding the URL can view the published dashboard data.

**Question 8.** Does read-only external sharing guarantee no PII is leaked?

*Answer:* No. Stored queries and visible data can still contain PII/labels/log values.

**Question 9.** Are Tempo, variables, and library panels supported in externally shared dashboards?

*Answer:* No per the referenced Grafana limitations list; Prometheus and Loki are confirmed supported datasources.

**Question 10.** Is email-based Specific people sharing available on every instance?

*Answer:* No. Docs describe Enterprise/Cloud availability in private preview; verify activation/availability.

**Question 11.** Do snapshots run live queries?

*Answer:* No. They retain data from creation time; query text and panel links are stripped, yet visible metrics/series may remain sensitive.

**Question 12.** Can a `var-tenant` variable serve as an ACL?

*Answer:* No. Tenant isolation must be enforced by the backend/datasource per identity, never trusting URLs.

**Question 13.** Why test in an incognito session?

*Answer:* To see what is genuinely public and prevent Admin sessions from skewing test results.

**Question 14.** After revoking an external link, can you recall PNGs/PDFs others already downloaded?

*Answer:* No. Offline files/copies are outside Grafana runtime ACLs.

**Question 15.** If an iframe is blocked by `X-Frame-Options`, should you strip all security headers?

*Answer:* No. Evaluate the need and allowed frame origins, enforcing via proper config/proxy/CSP rather than disabling protections broadly.

**Question 16.** When should you pick a dedicated status page instead of a Grafana iframe?

*Answer:* When viewers lack Grafana identities, high public/cross-tenant scale is needed, Grafana Cloud disallows iframes, or telemetry features are unsupported externally.

## 38. Official References and Version Notes

Guidance below is based on Grafana `latest` documentation at compilation time. When implementing, verify against your **actual version, edition/plan, and enabled features**:

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): internal links, panel Share embed, snapshots, image/PDF/reports.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): anyone-with-the-link, specific people, Pause/Revoke, datasource support, and limitations.
- [Grafana — Configure Grafana](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/): `[security] allow_embedding`, `cookie_secure`, `cookie_samesite`.
- [Grafana — Configure authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/): OAuth, SAML, LDAP, basic, anonymous, auth proxy/JWT, and sessions.
- [Grafana — JWT authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/jwt/): iframe embedding via JWT/reverse proxy, JWT URL warnings.
- [Grafana — Auth proxy authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/auth-proxy/): proxy headers, trust boundaries, and mapping.
- [Grafana — Anonymous authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/anonymous-auth/): unauthenticated access mechanics for self-managed instances.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): datasource permissions, LBAC, and edition-specific controls.
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): folder/dashboard permissions and effective permissions.
- [Grafana — Security hardening](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-security-hardening/): `Secure`/`SameSite` cookies and hardening.
- [Grafana Labs — How to embed Grafana dashboards into web applications](https://grafana.com/blog/how-to-embed-grafana-dashboards-into-web-applications/): sharing approaches and cross-site embedding considerations.

**Version change warning:** `Only specific people` is in private preview per current docs; plugin/datasource limits and menus can change. Never use lab domain/UID/token examples in production; never enable public/anonymous/cross-site embedding without approval.

## 39. Summary

**Panel embedding and external sharing are decisions about authentication, authorization, and data distribution before they are UI decisions.** For internal collaboration, prefer authenticated links with proper permissions. Authenticated iframes on self-managed Grafana OSS/Enterprise can serve internal portals, yet require handling `allow_embedding`, frame policies, `SameSite`/cookies, SSO/JWT, and proxy trust boundaries. Grafana Cloud currently does not support panel embedding/anonymous access per documentation.

For external parties, externally shared dashboards can publish read-only views running only stored queries, yet **anyone-with-the-link remains public access** and must not be confused with identity-based authorization. It also carries key limitations: **Tempo, variables, library panels, exemplars**, and several other components do not operate here. Snapshots/PNGs/PDFs fit sharing reviewed point-in-time results, though exported data cannot be revoked like a login session.

An approved design must prove **who views**, **which data**, **through which backend/tenant**, **whether scope can be altered**, **what query load is generated**, and **how access is revoked**. Whenever those conditions cannot be upheld, choose a dedicated, access-controlled dashboard/portal—or do not share—rather than weakening protections merely to make an iframe appear.