# Access Device — Bringing Device Context into Authorization Decisions

## Learning Objectives

After this lesson, learners can:

1. Explain why the **access device** is part of **context** in authorization, yet does not replace **authentication, role, object-level permissions, or tenant**.
2. Distinguish **device identity, device management, device compliance, device assurance, device posture**, and **evidence freshness**, avoiding trusting User-Agent, cookies, or client-declared device IDs.
3. Build policies combining **RBAC + ABAC + ownership + tenant + device**, distinguishing low-risk actions from sensitive operations requiring a sufficiently trusted device or additional authentication.
4. Design a server-side **PEP–PDP–PIP** flow, verify device data provenance, bind evidence to the session/subject, and handle missing data, errors, and state changes using **deny by default / fail closed**.
5. Test new devices, unmanaged devices, non-compliant devices, expiration, revocation, copied tokens, and tenant boundaries; set up auditing and monitoring without collecting excessive personal data.

## 1. Why Does Authorization Need to Know the Access Device?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, an authorization request is evaluated over **subject – action – resource – context**. The subject is the requesting user or service; the action is the operation; the resource is the protected object; and context consists of conditions tied to the current request.

The **access device** can be an important context attribute: the same employee, with the same permission and document, may be allowed different actions by security policy when using a **managed corporate machine** versus an **unverified unfamiliar machine**.

Example:

- Minh is an active `editor` in tenant `T-A`, owning document `D-101` in `draft` status.
- On a managed corporate laptop meeting security standards, Minh is allowed to edit document contents.
- On an unfamiliar device, Minh may still read a `normal` document if policy allows, but **is not allowed to export sensitive data** or edit a `restricted` document until device requirements are satisfied.

**Successful login does not mean the device is trustworthy.** A valid session may appear on an unpatched personal device, an unmanaged browser, or after a token is copied. Conversely, **a managed device does not automatically grant permissions** to someone lacking the role, membership, ownership, or permission.

### Structure of a Request

~~~text
Subject:  user-minh (authenticated)
Action:   document.update
Resource: document D-101 (tenant T-A, owner Minh, draft)
Context:
  membership: active editor in T-A
  device:     managed laptop, compliant, unexpired evidence
  step-up:    satisfied if policy requires

=> Permit ONLY when ALL required conditions are true.
~~~

Device context should **supplement** existing conditions, never erase role-based or object-level permission boundaries.

## 2. Distinguishing Device Identity, State, and Trustworthiness

Not all device signals carry the same meaning or level of assurance.

| Concept | Meaning | What Should **Not** Be Inferred |
| --- | --- | --- |
| **Device identifier** | Identifier assigned or recorded by the system for a device | A self-declared ID string does not prove the machine belongs to the company |
| **Device enrollment** | Device has registered with a management system or device inventory | Being enrolled does not guarantee it is currently safe |
| **Managed device** | Device is administered via MDM/UEM or an appropriate mechanism | “Managed” does not prove all current settings meet standards |
| **Device compliance** | Configuration/state satisfied a defined criteria set at evaluation time | Compliance can change after a decision is cached |
| **Device posture** | Set of state signals: OS version, encryption, screen lock, EDR, etc. | Not all signals are necessarily trustworthy or instantaneously updated |
| **Device attestation** | Verifiable evidence about certain device/key/platform properties per supported mechanism | Does not automatically prove every app and file on the machine is safe |
| **Device-bound credential** | Credential bound to a key or device via a specific mechanism | Does not automatically prove the user has business permission |
| **Device trust/assurance** | Policy conclusion drawn from multiple verified signals | Not an absolute property meaning “trusted forever” |

**Trust** in this lesson is not a client-chosen label. It must be **derived by an authoritative system**, with clear evidence provenance, scope of applicability, and expiration time.

### Selected Posture Signals

| Signal | Example Condition | Usage Notes |
| --- | --- | --- |
| Operating system | Version within supported set, patch level within threshold | Browser-reported info is insufficient proof |
| Device encryption | Full-disk encryption per organizational standards | Needs management/attestation mechanism for trustworthy status |
| Screen lock | Appropriate PIN/passcode/biometric and timeout | Only one factor in posture |
| EDR/antimalware | Agent running and reporting healthy status | Agent may disconnect or report with delay |
| Root/jailbreak | No signs of tampering detected per supported mechanism | Cannot guarantee 100% detection |
| Managed certificate | Organization-issued cert/key, currently valid | Must check revocation, key binding, and trust chain |
| Device management | Device is enrolled and not quarantined | Enrollment can be revoked at any time |
| Device session | Session properly bound to device credential | If token is pure bearer, this binding may not exist |

**Do not check posture by reading a header like `X-Device-Compliant: true` from an HTTP request.** Unless the header is set by a trusted proxy with a guaranteed anti-spoofing boundary, the client can send that header itself.

## 3. Which Signals Are Insufficient to Consider a Device Trusted?

### User-Agent and Browser Fingerprinting

`User-Agent`, screen dimensions, browser version, hardware specs from JavaScript, and browser fingerprints can assist **risk analysis** or anomaly detection, yet are mostly client-modifiable/spoofable data. Fingerprinting also carries privacy risks.

Never define:

~~~ts
// WRONG: User-Agent string does not prove the machine is managed.
const trusted = request.headers.get("User-Agent")?.includes("Windows");
if (trusted) return allowExport();
~~~

### Cookies, Device IDs, and IP Addresses

- A `deviceId` cookie can help correlate sessions, yet itself does not prove the device is managed or compliant.
- Corporate IPs, VPNs, or internal network addresses can be a **context signal**, not proof of identity or device posture; NAT, proxies, and remote connections reduce their inferential value.
- Client-side MAC addresses are generally unavailable reliably at the standard web layer, and any submitted MAC string can be spoofed.
- A passkey/WebAuthn assertion proves an authentication ceremony involving a registered credential according to that mechanism's properties; **it does not automatically prove the laptop is MDM-compliant**.

### Copied Credentials

If an application uses plain bearer tokens, a PDP Permit issued on a corporate laptop **does not guarantee the token can be used only on that laptop**. To reduce replay risk on another device, design **credential/channel binding** (e.g., mTLS sender-constrained tokens or proof-of-possession like DPoP where appropriate) and verify it on the server. These mechanisms also have limits: proving key possession **does not replace** posture, role, and resource checks.

**Conclusion:** an easily spoofed signal may aid monitoring, but should never be the **sole evidence** for policies permitting sensitive actions.

## 4. Device Data Sources and Trust Boundaries

In a system with PEP, PDP, PAP, and PIP:

- **PEP:** API/service inspecting decisions and gating actual execution.
- **PDP:** evaluates policies over subject, action, resource, and context.
- **PAP:** manages device policies, versions, approvals, and rollouts.
- **PIP:** provides trusted data on role, tenant, owner, status, and device posture.

A device PIP may integrate **MDM/UEM, EDR, device registries, attestation services, or certificate authorities**. Each source has its own assurance level, latency, and update rules.

~~~mermaid
sequenceDiagram
    participant U as User on device
    participant E as Server API / PEP
    participant I as Identity + Device PIP
    participant R as Resource DB
    participant D as PDP
    U->>E: Request + session/credential
    E->>E: Authenticate actor and check session binding
    E->>R: Resolve document and true tenant
    R-->>E: owner, status, classification, tenant
    E->>I: Load membership + verified device posture
    I-->>E: role, managed, compliant, evidence freshness
    E->>D: subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate + obligations
    alt Trusted final Permit and obligations met
        E->>R: Execute within scope and write conditions
        E-->>U: Permitted result
    else No trusted Permit
        E-->>U: Do not execute; appropriate error/denial
    end
~~~

### Who and What Request Must Device Evidence Bind To?

A posture record produced by a trusted system may look like:

~~~json
{
  "deviceId": "corp-laptop-42",
  "tenantId": "T-A",
  "boundSubjectId": "user-minh",
  "boundSessionId": "session-9",
  "managed": true,
  "compliant": true,
  "revoked": false,
  "verifiedAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:05:00Z",
  "evidenceSource": "trusted-device-service"
}
~~~

This is merely an **illustrative data shape**. A real application must verify source authenticity, signature/certificate or trusted channel, issuer authority, tenant, session/credential binding, expiration, and revocation mechanisms. **Identical JSON sent directly by a browser is still not trusted evidence.**

Not every ecosystem binds posture to `boundSessionId`; binding can use a key, certificate, or session family under a concrete contract. Regardless of choice, prevent **using another person's or another request's device certification** to authorize the current action.

## 5. Setting Device Requirements by Action Sensitivity

A common mistake is making a `trustedDevice=true` flag required for **every** task, or conversely omitting device checks from all policies. Reasonable conditions depend on data value, action risk, operational feasibility, and legitimate users.

Suppose a document management system has these tiers:

| Action / Resource | Business Permission Requirement | Illustrative Device Condition |
| --- | --- | --- |
| `document.read` on `normal` | Active member of right tenant | May be permitted from unmanaged devices if tenant policy allows |
| `document.read` on `restricted` | Owner or valid grant | Requires managed and compliant device evidence |
| `document.update` on `draft` | Active editor, owner, and same tenant | Requires appropriate, unexpired device assurance |
| `document.share` externally | Dedicated share permission, valid recipient | Compliant device, step-up, and audit/approval if needed |
| `report.export` of sensitive data | Export permission, filtered resource set | Compliant device + step-up + exported data controls |
| `role.grant`, `policy.manage` | Very narrow administrative rights | Strong device evidence, step-up, audit, and risk-based approval |

This is **an example policy**, not a mandatory rule set for every product. Organizations can let BYOD access a low-risk subset of tasks, or apply stricter controls on highly sensitive data.

### Device Is an Additional Condition, Not Standalone Permission

~~~text
PERMIT document.update WHEN
  subject authenticated
  AND activeMembership(subject, document.tenantId)
  AND role(subject, document.tenantId) == editor
  AND document.ownerId == subject.id
  AND document.status == draft
  AND trustedDeviceEvidence(subject, session, tenant)
  AND device.managed == true
  AND device.compliant == true
  AND device.revoked == false
  AND evidence is still valid

DEFAULT: do not execute.
~~~

A compliant corporate laptop **does not permit** Minh to edit Hoa's document in another tenant. And being an active `editor` and owner **is not enough** to edit on an unfamiliar device if the `document.update` rule includes a device condition.

## 6. Deny, Step-Up, Quarantine, and Unverified States

It is not always necessary to hard-deny every feature when a device is not trusted enough. However, **the handling strategy must be stated explicitly in policy** rather than ignoring the condition.

| Situation | Safe Behavior for Sensitive Actions | How Can Users Be Assisted? |
| --- | --- | --- |
| Unregistered device | Do not Permit under rule requiring managed | Enrollment instructions, switch to a managed machine |
| Managed device but non-compliant | Do not execute sensitive action | Display update/remediation guidance |
| Device revoked or quarantined | Do not use old certifications/sessions to Permit | Lock session, require approved recovery flow |
| Posture evidence expired | Do not Permit using stale certification | Request fresh check via trusted source |
| User has not completed step-up | Do not execute action requiring step-up | Initiate additional authentication flow |
| Device PIP timeout | Do not infer `compliant=true` | Report temporary error, bounded retry, or **separate** low-risk flow |
| Valid BYOD for routine tasks | Permit only actions policy allows for BYOD | Provide limited low-risk functionality |

**Step-up does not make a non-compliant device compliant.** If policy mandates both, the user must satisfy **both simultaneously**. If policy allows an *alternative control* (e.g., an isolated view-only session without downloads), that must be a separate rule with clear scope and obligations; never infer it automatically from re-authentication.

### Never Treat a Challenge as Permit

A PDP/authorization server may return a signal requiring `step_up_required` or an obligation before permission to proceed. **The sensitive action must halt**; after the user completes step-up, the PEP re-evaluates with the new evidence. Never run the action first and check step-up afterward.

### Device State Changes Over Time

A laptop compliant at 09:00 can lose compliance at 09:10 when EDR is disabled or the device is reported lost. Therefore policies must:

1. Define the **maximum acceptable age of stale evidence** per action.
2. Identify the source and propagation path of **revocation/quarantine events**.
3. Bound caching and include sufficient subject/device/session/tenant/action fields in cache keys.
4. Decide whether re-evaluation is needed per request, per transaction, when an export runs, or when issuing signed URLs.
5. Account for synchronization lag and behavior when PIP/MDM is unavailable.

No caching mechanism guarantees **instantaneous** revocation across every distributed system. Acceptable risk must be specified, tested, and monitored.

## 7. Policy Model: RBAC + ABAC + Device + Tenant + Object

Example policy:

- The user must be authenticated.
- Membership must be `active` in the **true tenant of the document**.
- `document.read` on `normal` documents is allowed for active members per defined roles; no managed device required.
- `document.read` on `restricted` documents requires active owner **and** a managed/compliant device.
- `document.update` requires active editor, owner, `draft` document, and a managed/compliant device; for `restricted` documents, step-up is also required.
- All other actions are denied unless an explicit policy exists.

This policy is **chosen for the example**, not a universal default for every enterprise.

### Distinguishing Attribute Sources

| Attribute | Trusted Source | Should Not Be Taken From |
| --- | --- | --- |
| `subject.id` | Verified session/token | Client-submitted `userId` |
| `membership.role/status` | Tenant membership service/DB | `role=editor` in body |
| `resource.tenantId/ownerId/status` | Resource repository | Self-declared `tenantId` or `ownerId` |
| `device.managed/compliant/revoked` | Trusted PIP verifying evidence | `X-Device-Trusted` header |
| `device.boundSessionId` | Credential/session verification service | Arbitrarily set cookie |
| `context.stepUpVerified` | Authentication server after valid challenge | UI-submitted checkbox |
| `context.now` | Server clock/synchronized time source | Arbitrary browser timestamp |

### Avoid Mixing Policy Layers Improperly

An RBAC policy returning `Permit` because a user has the editor role **is not automatically the final Permit** if device, tenant, or ownership layers still apply. If rules are combined across multiple PDPs, define the combining algorithm clearly and ensure mandatory constraints cannot be overridden by a broad Permit.

In a simple model, the easiest guarantee is to return `Permit` only when the **intersection of all mandatory conditions** holds; if any condition is missing, do not execute.

## 8. TypeScript: Evaluating Device from Verified Evidence

The example below separates **the device data provider** from **the authorization decision function**. Crucially, the application **must not parse posture JSON from a browser and treat it as trusted**. The PIP adapter must verify signatures/channels and credential/device/session bindings before constructing `VerifiedDeviceContext`.

~~~ts
type Action = "document.read" | "document.update";

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

// Constructed only by a trusted device adapter after verifying evidence
// provenance and actual session/credential binding.
type VerifiedDeviceContext = {
  deviceId: string;
  tenantId: string;
  boundSubjectId: string;
  boundSessionId: string;
  managed: boolean;
  compliant: boolean;
  revoked: boolean;
  verifiedAtMs: number;
  expiresAtMs: number;
};

type AuthzContext = {
  sessionId: string;
  nowMs: number;
  stepUpVerified: boolean;
  device: VerifiedDeviceContext | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const MAX_DEVICE_EVIDENCE_AGE_MS = 5 * 60 * 1000;
const MAX_CLOCK_SKEW_MS = 30 * 1000;

function hasCurrentTrustedDevice(
  subject: Subject,
  tenantId: string,
  context: AuthzContext
): boolean {
  const d = context.device;
  if (!d) return false;

  const timesAreValid =
    Number.isSafeInteger(d.verifiedAtMs) &&
    Number.isSafeInteger(d.expiresAtMs) &&
    Number.isSafeInteger(context.nowMs) &&
    d.verifiedAtMs <= context.nowMs + MAX_CLOCK_SKEW_MS &&
    d.verifiedAtMs >= context.nowMs - MAX_DEVICE_EVIDENCE_AGE_MS &&
    d.expiresAtMs > context.nowMs;

  return timesAreValid &&
    d.boundSubjectId === subject.id &&
    d.boundSessionId === context.sessionId &&
    d.tenantId === tenantId &&
    d.managed === true &&
    d.compliant === true &&
    d.revoked === false;
}

function decideDocumentAccess(input: {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
  context: AuthzContext;
}): Decision {
  const { subject, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Rule 1: read normal document in tenant per illustrative policy.
  if (action === "document.read" &&
      resource.classification === "normal") {
    return { effect: "Permit", ruleId: "read-normal.v1" };
  }

  // Rule 2: reading restricted requires owner and compliant device.
  if (action === "document.read" &&
      resource.classification === "restricted") {
    if (resource.ownerId !== subject.id) {
      return deny("RESTRICTED_NOT_OWNER");
    }
    if (!hasCurrentTrustedDevice(subject, resource.tenantId, context)) {
      return deny("DEVICE_REQUIREMENT_NOT_MET");
    }
    return { effect: "Permit", ruleId: "read-restricted.v1" };
  }

  // Rule 3: update requires editor/owner/draft and compliant device.
  if (action === "document.update") {
    if (membership.role !== "editor") return deny("EDITOR_REQUIRED");
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft") return deny("NOT_DRAFT");
    if (!hasCurrentTrustedDevice(subject, resource.tenantId, context)) {
      return deny("DEVICE_REQUIREMENT_NOT_MET");
    }
    if (resource.classification === "restricted" &&
        !context.stepUpVerified) {
      return deny("STEP_UP_REQUIRED");
    }
    return { effect: "Permit", ruleId: "update-on-managed-device.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

`decideDocumentAccess` expresses **policy semantics** over already-verified data; evidence source authentication must happen beforehand. For truly safe code, the adapter layer needs runtime schema validation, rejecting missing fields or unexpected values, and distinguishing **absent evidence** from **PIP error** for telemetry. **Clients must never be allowed to construct `VerifiedDeviceContext` merely because TypeScript defines that type.**

`MAX_DEVICE_EVIDENCE_AGE_MS` is only an illustrative parameter, not a security standard for all actions. More sensitive actions may require fresher data, near-real-time revocation checks per system capabilities, or blocking when unverifiable.

### Timestamp Verification and Anti-Replay

For device evidence, verify at least:

- **Issued/verified time:** reject data unreasonably in the future or too old.
- **Expiry:** reject expired evidence even if `compliant=true`.
- **Binding:** match subject, session/credential, tenant, and device identity per contract.
- **Integrity:** evidence must have verified provenance and be unmodifiable by unauthorized parties.
- **Revocation:** account for quarantine/lost device/certificate revocation within defined latency bounds.
- **Policy version:** if compliance rules change, caches/evaluators must know which versions remain acceptable.

Never use a Permit from another document, another tenant, another actor, or another device to execute the current request.

## 9. Server-Side Application: PEP Holds Final Responsibility

A policy function cannot protect data on its own if the API still calls repositories without going through the PEP. The handler below uses hypothetical service functions:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // auth/db/devicePip/response functions are illustrative APIs.
  const actor = await requireAuthenticatedSubject(request);
  const session = await verifiedSession(request, actor);

  let document: Document | null;
  let membership: Membership | null;
  let device: VerifiedDeviceContext | null;

  try {
    // Server fetches tenant and owner from the true resource, not the body.
    document = await db.findDocumentById(documentId);
    if (!document) return notFound();
    membership = await db.findMembership(actor.id, document.tenantId);

    // Device PIP verifies provenance and credential/session binding.
    // Never pass client-sent "managed=true" straight into policy.
    device = await devicePip.loadVerifiedContext({
      subjectId: actor.id,
      tenantId: document.tenantId,
      sessionId: session.id
    });
  } catch {
    // Missing essential data -> disallow update.
    return serviceUnavailable();
  }

  const context: AuthzContext = {
    sessionId: session.id,
    nowMs: Date.now(),
    stepUpVerified: session.stepUpVerified,
    device
  };

  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Server-mapped action.
    resource: document,
    membership,
    context
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    reason: decision.effect === "Deny" ? decision.reasonCode : undefined
  });

  if (decision.effect !== "Permit") return forbidden();

  // Content fields only: disallow body from changing owner/tenant/status.
  const changes = validateEditableDocumentFields(request);

  // Implementation must re-enforce role, owner, tenant, status,
  // and version inside write/transaction to prevent TOCTOU.
  const updated = await db.updateAuthorizedDraftConditionally({
    documentId: document.id,
    verifiedTenantId: document.tenantId,
    ownerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

**Implementation note:** this handler only illustrates the flow. Real production systems need a device adapter verifying evidence over a trusted channel (or proper signing/attestation), request binding checks, error handling on `verifiedSession`, auditing, and non-permissive transactions. If audit logging is a mandatory obligation, ensure the write succeeds before committing the sensitive action (or use a consistent transaction/outbox).

### TOCTOU Risk Still Exists Between Permit and Write

Suppose policy allows Minh to edit `D-101` while he is owner and the document is still draft. Another request could transition the document to approved or revoke membership **after evaluation time**.

Part of the conditions can be enforced in the write statement:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

If 0 rows are updated, the PEP must not return success. Meanwhile, **device compliance conditions are not in the SQL above**: for high-risk actions, evidence freshness must be determined at commit time or via session/transaction binding per requirements. A single check at the start of a request does not guarantee posture stays valid throughout a long-running job.

## 10. Reads, Exports, and Background Tasks: Lifecycle Enforcement

### Viewing Documents on Personal Devices

Suppose policy allows BYOD to read `normal` but only managed devices to read `restricted`. The `GET /documents/:id` API must check **the document's true classification** and decide accordingly. Never fetch all data and rely on the UI to hide restricted documents.

For `GET /documents`, the system must filter documents by tenant, membership, object permissions, and device context **before pagination, counting, searching, or aggregation**. If restricted documents are mixed with normal ones, the list may include only items satisfying current rules.

### Downloads and Signed URLs

Permitting `document.read` does not automatically open `attachment.download`. Before issuing a download URL, check the download action, the real file, parent document, tenant, device posture, and URL expiration. Issued URLs may continue working until expiry even if posture changes, unless the architecture has a revocation mechanism or re-checks on download.

### Exports or Reports

`report.export` typically carries high risk because one request can generate a file containing thousands of resources. If policy requires a managed/compliant device, check it at **job creation**; also define policies for **re-evaluating when the worker runs** and **when the user downloads the output**. Jobs running under a service account must never bypass the requesting subject's permissions.

### Open Sessions and Continuous Access

A Permit decision for request T1 does not grant Permit for all subsequent requests. When a device loses compliance or is revoked:

- new requests must re-evaluate according to defined evidence freshness;
- sessions/credentials need corresponding revocation mechanisms;
- WebSockets or long-running sessions may need re-checks at key points/operations;
- still-valid jobs or signed URLs must be handled per defined data policy.

## 11. Governance and Protection of Device Data

### Privacy and BYOD

Posture data can contain sensitive details about personal devices or work behavior. Collect only the **minimum signals required** to make authorization decisions:

- Prefer aggregate attributes such as `managed`, `compliant`, and verification timestamp instead of shipping full app inventories, browsing histories, or location data.
- Set retention periods and log access permissions; do not expose full personal posture details in API responses.
- Distinguish corporate devices from BYOD, providing transparent descriptions of which signals are used and for what purpose.
- Provide a remediation flow if a legitimate device is marked non-compliant, helping users access features through low-risk channels permitted by policy.

### Standardizing Policies and Data Sources

A policy may define `managed & compliant`, yet MDM/UEM or EDR implementations differ across operating systems. Security teams must specify clearly:

- **Baseline configuration** and how “compliant” is defined.
- Which signals are provable on each platform.
- Policy applied to devices lacking full attestation support.
- Validity duration, update lag, and quarantine conditions.
- Who is authorized to change baselines and the audit process for those changes.
- Scenarios involving tenant transfers, device ownership changes, or lost devices.

An EDR alert is not necessarily an instant final security verdict; deny/quarantine conditions require reviewed policies, trusted data sources, and false-positive handling plans.

### Auditing a Device-Aware Decision

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-105",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "policyId": "document.update.device.v1",
  "effect": "Deny",
  "reasonCode": "DEVICE_REQUIREMENT_NOT_MET",
  "deviceReference": "corp-laptop-42",
  "postureAgeMs": 420000,
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

This example stores only **a device reference and evidence age** when needed for investigation; do not log serial numbers, tokens, private keys, full hardware details, or unnecessary personal data. Internal reason codes can aid auditing, yet must not disclose to clients whether another tenant's or owner's document exists.

## 12. Common Vulnerabilities and Design Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Trusting `X-Device-Trusted: true` from request | Spoofing a compliant device | Use trusted PIP/attestation sources |
| Treating User-Agent as “corporate laptop” | Policy bypass via client-controlled string | Never use UA as authorization proof |
| Relying solely on a device ID cookie | Cookie copying or ID spoofing | Bind credentials/keys and verify provenance |
| Treating a passkey as a compliant device | Confusing authentication proof with posture | Evaluate management/compliance separately |
| Checking only internal network/VPN | Accounts on insecure machines still allowed | Combine subject/role/device posture/resource |
| Using stale compliance indefinitely | Continues granting access after revoke/quarantine | TTL, revocation, policy version |
| Checking role while omitting tenant/owner | Cross-tenant, IDOR/BOLA | RBAC + tenant + object + context |
| Checking device only in the UI | API remains bypassable | Server-side PEP and related jobs |
| Defaulting `compliant=true` on PIP failure | Fail-open when dependency breaks | Do not execute actions requiring posture |
| Cached Permit bound to wrong subject/device | Token replay, cross-session reuse | Fully scoped cache keys and binding checks |
| Executing even when step-up is missing | Policy condition bypassed | Challenge first, re-evaluate |
| Checking export only on button click | Job/file download expands permissions | Enforce scope across every stage |
| Collecting full BYOD telemetry | Privacy violation | Data minimization and controlled retention |
| Blocking all features for BYOD | Unnecessary disruption | Explicit low-risk rules without weakening sensitive rules |

## 13. Access Device Testing Matrix

Setup:

- Minh has an active `editor` role in `T-A`, owning `D-1` and `D-2`.
- `D-1`: `normal`, `draft`, tenant `T-A`.
- `D-2`: `restricted`, `draft`, tenant `T-A`.
- `D-3`: `normal`, `draft`, tenant `T-B`, owner Hoa.
- Device `L-1` is managed and compliant, bound to Minh's session, posture unexpired.
- Device `B-1` is unmanaged BYOD.
- Device `L-2` is managed but non-compliant.

| Subject/Action/Resource/Context | Expected Decision | Reason |
| --- | --- | --- |
| Minh reads `D-1` on `B-1` | **Permit** per illustrative policy | Low-risk task, normal doc in same tenant |
| Minh reads `D-2` on `L-1` | **Permit** | Owner, right tenant, trusted device |
| Minh reads `D-2` on `B-1` | **Deny** | Restricted requires managed/compliant |
| Minh updates `D-1` on `L-1` | **Permit** | Editor, owner, draft, compliant device |
| Minh updates `D-1` on `L-2` | **Deny** | Device is not compliant |
| Minh updates `D-1` on `B-1` | **Deny** | Missing managed/compliant evidence |
| Minh updates `D-2` on `L-1`, no step-up | **Deny/challenge** | Restricted update requires step-up |
| Minh updates `D-2` on `L-1`, valid step-up | **Permit** | All conditions satisfied |
| Minh updates `D-3` on `L-1` | **Deny** | Good device does not create cross-tenant permission |
| Minh's token used on another device without valid binding | **Do not execute** sensitive action | Fails to prove correct device/session |
| Client sends `device.compliant=true` | **Do not use as basis** | Spoofed attribute |
| Evidence for `L-1` has expired | **Deny** sensitive action | Freshness unmet |
| `L-1` is revoked/quarantined | **Deny** once revocation takes effect per design | Do not use stale certification beyond policy |
| Device PIP times out during Minh's update | **Do not execute**, appropriate temporary error | No trustworthy decision |
| Resource transitions to approved after Permit | **Do not update**, conflict | Condition at write point no longer holds |

### TypeScript Tests for the Policy Function

These are illustrative unit tests using `node:test`. Assume the types and function from section 8 are imported in a real project:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const subject: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const document: Document = {
  id: "D-1",
  tenantId: "T-A",
  ownerId: "minh",
  classification: "normal",
  status: "draft",
  version: 1
};
const device: VerifiedDeviceContext = {
  deviceId: "L-1",
  tenantId: "T-A",
  boundSubjectId: "minh",
  boundSessionId: "S-1",
  managed: true,
  compliant: true,
  revoked: false,
  verifiedAtMs: now - 1000,
  expiresAtMs: now + 60_000
};
const context: AuthzContext = {
  sessionId: "S-1",
  nowMs: now,
  stepUpVerified: false,
  device
};

function check(
  action: string,
  overrides: {
    doc?: Document;
    member?: Membership | null;
    ctx?: AuthzContext;
  } = {}
) {
  return decideDocumentAccess({
    subject,
    action,
    resource: overrides.doc ?? document,
    membership: overrides.member === undefined
      ? membership : overrides.member,
    context: overrides.ctx ?? context
  }).effect;
}

test("reading normal is valid even without a managed device", () => {
  assert.equal(check("document.read", {
    ctx: { ...context, device: null }
  }), "Permit");
});

test("update requires compliant and non-revoked device", () => {
  assert.equal(check("document.update"), "Permit");
  assert.equal(check("document.update", {
    ctx: { ...context, device: { ...device, compliant: false } }
  }), "Deny");
  assert.equal(check("document.update", {
    ctx: { ...context, device: { ...device, revoked: true } }
  }), "Deny");
});

test("device evidence with wrong session, tenant, or expired", () => {
  for (const badDevice of [
    { ...device, boundSessionId: "S-OTHER" },
    { ...device, tenantId: "T-B" },
    { ...device, expiresAtMs: now - 1 }
  ]) {
    assert.equal(check("document.update", {
      ctx: { ...context, device: badDevice }
    }), "Deny");
  }
});

test("good device cannot bypass tenant or owner", () => {
  assert.equal(check("document.update", {
    doc: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(check("document.update", {
    doc: { ...document, ownerId: "lan" }
  }), "Deny");
});

test("restricted requires trusted device and step-up when updating", () => {
  const restricted = {
    ...document, classification: "restricted" as const
  };
  assert.equal(check("document.read", {
    doc: restricted,
    ctx: { ...context, device: null }
  }), "Deny");
  assert.equal(check("document.update", {
    doc: restricted
  }), "Deny");
  assert.equal(check("document.update", {
    doc: restricted,
    ctx: { ...context, stepUpVerified: true }
  }), "Permit");
});
~~~

**Unit test limitations:** a fake `VerifiedDeviceContext` does not prove the real device adapter verifies evidence properly. Integration tests must simulate **forged device assertions**, replayed tokens, TLS/certificate errors, stale or wrong-tenant MDM/EDR data, and verify **no data leak/side effect** occurs without a Permit. Testing a single update endpoint does not replace testing exports, files, WebSockets, and workers.

## 14. Reasoning Exercises

### Exercise 1 — Same Role, Different Device

Minh is an active editor owning a restricted draft document. When logging in from a corporate laptop, MDM confirms compliance and the session just completed step-up. Minh switches to a browser on a home computer and reuses an old bearer token.

**Question:** Should updates from the home computer be Permitted because the token is still valid?

**Hint:** No, if rules require managed/compliant and the credential/session does not prove the current device. User token validity proves only part of authentication, not device assurance or permission on the current action. Evidence binding or denial of the sensitive action is required.

### Exercise 2 — Compliant Device, Non-Owner User

Lan uses a compliant laptop and has the `editor` role in `T-A`, yet attempts to edit Minh's document in the same tenant; policy allows only the owner to update.

**Question:** Can device posture “compensate” for missing ownership?

**Hint:** No. Role, object relationship, and device must all satisfy conditions. One passing factor never replaces missing conditions.

### Exercise 3 — Delayed Posture Evidence

MDM just marked `L-1` non-compliant, but the PIP still caches the old result for several minutes. The export API requires a compliant device.

**Question:** What does the design need to bound the window during which exports can continue?

**Hint:** Risk-appropriate short TTL, cache invalidation/refresh, checking policy version/trusted source, rules prohibiting stale evidence on PIP failure, and decision-time auditing. You cannot simply check `compliant` on an old record and assume it stays true forever.

### Exercise 4 — BYOD for Low-Risk Tasks

The product team wants employees to use personal phones to read public announcements within the tenant, without downloading restricted documents. Should an exception “BYOD bypasses authorization” be created?

**Hint:** No. Define a separate **explicit allow** for that low-risk resource/action type while still checking membership and tenant; prohibit reading restricted/exporting without corresponding device evidence. This improves UX without failing open.

### Exercise 5 — Device Misflagged

An employee is using a company laptop, but due to a sync issue, the system reports it as non-compliant.

**Question:** How can both security and work continuity be supported?

**Hint:** For actions with strict device conditions, do not Permit without evidence; meanwhile provide troubleshooting steps, posture re-evaluation, controlled admin support, or low-risk feature alternatives per policy. Never grant temporary access by skipping evaluation.

## 15. Checklist for Implementing Device-Based Context-Aware Access

- [ ] Clearly define which actions/resources require managed/compliant devices; avoid meaningless global trust labels.
- [ ] Establish posture criteria, trusted evidence sources, and policy versions.
- [ ] Never trust User-Agent, fingerprints, device ID cookies, or client-declared headers as permission proof.
- [ ] Verify provenance/trust chains and bind evidence to subject/session/credential, tenant, and device.
- [ ] Distinguish authentication, step-up, device assurance, RBAC, ownership, and tenant isolation.
- [ ] Define evidence lifetime and revocation/quarantine rules; caches must not exceed freshness bounds.
- [ ] Missing evidence or PIP errors never produce a Permit for device-gated actions.
- [ ] Device state must never let a role in one tenant unlock access in another tenant.
- [ ] Server/enforcement-layer PEP blocks actions before writing/returning data/issuing URLs.
- [ ] Verify list/search/export, attachments/signed URLs, background jobs, and long-lived sessions per policy.
- [ ] Check TOCTOU and events where device/role/resource changes after decision time.
- [ ] Test token replay, session mismatch, wrong tenant, expired evidence, revoked devices, and forged assertions.
- [ ] Audit reasons and evidence freshness minimally; avoid over-collecting/logging BYOD data.
- [ ] Have a remediation flow for non-compliant devices, support legitimate access, and review false positives.
- [ ] Policy changes go through review/rollout with regression tests and safe revocation/rollback plans.

## 16. Key Takeaways

**Access device is a context attribute, not a license to bypass authorization rules.** A proper decision must jointly evaluate **subject, action, resource, tenant, role/object relationships, and device posture**, using evidence with **trusted provenance, proper session binding, and appropriate freshness**. User-Agent, IP, device ID cookies, or a successful login are insufficient to prove a device is managed and compliant. The server-side PEP executes sensitive actions only with a **valid final Permit**, fulfilling all obligations and still-valid conditions; when critical data is missing, the system must **deny by default / fail closed**. BYOD policies and privacy must be designed explicitly to improve usability without sacrificing resource protection or tenant boundaries.
