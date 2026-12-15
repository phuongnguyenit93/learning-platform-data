# Web Console Proxy

## Lesson objectives

In the Remote access chapter of the Privileged Access Management (PAM) module, a web console proxy is a controlled intermediary for users to access browser-based administrative interfaces. For example, an operations engineer can open an internal system's console from the PAM portal after authenticating and receiving time-bounded access, rather than opening arbitrary network connections to every admin page.

After this lesson, you can:

- Distinguish a web console proxy from a standard reverse proxy and a remote session display portal.
- Describe flows for user authentication, authorization, target session creation, and evidence capture.
- Design isolation of cookies, credentials, origins, and connection routes between sessions.
- Identify cases where a proxy is insufficient to ensure least privilege or privilege revocation.
- Build tests for JIT access, WebSocket connections, and in-session failures.

## 1. What problem does a web console proxy solve?

Many sensitive assets have only web administrative interfaces: network appliances, deployment tools, storage systems, application dashboards, and infrastructure platform consoles. Granting broad VPN access to use one console can open paths to unrelated assets. Handing out shared admin passwords reduces traceability and makes privilege revocation difficult.

A PAM-integrated web console proxy can establish a narrower access path:

1. The user selects an identified asset from the catalog.
2. PAM checks identity, access conditions, and user permissions.
3. If required, the system requests approval and grants just-in-time (JIT) access.
4. The proxy opens a connection to the target console over an allowed route.
5. The session is monitored, time-bounded, and terminated per policy.

The goal is controlling **who enters which asset, in which role, for how long, and with what evidence**. Placing a reverse proxy in front of a login page alone does not automatically create those capabilities.

### End-to-end example

Lan needs to inspect and restart a service in staging during a 15-minute maintenance window. Asset `console-stg-01` has role `staging-operator`; this role cannot edit users, change auth settings, or access production.

The desired flow is that Lan uses a personal identity to log in to PAM, selects the exact asset, provides a maintenance request ID, and receives time-bounded access. The target console must still enforce the `staging-operator` role. Having passed through PAM does not mean every action on the console is permitted.

## 2. Distinguishing browser access models

Product names can vary, so identify actual technical boundaries.

| Model | What does the browser receive? | What to understand |
|---|---|---|
| PAM-integrated HTTP reverse proxy | HTML, JavaScript, CSS, and app data forwarded from target | Client-side console code typically still runs on the user's machine; origin, cookies, and API routes must be controlled |
| Browser running in an isolated environment | Rendered images or interactive UI delivered by a remote browser | HTTP session to console stays in the remote environment; file downloads, clipboard, and data transfer capabilities depend on implementation |
| HTML5 portal for remote desktop or terminal | Display stream and keyboard/mouse events for desktop or terminal sessions | This brokers RDP, SSH, or similar protocols; does not automatically share the same mechanics as an HTTP proxy |
| App portal that only redirects after login | URL or link to the console | If the browser connects directly to the target, the portal is not on the entire data path to block or record the session |

In this lesson, the primary model is an **HTTP proxy for web consoles**. Claims about keeping secrets server-side hold true only when the solution actually keeps them there. Verify the specific design rather than inferring from the user seeing only one browser window.

A SaaS or cloud console may support direct federation better than being placed behind an arbitrary proxy. Not every console is compatible with cookies, absolute URLs, WebSockets, request signing, anti-framing protections, or external login flows. Use only connectors and integration methods supported by the target system; keep MFA and certificate checks intact rather than weakening protections to force a flow to work.

## 3. Architecture and trust boundaries

```mermaid
flowchart LR
    U[Lan's browser] -->|HTTPS| G[Web console gateway]
    U -->|Login and MFA| I[Identity Provider]
    I -->|Verified authentication result| P[PAM policy]
    G -->|Check permissions and session| P
    P -->|Approval and JIT| A[Authorization service]
    G -->|Retrieve credential if connector needs| V[Vault]
    G -->|HTTPS to allowed target| T[Staging console]
    G -->|Session events| L[Evidence store]
    T -->|Target operation events| L
```

The diagram describes logical functions; they may span multiple services. Actual login flows may use browser redirects. The gateway trusts authentication results only after full verification per the deployed protocol, not a username submitted by the browser.

There are four separate decisions:

1. **Identity authentication:** is the requester truly Lan?
2. **Session authorization:** is Lan allowed to access `console-stg-01` right now?
3. **Target identity and permissions:** does the console see Lan, a dedicated technical account, or a shared account? Which role is actually applied?
4. **Operation authorization:** is Lan allowed to restart the specific service? The target must check permissions for that request.

The gateway typically has network access to administrative assets and may reach the vault. Therefore it is a privileged component needing management as a sensitive asset: least-privilege execution, controlled configuration, tested updates, and outbound connection restrictions.

### Two independent TLS legs

With a TLS-terminating proxy, browser → gateway and gateway → console are two separate legs. Both require transport protection and verifying the right host. The browser showing an HTTPS icon at the gateway does not prove the gateway verified the target console's certificate.

On the backend leg, use hostnames and trust chains matching the infrastructure; do not enable TLS verification bypass options for quick troubleshooting. If the target uses an internal CA, configure the trust store and certificate renewal process properly. Depending on design, mTLS can be added, though it does not replace user permissions at the console.

## 4. Lifecycle of a controlled session

### Step 1 — Select asset from catalog

The user selects an asset identifier rather than supplying an arbitrary URL for the gateway to fetch. The asset record defines scheme, hostname, port, connector, environment, and requestable roles.

Policy must check both initial connections and necessary redirects or secondary endpoints. If the console redirects to another host, the proxy must not automatically turn that redirect into access to any host. Control DNS and egress as well so an allowed name cannot become a path to an out-of-scope asset.

### Step 2 — Check conditions and issue JIT access

PAM combines identity, groups, asset, environment, business reason, and organization-deployed conditions such as assurance level or device state. Decisions must occur server-side.

In the example, access is bound to:

- User Lan and asset `console-stg-01`.
- Role `staging-operator`.
- Valid maintenance request ID and approver if policy requires.
- Start and expiry timestamps per server clock.

JIT at the PAM portal is not necessarily JIT at the target. If the target account already holds standing admin privileges, the proxy only limits that session's access path. The design must state where rights are created or activated and who is responsible for revocation.

### Step 3 — Create an isolated session context

The gateway issues an unpredictable session identifier bound to the user, asset, and authorization decision. The browser must not be able to switch assets or roles by editing URL parameters or sending a different `role` field.

Each session has its own backend context, including connections, cookie jar, target tokens, and connector state. Never share a privileged account's cookie jar between two users. Do not treat two tabs with different URLs as isolated: cookies, storage, and service workers typically scope by origin and can link tabs together.

### Step 4 — Open session at the target console

Federated identities, dynamic credentials, or connector-supported login mechanisms may be used. Prioritize tying target actions to individual identities and narrow privileges.

If credentials must be fetched from a vault, the gateway may retrieve only the secret needed for that asset and role. Secrets must not enter URLs, logs, HTML markup, local storage, or return to the browser via a convenience API. Credential injection is meaningful only when the connector preserves this boundary; a mechanism filling passwords into a form directly inside the user's browser can break the server-side secret guarantee.

With shared target accounts, PAM must log the mapping from individual session to target account. That mapping aids investigation, but does not produce true personal identities in all target logs, especially when direct access or concurrent sessions exist.

### Step 5 — Maintain authorization throughout the session

Checking permissions only on the session-launch screen is insufficient. The design must specify how expiration and revocation apply to subsequent HTTP requests, open connections, and WebSocket or streaming channels.

Distinguish three milestones:

| Milestone | Meaning | Illustrative example |
|---|---|---|
| JIT entitlement expiry | Work-granted access right is no longer valid | After 15 minutes |
| Absolute session expiry | Session cannot extend past limit even with continuous activity | No later than JIT entitlement expiry |
| Inactivity expiry | Session closes after no valid activity for a period | After 5 minutes of inactivity |

Numbers are for exercise purposes only. Clearly define whether automatic heartbeats, background polling, or WebSocket frames count as user activity; if all background traffic refreshes idle timeout, a forgotten tab can stay alive a very long time.

Reconnecting after network loss must re-check authorization and remain subject to the original absolute expiry. Do not grant another 15 minutes merely because the user refreshed the page.

### Step 6 — Terminate and clean up

When the user logs out, expires, or is revoked, the gateway must block new requests and handle open connections per policy. Then invalidate the session or token at the target if supported, remove JIT privileges, destroy backend context, and record cleanup outcomes.

Closing a tab or closing the proxy connection does not prove the target token is invalidated. A long job launched by the console may also keep running. Clearly separate **access termination**, **target session revocation**, **entitlement revocation**, and **status of launched work**.

If cleanup fails, record what remains unrevoked, retry per procedure, and alert accountable staff. Do not log "fully revoked" merely because the user's UI closed.

## 5. Isolating origins, cookies, and browser data

### Cookies and storage can leak session context

A design serving all consoles on the same origin differentiated only by path must consider the risk of one app's code accessing another app's data. URL paths are not a security boundary equivalent to separate origins.

Depending on product capabilities, separate origins per asset or session, or isolated remote browser environments, can be used. Whichever approach is chosen, verify that cookies, local storage, IndexedDB, caches, and service workers do not allow one session to read or affect another. Separate subdomains also require careful cookie and origin policy configuration; an overly broad cookie `Domain` can defeat intended isolation.

Gateway session cookies should carry appropriate protective flags such as `Secure`, `HttpOnly`, and `SameSite` configuration matching the login flow. `HttpOnly` restricts JavaScript from reading the cookie, yet does not stop malicious code running within the origin from making requests using the victim's session. Do not treat cookie attributes as substitutes for XSS and CSRF protections.

### Backend sessions also need isolation

The proxy can hold target cookies server-side and issue only a gateway session cookie to the browser. In that case, every request must map via server-verified state to the exact cookie jar, target, and permissions.

Do not trust a browser-supplied header to select administrative context. If the gateway injects user-identifying headers for the backend, strip or explicitly handle duplicate external headers and ensure the target trusts headers only from the authenticated proxy path. Identity headers do not themselves create target authorization controls.

### Sensitive content can still reach the user's machine

Keeping passwords in a vault does not mean keeping all data server-side. HTML, API responses, downloaded files, or displayed content can contain sensitive data. Users able to view the screen can copy manually or take photos with another device.

Controls on upload, download, clipboard, or printing are effective only to the extent actually enforced by the solution. For sensitive data, combine least-privilege read access, managed devices, application-level export restrictions, and retention policies. Do not promise "data cannot leave" solely because a download button was disabled.

## 6. Risks requiring up-front design

| Risk | Scenario in web console proxy | Key controls |
|---|---|---|
| Asset scope bypass | URL parameters or redirects cause gateway to call an unauthorized server | Server-side asset mapping, target allowlist, redirect checks, and egress limits |
| Session mixing | Two users accidentally share the same backend admin cookie | Per-session isolated context, concurrency tests, and post-session cleanup |
| Target privilege abuse | User crafts API requests even though UI hid buttons | Target-side RBAC/ABAC, narrow account privileges, check all sensitive operations |
| CSRF or XSS | Unintended requests executed inside a logged-in session | Preserve app protections, origin checks per design, proper cookies, and origin isolation |
| Overdue live channels | WebSocket stays open after JIT rights expire | Mechanisms to track and terminate long-lived channels, check reconnect and target revocation |
| Secret leakage | Tokens appear in logs, URLs, or session recordings | Scrub secrets from events, redact sensitive data, and govern evidence stores |
| Alternate access paths | User calls target API using valid credentials outside proxy | Network limits where feasible, target IAM, short-lived credentials, and path inventory |

### Do not use the proxy as a button-based authorization engine

Blocking a path like `/admin` or hiding a "Delete" button may miss other API endpoints, WebSockets, or a new UI version. A proxy can add a control layer, but should not be treated as fully understanding the semantics of every console.

In Lan's example, verify the target account is denied creating a new admin even when sending the corresponding API request directly. That result is stronger than merely confirming the "Create admin" button does not appear.

### Avoid turning connectors into arbitrary URL callers

The gateway can reach management networks unreachable by the user's browser. If it accepts arbitrary URLs, it can be used to call out-of-scope internal services or sensitive infrastructure endpoints. Enforce destination controls after URL parsing and normalization, and define policies for redirects, DNS, and connector-initiated connections. Simple UI string filters are insufficient.

## 7. Evidence capture and observation limits

Audit goals are answering who requested, what was permitted, where they connected, which target identity was used, and how the session ended.

A session-open event may include:

```json
{
  "event_type": "pam.web_console.session_opened",
  "session_id": "sess-example-7f21",
  "actor_id": "user-lan",
  "asset_id": "console-stg-01",
  "target_principal_ref": "principal-staging-operator",
  "role": "staging-operator",
  "request_ref": "maintenance-example-104",
  "policy_version": "example-policy-v3",
  "grant_expires_at": "2026-01-01T08:15:00Z",
  "result": "allowed"
}
```

This is illustrative data, not a mandatory schema for any product. Timestamps must use a consistent format and components must synchronize clocks. Do not log passwords, cookies, access tokens, or full requests/responses by default to "have enough logs". URL query strings and form payloads can also carry secrets or personal data.

Different evidence sources carry different value:

- **PAM events:** explain authorization decisions, session milestones, and termination reasons.
- **HTTP metadata:** show endpoints and protocol-level outcomes, but do not always prove business operations succeeded.
- **Target-side audits:** confirm objects and changes recorded by the target; must map back to session and identity.
- **Session video or screenshots, if available:** help review interactions, yet do not automatically capture every API call, background task, or out-of-band change.

Recording and sensitive-data masking capabilities depend on deployment mechanisms. Do not promise full capture from an HTTP reverse proxy alone. Evidence stores require view permissions, integrity protection, retention limits, and access controls; gateway operators should not inherently have permission to delete trails of their own activity.

For consoles using shared accounts, add target-supported correlation keys and document attribution limits. A target log showing `admin` at the same timestamp is insufficient to prove definitively who acted if multiple access paths still exist.

## 8. Illustrative policy for a staging console

The block below is a **policy description**, not a configuration loadable directly into a product.

```yaml
asset_id: console-stg-01
target:
  scheme: https
  host: console-stg-01.internal.example
  port: 443
  tls_verification: required
access:
  eligible_group: staging-operators
  requested_role: staging-operator
  maintenance_request: required
  strong_authentication: required
  grant_duration_minutes: 15
session:
  absolute_expiry: no_later_than_grant_expiry
  idle_timeout_minutes: 5
  background_polling_counts_as_user_activity: false
  backend_context: isolated_per_session
  reconnect: reevaluate_with_existing_absolute_expiry
revocation:
  reject_new_requests: true
  close_existing_channels: true
  invalidate_target_session: when_supported
  remove_jit_grant: required
  cleanup_failure: alert_and_retry
audit:
  decision_and_lifecycle_events: required
  target_audit_correlation: required
  secrets_in_logs: forbidden
```

To realize this description, identify the responsible component for each line and test evidence. For instance, `close_existing_channels: true` needs a mechanism that actually closes WebSockets; it is not achieved merely by checking cookies on initial page load.

If the target does not support active session invalidation, state the remaining lifetime and mitigations such as short target session lifetimes or blocking direct access paths. Changing a password also does not guarantee issued cookies or tokens are invalidated; verify against target behavior.

## 9. Handling incidents while keeping privilege controls

### IdP or policy service unavailable

Do not open new access simply because the authentication or authorization component is unresponsive. For existing sessions, predefine continuation conditions, maximum duration, and handling when revocation cannot be verified. There is no single choice for all systems, but never extend indefinitely or bypass checks automatically.

If a break-glass path is needed for severe incidents, it must be an independently designed and controlled procedure with duration, accountability, and evidence—not a flag disabling PAM mid-recovery.

### Vault fails to supply credentials

Deny opening new sessions and log a secret-scrubbed error. Do not hand passwords to users as a temporary workaround. Active sessions must follow their own deadlines and policies rather than auto-renewing because the vault is broken.

### Console changes hostname or certificate

Verify whether the change is approved and update the catalog/trust store via configuration procedures. Do not let users enter arbitrary replacement hosts and do not disable certificate checks.

### Evidence store fails

Predefine whether to block new sessions or allow continuation for a bounded interval with durable buffering. Account for capacity, encryption, access controls, event-loss detection, and alerting. When mandatory evidence requirements cannot be met, do not silently fall back to unmonitored sessions.

### User disconnects while an operation is running

Do not automatically resend a state-changing request merely because no response arrived. The operation may already have executed at the target. Check target state or use idempotency mechanisms if supported by the application before retrying. Distinguish transport errors from unknown business outcomes.

## 10. Verifiable lab exercise

Run in an authorized lab environment using a test console and fictitious data. Do not use production credentials to test proxy models.

### Preparation

Create two individual identities A and B, one staging asset, one read-only role, and one limited operator role. Prepare HTTP and WebSocket endpoints of the console if the application uses both. Determine how to collect PAM logs, target audits, and revocation outcomes without collecting secrets.

### Test cases

| Case | Action | Expected outcome |
|---|---|---|
| Open valid session | A with JIT permission opens staging console | Session and grant events exist; target enforces right role |
| Missing permission | Unapproved B tries opening same asset | Denied server-side before receiving target session |
| Parameter tampering | A modifies asset ID or role parameter | Gains no extra rights or switch to another asset |
| Narrow target privileges | A in read-only role tries a write operation in lab | Target denies, even when sent outside UI buttons |
| Concurrent isolation | A and B open sessions in separately issued contexts | Cookie jars, roles, and session data do not mix |
| Absolute expiry | A keeps page active past entitlement expiry | New requests denied; long-lived channels closed per policy |
| Active revocation | Revoke grant while WebSocket is open | Can no longer act on old channel; reconnect re-checked |
| Network loss and reconnect | Disconnect then reconnect near entitlement expiry | Does not reset absolute expiry or create hidden rights |
| Out-of-scope redirect | Lab console returns redirect to unauthorized host | Does not create proxied path to that host |
| Cleanup failure | Simulate target session revocation API failure | Shows unrevoked status, alert, and retry mechanism |
| Missing evidence | Simulate audit store unavailable | Behavior matches published policy, alerts, no silent loss |

Verify revocation by attempting a protected request and checking target state rather than merely observing a "session expired" banner. For data already displayed in the browser, knowledge the user has seen cannot be taken back; revocation criteria must focus on subsequent access rights and remaining valid tokens.

### Exercise deliverables

Document the two-leg connection diagram, cookie/token storage locations, target role enforcement points, expiration milestones, and cleanup responsibilities. Report each case with conditions, expected outcome, actual outcome, and event correlation keys. Where testing did not cover a channel, document the gap rather than concluding the entire session is controlled.

## 11. Common misconceptions

**"Once logged into PAM, the console doesn't need authorization."** PAM decides session entry rights; the console must still check each operation against the target identity's permissions.

**"Not seeing a password means there are no credentials in the browser."** Session cookies and tokens are also credentials. Inspect real data flows and storage locations, not just password fields.

**"Closing the gateway revokes everything."** Target sessions, tokens, JIT rights, and running jobs have separate lifecycles. Check each part and handle cleanup failures.

**"All consoles work through the same rewrite ruleset."** Consoles may depend on origins, absolute URLs, WebSockets, or external auth flows. Each integration needs support and re-testing upon upgrades.

**"Logging all traffic produces the best audit."** Excessive logging can create new caches of secrets and sensitive data. Evidence must suffice for traceability, correlate with targets, and be protected per purpose.

## 12. Self-check questions

1. If the gateway checks permissions only on initial HTML load, what can happen to a WebSocket after the grant expires?
2. Which browser resources can two tabs on the same origin share? Why is separating URL paths insufficient?
3. Why does keeping passwords in a vault still not guarantee a session cannot leak data onto the user's machine?
4. When a target account is shared, what extra evidence is needed for attribution, and what limits remain?
5. After the gateway closes a connection, how do you verify session and privilege revocation at the target?

### Reference answers

1. An already-open channel can keep transmitting operations if there is no separate expiry and termination mechanism; reconnects must also be checked.
2. Cookies, storage, caches, and service workers have origin-related scope; separating URLs does not automatically isolate applications and sessions.
3. The browser can still receive tokens, API data, displayed content, or files; both session credentials and data must be controlled.
4. User–session–target-account mappings, timestamps, target audits, and inventory of other access paths are needed; shared accounts still reduce attribution quality at the target.
5. Check token/session status and permissions, test protected access in the lab, confirm grant removal, and inspect cleanup outcomes and alerts.

A web console proxy design achieves PAM goals when access paths are bounded by asset and time, permissions are actually enforced at the target, sessions are isolated, and revocation lifecycles are verifiable. Those are properties proven by testing and operational evidence, not merely by opening the console in a browser.
