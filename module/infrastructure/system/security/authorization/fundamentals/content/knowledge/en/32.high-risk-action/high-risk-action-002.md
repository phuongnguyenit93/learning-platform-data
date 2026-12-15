# Step-up authorization: Raising Assurance Before High-Risk Actions

## 1. Why is step-up authorization needed?

A user may be permitted to perform a category of operations, yet **should not be allowed to execute immediately** in every situation. For instance, a finance staff member has permission to edit vendor details; however, when changing the payout bank account, the system needs additional verification before writing the change. Similarly, an administrator can manage users day-to-day, but granting highest-level admin privileges or disabling audit logs requires higher assurance.

In the **High-risk action** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, *step-up authorization* is the mechanism that requires one or more additional conditions before allowing a high-risk action. Those conditions may include re-authenticating with a stronger factor, confirming a specific transaction, obtaining approval from another authorized party, or activating a policy-governed temporary elevation.

The goal is to make decisions based on the full **subject, action, resource, and context**, combining role-based access (RBAC), attributes (ABAC), object-level permissions, and tenant boundaries. Both the decision and the execution block must reside on the server.

After this lesson, learners can:

1. Distinguish between **step-up authentication** and **step-up authorization**.
2. Identify which actions require elevated assurance based on risk and policy.
3. Design request, challenge, confirmation, and execution flows bound to **one specific action**.
4. Combine MFA, re-authentication, dual approval, and temporary privileges without creating authorization shortcuts.
5. Protect the flow against replay, TOCTOU, IDOR/BOLA, session abuse, payload tampering, and cross-tenant access.
6. Record audit logs and build tests covering both permitted and denied cases.

## 2. Distinguishing three easily confused concepts

| Mechanism | Core question | Example |
| --- | --- | --- |
| **Authentication** | Who is signed in? | Verifying a valid session, access token, or login session |
| **Step-up authentication** | Has identity been verified with high enough assurance and recently enough for the operation? | Requiring a passkey/WebAuthn before changing a bank account |
| **Authorization** | Is this subject allowed to perform that action on this resource in the current context? | Checking permission to edit a vendor belonging to the user's tenant and department |
| **Step-up authorization** | For an action that passed baseline permission checks, what additional evidence/conditions are required to permit execution? | Requiring strong authentication and independent approval for a high-value change |

**Step-up authentication is one way to satisfy a step-up authorization requirement; it does not replace an authorization decision.** A user entering an OTP code successfully does not automatically gain permission to delete another tenant's data. Users lacking baseline permission must be denied first; never send them through MFA and then grant access simply because MFA succeeded.

Step-up authorization also does not necessarily mean **permanently upgrading a role**. For many operations, existing permissions remain unchanged; the server simply permits the transaction once the additional conditions are satisfied. If the system grants temporary elevated privileges (just-in-time elevation), that grant must be treated as a resource with its own scope, expiration, and auditing.

### Comparative examples

- **Normal:** Alice has permission to view tenant A's system configuration, so she can view it without extra steps.
- **Sensitive:** Alice has permission to propose rotating a production API key. The system requires a freshly verified passkey and change execution permission.
- **Highly sensitive:** Alice requests disabling a security control. Policy requires strong authentication, an independent approver, and a bounded execution window.
- **Unauthorized:** Bob from tenant B discovers a tenant A resource ID. Bob is denied even if he can complete all of his own authentication factors.

## 3. When should step-up be required?

Categorization should be based on **the impact of the action and actual context** rather than requiring step-up on every button click:

| Action | Typical risk | Applicable step-up conditions |
| --- | --- | --- |
| Change password, login email, MFA method | Account takeover, locking out account owner | Strong re-authentication; change notification |
| Create or reveal API keys, privileged tokens | Leakage of reusable credentials | Re-authentication, minimal key scope, audit |
| Elevate role to admin, modify authorization policy | Privilege escalation | Strong authentication, independent approval, or JIT mechanism |
| Bulk export personal data | Data exfiltration | Dedicated export permission, re-authentication, volume limits |
| Delete production data, disable protections or audit | Data loss, destroying investigative capability | Strong authentication, content confirmation, approval |
| Change payout account, large transfer | Misdirected funds | Strong authentication bound to transaction details; possibly dual approval |
| Access confidential or sensitive data | Exposure of trade secrets | High assurance, valid purpose, session limits |

The conditions above are **policy examples**, not mandatory baselines for every organization. You must build a threat model and rules tailored to sensitivity, regulatory requirements, user types, and the protective strength of your authentication methods.

### Contextual risk attributes

A policy may evaluate:

- **Subject:** roles, groups, object permissions, tenant, current identity assurance level, employment status.
- **Action:** view, edit, delete, export, share, transfer ownership, grant privilege.
- **Resource:** specific object, owning tenant, data classification, state, version, blast radius.
- **Context:** amount, record count, time, authentication recency, device type, anomaly signals, beneficiary change, network zone.
- **Risk signals:** new login session, unusual change, untrusted device, consecutive attempts; uncertain signals must be handled according to explicit policy.

IP addresses, device fingerprints, and geolocation should only serve as **secondary signals**, since they can change or be spoofed. Never use them as sole evidence to bypass strong authentication.

## 4. Policy-based decision model

Instead of returning only a Boolean, a policy engine can return a decision accompanied by **obligations**:

| Decision | Meaning | Server handling |
| --- | --- | --- |
| **DENY** | Subject lacks baseline permission, crosses tenant/scope, or is forbidden by policy | Deny; do not issue a challenge to "unlock" permission |
| **ALLOW** | Sufficient permissions and context requires no extra confirmation | Execute with normal data and consistency checks |
| **REQUIRE_STEP_UP** | Has baseline permission but requires additional authentication evidence | Create a challenge bound to the exact action |
| **REQUIRE_APPROVAL** | Permitted to initiate but requires another approver | Create a pending approval request; check approver's permissions |
| **REQUIRE_STEP_UP_AND_APPROVAL** | Requires both strong authentication and approval | Execute only when all independent conditions are met |

This is an illustrative representation. In implementation, standardize status codes, reason codes, and obligations, and define clearly which policy holds final decision authority.

**Precedence principle:** any mandatory prohibition (cross-tenant access, missing baseline permission, locked resource) must result in **DENY**; authentication evidence or another person's approval must never turn a DENY into an unlawful ALLOW.

### Policy example for changing a beneficiary

Suppose Alice is a Finance Editor for tenant T-A:

1. If the vendor account does not belong to T-A → **DENY**.
2. If Alice lacks permission to update that specific vendor object → **DENY**.
3. If only editing a non-sensitive internal label → may **ALLOW**.
4. If changing the payout bank account number → **REQUIRE_STEP_UP** with strong, fresh authentication.
5. If simultaneously changing the payout account of a vendor whose transaction value exceeds an internal threshold → **REQUIRE_STEP_UP_AND_APPROVAL**.
6. If Alice attempts to act as approver in a workflow requiring separation of duties → **DENY** that approval operation.

When multiple policies apply, merge them so no mandatory obligation is dropped. A policy returning ALLOW must not inadvertently override a step-up obligation from a more sensitive policy.

## 5. Processing flow from request to execution

~~~mermaid
flowchart TD
    A[Receive high-risk action request] --> B[Authenticate session and obtain trusted principal]
    B --> C[Load resource by tenant and check baseline permission]
    C --> D{Policy outcome?}
    D -- DENY --> X[Deny and write audit]
    D -- ALLOW --> I[Check conditions at write time]
    D -- Needs step-up --> E[Create challenge bound to transaction]
    E --> F[User verifies with required method]
    F --> G{Valid evidence?}
    G -- No --> X
    G -- Yes --> H{Independent approval required?}
    H -- Yes --> P[Verify approver and decision]
    P --> I
    H -- No --> I
    I --> J{Permissions, data, and obligations still valid?}
    J -- No --> X
    J -- Yes --> K[Consume challenge once and execute atomically]
    K --> L[Write audit and return result]
~~~

These two checks serve distinct purposes:

- **On receiving the request:** prevents unauthorized users from starting the flow and determines what additional evidence is required.
- **Immediately before execution:** ensures the user's permissions have not been revoked, the object has not changed, risk conditions have not escalated, and the challenge remains bound to the exact transaction.

The initial check alone is insufficient because between the two moments **time-of-check to time-of-use (TOCTOU)** issues can arise: permissions revoked, recipient altered, resource transitioned to another state, or policy updated.

## 6. Challenges must bind to a specific action

A good challenge answers: **who is confirming what, on which resource, when, and to perform which exact operation?**

Data that should be stored **on the server**:

| Field | Meaning |
| --- | --- |
| Unpredictable random challengeId | Internal reference for this verification attempt |
| actorId, tenantId, sessionId | Requester and trusted session context |
| action, resourceType, resourceId | Action and object being confirmed |
| resourceVersion | Detects object modification between challenge creation and execution |
| transactionDigest | Fingerprint of canonical transaction content |
| requiredAssurance | Method or assurance level required by policy |
| policyVersion / requirements | Policy and obligations at request creation time |
| createdAt, expiresAt, status | Lifetime and Pending/Verified/Consumed/Expired state |
| approvalRequirement, approvalState | Approval rules and eligible approvers if needed |

**Transaction binding** is especially critical for actions changing payout destinations or transferring privileges. If the user confirms "change account to A," that evidence must not be reusable to "change account to B."

A transactionDigest can be computed from **server-canonicalized** content, for example:

~~~text
tenantId = T-A
actorId = alice
action = payee:change-bank-account
resourceId = vendor-421
resourceVersion = 8
newBankAccount = normalized destination account
newBankCode = normalized bank code
~~~

Generate the digest using an appropriate cryptographic hash over deterministically canonicalized data. When fields have predictable or sensitive structures, prefer HMAC with a server-side key rather than using a plain hash as a public identifier. Never place account numbers, secrets, OTPs, access tokens, or sensitive content in URLs or logs.

A typical challenge needs a **short TTL** (e.g., five minutes per policy), **single-use semantics**, and binding to the subject/session and an identified action. This duration is only a configuration example, not a mandatory standard for every scenario.

### Re-verifying close to the operation time

Verification results must be attested by the server or a trusted authentication system, including timestamp, method, and sufficient metadata to check binding to the challenge. Never trust a client-sent flag like **mfaPassed: true**. Nor should you look at a login from hours earlier and treat it as step-up for every subsequent operation.

For high risk, prioritize phishing-resistant methods such as WebAuthn/passkeys with user verification; OTP methods may still be used under certain policies but have limitations against phishing and real-time relay attacks. Depending on the action, strong authentication may need to be paired with explicit confirmation of **transaction details** by the user.

## 7. Designing step-up APIs

Example API for changing a vendor's bank account:

| API | Role |
| --- | --- |
| **POST /api/payees/:id/bank-account-change-requests** | Check baseline permissions; create request and challenge if needed |
| **POST /api/step-up/challenges/:id/verify** | Forward verification data to trusted service to check and record status |
| **POST /api/payee-change-requests/:id/approvals** | Independent approver confirms or rejects the specific transaction |
| **POST /api/payee-change-requests/:id/commit** | Re-check permissions, state, and evidence; execute once |

These endpoints are only structural API examples. All must authenticate on the server and check tenant and permissions on the **exact request ID, payee ID, or challenge ID**. The client must never self-supply actorId, tenantId, role, or the verification method type the server must accept.

### TypeScript processing pattern (illustrative)

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type Command = {
  payeeId: string;
  newAccount: string;
  bankCode: string;
};

type Decision =
  | { kind: "DENY"; reasonCode: string }
  | { kind: "ALLOW" }
  | {
      kind: "REQUIRE_STEP_UP";
      assurance: "PHISHING_RESISTANT";
      approvalRequired: boolean;
    };

// request.authContext is created after server-side authentication
// middleware; principal must not be taken directly from request body.
async function initiateBankChange(
  principal: Principal,
  input: Command
) {
  const payee = await payeeRepo.findByIdAndTenant(
    input.payeeId,
    principal.tenantId
  );
  if (!payee) throw new Error("NOT_FOUND");

  const command = normalizeAndValidateBankChange(input);
  const decision: Decision = await policy.evaluate({
    subject: principal,
    action: "payee:change-bank-account",
    resource: payee,
    context: { command }
  });

  if (decision.kind === "DENY") {
    throw new Error("FORBIDDEN");
  }

  if (decision.kind === "ALLOW") {
    // Only use when policy genuinely permits immediate execution;
    // applyWithRecheck performs permission re-checks internally.
    return payeeService.applyWithRecheck(
      principal,
      payee,
      command
    );
  }

  return changeRequestRepo.create({
    actorId: principal.userId,
    tenantId: principal.tenantId,
    sessionId: principal.sessionId,
    resourceId: payee.id,
    resourceVersion: payee.version,
    action: "payee:change-bank-account",
    commandEncrypted: encryptForStorage(command),
    commandDigest: hmacCanonical(command, payee, principal),
    requiredAssurance: decision.assurance,
    approvalRequired: decision.approvalRequired,
    status: "PENDING",
    expiresAt: serverNowPlusMinutes(5)
  });
}

async function commitBankChange(
  principal: Principal,
  requestId: string,
  proofHandle: string
) {
  // Evidence is verified by the server-side step-up service.
  // Must bind to requestId, session, and transaction content.
  const verifiedProof = await stepUpVerifier.verifyHandle({
    proofHandle,
    principal,
    requestId
  });
  if (!verifiedProof) throw new Error("STEP_UP_REQUIRED");

  // This helper must lock and check state inside a transaction.
  return changeRequestRepo.consumeAndApplyAtomically(
    requestId,
    async (tx, changeRequest) => {
      assertSameActorTenantAndSession(changeRequest, principal);
      assertPendingAndNotExpired(changeRequest);
      assertProofMatchesRequest(verifiedProof, changeRequest);
      await assertIndependentApprovalIfRequired(
        tx,
        changeRequest
      );

      const payee = await tx.payees.findForUpdate(
        changeRequest.resourceId,
        principal.tenantId
      );
      assertResourceVersion(payee, changeRequest.resourceVersion);
      assertSameDigest(
        changeRequest,
        decryptForExecution(changeRequest.commandEncrypted),
        payee,
        principal
      );

      // Re-evaluate against latest permissions and policy.
      await policy.assertCanCommitWithEvidence({
        subject: principal,
        resource: payee,
        action: changeRequest.action,
        request: changeRequest,
        proof: verifiedProof,
        transaction: tx
      });

      await tx.payees.applyBankChange(changeRequest);
      await tx.changeRequests.markConsumed(requestId);
      await tx.audit.appendBankChangeEvent(changeRequest);
      return { status: "COMPLETED" };
    }
  );
}
~~~

In this snippet, functions such as **stepUpVerifier.verifyHandle**, **consumeAndApplyAtomically**, **assertIndependentApprovalIfRequired**, and **policy.assertCanCommitWithEvidence** are conceptual interfaces; they must be fully implemented before production use. Real systems must verify that the proof has not been used for another transaction, meets the required authentication strength, is unexpired, is unrevoked, and satisfies recency under current policy.

A single write must **atomically consume the challenge and mutate data**, with concurrency control. If effects extend outside the database (sending funds, calling partners), use an idempotency key and appropriate event/outbox patterns to avoid duplicate execution on retry; you cannot rely on a single database transaction to roll back an externally dispatched command.

## 8. Step-up via authentication, approval, and temporary elevation

### 8.1. Additional authentication

When a session carries risk or initial authentication is not fresh enough, policy requires the user to re-authenticate using an appropriate method. Evidence from the authentication provider must show the **subject**, **method**, **timestamp**, and binding to the transaction if required.

For example: viewing reports may be allowed after normal login; when bulk-exporting data, the server requires strong authentication close to export time and continues checking export permissions on the dataset.

### 8.2. Independent approval (four-eyes / maker-checker)

For high-impact operations, policy may require:

1. An **initiator** with permission to propose the change.
2. An **approver** with permission to approve the specific resource type, tenant, and risk tier.
3. Both roles to be independent per policy; one person cannot self-approve their own request when separation of duties applies.
4. Approval bound to the submitted transaction content, version, and scope.
5. After editing transaction content, prior approvals become invalid; re-evaluation and re-approval are required.

Approval must not be treated as "transferring the approver's permissions to the initiator." At execution time, the system still checks the initiator's permissions and data scope as normal. Cases where the approver loses permissions before approval or before execution must be handled according to current policy.

### 8.3. Just-in-time elevation

Some environments require short-lived permissions to handle incidents or operations. Temporary grants should include:

- Specific subject, tenant, and specific resource/resource group.
- Minimal action set, business justification, and start/end timestamps.
- Step-up and/or approval conditions before activation.
- Revocation, expiration, and auditing capabilities; never convert into a permanent role.

**Step-up does not automatically create new permissions.** If policy supports JIT, creating a temporary grant must be an independent authoritative decision. MFA evidence only proves identity more strongly; it is insufficient to self-grant privileges.

## 9. Implementation mistakes that lead to bypass

| Vulnerability | Exploit scenario | Prevention |
| --- | --- | --- |
| **MFA success = valid permission** | Bob completes strong auth then edits another tenant's object | Check RBAC/ABAC, object permissions, and tenant before/after step-up |
| **UI-only protection** | Button hidden but commit API can be called directly | Server-side enforcement for every endpoint and job |
| **Challenge not bound to payload** | Confirms account A but final request switches to B | Bind digest, resource version, and action |
| **Challenge replay** | Resends same proof twice for duplicate execution | Single-use proof, atomic consumption, idempotency |
| **TOCTOU** | Permissions revoked after challenge creation | Re-check immediately before write |
| **Forged approval** | Client sends approved: true or approverId | Read approval state from trusted store; verify approver |
| **Self-approval** | One person both creates and approves transaction | Server-side separation-of-duties policy |
| **Skipping challenge on retry** | Background job retries with broad service account | Preserve full permission, transaction, and obligation bindings |
| **Session substitution** | Challenge from session A used in session B | Bind subject/session/tenant; define explicit session change policy |
| **IDOR/BOLA** | Replaces challengeId or requestId with someone else's | Check ownership/ACL on every access |
| **Recovery weaker than policy** | Bypasses passkey via easily hijacked email link | Recovery workflow with commensurate assurance and audit |
| **No attempt limiting** | Guessing codes or spamming approvals | Attempt limits, rate controls, appropriate lockouts, and monitoring |

Note especially: **reauthentication**, **consent**, and **approval** are three distinct types of evidence. Re-entering a password does not prove the user understood the amount, beneficiary, or policy. Approval from someone else does not fix the initiator's lack of baseline permission.

### Preventing content alteration between steps

Example:

~~~text
T1: Alice requests changing payout account to 123-456.
T2: Server creates challenge for exact account 123-456.
T3: Alice completes verification.
T4: Attacker modifies request body to 999-000 when calling commit.
T5: Server compares stored payload/digest and resource version.
T6: Content differs -> reject and require a new workflow.
~~~

On the commit API, it is best to accept only **requestId and verification evidence**; business data was already normalized and safely stored on the server when creating the request. If the client is allowed to resend the payload, you must strictly verify that the payload matches the confirmed content.

## 10. Error handling, user experience, and operations

Step-up must be clear so users know which operation they are confirming. The verification screen should display meaningful content: resource name, operation type, critical changes, and consequences. Avoid displaying full sensitive details to anyone who has not passed permission checks.

Situations requiring explicit handling contracts:

| State | Appropriate behavior |
| --- | --- |
| Not logged in or session expired | Require re-login |
| Insufficient permission on resource | Deny, do not create an escalation challenge |
| Permitted but missing step-up | Return business code requesting verification; guide next step |
| Challenge expired/already used | Deny; create a new request after checking permissions |
| Transaction altered after verification | Invalidate current evidence, require re-review and re-confirmation |
| Missing approval | Keep pending state, do not execute |
| Verification method unavailable | Refuse executing sensitive action or use an approved fallback |
| Policy service unresponsive | Fail closed; log error and support controlled retry |

HTTP status codes can be **401** for authentication required, **403** for unauthorized, **409** when resource versions conflict. Some systems return application-specific codes like **STEP_UP_REQUIRED** in the endpoint response. Document consistently so clients do not assume HTTP 200 from a verify endpoint grants permission for all operations.

Do not use error messages that disclose reports, objects, or tenants outside the user's permissions. When needed, return 404 for objects the user is not permitted to know exist, while server-side audit logs record the exact reason.

### Auditing and observability

For each critical decision, record appropriate fields:

- Actor ID, tenant ID, session/correlation ID; approver if applicable.
- Action, resource ID, requestId/challengeId, decision code, and reason.
- Step-up obligations, verified method/assurance level, timestamp.
- Creation/completion/expiration times, approval status, denied attempts.
- Policy version, resource version, commit outcome, and idempotency key.

Audit logs must have access control and tamper/deletion protections. Never log OTPs, passwords, private keys, raw auth tokens, or full account numbers. Monitor rates of failed, cancelled, reused challenges, denials due to permission changes, and abnormal bursts of high-risk requests.

## 11. Practice scenario: updating a vendor account

A multi-tenant system has the following components:

| Component | Initial data |
| --- | --- |
| Tenant T-A | Has vendor V42, initial payout account X |
| Alice | Finance Editor of T-A, allowed to edit V42 but not self-approve |
| Bob | Finance Approver of T-A, authorized to approve changes to V42 |
| Carol | Admin of T-B, has no permissions in T-A |
| Policy | Changing payout account requires a recent passkey; if high risk, another person must approve |

Alice submits a request to change V42's account from X to Y. The server checks tenant and permissions on V42 and creates request R100 with a digest of the change details; the system displays enough information for Alice to identify the transaction and requires a passkey. After Alice verifies, Bob reviews exact request R100 and approves it. The server re-checks permissions, V42's state, and the approved content before updating.

**Determine the server's decision** in these scenarios:

1. Alice completes passkey verification but lacks the mandatory approval.
2. Bob approves R100; Alice then changes account Y to Z while still using R100.
3. Carol learns requestId R100 and sends a commit request.
4. Alice has her edit permission on V42 revoked while Bob is approving.
5. Bob tries to approve a request that Bob himself initiated.
6. Alice sends the same commit request twice due to flaky networking.
7. V42 is modified by another administrator after R100 was created.

**Analysis answers:**

1. **Await approval / do not execute** because the mandatory obligation is not yet satisfied.
2. **Reject** because the transaction data does not match the verified and approved content.
3. **Reject** due to different tenant/subject and lack of permissions on the request, despite knowing the ID.
4. **Reject commit** upon re-checking current permissions; approval does not restore revoked permissions.
5. **Reject approval** if policy requires independent maker and checker.
6. **Execute only once**; the duplicate receives a safe idempotent response or is rejected because the challenge was consumed.
7. **Detect resource version mismatch**, re-evaluate, and require a new workflow if critical content changed.

### Essential test matrix

| Test case | Expected outcome |
| --- | --- |
| User without baseline permission calls initiate | Deny, no challenge issued |
| Cross-tenant user calls initiate/verify/approve/commit | Deny at every entry point |
| Permitted user without step-up calls commit | Does not execute |
| Proof has wrong method, subject, session, or is expired | Deny |
| Valid proof applied to a different action/resource | Deny |
| Payload or resourceVersion changed | Deny or restart |
| Valid evidence and approval, but permission recently revoked | Deny |
| Creator self-approves when prohibited | Deny |
| Two commit requests run concurrently | Only one change takes effect |
| Job retry or endpoint recall after completion | No duplicate execution |
| Policy service fails | Fail closed |
| Valid action with full permissions and obligations | Executes exactly once, audited |

Critical tests must run at the **API and storage layers**; merely testing whether the UI hides or shows a verification button does not prove enforcement. Build test data with at least two tenants and multiple user sessions to catch IDOR/BOLA and context confusion bugs.

## 12. Step-up authorization implementation checklist

- [ ] Classify risky actions by resource and actual impact.
- [ ] Verify authentication, tenant, RBAC/ABAC, and object-level permissions before creating a challenge.
- [ ] Policy clearly distinguishes ALLOW, DENY, and step-up/approval obligations.
- [ ] Select verification methods matching risk level; evidence is verified server-side.
- [ ] Bind challenges to subject, session, action, object, version, and transaction content.
- [ ] Enforce expiration, attempt limits, and single-use consumption; handle retries and concurrency.
- [ ] Every execution re-checks current permissions and context before mutating state.
- [ ] Independent approval verifies the right person, right permissions, and right transaction version.
- [ ] Never grant permanent permissions merely for completing MFA; JIT elevation has its own scope and TTL.
- [ ] Frontend, API, background workers, and internal services all respect policy obligations.
- [ ] Audit logs suffice to trace decisions without recording secrets or unnecessary sensitive data.
- [ ] Test cross-tenant access, payload tampering, replay, concurrent requests, permission revocation, and system failures.

**Key takeaway:** Step-up authorization is only meaningful when **baseline permissions are properly established**, additional conditions **bind to the protected transaction**, and the backend **re-verifies and executes safely**. Strong authentication, approvals, and temporary privileges serve distinct roles; each mechanism must be applied according to the high-risk action's specific policy.
