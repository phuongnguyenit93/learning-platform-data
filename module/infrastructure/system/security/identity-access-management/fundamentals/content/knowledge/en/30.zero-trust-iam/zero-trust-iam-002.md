# Never trust, always verify: explicit verification in Zero Trust IAM

## 1. Meaning of the principle

"Never trust, always verify" is often used to express a core idea of Zero Trust: **do not grant access solely on a pre-existing trust assumption; verify the necessary evidence for the specific access request**.

In IAM, common assumptions include:

- The user logged in once, so every subsequent operation is accepted.
- The request comes from the internal network or VPN, so the principal is trusted.
- A service has a valid certificate, so it may call every internal API.
- An account named `admin` is allowed to operate on all resources.
- A token has a valid signature, so the permissions inside are always still accurate.

These details may be useful, but none of them fully answers the question on its own: "Is this principal allowed to perform this action, on this resource, in the current context?"

The principle does not require eliminating every foundation of trust. The system still needs conditional trust in selected and protected components, such as identity issuers, verification keys, attribute sources, and policy decision engines. What needs to be eliminated is implicit trust that lacks scope or is never re-evaluated when conditions change.

Running example: Lan is a contract management employee at An Binh. Lan has logged in via SSO and connected to the VPN. The system may allow Lan to view a contract within her assigned scope, but exporting all contracts still requires a separate permission and may require step-up authentication. If Lan's permissions were just revoked, the VPN and old login session should not preserve data export privileges.

## 2. Verifying identity does not replace verifying permissions

An access request typically requires multiple groups of evidence:

| Verification group | Question to answer | Example |
| --- | --- | --- |
| Authentication | Who is the principal and is the credential valid? | Access token is verified and intended for this API |
| Identity state | Is the account or workload still allowed to operate? | Account has not been locked |
| Permissions and relationships | Does the principal have permission for the action on this resource? | Lan has permission to read assigned contracts |
| Scope | Which organization, tenant, or environment does the permission apply to? | An Binh permissions do not apply to Minh Hai |
| Context | Are additional conditions for the operation met? | Device meets requirements, authentication is fresh enough |
| Evidence validity | Is the verification data trustworthy and fresh enough? | Device check result has not expired per policy |

The decision can be expressed as follows:

```text
ACCESS_DECISION = policy(
    verified_identity,
    current_state,
    action,
    resource,
    scope,
    context,
    evidence_quality_and_freshness
)
```

A user who authenticates successfully can still be denied access. Conversely, if mandatory identity evidence is missing, the system must not skip that step merely because the user appears in a role list.

This separation also clarifies step-up authentication: completing MFA can satisfy an authentication condition, but it does not create a business permission that the user does not yet have.

## 3. Things that should not be treated as sufficient evidence

### 3.1. Network location

An internal network, familiar IP address, or VPN can be a contextual signal. They do not prove that the request came from the right user, that the account has not been compromised, or that the action is permitted.

A compromised machine can sit inside the internal network. A legitimate account can also attempt access outside its work scope.

Therefore, when Lan calls an API from the VPN, the API must still check identity, action, and resource. Adopting Zero Trust does not render network controls useless; network controls remain a layer for reducing attack surface, but they do not replace IAM at the resource layer.

### 3.2. Prior login result

A successful login at the start of a session does not guarantee all conditions remain unchanged:

- The account may be locked.
- Membership may be revoked.
- Roles or policies may change.
- The device may no longer meet requirements.
- The new operation may be more sensitive than the previous one.

The system must specify when to re-check and how long prior results may be used.

### 3.3. Role name or account name

Names like `admin`, `trusted-service`, or `internal-user` are merely labels without clear definitions of permissions and scope.

An administrative role in one tenant is not automatically a platform administrative permission. A service account running in a staging environment does not gain access to production data just because it shares the same name as a production service.

### 3.4. Self-asserted information from the caller

A header like `X-User-ID`, a `role=admin` field in JSON, or an unverified claim is not authoritative evidence.

If a gateway passes identity via headers to a backend, the transport path and trust delegation mechanism must be protected. The gateway must sanitize client-sent headers, and the backend must verify the source permitted to make that assertion. Do not allow clients to call the backend directly and forge identity headers.

## 4. Verifying evidence along four dimensions

Do not stop at the question "is the attribute present or not." Each type of evidence must be examined along the following dimensions.

### 4.1. Authoritative source

Who has authority to assert this information?

Roles should come from an accepted authorization management system. Device state should come from a source managed per design. Workload identity must be established through a mechanism appropriate to the runtime environment.

If a client sends `deviceHealthy=true` on its own, that attribute is not equivalent to a device evaluation result from an authoritative source.

### 4.2. Integrity and binding

Has the evidence been tampered with, used for the wrong principal, or used for the wrong resource?

A device check result must relate to the device and session being evaluated. An export approval for tenant An Binh must not be used to export data belonging to Minh Hai.

### 4.3. Intended scope of use

Who was the evidence created for and for what purpose?

A token intended for API A must not be accepted by API B simply because they share the same issuer. A login result used for a UI application does not automatically become a permit to access every backend API.

### 4.4. Freshness and revocation status

When was the evidence created, how long is it valid, and has any event rendered it untrustworthy?

Token expiration is a validity limit on the token, not a guarantee that every role contained in the token has not changed. Similarly, a snapshot of device state may fail to reflect an incident that occurred afterward.

Policy must determine appropriate freshness based on resource sensitivity and operational feasibility. There is no single lifetime suitable for every action.

## 5. Decision and enforcement flow

A common organization separates where evidence is collected, where decisions are made, and where enforcement happens. These are logical roles; they may be deployed across one or multiple components.

- **Policy Enforcement Point**, often called PEP, intercepts requests before allowing resource access.
- **Policy Decision Point**, often called PDP, evaluates policy with the supplied data.
- **Policy Information Point**, often called PIP, supplies required attributes or states.

```mermaid
sequenceDiagram
    participant C as User or workload
    participant E as Enforcement point
    participant S as Evidence source
    participant D as Decision point
    participant R as Resource

    C->>E: Action request and credentials
    E->>E: Verify credentials and scope
    E->>S: Fetch required state and attributes
    S-->>E: Evidence with validity info
    E->>D: Subject, action, resource, context
    D-->>E: Allow, deny, or require additional step
    alt Conditions satisfied for allow
        E->>R: Execute within granted scope
        R-->>E: Result
        E-->>C: Scoped result
    else Conditions not met
        E-->>C: Deny or require additional authentication
    end
```

An allow result may include enforcement obligations, such as limiting data fields, limiting tenant scope, or requiring audit logging. The enforcement point must be capable of executing all those obligations; it must not simply read "ALLOW" and ignore the rest.

Checks must occur before data is disclosed or business side effects are created. Blocking a response after an email has already been sent or a record has already been modified still fails to protect the initial action.

## 6. Example: viewing a contract vs. exporting all contracts

Suppose An Binh defines two actions:

| Condition | View assigned contract | Export all contracts |
| --- | --- | --- |
| Valid identity | Required | Required |
| Active An Binh membership | Required | Required |
| Business permission | `contract:read` and appropriate relationship to contract | `contract:export` |
| Data scope | Contract belongs to An Binh and granted scope | Only An Binh data permitted for export |
| Device requirement | Per policy for data being read | May require managed device |
| Authentication freshness | Per sensitivity level | May require step-up authentication near export time |
| Audit | Logged per policy | Explicitly log requester, scope, and export outcome |

This is an illustrative policy, not a mandatory configuration for every system.

Lan may have permission to view a contract without holding `contract:export`. In that case, asking Lan to perform additional MFA does not resolve the missing export permission; the result must still be deny.

If Lan has export permission but current authentication does not meet the freshness requirement, the system may request additional authentication. After completion, all relevant conditions must be re-evaluated, because roles or account status may have changed in the meantime.

If the device fails a mandatory condition, do not assume entering a password again will make the device compliant. Remediation must match the missing condition.

## 7. Pseudocode for an access decision

The snippet below illustrates how to organize checks; the functions represent mechanisms that must be implemented for a specific system:

```text
function handleExportRequest(request, credential):
    identity = validateAccessCredential(
        credential,
        expectedIssuer = configuredIssuer,
        expectedAudience = contractApi
    )

    context = establishVerifiedScope(identity, request.tenantId)
    account = loadRequiredAccountState(identity.subject)
    membership = loadRequiredMembership(identity.subject, context.tenantId)
    deviceEvidence = loadDeviceEvidenceForCurrentContext(identity, request)

    evidence = {
        identity,
        context,
        account,
        membership,
        deviceEvidence
    }

    if requiredEvidenceIsMissingOrTooOld(evidence):
        denyWithoutStartingExport()

    decision = evaluatePolicy(
        subject = identity.subject,
        action = "contract:export",
        resource = verifiedTenantExportTarget(context),
        evidence = evidence
    )

    if decision.type == "DENY":
        auditDeniedDecision(decision)
        denyWithoutStartingExport()

    if decision.type == "REQUIRE_STEP_UP":
        return challengeBoundToCurrentRequest(decision)

    if decision.type != "ALLOW":
        denyWithoutStartingExport()

    requireAllObligationsCanBeEnforced(decision)
    executeExportWithinGrantedScope(decision)
    auditCompletedAction(decision)
```

If additional authentication is required, the request is not executed yet. After receiving completion evidence, the server must verify that the evidence belongs to the right flow and re-evaluate permissions before running the action.

A `stepUpCompleted=true` flag in the request is not evidence. A result from another authentication flow must also not be accepted outside the scope defined by the system.

For sensitive write operations, the window between decision and execution must also be considered. If critical conditions can change during that window, the design may need re-checking, version binding, or an appropriate consistency mechanism right at the execution boundary.

## 8. "Always verify" does not mean always asking for a password again

The goal is to maintain the basis for access decisions, not to force users to repeat login on every request.

Systems can reuse still-valid evidence within permitted bounds:

- Verified login sessions or tokens.
- Cached membership states with expiration and refresh mechanisms.
- Step-up authentication results that remain fresh enough for the current action.
- Short-lived access permissions granted for the right resource and purpose.

Reuse must have limits. A decision allowing contract reading is not a decision allowing data export; a result from one tenant is not used for another tenant.

SSO can reduce login frequency, yet applications must still perform their own permission checks. MFA improves authentication quality, yet it does not replace action, scope, and resource checks.

Good design distinguishes three situations:

1. Sufficient evidence and permissions: allow within scope.
2. A missing authentication condition can be supplemented: request appropriate supplementation.
3. Missing permission, signs of compromise, or violation of a condition that authentication cannot cure: deny per policy.

Do not turn every denial into a loop prompting for extra MFA. Doing so hurts usability and can condition users into approving authentication prompts without reviewing them.

## 9. Re-evaluating when context changes

### 9.1. Choosing re-evaluation points

Depending on the resource and session model, the system may evaluate:

- When establishing a session or starting a connection.
- When receiving each request to a resource.
- Before operations of higher sensitivity.
- When receiving account lock, permission revocation, or risk detection events.
- Periodically, suited to long-lived connections or tasks.

"Continuous" does not mean every attribute is queried from its origin on every network packet. It means access rights are not treated as immutable after the first decision, and the system has ways to bring important changes into subsequent decisions.

### 9.2. Handling already-issued sessions and tokens

Locking an account at the identity provider does not necessarily immediately terminate every application session or cause every issued access token to be rejected instantly.

Revocation capability depends on component mechanisms: application session state, online checks, revocation events, token lifetimes, and permission caches. The system must understand actual latency rather than promising instant revocation without a mechanism guaranteeing it.

A self-contained access token can remain valid in signature and expiration while business permissions have already been revoked. For sensitive actions, checking only the token may fall short of the system's revocation requirements.

### 9.3. Long-lived connections and long-running tasks

A real-time connection or data download stream can outlast the initial authentication moment. It is necessary to define how to re-check, stop sending data, or close the connection when permissions are no longer appropriate.

For background jobs, it must be determined whether permissions are evaluated at request time, execution time, or both. If using pre-granted delegated authority, that authority must constrain principal, action, data, and time.

Revocation prevents subsequent access within the system's capabilities; it does not automatically reclaim data that was already downloaded earlier.

## 10. Applying to workload identities

The principle also applies when the caller is a service, container, job, or automated agent.

For example, the reporting service has a valid identity and can communicate with the contract service. The contract service still needs to check:

- Is the caller allowed to perform export or only read?
- Which tenant or environment does the request apply to?
- Is the caller acting under its own permissions or on behalf of a user?
- If acting on behalf of a user, is the delegation valid and properly scoped?
- Are the credentials and permissions granted to the workload still in effect?

Mutual authentication on the transport channel can help establish identities at both ends of the connection. It does not by itself decide business permissions for every API running over that channel.

Similarly, a short-lived credential helps limit duration of use but does not fix an overly broad authorization policy. Clear workload identification, least privilege, environment scoping, and credential rotation or revocation mechanisms must be combined.

Avoid sharing a single over-privileged API key across multiple services. When all workloads use the same secret and identity, the system struggles to verify the true caller, separate permissions, and investigate incidents.

## 11. Caches, dependency failures, and emergency mode

### 11.1. Caches must preserve decision semantics

Caching helps reduce latency and dependencies, but it can prolong the validity of stale permissions.

Decision cache keys must reflect factors that alter the outcome, such as principal, tenant, action, resource, and policy version. For dynamic context conditions, reuse must be bounded appropriately.

Do not take a cached `ALLOW` decision for one user and apply it to every resource that user requests.

Cache lifetimes and invalidation mechanisms must align with revocation requirements. Upon receiving critical events, the system may need to purge stale decisions rather than waiting for cache expiration.

### 11.2. Missing data must not self-interpret as safe

If the device state source is unreachable, the system does not know whether the device meets mandatory conditions. A network error is not evidence of a healthy device.

Behavior when evidence is missing must be defined beforehand. Sensitive access paths typically need to deny when mandatory conditions cannot be verified. A more restricted capability may only be allowed if policy clearly specifies the data, actions, and evidence usable in that mode.

Do not use a blanket error handler like "if the PDP does not respond, pass through" just to keep the service running.

### 11.3. Emergency access is a separate policy

If an emergency mechanism is needed, eligible identities, purpose, resources, duration, and audit trail must be defined.

That mechanism should not be a check-bypass path that clients can trigger arbitrarily. Emergency permissions must be protected and evaluated under their own policy, even when some operational dependencies are experiencing outages.

## 12. Observing and auditing decisions

A decision needs sufficient information to explain why a request was allowed or denied.

Illustrative log record:

```json
{
  "subjectId": "user-73",
  "tenantId": "tenant-an-binh",
  "action": "contract:export",
  "resourceId": "tenant-contract-collection",
  "decision": "DENY",
  "reasonCode": "MEMBERSHIP_INACTIVE",
  "policyVersion": "policy-18",
  "correlationId": "corr-92"
}
```

Depending on the system, evaluation timestamp, evidence sources, and applied obligations may be added. Do not log raw tokens, passwords, or authentication secrets.

User-facing messages should help them understand how to proceed within an appropriate scope, without disclosing sensitive details about policies, other resources, or risk-detection mechanisms.

Metrics to observe may include denials due to expired permissions, step-up authentication prompts, decision latency, and missing-evidence counts. These metrics help spot both enforcement gaps and overly obstructive policies.

## 13. Testing the principle with adversarial scenarios

| Scenario | What to verify |
| --- | --- |
| Request from VPN without valid identity | Access is not granted solely based on network |
| Token with valid signature intended for another API | Not accepted at the protected API |
| User logs in successfully without export permission | Additional MFA does not create export permission |
| Account or membership was just locked | New decisions reflect the change within designed revocation bounds |
| Client sends an administrative role header on its own | Header does not become an authoritative permission source |
| Allow result cached before policy changed | Not reused beyond specified validity limits |
| Device self-declares healthy state | That declaration is not treated as sufficient evidence |
| Service with valid identity calls unauthorized action | Denied at the corresponding enforcement point |
| Tenant A permission used with tenant B resource | Cannot cross scope |
| Step-up authentication request incomplete | No business side effects created |
| PDP or evidence source fails | Defined failure behavior applied; does not self-allow |
| Long-lived connection remains open after permission changes | Re-evaluation or termination behavior occurs per policy |

A system that only checks at the login screen while skipping checks at APIs, background jobs, or internal services has not maintained the principle across those access paths.

## 14. How to read a proper access decision

When reviewing an IAM design under the "Never trust, always verify" principle, trace a concrete request:

1. Identify the caller's real identity and how evidence is verified.
2. Identify the action, resource, and scope the request intends to use.
3. Locate the authoritative sources for permissions, relationships, and context conditions.
4. Check that evidence matches the right principal, intended purpose, and required freshness.
5. Identify the enforcement point before data or business side effects appear.
6. Check what happens when permissions change or an evidence source fails.

In Lan's scenario, the reason for allowing contract export must be a verified set of conditions for An Binh's export operation. "Lan is on the VPN" or "Lan logged in this morning" are merely insufficient details to replace that decision.
