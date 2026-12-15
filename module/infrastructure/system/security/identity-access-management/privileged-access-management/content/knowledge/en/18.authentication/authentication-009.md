# Authentication failure — Handling authentication failures in PAM

## 1. What does an authentication failure mean?

In Privileged Access Management (PAM), an **authentication failure** is a situation where an authentication step fails to produce valid identity evidence required by the system.

For example:

- A user enters an incorrect password.
- An MFA challenge is rejected or not completed.
- A certificate fails policy checks.
- A token is invalid or not intended for the receiving service.
- PAM does not receive a trustworthy result from the IdP before timing out.
- A gateway uses outdated credentials to authenticate to a target system.

These cases are not all alike. An incorrect password differs from an unresponsive authentication service. Someone who authenticates successfully yet lacks permissions is also not an authentication failure.

Good handling must meet three goals:

1. Never grant privileged access without mandatory authentication evidence.
2. Never let a minor failure turn into mass account lockouts or prolonged outages.
3. Retain enough evidence to distinguish user errors, operational errors, and suspicious behavior.

A UI "login failed" message may intentionally stay simple to limit information disclosure. Internally, however, handling should not lump every cause into one generic error and retry endlessly.

## 2. Distinguishing authentication, authorization, and unknown states

### 2.1. Authentication answers whether identity is proven

For example, an IdP returns an invalid-password result or a certificate fails verification. The system lacks grounds to confirm identity under the required mechanism.

An account name submitted by the client is only a claimed identity. Before authentication succeeds, do not record it as though the person behind that name is known for certain to have made the attempt.

### 2.2. Authorization answers what may be done

Someone may have authenticated validly yet:

- Lacks a role to open a session.
- Lacks approval from the system owner.
- Has an expired request.
- Uses a device failing authorization conditions.
- Targets a resource outside approved scope.

This is an authorization denial or unmet access condition. Calling all of these "wrong password" makes users needlessly change secrets and sends operations teams investigating the wrong layer.

### 2.3. Timeouts do not prove credentials are wrong

If PAM receives no response from the IdP, the outcome is that authentication could not be determined within the allowed timeout. That alone proves neither that the password is right nor wrong.

Distinguish:

| Internal outcome | Meaning | Handling direction |
|---|---|---|
| Evidence rejected | Verification mechanism returned failure | Deny permissions; handle per cause and policy |
| Incomplete | User did not complete required step | Expire challenge or allow continuation within defined bounds |
| Dependency unavailable | Unable to verify due to service or connectivity error | Do not treat as success; handle dependency failure |
| Authentication succeeded, authorization denied | Identity proven yet request is not permitted | Address roles, approvals, or relevant conditions |
| Access outcome unknown | A permission-granting operation may have occurred without confirmation | Reconcile actual state before concluding |

These labels are a classification model, not mandatory error codes for a specific product.

If source systems do not provide trustworthy detail, preserve an appropriate "unknown" state rather than guessing a specific cause.

## 3. Identifying where in the PAM chain the failure occurred

An access flow can traverse multiple authentication boundaries:

~~~text
Operator
    → IdP or verifier
    → PAM portal
    → API or authorization service
    → gateway
    → target system
~~~

Each hop has its own identity, credentials, and lifecycle.

### 3.1. User logging into the portal

Causes may involve passwords, account status, MFA, login sessions, or federation mechanisms. If login has not succeeded, do not create a high-assurance session just to let the user "in first and authenticate later."

Any limited session for completing registration or challenges, if present, must stay clearly separated from sessions authorized for privileged operations.

### 3.2. Step-up for sensitive actions

A user may hold a valid portal session yet fail to complete fresh authentication for credential checkout or policy changes.

In this case:

- Do not execute the action requiring step-up.
- Do not mark the failed challenge as having satisfied MFA.
- Do not automatically expand permissions of the existing session.
- Whether to terminate the entire session depends on risk and policy.

One mistyped OTP does not necessarily have to terminate all low-sensitivity session functions. Conversely, account-compromise signals may warrant broader revocation.

### 3.3. Portal verifying IdP evidence

Errors may involve issuer, audience, signature, validity period, flow state, or assurance level.

Do not fix by accepting all issuers, skipping audience checks, or trusting a browser-submitted field. These are identity verification boundaries, not optional details to drop to reduce errors.

When the portal creates a cookie does not prove the user just performed MFA. When authentication freshness is required, use appropriate evidence from a trusted source.

### 3.4. Gateway authenticating to target systems

A user may have logged into PAM and received approval, yet the gateway still fails when using credentials on the target.

Causes may include:

- Vault credentials out of sync with the target system.
- Target account locked or disabled.
- Certificates, keys, or trust policies no longer suitable.
- Target login mechanism changed.
- Connectivity never reached the authentication step.
- Target system enforces additional conditions.

Do not ask the user to change their portal password when the error actually lies with a technical account on the target.

### 3.5. Workload authenticating to a vault or API

A workload may use tokens, certificates, or machine identities. Failed credential renewal can trigger retry loops, lock accounts, or generate heavy load.

Design behavior when new credentials cannot be obtained: bound retries, respect existing credential limits, and never switch to an unmanaged shared administrative secret.

## 4. Categorizing causes for proper handling

| Cause category | Example | What to inspect |
|---|---|---|
| Invalid auth data | Wrong password, invalid OTP | Trustworthy response from verifier; do not log secrets |
| Identity state | Account locked, disabled, no longer eligible | Identity management source and change reason |
| Credential lifecycle | Expired, revoked, stale secret | Credential version, issuance or change schedule |
| Unmet MFA | Challenge expired, user declined, insufficient method | Authentication result and context |
| Federation or token | Wrong audience, invalid signature, stale session | Trust configuration, verification keys, and protocol conditions |
| Certificate | Untrusted chain, wrong profile, expired | Trust store, time, and status policy |
| Infrastructure | Timeout, DNS, connectivity, service failure | Blast radius and dependency health |
| Config or deployment | Endpoint change, wrong environment mapping | Recent changes and configuration diffs |
| Suspicious behavior | Multiple accounts probed, unexpected pushes | Event patterns and related investigation data |

Classification can shift as further evidence arrives. A string of "credential rejected" events could stem from an outdated script after password rotation rather than an attack. An error assumed to be a user typo could also indicate unauthorized credential tampering.

Do not diagnose solely from browser messages. Cross-check events at the component performing the verification.

## 5. Handling principles: never turn errors into permissions

### 5.1. No mandatory evidence, no new permissions

When authentication fails or remains unverified, the flow must generally block:

- Creating new privileged sessions.
- Elevating privilege levels.
- Checking out credentials.
- Approving or modifying policies requiring corresponding authentication.
- Extending permissions based on an absent authentication result.

A status flag like `mfa_failed` must never flip to `mfa_completed` merely to advance a workflow.

### 5.2. Existing sessions require separate policy

An IdP outage does not by itself imply all existing sessions are invalid. Nor does it permit keeping sessions alive indefinitely.

Define:

- Which sessions may continue running until a defined limit.
- Which actions require fresh authentication and must be blocked.
- When errors or risk signals force session revocation.
- How expired or invalidated tokens are handled.
- How target sessions and associated JIT permissions are terminated.

If a refresh fails, do not extend the old token automatically. Whether existing tokens or sessions can still be used must depend on current status and policy, not a desire to avoid disruption.

### 5.3. Do not automatically downgrade assurance

Inappropriate reactions include:

- Falling back to password-only if MFA errors.
- Assuming a certificate is unrevoked if status cannot be checked.
- Letting everyone use a full-privilege local account if federation fails.
- Using a hardcoded fallback password in a script if the vault fails to return credentials.
- Trusting stale data indefinitely if role checks time out.

If break-glass is needed, it must be a pre-prepared route with separate identity, activation conditions, scope, time limit, and evidence. A service error does not create authority to use a fallback path.

## 6. Retries, rate limits, and account lockouts

### 6.1. Not every error should be retried

| Result type | Approach |
|---|---|
| Password explicitly rejected | Do not repeatedly resubmit the same secret |
| Invalid OTP or used challenge | Do not replay the same evidence as a recovery tactic |
| Account disabled | Do not retry hoping to bypass account state |
| Expired or untrusted certificate | Fix root cause; do not retry endlessly |
| Transient connectivity error | May retry boundedly if operation and protocol allow |
| Timeout after state-changing operation | Reconcile or use proper idempotency before resending |
| Widespread dependency outage | Shed load, apply limits, and monitor recovery |

Transport-layer retries must be distinguished from a fresh authentication attempt. Otherwise, one login click can be retried across multiple layers and turn into many failed attempts.

### 6.2. Backoff and jitter for transient errors

For retryable errors, apply:

- Maximum attempt count.
- Maximum total wait time.
- Increasing backoff intervals.
- Jitter so clients do not retry simultaneously.
- Per-service or task-group retry budgets.
- Circuit breakers when dependencies are unstable.

Circuit breakers protect systems from futile load; they do not verify identities on behalf of the IdP. When a circuit is open, the outcome must never turn into allow.

Do not use retries to dodge rejection conditions. An authentication mechanism requiring a fresh challenge must follow the challenge lifecycle rather than arbitrarily replaying old evidence.

### 6.3. Rate limiting needs multiple dimensions

Rate limiting solely by IP can impact an entire office behind NAT while distributed sources still make many attempts. Rate limiting solely by account can be abused to lock out legitimate administrators.

Combine signals across:

- Claimed identity.
- Connection source identified across trusted boundaries.
- Device or session if present.
- Challenge type.
- Service and account sets.
- System-wide failure patterns.

Thresholds must be chosen based on risk and observed behavior. No single lockout number fits every PAM deployment.

### 6.4. Account lockouts can also cause denial of service

Someone without a password can still trigger lockouts if the system lets continuous attempts hit critical accounts. Balance anti-enumeration/brute-force protection with operational resilience.

Options may include delays, risk-based throttling, requiring stronger authentication mechanisms, or conditional lockouts. Every option needs a controlled recovery path.

Do not unlock an account simply because someone called claiming to be an administrator. Verify identity, check the cause, and look for signs of compromise before restoring access.

### 6.5. Shared technical accounts have broad blast radius

If multiple PAM sessions share one target account, a misconfigured retrying script can lock out access for many people.

Coordinate retries, monitor account status, and retain the ability to halt the failing source. Long-term, individual identities and short-lived credentials reduce impact where supported by the system.

## 7. Designing messages and recovery experiences

### 7.1. External messages and internal reasons

Public messages should not become an account enumeration tool. For example, avoid returning two distinct messages confirming whether an account exists.

However, users still need safe next steps:

~~~text
Unable to complete authentication.
Check the method being used or contact support.
Reference ID: AUTH-REF-2841
~~~

Once trusted context exists, more specific guidance can be displayed per policy. Do not let disclosure limits turn into a dead-end UI with no path to resolution.

Reference IDs should not contain passwords, tokens, or sensitive account data.

### 7.2. Never ask for secrets to troubleshoot

Support teams must not ask users to:

- Send passwords.
- Read out active OTPs.
- Screenshot recovery codes.
- Send private keys.
- Forward login cookies or tokens.
- Approve a push notification they did not initiate.

Timestamps, reference IDs, method used, and symptom descriptions can be requested. Diagnostic data must be scoped, access-controlled, and scrubbed of secrets.

### 7.3. Authenticator recovery is a separate process

If a user loses their method, verify identity via an approved channel. Enrolling a new factor is a change capable of creating persistent access.

The process should govern:

- Who holds authority to verify and decide.
- Which old factors must be disabled.
- Which sessions or tokens must be revoked.
- Scope and duration of any temporary exception.
- Post-change notifications and evidence.

An old SSO session or self-asserted email alone is insufficient to waive recovery controls.

## 8. Observing and recording evidence without leaking secrets

### 8.1. Separate events per hop

An event can include:

| Field | Purpose |
|---|---|
| Event ID and correlation ID | Link flows across portal, IdP, gateway, and target |
| Component, stage | Identify who is verifying whom |
| Trustworthy timestamp | Determine order, windows, and latency |
| Claimed identity | Support correlation; mark unverified when appropriate |
| Authenticated principal if any | Distinguish from client-sent strings |
| Method type | Password, certificate, federation, or other mechanism |
| Outcome and reason class | Rejected, incomplete, dependency error, or undetermined |
| Relevant policy or config | Support correlating changes |
| Throttling or lockout state | Explain control impact |
| Follow-up handling outcome | Retry, block, escalate to support, or revoke |

Source IPs are trustworthy only along configured proxy chains. Do not trust source headers settable by clients.

User-submitted data must be sanitized to avoid log injection or breaking log structure. Bound lengths and never treat self-asserted account names as identity proof.

### 8.2. Secret-redacted event example

~~~json
{
  "event": "authentication_attempt",
  "reference": "AUTH-REF-2841",
  "correlation_id": "corr-example-481",
  "component": "pam-gateway",
  "stage": "target-authentication",
  "claimed_target_account_ref": "managed-account-72",
  "authenticated_operator_ref": "engineer-17",
  "target_ref": "application-host-02",
  "outcome": "rejected",
  "reason_class": "credential-not-accepted",
  "credential_version_ref": "version-18",
  "automatic_retry": false
}
~~~

The example does not claim "wrong password" if the target system only indicates the credential was not accepted. The specific cause requires additional evidence.

Identifiers may still be sensitive data. Using reference IDs does not automatically anonymize data; appropriate read permissions and retention policies are still needed.

### 8.3. Prevent diagnostic logs from exposing secrets

Secrets can appear in:

- Request bodies.
- Authorization headers.
- URLs.
- Stack traces or exception messages.
- Protocol debug outputs.
- Support bundles or screenshots.

Do not protect only primary application logs while neglecting proxy, agent, and error-collection logs. Verify masking or redaction across the entire path involved.

## 9. Impact-scoped diagnostic runbook

### 9.1. Step 1: identify hop and timestamp

Collect the reference ID, timestamp, system, and action. Determine whether failure occurred at portal login, step-up, credential issuance, or target authentication.

Correlate events sharing the same correlation ID if available. Do not assume every error appearing after clicking "Connect" is a password error.

### 9.2. Step 2: assess scope

Useful questions:

- Is one person failing or many?
- Is one method failing or all?
- Is one target system failing or many?
- Is only production failing or other environments too?
- Did errors start after a specific change?
- Are retries, account lockouts, or timeouts spiking?

Errors affecting many people and resources simultaneously usually point to checking shared dependencies. Errors affecting a single account may point to identity or credential lifecycles, though evidence must still be verified.

### 9.3. Step 3: inspect authoritative verification sources

Check account status, change history, MFA results, certificate profiles, or IdP logs at the exact layer.

If the protocol returns only a generic reason, do not speculate details. Target system operators may be needed to assist verification.

Do not repeatedly test on production accounts just to "see if it works this time," especially when lockout limits apply.

### 9.4. Step 4: stop cascading failure agents

If a job or agent uses stale credentials, throttle or stop its retry loop per operational procedures. When multiple retry layers exist, locate the coordinating layer rather than merely raising timeouts.

During widespread dependency failures, apply prepared load-shedding mechanisms. Do not move all users onto a shared backup account.

### 9.5. Step 5: remediate according to cause

For example:

- Wrong or stale credential: reconcile via credential management, verify result.
- Locked account: verify cause and identity before unlocking.
- Lost MFA device: use controlled recovery path.
- Certificate error: address time, chain, profile, or lifecycle accordingly.
- Federation error: restore accurate trust configuration.
- Dependency outage: repair service or invoke properly authorized emergency path.

Do not "fix" by removing the security check that produced a legitimate rejection.

### 9.6. Step 6: verify and close

After remediation, confirm:

- Valid flows operate within expected scope.
- Invalid cases remain blocked.
- No ongoing retry storms or repeated lockouts.
- Temporary exceptions have expired.
- No excess permissions or sessions remain from remediation steps.
- Evidence and root cause are recorded.

One successful login is insufficient to conclude the issue is resolved if a source using old credentials keeps running.

## 10. Three real-world scenarios

### 10.1. Vault credentials out of sync with target system

A password rotation completed on the target, yet vault state did not update properly. Users log into PAM and receive approval normally, then the gateway fails authentication.

Handling:

1. Identify failure at the gateway-to-target hop.
2. Prevent repeated retries from locking the account.
3. Cross-check credential change events and active versions.
4. Use an authorized credential reconciliation or recovery workflow.
5. Verify through controlled means without printing passwords to logs.
6. Inspect other processes still using the old version.
7. Confirm operation and preserve evidence.

Do not resolve by telling everyone to use another admin account outside PAM. If an emergency path is needed, use the prepared route.

### 10.2. MFA service unresponsive

Multiple people hit timeouts during step-up. The portal remains operational, yet no fresh MFA evidence is available for sensitive actions.

Handling:

- Keep actions requiring fresh MFA unexecuted.
- Distinguish timeouts from user-rejected MFA.
- Reduce synchronous retries to avoid adding load.
- Check dependencies and monitoring channels.
- Handle existing sessions per defined policy.
- Use break-glass only for qualifying cases; do not let everyone log in with passwords alone.

When service recovers, inspect stale challenges, exceptions, and incomplete requests. Do not automatically replay all previously queued sensitive actions without checking whether they are still valid.

### 10.3. Multiple failures followed by a success

An account shows a series of failures followed by a successful login and credential checkout.

This is a signal warranting review, not conclusive proof of takeover. Check:

- Whether the user confirms those attempts.
- Whether source, device, or method changed.
- Whether any push notifications occurred that the user did not initiate.
- Whether recovery or authenticator additions happened immediately prior.
- Whether post-login actions match approved requests.
- Whether any credentials or sessions should be revoked to bound risk.

If compromise is indicated, changing the password alone may be insufficient. Assess sessions, tokens, authentication factors, and target permissions.

## 11. Unknown state in distributed systems

A connection error can happen after the receiver executes an operation but before the sender receives the response.

For example, an authorization service creates a temporary entitlement, yet the gateway times out waiting for the response. If the portal reports "no permissions granted" and recreates the request, duplicate or untracked permissions can arise.

Distinguish:

~~~text
AUTHENTICATION_REJECTED
    Authentication evidence rejected per trustworthy result.

AUTHENTICATION_UNAVAILABLE
    Required verification result not obtained within timeout.

ACCESS_OUTCOME_UNKNOWN
    Unknown whether the permission grant or opening operation completed.
~~~

For unknown outcomes:

- Preserve request identifiers end-to-end.
- Use idempotency or appropriate duplicate-prevention mechanisms for stateful operations.
- Reconcile actual state on the receiving system.
- Do not mark as revoked without verification results.
- Do not allow retries to create extra permissions beyond the request.
- Track until a clear state is reached.

Idempotency does not mean an OTP can be reused across multiple sessions or actions. Authentication evidence lifecycles and business-operation consistency are two separate design concerns.

## 12. Illustrative policy and logic

The following configuration is a design-discussion model, not syntax for a specific product:

~~~yaml
authentication_failure_handling:
  normal_access:
    grant_on_rejected_evidence: false
    grant_on_unknown_authentication_result: false
    downgrade_required_assurance_on_error: false

  retries:
    rejected_evidence: "no-automatic-replay"
    transient_dependency_errors: "bounded-with-backoff-and-jitter"
    uncertain_stateful_outcome: "reconcile-before-repeat"

  protection:
    rate_limit_multiple_dimensions: true
    monitor_account_lockout_side_effects: true
    coordinate_shared_target_account_retries: true

  sessions:
    failed_step_up_does_not_elevate: true
    enforce_existing_expiry: true
    risk_based_revocation: true

  evidence:
    distinguish_claimed_and_verified_identity: true
    correlate_authentication_hops: true
    exclude_reusable_secrets: true

  emergency:
    route: "separately-authorized-break-glass"
    automatic_password_only_fallback: false
~~~

Pseudocode:

~~~text
handle_authentication_result(result, operation):
    record_sanitized_result(result, operation.reference)

    if result.is_verified_success:
        return evaluate_authorization_and_current_conditions(operation)

    if result.is_rejected:
        update_attempt_controls_using_trusted_context()
        do_not_execute_privileged_operation()
        return generic_failure_with_reference()

    if result.is_incomplete:
        keep_only_the_permitted_challenge_state()
        do_not_execute_privileged_operation()
        return continuation_or_expiry_according_to_policy()

    if result.is_dependency_error:
        apply_bounded_retry_only_if_safe_and_allowed()
        do_not_treat_error_as_success()
        return unavailable_with_reference()

    preserve_unknown_outcome_for_reconciliation()
    do_not_assume_access_was_never_created()
    return controlled_pending_or_failure_state()
~~~

This is conceptual logic. Protocol mapping, session management, evidence checking, and concurrency handling must use appropriate components. Never put a catch-all block returning "success" when an authentication library throws an error.

## 13. Detection and operational metrics

Patterns worth investigating include:

- Multiple attempts on one account from multiple sources.
- One source attempting multiple accounts.
- Sudden timeout spikes on the same dependency.
- Multiple target accounts locked after credential rotation.
- Repeatedly rejected MFA challenges.
- Prolonged failures followed by unusual privileged actions.
- Logins via fallback paths immediately after normal flow errors.
- Authentication failures dropping abruptly after a change that weakens checks.

Track separately:

| Metric | What it helps observe |
|---|---|
| Rejection rate by method and hop | Detect misconfigurations or stale credentials |
| Timeout and dependency error rate | Separate availability issues from wrong credentials |
| Locked accounts and affected users | Assess control side effects |
| Retries per operation | Detect load amplification |
| Recovery time and recurring failures | Evaluate remediation quality |
| Permissions with unknown outcome | Detect reconciliation gaps |
| Break-glass usage tied to auth failures | Check necessity and potential abuse |
| Events missing evidence or containing sensitive data | Assess observability quality |

Do not set a goal of "reducing all failures to zero" by weakening authentication. Valid rejections are part of protection. Reduce unnecessary failures while preserving the ability to block invalid access.

## 14. Verification before operations

Testing should use authorized identities, resources, and scope, and verify recovery after every test.

| Test case | Required outcome |
|---|---|
| Wrong password | No permissions granted; message does not over-disclose information |
| Non-existent account | Does not become an identity enumeration path via unnecessary responses |
| Disabled account | Cannot obtain new grants through an out-of-policy path |
| Wrong, expired, or used OTP | Fails MFA condition |
| User declines push | Action requiring MFA does not execute |
| Step-up failure in portal session | No elevation; session handled per policy |
| IdP or MFA service timeout | Does not automatically downgrade authentication level |
| Invalid certificate or token | Checks are not bypassed to continue |
| Gateway uses stale credentials | Retries bounded and exact hop identifiable |
| Multiple clients retrying concurrently | Does not create unbounded load loops |
| One source tries to trigger account lockout | Controlled and handled per policy |
| Grant operation times out after receiver processed | Reconciled; no duplicate permissions created |
| Client header or state spoofing auth outcome | Not trusted as server-side evidence |
| Error thrown inside authentication library | Does not fall into a default allow branch |
| API, CLI, or local login paths | Do not become bypass routes around equivalent controls |
| Central logging unavailable | Bounded collection and handling per design |
| Post-incident recovery completed | Exceptions expired; excess permissions and sessions handled |
| Inspect diagnostic data | No passwords, OTPs, private keys, or reusable tokens present |

Handling authentication failures in PAM is more than showing an error message. Systems must preserve trust boundaries, classify results by evidence, prevent retries and lockouts from causing cascading impact, and track any permissions that may have been created through to a deterministic state.
