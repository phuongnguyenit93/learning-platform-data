# HSTS

## 1. HTTPS redirect is not the entire security requirement

An application that only handles login over HTTPS can still be opened by users via an old HTTP link. If the browser must send an HTTP request first and then receive a redirect, that initial exchange is not protected by TLS.

In security requirements design, two goals must be distinguished:

- The server provides and prioritizes HTTPS.
- Compliant clients do not send HTTP to a host designated to require HTTPS.

HSTS, short for **HTTP Strict Transport Security**, serves the second goal through a policy that supporting user agents can remember and enforce. Because it involves client-side state, deploying HSTS is not merely adding one header line and checking the homepage.

This lesson focuses on translating the goal "maintain HTTPS connections for users" into applicability scope, configuration requirements, operational conditions, and verification evidence. Examples use domains under `example.test` for illustration; they do not represent an actually configured live service.

## 2. Core mechanism

HSTS is declared via the `Strict-Transport-Security` response header over a valid HTTPS connection. For a host with a known policy, compliant user agents convert HTTP URLs to HTTPS before loading and disallow bypassing secure connection setup errors. `max-age` is measured in seconds; `includeSubDomains` extends scope to subdomains. HSTS applies per host, not per path. Headers on plain HTTP generally do not establish the policy; HTML meta tags also cannot replace this header. This mechanism is described in [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797).

Example of an HTTPS response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Strict-Transport-Security: max-age=31536000
```

The value `31536000` corresponds to 365 days. It is a duration choice in the example, not a mandatory value for every HSTS deployment.

From this mechanism, a project requirement could be:

> Hosts in the HTTPS-only catalog must emit the approved HSTS policy at the HTTPS-serving point for clients. Scope, duration, ownership layer, and recovery conditions must be defined for each host or host group.

This requirement still needs clarification from subsequent sections; merely stating "enable HSTS" is insufficient for acceptance.

## 3. Threats the design must address

HSTS helps reduce risks from unintentional HTTP access and bypassing certificate warnings, but does not replace application controls. The threat model section of [OWASP HSTS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html) distinguishes these scenarios.

In a hypothetical system with a login page, API, and support page, the team can build a dedicated analysis table:

| Scenario in the system | Risk to evaluate | Required design decision |
| --- | --- | --- |
| User opens an HTTP bookmark | An unencrypted path without TLS exists before reaching the app | Client policy, canonical links, and server HTTP behavior |
| An old email contains an HTTP URL | Users keep entering the old path even after app config changes | Inventory link emitters and compatibility plan |
| Error pages have different header config | Users only receive policy when hitting certain success paths | Response scope and header-emitting layer |
| Certificate expires | Users cannot connect under security policy | Certificate monitoring and HTTPS recovery procedure |
| Partner-managed subdomain | Changes on parent domain impact services outside deployment team | Inventory ownership, TLS capability, and operational obligations |
| Client is a custom SDK | No basis to assume client enforces HSTS | SDK HTTPS contract and certificate verification |

This table is an analysis applied to the illustrative scenario, not a list of all threats HSTS solves. When evaluating a real system, specific transport paths and client types must be identified.

## 4. Policy declaration must be an owned decision

A specification should separate configuration values from security objectives. For example:

```yaml
host: app.example.test
purpose: browser-facing application
httpsOnly: true
hsts:
  maxAgeSeconds: 86400
  includeSubDomains: false
  preload: false
owner: web-platform-team
```

This is a requirement representation example, not a product schema or a file to be created in the project. The values only illustrate a bounded phase.

Items that must be decided include:

1. Which hosts are in scope and who has permission to change policy.
2. Which clients must be supported and how enforcement capability is confirmed.
3. Current duration, target duration, and conditions for increasing duration.
4. Whether to extend to subdomains, based on which catalog.
5. Which layer is responsible for emitting a consistent value to clients.
6. Operational metrics required before changing scope.
7. How to recover when certificates or HTTPS routing fail.

Do not use a framework default as a substitute decision for these items. Two services using the same template can still have very different domain trees and operational commitments.

### Distinguish policy duration from certificate rotation schedule

In operational specifications, there should be two separate timelines: the duration clients remember the policy and the host's certificate lifecycle. Do not treat an upcoming certificate expiration as a way to let security policy expire on its own.

The owning team must ensure renewal, certificate replacement, and incident handling capabilities across the entire period the policy is expected to remain active. A long-term configuration without a certificate owner is a gap in availability requirements.

## 5. Host and subdomain scope

Suppose the organization has the structure:

```text
example.test
├── app.example.test
│   └── preview.app.example.test
├── api.example.test
└── legacy.example.test
```

A policy on `app.example.test` does not mean every branch under `example.test` is governed by that policy. `includeSubDomains` extends down the subtree of the issuing host, not up to the parent domain or sideways to sibling branches. This scope belongs to the domain model of [RFC 6797, section 8.2](https://www.rfc-editor.org/rfc/rfc6797#section-8.2).

For the hypothetical system, an inventory table could look like:

| Host | Owner | Function | Conditions to confirm before changing scope |
| --- | --- | --- | --- |
| `example.test` | Platform team | Navigation landing page | Ability to maintain HTTPS and affected branches |
| `app.example.test` | Web team | User application | Login, callback flows, and related assets |
| `preview.app.example.test` | Development team | Preview environments | Certificate issuance, environment teardown, and ownership |
| `api.example.test` | API team | APIs and integrations | Browser clients, SDKs, and actual endpoints |
| `legacy.example.test` | Legacy services team | Transitioning features | TLS capabilities, dependencies, and migration plan |

The catalog should not come solely from pages the current team remembers. It may require combining DNS management, infrastructure, application catalogs, partner contracts, and internal environment details per organizational access rights.

### Domains served by third parties

A domain managed by the organization may point to a vendor's infrastructure. Requirements must determine whether the vendor maintains HTTPS for that name, supports certificate rotation, and has suitable recovery commitments.

The existence of a CNAME does not automatically answer operational questions. For short-lived environments or soon-to-be-retired services, who bears responsibility throughout the domain and emitted policy lifecycle must be clarified.

### Do not design exceptions by URL path

Do not describe a host as "enable HSTS only for `/login` while keeping HTTP for `/legacy`" as two independent zones. If different compatibility needs exist, the team must review host structure and HTTPS goals; per-route configuration does not change host-scoped behavior.

## 6. Browser state and implications of changing the header

According to [MDN on Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security), each receipt of a valid policy updates the expiration according to `max-age`. Removing the header does not delete stored policies. `max-age=0` only takes effect when received by the client over HTTPS and does not clear independent HSTS records for subdomains. HSTS relies on domain names, not IP literals; when upgrading URLs, port 80 becomes 443, while an explicitly specified port other than 80 is preserved.

These details lead to an important change management requirement: checking current server configuration and checking client state are two different tasks.

For example, the deployment team shortens duration from one year to one hour. It should not be recorded that all clients have the new duration right at deploy time. Clients that have received the new configuration must be distinguished from clients that have not yet returned to the service.

An acceptance plan should include state groups:

| Test client group | Purpose |
| --- | --- |
| No stored HSTS state for host under test conditions | Observe initial behavior in the described environment |
| Learned currently deployed policy | Observe expected policy enforcement |
| Learned old policy | Evaluate compatibility and recovery scope when changing |
| Learned policy at parent domain or subdomain | Test related states under the domain model |
| Has preinstalled policy via browser list | Distinguish from state learned only from responses |

This is a verification suite design for the project. Opening a private window should not be used as the sole definition of a "clean client"; browser profile, administrative policies, and participating HTTPS upgrade mechanisms must be identified.

## 7. First visit and preload decision

HSTS learned from responses does not automatically guarantee clients know the policy before the first connection. Preload is a mechanism for distributing host lists to browsers, not an automatic result of adding the word `preload` to the header. As of the reference date 27/11/2026, the program page emphasizes HSTS benefits but does not recommend preload as a default choice; removal from the list has latency. If considering participation, current conditions and long-term impact must be reviewed at [HSTS Preload](https://hstspreload.org/).

Syntax example that may appear in a separately decided configuration:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

Do not copy this example into a shared configuration just to make a grading tool show every directive. The organization must define benefits sought, domain scope, and ability to sustain commitments before choosing that policy distribution mechanism.

In project requirements, separate:

- Gate for deploying dynamic HSTS to target hosts.
- Gate for expanding domain scope.
- Decision on whether to join a preload list.

The three decisions may have different completion criteria. Do not use a configuration flag as substitute evidence that a specific browser already has the policy in a list distributed to it.

Browsers may have other HTTPS prioritization or auto-upgrade mechanisms. When verifying the protection goal, record the mechanism actually affecting the result, rather than inferring every HTTPS upgrade came from the application's HSTS.

## 8. HSTS does not replace other security boundaries

In system design, tie HSTS to specific objectives to avoid over-concluding from one correct header.

| Control | Distinct design responsibility |
| --- | --- |
| TLS and certificate config | Ensure the HTTPS connection is truly verified and properly protected |
| Secure cookie | Govern how cookies are sent based on transport context |
| HttpOnly and SameSite | Address aspects of cookie access and requests in browsers |
| Authentication and authorization | Determine who is calling and what they are allowed to do |
| CSP and content handling | Control risks related to loaded or executed content |
| URL and link management | Avoid continuing to publish non-compliant paths |
| Edge–backend protection | Maintain security requirements for hops behind the TLS termination point |

For example, an API returning HSTS that allows viewing another user's orders still has an authorization bug. An application with XSS cannot use the HSTS header as proof that data in the browser is safe.

Do not infer from a protected hostname that the entire domain, every client, or every network hop enjoys equivalent protection. Each conclusion needs its own scope and evidence.

## 9. Choosing where to emit the header in multi-tier architectures

An actual flow may be:

```text
Browser
    → CDN or edge service
    → load balancer / reverse proxy
    → application
```

The application may generate the header while the outer layer overwrites or strips it. Conversely, the edge service may generate error responses that the application never processes.

Requirements must clearly specify **who owns the final value the client sees**. It is insufficient for each team to claim they added the header in their own part.

A project ownership model may be:

| Component | Assigned responsibility |
| --- | --- |
| Platform team | Manage approved policy values and distribution configurations |
| Application team | Inventory hosts, routes, and business flows needing compatibility |
| Certificate/TLS team | Monitor renewals, trust chains, and recovery capability |
| Edge operations team | Keep header consistent on edge-generated responses |
| Testing team | Collect evidence from final call path and defined client states |

If clients connect over HTTPS while the backend receives HTTP behind a proxy, rely on a trusted proxy model when making policy decisions at the application layer. Do not blindly trust a self-declared header from the Internet to determine initial connection state.

HSTS intended for client-to-host interaction is not proof that internal hops use TLS. If internal hops require encryption or service authentication, a separate specification must describe that.

## 10. Configuration examples and what cannot be inferred from them

With Nginx, an illustrative configuration line in an HTTPS-serving context is:

```nginx
add_header Strict-Transport-Security "max-age=300" always;
```

Per [ngx_http_headers_module documentation](https://nginx.org/en/docs/http/ngx_http_headers_module.html), `always` prevents header addition from being restricted by the directive's default status group. Inheritance of `add_header` across configuration levels must also be examined according to the version and active configuration.

This is not a complete TLS configuration. It does not yet describe certificates, virtual hosts, CDN, location branches, or system target values.

Additional items to verify in a hypothetical deployment:

1. Whether the config line actually applies to the host clients access.
2. Whether a separate location block alters output from expectations.
3. Whether another proxy adds a conflicting value.
4. Whether cached responses or edge error pages carry the same policy.
5. Whether routes redirecting HTTPS to another host emit policy for the exact response host.

A consistent effective value should be the project's exit criterion. Do not rely on assuming every client handles duplicate headers or conflicting merged values identically.

### Do not use request content to create arbitrary scopes

Policy should come from controlled host configuration. Do not let query parameters or a client-sent header determine `max-age` or domain expansion in normal responses.

If there is a canary mechanism for a managed group of clients, the design must explain distribution, measurement, and limits of the test. It must not become a path where arbitrary callers degrade policy for other users via caches.

## 11. Gate-based rollout plan

An illustrative rollout plan can be divided into the following gates. This is a project work-breakdown approach, not a mandatory protocol schedule.

### Gate A — HTTPS readiness

- Each target host has an owner and defined HTTPS serving path.
- Certificates match hostnames and supported client sets.
- Critical flows have been tested over HTTPS.
- Monitoring and renewal incident handling capabilities exist.
- Dependency inventory exists for domains, callbacks, and external services.

### Gate B — Initial policy emission

- Determine a short duration suitable for the evaluation phase.
- Define response scope requiring the header and evidence collection method.
- Monitor connection errors, login rates, and relevant business metrics.
- Do not expand to subdomains outside the inventoried scope.

### Gate C — Increase duration or expand scope

- Representative operational data exists for hosts and flows in scope.
- Evaluated clients retaining old policy and clients receiving new policy.
- Owners confirm ability to sustain HTTPS for the target scope.
- Recovery plan rehearsed in an appropriate environment.

### Gate D — Maintenance and change management

- New hosts must be evaluated before entering the relevant domain tree.
- CDN, proxy, or error page config changes have regression checks.
- Certificate renewal and ownership handoffs have accountable owners.
- Retiring a service accounts for both domain name and remaining client policy state.

For example, a phase using `max-age=300` only shows the team chose a five-minute duration. It does not prove it is safe enough to move to a long duration. Criteria for increasing must rely on defined evidence, not merely the header appearing in a single call.

## 12. Recovery must prioritize restoring valid HTTPS

Consider an incident: the application is still running, but a group of clients cannot establish TLS after certificate rotation. A plan to "temporarily serve HTTP so users can get back in" is not an appropriate recovery option for an HTTPS-only objective.

In operational design, options within prepared scope should be described:

- Restore the correct certificate or trust chain for the hostname.
- Restore TLS configuration or routing at the client-serving point.
- Shift traffic to backup infrastructure still satisfying the same HTTPS identity.
- Reconcile emitted policy changes and affected client groups.
- Execute policy change procedures if valid justification and update channels exist.

Do not equate rolling back a server deployment with all client-side state returning to pre-deployment condition. Both require separate evidence.

### State limits of the policy change plan explicitly

A runbook should identify which hosts emit policy, related domain states, and which clients can receive updates. If the system also uses a preinstalled list distribution mechanism, a corresponding branch for that external process is needed.

Do not promise "turn off HSTS within minutes for all users" if the organization cannot control how individual clients receive and execute changes. Availability recovery goals should focus on delivering valid HTTPS on prepared infrastructure.

## 13. Translating into testable requirements

Example requirements table for a system with browser-accessed hosts:

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| HSTS-01 | Each HTTPS-only host in scope has a defined policy and owner | Host catalog, duration values, domain scope, and config layer align |
| HSTS-02 | Clients receive expected policy over actual HTTPS paths | Responses collected at client point via CDN/proxy have exact effective value |
| HSTS-03 | Do not rely solely on homepage or 200 branches | Selected route groups and status codes in matrix are all verified |
| HSTS-04 | Subdomain expansion relies on confirmed inventory and operational readiness | Branch catalog, owners, TLS, and related third-party services exist |
| HSTS-05 | Do not use paths as an HSTS exception boundary within the same host | Specs and verification results reflect host scope |
| HSTS-06 | Increasing duration or changing scope must satisfy defined gates | Measurement reports and handling plan for old/new client states |
| HSTS-07 | Incident recovery preserves valid HTTPS goal rather than relying on HTTP fallback | Certificate/route failure drills and confirmation of prepared recovery paths |
| HSTS-08 | Test browsers have documented states and HTTPS upgrade mechanisms | Evidence distinguishes unlearned, learned, and preinstalled-list clients |
| HSTS-09 | SDKs and other clients have separate transport protection contracts | Verify HTTPS URLs and certificate validation per project client config |
| HSTS-10 | Edge, cache, and error handling changes do not corrupt final policy | Regression checks across response-generating points |
| HSTS-11 | Certificate management covers impacted hosts | Owners, alerts, renewal schedules, and suitable recovery options exist |
| HSTS-12 | Preload decision, if any, is managed separately from dynamic HSTS enablement | Scope records, criteria, and corresponding distribution status evidence |

These requirements are suggested applications from the illustrative objective and architecture. The project must finalize the host set, client set, target values, and evidence before treating them as formal criteria.

## 14. Designing verification evidence

Two complementary types of evidence:

1. **Server output evidence:** which header clients actually receive through the evaluated deployment path.
2. **Client enforcement evidence:** how a supporting user agent behaves given defined policy state.

Example header observation command on Windows:

```powershell
curl.exe --head https://app.example.test/login
```

This is only an example inspection command in an environment with valid domains and certificates. HEAD does not substitute for full GET, POST, error handling, or browser behavior checks. A tool printing the header also does not prove it remembers and enforces HSTS.

Do not disable TLS verification in a test and use that result as evidence that the HTTPS path meets user certificate requirements.

### Project response matrix

| Response path | What to observe |
| --- | --- |
| Main pages and login page over HTTPS | Final header and expected policy value |
| API routes or static assets in scope | No custom config breaking committed output |
| Redirects served over HTTPS | Correct host, correct policy, not relying only on target page |
| Application 401, 403, 404 | Error handlers preserve project header requirements |
| Errors generated by gateway or edge service | Actual policy does not drift from defined profile |
| Cached responses | Do not emit stale config outside change plan |
| Other hosts or domain branches | Match inventory and that specific host's policy scope |

Not every project necessarily has the same status codes or infrastructure tiers. The matrix must be based on the paths capable of generating responses in the system under review.

## 15. Illustrative acceptance scenarios

### 15.1. Policy-learned client accesses an HTTP URL

```text
Given:
  An HSTS-supporting browser has received a valid policy for app.example.test.
  The policy has not expired under test conditions.
  The environment captures observable network activity.

When:
  The user opens an HTTP URL belonging to this host.

Then:
  The client applies HTTPS upgrade behavior per policy.
  Evidence distinguishes client-side upgrade from server-sent redirect.
  The business flow continues over valid HTTPS.
```

### 15.2. Configuration of error pages

```text
Given:
  The project requires the policy to appear on HTTPS responses in the matrix.
  A route generates 404 in the application and a scenario generates an error at edge.

When:
  Inspect responses through the client-facing deployment path.

Then:
  Policy values match the profile of each response-generating point.
  Do not conclude from homepage configuration on behalf of these paths.
```

### 15.3. Expanding scope down the subdomain tree

```text
Given:
  There is a proposal to extend a host's policy to subdomains.
  The inventory records a preview environment and a partner service.

When:
  Evaluate the scope-change gate.

Then:
  Both services have owners and evidence of meeting HTTPS requirements.
  Do not omit a service simply because it lacks a visible public page.
  If evidence is insufficient, the rollout scope is not considered gate-passed.
```

### 15.4. Certificate rotation incident

```text
Given:
  The test environment has clients that learned the policy.
  A prepared HTTPS recovery plan exists.

When:
  Simulate a certificate or routing change making connections invalid.

Then:
  The runbook restores a valid HTTPS path within designed scope.
  Does not rely on users bypassing warnings or switching to HTTP.
  Report records client states and affected groups.
```

### 15.5. Server configuration rollback

```text
Given:
  A group of clients received a policy longer than the new config.
  The deployment team executes a server rollback.

When:
  Evaluate recovery results.

Then:
  Do not treat config file reversion as proof all clients have updated.
  Dedicated checks exist for defined state groups.
  HTTPS continues meeting requirements during remaining compatibility period.
```

## 16. Common misleading conclusions

### "Redirect exists, so HSTS goal is met"

Redirects and client-side policy solve different parts of the path. Reports must specify which one was tested and which state was in effect, rather than using a 301 response as proof for all security properties.

### "Only need to enable on the login page"

A page can serve as a header emitter, yet does not create a path-based policy boundary. Design must consider the whole host and flows reaching that host.

### "Adding includeSubDomains is always a minor change"

Domain scope can span multiple teams and vendors. Changing one directive can create an operational commitment much broader than the application being modified.

### "Removing the header clears policy for all clients"

Client state is not identical to current server configuration. Change management requires a state model and realistic recovery limits.

### "Adding preload means it is already in every browser"

Configuration and list distribution status are two different types of evidence. Do not mark a long-term decision complete from a single header read.

### "Java applications or SDKs definitely follow HSTS"

Do not infer from browser capabilities to every HTTP client. Each significant client needs explicit HTTPS URLs, certificate validation, and configuration suited to the library in use.

## 17. Maintaining requirements across the system lifecycle

HSTS must be treated as a per-host commitment over time. One acceptance check is only meaningful for the host catalog, configuration, clients, and states observed at that point in time.

When adding subdomains, changing vendors, swapping CDNs, or migrating a service to different infrastructure, the team must review its relationship with emitted policies. When renewing certificates or handing over ownership, responsibility for maintaining HTTPS must travel with the service rather than being left behind in an old template.

The design achieves its goal when policy is emitted across the right scope, target clients are verified in relevant states, and operations can sustain valid HTTPS. A correct header is one part of the evidence; domain catalogs, operational accountability, and recovery plans make that requirement sustainable over time.
