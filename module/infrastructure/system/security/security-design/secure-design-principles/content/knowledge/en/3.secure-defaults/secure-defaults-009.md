# Explicit Opt-In for Dangerous Behavior

A file-sharing system just launched. By design, internal documents should be readable only by organization members. Yet when creating a new document, the app enabled "Anyone with the link can view" by default. Creators often skip reading every option closely, so routine actions accidentally exposed data publicly.

That is a textbook example of an **insecure default**: the system requires users to actively *opt out* of risk. The **explicit opt-in** principle reverses that design: behaviors expanding privileges, exposing data, or weakening protections activate only after **an explicit enablement decision by an authorized subject**, with scope and consequences explained clearly enough to understand.

In the *Secure defaults* chapter of *Secure Design Principles*, explicit opt-in operationalizes **secure by default**, working alongside **least privilege, defense in depth, fail securely, trust boundaries**, and **minimize attack surface**. The aim is preventing dangerous choices from appearing merely due to user inattention, missing config, copied settings, or new feature launches.

## 1. What Is Explicit Opt-In?

**Opt-in** is the act of an authorized subject **actively choosing to enable** a feature or behavior that starts disabled. **Explicit** means the intent to enable is expressed through a distinct, unmistakable, verifiable signal; it is never inferred from silence, dismissing a dialog, or merely having an account.

Examples:

- **Private by default:** new files start `private`. An authorized owner must choose "Create share link" and confirm the access scope.
- **Minimal integration rights by default:** a third-party app reads contacts only after an authorized user grants and approves that specific scope.
- **Sensitive operational features:** detailed diagnostics activate only when an authorized admin enables them intentionally, within permitted time and environment bounds.
- **Outbound connectivity:** a new service cannot call arbitrary hosts automatically; egress exceptions must be reviewed and configured explicitly.

**Opt-in is not the same as authorization.** Clicking "I agree" does not automatically grant permission to do everything. The system must still check identity, permissions, org policies, and technical constraints. A capability forbidden by policy cannot be legitimized by a UI confirmation box.

| Concept | Default Behavior | Who Must Act? | Typical Consequence |
| --- | --- | --- | --- |
| **Opt-out** | Behavior already active; user must disable | Anyone wanting to avoid the behavior | Risk occurs before users notice |
| **Generic opt-in** | Feature off; some enable signal exists | Subject performing the action | Better than opt-out, yet may lack scope and permission clarity |
| **Safe explicit opt-in** | Feature off; requires clear opt-in, right permissions, and tight scope | Authorized subject; sometimes needs secondary approval | Clear intent and bounded impact |
| **Policy-prohibited** | Cannot be activated within forbidden scope | Nobody can override policy via UI confirmation | Preserves critical system invariants |

For example, a "Disable TLS certificate verification" button might exist in an isolated test environment under strict control, yet **there should be no opt-in allowing TLS verification to be disabled in live production** when system policy forbids it. Fix the certificate or test setup rather than adding an easily abused bypass.

## 2. When Does a Behavior Require Explicit Opt-In?

Not every toggle is sensitive. To spot dangerous behaviors, ask whether the option increases **reachability, public exposure, execution privileges, or blast radius on failure**.

| Behavior Category | Recommended Safe Default | Conditions When Enablement Is Needed |
| --- | --- | --- |
| Publishing data, creating share links | Private, accessible only to authorized subjects | Confirm resource, audience, expiration, org policy |
| Granting admin roles or write/delete rights | Least privilege, only needed operations | Check granter's rights, scope, expiration; extra approval if needed |
| Enabling admin APIs or debug mode | Disabled outside controlled environments | Restrict environment, identity, network, duration, log contents |
| Sending sensitive data to third parties | No transmission beyond approved scope | Specify purpose, data types, recipient, permissions, and policy |
| Opening network ports or egress | Ports closed and unneeded destinations blocked | Identify service, host/port, purpose, and exception owner |
| Allowing plugins, scripts, or privileged jobs | No arbitrary execution capabilities | Vet source, sandbox, restrict rights, approve deployment |
| Overwriting or bulk deleting | Never auto-execute on ambiguous inputs | Display clear scope, verify authority, confirm action, prepare recovery |
| Disabling or relaxing a security control | Keep active protections intact | Prefer safe alternatives; allow exceptions only per policy with controls |

**Assess risk by context.** Making promotional marketing images public can be a valid workflow. Making financial reports or customer data public usually demands tighter controls or outright prohibition. Design around **assets, audience, purpose, trust boundaries, and impact**, not just the toggle's name.

## 3. Five Requirements of a Meaningful Opt-In

A dangerous opt-in choice must answer five questions:

1. **Who?** Which subject requested activation? Did the system authenticate their identity and verify exact permissions?
2. **What is enabled?** What new behavior, resource, data class, and privilege result? Is intent conveyed via an explicit action rather than inferred from another setting?
3. **For whom and how long?** Are recipients, tenant scope, environment, and expiration sufficiently narrow?
4. **What if info is missing or errors occur?** Does the system stay in the safe state when permissions, policies, or config cannot be confirmed?
5. **How is it verified and revoked?** Can you track who enabled it, when, why, current status, and how to turn it off/revoke it?

A design offering only an "I accept the risk" checkbox without server-side permission, scope, and enforcement checks falls short.

### Three-Layer Rule

A sensitive operation must pass three independent checks:

```text
Explicit enablement intent
        AND
Subject's permission for the resource/action
        AND
Policy and technical constraints permit
        =
Defined behavior may execute
```

If any condition is **false, missing, or unverifiable**, the system must not execute the dangerous behavior. This three-layer evaluation prevents treating a UI click as full authorization proof.

## 4. State Model: From Safe Default to Controlled Activation

Dangerous features should follow **explicit states**. When configuration is absent, a resource is freshly created, or confirmation data is lost, the value must be the safe state.

```mermaid
stateDiagram-v2
    [*] --> Disabled: Created / missing config
    Disabled --> Requested: Subject explicitly requests enable
    Requested --> Disabled: Cancelled / unauthorized / error / policy denied
    Requested --> Enabled: Intent + permission + policy verified
    Enabled --> Disabled: Revoked / expired / policy changed
    Enabled --> Disabled: Administrator disables
```

**Important state-model notes:**

- `Disabled` must be the default in **backend logic and persisted storage**, not just a UI switch's visual state.
- `Requested` grants no new access yet. Access starts only after all conditions evaluate true.
- While an activation request is pending, APIs must not leak data or treat the behavior as active.
- For temporary grants, check expiration at **time of use**, rather than relying solely on a background cleanup job.
- When admins or organizations tighten policy, previously enabled grants may require re-evaluation and revocation. Past confirmation does not stay valid unconditionally forever.

Opt-in also requires **independent scoping**: enabling sharing on file A does not enable file B; granting read does not imply write; permitting an integration in test does not permit it in production.

## 5. End-to-End Example: Creating a Document Share Link

Suppose a multi-tenant product stores company records. Users may share selected files externally via links. This adds business value, yet mis-scoped links expose confidential documents.

### 5.1. Accident-Prone Design

```text
When creating a file:
    public = true

UI:
    [x] Anyone with the link can view
```

Even if the UI lets users uncheck the box, anyone rushing past settings can expose files publicly. If the backend also defaults missing `public` fields to `true`, legacy clients or new API calls leak data even more easily.

Showing a confirmation modal while still allowing any user to hit the API directly to toggle `public` is a **trust-boundary flaw**: the UI guides users; the server must enforce permissions and policies.

### 5.2. Explicit Opt-In Design

Required architectural decisions:

- New files are always created `private` or org-scoped per policy; the database has no "public" default.
- Creating public links is a **distinct permission** (`create_public_link`), granted only to needed roles on specific resources/tenants.
- Users must explicitly choose "Create external link"; UI explains who can access what and for how long, with nothing pre-checked.
- Server checks identity, permissions, org policy, and max lifetime before issuing a link.
- Links use unguessable random tokens granting read-only access to the single chosen resource, with expiration and revocation.
- Every link access checks token validity, expiration, revocation status, and constraints, returning only permitted data.
- Enable and revoke events log actor, resource, timestamp, and scope—never logging secret tokens.

**Overall flow:**

```mermaid
flowchart TD
    U[User chooses external link] --> A[API verifies identity]
    A --> I{Explicit opt-in confirmed?}
    I -->|No| D[Deny / no change]
    I -->|Yes| P{Authorized on file and tenant?}
    P -->|No or undetermined| D
    P -->|Yes| O{Organization policy allows?}
    O -->|No or undetermined| D
    O -->|Yes| E{Valid lifetime and scope?}
    E -->|No| D
    E -->|Yes| L[Create scoped, revocable link]
    L --> G[Record event and return result]
```

### 5.3. Illustrative Code: Enablement Conditions Are Mandatory on the Backend

The TypeScript snippet below is **API design pseudocode** with abstract security helpers that must be implemented and tested using real libraries and infrastructure:

```ts
type CreateLinkBody = {
  action?: unknown;
  acknowledgement?: unknown;
  expiresAt?: unknown;
};

async function createPublicLink(req: Request, res: Response) {
  const actor = requireAuthenticatedPrincipal(req); // Server-side authentication
  const body = req.body as CreateLinkBody;

  // Never infer opt-in from missing fields or generic truthy values.
  if (
    body?.action !== "ENABLE_PUBLIC_LINK" ||
    body?.acknowledgement !== "I_UNDERSTAND_EXTERNAL_ACCESS"
  ) {
    return res.status(400).json({ error: "Explicit opt-in required" });
  }

  // Scope lookup by tenant and resource; never trust client-supplied tenantId.
  const file = await fileRepository.findInTenant(
    req.params.fileId,
    actor.tenantId
  );
  if (!file) return res.sendStatus(404);

  // Insufficient or unverifiable permission must not enable.
  const allowed = await authorization.can(
    actor, "create_public_link", file
  );
  if (allowed !== true) return res.sendStatus(403);

  if (await tenantPolicy.allowsPublicLinks(actor.tenantId) !== true) {
    return res.sendStatus(403);
  }

  const expiry = parseAllowedExpiry(body.expiresAt, {
    maxLifetimeHours: 24
  });
  if (!expiry) return res.sendStatus(400);

  // Must generate a strong cryptographic token scoped only to this file,
  // revocable, and persist/audit per trusted policy.
  const result = await publicLinkService.createWithAudit({
    fileId: file.id,
    createdBy: actor.id,
    expiresAt: expiry
  });

  return res.status(201).json({
    url: result.url,
    expiresAt: expiry
  });
}
```

This snippet deliberately **does not invent token generation, transaction, or audit internals**: that belongs to `publicLinkService`. If auditing is a mandatory security condition, enabling must fail when reliable audit logging fails. Creating the token and share state must avoid partial commits where sharing succeeds while a critical safeguard fails. Access policies must also be re-checked on the **link consumption path**, not only at creation.

Bearer links carry forwarding, browser-history, and log-exposure risks. Consider short lifetimes, minimal scope, optional login requirements, avoiding tokens in logs, and `Referrer-Policy` headers as appropriate. Explicit opt-in **does not make public links suitable for every data class**.

### 5.4. Secure Defaults Must Exist at Every Layer

| Layer | Required Default / Control | Easily Overlooked Detail |
| --- | --- | --- |
| UI | Do not pre-check "Create link"; state audience and expiration clearly | UI only guides; hand-crafted requests still hit the API |
| API | Require explicit confirmation action, auth, and authorization | Old clients omit new fields while backend still defaults to allow |
| Business service | Check tenant policy, scope, and expiration | Background jobs or secondary APIs bypass the service |
| Data store | Resources default private; tokens/links track revocation and expiry | Null/missing fields interpreted as public |
| File delivery | Never make buckets public casually; download paths check permissions or tokens | CDN/storage paths bypass app checks |
| Operations | Audit trails and revocation | Not knowing which links are active or who enabled them |

Defense in depth means layers back one another up, especially if one component is misconfigured or compromised.

## 6. Designing Config Flags: Never Let the String `"false"` Become `true`

A common backend bug looks like this:

```ts
// WRONG: the string "false" is truthy in JavaScript.
const allowUnsafeDiagnostics = Boolean(
  process.env.ALLOW_UNSAFE_DIAGNOSTICS
);
```

If the environment variable is `"false"`, the boolean above evaluates to `true`. A single coding quirk turns on an unwanted mode.

Clearer design:

```ts
// Accept only the exact enable string; missing or non-"true" => false.
const requestedUnsafeDiagnostics =
  process.env.ALLOW_UNSAFE_DIAGNOSTICS === "true";

const nonProduction =
  process.env.RUNTIME_ENV === "development";

if (requestedUnsafeDiagnostics && !nonProduction) {
  throw new Error(
    "Unsafe diagnostics are prohibited outside development"
  );
}

const unsafeDiagnosticsEnabled =
  requestedUnsafeDiagnostics && nonProduction;
```

This illustrates **config validation** only, not full authorization. In real systems, determine environment from trusted sources; enabling diagnostics also requires restricting who can access it, what data shows, allowed networks, and lifetime. Failures on critical config checks should **halt startup or hold a safe mode**, never enable risky modes just to "keep the service up."

Distinguish two strategies:

- **Default off when config is missing:** for optional features that operate safely when disabled.
- **Fail startup when mandatory protection config is missing:** such as missing token verification keys or essential access policies. Never substitute a wide-open config.

An `allowInsecure: true` flag is a poor design if the system must never run insecurely. For core invariants, omit bypass flags in production altogether.

## 7. Designing Confirmation UIs Users Understand Accurately

Explicit opt-in requires a deliberate user action, yet UIs should not train users to click through blindly.

**A good confirmation flow** for granting external access includes:

1. **Clear action name:** "Create link so people outside the organization can view this document," rather than "Enable advanced feature."
2. **Concrete scope:** document title, audience, permission type (view/download/edit), expiration; pre-select least privilege.
3. **Understandable impact:** "Anyone with this link can view the content until you revoke it or the link expires."
4. **Deliberate choice:** action-labeled confirmation button; switches off and checkboxes unchecked initially.
5. **Clear cancel path:** cancelling or closing the dialog creates no link and grants no permissions.
6. **Post-enable management:** view active links, expiration, and revoke actions.

For particularly sensitive actions, require **re-authentication, dual approval, or change-management workflows** per organizational policy. These raise assurance without needing to burden routine sharing toggles.

Avoid misleading patterns: pre-checked boxes, prominent "Accept" with hidden "Cancel," bundling unrelated permissions under vague text, or defaulting to broader rights when users skip choices.

## 8. Coordinating with Secure Design Principles

**Secure by default.** Without explicit intent and authorization, privileges never expand. This covers new data, upgrades, new APIs, and fresh installs.

**Least privilege.** Even after opt-in, enable only needed behavior on the exact resource, action, audience, and duration. Opt-in is not a blank check.

**Defense in depth.** Alongside UI confirmation, backend checks permissions, tenant policies, and data boundaries. Infrastructure limits networks, storage grants, and blast radius if a layer is bypassed.

**Fail securely.** Missing confirmations, unexpected config strings, unresponsive authorization services, or out-of-sync state never infer `allow`. Hold or revert to the safe state and return actionable errors.

**Minimize attack surface.** Omit dangerous opt-in switches if business logic does not need them. For needed exceptions, minimize eligible users, endpoints, resources, duration, and environments.

**Trust boundaries.** Separate client intent, server-owned policy, and resource rights. Never trust client-asserted `isAdmin`, `tenantId`, or `allowPublic` flags. UI opt-in is untrusted input needing verification, not the final security decision.

## 9. Common Design Mistakes

### 9.1. Default Deny Exists Only in the UI

The toggle is disabled for regular users in the UI, yet the endpoint accepts direct calls. Fix: enforce controls in the backend across every path to the privileged action.

### 9.2. "Missing Setting" Interpreted as "Allow"

For example, `isPublic ?? true`, `isEnabled || true`, or migration scripts auto-opening access for legacy compatibility. Fix: define explicit deny defaults and data-migration policies; test legacy records, caches, and old clients.

### 9.3. One Confirmation Covers All Resources Forever

A user agrees to share one document, and the app enables sharing for every new file. Fix: scope opt-in to specific resources, permissions, and expirations; never broaden scope by inference.

### 9.4. Enabling Risky Features When Protection Services Error

A service fetches policy externally and falls back to allow on timeout to avoid disruption. Fix: deny protected behavior when unverifiable; design clear error handling and suitable availability for the policy service.

### 9.5. Unmanaged Bypass Paths Exist

The primary handler enforces opt-in, yet an export script, background job, or raw DB role stays wide open. Fix: map data paths, scope platform privileges, enforce invariants at shared boundaries, and test non-UI paths.

### 9.6. Overly Broad or Unrevocable Approvals

A single grant lasts indefinitely without a management screen, audit log, or accountable owner. Fix: scope and expire grants, enable revocation, audit, and run periodic reviews; sensitive exceptions need owners.

### 9.7. Abusing Opt-In to Dodge Fixing an Insecure Design

Popping up "Are you sure you want to disable auth for this API?" does not make an impermissible action safe. Fix: eliminate unnecessary shortcuts; build technical solutions meeting real needs while preserving security invariants.

## 10. Testing Explicit Opt-In as an Invariant

Tests should target **cases where the system might accidentally enable or retain dangerous rights**.

| Scenario | Expected Result |
| --- | --- |
| Create new resource without sharing fields | Resource starts private per policy |
| Missing, wrong, or similar `action` field | Not activated; no link/permission created |
| User confirms opt-in but lacks resource rights | Denied, state unchanged |
| User has rights, yet org forbids public sharing | Denied by organization policy |
| Request targets another tenant's resource | No data leaked and no permission altered |
| Lifetime exceeds cap, invalid, or omitted when required | Denied or clamped safely per spec |
| Authorization service errors or times out | Never allows automatically; reports proper error |
| Enabled permission is revoked or expired | Usage path denies access after validity ends |
| Old client, background job, or side API skips modal | Cannot bypass server checks |
| Env var is `"false"`, empty, or unset | Dangerous optional feature stays off |
| Mandatory config missing at startup | Halts safely or denies related operations |
| Enable succeeds yet mandatory audit fails | Does not grant permission if auditing is required |

### Sample Acceptance Criteria

```gherkin
Scenario: Never public unless explicitly chosen
  Given a user creates a new document
  When the request omits external-sharing options
  Then the document cannot be accessed via a public link

Scenario: Opt-in does not replace authorization checks
  Given user A lacks permission to create links for document B
  When A submits all opt-in confirmation fields
  Then the API denies the request
  And creates no new permissions or links for document B

Scenario: Missing policy never opens access
  Given the policy service cannot verify sharing permissions
  When a request to enable public sharing is sent
  Then the system creates no link
  And the document state remains protected

Scenario: Temporary grant expires
  Given a document view link with expiration T
  When a user accesses the link after T
  Then access is denied even if cleanup jobs have not run yet
```

In integration tests, also verify **zero side effects**: no link persisted, no policy modified, no data exported, and no public copy cached at CDN/storage. Checking an HTTP `403` alone is inadequate if state changed before returning the error.

## 11. Pre-Deployment Architectural Review Checklist

Before allowing a change that expands privileges, public exposure, or relaxes protections, answer:

1. Which assets and new privileges are exposed? What are the confidentiality, integrity, and availability risks?
2. When config is missing, null, cancelled, or upgraded from older versions, what is the **secure default**?
3. Who is allowed to opt in? Are permissions checked on the exact resource, tenant, and action?
4. How is enablement intent transmitted? Does the server require and verify it explicitly rather than trusting UI state?
5. Can the capability be bounded by recipient, scope, lifetime, and environment?
6. If policy, auth, audit, or storage dependencies fail, does behavior fail securely?
7. Could secondary paths like batch jobs, legacy APIs, background workers, caches, CDNs, or storage bypass the control?
8. Can admins see who enabled it, when, whether it remains active, and how to revoke it?
9. Do tests cover missing opt-in, wrong permissions, wrong tenant, dependency failures, expiration, and revocation?
10. Does the dangerous capability truly need to exist, or can an alternative design shrink the attack surface?

If you cannot answer these, do not ship open defaults hoping to "add security later." Clarify the feature's security contract in the design first.

## 12. Self-Practice Scenarios

**Scenario A — Network configuration.** A product has an `ALLOW_ALL_EGRESS` flag for debugging. Operations suggests enabling it by default in staging and copying the config to production.

*Analysis:* test configs must never create wide-open rights in production. Maintain need-based destination allowlists, trusted config sources, deployment policy checks, and reject out-of-policy configs. A confirmation checkbox does not replace network controls.

**Scenario B — Admin roles.** When users create a new group, the app defaults to giving every member edit and delete rights over all resources.

*Analysis:* default to least privilege. Only authorized subjects should grant specific extra rights; confirmation must specify which permissions, for whom, and over what scope. Never apply automatically to new groups without intent.

**Scenario C — Diagnostic logs.** A developer wants to log full request bodies in production to troubleshoot intermittent bugs.

*Analysis:* risks exposing tokens, personal data, and secrets. Prefer allowlisted log fields, masking, correlation IDs, and scoped diagnostics. If policy forbids logging full bodies, do not build an opt-in button to bypass it.

**Scenario D — Public sharing.** UI unchecked the default box, yet the API still treats missing `sharePublicly` as `true` for older mobile app compatibility.

*Analysis:* secure defaults are not met because the backend decides final behavior. Fix the API/migration contract, handle legacy clients safely, test omitted-field requests, and audit previously opened shares.

## Key Takeaways

- **Explicit opt-in** requires a distinct, scoped enablement decision from an authorized subject; it **does not replace** authentication, authorization, or policy.
- **Without an explicit allow decision, never open permissions.** Missing config, dependency errors, or cancellations must resolve to the safe state.
- Dangerous choices should be bounded by **resource, action, audience, environment, lifetime**, and support revocation where applicable.
- Backend, services, databases, and infrastructure must all uphold invariants; UI controls alone never suffice.
- Before designing an "Enable dangerous option" switch, evaluate **removing the capability or designing a safer alternative**.

Question to ask in every review: **"If nobody actively requests access—or the system cannot verify that request—is there any path where access is still granted?"** If yes, fix that before deployment.