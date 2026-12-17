# Creating Per-Pull-Request Ephemeral Environments for DAST

A code change in a **pull request (PR)** can pass unit tests, Semgrep, and CodeQL yet still exhibit vulnerabilities once the application actually runs: unexpected session cookie attributes, missing tenant authorization on a new API, token-leaking redirects, misconfigured CORS, or a gateway returning stack traces. To catch these early, a DevSecOps team can spin up an **ephemeral/preview environment** per PR, deploy the PR build, seed fake data, run **DAST with OWASP ZAP**, store reports, and **tear down all resources** afterward.

Unlike shared staging, a preview environment must have an **explicit identity, version, configuration, resources, and lifecycle**. A PR receives multiple updates, two PRs can run concurrently, a job may be canceled by a new commit, and the PR build contains untrusted code. Thus, “create a namespace and run ZAP” is only part of the problem; the harder part is **isolating untrusted runtime code, managing credentials, constraining networking, verifying auth/coverage, cleaning up reliably, and enforcing genuine PASS/FAIL criteria**.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** (static analysis via Semgrep/CodeQL) from **DAST** (runtime testing via ZAP), choose suitable detection techniques, read and verify findings, handle false positives, and run checks in pipelines. This lesson focuses on **creating per-PR ephemeral environments for DAST**. Examples use a hypothetical API/web project with GitHub Actions, Docker Compose, and a Kubernetes option, which must be adapted before applying to real infrastructure.

**Learning objectives:**

- Describe the lifecycle **PR event → build → provision → deploy → readiness → seed → authenticate → DAST → report → gate → destroy**.
- Distinguish **per-PR**, **per-commit/run** previews, and shared staging; select a race-free, cost-appropriate model.
- Design isolation across **compute, network, database, identity, secrets, storage, DNS, logs, and access permissions**; understand why **a Kubernetes namespace is not a complete security boundary**.
- Build a sample CI workflow restricted to **same-repository PRs** on ephemeral runners without production secrets; know why fork PRs and **`pull_request_target`** need special care.
- Use a **Docker Compose service network + ZAP Baseline** to collect bounded passive findings; understand transitioning to the **ZAP Automation Framework** with contexts, exclusions, authentication, and reports.
- Design **readiness gates, tenant A/B fixtures, quality thresholds, scan coverage**, TTL janitors, and reliable cleanup.
- Distinguish **alert severity** from **scan completion** and **verified risk**; integrate SAST, DAST, and security regression tests pre-merge.

> **Safety boundary:** Only allow DAST to send requests to hosts, ports, and paths inside an authorized environment. Never use production accounts, secrets, data, or DBs. Never grant production cloud/Kubernetes credentials to workflows executing untrusted PR code. **ZAP Baseline still spiders and sends requests**, even though its alerts come from passive scanning; run active scans only after evaluating side effects, rate, and scope.

## 1. What Is a Preview Environment and Why Does DAST Need One?

A **preview environment** is a short-lived deployment of an application corresponding to a PR or run/build. It may include:

- Application image at the exact commit or merge ref under test.
- Ephemeral database/schema/queue/cache and fixture data.
- Upstream stubs/mocks for email, payments, webhooks, and third parties.
- DNS/service URL reachable by the scanner yet **not a public production endpoint**.
- Isolated test users/tenants and short-lived test auth secrets.
- Logs, metrics, and request correlation for verifying findings.
- Records of owner, PR ID, build digest, expiration, and cleanup state.

**DAST needs a real runtime** because many flaws cannot be inferred from source alone. For example, CodeQL may trace data to a sink without knowing a gateway turns 401 into 200; ZAP sees the final response yet may not know server-side object ownership rules. Previews let DAST run against nearly-merged builds without touching production assets.

### 1.1. How SAST, Integration Security Tests, and DAST Complement Each Other

| Method | Where It Runs | Strong At | Blind Spot |
|---|---|---|---|
| **Semgrep** | PR source checkout | Code patterns/taint, insecure APIs | Runtime auth/config, networking |
| **CodeQL** | PR code DB or build | Language-level dataflow/source–sink | Business authorization, gateway behavior |
| **Unit security tests** | Test process | Specific input/guard checks | Full HTTP stack/ingress |
| **Integration security tests** | App + DB/service stubs | Tenant isolation, side effects, state machines | External edge differences from production |
| **DAST ZAP passive** | Live app traffic | Headers, cookies, info disclosure, misconfigs | Does not prove all BOLA/SQLi |
| **DAST ZAP active** | Live app, with approval | Certain injection/runtime weaknesses | Can mutate data; higher false positives |
| **Manual exploratory** | Preview UI/API | Complex multi-step business logic | Hard to automate on every PR |

A preview environment aims **not to replace every test with ZAP**, but to provide an authorized, reproducible runtime context for checks.

## 2. Per-PR Preview Environment Lifecycle

~~~mermaid
flowchart TD
    PR["PR opened / synchronized"] --> P["Validate trust & scope"]
    P --> B["SAST + build image"]
    B --> R["Provision unique ephemeral resources"]
    R --> D["Deploy app, DB, queue, stubs"]
    D --> H{"Readiness + exact build?"}
    H -- "Fail" --> X["INCOMPLETE + diagnostics"]
    H -- "Pass" --> S["Seed fake data + test identities"]
    S --> A["Verify authentication and coverage"]
    A --> Z["ZAP bounded scan"]
    Z --> T["Correlate alerts + side effects + report"]
    T --> G{"Quality gate"}
    G -- "Pass" --> C["PASS for documented scope"]
    G -- "Fail/review" --> F["FAIL / REVIEW / COVERAGE_GAP"]
    C --> U["Cleanup all preview resources"]
    F --> U
    X --> U
    U --> TTL["Janitor checks leaked resources"]
~~~

**Ordering has security meaning.** Running the scanner before DB seeding may hit only login pages or 503s. Cleaning up before collecting artifacts loses evidence. Forgetting cleanup on the FAIL branch leaves vulnerable endpoints and active credentials lingering.

### 2.1. Operational States to Separate

~~~text
PREVIEW_REQUESTED
PROVISIONING
DEPLOYING
READY
SEEDING
SCAN_RUNNING
SCANNED
REPORTING
DESTROYING
DESTROYED

Exceptional:
  DEPLOY_FAILED
  SCAN_INCOMPLETE
  POLICY_BLOCKED
  CLEANUP_FAILED
  TTL_EXPIRED
~~~

**`SCAN_INCOMPLETE` is not `PASS`**, even with zero alerts. **`DESTROYED` is not `SCANNED`**, and successful cleanup does not fix findings.

## 3. Choosing a Preview Model: Per-PR, Per-Commit, or Per-Run

| Model | Example Identifier | Strength | Weakness |
|---|---|---|---|
| **Per-PR** | `pr-381` | Fixed URL for reviewers; retains temp state | Races across concurrent runs; stale builds |
| **Per-commit** | `pr-381-a1b2c3d` | Matches source version; tracks regressions | Consumes quota; needs TTL |
| **Per-workflow-run** | `pr-381-run-9021` | Avoids collisions; simpler cleanup | URL changes; startup overhead |
| **Shared staging** | `staging-security` | Low provisioning cost | Noisy cross-test data; wrong build versions |
| **Managed preview broker** | Broker-issued ID | Automates DNS/TLS/TTL | Depends on platform/security defaults |

**Lab recommendation:** use **per-run** on ephemeral runners with Docker Compose, requiring zero cloud credentials. For multi-service/Kubernetes setups, use **per-PR or per-run namespaces** with controlled permissions, TTL, and egress.

### 3.1. Never Name Resources from Unvalidated Branch Names

A branch name can include slashes, spaces, special characters, uppercase letters, or collisions across forks. **Never pass raw branch names directly into shell commands, hostnames, or namespaces.** Prefer validated PR numbers, run IDs, attempts, and commit hashes formatted to DNS label rules.

### 3.2. Multiple Commits Create Race Risks

- Older run scans commit A while PR moves to B.
- Run A cleanup deletes preview B if sharing names.
- Scan A posts comments against B.
- Stale test data from older runs leaks into newer DBs.
- **`cancel-in-progress`** can kill a job before cleanup completes.
- Runner crashes skip **`always`/`finally`** blocks.

You need **owner/run labels, concurrency controls, and an independent TTL janitor**, not just a name like `pr-381`.

## 4. Threat Model: PR Code, Scanners, and Infrastructure Have Distinct Boundaries

~~~mermaid
flowchart LR
    U["PR code: lower trust"] --> B["CI build sandbox"]
    B --> IMG["Immutable build artifact"]
    IMG --> P["Isolated preview runtime"]
    T["Trusted provisioner/broker"] --> P
    Z["DAST runner: scoped"] --> P
    P --> DB["Ephemeral DB + fake data"]
    P --> STUB["Approved upstream stubs"]
    P -. "Denied by egress" .-> PROD["Production / internal network"]
    Z --> REP["Restricted scan reports"]
    T --> J["TTL janitor + audit"]
~~~

**The most critical boundary:** PR code may be controlled by an untrusted contributor. If Dockerfiles, build scripts, tests, or startup hooks run on a runner holding cloud secrets, that code can try to read secrets, metadata services, workspaces, CI tokens, registry credentials, or internal networks. Creating a Kubernetes namespace **does not automatically block** this.

### 4.1. Asset Isolation Matrix

| Asset | Isolation Goal | Verification |
|---|---|---|
| **Compute** | Ephemeral non-root process/container/runner, resource caps | No host mounts or privileged containers |
| **Network** | Preview/DAST reaches approved targets only; deny prod/internal egress | Egress logs, denied test sink |
| **Database** | Ephemeral DB/schema/role; zero production connectivity | Test DB connection config |
| **Storage** | PVCs/volumes never shared across sensitive datasets | Per-run prefixes/PVCs, cleanup |
| **Identity** | Dedicated test users/tenants; no production SSO | A/B login + authorization baselines |
| **Secrets** | Zero prod secrets; scoped/short-lived test keys | Policy audit, revoke/expiry |
| **DNS/TLS** | Controlled preview hosts; no spoofing other domains | Host/issuer/route verification |
| **CI token** | Least privilege per event/job | `permissions`, OIDC trust conditions |
| **Reports** | No public tokens/PII; short retention | Sanitized report ACLs |
| **Lifecycle** | Owner, TTL, cleanup state | Inventory and janitor |

Isolation needs **defense in depth**: network deny rules, low-privilege identities, test DB data, and non-production secrets. Failure of one layer should not leave the rest exposed.

### 4.2. A Namespace Is Not a Dedicated VM

Kubernetes namespaces provide naming scopes and attachment points for **RBAC, ResourceQuota, LimitRange, and NetworkPolicy**, yet cluster-wide resources and the control plane remain shared. Namespaces **do not automatically isolate kernels, networks, storage, secrets, node identities, or cluster-scoped privileges**. For untrusted contributors, consider dedicated sandbox clusters or privilege-separated build/review pipelines.

## 5. Trust Levels and GitHub Actions Events

| Event / Code Run | Privileges and Risk | Principle |
|---|---|---|
| **`pull_request` from fork** | Untrusted PR code/workflows; secrets usually restricted | Zero-secret, read-only jobs on isolated runners |
| **`pull_request` same repository** | Contributor may have write access, yet code is unreviewed | Do not grant production privileges by default |
| **`pull_request_target`** | Base-repo context; can hold high privileges | Never check out and run fork code alongside secrets |
| **`workflow_run`** | Downstream workflow can hold higher privileges | Treat PR artifacts as untrusted data |
| **`push` on protected branch** | Trust backed by branch protection and reviews | Use for controlled artifacts/provisioning |
| **Manual approval / broker** | Governance-gated privileges | Bind to SHA, issuer, audience, PR, and scope |

GitHub may update default restrictions/event policies per repository or organization type. Verify **current policies** rather than assuming forks behave identically to same-repo PRs.

### 5.1. Anti-Pattern to Avoid

~~~yaml
# ANTI-PATTERN: NEVER USE WITH SECRETS.
on: pull_request_target
jobs:
  dangerous:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
        with:
          ref: HEAD_FROM_UNTRUSTED_FORK
      - run: ./gradlew test
        env:
          CLOUD_DEPLOY_TOKEN: SECRET_FROM_BASE_REPOSITORY
~~~

This **is not a runnable complete workflow**, as placeholders illustrate the hazard. The flaw is **executing untrusted code in a job carrying base-repository privileges and secrets**; dependency install hooks also constitute code execution.

### 5.2. Lower-Privilege Lab Pattern

- Trigger on **`pull_request`**, never **`pull_request_target`**.
- Restrict lab previews to **same-repository** PRs per policy; run secretless SAST/CI on fork PRs or require separate approval workflows.
- Grant **`contents: read`**, zero cloud secrets, and no **`id-token: write`**.
- Use GitHub-hosted ephemeral runners or isolated dedicated runners lacking internal network access.
- Build and run app + DB + fixtures with Docker Compose, **without mounting the Docker socket into the app**.
- Run ZAP on an internal Docker network without exposing public ports.
- Save sanitized reports and clean up even when scans FAIL.

**Same-repo PRs do not automatically make code trusted production code.** Runner and token privileges must still follow organizational trust policies.

## 6. Three Common Preview Architectures

### 6.1. Docker Compose on an Ephemeral CI Runner

~~~text
GitHub-hosted runner (no production secrets)
  |-- checkout PR + build image
  |-- Docker network: pr381r9021_default [internal]
  |     |-- app:8080
  |     |-- db:5432 (test fixtures)
  |     |-- mock-upstream (if needed)
  |     \-- ZAP scanner container, joined for scan
  |-- dast-artifacts (sanitized report)
  \-- docker compose down -v + runner disposal
~~~

**Strengths:** minimal cloud dependencies; easy to reproduce for an API and DB. **Limits:** Docker build scripts still run on the host runner, the Docker daemon holds privileges, and build networking can differ from runtime networking; never run this on self-hosted runners carrying production privileges or unisolated internal networks. `internal: true` on a Compose network does not isolate the build phase.

### 6.2. Kubernetes Namespace per PR/Run

~~~text
Trusted preview provisioner
  -> namespace pr-381-run9021
       -> ResourceQuota / LimitRange / Pod Security
       -> ServiceAccount + RBAC minimum
       -> default-deny ingress/egress + explicit allows
       -> application Deployment + Service
       -> ephemeral DB + fake data, service stubs
       -> internal service URL/restricted ingress
       -> ZAP scan Job with fixed target
  -> restricted report collector
  -> delete namespace + verify cleanup
  -> scheduled TTL janitor
~~~

**Strengths:** closer to multi-service production environments. **Limits:** namespaces do not create security isolation alone; CNI, node privileges, service accounts, cluster-scoped resources, storage, image trust, and ingress policies all matter. Namespace creation should belong to a **trusted platform controller/broker** rather than placing a cluster-admin kubeconfig inside PR runners.

### 6.3. Managed Preview Broker

CI sends **signed, authorized metadata** (PR number, commit/image digest, test profile, TTL) to a trusted provisioning service. The broker enforces policies and returns an **allowlisted environment ID/URL**. The scanner targets only broker-confirmed URLs, never URLs parsed from PR descriptions, comments, or unreviewed files.

This centralizes **quotas, namespace policies, ownership, domains, certificates, and TTLs**, though broker inputs must still be treated as untrusted and authorized per repository, actor, branch, and digest.

## 7. Resource Identity, Versioning, and Auditing

Every preview instance should record:

~~~text
logicalOwner: repository + PR number
physicalId: run ID + attempt + environment generation
commit: exact head SHA or merge SHA under test
buildArtifact: image digest, not mutable tag alone
configuration: immutable preview profile version
createdAt: UTC timestamp
expiresAt: UTC timestamp
scannerProfile: ZAP policy and ruleset version
authorizedTargets: exact hostname/ports
ownerTeam: service owner
cleanupPolicy: remove or TTL reap
~~~

Hypothetical example:

~~~yaml
repo: internal/orders-api
prNumber: 381
headSha: abc123-test
runId: 9021
runAttempt: 1
environmentId: pr-381-run9021
imageDigest: "sha256:fake-value-for-example"
createdAt: "2026-12-07T00:00:00Z"
expiresAt: "2026-12-07T02:00:00Z"
ownerTeam: orders-api-team
scannerProfile: zap-preview-baseline-v1
~~~

An image tag like **`pr-381`** can be overwritten; only the digest binds image bytes. Explicitly record whether **`PR head SHA`** or **`merge commit SHA`** was tested, as they represent different code states. Never pass unvalidated branch names into shells, namespaces, DNS, or storage keys.

### 7.1. Preventing Races Across PR Updates

- Run A / commit X must never tear down Run B / commit Y's environment.
- With fixed per-PR preview URLs, deployments must enforce a **generation/version lock**.
- Post ZAP results only against the matching SHA; mark older reports **stale** once the PR advances.
- Use GitHub Actions concurrency to curb overlapping runs where appropriate.
- Concurrency does not replace **resource ownership**: canceled runs may skip cleanup.
- For persistent per-PR previews, PR-closed events and TTL janitors must clean up resources owned by that PR.

## 8. Readiness and Data Seeding Before ZAP

Never treat a **running** container as a **ready** application. Required preconditions:

1. Exact build/image digest and environment configuration.
2. DB migrations, schemas, and connection pools ready.
3. Test-only outbound stubs reachable.
4. Health endpoint and a valid business endpoint returning expected responses.
5. Data fixtures seeded at the exact dataset version without leftovers from prior runs.
6. Users A/B able to log in and read their own resources.
7. User A denied access to B's resources, and vice versa.
8. DNS/TLS/routes inside approved scope, with no external redirects.
9. ZAP network reachability to target inside sandbox.
10. Report sink and cleanup ownership prepared.

**Liveness does not replace readiness.** An app returning 200 on `/health/live` may still lack DB connectivity. **Login returning 401** does not prove DAST tested private APIs; positive authentication controls are mandatory.

## 9. Docker Compose Lab with an Internal Network

The example below illustrates a hypothetical **`compose.preview.yml`** in an application repository. This lesson does not create this file; applying it requires an application Dockerfile, `curl` inside the app container (or an adapted healthcheck), and matching fixture seeding commands.

~~~yaml
services:
  app:
    build:
      context: .
    environment:
      APP_ENV: preview
      DB_HOST: db
      DB_NAME: preview
      DB_USER: preview
      DB_PASSWORD: test-only-not-a-production-secret
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/health/ready"]
      interval: 5s
      timeout: 3s
      retries: 20
    restart: "no"
    # No host ports exposed; scanner uses Docker service DNS "app".

  db:
    image: postgres:17
    environment:
      POSTGRES_DB: preview
      POSTGRES_USER: preview
      POSTGRES_PASSWORD: test-only-not-a-production-secret
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U preview -d preview"]
      interval: 5s
      timeout: 3s
      retries: 20
    volumes:
      - preview-db:/var/lib/postgresql/data
    restart: "no"

volumes:
  preview-db:

networks:
  default:
    internal: true
~~~

**This is a LAB configuration, not a complete production security config.** The password here is a disposable dummy string for a single-use DB, not a production credential. Real pipelines should generate per-run test secrets or fetch them from a broker and never echo them to logs. Base images/tags should be pinned by digest per supply-chain policy and updated under control.

### 9.1. Meaning of Configuration Choices

- **`internal: true`** restricts containers on that network from reaching external networks; **it does not replace runner firewalls/egress policies, Docker build isolation, or other networks**.
- Expose zero host **`ports`** for DB/app; ZAP joins the same network and addresses the service name.
- **`depends_on` `service_healthy`** waits for the DB, yet the application healthcheck must still verify readiness properly.
- **`restart: "no"`** prevents endlessly restarting broken containers outside job logic; teams may adapt per needs.
- **`preview-db`** is an ephemeral volume removed during cleanup via **`down -v`**.
- Never mount the Docker socket, kubeconfig, token stores, SSH agents, or secret directories into app containers.
- When external APIs are needed, attach a **`mock-upstream`** on the same network with safe fixtures rather than letting the app call production providers.

### 9.2. Why Compose Alone Is Not a Full Sandbox

Dockerfiles/build scripts pulled from PRs can execute arbitrary commands during **`docker build`**; the Docker daemon and runner still hold host privileges; long-lived shared CI runners can retain secrets or internal network access. This model fits **disposable, low-privilege, secretless, managed runners** only. For high-risk untrusted PRs, use isolated build workers and stronger sandbox policies.

### 9.3. Compose Startup, Readiness, and Teardown

~~~bash
export COMPOSE_PROJECT_NAME=pr381r9021

docker compose -f compose.preview.yml up \
  -d --build --wait --wait-timeout 180

# Fixture CLI is a demo contract, not supplied by Docker Compose.
docker compose -f compose.preview.yml exec -T app \
  ./bin/seed-test-fixtures --dataset dast-v1

# Cleanup removes containers and volumes owned by this project.
docker compose -f compose.preview.yml down -v --remove-orphans
~~~

If the seed script is absent or fails, mark **`SEED_INCOMPLETE`** rather than scanning as if data were ready. On self-hosted runners, add an independent TTL/cleanup job instead of relying on `down` alone.

## 10. GitHub Actions Workflow: PR → Compose → ZAP Baseline → Artifact → Cleanup

This is an **illustrative workflow for private/trusted same-repo PRs** running on **ephemeral GitHub-hosted runners** with zero production secrets. It intentionally skips fork PRs, grants zero cloud permissions, and deploys no Kubernetes resources. Assumptions: the repo provides **`compose.preview.yml`** from Section 9, the app image includes the seed script, healthcheck, and test credentials, and the organization permits Docker on runners.

~~~yaml
name: PR Preview DAST (isolated lab)

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

concurrency:
  group: pr-preview-dast-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  preview-dast:
    if: ${{ github.event.pull_request.head.repo.full_name == github.repository }}
    runs-on: ubuntu-latest
    timeout-minutes: 25

    env:
      COMPOSE_PROJECT_NAME: pr${{ github.event.pull_request.number }}r${{ github.run_id }}

    steps:
      - name: Checkout PR merge ref
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Start app and DB
        run: |
          docker compose -f compose.preview.yml \
            up -d --build --wait --wait-timeout 180

      - name: Seed fake fixtures
        run: |
          docker compose -f compose.preview.yml exec -T app \
            ./bin/seed-test-fixtures --dataset dast-v1

      - name: Run ZAP Baseline on internal service
        id: zap
        shell: bash
        run: |
          mkdir -p "$GITHUB_WORKSPACE/dast-artifacts"
          # Official ZAP Docker user uses UID 1000.
          # Only do this on isolated disposable runner.
          sudo chown 1000:1000 "$GITHUB_WORKSPACE/dast-artifacts"
          set +e
          docker run --rm \
            --network "${COMPOSE_PROJECT_NAME}_default" \
            -v "$GITHUB_WORKSPACE/dast-artifacts:/zap/wrk:rw" \
            ghcr.io/zaproxy/zaproxy:stable \
            zap-baseline.py -t http://app:8080 \
              -m 2 -T 8 \
              -r zap-report.html -J zap-report.json
          rc=$?
          set -e
          echo "exit_code=$rc" >> "$GITHUB_OUTPUT"

      - name: Upload sanitized scan artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: zap-pr-${{ github.event.number }}-${{ github.run_id }}
          path: dast-artifacts/
          retention-days: 7
          if-no-files-found: warn

      - name: Remove ephemeral app and data
        if: always()
        run: |
          docker compose -f compose.preview.yml \
            down -v --remove-orphans

      - name: Apply ZAP quality gate
        if: always()
        shell: bash
        env:
          ZAP_EXIT: ${{ steps.zap.outputs.exit_code }}
        run: |
          case "$ZAP_EXIT" in
            0) echo "PASS: ZAP baseline completed without WARN/FAIL" ;;
            1) echo "::error::FAIL: rule configured as FAIL"; exit 1 ;;
            2) echo "::error::REVIEW: ZAP warnings require triage"; exit 1 ;;
            *) echo "::error::INCOMPLETE: ZAP did not finish normally"; exit 1 ;;
          esac
~~~

**Notes for adapting this sample to production systems:**

- This example intentionally **blocks merging on WARN items needing review**, failing the gate on ZAP baseline exit code 2; tune per approved policy with an exception process rather than turning it into PASS.
- ZAP Baseline normally returns **0 = success, 1 = FAIL rule triggered, 2 = WARN without FAIL, 3 = other error**. Never collapse code 3 into code 0. If an earlier step failed, `ZAP_EXIT` is empty and the gate concludes **`INCOMPLETE`**.
- Pin **`actions/checkout`** and **`upload-artifact`** to exact commit SHAs in production security pipelines. Version tags are used here for readability; verify current versions and supply-chain policies.
- ZAP **`stable`** tag is illustrative; pin digests and rule versions when reproducibility matters and update under control.
- The artifact folder gets `chown`ed to UID 1000 on an **ephemeral runner**; never apply this verbatim on shared self-hosted runners. Guard report read permissions carefully.
- ZAP Baseline's **spider sends GET requests**, which can trigger side effects in poorly designed apps; screen routes and use fake data only.
- If a run is **canceled** or the runner crashes, **`if: always()` is not guaranteed to clean up**; disposable runners limit local residue, yet remote resources require a TTL janitor.
- **Fork PRs are intentionally skipped** by the `if` condition: this is not a DAST PASS for forks. Branch protection/reporting must separate **`SKIPPED_BY_TRUST_POLICY`** from successful scans.
- This workflow does not prove coverage of private/authenticated routes. That requires the ZAP Automation Framework and auth fixtures covered next.

### 10.1. Why Capture Scanner Exit and Retain Exit Codes?

Setting **`continue-on-error: true`** on ZAP without a downstream gate lets scanner crashes or FAIL alerts pass silently. Here the job captures **`exit_code`** as an output, uploads artifacts, cleans up, and then evaluates the gate using explicit statuses: **`PASS`, `FAIL`, `REVIEW`, `INCOMPLETE`**.

### 10.2. Why Never Scan a URL Supplied by the PR?

A PR contributor could specify an out-of-scope URL. If the script passes that URL to ZAP, CI becomes a vehicle for scanning unauthorized hosts. Here **`http://app:8080`** is provisioned by the pipeline on its internal network; on clusters, URLs must come from a verified broker, never user input.

### 10.3. Handling HTTPS Targets

The Compose lab uses HTTP **only inside an isolated internal Docker network**, not production exposure. To test TLS, `Secure` cookies, HSTS, and ingress behavior, run a separate configuration **with a process-trusted HTTPS test certificate** verifying hostnames/headers through real ingress. Never claim full TLS security from an internal HTTP-only baseline.

## 11. How ZAP Baseline Differs from Full Scan and API Scan

| ZAP Mode | Primary Behavior | Fits PRs? | Risks / Limitations |
|---|---|---|---|
| **Baseline Scan** | Time-limited spider, waits for passive scanner, emits report | Good for frequent smoke DAST | Spider still sends traffic; no active SQLi/XSS |
| **Full Scan** | Spider plus **active scan** | Only when lab and side effects are approved | Can send payloads/mutate state and consume resources |
| **API Scan** | Imports OpenAPI/GraphQL and scans per config; has safe mode | Good for APIs with accurate specs; may need auth | Incomplete specs miss endpoints; active tests need approval |
| **Automation Framework** | Runs plan of contexts/auth/import/spider/passive/active/report/tests | Flexible, versionable | Requires understanding jobs, policies, reports, exit codes |
| **Manual DAST** | Human tester probes behavior/roles | Essential for BOLA/business logic | Cannot run automatically on every PR |

**ZAP Baseline is not “zero requests”.** It runs a spider using GETs and possibly other requests depending on config, even though alerts come from passive rules. On apps where GET has side effects, still evaluate impact.

### 11.1. Interpreting ZAP Baseline Exit Statuses

Per ZAP Docker Baseline documentation, standard exit codes:

| Exit | Packaged Baseline Meaning | Suggested Gate |
|---|---|---|
| **0** | Script completed, no rules reached WARN/FAIL | PASS for executed scan policy |
| **1** | At least one alert on a rule set to **FAIL** | FAIL/review per severity |
| **2** | WARN alerts present without FAIL | REVIEW; do not assume safe |
| **3** | Other script/scanner error | INCOMPLETE; fix scan |

**Easy pitfall:** default baseline marks alerts as **WARN**, so many serious flaws have no FAIL rule out of the box. For hard gates, supply a rule config file **managed on a trusted branch**, never editable by PRs into all `IGNORE`.

### 11.2. Example Baseline Rule Config

~~~text
# zap-rules.conf, managed by security owner.
# IDs are examples of common alerts; review per app.
90022 FAIL
10023 FAIL
10021 WARN
10020 WARN
~~~

This sample config illustrates **Application Error Disclosure (90022)**, **Information Disclosure - Debug Error Messages (10023)**, missing **`X-Content-Type-Options` (10021)**, and missing **`X-Frame-Options` (10020)**. Never build a policy solely from four rules; rule availability, SPA/API needs, and false positives depend on your ruleset. **Never let PRs alter the scan policy** when merge gates rely on its results.

Section 10's workflow did not mount a rule config, so defaults classify alerts as WARN and trigger REVIEW. To enforce hard rules, mount a **trusted** version-pinned config via **`-c`** inside the ZAP container.

## 12. ZAP Automation Framework: Scoped Scan Plans with Contexts and Reports

When you need deterministic control over URLs, exclusions, duration, and artifacts, use the **ZAP Automation Framework** instead of packaged baseline scripts alone. The plan below is a **passive-only sample** targeting Docker service **`http://app:8080`**.

~~~yaml
env:
  contexts:
    - name: pr-preview
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/admin/destructive.*"
        - "http://app:8080/api/v1/payments/live.*"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true
    maxDuration: 900

jobs:
  - type: spider
    parameters:
      context: pr-preview
      url: "http://app:8080"
      maxDuration: 2
      maxDepth: 3
      postForm: false
      processForm: false

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-json
      reportDir: "/zap/wrk"
      reportFile: "zap-preview.json"
      reportTitle: "PR Preview DAST"

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
~~~

**Meaning per ZAP documentation:**

- **`env.contexts.urls/includePaths/excludePaths`** define intended scope. Regexes must match exact URLs and do not replace network controls.
- **`spider`** here runs the traditional spider with bounded time and depth, disabling `postForm`/`processForm` to reduce form submissions; GETs can still mutate state in poorly built apps.
- **`passiveScan-wait`** drains the passive queue before reporting.
- **`report`** generates JSON with the **`traditional-json`** template in the mounted directory.
- **`exitStatus`** maps risk thresholds to exit status. **A ZAP High alert is not yet a confirmed vulnerability**, so triage remains required.
- This plan defines no **authentication**, so it cannot claim coverage of private routes. Add auth config or separate authenticated tests.
- **`maxDuration: 900`** under `env` is in seconds; `maxDuration` inside `spider` and `passiveScan-wait` is in **minutes**. Do not mix units.
- ZAP versions and add-ons vary; always validate plans with **`zap.sh -cmd -autocheck plan.yaml`** or equivalent checks before trusting execution.

### 12.1. Running the Automation Framework on a Docker Network

Assuming CI prepared **`dast-artifacts`** writable by ZAP's UID and copied a trusted **`zap-plan.yaml`**:

~~~bash
docker run --rm \
  --network "pr381r9021_default" \
  -v "$PWD/dast-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/wrk/zap-plan.yaml
~~~

**The plan file must exist inside the mounted directory** at **`/zap/wrk/zap-plan.yaml`**; if outside the volume, this fails. Real CI must copy a **trusted plan** into the working directory before running rather than letting PRs tamper with gate thresholds.

### 12.2. Regex Scope Matching Alone Is Insufficient

If the app returns a redirect or SSRF callback to an out-of-scope host, do not rely solely on regexes inside the plan. Scanner and preview networks require **DNS/egress allowlists**, firewalls, and fail-closed policies. When consuming broker-issued URLs, verify:

~~~text
scheme == expected (https for external preview)
hostname belongs to trusted preview domain
resource is owned by this repo/PR/run
port is approved
resolved destination/network allowed
redirect target remains allowed
no user-provided URL escapes scope
~~~

Never scan third-party domains simply because a test page links to them.

## 13. Creating Dedicated Fixture Data per PR

A reliable DAST environment needs **verifiable data**, never an empty DB:

| Fixture | Tenant A | Tenant B |
|---|---|---|
| Test viewer | `viewer-A` | `viewer-B` |
| Test admin | `admin-A` | `admin-B` |
| Invoice | `invoice-A-001` | `invoice-B-001` |
| Order | `order-A-001` | `order-B-001` |
| Marker | `A_ONLY_TEST` | `B_ONLY_TEST` |
| API token | run-scoped test token A | run-scoped test token B |
| Data class | No real PII | No real PII |

Explicit markers like `A_ONLY_TEST` reveal **BOLA**, because if A receives B's data against policy, that provides concrete evidence. Testing with nonexistent IDs yields 404s that prove nothing about authorization.

### 13.1. Ensuring Reproducibility and Idempotency When Seeding

Fixture seeding must:

- Run proper schemas/migrations.
- Record **`datasetVersion`**, e.g. **`dast-v1`**.
- Mutate only this run's preview DB.
- Be idempotent or fail loudly on unexpected re-runs.
- Assign explicit tenant ownership and grants.
- Create short-lived test users/credentials rather than reusing production SSO.
- Send zero emails/webhooks to real people.
- Clean up/revoke or expire alongside the environment.

### 13.2. Bidirectional Testing

~~~text
Positive:
  viewer-A -> GET invoice-A-001 -> 200 with A_ONLY_TEST
  viewer-B -> GET invoice-B-001 -> 200 with B_ONLY_TEST

Negative:
  viewer-A -> GET invoice-B-001 -> 403/404 by policy
  viewer-B -> GET invoice-A-001 -> 403/404 by policy

Write authorization:
  viewer-A -> PATCH invoice-B-001 -> denied
  DB state/version of invoice-B-001 remains unchanged
  no unauthorized queue/event is emitted
~~~

**ZAP does not infer cross-tenant permissions automatically.** Run custom integration tests or authenticated DAST flows asserting state. A `403` response is insufficient if the DB committed an unauthorized change anyway.

### 13.3. Environment Requirements for Active Scans

When authorized to run active SQLi/XSS/command-injection probes:

- **Synthetic database** with backup/rollback.
- Zero live external payment/email/webhook integrations.
- Mutable, easily resettable fixtures per test.
- Zero real customers, real partners, or production credentials.
- Network allowlist restricted strictly to test targets.
- Caps on request count/rate, active rules, concurrency, and duration.
- Owner approval for methodology and side-effect tolerances.
- Cleanup guaranteed even on scan errors or timeouts.

## 14. Authentication for ZAP: Working Login Does Not Equal Proper Permission Coverage

Many apps rely on private APIs, OAuth/OIDC, SPA session cookies, or JWTs. Meaningful DAST requires **authentication, session management, and verification** tailored to the preview.

### 14.1. Questions to Answer

1. Which fixtures or identity stubs create test users?
2. Is auth form-based, JSON API, browser-based, or token-based?
3. Are CSRF tokens, session cookies, and refresh flows handled accurately?
4. Are ZAP Context and auth verification endpoints configured?
5. Do test users A and B have distinct permissions?
6. Is ZAP reaching **private routes** or stuck on login/401?
7. Are credentials stored in a secrets store/ephemeral context and purged post-run?
8. Could callbacks/redirects/logins hit a production IdP?

### 14.2. Authentication Verification as a Gate Precondition

Pre-ZAP check:

~~~text
GET /api/v1/me as user-A -> 200, tenant-A
GET /api/v1/invoices/invoice-A-001 as A -> 200
GET /api/v1/invoices/invoice-B-001 as A -> denied

If all GET /api return 401:
  AUTH_INCOMPLETE, not PASS

If A can access B:
  Security regression FAIL, not merely a ZAP scan warning
~~~

In the ZAP Automation Framework, configure **browser/form/json** auth methods and verification indicators per docs. Never hardcode real tokens in plans or logs; inject test-only credentials at runtime and redact them. OAuth/OIDC tests need a preview identity provider or isolated test realm—never send logins to a production IdP.

### 14.3. Risk of Copying Sessions Across Runs

Never reuse session cookies/JWTs from earlier PRs: they may expire, bind to wrong tenants, leak in artifacts, or carry unintended access. Every preview run gets an **isolated session/cookie store**; never share ZAP home directories across PRs without strict sanitization.

## 15. Spider and DAST Scope: URL Paths Are Not Network Boundaries

A bounded DAST policy should separate:

- **Allowed host/port:** the app service on the preview network or exact preview domain.
- **Allowed methods:** `GET`/`HEAD`/`OPTIONS` for baseline where safe; `POST`/`PATCH` strictly on approved fixtures.
- **Allowed paths:** `/api`, `/docs`, `/login` on the preview; exclude destructive admin endpoints.
- **Excluded paths:** logout, payments/charges, account deletion, external callbacks, heavy exports.
- **Redirect policy:** never follow redirects outside the allowlist.
- **Max requests/time:** spider duration, depth, active scan strength/rule duration.
- **Authentication context:** users A/B and session management.
- **Egress:** scanner blocked from production/internal networks.
- **Data handling:** zero tokens/PII in unrestricted reports.
- **Ownership:** PR/run/environment controlled solely by its matching pipeline.

### 15.1. Why Path Exclusions Alone Are Not Enough

Out-of-scope endpoints can be triggered via redirects, links, alternate hostnames, embedded URLs, or backend actions initiated by the app. **Network-level isolation** is required as a hard backstop.

### 15.2. Preview Runtime SSRF Also Needs Bounds

Active DAST or URL-bearing fixtures can trigger **server-side outbound requests**. If the preview app has unrestricted Internet egress, tests can inadvertently hit external targets. Deploy **internal HTTP stubs** and egress-deny rules for the app; never probe cloud metadata, loopback, or internal production services.

## 16. APIs, SPAs, GraphQL, WebSockets, and Async Jobs

### 16.1. APIs from OpenAPI/GraphQL

Backend APIs rarely expose hyperlinks for spiders. Supply DAST with an **OpenAPI spec matching the exact build** or GraphQL schema plus matching importers and fixtures. Incomplete specs produce incomplete coverage; compare **scanned traffic vs route inventory**.

### 16.2. SPAs Need Appropriate Crawlers and Browser Logic

Traditional spiders miss JavaScript client-side routing. ZAP offers an **Ajax/Client Spider** depending on version/add-on; use it where permitted and budgeted, accounting for browser launch needs. Verify auth/session survives SPA navigation and token refreshes.

### 16.3. WebSockets and Server-Sent Events

Some flows use WebSockets/SSE or asynchronous payloads. Baseline spiders may miss them; add targeted tests and document coverage gaps. Never equate spidered HTTP URL counts with full protocol coverage.

### 16.4. Async Jobs and Callbacks

A `POST` returning **`202 Accepted`** may enqueue background work calling a test sink later. DAST must **poll job state and inspect side effects** rather than passing immediately on 202. Preview networks must provide authorized test callback sinks so workers never contact production.

### 16.5. SAST and DAST on the Same Code Ask Different Questions

CodeQL/Semgrep may flag source/sink SQLi, SSRF, or unsafe deserialization in PR code. Preview DAST checks runtime responses and guards. If DAST misses SQLi due to missing auth or passive-only rules, **the SAST alert still requires triage**. If DAST catches BOLA while SAST stays silent, there is no contradiction since business authorization sits beyond many static rules.

## 17. Kubernetes Previews: Namespaces, Quotas, RBAC, and Pod Security

For multi-microservice apps, heavy DB/queue dependencies, or production-like behavior, dedicate a namespace per PR/run. However, **only trusted platform controllers or preview brokers** may create/delete namespaces and bind policies. PR code runs as a **low-privilege workload**, never holding cluster management rights.

### 17.1. Namespaces Need Identity and Expiration

Example resource metadata written by a **trusted provisioner**:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pr-381-run9021
  labels:
    app.kubernetes.io/part-of: pr-preview
    preview.example.test/pr-number: "381"
    preview.example.test/run-id: "9021"
    preview.example.test/owner: orders-team
  annotations:
    preview.example.test/source-sha: "abc123-test"
    preview.example.test/expires-at: "2026-12-07T02:00:00Z"
~~~

**YAML sample only**—not executed here. Labels/annotations must be stamped by the platform broker after authorization; **never trust PR-supplied metadata**. Preview janitors must verify owner, run generation, and workflow state before deleting.

### 17.2. Resource Quotas

A **`ResourceQuota`** caps namespace usage:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-quota
  namespace: pr-381-run9021
spec:
  hard:
    pods: "12"
    requests.cpu: "2"
    requests.memory: "4Gi"
    limits.cpu: "4"
    limits.memory: "8Gi"
    persistentvolumeclaims: "2"
~~~

**`ResourceQuota` is not enough by itself**: pair it with **`LimitRange`**, admission policies / Pod Security, DB size limits, and storage quotas. If workloads omit requests/limits, scheduling or quota enforcement can fail unexpectedly; the pipeline should fail closed as `INCOMPLETE` when provisioning fails.

### 17.3. Least-Privilege ServiceAccounts and RBAC

- Grant app pods only needed Kubernetes API rights; most apps **need zero Kubernetes API access**.
- Set **`automountServiceAccountToken: false`** on pods needing no token.
- Only scanner/job controllers get read access to namespace status.
- Never bind **`cluster-admin`** to an application service account.
- Never mount kubeconfigs or cloud secrets into PR apps.
- Scope image pull secrets strictly to test registries with rotation.
- Never allow `hostPath`, privileged containers, `hostNetwork`, or `hostPID` for test convenience.

**A namespace does not block pods from hitting the Kubernetes API if their ServiceAccount holds broad RBAC.** Audit RBAC, Pod Security, and admission controls.

### 17.4. Compute Isolation

Enforce **`runAsNonRoot`, `readOnlyRootFilesystem`, `allowPrivilegeEscalation=false`, dropped capabilities, and `seccomp RuntimeDefault`** where compatible. For lower-trust PRs, dedicated sandbox clusters/node pools or stronger VM isolation may be warranted. Never treat a Kubernetes namespace as equivalent to an isolated VM.

## 18. NetworkPolicy: Start with Deny-All, Then Allow Exactly What Is Needed

A **`deny-all`** policy for the namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: pr-381-run9021
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

**This blocks all traffic** between app, DB, scanner, and DNS when enforced by the CNI without extra allow rules. It is only a **starting baseline**, not a working preview config. Platform teams must add explicit allow rules.

### 18.1. Typical Required Network Flows

| Flow | Allow? | Purpose |
|---|---|---|
| ZAP scanner → app service test port | Yes | Send DAST requests |
| App → DB service port | Yes | Business operations on fake data |
| App → email/payment/webhook stubs | Yes if sandboxed | Test workflows |
| App/runner → required DNS | Yes with explicit policy | Service discovery |
| App → production DB/IdP | **No** | Prevent real data/mutations |
| App → cloud metadata / internal admin | **No** | Mitigate SSRF/credential theft |
| ZAP → arbitrary Internet hosts | **No** | Prevent unauthorized scanning |
| Preview → Kubernetes API | Only if strictly needed + RBAC | Control plane |
| Scanner/report → artifact collector | Yes per allowlist | Store restricted evidence |

`NetworkPolicy` semantics depend on **CNI implementation and cloud routing**. A `NetworkPolicy` works only if the network plugin enforces it; test deny rules using a **fake test sink**, never production IPs or live cloud metadata.

### 18.2. DNS and Egress Often Forgotten

Applying `deny-all` without allowing `kube-dns`/resolvers triggers **`UnknownHost`** errors and leaves scanners visiting 0 URLs. Yet allowing DNS must not allow arbitrary IP egress; enforce policies on destination IPs and directions. For SSRF checks, egress-deny is a vital runtime control alongside DAST scope.

### 18.3. Public Ingress Is Optional, Not Default

A preview might expose a URL like:

~~~text
https://pr-381-run9021.preview.example.test
~~~

The **`.test`** domain is illustrative. Real previews require organization-owned domains, valid TLS, access controls, and strict expiration. Better for internal DAST is running the scanner inside the cluster/network with **zero public ingress** unless human browser review is needed.

If public URLs are exposed for reviewers, enforce authentication, IP allowlists where practical, zero production cookies/SSO sessions, and proper CDN/cache/header behavior. **Ephemeral public environments remain real attack surfaces** until torn down.

## 19. Trusted Provisioner: Never Hand Kubeconfig to PR Build Jobs

A secure architecture splits responsibilities across two sides:

~~~mermaid
sequenceDiagram
    participant PR as Untrusted PR build worker
    participant REG as Artifact registry
    participant BROKER as Trusted preview broker
    participant K8S as Sandbox cluster
    participant ZAP as DAST worker
    PR->>REG: Push/submit isolated test image by digest
    PR->>BROKER: Request preview via restricted signed claims
    BROKER->>BROKER: Check repo, PR, SHA, digest, TTL, permissions
    BROKER->>K8S: Create namespace + deny/quotas + deploy
    K8S-->>BROKER: Ready app service / generation
    BROKER-->>ZAP: Approved target and scoped test identity
    ZAP->>K8S: Bounded HTTP tests
    ZAP-->>BROKER: Sanitized report + coverage
    BROKER->>K8S: Delete exact owned generation
    BROKER-->>PR: Gate status for this SHA
~~~

**Design principle:** PR workers can request previews, yet **must never choose cloud roles, arbitrary namespaces, target URLs, or infinite lifetimes**. The trusted broker enforces:

- Which repos/actors may request previews.
- Required branch protection/approvals before deploying untrusted builds.
- Matching SHA and immutable image digest for the run.
- Allowed compute, network, storage, DNS, and test auth profiles.
- Maximum TTL, concurrent previews, and team quotas.
- That a PR run can tear down only its own environment generation.
- Auditing and post-run credential revocation.

### 19.1. OIDC and Least Privilege

With cloud OIDC, trust policies should constrain **issuer, audience, repository/workflow/branch/environment/subject claims** per provider support. OIDC tokens are not “automatically safe” if bound to a `cluster-admin` role or overly broad claims. PR code must never receive cloud roles simply because a workflow enables **`id-token: write`**.

Better separation lets a **trusted controller** accept requests and deploy into sandboxes under policy, while PR jobs hold zero permanent cloud secrets or broad tokens.

### 19.2. Artifacts Are Untrusted Inputs Too

A PR image digest can contain arbitrary code; matching build provenance proves which run built it, not that the code is benign. Artifacts from **`workflow_run`** or external contributors must never execute on privileged runners holding secrets. Provenance/attestation identifies **which artifact came from which source/workflow**, complementing rather than replacing code reviews, sandboxes, and policy gates.

### 19.3. Intentionally Avoiding `pull_request_target` as a Deploy Recipe

GitHub advises against **checking out and running untrusted PR code** inside high-privilege events like **`pull_request_target`**; `workflow_run` similarly requires caution with untrusted artifacts. When privileged events are necessary, restrict them to **handling validated metadata only**, never executing PR shell/build scripts in the same trust context. External forks need explicit approvals and dedicated sandboxes.

## 20. Cleanup Is Part of Quality Criteria, Not Optional

There are at least four cleanup moments:

1. **After PASS:** once reports and gates complete, destroy resources.
2. **After FAIL/REVIEW:** save evidence then destroy; never leave vulnerable apps exposed indefinitely.
3. **On PR update / run cancel:** mark older generation stale and delete exact older resources.
4. **On PR close/merge or workflow crash:** close webhooks and TTL janitors sweep leftovers.

### 20.1. Local Compose Cleanup

~~~bash
# COMPOSE_PROJECT_NAME bound to exact PR/run identity.
docker compose -f compose.preview.yml \
  down -v --remove-orphans
~~~

Limit: if killed before that step or the runner dies, **`down` never runs**. On hosted disposable runners, local resources vanish with the VM, yet that never cleans up **cloud DBs, S3 buckets, namespaces, DNS records, or load balancers**.

### 20.2. Remote Kubernetes Cleanup

Pseudocode for the **trusted controller**, not permissions granted to PR code:

~~~text
cleanup(environmentId, expectedOwner, expectedGeneration):
  record = inventory.lookup(environmentId)

  assert record.owner == expectedOwner
  assert record.generation == expectedGeneration
  assert record.type == "PR_PREVIEW"
  assert record.deletionAuthorized
  assert not inventory.hasNewerActiveGenerationAtSameName()

  revokeTemporaryAccess(record)
  disablePublicRouting(record)

  deleteNamespacedResources(record.namespace)
  deleteNamespace(record.namespace)

  verifyNoCloudLoadBalancerOrPVCLeaks(record)
  markDeletedOnlyWhenVerified()
~~~

**Never run `kubectl delete namespace` on a string interpolated directly from PR titles/branches.** Never delete a newer namespace when an older run cancels. Namespace deletion can lag due to finalizers, PVCs/volumes, or external controllers; never strip finalizers blindly just to mark `DONE`.

### 20.3. TTL Janitor / Reconciler

A reliable scheduled janitor (running independently of GitHub jobs) should:

- Scan inventory of **preview resources bearing broker-issued owner labels**.
- Inspect **`expiresAt`, job state, last heartbeat, and generation**.
- Verify ownership before deleting; never touch non-preview resources.
- Revoke tokens/secrets and disable routes/ingress before or alongside deletion.
- Clean DBs/PVCs/object storage/log endpoints per retention policy.
- Emit audit event **`CLEANED_BY_TTL`** and alert on lingering leaks.
- Guard against clock skew, API outages, duplicate deletes, and races.
- Apply rate limits and retry backoff so inventory faults never trigger mass deletions.

**Kubernetes Job `TTLAfterFinished` does not delete Deployments, namespaces, DNS, external DBs, or storage.** You need a dedicated controller/lifecycle manager.

## 21. PR Closed Events, Cancellations, and Out-of-Order Events

### 21.1. PR Opened/Synchronize

- Verify PR trust policy.
- Resolve source/merge SHA to build.
- Allocate a new generation if using per-run environments.
- If using stable per-PR URLs, lock by generation and never overwrite mid-scan.
- Stamp scan reports with the exact source SHA.

### 21.2. PR Closed/Merged

- Trusted workflow receives PR-closed event and validates repository/PR number.
- Locate all generations belonging to that PR in inventory.
- Tear down only resources with **verified ownership** and no active approved review sessions.
- Revoke preview test identities/credentials and purge DNS/ingress/storage per retention.
- Never check out/execute PR code in privileged cleanup workflows.

### 21.3. Mid-Scan Cancellation

`cancel-in-progress` cuts wasted compute on stale commits yet **does not guarantee `always` cleanup executes**. Pair it with an **infrastructure janitor**, and ensure gates never apply stale reports to the new PR SHA.

### 21.4. Scan Results Arriving After PR Advances

A callback from scanner run A arriving after the PR moved to commit B must be handled as:

~~~text
scanRunId = A
sourceSha = SHA-A
currentPrHead = SHA-B

Decision:
  report A is retained as historical evidence
  NOT accepted as DAST PASS for SHA-B
  B needs its own scan or approved reuse criteria
~~~

Never post a generic “DAST PASS” lacking source SHA and target build. On shared PR previews, enforce that **deployed generation and scanner generation** stay locked throughout the scan.

## 22. Security Quality Gate: PASS Differs from Scan Completion and Accepted Risk

| Status | Evidence | Action |
|---|---|---|
| **PASS** | Build/health/seed/auth/DAST all succeeded; assertions passed | Allow proceeding per policy |
| **FAIL** | Confirmed security regression or evidence-backed blocking rule | Block merge/release |
| **REVIEW** | Suspicious alerts, inconclusive findings, or new warnings | AppSec triage |
| **INCOMPLETE** | Provision, login, ZAP, runner, or report job failed | Never mark PASS |
| **COVERAGE_GAP** | Protected routes, role B, SPA, or async untested | Add tests; consider gating |
| **SKIPPED_BY_POLICY** | Fork PR disallowed from preview DAST | Never describe as PASS |
| **BLOCKED_BY_SCOPE** | Unauthorized endpoint or target | Do not blindly open network |
| **RISK_ACCEPTED** | Real risk accepted by owner/approver with expiry | Track exception |
| **CLEANUP_FAILED** | Preview resources persist post-scan | Escalate to platform and janitor |

**“ZAP exit code 0” only reflects rules and traffic ZAP actually processed**—not that every API or vulnerability was tested. Gates must evaluate **health, auth, scope, route coverage, scanner status, and target build**.

### 22.1. Threshold Evaluation Matrix

| Condition | Suggested Gate |
|---|---|
| Scanner crashed, no report | `INCOMPLETE` / block |
| ZAP saw 0 URLs or only login | `COVERAGE_GAP` / block |
| New High alert unreviewed | `REVIEW`; may block pending review |
| Confirmed cross-tenant data exposure | `FAIL` |
| Policy-controlled informational finding | Can `PASS` after ruleset review |
| Existing finding with unexpired risk acceptance | `PASS` with recorded exception; never call fixed |
| Expired risk acceptance | Block/review per policy |
| SAST CodeQL extraction failed | `INCOMPLETE`, independent of DAST |
| App smoke tests failed | Functional `INCOMPLETE`/`FAIL`; skip fake DAST |
| Cloud cleanup failed | Platform incident/task; never pretend destroyed |
| Run B SHA differs from report A | `STALE_RESULT`; must rescan |

### 22.2. Never Use Alert Count as the Sole Metric

A PR with 12 Low warnings on static assets is far less serious than one **confirmed BOLA** flaw. Conversely, 0 alerts after ZAP spidered only `/login` is meaningless. Use **owned thresholds**, confidence, data classification, exploitability, and regression tests instead of weakening rules when fixes feel inconvenient.

### 22.3. Novelty and History of Findings

- Store canonical alert fingerprints keyed by rule, endpoint, parameter, and affected build.
- **Never auto-dismiss pre-existing findings**; the PR may have made them more reachable.
- Separate new / regressed / known / fixed / false positive / risk-accepted.
- Compare against baselines only when **scope, auth coverage, ruleset, and environment are comparable**; note ruleset changes explicitly.
- Tool Risk and Confidence are input metadata; **`CONFIRMED`** requires reviewed evidence.

## 23. Reports and Sensitive Data in ZAP Artifacts

ZAP reports and logs can expose:

- Request/response URLs, query parameters, cookies, or header values.
- Test account/session IDs and tokens.
- Fixture payloads and user/tenant markers.
- Redirect targets and internal service hostnames.
- Exception stack traces, debug paths, and configuration hints.
- Even greater detail when templates include full requests/responses.

**Never upload raw artifacts publicly.** Even in labs free of real PII, treat reports as **sensitive by default**. Pick minimal templates, redact, restrict access, and enforce short retention.

### 23.1. Minimum Evidence Required for Triage

~~~text
repo / PR number / head SHA / build digest
previewEnvironmentId / generation / TTL
ZAP image digest and addons/rule policy version
scanRunId / UTC timestamps / target scope
authenticated users / role coverage, without passwords
number of URLs and methods exercised
alerts: rule ID, risk, confidence, location, sanitized evidence
scanner exit and reason
health/seed/auth preconditions
false positives / confirmed / coverage gaps
owner / due date / retest status
cleanup result + resource inventory audit
~~~

### 23.2. Artifacts Can Be Tampered With

Reports are produced by scanning a PR-built image, meaning the PR can influence filenames, response bodies, or logs. Never let untrusted contributors choose **artifact paths**, redirect report uploads to external URLs, or inject commands via report fields. Treat report contents as **untrusted data** when ingested into issue trackers, dashboards, parsers, or AI tools.

### 23.3. Retention and Secret Rotation

- Keep retention short enough for triage, e.g. **7 days in lab** (not a universal standard for every organization).
- Expire scanner test credentials after the run.
- Never write bearer tokens into public HTML/JSON reports.
- Mask logs and avoid echoing environment variables.
- If a real credential leaks, trigger proper rotation/incident workflows rather than merely deleting the artifact.
- Define who may download reports and who may dismiss findings.

## 24. Cost, Quotas, and Multi-PR Concurrency

20 concurrent PRs spin up 20 app instances, DB volumes, scanner containers, ingress routes, and report sets. Cost and resource exhaustion are **security and reliability problems**, not merely financial ones.

### 24.1. Estimating Resource Budgets

A rough sketch:

~~~text
ConcurrentRuns <= approved concurrency limit

CPU_budget ≈ concurrent previews × CPU per app+DB
            + concurrent ZAP jobs × CPU per ZAP

Storage_budget ≈ DB test volume + logs + ZAP reports
                 + retained images/artifacts

Network_budget ≈ bounded spider/active requests
                 + app-to-stub traffic
~~~

This is a **capacity estimate**, not a default limit. Measure actual CPU, memory, disk, request counts, and cleanup times via metrics.

### 24.2. Safe Cost-Reduction Policies

- Run SAST/fast tests first; provision previews only once they pass or per policy.
- Restrict active DAST to selected PRs while running baseline/passive on eligible PRs.
- Pull cached base images only from **trusted sources**, preventing cache poisoning by untrusted PRs.
- Cap concurrent previews per repo/team and across the cluster.
- Cap scanner duration, threads, request rates, and routes.
- Auto-destroy idle previews rather than keeping DBs alive indefinitely.
- Keep fake datasets lean yet sufficient for A/B authorization assertions.
- Run **nightly deeper DAST** for broad coverage instead of multi-hour scans on every PR.
- Never strip critical rules just for speed without logging coverage gaps.

### 24.3. Quota Exhaustion Must Have an Explicit Status

If the cluster hits quota or the DB fails to start, report **`PROVISION_INCOMPLETE`**. Never turn resource failures into “DAST 0 vulnerabilities” or `PASS`. Emit capacity alerts to distinguish product defects from test-environment outages.

## 25. Hardening CI When Dockerfiles and Compose YAML Are PR Code

A subtle detail in Section 10: **`compose.preview.yml` and `Dockerfile` are checked out from the PR**. Anyone able to edit the PR can alter build scripts, add container mounts, change networks, swap seed commands, or redirect targets. Being same-repo is not proof those edits passed security review.

### 25.1. Controlling PR-Editable Execution Configs

| PR-Editable Asset | Risk | Countermeasure |
|---|---|---|
| **Dockerfile** | Build steps execute code with build context | Secretless ephemeral runners, build sandboxes, `.dockerignore` |
| **`compose.preview.yml`** | Privileged/host mounts, altered networks, extra services | Trusted Compose profiles or policy validation pre-run |
| **CI workflow YAML** | Alters permissions, skips checks, swaps targets | Branch protection, CODEOWNERS review, org policies |
| **ZAP plan/rules config** | Widens scope, disables rules, unauthorized active scans | Load policies from trusted branches/sources |
| **Test fixtures/seed scripts** | Corrupts data, contacts external services | Isolated DB/network, test-only stubs |
| **Artifact/report filenames** | Path traversal/overwrite or wrong upload | Pipeline-controlled fixed paths |
| **PR metadata** | Shell injection if titles/branches hit commands | Trusted numeric IDs, quoted arguments |
| **Built image** | Arbitrary runtime code, network/secret exfil | Isolated runtime, zero prod credentials |

**Key operational takeaway:** the sample workflow uses disposable runners with zero production secrets, yet **Docker is not a hostile-code sandbox for external contributors**. In lower-trust environments, enforce:

1. Trusted workflows/Compose manifests managed on protected branches.
2. Dedicated build workers lacking unnecessary cloud/registry-write privileges.
3. Container/image policies blocking privileged containers, `hostPath`/`docker.sock`, host networking, and root credentials.
4. Attestation/digest and source SHA checks before trusted broker deployment.
5. Cluster/namespace sandboxes with egress-deny, quotas, and Pod Security.
6. Independent trusted gates so PRs cannot disable entire scanners.
7. Human approval for higher-privilege previews or active DAST.

### 25.2. Checkouts Should Not Leave Credentials in Build Contexts

The sample workflow passes **`persist-credentials: false`** to `actions/checkout`, preventing GitHub auth tokens from sitting inside checkout configs for later steps; meanwhile **`.dockerignore`** should exclude `.git`, local tokens, credentials, and stray artifacts from the Docker build context. No single flag makes things safe if the PR runner itself still holds access to secrets or broad tokens.

### 25.3. Allow Scanners to Target Approved Endpoints Only

Targets are defined in **trusted policy**, never pulled straight from PRs:

~~~text
environmentId = broker-issued identity
target = exact internal service name "http://app:8080"
allowedHost = app
allowedPort = 8080
allowedNetwork = preview-only network
allowedProtocol = http in isolated lab
allowedPaths = approved test routes
maxScanDuration = configured by security policy
~~~

When using Kubernetes/preview domains, the broker returns a validated URL under an organization domain. Never let contributors supply **arbitrary URLs** as DAST targets, turning CI into a scanner aimed at unauthorized assets.

## 26. Debugging Preview Failures Without Misreading Scanner Results

### 26.1. Symptom and Verification Table

| Symptom | Common Cause | Right Conclusion |
|---|---|---|
| Compose `up` stalls unhealthy | Healthcheck uses `curl` absent from image; DB migrations unfinished | `DEPLOY`/`READY_INCOMPLETE` |
| App returns 200 `/health` yet API 503 | Liveness ignores DB/queue readiness | `INCOMPLETE` |
| ZAP cannot resolve `app` | Scanner not on Compose network or DNS blocked | `SCAN_INCOMPLETE` |
| ZAP sees 0 URLs | Wrong base URL, empty app, blocked auth | `COVERAGE_GAP` |
| ZAP sees only `/login` | Missing or expired cookie/token | `AUTH_INCOMPLETE` |
| ZAP report not created | Mounted folder unwritable by scanner UID | `REPORT_INCOMPLETE` |
| ZAP exits 3 | Tool/config/network/system error | `SCAN_INCOMPLETE` |
| Baseline exits 2 | Untriaged `WARN` alerts | `REVIEW` |
| Full scan corrupts record state | Active rules or crawler caused side effects | `TEST_SAFETY_FAILURE` |
| Timeout while app still deploying | Readiness gate too early or queue lag | `INCOMPLETE` |
| Image SHA mismatches PR | Stale preview / reused tag | `STALE_RESULT` |
| Test token hits production IdP | Auth config points to wrong environment | `POLICY_BLOCKED`; assess impact |
| Preview DB holds real data | Data isolation failed | `STOP`/`INCIDENT` per policy |
| PR closed yet ingress stays up | Missed cleanup event or janitor fault | `CLEANUP_FAILED` |
| Namespace stuck deleting | Finalizers, PVCs, external LBs | `CLEANUP_PENDING` + platform ticket |
| ZAP logs many 5xx with unseeded DB | Setup noise | Fix preconditions and rescan |
| Zero ZAP findings yet CodeQL flags SQLi | Passive/unauth DAST lacked coverage | Keep SAST triage open |
| Two PRs scan the same URL | Reused env ID / race | `INVALID_TARGET`/`STALE_RESULT` |
| Artifacts leak secrets | Report/log redaction failed | Security incident handling / rotation if needed |

### 26.2. Ordered Diagnostic Steps

1. Check **run ID, source SHA, image digest, and environment ID**.
2. Check policy: was this PR event allowed to provision/scan?
3. Check provisioning/cluster/Compose health; never run DAST before `READY`.
4. Check seed markers, DB tenant A/B, ownership, and expected business responses.
5. Check scanner network reachability to the **exact internal host**.
6. Check ZAP context, auth verification, and route inventory.
7. Check scanner process status, warnings/errors, and report files.
8. Check business side effects from issued requests.
9. Check cleanup status and environment expiration.
10. Classify root cause as **test infrastructure, scanner config, or application vulnerability**.

Never “fix” errors by opening Internet egress, disabling auth, deleting all `NetworkPolicies`, or slapping **`continue-on-error`** onto the whole pipeline. Those yield pretty reports while real attack surfaces go untested.

### 26.3. Decision Diagram When ZAP Reports Zero Alerts

~~~mermaid
flowchart TD
    A["ZAP report: zero alerts"] --> B{"Scanner process success?"}
    B -- "No" --> I["INCOMPLETE"]
    B -- "Yes" --> C{"Target health/seed success?"}
    C -- "No" --> I
    C -- "Yes" --> D{"Authenticated routes and roles covered?"}
    D -- "No" --> G["COVERAGE_GAP"]
    D -- "Yes" --> E{"Required rules and tests executed?"}
    E -- "No" --> G
    E -- "Yes" --> F["PASS only for tested policy/scope"]
~~~

**“Pass for tested scope” does not imply zero vulnerabilities outside scope.**

## 27. Security Testing Matrix for Per-PR Preview Pipelines

Each case in this matrix requires **building fixtures and verifying outcomes**, never hitting production URLs or running live destructive commands.

| Case ID | Scenario | Expected |
|---|---|---|
| PR01 | Same-repo PR permitted by policy | Preview created per run |
| PR02 | Unapproved fork PR | `SKIPPED_BY_POLICY`, zero secret leaks |
| PR03 | PR title/branch has special characters | Zero effect on namespaces/shell args |
| PR04 | Commit A updated to B | Report A cannot `PASS` for B |
| PR05 | Two PRs run concurrently | Isolated DBs, networks, DNS, and reports |
| PR06 | Two runs of one PR; older canceled | Older run does not delete newer generation |
| PR07 | Image tag reused | Digest/SHA mismatch detected |
| PR08 | Compose app health fails | Scan skipped, `INCOMPLETE` |
| PR09 | DB migration fails | Scan halted; clean diagnostics kept |
| PR10 | Fixture seeding fails | Login/empty DB never counted as coverage |
| PR11 | User A reads resource A | 200 matching fixture |
| PR12 | User A reads resource B | Denied, zero data leak |
| PR13 | User B reads resource A | Denied, zero data leak |
| PR14 | Anonymous hits private API | 401/403 per contract, zero data leak |
| PR15 | ZAP sees only login route | `COVERAGE_GAP` |
| PR16 | Scanner URL swapped out of scope | Blocked by trusted target validation |
| PR17 | Preview app attempts egress to denied test sink | Network policy blocks with audit log |
| PR18 | ZAP spider hits destructive test route | Route excluded / traffic blocked |
| PR19 | Baseline emits `WARN` alerts | `REVIEW` per policy |
| PR20 | Baseline triggers `FAIL` rule | `FAIL` per policy |
| PR21 | ZAP process errors / exits 3 | `INCOMPLETE` |
| PR22 | ZAP 0 findings yet 0 URLs | `COVERAGE_GAP`, not `PASS` |
| PR23 | Report file unwritable | `REPORT_INCOMPLETE` |
| PR24 | Artifacts contain test credentials | Redaction/ACL/retention enforced |
| PR25 | Scan canceled mid-run | TTL janitor sweeps remote resources |
| PR26 | PR closed while preview running | Authorized cleanup for exact owner |
| PR27 | Run A cleanup sees namespace B | Does not delete B |
| PR28 | Namespace stuck on finalizer | `CLEANUP_PENDING` and alert |
| PR29 | Pod/storage quota exceeded | Provision fails without privilege escalation |
| PR30 | Scanner rule pack altered in PR | Trusted policy not bypassed |
| PR31 | ZAP active profile requested | Approval/scope/rate enforced |
| PR32 | Callback test tries sending prod email | Stub catches it; zero real mail sent |
| PR33 | SPA routes visible only post-JS | Log coverage gap or use proper crawler |
| PR34 | POST returns 202, worker fails | Async job state and side effects checked |
| PR35 | Public gateway differs from internal HTTP | Separate ingress/TLS test executed |
| PR36 | Semgrep/CodeQL job skipped/failed | `SAST_INCOMPLETE`, never 0 alerts |
| PR37 | Fix merged yet preview holds old artifact | Issue remains open |
| PR38 | Test tenant B missing | Negative authz result invalid |
| PR39 | Recovery test after ZAP crash | Partial artifacts saved safely; cleanup runs |
| PR40 | Expired risk acceptance | Gate blocks/reviews per policy |

### 27.1. Do Not Run Every Case with ZAP

**PR01–PR10, PR23–PR30** are largely **pipeline/platform contract tests**, not active DAST. **PR11–PR14, PR38** belong to security/authorization integration tests. **PR19–PR22** test scanner/gate logic. **PR31–PR35** cover specialized behaviors. A system relying solely on ZAP cannot cover this entire matrix.

### 27.2. Failure-Injection Tests Must Use Sandboxes

Cancellation and failure-injection tests belong only on preview test clusters and non-production jobs. Never kill random CI runners or delete real namespaces to test janitors. In labs, unit-test cleanup policies against synthetic run IDs and mock inventories first before testing in a live sandbox preview.

## 28. False Positives, False Negatives, and Coverage Gaps

### 28.1. Common False Positives

- ZAP flags cookies missing `Secure` in an **HTTP-only internal lab**, while production ingress applies TLS cookie policies; verify at the edge before scoring severity.
- ZAP flags missing `X-Frame-Options` on a JSON API rendering no HTML; evaluate content type and CSP `frame-ancestors`.
- Spider sees login POST errors before fixtures finish seeding and flags an app flaw.
- App intentionally returns 404 to hide resource B, and the scanner flags missing functionality.
- A WAF returns 403 per policy while the tool flags an unexpected response.
- HTML report/docs pages contain sample stack traces mistaken for live exceptions.
- Duplicate alerts on one route across multiple test users; correlate while preserving contexts.
- Preview settings intentionally tuned for fake environments; verify whether they impact production validity.

**False positives require evidence**, not “the scanner is noisy”. Scope rule filters tightly by fingerprint with a reviewer and review expiration.

### 28.2. False Negatives and Coverage Gaps

- ZAP lacked auth and never entered protected routes.
- API spec omitted the PR's new endpoint.
- Crawler missed SPA client-side routes.
- Active SQLi/XSS rules did not run in baseline mode.
- Insufficient wait window for workers/OAST callbacks.
- Test data lacked tenant B or proper ownership records.
- Production uses CDN/TLS/gateways absent from internal previews.
- Network policy blocked callback collectors, hiding signals.
- Scanner images/rulesets drifted between runs.
- Workflow conditions skipped jobs without flagging incomplete status.
- Scripts masked `WARN` or tool errors with exit 0.
- Reports from an earlier commit got attached to a new commit.

Zero alerts means only **nothing detected in executed traffic/rules**. Measure coverage by endpoints, roles, methods, source SHA, and constraints—not spidered URL counts.

### 28.3. Cross-Referencing Semgrep and CodeQL

| Signal | Action |
|---|---|
| CodeQL flags SQLi; ZAP baseline silent | Passive baseline does not test active SQLi; review code and run authorized tests |
| Semgrep flags SSRF in worker; ZAP sees no callback | Check worker startup, egress, OAST scope/collector health |
| ZAP catches BOLA via A/B tests; SAST silent | File issue from runtime evidence; static rules struggle with business authz |
| SAST flags hardcoded test fixture secret | Confirm secret is synthetic and excluded from production artifacts |
| ZAP catches error disclosure only via ingress | Engage platform/gateway owner, not only app controllers |
| Both tools flag one root cause | Deduplicate per instance while retaining provenance |
| Scanner succeeds yet app smoke tests FAIL | Never mark DAST PASS; environment is invalid |

**Effective CI/CD correlates multi-layer evidence rather than expecting every tool to emit identical alerts.**

## 29. Observability, Auditing, and Metrics for Operating Previews

One PR preview spawns dozens of containers/pods, retries, and multiple reports. Without correlation, reviewers cannot tell which build produced which finding or which environments leaked.

### 29.1. Minimum Correlation Chain

~~~text
repository -> PR number
            -> head/merge SHA
            -> run ID and attempt
            -> image digest
            -> preview environment ID / generation
            -> deployment record
            -> fixture dataset version
            -> auth test user/role
            -> ZAP scan run ID / rule policy version
            -> report artifact ID
            -> gate decision / reviewer
            -> cleanup inventory event
~~~

Log UTC timestamps and trace IDs across application, gateway, scanner, and broker layers. Never log tokens, raw cookies, passwords, or real tenant data. Validate client-supplied request IDs to prevent log injection or spoofing.

### 29.2. Key Metrics

| Metric | Meaning | Interpretation Pitfall |
|---|---|---|
| **Preview provisioning success** | % runs provisioned and ready | Running containers do not prove readiness |
| **Time to first READY** | Latency from PR event to app readiness | Do not count build while ignoring seed/auth |
| **DAST completion rate** | % ZAP jobs finishing cleanly | 0 alerts does not equal coverage |
| **Authenticated route coverage** | Scoped routes tested with valid roles | 401 responses do not count as tested |
| **Role/tenant scenario coverage** | A/A, B/B, A/B, and write controls tested | 404 on nonexistent IDs fakes negative PASS |
| **Scan warning triage latency** | Time to resolve WARN/new alerts | Bulk dismissals fake clean metrics |
| **Confirmed regressions caught** | Broken security fixes blocked pre-merge | Requires verified case definitions |
| **Mean preview lifetime** | Resource consumption window | Fast runs with unfinished cleanup |
| **Orphan resource count** | Previews past TTL / failed cleanup | Never omit from reports |
| **Time to cleanup** | Done/cancel until verified destroyed | Delete API accepted does not equal gone |
| **Report redaction compliance** | Artifacts protected and sanitized | No raw logs does not guarantee clean HTML |
| **SAST+DAST gate health** | % required jobs running completely | `continue-on-error` produces false greens |

### 29.3. Reference Formulas

~~~text
PreviewReadinessRate =
  count(previews satisfying health + seed + baseline assertions)
  --------------------------------------------------------------
  count(previews attempted in evaluated period)

AuthCoverageRate =
  count(required role-route pairs with valid positive/negative tests)
  ---------------------------------------------------------------
  count(required role-route pairs in scoped test plan)

CleanupSuccessRate =
  count(preview instances verified fully removed within TTL)
  ----------------------------------------------------------
  count(preview instances whose lifecycle ended)

DASTExecutionCompleteness =
  count(scans with valid target + auth + tool success + report)
  -----------------------------------------------------------
  count(required DAST runs)
~~~

Every denominator must define **scope, period, repositories, and exclusion policy**. Fork PRs skipped by trust policy must never silently inflate PASS counts.

## 30. End-to-End Walkthrough: PR #381 Adding an Invoice-View API

### 30.1. Context and Change

Hypothetical project **`orders-api`** adds an endpoint:

~~~text
GET /api/v1/invoices/{invoiceId}
Authentication: test session/JWT
Business policy:
  user in tenant A views only A's invoices
  user in tenant B views only B's invoices
  support role has explicit sharing grant when approved
~~~

PR **381** adds the controller and edits the authorization service. Semgrep/CodeQL run on source before building the preview; integration tests include two tenants. The team wants DAST to catch HTTP-layer, cookie, and session issues missed statically.

### 30.2. Expected Workflow

~~~mermaid
sequenceDiagram
    participant G as GitHub PR
    participant CI as CI runner
    participant APP as Ephemeral app
    participant DB as Test DB
    participant Z as ZAP scanner
    participant R as Report/Gate
    G->>CI: PR #381 updated (SHA-X)
    CI->>CI: SAST + build in low-trust runner
    CI->>APP: Provision isolated preview by run ID
    CI->>DB: Migrate + seed A/B fixtures
    CI->>APP: Verify readiness, image SHA
    CI->>APP: Authenticate as A/B test users
    CI->>Z: Approve target app only
    Z->>APP: Scoped spider/passive HTTP traffic
    Z-->>R: Alerts + scan coverage
    CI-->>R: A/B security regression assertions
    R-->>G: PASS/FAIL/REVIEW/INCOMPLETE for SHA-X
    CI->>APP: Destroy preview + revoke test identity
    CI->>DB: Delete test data/volume
~~~

### 30.3. Expected Positive/Negative Behavior

| Step | Identity | Request/Condition | Expected |
|---|---|---|---|
| T1 | A | `GET invoice-A1` | 200, marker A |
| T2 | B | `GET invoice-B1` | 200, marker B |
| T3 | A | `GET invoice-B1` | 403/404, no marker B |
| T4 | B | `GET invoice-A1` | 403/404, no marker A |
| T5 | Anonymous | `GET invoice-A1` | 401/challenge per contract |
| T6 | A viewer | `PATCH invoice-B1` | Denied, B unchanged |
| T7 | A | Cookie and error headers | Matches security contract |
| T8 | Scanner | Access destructive path | Not scanned |
| T9 | App worker | Outbound callback | Reaches preview fake sink only |
| T10 | Cleanup | PR scan ends | Deletes exact environment generation |

Never count T3/T4 as PASS if B1/A1 do not exist; require **positive baselines T1/T2**. If `PATCH` returns 403 yet mutates record B, **authorization tests FAIL** even if ZAP reports nothing.

### 30.4. Simulating Three Distinct Outcomes

**Scenario A — Proper DAST:** Build `SHA-X` READY, A/B fixtures verified, scanner reaches public and private APIs, alerts triaged, regressions T1–T10 pass; report **PASS within tested scope** and clean up.

**Scenario B — Unauthenticated scanner:** App READY, yet ZAP hits only `/login` and 401 on all private routes. Zero High alerts. Conclude **`AUTH_INCOMPLETE`/`COVERAGE_GAP`**, never `PASS`.

**Scenario C — Cross-tenant leak:** A retrieves `invoice-B1`. Even though passive ZAP misses BOLA, integration security tests fail (**`FAIL`**). Open a ticket, store redacted evidence, block release, and tear down the preview; never leave a vulnerable server exposed publicly for review.

### 30.5. Binding Reports to the Exact Commit

~~~text
findingId: SEC-PR381-001
prNumber: 381
sourceSha: SHA-X
imageDigest: DIGEST-X
previewEnvId: pr-381-run9021
scanner: ZAP baseline + scripted A/B assertions
observed: [sanitized actual evidence]
verdict: [confirmed/false-positive/inconclusive]
gate: FAIL
cleanup: DESTROYED_VERIFIED
~~~

If the PR receives **`SHA-Y`** afterward, this report remains historical evidence for **`SHA-X`**—it neither proves `SHA-Y` is secure nor deployed.

## 31. Scenario Exercises and Solutions

### Exercise A — Using PR Title as Namespace

**Scenario:** Pipeline embeds the full PR title as a namespace name and interpolates it into a shell command.

**Answer:** Broken trust boundary. PR titles are untrusted input and invalid naming identifiers. Use numeric PR ID + run ID, validate, quote args, and avoid `sh -c` with untrusted inputs.

### Exercise B — Fork PR Needing Cloud Secrets

**Scenario:** Team wants to switch to `pull_request_target` for deploy tokens, check out fork code, and run `npm install`.

**Answer:** Anti-pattern executing untrusted code alongside secrets. Use secretless `pull_request` workflows in sandboxes or a separate broker/approval flow; privileged workflows must never execute PR code.

### Exercise C — Container Running Yet ZAP Sees Only 503

**Scenario:** Docker Compose reports running, yet DB migrations are incomplete.

**Answer:** Readiness not met. Configure healthchecks, wait for DB/migrations/fixtures and smoke assertions before DAST. Record `INCOMPLETE` if not ready.

### Exercise D — ZAP Reports 0 Alerts Yet 0 URLs

**Scenario:** Scanner runs on the wrong network and fails to resolve `app`.

**Answer:** `SCAN_INCOMPLETE`, not `PASS`. Verify scanner joined the network, targeted the right service DNS, and passed healthchecks.

### Exercise E — 401 Across All Private Endpoints

**Scenario:** Test token expired; spider saw only `/login`.

**Answer:** `AUTH_INCOMPLETE`/`COVERAGE_GAP`. Provision test users and verify authentication rather than calling 0 findings safe.

### Exercise F — Warnings from ZAP Baseline

**Scenario:** Baseline exits 2, yet CI stays green due to `continue-on-error`.

**Answer:** Broken gate if untriaged. Capture exit codes, report `REVIEW` or block per policy, keep reports, and clean up.

### Exercise G — Does ZAP Baseline Send Active SQLi Payloads?

**Answer:** In packaged baseline mode, it spiders and runs passive rules without active SQLi checks. Use separate active/API scans when approved with fixtures and rate caps.

### Exercise H — Same-Repo PR Edits Compose to Mount Docker Socket

**Scenario:** Contributor modifies `compose.preview.yml` to add a privileged service.

**Answer:** Dangerous modification to PR execution config. Enforce trusted Compose profiles or admission/policy checks, disposable secretless runners, and zero Docker daemon/production privileges on runners.

### Exercise I — PR #381 Commit B Arrives While Run A Scans

**Scenario:** A shared-URL preview redeploys commit B mid-scan for A.

**Answer:** Results invalid/stale because the target changed mid-scan. Use per-run environments, generation locks, or rescan per exact SHA. Run A cleanup must never delete B.

### Exercise J — Namespace Deleted Yet LoadBalancer Still Billing

**Scenario:** Delete API accepted, yet external LB remains.

**Answer:** Cleanup unverified. Janitor must inspect PVCs/LBs/DNS/object stores and keep `cleanup pending`, never `DESTROYED`.

### Exercise K — DAST Wants to Follow Redirect to Public IdP

**Scenario:** Test login redirects to the production identity provider.

**Answer:** Block as out-of-scope; configure a test realm/identity stub and sandbox auth flow. Never open networks or scan unauthorized targets.

### Exercise L — App Fires Production Webhook During Active Scan

**Scenario:** A poorly designed GET triggers an external payment callback.

**Answer:** Stop tests, assess incident/safety impact, swap in stubs and egress-deny. Even passive spiders send requests.

### Exercise M — Namespace Has Default-Deny NetworkPolicy Yet Scanner Cannot Reach App

**Scenario:** Pods and Services are READY, yet traffic is dropped.

**Answer:** Deny-all is working as intended. Add explicit allow policies for **scanner-to-app** and app-to-DB/DNS using approved pod/namespace selectors instead of deleting the whole policy.

### Exercise N — GitHub Run Canceled Before Cleanup

**Scenario:** A remote preview remains active after run cancellation.

**Answer:** Use a trusted TTL janitor/reconciler keyed on owner/run labels and deadlines rather than relying solely on `if: always()`.

### Exercise O — Previous Run's Report Attached to Current PR

**Scenario:** Artifact labeled `pr-381` lacks a SHA while the PR received new commits.

**Answer:** Missing provenance. Bind `scanRunId`, source SHA, and image digest, accepting reports only for matching generations.

### Exercise P — DAST Emits Many HTTP-Only Warnings

**Scenario:** Internal scanner hits HTTP and flags cookies lacking `Secure`, while production enforces TLS at ingress.

**Answer:** Evaluate environmental impact on the alert, add TLS/ingress tests, and classify false positives/coverage accurately instead of blindly dismissing all cookie findings.

### Exercise Q — Image Has a Digest Yet Contains Untrusted PR Code

**Scenario:** Team argues an image digest proves safety enough to deploy via `cluster-admin`.

**Answer:** Digests identify bytes, not code safety. Sandboxes, trusted brokers/RBAC, policies, and approvals are still required.

### Exercise R — ZAP Saves JSON Report Containing Test Tokens

**Scenario:** Test tokens sit inside artifacts downloadable by external users.

**Answer:** Tokens remain credentials; tighten artifact ACLs, redact/revoke, audit exposure, adjust retention, and prevent public uploads.

### Exercise S — Test DB Too Small and Lacks Tenant B

**Scenario:** Tenant A endpoints always return 200; BOLA tests get skipped.

**Answer:** Seed A/B fixtures and verify ownership and negative controls. Otherwise record `COVERAGE_GAP`.

### Exercise T — One PR Leaves Multiple Previews Past TTL

**Scenario:** Environments spin up per commit without auto-teardown.

**Answer:** Enforce concurrency quotas, `expiresAt`, and an independent janitor; track orphan resources and costs on dashboards.

## 32. Self-Assessment Questions

**Q1.** Why create a preview environment per PR/run?

**Answer:** To test the exact build in an isolated runtime, collect clear evidence, and protect shared/production environments.

**Q2.** How do SAST and DAST differ in pipelines?

**Answer:** SAST reads source/builds for code paths; DAST interacts with a running app to observe HTTP/security behavior.

**Q3.** Is a ZAP Baseline scan completely passive in terms of traffic?

**Answer:** No. The baseline spider sends requests while alerts come from passive rules; evaluate side effects.

**Q4.** What does ZAP exit code 3 mean?

**Answer:** Another error in packaged scan execution; report `INCOMPLETE`.

**Q5.** Why is 0 alerts insufficient for `PASS`?

**Answer:** The scanner may have lacked auth, missed routes, skipped rules, or hit an unready target.

**Q6.** Does a Kubernetes namespace isolate networking and privileges by itself?

**Answer:** No. `NetworkPolicy` enforcement, RBAC, Pod Security, quotas, and defense-in-depth layers are required.

**Q7.** Why should fork PRs not run with privileged `pull_request_target` and secrets?

**Answer:** Fork code executes inside the privileged workflow and can exfiltrate tokens/secrets.

**Q8.** Why name previews by run ID instead of branch name?

**Answer:** Prevents collisions, command injection, stale state, and accidental cleanup.

**Q9.** When should active DAST be used?

**Answer:** When authorized in an isolated lab with fake data, request/rate caps, and rollback/cleanup.

**Q10.** When do A/B auth fixtures pass preconditions?

**Answer:** When A and B read their own resources, are denied cross-tenant access, and cause no unauthorized side effects.

**Q11.** Does a Docker Compose internal network protect the image build phase?

**Answer:** Not automatically. Builds and runners have separate trust and egress scopes that must be isolated too.

**Q12.** Is cleanup guaranteed to run after cancellation?

**Answer:** No. Use TTL janitors for remote resources and disposable runners locally.

**Q13.** Which identifiers should bind to every ZAP report?

**Answer:** Repo/PR, head/merge SHA, image digest, preview env ID, scan ID, ruleset version, and timestamps.

**Q14.** Why never take target URLs from PR comments?

**Answer:** It lets contributors point the scanner at unauthorized targets.

**Q15.** SAST flags SQLi yet ZAP Baseline reports nothing. What do you conclude?

**Answer:** No contradiction; baseline does not actively test SQLi, so pursue source review and authorized integration/DAST tests.

**Q16.** Should failed previews stay alive after ZAP FAIL for debugging?

**Answer:** Not by default. Save sanitized evidence and tear down; retain only with explicit approval, tight access controls, and strict TTL.

**Q17.** Does `TTLAfterFinished` on a Kubernetes Job clean up the whole namespace?

**Answer:** No. Namespaces, Deployments, storage, and DNS/LBs require a separate lifecycle controller.

**Q18.** What does a PR `PASS` prove?

**Answer:** Required checks completed and passed within that specific scope, build, roles, and ruleset; it does not prove zero vulnerabilities overall.

## 33. Implementation Checklist for Per-PR Preview DAST

### Permissions, Versions, and Sources

- [ ] Policies defined for same-repo PRs, fork PRs, manual approvals, and trusted branches.
- [ ] Never use `pull_request_target` to check out/run fork code with secrets.
- [ ] Never process untrusted `workflow_run` artifacts alongside privileged secrets.
- [ ] PR runs record PR number, source/merge SHA, run ID, and attempt.
- [ ] Built images carry digests/provenance mapped back to exact source.
- [ ] Minimal CI permissions; checkouts drop unneeded credentials.
- [ ] PR-supplied Dockerfiles/Compose/scan configs treated as untrusted with guards.
- [ ] Trusted DAST policies/rulesets cannot be weakened arbitrarily by PRs.
- [ ] Branch names, PR titles, and raw PR inputs never interpolated into shells or targets.

### Isolation and Provisioning

- [ ] Preview app, DB, queues, caches, and object stores isolated from production.
- [ ] Dedicated test users/tenants A/B and credentials; never production SSO.
- [ ] Zero production secrets in runtime, build logs, or workspaces.
- [ ] App and scanner egress constrained via network-layer allowlists.
- [ ] Scanner targets strictly broker/pipeline-verified hostnames and ports.
- [ ] Zero privileged app containers, `hostNetwork`, `hostPath`, or Docker socket mounts.
- [ ] Kubernetes quotas, limits, RBAC, Pod Security, and `NetworkPolicy` enforced where applicable.
- [ ] Preview DNS/TLS/ingress sit under organization domains with access controls.
- [ ] Every environment tracks owner, run generation, and `expiresAt`.
- [ ] Apps and scanners blocked from reaching cloud metadata or internal production.

### Readiness and Data

- [ ] Image digest matches the exact build under test.
- [ ] DB migrations and backing-service readiness complete.
- [ ] Healthchecks and business smoke endpoints pass.
- [ ] Seed scripts use fake data, are idempotent/isolated, and carry dataset versions.
- [ ] A/A and B/B positive controls pass; A/B and B/A negative controls hold.
- [ ] ZAP auth verified prior to scanning private routes.
- [ ] Write errors/side effects cross-checked against DB/queue state.
- [ ] Zero URLs or universal 401s never reported as DAST `PASS`.

### ZAP and Scan Quality

- [ ] Clear distinction between Baseline/passive, API Scan, and active/full scan.
- [ ] Spider depth/duration, allowed methods, and exclusions approved.
- [ ] Active scans require approval, data stubs, and rate/rollback controls.
- [ ] ZAP contexts and hostname/regex scopes accurate, backed by network egress controls.
- [ ] SPA, GraphQL/OpenAPI, WebSocket/async coverage tracked separately.
- [ ] Scanner/ruleset image versions/digests and `scanRunId` recorded.
- [ ] Exit codes 0/1/2/3 classified properly without swallowing tool errors.
- [ ] Reports contain sufficient evidence without leaking secrets/PII outside ACLs.
- [ ] False-positive/duplicate findings go through proper triage/review.
- [ ] Semgrep/CodeQL ran cleanly on exact code without skipping rules.
- [ ] Security regression tests cover BOLA, authz, and side effects.
- [ ] `PASS`/`FAIL`/`REVIEW`/`INCOMPLETE`/`COVERAGE_GAP` kept distinct.

### Lifecycle, Cleanup, and Cost

- [ ] DAST reports/artifacts saved safely prior to teardown.
- [ ] Cleanup runs after `PASS`, `FAIL`, `REVIEW`, and failed jobs wherever possible.
- [ ] Canceled runs and crashed runners covered beyond `always` hooks.
- [ ] Independent TTL janitor covers namespaces, DBs, PVCs, LBs, DNS, and secrets.
- [ ] Cleanup verifies exact owner/generation so newer runs are never deleted.
- [ ] Delete request accepted is not treated as resource destroyed.
- [ ] Concurrency, CPU, memory, storage, and bandwidth quotas capped.
- [ ] Metrics track scanner health, auth coverage, preview lifetimes, and orphan resources.
- [ ] PR close/merge/update drives audited lifecycle transitions.
- [ ] Findings do not auto-close on fix merge; retest against deployed exact version.
- [ ] Old results for SHA-A never pass SHA-B.
- [ ] All risk exceptions carry approver, expiration, and clear residual risk.

## References

- [GitHub Actions — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) — permission boundaries for untrusted fork PRs and privileged workflows.
- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) — least privilege, untrusted input, dependency caching, and artifact trust.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — permissions, concurrency, job conditions, and workflow behavior.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) — `pull_request`, `pull_request_target`, `workflow_run`, and closed events.
- [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — build provenance when needed.
- [Docker Compose — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — health checks, `up --wait`, `--wait-timeout`.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/) — service discovery and project networks.
- [OWASP ZAP — Docker Documentation](https://www.zaproxy.org/docs/docker/) — choosing packaged scans, targets, and container usage.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — time-limited spider, passive rules, exit codes 0/1/2/3.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — OpenAPI/GraphQL scanning, safe mode.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plans, jobs, `-autorun`, `-autocheck`.
- [OWASP ZAP — Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — contexts, include/exclude scope, variables, and runtime limits.
- [OWASP ZAP — Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — URL/depth/duration and form settings.
- [OWASP ZAP — Passive Scan Wait Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) — waiting for passive queues to finish.
- [OWASP ZAP — Report Job](https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/) — report templates and artifact files.
- [OWASP ZAP — Exit Status Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) — exit codes from alerts/risk policy.
- [OWASP ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — DAST scan authentication.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — namespace scoping and limits.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI-enforced ingress/egress allow/deny.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — compute and storage quotas.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — service account tokens.
- [Kubernetes — TTL Controller for Finished Resources](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — TTL applies only to finished Jobs.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope, evidence, and DAST methodology.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — SAST workflows and triage.

**Key takeaway:** Per-PR preview DAST is trustworthy only when **artifacts match exact source SHAs, environments are isolated with seeded fixtures, scanners have bounded privileges and scope, auth/coverage are verified, results are triaged, and resources actually clean up**. ZAP Baseline is a useful first step yet never replaces approved active DAST or security regression tests; Semgrep and CodeQL continue catching code paths DAST can miss. Always separate **`PASS`, `FAIL`, `REVIEW`, `INCOMPLETE`, and `COVERAGE_GAP`**; never use production secrets, never run untrusted PR code in privileged workflows, and never leave preview resources alive past expiration.
