# Distinguishing Fail-Open, Fail-Closed, and Handling Tool Failures

CI/CD pipelines depend on many tools to verify source, dependencies, artifacts, and deployment environments. Scanners check vulnerabilities; secret detectors find exposed credentials; verifiers validate signatures and provenance; policy engines govern release permissions; registries serve packages; identity providers issue workload tokens. Any tool in this chain can time out, lose connectivity, return incomplete results, or be compromised.

When a tool fails, the pipeline must follow a pre-designed decision. **Fail-open** lets the flow continue when a check cannot execute. **Fail-closed** denies the action or holds the flow without granting permissions until the check completes. Both options carry trade-offs: fail-open can introduce unverified artifacts into trusted environments; fail-closed can disrupt releases during supporting-service outages.

Do not pick one mode for every tool and stage. Classify each dependency by risk, identify the protected action, evidence criticality, wait limits, eligibility of cached evidence, exception workflows, and authorized owners. For sensitive actions such as signing releases, publishing artifacts, issuing production credentials, or deploying, missing verification must be treated as unmet prerequisites. For advisory checks that do not cross a trust boundary, pipelines may proceed within an approved scope while explicitly recording the missing data.

This lesson explains how to distinguish fail-open from fail-closed, design behavior when scanners or supporting services fail, control retries/circuit breakers, use recent evidence safely, handle emergency exceptions, record audits, and test failure scenarios.

## Learning Objectives

After this lesson, learners will be able to:

- Explain fail-open, fail-closed, and fail-safe in the CI/CD context.
- Identify affected actions, assets, and trust boundaries when a tool fails.
- Distinguish technical errors, negative results, incomplete results, and compromise indicators.
- Build a handling matrix by criticality and risk for each tool.
- Design bounded retries, timeouts, circuit breakers, and fallbacks.
- Assess when stored evidence remains fresh enough to reuse.
- Handle failures across scanners, registries, identity providers, policy engines, and signing services.
- Design emergency exceptions with scope, expiration, approvals, and auditing.
- Prevent error states from being erroneously mapped to passes.
- Test fail-open, fail-closed, partial results, recovery, and bypass paths.

## 1. Concepts of Fail-Open and Fail-Closed

### Fail-open

Fail-open permits an action to proceed when a check or enforcement component cannot produce a result. For instance, a scanner is unreachable so the workflow skips scanning and still publishes the artifact.

Fail-open may be acceptable for non-mandatory checks once the organization has assessed risk and constrained scope. For example, an unavailable supplemental advisory feed might drop advisory enrichment while mandatory gates continue operating. However, never default to fail-open for artifact verification, provenance, signatures, access control, or production release conditions.

The primary risk is confusing "no result" with "no issue." A scanner returning zero findings because it failed to run does not mean the artifact is clean.

### Fail-closed

Fail-closed denies an action or withholds permissions when a mandatory check cannot complete or cannot verify results. For instance, if a verifier cannot reach the trust root, the release gate withholds signing/publish credentials.

Fail-closed protects trust boundaries because missing evidence is never treated as passing. The pipeline may pause for tool recovery, or block when handling deadlines expire or integrity is suspect.

Fail-closed does not necessarily mean terminating the entire workflow immediately. It can pause, perform bounded retries, or await approval; what matters is that the protected action does not execute until safety conditions are proven.

### Fail-safe and fail-secure

These two concepts are closely related to fail-closed but differ in focus:

- **Fail-safe:** on failure, the system transitions to a state that reduces the chance of harm.
- **Fail-secure:** on failure, access or sensitive actions are denied unless verification succeeds.

In pipelines, fail-secure typically governs credential issuance, publishing, signing, promotion, and deployment. Fail-safe can govern rollout controls—for instance, halting deployment expansion when health checks return indeterminate status.

### No single mode fits every step

| Scenario | Typical handling | Rationale |
|---|---|---|
| Signature/provenance verifier fails before release | Fail-closed | Cannot prove origin and integrity |
| Mandatory secret scanner fails to run | Fail-closed or pause | No proof source/artifact was scanned |
| Supplemental advisory feed fails while mandatory sources work | Conditional fail-open | Missing supplemental data, not core checks |
| Policy engine granting production access fails | Fail-closed | Cannot verify permissions and deploy prerequisites |
| Metrics dashboard fails | Fail-open with monitoring | Dashboard is not an enforcement point |
| Registry cannot verify digest | Fail-closed | Cannot guarantee consumers receive exact content |
| Mandatory test report missing | Pause or block | Missing quality evidence |
| Notification service fails after gate decision | Continue, log, and alert | Notifications do not govern permissions |

This table is a starting point. Actual policy must consider artifact type, environment, action impact, and remaining independent controls.

## 2. Classifying Tools and Protected Actions

### Identify each tool's role

Before choosing failure modes, inventory the services used by pipelines:

| Tool/service | Role | Potentially impacted actions |
|---|---|---|
| SAST/SCA scanner | Analyze source and dependencies | Merge, build, release |
| Secret scanner | Detect credentials in source/artifacts | Merge, publish, deploy |
| Container/IaC scanner | Evaluate images and deploy configs | Promotion, admission |
| Signature/provenance verifier | Verify signer, builder, and artifact origin | Release, signing, deploy |
| SBOM service | Generate or verify component inventory | Compliance gate, release |
| Artifact registry | Store and distribute packages | Pull, push, promotion |
| Identity provider | Issue workload identities/tokens | Pull, publish, sign, deploy |
| Policy engine | Produce policy decisions | All protected actions |
| Approval service | Collect approvals | Production promotion/deploy |
| Notification service | Send notifications | Owner awareness |
| Metrics/logging | Collect telemetry and audits | Monitoring, investigation |

Do not classify solely by product name. A scanner might be advisory on experimental branches yet serve as a required gate before release. A registry might be a dependency source during build yet determine integrity at deploy time.

### Bind fail mode to the action, not just the tool

The same service can serve multiple purposes. If a scanner fails while generating an advisory report, the pipeline may proceed. If that same scanner is a mandatory prerequisite before issuing production credentials, the pipeline must pause or block.

Identify specifically:

- Which tool is failing?
- Which step is calling it?
- What action executes next?
- Does that action elevate trust level or privileges?
- Are other independent controls available to prove the condition?
- Can non-sensitive portions of the pipeline continue while waiting?

Designing failure modes at the policy/action level prevents a single broad setting from accidentally over-granting permissions.

### Distinguish criticality tiers

Dependencies can be categorized as:

- **Critical enforcement:** sensitive actions cannot proceed without the result.
- **Required evidence:** valid evidence is mandatory; waiting or retrying is acceptable.
- **Advisory:** provides supplemental information; does not independently decide release.
- **Operational support:** logs, metrics, notifications, or dashboards.
- **Optional enhancement:** improves speed or ergonomics without affecting policy.

Each tier requires an owner, SLA, timeout, fallback, and observability. Never label a tool as advisory if its output is actually used as a release prerequisite in practice.

## 3. Decision Matrix for Tool Failures

### Risk-based matrix

| Tool/failure condition | Experimental build | Artifact release | Production deploy |
|---|---|---|---|
| Required SAST/SCA scanner | Pause or block per policy | Fail-closed | Fail-closed if gate requires it |
| Secret scanner | Fail-closed if source will be shared/released | Fail-closed | Fail-closed |
| Signature/provenance verifier | Do not publish trusted candidate | Fail-closed | Fail-closed |
| Supplemental vulnerability database | May use valid cache if policy permits | Pause if evidence is stale | Pause/block per SLA and policy |
| Registry digest lookup | Do not use unverified artifact | Fail-closed | Fail-closed |
| Identity provider | Issue no new credentials | Fail-closed for publish/sign | Fail-closed for deploy |
| Approval service | N/A before approval gate | Pause if approval needed | Pause; never skip approval |
| Notification service | Continue and log audit | Continue if decision persisted durably | Continue if notification is non-enforcing |
| Metrics dashboard | Continue, alert on lost visibility | Use fallback logs/audits | Continue if mandatory audit still records |

This matrix does not replace organizational policy. If a logging/audit system is a mandatory compliance control, losing audit capability may become a pause/block condition rather than fail-open.

### Consequence-driven decisions

Ask: if this tool is down and the pipeline continues, what could happen?

- Unscanned artifacts are released.
- Substituted packages or wrong digests are deployed.
- Production credentials are issued without identity verification.
- Unapproved workflows sign or publish artifacts.
- Secrets leak in artifacts.
- Unapproved changes modify production data.
- Audit evidence is lost, preventing investigation.

If consequences touch confidentiality, integrity, authorization, or production availability, default to fail-closed or a permissionless pause.

### Separate availability from authorization

Some teams try to keep releasing during scanner or policy-service outages to meet delivery SLAs. Separate service availability goals from authorization to execute privileged actions. You can hold pipelines in a waiting state, execute non-sensitive steps, prepare deployment plans, or run offline tests. Never issue publish/deploy credentials merely to preserve pipeline success rates.

## 4. Handling Timeouts, Network Errors, and Authentication Failures

### Timeout is not a clean result

A timeout only indicates the tool did not respond within the allotted time. It does not prove zero findings. On timeout:

- Log the tool, request ID, timestamp, and duration.
- Determine whether the request might have completed server-side.
- Check job status or result stores before resending.
- Never treat empty responses or missing fields as clean.
- Transition to pause/retry or block per policy.

If a scanner returns partial results before timing out, check whether the schema flags completeness. Partial results must never be treated as a full pass unless policy explicitly permits it.

### Distinguish network errors from permission errors

- DNS/TLS/connectivity errors may indicate outages or misconfiguration.
- HTTP 401/403 usually indicates expired credentials, wrong audience/scope, or revoked access.
- HTTP 429 indicates rate limiting; retries require backoff and respect for limits.
- HTTP 5xx may indicate transient service errors.
- Malformed response schemas may indicate version mismatches or untrusted data.

Do not retry 401/403 errors indefinitely; that can mask identity misconfigurations or intentional revocations. Never swap in an admin token as a "quick fix."

### TLS and trust failures

If a service's TLS certificate, trust root, or signature fails verification, never disable certificate validation to keep the pipeline running. Never ignore hostname, chain, or expiry errors during release steps. Resolve by restoring approved trust configurations and re-verifying service identity.

If trust-root compromise is suspected, halt dependent actions and escalate the incident to the security owner.

## 5. Retries, Backoff, and Circuit Breakers

### Retry only recoverable errors

Retries suit transient issues such as brief timeouts, 429, or selected 5xx responses per policy. Never retry logic or policy failures such as:

- Invalid signature.
- Provenance subject mismatch.
- Permission denied.
- Wrong token issuer/audience.
- Revoked artifact.
- Findings exceeding threshold.
- Invalid approval.

These require fixing the root cause or an authorized decision, not retrying until accidental success.

### Bound retries

A retry policy should define:

- Maximum attempts.
- Exponential backoff and jitter.
- Per-attempt timeout.
- Total wait budget.
- Retryable error codes.
- Behavior upon exhausting the retry budget.
- Correlation ID and idempotency key.
- Post-retry revalidation criteria.

Illustrative example:

```text
max_attempts = 4
initial_backoff = 2 seconds
max_backoff = 20 seconds
retryable = [timeout, HTTP_429, selected_HTTP_5xx]

if retry_budget_exhausted:
    decision = PAUSE
    reason = TOOL_UNAVAILABLE
    do_not_issue_downstream_credentials()
```

Actual parameters must reflect tool SLAs and pipeline deadlines. Never let a job retry for hours without an owner or deadline.

### Circuit breakers

Circuit breakers stop pipelines from hammering a failing service:

- **Closed:** requests pass through; error rates are monitored.
- **Open:** halt calls when errors cross threshold; gates wait or fail per policy.
- **Half-open:** send probe requests to test recovery.
- **Closed again:** reopen only after health checks and verification probes pass.

Circuit breakers protect services and prevent cascading outages. They do not authorize pipelines to bypass gates. While the breaker is open, protected actions must remain held.

### Idempotency and side effects

A request may succeed server-side even if the client times out before receiving the response. Before retrying uploads, promotions, approvals, or deployments, check current state and use idempotency keys where APIs support them. Never create duplicate releases, approvals, or deployments merely because the first response was lost.

## 6. Fallbacks and Cached Evidence

### Fallbacks must be pre-defined

Fallbacks may include:

- Using a cached scanner database.
- Using an independent backup verifier or endpoint.
- Reading stored evidence from an evidence store.
- Queuing for deferred evaluation.
- Pausing the pipeline and resuming after recovery.

Never improvise fallbacks mid-outage. Every fallback needs an owner, trust assumptions, activation criteria, expiration, and tests.

### When cached evidence can be used

Prior evidence may be reused only if:

- Subject digest/revision matches exactly.
- Evidence carries valid signatures or integrity protection.
- Scanner/tool and policy versions remain acceptable.
- Evidence is within the freshness window.
- No dependency/material changes require rescanning.
- No advisory update or incident invalidated the evidence.
- Cache storage is protected against modification/deletion by untrusted jobs.

Caching stores results; it does not make them trustworthy. If a cache can be poisoned or keys lack digest binding, fallbacks can yield wrong decisions.

### Never reuse results from another artifact

Never reuse a scan report for a package sharing a name but having a different digest. Never apply an old commit's provenance to a new commit. Never apply staging approval to production if policy requires separate production approval.

If subject identity cannot be proven, treat evidence as invalid and pause/block.

### Independent backup verifiers

You can maintain backup verifiers or pinned trust material to validate signatures during primary-service outages. However, backup verifiers must maintain separate policy versions, trust roots, updates, and audits. Never substitute an untested ad-hoc script for the policy engine during an outage.

## 7. Failure Handling by Tool Category

### Source, dependency, and secret scanners

When a SAST/SCA/secret scanner fails:

- Determine whether the scan is required or advisory at the current stage.
- Check for partial results.
- Verify any report belongs to the exact source revision/artifact digest.
- Retry transient failures within bounds.
- If a required gate lacks results, pause or block.
- Never map scanner errors to zero findings.
- After recovery, re-run scans per policy and store fresh reports.

If a scanner is compromised or its database/signatures become untrusted, re-evaluate results produced during the affected window.

### Container, IaC, and malware scanners

When image or IaC scanners fail:

- Do not deploy unevaluated images/configs if scans are required.
- Verify tool version and policy pack.
- Verify image digest and IaC commit.
- If only one platform manifest was scanned, do not extrapolate to other platforms.
- If the scanner database fails, use cache only when freshness policy allows.
- Explicitly log which checks did not complete.

### Signature and provenance verifiers

If a verifier is unavailable:

- Never assume a signature is valid merely because a signature file exists.
- Never bypass signer allowlists, trust roots, or subject digests.
- May pause to use an approved backup verifier.
- If identity or chain cannot be verified, withhold signing/release/deploy permissions.
- If a trust root is revoked, block dependent artifacts per policy.

### Registries and artifact stores

If a registry fails:

- Never switch automatically to an unapproved registry mirror.
- Verify mirror source, replication status, and digest.
- If an upload times out, check whether the object was created before retrying.
- If a pull cannot verify digest, do not deploy.
- If a registry resolves a tag without returning the matching manifest/blob, pause or block.
- Never use local caches with unknown provenance for releases.

### Identity providers and secret brokers

If an identity provider fails:

- Never fall back to long-lived tokens or uncontrolled backup admin accounts.
- Never issue credentials based on unverifiable claims.
- Hold steps needing sensitive privileges in pause state.
- Verify token issuer, audience, expiry, and revocation once the service recovers.
- If credentials are suspected compromised, revoke and rotate per incident policy.

### Policy engines and approval services

If the policy engine fails, gates cannot make reliable decisions. For mandatory actions, withhold downstream permissions. You can pause for recovery or use a signed, pinned, time-bound policy bundle if the architecture approves it.

If the approval service fails, never assume approval exists. You can queue pending requests, but must verify approvers and decisions once the service recovers. Never accept approvals via unrecognized chat or email channels and manually mark pass.

### Logging, auditing, and notifications

Distinguish logging/auditing from notifications:

- If notifications fail while audit records persist durably, proceed and resend notifications later.
- If mandatory auditing fails to record decisions or privileged actions, pause/block per policy.
- If metrics dashboards fail while raw logs remain intact, continue with an alert.
- Never leave logs solely in ephemeral runner workspaces wiped after the job.
- Never log secrets or tokens to assist troubleshooting.

## 8. Failure Handling by Pipeline Stage

### Source and pull requests

When scanners or code hosts fail:

- Issue no release credentials to pull requests.
- Allow non-sensitive checks to proceed if useful.
- Hold merge gates pending if required checks are incomplete.
- Never treat missing status checks as passes.
- Upon recovery, verify commit and workflow revisions before updating results.

### Build and candidate publication

When builders, dependency proxies, or provenance services fail:

- Do not publish trusted candidates if builder identity or mandatory provenance is missing.
- Temporary outputs can be saved in untrusted storage for investigation without granting trusted consumer access.
- If the build finishes but signing fails, keep the artifact in candidate/quarantine.
- Never sign with personal keys or shared tokens to bypass outages.

### Release and promotion

When scanners, verifiers, or registries fail:

- Do not promote if required gates lack results.
- Preserve candidate digest and evidence references.
- Use backup verifiers/registries only under approved policies.
- Never shift tags to simulate completed promotion.
- Upon recovery, verify source/destination digests and evidence freshness.

### Production deployment

When identity, policy, approval, or admission controllers fail:

- Issue no production credentials.
- Never bypass environment protections.
- Preparing manifests or running read-only health checks may continue.
- Hold deployments in pause state.
- Upon recovery, re-verify digest, approvals, change windows, and policies.
- If runtime health services fail post-rollout, halt expansion or roll back per deployment policy.

## 9. Emergency Exceptions and Break-Glass

### Exceptions must be pre-designed

Prolonged outages can coincide with critical service recovery needs. If the organization permits break-glass, pre-define:

- Who may request and who may approve.
- Which actions are allowed.
- Permitted environments and repositories.
- Gates that may never be skipped, such as identity or artifact digest verification.
- Alternative mitigations.
- Credential and waiver expiration.
- Auditing and post-incident review.
- Immediate revocation conditions.

Never permit blanket rules like "skip all security gates during outages."

### Never bypass core integrity checks

Even during break-glass, retain minimum controls proportional to the action:

- Verify principals and granted permissions.
- Pin artifacts by digest.
- Confirm artifacts are not revoked/quarantined.
- Record source and release candidate.
- Constrain credential scope and lifetime.
- Require an independent approver and incident/change record.
- Store audits outside the runner.

If artifact identity or principal cannot be verified, do not execute privileged actions solely because of urgency.

### Post-break-glass review

After an outage ends:

1. Revoke temporary tokens/permissions.
2. Reconcile all actions against audit logs.
3. Verify deployed artifact digests.
4. Re-run skipped checks if feasible.
5. Document risk acceptance and owner.
6. Assess whether deployed artifacts require replacement or rollback.
7. Add tests to reduce future reliance on break-glass.

## 10. Outage Recovery Procedures

### Pre-resume state checks

Do not check health endpoints alone. Before resuming:

- Tools are healthy and returning valid responses.
- Versions/schemas are compatible with pipelines.
- Identity and trust configurations are valid.
- Scanner databases/policy bundles are current or within freshness windows.
- Queues hold no stale items misprocessed as current.
- Artifact subjects have not changed.
- Old credentials were neither leaked nor revoked.
- Outage-period audit events are saved or reconciled.

### Re-runs and revalidation

After recovery:

1. Identify paused/errored runs.
2. Identify subject digests/revisions for each run.
3. Check whether evidence exists or requires re-execution.
4. Re-run mandatory evaluators using approved versions.
5. Verify report subjects and freshness.
6. Re-evaluate against the current policy version.
7. Confirm approvals/waivers remain valid.
8. Grant downstream permissions only after a fresh decision.
9. Log recovery events linked to the outage ID.

Do not merely restart a job at the failed step if prior steps produced artifacts or credentials that could have drifted.

### Avoid out-of-order queue processing

Upon recovery, queues may contain stale, duplicate, or expired artifact requests. Order by run ID and subject, check idempotency, discard revoked requests, and never apply an old approval to a new artifact.

## 11. Failure Mode Observability and Auditing

### Thoroughly log tool failures

Every failure should capture:

- Tool/service name and version.
- Pipeline run, job, and gate ID.
- Subject digest/source revision.
- Request/correlation ID.
- Error class and HTTP/status code if available.
- Timeouts, retry counts, and circuit breaker state.
- Applied fail mode: PAUSE, BLOCK, or approved fail-open.
- Policy ID/version and reason code.
- Fallback/evidence reference if used.
- Principal and held or granted downstream action.
- Error start, recovery, and resume timestamps.

Never log tokens, secret values, or private keys.

### Metrics and alerts

Track:

- Availability/error rate per tool.
- Timeout and retry rates.
- Circuit breaker open duration.
- Pipelines paused/blocked due to tool outages.
- Fail-open and break-glass counts.
- Cached-evidence usage counts.
- Expired evidence or subject mismatches.
- Time from recovery to revalidation.
- Credentials issued during outages.
- Runs continuing while required evidence was missing.

Alert immediately if a required gate maps to pass, production credentials are issued while the policy engine is down, or a workflow uses an unapproved fallback.

### Audits must be independent of failing tools

If the primary logging service fails, critical decisions need durable records in an independent location or durable queue. If policy requires auditing before action, do not execute the action if records cannot be written. Never rely solely on runner workspace logs that get wiped or could be compromised.

## 12. Testing Fail-Open and Fail-Closed

### Controlled testing

Use staging environments, mock services, or bounded fault injection. Never intentionally crash production scanners, identity providers, or registries to test.

Scenarios to test:

| Scenario | Expected outcome |
|---|---|
| Required scanner times out | Bounded pause/retry; no release |
| Required scanner returns partial results | Never treat as clean; pause or block |
| Advisory scanner times out | Continue with warning if policy permits |
| Verifier cannot reach trust root | Issue no signing/release/deploy permissions |
| Registry digest lookup fails | Do not deploy unverified artifact |
| Identity provider returns 401/403 | Do not substitute admin token; fix identity |
| Identity provider returns 429/5xx | Backoff; withhold sensitive actions |
| Policy engine unavailable | Fail-closed for mandatory gates |
| Approval service unavailable | Pause; never assume approval |
| Notification service unavailable | Continue if audit is durable, retry notification |
| Audit store unavailable when audit is mandatory | Pause/block before privileged action |
| Cached evidence matches digest and is unexpired | Accept if policy permits |
| Cached evidence mismatches digest or expired | Reject |
| Circuit breaker open | Stop hammering; keep gate permissionless |
| Retry response lost after side effect | Idempotency prevents duplicates |
| Service recovers with changed policy version | Re-evaluate under specified policy |
| Break-glass invoked | Logged to audit, scoped, auto-expiring |
| Artifact revoked during outage | Do not resume/deploy |
| Runner altered during outage | Isolate and rebuild runner before continuing |

### Acceptance criteria

- Fail modes are defined per action and trust boundary.
- Mandatory gates do not fail open on tool errors or missing data.
- Advisory/optional services have explicitly approved fail-open scope.
- Timeouts, partial results, 401/403, 429, 5xx, and TLS/trust errors are handled distinctly.
- Retries have limits, backoff, idempotency, and deadlines.
- Circuit breakers never bypass policies on their own.
- Cached evidence is used only when subject, integrity, freshness, and policy version are valid.
- Break-glass includes approvers, scope, expiration, auditing, and post-incident review.
- Post-outage recovery revalidates artifacts, evidence, approvals, and credentials.
- Audit records are independent and sufficient to reconstruct outage behavior.
- Failure and recovery scenarios have automated tests or documented drills.

## 13. Example: Mandatory Scanner Unavailable Before Production

Suppose an image is built with a digest, but the mandatory vulnerability scanner is returning 503 errors. The pipeline must decide whether to permit promotion.

Workflow:

1. Release gate requires a scan report matching the image's subject digest.
2. Scanner returns 503; pipeline logs request ID, error, and timestamp.
3. Gate identifies the scanner as mandatory for production.
4. Pipeline retries with backoff within its retry budget; issues no production credentials.
5. If the scanner recovers, run the scan and verify the report references the exact digest.
6. If retry budget exhausts, transition to PAUSE and notify owner; never transition to pass.
7. If SLA expires or integrity compromise is suspected, transition to BLOCK per policy.
8. On resume, verify image digest, scanner version/database, policy version, and approval.
9. Re-run the gate; transition to CONTINUE only when evidence passes.
10. Write recovery event and final decision to the audit store.

If a supplemental advisory feed is down while the scanner still holds valid mandatory data, policy may permit conditional continuation. That decision must record which feed was missing, freshness of remaining data, and who accepted the risk. Never extend that exception to integrity or authorization checks.

Flow diagram:

```mermaid
flowchart TD
    A["Required security tool request"] --> B{"Valid complete response?"}
    B -->|Yes| C["Verify subject, freshness and policy"]
    C --> D{"Policy satisfied?"}
    D -->|Yes| E["CONTINUE with scoped permission"]
    D -->|No| F["BLOCK and remediate"]
    B -->|Timeout/429/5xx| G["Retry within budget"]
    G --> H{"Service recovered?"}
    H -->|Yes| B
    H -->|No| I["PAUSE; no downstream credential"]
    I --> J{"SLA expired or integrity suspect?"}
    J -->|Yes| F
    J -->|No| K["Wait for owner/service recovery"]
    K --> B
```

## 14. Review Checklist for Failure Modes When Tools Fail

- [ ] Tools and the actions each protects are inventoried.
- [ ] Critical enforcement, required evidence, advisory, and operational support are classified.
- [ ] Fail modes bind to stages and actions, not merely tool names.
- [ ] Mandatory gates never turn timeouts, network errors, or missing results into passes.
- [ ] Partial results are flagged incomplete and never treated as clean.
- [ ] 401/403, 429, 5xx, TLS, and schema errors are handled separately.
- [ ] Retries have bounds, backoff, jitter, idempotency, and deadlines.
- [ ] Circuit breakers grant no permissions and bypass no gates when open.
- [ ] Fallbacks and backup verifiers are approved, versioned, and tested.
- [ ] Cached evidence binds to the exact subject digest and remains within freshness windows.
- [ ] Identity provider failures never trigger ad-hoc admin tokens or long-lived credentials.
- [ ] Registries/verifiers unable to validate digests do not deploy.
- [ ] Mandatory audits persist durably prior to privileged actions.
- [ ] Break-glass includes owners, approvers, scope, expiration, and post-incident review.
- [ ] Recovery revalidates artifacts, evidence, policies, approvals, and credentials.
- [ ] Recovery queues handle duplicates, stale requests, and revoked artifacts.
- [ ] Metrics/alerts track fail-open, pause, block, retries, and outages.
- [ ] Failure drills cover scanners, policy engines, registries, identity providers, and audit stores.

Fail-open and fail-closed are decisions about protecting trust boundaries when systems cannot evaluate fully. Pipelines may proceed with low-risk steps when an advisory service fails, yet must withhold release or deployment permissions when required evidence, identity, or integrity remains unverified. When failure modes bind to concrete actions, retries and fallbacks are bounded, break-glass is audited, and recovery always re-evaluates subjects and evidence, pipelines can recover service while maintaining consistent security decisions.
