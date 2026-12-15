# Risk Score in Context-Aware Access

Lan is an editor in tenant A and regularly reads documents from a registered device. One day, a large data export request arrives from Lan's login session on a never-before-seen device, following multiple failed authentication attempts. Lan **still holds the `editor` role**, yet the access context now is completely different. Should the system allow the data export solely based on role?

**Risk score** is a way of aggregating *risk signals* at request-processing time into a numeric score or classification tier to support **context-aware authorization**. The score helps policy adapt behavior: continue normal permission checks, require stronger authentication (*step-up authentication*), restrict scope, or deny high-risk operations. It **does not replace** authentication, RBAC, ABAC, object/tenant permissions, or the final decision of the Policy Decision Point (PDP).

This lesson belongs to the **Context-aware access** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The goal is to integrate risk score properly into the **subject – action – resource – context** model: using trustworthy signals, selecting thresholds by action and resource type, enforcing on the server, governing policies, auditing, and testing access vulnerabilities when risk signals are spoofed, delayed, or absent.

## 1. Learning Objectives

After this lesson, you can:

- Explain **risk signal**, **risk score**, **risk band**, **confidence**, **step-up**, and context-aware authorization decisions.
- Distinguish **session/device trustworthiness**, **operation risk**, and **business permissions** granted via roles, ACLs, or policies.
- Design a bounded illustrative scoring function with data provenance, versioning, and handling for missing signals.
- Set thresholds based on **action, resource classification, and consequence** of the operation, rather than using one fixed threshold across every API.
- Build the flow **PEP → PDP / risk engine → step-up requirement or DENY → re-evaluation** without self-granting permissions.
- Identify which signals can be trusted; handle proxies, IPs, device attestation, tokens/sessions, time, telemetry, and spoofing risks.
- Defend against race conditions, mis-scoped caches, stale scores, challenge replay, BOLA/IDOR, and cross-tenant access.
- Design auditing, metrics, fault-injection testing, and risk calibration workflows to reduce false grants and false denials.

## 2. What Question Does a Risk Score Answer?

RBAC primarily answers: **which permission group is the principal assigned?** ABAC can add conditions such as tenant, owner, classification, and state. A risk score adds another assessment: **to what degree does the current context exhibit anomalous signals of concern?**

For example, the same user requests `document:read` on the same document:

| Context | Typical Signals | Possible Policy Behavior |
| --- | --- | --- |
| Familiar session, verified device, no alerts | Low risk | Continue normal permission/ACL checks |
| New device and login just had multiple failures | Elevated risk | May require step-up before returning sensitive data |
| Session detected as stolen or token revoked | Very high risk / blocking signal | Block; do not open access even with MFA |
| Unable to fetch mandatory session data due to risk service timeout | Cannot evaluate reliably | Fail closed for operations requiring risk checks |

**The score is not a `PERMIT` decision.** A request with a score of 0 must still be denied if the actor lacks `document:read`, does not belong to the tenant, or lacks object-level permission. Conversely, an `admin` role does not nullify risk signals indicating a compromised session.

### A Precise Definition

A risk score can be represented as:

```text
RiskAssessment = {
  score: 0..100,
  band: LOW | MEDIUM | HIGH,
  evaluatedAt,
  modelVersion,
  signalVersions,
  confidence,
  reasons
}
```

In this lesson, **0 means few risk indicators and 100 means many risk indicators**. This is an **illustrative convention**, not a universal standard: some systems invert the scale or use categorical tiers instead of numbers. A score of 70 **does not mean the probability of attack is 70%** unless the model has been empirically calibrated and verified for a specific probabilistic interpretation.

## 3. Where Does Risk Score Sit in Authorization?

In an RBAC/ABAC system, risk score is **a context attribute input to the policy**, not a new role-granting engine.

```text
Authorize(
  subject  = tenant principal + assigned roles + grants,
  action   = "document:export",
  resource = document / project / classification,
  context  = risk assessment + authentication strength + request metadata
)
```

One way to organize responsibilities:

| Component | Responsibility |
| --- | --- |
| **Authentication** | Verifies user or workload identity; identifies achieved authentication strength |
| **PEP** | Collects trusted request data, invokes required components, and **does not execute** without a valid Permit |
| **Risk engine / risk service** | Normalizes signals and produces score/band with timestamp, provenance, and version |
| **PIP** | Supplies context, subject, or resource attributes needed for policy |
| **PDP** | Combines role, object, tenant, risk score, auth strength, and policy to decide |
| **PAP** | Administers thresholds, step-up rules, signal sources, versions, and change approvals |
| **Session / challenge service** | Executes and verifies additional authentication when required by policy |

The risk service can be implemented as a PIP or a dedicated calculation component; there is no requirement that every system use this exact service name.

### Policy Decisions Can Have More Than Two Choices

At the business layer, outcomes can be modeled as **Permit / Deny / StepUpRequired / Error**. However, a concrete PDP protocol might return only a Boolean decision accompanied by context/obligations depending on its capabilities; **never assume every PDP has a `STEP_UP` enum**. In such integrations, the PEP needs a clear contract to know when to issue a challenge and **must never treat an incomplete response as Permit**.

## 4. Risk Signals: What Forms the Score?

A *risk signal* is an observation that helps assess the likelihood a request is abusive. No single signal definitively proves a user is an attacker.

| Signal | Appropriate Source | Caution Required |
| --- | --- | --- |
| **Recent failed authentications** | Identity Provider / authentication service | Count within a time window; prevent attackers from locking out victims via intentional errors |
| **Login from unverified device** | Device management / attestation | Users may legitimately switch phones; a “known device” cookie is not strong proof |
| **Unusual network change** | Edge/gateway or risk telemetry | NAT, VPN, cellular networks, and legitimate travel can make the signal noisy |
| **IP reputation** | Managed threat intelligence service | Can be stale or false-positive; shared IP is not identity |
| **Anomalous API call rate** | Server-side request telemetry | Legitimate batches can be large; normalize by action and tenant |
| **Signs of token reuse/replay** | Session/credential protection | Certain strong signals must block independently, not merely add points |
| **Session authentication strength** | Authentication server / IdP | Do not trust unverified or stale authentication strength claims |
| **Bulk data export behavior** | API/service telemetry | Volume, field classification, and export destination must align with policy |
| **Workload/device reputation** | Endpoint security / attestation | Do not apply end-user device assumptions to service principals |
| **Unusual time and location** | Normalized context data | IP-based location is approximate; avoid treating “impossible travel” as absolute proof |

**Client input is not a trusted signal merely because it has a plausible name.** `req.body.deviceTrusted=true` or a client-sent `X-Risk-Score: 0` header must never be used to bypass permission checks.

### Varying Signal Strengths

Distinguish between:

- **Signals indicating prohibited behavior**, such as a revoked session: block directly by policy, **never let other signals add/subtract to lower the risk level**.
- **Noisy anomaly signals**, such as a new device or unfamiliar IP: can be used for scoring, step-up, or monitoring.
- **Missing/unverifiable signals:** must never automatically be interpreted as “no risk.”

A good score typically combines **hard-block rules** with scoring rather than trying to express every security condition as a single sum.

## 5. Designing an Illustrative Scoring Scale

Suppose we build a 0–100 score where higher means more caution is needed.

| Verified Signal | Illustrative Added Points |
| --- | ---: |
| Unverified device | +25 |
| Multiple failed authentications in recent window | +20 |
| Network with reliable threat indicator | +30 |
| Access behavior exceeding baseline for this action type | +25 |
| Session showing confirmed token replay | **BLOCK**, not merely added points |

A basic formula:

```text
If a trusted hard-block signal exists:
    assessment = BLOCK
If a mandatory signal is missing:
    assessment = UNKNOWN
Otherwise:
    score = min(100, sum of weights of verified signals)
```

For instance, an unverified device (+25) and multiple failures (+20) yield **score = 45**. Adding a network threat indicator (+30) gives **score = 75**. These weights are strictly **educational**; do not copy them into production without empirical validation, bias testing, and calibration against risk appetite.

### Why Simple Summation Is Insufficient for Production

Some signals are **correlated**: an unfamiliar IP, unfamiliar location, and new device may appear together when a user travels for work. Independent addition can triple-count a single change. Conversely, a very strong signal like a revoked session must never be “offset” by several positive signals.

The model must consider:

1. **Reliability and provenance** of each signal.
2. **Observation windows** and data freshness.
3. **Correlation and overlap** among features.
4. **Thresholds per action/resource** and cost of false denials.
5. **Stability, explainability, and calibration** of outputs.
6. **Data drift** after deployment.

An explainable heuristic can outperform complex models when data is sparse; ML can be used at large scale yet still requires governance, anti-abuse measures, and testing.

## 6. Risk Score Tiers and Action-Based Thresholds

Do not use rules like “score under 50 permits all actions.” Thresholds must account for the **sensitivity and consequence** of the action, resource, subject, and policy.

| Illustrative Action/Resource | Low Score: Continue Permission Checks | Medium Score: Step-Up if Eligible | High Score: Deny |
| --- | --- | --- | --- |
| `document:read` internal document | 0–39 | 40–69 | 70–100 |
| `document:export` sensitive data | 0–19 | 20–49 | 50–100 |
| `role:assign_privileged` | 0–9 | 10–29, plus approval if policy requires | 30–100 |

These are **hypothetical thresholds for practicing reasoning**, not security parameters to deploy directly. In another application, tiers may differ, and in some cases **high risk must block regardless of MFA**.

### Base Permissions Always Come First

For `document:export`:

```text
BaseAuthorization =
  ActorAuthenticated
  AND TenantPrincipalActive
  AND HasActionPermission("document:export")
  AND ResourceScopeAllowed
  AND ClassificationAndFieldPolicyAllowed
  AND NoApplicableDenyRule

FinalAuthorization =
  BaseAuthorization
  AND RiskPolicySatisfied
  AND RequiredObligationsSatisfied
```

If `BaseAuthorization=false`, no amount of MFA “upgrades” a viewer into an exporter. If `BaseAuthorization=true` yet risk policy requires step-up, the PEP **must not export** until a valid challenge completes, the request is re-evaluated, and all conditions still hold.

### Risk Score Is Supporting Info, Not the Entire Context

A risk score can be accompanied by:

- `confidence` or data quality status.
- `assessment_age` / `evaluated_at`.
- `model_version` and `policy_version`.
- Filtered list of internal reason codes.
- `authentication_strength` and timestamp of authentication factor proof.
- `hard_block` flag if a signal suffices to block independently.

Policies should know whether a score is still fresh rather than merely comparing an integer.

## 7. Request Flow with Risk Score

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication: valid actor/session"]
    B --> C["Resolve principal by tenant + action + resource"]
    C --> D["PEP checks base permissions RBAC/ABAC/ACL"]
    D --> E{"Has base permission?"}
    E -- "No" --> DENY["Deny; do not disclose resource"]
    E -- "Yes" --> F["Fetch signals and evaluate trusted risk score"]
    F --> G{"Assessment valid, fresh, no hard-block?"}
    G -- "No" --> STOP["Deny or fail closed per reason"]
    G -- "Yes" --> H{"What does contextual policy require?"}
    H -- "DENY" --> DENY
    H -- "STEP_UP" --> M["Create challenge with scope, TTL, nonce"]
    M --> N{"Challenge valid and request re-evaluated?"}
    N -- "No" --> STOP
    N -- "Yes" --> P["PEP verifies Permit, obligations, and current data"]
    H -- "PERMIT" --> P
    P --> Q{"Tenant/object/state/permission still valid?"}
    Q -- "No" --> DENY
    Q -- "Yes" --> R["Execute conditionally; audit"]
```

Some PDPs let the risk engine provide attributes prior to holistic PDP evaluation rather than performing two separate permission checks. The diagram separates **base authorization** and **risk gate** for clarity; the final decision must still obey a consistent contract with a deny-by-default principle.

### Why Check Base Permissions Before Issuing a Challenge?

If a user lacks permission to read a tenant B document, responding “please complete MFA to continue” can leak that the document exists and give the impression MFA can bypass ACLs. For sensitive resources, checking permissions and limiting metadata exposure **before sending a challenge** prevents the risk engine from becoming an object-existence oracle.

## 8. Step-Up Authentication: Preparation Behavior, Not Permit

*Step-up authentication* requires the user to prove an additional factor or stronger authentication method before executing a sensitive action.

Example:

1. Lan has `document:export` in tenant A on project A1.
2. The export request's risk score is 35; the export policy places this level in the step-up tier.
3. The PEP **does not create an export job**, instead issuing a challenge bound to actor, tenant, action, resource scope, and request intent.
4. The user completes phishing-resistant MFA per policy.
5. The server verifies the challenge, expiration, nonce, actor binding, and scope.
6. The PEP/PDP **re-evaluates** base permissions, resource state, policy, risk signals, and new authentication strength.
7. Only upon a valid Permit does the server create a correspondingly scoped job.

### What MFA Cannot Fix

MFA cannot:

- Grant export permission if roles/ACLs forbid it.
- Turn a tenant A principal into a tenant B member.
- Bypass a legal hold or resource state.
- Heal a confirmed stolen token or revoked session.
- Guarantee the device/network remains trustworthy after the challenge.

**Step-up raises the authentication assurance of the session; it does not replace authorization.** For certain severe signals, policy may block even if the user completes MFA.

### Binding Challenges Against Replay

A challenge should be bound at minimum to:

```text
challenge = {
  actorId,
  tenantId,
  action,
  resourceOrScope,
  requestIntentHash,
  issuedAt,
  expiresAt,
  nonce,
  requiredAuthnStrength,
  challengeStatus
}
```

Whenever possible, challenges are **single-use** and verified server-side. Never allow a challenge issued for `document:read` to be used for `role:assign`; never allow swapping `tenantId` or `resourceId` after challenge verification.

## 9. Signal Sources and Trust Boundaries

A risk score carries security meaning only when input signals come from authoritative sources or are verified strongly enough.

### IPs and Reverse Proxies

Client-sent `X-Forwarded-For` can be spoofed. The server should use only values supplied by a **trusted reverse proxy/gateway** after the proxy has stripped or normalized external headers, using a trusted proxy list and clear parsing rules. Even with a valid IP, it **does not prove user identity**.

Never write a policy:

```text
allow if X-Forwarded-For == "office-ip"
```

because senders can spoof the header or many people share one IP. A network address is only one signal, while identity/session/action/object still require verification.

### Devices and Recognition Cookies

A cookie claiming “device known” can be copied, cleared, or forged by an untrusted script. If the device is an important condition, consider device-bound credentials, attestation, enrollment, or strong verification per infrastructure capabilities. Never treat an absent cookie as proof of user fraud; it may simply be a legitimate new device.

### Client-Side Signals

Information like browser fingerprints, user-agents, timezones, or device specs can be spoofed; they also raise privacy issues. They can supplement risk analysis, yet **must never be used alone to override access policies**. Avoid invasive fingerprinting when unnecessary.

### Telemetry by Actor/Action/Tenant

Request rates, download volumes, and error histories should be measured **on the server**. Do not compare a legitimate 10,000-record export transaction against a 1-object read request without normalizing by action type. Large and small tenants also have different baselines; this must be accounted for during calibration.

## 10. Illustrative Scoring in TypeScript

The example below uses **server-normalized signals**. It demonstrates handling hard blocks and missing signals; this is not a calibrated scoring model for production.

```ts
type VerifiedRiskSignals = {
  source: "trusted-risk-pip";
  sessionRevoked: boolean;
  confirmedTokenReplay: boolean;
  deviceUnverified: boolean;
  recentFailedAuthBurst: boolean;
  threatNetworkIndicator: boolean;
  anomalousActionVolume: boolean;
  observedAtMs: number;
  signalVersion: string;
};

type RiskAssessment =
  | { kind: "BLOCK"; reason: string; modelVersion: string }
  | { kind: "UNKNOWN"; reason: string; modelVersion: string }
  | {
      kind: "SCORED";
      score: number;
      evaluatedAtMs: number;
      signalVersion: string;
      modelVersion: string;
      reasons: readonly string[];
    };

function calculateRisk(
  signals: VerifiedRiskSignals | null,
  nowMs: number
): RiskAssessment {
  const modelVersion = "risk-demo-v1";
  if (!signals || signals.source !== "trusted-risk-pip") {
    return { kind: "UNKNOWN", reason: "NO_TRUSTED_SIGNALS", modelVersion };
  }
  if (!Number.isFinite(signals.observedAtMs) ||
      signals.observedAtMs > nowMs + 1000 ||
      nowMs - signals.observedAtMs > 30_000) {
    return { kind: "UNKNOWN", reason: "STALE_SIGNAL_SET", modelVersion };
  }
  // Never use score to offset signals that must block.
  if (signals.sessionRevoked || signals.confirmedTokenReplay) {
    return { kind: "BLOCK", reason: "SESSION_COMPROMISE", modelVersion };
  }

  const weights = [
    [signals.deviceUnverified, 25, "DEVICE_UNVERIFIED"],
    [signals.recentFailedAuthBurst, 20, "FAILED_AUTH_BURST"],
    [signals.threatNetworkIndicator, 30, "NETWORK_THREAT"],
    [signals.anomalousActionVolume, 25, "ACTION_VOLUME"]
  ] as const;

  let score = 0;
  const reasons: string[] = [];
  for (const [active, weight, reason] of weights) {
    // Runtime input still needs validation before reaching this function.
    if (active) {
      score += weight;
      reasons.push(reason);
    }
  }
  return {
    kind: "SCORED",
    score: Math.min(100, score),
    evaluatedAtMs: nowMs,
    signalVersion: signals.signalVersion,
    modelVersion,
    reasons
  };
}
```

**Limitations of the example:**

- TypeScript types **do not validate runtime data**. The PIP adapter must validate schema, boolean types, timestamps, issuer/service identity, tenant/session binding, and freshness. Never accept `source` solely because self-reported JSON contains the string `trusted-risk-pip`.
- The 30-second threshold, weights, and hard-block signals are **hypothetical inputs** that must be redesigned around real data and policies.
- This score is a **heuristic** without calibration or statistical proof; it only illustrates safe control flow.
- If a mandatory signal is missing, the adapter must return `UNKNOWN` rather than defaulting it to `false` to lower the score.
- Risk computation may reside in a separate service; the PEP must never let clients supply output scores to decide permissions.

## 11. Integrating Risk Score with ABAC and RBAC

Example policy approving read access:

```text
PERMIT document:read when:
  principal.active == true
  principal.tenant_id == resource.tenant_id
  principal has permission document:read
  principal is allowed to read resource per owner/ACL/visibility
  subject.clearance >= resource.classification
  session has no revocation/hard-block
  risk.score is a valid number and is still fresh
  and:
     risk.score < 40
     OR
     40 <= risk.score < 70
       and valid step-up MFA, bound to action/resource

If risk.score >= 70: DENY.
If mandatory signal is missing: do not Permit.
```

### Illustrative Rego (OPA)

This Rego v1 example assumes `input` is built by a trusted PEP/PIP, **never taking raw JSON from the client**:

```rego
package documents.context_access

import rego.v1

default allow := false

base_allowed if {
  input.subject.active == true
  input.subject.tenant_id == input.resource.tenant_id
  input.action == "document:read"
  some i
  input.subject.permissions[i] == "document:read"
  input.resource.owner_principal_id == input.subject.principal_id
}

risk_valid if {
  input.context.risk.kind == "SCORED"
  input.context.risk.fresh == true
  is_number(input.context.risk.score)
  input.context.risk.score >= 0
  input.context.risk.score <= 100
  input.context.session_revoked == false
}

allow if {
  base_allowed
  risk_valid
  input.context.risk.score < 40
}

allow if {
  base_allowed
  risk_valid
  input.context.risk.score >= 40
  input.context.risk.score < 70
  input.context.authn_strength == "phishing_resistant_mfa"
  input.context.step_up_bound_to_request == true
}
```

In this example, role/permission, tenant, and owner are checked **before** allowing. High risk or unknown risk matches no `allow` rule, and `default allow := false` takes effect. `fresh` and `step_up_bound_to_request` must be verified by the server, not set by the browser.

**Do not treat this sample policy as complete:** it intentionally omits rich classification/ACLs, state machines, resource groups, obligations, and concurrent revocation to focus on risk. If a document is shared via an ACL rather than ownership, add appropriate object rules; never skip object checks to support shared documents.

### Risk Score Can Act as an Obligation Instead of a Hard Gate

Another design lets the PDP decide `PERMIT` accompanied by an obligation like “require step-up” or “return only redacted data” if the engine/contract supports it. In that case, **the PEP must understand and fulfill the obligation prior to execution**. Never skip obligations just because the client did not render an MFA UI.

## 12. Server PEP: Check Permissions, Check Risk, Then Execute

Pseudocode-like TypeScript example for a document export action:

```ts
async function requestDocumentExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const projectId = parseProjectId(req.params.projectId);

  const principal = await tenantPrincipals.findActiveByActor({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Load resource scope and classification from trusted DB/PIP.
  const project = await projects.findOne({ tenantId, projectId });
  if (!project) throw new NotFoundError();

  const action = "document:export";
  const baseDecision = await trustedPdp.evaluateBase({
    subject: principal,
    action,
    resource: {
      type: "project",
      id: project.id,
      tenantId: project.tenantId,
      classification: project.classification,
      version: project.version
    }
  });
  // Validate PDP response; PDP timeout/error must fail closed.
  if (!isVerifiedPermit(baseDecision)) throw new ForbiddenError();

  let assessment: RiskAssessment;
  try {
    const signals = await trustedRiskPip.getVerifiedSignals({
      actorId: actor.id,
      sessionId: actor.sessionId,
      tenantId,
      action,
      resourceScope: project.id
    });
    assessment = calculateRisk(signals, Date.now());
  } catch (error) {
    await audit.recordRiskServiceFailure({ actorId: actor.id, tenantId });
    throw new ServiceUnavailableError("RISK_ASSESSMENT_UNAVAILABLE");
  }

  if (assessment.kind === "UNKNOWN") {
    throw new ServiceUnavailableError("RISK_ASSESSMENT_UNAVAILABLE");
  }
  if (assessment.kind === "BLOCK") {
    await audit.recordRiskBlocked({ actorId: actor.id, tenantId, action });
    throw new ForbiddenError();
  }

  const riskScore = assessment.score;
  if (riskScore >= 50) {
    throw new ForbiddenError();
  }
  if (riskScore >= 20) {
    const stepUpOk = await stepUpService.verifyBoundChallenge({
      actorId: actor.id,
      tenantId,
      action,
      resourceScope: project.id,
      challengeResponse: req.body.stepUpResponse
    });
    if (!stepUpOk) {
      // A valid challenge is generated and returned per app contract.
      // Do not create an export job before verification succeeds.
      throw new StepUpRequiredError();
    }
  }

  // After challenge, revalidate policy, membership, scope, and resource.
  // Mandatory contract; never treat an old Permit as permanent.
  const finalPermit = await authorization.recheckForExport({
    actor,
    principal,
    tenantId,
    projectId,
    action,
    riskAssessment: assessment,
    requireFreshStepUp: riskScore >= 20
  });
  if (!finalPermit) throw new ForbiddenError();

  // Job records initiator, tenant, project, action, policy/version, and scope.
  // Worker must still verify at artifact-creation time per policy.
  const job = await exportJobs.createAuthorized({
    initiator: actor.id,
    tenantId,
    projectId,
    action,
    riskModelVersion: assessment.modelVersion
  });
  return res.status(202).json({ jobId: job.id });
}
```

**Read this example as a conceptual design, not copy-paste production code:**

- `trustedPdp.evaluateBase`, `isVerifiedPermit`, and `authorization.recheckForExport` must validate responses, **fail closed** on error, and enforce all RBAC, ACL, ABAC, classification, and obligation conditions.
- `StepUpRequiredError` is a hypothetical application error. An API might use `403` with a dedicated challenge code, or a challenge response matching its authentication protocol; there is no single universal HTTP status for every step-up flow.
- If risk has risen into the block tier, an old challenge **does not downgrade it to low**. `recheckForExport` must re-evaluate freshness and risk changes per policy.
- An MFA step can take tens of seconds: do not hold a DB transaction open across the challenge. Use binding, nonces, TTLs, versions, and **re-evaluation** to avoid time-of-check/time-of-use issues.
- A job/worker is a new execution point; the worker's privileges must never exceed the initiating principal's scope.

## 13. Risk Assessment and Consistency Over Time

Risk score is **volatile** data. When a user starts a request, signals may be few; by the time MFA completes or the export starts, new alerts may appear.

```text
t1: Risk score = 15, user has exporter role.
t2: Export job creation starts.
t3: Session is marked compromised.
t4: Worker runs job and exports file.

If the worker trusts the t1 Permit forever, data can be leaked.
```

Principles:

1. **Record timestamp and version** of the assessment.
2. **Define freshness** by risk and action; never assume a score stays valid forever.
3. **Bind challenges** to actor/tenant/action/resource and make them single-use where appropriate.
4. **Re-evaluate** after slow interactive steps or before sensitive side effects.
5. **Check data state/version** when writing/exporting files; resources/ACLs can change while the risk service runs.
6. **Never reuse tenant A's evaluation result** for tenant B or a different action.

### Caching Risk Score Differs from Caching Permit

A score may apply to a **session** yet be insufficient to decide across all actions; a `PERMIT` decision also depends on the **resource**. Hence:

```text
Risk cache key (example):
  actor/session/tenant + signalVersion/modelVersion + valid context

Authorization decision cache key:
  actor/principal + tenant + action + resource + policyVersion
  + attribute/context versions affecting the decision
```

These are illustrative key dimensions. If risk is computed specifically per action or export volume, the risk cache must also include action/scope. Caching only by user ID can conflate a public read request with a sensitive export request.

## 14. Risk Score When PIP or Risk Engine Fails

Distinguish clearly:

| Scenario | Meaning | Recommended Behavior for Sensitive Actions |
| --- | --- | --- |
| Valid low score | Observed and evaluated within proper window | Proceed with full permission checks |
| Valid high score | Significant risk signals present | Step-up/block per threshold, without skipping base permissions |
| Score unavailable | Insufficient data | Never infer `score=0` |
| Score wrong type/out of range | Invalid payload | Fail closed; report integration error |
| Risk service timeout | Cannot produce assessment | Fail closed for actions requiring risk checks |
| Unacceptable model version | Cannot trust result under current policy | Fail closed or verified fallback evaluator |
| Session compromised signal | Hard block | Block; do not wait for other signals to lower score |
| Stale cached score | Freshness not guaranteed | Refresh/deny per policy |

An organization may decide that an endpoint **explicitly designated as public** or low-risk does not need to call the risk engine. That must be an **upfront design policy**, not `riskService.catch(() => allowEverything)`. If an action requires a risk check, never silently drop the control when the service fails.

### Retries and Circuit Breakers

The risk engine may be called over a network. To protect availability:

- Set a deadline smaller than the request deadline.
- Bound retries with jitter for transient errors if budget remains.
- Trip a circuit breaker on consecutive failures to avoid overloading systems.
- Use a fallback risk evaluator only when policy/features/version and data sources are sufficiently trustworthy.
- When unable to evaluate, return an appropriate availability error and **cause no side effects**.

An open circuit breaker **does not mean letting all requests pass**. Writing `catch(() => ({score: 0}))` turns a network outage into a privilege-granting path violating fail-safe principles.

## 15. Risk Score for Multi-Tenant and Service Principals

### Tenant-Scoped Risk

Lan may be an editor in tenant A and a viewer in tenant B. Risk score does not replace the **tenant principal**. Consider a request:

```http
POST /api/tenants/tenant-B/projects/project-B2/export
Authorization: Bearer <token-of-Lan>
```

If Lan lacks `document:export` in B, export is forbidden even with a score of 0 or completed MFA. Behavioral signals from tenant A should also not be fed into tenant B's score without legal basis, privacy design, and policy authorization.

Certain fraud patterns can be detected at the account level across tenants; using them must obey data boundaries, purpose limits, and avoid leaking other customers' activity.

### Service Principals Differ from End Users

A worker using mTLS/workload tokens has no “new device” in the browser-login sense. Appropriate signals may include:

- Verified service identity/trust domain.
- New workload instance or deployment environment change.
- Sudden spike in job volume or access rate.
- Unusual token audience/scope.
- Attempts to query data outside assigned tenants.

Never assign `score=0` to every workload merely because it lacks a device cookie. Risk policies for services must fit the principal type, and systems may require authorization at both the **job-creation API** and **executing worker**.

## 16. Score, Classification, and Resource Sensitivity

The same risk score value can lead to different requirements depending on the resource:

| Resource | Action | Illustrative Risk Score | Policy Response |
| --- | --- | ---: | --- |
| Public guide | `public_doc:read` | 65 | May still serve public route per policy, with rate limiting |
| Internal document | `document:read` | 45 | Step-up if actor already has read permission |
| HR record | `employee_record:read` | 45 | May block instead of merely stepping up |
| Bulk financial report | `report:export` | 45 | Step-up/approval or block depending on policy |
| Privileged role | `role:assign_privileged` | 45 | Block under the illustrative thresholds above |

These rows illustrate **the relationship between consequences and risk levels**, rather than prescribing universal classifications or standard policies.

### Do Not Bypass ABAC Because Scoring Exists

A document with `resource.classification=RESTRICTED` still requires clearance, owner, ACL, state, and tenant checks. Risk score only adds another condition. Never use `score=0` to allow reading restricted documents when the user lacks clearance.

### Obligations and Access Restrictions

Depending on business logic, risk outcomes may cause policy to require:

- MFA prior to the action.
- Limiting exported row count or returning only masked sensitive fields.
- Peer approval for sensitive operations.
- More detailed audit logging or security alerts.
- Shorter session timeouts.

These controls require mechanisms that **the PEP actually enforces and verifies**. “PDP recommends step-up” while the backend exports the file anyway is a vulnerability.

## 17. API Responses and User Experience

Do not return raw scores, full reason codes, or threat intelligence sources to clients, as this can reveal detection logic, enable threshold probing, and expose private data.

An illustrative step-up response:

```json
{
  "error": "ADDITIONAL_AUTHENTICATION_REQUIRED",
  "message": "Additional authentication is required to continue this operation.",
  "challengeId": "ch-9d2",
  "requestId": "req-7e1"
}
```

Never put `riskScore=45`, internal `deviceId`, raw IP reputation, or exact rule names in normal responses. The frontend only displays a prompt; the server must verify the challenge and re-authorize.

| Status | Common API Response | Note |
| --- | --- | --- |
| Missing credentials for private route | `401 Unauthorized` | Authentication failed/absent |
| Authenticated yet lacking permission/tenant/object | `403 Forbidden` or `404` | May need to hide resource existence |
| Step-up needed | Challenge response per contract, often error with custom code | No single HTTP status across all mechanisms |
| Blocked by risk policy | `403` or other safe handling | Do not leak detection details |
| Risk engine/PDP timeout | Appropriate `5xx` error | Fail closed and distinguish infrastructure error from Deny |

Never issue a challenge for an unauthorized object or implicitly confirm the existence of a confidential resource.

## 18. Auditing, Observability, and Model Governance

A decision involving a risk score must be audited thoroughly enough to **explain why policy reacted differently from a normal request**, while still minimizing data.

Example internal event:

```json
{
  "eventType": "contextual_authorization_evaluated",
  "requestId": "req-7e1",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:export",
  "resourceType": "project",
  "resourceScope": "project-A1",
  "basePolicyDecision": "PERMIT",
  "riskBand": "MEDIUM",
  "riskScore": 35,
  "riskModelVersion": "risk-demo-v1",
  "policyVersion": "export-policy-v8",
  "enforcementOutcome": "STEP_UP_REQUIRED",
  "protectedSideEffects": 0
}
```

This is an **illustrative format**, not a logging standard. Score and reason data can still be sensitive; store only what is needed, restrict access and retention, and limit cross-tenant data linking. Never log tokens/session secrets, full fingerprints, or unnecessary document contents.

### Operational Metrics

| Metric | Meaning |
| --- | --- |
| Risk score distribution by action | Check whether thresholds fit the operation type |
| Step-up challenge rate | User friction level and shifts after policy rollout |
| Step-up success/failure | Detect broken or anomalous challenges |
| Verified false positive/false negative | Evaluate detection quality beyond raw deny rates |
| Risk engine latency/timeout | Availability impact |
| Hard-block trigger rate | Statistics on severe blocking indicators |
| Risk policy/version rollout | Trace threshold changes and their impact |
| Post-decision enforcement result | Detect “DENY yet side effects occurred” |

Avoid using user IDs or IP addresses as high-cardinality metric labels; use access-controlled logs/traces for detailed investigations.

### Calibrating Thresholds and Models

Before changing thresholds, you should:

1. Define **consequence units**: exposed data, erroneous admin actions, cost of denying legitimate users.
2. Measure precision/recall and false positive/false negative rates when sufficiently reliable labeled data exists.
3. Analyze behavioral shifts by action, tenant, device type, or user cohort to detect bias/skew.
4. Test in shadow mode (compute scores without gating access) when appropriate, avoiding sending real data into unprotected environments.
5. Review models/weights, version them, and roll out under control.
6. Maintain fast rollback if step-up/deny spikes unexpectedly.

Never interpret scores as probabilities without empirical calibration. Never rely solely on “number of requests blocked” to prove the system is safer.

## 19. Privacy, Fairness, and Model Risks

Scoring based on device, network, geography, or behavior can create uneven impacts:

- Users on cellular networks, corporate VPNs, working remotely, or traveling frequently for business may receive higher scores without malicious behavior.
- Inaccurate or unstable IP geolocation data should not become the sole basis for locking accounts.
- Excessive fingerprinting can create privacy risks, hinder accessibility, and raise support costs.
- A model trained on biased logs can reproduce past erroneous decisions.

Mitigations:

- **Data minimization:** collect only signals necessary and justified for security purposes.
- **Provenance and retention:** know where data comes from, how long it is kept, and who may view it.
- **Bias evaluation:** analyze legitimate scenarios prone to false positives; avoid arbitrarily inferring sensitive user traits.
- **Safe alternatives:** provide supplementary verification paths and support for mistakenly blocked users.
- **Human review** for high-consequence actions if needed, though reviewers must never bypass policy uncontrollably.
- **Model governance:** versioning, ownership, reviews, rollbacks, and auditing when changing features/thresholds.

Security policies may require strong controls, yet still must avoid turning noisy signals into absolute judgments about people.

## 20. Testing Matrix for Risk Scores in Authorization

Setup:

- Lan is an `editor` in tenant A and a `viewer` in tenant B; holds `document:export` **only** in project A1 via an explicit grant.
- Minh is a viewer in A, lacking `document:export`.
- Project A1 has internal documents and some sensitive fields; project B2 belongs to tenant B.
- Mock risk engine returns `SCORED`, `BLOCK`, `UNKNOWN`, stale scores, timeouts, and malformed bodies.
- Mock step-up service simulates challenge success/failure/replay; export worker may execute after permissions are revoked.

| Test Case | Input / Scenario | Expected |
| --- | --- | --- |
| Valid base permission, low risk | Lan exports A1, score 10 | May proceed if policy/obligations are all satisfied |
| Insufficient role, low risk | Minh exports A1, score 0 | DENY; no export job created |
| Wrong tenant, low risk | Lan exports B2, score 0 | DENY; never apply tenant A permission |
| Out-of-scope object | Lan exports project A2, score 0 | DENY despite having grant for A1 |
| Medium risk | Lan exports A1, score 35 | Step-up; no file/job yet |
| Valid step-up | Challenge matches actor, tenant, action, scope; permissions still active | Re-evaluate before executing |
| Incomplete step-up | User closes MFA prompt | No side effects created |
| Step-up wrong tenant | Challenge from A1 used for B2 | Reject |
| Step-up wrong action | Challenge for read used for export | Reject |
| Step-up replayed | Same nonce used twice | Second attempt cannot be reused |
| Step-up expired | Challenge past TTL | Reject, create new challenge if policy permits |
| Actor swapped | Lan's challenge submitted by Minh | Reject |
| Resource version changed | Project/ACL changed after challenge | Re-evaluate or conflict; never use old Permit |
| Role revoked | Lan loses export right during step-up | Re-evaluation returns Deny |
| Hard-block | Session confirmed compromised | Block regardless of low score/MFA |
| High risk | Score 75 for export | Deny per illustrative threshold |
| Missing score | Risk service returns `UNKNOWN` | Fail closed for export |
| Wrong score type | `score="0"` as string | Validation rejects, no Permit |
| Out-of-range score | `score=-1` or `101` | Reject |
| Stale score | `evaluatedAt` past TTL | Refresh/fail closed; never use stale Allow |
| Future score timestamp | Unreasonable clock skew | Reject per policy |
| Deprecated model version | Score from retired version | Reject/trusted failover |
| Risk engine timeout | No assessment within deadline | Appropriate 5xx, no job created |
| PDP timeout | No trusted base permission | Do not evaluate “low risk” as Permit |
| Spoofed score header | Client sends `X-Risk-Score: 0` | Ignore untrusted source |
| Spoofed IP | Client alters `X-Forwarded-For` | Gateway/backend distrusts client header |
| Noisy signals | Legitimate user changes network/device | Respond per policy, do not assume attack by default |
| Correlated features | Unfamiliar IP + unfamiliar geo from same root cause | Model tested to avoid false double-counting |
| Cross-action cache | Cached read score used for export | Never reuse wrong context |
| Cross-tenant cache | Assessment for A reused for B | Never mix tenants |
| Service principal | Worker has no browser/device cookie | Evaluate under workload policy, not arbitrary score 0 |
| Delayed job | Job A1 queued, then principal revoked | Worker re-checks before producing artifact |
| List/metadata leak | User lacks resource permission yet has medium risk | Do not return challenge/metadata revealing object |
| Obligation failure | Policy requires audit/MFA, storage errors | Do not release data violating policy |
| Concurrent requests | Multiple challenges same actor/tenant, different actions | Binding never confuses requests and nonces |
| Policy rollout | New threshold increases challenges | Metrics, audit, and rollback work |
| Audit | Deny/StepUp/Permit/timeout | Record actor, tenant, action, version, outcome; never leak secrets |

### Property-Based Invariants

```text
Invariant 1:
  BaseAuthorization == DENY
  => low risk score or step-up cannot produce PERMIT.

Invariant 2:
  RiskAssessment == UNKNOWN/BLOCK
  => protected action does not run if policy requires risk check.

Invariant 3:
  Challenge mismatches actor, tenant, action, resource, or TTL
  => action is not executed.

Invariant 4:
  Authorization decision obtained for tenant A / project A1
  => does not apply to tenant B / project B2.

Invariant 5:
  Permission/ACL revoked before critical side effect
  => re-evaluation or enforcement prevents unauthorized action.

Invariant 6:
  API returns DENY or STEP_UP_REQUIRED
  => protectedSideEffects == 0 and protectedDataReleased == 0.
```

Do not check HTTP status alone. Tests should assert **database, export queue, object storage, signed URLs, events, response payloads, and audit logs**. If a handler returns an error after a worker has already picked up a job and exported data, risk controls have failed.

## 21. Common Design Mistakes

**1. Using score as a pass instead of roles/ACLs.** A low score is mistaken as meaning the user can touch any resource.

**2. Trusting client-supplied scores.** `riskScore=0` in header/body bypasses policy.

**3. Using one threshold for all actions.** Reading public documentation and changing admin roles have vastly different consequences.

**4. Failing to distinguish missing score from score 0.** Risk service timeout becomes an automatic Permit.

**5. Over-counting overlapping signals.** VPN, geography, and unfamiliar IP are treated as three independent proofs.

**6. Treating network or location as identity.** IP does not prove the actor; geolocation has error margins.

**7. Letting step-up override base permissions.** A viewer completes MFA and gets export access despite lacking the grant.

**8. Challenge unbound to action/resource.** MFA for reading a document gets reused to assign admin roles.

**9. Failing to re-evaluate after challenge.** Membership/ACL was revoked, yet the server uses an old Permit.

**10. Risk/Permit cache missing tenant, action, or version.** A low-risk request masks a high-risk request.

**11. Ignoring service principals and workers.** The API checks risk, yet background jobs export data as superuser.

**12. Failing to enforce obligations.** PDP requires step-up/audit, yet backend still causes side effects.

**13. Treating score as a sure probability.** Uncalibrated score interpreted as “85% risk.”

**14. Not measuring false positives.** Threshold tweaks silently lock out legitimate users with no detection mechanism.

**15. Over-logging sensitive data.** Fingerprints, locations, tokens, or sensitive model details appear in unprotected audits.

## 22. Scenario Exercise

A development team has API `POST /tenants/:tenantId/reports/export`. Proposed rule:

```text
if riskScore < 50:
    exportReport()
else:
    deny()
```

Analysis questions:

1. Can a tenant A viewer with score 5 export report A? **No**, if the viewer lacks `report:export` permission.
2. What about an exporter in A with score 15 calling report B? **No**, tenant/resource scope must be checked first.
3. What about an exporter in A with score 35? It may **require step-up** per chosen policy; do not create a job before completion.
4. If the risk service times out, can it be substituted with score 0? **No** for actions requiring risk checks; fail closed.
5. What if MFA succeeds yet the role was just revoked? **No**, permissions must be re-evaluated.
6. What if risk score is 90 due to a hijacked-session signal? **Never assume MFA resolves it**; handle as a hard block per policy.

A safer general condition:

```text
PermitExport =
  ActorAuthenticated
  AND TenantPrincipalActive
  AND HasPermission("report:export")
  AND ResourceScopeAllowed
  AND ClassificationAndFieldPolicyAllowed
  AND RiskAssessmentValidAndFresh
  AND RiskPolicySatisfied
  AND RequiredObligationsSatisfied

If step-up is required:
  do not export data until a valid challenge completes
  and all conditions are re-checked.
```

## 23. Risk Score Adoption Checklist

- Does the risk score have clear semantics (direction, range, timestamp, model version), without being interpreted as an unverified probability?
- Are signals verified on the server for **trusted source, provenance, data type, and freshness**?
- Are hard-blocks, valid risk scores, unknown assessments, and infrastructure errors distinguished?
- Are thresholds defined by **action/resource sensitivity** rather than one global threshold?
- Does **Base authorization** still check principal, tenant, role, object, classification, ACL, state, and permission?
- Does step-up enforce binding to actor, tenant, action, scope, request intent, nonce, TTL, and anti-replay?
- Are permissions and context **re-evaluated after step-up** or before sensitive side effects?
- Do score/decision caches have proper keys, short TTLs, and invalidation/revocation strategies?
- Do PDP/PIP/risk engine timeouts fail closed for actions requiring risk checks?
- Are there dedicated policies for service principals, webhooks, background jobs, and export workers?
- Do external responses avoid exposing risk scores, model reasons, and object metadata?
- Do audits and metrics separate DENY due to missing permission, DENY due to risk, STEP_UP, risk service failures, and enforcement outcomes?
- Do threshold/feature changes have owners, reviews, tests, rollouts, bias monitoring, and rollbacks?
- Have false positives, client spoofing, cross-tenant, BOLA, stale caches, replay, TOCTOU, and side effects been tested?

## Summary

**Risk score** lets authorization factor in **the risk level of the access context**, based on signals such as session state, device, network, and behavior. Yet a low score **is not a permission**, and a high score **is not absolute proof of fraud**. A secure design keeps **authentication, principal, RBAC, ABAC, object/tenant permissions, and risk policy** as distinct control layers: foundational authorization must pass first before applying risk thresholds, step-up, or blocks; after a challenge, re-evaluate and enforce on the server. Trustworthy signals, versioned models, failing closed when mandatory assessments are unavailable, controlled caching, auditing, bias monitoring, and side-effect testing ensure **context-aware access** strengthens security without inadvertently expanding privileges.
