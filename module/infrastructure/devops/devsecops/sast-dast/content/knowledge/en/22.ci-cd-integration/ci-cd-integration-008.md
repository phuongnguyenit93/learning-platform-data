# Configuring Least Privilege for Scanners, Runners, and Credentials

## 1. When Security Tools Become High-Privilege Entry Points

A DevSecOps team adds Semgrep, CodeQL, and OWASP ZAP to CI/CD. For “convenience”, the pipeline uses a personal access token (PAT) with repository admin rights, a staging Admin account, and a self-hosted runner reachable from multiple internal networks. Secrets sit in job-wide environment variables, and every pull request can execute scripts before scanning.

This creates a paradox: **a pipeline built to find vulnerabilities can become a vector leaking source code, credentials, or business data**. An external pull request can carry untrusted build scripts; an overbroad scan config can hit production or identity providers; a ZAP/HAR artifact can retain live session cookies.

The fix is not “skip CI security” but **separating trust boundaries, scoping privileges per identity, issuing just-in-time credentials, and proving scanners only perform authorized actions**.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The module spans distinguishing **SAST** (Semgrep, CodeQL) from **DAST** (OWASP ZAP), reading results, verifying false positives, and integrating checks into pipelines. This lesson focuses on the often-overlooked foundation: **least privilege for scanners, runners, and credentials once automated**.

### Learning Outcomes

After this lesson, learners can:

1. Identify all **principals** in a pipeline: CI tokens, scanners, runners, cloud roles, API test accounts, artifact stores, and approvers.
2. Design permissions across **action – resource – environment – duration – identity** instead of granting one Admin token to every job.
3. Split pipelines into **untrusted PR SAST** and **trusted authenticated DAST** with distinct secrets and networks.
4. Configure baseline restrictions for GitHub Actions, GitLab CI, runners/containers/Kubernetes, and cloud OIDC federation.
5. Manage secret lifecycles: issuance, injection, masking, rotation, revocation, log/artifact hygiene, and leak response.
6. Provision two or more test accounts for **BOLA/IDOR** cases without using Admin rights just to “scan everything”.
7. Verify authorization accuracy with positive/negative controls, auth smoke checks, egress guardrails, scan statuses, and artifact ACLs.
8. Connect SAST/DAST results and **`NOT_COVERED/SCAN_ERROR`** states into CI/CD release gates.

## 2. Least Privilege Runs Through the Entire Chain

The **Principle of Least Privilege (PoLP)** requires each principal to hold only **the permissions needed for a specific task**, on exact resources, for the required window.

In CI/CD, ask not only “what rights does the scanner need?” but also:

- **Who** is executing? Runner OS account, CI job token, scanner process, test user, or cloud role?
- **Doing what?** Reading source, fetching dependencies, uploading SARIF, issuing read API calls, modifying fixtures, managing cloud infra, or deploying?
- **On what?** Which repository, branch, test tenant/project, secret path, or staging host?
- **When?** Every PR, post-merge, post-approved deployment, or periodic scan?
- **From where?** Hosted runner, self-hosted runner, Kubernetes namespace, QA network, or developer workstation?
- **With what evidence** that boundaries held? Audit events, identity claims, test cases, policy checks, and redacted logs.

### 2.1. Five Dimensions to Constrain

| Dimension | Over-Privileged | Properly Bounded |
|---|---|---|
| **Action** | CI token has admin rights on all repositories. | `contents: read` for checkout; report upload right only on exact upload job. |
| **Resource** | Cloud role reads all buckets/secrets. | Only security-staging fixture buckets/secret paths. |
| **Environment** | Shared credentials across staging and production. | Distinct credentials and roles; active DAST only on approved staging. |
| **Duration** | Non-expiring PAT stored long-term on runners. | Short-lived tokens or OIDC federation; revoked post-job or on leak. |
| **Identity/Context** | Every PR accesses secrets and private runners. | Untrusted PRs get zero secrets; protected branches/environments enforce extra controls. |

### 2.2. Defense in Depth for Scanners

Even if one control is misconfigured, other layers limit blast radius: low-privilege scanner tokens, runners lacking cloud admin roles, network egress blocked from production, raw secrets stripped from artifacts, narrow CI tokens, and short secret TTLs.

**One right layer does not compensate for broken ones.** A staging API read-only token still leaks other tenants' data if given an overbroad role; a scanner lacking cloud credentials can still knock over an API if active scanning runs uncapped.

## 3. Inventory Every Identity in the Pipeline

A typical pipeline spans **multiple privilege layers**:

| Principal | Resources Usually Needed | Never Grant by Default |
|---|---|---|
| **CI workflow/job token** | Source checkout, commit metadata, authorized result upload. | Repo admin, policy edits, secret writes, production deploys. |
| **Semgrep process** | Source code in scope and approved rule packs. | Production credentials, broad internal networks, source write access during scan. |
| **CodeQL process** | Source/build inputs, analysis output upload. | Cloud admin, app API tokens, protected-branch write rights. |
| **ZAP process** | Exact staging target, test traffic, test auth configs. | Production/IdP/partner active scans, one shared Superadmin token. |
| **CI runner OS account** | Workspace and compute to run the job. | Host root, shared Docker socket, all-project secret mounts. |
| **Kubernetes ServiceAccount** | Often zero Kubernetes API rights. | `cluster-admin` or default `automountServiceAccountToken`. |
| **Cloud federated role** | Read exact fixtures/secrets or write designated artifacts. | Cloud `*` wildcards, production environments. |
| **Test user A/B** | Fixture objects needed for positive/negative cases. | Admin privileges or real customer data. |
| **Artifact publisher** | Write redacted reports to store with explicit TTL. | Public buckets, full pipeline logs/secrets access. |
| **Human reviewer** | Read evidence / approve exceptions per role. | Ad-hoc runner privilege escalation or raw credential access. |

Just because a CI operator holds platform admin rights does not mean **a job executing untrusted code** needs those rights.

### 3.1. Secret Flow Model

```mermaid
flowchart TD
    PR["Pull request / external code"] --> J1["PR SAST job, zero secrets"]
    J1 --> R1["Redacted SAST report"]
    M["Protected main + approved deploy"] --> J2["Trusted staging security job"]
    S["Secret manager / OIDC federation"] -->|"Short-TTL token, staging scope"| J2
    J2 --> Z["ZAP / API test runner"]
    Z --> G["Scoped staging gateway"]
    G --> A["Test tenant A / B"]
    Z --> R2["Redacted evidence"]
    R1 --> V["Review / triage"]
    R2 --> V
    PR -. "No direct path to secrets" .-> S
```

The objective is **zero direct paths from untrusted PR code to staging/production secrets**. Diagrams never replace actual trust-policy configuration and runtime verification.

## 4. Classifying Trust Levels of CI Events

CI triggers from diverse sources:

- Pull requests from forks or external contributors.
- Pull requests from internal branches.
- Pushes/merges to protected branches.
- Tags/releases generated by workflows.
- Scheduled runs.
- Manual dispatches or approval-gated jobs.
- Reusable workflows invoked by external repositories.
- Bot/dependency updates and template workflows.

**Event names are not proof of trusted code.** An internal pull request can still carry unreviewed code; a `main` workflow can invoke scripts from unverified artifacts. Inspect **source commit, actor, branch protection, environment approvals, and executed commands**.

### 4.1. Trust Matrix by Pipeline Type

| Pipeline | Runs PR Code? | Secrets and Cloud Roles? | Permitted Environment |
|---|---|---|---|
| **PR SAST lint/scan** | Yes; treat as untrusted. | Zero staging/production secrets; read-only CI token if enough. | Isolated runner with no sensitive internal access. |
| **PR unit tests** | Can run PR-supplied code. | Non-sensitive fixtures/fake credentials only; no staging admin. | Isolated ephemeral test environment. |
| **Merge to protected main** | Passed review controls yet still needs least privilege. | Scoped staging secrets per job/environment. | Designated staging. |
| **Scheduled authenticated DAST** | Uses approved artifacts/revisions. | Time-limited test user tokens scoped to schedule. | Staging with guardrails. |
| **Manual active scan** | Approved job and configuration. | Dedicated role, per-session test secrets. | Explicit scope, monitor with stop authority. |
| **Production smoke/passive** | Strict product policy and approval only. | Low-privilege identity; zero active payloads. | Approved read-only operation allowlist. |

### 4.2. Special Risk of High-Privilege Events

In GitHub Actions, `pull_request_target` runs in a different privilege context than `pull_request` and can access elevated tokens/secrets. **Never check out and run the head commit of an untrusted PR inside such a workflow.** If workflows must label, comment, or inspect metadata, treat PR fields as **untrusted inputs** rather than running PR scripts/configs under privileged credentials.

Watch for the same pattern on other platforms: any job accepting contributor input while holding access to secrets or cloud admin APIs.

### 4.3. Protected Branches Do Not Replace Approved Environments

Branch protection restricts who merges, not which endpoints a scanner hits. For credentialed jobs, combine:

- Branch/tag/environment restrictions.
- Trusted workflow definitions and pinned dependencies.
- Minimal job permissions.
- Target allowlists and network policies.
- Environment approvals where warranted.
- Audit logs for credential issuance and resource access.

## 5. Designing Two Distinct Pipelines: PR SAST and Staging DAST

### 5.1. Recommended Flow

```mermaid
flowchart TD
    A["PR / change request"] --> B["Source-only Semgrep, CodeQL, secret scan"]
    B --> C["Review findings and rule coverage"]
    C --> D["Merge to protected branch"]
    D --> E["Build artifact with commit/digest"]
    E --> F["Deploy staging + service health"]
    F --> G["Auth smoke, test fixtures A/B"]
    G --> H["ZAP passive + API tests"]
    H --> I{"Active scan approved?"}
    I -- "Yes" --> J["Select endpoints + rate + cleanup"]
    I -- "No" --> K["Record active NOT_COVERED per policy"]
    J --> L["Triage, readback, and evidence"]
    K --> L
    L --> M["Release gate with coverage and blockers"]
```

**SAST needs no application login tokens** to read source code. **DAST needs runtime credentials**, so it belongs in a higher-trust context post-staging deploy and pre-release.

### 5.2. Security Boundaries Between Jobs

- PR SAST jobs must never **write scripts/artifacts** later executed by privileged DAST jobs.
- When DAST consumes build artifacts, verify **provenance, digests, and approval policies**.
- Artifacts carrying PR scripts remain **untrusted code**, even when downloaded by protected-branch jobs.
- Never share workspaces, Docker daemons, writable caches, or runner state across trust domains without strong isolation.
- SAST/DAST results are **untrusted data** when rendered in UIs/tickets; guard against command injection via branch names, file paths, or finding text.

## 6. GitHub Actions Permissions: Minimize at Both Workflow and Job Levels

Illustrative pipeline for PR source scanning **without application credentials**:

```yaml
# GitHub Actions concept, not a complete configured workflow.
name: PR SAST
on:
  pull_request:

# Restrict GITHUB_TOKEN across all jobs by default.
permissions:
  contents: read

jobs:
  sast:
    runs-on: ubuntu-latest
    steps:
      # In real usage, replace <REVIEWED_FULL_COMMIT_SHA>
      # with the exact vetted commit SHA of the action.
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      # Scanner path/command below is illustrative: install a pinned
      # Semgrep version inside a trusted image/runner.
      - name: Scan source without app secrets
        run: |
          semgrep scan --config rules/security/ --json --output semgrep-results.json src
```

**Explanation:**

- `permissions: contents: read` restricts `GITHUB_TOKEN` for the job; never grant `actions: write`, `contents: write`, `id-token: write`, or `administration` by default.
- `persist-credentials: false` keeps Git credentials out of the checked-out workspace; still control scripts/dependencies executed in the job.
- `runs-on: ubuntu-latest` represents an ephemeral hosted runner; in production consider version pinning and runner governance.
- Never pass `secrets.STAGING_TOKEN` into `env` or scanner commands in PR workflows.
- Rule paths/commands are illustrative; this lesson **creates no rule or workflow files**.
- Placeholder SHAs must be replaced with vetted commits. **This YAML cannot run as-is** because action refs contain placeholders and the scanner must be installed.

### 6.1. Uploading CodeQL/SARIF Results

If a job **genuinely must upload code scanning results** via GitHub API, it may need `security-events: write` alongside `contents: read`:

```yaml
# Only on the authorized upload job.
permissions:
  contents: read
  security-events: write
```

**Never grant security-events write across all jobs because one job uploads.** Available permissions for fork PRs vary by event/repo policy; test exact workflows and handle upload denials as **`REPORT_UPLOAD_FAILED`**, never silently claiming publication succeeded.

### 6.2. `GITHUB_TOKEN` vs Personal Access Tokens

`GITHUB_TOKEN` is a platform-issued job credential governed by `permissions`. Personal Access Tokens (PATs) carry owner-wide scopes, lifetimes, and broad repository reach, amplifying risk if reused.

**Prefer job tokens and narrowly scoped GitHub App tokens** wherever sufficient; never drop an org-admin PAT into CI to fix a routine checkout or upload error.

### 6.3. Notes on Checkouts and Dependency Actions

- Pin actions by **vetted full commit SHA**; check update sources and provenance.
- Pin scanner images/versions per policy; verify checksums/digests where applicable.
- Never run `curl | bash` on unvetted scripts inside secret-bearing jobs.
- Never run PR package-install/build lifecycle hooks on runners holding production credentials.
- Inspect permissions of reusable workflows and composite actions—they run commands beyond the YAML you read directly.
- Never rely solely on GitHub log masking to protect data already exfiltrated over the network.

## 7. DAST Jobs with Staging Secrets Only in Trusted Contexts

Authenticated DAST must **stay off the PR path** and run only after approved staging deployments. Illustrative GitHub Actions structure:

```yaml
# ARCHITECTURAL SAMPLE: placeholder SHA, test harness, and secrets
# must be replaced with real configs; not copy-paste runnable.
name: Staging security verification
on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: security-staging-verification
  cancel-in-progress: false

jobs:
  dast:
    if: github.ref == 'refs/heads/main'
    environment: security-staging
    runs-on: [self-hosted, security-staging-isolated]
    timeout-minutes: 25

    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Auth smoke and authorized DAST test matrix
        env:
          STAGING_BASE_URL: https://staging.example.test
          TEST_TOKEN_A: ${{ secrets.DAST_TEST_TOKEN_A }}
          TEST_TOKEN_B: ${{ secrets.DAST_TEST_TOKEN_B }}
        run: |
          # Hypothetical team script using approved fixtures/test routes only.
          # Never print raw tokens, request bodies, or HTTP history to logs.
          ./scripts/security/auth-smoke-and-authorization-tests.sh
```

### 7.1. Why Each Guardrail Matters

- `if: github.ref == 'refs/heads/main'` prevents running on non-main branches in this template; **it does not replace** branch/environment protection policies.
- `environment: security-staging` should enforce branch rules, approvals, and scoped secrets in the CI platform.
- Runners must be **dedicated/isolated to the staging trust domain**, never shared self-hosted hosts processing untrusted PRs.
- `timeout-minutes` bounds overall job duration, yet does not replace per-request timeouts or scan scopes.
- Tokens A/B are **two separate low-privilege test identities**, never an Admin token used “to avoid 403s”.
- Never print `TEST_TOKEN_A/B`, pass tokens in CLI args or URLs, or upload raw requests/responses.
- `./scripts/...` is a **hypothetical test harness name** not created here. Real projects must review, pin by trusted commit, and include assertions and cleanup.

### 7.2. Environment Protection Is Part of Policy

Runner or YAML configs alone do not secure an environment. Verify on the CI platform:

- Only protected branches/revisions may run secret-bearing jobs.
- Sensitive operations require human reviewers/approvals per policy.
- Which repositories share that runner group and environment?
- Who can invoke the job via reusable workflows or manual dispatch?
- Are staging secrets distinct from production and expiring regularly?
- Are workflow edits protected by reviews/`CODEOWNERS`?

### 7.3. Never Let PR Scripts Hijack DAST Jobs

Even when DAST runs only on `main`, risk persists if it downloads and **executes** artifacts/scripts from unreviewed PRs, or if shared runners keep PR-writable workspaces/caches. Control code/artifact inputs to privileged jobs, verify digests/commits, and separate runners.

## 8. GitLab CI and Other Platforms: Identical Principles

GitLab CI, Jenkins, Azure Pipelines, and others use different terminology for the same goals: **low-privilege job tokens, protected variables/environments, isolated runners, and trusted code sources**.

This GitLab CI snippet illustrates required concepts, not a complete production config:

```yaml
# .gitlab-ci.yml — educational layout requiring project-specific setup.
staging_authz_checks:
  stage: security
  tags:
    - security-staging-isolated
  environment:
    name: security-staging
  resource_group: security-staging-authz
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: on_success
    - when: never
  script:
    # Tokens provided via protected/masked/hidden variables
    # or external secret stores, never literals in YAML.
    - ./scripts/security/auth-smoke-and-authorization-tests.sh
```

**Notes:**

- Masked/hidden variables **do not protect against malicious code running inside the job**; they merely reduce visibility in UIs/logs.
- Protected variables and runners depend on GitLab project/group settings, not `rules` in YAML alone.
- `resource_group` reduces concurrent test collisions on shared fixtures; still enforce cleanup and transaction controls.
- Runner tags merely **select runners**; they do not guarantee host isolation or restrict which projects use them.
- In Jenkins, apply the same pattern via scoped credential bindings, isolated agents/pods, and job/branch approvals—never one shared Admin service account.

## 9. Runners Must Never Inherit Infrastructure Admin Rights

### 9.1. Runner Types and Threat Vectors

| Type | Benefit | What to Harden |
|---|---|---|
| **Hosted ephemeral runner** | Better per-job isolation when properly run by platform; minimal leftover state. | Job token rights, action/dependency supply chain, network egress, artifacts/secrets. |
| **Self-hosted runner** | Accesses private staging networks; custom toolchains. | Shared disks/caches, host filesystems, service accounts, cloud instance roles, Docker sockets, cross-job residue. |
| **Kubernetes ephemeral pod runner** | Separates namespaces/SAs/networks and destroys pods post-job. | Cluster RBAC, pod security, images, network policies, secret mounts, node isolation, artifacts. |

Neither are all hosted runners automatically safe nor all self-hosted runners inherently wrong. What matters is the **threat model of the code executing on the runner**.

### 9.2. Dangerous Runner Privileges

- **Host root** or privileged containers.
- Mounting shared `/var/run/docker.sock`: often equivalent to full host control.
- Mounting `~/.aws`, kubeconfigs, SSH keys, VPN credentials, or unneeded cloud metadata IAM roles.
- Cross-project/cross-trust-tier workspaces or caches writable by untrusted jobs.
- Kubernetes `ServiceAccount` with `cluster-admin` or broad verbs/resources.
- Network routes to production databases or metadata endpoints unneeded by scanners.
- Runners permitted to deploy or delete cloud infra when scans only need HTTP GETs.
- Log/trace collectors dumping entire process environments or secret files.

**Granting network access to staging does not mean granting access to every secret inside staging.**

### 9.3. Runner Hardening Checklist

1. Separate runner pools for secret-bearing jobs vs untrusted PR jobs.
2. Use short-lived jobs/containers; purge filesystems and credentials after each run.
3. Run non-root where tools support it; avoid privileged mode and Docker socket mounts unless strictly required.
4. Apply OS/container hardening (`seccomp`/AppArmor/SELinux) suited to your stack.
5. Mount only exact required directories and secrets; consider read-only root filesystems.
6. Block unneeded cloud metadata endpoints and unauthorized egress.
7. Set CPU/memory/PID/time caps and scan kill mechanisms.
8. Verify image provenance, digests, and dependency scans; avoid floating `latest` tags.
9. Never reuse PR workspaces for credentialed DAST.
10. Audit runner registrations/accounts and revoke immediately if compromised.

## 10. Kubernetes: Least-Privilege ServiceAccounts and Pod Isolation

A ZAP or API test job in Kubernetes **rarely needs to call the Kubernetes API**. Use a dedicated ServiceAccount **with zero privileged RoleBindings** and disable auto-mounted tokens.

Condensed Pod example:

```yaml
# PSEUDOCONFIG: replace image digest, registry, args, endpoints,
# network policies, and volumes per your real system; do not copy-run.
apiVersion: v1
kind: Pod
metadata:
  name: dast-example
  namespace: security-staging
  labels:
    app: security-scanner
spec:
  serviceAccountName: dast-runner
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-test
      image: registry.example.test/security/api-test@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "200m", memory: "256Mi"}
        limits: {cpu: "1000m", memory: "1Gi"}
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir: {}
```

### 10.1. Meaning of Configuration Choices

- `serviceAccountName: dast-runner` assigns a dedicated Kubernetes identity yet **grants zero rights by name alone**.
- `automountServiceAccountToken: false` prevents mounting Kubernetes API tokens into pods that do not need them.
- `runAsNonRoot`, `allowPrivilegeEscalation: false`, dropped capabilities, and `seccompProfile` reduce escalation surfaces.
- `readOnlyRootFilesystem` forces writes into explicit mounts like `/tmp`.
- Resource limits and ephemeral pods contain impact from hung or misbehaving scanners.

**Not every configuration works out of the box with real ZAP images**, which may need write access to `/zap/wrk`, certificate stores, or other directories; inspect filesystem layouts and volume permissions for pinned images. Placeholders here **do not represent live deployed resources**.

### 10.2. NetworkPolicy Is Complementary, Not an Out-of-the-Box DNS Allowlist

Standard Kubernetes `NetworkPolicy` operates primarily on pod/namespace selectors and IP blocks per CNI support; it **does not natively provide full DNS/FQDN allowlisting** by arbitrary domain names. If a scanner targets `staging.example.test` backed by dynamic IPs or a CDN, you may need an egress gateway or Layer-7 network policies.

Permit **only required DNS, TLS, and auth endpoints**, while blocking production, metadata, and out-of-scope third parties. Verify actual CNI enforcement; an unenforced YAML `NetworkPolicy` provides zero isolation.

### 10.3. Do Not Share Permissions Between Scanners and Deployments

A deployment runner needs write rights in the staging namespace; a scanner needs only **to read/call staging APIs**. Separate deploy jobs/ServiceAccounts from scan jobs so ZAP never inherits `pods: create`, `secrets: get`, or `cluster-admin` simply by running in the same cluster.

## 11. Lifecycle Management of Secrets

CI secrets go beyond API tokens. They include:

- Test account passwords, OAuth client secrets, refresh tokens.
- Staging application API tokens.
- CI job tokens, GitHub App tokens, or PATs.
- SSH deploy keys and registry credentials.
- Cloud access keys or OIDC credentials.
- TLS client certificates / mTLS private keys.
- Tokens uploading SARIF/reports to external services.
- Session cookies generated inside browser/ZAP contexts.
- Database/queue credentials when fixture setup is authorized.

### 11.1. Lifecycle Stages to Manage

```mermaid
flowchart LR
    A["Issued by trusted source"] --> B["Scoped permissions and TTL"]
    B --> C["Stored in secrets manager"]
    C --> D["Injected into approved job"]
    D --> E["Used in scope, unlogged"]
    E --> F["Expired / revoked / rotated"]
    F --> G["Audited + artifacts cleaned"]
```

Once a secret is no longer needed, invalidate it properly; **unsetting an environment variable on a runner never revokes a backend token**.

### 11.2. Static Secrets vs Dynamic Credentials

| Issuance Method | Strength | Risk / Watch Out For |
|---|---|---|
| Static PAT/API key in CI vault | Easy with legacy systems lacking federation. | Often over-scoped, hard to revoke per job, needs rotation and audits. |
| Dynamic secret from secrets manager | Short leases/TTLs, per-job policies. | Must authenticate runner, scope secret, and audit cleanly. |
| OIDC federation → cloud role | Eliminates long-lived cloud keys in repo settings. | Broad `aud`/`sub`/repo/environment trust policies remain risky. |
| Ephemeral app test user token | Scoped strictly to test fixtures/roles. | Can leak in HTTP History/HAR; requires TTL and revocation. |
| mTLS client certificate | Binds connections to client identity where supported. | Protect private keys, rotation, trust chains, and network scope. |

**Dynamic does not automatically mean least privilege.** A 5-minute temporary role carrying `AdministratorAccess` is still wildly over-privileged.

### 11.3. Secret Hygiene Rules

- Never place literal secrets in YAML, scripts, Dockerfiles, image layers, READMEs, or test fixtures.
- Never pass tokens in URL query strings/paths or bake them into generated frontend configs.
- Avoid CLI arguments that surface in process lists or logs.
- Environment variables can be read by child processes and tools in the same job; **never treat env vars as an isolation boundary**.
- Prefer short-lived secret files/volumes with tight file permissions; never mount whole secret directories.
- Mask/redact requests, responses, and headers in scanner artifacts and logs.
- Scope secrets to the exact job needing them, not workflow/global defaults.
- Separate credentials for test A, test B, admin-test, and deployment; never reuse production credentials.
- After revocation/rotation, verify the system **genuinely rejects the old credential**.

## 12. OIDC Federation: Eliminating Long-Lived Cloud Keys

CI platforms can mint OIDC identity tokens for jobs. Cloud providers verify token claims against trust policies before issuing short-lived role credentials.

```mermaid
sequenceDiagram
    autonumber
    participant J as Approved CI job
    participant O as CI OIDC provider
    participant C as Cloud STS / identity service
    participant S as Staging fixture secret
    J->>O: Request OIDC token for job context
    O-->>J: Short-lived ID token
    J->>C: Exchange ID token, request limited role
    C->>C: Verify issuer/audience/subject and trust policy
    C-->>J: Temporary cloud credentials
    J->>S: Read exact permitted staging secret
    S-->>J: Short-lived test material
```

### 12.1. Which GitHub Actions Permission Is Required?

A job requesting an OIDC token declares:

```yaml
# Only in the exact job performing federation.
permissions:
  contents: read
  id-token: write
```

**`id-token: write` grants zero AWS/Azure/GCP rights by itself.** It lets the job request an OIDC token; **cloud trust policies and role permissions** determine what that token exchanges for. Still, enabling it in untrusted PR jobs expands abuse surfaces if cloud trust policies are loose.

### 12.2. Which Claims Should Trust Policies Bind?

Depending on provider and CI platform, constrain at least:

- Exact registered CI OIDC issuer.
- Exact expected audience for the provider/token exchange endpoint.
- Exact repository/project—avoid org-wide wildcards unnecessarily.
- Approved ref/branch/tag.
- Environment and approval requirements.
- Reusable workflow identity or workflow reference where architecture relies on them.
- Only cloud roles/resources needed by **this specific job**.

Conceptual example—**not deployable IAM policy syntax**:

```text
Allow OIDC token exchange only when:
  issuer     = trusted CI OIDC issuer
  audience   = cloud token exchange endpoint
  repository = organization/security-demo
  ref        = refs/heads/main
  environment = security-staging
Then grant:
  role       = staging-security-fixture-reader
  resource   = security-test-fixtures only
  lifetime   = short
```

**Verify exact subject-claim semantics:** some platforms encode environment/ref differently into `sub` when protected environments are used. Never copy-paste illustrative strings as IAM syntax. Configure and test on your real cloud provider, especially across reusable workflows and multi-repo setups.

### 12.3. OIDC Does Not Stop In-Job Exfiltration

Once a job holds temporary cloud credentials, **any code running inside that job with the same privileges** can use them. Minimize executable dependencies, never run unreviewed PR scripts inside OIDC-enabled jobs, and constrain network/role actions.

## 13. Tokens for Semgrep and CodeQL

### 13.1. Semgrep for PRs

Scanning local source files requires Semgrep to read files in scope—usually **needing zero running-application API tokens**. Depending on deployment/plan, it may need a token for a findings/rules management platform; if so, scope that token tightly and never expose it to untrusted PRs without explicit policy.

Illustrative command:

```bash
# Scans only checked-out repo/workspace; zero staging API tokens needed.
semgrep scan --config rules/security/ --json \
  --output semgrep-results.json src/
```

`rules/security/` is an example path; this lesson **creates no rule files**. Production jobs require pinned Semgrep versions, output/error verification, and trusted rule sources. If rules come from PRs, treat them as untrusted config needing review and never execute rule-pack helper scripts outside policy.

### 13.2. CodeQL for Code Scanning

CodeQL may need:

- Read access to source/build artifacts per language and build mode.
- Local runner disk to build databases and temporary analysis outputs.
- Read access to approved query packs/models.
- Upload rights for SARIF/security analysis if using repository code scanning.

**Never grant source write/push or cloud deploy rights just so CodeQL can upload SARIF.** Separate analysis and upload into proper privilege contexts when needed, and account for fork PR policies so blocked uploads never masquerade as passing scans.

### 13.3. Protecting SAST Outputs

SARIF/JSON can hold source paths, code snippets, internal endpoints, config data, or **literal secrets** around findings. Before saving artifacts/tickets:

- Enforce repo-appropriate viewer permissions.
- Cap retention and prevent accidental public artifacts.
- Apply redaction/snippet-trimming rules per policy.
- Check scanner errors and skipped files; never report “0 findings” when parsers failed.
- Never interpolate branch names, filenames, or finding text into shell commands in downstream automation.

## 14. DAST Test Accounts: Low-Privilege Yet Enough to Produce Proof

DAST sends live requests against running apps. If the scanner uses only an Admin token, **BOLA/BFLA** tests lose meaning because Admin is allowed to read objects forbidden to normal users.

### 14.1. Fixtures and Principals

Suppose staging has:

| Test Principal | Tenant | Role | Resource | Sample Permission |
|---|---|---|---|---|
| **Anonymous** | None | Public | Catalog | Public endpoints only. |
| **Customer A** | Alpha | Viewer | Order A-017 | Reads A's orders, denied B's. |
| **Customer B** | Beta | Viewer | Order B-019 | Reads B's orders, denied A's. |
| **Editor A** | Alpha | Editor | Project A-101 | Edits allowed fields in A; denied tenant B. |
| **Admin-Test** | Scoped test tenant | Admin | Admin fixture | Dedicated approved job only; never default token. |
| **Scanner anonymous** | None | Unprivileged | Public endpoints | Approved passive/read-only routes only. |

### 14.2. Positive and Negative Controls

```text
Customer A + GET /api/orders/A-017 -> expected 200 JSON order A
Customer B + GET /api/orders/B-019 -> expected 200 JSON order B
Customer A + GET /api/orders/B-019 -> expected 403/404, no B data
Customer B + GET /api/orders/A-017 -> expected 403/404, no A data
Anonymous  + GET /api/orders/A-017 -> expected deny
```

All IDs are **lab fixtures**, not guesses against real data. Interpret `403/404` per your API contract rather than hardcoding one universal status across all systems.

### 14.3. Never Create an All-Powerful “Scanner Service Account”

A `security-scanner-admin` service account sounds convenient yet hides object-level permission bugs. To scan Admin features, run a **separate job with a tenant-scoped `Admin-Test` identity**, explicit approval, bounded traffic, and cleanup. Normal user cases must execute as actual normal users.

### 14.4. Scope Tokens per Test Set

- Token A runs only on A's test cases.
- Token B never accidentally carries A's session cookie.
- Never share browser profiles, ZAP contexts, or token refresh state across two users.
- Align TTL/refresh with scan length; report auth expiry instead of bypassing it.
- If a token expires mid-run, treat remaining cases as **`AUTH_NOT_READY/NOT_COVERED`**, never verified denials.
- Never use real customer credentials to verify ownership.

## 15. ZAP: Authentication Scope, Privileges, and Active Scan Limits

### 15.1. Distinguish Three Activities

1. **API/OpenAPI import:** loads operation contracts and parameters; proves no runtime coverage by itself.
2. **Passive scan:** analyzes observed requests/responses; passive rules inject no attack payloads, yet **spiders/crawlers still issue requests**.
3. **Active scan:** sends mutated inputs actively and can trigger side effects, WAF blocks, rate limits, or data changes.

**Never hand ZAP Admin credentials or enable blanket active scans** just to boost scanned URL ratios. Fixture-backed authorization tests usually deliver far more assurance than blind active scans ignorant of workflows.

### 15.2. Scope Must Span Both Network and Application

| Scope Type | Example | Enforcement |
|---|---|---|
| **Host/environment** | `https://staging.example.test` | Target allowlist + network egress policies. |
| **Path/method** | `GET /api/catalog/**`, `GET /api/orders/{id}` | ZAP context include/exclude + test harness. |
| **Role/token** | Customer A and Customer B | Auth contexts + identity isolation. |
| **Data** | Alpha/Beta tenant fixtures | API test seed/cleanup + ownership contracts. |
| **Side effects** | Avoid payments/email/deletes | Operation denylist + mocks/sandboxes + approvals. |
| **Load & duration** | Concurrency, RPS, max duration | Tool config, throttling, job timeout, kill switch. |
| **External origins** | IdPs, CDNs, analytics, vendors | Never active-scan outside authorization. |

ZAP URL include/exclude rules **do not replace** network egress controls when hosts rewrite/redirect; network guardrails **do not know** whether a staging `POST` mutates data. Combine both.

### 15.3. Example Testing Strategy

```mermaid
flowchart TD
    A["Deploy staging"] --> B["Auth smoke for exact principals"]
    B --> C{"Auth valid and JSON routes?"}
    C -- "No" --> X["AUTH_NOT_READY / NOT_COVERED"]
    C -- "Yes" --> D["Capture requests via harness/Proxy"]
    D --> E["Passive findings + A/B authz tests"]
    E --> F{"Approved for active scan?"}
    F -- "No" --> G["Active NOT_COVERED, record rationale"]
    F -- "Yes" --> H["Operation allowlist + fixtures + limits"]
    H --> I["Monitored active scan"]
    I --> J["Readback state + cleanup"]
    G --> K["Evidence + release gate"]
    J --> K
    X --> K
```

### 15.4. When Write Operations Need Testing

Prevent impact on real data and external services using payment sandboxes, test email sinks, isolated queue namespaces, tenant fixtures, and restoration. Verify side effects after responses, not HTTP status alone. Without safe preconditions, record **`NOT_COVERED_BY_ACTIVE_SCAN`** and build targeted integration tests instead.

## 16. Scanners Must Never Escalate Scope via URLs or Redirects

A staging request can redirect to an IdP, CDN, another host, or an out-of-scope resource. When configuring scanners:

- Lock down an **origin allowlist** before importing OpenAPI; inspect `servers` URLs carefully.
- Enforce redirect policies checking the final destination hostname before sending requests or credentials.
- Never forward `Authorization: Bearer` headers automatically to different origins.
- Watch HTTP proxy rules, DNS rebinding, URL normalization, and secret-bearing query strings.
- Never active-scan IdP login/authorize/logout pages or partner domains without authorization.
- Never let tools ingest dynamic target URLs from untrusted PR descriptions/comments.
- Enforce network egress denials for out-of-scope targets even if a script tries calling them.
- Log out-of-scope blocks/redirects as **`OUT_OF_SCOPE_BLOCKED`**, never as third-party DAST findings.

### 16.1. Why Manual Header Injection Is Risky

If a test harness copies raw `Authorization` headers across redirects, tokens can leak to unintended origins. Use HTTP clients with origin-aware redirect/auth rules and test redirect behavior against a **team-owned test origin**, never third-party domains.

## 17. Protecting Data Captured by Scanners and Runners

The goal is not only keeping secrets out of outbound scanner traffic; **scanner reports themselves can leak secrets**:

| Artifact / Source | Data Potentially Captured | Countermeasure |
|---|---|---|
| ZAP HTTP History/session | `Authorization` headers, cookies, JSON responses, PII. | Tight scope, pre-export redaction, tight ACLs and retention. |
| HAR/browser traces | Request/response bodies, tokens, URLs, session state. | Save only when necessary, use synthetic data, redact artifacts. |
| CI stdout/stderr | Secrets in CLI args, debug envs, tool configs. | Disable verbose dumps, never echo secrets, mask + review scripts. |
| Semgrep/CodeQL reports | Source snippets, paths, literal credentials. | Private result stores, redaction, access controls. |
| Container logs | Environment dumps, app stack traces, proxy headers. | Structured allowlisted logging; never log raw requests. |
| Workspaces/caches | Configs, scanner contexts, downloads, temp tokens. | Ephemeral isolated filesystems, cleanup, cache policies. |
| Object storage | SARIF/JSON/HTML, screenshots, test fixtures. | Minimal IAM, encryption at rest, TTL, auditing, never public. |
| Tickets/chat notifications | Finding summaries, evidence links. | Scoped links only; never paste full requests/tokens. |

### 17.1. Masking Alone Is Not Enough

CI masking matches registered patterns/values. Secrets transformed via Base64, URL encoding, truncation, or JSON escaping bypass masks, and PII bodies are rarely masked automatically.

**Prefer not generating or emitting sensitive data at the source.** Where HTTP evidence is needed for triage, redact prior to publishing, keeping raw traces strictly in tightly controlled, short-TTL stores.

### 17.2. Never Treat PR Artifacts as Harmless Data

A SARIF file, JSON report, or filename influenced by a PR may be read by a privileged job. If pipelines pass text fields into shell commands or fetch URLs from unverified data, injection occurs. Parse with strict schemas, avoid shell interpolation, and **never execute artifact contents** under elevated credentials.

## 18. Secret Rotation, Revocation, and Incident Handling

### 18.1. When Must You Rotate?

- Per organizational rotation schedules and system capabilities.
- Whenever a scanner/CI token leaks into logs, issues, artifacts, chat, or commits.
- When a credential owner leaves the team or changes roles.
- When migrating from static PATs to OIDC/dynamic tokens.
- Upon suspicious access patterns or runner compromise.
- When restructuring test accounts/tenants makes older credentials obsolete.

### 18.2. Checklist on Suspected Credential Exposure

1. **Restrict/disable or revoke** the token urgently per incident runbook.
2. Identify secret type, scope, TTL, reachable assets, and affected logs.
3. Mint a narrower replacement credential and update only the exact jobs/environments.
4. Search artifacts, caches, container images, Git history, and log aggregators within authorized access.
5. Revoke/rotate session tokens, cloud keys, or refresh tokens per architecture; **deleting a file does not revoke a token**.
6. Inspect audit logs for usage before and after exposure.
7. Tighten retention/sharing and preserve evidence per incident response procedures.
8. Fix root cause: `echo`, debug logging, secrets in PR jobs, misbehaving dependencies, overbroad IAM scopes.
9. Add guardrails and regression tests to prevent recurrence.

### 18.3. Common Mistakes

- Rotating a credential in the vault while runners keep cached copies on disk.
- Revoking one PAT while another token or cloud role retains the same rights.
- Removing a secret from `HEAD` while leaving it in Git history or CI artifacts.
- Printing the new secret in debug logs “to prove it updated”.
- Failing to notify ops when rotation breaks scanner auth into `401`s that pipelines silently mark PASS.

## 19. Artifact Access Permissions Are as Important as Scan Permissions

A pipeline can scan safely yet **expose reports publicly** to unauthorized readers. Define a dedicated artifact access matrix:

| Role | Allowed to View | Must Not See |
|---|---|---|
| Service developer | Service findings, redacted evidence. | Raw tokens/sessions and real customer data. |
| Security triager | Detailed reports per granted role. | Physical secrets when alternate evidence works. |
| QA test owner | Test cases, fixture IDs, sanitized logs. | Production credentials. |
| Public PR contributor | Relevant check statuses and non-sensitive notes. | Raw scan responses, HR data, internal network maps. |
| Artifact publisher job | Write designated bucket/path only. | Secrets of other jobs, IAM edits, public ACLs. |
| CI platform admin | Audited administrative operations. | Should not routinely use credentials inside artifacts. |

Never retain reports longer than necessary; align retention and download rights with repository visibility, workflows, and vendor integrations. Store raw investigative traces in locked, access-logged vaults rather than chat or tickets.

## 20. Scanner Authentication Models per API Operation

APIs use varied auth mechanisms:

- Test-user Bearer access tokens.
- BFF/web-app session cookies.
- mTLS client certificates for partner integration tests.
- Service-to-service workload identities.
- Staging-specific API keys.
- OAuth/OIDC authorization code flows needing browser login/PKCE.
- Resource/method-scoped request signing.

Never “simplify” by issuing one **shared Admin service token**. Every flow needs explicit issuance, storage, and revocation contracts.

### 20.1. Authentication Smoke Is a Mandatory Gate

Good smoke tests verify more than `HTTP 200`:

1. Scanner uses the **right test account** with the right role.
2. Token/cookie is active with matching audience/issuer/tenant.
3. Protected endpoints return **A/B principal JSON**, not HTML login or SPA fallbacks.
4. Responses originate from the real API/service, not just WAF/gateways.
5. Unauthenticated requests fail per contract.
6. Test role A reads fixture A yet fails to read fixture B.
7. If sessions expire mid-scan, pipelines flag **`AUTH_NOT_READY`** instead of counting further cases as covered.

### 20.2. Spotting Mismatches Between APIs and Scanner Rights

| Observation | Likely Cause | Handling |
|---|---|---|
| `401` on every API | Wrong/expired token or unsent cookie. | Fix auth flow; record `NOT_COVERED`. |
| `403` from WAF | Blocked at edge before backend. | Attribute to WAF/gateway; do not mark BOLA tested. |
| `200 HTML` on API path | Redirect/login/SPA fallback. | Inspect `Content-Type`, routing, service logs. |
| `200 JSON` as Admin | Proves Admin reachability, not Customer rights. | Rerun role/ownership matrix. |
| Repeated `429` | Scan exceeded rate budget. | Throttle/halt per policy; do not bypass rate limits. |
| `202` on background job | Accepted, side effects unknown. | Poll job/status/worker with fixtures. |
| `200` from cache | Stale data or cross-account cache leak. | Correlate cache key, service request ID, and account. |

## 21. Separating Fixture-Seeding Accounts from Scanner Accounts

Test harnesses create accounts, projects, orders, or invoices. **Fixture creation rights** need not belong to the **scanner**.

Better model:

1. **Provisioning job** holds rights to seed test data in an isolated staging tenant per policy.
2. Job emits **non-sensitive fixture IDs** and expected ownership—never Admin tokens.
3. **Scanner job** gets low-privilege A/B tokens for GET and negative tests.
4. **Cleanup job** holds rights to delete only fixtures created for that run under proper approvals/conditions.
5. Logs/audits link fixture run IDs to every mutation; handle cleanup failures explicitly.
6. Never let the scanner environment inherit provisioning Admin privileges.

### 21.1. Two-Way Privilege Separation

| Task | Principal | Least Privilege |
|---|---|---|
| Create A/B test orders | Fixture provisioner | Create objects in approved test tenants. |
| Read order A | Customer A | `orders.read` + owner A. |
| Read order B | Customer B | `orders.read` + owner B. |
| Test BOLA | Customer A/B | Attempt reading each other's fixtures; zero admin needed. |
| Delete test data | Fixture cleanup identity | Delete only objects matching the run ID. |
| Upload report | Report publisher | Write designated report path; zero secret-store read rights. |

If tasks share a runner, still **separate jobs and identities** and ensure zero state/credential bleed across volumes or caches.

## 22. Setting Operational Caps for Scanners and Runners

Least privilege **is not just IAM**. Even a read-only DAST token can overload servers, trip rate limits/DoS, or read overly broad datasets.

### 22.1. Caps to Configure

- Allowlisted hostnames, paths, and HTTP methods.
- Requests/second, concurrency, total request count, and duration limits.
- Per-request and overall job timeouts.
- Stop thresholds if 5xx rates, latency, or queue depth spike.
- Execution windows and maintenance windows.
- Maximum log and artifact sizes.
- Network egress policies restricted to approved staging and collectors.
- Synthetic account/tenant data scopes; zero real customers.
- Kill switches and accountable owners.
- Block redirects to IdPs, partners, and production outside authorization.

Exact limits depend on service capacity; no single concurrency suits every system.

### 22.2. Why Passive Scanning Also Needs Caps

ZAP passive **rules** only inspect messages, yet **crawling/spidering/API importing/browser navigation** actively issue HTTP requests. A poorly built GET endpoint with side effects or heavy queries can still disrupt systems. Thus “passive scan” never means “zero operational impact”.

## 23. Classifying Pipeline Outcomes: Never Mistake Missing Rights for PASS

Pipelines should track three orthogonal issue types:

1. **Security finding:** evidence-backed policy violation.
2. **Coverage gap:** untested case, role, operation, or rule.
3. **Execution error:** runner/tool/auth/proxy/config failure rendering evidence untrustworthy.

### 23.1. Machine-Readable Statuses (Illustrative)

```text
SAST_COMPLETED
SAST_PARTIAL_OR_ERROR
AUTH_SMOKE_PASS
AUTH_NOT_READY
SCANNER_SCOPE_CONFIRMED
SCANNER_SCOPE_VIOLATION
DAST_PASS_IN_TESTED_SCOPE
DAST_NOT_COVERED
DAST_SCAN_ERROR
API_AUTHZ_NEGATIVE_PASS
API_AUTHZ_VIOLATION
ARTIFACT_REDACTION_PASS
ARTIFACT_REDACTION_FAIL
CREDENTIAL_SCOPE_EXCEEDED
SECRET_EXPOSURE_SUSPECTED
REVIEW_REQUIRED
```

This is a **suggested internal schema**, not native Semgrep/CodeQL/ZAP enums. A single run can emit `SAST_COMPLETED` alongside `DAST_NOT_COVERED`; never force “security-green” when critical DAST never ran.

### 23.2. Cases Requiring Explicit Gating

| Scenario | Correct Outcome | Never Do |
|---|---|---|
| Semgrep parser errors across most source | `SAST_PARTIAL_OR_ERROR` | Report “0 findings”. |
| CodeQL SARIF upload rejected | `REPORT_UPLOAD_FAILED` or review | Claim report published. |
| ZAP gets 401 due to expired token A | `AUTH_NOT_READY`/`NOT_COVERED` | Mark negative authorization PASS. |
| Token A reads order B | `VERIFIED_AUTHZ_ISSUE` | Dismiss because Admin scanner could too. |
| ZAP redirects toward production host | `OUT_OF_SCOPE_BLOCKED`, stop/review | Continue active scanning. |
| `NetworkPolicy` unenforced | `ISOLATION_GAP` | Claim pod isolation works. |
| Artifact contains raw Cookie | `ARTIFACT_REDACTION_FAIL`/incident | Upload report publicly. |
| Staging secret unneeded in PR SAST | Pass secretless PR boundary | Add global secret for convenience. |

## 24. Verification Plan for Least-Privilege Configuration

CI permission edits cannot be signed off solely by eyeballing YAML. Verify across layers:

### 24.1. Permission-Model Audit

1. List every job, identity, resource, and effective right.
2. Compare against real tasks; strip excess permissions and split duties.
3. Confirm PR workflows have zero staging/production secrets.
4. Confirm trusted jobs enforce protected environments and trusted sources.
5. Audit cloud trust policies, OIDC claims, and role permissions.
6. Inspect runner pools, host/namespace isolation, and secret mounts.
7. Inspect network egress, target hosts, and scanner operation allowlists.
8. Confirm test users A/B match fixture ownership and scopes.
9. Audit artifact upload/read rights, retention, and redaction.
10. Assign owners and trigger re-reviews on workflow/branch/runner changes.

### 24.2. Safe Negative Verification Tests

| Case | Action | Expected |
|---|---|---|
| P01 | Untrusted PR attempts reading staging secret var in authorized test context. | Secret unavailable; print zero secret content. |
| P02 | PR SAST checks repo write permissions via non-mutating API check. | Write rights absent per policy. |
| P03 | DAST job calls API with token A for fixture B. | Backend denies; zero body leak or side effects. |
| P04 | Test token reads fixture outside granted tenant. | Denied per authorization policy. |
| P05 | DAST runner attempts connection to **team-owned out-of-allowlist test host**. | Egress blocked with audit log; never test production/third parties. |
| P06 | Scanner ServiceAccount queries Kubernetes API without RBAC/token. | Access denied; non-mutating check only. |
| P07 | Staging cloud token runs a **read-only check** on out-of-scope resource. | Access denied; never probe live write/delete resources. |
| P08 | Report contains **synthetic sensitive-formatted sentinel**. | Redactor strips sentinel per policy pre-publish. |
| P09 | Test user auth token revoked/expired. | Job reports `AUTH_NOT_READY`, never DAST PASS. |

**Perform only approved, side-effect-free tests.** Never use “permission probes” to explore production resources, harvest real secrets, or bypass security controls.

### 24.3. At Least One Positive Control Is Mandatory

If network egress blocks everything including staging, every request returns 403—proving blocking works yet **never proving the scanner can scan**. Hit one approved safe GET endpoint with token A and verify expected JSON principal and backend trace; otherwise record `NOT_COVERED`/`AUTH_NOT_READY`.

## 25. DAST/SAST Evidence Must Bind to Run Privileges

A finding carries far more weight alongside:

| Field | Example Value |
|---|---|
| Scan run/build | `security-run-017`, image `orders-demo-17`. |
| Trigger | Trusted push to protected `main`. |
| Runner profile | `security-staging-isolated`. |
| Source permissions | `contents: read`; upload scoped to separate job. |
| Cloud identity | `staging-security-fixture-reader`, short-TTL token. |
| Test principal | `customer-A-test` or `customer-B-test`. |
| Target scope | `https://staging.example.test/api/v1/*`. |
| Coverage | GET orders A/B, selected public APIs, active scan unapproved. |
| Origin of response | Backend service trace, not WAF alone. |
| Result | Verified, FP, not covered, scan error. |
| Evidence | Request ID and redacted output, zero raw tokens. |
| Owner | Respective API and CI platform teams. |

### 25.1. Internal Report YAML Example

```yaml
# Illustrative data, NOT GitHub/GitLab/ZAP configuration.
run:
  id: security-run-017
  environment: staging
  build: orders-demo-17
  trigger: protected-main-push
  runner:
    pool: security-staging-isolated
    privilege: non-root-no-host-docker-socket
    kubernetes_api_access: none
  scanner:
    tools: [Semgrep, CodeQL, ZAP]
    target_origin: https://staging.example.test
    authorized_operations: [GET-api-orders, GET-api-catalog]
    active_scan: not-approved
  credentials:
    source: protected-environment-secret-manager
    test_roles: [customer-A, customer-B]
    lifetime: short
    values_recorded: false
  coverage:
    auth_smoke: PASS
    ownership_negative_cases: PASS
    active_scanning: NOT_COVERED
  evidence:
    redacted: true
    storage_scope: team-security
  owner: team-devsecops
```

Never let this record substitute for real test evidence; link it to job logs, fixtures, build digests, and approved triage decisions.

## 26. Rollout Process and Change Control

### 26.1. Order of Operations for Tightening Over-Privileged Pipelines

1. **Audit current state:** inventory PATs, secrets, cloud roles, runner pools, workflow events, and targets.
2. **Split trust domains:** secretless PR SAST; staging DAST on protected branches/environments.
3. **Create separate identities:** CodeQL uploader, test users A/B, fixture provisioner, ZAP scanner, report publisher.
4. **Minimize CI token rights:** default `contents: read`; write scopes strictly on required jobs.
5. **Retire static cloud keys** where federation/dynamic credentials fit cleanly.
6. **Isolate runners:** ephemeral, non-root, minimal ServiceAccounts, constrained egress.
7. **Protect secrets/artifacts:** masking, redaction, TTLs, audits, revoking old keys.
8. **Run positive and negative tests:** auth smoke, A/B ownership, denied cloud actions, scope blocks.
9. **Roll out in stages:** monitor job errors, 401/403s, missing findings, and runner costs.
10. **Remove legacy rights**, verify old credentials fail, and update runbooks and owners.

Do not slash rights without testing functionality: a repo-read job missing upload rights will drop dashboard data. Grant **exact upload rights on the authorized job**, never restoring full admin.

### 26.2. When Must You Re-Evaluate?

- New repository or runner pool added.
- Moving from hosted to self-hosted runners.
- Adding `pull_request_target`, `workflow_dispatch`, or reusable workflows.
- Adding cloud OIDC trust relationships.
- Changing secrets managers or scanners.
- Opening new API versions, tenants, or roles to DAST.
- Enabling active scans or adding webhooks/IdPs/third parties.
- Modifying `NetworkPolicy`, proxies, egress gateways, or target allowlists.
- Discovering secrets in reports/logs or runner compromises.
- Migrating static PATs to dynamic credentials.
- Sudden drops in findings caused by broken auth or coverage.

**Least privilege is an ongoing state re-verified after every major change**, never a one-time checkbox.

## 27. Practical Exercise: Spot Privilege Escalation Paths in a Hypothetical Pipeline

### 27.1. Problem Statement

A staging repo runs a pipeline with these traits:

- PR job uses a high-privilege event, checks out fork code, and runs `npm install`.
- `GITHUB_TOKEN` has `contents: write` and `actions: write` on every job.
- `STAGING_ADMIN_TOKEN` is a global secret injected into every step.
- A self-hosted runner executes both PRs and DAST, mounting the host Docker socket and cluster kubeconfig.
- ZAP uses the same Admin token to scan the entire API, including A/B orders.
- The scanner follows all redirects; OpenAPI lists `servers` pointing to staging and a production host.
- HTML/JSON reports save to artifacts downloadable by all contributors with unredacted requests/responses.
- A SARIF upload job failed for missing rights; the team proposed granting `administration: write` workflow-wide.
- One scan returned mostly 401s due to an expired token yet dashboards displayed “0 High findings”.

**This is a hypothetical example, not a real pipeline.**

### 27.2. Questions

1. Identify **at least eight permission or trust-boundary flaws** in this description.
2. Why should fork checkouts never execute inside secret-bearing event jobs?
3. Which parts move to secretless PR SAST vs protected staging jobs?
4. If CodeQL needs to upload SARIF, which permission should that job request instead of `administration: write`?
5. Why does an Admin token invalidate A/B BOLA checks?
6. Propose how to replace static cloud keys/PATs with short-lived credentials or scoped GitHub App tokens.
7. What should change on runners regarding root, Docker sockets, Kubernetes APIs, and workspace sharing?
8. How must ZAP scope handle production URLs in OpenAPI and redirects to IdPs?
9. How can artifacts leak secrets even when source code contains no hardcoded secrets?
10. How must widespread 401s be labeled?
11. Write one positive and one negative test for egress/authorization without side effects.
12. Propose a staged rollout plan with rollback and measurable verification.

### 27.3. Solution Hints

| Issue | Remediation |
|---|---|
| High-privilege PR runs fork code | Separate from secret jobs; use `pull_request` with read rights on isolated runners. |
| Write CI token across all jobs | Default `contents: read`; grant narrow rights only where required. |
| Pipeline-wide Admin token | Secrets only in protected environments; low-privilege test users A/B. |
| Shared self-hosted runner | Dedicated runner pools/trust domains, ephemeral workspaces, non-root. |
| Docker socket & kubeconfig | Unmount unless required; scanners never hold `cluster-admin`. |
| ZAP admin scans everything | Operation/tenant/role allowlists, isolated sessions, active approvals. |
| Production/IdP in scope | Block out-of-scope targets/redirects and network egress. |
| Raw HTTP artifacts | Redaction, restricted read ACLs, TTLs; verify with sentinels. |
| SARIF upload lacking permission | `security-events: write` on upload job only, never workflow-wide admin. |
| Mostly 401s yet “0 alerts” | `AUTH_NOT_READY / DAST_NOT_COVERED`, never security PASS. |

### 27.4. Expected Post-Fix Policy Matrix

| Job | Source Code | Credential | Runner | Network | Output |
|---|---|---|---|---|---|
| PR SAST | Untrusted PR; zero secrets. | Source read token. | Ephemeral / no privileged host. | Approved dependency/rule sources. | Scoped SARIF/JSON; zero raw secrets. |
| Trusted build | Protected revision. | Narrow registry/build credentials. | Dedicated build pool. | Scoped registry/dependencies. | Digest/provenance-bound artifact. |
| Fixture provisioner | Trusted scripts. | Staging fixture creation identity. | Trusted restricted. | Staging tenant endpoints. | IDs/ownership metadata; zero admin tokens. |
| Authenticated DAST | Trusted build/test harness. | Low-privilege test tokens A/B. | Isolated security runner. | Approved staging/collector only. | Redacted findings and coverage. |
| Report publisher | Reads validated findings only. | Write-only/report-scoped credential. | Minimal job. | Approved report destination. | TTL- and ACL-enforced artifacts. |
| Cleanup | Trusted cleanup script. | Rights scoped to fixture run ID. | Trusted restricted. | Staging storage/test APIs. | Cleanup status/audit ID. |

## 28. Acceptance Checklist Before Enabling Automated Scanners

| Category | Verification Question |
|---|---|
| **Workflow triggers** | Can untrusted PRs trigger jobs holding secrets or privileged runners? |
| **Source trust** | Are executed code, scripts, and actions reviewed and pinned by digest/commit? |
| **CI tokens** | Do `GITHUB_TOKEN`/GitLab job tokens hold minimal per-job permissions? |
| **Upload write rights** | Does only the SARIF/report upload job hold the exact API write right? |
| **OIDC** | Is `id-token: write` limited strictly to jobs needing it? Do cloud trust policies bind issuer/aud/repo/ref/environment? |
| **Cloud roles** | Are temporary credential resources, actions, and TTLs narrow and audited? |
| **Static PATs** | Can they move to scoped job tokens/GitHub Apps/OIDC? Were legacy tokens revoked? |
| **Runner pools** | Do PR and DAST pools isolate filesystems, hosts, networks, and credentials? |
| **Host privileges** | Any unneeded root, privileged containers, Docker sockets, or kubeconfigs? |
| **Kubernetes SAs** | Is token auto-mounting disabled where unused and `cluster-admin` absent? |
| **Network** | Is egress restricted solely to approved staging/IdP/collector targets and genuinely enforced? |
| **Target scope** | Are hosts, methods, paths, redirects, and OpenAPI `servers` strictly allowlisted? |
| **API identities** | Do tokens A/B have accurate roles, tenants, and fixtures? Are admin jobs separated? |
| **Auth smoke** | Do protected APIs return accurate principal JSON instead of 401/HTML login? |
| **Side effects** | Do active scans have approval, throttling, sandboxes, readback, and kill switches? |
| **Credential lifecycle** | Are TTLs, rotation, revocation, audits, and old-token denials verified? |
| **Logs/artifacts** | Are cookies/tokens/PII redacted, retention/ACLs enforced, and public leaks prevented? |
| **SAST/DAST** | Are scanner errors, skipped paths, versions, rules, and coverage recorded explicitly? |
| **Gates** | Are `NOT_COVERED/SCAN_ERROR` separated from `VERIFIED` findings and `PASS`? |
| **Owners/reviews** | Who approves permissions, exceptions, runner configs, and periodic re-reviews? |

## 29. Summary

**Scanners and runners are privileged code-executing workloads**, so they must be protected like any production system component. Least privilege goes well beyond a read-only repository token: consider **triggering code sources, CI identities, cloud roles, runner hosts, Kubernetes ServiceAccounts, test accounts, network egress, and artifact access**.

For effective **DEVSECOPS_SAST_DAST**, isolate **Semgrep/CodeQL on untrusted PRs** from **OWASP ZAP/API tests using staging secrets**; assign distinct identities per role, issue short-lived narrowly scoped credentials, avoid shared Admin tokens, bound scans by host/method/tenant/side effects, and keep runners isolated. OIDC federation removes long-lived cloud keys yet still depends on tight trust policies, source provenance, and constrained temporary roles.

Finally, **verify real permissions with positive/negative tests and audits**, not YAML inspection alone; strip tokens from logs/HARs/reports; enforce auth smoke checks; and report **`NOT_COVERED/SCAN_ERROR`** whenever scanners fail to enter APIs. A pipeline passes only when **checks actually ran inside authorized scope, evidence was handled safely, excess privileges were stripped, and outcomes are reproducible in CI/CD**.
