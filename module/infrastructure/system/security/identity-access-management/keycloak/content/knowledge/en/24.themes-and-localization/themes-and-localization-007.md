# Never put secrets or authorization logic in themes

Keycloak themes appear at sensitive points: sign-in, additional authentication, account recovery, account management, and related emails. Consequently, a change intended purely as styling can leak data or create flawed assumptions about access control.

Two principles must hold: **never embed system secrets in themes** and **never use UI visibility conditions as the final authorization decision**. Themes may present state supplied by the system, but the server processing an action must still enforce permissions based on effective identity and policy.

After this lesson, you will be able to classify data placed into themes, recognize obfuscation techniques that do not create secrecy, and design clear boundaries between UI, authentication flows, and protected APIs.

## 1. Where do themes sit in the trust boundary?

A theme may contain templates, JavaScript, CSS, images, message bundles, and configuration properties. Some parts are processed on the server before returning output; others are delivered to browsers or embedded in emails.

The key distinction is between **where source is stored** and **where data goes**:

| Component | Key characteristic |
|---|---|
| Source templates | Rendered on the server; not served verbatim as raw files to browsers by default |
| Rendered HTML | Recipients can inspect and alter local copies, including comments and hidden inputs |
| JavaScript, CSS, and downloadable assets | Delivered to user devices; incapable of holding shared secrets |
| Generated emails | Content and links travel to mailboxes and can be forwarded or archived |
| Theme packages and builds | Flow through code repos, build systems, artifact registries, and deployers |

You cannot conclude that “every theme file is public.” Equally, you cannot conclude that “because files sit on the server, everything in them is safe.” Track precisely which data is rendered, packaged, or downloaded, and who holds write access to source.

Keycloak warns that FreeMarker templates are rendered at runtime; a malicious template can execute code with the privileges of the Keycloak process. Therefore, themes must come from trusted sources, and write access to theme directories or deployed packages must be restricted. [Keycloak warning on deploying themes](https://www.keycloak.org/ui-customization/themes#deploying-themes).

This does not make themes an appropriate place for business authorization policy. Rather, it highlights that theme modification rights are sensitive deployment privileges requiring commensurate governance.

## 2. Classify data before placing it in the UI

Ask: **if the recipient of the page, email, or downloaded asset reads this value, does the system lose any security capability?**

| Data | Typical handling |
|---|---|
| Product name, logo, languages, colors | Appropriate in themes once approved for publication |
| Issuer URL, realm name, client ID | Generally public identifiers or config; accuracy still matters |
| Public keys for signature verification | Not secret keys; integrity and trusted distribution still matter |
| Client secret of a confidential client | Keep in authorized server-side components |
| Service account passwords, admin tokens | Never place in assets, templates, or UI payloads |
| Private keys, signing keys, decryption keys | Manage in proper key stores; never package with themes |
| Database passwords, authenticated SMTP credentials | Server-side service configuration, not for UI use |
| User personal data | Include only what is needed for the right person, step, and purpose |

A client ID is not a client secret. Hiding a client ID and treating it as login protection creates false security. Conversely, renaming a property containing a client secret to `publicConfig` does not change its secrecy.

Some values like public keys or realm names may be public yet still require strict integrity management. “Non-secret” does not mean “freely editable.” Changing an issuer or support address improperly can misdirect users.

For personal data, also weigh pre-authentication context. A shared login page should not receive an entire user profile merely to render a greeting. If a feature must identify the user, an appropriate server-side mechanism must decide what may be disclosed at that point.

## 3. Techniques that hide values without keeping secrets

Data delivered to the browser does not become secret simply because it is hard to see on screen.

The following techniques are unsuitable for protecting a shared secret:

- Placing it in HTML comments, JavaScript variables, or `data-*` attributes.
- Placing it in hidden inputs, CSS-hidden elements, or unmounted DOM fragments.
- Base64-encoding, renaming variables, minifying, or splitting strings across parts.
- Putting it in source maps, JSON config files, or assets with hard-to-guess names.
- Encrypting with a key that is also sent down to the same client app for decryption.

The snippet below is a flawed design in a theme script:

```javascript
// Anti-pattern: illustrative placeholder, not a real credential.
const managementSecret = "EXAMPLE_DO_NOT_USE";
```

Even though the value does not render visibly on screen, it resides in downloaded code. Base64-encoding it or reading it from an adjacent JSON file introduces no new security boundary.

The OAuth 2.0 RFC distinguishes clients capable of keeping credentials confidential from clients that cannot, including browser-based apps. Keycloak documentation likewise states there is no way to securely store client credentials in client-side applications. [OAuth 2.0, client types](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.1), [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter#_keycloak_server_configuration).

HTTPS protects data in transit over the network, yet legitimate recipients can still inspect everything the server sent them. CORS restricts certain cross-origin interactions in browsers; it does not turn JavaScript into a secret vault and does not replace API authorization checks.

## 4. Environment variables do not automatically prevent exposure via themes

Using environment variables is a way to supply process configuration, not a guarantee that values remain server-side.

Keycloak supports substituting theme properties with system properties or environment variables, such as `${env.ENV_VAR}`. If a template subsequently outputs that property into HTML, the value can reach the page recipient. [Theme properties and value substitution](https://www.keycloak.org/ui-customization/themes#theme-properties).

An easily overlooked path is:

```text
Secret store / process configuration
               |
               v
    Process environment variable
               |
               v
   Property read by template
               |
               v
   Rendered HTML or JavaScript
               |
               v
          Page recipient
```

A secure origin cannot compensate for an inappropriate output sink. Change reviews must therefore trace both **source** and **destination** of data.

For example, reading a public product name from environment config may be reasonable. Reading an admin credential via the same mechanism and placing it into a script is not. The issue is not that both use substitution syntax; the issue is the privilege each value grants if disclosed.

For runtime configuration permitted in the UI, define an explicit allowlist of published fields. Avoid passing the entire process property set or full configuration object for templates to pick from. Broad forwarding increases the risk that a sensitive variable leaks in debug output or gets misused later.

Do not add features that dump all variables, user objects, or session states onto error pages for troubleshooting convenience. If diagnostics are needed, use minimal data and controlled logging channels; never write credentials or tokens into logs.

## 5. Visibility conditions and authorization decisions serve different purposes

Themes can vary presentation by state: displaying extra guidance, drawing a button only when an action fits, or picking copy from an already-determined outcome. Such conditions serve presentation.

Visibility conditions cannot prove an action is forbidden. Users can submit requests directly to endpoints without clicking page buttons. OWASP mandates enforcing authorization at the proper enforcement point and never relying on client-side checks for access decisions. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#verify-that-authorization-checks-are-performed-in-the-right-location).

Pseudocode example in a custom UI:

```text
IF presentation data indicates member management is available:
    render "Add member" button
```

This is a conceptual example, not a built-in Keycloak variable or API. Hiding the button helps keep irrelevant actions out of a user's way. It does not replace policy enforcement in the API handling member-addition requests.

Even when a condition is evaluated inside a server-side template, the API executing the action still needs its own authorization check. The rendered page may be stale, the user may invoke another entry point, or permissions may have been revoked after rendering.

Responsibilities can be divided as follows:

| Question | Where it is answered |
|---|---|
| Which labels, instructions, and layout should the user see? | Theme and presentation layer |
| What is the next authentication step? | Authentication flow and Keycloak server-side processing |
| Is the user allowed to modify this object right now? | Protected request handler |
| Which buttons are useful on the current page? | UI, based on permitted presentation data |
| Does the request match the right tenant, resource, and scope? | Resource-owning API or service |

This principle applies equally to Admin Console and Account Console themes. Custom UIs may reorganize features; admin or account endpoint privileges still must be enforced by the server.

## 6. Do not offload authentication policy to CSS or JavaScript

Some product requests sound like UI tweaks when they are actually policy changes. Examples:

- “Hide the OTP box so this group of users skips second-factor authentication.”
- “If the URL contains an internal customer name, bypass the verification screen.”
- “Do not show the change-password link to this group so they cannot change it.”
- “Only paid customers should see the account management link.”

Translate such requests into desired server behavior, then identify where it is enforced. Themes only reflect outcomes consistent with real flows and permissions.

Hiding an OTP input box does not configure an MFA condition. If the server still demands OTP, users get stranded without the required field. If the server does not require OTP and JavaScript decides visibility alone, direct requests can bypass UI assumptions.

Similarly, hiding a change-password link is insufficient to disable password changes for an identity. Changing that capability requires examining credential management, identity providers, policies, and corresponding endpoints.

For request inputs such as query parameters, hostnames, form fields, or client hints, distinguish hints from server-verified facts. Never allow a theme to interpret a string like `tenant=internal` as authority to skip security steps.

A proper requirement should be phrased as a verifiable outcome: “Users in scope A must complete authentication method B before receiving the appropriate login result.” Then configure or implement the responsible component; the UI helps users complete that step.

## 7. Keep forms and protocol data in their proper roles

Login pages must accept passwords; MFA pages may accept verification codes. These inputs are sensitive data, yet their transient presence in a proper form differs from bundling shared secrets into a theme.

Themes must preserve input behavior and submit to valid endpoints per the flow. Never add scripts that copy passwords, OTPs, or recovery inputs to analytics, browser logs, local storage, or custom support endpoints.

Server-generated hidden values or form parameters bind requests to processing state. They are not authorization proof simply because they sit in hidden inputs. The server must validate them per the flow's design. When customizing templates, preserve the exact action URL and required fields for the active version.

Avoid two opposite mistakes:

| Mistake | Possible consequence |
|---|---|
| Trusting a hidden field like `isAdmin=true` to grant permissions | Callers alter inputs and influence decisions |
| Deleting state-related fields or URLs on the belief that “hidden fields are unsafe” | Breaks flow binding and validity verification |

Any browser-submitted value must be handled according to the endpoint's contract. If it is business data, validate type, scope, and authorization. If it is protocol-binding data, verify validity and relationship to the session or action. Themes must never replace those checks with a pre-rendered flag.

Recovery or verification emails may contain temporary Keycloak-generated action links. Do not equate such purposeful links with a shared client secret. At the same time, never embed admin tokens in emails and never pass action links into analytics or unnecessary support notifications.

## 8. Design privileged actions without putting credentials in themes

Suppose an organization has a custom member-management UI. Someone proposes placing a service account token in JavaScript so an “Add member” button calls the Admin REST API directly.

That design shares service account privileges with everyone receiving the code. Rendering the button only for selected users does not protect a token sent to the browser. The token may carry far broader scope than the action represented by the button.

A design with clearer boundaries is:

```text
User's UI
    |
    | Request under supported identity and session
    v
Member-management service
    |
    | Authenticate caller
    | Check action + resource + tenant
    | Validate input and audit change
    v
Authorized action
    |
    | If needed, call Keycloak using server-side credentials
    v
Keycloak Admin REST API
```

This illustrates a custom-built service, not a built-in theme endpoint. If the service calls Keycloak via a service account, credentials stay server-side with least-privilege permissions.

Pseudocode for the service API:

```text
receive add-member request
verify caller's supported authentication
resolve target organization from validated data
check caller is allowed to add members to that organization
validate target subject and operation limits
if unauthorized: reject without making changes
if authorized: execute and log initiator
```

Simply adding a proxy is not enough. If a proxy accepts any request and forwards it with elevated credentials, authorization vulnerabilities remain. The intermediary service must enforce policy and bind target objects rather than acting as an arbitrary Admin API relay.

For standard Account Console or Admin Console features, prefer Keycloak-supported mechanisms. Avoid inventing new credential flows merely to change colors, labels, or layouts.

## 9. Minimize data and scripts on sensitive pages

Any script loaded onto a login page can observe or manipulate the DOM within page scope. Weigh additions carefully before adding analytics, tag managers, support widgets, or external libraries.

Ask about the concrete need: does the system need failure counts, or does it truly need raw form values? Typically, server-side event counts or aggregate metrics suffice without touching credential inputs.

Controls when adding code:

- Where does the script originate, who can modify it, and how is it released?
- Which input fields, URLs, cookies, or user details does it read?
- Where is data sent, and could it contain sensitive transient values?
- Can smaller local resources satisfy the same goal?
- When external origins fail or change, how is the login flow affected?

Mechanisms like Content Security Policy reduce some attack surface, but cannot prevent every behavior of already-allowed scripts. Never relax policies broadly merely to let a new widget run. Identify exact required assets and verify active policies at the serving layer.

Likewise, keep output escaping and context-aware handling intact when rendering dynamic names, messages, or attributes in templates. Never disable escaping to “render full HTML” for untrusted data. A visually polished theme that lets dynamic input become executable code can compromise every credential entered on the page.

## 10. Review builds and outputs, not just source files

Even thorough source reviews can miss data injected at build time or via runtime configuration. Verification scope should therefore cover what enters the release package and reaches recipients.

| Check area | Objective |
|---|---|
| Templates and message bundles | No credentials, authorization logic, or unnecessary debug output |
| Scripts, CSS, images, and metadata | No embedded sensitive values or unexpected exfiltration destinations |
| Config files and source maps in artifacts | No accidentally packaged secrets, config dumps, or sensitive build content |
| Rendered HTML | No leaked server attributes, admin tokens, or excess personal data |
| Outgoing requests | Forms submit to the right targets; no side channels copying input |
| Actual emails | Only necessary information and links for the action |
| Artifact write permissions | Only trusted people or pipelines can publish themes |

Secret scanners help detect common credential patterns, yet do not prove a whole theme is safe. A non-matching string can still be an internal token; a key-looking value might only be a public key. Interpret findings by data type and usage flow.

You can use a non-secret canary marker in a test environment to trace how a public config value flows through templates. Never use real credentials to test whether they leak. The aim is understanding data paths and ensuring sensitive fields never enter the presentation layer.

For custom templates, verify upgrade compatibility. Copying old templates can preserve outdated error handling or form structures that changed in newer releases. Overriding only necessary parts limits what must be tracked.

## 11. Verify authorization with real requests

Evidence that “the button is hidden” proves only that the UI omitted the button in the observed state. Protected endpoint behavior must also be tested.

A test plan in staging can use three accounts: an unprivileged user, a user authorized for organization A, and a user authorized for organization B. For each operation, record expected results per target resource.

| Test case | Expected outcome to verify |
|---|---|
| Unprivileged user sends direct request | Server rejects; data remains unchanged |
| User authorized in A requests edit in B | Resource-scope check prevents cross-organization modification |
| Tamper with or omit UI flags | Server decision remains accurate |
| Page remains open after permissions are revoked | Behavior matches designed permission and session refresh mechanics |
| Bypass input step via DOM edits | Server still demands and verifies required step |
| Supply invalid state or parameters | Flow rejects via corresponding safeguards |
| Switch theme or disable extra JavaScript | Server-side policy still holds |

For recently revoked permissions, specify freshness expectations. Systems using issued tokens or caches may have an intentional propagation window. Themes are not the place to close that gap; examine lifetimes, sessions, re-checks, or revocation mechanisms.

Beyond status codes, inspect side effects: was an object created, a role assigned, or a downstream call made before rejection? An endpoint returning an error after already mutating state still fails.

These tests evaluate security boundaries. Layout, translation, and keyboard tests remain necessary within UI scope, but they do not replace authorization testing.

## 12. Responding when a secret enters a theme

If a real credential enters scripts, HTML, emails, or distributed artifacts, removing the string from the next release is not enough. Values may linger in caches, prior releases, version history, or recipient downloads.

Response steps depend on credential type and blast radius:

1. Identify which value was exposed, its privileges, where it was distributed, and the relevant timeframe.
2. Revoke or rotate the credential via the owning system's mechanism.
3. Remove the path leaking sensitive data into the theme and ship the fix.
4. Remediate remaining copies within control, including artifacts and caches.
5. Audit usage of the exposed credential and impact on protected targets.
6. Add controls at the exact stage that allowed data across the boundary.

You do not need to rotate every key system-wide automatically if only one isolated credential leaked. Conversely, if a signing key or highly privileged credential was exposed, response scope differs from a narrowly scoped service key. Assess accurately before acting.

Incident tickets must not spread secrets further by pasting full values into bug reports. Use credential identifiers, versions, timestamps, or safe fingerprints to coordinate remediation.

## 13. Applied exercise

A team proposes customizing a theme with three changes:

1. Read a client secret from an environment variable and assign it to a JavaScript variable to call a support API.
2. Show the member-management button only when the browser sends `team=admin`.
3. Remove the OTP field from a user group's template so they sign in faster.

Write a remediation plan for each change. For each, specify what data reaches the UI, which component holds credentials, where policy is enforced, and what evidence verifies it.

A satisfactory plan demonstrates the following points:

- The support API does not grant access merely because a caller holds a page-embedded secret; if system credentials are needed, they stay in a server-side component enforcing authorization.
- Member-management permissions are checked against the caller and target object; `team=admin` is never proof of privilege.
- MFA requirements are handled in authentication flows and components; templates display the exact required step.
- The UI may still hide irrelevant actions for usability, yet the server rejects unauthorized requests even when bypassing the UI.
- Theme editing and publishing privileges are treated as code-deployment permissions inside a sensitive IAM component.

When reviewing any theme, trace two flows: **where data originates and which recipients see it**, and **where authorization decisions are enforced**. Keeping those two flows clear lets you customize the experience while preserving the security boundaries of Keycloak and downstream services.