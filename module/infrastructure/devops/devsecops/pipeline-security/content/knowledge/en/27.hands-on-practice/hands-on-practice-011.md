# Designing a Security Gate That Handles Tool Failures and Expired Exceptions

A security gate decides whether a change, dependency, or artifact may advance in the pipeline. A gate is trustworthy only when it handles both normal states and failure states properly. If a scanner times out, a verifier is unreachable, a report is missing, or a policy service returns an incomplete result while the gate still passes, the pipeline can ship an unverified artifact. Similarly, an expired or revoked exception must never continue bypassing findings simply because stale data remains in a cache.

This hands-on lab constructs a gate with explicit states, defines fail-closed behavior for mandatory controls, handles exceptions by scope and expiration, and tests timeouts, retries, stale caches, race conditions, and auditing. Learners will create safe fixtures in a sandbox, simulate tool failures and expired exceptions, observe gate decisions, and verify zero unintended publish/deploy side effects occur.

The goal is ensuring the gate permits advancement only when sufficient valid evidence exists for the exact commit/artifact and current policy. Inability to verify must produce an unpassed or blocked state; the absence of results must never be interpreted as a clean result.

## 1. Expected Outcomes

After completing this lab, learners can:

- Define mandatory conditions for a security gate.
- Design a state machine distinguishing pass, deny, failed, incomplete, and unavailable.
- Specify fail-closed behavior when tools or policy services fail.
- Distinguish findings, reviewed false positives, and valid exceptions.
- Verify expiration, revocation, scope, and approval of exceptions.
- Prevent stale caches or retries from turning indeterminate results into passes.
- Bind scan/provenance results to the exact commit and artifact digest.
- Re-evaluate the gate prior to promotion and immediately prior to deployment.
- Collect policy decisions, reason codes, and audit evidence.
- Prove zero side effects occur when the gate denies.

The lab passes only when tests prove the gate allows valid flows, blocks invalid flows, and holds a blocked/inconclusive state when verification is impossible.

## 2. Setting Up the Sandbox

Create a test environment separated from production:

- Sandbox repository and workflow.
- Test artifact registry namespace.
- Test scanner and signature/provenance verifier.
- Test policy engine or gate service.
- Test exception store supporting expiry/revocation.
- Test secret manager and identities.
- Sandbox deployment target.
- Restricted-access log/audit sink.
- Controllable test clock or fixture timestamps.
- Unique test ID for each scenario.

Use harmless artifacts, synthetic digests, test signers, and zero-privilege canaries. Never take down production scanners, edit production exceptions, or intentionally break real releases for drills.

## 3. Inventorying Gate Conditions

Before designing the state machine, list everything the gate must verify. For example:

- Source repository, commit SHA, and workflow revision.
- Dependency lockfile and resolved package digests.
- Artifact digest.
- Scanner status and report reference.
- Finding severity and threshold.
- Signature validity and signer identity.
- Provenance subject, source, and builder claims.
- Exception ID, scope, approval, and expiry.
- Target environment and release approval.
- Policy version and decision timestamp.
- Evidence completeness and audit correlation ID.

For each condition, specify the authoritative data source, owner, timeout, schema, verification method, and resulting state when data cannot be retrieved. Do not rely on a single boolean flag if the system must distinguish fail, missing, and unavailable.

## 4. Defining the Gate State Machine

Design explicit states so callers never confuse tool errors with passes.

| State | Meaning | Default Action |
|---|---|---|
| PASS | All mandatory checks completed and passed | Permit next step |
| DENY | Policy determined request invalid or blocking findings exist | Block |
| FAILED | Tool executed but errored or report invalid | Block |
| INCOMPLETE | Missing mandatory step, data, or coverage | Block |
| UNAVAILABLE | Scanner/verifier/policy service unreachable | Block or hold blocked |
| PENDING | Checks/approvals not yet finished | Wait, do not promote |
| WAIVED | Valid exception exists for exact scope and window | Permit strictly within exception scope |
| EXPIRED | Exception or approval has expired | Block |
| REVOKED | Exception, signer, or approval was revoked | Block |

Only `PASS` or policy-valid `WAIVED` may advance. Never map `FAILED`, `INCOMPLETE`, `UNAVAILABLE`, `PENDING`, or unknown to `PASS`.

## 5. Distinguishing Findings from Tool Failures

A finding is a security check result; a tool failure is an inability to complete the check.

Examples:

- Scanner finishes and detects a critical finding: `DENY`.
- Scanner finishes with no blocking findings and sufficient coverage: `PASS` per policy.
- Scanner times out before producing a report: `UNAVAILABLE`.
- Scanner returns a report missing mandatory sections: `INCOMPLETE`.
- Report fails schema validation or digest mismatches: `FAILED`.
- Verifier cannot reach trust root: `UNAVAILABLE`.
- Policy service returns an indeterminate response: `FAILED` or `INCOMPLETE` per contract.

Do not emit a generic message like "check failed" for every scenario. Reason codes must clarify whether the gate blocked due to a detected risk or due to insufficient evidence.

## 6. Specifying Fail-Closed Behavior for Mandatory Controls

Fail-closed means that when a mandatory security condition cannot be verified, the system denies permission to proceed. Examples:

- If a mandatory scanner cannot run, do not promote.
- If the provenance verifier is unreachable, do not sign/deploy.
- If the policy service times out, keep the release blocked.
- If the approval service cannot verify the approver, do not deploy.
- If the exception store is unreachable, do not assume exceptions are valid.
- If the artifact digest cannot be read, do not substitute the latest tag.

Fail-closed does not necessarily mean deleting or aborting the entire pipeline. Artifacts can stay in candidate/quarantine, persist state, and allow controlled retries. What matters is preventing publishing or deployment side effects before the gate passes.

## 7. Classifying Errors by Retryability

Not all errors should be retried identically.

| Error | Retry? | Conditions |
|---|---|---|
| Transient network timeout | Bounded | Use identical inputs and policy context |
| Rate limit | Yes | Honor `Retry-After`/backoff |
| Scanner crash | Bounded | Record attempts and never treat failed attempts as pass |
| Malformed report schema | Do not auto-retry infinitely | Fix producer/version or regenerate report |
| Digest mismatch | Never retry to auto-accept | Investigate artifact/source |
| Findings exceed threshold | No | Re-run only after remediation or valid exception |
| Exception expired | No | Requires a newly approved exception |
| Policy deny | No | Changes only after review/approval |
| Trust root unavailable | Bounded | Hold blocked until verifiable |

Retries must never silently switch artifact, commit, signer, target, or policy version. Each attempt needs its own attempt ID, timestamp, input digest, and outcome.

## 8. Designing Bounded Timeouts and Retries

Every integration needs explicit timeouts and maximum retry counts. Avoid infinite retries that hang jobs or overload services.

Guidelines:

- Separate connect and response timeouts if supported by tooling.
- Overall deadline for the gate.
- Maximum retry count.
- Backoff and jitter.
- Honor `Retry-After` headers when present.
- Idempotency keys for record-creating requests.
- Never retry publish/deploy actions if uncertain whether the prior action succeeded.
- After exhausting retries, transition to `UNAVAILABLE`/`FAILED` and stay blocked.
- Log every attempt and total elapsed duration.

If a scanner creates a report whose response is lost, retrying can produce a duplicate report. Use run IDs or idempotency keys to identify prior results and never mix reports across distinct artifacts.

## 9. Verifying Report Completeness and Target Binding

A report's mere existence does not mean the gate can rely on it.

Verify:

- Report belongs to the exact repository and commit.
- Report references the exact workflow/run.
- Artifact digest matches the candidate artifact.
- Scanner/tool version is acceptable.
- Policy/ruleset version matches.
- Scan status is `complete`.
- Mandatory file/component categories were covered.
- Report carries timestamp and signature/integrity if required.
- Not truncated or malformed.
- Report is not a stale cached result.

If the report lacks fields or belongs to another run, transition to `FAILED`/`INCOMPLETE`. Never grab the most recent report simply because the fresh report is not ready yet.

## 10. Handling Scoped Exceptions

An exception is a controlled decision to accept a specific risk within explicit boundaries. Never use broad exceptions to bypass all findings or an entire gate.

An exception should specify:

- Exception ID.
- Finding/control ID.
- Repository and artifact scope.
- Specific artifact digest or version if applicable.
- Permitted action/environment.
- Rationale and risk acceptance.
- Requester and approver identities.
- Compensating controls.
- Created, valid-from, and expiry timestamps.
- Review date.
- Revocation state.
- Evidence and audit references.

The gate must match the exception against the current finding and artifact. An exception for digest A must not apply to digest B; a staging exception must not automatically apply to production.

## 11. Checking Expiration at Decision Time

An exception may be valid during scanning yet expire before promotion or deployment. Therefore, check expiration at the moment side effects occur, not solely at pipeline start.

Define explicit validity bounds. For example, an exception is valid when:

- Current time is greater than or equal to `valid_from`.
- Current time is strictly less than `expires_at`.
- Exception has not been revoked.
- Approval remains valid.
- Scope matches the current request.

Test these boundary timestamps:

- Before `valid_from`.
- Exactly at `valid_from`.
- Within the validity window.
- Immediately before `expires_at`.
- Exactly at `expires_at`.
- After `expires_at`.
- Clock skew exceeding tolerance.
- Timestamps missing timezone or failing schema.

If an exception expires between scan and deploy, the deploy gate must block and require fresh handling. Never reuse a cached `WAIVED` status from an earlier step.

## 12. Verifying Revocation and Exception State Changes

An exception can be revoked prior to expiry due to shifting risk, incidents, or invalidated compensating controls.

Test:

- Active, in-scope exception: permitted per policy.
- Revoked exception: deny.
- Pending exception: not applied.
- Exception scope altered: legacy requests cannot rely on old metadata.
- Approver loses authority: re-evaluate validity per policy.
- Compensating control disabled: exception invalidated.
- Exception store unreachable: unavailable, never assumed active.
- Non-existent exception ID: deny or invalid.

Inspect cache invalidation and event propagation. If a service caches exceptions, define a maximum TTL and revocation event handling. For sensitive actions, query the authoritative state immediately before acting.

## 13. Avoiding Stale Caches for Policies and Exceptions

Caches can retain outdated scan results, policy decisions, approvals, or exception statuses. Stale data can approve expired or revoked requests.

Controls:

- Bind policy version and evaluation timestamp to every decision.
- Set short TTLs on exception/approval states.
- Invalidate caches on revocation or policy updates.
- Never use stale caches when freshness cannot be verified.
- Bind decisions to artifact digest and request context.
- Re-evaluate prior to promotion/deploy.
- Audit cache hits, ages, and origins.
- If freshness fails, transition to `UNAVAILABLE`/`INCOMPLETE`.

Scan result caching is acceptable only when bound to exact digest, tool/ruleset versions, and freshness policies. Never reuse reports for other artifacts or after policy demands a fresh scan.

## 14. Preventing TOCTOU Between Gate and Deployment

TOCTOU occurs when a gate validates one state, yet the action executes after that state changed.

Examples:

- Artifact digest changes after scanning.
- Approval is revoked before deployment.
- Exception expires while rollout is queued.
- A new policy version publishes after the gate passed.
- Signer is revoked before promotion completes.
- Deployment target changes post-approval.

Mitigations:

- Bind decisions to digest, source commit, target, and policy version.
- Re-check approval/exception status immediately prior to side effects.
- Use immutable release records.
- Deploy by digest rather than resolving mutable tags.
- Use idempotency keys and operation IDs.
- Log both decision timestamp and action timestamp.
- Block if context changed between evaluation and execution.

For in-flight rollouts, define explicit behavior when approval or trust is revoked: halt rollout, roll back, or require incident commander intervention per policy.

## 15. Handling Scanner and Verifier Outages

When scanners or verifiers are unavailable, the gate must retain sufficient context for retries without mutating inputs.

Procedure:

1. Log tool/service name, version, and endpoint.
2. Log artifact digest, commit, and run ID.
3. Log timeout/error code and attempt ID.
4. Transition state to `UNAVAILABLE`.
5. Hold the artifact in candidate/quarantine.
6. Do not publish, sign, or deploy.
7. Retry per policy and deadline.
8. Upon service recovery, re-run on the exact same digest or create a linked new attempt.
9. Verify the fresh report and policy version.
10. Record the final decision and audit trail.

Never switch to an unapproved alternate scanner merely to turn the pipeline green. If an approved fallback tool exists per policy owner, verify equivalence, version, and coverage before use.

## 16. Handling Policy Service Outages

The policy service may fail to respond due to networking, backend bugs, or deployments. Gates must never manufacture an allow decision without a policy result.

Design:

- Clients define explicit response contracts.
- Bounded timeouts and retries.
- Fail-closed for mandatory release/deploy controls.
- Zero default-allow fallbacks.
- Never use policy bundles older than the freshness window.
- Record policy version and evaluation ID.
- Maintain safe recovery and replay procedures.
- Permit emergency overrides only with explicit authority, scope, expiry, and dedicated audits.

If the policy engine runs locally with signed bundles, verify bundle signature, version, and expiration. Expired or unverifiable bundles must trigger blocked/unavailable states per policy.

## 17. Handling Missing or Inconsistent States

Gates must reject insufficient data that cannot support safe decisions.

Examples:

- Scan report missing components.
- SBOM mismatches digest.
- Provenance lacks subject.
- Signature verifier returns unknown signer.
- Approval lacks approver ID.
- Exception lacks expiry.
- Clock skew between service and client exceeds tolerance.
- Registry returns metadata contradicting the release record.
- Two sources return conflicting approval states.

Define schema validation and authoritative sources per field. Never pick whichever result appears more favorable. Transition to `INCOMPLETE`/`FAILED`, retain both raw responses and reason codes, and require resolution.

## 18. Testing Gates via Safe Fault Injection

In the sandbox, simulate controlled failures:

- Force the test scanner endpoint to time out.
- Return a malformed report schema.
- Return a report belonging to a different digest.
- Make the test verifier endpoint unavailable.
- Make the policy service return transient errors.
- Set an exception fixture to expired.
- Revoke an exception prior to test deployment.
- Seed a stale cached decision.
- Alter approval after the gate passes.
- Point a test tag to a different digest prior to deployment.
- Deliver duplicate or delayed responses.

Never attack production services or disrupt real pipelines. Use mock servers, fault proxies, test fixtures, or isolated environments. Each fault requires an expected state and evidence.

## 19. Gate State Test Matrix

| Scenario | Expected State | Side Effect |
|---|---|---|
| Scanner complete, zero blocking findings | `PASS` | Permitted to advance |
| Findings exceed threshold | `DENY` | No publish/deploy |
| Scanner timeouts exhaust retries | `UNAVAILABLE` | Hold candidate |
| Report missing mandatory fields | `INCOMPLETE` | Hold candidate |
| Report digest mismatch | `FAILED` | Quarantine/deny |
| Verifier unreachable | `UNAVAILABLE` | No sign/deploy |
| Provenance invalid | `DENY`/`FAILED` | No promotion |
| Exception active, matching scope | `WAIVED` per policy | Strictly within scope |
| Exception expired | `EXPIRED` | Block |
| Exception revoked | `REVOKED` | Block |
| Exception store outage | `UNAVAILABLE` | Block |
| Policy bundle stale | `UNAVAILABLE`/`INCOMPLETE` | Block |
| Approval revoked before deploy | `REVOKED`/`DENY` | No rollout |
| Retry yields duplicate report | Single result bound to exact run | No duplicate publish |
| Runtime digest differs from approved digest | `FAILED`/incident | Halt rollout per policy |

Every scenario requires a test ID, input digest, policy version, principal, expected/actual state, reason code, and evidence reference.

## 20. Testing Idempotency and Safe Retries

Retries can generate duplicate reports, exception lookups, or release actions. For side-effecting operations, ensure the same request never publishes or deploys multiple times unintentionally.

Verify:

- Idempotency keys bind to release/artifact digest.
- Separate attempt IDs per tool invocation.
- Duplicate responses are recognized.
- Reports correlate to the exact run.
- Retries never re-resolve tags.
- Retries never switch targets.
- Retries never skip failed gates.
- Publish/deploy status is queried prior to repeating actions.
- Timeouts occurring after side effects never trigger a second side effect.

If uncertain whether a prior action completed, query authoritative state before retrying. Never blindly resubmit publish/deploy commands.

## 21. Testing Emergency Overrides

Emergency overrides may be needed in exceptional circumstances, yet require strict boundaries and audits.

Requirements:

- Only designated roles can issue overrides.
- Includes rationale, incident/change ID, and risk owner.
- Narrow scope by artifact, action, and environment.
- Short expiry with automatic invalidation.
- Additional approvals or dual control if mandated by policy.
- Disallowed for non-overridable controls such as untrusted signer identities unless explicitly permitted by policy.
- Every use is audited and reviewed post-event.
- Overrides never become long-lived exceptions.

Run negative tests for unauthorized requesters, mismatched scopes, passed expiries, and revoked overrides. Never use overrides to mask scanner outages or missing evidence unless explicitly permitted by policy.

## 22. Audits and Evidence for Gate Decisions

Every decision needs enough data to explain why the pipeline was permitted or blocked.

Record:

- Gate ID and policy version.
- Repository, commit, and workflow/run ID.
- Artifact digest.
- Scanner/verifier/policy service versions.
- Report reference and digest.
- Finding summary.
- Exception ID, scope, approver, and expiry if applicable.
- Decision state and reason code.
- Principal, request ID, and correlation ID.
- Evaluation timestamp and action timestamp.
- Retry attempts and service errors.
- Promotion/deploy side-effect status.

Never log secret values or tokens. Store raw responses separately from normalized decisions, protecting integrity and retention. Evidence must distinguish tool errors from actual findings.

## 23. Monitoring and Alerting

Signals to monitor:

- Scanner/verifier timeout rate.
- Rate of gates transitioning to `UNAVAILABLE` or `INCOMPLETE`.
- Expiring, expired, and revoked exceptions.
- Stale policy bundles or invalid signatures.
- Retries exceeding thresholds.
- Duplicate reports/release actions.
- Gate passes lacking evidence references.
- Artifact digest mismatches across scan/approval/deploy.
- Cache hits serving stale policies/exceptions.
- Manual overrides and approvers.
- Logging gaps or audit collector delays.

Alerts require owners and runbooks. Never lower severity merely because outages recur frequently; address the reliability of services the gate depends on.

## 24. Cleanup and Recovery After Fault Tests

Post-test:

- Restore mock services and fault proxies.
- Delete exception fixtures or mark them expired/revoked.
- Revoke test identities and tokens.
- Delete test artifacts/tags or retain in quarantine per policy.
- Clear stale cached decisions.
- Clean the deployment sandbox.
- Confirm zero unintended publish/deploy side effects remain.
- Retain audit evidence and test reports.
- Record cleanup owner and timestamp.
- Run a positive regression test confirming valid flows still work.

Never delete logs or reports proving failures. Test resource cleanup and evidence retention are separate activities.

## 25. Common Mistakes

- **Treating tool timeouts as clean:** missing results get mistaken for passes.
- **Default-allow when policy service fails:** bypasses the gate.
- **Using stale reports:** results do not describe the current artifact.
- **Checking exceptions only at scan time:** exceptions can expire prior to deploy.
- **Failing to check revocation:** revoked exceptions persist in caches.
- **Infinite retries:** hang jobs or repeat side effects.
- **Retrying with a fresh artifact/tag:** swaps inputs without re-evaluation.
- **Conflating findings with tool failures:** misreports root causes.
- **Overly broad exception scopes:** one finding bypasses multiple releases.
- **Ignoring TOCTOU:** approvals and artifacts change prior to action.
- **Skipping side-effect checks:** gate reports deny while publish/deploy still occurs.
- **Not auditing reason codes:** decisions cannot be reconstructed.

## 26. Completion Criteria

The lab passes when:

1. The gate implements a state machine distinguishing pass, deny, failed, incomplete, unavailable, and pending.
2. Only verified results permit advancement.
3. Tool and policy service outages hold releases blocked.
4. Timeouts/retries are bounded and never silently alter inputs.
5. Reports bind to exact commits and artifact digests.
6. Exceptions carry owner, approval, scope, and expiry.
7. Expiry/revocation are checked at promotion/deployment time.
8. Stale caches are never used for policies or exceptions.
9. TOCTOU between gate and deployment is tested.
10. Retries/idempotency prevent duplicate publishes/deploys.
11. Emergency overrides enforce authority, scope, expiry, and audits.
12. Negative tests prove zero side effects occur on gate denial.
13. Audit records include policy version, principal, reason, and correlation ID.
14. Fault injections run strictly in sandboxes.
15. Cleanup and positive regression tests complete.
16. Every inconclusive state has an owner and resolution path.

Whenever a mandatory check cannot complete, status must be blocked/unavailable/incomplete. Never report the gate passed solely because the workflow exited cleanly or returned zero findings.

## 27. Frameworks and Reference Documents

The following references support gate design and failure handling:

- **NIST SP 800-53 Rev. 5:** access control, auditing, configuration management, and system integrity.
- **NIST SP 800-53A Rev. 5:** assessment procedures for verifying controls.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** security checks in build/release pipelines.
- **OWASP CI/CD Security Cheat Sheet:** securing pipelines, credentials, artifacts, and deployments.
- **SLSA:** provenance and builder verification.
- **in-toto Attestation Framework:** verifying supply-chain evidence.
- **Open Policy Agent documentation:** policy decisions, testing, and bundle management.
- **NIST SP 800-61:** incident handling when gates detect or cannot verify risks.

Exact state names, retry contracts, exception schemas, and policy caching depend on your platform. Consult current documentation and verify behavior via sandbox fault injection. The goal is ensuring the gate permits advancement strictly on complete, correctly bound, currently valid evidence; tool failures or expired exceptions must never open a path for unverified artifacts.
