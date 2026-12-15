# Account recovery approval: verifying ownership before reissuing credentials

> **Chapter:** Account recovery
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — mastering secure password storage and verification against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, cost tuning, hash upgrades, and securing login flows.
>
> **Lesson objective:** Distinguish a **recovery approval decision** from resetting a password; build risk- and evidence-based review policies, limit insider privilege abuse, counter social engineering, issue time-bound recovery grants, and execute atomic, auditable credential updates.

## 1. What is recovery approval?

**Account recovery** is the process of restoring account control when an owner cannot use normal login methods—such as losing a password, passkey device, MFA authenticator, or access to a communication channel. Unlike an authenticated password change, a recovery requester may **be unable to prove identity using existing credentials**.

**Recovery approval** is the controlled determination that a recovery request's evidence and conditions **satisfy policy**, permitting the system to issue a **restricted recovery grant**. That grant may be a single-use random reset token, a narrowly scoped recovery session, or a step enabling a new credential after supplemental checks.

Key point: **approval does not mean automatic login, handing a new password to support staff, or unlocking every protective layer**. An approved decision must bind to:

- **Target account** and exact action, e.g., password reset only.
- **Evidence** verified through an approved workflow.
- **Policy, risk tier, approver role**, and decision timestamp.
- **Validity window**, single-use restriction, and binding to credential state.
- **Audit trail** for traceability without storing passwords or raw tokens.

If users still control a registered recovery channel and risk is low, most of the workflow can be automated. When multiple factors are lost, takeover is suspected, or accounts are privileged, the decision may require **stronger verification and multiple independent approvers**. Humans are not inherently superior security controls: support agents can also be deceived, make mistakes, or abuse privileges.

### Distinguishing four commonly conflated operations

| Activity | Primary evidence | Permitted outcome |
| --- | --- | --- |
| **Password change** | Valid session, current password verification, or policy step-up. | Compute new password hash and enforce session policy. |
| **Routine password reset** | Control over registered recovery channel, valid token. | Reset password via random, bounded, single-use token. |
| **Approval-required account recovery** | Combination of independent evidence, risk evaluation, and policy decision. | **Issue a restricted recovery grant**, not immediate full access. |
| **Recovery investigation/rejection** | Insufficient, inconsistent evidence or takeover risk. | No credential change; move request to needs-evidence or rejected state. |

## 2. Threat model: the requester may not be the account owner

The hardest challenge in approval is that **the true owner and an impersonator can both present superficially plausible details**.

Several scenarios:

1. An attacker knows the victim's email, phone number, birth date, or public details and asks support to bypass MFA.
2. The mailbox is compromised, so routine email confirmation is **no longer independent evidence**.
3. SIM was ported/swapped or the SMS-receiving device is no longer in the owner's hands.
4. A highly privileged support agent creates or approves a request for an account they intend to hijack.
5. Two support staff collude, or an approver is phished and an adversary uses their admin session to approve.
6. An older valid approval expires yet gets replayed after the owner already changed their password.
7. An actor floods requests to pressure support into lowering standards to clear a backlog.

The **security goal** is not simply adding more steps. Every step must contribute **meaningful evidence** independent of potentially compromised sources, or ensure no single individual can unilaterally grant high-risk recovery authority.

### Strong evidence does not mean lots of personal info

Questions like "date of birth?", "pet's name?", or "last four digits of phone number?" are facts that can be leaked, bought, guessed, or scraped from social media. Never rely on **knowledge-based authentication (KBA)** independently to approve high-risk recovery rights.

Stronger evidence typically includes:

- Pre-issued random **recovery codes**, kept privately and single-use.
- Possession of a **previously bound authenticator/recovery method** still trusted by the system.
- An identity verification step defined under an identity-proofing model and real regulatory needs, backed by anti-fraud controls.
- **Pre-registered independent communication channels** verified not to share the suspected compromised factor.
- Dedicated organizational procedures with in-person checks and **maker-checker** when no safe self-service path remains.

ID photos or video calls **do not automatically guarantee the right person**. They carry spoofing, deepfake, data-leak, and privacy risks, and should be used only with proper legal basis, data protection, and verification procedures.

## 3. Risk-tiered approval policies

A sound policy predefines **what conditions suffice for approval**, who may decide, and when to refuse. Never let staff arbitrarily relax standards to move faster.

| Illustrative risk tier | Example situation | Review conditions | Post-approval authority |
| --- | --- | --- | --- |
| **Low** | Forgot password while keeping a trusted verified recovery channel. | Automated reset-token validation and anti-abuse policy checks. | Single-use password-reset token with short TTL. |
| **Medium** | MFA unusable while keeping pre-bound independent proof. | Additional verification, risk-signal checks, and potential review. | Bounded recovery grant and security notification. |
| **High** | Lost password/MFA, suspected compromised email, recent phone change. | Stronger identity proofing, takeover checks, qualified staff, possibly **two independent approvals**. | Tightly restricted grant, policy waiting period, session controls. |
| **Critical** | Admin, financial, org-owner accounts, suspected insider threat. | Specialized policy, multi-role independent approvals, verification over managed channels. | Never restore full privileges by default; may require dedicated workflow. |

This is an **illustrative matrix**, not a legal mandate or standard applicable to all organizations. An account holding highly sensitive data may require high protection even when a request looks routine.

An approval rule set should be data-driven:

~~~text
risk_tier
policy_version
required_evidence_types
required_approver_roles
required_approval_count
independent_approver_groups
max_review_age
approved_grant_ttl
cooldown_or_hold_if_needed
session_revocation_policy
~~~

Policy values must be determined by a **trusted backend**, never accepted from the request body. If risk rises during a waiting period, never proceed under a weaker policy while ignoring the new state; re-evaluate under rules.

### Approval decisions must be separated from gut feelings

Approval records should capture a **reason code**, verified evidence types, policy version, approver, and timestamp—never just a note reading "Spoke with user, seemed legit." At the same time, do not turn audit logs into storage for raw ID documents, passwords, or recovery secrets.

When evidence is insufficient, the safe choice may be **denying, delaying, or guiding toward a stronger verification flow**. Never skip steps because a requester applies pressure, cites executive rank, or declares an emergency.

## 4. Role separation and the maker-checker principle

**Maker-checker** separates **creating a request or collecting a case file** from **making the approval decision**. High-risk accounts may require **two independent approvers** or distinct functional groups.

Example roles:

| Role | Permitted | Prohibited |
| --- | --- | --- |
| **Requester** | Initiates recovery case, supplies evidence via appropriate channel. | Alters review conclusions or claims admin privileges via request token. |
| **Support maker** | Logs request and performs preliminary checklist checks. | Approves requests they created when policy forbids it. |
| **Approver** | Inspects permitted evidence, approves/rejects using admin MFA. | Approves own account or uses another role to bypass conflicts of interest. |
| **Security reviewer** | Reviews high-risk cases, advises or gives independent approval. | Directly edits hash state or bypasses standard audit trails. |
| **Recovery executor** | Issues time-bound grant once approvals pass, or completes valid reset. | Issues grants for unapproved or expired requests. |
| **Auditor** | Views logs and decisions with read-only access. | Approves cases or reads raw tokens/passwords unnecessarily. |

**Separating people** is pointless if all roles share one admin account or secret. Approvers need individual identities, strong authentication (preferring phishing-resistant methods where possible), least privilege, and managed sessions.

### Preventing self-approval and duplicate approvers

At both application and database layers, ensure:

- Request creators cannot self-approve when policy mandates independence.
- One approver cannot be counted twice on the same request.
- Two admin accounts belonging to **the same human** cannot count as two independent approvers when policy requires distinct individuals.
- An approver cannot approve an account they own/administer if that creates a conflict of interest.
- If policy demands two distinct **functional groups**, two people from the same group are insufficient.
- All approver role/policy changes carry an audit trail and never apply retroactively to legitimize bad decisions.

Quorum rules (like two approvals) are safe only alongside **independent verification and anti-compromise controls on admin accounts**. Quorum does not replace proving the requester owns the account.

## 5. Approval request lifecycle

Never use a single `approved=true` flag, as it cannot represent requests needing more evidence, expired, cancelled, or consumed grants.

~~~mermaid
stateDiagram-v2
    [*] --> PendingReview: Create request and validate input
    PendingReview --> NeedsEvidence: Insufficient evidence
    NeedsEvidence --> PendingReview: Valid evidence added
    PendingReview --> Rejected: Fails policy
    PendingReview --> Approved: Sufficient evidence and quorum
    PendingReview --> Expired: Review window elapsed
    NeedsEvidence --> Expired: Timed out
    Approved --> Completed: Valid grant consumed once
    Approved --> Cancelled: Request withdrawn / risk detected
    Approved --> Expired: Grant expired
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Completed --> [*]
~~~

**Approved** is a **conditional, time-bound** decision, not a permanent license to modify the account. Every execution must check:

1. Request matches the target account and approved action.
2. Current state is **approved**, not cancelled/expired/completed.
3. Approval/grant lifetime has not elapsed.
4. Evidence and approver quorum remain valid under applicable policy.
5. **Password revision or recovery epoch** has not changed in a way that invalidates the grant.
6. Server-issued grant matches purpose, is unexpired, and has never been used.
7. Account status is not locked under a rule forbidding recovery.

If a user changes their password through a valid channel while a recovery case remains pending, the system must invalidate or re-evaluate the stale case per policy. Never let yesterday's decision overwrite a freshly changed password.

## 6. Evidence, privacy, and delivery channels

Recovery case files can hold data more sensitive than login credentials: identity documents, contact numbers, activity logs, and internal notes. Collect only **necessary data** under valid legal/policy grounds, restricting viewers and retention periods.

Principles:

- **Publicly leaked data** is context at best, never strong proof of ownership.
- Evidence from **the same channel suspected of compromise** cannot count as multiple independent factors.
- Recovery codes must be random, safely stored, **single-use**, and revoked upon use.
- Contact users through channels established **before the incident** if still trustworthy; never arbitrarily send tokens to a new email/phone supplied by the requester.
- Staff should view only a **decision-sufficient summary**, without exposing plaintext passwords, session tokens, or full documents to everyone.
- Raw documents, if retained, must be encrypted, access-controlled, retention/deletion-managed, and protected against unnecessary downloads.
- On rejection, notify the requester appropriately **without exposing exact scoring rules or secret metadata** that would aid bypassing future checks.

### Notification is not authorization

The system may send a warning—"An account recovery request was made"—to old contact channels, yet a warning email **is not a reset token**. If email is compromised, sending a notice can still help investigations, though it **must never be treated as authenticating the recipient**.

Once approval completes, action tokens must be delivered over a **channel confirmed safe by policy**. If no such channel exists, require supplemental proofing or deliver access through an equivalent-assurance process; never hand reset links casually to anyone calling the helpdesk.

## 7. Storage design for requests, approvals, and grants

An illustrative PostgreSQL design separates three entities:

- **recovery_requests:** case file and decision state.
- **recovery_approvals:** who approved/rejected and under which policy basis.
- **recovery_grants:** time-bound, single-use action tokens created only after conditions pass.

~~~sql
CREATE TABLE recovery_requests (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id),
    requested_action TEXT NOT NULL CHECK (
        requested_action IN ('password_reset')
    ),
    status TEXT NOT NULL CHECK (
        status IN (
            'pending_review', 'needs_evidence', 'approved',
            'rejected', 'cancelled', 'expired', 'completed'
        )
    ),
    policy_version TEXT NOT NULL,
    risk_tier TEXT NOT NULL,
    required_approvals INTEGER NOT NULL CHECK (required_approvals >= 1),
    password_revision_at_request BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_expires_at TIMESTAMPTZ NOT NULL,
    approved_until TIMESTAMPTZ NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE recovery_approvals (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES recovery_requests(id),
    approver_id UUID NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject')),
    role_at_decision TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (request_id, approver_id)
);

CREATE TABLE recovery_grants (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE REFERENCES recovery_requests(id),
    user_id UUID NOT NULL REFERENCES users(id),
    purpose TEXT NOT NULL CHECK (purpose = 'password_reset'),
    token_digest BYTEA NOT NULL UNIQUE,
    issued_password_revision BIGINT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL
);
~~~

This is a **teaching model** and omits complete outbox, audit, evidence vault, tenant, permission, or retention tables. In production, enforce integrity between `request.user_id` and `grant.user_id` (e.g., via composite keys/constraints or trusted transactional code), and add role/quorum enforcement in the policy layer.

### Why separate the grant table?

**An approval record must not be a bearer credential.** Clicking "Approve" must not let anyone holding a request ID automatically reset a password. The server mints a grant only once policy passes, then delivers a **high-entropy random token** to the approved channel.

To store grants:

- Generate the token with a CSPRNG, e.g., **32 random bytes**.
- Store the token's digest (or HMAC per design), **never the raw token**.
- Bind the token to request ID, user ID, `password_reset` purpose, expiry, and `password_revision`.
- Revoke after use; revoke early if the request is cancelled, the account changes password, or risk emerges.
- If a worker must deliver the token, write an **AEAD-encrypted outbox payload** in the same transaction that issues the grant, keeping keys outside the DB and controlling worker privileges. Never log/queue plaintext tokens.

A SHA-256 digest can work for storing a **256-bit random token** for matching, since tokens are not human-memorized. **Never use SHA-256(password) to store passwords:** passwords can be guessed offline and need Argon2id or a dedicated password hashing algorithm with salts and work factors.

## 8. Atomic approvals and preventing race conditions

Two approvers can click approve nearly simultaneously. A request could also be **cancelled** right as someone approves, or the account's password could just have been changed. Checking state first and updating unconditionally later can mint grants for invalid cases.

**Approach:** wrap all decision-mutating steps in a transaction. Establish a **serialization point** per user or request with consistent lock ordering.

~~~text
BEGIN TRANSACTION
    lock user by id
    lock recovery_request by id
    re-verify status, expiry, policy, password_revision
    verify approver, conflict of interest, role, and MFA
    insert approval (unique request + approver)
    re-read approval set inside transaction
    if quorum and required evidence types are met:
        set request.status = approved, approved_until = ...
        create recovery_grant once, token_digest + expiry
        write protected outbox event + decision audit
    if not yet met:
        save approval and audit only, request remains pending
COMMIT
~~~

Conditions hold accurately only when orchestration **checks affected row counts** and enforces real transactions. If any step fails, **ROLLBACK everything**, leaving no inconsistent approval/decision/grant.

### Illustrative decision SQL (not a standalone script)

~~~sql
BEGIN;

-- After resolving user_id by request_id at routing step:
SELECT id, password_revision, status
FROM users
WHERE id = :user_id
FOR UPDATE;

SELECT id, user_id, status, policy_version, risk_tier,
       required_approvals, password_revision_at_request,
       review_expires_at, version
FROM recovery_requests
WHERE id = :request_id AND user_id = :user_id
FOR UPDATE;

-- Application must verify:
-- status = 'pending_review'
-- review_expires_at > decision timestamp
-- current revision matches or re-evaluation policy applies
-- approver holds active permissions, valid MFA/step-up, no conflict of interest
-- evidence policy satisfied; otherwise ROLLBACK.

INSERT INTO recovery_approvals (
    id, request_id, approver_id, decision,
    role_at_decision, policy_version, reason_code
)
VALUES (
    :approval_id, :request_id, :approver_id, 'approve',
    :role, :policy_version, :reason_code
);

-- Read and evaluate quorum from independent approvers,
-- not merely COUNT(*) if policy mandates distinct groups/roles.
SELECT approver_id, role_at_decision, decision
FROM recovery_approvals
WHERE request_id = :request_id;

-- If policy met: UPDATE request with expected version,
-- INSERT grant once and outbox. Otherwise keep pending.
-- COMMIT ONLY when all checks and writes succeed.

COMMIT;
~~~

**Note on policy CHECKs:** With two mandatory approver groups, `COUNT(*) = 2` is **insufficient** if both belong to an invalid/same group; a policy engine must verify roles, independence, and verification data. `UNIQUE (request_id, approver_id)` stops one ID from clicking twice, yet cannot detect two admin accounts held by one person. The IAM system and authorization policy must enforce that.

### Never issue two grants due to callback retries

Notification providers, gateways, or browsers can retry. Ensure:

- `request.status`, `version`, and `password_revision` are checked inside the transaction.
- `UNIQUE` constraint on `request_id` in **recovery_grants** if each request permits at most one grant.
- No token is sent if the transaction rolls back.
- Decouple event IDs and idempotency from tokens so network errors do not accidentally regenerate/reissue tokens.
- If approval committed but the response dropped, fetch stored state; never interpret a retried request as a fresh approval.

## 9. Approval orchestration pseudocode

This pseudocode focuses on **controlled decision-making**, without implementing the full framework or identity proofing:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class DecisionResult:
    status: str


def approve_recovery(request_id, approver, policy, repo):
    # Prior: approver signed into admin session,
    # completed step-up/MFA, and passed rate limits.
    require_admin_step_up(approver)

    # Lookup routes locks ONLY; it does NOT decide authorization.
    user_id = repo.lookup_request_user_id(request_id)
    if user_id is None:
        return DecisionResult("not_available")

    with repo.transaction() as tx:
        user = tx.lock_user_for_update(user_id)
        request = tx.lock_request_for_update(request_id, user_id)

        if (
            user is None
            or request is None
            or request.status != "pending_review"
            or request.review_expired()
            or request.password_revision_at_request
               != user.password_revision
        ):
            tx.rollback()
            return DecisionResult("not_available")

        # Never accept risk_tier or required_approvals from the client.
        # Evaluate role, conflict of interest, evidence, and policy
        # from the latest server-side state.
        if not policy.can_approve(approver, user, request):
            tx.rollback()
            return DecisionResult("not_available")

        # Unique(request_id, approver_id) prevents duplicate inserts.
        tx.add_approval(
            request_id=request.id,
            approver_id=approver.id,
            reason_code="evidence_verified",
            policy_version=policy.version,
        )

        approvals = tx.list_approvals(request.id)
        if policy.quorum_and_evidence_satisfied(
            request, approvals, user
        ):
            # Called at most once per request; inside the same TX:
            # - request -> approved with approved_until
            # - create random grant with digest and TTL
            # - write encrypted outbox event for verified channel
            # - write secure audit
            tx.approve_and_issue_recovery_grant(request, user)
            return DecisionResult("approved")

        tx.record_approval_audit(request.id)
        return DecisionResult("awaiting_other_approvers")
~~~

**Scope limitations of this example:** This is pseudocode using hypothetical APIs such as `require_admin_step_up` and `repo.transaction`, not a standalone runnable program. It is sound only if the transaction manager commits cleanly on block exit, all validation helpers read in-transaction state, and `approve_and_issue_recovery_grant` guarantees tokens are never emitted outside protected storage/audit/outbox mechanisms. In real deployments, keep passwords/tokens/raw evidence out of every logger and follow notification protocols.

The rejection branch should not leak policy details or refusal reasons to an unverified requester. Staff with audit privileges can inspect reason codes via authenticated channels.

## 10. Post-approval: issuing grants and setting a new password safely

**Approval does not finish recovery.** Once criteria are satisfied, the server creates a **short-lived, single-use grant** for the exact account and sends it over a verified recovery channel. The user must prove possession of the grant at execution time. Grants **must never be used directly as full login sessions**.

Execution flow:

~~~mermaid
flowchart TD
    A["Review meets policy and quorum"] --> B["Issue random grant, store digest, expiry"]
    B --> C["Worker delivers grant via verified recovery channel"]
    C --> D["User submits grant + new password over TLS"]
    D --> E["Validate token, rate limit, and password policy"]
    E --> F["Argon2id hash new password with fresh salt"]
    F --> G["BEGIN short transaction"]
    G --> H["Lock user then recovery request/grant"]
    H --> I{"Approval/grant/revision still valid?"}
    I -- "No" --> J["ROLLBACK; safe rejection"]
    I -- "Yes" --> K["Replace credential, increment revision/epoch"]
    K --> L["Consume grant + complete request + revoke other grants"]
    L --> M["Write audit/outbox, COMMIT"]
    M --> N["Revoke sessions per policy; security notification"]
~~~

### Password hashing in the execution step

Hash the new password with **Argon2id**, or an approved password hashing algorithm, using a fresh random salt and costs benchmarked on the target system. Python example using `argon2-cffi`:

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def new_credential_from_recovery(new_password: str) -> str:
    # Call only after password validation, rate limiting, and preliminary
    # checks that the grant exists and is not rejected.
    # The library generates a fresh random salt per hash call.
    return hasher.hash(new_password)
~~~

Costs above are illustrative, **not fixed thresholds for every application**. Argon2id uses substantial CPU/RAM, so bound concurrent hashing requests. Hashing should happen **outside the short DB transaction** to avoid holding locks while the KDF runs; then re-verify all grant permissions **inside the transaction**.

The old hash might be bcrypt, scrypt, or PBKDF2; recovery does not need the old password once **recovery rights are thoroughly verified via an independent workflow**. The new hash must be computed **directly from the new password**, never from a legacy digest. If using a pepper, apply the current pepper design and store the corresponding pepper version in the same transaction; never expose the pepper inside the database.

### Guaranteeing tokens are never reused

Bind the following operations **atomically inside one transaction**:

1. Lock user, request, and grant in a consistent order.
2. Verify the request is approved, unexpired, the grant matches purpose and is **unconsumed/unrevoked**, and `password_revision` matches issuance.
3. Update `scheme`/`hash`/`pepper_version`/`revision` for the new credential.
4. Consume the grant, mark the request completed, and revoke other unused grants/reset tokens for the user per policy.
5. Increment the session epoch or record appropriate session-revocation commands; write audits and outbox events without passwords/tokens.
6. COMMIT. If any check or write fails, ROLLBACK everything.

If you **update the hash and commit** first and delete the grant afterward, the process could crash in between, leaving the grant reusable. That is a severe bug. Token consumption and credential replacement must share the same transaction boundary or a distributed mechanism enforcing equivalent invariants.

## 11. Approval workflows and session policy

A successful approval normally requires unauthorized-event detection and session handling:

| Component | Rule to decide |
| --- | --- |
| **Active sessions** | Revoke or demand reauthentication per risk; in takeover scenarios prioritize blocking old sessions. |
| **Refresh tokens** | Revoke/rotate old tokens; do not merely swap the password hash. |
| **Self-contained JWTs** | Changing the password **does not auto-invalidate signed JWTs**; use short TTLs, session versions, or proper revocation mechanisms. |
| **MFA/passkeys** | If recovery replaces a factor, require a separate re-enrollment flow; never strip all MFA automatically. |
| **Registered channels** | Notify security events across trusted channels; avoid sending grants to channels suspected of compromise. |
| **API keys or org keys** | Evaluate separately; password resets do not implicitly revoke all independent credentials. |
| **Audit/incident response** | Record events, policy versions, and approver IDs; monitor anomalies without logging secrets. |

**Approved authority must be minimally scoped.** For instance, `password_reset` authority does not implicitly permit changing email, adding new MFA methods, transferring org ownership, or disabling anti-fraud controls.

Never claim "logged out of all devices" if the system merely enqueued revocation messages to another session store without execution confirmation.

## 12. Cases requiring rejection or escalation

| Situation | Safe response |
| --- | --- |
| Requester knows only public profile info. | Do not treat as sufficient proof; demand stronger verification methods. |
| Recovery email is suspected compromised. | Never send grants to that email merely because it sits in the DB. |
| Approver approves a case they created or their own account. | Reject decision, log audit, and route to an independent approver. |
| Two approvals come from one person via two admin accounts. | Do not count as independent if policy demands two distinct humans. |
| Request expired/cancelled when approval callback arrives late. | Reject; mint no grant. |
| Account just changed password after recovery case opened. | Check revision/epoch; revoke or mandate re-evaluation. |
| Approvals meet count yet lack a mandatory role/group. | Keep pending; never issue grant. |
| No independent trusted channel remains. | Do not downgrade by sending tokens to a requester-supplied channel; use approved proofing workflow. |
| Signs of customer-support attacks or staff coercion. | Pause, escalate to security, and preserve safe evidence/audits. |
| Hash library or secret manager fails. | Fail closed; never store plaintext or drop pepper "to meet SLAs." |
| Recovery approved yet grant already consumed earlier. | Disallow reuse; require a new flow if needed. |
| App loses connection right at COMMIT. | Query transaction state by ID/grant before retrying; never blindly re-grant. |

**High-risk approvals need a governed exception path** for truly extraordinary incidents, yet exception paths also require explicit permissions, policy-retained evidence, expirations, and audits. "Break-glass" does not mean an admin bypassing every check unnoticed.

## 13. Auditing, metrics, and security testing

Audit trails must answer **who, when, under what policy, for which account, and based on which evidence types** a decision was made. Events to store in tamper-resistant channels:

- Recovery request created, evidence requested, evidence verified, risk tier changed.
- Review approval/rejection with approver ID, role, policy version, and reason code.
- Approval quorum reached, grant issued, delivered (if known), expired, revoked, or consumed.
- Credential changed, password revision/session epoch updated, session revocation requested/applied.
- Attempts to self-approve, duplicate approvals, role mismatches, conflicts of interest, or out-of-window actions.

**Never store** passwords, raw reset tokens, token-bearing URLs, pepper keys, or full identity documents in general audit logs. For evidence vaults, log a reference ID and enforce retention, encryption, and least-privilege viewing. People with log-read permissions must not automatically hold account-reset rights.

### Metrics to track

- Approval wait time by risk tier; pending/rejected/approved/expired rates.
- Escalation and missing-evidence rates; requests cancelled due to credential revision changes.
- Blocked self-approvals, anomalous activity from one approver, grants issued unused.
- Outbox/notification failures, remaining grant lifetimes, attempts against consumed tokens.
- Argon2id latency and resource usage during resets; post-recovery failed logins or risk events.

Metrics must never become targets pressuring staff to boost **approval rates** by lowering verification rigor.

### Minimum test matrix

| Scenario | Expected outcome |
| --- | --- |
| Valid request, sufficient evidence, authorized approver. | Record decision/audit; transition to approved per policy once quorum passes. |
| Insufficient approvers or missing required group. | Remains pending; no grant created. |
| Maker self-approves, two accounts of one person, or duplicate approval. | Blocked; does not advance quorum. |
| Expired/rejected/cancelled request. | Rejects late approvals; mints no grant. |
| Password changed mid-review. | Revision mismatch triggers re-evaluation or case invalidation. |
| Two approvers click final approval simultaneously. | Only one `approved` transition and at most one grant per request. |
| Response lost immediately after approval COMMIT. | Retry resolves stored state; no second grant created. |
| Approvals met yet delivery channel untrusted. | Never sends token to suspected compromised channel; escalates per policy. |
| Grant token wrong purpose/expired/revoked/consumed. | Does not reset credential. |
| Two requests redeem the same grant concurrently. | At most one password change succeeds. |
| Two older grants for the same user from earlier requests. | After one successful reset, remaining grant fails via revocation/revision. |
| Argon2id computes hash but execution transaction rolls back. | Old credential stays intact; grant remains unconsumed. |
| Password reset commits yet notification fails. | New credential takes effect; outbox can retry post-commit. |
| Account has active old sessions/JWTs. | Revoked per policy via session epoch/revocation; never claim revoked if not executed. |
| Privileged account or suspected takeover. | Applies elevated policy; never lowers review rigor. |

## 14. Practical scenario and checklist

A systems operator loses their MFA phone and cannot remember their password. Their work email is also suspected of unauthorized access. They ask support to "drop MFA and send a password reset link right now" due to an urgent incident.

**Do not:** merely ask for name, birth date, and phone number on file; send a reset token to the suspected compromised email; or let the call handler unilaterally approve and set a password for the caller. That turns support into a bypass around login controls.

**Suitable approval workflow:**

1. Create a recovery request in `pending_review`, resolving the target account and high risk tier per policy.
2. Require pre-established independent evidence or policy-defined identity proofing, **never relying solely on the suspected breached email**.
3. Support logs the evidence; one or more appropriately authorized independent approvers review it. Never use shared admin accounts.
4. If evidence is lacking, keep pending or deny; if quorum passes, record a time-bound approval in a transaction and mint a restricted recovery grant.
5. Deliver the grant via a confirmed secure channel or equivalent process; keep tokens out of logs and support screens visible to unrelated viewers.
6. User sets a new password. Server computes an Argon2id hash with a **fresh salt**, then transactionally swaps credentials, consumes the grant, revokes old grants, and increments `password_revision`/`session_epoch`.
7. Execute session revocation policy and re-enroll MFA through a **separate controlled workflow**; emit security alerts post-commit.
8. Audit approval authority, grant issuance, and remaining active sessions/devices, with an incident path if impersonation is discovered.

### Recovery approval checklist

1. **Account and action** are accurately resolved; requesters cannot choose their own policy or risk tier.
2. **Evidence is strong and suited** to the credential-loss scenario; never rely solely on KBA or suspected compromised channels.
3. **Individual approver identities, strong MFA, least privilege**; maker-checker/two-person integrity by risk tier.
4. **No self-approval, double-counting, or conflicts of interest**; full auditing of decisions and policy versions.
5. Requests have a **state machine, expiration, cancellation, and `password_revision` binding**; approvals never last indefinitely.
6. Decisions and grant issuance occur **inside a transaction**, preventing races between two approvers and retries.
7. Grants are **high-entropy bearer tokens**, single-use, short-lived, strictly for `password_reset`—never login sessions.
8. Tokens travel solely via **trusted verified recovery channels**, storing digests/HMACs and zero raw tokens in logs/DB.
9. New passwords are **hashed directly with Argon2id or an approved algorithm** using a fresh salt and benchmarked cost, never stored in plaintext.
10. Credential change + token consumption + revocation + revision write **atomically**, paired with clear session/refresh-token policies.
11. Anti-enumeration, rate limiting, concurrent hash-job caps, fail-closed errors, and secret-free notifications are enforced.
12. Sensitive evidence is protected, audits have defined retention, and security teams can detect anomalous approvals.

**Key takeaway:** Recovery approval is a **decision about ownership and risk**, not a button to bypass passwords/MFA. A secure design combines trustworthy evidence, independent approval roles, explicit states and lifetimes, narrowly scoped grants, race-proof transactions, and fresh salted/cost-tuned password hashes. The workflow succeeds only when legitimate users regain access without creating a takeover path easier to exploit than normal login.

**References:** [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106). Always align implementations with actual organizational identity, compliance, and privacy policies.
