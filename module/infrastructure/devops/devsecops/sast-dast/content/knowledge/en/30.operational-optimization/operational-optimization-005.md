# Managing Dependencies Between Build, Deployment, Data, and Scanning

A DevSecOps pipeline can show three green checkmarks: build succeeded, SAST reported no critical errors, and DAST returned "0 alerts." Yet the DAST result might come from **yesterday's app build**, an expired test account, or an unseeded database where every route returned 404. In that scenario, three green checkmarks prove nothing about whether the current commit was actually security-tested. The failure lies not entirely inside the scanner, but in **the dependencies linking build, deployment, data, and scan preconditions**.

In module **DEVSECOPS_SAST_DAST**, learners distinguish SAST from DAST, read and verify vulnerabilities, handle false positives, and integrate checks with **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson belongs to the **Operational Optimization** chapter and addresses a core question: **how do you orchestrate jobs so every security result binds to the exact source, exact running artifact, exact data/session, and exact authorized scope?**

Dependency management is not merely adding `needs` or `depends_on` to CI YAML. It is designing an **end-to-end chain of evidence** from source commit through build, deployment, test fixtures, authentication, scan status, findings, policy decision, and cleanup. Whenever any precondition fails, the pipeline must report **INCOMPLETE/NO-GO** instead of accidentally turning "untested" into "secure."

> **Safety boundary:** examples use repositories, runners, applications, and synthetic data in authorized labs/staging. Never run active DAST on production or environments holding real transactions/users without approval, never place secrets into report artifacts or PRs, and never expand targets outside the allowlist. Scripts and configs marked *illustrative/pseudocode* must be implemented and verified in actual CI before use.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Sketch the dependency graph across **source, dependency resolution, build, SAST, artifact, deployment, health, fixtures, authentication, DAST, verification, cleanup, and release gate**.
2. Distinguish **data dependencies, state dependencies, permission dependencies, and time dependencies**; know which parts can run in parallel and which must run sequentially.
3. Bind every scan to **commit SHA, artifact/image digest, target deployment, configuration, rulepack, test data version, and scanner version**.
4. Design **fail-closed preflights** preventing DAST from running on unready apps, wrong builds, wrong roles/tenants, or missing fixtures.
5. Distinguish **SAST scan validity** (parse/extraction/ruleset) from **DAST scan validity** (reachability, identity, fixtures, target coverage).
6. Orchestrate idempotent seed, snapshot, rollback, and cleanup of test data without impacting out-of-scope environments.
7. Handle race conditions, shared staging, timeouts, retries, cancellations, and infra errors without producing fake "0 findings" reports.
8. Design quality gates separating **execution status, analysis validity, findings, and policy decision**.
9. Integrate Semgrep, CodeQL, and ZAP metadata into CI/CD according to each tool's capabilities, preserving raw evidence and stop conditions.
10. Analyze latency, cost, and detection effectiveness to optimize pipelines **without stripping validity guarantees**.

## 2. A Typical Misalignment Scenario

### 2.1. Four Systems Reporting Green While Testing Different Objects

Consider repository `orders-api` and environment `orders-staging`:

| Step | What the Pipeline Reported | What Actually Happened |
| --- | --- | --- |
| Build | SUCCESS on commit B | Container image built from commit B |
| Semgrep | 0 findings on commit B | A critical folder was excluded by an unreviewed config |
| Deploy | SUCCESS | Gateway still routes 50% of traffic to commit A's image |
| ZAP | 0 alerts, HTTP 200 | Client followed redirects and received only login HTML; order fixture unseeded |

You cannot conclude "commit B has no vulnerabilities." Every step **reported process success while its security verification value was invalid**. Coverage, artifact identity, authentication, test data, and findings must live in the same dependency graph.

### 2.2. Every Green Checkmark Needs a Follow-Up Question

- **Green build:** exact source revision, lockfile, build environment, and artifact digest?
- **Green SAST:** did the scanner read all required files/rules, parse/extract completely, and produce a valid report?
- **Green deploy:** which artifact is actually serving behind the load balancer/gateway; has rollout converged?
- **Green health:** is only the process alive, or are backend dependencies, readiness, and databases ready?
- **Green seed:** does synthetic data match schema/tenant, is it committed, and is it visible via the app?
- **Green auth:** did requests actually run under the test subject/role/tenant or fall back to login?
- **Green DAST:** which exact routes/methods and oracles were tested, passive or active?
- **Green gate:** were all mandatory pieces of evidence valid, or did a script swallow errors via `continue-on-error`?

Operational optimization must answer **all eight questions**, not merely shrink total wall time.

## 3. Pipeline Dependency Graph

### 3.1. Separating Source Flow and Runtime Flow

```mermaid
flowchart TD
    A["Checkout commit + verified config"] --> B["Dependency resolution / build inputs"]
    B --> C["Compile/test + immutable artifact"]
    A --> S1["Semgrep scan + validity"]
    B --> S2["CodeQL analysis setup / build extraction"]
    C --> S2
    C --> P["Deploy isolated staging"]
    P --> H["Artifact identity + readiness/health"]
    H --> D["Seed synthetic fixtures + verify committed state"]
    D --> U["Create scoped test identities/session"]
    U --> V["Proxy reachability + auth/fixture canaries"]
    V --> Q{"Runtime preflight valid?"}
    Q -->|"No"| X["INCOMPLETE / NO-GO + diagnostics"]
    Q -->|"Yes"| Z["ZAP / approved DAST checks"]
    Z --> R["Report + coverage + postflight health"]
    R --> L["Cleanup / revoke credentials / evidence"]
    S1 --> G["Trusted security policy gate"]
    S2 --> G
    L --> G
    X --> G
    G --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

This diagram is a **logical model**. Stages may merge or split depending on stack: Semgrep usually runs on source without a deployed binary; CodeQL for compiled languages may require matching build/extraction; ZAP requires a **deployed, reachable application**, not source alone. CLI option names and build modes vary by version and must be verified on the pinned release.

### 3.2. "Dependency" Has Multiple Meanings

| Dependency Type | Example | Failure When Ignored |
| --- | --- | --- |
| **Data** | DAST requires fixture ORDER-A to exist | 404 gets mistaken for successful access denial |
| **Artifact** | Deploy must use the freshly built digest | Scanner tests an old image |
| **Control-flow** | Auth canary must PASS before protected endpoints | Scans only the login page |
| **Infrastructure** | DB/migrations/queues must be ready | 5xx/timeouts from infra, not vulnerabilities |
| **Identity/authorization** | Accurate roles A/B and tenants A/B | False conclusions on BOLA/IDOR |
| **Policy** | Active scan needs approval, scope, and stop limits | Out-of-scope probing, side effects |
| **Time** | Session still valid; rollout converged | Stale results, expired tokens |
| **Evidence** | Gate needs raw reports, run manifests, coverage | Empty reports interpreted as "0 bugs" |

Dependencies on **permissions** and **evidence** do not always show up as job ordering, yet remain mandatory. A job can run in the right order against the wrong target or without authorization.

### 3.3. What Can Run in Parallel?

After checking out the same source revision:

- **Semgrep SAST**, dependency/policy checks, and some unit tests can run in parallel if they don't share/overwrite workspaces.
- **Artifact build** and **Semgrep** can run in parallel, yet the release gate must receive both outcomes.
- **CodeQL extraction** may run inside the build job or require a corresponding build; do not split it out blindly if doing so drops files/modules needing extraction.
- **DAST cannot validly start** before deploy, identity checks, health, fixtures, and auth/scope validation.
- **Data and credential cleanup** depends on scan completion or cancellation, backed by a TTL/owner watchdog if runners die abruptly.
- Multiple DAST test groups can run in parallel **only when environments and fixtures are truly isolated**, within load and permission limits.

Never parallelize just to shave off a few minutes if two jobs collide on the same tenant, test data, or database snapshot. Performance must coexist with **determinism**.

## 4. Source, Dependency Locks, and Builds Must Stay Consistent

### 4.1. Pinning Inputs from the Commit

A build can depend on:

- source commit and submodule revisions;
- lockfiles, package registries, and dependency resolution;
- compiler/JDK/Node/toolchain versions;
- build flags and profiles;
- generated sources, annotation processing, environment configs;
- base images and OS packages;
- build secrets (never embedded into artifacts);
- build caches;
- pipeline definitions and rulesets.

A tag like `latest` or a branch name can drift. For release security evaluation, prefer **commit SHAs and immutable artifact digests**; if build settings vary on the same commit, record build environment/provenance so results remain reproducible.

### 4.2. Build Does Not Automatically Prove Deployment

Example:

```text
Source commit: C_2026_12_07
Build run: BUILD-104
Artifact digest: sha256:<measured-build-digest>
Deploy run: DEPLOY-104
Desired image: sha256:<measured-build-digest>
Observed pods/gateway: sha256:<measured-build-digest> on all relevant replicas
Target URL: https://orders.staging.example.test
```

Bracketed values are **placeholders**, not real digests. Only runtime observation verifies the target serves the intended artifact. `desired_image` in a deployment manifest is insufficient if pods are CrashLooping, traffic still routes to the prior build, or rollout is unfinished.

### 4.3. Checking Build Sources and Dependencies per Tool

In SAST, pinning the same commit ties findings to exact files/lines. For Java/Spring:

- Semgrep can scan source and framework patterns; coverage depends on rulesets, file inclusions, and parsers.
- CodeQL usually needs database creation and analysis with **compatible builds/extraction** for Java/Kotlin and dependencies; if extraction misses a module, report `ANALYSIS_INCOMPLETE`.
- Unit/integration tests can verify wrapper semantics, parameter binding, or access checks that rules haven't modeled completely.

**Never treat a successful CI build as proof the CodeQL database captured every module.** Inspect extraction logs, checked modules, and query pack outputs.

### 4.4. Artifact Provenance and Job Privileges

A manifest should record source commit, artifact digest, runner/toolchain, CI run ID, build config, approver/method, timestamps, and artifact storage location. Organizations needing supply-chain assurance can add signing/attestation per policy.

Never give signing keys or production secrets to jobs executing untrusted pull-request source. Separate **untrusted PR validation** from **trusted build/deploy/publisher** jobs with strict token scopes and secret boundaries. Artifact hashes only verify bytes against a trusted reference; a hash fetched from an untrusted source does not authenticate the publisher.

## 5. Deployment: "Job Succeeded" Differs from "Exact Build Serving"

### 5.1. Four Deployment States

| State | Example Signal | What Remains Unproven |
| --- | --- | --- |
| **Submitted** | CI accepted deploy command | Workload created |
| **Applied** | Cluster accepted manifest/config | Pods Ready |
| **Ready** | Health/readiness probes stable | Gateway routes to right image/tenant |
| **Verified target** | Image digest + host/gateway + canary + readiness all match | Business/security checks passed |

DAST only applies to the artifact serving at the **right URL and environment**. If a rolling update still runs two versions or gateways/caches haven't converged, requests hit mixed builds, making reports non-reproducible.

### 5.2. Verifying Rollout and Gateway

A preflight checklist:

1. Desired image digest matches the build run's output artifact.
2. Workloads/replicas report the matching actual digest; no unintended mixed versions.
3. Readiness probes pass with no crash loops.
4. Gateway/service discovery routes to the right deployment.
5. Build/version endpoint (if present) reflects the exact artifact; **never expose secrets in version endpoints**.
6. DB/queue/cache dependencies meet minimum readiness for fixtures.
7. Network path from the **ZAP runner location** to the target works.
8. No competing rollout is overwriting the same namespace during the scan.

Never infer the right image digest from **HTTP 200 on the homepage**. Behind a load balancer, inspect the entire replica set or route/identity metadata rather than a single lucky request.

### 5.3. Example Deployment Contract Record

```yaml
schema_version: "deployment-contract-demo-v1"
ci_run_id: "CI-104"
source_commit: "<full-sha>"
artifact_digest: "sha256:<actual-build-digest>"
environment_id: "orders-staging-ci-104"
target_base_url: "https://orders-ci-104.staging.example.test"
expected_replicas: 2
deployment_revision: "<orchestrator-revision>"
ready_replicas: 2
observed_image_digest: "sha256:<verified-runtime-digest>"
gateway_route_verified: true
verification_time_utc: "<recorded-time>"
```

This is an **illustrative record**, not default Kubernetes or ZAP output. Values must be measured from runtime. When replicas may serve different digests, mark **TARGET_IDENTITY_MISMATCH** and do not start DAST.

### 5.4. Readiness Is Not Authorization Readiness

A health GET returning 200 may mean only that the web server is up. DB migrations might still be pending, test users absent, or `ORDER-A` unseeded. Separate:

- **liveness:** process alive;
- **readiness:** able to serve traffic under deploy conditions;
- **dependency health:** auxiliary database/queue/services healthy;
- **test-fixture readiness:** test data committed and readable by the app;
- **security test readiness:** identity, role/tenant, scope, and expected responses verified.

Never "compensate" for an unmet precondition by raising scanner timeouts hoping later requests squeeze through.

## 6. Test Data: Seeding, Versioning, Isolation, and Cleanup

### 6.1. Why Data Is a Dependency

Injection, access-control, and input-validation tests typically require **valid requests** to clear authentication, schemas, routing, and workflow gates down to the point of observation. Without valid data/IDs/ownership links:

- the app returns 404 before reaching business logic;
- updates reject due to invalid state;
- APIs return 422 on broken schemas/references;
- negative authorization tests "pass" simply because the object doesn't exist;
- DAST sends many requests without ever reaching target sinks.

That is a **coverage gap**, never proof the app lacks vulnerabilities.

### 6.2. Per-Test Fixture Contract

Example object-access API test:

```yaml
fixture_contract:
  schema_version: "orders-fixture-v3"
  dataset_id: "ci-104-orders-a-b"
  owner_run_id: "CI-104"
  tenant_a:
    user: "alice-ci-104"
    role: "customer"
    owned_order: "ORDER-A-104"
    status: "READABLE"
  tenant_b:
    user: "bob-ci-104"
    role: "customer"
    owned_order: "ORDER-B-104"
  required_preconditions:
    - "Alice can read ORDER-A-104"
    - "Bob can authenticate in tenant B"
    - "ORDER-A-104 exists before Bob negative test"
  teardown_policy: "run-owned-data-only"
```

Names are synthetic. What matters is tracking **who owns the data, which run owns it, relationships among role/tenant/object, and permitted test states**.

### 6.3. Seeding Is More Than a Script Exiting Zero

A trustworthy seed job must:

1. Operate only on the **right test environment ID/namespace/DB**, rejecting production.
2. Use synthetic data and short-lived, least-privilege credentials.
3. Generate data matching the **schema version** of current migrations.
4. Scope IDs/namespaces per run to avoid colliding with other jobs' fixtures.
5. Wait for **transaction commit / replication visibility** before returning READY.
6. Verify through the **real application path** that positive fixtures exist.
7. Record dataset ID, owner run, created resources, and cleanup handles.
8. Retry without producing misleading duplicates or side effects.

A script exiting 0 after sending an insert does not guarantee the scanner can read it through the app, especially under replication lag or eventual consistency.

### 6.4. Idempotency: Same Run, Same Desired State

If CI retries seeding after a timeout, do not create two `ORDER-A` records with different IDs while tests read the wrong one. One strategy:

```text
seed(run_id, dataset_version)
  if target_environment != allowed_isolated_staging:
      abort
  if dataset_exists_for(run_id, dataset_version):
      verify_invariants_and_return_existing_dataset
  else:
      create_only_synthetic_run_scoped_data
      commit_transaction
      verify_readiness_via_application
      return dataset_reference
```

This is **pseudocode**, not a ready-made script. For partially failed fixture creation, implement **compensation/reconciliation** rather than checking one `exists` flag and assuming every row landed intact.

### 6.5. Never Share State-Changing Fixtures Across Concurrent Scans

Two DAST jobs targeting `ORDER-A` can:

- let one job mutate state so the other gets 409;
- let one job delete the record before the other tests read access;
- log out or invalidate tokens/sessions;
- trip rate limits from combined load;
- create false positives/false negatives from race conditions.

For active DAST, use **per-run namespaces/tenants/databases**, or serialize with locks and fixture resets between jobs. Locks only work when they cover **all shared resources**; locking a CI job while leaving DB/queue/email sandboxes shared still races.

### 6.6. Data Management Strategies

| Model | Pros | What Needs Control |
| --- | --- | --- |
| **Ephemeral env + dedicated DB** | Strong isolation, reproducible | Cost/capacity, TTL |
| **Shared staging with per-run tenants** | Reuses infrastructure | Isolation logic, quotas, rates, migrations |
| **Snapshot/restore test DB** | Fast reset to baseline | PII in snapshots? shared DB? concurrent restores? |
| **Contract-based fixture seed/reset** | Flexible, explicit | Idempotency, orphan records, replication |
| **Mock/fake dependencies** | Controls side effects | Limited fidelity to production |

Do not mock everything and claim full real-behavior verification. Yet never wire a real payment gateway into scans just to look "more production-like." Document **fidelity and limitations**.

### 6.7. Cleanup Is a Post-Check Dependency, Not an Afterthought

Cleanup should:

- delete/revoke **only data belonging to the run ID**, never running `delete-all` on shared DBs;
- revoke test tokens/identities when appropriate;
- verify app health and DB/queue/email sandbox states;
- capture diagnostics if cleanup fails;
- have an independent **TTL sweeper/watchdog** for killed runners, canceled CI, or network drops;
- never delete raw security evidence before it is safely archived per retention policy.

`always()/finally` steps in CI improve cleanup odds yet **cannot guarantee execution** when runners are forcibly killed. Systems must report **CLEANUP_FAILED/ORPHAN_RESOURCES** for owner resolution.

## 7. Preflight: Preconditions Permitted to Start Scanning

### 7.1. Layered Preflight Checks

| Layer | Illustrative Oracle | Failure Status |
| --- | --- | --- |
| Build/source | Commit + digest valid, artifact trusted | ARTIFACT_IDENTITY_INVALID |
| Deploy | Actual replicas/gateway serve right digest | TARGET_BUILD_MISMATCH |
| Health | Stable across N samples; downstreams ready | TARGET_UNHEALTHY |
| Data | Fixture version/owner/relations match | FIXTURE_INVALID |
| Auth | Test subject/role/tenant match | AUTH_FAILURE |
| Route | HTTP method, path, Content-Type, schema match | ROUTE_OR_SCHEMA_MISMATCH |
| Permission | Target/method/active profile in approved scope | SCOPE_NOT_APPROVED |
| Scanner | Ruleset/add-ons/config/report destination valid | SCANNER_SETUP_INVALID |
| Data handling | Secrets/raw artifacts access-restricted | EVIDENCE_POLICY_BLOCKER |

**All mandatory hard gates must pass** for the test type. Never use point-scoring to compensate for a wrong target build or out-of-scope action.

### 7.2. Positive Controls and Negative Controls

For the order API, before testing BOLA:

1. Alice, tenant A, logs in and reads `ORDER-A` successfully with expected JSON/ownership.
2. Bob, tenant B, logs in and his canary confirms subject/tenant B.
3. Bob reads `ORDER-A`, expected **not to receive Alice's data**.

If step 1 returns 404 because fixtures weren't seeded, step 3 returning 403 **proves nothing about authorization**. If step 2 fails and Bob is effectively anonymous, step 3 is likewise not a valid BOLA test.

### 7.3. HTTP 200 Is Not Enough

Clients may follow redirects automatically:

```text
GET /api/orders/ORDER-A  → 302 /login
GET /login               → 200 text/html
```

Checking only `status == 200` marks preflight PASS while the scanner never reached the protected endpoint. Verify **redirect chains, Content-Type, JSON schema, subject, role, tenant, and fixture**. Where `/api/me` does not exist, use an owner-confirmed equivalent canary.

### 7.4. Stop Before Causing Impact

Without valid target identity, scope/permission, synthetic fixtures, or auth canaries, **do not run active DAST**. You may still gather safe diagnostics or run independent steps, yet mark runtime security coverage **INCOMPLETE/NO-GO**.

A healthy baseline must also be checked **during and after** scanning because apps can degrade under load. On abnormal 429/5xx spikes, queue lag, DB pressure, or side effects, halt/transition per approved scan policy rather than bumping concurrency to "finish."

## 8. Orchestrating Semgrep and CodeQL SAST in the Build Chain

### 8.1. What Does Semgrep Depend On?

For most source-oriented rules, Semgrep can run right after checkout alongside pinned configs/rulesets. Critical preconditions:

- Exact **source commit**, including generated sources if in scope.
- Exact **ruleset/config version**, with reviewed path inclusions/exclusions.
- Parsers able to read target languages/files without silently skipping directories.
- Raw results and exit statuses preserved.
- Baselines/suppressions applied per policy with reason/owner/expiry.

**Illustrative** command on a runner with compatible Semgrep CLI:

```bash
semgrep scan \
  --config ./security/semgrep-rules \
  --json \
  --output semgrep-results.json \
  ./src
```

Rule and source paths must exist in the real repo; exact behavior varies by version, execution mode, private rules, authentication, and exit semantics. **An empty JSON report is valid only if the scanner actually loaded rules and analyzed all required files.** Never infer PASS when files were ignored or CI emitted a fallback `[]` after job failure.

### 8.2. CodeQL and Build/Extraction Correctness

CodeQL needs a **database/extraction suited to the language and project**; in multi-module Java/Spring repos, build tools, generated code, and dependencies govern which dataflows appear. A green build job does not prove the database captured all code.

Logical check sequence:

```text
Select verified source commit and language
  → Resolve required dependencies in controlled runner
  → Create/extract CodeQL database with compatible build mode
  → Validate expected modules/source roots were captured
  → Run pinned query suite/packs
  → Export raw SARIF/report, provenance and diagnostics
  → Review findings + execution/analysis validity
```

If the database misses a critical module, report **EXTRACTION_INCOMPLETE** rather than calling "0 findings" safe. For other CodeQL languages/build modes, read version-matching docs; never apply one Java build command blindly to every project.

### 8.3. SAST-Specific Dependency Table

| Check | Mandatory Dependencies | Needs Deploy? | When Missing |
| --- | --- | --- | --- |
| Semgrep source rules | Source, config/rules, parser/target files | Usually no | CONFIG/PARSE/COVERAGE_INCOMPLETE |
| Semgrep taint/path rules | Source, models/rules, sufficient code context | Usually no | Low-confidence or missing findings |
| CodeQL Java analysis | Source, extraction DB, build context, query packs | No runtime deploy | DATABASE/EXTRACTION_INCOMPLETE |
| Unit security tests | Build/runtime dependencies, code fixtures | Not necessarily | TEST_FAILED/NOT_RUN |
| SAST policy gate | Raw reports, statuses, scope, suppressions | No | EVIDENCE_INCOMPLETE |

SAST can finish before deployment, yet must bind to the **exact same source commit** as the artifact DAST tests. If SAST ran on PR commit C1 while deploy ran on a different merge commit C2, never combine both as evidence for one release without verifying equivalence.

### 8.4. When Rulesets Shift Between Jobs

Two parallel pipelines can pull different rulesets if referencing mutable tags. Therefore:

1. Pin Semgrep rules, CodeQL query packs, and engine versions per policy.
2. Record actual digests/versions in the manifest.
3. Avoid unversioned rule/config edits between jobs.
4. Maintain a regression corpus for critical rules/models.
5. When rulepacks change, separate **detector drift** from source-code changes.

A vanishing finding might stem from a non-matching rule or excluded file, not a fix. SAST results carry **scope and version** just like any other evidence.

### 8.5. Should SAST Failure Block Deployment?

If organizational policy forbids **deploying to staging for active DAST when confirmed critical SAST flaws exist**, enforce a pre-deploy gate. Other organizations still permit deploying to an **isolated environment** to gather triage evidence while blocking **production release**. State the distinction clearly:

- **Deploy into isolated lab for verification** may be allowed per policy.
- **Promote artifact to production** depends on the final security gate.
- **Scanner failure / incomplete analysis** must never pass just to preserve speed.

Do not force one model on all teams. Job scope and release authority are separate decisions.

## 9. Orchestrating OWASP ZAP DAST After Deployment

### 9.1. Preconditions Cannot Be Replaced with Sleep Timers

ZAP or other HTTP DAST requires:

- Base URL pointing to the verified **artifact/deployment**.
- Test account/session with valid rights; auth canary PASS.
- Host, route, method, action, and test window inside **approved scope**.
- Synthetic fixtures present and meeting business preconditions.
- Functional, permitted network path from scanner runner to app.
- Health baseline, rate/concurrency/time/stop policy.
- Passive/active profile matching permissions and app capacity.
- Protected storage for raw HTTP/reports.

`sleep 60` after deploy proves none of these. Replace it with **bounded polling + oracles**: wait within a time budget, verify real state, fail with explicit reason codes, and abort scanning if unmet.

### 9.2. Separating Passive and Active

**Passive observation** inspects captured traffic (though generating traffic via browsers/replays still hits the app). **Active scan** sends test payloads per profile; it can mutate state and raise load. Importing OpenAPI into ZAP also does not guarantee the live app accepts every operation: missing auth, fixtures, or workflows leave scanners stuck on 4xxs.

Pipelines can define two lanes:

| Lane | Scope | Dependencies |
| --- | --- | --- |
| **DAST passive + approved journey** | Observes synthetic traffic, headers, cookies, responses | Valid build/deploy/fixture/auth/network path |
| **Bounded active DAST** | Authorized active checks with stop controls | All above + explicit permission, fixture rollback, rate/health monitoring |

Never auto-promote passive to active simply because the pipeline has spare time or beefier runners.

### 9.3. Illustrative Automation Framework Command

Some ZAP versions provide the **Automation Framework** to execute plans:

```bash
# Illustrative only when a reviewed valid plan and compatible ZAP exist.
# No 'approved-dast-plan.yaml' file is supplied by this lesson.
zap.sh -cmd -autorun /zap/wrk/approved-dast-plan.yaml
```

Paths, launchers, job schemas, add-ons, and exit/report behavior vary by version/image. **Scan plans must be verified against the pinned ZAP version**; this is not advice to run active scans by default. Plans should declare context, target, auth method, scan type, rate/timeouts, allowed hosts, report outputs, and stop conditions as supported.

### 9.4. DAST Quality and the "Green Login Page" Trap

Verification needs at least:

```text
GET /api/me
Expected: 200 application/json
Expected subject: alice-ci-104
Expected role: customer
Expected tenant: A

GET /api/orders/ORDER-A-104
Expected: 200 application/json + owned fixture

GET /api/orders/ORDER-A-104 as bob-ci-104
Expected: deny and no tenant-A data
```

This is an **example contract**, not mandatory endpoints for every app. If `/api/me` doesn't exist, pick an equivalent canary. If a request gets redirected 302→200 HTML login, never call that route tested. If the fixture doesn't exist, never mark a negative test passing on 404.

### 9.5. Measuring Coverage at the Right Granularity

One planned target unit:

```text
(scheme, host, port, method, normalized route, API version,
 role, tenant, fixture/workflow state, security check)
```

Suppose 16 planned targets exist, with 11 clearing preconditions and getting checked:

```text
Valid targets: 11/16
Missing due to auth: 2
Missing due to fixture: 2
Not authorized for active check: 1
Burp/ZAP HTTP messages: 1,200
```

**Never interpret "11/16 = 68.75% secure"** or swap the planned-target denominator for 1,200 requests. An untested high-impact route must be flagged regardless of total HTTP request volume.

### 9.6. Postflight Is Also a Run Validity Condition

After DAST:

1. Check health/readiness, latency/error rates, queue lag, database state.
2. Verify test fixtures stayed intact without unintended side effects.
3. Confirm scans halted and no background tasks continue emitting requests.
4. Verify session/logout/cleanup/credential rotation.
5. Store raw reports, scan execution statuses, and auth/coverage diagnostics.
6. Only then feed results into the final policy gate.

If the target degraded mid-scan, early results may still help investigation, yet the overall run must not be marked **FULL_VALID**. Record **PARTIAL/ABORTED** and the valid time window.

## 10. Designing Contracts Between Jobs

### 10.1. Why Exit Codes Alone Fall Short

A job can exit 0 because its command succeeded while handing bogus outputs downstream:

- build produced the right artifact yet deploy pulled an old tag;
- seed script succeeded yet didn't commit its transaction;
- health endpoint returned 200 from gateway cache;
- auth test got 200 HTML login;
- scanner produced empty JSON because no rules loaded;
- report parser crashed yet the script defaulted to an empty list.

Every job therefore needs an **input/output contract** and an independent validator inspecting actual contents.

### 10.2. Example Job Contracts

| Job | Inputs | Mandatory Outputs | Gate Before Next Job |
| --- | --- | --- | --- |
| Source checkout | Trusted commit/ref | Full SHA, revision manifest | Source immutable for run |
| Build | SHA, lockfiles, toolchain | Artifact ref/digest, test/log status | Artifact exists, valid provenance |
| Semgrep | SHA, ruleset, scope | Raw JSON, status, file/rule coverage | Scanner and report valid |
| CodeQL | SHA, build/extraction, queries | DB/extraction metrics, SARIF, status | Expected modules/queries |
| Deploy | Artifact digest, environment | Deployment/run ID, observed digest | Target identity/rollout valid |
| Seed | Environment, data schema, run ID | Dataset ref, commit/readiness status | Positive fixture oracle |
| Auth setup | Test identities, fixtures | Session refs, canary evidence | Role/tenant verified |
| ZAP | Target, auth, scope, profile | Raw report, execution, coverage, health | Analysis validity + permission |
| Cleanup | Dataset/env/session refs | Cleanup status, resource reconciliation | Orphans resolved or flagged |
| Release gate | All results + approvals | PASS/WARN/BLOCK/INCOMPLETE | No required result omitted |

Field and job names are an **organization-defined model**, not a universal protocol automatically enforced by every CI/CD platform or scanner.

### 10.3. Unified Pipeline Manifest

```json
{
  "schema_version": "security-run-contract-v1",
  "run_id": "CI-104",
  "repository": "orders-api",
  "source_commit": "<actual-full-commit>",
  "build": {
    "job_status": "COMPLETED",
    "artifact_digest": "sha256:<actual-digest>",
    "toolchain_ref": "<captured-toolchain>"
  },
  "deployment": {
    "environment_id": "orders-ci-104",
    "expected_digest": "sha256:<actual-digest>",
    "observed_digest": "sha256:<actual-digest>",
    "readiness": "VERIFIED"
  },
  "test_data": {
    "dataset_ref": "ci-104-orders-a-b",
    "schema_version": "orders-fixture-v3",
    "readiness": "VERIFIED"
  },
  "sast": {
    "semgrep": {"status": "COMPLETED", "validity": "VALID", "raw_ref": "<restricted>"},
    "codeql": {"status": "COMPLETED", "validity": "VALID", "raw_ref": "<restricted>"}
  },
  "dast": {
    "tool": "ZAP",
    "status": "COMPLETED",
    "target_validity": "VALID",
    "authentication_validity": "VALID",
    "coverage_ref": "<restricted>",
    "raw_ref": "<restricted>"
  },
  "cleanup": {"status": "VERIFIED"},
  "policy": {"decision": "PENDING_EVALUATION"}
}
```

This is an **illustrative template**. Never set every field to VALID just to satisfy the schema. When a field was not measured, use **UNKNOWN/NOT_CAPTURED** and state why; an honest report about missing data beats an unfounded PASS.

### 10.4. Cross-Job Invariant Checks

Beyond single-field checks, the validator should verify:

```text
SAST.source_commit == Build.source_commit
Build.artifact_digest == Deploy.expected_digest
Deploy.observed_digest == Build.artifact_digest
Seed.environment_id == Deploy.environment_id
DAST.target_environment == Deploy.environment_id
DAST.run_id == Fixture.owner_run_id
Auth.role/tenant == PlannedTarget.role/tenant
DAST.coverage_targets are a subset of approved test scope
Every required raw_report_ref is available to trusted gate
```

These are pseudo-invariants. Identical ID strings could be forged by an untrusted job; check data sources, permissions, and **trust boundaries** for every field. Never let a PR declare `approved=true` in YAML to bypass gates.

## 11. Designing the CI/CD DAG and Decision Convergence Point

### 11.1. From Logical Graph to Jobs

A **Directed Acyclic Graph (DAG)** for CI/CD specifies precisely which jobs wait on which:

```text
checkout
  ├── semgrep
  ├── build_and_unit_tests
  │     ├── codeql_extract_and_analyze
  │     └── deploy_ephemeral_staging
  │             └── verify_deployment
  │                   └── seed_and_verify_fixtures
  │                         └── auth_and_scope_preflight
  │                               └── dast
  │                                     └── postflight
  │                                           └── cleanup
  └──────────────────────────────────────────────┐
semgrep ─────────────────────────────────────────┤
codeql_extract_and_analyze ──────────────────────┤
cleanup + dast + preflight outcomes ─────────────┴──> final_gate
```

This graph is general logic: if CodeQL needs to instrument the build, configure extraction appropriately rather than trying to reuse outputs from a build run prior to CodeQL setup. Some pipelines run CodeQL inside the build job; others use different supported build modes. The **convergence point** at `final_gate` receives all mandatory outcomes plus signals for skipped/timed-out jobs.

### 11.2. Explicit-State Pipeline Pseudocode

```yaml
# ILLUSTRATIVE CONFIG – not executable syntax for any specific CI engine.
pipeline:
  source:
    checkout: "trusted source revision"
    capture_provenance: true

  jobs:
    semgrep:
      needs: [source]
      output: [semgrep_raw, scan_status, file_rule_coverage]

    build:
      needs: [source]
      output: [immutable_artifact_digest, build_status]

    codeql:
      needs: [source, build]
      notes: "Use compatible extraction/build integration"
      output: [codeql_sarif, extraction_coverage, scan_status]

    deploy:
      needs: [build]
      environment: "isolated-staging-per-run"
      output: [deploy_id, target_url, observed_artifact_digest]

    verify_deploy:
      needs: [deploy]
      requires: [matching_digest, ready_replicas, stable_health]

    seed:
      needs: [verify_deploy]
      requires: [isolated_dataset, schema_compatible, read_after_commit]
      output: [dataset_ref, dataset_version, teardown_handle]

    dast_preflight:
      needs: [seed]
      requires: [scope_approval, auth_canary, positive_fixture, allowed_profile]

    dast:
      needs: [dast_preflight]
      only_if: "all mandatory runtime preflight checks are valid"
      output: [raw_report, execution_status, coverage, health]

    cleanup:
      needs_outcomes_from: [deploy, seed, dast]
      run_on_failure_or_cancel_when_possible: true
      output: [cleanup_status, orphan_resources]

    final_gate:
      needs_outcomes_from: [semgrep, codeql, build, dast, cleanup]
      evaluate_skipped_and_failed_jobs: true
      output: [security_decision, reasons]
```

Keywords like `needs_outcomes_from` and `run_on_failure_or_cancel_when_possible` are **conceptual**, not universal across all systems. On GitHub Actions, GitLab CI, Jenkins, Azure Pipelines, or others, translate to native syntax and **test failure paths**; never copy this YAML assuming a job is configured.

### 11.3. Working with CI `needs` and Job Conditions

On DAG-capable platforms, distinguish:

- **Wait for completion:** downstream job waits on upstream and inspects status/outputs.
- **Run only on upstream success:** right for DAST after valid preflight.
- **Run diagnostic/cleanup collection even on prior failure:** requires `always/finally` conditions per platform.
- **Run final gate regardless of mandatory job failures:** to emit accurate reason codes rather than letting the gate become `SKIPPED` and looking green.

Never equate "final gate job ran" with "final gate PASS." The job must inspect every dependency's state and fail closed if mandatory results are missing.

### 11.4. Cyclic Dependency Trap Between Cleanup and Gate

A common design bug:

```text
gate waits for cleanup
cleanup waits for gate
```

This creates a **dependency cycle** unexecutable as a DAG. Proper design: cleanup triggers after runtime steps or failure, and `final_gate` waits on **cleanup outcome** if policy requires; never make cleanup wait on the release gate. For long-lived resources, TTL sweepers must not depend on `final_gate` succeeding.

### 11.5. Why Use Per-Run Ephemeral Environments?

A dedicated environment per run:

- prevents PR A's deploy from overwriting PR B's build during parallel runs;
- prevents fixture collisions;
- scopes data, tokens, and test identities;
- binds digests cleanly and tears down the entire namespace via TTL;
- enforces explicit network/scope boundaries.

Provisioning cost can be noticeable, so **locked/leased pools with complete resets** can also work if isolation risks are evaluated. Never adopt "ephemeral" as a buzzword while neglecting secrets and cleanup.

### 11.6. Correlating SAST and DAST Results on the Same Object

A release report may combine parallel results provided:

```text
Semgrep source revision = C
CodeQL source revision  = C
Build source revision   = C
Build artifact digest   = D
Deployment observed     = D
ZAP target build        = D
Fixture dataset         = F, run-owned
Security policy version = P
```

If any link lacks identity proof, record **mismatch/unknown**. Never silently pair findings from an old commit with HTTP responses from a new image as complete corroborating evidence.

## 12. Retries, Timeouts, Failures, and Cancellations

### 12.1. Separating Transient Failures from Precondition Failures

| Failure | Auto-Retryable? | Conditions Required |
| --- | --- | --- |
| Registry/network timeout pulling artifact | Yes, bounded retries | Verify hash/source; never switch artifact silently |
| Deploy waiting for readiness | Poll with deadline | Verify exact digest and rollout state |
| Transient seed transaction conflict | Yes if idempotent/reconciled | Run-scoped IDs, no duplicates |
| Auth session expired | Never blindly retry payloads | Refresh/re-auth in scope, re-run canary |
| Target build mismatch | No | Deploy exact artifact first |
| Rulepack/config parse error | No | Fix config; report INCOMPLETE |
| 429/WAF or degraded app | Never ramp up retries | Stop/throttle and investigate load |
| Unclear active DAST side effect | No auto-retry | Human review and fixture reset |
| Missing/invalid raw report | Never fake an empty report | Recover evidence or INCOMPLETE |

**Safe retries** require **idempotency and side-effect awareness**. A truly read-only GET may be retryable, while a POST creating orders/payments or a GET with side effects cannot be retried arbitrarily.

### 12.2. Exponential Backoff and Deadlines

For low-impact readiness probes:

```text
attempts: 1..N
delay_i = min(initial_delay * 2^(i-1), max_delay) + jitter
total_elapsed_time <= preflight_deadline
on valid readiness + correct digest: PASS
on deadline or mismatch: NO-GO
```

**Jitter** prevents concurrent jobs from thundering-herding a service. Yet a finite deadline is mandatory; never poll indefinitely in CI. On build mismatch, stop polling if no rollout is actively progressing.

### 12.3. Bounded HTTP Health Check Bash Example

The snippet below illustrates **only a lab HTTP health check**, verifying neither digest, role, nor fixtures. Assume the env var holds an **allowlisted** health endpoint URL:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${HEALTH_URL:?HEALTH_URL is required}"

max_attempts=8
sleep_seconds=2
ready=0

for ((attempt=1; attempt<=max_attempts; attempt++)); do
  if curl --fail --silent --show-error \
       --max-time 5 --output /dev/null "$HEALTH_URL"; then
    ready=1
    break
  fi
  sleep "$sleep_seconds"
done

if ((ready == 0)); then
  echo "PREFLIGHT_INCOMPLETE: health check did not pass" >&2
  exit 1
fi
echo "HEALTH_HTTP_CHECK_OK (not a full DAST preflight)"
```

**Technical note:** `: "..."` only checks that the variable is set and non-empty; real workflows must **validate URL allowlist membership with a trusted URL parser**, never trusting PR inputs. `curl --fail` here checks only one HTTP status layer—**it does not verify JSON schema, matching digest, auth, or business health**. If a health endpoint returns proxy HTML 200, this check falsely passes. Earlier sections detail the mandatory extra gates.

### 12.4. Timeouts Do Not Equal "No Vulnerabilities"

A scan timing out after checking 4/20 targets may leave:

- a real finding detected in those four targets;
- 16 targets untested;
- cleanup unfinished;
- lingering child processes still sending traffic;
- an unflushed report.

Mark **TIMEOUT/PARTIAL**; preserve captured raw data per policy rather than emitting an empty list. The release gate blocks or waives by risk and policy, never marking PASS.

### 12.5. Cancellations and Termination Signals

When a PR is superseded or a user cancels a job:

1. Halt new active requests if possible.
2. Release leases/locks and revoke test credentials.
3. Attempt cleanup of run-owned fixtures.
4. Record **CANCELLED** in the manifest, or rely on control-plane events if the runner couldn't write.
5. Let TTL sweepers reclaim orphan resources.
6. Never use results from a canceled run to certify a new commit.

Never assume `trap`/`finally` always executes when processes are killed or nodes vanish. Build **out-of-band reconciliation** for hard failures.

### 12.6. Never Blindly Retry an Active Scanner

If an active ZAP job halts mid-run, **never restart it immediately against unreset fixtures**. Prior payloads may have mutated state, filled queues, or stressed the target; immediate retries compound damage. Check target health/state, clean or rebuild fixtures, re-verify scan windows, and then decide on an authorized rerun.

## 13. Managing Shared Environments and Contention Control

### 13.1. Shared Staging Easily Corrupts Attribution

Suppose two PRs overlap:

```text
Time     PR-A                                 PR-B
10:00    deploy image A to shared staging
10:01                                         deploy image B
10:02    seed ORDER-A
10:03                                         seed ORDER-B
10:04    DAST starts against "shared staging"
10:05                                         change DB schema
10:06    DAST GET ORDER-A → 500 / inconsistent response
```

Without deploy/fixture isolation, PR-A's ZAP ends up scanning image B mid-schema-change. Beyond latency, this breaks **attribution** of findings and breeds false negatives/positives. The question "is commit A safe?" becomes unanswerable.

### 13.2. Resources Needing Scope Separation

| Resource | Collision Risk | Control Mechanism |
| --- | --- | --- |
| Kubernetes namespace/deployment | Competing PR swaps image/gateway | Ephemeral namespace or deployment lease |
| Database/schema | Migrations, seed/cleanup | Dedicated DB / tenant partition, run IDs |
| Queue/topic | Messages emitted by active tests | Sandbox queue/prefix/TTL |
| Cache | Jobs overwrite keys | Namespaced keys and cleanup |
| Identity provider test users | Logouts / token rotations | Per-run identities or isolated sessions |
| Email/SMS/webhook sandbox | Outbound notifications | Fake endpoints/sinks, block real egress |
| Rate limits/WAF | Concurrent scans stack load | Global quotas, scheduling, stop metrics |
| CI artifact bucket | Reports overwrite each other | Run+tool prefixes, restricted ACLs |
| Build cache | Cross-branch poisoning/leaks | Cache policy and trust separation |

Locking solely on a CI job name does not isolate **every** downstream resource. Inventory all shared state and assign ownership/cleanup per resource type.

### 13.3. Using Resource Locks/Leases

If only one staging environment exists and cannot be cloned:

1. Each scan must hold an **exclusive lease** covering deployment + DB/fixtures (and relevant shared dependencies).
2. Leases bind to a run ID with an expiry, heartbeated while the worker lives.
3. Upon losing a lease, the job **halts scanning** instead of continuing traffic.
4. Before handing off to the next run, verify cleanup and environment reset.
5. Run a watchdog to reclaim expired leases / orphan processes.
6. Never lock the whole organization indefinitely on a hung job; enforce time bounds and escalation.

For TTL-based locks, guard specifically against **a live job whose lease expired**: a second run could grab the lock and write the same DB. Scan jobs should recheck lease validity periodically and use fencing tokens where architecture supports.

### 13.4. Rollback/Reset Sequence on Failed Tests

Do not always wipe the image instantaneously when DAST fails. You may need to keep the environment long enough to grab diagnostics (logs, metrics, finding evidence) **within an approved window**, then clean up.

A typical sequence:

```text
Stop new active traffic
  → Capture bounded diagnostic evidence
  → Preserve raw findings/manifest in restricted store
  → Revoke temporary identities/tokens
  → Reconcile test data / side effects
  → Remove ephemeral infrastructure or restore approved baseline
  → Release environment lease
  → Emit cleanup and residual-risk status
```

If data leakage or serious side effects appear, invoke organizational incident response. Never leave environments dangling indefinitely just for debugging.

### 13.5. Synchronizing Migrations and Fixtures

If application migrations run post-deploy, do not seed data matching the new schema before migrations finish. Pipelines should verify the **migration version** in the actual DB; even after version match, run a positive app-read oracle in case read replicas/caches lag.

Never disable migration checks for speed. A DAST HTTP 500 caused by schema mismatch is test setup / operational health failure, not automatically a code vulnerability.

## 14. Quality Gates: Verdicts Must Reflect Validity

### 14.1. Four Mandatory Axes

A trustworthy SAST/DAST report separates:

1. **Execution:** did the tool/command run and finish? COMPLETED/FAILED/TIMEOUT/CANCELLED.
2. **Analysis validity:** exact commit/target/rules/fixtures/auth/coverage? VALID/PARTIAL/INVALID.
3. **Findings:** what hypotheses/vulnerabilities surfaced, with triage status and evidence?
4. **Policy decision:** PASS/WARN/BLOCK/INCOMPLETE/APPROVED_EXCEPTION per organizational rules.

Examples:

| Execution | Validity | Findings | Sound Decision |
| --- | --- | --- | --- |
| COMPLETED | VALID | No alerts under executed rules/checks | Eligible to PASS within measured scope |
| COMPLETED | VALID | Confirmed High vulnerability | BLOCK or authorized exception |
| COMPLETED | PARTIAL | No alerts | INCOMPLETE for untested mandatory scope |
| TIMEOUT | PARTIAL | One notable finding | INCOMPLETE + still triage the finding |
| FAILED | INVALID | Report not generated | INCOMPLETE; never fabricate empty report |
| COMPLETED | INVALID_TARGET | 0 alerts on old image | INCOMPLETE |
| COMPLETED | AUTH_FAILURE | 0 alerts on login page | INCOMPLETE for protected routes |

**PASS is a conditional policy decision**, not a synonym for exit code 0.

### 14.2. Fail-Closed Does Not Mean Halting Everything

When preflight fails, skip active DAST. Jobs can still:

- collect safe logs and metrics;
- archive valid SAST reports;
- notify owners with reason codes;
- run cleanup;
- open infra/fixture repair tickets;
- preserve findings discovered prior to timeouts.

**Fail-closed on release/security decisions** never requires blocking safe diagnostics or wiping valid evidence.

### 14.3. Final Evaluation Pseudocode

```text
required = [build, semgrep, codeql, deployment,
            fixture_preflight, auth_preflight, dast,
            postflight, cleanup]

for result in required:
    if result.missing_or_untrusted:
        emit INCOMPLETE(reason = "REQUIRED_EVIDENCE_MISSING")

if source_commit_mismatch or artifact_digest_mismatch:
    emit INCOMPLETE(reason = "TARGET_IDENTITY_MISMATCH")

if mandatory_sast_coverage_invalid:
    emit INCOMPLETE(reason = "SAST_COVERAGE_INVALID")

if required_dast_targets_not_reached or auth_canary_invalid:
    emit INCOMPLETE(reason = "DAST_COVERAGE_INVALID")

if unapproved_scope_or_action_detected:
    emit BLOCK(reason = "TEST_SCOPE_VIOLATION")

if confirmed_finding_exceeds_release_threshold:
    emit BLOCK(reason = "CONFIRMED_SECURITY_RISK")

if only_approved_timeboxed_exceptions_apply:
    emit APPROVED_EXCEPTION_WITH_TRACE

emit PASS_WITH_MEASURED_SCOPE
```

This is an **illustrative policy description**, not runnable code verbatim. Real implementations cannot merely emit multiple decisions and keep the last one; they need a **precedence-ordered aggregator**, e.g., scope violation/confirmed risk > incomplete mandatory checks > approved exceptions > valid pass. The final outcome must preserve **all reason codes**, never overwriting a BLOCK with PASS.

### 14.4. Avoid Mixing Reports Across Runs

Dashboards may accidentally pair "latest Semgrep report" with "latest ZAP report" drawn from two different commits. Match on **run ID, source commit, image digest, and environment**; never query `latest` loosely.

If scanner A succeeds while scanner B is canceled:

- A's results remain valid evidence for that revision;
- the release gate requiring B (per policy) becomes **INCOMPLETE**;
- never substitute B with an older report sharing the project name.

### 14.5. Dedicated Risk Acceptance Workflow

A confirmed yet temporarily unfixable security flaw may enter an **exception** workflow naming risk owner, approver, scope, artifact/build, compensating controls, expiry, and remediation plan. This **differs** from missing scanner evidence, false positives, or fixture setup failures.

Never let a PR supply `accepted: true` and ship. Approvals must come from trusted, reviewed workflows with expiries; if risk conditions exceed scope, the exception ceases to apply.

### 14.6. Do Not Confuse Not-Applicable Methods with Scan Failures

A background worker with no HTTP ingress can have a **justified HTTP_DAST_NOT_APPLICABLE**, covered instead via SAST and queue/file/SQL integration/contract tests. Conversely, a web API with HTTP ingress where ZAP failed to log in is **NOT_TESTED/INCOMPLETE**, never N/A.

N/A requires **asset scope, rationale, and verifier**, never acting as an escape hatch to shrink coverage denominators on hard cases.

## 15. Operational Observability and Optimizing Time Without Losing Assurance

### 15.1. Measure the Critical Path, Not Summed Durations

A pipeline might show:

```text
Checkout           1 minute
Semgrep            4 minutes (parallel with build)
Build              8 minutes
CodeQL             7 minutes (after/supported by build)
Deploy             5 minutes
Health + fixture   4 minutes
Auth preflight     2 minutes
DAST               12 minutes
Postflight/cleanup 3 minutes
Gate               1 minute
```

Numbers are hypothetical. Never sum all tasks when branches run in parallel. Measure the **critical path** across the DAG, queue waits, external calls, and p95/p99 runtimes to see whether build, deploy, auth setup, or DAST actually dominates.

### 15.2. Typically Safer Optimizations

| Optimization | Benefit | Invariant That Must Hold |
| --- | --- | --- |
| Cache dependencies by lockfile/trust | Cuts build time | Cache provenance; no cross-PR secret leaks |
| Run Semgrep parallel to build | Faster feedback | Exact same commit and pinned configs |
| Reuse compiled outputs for CodeQL where supported | Avoids redundant work | Extraction/database completeness |
| Use ephemeral environment templates | Cuts provisioning time | Exact image digest and data isolation |
| Idempotent/incremental fixture seeding | Cuts setup time | State/oracles must still be verified |
| Targeted DAST on PRs, broader suites periodically | Faster feedback | Risk-based coverage plan; mandatory paths intact |
| Shard tests across isolated environments | Higher throughput | Rate/fixture isolation and proper aggregation |
| Bound passive/active scan windows | Controls load | Report untested gaps explicitly; never fake full coverage |
| Skip scans when assets genuinely didn't change | Saves compute | Verify dependency/route/config changes and policy |

**Never optimize by deleting auth canaries, dropping seeding, or reusing scan reports from older builds.** Latency cuts must preserve the evidence chain.

### 15.3. Triage Noise Is Also a Cost

A fast pipeline generating hundreds of false positives slows developers more than a slightly longer pipeline with clean signals. Track:

- time to first actionable finding;
- reviewer-confirmed true/false positives per rule;
- duplicate findings and time-to-triage;
- reruns caused by setup failures;
- blocks caused by flaky gates;
- coverage reliability and scanner completion;
- runner, staging, network, and evidence storage costs.

Never reward **suppressing entire rules** to turn dashboards green. Real optimization tunes rules/models, upgrades fixtures, and preserves raw evidence plus reviewer decisions.

### 15.4. Metrics to Track Over Time

| Metric | Denominator/Source | Meaning |
| --- | --- | --- |
| Build reproducibility | Same inputs yielding matching artifact digests | Source→artifact trust |
| Deploy identity mismatch | Runs with wrong digest / total runs | Risk of scanning wrong builds |
| Valid SAST rate | SAST runs with complete parse/extract / expected runs | Semgrep/CodeQL setup quality |
| Valid DAST preflight rate | Passing preflights / scheduled DAST runs | Fixture/auth/deploy quality |
| Planned target coverage | Valid checks / planned target units | Coverage with real denominator |
| Flaky preflights | Setup retries/failures / runs | Operational friction |
| 429/5xx during scans | Baseline vs scan windows | DAST impact on apps |
| Cleanup success/orphans | Reconciled run-owned resources | Data/cost hygiene |
| Median/p95 critical path | CI telemetry per workflow type | Real latency performance |
| Confirmed findings & fix verification | Reviewer/test evidence | Security value |

Every metric requires **scope/version segmentation**. A DAST pass rate jumping because protected targets were dropped is a **quality regression**, not success.

### 15.5. Staging Cost and Capacity

With 30 PRs/day, each holding an environment for 20 minutes on 2 vCPUs, **hypothetical compute** is:

\[
30 \times 20 \times 2 = 1200 \text{ vCPU-minutes/day}.
\]

That theoretical figure excludes queueing, DB/cache, registry, storage, idle capacity, and retries. Shared staging may burn fewer CPUs while driving higher **coordination overhead, collisions, and false test outcomes**.

Acceptable optimization weighs **TCO + risk + validity**, not runner rental bills or scan minutes alone.

### 15.6. Selecting Triggers by Change Scope

Example:

- **Every PR:** Semgrep, unit/security tests, and appropriate SAST/code checks; skip active DAST on verified docs-only changes if policy allows.
- **On merge / staging deploy:** CodeQL/full SAST and authenticated DAST regression against the verified build.
- **Periodic schedule:** broader coverage on staging with approved fixtures and scope, exercising low-churn routes.
- **After scanner/rule/infra/SSO upgrades:** golden corpus, preflight regression, auth/fixture checks, shadow scans.
- **After security fixes:** retest the exact commit/image retaining positive/negative controls.

This is an **illustrative strategy**, not optimal for every organization. Never replace mandatory pre-release checks with a nightly scheduler hitting the wrong staging build.

## 16. End-to-End Scenario: An `orders-api` Release

### 16.1. Lab Context

A hypothetical team runs:

| Component | Tech | Responsibility |
| --- | --- | --- |
| `orders-api` | Spring Boot, PostgreSQL | REST APIs, object-level authorization |
| `admin-web` | TypeScript SPA | Test admin UI |
| `report-worker` | Background queue consumer | Generates reports, no direct HTTP ingress |
| CI runner | Linux test runner | Build, Semgrep, CodeQL, reports |
| Staging | Ephemeral namespace per run | Deploys artifact and isolated DB |
| ZAP runner | Authorized staging network access | Passive + targeted active per policy |

The hypothetical plan defines **12 DAST targets** across roles/routes/fixtures, two test users Alice/Bob, and datasets A/B. SAST uses pinned Semgrep rules and CodeQL queries; DAST requires an image digest verified at the gateway.

### 16.2. Run A: Build Succeeds Yet Deployment Fails to Converge

```text
Run: CI-A
Source commit: C-A
Build artifact: D-A
Semgrep: COMPLETED/VALID
CodeQL: COMPLETED/VALID, all planned Java modules extracted
Deploy desired: D-A
Deploy observed: D-OLD on one serving replica
Health: HTTP 200
Fixture: not started
DAST: not started
Gate: INCOMPLETE — TARGET_BUILD_MISMATCH
```

**Right decision:** do not run DAST because requests could hit the old image. Inspect rollout/gateway, confirm all serving replicas match, then proceed if the same run remains valid or restart cleanly if deployment context changed. Valid Semgrep/CodeQL results are retained for triage, yet cannot certify the whole release.

### 16.3. Run B: Right Build Yet Invalid Seed

After fixing rollout:

```text
Run: CI-B
Source commit: C-B
Build/deploy digest: D-B (matched)
Health: PASS
Seed script exit: 0
Dataset expected: ORDER-A-B and ORDER-B-B
Application GET /api/orders/ORDER-A-B: 404
Auth Alice: 200 with correct role/tenant
DAST: not started
Gate: INCOMPLETE — FIXTURE_INVALID
```

Seed exit 0 could mean **inserts were queued** yet unseen on a read replica, or IDs/schemas didn't match. Check transaction commits, migration versions, propagation, and API visibility; never accept 404 as a negative authorization control. For synthetic data, idempotent re-seeding is valid once non-duplication/non-orphaning is confirmed.

### 16.4. Run C: Auth Canary Gets Wrong Role

Dataset is ready, yet the test identity service issues a guest cookie instead of Alice:

```text
POST test-login: response indicates success
GET /api/me: 200 application/json, role=guest
Expected: role=customer, tenant=A
GET /api/orders/ORDER-A: 302 /login
DAST protected targets: NO-GO
```

Never conclude the scanner found "no access control flaws." This is **AUTH_CONTEXT_INVALID**. Fix test-user provisioning, cookie/session handling, or SSO config, re-pass the canary, and only then run protected tests.

### 16.5. Run D: All Preflights Pass, DAST Reports a Finding

```text
Run: CI-D
Commit: C-D
Artifact expected/observed: D-D / D-D
SAST validity: VALID (Semgrep + CodeQL)
Health: PASS
Fixture: VALID (dataset F-D)
Auth: PASS (Alice/A and Bob/B)
Planned DAST targets: 12
Validated target checks: 12
Execution: COMPLETED
Postflight health: PASS
Cleanup: VERIFIED
ZAP raw findings: 1 candidate authorization anomaly
Reviewer triage: NEEDS_REVIEW
Gate: according to policy (e.g., WARN/BLOCK until disposition)
```

Only this run qualifies for **evaluating security results**. Still, a "candidate anomaly" is not automatically a confirmed vulnerability; reviewers check role/tenant, fixture ownership, response evidence, and business contracts. If confirmed, patch code and retest the exact fix build. If false positive, record rationale and evidence rather than deleting the raw alert.

### 16.6. Run E: Checks Pass Yet Cleanup Fails

An active test completes with valid positive/negative controls, yet cleanup fails to delete the test tenant due to a DB lock:

```text
DAST execution: COMPLETED
DAST validity: VALID
Finding status: reviewed
Cleanup: FAILED
Orphan dataset: F-E
TTL sweeper: scheduled / unconfirmed
Final run: OPERATIONAL_INCOMPLETE or BLOCK per policy
```

Do not discard valid DAST results, yet do not issue a **run-wide PASS** if policy mandates cleanup; have owners reconcile the orphan and verify the TTL sweeper. If the environment is strictly isolated and auto-expiring, policy might classify differently, yet controls and actual evidence must be recorded.

### 16.7. Takeaways from the Five Runs

| Run | Blocking Point | Can "0 Alerts" Prove Safety? | Action |
| --- | --- | --- | --- |
| A | Wrong runtime artifact | No | Verify rollout/gateway |
| B | Invisible fixtures | No | Fix seed / read-after-commit |
| C | Wrong auth context | No | Re-auth/canary, rerun |
| D | Preflights passed | Within exact scope, post-triage | Review findings and decide |
| E | Unfinished cleanup | Findings stay valid; overall gate per policy | Reconcile/cleanup and preserve evidence |

Operational issues become **actionable reason codes**, never lumped into a generic "DAST failed."

### 16.8. Applying This to Non-HTTP `report-worker`

For `report-worker`, direct HTTP DAST does not apply. Still run:

- Semgrep/CodeQL source analysis for SQL/file/command sinks;
- integration tests with synthetic queue messages and path constraints;
- permission checks between the worker and DB/storage;
- output encoding/escaping checks in generated reports;
- side-effect and data-retention checks.

Record **HTTP_DAST_NOT_APPLICABLE** with architectural justification; never assume the worker is "safe" merely because ZAP has no URL to call.

## 17. Secrets, CI Permissions, and Evidence Security Across Jobs

### 17.1. Privileges Must Track Each Step

| Job | Required Privileges | Disallowed Privileges |
| --- | --- | --- |
| PR SAST | Read checkout, reviewed configs/rules | Production deploy/signing secrets |
| Trusted build | Scoped build registry write | Unneeded test-user tokens |
| Deploy staging | Access to exact run namespace | Unneeded cluster-wide permissions |
| Seed fixtures | Scoped sandbox DB access per run/tenant | Production DB writes or `delete-all` |
| Auth setup | Mint short-lived test identities/sessions | Real user credentials |
| ZAP DAST | HTTP target allowlist, restricted report upload | Open internet proxy, admin secrets |
| Cleanup | Delete run-owned resources only | Wiping shared namespaces across owners |
| Policy gate | Read trusted reports/approvals, publish verdict | Mutating raw findings/history |

Never allow a PR to edit a scan plan pointing to external hosts and run with broad egress tokens. Scope, runner permissions, and approvals must be enforced by **trusted boundaries**, not PR-supplied environment variables.

### 17.2. Pass Identities, Not Secrets, Through Artifacts

Job outputs can emit:

```text
run_id: CI-104
environment_ref: orders-ci-104
artifact_digest: sha256:<verified>
dataset_ref: ci-104-orders-a-b
auth_identity_ref: alice-ci-104
```

Never pass raw passwords, bearer tokens, session cookies, or private keys through broadly readable logs or job outputs. Prefer **secret managers** with short-lived credentials, workload identity/OIDC where supported, per-environment isolation, and post-run rotation/revocation.

### 17.3. Raw Scanner Outputs Can Leak Secrets

Semgrep/CodeQL findings carry code snippets/paths; ZAP History and reports can hold Authorization headers, cookies, PII, GraphQL variables, or app error secrets. Therefore:

- send raw reports to a **restricted evidence store**;
- post **sanitized derived summaries** to PR comments/dashboards;
- store provenance/raw digests with RBAC-protected trace links;
- enforce redaction across queries, paths, headers, bodies, `Location` redirects, and nested JSON;
- apply retention/TTLs and leak-response procedures;
- never upload secrets as public artifacts to "make debugging easier" when jobs fail.

A report stripping the `Authorization` header while leaving an access token inside a query string **is not adequately redacted**.

### 17.4. Scan Policies and Approvals Also Need Integrity

Attackers may target not just scanner binaries, but **scan configs/rules/targets/quality thresholds**. Therefore:

1. Pin scanners, rulepacks, and actions/plugins per organizational capability.
2. Review scope, exclusion, and gate-logic edits as security changes.
3. Prevent untrusted PRs from disabling DAST or lowering severity thresholds.
4. Record policy versions/digests in manifests.
5. Test negative gates: missing reports, parser errors, and bad fixtures must yield INCOMPLETE/BLOCK.
6. Store approvals in authenticated workflows; never trust `approved` fields in PR source.

### 17.5. ZAP Egress Boundaries and Test Identities

Restrict DAST to approved hosts/ports/protocols at the **network layer** whenever possible; ZAP Contexts are vital configs yet cannot replace firewalls/network allowlists. Prevent scan workers from calling unauthorized IdPs/CDNs. For OAuth/SSO testing, observe only authorized login flows and never active-test third-party identity providers.

### 17.6. Incident Response When a Run Leaks Secrets

If a scan accidentally writes tokens/PII into raw reports or shares them too broadly:

- halt sharing/publication and revoke links immediately;
- identify data types, exposure scope, and retention;
- rotate/revoke test tokens per policy;
- notify security/privacy owners;
- remediate artifacts/caches/backups per retention/incident policy;
- patch redaction fixtures, dashboards, and job permissions.

Never publish raw secret-containing evidence simply to prove an incident happened. Use sanitized evidence and restricted incident references.

## 18. Operational Runbook and Dependency-Ordered Troubleshooting

### 18.1. Before Starting a Run

**Release/test owner checklist:**

1. Confirm **source commit, pipeline version, run type** (PR, release candidate, nightly, hotfix).
2. Confirm artifact/registry trust and staging deploy rights.
3. Select environment strategy: ephemeral namespace or leased shared staging.
4. Select dataset schema/version, owners, seed scripts, and fixture cleanup method.
5. Verify test identity provider, roles/tenants, and token lifecycle.
6. Pull approved scope/action matrix and scan mode from a trusted source.
7. Record Semgrep/CodeQL/ZAP engines, rules/query packs/add-ons, and config digests.
8. Set timeout/retry/stop policies, artifact retention, and cleanup-failure owner.
9. Record planned target matrix and mandatory coverage.
10. Verify network permissions, CI secrets, and raw report storage.

If any mandatory input is absent, switch to **NEEDS_SETUP** with an explicit owner; never let pipelines guess defaults from a shared environment without provenance.

### 18.2. During a Run: End-to-End Traceability

Structured logs should capture:

```text
[source]    commit, lockfile/config refs
[build]     build ID, artifact digest, provenance, test summary
[sast]      engine + ruleset/query pack, analysis validity, raw refs
[deploy]    environment lease, expected and observed digests, replicas
[health]    readiness + downstream health + time window
[fixtures]  dataset ID, schema version, read-after-commit evidence
[auth]      test identity, role, tenant, positive canary result
[dast]      tool/profile, scope, planned/observed/valid checks, raw refs
[post]      health, data consistency, side effects
[cleanup]   deleted/reconciled resource refs and remaining orphans
[gate]      final decision and all reason codes
```

Never log auth tokens, cookies, or DB passwords. Lines above hold **sanitized references and statuses**; raw captures stay in the restricted store.

### 18.3. Triaging by "First Broken Dependency"

When DAST reports 0 alerts or heavy 4xx/5xxs, investigate in order:

```mermaid
flowchart TD
    A["DAST outcome unexpected"] --> B{"Same commit and artifact digest?"}
    B -->|"No"| C["Fix deployment identity; do not interpret DAST"]
    B -->|"Yes"| D{"Target/health stable?"}
    D -->|"No"| E["Stop; inspect deployment/downstream health"]
    D -->|"Yes"| F{"Fixture committed and visible?"}
    F -->|"No"| G["Repair seed/schema/replication"]
    F -->|"Yes"| H{"Auth/role/tenant canary valid?"}
    H -->|"No"| I["Repair test identity/session"]
    H -->|"Yes"| J{"Scope and route/method checks valid?"}
    J -->|"No"| K["Fix scan plan / mark coverage gap"]
    J -->|"Yes"| L["Review findings, false positives and detector limits"]
```

This does not suggest ignoring real findings when operational errors occur. If a severe finding surfaced before an abort, **preserve and triage that evidence** while recording incomplete coverage for the remainder.

### 18.4. Failure Ownership Matrix

| Reason Code | Suggested Primary Owner | Artifacts/Evidence |
| --- | --- | --- |
| BUILD_ARTIFACT_MISSING | Build/platform owner | Artifact store, build logs |
| SAST_PARSER_INVALID | Security tooling + app owner | Rules/config, parse errors, file manifest |
| CODEQL_EXTRACTION_INCOMPLETE | App build + security tooling | Extraction summary, module list |
| TARGET_BUILD_MISMATCH | Deploy/platform owner | Workload/gateway digests |
| TARGET_UNHEALTHY | App/SRE owner | Readiness, error metrics, dependencies |
| FIXTURE_INVALID | Test-data/app owner | Seed transaction, fixture contract |
| AUTH_FAILURE | Identity/test automation owner | Canary, session logs |
| SCAN_SCOPE_VIOLATION | Security/test owner | Approved target matrix, network logs |
| DAST_COVERAGE_INCOMPLETE | Security/test owner + app owner | Planned target matrix, request evidence |
| EVIDENCE_MISSING | CI/tooling owner | Raw artifacts, storage ACLs, process exit |
| CLEANUP_FAILED | Environment/test-data owner | Orphan resources, reconciliation |

Never use this table to dump fixes onto someone lacking permissions. Every code needs **one accountable owner** per org structure plus an escalation path for cross-team issues.

### 18.5. Post-Run: Evaluate Two Distinct Outcomes

**Security outcome:** which vulnerability hypotheses surfaced, were verified, stayed untested, or carry policy exceptions?

**Operational outcome:** was the run reproducible, within scope/on the right build, was the app healthy, were fixtures/credentials cleaned up, and were cost/latency acceptable?

A real finding still needs fixing even if cleanup failed; a clean DAST report still cannot PASS if it hit the wrong build. Both outcome sets matter equally and **never substitute for one another**.

### 18.6. Recovery Strategies When a Dependency Breaks

| Broken Step | Safe Continuation |
| --- | --- |
| Transient registry error pre-build | Bounded retry, verify digest |
| CodeQL extractor error | Keep Semgrep results; mark required SAST coverage incomplete |
| Hung deployment rollout | Stop preflight, finish rollout/rollback, re-verify |
| Partial fixture seed | Reconcile/delete run-owned data, re-seed idempotently |
| Auth service down | Skip protected routes; test auth after recovery |
| ZAP runner crash | Record TIMEOUT/FAILED; halt remote scan, cleanup + TTL |
| Report parser crash | Preserve raw report; fix adapter, never default to zero findings |
| Cleanup job killed | Watchdog/TTL + owner reconcile orphans |
| Policy gate unavailable | Never auto-promote; record PENDING/INCOMPLETE |

Separate **technical recovery** from **risk acceptance**. A time-bound waiver for unavailable infra never converts a security risk into a false positive.

### 18.7. Testing the Pipeline via Lab Fault Injection

To confirm contracts actually hold, deliberately inject failures **only in authorized labs**:

- wrong image digest on one replica;
- missing `ORDER-A` fixture;
- auth canary returning wrong role/tenant;
- Semgrep ruleset missing files or failing config parse;
- CodeQL database omitting a test module;
- missing ZAP report;
- failing cleanup job while TTL sweeper stays active;
- target path outside approved scope.

Each case must yield the expected **reason code and gate decision**, not just "job failed." Afterward, restore the environment and confirm zero leftover side effects.

### 18.8. Expressing Evidence Limitations in Reports

Proper summary statement:

> "SAST completed validly on commit C with rule/query packs P; DAST exercised 11/16 planned targets on image D. Five targets lacked validity due to auth and fixtures; the run holds PARTIAL/INCOMPLETE status and does not prove untested routes are safe."

Improper statement:

> "Build green; ZAP 0 alerts; entire system has zero security flaws."

**Explicitly stating boundaries** lets teams pick the exact next fix: runner repair, data seeding, auth, rerun, or finding triage.

## 19. Practice Scenarios with Reference Answers

All exercises use **hypothetical systems/fixtures in authorized labs**. For each case, identify **which dependency failed, what status to report, the safe next action, and evidence needed to close**. Never send payloads to real systems.

### Exercise 1 — Build B, Gateway Still Serves A

CI builds image B successfully; the deploy job returns SUCCESS. One replica behind the gateway still serves image A, yet ZAP starts and reports 0 alerts.

**Answer:** **TARGET_BUILD_MISMATCH/INCOMPLETE**. Inspect observed digests across all serving replicas/gateways, wait for convergence or roll back per policy, then scan. Never use HTTP 200 or deploy exit 0 to claim B was tested.

### Exercise 2 — Semgrep 0 Findings While Ignoring the Security Folder

Semgrep returns JSON with zero alerts, yet a new config excluded the directory containing authentication middleware. Build and DAST ran normally.

**Answer:** SAST **COVERAGE_INCOMPLETE**. Review the config/rules diff, check file manifests, and rerun on complete source. Missing findings do not equal verified false negatives or safe code. The final gate per policy must require valid SAST coverage.

### Exercise 3 — CodeQL Extracts Only 2/4 Java Modules

CI builds all Java modules, yet the CodeQL database contains only two modules because extraction setup broke.

**Answer:** **CODEQL_EXTRACTION_INCOMPLETE** despite build success. Inspect CodeQL build mode, runner, dependencies, generated code, and extraction logs; rerun queries after ensuring all modules appear. Never use an empty SARIF from an incomplete DB to conclude safety.

### Exercise 4 — Seed Exits 0, API Returns 404

The seed job reports SUCCESS. Alice calls `GET ORDER-A` and gets 404; Bob calls `ORDER-A` and also gets 404. The tester wants to mark BOLA PASS.

**Answer:** **FIXTURE_INVALID**. No positive control proves `ORDER-A` exists and belongs to Alice. Inspect transactions, replica visibility, schema/version, and IDs, then re-seed/reconcile. Never treat two 404s as authorization proof.

### Exercise 5 — Session Expires Mid-ZAP Scan

Auth canary passed at start; 6/20 later targets returned 302 to login; ZAP reported 0 alerts.

**Answer:** DAST **PARTIAL/AUTH_COVERAGE_INCOMPLETE**. Separate genuinely valid targets from redirected ones, refresh sessions via authorized mechanisms, insert mid-run canaries across batches, and rerun missed scope. Never report full PASS.

### Exercise 6 — Two PRs Seed the Same Tenant

PR-A and PR-B share tenant `TEST` and ID `ORDER-1`. Job A deletes fixtures while B is mid-test.

**Answer:** **DATA_ISOLATION_FAILURE**. Give each run its own DB/tenant/ID, or enforce locks/leases spanning data, test users, and cleanup. Use idempotent seeding and run-ID-scoped cleanup, then rerun cleanly. Never "fix" by cranking up active-scan retries.

### Exercise 7 — Active ZAP Hits 429 and Auto-Retries

The runner endlessly retries an active plan after 429s, spiking queue lag even as app health alerts on degradation.

**Answer:** Trigger the **stop/slowdown policy**, record PARTIAL and health impact. Do not raise concurrency or retry blindly; check impact and fixture state, reset under authorization, and schedule a new window.

### Exercise 8 — Scanner Times Out While Holding One Real Finding

An active ZAP job times out after 4/15 targets. The partial raw report holds evidence of potential cross-tenant data leakage.

**Answer:** Execution **TIMEOUT**, validity **PARTIAL**, gate **INCOMPLETE** for untested mandatory targets. Still **retain and triage the surfaced finding**—never throw away the report or report 0 findings. Halt traffic, clean up, and test remaining targets after recovery.

### Exercise 9 — Final Gate Skipped Because DAST Failed

The CI platform skips downstream jobs by default when an upstream dependency fails. No gate job runs to record reasons; the dashboard highlights only the green jobs.

**Answer:** Configure the gate/collector using platform-appropriate conditions to **read outcomes even from failed/skipped/canceled jobs**, outputting INCOMPLETE or BLOCK. Never treat a `SKIPPED` gate as PASS. Verify job conditions via lab fault injection.

### Exercise 10 — Cleanup Waits on Gate, Gate Waits on Cleanup

A pipeline declares `cleanup → gate` and `gate → cleanup`. CI refuses the cyclic DAG.

**Answer:** Break the cycle. Make cleanup depend on **runtime jobs/outcomes**, and make `final_gate` depend on cleanup outcome if policy requires; pair with an independent TTL sweeper for orphans. Never make cleanup wait for release approval.

### Exercise 11 — Pairing Old Semgrep Report with New Commit

The dashboard pairs a Semgrep report from commit C1 with a ZAP report from an image built off C2.

**Answer:** **EVIDENCE_PROVENANCE_MISMATCH**. Match run ID, source SHA, and digest; never aggregate reports across differing revisions. Re-scan the missing piece before deciding release.

### Exercise 12 — Seed Retries Duplicate Orders

On each network glitch, the script inserts a new `ORDER-A` with a different ID; after three retries, the app holds three objects while tests read one.

**Answer:** **Non-idempotent seeding**. Use run-scoped deterministic keys or a ledger, check partial transactions and reconciliation, and clean up only run-owned data. Never wipe the entire staging DB or test against ambiguous ownership.

### Exercise 13 — Untrusted PR Build Cache Used in Release

An untrusted PR can alter caches read by trusted builds. The release job consumes the cache without provenance checks.

**Answer:** **Cache poisoning / supply-chain risk**. Separate trust boundaries, cache read/write rights, and verify toolchain/artifact provenance. A SAST PASS cannot compensate for an untrusted build path.

### Exercise 14 — Auth Job Gets 200 Yet Wrong Tenant

`GET /api/me` returns 200 JSON, yet the principal belongs to tenant B when the plan expects Alice/A. ZAP can still fire requests.

**Answer:** **AUTH_CONTEXT_INVALID**. Validate subject/role/tenant, not just status/schema; re-auth with the authorized identity, re-run the canary, then scan protected targets. Never treat accidental 403/404s as negative authorization PASS.

### Exercise 15 — Zero Alerts Because Report Parser Crashed

The tool produced raw JSON with findings, yet the dashboard adapter crashed and a fallback block emitted an empty findings array with policy PASS.

**Answer:** **EVIDENCE_VALIDATION_FAILED/INCOMPLETE**. Preserve the raw report, original exit/status, and diagnostics; repair schema mapping and contract-test the adapter. Never turn parse errors into "0 findings."

### Exercise 16 — Cutting Runtime by Dropping All Auth Canaries

A team measures auth canaries taking three minutes and proposes deleting them to improve p95 pipeline speed. ZAP runs faster while protected routes return login pages.

**Answer:** Bad optimization sacrificing **test validity**. Streamline test identity provisioning, reuse valid token refreshes safely, and trim redundant steps while keeping subject/role/tenant verification at risk- and session-appropriate intervals. Never use latency to justify deleting a hard gate.

### Exercise 17 — DAST Worker Sends Out-of-Scope Requests

A PR-controlled CI input swaps the target from staging to a third-party host. ZAP Context didn't block all egress.

**Answer:** **SCOPE_VIOLATION/BLOCK**. Stop, investigate, and notify owners; enforce **trusted target allowlists in CI and network layers** and forbid untrusted PRs from overriding scan plans or credentials. UI Context alone cannot replace network/permission controls.

### Exercise 18 — Claiming 100% Coverage from 2,000 Requests

ZAP fires 2,000 requests at the homepage and public assets. The plan defines 14 protected route/role targets, yet only three pass positive controls.

**Answer:** The denominator is **planned target units**—here 3/14 valid preconditions (if all three ran per plan), not 2,000 requests. Mark the remaining eleven PARTIAL/NOT_TESTED/INCOMPLETE by cause; never interpret 3/14 as "21% secure."

### Exercise 19 — Runner Killed Before Cleanup

The DAST runner dies abruptly without running `finally`. Temporary test data and tokens remain in an unowned state.

**Answer:** Require **control-plane cancellation status**, TTL sweepers/watchdogs, and run-owned resource ledgers. Revoke scoped tokens/cleanup, log orphan status and owner; never claim cleanup ran merely because a `finally` block existed.

### Exercise 20 — Designing a DAG for a Lab Service

Pick a lab service under your team's ownership. Design and fill out:

```text
Service, owner, source repository and commit identity:
Build toolchain, dependency locks and artifact digest:
Semgrep ruleset/source coverage requirements:
CodeQL extraction/database and expected modules:
Deployment environment, gateway and observed image:
Health/readiness/DB migration preflight:
Dataset schema, seed/commit/read oracle, run ownership:
Roles/tenants, auth canary and positive/negative fixtures:
DAST approved target/method/action matrix:
Scan mode, rate/concurrency/time/stop limits:
Job dependencies and safe parallel branches:
Retry/timeout/cancellation behavior per job:
Cleanup, TTL sweeper and orphan owner:
Raw evidence, data handling and retention:
Gate statuses and reason precedence:
Three fault-injection cases with expected decisions:
Critical path, cost and ongoing metrics:
```

**Pass criteria:** an independent reviewer can trace **why scan A validly checked build B with data C**, what happens if any precondition breaks, and why the final gate returns PASS, WARN, BLOCK, or INCOMPLETE. No production access or out-of-scope active scanning is needed to complete this exercise.

## 20. Build–Deploy–Data–Scan Dependency Checklist

### A. Source and Build

- [ ] Pipeline records full source commit SHA, not mutable branch names or tags?
- [ ] Build toolchains, lockfiles, and dependency inputs controlled and verified?
- [ ] Built artifacts carry immutable digests and traceable references?
- [ ] Untrusted PRs blocked from overwriting build caches used by trusted releases?
- [ ] Build/report manifests capture CI run ID, versions, and pipeline/config revisions?
- [ ] Zero production credentials or signing keys embedded in artifacts or PR runners?
- [ ] SAST executes on the exact source revision of the deployable artifact?

### B. Semgrep and CodeQL

- [ ] Semgrep engine/config/ruleset pinned or exact versions recorded?
- [ ] Rules and target files loaded; exclusions reviewed?
- [ ] Parser errors / skipped files surfaced as coverage gaps?
- [ ] CodeQL database/extraction captured all expected modules/source roots?
- [ ] CodeQL build mode compatible with Java/Kotlin or target stack?
- [ ] Query packs and report formats backed by provenance and contract tests?
- [ ] False positives, suppressions, and accepted risks include reason/owner/expiry?
- [ ] Raw SARIF/JSON kept separate from triage decisions?
- [ ] SAST failures never replaced by empty reports or "0 findings"?

### C. Deployment and Environment

- [ ] DAST targets authorized staging/labs only, never out of scope?
- [ ] Deployment converged with expected digest matching observed serving digests?
- [ ] Load balancers/gateways not routing traffic to stale images?
- [ ] No parallel rollouts overwriting the same environment mid-scan?
- [ ] Health/readiness checks cover downstream dependencies required for tests?
- [ ] DB migrations/schemas compatible with build and fixtures?
- [ ] Network reachability from ZAP runner to target verified?
- [ ] Shared environments protected by real locks/leases/fencing or isolation?

### D. Fixtures, State, and Identities

- [ ] Datasets built strictly from synthetic data matching current schema/version?
- [ ] Seed jobs least-privileged to lab environments/tenants?
- [ ] Fixtures tagged with run ID, ownership, and cleanup handles?
- [ ] Seed retries idempotent/reconciled, creating no stray duplicates?
- [ ] Commits and read-after-write visibility verified through real app paths?
- [ ] Positive fixtures confirmed before negative authorization controls?
- [ ] Auth canaries assert subject, role, tenant, schema, and response?
- [ ] 302/200 HTML login redirects never counted as PASS?
- [ ] Test tokens/sessions time-bound, secret-protected, and revoked afterward?
- [ ] DAST jobs never share mutable fixtures without isolation?

### E. Scope and DAST

- [ ] DAST profiles exercise only authorized hosts/methods/actions?
- [ ] Passive observation separated from active payload-based checks?
- [ ] Approved scan windows, rate/concurrency/time caps, and stop conditions enforced?
- [ ] ZAP Context/scope inspected, excluding third-party IdPs/CDNs?
- [ ] Planned target matrix spans route/method/version/role/tenant/fixture?
- [ ] Targets unreachable due to auth/fixtures marked INCOMPLETE?
- [ ] HTTP request counts or "0 alerts" never used as full coverage proof?
- [ ] Health monitored mid-scan, halting on target degradation?
- [ ] Postflight verifies app/DB/queue state and absence of unintended side effects?

### F. DAG and Failure Handling

- [ ] Build and Semgrep parallelize cleanly on the exact same commit?
- [ ] CodeQL extraction paired with a compatible build mode?
- [ ] Deployments consume only artifacts with approved provenance?
- [ ] Seeding starts only after target identity, migrations, and readiness pass?
- [ ] Auth/fixture/scope preflights must PASS before active DAST?
- [ ] No dependency cycles between cleanup and final gate?
- [ ] Retries restricted to safe/idempotent steps with bounded deadlines?
- [ ] Timeouts/cancellations/runner crashes emit distinct statuses, never PASS?
- [ ] Cleanup attempts execution on failure/cancel alongside an independent TTL watchdog?
- [ ] Leases/resource locks released only after orphan/cleanup reconciliation?
- [ ] Gate handles upstream SKIPPED/FAILED/TIMEOUT rather than skipping to green?

### G. Evidence and Quality Gates

- [ ] Manifest links source commit → artifact digest → observed deployment digest?
- [ ] SAST and DAST outputs record tool/version/config/run ID?
- [ ] Raw reports, execution statuses, and coverage archived prior to policy evaluation?
- [ ] Scanner validity evaluated independently of finding counts?
- [ ] Gate emits PASS/WARN/BLOCK/INCOMPLETE with explicit reason codes?
- [ ] Missing or untrusted mandatory jobs yield INCOMPLETE per policy?
- [ ] Confirmed vulnerabilities still triaged despite partial/timed-out scans?
- [ ] Accepted risks hold approver/expiry and aren't mislabeled false positive?
- [ ] `NOT_APPLICABLE` requires architectural rationale rather than hiding `NOT_TESTED`?
- [ ] "Latest reports" from different commits or image digests are never stitched together?
- [ ] PRs cannot bypass trusted policies/approvals?

### H. Optimization and Maintenance

- [ ] Critical path and p95 measured rather than summing parallel job durations?
- [ ] Telemetry tracks build/deploy mismatches, SAST extraction, and DAST preflight validity?
- [ ] Coverage tracked with explicit denominators and missing-reason tags?
- [ ] CPU/runner/storage costs and false-positive triage effort measured?
- [ ] Parallelism tuned only where shared state/fixture isolation holds?
- [ ] Golden corpora test scanner updates and regression suites test gates?
- [ ] Lab fault injection tests at least digest, fixture, auth, and report parser failures?
- [ ] Primary/backup owners assigned for build, scanners, DB, auth, env, and release?
- [ ] Runbooks, TTL cleanup, and re-review triggers exist when stacks change?
- [ ] Final conclusions state clearly what was **tested, untested, and disallowed**?

## 21. Conclusion

**Managing dependencies across build, deployment, data, and scanning** makes SAST/DAST results trustworthy and reproducible. A pipeline is not healthy merely because every step exits 0. Knowing whether a vulnerability exists in a release candidate requires proving **Semgrep/CodeQL analyzed the right source**, **the built artifact actually deployed**, **ZAP tested the right deployment**, and **required routes/roles/fixtures satisfied test preconditions**.

Design workflows as a **DAG of input/output contracts**, where:

1. Source commits, toolchains, rules/query packs, and immutable artifacts carry provenance.
2. Deployments are confirmed by **observed digests, readiness, and gateway routing**, not manifest apply status alone.
3. Synthetic data seeds by run/schema—**idempotent, read-after-commit, isolated, and cleaned up**.
4. Identities/roles/tenants, scope, and positive/negative controls pass **before active DAST**.
5. SAST and independent checks run in parallel; DAST executes when preconditions and load budgets allow.
6. Retries, timeouts, cancellations, shared infra collisions, and cleanup failures produce explicit statuses/reason codes.
7. Gates aggregate **execution + analysis validity + findings + policy decision**, never turning missing evidence into "0 findings."

Optimize CI/CD time around the **critical path, trusted caching, safe parallelization, isolated fixtures, and granular reporting**—never by skipping target digest checks, auth canaries, or postflight health checks. An incomplete run clearly labeled **INCOMPLETE with reasons** delivers far more operational value than a green PASS proving nothing.

Ultimately, tools only matter inside a **complete verification chain**. Semgrep/CodeQL spot potential source weaknesses; ZAP observes the running app within traffic and check boundaries; CI/CD binds them through builds, deployments, data, and permissions. Only when that chain carries evidence, owners, and recovery paths can DevSecOps teams separate **real security bugs, false alerts, and testing gaps** to make confident release decisions.
