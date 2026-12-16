# Policy When the Broker Is Unreachable or Evidence Is Missing

In a contract testing pipeline, a compatibility check may fail to return a result because the Pact Broker is experiencing an outage, CI fails to authenticate, a Pact has not been published yet, provider verification has not run, or deployment metadata has not been updated. These situations are not identical. A consumer/provider pair may be **verified and incompatible**, **missing sufficient evidence to conclude**, or the pipeline may be **unable to query the Broker**.

If a pipeline lumps all of these into "test failed" or "ignore and deploy," the release policy will make wrong decisions. Proven incompatibility must block the candidate; missing evidence should also generally block production; a Broker outage must be handled as an infrastructure failure with bounded retries and recovery procedures. Only specific scenarios warrant approved, scoped, and traceable exceptions.

This lesson belongs to the **CI/CD** chapter of the module on practicing Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. It focuses on designing policy when the Broker is unavailable or compatibility data is incomplete: classifying states, fail-closed vs conditional fail-open, evidence freshness, retries and caching, break-glass, rollbacks, syncing deployment records, and operating release gates. The goal is protecting production while maintaining clear incident procedures.

## 1. Three states that must be distinguished

A release gate should answer three separate questions:

1. **Compatibility:** do the relevant versions have verification evidence, and did it pass?
2. **Evidence completeness:** does the Broker have enough data to evaluate the candidate against all protected participant versions?
3. **Broker availability:** can the pipeline reach the Broker and authenticate to read data?

| State | Meaning | Example | Default production decision |
|---|---|---|---|
| **Incompatible / FAIL** | Evidence shows interactions fail the contract | Provider changed response, breaking a deployed consumer's Pact | Block deploy |
| **Unknown / insufficient evidence** | Insufficient verification/deployment data to conclude | New Pact has not been verified by provider yet | Block until evidence exists |
| **Broker unavailable / query error** | Cannot retrieve results due to network, auth, or service failure | DNS, timeout, 503, or 401 | Never treat as PASS; retry and handle incident |
| **Compatible / PASS** | Evidence for candidate and environment shows compatibility | `can-i-deploy` passes with all relevant records | Allow proceeding to remaining release gates |

**Unknown does not mean a contract FAIL, nor does it mean PASS.** Broker unavailable is an availability failure of the evidence system; it neither proves nor disproves consumer/provider compatibility.

### 1.1. Examples of the three cases

**Real mismatch:**

```text
checkout-service@c101 expects:
  GET /products/sku-42 -> availability.inStock

catalog-api@p200 returns:
  response without availability

Provider verification: FAIL
Broker query: available
```

This is proven incompatibility. Retrying will not turn it into PASS; either the provider/consumer must be fixed or a compatible migration performed.

**Missing evidence:**

```text
checkout-service@c102 publishes new Pact
catalog-api@p201 has no verification result for that Pact
Broker query: available
can-i-deploy: UNKNOWN / not safe
```

The Broker is healthy yet lacks a verification record. Run provider verification on the exact build and publish the result.

**Broker unreachable:**

```text
Provider candidate: catalog-api@p202
CI calls Pact Broker
Request times out / HTTP 503
No compatibility decision returned
```

This is an infrastructure error. The pipeline must never convert a timeout into a zero exit code or record deployment as if compatibility had been verified.

## 2. Release gates must check the exact candidate and environment

The Pact Broker stores Pacts, verification results, and deployment/release metadata. A deploy decision is meaningful only when the pipeline passes exact values for:

- Participant name.
- Immutable application version of the candidate.
- Target environment.
- Updated deployment records and relevant versions.
- Verification evidence for the right Pact content/consumer versions.

Example provider release gate:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

This is an example Pact Broker CLI command; match your organization's CLI/Broker version and authentication settings. `PROVIDER_VERSION` must identify the exact build about to deploy—never a branch name, `latest`, or a consumer version.

When the command fails, the pipeline must classify the cause from exit status, output, and connection errors. Never assume every non-zero exit code means incompatibility, nor assume every query error means "no breaking changes."

## 3. Decision matrix for the release pipeline

| Broker query | Evidence | Compatibility | Action |
|---|---|---|---|
| Succeeded | Complete | PASS | Allow through remaining release gates |
| Succeeded | Complete | FAIL | Block; fix incompatibility or migrate |
| Succeeded | Missing | UNKNOWN | Block production; produce verification/deployment evidence |
| Timeout/5xx | Unreadable | Unknown | Bounded retry; keep release pending |
| 401/403 | Unreadable | Unknown | Block; fix credentials/permissions |
| DNS/TLS/connectivity error | Unreadable | Unknown | Block; resolve network/certificates |
| Broker returns invalid payload | Untrustworthy | Unknown | Block; investigate response/configuration |
| Stale cached evidence | Possibly stale | Uncertain | Use only under explicit freshness policy |

A job should emit structured statuses, for example:

```text
COMPATIBLE
INCOMPATIBLE
INSUFFICIENT_EVIDENCE
BROKER_UNAVAILABLE
AUTHORIZATION_ERROR
INVALID_BROKER_RESPONSE
```

These are internal pipeline states, not an official Pact Broker enum. Standardizing them keeps dashboards and release automation from parsing ad-hoc log text.

## 4. What do fail-closed and fail-open mean?

**Fail-closed:** when safety cannot be verified, the pipeline blocks risky actions from proceeding. For production deployments, this is usually the sensible default because missing evidence does not prove compatibility.

**Fail-open:** when the evidence system is unavailable, the pipeline still allows actions under a defined exception. This may be warranted for low-risk operations or urgent emergencies, yet must remain strictly bounded.

| Action | Typical policy when Broker is unavailable |
|---|---|
| Build compile/package | May proceed; no compatibility conclusion needed yet |
| Unit tests | Proceed |
| Consumer Pact tests with local mock server | May run; publication can wait for Broker |
| Provider verification with pinned Pact artifacts | May run offline within limits; does not prove Broker stored results |
| Publish verification result | Retry; while unpublished, evidence is unrecorded by Broker |
| Deploy to staging without real data | May have a dedicated exception policy |
| Deploy to production | Fail-closed by default, or controlled break-glass |
| Record deployment | Only after deploy succeeds; if Broker is down, queue for later sync |

Never use a single global `BROKER_OPTIONAL=true` flag across an entire pipeline. Building, testing, publishing, deploying, and recording deployments carry different risk profiles; each step needs its own policy.

## 5. Why must missing evidence be treated as UNKNOWN?

Several causes produce missing-evidence states:

- Consumer just published a Pact yet provider has not verified it.
- Provider tests ran locally yet results were not published to the Broker.
- Provider verification was skipped because generated tests were undiscovered.
- Pact selectors omitted the needed Pact.
- New consumer version lacks a Pact because publication was skipped.
- Actual deployment completed yet pipeline failed to call `record-deployment`.
- Environment name in the query differs from recorded environments.
- Wrong provider/consumer application version was supplied.
- Broker retention or cleanup purged required records.
- A consumer running in production was never registered/recorded in the Broker.

"Seeing no FAIL" is not proof of "no incompatibility." If a production consumer is missing from deployment records, the provider candidate may be evaluated against a smaller consumer set than reality.

### 5.1. Checking selection before concluding

Provider selectors can fetch Pacts for `deployedOrReleased` versions, `mainBranch`, `matchingBranch`, or WIP per policy. If the selector set is misconfigured, provider tests can pass green while skipping consumers needing protection.

A helpful log records:

```text
provider participant/version:
target environment:
consumer versions selected:
Pact references selected:
interactions executed:
verification result publication:
```

If selected Pacts/interactions equal 0 when the provider is expected to have consumer contracts, the pipeline must flag missing evidence or configuration error. Never accept a suite PASS simply because zero tests ran.

## 6. Classifying Broker access errors

| Error | Typical symptoms | Handling |
|---|---|---|
| Timeout | Request fails to complete within limit | Retry with backoff/jitter; inspect network/service health |
| HTTP 5xx | Server-side error at Broker/gateway | Bounded retry; monitor outage |
| HTTP 429 | Rate limit/quota | Honor `Retry-After` if present; lower concurrency |
| HTTP 401 | Missing, expired, or invalid token | Block; check secrets and identity |
| HTTP 403 | Authenticated yet unauthorized | Block; fix role/scope |
| DNS failure | Cannot resolve Broker hostname | Check DNS/network |
| TLS/certificate error | Trust chain, expiry, or hostname mismatch | Block; fix certificates/truststore |
| HTTP 404 on Pact reference | Wrong reference, missing or inaccessible Pact | Check event/version/reference; do not retry infinitely |
| Invalid JSON/schema | Proxy/cache/API mismatch or corrupted payload | Block; retain redacted diagnostics |
| Query succeeds yet result missing | Verification unpublished or wrong selectors | UNKNOWN; run proper verification |

**Never retry 401/403 repeatedly** like a 503. Retrying auth failures creates noise, risks locking accounts, and hides configuration errors. Also never fall back automatically to anonymous access to "rescue" a release gate.

## 7. Retries must be bounded and distinguish operation types

Retries help with transient glitches, yet you must understand which operation is being retried:

1. Reading Pact/compatibility status.
2. Downloading contract artifacts.
3. Sending provider verification results.
4. Recording deployment/undeployment.
5. Creating CI jobs or sending webhooks.

An illustrative policy:

```yaml
brokerRetry:
  connectTimeout: 3s
  requestTimeout: 10s
  maxAttempts: 4
  initialBackoff: 1s
  maxBackoff: 15s
  jitter: true
  retryable:
    - timeout
    - http-5xx
    - http-429
  nonRetryable:
    - http-401
    - http-403
    - invalid-request
```

This is pseudo-configuration, not official CLI configuration. Real timings should match Broker latency/SLOs and release deadlines. Use exponential backoff and jitter so multiple CI jobs do not retry in lockstep and cause traffic spikes.

### 7.1. Never retry mismatches as network errors

If provider verification returns FAIL due to a bad response, re-running the identical artifact and state normally produces the same failure. Retries may make sense only with evidence of test flakiness or unstable state infrastructure, under explicit policy while preserving the initial failure in audit logs.

Never auto-retry Pact mismatches indefinitely until a lucky green run occurs. That turns a release gate into a slot machine for lucky outcomes.

### 7.2. Result publication fails after tests pass

A special case:

```text
Provider verification: PASS
Broker publish result: HTTP 503
CI job: publication incomplete
```

Local test evidence exists, yet the Broker is not guaranteed to have persisted the result. Publication of that exact verification result can be retried if the provider artifact, Pact selection, and test report remain deterministic. If unsure whether the Broker received the request before timing out, query existing results/idempotency before resending.

Release gates should not treat a local PASS as a Broker PASS when policy requires a Broker record.

## 8. Caching evidence: helpful yet potentially dangerous

Caching the latest `can-i-deploy` outcome can reduce Broker reliance during brief outages. However, compatibility depends on **candidate version and environment state**. Cached results become invalid when:

- The candidate provider version changes.
- A new consumer deploys after the cache entry was created.
- An older provider/consumer rolls back.
- New Pact content is published.
- Deployment records are updated.
- Branch/version selector sets change.
- A new verification result flips from PASS to FAIL.

### 8.1. Cache keys must include full context

An internal cache record can store:

```json
{
  "participant": "catalog-api",
  "candidateVersion": "p205",
  "targetEnvironment": "production",
  "decision": "PASS",
  "checkedAt": "2026-12-12T10:00:00Z",
  "brokerOrigin": "https://broker.example.internal",
  "policyVersion": "release-policy-4"
}
```

This is an organization-defined cache schema. Never key a cache solely on participant name or branch. Candidate version, target environment, and policy version are the minimum; selection/evidence digests may also be needed to pin exact context.

### 8.2. Enforcing freshness and avoiding stale-while-revalidate in production

| Evidence age | Staging | Production |
|---|---|---|
| Fresh within short TTL, same candidate/environment/policy | Usable if policy permits | Only if organization explicitly approved cached decisions and no state changed |
| Older than TTL | Re-query Broker | Block if fresh verification impossible |
| Candidate version changed | Invalidate cache | Invalidate cache |
| Deployment state changed | Invalidate cache | Invalidate cache |
| Broker unavailable | Keep UNKNOWN if insufficient basis | Fail-closed or break-glass |

A PASS cached 10 minutes ago is not necessarily safe if a new consumer deployed 1 minute ago. **Freshness is not merely elapsed time**; it also depends on candidate and environment changes.

### 8.3. Cache is never the source of truth

A cache is merely a TTL-bounded copy. Never overwrite Broker records or synthesize verification results from cache. Once the Broker recovers, re-query and reconcile against authoritative source data.

## 9. Break-glass: controlled exceptions when production cannot wait

A Broker outage may occur right when service recovery or a security hotfix is needed. Strict fail-closed can prolong an outage; arbitrary fail-open risks breaking integrations. Establish a pre-approved **break-glass** process.

An exception should require:

1. **Concrete justification:** incident ID, security hotfix, or production restoration.
2. **Narrow scope:** specific participant, candidate version, environment, and expiration.
3. **Compensating evidence:** local/CI provider verification against pinned Pact artifacts, protected consumer versions, and traceable test reports.
4. **Approvers:** service owner/lead and release/incident authority per policy.
5. **Runtime safeguards:** canary rollout, feature flags, traffic caps, rollback plan, and monitoring.
6. **Audit:** who approved, when, why, which build, and which evidence was reviewed.
7. **Post-verification:** once the Broker recovers, publish results, sync deployment records, and re-verify compatibility.

Never allow an unexpiring, unapproved "ignore Broker" checkbox. Exceptions must bind to **one specific deployment** and expire automatically.

### 9.1. When should break-glass NOT be used?

Never use it simply because:

- A deployed consumer's Pact already failed verification.
- A team wants to ship faster.
- The pipeline omitted tests due to misconfiguration.
- Consumer/provider versions are unknown.
- Nobody knows which versions are running in production.
- No artifacts/test reports exist to reproduce results.
- The requester lacks approval authority.

A Broker outage can justify an incident exception, whereas **confirmed incompatibility** is a separate technical risk. Only explicit risk sign-off with proper mitigations could ever weigh overriding a FAIL gate; never relabel FAIL as UNKNOWN to slip past a gate.

## 10. Compensating evidence when the Broker is temporarily unavailable

CI can assemble an internal evidence package:

- Immutable provider build SHA/artifact digest.
- Downloaded and pinned consumer Pact files.
- Consumer application versions/branches.
- Provider verification reports for each Pact.
- List of interactions actually executed.
- Test environment/provider configuration.
- Timestamps and tool versions.
- Checksums of Pact artifacts.
- Active deployed versions from a trusted inventory.

This package helps run offline provider verification or support break-glass reviews. However:

| Evidence | What it can prove | What it cannot prove alone |
|---|---|---|
| Pinned Pact file | Known contract content | That this Pact covers all consumer versions needing protection |
| Provider JUnit report | Build ran recorded tests | That the Broker persisted results |
| CI build metadata | Tested artifact/provider version | Which version runs in production |
| Deployment inventory | Runtime versions if source is trustworthy | That consumer/provider contracts passed |
| Cached `can-i-deploy` | Earlier decision in past context | Current decision after environment changes |

Offline verification is a **way to keep testing moving**, not an automatic substitute for the Broker release gate when policy requires Broker deployment/verification records.

### 10.1. Pinning and storing evidence safely

Pact files and test reports should live in a CI artifact store with appropriate retention, access control, and integrity checks. Never grab random Pact files from a workspace without knowing which consumer version produced them. Never put Broker tokens or sensitive data inside evidence packages.

When the Broker recovers, publish results for the exact provider version and contract reference if supported by your workflow. If stale evidence cannot reliably map back to versions, re-run verification.

## 11. Consumer and provider pipelines should handle outages differently

| Pipeline step | When Broker is unavailable | Recommended behavior |
|---|---|---|
| Consumer unit tests | Independent of Broker | Proceed |
| Consumer Pact mock tests | Can run locally | Proceed and retain Pact artifacts |
| Consumer Pact publish | Requires Broker | Retry; if exhausted, mark publication pending, never report published |
| Provider local verification with pinned Pacts | May avoid Broker query if sources local | Run if policy allows, archive reports |
| Provider selector query | Requires Broker | UNKNOWN; do not pretend all consumer contracts were selected |
| Provider verification result publication | Requires Broker | Retry and mark pending evidence |
| `can-i-deploy` | Requires Broker/environment data | Block by default or break-glass |
| `record-deployment` | Requires Broker | Queue/retry post-deploy; ensure audit and later sync |

Consumer builds can finish tests and produce Pact artifacts even when publishing fails. Build status must show **Pact publication pending**, never reporting that the provider received the contract.

Providers can run verification with pinned Pact artifacts in offline mode, yet cannot guarantee selectors covered all active consumer versions without the Broker or a trusted inventory.

## 12. Successful deployment while Broker is unavailable: how to record?

This is a tricky situation: a release was approved under break-glass, deployment succeeded, yet the Broker remains unreachable to call `record-deployment`.

Do not:

- Record deployment before rollout actually succeeds.
- Invent a fake application version just to "mark" it.
- Drop deployment info entirely.
- Assume the Broker auto-discovers clusters.
- Record staging versions in place of production.

Instead:

1. Have the deployment system persist success into its internal inventory/audit source.
2. Store participant, immutable version, environment, deployment time, rollout ID, and incident/approver reference.
3. Mark Broker synchronization as pending.
4. Once the Broker recovers, retry `record-deployment` for the exact participant/version/environment.
5. Confirm the Broker recorded the state.
6. If a rollback occurred prior to syncing, send records reflecting the **actual final state** and rely on audit trails to explain the sequence.

An outbox pattern prevents losing deployment events:

```text
Deployment transaction:
  persist deployment success
  persist outbox event: RECORD_DEPLOYMENT_PENDING

Background publisher:
  read outbox
  call Pact Broker record-deployment
  on success -> mark delivered
  on retryable failure -> retry with backoff
  on permanent failure -> alert/dead-letter
```

The outbox is internal state inside the deployment system, not an automatic built-in Pact Broker feature. The publisher must be idempotent and never create deployment records for failed rollouts.

## 13. Post-outage recovery: reconciliation is mandatory

Broker recovery does not mean all evidence becomes complete automatically. There may be pending consumer Pact publications, locally passing provider verifications not yet published, unrecorded successful deployments, rollbacks, queued webhooks, or stale caches.

A reconciliation procedure:

1. Identify the window during which the Broker was unavailable.
2. List consumer versions built with pending publications.
3. Fetch or regenerate corresponding Pact artifacts.
4. Run provider verification for the right provider versions and selectors.
5. Publish verification results under immutable versions.
6. Reconcile deployment inventory against Broker environments.
7. Backfill missing deployment/undeployment records.
8. Purge or invalidate stale cached decisions.
9. Process webhook/dead-letter queues with deduplication.
10. Re-run `can-i-deploy` for still-active release candidates.
11. Close the incident once Broker state matches runtime inventory.

### 13.1. Do not blindly replay the entire queue

Some queued jobs may already be obsolete. For example, consumer `c101` may have been superseded by `c102` before recovery; provider `p201` may have rolled back; an old release candidate may no longer be scheduled to deploy. Reconciliation should classify items:

- **Still relevant:** version remains an active candidate or evidence must be stored.
- **Superseded:** version was replaced and no longer needs a gate.
- **Already processed:** Broker already holds the corresponding record.
- **Needs rerun:** artifact/evidence is no longer trustworthy or provider build changed.
- **Deployment state correction:** records need adding or removing per actual runtime.

Retain audit history without executing jobs that no longer carry value.

## 14. Integrating policy into CI/CD

A release pipeline must not inspect only a generic exit code and proceed to deploy when commands fail. Classify outcomes explicitly. Pseudocode example:

```java
enum GateDecision {
    ALLOW,
    BLOCK_INCOMPATIBLE,
    BLOCK_INSUFFICIENT_EVIDENCE,
    BLOCK_BROKER_UNAVAILABLE,
    REQUIRE_BREAK_GLASS
}

GateDecision evaluateBrokerResult(BrokerOutcome outcome) {
    return switch (outcome.kind()) {
        case COMPATIBLE -> GateDecision.ALLOW;
        case INCOMPATIBLE -> GateDecision.BLOCK_INCOMPATIBLE;
        case UNKNOWN -> GateDecision.BLOCK_INSUFFICIENT_EVIDENCE;
        case UNAVAILABLE -> GateDecision.BLOCK_BROKER_UNAVAILABLE;
    };
}
```

This is illustrative code, not a Pact Broker API. Implementation must map exact CLI exit codes/HTTP responses and distinguish network errors, authentication, compatibility, and insufficient evidence.

### 14.1. Pseudo-pipeline

```yaml
release:
  steps:
    - resolve_immutable_candidate_version
    - query_pact_broker_can_i_deploy
    - classify_result:
        compatible: continue
        incompatible: block
        insufficient_evidence: block_and_request_verification
        broker_unavailable: retry_then_block_or_break_glass
    - require_approval_if_break_glass
    - deploy_candidate
    - verify_rollout
    - record_deployment_or_queue_sync
    - reconcile_broker_state
```

This is pseudo-YAML describing policy; translate it to GitHub Actions, GitLab CI, Jenkins, or your deployment system. Deployment runs only when permitted by policy; recording runs only after rollout succeeds.

### 14.2. Separating stages so pipelines do not swallow errors

You can split into:

- `broker_preflight`: verify health/auth and candidate identity.
- `compatibility_gate`: run `can-i-deploy`, classify PASS/FAIL/UNKNOWN.
- `break_glass_approval`: open only when incident policy permits.
- `deploy`: execute rollout.
- `record_deployment`: record after success or enqueue into outbox.
- `reconciliation`: synchronize pending records.

Never use shell constructs that swallow exit codes or global `continue-on-error` across an entire job. If a non-critical step may proceed, scope it to that exact step while keeping the release gate state independent.

## 15. Questions requiring answers before any override

Before letting a production release proceed when the Broker is unavailable or evidence is missing, approvers must know:

1. What is the exact candidate participant/version?
2. Which artifact digest will be deployed?
3. Which consumer/provider versions are currently running in production?
4. Which Pact artifacts and verification reports are pinned?
5. Which interactions actually executed?
6. Are any consumers missing from the evidence set?
7. Does the change touch any endpoint/message contract?
8. Can it deploy via canary/feature flag or traffic cap?
9. Are a rollback artifact and on-call operator ready?
10. When does the incident/approval expire?
11. Who owns publishing/reconciling evidence post-outage?
12. If the Broker returns FAIL after recovery, what is the next action?

Without answers to the core questions about candidate and runtime versions, an exception lacks basis. An approval saying only "Broker is down, go ahead and deploy" is not release evidence.

## 16. Common operational scenarios

| Scenario | Reasonable decision | Next step |
|---|---|---|
| Broker timeout during provider PR | Does not necessarily block compile/unit tests | Retry query; keep contract job pending |
| Broker 401 during release | Block | Fix credentials/permissions |
| New Pact not yet verified by provider | UNKNOWN, block production consumer rollout | Trigger provider verification |
| Local provider verification PASS, publish result 503 | Local evidence exists, Broker record unconfirmed | Retry publication; do not rely on unstored records |
| Provider verification FAIL against deployed consumer | Block provider deploy | Fix breaking change or migrate |
| Deploy succeeded yet record call timed out | Runtime deployed, Broker state pending | Outbox/retry and reconcile |
| Broker outage during P1 incident | Consider break-glass per authority | Use pinned evidence, canary, rollback, and post-check |
| Stale cache PASS yet new consumer just deployed | Cache invalid | Re-query Broker upon recovery; do not use stale decision |
| Consumer published Pact yet webhook event lost | Missing evidence | Reconciliation/scheduled verification |
| Staging has full evidence, production missing | Only staging evaluated PASS | Supply production evidence; do not infer from staging |
| Broker 429 due to many CI jobs | Do not bypass | Backoff, jitter, concurrency limits |
| Provider selector returns 0 Pacts | Configuration/evidence gap | Fix selectors and confirm interaction count |

## 17. Runbook for handling a Broker outage in a release window

### Phase 1 — detect and isolate

- Record the time of first error and Broker endpoint.
- Determine whether failure is DNS/TLS/network, authentication, rate limit, or server-side.
- Check whether other CI jobs see the same error or only one runner/network segment.
- Stop unbounded retries to avoid amplifying load.
- Mark the release gate `BROKER_UNAVAILABLE`, never `PASS`.

### Phase 2 — preserve candidate and evidence

- Pin provider/consumer candidate versions.
- Archive available Pact artifacts and verification reports.
- Record target environment and deployment inventory.
- Mark publish/query jobs pending.
- Never write deployment records before deployment succeeds.

### Phase 3 — release decision

- If non-urgent: wait for Broker recovery and re-run the gate.
- If incident requires release: use break-glass with approval, compensating evidence, canary, and rollback readiness.
- If a confirmed incompatibility FAIL exists: treat as contract risk, never label it an outage.
- If evidence is missing: supply verification/records; do not guess.

### Phase 4 — recovery and incident closure

- Retry pending operations by idempotency key.
- Publish verification results under exact provider versions.
- Record deployments/undeployments per actual runtime state.
- Reconcile event queues and webhook deliveries.
- Invalidate stale cached decisions.
- Re-run `can-i-deploy` for active candidates.
- Audit all exceptions and verify zero remaining evidence gaps.

## 18. Exercise: classifying decisions

### Scenario A — `can-i-deploy` returns incompatible

Provider candidate `catalog-api@p205` removed field `sku` used by `checkout-service@c101`. Broker is reachable and verification FAILS.

**Decision:** block. This is proven incompatibility, not missing evidence. Restore the field, version the API, or migrate the consumer first.

### Scenario B — `can-i-deploy` cannot query due to timeout

Provider candidate `p206` passed unit tests yet the Broker timed out. No cached evidence exists for that candidate/environment.

**Decision:** `UNKNOWN`/`BROKER_UNAVAILABLE`; perform bounded retries, then block production by default. Never convert timeout to PASS.

### Scenario C — local provider verification PASS, Broker publish fails

Pact files are pinned and test reports for `p207` PASS, yet Broker returns 503 when publishing results.

**Decision:** local tests PASS, Broker evidence unconfirmed. Retry publishing the same result; if break-glass is required, archive artifacts/reports and approvals, then reconcile.

### Scenario D — staging PASS, production lacks deployment records

`p208` is compatible with consumer versions in staging. The production Broker environment lacks a record for an actually running consumer.

**Decision:** production evidence is incomplete. Never substitute staging results; update inventory/records and run the gate against the exact environment.

### Scenario E — Broker down during an urgent hotfix

A hotfix must deploy to mitigate a security incident. Broker is down; pinned Pact artifacts, provider verification on the exact artifact, trustworthy production inventory, and incident approval exist.

**Decision:** break-glass can be considered if policy permits, with scope/expiry, canary, rollback, and post-check. Record deployment in internal audit sources and reconcile Broker upon recovery.

### Scenario F — cached PASS yet candidate changed SHA

Cache holds PASS for `p209`. Current build is `p210`, yet the pipeline keys cache by participant name.

**Decision:** wrong cache key and inapplicable evidence. Candidate version changes must invalidate cache and trigger fresh query/verification.

## 19. Checklist for Broker unavailable and missing-evidence policy

- [ ] Pipeline distinguishes `INCOMPATIBLE`, `UNKNOWN`/`INSUFFICIENT_EVIDENCE`, and `BROKER_UNAVAILABLE`.
- [ ] Production defaults to fail-closed when no reliable compatibility decision is possible.
- [ ] Build/unit tests are separated from release compatibility gates.
- [ ] `can-i-deploy` uses exact participant, immutable version, and target environment.
- [ ] Provider/consumer selectors cover all versions needing protection.
- [ ] 0 Pacts/0 interactions is treated as an evidence gap unless genuinely expected.
- [ ] 401/403 errors are never retried as transient failures.
- [ ] Timeout/5xx/429 have bounded retries with backoff and jitter.
- [ ] Pact mismatches are never retried infinitely hoping for a lucky green pass.
- [ ] Local verification PASS is distinguished from published Broker results.
- [ ] Publish failures are retried/reconciled using the exact same artifact and version.
- [ ] Cache keys include candidate version, environment, and policy context.
- [ ] Cached decisions enforce TTLs and invalidate when candidate/runtime state changes.
- [ ] Stale cache never automatically authorizes production deployments.
- [ ] Break-glass includes incident ID, scope, expiry, approval, and audit.
- [ ] Break-glass never converts confirmed incompatibility into `UNKNOWN`.
- [ ] Compensating evidence is pinned, integrity-checked, and traceable.
- [ ] Successful deployments during Broker outages are persisted in internal inventory/outbox.
- [ ] `record-deployment` syncs only for rollouts that succeeded.
- [ ] Rollbacks and undeployments are reconciled to match actual runtime.
- [ ] Post-outage reconciliation covers Pacts, verifications, webhooks, and deployment records.
- [ ] Queue retries/dedup handle stale/superseded events.
- [ ] CI never suppresses generic errors to slip past release gates.
- [ ] Every exception receives post-verification confirming Broker state is synchronized.

## Conclusion

When the Pact Broker is unreachable or evidence is missing, pipelines must distinguish **confirmed incompatibility**, **unknown due to insufficient evidence**, and **Broker availability errors**. `FAIL` means the contract was violated; `UNKNOWN` means a conclusion cannot be drawn yet; Broker unavailable means no decision could be retrieved. Neither `UNKNOWN` nor an outage equals `PASS`.

In Java/Spring CI/CD, separate build/tests from compatibility release gates, apply bounded retries to infrastructure faults, pin application versions and Pact artifacts, use caches only when fresh and keyed by candidate/environment/policy, and default production to fail-closed. Break-glass applies solely with an incident, approval, compensating evidence, canary, rollback plan, and audit. After an outage, reconciliation must publish verification results, sync deployment/undeployment records, and re-run `can-i-deploy` for active candidates. That preserves incident recovery paths without sacrificing contract testing evidence integrity.
