# Deployment Verification — Verifying Deployments in Release Assurance

## 1. What Is Deployment Verification and Why Is It Needed?

In a software delivery pipeline, the pipeline may report **deploy succeeded** once a deployment tool successfully submits configurations to Kubernetes or a cloud platform. That alone does not prove the approved version is actually serving traffic, the application is functioning correctly, or security controls remain in effect.

**Deployment verification** is the activity of collecting and evaluating **post-deployment evidence** to confirm that a specific release reached the right target, achieved the expected state, satisfied functional and security acceptance criteria, and exhibited no risk signals exceeding defined thresholds. Its outcome informs the decision to continue rollout, hold for observation, roll back, or open an incident.

Within the **SECURITY_SECURITY_ASSURANCE** module, deployment verification sits at the intersection of:

- **Security objectives:** protecting confidentiality, integrity, availability, and specific control objectives.
- **Risk management:** assessing risks from differences in environments, privileges, configurations, data, and the supply chain.
- **Security controls:** confirming critical controls remain enabled, applied to the right subjects, and effective post-change.
- **Testing and audit:** linking the tested version to the running version; retaining traceable evidence.
- **Remediation:** handling findings, containing issues, rolling back, or issuing time-bound authorized exceptions.

A release may be considered **deployed** from a tooling perspective yet **not accepted** from an assurance perspective if post-deployment evidence is missing or fails to meet criteria.

### Learning Objectives

After this lesson, learners can:

1. Distinguish deployment system success messages from evidence of runtime state.
2. Build deployment acceptance criteria grounded in risks, controls, and environments.
3. Verify artifact identity, configuration, application state, and representative security behaviors.
4. Design a **deploy → verify → decide → observe** loop incorporating rollback and post-checks.
5. Produce evidence records supporting audits and traceability from release to live environment.

## 2. What Must Be Verified?

Verification can be organized into five layers. Each layer answers a distinct question and can catch failures missed by the others.

| Layer | Verification Question | Example Evidence |
| --- | --- | --- |
| 1. **Right release** | Does the running artifact match the approved and tested build? | Artifact digest, commit, build provenance, deployment ID, image ID |
| 2. **Right target & config** | Are components placed in the right cluster, namespace, account, region, with proper policies? | Resource spec/runtime snapshot, config revision, policy/IAM diff |
| 3. **Operational readiness** | Can instances serve the expected workload? | Readiness, traffic routing, smoke tests, dependency access, data |
| 4. **Effective security** | Do authentication, authorization, TLS, secret handling, logging/audit, and network controls meet requirements? | Positive/negative security probes, control configs, readback results |
| 5. **Operational safety** | Post-rollout, are there signs of regression, attack, or customer impact? | Error rate, latency, security signals, alerts, canary analysis, rollback status |

No single signal substitutes for all the rest: `Pod Ready` does not prove authorization is right; staging security tests do not prove production configs match staging; low error rates do not prove zero data leakage.

### Three States That Must Be Distinguished

- **Intended state:** the approved state—e.g., image digest, policy version, configuration codified in documents or manifests.
- **Deployed state:** the state the rollout tool reports as applied and action history indicates was executed.
- **Observed runtime state:** what is actually running and exhibiting live behavior in the target environment.

Assurance requires **reconciling all three states**. Divergence between intended state and runtime state can stem from drift, incomplete rollouts, manual edits, sidecars, or controllers mutating resources post-deploy.

## 3. Verification Chain and Decision Points

```mermaid
flowchart TD
    A["Approved release\n+ acceptance criteria"] --> B["Verify artifact\n+ target environment"]
    B --> C{"Eligible to deploy?"}
    C -->|No| X["Block / fix / evaluate exception"]
    C -->|Yes| D["Deploy with event logging"]
    D --> E["Read actual state\n+ verify version"]
    E --> F["Smoke tests + security probes"]
    F --> G["Observe telemetry\nwithin defined window"]
    G --> H{"Acceptance criteria met?"}
    H -->|Yes| I["Accept / expand rollout\n+ store evidence"]
    H -->|No| J["Stop rollout, isolate, or roll back"]
    J --> K["Post-remediation verification\n+ incident/findings"]
    K --> L["Close decision once evidence suffices"]
```

For staged deployments (canary or blue/green), the `E → F → G → H` loop repeats at each traffic increment. If results are unclear due to telemetry loss, the **unknown** condition must be handled explicitly—never automatically treated as passing.

### Pre- and Post-Deployment Gate Points

**Pre-deployment** requires knowing: scope, change/release ID, tested artifact, remaining risks, deployment permissions, target configs and secrets, artifact signing/verification policy, rollout/rollback plan, observation thresholds, and accountable decision-makers.

**Post-deployment** requires confirming: actual running version, replica/traffic status, key business behavior checks, security test outcomes, telemetry within the defined window, unresolved findings, and timestamped accept/hold/rollback decisions.

Note: a passing verification outcome is **scoped and point-in-time**. Configurations, traffic, and threats can change afterward; hence release assurance must integrate continuous monitoring and drift checks.

## 4. Designing Risk-Based Acceptance Criteria

Passing criteria must be concrete, testable, and defined **before rollout**. Avoid vague phrasing like “application stable” or “no security issues”.

| Code | Control / Objective | Illustrative Acceptance Criterion | Action If Unmet |
| --- | --- | --- | --- |
| `DV-01` | Release integrity | Deployed artifact traces to the approved build; no unauthorized version differences | Block promotion or stop rollout |
| `DV-02` | Right target | Cluster, tenant/account, namespace, region, service identity, and config revision match approval | Stop and investigate environment/routing |
| `DV-03` | Readiness | Target ready instances met; traffic routes active; core business smoke tests succeed | Hold traffic on old version or roll back |
| `DV-04` | Authentication / authorization | Authorized users succeed; unauthorized users denied per test cases | Stop rollout; assess severity if bypass exists |
| `DV-05` | Data protection | Valid TLS channel; encryption/config and data paths comply with applicable controls | Block rollout expansion |
| `DV-06` | Logging / detection | Expected sample events present and log/alert pipeline operating properly | Hold/investigate depending on impact |
| `DV-07` | System health | Error/latency/resource metrics within defined thresholds for window and traffic slice | Hold canary or roll back |
| `DV-08` | Recoverability | Valid rollback or forward-fix plan exists, especially with schema/data changes | Do not deploy if required controls are missing |

Values in this table are a **design framework**. Exact thresholds must reflect SLOs, system criticality, historical behavior, and sufficient traffic volume to detect regressions. Never copy generic hypothetical thresholds across all applications.

### Risk-Tiered Matrix

| Change Scope | Depth of Verification to Consider |
| --- | --- |
| Docs or static components not affecting controls | Check artifact, routing, and appropriate smoke tests |
| Standard APIs | Add functional, affected-path authn/authz, and telemetry checks |
| IAM, secrets, firewalls, TLS, or sensitive data flows | Verify effective permissions, deny cases, live config, audit events, and policy approvals |
| Schema, migration, storage, or recovery changes | Verify data compatibility, integrity, reversibility, and forward-fix plans |
| Critical platforms or broad releases | Staged rollout, canary analysis, rollback exercise, longer observation, or enhanced approvals |

## 5. Verifying Artifact Identity and Provenance

Do not check only tags such as `v2.4.1` or `latest`, because tags in many registries can repoint to different contents. When releasing containers, record the immutable digest authorized by the pipeline and verify the link between that artifact and what is executing.

Typical verification steps:

1. From `release_id`, trace commit/revision, CI build run, test results, artifact ID/digest, and corresponding approval.
2. Verify the artifact came from a trusted registry/repository; if policy requires, validate signatures and attestations against the right trust root.
3. Reconcile the deployed manifest against the approved version; confirm target config and deployment identity.
4. Read back the workload at runtime to determine the actual running image/config revision, including sidecar/init containers if in scope.
5. Account for deployment variants: a multi-architecture manifest list digest and a specific platform image digest can differ; matching logic must understand their relationship rather than misflagging different digest types.

**Integrity**, **provenance**, and **runtime correctness** are three distinct properties. A hash does not prove the artifact was built from a trusted source; a signature does not prove zero vulnerabilities; provenance verification does not prove live production configuration is secure. Evidence layers complement one another.

Example release approval record (identifiers are illustrative only):

```yaml
release_id: REL-2026-0112
change_id: CHG-2026-0490
service: payments-api
environment: production
approved:
  source_commit: "e1f2a3b4c5d6"
  build_run: "ci-18760"
  artifact: "registry.example.local/payments-api"
  artifact_digest: "sha256:<real-digest>"
  configuration_revision: "cfg-73"
  policy_bundle_revision: "sec-policy-18"
verification_plan:
  profile: critical-api
  required_checks: [DV-01, DV-02, DV-03, DV-04, DV-05, DV-06, DV-07]
  observation_window_minutes: 30
  decision_owner: release-duty-owner
```

`<real-digest>` is a placeholder, not a valid hash value. Real deployment systems must record real digests and store records with change protection.

### Reconciliation Failures to Detect

- Tests ran on commit A; artifact was built from commit B.
- Admission policy verified artifact X, yet runtime executes artifact Y due to another update.
- Release was approved for namespace A, yet deployment targeted namespace B.
- Side-channel secrets/configs changed after the image was tested without corresponding re-evaluation evidence.
- Deployment succeeded, yet a subset of old instances or one region failed to transition to the expected version.

## 6. Example: Verifying an API Deployment on Kubernetes

Suppose `payments-api` deploys via a Deployment, Service, and Ingress/Gateway in namespace `payments`. The goal is to confirm the approved digest runs in the right environment, did not accidentally expose admin endpoints, and preserved audit logging.

These are **read-only state inspection** commands; verify kube-context and namespace beforehand. They are part of verification and do not by themselves generate an assurance decision.

```bash
# Confirm operating against the intended cluster.
kubectl config current-context

# Inspect rollout and Deployment/Pod status.
kubectl --context prod-cluster -n payments rollout status   deployment/payments-api --timeout=300s

kubectl --context prod-cluster -n payments get deployment payments-api -o wide
kubectl --context prod-cluster -n payments get pods -l app=payments-api -o wide

# Read applied manifest and container images in the Pod template.
kubectl --context prod-cluster -n payments get deployment payments-api   -o jsonpath='{.spec.template.spec.containers[*].image}'

# Read the actual imageID reported by the runtime on selected Pods.
kubectl --context prod-cluster -n payments get pods -l app=payments-api   -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

`prod-cluster`, namespace, labels, and workload names are hypothetical. `rollout status` reports controller rollout progress, **not passing security tests**. Confirm that the label `app=payments-api` selects the complete, accurate workload set; if a zone lacks pods or an old version lingers, also check selectors, ReplicaSets, Services, and EndpointSlices. Run these commands using an identity with appropriate read permissions.

### Checking Readiness and Traffic Routing

In distributed systems, reading Pods alone is insufficient. Cross-check Service selectors, EndpointSlices, Gateway/Ingress, and where requests actually route. For canary deployments, inspect both stable and canary cohorts along with expected traffic splits.

An HTTPS smoke test example targeting an authorized test endpoint:

```bash
# Run only against authorized test endpoints.
curl --fail --silent --show-error   --connect-timeout 5 --max-time 15   https://payments.example.test/health/ready

# Verify endpoint does not disclose content when unauthenticated.
# Capture status code; expected result depends on API contract.
curl --silent --show-error --output /dev/null   --write-out '%{http_code}\n'   --connect-timeout 5 --max-time 15   https://payments.example.test/api/internal/reports
```

Example URLs are placeholders. `/health/ready` typically reflects only programmed readiness checks; clearly define whether it checks critical dependencies. Returning `401` or `403` on an internal endpoint depends on the protection mechanism; if a reverse proxy returns a generic error, still verify that sensitive data **is not returned** and authorized identities operate properly.

### Post-Deployment Security Control Checks

| Control | Practical Verification Method | Limitations to Understand |
| --- | --- | --- |
| Authn | Probe with valid and invalid test tokens/accounts | Never put real secrets or tokens in public evidence |
| Authz | With test principals, verify both allowed and forbidden actions | A single `403` does not prove all roles/tenants |
| TLS | Verify hostname, certificate chain, validity, and TLS policy at endpoint | TLS termination at LB does not prove backend-hop encryption |
| Network policy | Read back rules and test allowed/blocked connections in authorized scope | Rule existence does not prove CNI enforcement |
| Secrets | Confirm secret reference/version, mount permissions, and access-denied paths | Never print secret values into logs or reports |
| Audit / detection | Emit safe test event; confirm ingestion/correlation and alerting | Missing event may reflect pipeline lag; set explicit timeouts |
| Workload identity | Inspect live service account/roles and check effective permissions needed | Right service account name does not guarantee no excess privileges |
| Admission/runtime policies | Check applied policy revision and evaluation/constraint results | Policy presence does not prove coverage of every workload |

In payment systems, ensure tests do not generate unintended financial transactions. Use synthetic tenants, sandbox accounts, or clearly tagged read-only probes; never turn assurance testing into unauthorized business operations.

## 7. Post-Deployment Observation and Canary Decisions

In high-traffic systems, security or availability flaws sometimes appear only when live traffic hits the new version. **Post-deploy observation** adds that visibility, provided a pre-defined measurement framework exists.

Minimum monitoring typically covers:

- **Service health:** 5xx rate, timeouts, appropriate latency percentiles, saturation, and crashes/restarts.
- **Business quality:** transaction failure rates, validation errors, loss of key functions, or output discrepancies.
- **Security signals:** anomalous authentication failures, spikes in `AccessDenied`, policy violations, secret access events, TLS errors, WAF/IDS/SIEM alerts.
- **Monitoring health:** whether logging/metrics/tracing continue delivering complete data tagged accurately with version, route, and environment.
- **Version comparison:** canary vs. stable under comparable traffic mixes, accounting for sample size and background trends.

An illustrative canary plan (**not a universal recommended threshold**):

```yaml
rollout:
  stages:
    - traffic_percent: 5
      observe_minutes: 15
    - traffic_percent: 25
      observe_minutes: 20
    - traffic_percent: 100
      observe_minutes: 30
  gates:
    - id: business-smoke
      expected: pass
    - id: authorization-negative-tests
      expected: pass
    - id: error-rate
      compare: canary_to_stable
      threshold: "project-defined"
    - id: audit-event-arrival
      expected: pass_within_defined_delay
on_failed_gate: hold_and_decide
```

At each stage, an authorized person or system must record **pass / fail / unknown**. When canary traffic is very low, absence of error signals must not be interpreted as a zero error rate. Observation windows must span infrequent flows or async jobs; synthetic traffic or extended monitoring may be required.

Sound decisions weigh both technical evidence and risk: a failing negative authz test is usually far graver than a minor latency blip even if both sit on the same dashboard. Advancing rollout when an indicator is unknown requires explicit rules and authority, never default acceptance.

## 8. Handling Failures, Rollback, and Post-Recovery Verification

When a gate fails, do not simply run `rollback` and close the ticket. Preserve logs/evidence intact, assess impact scope, and verify the service **returned to an acceptable security state**.

Common options:

| Finding | Action to Consider | Follow-Up Verification |
| --- | --- | --- |
| Running digest mismatches approved build | Stop promotion; isolate suspect version | Verify artifact source, deploy permissions, and every instance's state |
| Positive smoke test fails | Hold traffic on stable; fix or roll back | Rerun functional and dependency checks |
| Negative authz test fails; unauthorized access risk | Stop/reduce traffic; isolate entry path; open incident per severity | Read effective permissions and verify prohibited access is blocked |
| Logging/security alerts disrupted | Hold per policy; restore telemetry | Confirm events are logged and received at target pipeline |
| Incompatible database migration | Execute prepared recovery or forward-fix plan | Verify integrity, read/write behavior, schema version, and data |
| No reliable observability data | Hold; restore measurement systems | Re-run observation window with valid telemetry sources |

**Rollback is not always safe or possible.** An application may revert to an old image while data was mutated, queued messages changed format, or the schema moved forward. For irreversible migrations, processes must define backward compatibility, snapshot/backup restore, and forward-fix paths in advance. Never execute ad-hoc data rollbacks outside an approved recovery plan.

Post-rollback, verify: actual image/config revision, routing, core functionality, authn/authz, log/audit health, and traffic-serving capacity. Link to incident/finding records, rollback decision, start–end timestamps, customer impact, and why the release was not accepted.

### Example Failure-Handling Sequence

A canary returns `200` for an unauthorized request to an admin endpoint. This demands prioritizing live access verification rather than ignoring it because `rollout status` and latency look green.

1. Halt canary expansion; capture test evidence (scrubbing sensitive tokens), version, and time range.
2. Reduce or block traffic to the affected version per approved runbook.
3. Re-verify access paths from the test principal and authz behavior on the stable version.
4. Investigate related changes: policy, feature flags, gateway config, code paths, caches, or identity mappings.
5. Record the finding, decision-maker, and re-verification requirement before the next deployment attempt.

## 9. Auditable Evidence: From Release to Runtime

Every verification should generate an immutable or reliably version-tracked contextual record. Missing a key identifier breaks the evidence chain during audits.

| Field Group | Content |
| --- | --- |
| Scope | Release/change ID, service, owner, environment, cluster/account, region, and timestamp |
| Release artifact | Source commit, build run, artifact digest, SBOM/attestation ID when applicable |
| Controls | Control IDs, test plan and security policy revisions, linked risks/exceptions |
| Execution | Deployment run ID, actor/service identity, audit events, per-stage timestamps |
| Observed state | Image/config revision read from target, running instance count, traffic state |
| Checks | Test run ID, safe-scope inputs, expectations, outcomes, telemetry links/snapshots |
| Decision | Pass/fail/unknown, impacted gates, human/software decision-maker, rationale |
| Post-check | Final acceptance time, hold/rollback, incident/finding, accountable owner |

Example JSON result bundle for release automation or audit consumption:

```json
{
  "release_id": "REL-2026-0112",
  "deployment_id": "deploy-8064",
  "environment": "production",
  "verified_at": "2026-11-18T09:05:00Z",
  "approved_artifact_digest": "sha256:<approved>",
  "observed_runtime_artifact": "sha256:<observed>",
  "configuration_revision": "cfg-73",
  "checks": [
    {"id": "DV-01", "result": "pass", "evidence_id": "artifact-check-71"},
    {"id": "DV-04", "result": "pass", "evidence_id": "authz-probe-71"},
    {"id": "DV-06", "result": "unknown", "evidence_id": "audit-ingestion-71"}
  ],
  "decision": "hold",
  "reason": "Insufficient evidence of audit event receipt within the observation window",
  "decision_owner": "release-duty-owner"
}
```

Digests `<approved>` and `<observed>` are placeholders. Real evidence records must contain valid artifact identifiers or verifiable references to them. In the example, `DV-06 = unknown` drives **hold**, rather than auto-converting to `pass`.

### Evidence Retention Principles

- Record explicit timezone timestamps (e.g., UTC), targets, probe types, and test principal permission scope.
- Save reports by run ID and test version; avoid linking solely to live dashboards lacking snapshots/time ranges.
- Protect results against unauthorized edits: access control, audit trails, retention, and checksums/signatures where policy requires.
- Exclude tokens, secrets, real transaction contents, personal data, or sensitive data from summary logs.
- Connect evidence from control/risk → release approval → artifact → deployment → runtime → verification outcome → final decision.

Storage locations and retention periods depend on data classification, internal policy, and legal obligations; do not apply one default retention period across all organizations.

## 10. Organizing Automated Verification in the Pipeline

Automation aims to reduce manual evidence gathering and apply gates consistently. Distinguish three groups:

- **Static/pre-deployment:** policy-as-code, signature/provenance verification, SBOM/vulnerability checks, promotion approvals.
- **Runtime/post-deployment:** live image and config comparison, smoke/security tests, IAM/network readback, log ingestion checks.
- **Observation/continuous:** canary comparisons, SLO indicators, drift detection, alerts on out-of-band configuration changes.

The pseudocode below focuses on decision logic, independent of any specific CI/CD tool:

```text
verify_release(release, target):
    assert approved(release, target)
    assert trusted_artifact(release.artifact_digest)
    assert policy_checks_passed(release)

    execution = deploy(release.artifact_digest, target)
    record(execution.id, release.id, target, execution.timestamp)

    runtime = read_runtime_state(target)
    identity = verify_artifact_mapping(release, runtime)
    environment = verify_target_config(target, release.config_revision)

    functional = run_smoke_tests(target)
    security = run_security_probes(target, release.control_ids)
    telemetry = observe(target, release.observation_window)

    evidence = persist(identity, environment, functional,
                       security, telemetry, execution)

    if any_required_result_is_fail(evidence):
        hold_and_execute_authorized_recovery(target)
        verify_recovered_state(target)
        return REJECTED

    if any_required_result_is_unknown(evidence):
        hold_rollout_and_request_investigation()
        return HOLD

    authorize_next_stage_or_accept(release, target)
    return ACCEPTED
```

`trusted_artifact`, `approved`, and `verify_artifact_mapping` must be defined per actual policy; pseudocode provides no evidence if checks merely return booleans stripped of IDs and source records.

### Roles and Responsibilities

| Role | Typical Responsibility |
| --- | --- |
| Release owner | Owns scope, acceptance decisions, and communicating release status |
| Dev / service owner | Confirms business behavior, test cases, compatibility, and fixes |
| SRE / platform | Executes deployment, runtime checks, traffic, telemetry, rollback, and recovery |
| Security assurance | Defines control-specific gates, reviews security evidence, handles exceptions/findings |
| Independent approver / auditor (when needed) | Verifies evidence origin and sufficiency; provides risk-appropriate segregation of duties |

Exact assignments depend on organizational size and risk level. For critical systems, having one person author, approve, deploy, and verify a change fails segregation-of-duties expectations.

## 11. Common Mistakes

| Flawed Practice | Risk | Remedy |
| --- | --- | --- |
| Relying solely on green pipeline status | Misses unrouted traffic, runtime drift, or failed controls | Read back live state and run criteria-based probes |
| Comparing tag names instead of exact artifacts | Tag repointed or wrong build deployed | Use digests/provenance mapped to runtime |
| Testing only in staging and assuming production parity | Production permissions, secrets, routing, or policies differ | Inspect live target state and behavior separately |
| Running only happy-path smoke tests | Misses authz flaws or disabled logging | Add negative probes and key security-control tests |
| Making every gate binary pass/fail | Lost telemetry gets treated as pass | Include `unknown` status and explicit hold rules |
| Too-short observation, insufficient canary data | Misses high-load bugs, rare queries, background tasks | Set suitable windows, sample sizes, and synthetic probes |
| Assuming rollback completes recovery | Runtime/traffic/schema may not return safely | Run post-recovery checks and record decision |
| Evidence consists only of a live dashboard URL | Cannot reconstruct point-in-time release proof | Lock time range, report run, snapshots, and immutable IDs |

## 12. Practice Scenarios and Self-Assessment Questions

### Exercise 1 — “Deploy Succeeded” Yet Assurance Fails

The pipeline reports `payments-api` Deployment succeeded with 100% pods Ready. Post-deploy, an unauthorized probe to `/api/internal/reports` receives data when the system should have denied access.

**Question:** Can the release be accepted? What must happen first and which evidence should be preserved?

*Hint:* Do not accept. Halt promotion / reduce traffic and respond per severity; save release/commit/digest, target, test principal, redacted access output, gateway/authz config, timestamps, decision, and post-remediation verification.

### Exercise 2 — Right Artifact, Drifted Environment

Runtime artifact digest matches the approved build, yet `cfg-73` applied to only one region while the second region still runs `cfg-72`. Overall smoke tests pass.

**Question:** Is verification complete?

*Hint:* No. Assess config impact, check each region and traffic route, compare against baseline, and run relevant tests. Depending on risk, hold rollout, fix drift, or approve a time-bound exception before concluding.

### Exercise 3 — Audit Signal Lost During Canary

A 5% canary over 15 minutes shows stable latency, no 5xx increase, and passing authz tests, yet the audit log pipeline misses test events because the ingestion service is down.

**Question:** What should the gate result be?

*Hint:* With a mandatory logging/detection criterion, the result is **unknown** or **fail** per gate definition, and rollout must be held; restore telemetry and confirm event arrival within allowed latency. Never infer logging works just because the app threw no errors.

### Exercise 4 — Rollback and Data Changes

A release applied a schema migration. A regression appears and the team wants to revert the binary to the older version, yet the older binary cannot read the new schema.

**Question:** How must the recovery process adapt?

*Hint:* Consult the approved migration/recovery plan for backward compatibility, snapshot/data restoration, or forward-fix options; verify data integrity and application behavior post-remediation. Never run ad-hoc data rollbacks.

### Project Application Checklist

- [ ] Release has a unique ID, artifact digest, and valid approval record.
- [ ] Risk-based verification criteria are published prior to rollout.
- [ ] Artifact, config, target, and runtime are reconciled in the exact environment.
- [ ] Functional smoke tests and control-aligned positive/negative security probes executed.
- [ ] Telemetry is reliable over the observation window; `unknown` handling is defined.
- [ ] Every rollout, hold, rollback, or accept decision has an owner and evidence.
- [ ] Recovery plans and post-recovery checks are accounted for.
- [ ] Records include versions, timestamps, test runs, observed state, and control/risk links.

**Deployment verification** has assurance value only when release acceptance binds to evidence of the **exact running version, exact environment, exact security behavior, and exact timeframe**. Done well, it transforms a deployment notification into an auditable conclusion supporting continuous security assurance.
