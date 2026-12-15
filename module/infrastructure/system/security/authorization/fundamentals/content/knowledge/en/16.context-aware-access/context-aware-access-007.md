# Device Posture — Evaluating Device Security State in Context-Aware Authorization

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions rely on **principal, action, resource, and context**, not merely whether a user is logged in. The **Device posture** lesson, in the **Context-aware access** chapter, dives into one class of context data: how well the requesting device meets security requirements at access time.

After this lesson, you can:

1. Explain what **device posture** is and how it relates to **authentication**, **authorization**, RBAC, and ABAC.
2. Distinguish **user identity**, **device identity**, **device management**, **device compliance**, and **device evidence freshness**.
3. Design conditional authorization policies by **principal, action, resource, tenant, device, and risk**, without using device posture to replace grants/roles or object-level permissions.
4. Recognize trustworthy signal sources (MDM/UEM, EDR, device certificates, attestation) and the limitations of self-reported client signals via User-Agent, headers, or client-side JavaScript.
5. Handle unenrolled devices, unknown posture, stale data, broken session–device bindings, post-login state changes, BYOD scenarios, and sensitive operations.
6. Apply enforcement at PEP/PDP/PIP, observe via audits, and build test matrices preventing cross-tenant access or bypassed device checks.

## 1. What Is Device Posture?

**Device posture** is the set of attributes describing the **verifiable security state of the device** participating in an access request. In practice, posture may include management status, disk encryption settings, OS updates, endpoint protection, screen lock, tampering detection, and how recently the state was confirmed.

For example, an employee uses a company-managed laptop to export HR reports. They hold the **HR analyst** role, yet policy also requires the device to be managed, meet security baselines, and have sufficiently fresh status evidence.

~~~text
principal = usr-42
action = employee_report.export
resource = report-17 in tenant north
context = {
  device: managed, compliant, evidenceFresh,
  session: mfaSatisfied,
  request: trusted time
}

PERMIT only when:
  report export permission for the right tenant/resource is still active
  AND verified MFA/device conditions are satisfied
  AND no other mandatory deny policy applies
~~~

**A device with good posture does not create permissions by itself.** If the user lacks an export grant, the result remains **DENY**. Conversely, when a grant exists yet posture falls short, policies for sensitive operations can block or require access from a qualifying device.

### 1.1. How Posture Differs from Related Concepts

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **User authentication** | Who is the authenticated requester? | Session mapped to usr-42 |
| **Device identity** | Which object is the device or its representative key? | Device ID confirmed by trusted enrollment mechanism |
| **Device management** | Is the device under organizational management scope? | Enrolled in MDM/UEM |
| **Device compliance** | Does configuration/state satisfy the established criteria set? | Encryption on, patch level meets policy |
| **Device attestation** | Is there evidence produced by a trusted mechanism about certain device/key traits? | Proof tied to hardware or supported platform environment |
| **Device posture** | What current status signals are used to evaluate risk and access? | Managed, compliant, healthy, evidence fresh |
| **Authorization** | May the principal perform this action on this resource? | PERMIT/DENY per RBAC + ABAC + context |

**MDM/UEM** (Mobile/Unified Endpoint Management) administers devices and reports state against policies. **EDR** (Endpoint Detection and Response) monitors endpoint security signals. Neither guarantees a device is unhackable; a **compliant** status only affirms the device met **the measurable criteria** at the time of the evidence.

**Attestation** is likewise not a test for every malware variant. It generally verifies specific properties, keys, boot states, or environments supported by the platform. Read each source's exact assurance scope rather than turning **attested=true** into “this device is completely safe.”

## 2. Why Is Device Posture a Useful Authorization Condition?

A legitimate account can still be used on a high-risk device: an unpatched machine, disabled protection, unencrypted disk, rooted/jailbroken device, or one no longer under organizational control.

For example, a user holding **invoice.export** in tenant north logs in on a shared unmanaged computer. Their role has not changed, yet the risk of data being copied or persisted on the endpoint is higher. Policy can:

- Allow reading **public information** without requiring corporate posture.
- Allow certain routine operations from devices with suitable evidence.
- Require a managed device with compliant posture before reading sensitive internal data, downloading files, or exporting reports.
- Block admin privilege grants or policy changes if the device fails a higher threshold.
- Allow restricted access via a controlled intermediary environment if the organization offers one, without assuming it is safe unless backed by a concrete data-protection model.

Policies must balance **security, user experience, and operational accessibility**. For BYOD (Bring Your Own Device), never assume the organization may collect every personal detail on the device; limit collection to necessary attributes and clearly communicate access conditions.

## 3. Commonly Evaluated Device Posture Signals

| Attribute | Meaning | Limitations to Understand |
| --- | --- | --- |
| **managed** | Device is enrolled/managed in an approved platform | Being enrolled does not mean criteria are still met |
| **compliant** | Satisfies the current compliance policy set | Depends on freshness and criteria version |
| **diskEncryptionEnabled** | Evidence of storage encryption as required | Does not protect data while the app is open and unlocked |
| **screenLockConfigured** | Appropriate screen-lock mechanism is configured | Does not prove the device owner is currently holding it |
| **osVersion/patchLevel** | OS and patch level meet baseline | Criteria differ by platform, date, and risk tier |
| **endpointProtectionHealthy** | Endpoint protection/EDR agent reports healthy state | Disconnected or disabled agent can leave data stale |
| **compromiseSignal** | Signs of root/jailbreak/tampering/high risk | Detection is incomplete and has false positives/negatives |
| **deviceCertificateValid** | Device credential issued and unrevoked per used mechanism | Valid cert alone does not prove current compliance |
| **hardwareAttestation** | Platform-supported evidence on keys/state | Unavailable on some platforms; guarantees only what it actually attests |
| **lastEvaluatedAt** | Timestamp of most recent posture check | Old value may not reflect current state |
| **policyVersion** | Compliance rule set used during evaluation | Older version may omit new requirements |
| **trustLevel/riskTier** | Aggregated result from signals | Must know calculation method, source, and missing-data handling |

Not every device needs every signal. Policies should define **which signals are mandatory per action, environment, and device group**, including how to handle unsupported platforms.

### 3.1. Managed and Compliant Are Distinct States

An MDM-enrolled laptop can be **managed=true** yet **compliant=false** because encryption was disabled or patches lag behind.

Conversely, a personal device may have encryption enabled and a current OS yet remain **unmanaged/lacking sufficiently trusted evidence** for the organization to verify compliance. Never equate “device appears up to date” with “verified compliant.”

~~~text
managed == true       does not imply compliant == true
compliant == true     requires knowing verifier source, policyVersion, freshness
deviceId present      does not imply device is enrolled
mfaVerified == true   does not imply deviceHealthy == true
~~~

### 3.2. Posture and Data Permissions Are Two Separate Layers

Document **doc-81** is in project A of tenant north. A user holds the **viewer** role in project B on a compliant device. This user still **may not read doc-81** without a valid grant or sharing mechanism.

Likewise, a **tenant_admin** in north has no admin rights in south merely by logging in from a security-compliant laptop.

Device posture is an **additional condition** layered atop decisions that already require matching principal, action, resource, and tenant.

## 4. Trust Boundary: Do Not Trust Client-Declared Signals

A severe flaw is treating browser-sent headers or payloads as device inspection results.

~~~http
POST /api/reports/report-17/export HTTP/1.1
Authorization: Bearer <access-token>
X-Device-Compliant: true
X-Device-Managed: true
X-Device-Id: corporate-laptop-123
~~~

**The headers above can be modified arbitrarily.** User-Agent, OS name reported by JavaScript, self-reported browser version, or IP address also do not prove a device is managed and compliant.

A trustworthy model requires:

1. **Device identified via trusted enrollment/issuance**, such as device credentials, enrollment, or an integrated posture platform.
2. **Authenticated posture assessment source**, authorized to emit signals for that device and tenant.
3. **Signals with clear integrity, audience, lifetime, and scope**, when transported via signed assertions/tokens.
4. **Signals bound to the accessing device/credential and session** as far as architecture permits. Prevent copying one good device's assertion onto requests from another device.
5. **Information is sufficiently fresh** and unrevoked per action requirements.
6. **PEP/PDP consume authoritative results**, ignoring booleans from public requests.

### 4.1. Evaluation Flow Model

~~~mermaid
sequenceDiagram
    participant U as User + Device
    participant I as Identity / Session service
    participant E as PEP: API
    participant D as PDP
    participant P as PIP: Device posture
    participant R as Resource store

    U->>I: Authenticate user, prove device if required
    I-->>U: Session bound per design
    U->>E: Request action on resource
    E->>E: Authenticate user/session, determine action
    E->>R: Look up resource + true tenant
    R-->>E: Authoritative metadata
    E->>D: principal, action, resource, context
    D->>P: Look up verified posture by device/session binding
    P-->>D: Compliance, freshness, policy version, risk
    D-->>E: PERMIT/DENY/INDETERMINATE + obligations
    E->>E: Block or enforce obligations and operation
    E-->>U: API response per contract
~~~

In another architecture, the PEP or identity provider may fetch posture first and pass a **verified assertion** to the PDP. Clearly specify **who is authorized to issue assertions** and which callers the PDP accepts. Authenticating a service-to-service connection **does not automatically prove** every attribute claimed inside that service's payload is true.

### 4.2. Posture Assertions Must Bind to the Right Subject/Session

Illustrative **internal data format** example, not a universal MDM or JWT standard:

~~~json
{
  "issuer": "trusted-device-posture-service",
  "audience": "authorization-service",
  "deviceId": "dev-812",
  "tenantId": "north",
  "sessionBindingId": "sess-bind-27",
  "posture": {
    "managed": true,
    "compliant": true,
    "diskEncryptionEnabled": true,
    "endpointProtectionHealthy": true,
    "compromised": false
  },
  "evaluatedAt": "2026-11-28T09:58:00Z",
  "expiresAt": "2026-11-28T10:03:00Z",
  "compliancePolicyVersion": "device-policy-v7"
}
~~~

This data is **trustworthy only if retrieved over an authoritative channel or via an assertion whose integrity and issuer are verified**. Raw JSON by itself carries no cryptographic signature or binding.

Checks should cover issuer, audience, signature if using signed assertions, device ID, tenant, expiration, version, and binding to the active credential/session. If anti-replay requires nonces/challenges or proof-of-possession, verify them at the protocol layer; matching a plain string **`sessionBindingId`** does not substitute for cryptographic proof.

## 5. Device Posture in ABAC and RBAC

In RBAC, role bindings determine candidate permissions:

~~~text
Principal: usr-42
Role: finance_exporter
Binding scope: tenant:north
Permission: invoice.export
~~~

ABAC adds conditions:

~~~text
PERMIT invoice.export IF
  principal.active == true
  AND principal holds invoice.export grant in right scope
  AND resource.tenantId == "north" from trusted source
  AND resource.exportFrozen == false
  AND context.mfaSatisfied == true
  AND device.isBoundToCurrentSession == true
  AND device.managed == true
  AND device.compliant == true
  AND device.evidenceFresh == true
~~~

**MFA and device posture address two different questions.** MFA increases confidence in user authentication, yet does not prove the machine is uncompromised. A compliant device likewise does not prove who is using the session or grant export privileges.

Conditions must be combined via **AND**. Mistakenly writing **role_exporter AND MFA OR compliant** can allow someone without a grant simply because compliant is true.

### 5.1. Policies by Action Sensitivity

| Action / Resource | Example Policy | Outcome When Posture Fails |
| --- | --- | --- |
| **article.read** on verified public content | Separate public rule; may not require enrolled device | May proceed if public rule conditions hold |
| **document.read** internal | Membership + object permission + appropriate posture | DENY or redirect to qualifying device |
| **document.download** sensitive | Dedicated download right + managed/compliant/fresh device | DENY |
| **invoice.export** | Grant in right tenant + MFA + high posture + no export hold | DENY |
| **document.delete** | Delete right + legalHold status + policy-compliant posture | DENY if required conditions missing |
| **policy.publish** | Policy-admin right + strong MFA + strict device requirements | DENY, may require approval workflow |
| **public health-check** | Dedicated system/public rule | Independent of user posture if no protected data |

This table is a **design pattern**, not a mandatory standard. In an API storing confidential records, a “read” operation may still need stricter posture than an insensitive “write.”

Never turn **DENY due to missing object permission** into **PERMIT solely because the device is healthy**.

## 6. Missing, Stale, or Invalid Device Posture

In security evaluation, distinguish **failing a check** from **unable to determine**:

| State | Interpretation | Handling for Protected Operations |
| --- | --- | --- |
| Posture passes, evidence verified and fresh | Device condition satisfied | Still requires RBAC/ABAC/resource permissions |
| `compliant=false` from trusted source | Fails condition | DENY per policy |
| Unenrolled device for action requiring managed | Fails managed condition | DENY or guide user through enrollment |
| Unable to query posture due to PIP timeout | State unknown | INDETERMINATE; PEP fails closed |
| Expired assertion or wrong audience | No valid evidence | Reject; never treat as compliant |
| Assertion for device A on request from device B | Binding mismatch, replay risk | Reject and log alert |
| Compliant claim inside request body | Untrusted source | Ignore; never use to grant access |
| Evidence has unacceptable policy version | Evaluated under outdated criteria | Reject or re-evaluate |
| EDR disconnected while cached `compliant` is true | Risk of stale state | Enforce freshness/risk rules; never extend indefinitely |
| Device flagged compromised from trusted source | High-risk signal | DENY protected actions, invoke incident response |

**Unknown is not true.** A common bug is checking **device.isCompromised !== true**, which implicitly permits when the field is undefined. For sensitive actions, it is safer to require a **known good** state with explicit provenance and expiration.

### 6.1. How Fresh Is Fresh Enough?

Posture was evaluated at time **t0**, and the request arrives at **t1**. The span **t1 - t0** must remain within policy limits. Limits can vary by action:

- Some low-risk tasks may tolerate older telemetry.
- Sensitive exports or policy changes may demand fresher signals.
- On **device lost, unenrolled, compromised, or credential revoked** events, the system needs corresponding invalidation/re-check mechanisms.

**Examples of a few minutes' TTL are purely illustrative**, not universal rules. A short TTL still does not guarantee instant revocation if caches do not receive state changes. For very strict requirements, use online checks or version/epoch fencing with explicit consistency commitments.

## 7. Users and Devices Are Not Interchangeable

An organization often handles two identity types:

- **User principal:** the requesting human, authenticated under login policy.
- **Device/workload identity:** the device or service providing the access channel and associated evidence.

These statements **mean different things**:

~~~text
User usr-42 logged in successfully.
Device dev-812 is enrolled under tenant north.
usr-42's session is proven to be using dev-812.
Device dev-812 met compliance policy v7 at time t0.
Usr-42 has permission to export report-17 at time t1.
~~~

A secure system must never infer the last statement from the first four, nor infer successful posture from user authentication.

### 7.1. BYOD, Unmanaged Devices, and Privacy

For personal devices, the organization may lack authority or capability to collect extensive EDR/MDM telemetry. Policies should be transparent about:

1. Which actions require a managed device.
2. What approved alternative access options exist, such as a managed workspace or reading only low-sensitivity data.
3. Which device attributes are collected and how long they are retained.
4. What happens if a device fails compliance or a user declines enrollment.

Never downgrade a policy from **require managed device** to **allow** just because a browser does not support a posture check; that is a privilege change requiring explicit approval.

### 7.2. Device Posture Does Not Apply Verbatim to Every Principal

A backend worker using a **service principal** generally has no user laptop. For such workloads, use **workload identity, image integrity, runtime attestation, or deployment environment policies** instead of end-user device posture. This is a purpose-built condition layer; **never hardcode `deviceCompliant=true` for services**.

If a worker acts on a user's behalf, verify **service actor, effective principal, and delegated scope**; broad technical privileges of a worker must never let it exceed the user's grants.

## 8. Binding Posture to the Right Tenant and Object

Suppose a user holds the **editor** role in project-7 of tenant north, yet targets a document in tenant south. Their corporate laptop is fully compliant.

~~~text
user role: editor @ north/project-7
device posture: managed=true, compliant=true
resource: south/document-99

Decision: DENY
Reason: no valid permission/scope on south's resource
~~~

**Device posture does not prevent BOLA/IDOR** if the PEP/PDP still trusts a URL `tenantId` without verifying the true resource. Posture checks must **combine with**, never replace, object-level checks.

A posture assertion bound to tenant north may be valid evidence for one organization; it does not automatically apply to tenant south if trust/federation rules differ.

### 8.1. Context Reused Across Requests

For list APIs, bulk exports, or multi-document fetches, each resource must be filtered by permissions and the true tenant. Passing device posture once can satisfy a request-level prerequisite, yet **never turns into permission to read every item**.

If a batch contains doc-A from north and doc-B from south, policy must decide between **rejecting the whole batch** or **processing valid items**, never silently exporting doc-B just because the device is managed.

## 9. Posture Changing Mid-Request or Mid-Session

A device may be compliant at login yet later:

- EDR is disabled or detects a threat.
- The device is unenrolled from MDM.
- Compliance policy changes.
- Device credentials are revoked.
- The session/device is marked lost or stolen.
- The resource moves across tenants, changes classification, or user permissions are revoked.

Hence **verifying posture at login** is insufficient for all actions across a long-lived session. Choose re-evaluation points by risk: every sensitive request, every export step, session refresh, security events, or within an approved freshness window.

### 9.1. TOCTOU and Asynchronous Work

For example, an export job is created while the device is compliant. Before the worker runs, the user's permissions are revoked or the device is flagged compromised. If policy mandates state at **execution time**, the worker must re-evaluate permissions and applicable posture conditions.

Not every server-side job should check the “worker's device” as if it were a user browser. Define clearly whether jobs rely on **pre-authorized bounded delegation**, **the initiating session's posture**, or **current runtime permissions**. If data expires or cannot be verified while the operation remains protected, fail closed.

For direct mutations, a Permit at t0 is insufficient if resource/permission state can change before commit. Use transactions, conditional updates, versioning, or synchronization per guarantees; **calling the PDP repeatedly without handling races does not solve TOCTOU**.

## 10. TypeScript Example: Checking Device Posture as an Additional Condition

The example below depicts an **illustrative policy evaluator** for documents inside tenants and projects. It separates **object-level permissions** from **device conditions**:

- Requires an active principal, matching-tenant membership, and a grant covering action/resource.
- An explicit DENY grant beats ALLOW under the chosen **deny-overrides** model.
- Reading **public** documents with a valid grant may skip corporate device posture. Note that “public” here **does not mean anonymous**; true unauthenticated public access requires a dedicated policy.
- Reading internal/restricted documents and download/delete actions require a managed, compliant, encrypted, uncompromised device with unexpired posture.
- Download/delete additionally require healthy EDR and verified MFA.
- Delete is blocked when a legal hold is active.
- When **no grant applies**, the outcome cannot be PERMIT; when **a mandatory data source is unavailable**, the outcome is INDETERMINATE and the PEP blocks.

### 10.1. Attribute and Decision Model

~~~typescript
type Action = "document.read" | "document.download" | "document.delete";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
  version: number;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Grant = {
  principalId: string;
  tenantId: string;
  action: Action;
  scopeType: "project" | "document";
  scopeId: string;
  effect: "ALLOW" | "DENY";
  active: boolean;
  expiresAtMs: number | null;
};

type VerifiedPosture = {
  // Created by authenticated/validated PIP adapter, NOT raw client JSON.
  deviceId: string;
  tenantId: string;
  boundToCurrentSession: boolean;
  managed: boolean;
  compliant: boolean;
  diskEncrypted: boolean;
  edrHealthy: boolean;
  compromised: boolean;
  evaluatedAtMs: number;
  validUntilMs: number;
  compliancePolicyVersion: string;
};

type Context = {
  nowMs: number;
  mfa: Evidence<boolean>;
  device: Evidence<VerifiedPosture | null>;
  requiredDevicePolicyVersion: string;
  maxDeviceEvidenceAgeMs: number;
};

type Input = {
  principal: Principal;
  action: Action;
  resource: Evidence<Resource | null>;
  membership: Evidence<Membership | null>;
  grants: Evidence<readonly Grant[]>;
  context: Context;
};

function grantCovers(
  grant: Grant,
  action: Action,
  resource: Resource,
  principal: Principal,
  nowMs: number
): boolean {
  if (!grant.active) return false;
  if (grant.principalId !== principal.id) return false;
  if (grant.action !== action || grant.tenantId !== resource.tenantId) {
    return false;
  }
  if (grant.expiresAtMs !== null && grant.expiresAtMs <= nowMs) {
    return false;
  }
  return (
    (grant.scopeType === "project" && grant.scopeId === resource.projectId)
    || (grant.scopeType === "document" && grant.scopeId === resource.id)
  );
}

function evaluateAccess(input: Input): Decision {
  const { principal, action, context } = input;
  if (!principal.active) return "DENY";
  if (!Number.isFinite(context.nowMs)) return "INDETERMINATE";

  if (
    input.resource.kind === "unavailable" ||
    input.membership.kind === "unavailable" ||
    input.grants.kind === "unavailable"
  ) {
    return "INDETERMINATE";
  }

  const resource = input.resource.value;
  if (resource === null || resource.deleted) return "DENY";
  if (resource.tenantId !== principal.activeTenantId) return "DENY";

  const membership = input.membership.value;
  if (
    membership === null ||
    !membership.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== resource.tenantId
  ) {
    return "DENY";
  }

  const applicable = input.grants.value.filter(grant =>
    grantCovers(grant, action, resource, principal, context.nowMs)
  );

  if (applicable.some(grant => grant.effect === "DENY")) return "DENY";
  if (!applicable.some(grant => grant.effect === "ALLOW")) {
    return "NOT_APPLICABLE";
  }

  if (action === "document.delete" && resource.legalHold) return "DENY";

  const needsTrustedDevice =
    action !== "document.read" || resource.classification !== "public";

  if (needsTrustedDevice) {
    if (context.device.kind === "unavailable") return "INDETERMINATE";
    const device = context.device.value;

    if (device === null) return "DENY";
    if (
      !device.boundToCurrentSession ||
      !device.managed ||
      !device.compliant ||
      !device.diskEncrypted ||
      device.compromised ||
      device.tenantId !== resource.tenantId ||
      device.compliancePolicyVersion !== context.requiredDevicePolicyVersion
    ) {
      return "DENY";
    }

    const age = context.nowMs - device.evaluatedAtMs;
    if (
      !Number.isFinite(device.evaluatedAtMs) ||
      !Number.isFinite(device.validUntilMs) ||
      !Number.isFinite(context.maxDeviceEvidenceAgeMs) ||
      context.maxDeviceEvidenceAgeMs < 0 ||
      age < 0 ||
      age > context.maxDeviceEvidenceAgeMs ||
      context.nowMs >= device.validUntilMs
    ) {
      return "DENY"; // Posture evidence no longer valid.
    }

    if (action !== "document.read" && !device.edrHealthy) {
      return "DENY";
    }
  }

  const needsMfa =
    action !== "document.read" || resource.classification === "restricted";

  if (needsMfa) {
    if (context.mfa.kind === "unavailable") return "INDETERMINATE";
    if (!context.mfa.value) return "DENY";
  }

  return "PERMIT";
}
~~~

This function is an educational example: **`Evidence.known`** and **`VerifiedPosture`** are trustworthy only when **the adapter has authenticated the PIP/assertion source, checked bindings, and validated the runtime schema**. TypeScript cannot verify signatures, attestation, MDM enrollment, or device certificates. Those steps are mandatory in real integration paths.

**Policy version** in the code checks via string equality against configured requirements. In production, the system needs a reliable process to distribute **`requiredDevicePolicyVersion`** and manage policy updates, rollbacks, grace periods, or transition states under approved rules.

The **`device.tenantId = resource.tenantId`** rule is a choice of this illustrative model. In federated multi-tenant systems, a device may be verified by another managing tenant; accepting it requires an **explicit, approved trust mapping**, never casually skipping tenant checks.

### 10.2. Outcomes from Specific Scenarios

| Condition | Illustrative Result |
| --- | --- |
| `document.read` grant on public document, active user in right tenant | May PERMIT, no MDM needed per sample policy |
| Same user reads internal with managed/compliant/fresh device | May PERMIT if all other conditions hold |
| Reads internal yet device is unmanaged | DENY |
| Reads restricted with good device yet without MFA | DENY |
| Downloads with compliant device yet unhealthy EDR | DENY |
| Deletes document under `legalHold` | DENY despite healthy device |
| Device assertion bound to another session | DENY |
| Expired posture | DENY |
| PIP timeout when posture is needed | INDETERMINATE, PEP blocks |
| Missing grant for resource | NOT_APPLICABLE, PEP blocks |
| Resource in tenant south, grant in north | DENY |
| Explicit DENY grant matching action/resource | DENY |
| Client sends header `X-Device-Compliant=true` | Does not alter trusted posture data |

### 10.3. Enforcing Decisions at the PEP

~~~typescript
type EnforcementOutcome = {
  allowed: boolean;
  reason: "authorized" | "not_authorized";
};

function enforce(decision: Decision): EnforcementOutcome {
  if (decision === "PERMIT") {
    return { allowed: true, reason: "authorized" };
  }
  return { allowed: false, reason: "not_authorized" };
}
~~~

Only with a **valid PERMIT bound to the right request** may the PEP execute the action. The PEP must also enforce mandatory **obligations**, such as redaction/watermarking or download limits, if returned by the policy.

**Never write logic like “if decision is not DENY, allow.”** That converts NOT_APPLICABLE and INDETERMINATE into access permissions.

## 11. Designing Posture Policies by Risk and Sensitivity

A good design process never starts with a global **require compliant device** checkbox for all resources; it starts from the **threat model, assets, and actions**.

### Step 1 — Classify Actions and Data

Identify actions: public read, internal read, download, export, write, delete, policy change, and grant management. The same resource may require different conditions between **read** and **export**.

### Step 2 — Designate Authoritative Posture Sources

Each attribute needs an owning system and assurance level:

| Attribute | Possible Sources | What to Verify |
| --- | --- | --- |
| Device enrollment | MDM/UEM or device identity directory | Enrolled, unrevoked, right tenant/scope |
| Compliance result | MDM/UEM compliance engine | Policy set, version, and evaluation timestamp |
| EDR health | Endpoint protection/EDR service | Agent, timestamp, state, and definition of healthy |
| Device credential | PKI/workload/device identity | Chain, audience, revocation, and binding |
| Hardware evidence | Authoritative attestation verifier | Nonce/challenge, platform support, attestation scope |
| Session MFA | Identity/session service | Lifetime and assurance level, never from headers |
| Resource sensitivity | Database/PIP | Classification, tenant, owner, legal hold |

Without a valid source for a mandatory condition, policy **cannot produce a trustworthy PERMIT**; build a trusted source, design an alternative access path, or deny that action.

### Step 3 — Clearly Define Policy Outcomes

Example rule:

~~~yaml
# Illustrative configuration, not official syntax for a specific engine.
id: allow-internal-document-download-v2
target:
  action: document.download
  resourceType: document
effect: PERMIT
condition:
  all:
    - hasGrantInResourceScope: true
    - sameVerifiedTenant: true
    - principalActive: true
    - sessionMfaSatisfied: true
    - deviceBoundToSession: true
    - deviceManaged: true
    - deviceCompliant: true
    - deviceDiskEncrypted: true
    - deviceEdrHealthy: true
    - deviceNotFlaggedCompromised: true
    - deviceEvidenceFresh: true
    - acceptedDevicePolicyVersion: true
obligations:
  - securityAudit: required
~~~

The policy can PERMIT only when **all mandatory conditions** have trusted evidence. Non-posture conditions like **right object, right tenant, valid grant, and active principal** must never be skipped just because device checks ran.

### Step 4 — Define Failure Behavior

The system may:

- Deny sensitive actions (appropriate 403/404).
- Notify that the device falls short and offer remediation instructions **without leaking metadata of resources the user cannot view**.
- Allow an independently designed restricted access workflow, such as viewing only public projections or inside a managed workspace.
- Return an appropriate temporary error when the posture source is unavailable, while still **never executing the action**.

**Step-up MFA addresses only authentication factors; it does not fix EDR or disk encryption.** Never turn a missing device-compliance condition into MFA as a “shortcut” unless that is an explicit alternative policy vetted by risk assessment.

### Step 5 — Review and Publish Policy

The PAP must manage policy update permissions, versioning, approvers, testing, and rollbacks. Monitor impacts on BYOD users, service principals, supported OSes, false-positive incidents, and support ticket volume—yet never silently drop sensitive-data protections for operational convenience.

## 12. Tokens, Caching, and Revocation of Device Posture

An identity provider may issue tokens carrying claims like **`deviceCompliant=true`**. A validly signed claim does not prove the device **still** remains compliant hours later, nor that the token is being used from that exact device without binding mechanisms.

| Mechanism | Value | Limits |
| --- | --- | --- |
| Posture claims in token | Reduces posture-service calls | Can go stale until token expires; must check issuer/audience/time |
| Online posture lookup | Yields fresher signals | Depends on network, latency, and PIP availability |
| PDP decision cache | Cuts load and latency | Stale PERMIT can outlive device revocation |
| Device/session version epoch | Helps detect state transitions | Must propagate version to all PEPs/PDPs within SLA |
| Event invalidation | Reacts to lost/unenrolled/compromised | Requires retry/reconciliation when events are delayed or dropped |
| Credential revocation | Blocks identity proof of revoked device | Does not automatically revoke user grants everywhere |

### 12.1. Cache Keys Must Include Context Affecting Permissions

~~~text
UNSAFE:
  cache[documentId] = PERMIT

MUST BIND:
  cache[principalId, action, resourceId, tenantId,
        resourceVersion, policyVersion, deviceId,
        devicePostureVersion, authnLevel, sessionBinding,
        authorizationEpoch] = decision
~~~

These are **field groups to consider**, not a single universal cache-key layout. If posture or MFA does not affect an action, they may be omitted from its key; conversely, omitting any condition that affects policy causes unsafe decision reuse.

**Right cache keys alone are not enough**: when a device is flagged compromised, you need invalidation/TTL or online checks commensurate with risk. For export/delete/grant management, consider checking fresh state right before execution.

### 12.2. Responding When a Device Is Lost or Becomes Non-Compliant

A common scenario:

1. Device dev-812 is certified compliant at 09:58.
2. At 10:00 the device is reported **lost** or its credential is revoked.
3. A PEP still holds a cached PERMIT decision.
4. At 10:01 a sensitive download request arrives.

If security requirements mandate immediate blocking after revocation, the system needs a mechanism **preventing use of stale cached PERMITs**. If only TTL and propagation delay exist, you must determine and disclose the **residual risk window**, never claiming instant revocation.

## 13. Auditing, Detection, and Privacy

A security audit for posture decisions should answer:

- Who is the principal; are there distinct service actor and effective user?
- Which action and true resource/tenant were requested?
- From **which source** and under which policy version was posture verified?
- Which condition failed: `untrusted_device`, `stale_posture`, `missing_mfa`, `device_unhealthy`, `grant_missing`, or `cross_tenant`?
- What did the PDP decide and how did the PEP enforce it?
- Was the decision applied to the right session/resource and action?

Example:

~~~json
{
  "requestId": "req-628",
  "actorPrincipalId": "usr-42",
  "action": "document.download",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "deviceReference": "pseudonymous-dev-812",
  "devicePostureSource": "trusted-device-posture-service",
  "devicePolicyVersion": "device-policy-v7",
  "deviceEvidenceAgeSeconds": 75,
  "policyVersion": "authz-policy-v19",
  "authorizationDecision": "DENY",
  "reason": "device_edr_unhealthy",
  "enforcementOutcome": "blocked"
}
~~~

**Use appropriate reference/pseudonymous IDs**; do not log serial numbers, unnecessary hardware identifiers, fine-grained locations, raw EDR telemetry, browsing histories, or document contents just to prove one condition passed. Logs must enforce reader access controls and retention aligned with legal and business needs, isolated by tenant where appropriate.

### 13.1. Alert-Worthy Signals

| Signal | What to Investigate |
| --- | --- |
| Surge in downloads blocked for lost compliance | Rollout issue, compromised fleet, or false positives |
| One session rapidly switching between multiple `deviceId`s | Shared token/cookie, binding bug, or proxy environment |
| Posture assertions with wrong audience/issuer | Misconfiguration or spoofing attempt |
| Rising posture PIP timeout rate | Dependency outage or overload attempt |
| Sensitive access still committed after posture DENY | PEP bypass or broken audit; high priority |
| New admin/role grants followed by large exports from unmanaged devices | Policy misconfiguration or anomalous activity |
| Revoked devices still yielding PERMITs | Cache/token/revocation events failing to take effect |

Alerts **do not automatically prove an attack**; correlate by principal, action, resource, tenant, traceId, policy version, and execution outcome. Avoid turning raw posture failure counts into snap judgments about users.

## 14. Device Posture Testing Matrix

Prepare tenants **north/south**, user **usr-42** with internal read permission in north and none in south; a managed/compliant device, an unmanaged device, a revoked device, and a mock posture service capable of faults.

| Test | Expected Result |
| --- | --- |
| Authorized user, internal document, valid fresh posture | May PERMIT if other conditions hold |
| User lacks grant yet device is compliant | No PERMIT |
| User has grant in north, resource belongs to south | DENY |
| Client alters `X-Device-Compliant` to true | No privilege escalation |
| Device managed yet `compliant=false` | DENY for actions requiring compliant |
| Device compliant yet `diskEncryptionEnabled=false` | DENY if encryption is mandatory |
| Device compliant yet EDR unhealthy for download | DENY |
| Posture bound to device A, request from device B | DENY, audit binding mismatch |
| Posture assertion has wrong issuer/audience or fails signature verification | Do not use as ALLOW evidence |
| Expired assertion | DENY/fail closed |
| Posture evaluated unreasonably in the future | Reject inconsistent evidence |
| PIP returns compromised device | DENY |
| PIP timeout | INDETERMINATE and PEP blocks |
| Device lacks hardware attestation capability | Per risk/platform policy; never fabricate `attested=true` |
| User has MFA yet device fails compliance | Not permitted merely by MFA |
| User uses healthy device yet lacks MFA for restricted document | DENY |
| Unenrolled BYOD tries sensitive download | DENY per managed-device policy |
| Public read policy defined separately | Permit only within verified public scope |
| Device unenrolled while session remains valid | Re-evaluate/invalidate per revocation contract; never trust stale permit past SLA |
| Role/grant revoked while posture stays healthy | No PERMIT merely from healthy device |
| Resource moves across tenants after PDP check | Do not execute against stale tenant/resource version |
| Batch containing documents from two tenants | Block unauthorized portion per published atomic/partial policy |
| Worker has broad service principal acting for user | Never exceed delegated scope; dedicated workload policy |
| Audit query from tenant north reading south logs | Server DENY unless authorized |
| PDP returns PERMIT yet obligation fails to execute | PEP disallows outside mandatory conditions |

Tests must exercise **the real API/PEP and data paths**. Hiding a download button in the UI does not prove access is blocked. Test download URLs, GraphQL, batches, background jobs, webhooks, and file storage if the product exposes those paths.

## 15. Scenario Exercise: Compliant Laptop, Invalid Permission

**Context:** A SaaS platform has tenants **atlas** and **nova**.

- Minh holds the **finance_exporter** role in atlas, and only **viewer** in nova.
- Laptop **dev-12** belongs to atlas MDM, compliance policy v7, encryption enabled, EDR healthy.
- Personal device **dev-77** is unmanaged, though the user has MFA.
- Report **report-A** belongs to atlas, internal; **report-B** belongs to nova, restricted.
- Report export requires grant in right tenant/object, MFA, managed/compliant/fresh device, and healthy EDR.
- At 10:00, posture detects dev-12 was unenrolled. An API gateway still has a cached PERMIT from 09:58.
- The user sends an export request for report-B while setting header `tenantId=atlas`.
- A report-A export job was already queued before posture changed.

**Questions:**

1. Can Minh export report-A from dev-12 prior to unenrollment if he has MFA and proper grants?
2. Can Minh export report-B from dev-12 solely because the device is compliant?
3. If `X-Tenant-Id: atlas` is sent to export report-B, what must be verified?
4. Can Minh export report-A using dev-77 simply because he completed MFA?
5. With dev-12 unenrolled, why is the cached PERMIT from 09:58 risky?
6. Can an `X-Device-Compliant: true` header replace the posture service?
7. If the posture service times out, should the PEP return PERMIT or block?
8. Should the report-A export job use enqueue-time posture or execution-time posture?
9. Which fields must audit record to prove the exact denial cause?
10. If a new policy requires attestation that one platform does not yet support, how should the organization resolve it?

**Suggested answers:**

1. **May PERMIT** if object/tenant permissions, MFA, posture, and all other conditions hold at the policy-required time.
2. **No.** Device posture does not grant export rights in tenant nova. Minh's viewer role does not become `finance_exporter`.
3. Must load report-B's true tenant, nova, from an authoritative source, ignoring self-declared headers.
4. **No** under policies mandating managed/compliant. MFA does not substitute for device evidence.
5. Stale decisions can outlive revocation; invalidation/versioning, online checks, or latency-bounded TTLs are required. Never claim instant revocation if gateways still accept stale entries.
6. **No.** Public headers are client-modifiable; evidence must come from a trusted posture service/assertion with valid binding and lifetime.
7. **Fail closed** when mandatory state is missing. May return 503 to indicate an outage without executing the export.
8. Depends on policy: if runtime state is required, the worker re-evaluates; if pre-agreed delegated authorization applies, explicitly specify scope, expiry, and revocation. Never reuse PERMIT indefinitely.
9. Record principal/actor, action, true resource/tenant, device reference, issuer/source, posture version/age, policy version, requestId, reason, decision, and enforcement outcome; do not log secrets.
10. Choose restricted access or supported devices/platforms via an approved risk process; never fake `attested=true` to bypass policy.

## 16. Device Posture Implementation Checklist

- [ ] Clearly define which actions/resources genuinely require device posture conditions.
- [ ] Distinguish user identity, device identity, MDM enrollment, compliance, and attestation.
- [ ] Compliant device **never replaces** RBAC/ABAC/object-level grants and tenant scope.
- [ ] Posture attributes have valid source, issuer/audience, binding, version, and expiration.
- [ ] Never trust headers, User-Agent, or client bodies to confirm managed/compliant.
- [ ] Missing/unavailable/expired or misbound attributes never turn into true.
- [ ] Verify tenant and true resource metadata from server/PIP.
- [ ] Require/interpret MFA, EDR, encryption, and patch level strictly within policy-supported bounds.
- [ ] PEP enforces decisions and obligations server-side across all access paths.
- [ ] Caches/tokens/sessions are bound to context and defined revocation/freshness mechanisms.
- [ ] BYOD and workload/service principals have tailored condition models without default bypasses.
- [ ] Asynchronous jobs and mutations explicitly handle permissions at execution time.
- [ ] Minimal auditing, privacy protection, and metrics detecting stale posture/bypass.
- [ ] Run negative tests: wrong tenant, missing grant, spoofed posture, PIP timeout, revoked device.
- [ ] Maintain remediation workflows when posture fails and operational procedures for dependency outages.

## Key Takeaways

**Device posture is a context attribute supplementing authorization decisions, not a permission or proof of an uncompromised device.** A valid decision must verify **principal, action, resource, tenant, grant/scope, and context**; device management, compliance, and health information require **trusted provenance, session/device binding, policy alignment, freshness, and revocability**. A compliant device grants no rights over out-of-scope resources; non-compliant devices or unverifiable state must be handled via **deny by default/fail closed** for protected actions. Server-side protection, re-checking on state changes, auditing, and testing BOLA/IDOR, caches/tokens, and jobs are indispensable steps in **context-aware access**.
