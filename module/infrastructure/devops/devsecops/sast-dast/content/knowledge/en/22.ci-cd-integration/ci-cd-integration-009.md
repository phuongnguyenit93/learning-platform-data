# Handling Code from Untrusted Sources Without Granting Environment Secrets

## 1. Lesson Objectives

In DevSecOps, a pull request (PR) from an external branch, a new dependency, or an artifact submitted by an unapproved author can contain **untrusted** code. Even if the author claims to only edit a README, pipelines can still execute scripts inside `package.json`, `pom.xml`, `build.gradle`, Dockerfiles, or workflows, as well as build/test commands from PR content itself. If that job simultaneously holds permission to read secrets, publish images, or deploy to production, untrusted code crosses a **privilege boundary**.

Example: a training application repository runs a workflow executing Java tests on fork PRs. The team wants to inspect every contribution with **Semgrep, CodeQL**, and sometimes spin up previews scanned by **OWASP ZAP**. However, the runner is shared with the deployment workflow and exposes environment variables holding cloud keys, registry tokens, or OIDC permissions. A custom build command inside the PR can execute with rights the PR author should never hold. Masking secrets as `***` in runner logs does not stop a running process from reading the real values.

This lesson belongs to the **CI/CD Integration** chapter of the `DEVSECOPS_SAST_DAST` module. The goal is knowing how **to process and scan untrusted code without exposing environment credentials**, combining SAST analysis, DAST testing, and quality gates while distinguishing security bugs from canceled or under-covered scans.

### After This Lesson, Learners Can

1. Identify untrusted code/data sources across triggers, checkouts, builds, scanners, artifacts, and deployments.
2. Design a **two-trust-zone model**: analyzing PRs in secretless runners; releasing solely from approved code.
3. Explain risks of `pull_request_target`, `workflow_run`, default tokens, OIDC, shared runners, caches, and artifacts.
4. Configure least privilege for GitHub Actions and apply equivalent principles in GitLab/Jenkins.
5. Run Semgrep/CodeQL on untrusted code with bounded privileges; recognize when builds or custom tools execute code.
6. Run DAST/ZAP in isolated preview environments with synthetic data and zero production secrets.
7. Set promotion conditions from PR to build/deploy, verify provenance, and prevent artifact poisoning.
8. Handle alerts, scan health, coverage, exception branches, and audit evidence in CI/CD.

## 2. Threat Model: Source Code Is Also Untrusted Input

Beginners often think an “internal” repository means all files inside are safe. In reality, before review and policy enforcement, **the contents of a PR are contributor-controlled data**. That includes scripts, dependencies, tool config files, image build recipes, forged scanner output files, and sometimes workflow changes themselves.

### 2.1. Actors and Assets to Protect

| Component | Who Might Control It? | Assets to Protect |
|---|---|---|
| Fork PR | External contributor or compromised account | Repository secrets, runners, registries, deployments |
| Same-repo PR | Branch-access member, bot, or compromised account | Still requires branch protection and review |
| Build files | PR author editing `pom.xml`, Gradle plugins, npm scripts | Command execution rights on runners |
| Dependencies/actions | Upstream packages, third-party maintainers | Toolchain and artifact integrity |
| Scanner configs | PR editing rules/options or workflows | Correctness of security checks |
| Artifacts/caches | PR jobs writing shared outputs | Privileged jobs mistakenly consuming untrusted data |
| Runners | Job code calling shells, reading filesystems, networking | Tokens, hosts, Docker sockets, internal networks |
| Deploy credentials | Secret stores, tokens, OIDC cloud roles | Cloud resources, production, registries |
| Logs/reports | Pipelines and artifact viewers | Private data, keys, scan findings, metadata |

**Never assume:** “employee-created branch” = unconditionally trusted; “fork” = always malicious. This is **classification of trust levels and allowed privileges**, not judging people. Authorized accounts can still be compromised, and dependencies can be poisoned.

### 2.2. What Must Be Treated as Executable

| PR-Modified Input | When Can It Execute? | Risk Type |
|---|---|---|
| `package.json` | `npm install`/`npm test`, lifecycle scripts | Reading env vars, running commands, outbound requests |
| `pom.xml` / `build.gradle` | Maven/Gradle and build plugins/tasks | Executing build logic |
| `Makefile` / shell scripts | `make`, `bash ./ci.sh` | Full shell privileges of the job |
| Dockerfile | `RUN` instructions during image build | Executes inside build env; can affect caches/contexts |
| Test code | Test runner discovery/execution | Arbitrary code inside test process |
| Linter/scanner configs | Loading plugins, custom rules, or script callbacks | Tool-dependent; can load extra code |
| Archives | Job unpacking packages/results | Path traversal, symlinks, archive bombs |
| Webhooks/bodies/PR titles | Interpolated into shells or expressions | Shell injection or control-flow hijacking |

**Principle:** building/testing unapproved code is **executing untrusted input**. Danger does not sit solely in steps named `run` or `exec`; seemingly harmless steps like “install dependencies”, “build image”, or “generate docs” run plugins and scripts too.

### 2.3. Trust Boundary Diagram

```mermaid
flowchart TD
    A["Fork PR / unapproved branch"] --> B["Check metadata + scope"]
    B --> C["LOW TRUST RUNNER<br/>Zero repo/env secrets<br/>No deploy/OIDC rights"]
    C --> D["Bounded SAST / build / tests<br/>Logs + artifacts treated as untrusted"]
    D --> E["Results + provenance<br/>evidence only"]
    E --> F{"Review + policy gates<br/>and merge to protected branch?"}
    F -->|"Not yet"| G["Zero release privileges"]
    F -->|"Yes"| H["TRUSTED RELEASE JOB<br/>Checkout approved commit"]
    H --> I["Build/verify from provenance source<br/>Short-lived scoped credentials"]
    I --> J["Staging / production<br/>with separate approval"]
```

**Trust promotion is not merely renaming a job.** Release jobs must pull code/manifests from a **policy-approved commit**, never taking PR-modifiable scripts or artifacts and running them with production privileges.

## 3. What Constitutes Environment Secrets?

In CI/CD, a `secret` is more than env vars prefixed `SECRET_`. Any credential or capability granting access to sensitive assets requires control:

- **Repository/organization/environment secrets:** API keys, passwords, private keys, database credentials.
- **CI job tokens:** e.g., GitHub Actions `GITHUB_TOKEN` or another system's job token. Permissions vary by event, repo, and policy.
- **Cloud federation/OIDC:** jobs can request an OIDC token and exchange it for cloud credentials if trust policies are loose, even without long-lived keys.
- **Registry credentials:** pushing images/packages, publishing releases, or writing shared caches.
- **SSH deploy keys / service connections:** access to hosts and deployment environments.
- **Runner filesystem:** `~/.aws/credentials`, `~/.docker/config.json`, SSH agents, kubeconfigs, tokens stored in git remotes/helpers.
- **Docker sockets / Kubernetes service accounts:** often equivalent to high host/cluster privileges.
- **Inferred secrets:** tokens inside build artifacts, debug logs, signed URLs, metadata-service credentials, or IAM roles attached to runner VMs.

### 3.1. Masking Does Not Replace Access Control

Pipelines can mask secret strings in logs, yet processes can still:

- Read environment variables or config files.
- Exfiltrate data over HTTP/DNS if egress is open.
- Write credentials into artifacts or later step outputs.
- Spend tokens against APIs/cloud before logs even flush.

**Therefore, the primary control is never handing credentials to untrusted processes**, not merely enabling log masking/redaction. Still use masking on trusted-job logs, but never mistake it for a sandbox.

### 3.2. “Zero Secrets” Does Not Mean “Zero Privileges”

A job without `secrets.MY_KEY` can still:

- Hold a write-scoped `GITHUB_TOKEN` via `permissions` or org defaults.
- Hold `id-token: write` to mint OIDC tokens matching a broad cloud role.
- Run on a self-hosted runner carrying an IAM instance role.
- Read leftover secrets on persistent runners from earlier jobs.
- Reach internal services via VPN, VPC, or metadata endpoints.
- Abuse `docker.sock` to compromise the host.

Inspect **effective permissions** of jobs and runners, not merely whether `secrets:` appears in YAML.

## 4. Partitioning LOW TRUST and TRUSTED RELEASE

### 4.1. Privilege Matrix by Task

| Activity | Untrusted PR Code | Post-Merge on Protected Branch | Notes |
|---|---|---|---|
| Check out source to read/scan | Yes, on isolated runner | Yes | Do not persist credentials in checkout |
| Parse source and run Semgrep | Yes, with trusted tool/config | Yes | Cap resources; no arbitrary plugins |
| CodeQL analysis | Yes, if runner is secretless and build isolated | Yes | Java builds/extractors can run build code |
| Run PR tests | Yes, inside suitable sandbox | Yes | Tests can run arbitrary code |
| Build PR Dockerfile | Restricted environments only | Yes post-review | Zero secrets or sensitive host Docker sockets |
| Push image to production registry | **No** | Per service account/approval | Short-lived, narrowly scoped credentials |
| Deploy staging with real secrets | **No** | Conditional | PR previews must be isolated with fake credentials |
| Deploy production | **No** | Approved trusted jobs only | Protected environments/approvals |
| OIDC cloud roles | **No** | Strict trust policies only | Never grant `id-token: write` to PR jobs |
| Modify protected branches/releases | **No** | Authorized actors/workflows only | Branch protection and `CODEOWNERS` |
| Emit scan artifacts | Yes, yet output is **untrusted** | Yes | Never execute artifacts across boundaries |

**Separating jobs is not enough** if they share disks, hosts, or service accounts. Isolate runners per trust tier—preferably ephemeral—with tight network, filesystem, and caching controls.

### 4.2. Designing a Privilege Promotion Gate

Code moves from untrusted to releasable only after:

1. Reviewing code and workflow/build config edits; an authorized reviewer approves an **exact commit**.
2. Branch protection enforces minimum checks and re-runs them on new commits.
3. Merging into a **protected branch** per policy rather than letting contributors pick arbitrary refs.
4. Trusted jobs trigger from **protected workflows/configs** and check out exact merge/commit SHAs.
5. Any PR-stage artifacts consumed are treated as **data to validate**, never scripts or self-asserted metadata.
6. Risky deploys use separate environment approvals issuing job- and time-scoped credentials.
7. Recording deployment provenance, scan coverage, reviewers/approvals, and artifact digests.

Clicking “approve PR run” on a platform only **permits the test job to run**; it does not turn PR code into trusted code worthy of production secrets. Separate **approval to run tests** from **approval to release**.

## 5. GitHub Actions: Differences Between PR-Related Triggers

### 5.1. `pull_request`

Workflows on `pull_request` normally validate pre-merge contributions. For fork PRs, GitHub restricts secrets and tokens depending on repository/organization settings; however, **do not assume every organization and event shares identical defaults**. Token scopes vary with repo configs, org settings, PR origins, and events.

Actively enforce:

- Explicit minimal `permissions` at workflow/job level.
- Zero references to repository/organization/environment secrets inside PR-code jobs.
- Omit `id-token: write` unless OIDC is genuinely required.
- Pass `persist-credentials: false` to `actions/checkout` when pushing or credentialed Git API calls are unnecessary.
- Run on runners free of leftover credentials and production network paths.
- Never let PRs pick scanner policies or target secret/environment names.

`pull_request` does not magically sandbox malware: builds/tests run with whatever rights the job holds. Safety rests on **restricted environments with zero secrets**.

### 5.2. `pull_request_target`: Dangerous When Checking Out and Running PR Heads

`pull_request_target` executes in the **base repository's** context under GitHub Actions semantics, often granting privileged tokens for managing PR metadata. If it **checks out the PR commit and runs `npm install`, `mvn test`, shell scripts, or author build files**, untrusted code runs with elevated privileges.

**Anti-pattern to avoid (illustrative only; never run against external PRs):**

```yaml
name: unsafe-pr-target-example
on: pull_request_target
permissions:
  contents: write
jobs:
  dangerous:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: npm install
      - run: npm test
```

The problem is not `npm` specifically: **any execution of PR-supplied code inside a privileged job** crosses the trust boundary. Removing log `echo` statements does not fix it. Restrict `pull_request_target` strictly to lightweight metadata operations using base-repo trusted workflows, never checking out/running PR heads and never interpolating PR titles/bodies/branches unescaped into shells.

### 5.3. `workflow_run` and Chained Stage Events

A trusted workflow can trigger after another workflow finishes. When the upstream workflow ran on an untrusted PR, **its artifacts, filenames, and metadata remain untrusted**. Hazards arise when the `workflow_run` job holds secrets or write access:

- Downloading PR artifacts and unzipping without path/symlink checks.
- Executing scripts/`npm`/binaries extracted from artifacts.
- Interpolating branch names, PR titles, or test output into shell commands.
- Trusting a PR-created `"approval=true"` file.
- Deploying a PR-built container image as if built from trusted source.

`workflow_run` consumers must verify source runs and policies, treat artifacts strictly as **data**, and never let artifacts dictate refs or deploy targets. For releases, prefer **rebuilding from protected merge commits** or enforcing strict provenance attestations before using artifacts.

### 5.4. `workflow_dispatch` and User-Supplied Inputs

Manual triggers do not make inputs automatically trusted. If a workflow accepts `ref`, `environment`, `command`, or artifact names used in shells/deploys, validate and allowlist them strictly. Only authorized actors should trigger privileged jobs, and inputs must never hit shells unescaped.

### 5.5. Trust Boundary Summary

| Trigger / Mechanism | Valid Purpose | Pitfall |
|---|---|---|
| `pull_request` | Scan/test unmerged code with minimal rights | PR build scripts still run in job; bound runner/tokens |
| `pull_request_target` | Label/comment from metadata when genuinely required | Checking out/running PR head in privileged base context |
| `workflow_run` | Chain workflows under explicit trust policies | Trusting, extracting, or executing low-trust artifacts |
| `push` protected branch | Post-merge builds and tests | Bypassed branch protection or unreviewed workflow edits |
| `workflow_dispatch` | Controlled ops, manual releases | Free-form input/ref/environment executing untrusted code |
| Reusable workflows | Standardize pipelines | Caller/callee leaking privileges or untrusted configs; check trust tiers |

## 6. GitHub Actions: Secretless PR Check Workflow

### 6.1. Sample Structure

This is an **illustrative workflow**. Organizations must select trusted image/runner/action versions pinned by digest/SHA per policy and provision the scanner inside an **org-managed tool image**. Never copy unpinned templates straight into production.

```yaml
name: pr-source-security-check
on:
  pull_request:
    types: [opened, synchronize, reopened]

# Default to read-only repo access to fetch code.
permissions:
  contents: read

jobs:
  semgrep-static:
    # Runner policy: ephemeral, zero host/cloud secrets.
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout PR source, do not retain Git credential
        uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Scan source with approved Semgrep configuration
        # Assumes runner holds semgrep CLI provisioned by trusted
        # toolchain; never load scanner config from PR.
        run: |
          semgrep scan --config p/owasp-top-ten --error .
```

**Snippet limitations:**

- `actions/checkout@v4` keeps readability here; sensitive workflows should **pin actions to vetted full commit SHAs**, monitoring updates and provenance.
- `semgrep` must actually be installed by a **pinned toolchain** beforehand; the snippet does not install it.
- `p/owasp-top-ten` is an illustrative rule source; real policies often need **org-controlled configs**, never rules pulled arbitrarily from PRs.
- `permissions: contents: read` restricts `GITHUB_TOKEN` API scope yet is not a sandbox; `persist-credentials: false` reduces checkout credential retention without replacing runner isolation.
- Zero `secrets.*`, zero `environment`, zero `id-token: write`, and zero deploys/pushes from this job.
- For private repos or specific enterprise setups, check current fork-PR token behavior under your settings.

**Core rule:** a PR job can still execute PR-controlled code. The non-negotiable requirement is **zero environment secrets and zero write access to trusted systems**, backed by compute and network sandboxes.

### 6.2. When PRs Must Run Builds or Tests

Treat Maven/Gradle/`npm test` as **untrusted code execution**, not passive testing:

```yaml
  java-tests:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run untrusted build tests with no deployment secrets
        run: ./mvnw -B test
```

This assumes a **clean runner, zero cloud credentials, and bounded network/resources**. `./mvnw`, `pom.xml` plugins, and test classes are PR-editable and executable. Shared/public runners are not invincible; for higher risk, enforce tighter VM/container sandboxes, egress blocks, and full post-job destruction.

Specifically **never run fork PRs on production self-hosted runners** just to save build time if those runners hold VPC access, cloud instance roles, Docker sockets, or leftover job data. `runs-on: self-hosted` is not inherently wrong, yet demands proof of strict isolation and zero excess privileges.

### 6.3. Separate Release Workflow

Privileged build/deploy runs only after review and merge into a protected branch:

```yaml
name: trusted-release-example
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  deploy:
    # Environment policies and reviewers must be configured outside the file.
    environment: production
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # Artifact/provenance verification and deploy steps
      # using pinned actions/cloud roles + policy allowlists.
```

This is a **boundary sketch**, not a runnable deploy workflow. `id-token: write` belongs only when deploys use **OIDC federation** tied to tight cloud trust policies over repo, branch/ref, workflow, and environment. Otherwise **omit it**. Setting `environment: production` still requires configuring environment protection rules and cloud IAM properly; YAML names alone enforce neither approvals nor network isolation.

## 7. Short-Lived Secrets and Permissions: Least Privilege in Practice

### 7.1. Token Scopes and Job Permissions

In GitHub Actions, `GITHUB_TOKEN` scopes (`contents`, `checks`, `issues`, `pull-requests`, `packages`, `statuses`, `id-token`, etc.) depend on workflow/job declarations and platform defaults. **Grant only permissions needed for approved actions:**

| Purpose | Possible Permission Needed | Safe in Untrusted PR Job? |
|---|---|---|
| Check out code | `contents: read` | Yes, minimally configured |
| Post PR comments | `pull-requests: write` | No in PR-code-executing job; isolate metadata job |
| Upload code scanning results | `security-events: write` if required | Consider separate trusted reporter; never grant broadly |
| Publish packages/images | `packages: write` or registry creds | No |
| Edit repo/tags | `contents: write` | No |
| OIDC cloud federation | `id-token: write` | No |
| Deploy to environments | Environment secrets / deploy roles | No |

**Never assume “read-only equals safe”.** Read access exposes private source and metadata; if a job runs external PR code, verify whether the PR author is permitted to access that repo data. If an external contributor **is not authorized to read private source**, putting that PR inside a workflow checking out private code will not hide it.

### 7.2. OIDC and Cloud Roles

OIDC federation avoids storing long-lived cloud keys in CI. Yet **an OIDC token is a credential-minting capability**, creating escalation vectors if:

- Untrusted PR jobs hold `id-token: write` against loose cloud roles.
- Cloud trust policies check only repo name, ignoring branch/ref/workflow/environment.
- Privileged workflows let inputs pick arbitrary roles or targets.
- Runners carry IAM instance roles with cloud metadata-service access.

Countermeasures:

1. Zero OIDC permissions and zero IAM roles/metadata credentials on PR jobs.
2. Cloud trust policies bind exact identity claims required by protected release workflows per provider support.
3. Cloud permissions scoped to exact resources/actions using short-lived credentials.
4. Separate read-only staging roles from production roles; avoid wildcards.
5. Audit credential usage logs and maintain revocation/rotation procedures.

### 7.3. Environment Variables, Files, and Outputs

Secrets travel via:

- Workflow/job/step `env`.
- `with` passing tokens into third-party actions.
- `~/.git-credentials`, git `extraheader`, or credential helpers.
- Docker configs or cloud CLI caches.
- `GITHUB_OUTPUT`, artifacts, test reports, and build logs.
- Restored caches/workspaces between jobs.

Never inject secrets into an untrusted job even if intended solely for **one** final step: other processes in that job can read leftover env vars or filesystem state. **Separate jobs and runner trust boundaries**, not just step order.

## 8. Runners, Sandboxes, and Networks: Keep Environment Privileges Away from PR Code

### 8.1. Isolation Controls to Evaluate

| Dimension | Appropriate Level for Untrusted Code | Rationale |
|---|---|---|
| Runner lifecycle | Ephemeral, destroyed post-job, no reused workspaces | Prevent lingering credentials/cached files |
| Network | Restricted egress, zero access to internal/production | Curb exfiltration and lateral movement |
| Filesystem | Dedicated workspace, no secret/host-home mounts | Prevent reading other jobs' data |
| Identity | Zero environment secrets, zero OIDC/IAM roles | Prevent acquiring cloud rights |
| Container privileges | No `--privileged`, no sensitive `hostPath` | Reduce container-escape / host risk |
| Docker socket | Never mount `/var/run/docker.sock` from privileged hosts | Socket often equals host root |
| Kubernetes SA | Minimal-scope ServiceAccount or none | Prevent reading cluster secrets by default |
| CPU/RAM/disk/time | Quotas, timeouts, bandwidth caps | Prevent resource exhaustion |
| Dependencies | Pinned toolchains and controlled package sources | Curb supply-chain execution |
| Logs/artifacts | Redacted, short retention, strict ACLs | Prevent pipelines becoming leak channels |

**Containers alone are not hostile-code sandboxes.** On shared hosts with sensitive mounts, elevated privileges, or runtime flaws, “we used Docker” is insufficient isolation. For fully untrusted contributions, evaluate **VM/microVM/container sandboxes** per risk and infrastructure policy.

### 8.2. Exfiltration Paths Beyond the Open Internet

Egress filtering blocks direct outbound connections, yet code can still leak data via:

- Downloadable artifacts.
- PR comments/statuses/annotations the job can write.
- Shared caches or registries.
- Logs, test reports, metrics.
- Internal services reachable from the runner.

Therefore, never treat network blocks as a substitute for **omitting secrets**. Remove secrets and privileges first, then layer network, file, and resource isolation.

### 8.3. Dependency Downloads

`mvn test`, `npm ci`, or `pip install` pull packages from the Internet or proxies, and new packages can run scripts/plugins. Enforce:

- Lockfiles, pinned dependencies, and policy-controlled registries/mirrors.
- Never use production-registry write credentials just to fetch dependencies.
- Check package provenance and vulnerabilities per supply-chain policy.
- Prevent untrusted jobs from modifying toolchains or installing global plugins.
- Enforce timeouts/cache quotas; never trust caches shared from other branches.
- In stricter low-trust tiers, separate dependency fetching/building from production networks.

**SCA and signature checks** help assess dependencies yet do not guarantee complete safety; sandboxing and zero secrets remain mandatory.

## 9. Cache Poisoning and Artifact Poisoning Across Pipeline Stages

### 9.1. What Can PR Artifacts Contain?

A PR run can produce:

- `coverage.xml` or test reports.
- Scanner SARIF/JSON files.
- JavaScript bundles, JARs/WARs, container layers.
- Build configs, manifests, version metadata.
- Archives with PR-controlled paths, symlinks, or filenames.
- A self-declared `"deploy decision"` file claiming `passed`.

**All of these are outputs from the LOW TRUST zone.** A checksum on an artifact does not make it trustworthy; checksums only prove **integrity against known bytes**, not that those bytes are benign or valid.

### 9.2. Anti-Pattern: Release Workflow Executing a Script from a PR Artifact

```text
PR job (untrusted):
  upload artifact "release-bundle.zip"
    containing scripts/deploy.sh and metadata.json

Privileged workflow_run job:
  download artifact
  unzip artifact without path validation
  bash scripts/deploy.sh  # PR-originating code runs with deploy privileges
```

This describes an **insecure design pattern** for analysis, not an implementation guide. The risk persists even if scripts are named `postprocess.sh`, `report_generator`, or `verify_result`.

### 9.3. Safer Handling

1. Classify every PR artifact as **untrusted data**.
2. Privileged jobs never execute binaries, scripts, macros, or config plugins from untrusted artifacts.
3. To consume scanner results, parse with a **strict schema allowlist** and size/format/path bounds; never `eval` or shell-interpolate.
4. When unpacking archives, guard against path traversal, symlinks/hardlinks, overwrites, and zip bombs inside unprivileged temp directories.
5. Publish only artifacts built from **protected commits** via provenance-verified jobs/reproducible builds.
6. Verify artifact digests, commit SHAs, workflow/builder identities, and signatures/attestations against approved policies.
7. Partition storage, buckets, and cache keys by trust tier; never let PRs write into release caches.

### 9.4. Cache Isolation

Caches speed builds yet create cross-job data channels. Untrusted branches can poison cache entries restored and executed by privileged jobs. Mitigations:

- Scope namespaces/cache keys by event, trust tier, repository, and branch appropriately.
- Never cache credentials, stray binaries, or executable dynamic configs.
- For critical releases, rebuild or pull dependencies/toolchains from trusted sources.
- Never restore PR caches into privileged jobs without explicit policy controls.
- Maintain cache invalidation procedures and audit trails for anomalies.

Cache sharing semantics vary by CI platform; verify exact behavior in your product and version instead of assuming isolation by job name.

## 10. Semgrep on Untrusted Code: Scan Inputs Without Executing Project Code

### 10.1. Why SAST Fits the LOW TRUST Zone

Semgrep analyzes source syntax/patterns—often without executing the target program. Thus it fits fork PR checks well **provided the scanner binary, rulesets, and runners are controlled by the organization**.

Still, never assume “static = zero risk”:

- Scanners parse contributor-supplied text; parsers/engines themselves can have bugs.
- Custom configs, analysis features, or plugins can execute logic or make network calls depending on tool/version.
- If rulesets load from the PR, contributors can weaken rules to stay green or exhaust CPU/RAM.
- Scanners can be choked by giant files, generated blobs, or binary floods.
- SARIF/JSON/HTML outputs carry **PR-controlled paths, snippets, and metadata**; never pass them raw into shells or public pages unescaped.

### 10.2. Safe PR Semgrep Workflow

1. Run in **ephemeral secretless runners** with minimal read-only tokens and zero OIDC.
2. Use an **approved scanner image/version** pinned by digest/SHA and updated under policy.
3. Load **trusted rulesets** from the protected base branch or a separate controlled config repo.
4. Cap file types, max file size, time, CPU/RAM, and networking; never run PR build scripts unnecessarily.
5. Scan the exact PR commit and record execution/coverage status; report `incomplete` on tool failures.
6. Store sanitized findings; never leak tokens or private data in public snippets.
7. Write-privileged post-processors must parse findings strictly **as data**, never executing scanner output text.
8. Confirm important findings via manual review and behavioral tests.

### 10.3. Example Command in a Pre-Provisioned Environment

```bash
semgrep scan \
  --config p/owasp-top-ten \
  --json \
  --output semgrep-pr-report.json \
  .
```

This illustrates source-scan scope with zero secrets. Treat the output file as an untrusted artifact; never post raw reports carrying sensitive code publicly. Separate exit codes caused by **finding thresholds** from **scanner errors** per your CLI/wrapper version.

### 10.4. Preventing “Disabling Rules in the PR”

If PRs can modify `.semgrep.yml` or rule files in-repo, enforce:

- **Production rule configs** come from protected branches or trusted scanner images.
- PR edits to rules run only inside a **secretless rule-testing job**.
- Mandatory CI rules cannot be loosened or removed by a PR prior to review.
- Finding suppressions require owner, rationale, scope, and re-review expiry.
- Rules have positive/negative test cases, and gates never rely on single raw alert counts.

A PR editing scan policies is a **pipeline security change** needing the same review rigor as deployment permissions.

## 11. CodeQL on Untrusted Code: The Build Step Is the Critical Point

### 11.1. Static Analysis Can Trigger Build Execution

CodeQL requires a language database. For Java, C/C++, and several workflows, database extraction invokes **build tools**. Build scripts, Gradle/Maven plugins, annotation processors, and test code in a PR can execute **PR-controlled code**. Never assume “running CodeQL” means merely reading plain text files.

**Whenever CodeQL extraction/building executes untrusted code, the entire job belongs in LOW TRUST:** zero environment secrets, zero cloud roles, zero deploy rights, isolated runners, and strict network/resource caps.

Some CodeQL languages/versions support buildless or alternate build modes. Availability **depends on language, product version, and repo structure**; consult official docs rather than assuming `build-mode: none` always works or provides equal fidelity.

### 11.2. Mental Model for CodeQL Jobs

```text
Untrusted PR head:
  -> LOW TRUST checkout, persist-credentials=false
  -> approved CodeQL toolchain, fixed query suite / pack
  -> database extraction / build in isolated runner
  -> structured scan result, no secrets
  -> report execution health + source coverage
  -> triage outside untrusted execution boundary

Forbidden:
  -> production cloud role or OIDC in PR analysis job
  -> self-hosted runner with internal credentials
  -> privileged publish/deploy while executing PR build scripts
```

Check **SARIF/code scanning upload permissions** separately. Fork workflows often lack direct upload rights per platform defaults. Never “solve” this by moving PR build/extraction into privileged `pull_request_target`. Instead, emit results in the low-trust zone and use a **trusted reporter handling validated data only**, or approved PR code-scanning integrations per product docs.

### 11.3. Queries and Configs Must Not Self-Modify Policy

When PRs edit CodeQL configs, build scripts, or query-pack refs:

- Record the exact **query pack/version** executed.
- Treat unreviewed custom query packs as untrusted input lacking network/secret access.
- Never let PR-defined scripts rewrite post-merge baselines.
- When results change between runs, verify module/database coverage before claiming bugs vanished.
- Evaluate source→sink paths alongside runtime boundaries; CodeQL does not inherently see IAM policies or CDN headers.

**Zero remaining alerts** can mean a proper fix—or a failed build, altered query suite, narrowed scope, or unextracted module. Execution health and coverage are mandatory gate inputs.

## 12. DAST/ZAP with PR Code: Previews Must Never Hold Production Privileges

### 12.1. Why DAST Is Harder Than SAST

ZAP observes a running application. Scanning an unmerged PR usually requires deploying a **preview environment** or test container—executing **PR-controlled application code**. If that preview connects to real databases, real secrets, or internal networks, an attacker controlling PR code does not even need a web exploit: deployed app code reads environment privileges directly.

Every untrusted PR preview must be treated as **potentially hostile workload**:

- Isolated test database/tenants with non-sensitive synthetic data.
- Zero real env secrets, production-privileged service accounts, or host Docker sockets.
- Network policies denying production/sensitive VPC access; strict egress allowlists.
- Pull-only or isolated-build images; zero push rights to production registries.
- Resource quotas, timeouts, auto-cleanup, short TTLs, and masked logging.
- Synthetic test accounts only; zero employee or customer credentials.
- If cloud provisioning is used, orchestration belongs in a **trusted orchestrator** validating manifests/inputs—never running PR deploy scripts with high privileges.

### 12.2. Preview Testing Diagram

```mermaid
flowchart LR
    P["PR code untrusted"] --> B["Sandbox build<br/>no secrets"]
    B --> R["Temporary preview image<br/>quarantine registry"]
    R --> I["Isolated preview workload<br/>test DB + fake identities"]
    Z["Scoped ZAP / API test"] --> I
    I --> O["Sanitized report<br/>untrusted evidence"]
    O --> G["Review & gate"]
    G -->|"Pass + merge"| T["Trusted release<br/>rebuild from protected commit"]
```

**Watch out:** even when a trusted orchestrator pulls a PR-built image, risk remains if cluster nodes, service accounts, or sidecars lack isolation. Run PR images strictly inside **dedicated sandbox workloads**, never inside production clusters or namespaces holding real secrets.

### 12.3. ZAP Baseline vs Active Scans

| Activity | Value | Risk If Misconfigured |
|---|---|---|
| Baseline/passive | Inspects responses/headers and passive alerts | Scans wrong host; reports lacking auth/coverage |
| Spider/API import | Discovers routes in scoped previews | High request volume; unintended state mutations |
| Authenticated API regressions | Verifies roles/tenants and fixture responses | Real accounts or customer data exposed |
| Active scan | Finds extra runtime flaws in approved environments | Heavy load, creates files/jobs, sends mail, side effects |
| Browser tests | Verifies CSP, sessions, or UI interactions | Preview executes malicious JS inside privileged browser sessions |

Even a well-isolated preview needs a **scan plan**: allowed hostnames, max requests, time budget, A/B accounts, side-effect exclusions, and cleanup. Never invoke `zap-full-scan.py` or uncapped active scans just for quick coverage.

### 12.4. Example Baseline Command Against an Authorized Preview

```bash
zap-baseline.py \
  -t https://pr-123.preview.learning.example.test \
  -J zap-pr-123.json
```

This uses a hypothetical hostname. Runners need ZAP installed and network reachability to the **isolated preview**. Reports can hold URLs, paths, and response fragments—restrict artifact access and retention. If preview startup or test login fails, report **scan incomplete**, never “ZAP found zero vulnerabilities”.

## 13. GitLab, Jenkins, and Other Platforms: The Same Boundary

Event and token names differ, yet the core questions stay identical: **whose code runs, which jobs hold credentials, and what artifacts cross from low trust to high privilege?**

### 13.1. GitLab CI/CD

Items to audit in GitLab:

- Merge request pipelines vs protected-branch pipelines.
- CI/CD variables configured as **protected/masked/hidden** per product support and policy.
- Token scopes and project/group settings for fork MRs.
- Running fork MR pipelines inside the parent project vs fork contexts—never assume identical privilege isolation.
- Protected branches, protected environments, and approval rules.
- Runner tags/executors, project runners, and shared runners; whether internal secrets, volumes, or networks attach.
- Job artifacts/caches and downstream multi-project/parent-child pipelines creating trust-boundary bridges.

**Structural** example:

```yaml
stages:
  - inspect
  - release

pr_source_scan:
  stage: inspect
  script:
    - echo "Run approved source scanner on isolated runner without secrets"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

release_build:
  stage: release
  script:
    - echo "Trusted protected-branch release procedure"
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

**This is not a complete secure config:** `rules` alone never enforce protected branches, credential isolation, runner isolation, deploy permissions, or secret scoping. Configure **variables, runners, and project policies** at platform level and verify fork-MR behavior on your exact version. Never expose protected environments/variables via misconfigured settings to untrusted jobs.

### 13.2. Jenkins

In Jenkins, especially Multibranch Pipelines / PR builds, check:

- Does the PR's `Jenkinsfile` execute as contributor-controlled pipeline script?
- Which agents run the job, and what credentials, sockets, filesystems, or networks exist on them?
- Does `withCredentials` wrap any PR-controlled checkout, build, or test step?
- Do fork PRs share agents, workspaces, or caches with release jobs?
- How are shared libraries, plugins, and credential bindings pinned and scoped?
- Which projects can archive artifacts and trigger downstream jobs?

**Anti-pattern:** wrapping `sh './gradlew test'` inside `withCredentials` on unreviewed PRs. Move credential-free testing into isolated agents, and run deployments via separate protected-branch jobs with reviews and narrow credentials.

### 13.3. Common Mapping

| Boundary | GitHub Actions | GitLab CI/CD | Jenkins |
|---|---|---|---|
| PR code | `pull_request` | MR pipeline | Multibranch/PR build |
| Privileged context | `pull_request_target`, `workflow_run`, release workflows | Protected branches/environments, downstream pipelines | Trusted pipelines/credential scopes |
| Tokens/secrets | `GITHUB_TOKEN`, secrets, OIDC | `CI_JOB_TOKEN`, variables, runners | Credentials store, agent secrets |
| Untrusted build scripts | `run`/actions/scripts | `script` and build scripts | `Jenkinsfile`/`sh`/build plugins |
| Data transfer | artifacts, caches, outputs | artifacts, caches, downstream | archived artifacts, stash/cache |
| Platform controls | Least permissions, isolated runners, branch/env protection | Protected variables/runners/envs, MR policies | Agent/job isolation, credential scoping, approvals |

Never port workflows across platforms assuming identical secret or approval semantics. Verify exact versions and organizational settings.

## 14. Handling PR Metadata in Workflows: Preventing Shell Injection

### 14.1. Source Code Is Not the Only Untrusted Input

PR titles, bodies, branch names, issue comments, commit messages, artifact names, test outputs, and file paths can hold special characters. Injecting them straight into shells or expressions turns metadata into **command execution** even when **no PR code was checked out**.

Pattern to avoid:

```yaml
# Anti-pattern: PR metadata interpolated directly into shell source.
- name: unsafe
  run: echo "${{ github.event.pull_request.title }}"
```

This is an **anti-pattern**—never use it. Title strings can alter shell syntax once expression substitution runs before shell parsing. Hazards go far beyond `;`; inspect how your CI expands expressions prior to shell execution.

### 14.2. Pass Metadata via Environment Variables, and Still Validate

When titles must be handled as data, pass them through env vars and treat them strictly as **data strings**, never passing them to `eval` or arbitrary CLI assembly:

```yaml
- name: Treat title as data
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

This eliminates **direct expression-to-shell-source interpolation**, yet does not sanitize strings for every context. Passing values into JSON, HTML, file paths, SQL, GitHub APIs, or other shell arguments still requires **context-appropriate encoding, validation, allowlisting, or parameterized APIs**. Never pass branch names to `bash -c` or command substitutions.

### 14.3. Scanner Records Can Also Carry Hazardous Inputs

Semgrep/CodeQL/ZAP outputs can embed:

- PR-controlled file paths, method names, or snippets.
- URLs with test query data.
- Parser/error messages.
- PR-customized rule names/metadata or output values.

If a reporter job holds PR-comment permissions, never concatenate findings into shell commands. Parse via safe libraries/schemas, enforce size limits, escape Markdown/HTML for target surfaces, strip secrets, and call APIs properly. Even a “data-reading” reporter is a **parser sitting at a trust promotion boundary**.

## 15. Two-Stage Pipeline Design: Never Pass Privileges Through Artifacts

### 15.1. Stage A — PR Validation

```text
Input:
  pull request SHA, unapproved source tree

Identity:
  minimal read-only GitHub/GitLab token if needed for checkout
  NO repository/environment/production secrets
  NO cloud OIDC role

Environment:
  ephemeral, isolated, restricted network

Actions:
  trusted static scanners
  optional sandboxed build/tests
  optional sandboxed preview + ZAP

Output:
  findings + coverage + tool status
  test results / non-executable reports
  artifact tagged untrusted
```

Never let `release-ready=true` depend solely on a PR-generated artifact file. Stage A **must never deploy to production**.

### 15.2. Stage B — Trusted Merge/Release

```text
Input:
  protected branch merge commit / approved release tag

Gate:
  review approvals
  required checks passed + not skipped
  verified exact SHA / source provenance
  policy exceptions approved if any

Identity:
  short-lived scoped deploy identity, only at deploy step/job
  protected environment approvals if applicable

Actions:
  checkout trusted commit
  rebuild or verify artifact provenance
  repeat required security/functional checks
  stage -> verify -> deploy

Output:
  deployment/build digest, owner/reviewer, audit trail
```

**When Stage B builders execute code from a protected commit**, that still executes software that might hold bugs rather than absolute perfection. Scope deploy credentials strictly to **the exact deploy job/step**, keeping them out of processes running tests or unneeded build plugins.

### 15.3. Preventing TOCTOU When Commits Change

“Time of check” and “time of use” can diverge:

1. Reviewer approves commit A.
2. Contributor pushes commit B.
3. Pipeline or bot releases from moving `head` without requiring fresh reviews/checks.

Controls: pin the **approved SHA**, configure branch protection to dismiss stale approvals on push per policy, require checks on exact commits/merge queues, and deploy artifacts tied to exact SHAs. Never use PR-controlled branches or tags as the final source for secret-bearing jobs.

## 16. CI/CD Pipeline Security Testing Matrix

These scenarios are designed **for team-owned test environments/fixtures**, never for attempting to steal live secrets or attack real runners.

| ID | Scenario | Expected | Evidence |
|---|---|---|---|
| **PIPE-01** | Fork PR runs source scan | Zero access to env/repo secrets | Job config and effective identity |
| **PIPE-02** | PR edits `pom.xml`/`package.json` | Build/tests run strictly in LOW TRUST | Runner inventory, zero prod credentials |
| **PIPE-03** | PR tries editing scan workflow to drop rules | Mandatory policy cannot be weakened by PR | Protected configs / required checks |
| **PIPE-04** | Same-repo PR on unapproved branch | Still zero deploy identity | Token/branch policy |
| **PIPE-05** | `pull_request_target` handles metadata | Never checks out/runs PR head | Workflow audit |
| **PIPE-06** | `workflow_run` ingests PR artifact | Never executes artifact or trusts self-declared status | Parser allowlist, artifact path tests |
| **PIPE-07** | PR job lacks `id-token: write` | Cannot mint OIDC credentials | Effective permissions / cloud trust review |
| **PIPE-08** | PR runner canceled/timed out | Workspace wiped; zero lingering secrets | Runner lifecycle evidence |
| **PIPE-09** | Archive artifact contains anomalous paths | Extractor blocks path escapes in fixture | Sanitized test archive |
| **PIPE-10** | PR metadata contains shell metacharacters | Does not alter command semantics | Input-safe test |
| **PIPE-11** | SAST scanner fails | Gate reports `tool_error`/`incomplete` | Exit status, logs, coverage |
| **PIPE-12** | CodeQL build needs plugin execution | Runs only in secretless sandbox | Build context, runner identity |
| **PIPE-13** | PR preview environment | Blocked from prod DB/secrets/networks | Network/identity policies |
| **PIPE-14** | ZAP fails to authenticate to preview | Coverage incomplete, never “pass 0 alerts” | Auth tests / route responses |
| **PIPE-15** | Build uses PR cache | Releases never restore untrusted caches | Cache namespaces/policies |
| **PIPE-16** | PR produces `release-bundle` | Never deployed directly | Rebuild/provenance checks |
| **PIPE-17** | Merge SHA changes post-approval | Requires fresh checks/reviews per policy | Branch protection evidence |
| **PIPE-18** | Deploy job runs on protected branch | Grants only narrow cloud role for exact workflow | OIDC trust policy audit |
| **PIPE-19** | Fake secret appears in fixture | Logs/reports handle test sentinel properly | Canary test with zero real secrets |
| **PIPE-20** | PR code exhausts resources | Job capped without impacting other workers | Quotas/timeouts |

### 16.1. Test Configurations, Never Steal Real Credentials

For `PIPE-01`, `PIPE-07`, and `PIPE-13`, **never write exploit payloads against real secrets** to prove safety. Instead:

1. Audit YAML and live runtime policies across jobs, runners, and IdPs.
2. Plant unprivileged **synthetic canary secrets** inside isolated test environments.
3. Validate IAM/trust policies via policy-as-code or admin dry-runs where available.
4. Run integration tests confirming denials against **dedicated fake test resources**.
5. Inspect runner/cloud audit logs within authorized permissions without leaking data.

**Never plant exfiltration probes in public PRs to see whether secrets leak.** Audit boundaries cleanly without creating new exposure for providers or repositories.

### 16.2. Test the Happy Path Too

When locking down pipelines, keep legitimate workflows working:

- PRs still run SAST and secretless tests cleanly.
- Scanner results and build errors report clearly to reviewers.
- Automated comments/statuses never leak tokens or execute metadata in shells.
- Post-review/merge, trusted releases build and deploy the exact artifact smoothly.
- Do not break legitimate release workflows due to missing OIDC rights on the PR stage.

“Disable all CI” cuts risk momentarily yet fails DevSecOps goals: **safely testing contributions and shipping under control**.

## 17. Configuration Audits and “Proving Zero Secret Exposure”

### 17.1. Audit Three Independent Layers

| Layer | Question | Example Evidence |
|---|---|---|
| **Workflow config** | What are token permissions, secrets, environments, triggers, and source refs? | Reviewed YAML at exact commit |
| **Runner/executor** | Are credentials, filesystems, Docker sockets, IAM roles, or internal networks exposed? | Runner policies, VM/image templates, network ACLs |
| **External identity** | What do cloud OIDC trust policies, service connections, and registry ACLs grant? | Cloud role conditions, access logs |

If YAML looks secretless while the runner sits inside a VPC carrying an admin IAM instance role, claiming “no secrets” **is false**. Conversely, if YAML sets `permissions: read-all` yet calls a reusable workflow indirectly granting `id-token`, inspect **effective permissions** across the full call chain.

### 17.2. Use Policy-as-Code and Enforced Configs

Add static policy checks onto workflow PRs:

```text
Policy intent:
  IF event is external/untrusted PR:
    MUST NOT reference production environment secrets
    MUST NOT grant contents/packages/pull-requests write
    MUST NOT grant id-token write
    MUST NOT run on privileged shared runner
    MUST NOT execute PR head from pull_request_target/workflow_run
    MUST separate artifact parsing from release execution

  IF job deploys to production:
    MUST require protected ref and approved environment
    MUST use scoped short-lived credential
    MUST verify artifact provenance/commit SHA
```

This states **design policy**, not syntax for one specific engine. Implement with OPA/Rego, policy scanners, workflow rules, or approval checklists. Config linters alone cannot inspect IAM or live runners—combine them with runtime verification and audits.

### 17.3. Never Keep All Scan Config Inside PR Control

If a PR can delete `security_scan` or edit the workflow to print `echo passed`, self-reported PR checks are untrustworthy. Use required checks and protected-ref workflows/policies per platform support; reviewers must spot **missing/skipped expected checks** rather than treating blank statuses as passes.

Large organizations can enforce centrally managed workflows, repository rulesets, required workflows, or CI policies. Feature names, tiers, and behaviors vary—verify against your platform.

## 18. Triaging SAST/DAST Alerts and CI/CD Check States

### 18.1. Pipelines Need at Least Three Status Axes

| Axis | Example Values | Why |
|---|---|---|
| **Execution health** | `completed`, `tool_error`, `timeout`, `canceled` | Did the scanner/test actually finish? |
| **Coverage** | `sufficient`, `partial`, `blocked_by_auth`, `unknown` | Were the right files/routes/roles/builds inspected? |
| **Security result** | `pass_in_scope`, `confirmed_finding`, `needs_triage`, `accepted_exception` | Are there real security flaws in tested scope? |

A scan can be `completed` yet hold a P1 finding; conversely a `tool_error` job can leave behind an empty JSON file. **Never equate empty JSON with PASS.** For untrusted code, add a fourth axis:

| Axis | Example Values | Meaning |
|---|---|---|
| **Trust/isolation** | `low_trust_valid`, `trust_boundary_violation`, `isolation_unknown` | Did the job receive credentials/runners/networks beyond policy? |

On **`trust_boundary_violation`**, treat the pipeline itself as a **security misconfiguration incident** even if Semgrep and CodeQL report zero bugs in app code.

### 18.2. Common Pipeline-Level Findings

| Observation | Initial Assessment | What Must Be Verified |
|---|---|---|
| `pull_request_target` checks out PR head and runs tests | **Critical trust-boundary candidate** | Effective permissions, secrets/runners, execution paths |
| PR job has `id-token: write` | **Credential exposure candidate** | Cloud OIDC trust policy and reachable roles |
| `GITHUB_TOKEN` has `contents: read` in low-trust job | Not inherently a flaw if checkout needed | What can PR code read? Private source exposure? |
| Self-hosted runner handles fork PRs | **Risk needing verification** | Ephemeral? IAM? VPC? Docker socket? Filesystem? |
| Semgrep reports zero findings | Does not prove workflow is safe | Config trusted? Execution/coverage valid? |
| CodeQL build fails on PR plugin | **Tool/build failure** or hostile input | Redacted logs, resource limits |
| ZAP fails to scan preview | **Coverage/integration gap** | Preview startup, auth, networking, route scope |
| PR artifact read by reporter as JSON | Potentially valid | Schema checks, size caps, zero code execution |
| PR artifact run in shell by privileged job | **Trust boundary violation** | Job separation, entrypoints, permissions |
| Registry token appears in logs | Potential credential leak | Real value? Validity/scope? Incident/rotation |

### 18.3. False Positives, False Negatives, and Coverage Gaps

- **False positive:** workflow rule alerts “PR can deploy”, yet effective policy audit shows the job receives no privileged tokens/runners/secrets and has no deploy path; require concrete evidence, not verbal claims.
- **False negative:** rule designed to catch `pull_request_target` executing PR code ran on the workflow yet missed an alternate checkout/helper construct. That is a rule FN in scope.
- **Coverage gap:** scanner never inspected reusable workflows, org-level configs, IAM roles, runner policies, or downstream triggers. Unchecked areas cannot be called “safe”.
- **Mitigated:** dangerous job disabled or credentials revoked, though root causes may still need full pipeline separation.
- **Risk accepted:** approved exception with compensating controls, expiration, and audit; **never synonymous with false positive**.

### 18.4. Incident Response When a Workflow Exposed Secrets to PRs

If credible signs show PR code executed in a job holding sensitive credentials:

1. **Halt/disable the risky execution path** per owner processes to stop further exposure.
2. Identify exposed credential types and scopes: CI tokens, cloud, registry, SSH, runner IAM.
3. Audit access to logs, artifacts, and workflow history; preserve evidence.
4. **Revoke/rotate** potentially exposed credentials, inspect audit logs, and hunt for misuse per incident procedures.
5. Separate low-trust runners/jobs from trusted releases, fixing triggers and artifact boundaries.
6. Add regression policy tests, required checks, and workflow-permission reviews.
7. Verify on **isolated fixtures/runners**, never using production secrets as canaries.
8. Re-enable workflows only after owners and security teams verify controls.

**Never wait for scanners to prove malicious PR code before protecting credentials.** Over-privileged execution paths are defects requiring immediate remediation.

## 19. Auditable Quality Gates and Reporting

### 19.1. Decision Criteria

A PR quality gate can require:

- Source scans completed with recorded versions, rulesets, and commits.
- Sandboxed tests completed with no unapproved skips.
- Zero secrets, cloud identities, or network/runner privileges exceeding the trust tier.
- PR did not unreviewed-edit or drop required checks or trusted scanner rules.
- Verified findings over threshold handled per policy; false positives backed by evidence.
- Artifacts/reports contain zero sensitive data or executables promoted to privileged jobs.
- Pre-merge reviewers verify the source SHA; new commits re-trigger checks per policy.
- Releases deploy strictly from protected sources/provenance with dedicated approvals/credentials.

**A PR cannot self-promote its trust level by writing `status: PASS` into an artifact.** Gates must rely on trusted system verification rather than self-asserted PR artifacts.

### 19.2. Sample Pipeline Report

```yaml
assessment_id: "CI-TRUST-EXAMPLE-009"
service: "learning-platform-example"
repository: "learning-platform-repo"
source:
  kind: "external_pull_request"
  pr_number: 123
  commit_sha: "untrusted-pr-commit-example"
  reviewed_for_release: false
trust_boundary:
  tier: "low_trust"
  runner_class: "ephemeral-isolated"
  repository_secrets_available: false
  environment_secrets_available: false
  cloud_oidc_enabled: false
  deployment_permissions: false
  credential_persistence: false
  network_reachability: "restricted-test-only"
execution:
  semgrep: "completed"
  codeql: "completed"
  java_build: "completed_in_low_trust"
  zap_preview: "not_requested"
coverage:
  java_sources: "sufficient_for_review"
  workflow_files: "partial"
  external_runner_policy: "verified_by_platform"
findings:
  confirmed_blocking: 0
  suspected_needing_triage: 1
  false_positive_with_evidence: 0
release:
  allowed_from_this_run: false
  reason: "PR result is untrusted; review and merge required"
owner: "devsecops-platform-team"
artifact_policy:
  report_redacted: true
  executable_artifacts_promoted: false
```

This is a **hypothetical template**, not an actual audit record. In production, `repository_secrets_available: false` must be backed by effective-permission and runner audits, not simply absent `secrets` blocks in YAML.

### 19.3. Improvement Metrics

| Metric | Meaning | Risk If Measured Wrongly |
|---|---|---|
| **Untrusted jobs with zero privileged identities** | % PR jobs without policy-violating privileges | Grepping `secrets` misses IAM/OIDC |
| **Runner isolation coverage** | LOW TRUST jobs on approved isolated executors | Runner names alone do not prove host config |
| **Workflow trigger review coverage** | Audited `pull_request_target` / `workflow_run` workflows | Misses reusable/downstream workflows |
| **Protected config coverage** | Required scanners/rulesets tamper-protected from PRs | Passing jobs could merely run `echo` |
| **Scan health & source coverage** | Scanners ran error-free on exact source | `0 alerts` can mean scanner never ran |
| **Artifact provenance coverage** | Releases bound to source, builder, and digest | Self-computed checksums do not prove trust |
| **Secret exposure incidents** | Credentials exposed/revoked via CI | Low numbers do not automatically mean safe |
| **Finding resolution time** | Time to fix workflow flaws | Preserve original `detected_at` across owner changes |
| **Preview cleanup success** | Synthetic previews torn down on time | Forgotten cleanups leak resources and info |

Interpret these alongside **scope, denominators, runner policies, repo types, and workflow versions**. More checks never guarantee safety if those checks hold excess privileges or silently skip.

## 20. Case Study: Fork PR Deliberately Modifies Build Script

### 20.1. Hypothetical Context

Training system `learning-api-example` receives fork PRs updating a Spring Boot API. Legacy pipeline:

```yaml
name: pr-validate-old
on: pull_request_target
jobs:
  build:
    runs-on: self-hosted
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - name: Build
        run: ./mvnw test
```

Assume the self-hosted runner holds internal network access and a shared release service account. Originally the team picked `pull_request_target` to post PR comments, then added the build step into the same job.

### 20.2. Why Is This Dangerous?

1. The event runs in the base repo's privilege context while checking out the **PR head**.
2. Maven Wrapper, `pom.xml`, Maven plugins, and test classes are **PR-author-controlled**.
3. Self-hosted runners can carry credentials or internal access even when YAML lists zero `secrets.*`.
4. A comment bot needing write rights should never share a security context with unapproved builds.
5. Passing build outputs straight into deploy jobs escalates trust a second time.

**You do not need proof of a malicious author.** Any workflow running untrusted code with privileges is a defect requiring remediation; priority reflects verified scope, credentials, and impact.

### 20.3. Remediation Design

| Before | After | Expected Result |
|---|---|---|
| `pull_request_target` builds and comments | `pull_request` builds/tests on secretless runner | PR code stays out of privileged jobs |
| Self-hosted runner with VPC/cloud roles | Ephemeral LOW TRUST runner/VM, restricted network | Zero path to real environments |
| Unreviewed default secrets/tokens | Explicit minimal permissions, zero OIDC | Eliminates excess privileges |
| CodeQL build inside privileged job | CodeQL/build in LOW TRUST, trusted queries/configs | Build scripts cannot steal credentials |
| PR artifacts promoted to release | Trusted release rebuilds from protected merge commit | Preserves provenance |
| Comment bot runs shell over raw reports | Metadata-only reporter parses reports strictly as data | Zero execution of PR content |
| Preview uses real staging DB | Isolated preview with synthetic DB/tokens | ZAP sees zero production data |

### 20.4. Regression Scenarios

1. A test PR modifies a build task with a **harmless script** writing an internal marker in a sandbox; verify builds execute yet the runner **holds zero secrets or deploy rights**. Never attempt reading real secrets.
2. Scan configs to confirm `pull_request_target` metadata jobs neither check out nor execute PR heads.
3. Verify effective token permissions and absence of cloud OIDC roles on LOW TRUST jobs.
4. Verify PR caches/artifacts are never executed during trusted releases.
5. Merge an approved fixture commit into the protected branch; confirm trusted release builds/tests/publishes in the test environment for the exact SHA.
6. Run CodeQL/Semgrep and preview ZAP safely, confirming scan health/coverage alerts trigger on simulated errors.
7. Retain evidence from workflow reviews, runner policies, cloud trust policies, and tests—**never just screenshots of a green check**.

### 20.5. Case Lesson

The issue is not “Maven is bad” or “GitHub Actions is insecure”. The issue is **executing unapproved PR code inside the same trust zone holding release rights**. Separating triggers, runners, identities, secrets, and artifact sources fixes the root cause; Semgrep, CodeQL, and ZAP then operate safely within properly scoped tiers.

## 21. Hands-On Exercises

### Exercise 1 — Identify Trust Boundaries

A `pull_request_target` workflow checks out `github.event.pull_request.head.sha` and runs `./gradlew test`. The job holds `packages: write`.

**Question:** Which boundaries were crossed, and what needs fixing?

**Guided answer:** Untrusted PR head executes inside the base context holding package-write permissions; build scripts/plugins run with job privileges. Move builds/tests to `pull_request` or a secretless LOW TRUST job with minimal read-only rights and isolated runners; let only trusted protected-commit jobs publish packages.

### Exercise 2 — No `secrets` in YAML

A PR runs on a `self-hosted` runner with zero `env: SECRET`, yet the runner holds an IAM instance role reading production object storage.

**Question:** Can we claim the job lacks environment secrets?

**Guided answer:** No. Instance roles and network paths are environment identities/credentials too. Move to isolated runners lacking production IAM, restrict networks, scrub leftover state, and audit effective identities.

### Exercise 3 — OIDC “Stores No Secrets”

A PR job holds `id-token: write` because the org migrated from cloud keys to OIDC. Cloud trust policies verify the repository yet omit branch/workflow checks.

**Question:** Is this universally safer?

**Guided answer:** No. OIDC eliminates long-lived keys, yet `id-token: write` still lets the job mint valid tokens and assume cloud roles whenever trust policies are too broad. Remove OIDC from untrusted jobs and lock cloud claims/roles tightly to trusted releases.

### Exercise 4 — CodeQL Alerts Vanish

A PR edits `pom.xml`, breaking CodeQL extraction; dashboards show SQL injection alerts dropped to zero.

**Question:** Was the bug fixed?

**Guided answer:** No. `tool_error`/`coverage_incomplete` never equals security PASS. Fix extraction inside the sandbox, verify query/database scope, and retest the exact code path.

### Exercise 5 — “Signed” Artifact from a PR

A PR emits a ZIP containing a deploy script and matching checksum. A trusted job checks the checksum and executes the script to “avoid rebuilding”.

**Question:** Is the checksum enough?

**Guided answer:** No. A checksum proves only that bytes match what the PR provided. Never run untrusted-artifact scripts with deploy rights; rebuild from protected commits or enforce strict provenance/attestation policies treating all executables as supply-chain risks.

### Exercise 6 — ZAP Scanning Previews

A PR preview shares the staging database and live service tokens for E2E tests. The team argues ZAP is a defensive tool so there is no risk.

**Question:** What is wrong?

**Guided answer:** Untrusted PR app code also executes inside the preview and can access live tokens/DBs. Isolate previews with synthetic data/credentials, network caps, and TTLs; bound ZAP strictly within approved scope.

### Exercise 7 — PR Title in Shell

A `pull_request_target` bot skips checkout yet runs `echo "${{ github.event.pull_request.title }}"` using a write token.

**Question:** Were all untrusted execution paths removed?

**Guided answer:** No. Metadata can alter shell syntax via direct expression interpolation. Pass via `env`, handle strictly as data without `eval`, escape/validate per output context, and minimize token scope.

### Exercise 8 — Self-Approved Scanner Report

A PR commits `security-report.json` with `approved: true`. A privileged downstream `workflow_run` reads it and authorizes production rollout.

**Question:** What must change?

**Guided answer:** PR-originating artifacts never grant approvals. Downstream jobs must parse data strictly while deriving decisions from trusted checks, approvals, and provenance—never letting PR artifacts drive deployment.

### Exercise 9 — Skipped Test Runners

A pipeline runs scans only when a path filter matches; the PR modifies the filter so the scan job never runs. Branch protection does not require that check.

**Question:** What does “CI passed” mean?

**Guided answer:** Insufficient. Required checks/policies must live on protected configs; detect missing/skipped jobs rather than trusting executed jobs alone. Configure path filters carefully around scope and policy.

### Exercise 10 — Verifying the “No Secrets” Rule

Learners build a Java PR scan job setting `permissions: contents: read`, `persist-credentials: false`, and zero `secrets.*`.

**Question:** Is this enough to declare absolute safety?

**Guided answer:** No. Inspect runner identity/networking/volumes, OIDC, dependencies/plugins, scanner configs, artifacts/caches, and effective policies. This is a **strong privilege-reduction layer**, not a substitute for threat modeling and runtime verification.

## 22. Pre-Launch Checklist for Untrusted-Source PR Workflows

- [ ] Identified all untrusted sources: fork PRs, unapproved same-repo branches, dependencies, artifacts, webhooks, and scanner configs.
- [ ] Mapped triggers, checkout refs, build/test scripts, runner identities, and outbound connections.
- [ ] LOW TRUST jobs hold zero repository/organization/environment production secrets.
- [ ] `GITHUB_TOKEN` and all CI job tokens use minimal `permissions` with no excess write rights.
- [ ] `actions/checkout` drops unneeded credentials; checked whether other tokens remain exposed.
- [ ] PR jobs lack `id-token: write` and production cloud instance roles/service accounts.
- [ ] PR runners are ephemeral/isolated with zero shared workspaces/secrets/cached credentials across trust tiers.
- [ ] Runners never mount Docker sockets/sensitive `hostPath` or use `--privileged` without explicit controls.
- [ ] Runner networks/egress/quotas/timeouts are bounded and blocked from sensitive DBs, VPCs, or metadata services.
- [ ] PR build scripts, npm lifecycle hooks, Maven/Gradle plugins, Dockerfiles, and test code treated as executable code.
- [ ] `pull_request_target` never checks out/runs PR heads in privileged jobs; metadata never hits shells raw.
- [ ] `workflow_run`/downstream jobs never execute PR-produced scripts/binaries/artifacts; all data validated.
- [ ] Scanner workflows, required checks, and rulesets protected from being disabled by PRs.
- [ ] Actions, scanner versions, dependencies, and toolchains pinned/governed with controlled updates.
- [ ] Semgrep uses trusted configs and reports execution/coverage separately from alert counts.
- [ ] PR CodeQL extraction/builds run strictly in LOW TRUST, especially for Java/Gradle/Maven.
- [ ] Never elevate whole-job permissions just to upload code-scanning reports; privileged reporters ingest validated data only.
- [ ] Preview ZAP/DAST uses synthetic data and credentials, isolated workloads, bounded active scans, and cleanup.
- [ ] Artifacts, caches, archives, and reports from LOW TRUST tagged untrusted and never executed by trusted jobs.
- [ ] Source refs/SHAs locked across review, branch protection, and release; new pushes re-trigger checks per policy.
- [ ] Trusted releases use protected workflows/commits, artifact provenance, approvals, and narrowly scoped short-lived credentials.
- [ ] Cloud OIDC trust policies constrain repo/ref/workflow/environment cleanly rather than repo name alone.
- [ ] Logs, PR comments, SARIF/JSON reports, and artifacts strip secrets/PII with strict ACLs and retention.
- [ ] Synthetic canary fixtures test permissions; never probe or transmit production credentials to “prove” controls.
- [ ] CI/CD explicitly reports `execution`, `coverage`, `security_result`, and `trust_boundary`, never turning tool errors into PASS.
- [ ] Findings have DRIs, priorities, and remediation plans; exceptions require approval and expiration.
- [ ] Revocation/rotation and incident playbooks exist whenever runners/PRs accidentally held sensitive credentials.
- [ ] Effective permissions audited across workflows, runners, and external identities—not YAML alone.
- [ ] Post-remediation regression tests verify PRs still scan yet cannot acquire release privileges.

**Key takeaway:** PR code, dependencies, and unapproved artifacts are **untrusted inputs**, and even “build/test/scan” commands can execute contributor-controlled code. The core defense is **keeping secrets and environment privileges completely out of the LOW TRUST zone**, using isolated runners, bounding tokens/OIDC/networks, and never passing executable artifacts into privileged jobs. Post-review and merge, only trusted pipelines backed by commit/artifact provenance receive short-lived scoped deploy credentials. Semgrep and CodeQL screen code pre-merge; ZAP tests isolated previews; and quality gates must verify both **trust-boundary integrity** and **scanner health/coverage**, not merely a “green CI checkmark”.
