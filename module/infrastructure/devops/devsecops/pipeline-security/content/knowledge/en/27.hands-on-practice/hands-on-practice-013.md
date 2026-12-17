# Credential Exposure Drill and Recovery from a Clean Environment

This hands-on lab simulates a credential exposure incident in a CI/CD pipeline and guides teams from detection through verified recovery. In `DEVSECOPS_PIPELINE_SECURITY`, credentials can appear in logs, workspaces, caches, artifacts, environment variables, or runner-issued sessions. A token with source read access poses a different risk than a signing identity or production deploy role; therefore, teams must determine the exact credential type, permission scope, and accessed resources before deciding containment steps.

You will conduct a controlled drill for the fictional service `payments-api`. The scenario begins when CI logs contain a string flagged as a synthetic credential. The team must trace its origin, evaluate associated permissions, preserve evidence, prevent continued session use, isolate runners if needed, rebuild a clean build environment, produce fresh artifacts, and re-verify gates before reopening releases. All credential values here are inert placeholders; never put real secrets in fixtures, logs, or lab documentation.

## 1. Objectives and Deliverables

After completing this lab, you can:

- Recognize signs of credential exposure across logs and CI/CD sources.
- Classify credentials by type, owner, scope, lifetime, and blast radius.
- Coordinate containment, evidence collection, and timeline construction.
- Distinguish deleting a secret from configuration vs. revoking credentials/sessions at the issuer.
- Identify affected runners, workflows, caches, artifacts, and identities.
- Rotate credentials and verify updated trust policies via safe probes.
- Reprovision runner/build environments from verified images and source.
- Rebuild artifacts, regenerate provenance/SBOMs, and re-run security gates.
- Recover in controlled phases with approvals and monitoring.

Final deliverables include an incident record, credential inventory, timeline, containment checklist, evidence register, recovery plan, build record, and verification results. Every action must have an owner and completion evidence. Merely swapping a secret in CI settings or seeing one green workflow run is insufficient to close an incident.

## 2. Drill Safety Rules

This is a combined tabletop and sandbox lab. Use synthetic credentials, test principals, and zero-production-privilege resources. Never intentionally expose real tokens, use personal tokens, paste secrets into issues/chats, create administrative credentials, or run destructive payloads.

Mandatory rules:

- Use inert marker strings such as `FAKE_CI_TOKEN_DO_NOT_USE_001`, never values or formats capable of authenticating.
- Never connect the lab to production cloud accounts, production registries, or production signing keys.
- Use dedicated repositories, runner pools, secret stores, and registries for the exercise.
- Create roles permitted only to read one test resource or write to a sandbox namespace.
- Never enable full environment dumps to hunt for secrets; verify using known fixtures and metadata.
- Never place synthetic values anywhere a real system could accept them as credentials.
- If a real credential is discovered during the drill, halt the lab and trigger real incident procedures.

Facilitators must confirm sandbox scope before starting. Record test account/project names, repository, runner group, registry namespace, and target environment. If you cannot prove a resource belongs to the sandbox, make zero modifications to it.

## 3. Incident Scenario

Acme operates `payments-api` with a release workflow. A metadata verification job printed an environment variable named `PACKAGE_READ_TOKEN` for debugging. Secret scanning detected a credential-like string inside the logs of run `RUN-SANDBOX-1042`. The lab fixture string is `FAKE_CI_TOKEN_DO_NOT_USE_001`; it cannot authenticate anywhere.

Initial facts known to the team:

- The run triggered from branch `release-candidate` in sandbox repository `acme-lab/payments-api`.
- The job ran on runner `runner-lab-07` in pool `sandbox-release`.
- The job held read access to packages in the sandbox registry.
- A package cache was restored before dependency installation ran.
- Container image `payments-api:test` was uploaded to the sandbox namespace.
- It is unknown whether the same workflow revision is used in other repositories.
- It is unconfirmed whether any sessions were created from credentials outside this job.

You must investigate where the synthetic string appeared, what permissions the job held, what data was read/created, and whether involved components can be trusted for recovery. Do not assume that secret scanner detection proves the credential was abused; distinguish exposure, credential validity, and access activity.

## 4. Team Setup and Role Assignments

Designate an Incident Commander (IC) and layer owners. In small labs, one person may cover multiple roles if explicitly documented.

| Role | Drill Responsibilities | Outputs |
|---|---|---|
| Incident Commander | Coordinate, determine severity/scope, approve containment | Incident summary, decision log |
| CI/CD Platform Owner | Verify runs/jobs, workflow revisions, permissions, and queues | CI run records, workflow diffs |
| IAM/Secret Owner | Identify credentials, issuers, scopes, sessions, and rotation | Credential inventory, revocation evidence |
| Runner Owner | Verify runners, images, workspaces, caches, and lifecycles | Runner records, isolation results |
| Registry/Artifact Owner | Trace packages/images, digests, caches, and consumers | Registry audits, quarantine status |
| Security Analyst | Analyze alerts, evidence, and blast radius | Hypothesis register, findings |
| Recovery Lead | Plan clean rebuild and staged restoration | Recovery records, build evidence |
| Scribe/Evidence Custodian | Maintain timeline, evidence references, and custody | Timeline, evidence register |

The IC should designate who holds authority to execute revokes/freezes in the sandbox and who approves lifting holds. In real incidents, implementers should not self-approve production exceptions where policy requires separation of duties.

## 5. Step 1 — Open Incident and Capture Signals

Create an incident ID, e.g., `INC-LAB-013`. Record detection source, timestamp, run/job ID, workflow revision, and flagged fixture identifier. Never copy synthetic strings or any secret values into channels outside the lab.

Initial incident summary should capture:

- Incident ID, `triage` state, and initial severity.
- Reporter, IC, technical lead, and owners.
- Repository, branch/ref, commit SHA, and workflow path.
- Run ID, attempt, job ID, runner ID, and timestamp.
- Variable/secret reference name, expected credential type, and owner.
- Involved artifact/cache/registry namespaces.
- Confirmed facts, hypotheses, and unknowns.
- Containment under consideration and permissions required to execute.

Never log token values in incident records. Use `credential_ref=secret://sandbox/package-read-token`, secret version ID, or key ID. For synthetic fixtures, record `fixture_id=FAKE-CREDENTIAL-01` and a hash if exact dataset identification is needed.

## 6. Step 2 — Classify Credentials and Assess Blast Radius

Not all credentials carry equal impact. Identify credential type, issuer, permissions, resource scope, lifetime, and potential usage locations.

| Credential Type | Examples | Risks to Assess |
|---|---|---|
| CI job token | Token issued by CI platform to a job | Repository, artifact, package permissions, and job/session duration |
| Personal access token | User or bot token | Scope, owner, expiry, storage location, and non-CI privileges |
| Registry token | Read/push/delete packages | Namespace, package scope, tag overwrite, and pull/push audits |
| OIDC workload identity | Token exchanged for cloud roles | Issuer, audience, subject, repository/ref/workflow claims, and sessions |
| Cloud access key/session | IAM key or assume-role session | API permissions, resource scope, session duration, and persistence |
| Signing identity/key | Key or service identity signing artifacts | Signed artifacts, key custody, and trust policies |
| Deployment credential | Cloud/Kubernetes deploy identity | Environment, cluster, namespace, resources, and indirect privileges |
| Secret manager credential | Permission to read secrets/versions | Accessible secrets and secret access audits |

For the scenario's credential, document:

- Credential reference and type.
- Issuer/secret manager and owner.
- Associated principal/service account.
- Exact permissions and resource scope.
- Issue timestamp, expiry, and last rotation.
- Which jobs/runs/repositories could read it.
- Recorded sessions or API calls.
- Potential copies across logs, caches, workspaces, or artifacts.

Evaluate three separate questions: was the string exposed; was the credential actually valid; is there evidence the credential was used? With an inert fixture, validity is "unable to authenticate"; the lab still exercises the exposure response workflow.

## 7. Step 3 — Build Timeline and Scope

Collect events from the CI platform, secret manager, identity provider, runners, registries, and artifact stores. Correlate by run ID, job ID, principal/session ID, cache key, and digest.

| Milestone | Sources to Inspect | Questions |
|---|---|---|
| Workflow trigger | CI events/audits | Who or what event triggered the run? |
| Job start | CI job logs | Which runner and workflow revision executed? |
| Secret access | Secret manager audits | Which job/principal read the secret reference? |
| Token/session issuance | IAM/OIDC audits | Were tokens/sessions issued or exchanged? |
| Cache restore | CI/cache audits | Which cache keys were read and who wrote them? |
| Dependency fetch | Registry/package audits | Which packages were pulled from which origins? |
| Artifact upload | CI/artifact/registry audits | Which artifact digests were created and uploaded? |
| Downstream use | Consumer/deployment audits | Did any jobs/services pull or deploy that digest? |
| Containment | CI/IAM/runner audits | When did freezes, revocations, drains, or quarantines take effect? |

Each event records event time, ingestion time, timezone, source, object ID, and confidence. If logs are unavailable or expired, record `unknown` and an evidence gap; never conclude zero activity solely from missing logs.

## 8. Step 4 — Preserve Evidence Prior to Destructive Actions

When safe, preserve metadata and logs before wiping runners, workspaces, caches, or artifacts. In real incidents, urgent containment may outweigh complete collection; if so, document the rationale and potentially lost data.

Evidence to collect:

- CI workflow/run/job logs, event payloads, and permission snapshots.
- Repository ID, commit SHA, PR/ref, and workflow revision.
- Runner ID, group, image digest, instance ID, and job assignment.
- Secret reference, secret version ID, owner, and access audits.
- OIDC issuer/audience/subject metadata, principal, and session ID.
- IAM role/policy snapshots and API audit events.
- Cache keys, writer/reader run IDs, scopes, and timestamps.
- Package coordinates, registry URIs, artifact digests, and tag history.
- Provenance/SBOM/signature/test/scan references if generated.
- Deployment records and runtime digests if consumers exist.

Keep read-only exports in an evidence store. Record collector, collection timestamp, checksum, and access group. Never insert tokens, private keys, or secret values into the evidence register. If original logs contain real credentials, restrict access to originals, generate redacted copies for sharing, and execute revocation/rotation per incident procedures.

## 9. Step 5 — Containment Across Credentials and Control Planes

Containment must stop continued issuance or use of credentials. Removing a secret from CI settings blocks only some future reads; it does not automatically revoke already issued tokens or active sessions.

Reference sequence in the sandbox:

1. Pause affected job/release queues if jobs could continue using the credential.
2. Block new credential/session issuance from the relevant issuer or secret manager.
3. Revoke tokens/sessions/keys using provider mechanisms.
4. Rotate static credentials if continued operation is required.
5. Inspect access audits to confirm whether legacy principals remain active.
6. Drain runners from pools and isolate instances if compromise is suspected.
7. Quarantine caches/artifacts if origins or contents are untrustworthy.
8. Confirm at each control plane that actions took effect.

Never apply a single generic action to every credential type. OIDC sessions, PATs, registry tokens, and signing keys have different revocation mechanics. Document exact APIs/control planes used and confirmation evidence. If an issuer cannot revoke active sessions immediately, record expiration time, tighten trust policies, block APIs/resources, and monitor legacy principals.

## 10. Step 6 — Practice Revoking/Rotating with Synthetic Credentials

In the lab, create a synthetic secret reference or test credential holding read permission to one sample package. Do not enter the fixture `FAKE_CI_TOKEN_DO_NOT_USE_001` into the secret manager as an authenticating token.

Follow this checklist:

- Confirm the test credential has an owner and narrow scope.
- Record the secret version ID or test credential ID.
- Record which job/service identities are permitted to read it.
- Pause test jobs.
- Disable/delete the secret reference in the CI sandbox if appropriate.
- Revoke the test credential at the issuer/mock provider.
- Create a fresh credential if the scenario requires continuing builds.
- Update the secret reference and confirm authorized consumers read it successfully.
- Test the legacy credential against a mock validation endpoint or provider test to confirm denial.
- Verify audit records for both revocation and the denied attempt.

Never test real credentials by firing requests at production APIs. To verify invalidation, use sandbox issuers or provider-reported revocation states. Never put credential values into shell commands, process arguments, or outputs.

## 11. Step 7 — Verify OIDC Trust and Sessions

If credential exposure involves workload identities, audit trust relationships rather than secret stores alone. Workflows can avoid storing long-lived tokens yet still receive overly broad sessions if issuer/audience/subject conditions are loose.

Verify:

- Issuer matches the exact trusted CI platform/tenant.
- Audience is restricted to the exact resource/provider.
- Subject binds repository, workflow, ref, and environment.
- Whether pull requests/forks can satisfy trust conditions.
- Which workflow revisions or reusable workflows can request tokens.
- Whether roles hold least privilege and appropriate session durations.
- Whether old sessions expired/revoked and whether audits show API calls post-exposure.
- Whether trust policies can be altered by the very workflow using the role.

Practice in the sandbox with two cases: an identity from an authorized repository/ref and an identity from an unauthorized repository/ref. The first receives only the test role reading one resource; the second must be denied. Save verified claims and audit events without saving bearer tokens.

## 12. Step 8 — Evaluate Runners, Workspaces, and Caches

Credentials can linger in process memory, workspaces, temporary files, or caches. Persistent runners risk retaining data from prior jobs; even ephemeral runners can leave volumes, snapshots, or external caches behind.

Inspect:

- Runner ID, group, image version/digest, and lifecycle.
- Which jobs ran before/after on the same runner.
- Whether workspaces and temporary directories may hold credential files.
- Whether processes/services could retain sessions or environment variables.
- Which cache keys were restored/written and writer trust levels.
- Whether caches could contain package archives, configs, or credentials.
- Whether cleanup executed and was verified.
- Where instances, volumes, snapshots, and logs are stored.

If a runner is suspected of compromise, drain it from the pool; preserve required evidence if safe; revoke identities; and provision fresh runners from verified images. Never merely delete the workspace and return the old runner to service. Quarantine/invalidate caches of unclear provenance; never consume them during clean rebuilds.

## 13. Step 9 — Identify Affected Artifacts and Downstream Consumers

Package-read credentials may permit only downloads, whereas publish or deploy credentials can alter artifacts and environments. Accurate privilege assessment prevents both missed impacts and unnecessary scope creep.

Collect:

- Artifact/package IDs, names, versions, digests, and registry namespaces.
- Producer run/job IDs, commit SHAs, and workflow revisions.
- Push/pull/delete/overwrite/retag events and principals.
- SBOM, provenance, signature, and scan evidence.
- Downstream workflows/services that pulled the digest.
- Deployment IDs, environments, resources, and runtime digests.
- Whether artifacts/caches replicated to mirrors or other stores.

If the credential held only read permissions, determine which packages were accessible and whether any were sensitive. If it held write permissions, verify whether packages/tags/digests changed. If a deploy role could update resources, reconcile cloud/Kubernetes audits against deployment records.

Never rely on tag names as proof of content. Record digests. Quarantine suspect artifacts by digest and check consumers that pulled or deployed them.

## 14. Step 10 — Create a Clean Rebuild Plan

Before rebuilding, identify inputs that must be replaced or verified. Clean rebuilds must avoid runners, workspaces, caches, or workflow revisions inside the suspect scope.

Input checklist:

- Reviewed source repository and commit SHA.
- Pinned and verified workflows/actions/reusable workflows.
- Fresh runner image with approved digest and baseline.
- Toolchains/compilers/package managers with verified versions and checksums/signatures.
- Reviewed dependency lockfiles; allowlisted registries/namespaces.
- Legacy caches invalidated or proven trustworthy.
- Build jobs hold zero signing keys or production deploy credentials.
- Network egress restricted to required dependency/build services.
- Target artifact store enforces access controls and digest immutability.
- Build record captures source, workflow, builder, materials, and output digest.

If root cause is not yet fully established, document open hypotheses and why rebuild inputs remain trusted. Never label a rebuild "clean" without evidence of image provenance, provisioning, and runner permissions.

## 15. Step 11 — Reprovision Runners from Clean Images

Execute on the sandbox runner pool:

1. Drain old runners and log runner IDs/associated jobs.
2. Preserve needed logs/snapshots per evidence procedures.
3. Revoke legacy registration/instance identities if at risk.
4. Provision fresh instances from verified image digests.
5. Install runner agents and toolchains from approved sources.
6. Enforce unprivileged users, isolated filesystems/workspaces, and restricted network egress.
7. Configure cleanup, ephemeral lifecycles, and separate cache namespaces.
8. Grant short-lived identities scoped strictly for test jobs.
9. Run secretless health/configuration tests.
10. Run fixture builds with no publish/deploy and inspect logs/audits.

Never reuse snapshots of suspect runners merely by changing hostnames or registration tokens. If runner images are shared, inspect the image build pipeline and its dependencies. Record image digest, provisioning record, agent version, and test results in the recovery record.

## 16. Step 12 — Rebuild Artifacts and Generate Fresh Evidence

Build from verified source revisions and environments. Never consume legacy artifacts as inputs if they fall inside the suspect scope.

Build records must capture:

- Repository ID and commit SHA.
- Workflow revision, run ID, attempt, and job ID.
- Runner image digest and builder identity.
- Toolchain versions/digests and build flags.
- Lockfile digest, package coordinates, and registry sources.
- Caches used or confirmation that caching was disabled.
- Artifact type, size, and post-packaging digest.
- SBOM, provenance, test/scan reports, and signature references.
- Build timestamp and triggering user/identity.

The new artifact is a new object. Never overwrite old digests or reuse tags without preserving history. If build outputs differ from prior artifacts, account for differences via toolchain, dependencies, timestamps, or remediations; investigate unexplained differences.

## 17. Step 13 — Re-verify Security Gates Prior to Promotion

Re-run mandatory gates on the fresh source snapshot or artifact. Legacy reports never carry over automatically to a new digest.

| Gate | How to Verify | Expected Evidence |
|---|---|---|
| Unit/integration tests | Run tests on new revision | Test suite revision, run ID, result |
| SAST | Scan approved source commit | Commit SHA, scanner/rule version, findings |
| SCA | Scan lockfile/SBOM | Package identity, database timestamp, policy result |
| Secret scan | Scan source and artifact metadata | Report containing zero secret values |
| Image scan | Scan new image digest | Digest, scanner version, result |
| Provenance | Verify source, builder, and invocation | Attestation subject/source/builder claims |
| Signature | Verify signer/issuer and subject digest | Signature result and signer identity |
| Approval | Verify environment/release approval | Approver, digest, and target environment |
| Deployment policy | Verify identity/resource scope | Policy result, denied test, and audit |

Gates must fail closed on missing evidence, digest mismatches, scanner errors, or invalid approvals. Never use `continue-on-error` to mask scanner failures. Explicitly record `passed`, `failed`, `error`, `not_run`, or `stale`.

## 18. Step 14 — Recover in Phased Stages

Do not reopen all releases/deployments simultaneously. Use stages with explicit entry/exit criteria:

| Stage | Activity | Advancement Criteria |
|---|---|---|
| Contained | Affected jobs/releases halted; credentials/sessions handled | Audits confirm zero malicious activity remains in scope |
| Clean validation | Fresh runners execute lint/test/scan with zero release secrets | Image, source, workflow, and toolchain verified |
| Trusted build | Build new artifact from approved commit | Digest, build record, and provenance generated |
| Quarantine publish | Store new artifact in unpromoted namespace | Signature, SBOM, and gates pass |
| Staging | Deploy via dedicated staging identity | Health, runtime digest, and audits match |
| Canary production | Limited rollout after independent approval | Monitoring detects zero anomalies |
| Full restoration | Reopen releases/deploys per policy | IC and service owner confirm recovery criteria |

If any stage uncovers lingering active legacy credentials, runner drift, digest mismatches, or gate errors, halt expansion and revert to containment. Freezes may be lifted only by authorized principals within explicitly approved scopes.

## 19. Step 15 — Post-Recovery Monitoring

After reopening, heighten monitoring for a window defined by the IC/security owner based on risk.

Monitor:

- Access from legacy principals/tokens or unusual sessions.
- OIDC exchanges from repositories/refs/workflows outside trust policy.
- Secret manager accesses inconsistent with job/service duties.
- Runner image drift, new runner registrations, or cleanup failures.
- Unusual cache writers/readers or cross-trust-level cache restores.
- Registry pushes/overwrites/deletes/retags from unexpected principals.
- Artifact digests mismatching provenance, signatures, or deployment records.
- Skipped, timed-out, or stale-database security gates.
- Deployments outside release records or environment approvals.
- Service health, error rate, and runtime behavior alerts.

Assign monitoring owners, dashboard/query references, alert routes, and exit criteria for heightened monitoring. If recurrence is detected, open an incident or trigger containment per runbook rather than waiting out the monitoring window.

## 20. Inject-Based Tabletop Exercise

Facilitators present these injects sequentially. Teams take a short window to agree on decisions, owners, and evidence to collect. Make zero production changes.

| Inject | New Information | Questions for the Team |
|---|---|---|
| I-01 | Secret scanner flags fixture in CI logs | Who is IC? What data must be preserved? |
| I-02 | Job holds read permission on sandbox package registry | What is the credential scope? Is revocation needed? |
| I-03 | Runner is persistent and previously ran a PR job | Must we drain/isolate? Which evidence must be retained? |
| I-04 | Cache was written by a PR job and restored in release | Is the cache still trustworthy? Which artifacts are impacted? |
| I-05 | Registry audit shows an image digest was uploaded | Which digests and downstream consumers must be traced? |
| I-06 | OIDC role trust checks only the organization | Which subject/ref/environment conditions must be added? |
| I-07 | Old credential deleted from CI yet session remains active | Who revokes the session at the issuer and how is it verified? |
| I-08 | Fresh runner provisioned yet reused old cache | Is the clean rebuild truly clean? |
| I-09 | New scan report does not reference the artifact digest | Can promotion proceed? |
| I-10 | Staging deploy passes health checks; production approval absent | Can the production freeze be lifted? |

For each inject, record decision, owner, deadline, evidence, and state transition conditions. Facilitators should withhold answers initially and require teams to justify decisions from policy and data.

## 21. Worksheet — Credential Inventory

Add one row per involved credential or identity. Never record secret values.

| ID | Credential Reference | Type | Issuer/Owner | Scope | Consumers | Expiry/Session | Exposure State | Action/Evidence |
|---|---|---|---|---|---|---|---|---|
| C-01 | `secret://sandbox/package-read-token` | Registry read | Registry owner | Sandbox package namespace | Build job | Per test provider | Fixture found in log | Revoke/verify test result |
| C-02 | `oidc://sandbox/release-role` | OIDC role | IAM owner | Sandbox release resource | Release workflow | Session-limited | Unknown | Review claims/audit |
| C-03 | `signer://sandbox/test-signer` | Signing identity | Signing owner | Test artifact namespace | Sign job | Per lab policy | Not exposed | Verify isolation |

Add states `confirmed`, `suspected`, `unknown`, or `ruled_out`. If a credential does not exist in the lab, record `not_present` rather than creating dummy credentials just to populate the table.

## 22. Worksheet — Incident Timeline and Evidence Register

| Event ID | Event Time | Source | Object ID | Description | Confidence | Evidence ID |
|---|---|---|---|---|---|---|
| EV-01 | `<RFC3339>` | CI platform | `RUN-SANDBOX-1042` | Run flagged fixture | Confirmed | E-001 |
| EV-02 | `<RFC3339>` | Secret audit | `<secret-version-id>` | Job read secret reference | Unknown | E-002 |
| EV-03 | `<RFC3339>` | Runner audit | `runner-lab-07` | Runner executed job | Confirmed | E-003 |
| EV-04 | `<RFC3339>` | Registry audit | `<artifact-digest>` | Artifact uploaded | Confirmed | E-004 |
| EV-05 | `<RFC3339>` | IAM audit | `<session-id>` | Session issuance/revocation | Pending | E-005 |

This is illustrative data. In practice, substitute sandbox timestamps and IDs. The evidence register must also track collector, collection time, storage reference, checksum, classification, and access owner. Never guess event times or object IDs.

## 23. Worksheet — Containment Decision Log

| Decision ID | Decision | Scope | Decision Maker | Implementing Owner | Verification |
|---|---|---|---|---|---|
| D-01 | Pause release queue | Sandbox repository | IC | CI owner | CI admin audit |
| D-02 | Revoke test credential | Package read identity | IAM owner | IAM owner | Provider revoke record + denied test |
| D-03 | Drain runner | `sandbox-release` | IC/runner owner | Runner owner | Runner state/assignment audit |
| D-04 | Quarantine artifact | Sandbox digest | Registry owner | Registry owner | Promotion denied test |

Each decision requires rationale, evidence, residual risk, and review timestamp. If a decision changes, create a new decision record linking to the prior one; never delete history.

## 24. Worksheet — Clean Rebuild Record

| Field | Required Value |
|---|---|
| Incident ID | `INC-LAB-013` |
| Repository/commit SHA | Reviewed full immutable SHA |
| Workflow revision | Commit SHA of workflow and reusable workflows |
| Runner image | Verified version and digest |
| Toolchain | Name, version, digest/checksum |
| Dependencies | Lockfile digest, package coordinates, registry sources |
| Cache | Invalidated or evidence verifying writer/integrity |
| Build run/job | Run ID, attempt, job ID |
| Builder identity | Principal/service identity |
| Artifact | Type, size, digest |
| SBOM/provenance | References and subject digest |
| Security gates | Tool/rule/database versions and status |
| Signature | Signer identity, issuer, and verification result |
| Approval | Approver, digest, environment, and timestamp |

Never mark a clean rebuild complete when missing source SHA, runner image digest, or artifact digest. If a field does not apply, record the rationale and approver.

## 25. Sample Recovery Decision

```yaml
incident_id: INC-LAB-013
recovery:
  repository: acme-lab/payments-api
  source_commit: <REVIEWED_FULL_COMMIT_SHA>
  workflow_revision: <REVIEWED_WORKFLOW_SHA>
  runner_image_digest: sha256:<LAB_RUNNER_IMAGE_DIGEST>
  credential_rotation_ref: <SANDBOX_PROVIDER_EVENT>
  old_credential_state: revoked_or_not_applicable
  artifact_digest: sha256:<NEW_ARTIFACT_DIGEST>
  provenance_ref: <VERIFIED_ATTESTATION_REF>
  sbom_ref: <SBOM_REF>
  required_gates:
    tests: passed
    sast: passed
    sca: passed
    image_scan: passed
    provenance: verified
    signature: verified
  deployment:
    environment: staging
    approval_ref: <APPROVAL_RECORD>
    runtime_digest: sha256:<DEPLOYED_DIGEST>
decision:
  state: staged_restore_allowed
  approved_by: <AUTHORIZED_LAB_APPROVER>
  decided_at: <RFC3339_TIMESTAMP>
  monitoring_owner: <ON_CALL_OWNER>
```

Angle-bracketed values are placeholders. The schema is illustrative; real systems must validate against internal schemas. Never store credential values. `old_credential_state` must reflect issuer/provider outputs or `unknown`; never assume revoked merely because a secret reference was deleted.

## 26. Drill Evaluation Rubric

| Criterion | Meets Expectations | Needs Improvement |
|---|---|---|
| Coordination | Clear IC, owners, and escalation | Nobody accountable for decisions |
| Credential assessment | Distinguishes exposure, validity, scope, and usage | Only notes "secret leaked" without scoping privileges |
| Evidence | Logs/references, timestamps, collector, and checksums | Screenshots or chat messages only |
| Containment | Revoke/freeze/isolate confirmed from control planes | Requests sent or CI secret deleted without verification |
| Runner/cache | Evaluates persistence, writer/reader, and image origin | Reuses runners/caches of unclear provenance |
| Artifact | Traces digests and consumers | Relies on tags or artifact names only |
| Clean rebuild | Source, workflow, runner, toolchain, and dependencies verified | Builds in old environments or with unverified inputs |
| Security gates | Fresh reports bound to exact digest and policy context | Reuses old reports or ignores scanner errors |
| Recovery | Phased reopening with approvals | Lifts full freeze after one passing build |
| Handoff | Summary, decisions, actions, and next checkpoint | Next on-call must infer state |

Teams may score each criterion `0 = absent`, `1 = partial`, `2 = achieved`. Document evidence for every score of 2. Total scores track drill improvement over time and do not replace formal severity or risk assessments.

## 27. Common Mistakes in Credential Exposure Drills

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting secrets only from CI | Issued tokens/sessions may stay active | Revoke at issuer/provider and inspect audits |
| Failing to scope privileges | Misses registries, cloud roles, or consumers | Build credential inventory and blast-radius map |
| Rotating without saving evidence | Hard to prove timing and affected credentials | Record key/version/session IDs and provider events |
| Dumping raw environment to investigate | Creates extra secret leakage | Collect metadata safely without printing secrets |
| Wiping only the workspace | Runner persistence or caches survive | Drain/isolate and reprovision clean runners |
| Reusing legacy caches | Poisoned data enters clean builds | Invalidate/quarantine caches of unclear origin |
| Changing only artifact tags | Consumers may still pull old digests | Quarantine digests and trace deployments |
| Rebuilding on the same runner | Fails to eliminate builder compromise | Build clean runner images and verify toolchains |
| Reusing old scan reports | Evidence does not describe the new artifact | Re-run gates on the exact new digest |
| Lifting freeze when alerts clear | Persistence or old credentials may remain | Enforce recovery criteria and approvals |
| Missing handoff | Next shift repeats steps or reopens wrong access | Maintain handoff records and next-action owners |

## 28. Lab Completion Checklist

- [ ] Sandbox scope and synthetic credential rules confirmed.
- [ ] Incident ID, IC, technical lead, and workstream owners assigned.
- [ ] Credential inventory records type, issuer, owner, scope, expiry, and consumers.
- [ ] Exposure, credential validity, and access activity evaluated separately.
- [ ] CI run/job, workflow revision, commit SHA, and runner ID recorded.
- [ ] Secret manager/IAM/OIDC audits inspected per authorized access.
- [ ] Evidence preserved with source, timestamp, collector, and checksum.
- [ ] Relevant release queues/jobs paused and confirmed.
- [ ] Test credentials/sessions revoked at issuer/mock provider.
- [ ] Runners drained/isolated as needed; fresh runners provisioned from clean images.
- [ ] Caches of unclear origin invalidated/quarantined.
- [ ] Artifact digests and downstream consumers identified.
- [ ] Source/workflow/toolchain/dependencies verified prior to rebuild.
- [ ] New artifact has digest, SBOM, and provenance.
- [ ] Test/scan/signature/approval evidence bound to exact artifact digest.
- [ ] Staging recovered first; production opened only after separate approval.
- [ ] Heightened monitoring has owner and exit criteria.
- [ ] Decision log, action tracker, and on-call handoff updated.
- [ ] Zero real secrets present in fixtures, shared logs, or lab docs.

## 29. Lab Conclusion

Credential exposure drills exercise the full response chain: detection, privilege classification, evidence preservation, containment, revocation/rotation, runner/cache isolation, artifact tracing, clean rebuild, and staged recovery. Verify credentials at the issuer rather than merely deleting secret references; inspect runners and caches capable of retaining state; use verified source, workflows, toolchains, and dependencies to produce fresh artifacts; and re-run security gates against the exact new digest.

Success is not measured by how fast the pipeline turns back on. It is measured by proving legacy credentials are no longer accepted, blast radius has been assessed, new artifacts carry verifiable provenance, and deployments reopen strictly under appropriate permissions and approvals. Clear incident records, evidence registers, and handoffs keep teams operating safely across shifts and groups.
