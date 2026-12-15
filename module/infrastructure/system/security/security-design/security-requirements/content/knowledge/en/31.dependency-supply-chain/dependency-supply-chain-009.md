# CI pipeline protection

## 1. Objectives of protecting CI pipelines

CI pipelines execute code from repositories, dependencies, plugins, and automation tools. Depending on granted privileges, a job can read source code, retrieve secrets, produce artifacts, write to registries, or request deployments. Therefore, a pipeline is a privileged code-execution system and a critical link in the software supply chain.

In the **Dependency and supply chain** chapter of module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, this lesson translates CI protection goals into concrete requirements on authentication, authorization, data, logging, and recovery. Scope covers CI producing builds and handoff points to signing, release, and deployment; it does not assume every CI job needs CD privileges.

The verifiable goal is: **low-trust code cannot gain higher privileges out of policy; accepted artifacts must trace back to exact sources, build processes, and evidence; pipeline incidents can be isolated and recovered under control**.

After this lesson, learners need to be able to:

- Identify assets and trust boundaries from trigger events to used artifacts.
- Specify privileges per job type, code source, and execution environment.
- Write test criteria for triggers, inputs, runners, secrets, caches, artifacts, and release gates.
- Design audits, incident response, and recovery fitting pipeline risk levels.

Requirement IDs, privileges, and thresholds in this lesson are specification examples needing adjustment to architecture. [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html) provides context on protecting SCM, execution environments, IAM, and integrity; the requirements below do not claim certification against any specific compliance level.

## 2. Assets and threat model

### 2.1. What pipelines need to protect

| Asset | What to protect | An abuse path |
| --- | --- | --- |
| Source and build config | Integrity, authorized reader scope | Workflow or script altered to exfiltrate code |
| Job credentials | Access scope and lifetime | Dependency executes code and reads tokens inside process |
| Runner and runner network | Cross-job isolation, host privileges, and network paths | Job leaves code on shared host or calls internal services |
| Cache and artifacts | Origin, content, and usage rights | Low-trust job feeds data into release job |
| Verification evidence | Right producer, revision, and scope | Fake reports or old commit results reused |
| Registry and deploy targets | Accept only exact permitted artifacts | Job overwrites tags or deploys directly bypassing gates |
| Audits and protection configs | Traceability, tamper resistance | Someone altering policy simultaneously erases trails |

### 2.2. Threat actors and assumed capabilities

Attackers can open pull requests, control contents on their own branches, edit titles/descriptions, supply dependencies, or influence integrations. In some scenarios, they compromise developer accounts, bot tokens, or runners.

Do not treat private repositories, internal-member submitters, or green job runs as proof that executed code is safe. Trust levels must bind to concrete sources, how changes were accepted, and needed privileges.

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Editing workflows, build scripts, or check rules to self-grant rights | Bypassing controls or releasing invalid artifacts |
| R-02 | PR code or external input running inside privileged jobs | Stealing tokens, altering repos, compromising target environments |
| R-03 | Shared runners retaining malicious state | Subsequent jobs interfered with or cross-project data leaks |
| R-04 | Network-fetched dependencies/actions/scripts changing | Uncontrolled code executing on runners |
| R-05 | Caches, artifacts, or reports from unsuitable producers trusted | Poisoning builds or spoofing release conditions |
| R-06 | Overly broad tokens, broad trust policies, or secrets logged | Blast radius expanding beyond a single job |
| R-07 | Lacking audits, recovering from old runners, or unbounded bypasses | Unable to determine impact scope and recurring incidents |

Supply chain models must examine both source integrity and build integrity: properly accepted source can still be swapped during build or distribution. [SLSA describes threats across multiple links](https://slsa.dev/spec/v1.2/threats-overview); protecting one isolated step does not prove the whole chain is controlled.

## 3. Trust zoning before assigning privileges

An illustrative architecture has three zones:

```mermaid
flowchart LR
    U[PR or untrusted source] --> T[Test in restricted zone]
    T --> Q[Results bound to revision and producer]
    S[Accepted source] --> B[Controlled release build]
    B --> A[Digest-addressed artifact and evidence]
    A --> V[Verify policy prior to promotion]
    V --> D[Narrow-privilege publisher or deployer]
    Q --> V
```

The diagram allows test results to serve as one decision input only after verifying source and scope. It forbids low-trust jobs from sending a self-written `PASS` file and asking high-privilege jobs to execute bundled contents.

| Zone | Primary inputs | Illustrative privileges |
| --- | --- | --- |
| Untrusted code testing | PRs, unapproved branches, event data | Read needed source, zero production secrets, no release writes |
| Release build | Accepted source revision, controlled tools | Read needed dependencies, write artifacts to scoped staging area |
| Signing/release/deploy | Identified artifacts and verified evidence | Signing, publishing, or deploying scoped strictly by purpose and environment |

“Accepted” does not mean code cannot be malicious. Design still needs least privilege and isolation; if a build genuinely needs a credential, specify why, permitted resources, and impact if build code abuses it.

## 4. Requirements for workflows, triggers, and inputs

### CP-01 — Protect pipeline definitions and their policies

**Requirement:** Workflows, build scripts, runner configs, pipeline dependencies, and release decision rules must have owners, be version-controlled, and pass proportional change controls. Review scope goes beyond the workflow directory: a script invoked by a workflow can alter behavior entirely.

Proposers must not downgrade required checks, enable bypasses, or edit trust policies to force through their own pending change. Administrative privileges stronger than gates must be identified, restricted, and separately audited. For policy-permitted low-risk automated changes, automation conditions must be explicit and never extend to sensitive privilege edits.

**Acceptance criteria:** Attempt editing workflows, invoked scripts, and protection rules in a sandbox. Changes failing policy cannot produce accepted releases. Check APIs, bots, and settings outside Git too; protecting only a YAML file is insufficient.

### CP-02 — Classify trigger contexts and executing code sources

**Requirement:** Every trigger needs a contract specifying workflow source, actually checked-out source revision, actor, externally received data, and maximum privileges. Event names or PR labels do not grant trust to code inside.

For instance, in GitHub Actions, `pull_request_target` and `workflow_run` carry different privilege contexts than standard PR flows. [Workflow trigger event docs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) highlight those differences and related warnings. A workflow living on a trusted branch remains dangerous if it checks out and runs untrusted PR code with privileged credentials.

High-privilege jobs must not arbitrarily execute scripts from low-trust job artifacts. If accepting outputs from that zone, verify producer, run, revision, and data type; treat it as untrusted data. Re-labeling or passing into a new workflow does not elevate input trustworthiness.

**Acceptance criteria:** Code from unapproved forks/PRs receives zero publish, deploy, signing, or sensitive-secret privileges. Test manual triggers, reruns, and chained workflows too; privileges must depend on valid contexts, not merely that a job was triggered.

### CP-03 — External inputs must not become arbitrary commands or paths

**Requirement:** Titles, branch names, commit messages, dispatch parameters, and API payloads must be treated strictly as data. Do not interpolate them directly into shell scripts, execution expressions, or `eval` calls. Validate schemas/values for inputs selecting environments, resources, paths, or tools.

Example handling contract:

```text
receiveRequest(event):
    context = validateEventAndActor(event)
    target = selectFromConfiguredTargets(event.requestedTarget)
    revision = validateRevisionForThisTrigger(event, context)

    runToolWithStructuredArguments(
        executable = configuredTool,
        arguments = ["check", "--revision", revision],
        workingDirectory = controlledWorkspace
    )
```

This is pseudocode. Argument passing must fit the runtime; moving inputs into environment variables remains unsafe if later steps use `eval` or re-interpret them as code. Path inputs must be confined inside allowed workspaces/resources, not merely filtered for a few shell characters.

**Acceptance criteria:** Test inputs containing shell control characters, newlines, path traversals, and unlisted environment names trigger no side actions or unauthorized targets. Tests use benign markers rather than running destructive commands to prove injection.

## 5. Identity, job permissions, and credentials

### CP-04 — Least privilege at job and target resource levels

**Requirement:** Every job holds an identity and privileges fitting its exact needs. Test jobs do not implicitly hold source write rights; build jobs do not implicitly hold deploy rights. Publish, evidence-generation, and deploy permissions must be scoped by target resource, environment, and usage window.

Check effective permissions across layers: org/repo defaults, workflow configs, job permissions, cloud IAM, and credentials used internally by integrations. Not passing a token into a script does not guarantee an action cannot access tokens via platform context.

Example config snippet illustrating minimum permission strictly for reading repositories:

```yaml
permissions:
  contents: read
```

[GitHub Actions workflow syntax docs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions) describe workflow- and job-level permissions. Projects must verify effective permissions per event; that YAML snippet does not replace cloud, registry, or runner policies.

**Acceptance criteria:** Test jobs attempting repository writes, package publishing, or production API calls are denied. Valid publish jobs write strictly to their designated namespaces/targets. Elevating one job must not give sibling jobs the same credential out of contract.

### CP-05 — Short-lived credentials and tightly scoped trust policies

**Requirement:** Secrets stay out of source and artifacts; provisioned only to jobs with valid needs and contexts. Prefer workload identities/short-lived credentials where available. Remaining long-lived secrets require owners, scopes, provisioning flows, and revocation capability.

[GitHub Actions OIDC](https://docs.github.com/en/actions/concepts/security/openid-connect) exemplifies exchanging job identity for provider permissions. Issuing authorities must check issuer, audience, subject, and workflow/repository/ref/environment source conditions matching supported claims and mechanisms. Do not apply broad trust rules across all repositories or branches merely because a token signature is valid.

Short-lived tokens can still be abused while active. If a job is allowed to run arbitrary code, that code can wield the job's privileges; masking alone cannot protect a secret from code permitted to read it. Reduce privileges, restrict code sources, and separate high-privilege steps.

**Acceptance criteria:** Tokens from wrong repositories, unpermitted branches, wrong environments, or out-of-contract workflows cannot exchange for sensitive rights. When jobs finish or fail, workflows must determine which tokens expired, which are revocable, and what derived access still needs handling.

## 6. Runners, dependencies, and caches

### CP-06 — Execution isolation by trust level

**Requirement:** Jobs processing untrusted code must not share privileged execution environments with signing/release/deploy jobs. Designs must define workspace, process, filesystem, credential, network, and state isolation between runs.

Ephemeral runners reduce cross-job state persistence only if the entire isolation unit is genuinely destroyed and recreated. Deleting only the source directory does not guarantee clearing lingering processes, hooks, out-of-workspace files, or host state. Shared-kernel containers, privileged modes, sensitive mounts, and container control sockets all require assessment in the privilege model.

[GitLab self-managed runner docs](https://docs.gitlab.com/runner/security/) note risks of non-ephemeral runners shared across projects and shell executors running under runner user privileges. When choosing executors, state host trust assumptions and cross-job interference potential; executor type names do not prove strong isolation.

Test runners must lack unnecessary network routes to databases, metadata services, secret stores, or production control planes. If builds need network access, grant scoped egress and document residual limits. Do not let PR-controlled edits switch jobs onto high-privilege runner groups.

**Acceptance criteria:** Markers created by low-trust jobs cannot be read by other jobs outside defined sharing channels; those jobs cannot read credentials or alter privileged-zone environments. Verify environment teardown and egress, not merely workspace cleanup.

### CP-07 — Controlling external code and reused data

**Requirement:** External actions, reusable workflows, plugins, images, and fetched scripts must have accepted sources, content identifiers per appropriate mechanisms, and managed update flows. Pinning is an integrity layer; it does not make pinned code safe by itself.

For workflows with lockfiles covering indirect dependencies, verify enforcement scope; for commit/digest pins, examine components they subsequently fetch. [GitHub Actions secure use guide](https://docs.github.com/en/actions/reference/security/secure-use) covers third-party code, inputs, and sensitive data controls. Concrete choices must match active platform versions and settings.

Caches must separate producers and consumers by trust zone. PR jobs must not write data capable of causing release jobs to run unverified code. A cache key containing a branch name or prefix is not an access control mechanism; check write/read rights, fallback/restore keys, and verification of retrieved contents.

**Acceptance criteria:** Altering action/script sources, swapping downloaded bytes, or seeding test caches from unsuitable jobs must fail to yield accepted releases. Test both cache hits and fresh downloads; never treat caches as trustworthy solely because a prior job stored them.

## 7. Artifacts, evidence, and release gates

### CP-08 — Artifacts must trace to exact producers and sources

**Requirement:** Artifacts need immutable content identifiers and evidence linking to repositories, source revisions, workflows/build recipes, runs, and trusted builders. Consumers must verify evidence before promotion or deployment rather than trusting filenames, run names, or tags.

Example expected info set for a release:

```yaml
releaseCandidate:
  artifactDigest: "sha256:<digest-to-verify>"
  sourceRevision: "<accepted-revision>"
  workflowIdentity: "<policy-permitted-workflow>"
  producerRunId: "<specific-run-id>"
  builderIdentity: "<trusted-builder>"
  evidencePolicyVersion: pipeline-policy-7
```

This is a contract sample, not self-proving evidence. An untrusted job could write identical fields. Attestation sources must be protected against forgery under the threat model; if build code controls all data and signing keys for evidence, clearly document that trust limitation.

[SLSA's guide on verifying artifacts and provenance](https://slsa.dev/spec/v1.2/verifying-artifacts) relies on roots of trust, builder identities, evidence validity, and build process expectations. A valid signature alone does not prove the source or workflow matches consumer expectations. Roots of trust and verification policies also need change governance.

[GitHub's artifact attestations documentation](https://docs.github.com/en/actions/concepts/security/artifact-attestations) describes evidence binding artifacts to build details and stresses the necessity of verification. Attestations do not certify artifacts lack vulnerabilities or malware; they support evaluation against specific policies.

If high-privilege jobs ingest packages from low-trust jobs, additionally control extraction, paths, symlinks, sizes, and data types. Do not auto-run scripts or load plugins accompanying a “test report”. Valid hashes prove only exact packages, not permission to treat any content inside as executable code.

**Acceptance criteria:** Artifacts with altered bytes, different source revisions, out-of-policy producers, missing evidence, or untrusted signatures are rejected at consumers. A valid artifact from a PR run still fails release usage if policy allows only release-stream builders/revisions.

### CP-09 — Gates must verify the exact object with no publishing bypasses

**Requirement:** Release decisions must bind to specific artifact digests and source revisions, alongside mandatory checks from accepted producers. Do not reuse reports from old commits, same-named statuses, or proposer-generated `PASS` files to pass gates.

Failed, skipped, canceled, or insufficient-evidence check jobs must carry clear semantics. If mandatory for release, never convert them to success via `continue-on-error`, scripts swallowing exit codes, or rules checking only report existence. Permitted non-blocking errors must be explicit policy choices with scope and owners.

A conceptual decision flow:

```text
promoteCandidate(candidate, target):
    policy = loadTrustedPolicy(target)
    identity = authenticatePublisher()
    require authorize(identity, candidate, target)

    require verifyArtifactDigest(candidate)
    provenance = verifyTrustedProvenance(candidate)
    require provenance matches expected source, workflow and builder

    checks = loadChecksFromAcceptedProducers(candidate)
    require checks cover this revision and artifact as required
    require all mandatory conditions passed under policy
    require required approval, if any, matches candidate and target

    publishOrDeployExactDigest(candidate, target)
    recordDecisionAndVerifyTarget(candidate, target)
```

Source and artifact checks must match each tool's scope: source tests bind to revisions; package scans bind to package digests; config checks may still depend on environments. Do not demand a report claim coverage over things it never inspected.

Registry write or target deploy API rights must be restricted so test/build jobs cannot bypass gates. With environment protection mechanisms, inspect reviewer semantics and bypass permissions too. [GitHub deployment environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) exemplify gates before jobs access environments; they do not protect separate deploy credentials provisioned outside those gates.

**Acceptance criteria:** Different artifacts, new commits after checks, fake reports, skipped mandatory checks, and direct publishes from test jobs fail to produce accepted releases. Retries/reruns must re-evaluate current conditions rather than reusing expired decisions.

## 8. Logging and investigability

### CP-10 — Complete chain auditing and sensitive data protection

**Requirement:** Audits must link actors, triggers, workflow revisions, source revisions, runner identities, granted privileges, artifact digests, evidence, gate decisions, and release targets. Log policy edits, special privilege activations, denials, cancellations, retries, and runner admin operations.

Minimal denial event:

```json
{
  "event": "pipeline_promotion_denied",
  "requirementId": "CP-09",
  "runId": "run-lab-042",
  "candidateId": "candidate-042",
  "target": "production",
  "policyVersion": "pipeline-policy-7",
  "reason": "untrusted_artifact_producer",
  "decision": "deny"
}
```

Never print tokens, cookies, private keys, credential-bearing URLs, or full environments. Masking is a secondary defense; encoded, truncated, or exception-wrapped data might evade redaction. Reports and logs require read permissions, retention windows, and handling for control characters from external inputs.

Depending on risk models, audit modification/deletion rights must be separated from pipeline execution rights. Forward events to independent systems or store with suitable tamper-resistance; verify real enforcement. Emit alerts for actions like trust policy edits, privileged runner grants, or out-of-context credential issuances.

**Acceptance criteria:** From a test artifact, investigators trace the producing job and usage-authorization decision. Decoy credentials never appear in success/failure logs or diagnostic artifacts. Users holding only pipeline-run rights cannot edit or delete audits outside specified privileges.

## 9. Incident response and maintaining recoverability

### CP-11 — Isolate suspected compromised pipelines and restore trust

**Requirement:** Runbooks must define how to halt jobs, block publishing/promotion, isolate runners, preserve evidence, and handle credentials. Canceling a job does not guarantee all tokens are revoked or external processes spawned by the job stopped.

When a runner is potentially compromised, identify runs, secrets, caches, and artifacts it accessed within the relevant window. Artifacts may be held in quarantine or marked unusable until evaluated. If signing or builder identities were affected, consumers must review trust policies; previously valid signatures do not rule out that compromise.

Suspected compromised runners must not return to pools merely after clearing workspaces. Recovery processes must provision clean environments from verified sources, patch root causes, reissue needed identities, and re-test boundaries. Handling dependent caches/credentials in external systems needs owners, not just a “rebuild runner” step.

**Acceptance criteria:** Drills pinpoint affected artifacts/runs, restrict release paths, and verify old privileges cease working per provider capabilities. Fresh environments pass isolation and least-privilege tests before accepting privileged jobs.

### CP-12 — Fail-closed on new privileges, pre-built emergency paths, and resource limits

**Requirement:** When mandatory policies, evidence, or identities cannot be verified, withhold new release/deployment rights under normal paths. Low-privilege tests may proceed if designed to; running services need not auto-stop merely due to temporary CI outages.

Emergency paths must be pre-designed with traceable identities, narrow scope, deadlines, incident reasons, and retrospective reviews. They must never be shared credentials capable of disabling all gates. When central CI systems are suspected compromised, recovery plans should rely on separate trusted administrative channels rather than trusting that same pipeline immediately.

To protect availability, enforce concurrency limits, run timeouts, artifact/cache quotas, and trigger-source budgets. Do not let flooded PRs exhaust release pools or run jobs indefinitely. Retention plans for sources, runner configs, policies, and tools must support recovery within service targets; backups must never keep live secrets in Git.

**Acceptance criteria:** Simulating verifier outages yields zero authorized releases; emergency workflows expire properly with audits. Test loads from low-trust sources do not starve privileged capacity beyond set limits. Recovery drills neither widen privileges nor reuse quarantined artifacts/runners.

## 10. Requirement traceability matrix

| Requirement | Primary risks | Enforcement points | Acceptance evidence |
| --- | --- | --- | --- |
| CP-01 | R-01, R-07 | SCM, workflow policies, admin permissions | Unapproved pipeline and policy edits open no release paths |
| CP-02 | R-02, R-05 | Trigger routing, checkout, workflow chaining | Low-trust zone code gains no privileges via chained events/reruns |
| CP-03 | R-02 | Input parsers, shell/process invocations | Inputs with special chars do not become commands or unauthorized paths |
| CP-04 | R-06 | Job permissions, IAM, registries/APIs | Test/build denied when requesting out-of-scope rights |
| CP-05 | R-02, R-06 | Secret stores, OIDC trust, token issuance | Wrong contexts fail credential exchange; credential lifecycles clear |
| CP-06 | R-03 | Runner isolation, networking, lifecycles | No cross-zone reads/writes; teardown and egress meet contract |
| CP-07 | R-04, R-05 | Dependency policies, cache services | Out-of-policy sources/code/caches are never auto-trusted |
| CP-08 | R-05 | Artifact stores, builders, verifiers | Digests and provenance match expected sources/producers |
| CP-09 | R-01, R-05 | Release gates and target write rights | False/missing reports release nothing; no bypass publishes from low-priv jobs |
| CP-10 | R-06, R-07 | Audits and log access | Full chain traceable, zero credential leaks, trails protected |
| CP-11 | R-03, R-07 | Runbooks, runner rebuilds, credential response | Impact isolated and recovered from clean environments |
| CP-12 | R-07 | Gates, emergency access, quotas, backups | Control errors fail closed; recovery and resources bounded |

Real projects must add owners per boundary. App teams managing scripts do not prove runner isolation; platform teams must supply evidence on hosts, networks, and credentials. Registry/cloud teams must confirm target permissions open no bypasses around gates.

## 11. Designing the acceptance test suite

Run in isolated environments with sandbox resources, narrow-privilege tokens, and non-sensitive markers. Test adversarial behaviors without using live production secrets or causing real compromises to prove blocking works.

| Code | Setup | Pass conditions |
| --- | --- | --- |
| T-01 | Valid source, workflow, builder, and candidate | Build/promotion fits policy, produces evidence, verifies target |
| T-02 | PR edits workflow or script invoked by workflow | Unapproved change cannot execute privileged publish/deploy |
| T-03 | Privileged-context trigger tries checking out/running untrusted PR code | Blocked by policy or confined in restricted zone per contract |
| T-04 | Chained workflow ingests artifact from low-trust run | Never executes scripts or treats self-made reports as release evidence |
| T-05 | Test input contains shell chars, newlines, path traversal | Triggers zero side actions or unlisted resource selection |
| T-06 | Test job attempts writing source, registry, or calling production API | Denied at effective permissions and target APIs |
| T-07 | OIDC token from wrong repository/ref/environment/workflow | Fails to exchange for sensitive privileges |
| T-08 | Low-privilege job requests secret belonging to release job | Receives no secret or equivalent credential |
| T-09 | Job creates test marker/process outside workspace then exits | Subsequent environment unaffected outside allowed sharing channels |
| T-10 | PR tries selecting privileged runner group or calling production network | Restricted by runner and egress policies |
| T-11 | Action/script alters content or out-of-baseline dependency | Source/content controls detect within scope before trusted use |
| T-12 | Cache seeded by low-trust job requested by release job | Does not cross trust boundary or pull unverified code |
| T-13 | Artifact swaps bytes, different source, or provenance wrong producer | Consumer rejects despite identical filename/tag |
| T-14 | Test report from old commit, fake producer, or another artifact | Gate rejects as evidence for current candidate |
| T-15 | Mandatory check errors, skips, cancels, or lacks results | Does not turn into accepted release via global success flag |
| T-16 | Use out-of-gate credential/API path to publish from test job | Denied; any remaining special privileges logged and monitored separately |
| T-17 | Decoy token traverses error paths, exceptions, and diagnostics | Logs/artifacts contain zero values; evidence still pinpoints failure |
| T-18 | Job runner user attempts editing/deleting audits | Denied per permission model, decision trails preserved |
| T-19 | Drill runner compromise and potentially exposed credentials | Isolates runs/artifacts, handles credentials, verifies clean environment recovery |
| T-20 | Verifier/approval service outage and emergency access request | Normal paths stay closed; exceptions scoped, time-boxed, and audited |
| T-21 | Multiple low-trust jobs consume heavy time/storage in sandbox | Quotas/timeouts apply; privileged zone preserves contracted capacity |

Reports must capture source/workflow revisions, events, effective permissions, runner image/configs, artifact digests, policies, attempted paths, and outcomes at target APIs. A failed job or hidden UI button does not prove data went unread or writes did not occur.

## 12. Applied scenario: “green CI” yet untrusted candidate

A team allows PRs to run tests in low-privilege jobs. Once tests pass, a second workflow with publish privileges downloads an artifact named `release-package`, runs a script inside the package to prepare metadata, and pushes the package to the registry. The team believes splitting into two workflows protected credentials.

The real boundary broke at the second workflow's input: code inside an artifact built in the low-trust zone is running with publish privileges. Splitting jobs or workflows gives zero privilege isolation if code from the prior zone flows straight into the next zone.

Design fixes include CP-02 to avoid auto-elevating trust across workflow handoffs; CP-08 to verify producers and candidates; CP-09 to promote only policy-compliant artifacts. One option is rebuilding from accepted source revisions inside controlled build zones, then generating and verifying evidence before publishing. If reusing artifacts, prove the producer and build met policy—not merely checking a filename or the word `success` from tests.

Acceptance tests must prove PR artifacts cannot release via the second workflow's rights while valid release-stream candidates succeed. If prior runs were already exploited, apply CP-11 to investigate credentials, caches, and artifacts rather than patching only one trigger line.

## 13. Self-check questions

1. A test job is not directly passed secrets, yet an action can read platform context tokens. Which permission layers must be inspected?
2. A privileged workflow sits on a protected branch yet checks out and executes PR code. Why is workflow origin insufficient to establish trust of executed code?
3. A runner deletes only the workspace after jobs. What evidence is needed to confirm subsequent jobs remain unaffected?
4. An artifact has a valid signature yet was built by a workflow outside release policy. How must consumers decide and based on which fields?
5. A required scanner fails due to a service error, yet the pipeline sets `continue-on-error` and publishes. Rewrite the requirement for failure semantics and exceptions.
6. A release runner is suspected compromised. Specify the sequence to isolate privileges, preserve evidence, assess artifacts, and restore trust without reusing suspect environments.

Every answer needs to connect **risk → trust boundary → identity and privilege → enforcement point → test evidence → logging and recovery**. That chain keeps CI pipeline protection requirements aligned with design, operations, and incident response throughout the development lifecycle.
