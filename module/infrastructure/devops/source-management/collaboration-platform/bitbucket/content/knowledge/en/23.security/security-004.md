# Managing Secrets Outside Source Code and Responding to Secret Leaks on Bitbucket

## Learning Objectives

Upon completing this lesson, learners will be able to:

1. Identify **secrets** in Git/DevOps systems: API tokens, private keys, passwords, signing keys, database credentials, webhook secrets, and cloud access keys; distinguish secrets from ordinary configuration.
2. Identify leakage paths from **repositories, Git history, branches/forks, pull requests, comments, Bitbucket Pipelines, logs, artifacts, container images, runners**, and integrated systems.
3. Choose places to store secrets **outside source code**: secret managers, organizational secret vaults, Bitbucket Cloud secured workspace/repository/deployment variables, or short-lived credentials via **OIDC**.
4. Configure and use properly scoped **secured variables** without putting real values into `bitbucket-pipelines.yml`, CLI arguments, logs, or documentation.
5. Understand log-masking limits, secret lifecycles, risks from users able to edit CI scripts, hazards from untrusted forks/PRs, and separation across test, staging, and production environments.
6. Design preventive workflows using `.gitignore`, template config files, code reviews, approved pre-commit/CI secret scanning, and least privilege.
7. When exposure is suspected, execute in sequence: **detect → alert and triage → revoke/disable → reissue and update consumers → verify → clean copies → postmortem**.
8. Explain why **deleting a line in a new commit, switching a repository to private, or rewriting Git history** does not make an exposed credential safe again.
9. Document incidents and evidence with proper access controls, never pasting **the actual secret value** into tickets, logs, chats, or reports.
10. Complete a sandbox repository drill using **harmless dummy strings**, complete with verification checklists and role assignments.

This lesson belongs to the **Security** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and team releases. Secrets management is a cross-cutting requirement: a single overly privileged credential appearing in Git or a pipeline log can nullify downstream review and merge protections.

> **Scope:** Focuses on **Bitbucket Cloud** and organizational protection practices. UI menus, product plans, and integration capabilities may evolve; always check current Atlassian documentation and internal policies. Repositories, accounts, incidents, tokens, and paths in this lesson are **fictional or harmless placeholders**. **Never practice with real secrets, never attempt to retrieve others' credentials, and never intentionally push secrets to a public repository to test tools.**

## 1. Why Must Secrets Stay Out of Source Code?

### 1.1. What Counts as a Secret?

A **secret** is data whose knowledge or possession enables authentication, message signing, data decryption, opening privileged connections, or executing restricted actions. Examples:

| Type | Example Variable or File Name | Impact if Leaked |
| --- | --- | --- |
| API access token | `PAYMENTS_API_TOKEN`, `BITBUCKET_ACCESS_TOKEN` | Call APIs and access resources within token scopes. |
| Cloud credential | `AWS_SECRET_ACCESS_KEY`, service account JSON | Read/write cloud resources; potential financial cost or data exposure. |
| SSH private key | `id_ed25519`, private deploy key | Git clone/push, server or service access depending on rights. |
| Database password/DSN | `DB_PASSWORD`, URL containing user/password | Read/modify data, access database. |
| Webhook signing secret | `WEBHOOK_SIGNING_SECRET` | Forge events if the receiver uses the secret for validation. |
| OAuth client secret / refresh token | `OAUTH_CLIENT_SECRET`, `REFRESH_TOKEN` | Exchange tokens or access APIs under the granted identity. |
| JWT/session signing key | `JWT_SIGNING_KEY` | Forge tokens/sessions if implementations trust that signature. |
| Private TLS/PKI key | `tls.key`, `server.key` | Impersonate services or decrypt traffic in certain scenarios. |
| Encryption master/data key | `KMS_KEY_MATERIAL` | Decrypt data or compromise trust boundaries. |

**Not every environment variable is a secret.** `APP_ENV=staging`, public URLs, or non-sensitive feature flags may reside in YAML when appropriate. What matters is **actual privilege and blast radius**, not merely the variable name.

### 1.2. Why Do Private Repositories Still Carry Risk?

A private repository restricts Git access to certain users, but does not eliminate risks:

- Members with clone/fork rights can retain long-lived **local copies**.
- PR diffs, commit patches, notifications, or review tools can copy secret strings.
- CI scripts, containers, and child processes can **read environment variables** if injected.
- Self-hosted runners have local filesystems/caches/volumes or sensitive network connectivity.
- Tokens can persist in artifacts, Docker layers, logs, or backups.
- A compromised account, laptop, or connected integration can read everything accessible to it.
- Switching a repository from public to private **does not recall** copies already downloaded.

Thus **protecting secrets at the issuing authority** matters far more than hiding a line in a Git view.

### 1.3. How Many Surfaces Does a Single Secret Commit Touch?

```mermaid
flowchart TD
    A["Secret added to file"] --> B["Local Git commit"]
    B --> C["Push to Bitbucket Cloud"]
    C --> D["Branches / tags / forks / clones"]
    C --> E["Pull request diff & comments"]
    C --> F["Pipelines, runners, and build logs"]
    F --> G["Artifacts, caches, image layers"]
    C --> H["Webhooks / integrations / backups"]
    D --> I["Copies outside direct control"]
    E --> I
    G --> I
    H --> I
    I --> J["Revoke credential and audit<br/>permissions and prior activity"]
```

A follow-up commit editing `config.env` to `API_TOKEN=<removed>` **does not erase the secret from earlier commits**, and certainly does not invalidate the key at the issuing system.

### 1.4. Three Foundational Principles

1. **Never store secrets in Git**, including files marked private, unmerged branches, or internal READMEs.
2. **Least privilege, shortest lifetime**: pick credentials scoped strictly to needed resources/environments with practical TTLs and revocation; prefer federated identity/OIDC where supported.
3. **Assume an exposed secret must be revoked or rotated** according to risk; never treat deleting a file, squashing a PR, or log masking as sufficient.

## 2. Inventory and Classify Secrets Before Granting Access

### 2.1. Maintain an Inventory Without Secret Values

Teams should track a **metadata inventory** of secrets:

```yaml
secret_id: "checkout/staging/api-token"
purpose: "Checkout staging calls sandbox payment API"
owner_team: "Checkout"
provider: "<APPROVED_VAULT_OR_CREDENTIAL_SYSTEM>"
environment: "staging"
scope: "payment-sandbox/read-and-test"
created_or_last_rotated: "<DATE_ONLY>"
expiry_or_ttl: "<TTL_OR_REVIEW_DATE>"
consumers:
  - "Bitbucket pipeline deployment: staging"
  - "Sandbox service checkout-api"
incident_contact: "<SECURITY_OR_ON_CALL_GROUP>"
last_access_review: "<DATE>"
value: "<NEVER_STORE_THE_ACTUAL_SECRET_HERE>"
```

In a real inventory system, **omit the `value` field entirely**, storing only the secret ID/path and metadata. The example above uses a placeholder solely to highlight what must never be recorded. Restrict inventory access per team rather than publishing it workspace-wide if service/environment names themselves are sensitive.

### 2.2. Assign Risk Tiers

| Reference Tier | Examples | Handling When Suspected Exposed |
| --- | --- | --- |
| **Critical** | Production signing keys, cloud admin keys, DB credentials holding sensitive data | Emergency incident; isolate/revoke per runbook, assess scope and signs of abuse. |
| **High** | Production deployment tokens, repository/project write tokens, webhook signing secrets guarding critical actions | Priority revoke/rotate; inspect API audit, production deploys, and consumers. |
| **Medium** | Narrowly scoped sandbox API keys, test DB passwords holding no real data | Rotate and inspect sandbox environment; assess lateral movement/pivot potential. |
| **Low/non-secret** | Public URLs, environment names, non-sensitive feature flags | Not treated as credentials by default; check data policy. |

Actual severity also depends on **scopes, age, network reachability, data sensitivity, and re-issuance capability**, not merely naming prefixes.

### 2.3. Every Secret Needs an Owner and Lifecycle

An ownerless secret is rarely rotated and can linger for years:

1. **Request:** Team documents purpose, target resource, and required permissions.
2. **Issue:** Owner creates the credential in an approved system.
3. **Store:** Place in a secret manager or appropriate secured variable; never send over chat.
4. **Use:** Inject only into runtimes/environments that require it.
5. **Observe:** Monitor access logs, anomalies, and expiration status.
6. **Rotate:** Transition to a new credential on schedule or immediately during an incident.
7. **Revoke:** Disable the old credential and verify it no longer works.
8. **Retire:** Remove mappings/inventory entries once consumers are gone; retain non-sensitive audit records.

### 2.4. Distinguish Three Identity Types

| Type | Bound To | Practice |
| --- | --- | --- |
| **User credential** | Individual account | Never share personal passwords/API tokens for CI; breaks on offboarding/2FA. |
| **Machine/service identity** | Application or repo used for automation | Narrow scope, clear owner, expiry/rotation, revocable. |
| **Short-lived workload identity** | Specific pipeline step/runner or service instance | Prefer OIDC/federated identity to obtain per-session tokens via trust claims. |

Never create a single workspace-wide admin token for all repos merely for convenience. If cross-repository access is needed, specify exact repos/projects using an approved service identity or policy.

## 3. Choosing Where to Store Secrets: Outside Git, Properly Scoped

### 3.1. Decision Matrix

| Storage Option | When to Use | Security Notes |
| --- | --- | --- |
| **Organizational secret manager** | Multi-system usage, rotation/audit/leases, production, compliance requirements | Requires IAM, network policies, short-lived tokens, and auditing. |
| **Bitbucket secured deployment variable** | Credential needed only in one environment, e.g., staging/production | Available only in matching deployment steps; pair with deployment permissions if plan supports it. |
| **Bitbucket secured repository variable** | CI token specific to one repo across multiple authorized steps | Anyone able to edit pipeline/scripts can leverage it; limit scopes. |
| **Bitbucket secured workspace variable** | Credential genuinely shared across many repos | Broad scope increases blast radius; consider splitting or using a secret manager. |
| **OIDC federation** | Cloud/vendor supporting trust exchange | Eliminates static long-lived cloud keys in Bitbucket; constrain claims/audience/TTL. |
| **Local OS keychain/secret store** | Local developer workflows | Never put credentials into synced dotfiles/Git; secure personal endpoints. |
| **Untracked local `.env` file** | Sandbox/dev when no provisioned secret manager applies | Enforce file permissions and `.gitignore`; never treat as a production secret store. |

**"Outside source code" does not mean "zero risk."** Secrets in secured variables are still **injected into scripts at runtime**. If untrusted code/scripts execute with that variable, hiding the value in the UI does not prevent **credential abuse**.

### 3.2. Safe Flow Across Environments

```text
Repository source:
  .env.example             # Variable names + safe placeholders only
  bitbucket-pipelines.yml  # References $VARIABLE_NAME only
  application code         # Reads values from env/secret provider

Environment:
  developer laptop    -> OS keychain / ignored .env
  CI unit test        -> mock credentials / sandbox scope
  staging             -> staging deployment variable / secret manager
  production          -> production deployment variable / OIDC + IAM
```

Avoid reusing the same `PAYMENT_API_TOKEN` across test, staging, and production. Even if the application expects the same variable name, each environment should inject **distinct values** from distinct sources/authorities with verified separation.

### 3.3. Sample Repository Layout

```text
checkout-api/
├── .gitignore
├── .env.example
├── bitbucket-pipelines.yml
├── src/
│   └── config.ts
└── test/
    └── config.test.ts
```

`.env.example` contains **placeholders only**:

```dotenv
APP_ENV=local
PAYMENT_API_URL=https://sandbox.example.invalid
PAYMENT_API_TOKEN=REPLACE_WITH_YOUR_OWN_LOCAL_SANDBOX_VALUE
DB_PASSWORD=REPLACE_WITH_LOCAL_TEST_PASSWORD
```

Reference `.gitignore`:

```gitignore
# Local secrets - do not version these values
.env
.env.*
!.env.example
*.pem
*.key
secrets/
config/credentials.local.json
```

These rules **prevent new commits**, **without deleting already-tracked files**. Do not blindly block all `*.key`/`*.pem` files if the repository intentionally tracks **public keys or certificates**; tailor patterns to project conventions.

### 3.4. Template Files and Runtime Config

Applications should:

- Read secrets from **environment variables or an approved secret provider** at startup or on demand.
- Validate **presence and format**, raising errors **without printing values**.
- Separate public config from secret config across data layers.
- Never include tokens in error messages, stack traces, or analytics events.
- Never bundle secrets into client-side source maps/bundles or SSR HTML.
- Avoid passing secrets as command-line arguments where process listings or telemetry capture them.
- Support reload/restart on rotation and verify consumers pick up the new credential.

**Warning:** Environment variables are not magic armor. On a compromised host or container, processes with sufficient privileges can inspect them. For high-security workloads, use a secret manager, runtime isolation, and short-lived identities.

## 4. Managing Secured Variables in Bitbucket Pipelines

### 4.1. Supported Variable Types

Per Bitbucket Cloud **Variables and secrets** documentation:

- **Workspace variables:** configured in **Workspace settings → Pipelines → Workspace variables**; apply across repositories in the workspace within scope.
- **Repository variables:** configured in **Repository settings → Pipelines → Repository variables**; suited for repo-specific credentials.
- **Deployment variables:** configured in **Repository settings → Pipelines → Deployments** per environment; injected only into steps tagged with `deployment`.
- **Runtime/custom pipeline variables:** entered by users when running custom pipelines; **never treat these as a secret store**.
- **Built-in variables:** such as `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`, `BITBUCKET_REPO_SLUG`; not user-defined secrets.

When variable names collide, official docs describe the **general precedence order**:

```text
Pipeline/run-specific
    > Deployment
    > Repository
    > Workspace
```

**Output/shared variables** passed between steps follow separate override rules. Never define identical variable names across multiple scopes and assume the production secret always wins; inspect each step context and avoid naming collisions. Some legacy KB articles describe slightly different precedence; rely on **current product documentation** and test with **dummy values** whenever uncertain.

### 4.2. Enabling the Secured Attribute

Example managing a sandbox token at the repository level:

1. Open the target Bitbucket Cloud repository in the right workspace.
2. Go to **Repository settings → Pipelines → Repository variables**.
3. Select **Add variable**.
4. Enter the name, e.g., `PAYMENT_SANDBOX_TOKEN`.
5. Paste the **value delivered by the secret owner over a secure channel**.
6. Enable **Secured** (lock icon/checkbox in the UI).
7. Save; avoid capturing the value in screenshots, chat, or PRs.
8. Verify CI references only `$PAYMENT_SANDBOX_TOKEN` and never hardcodes literal tokens in YAML.
9. Record **variable name, scope, owner, and rotation date** in the inventory—never the value.

For production, prefer dedicated deployment variables in the **production environment**; restrictions on who/which branches may deploy depend on plan. Atlassian currently lists **advanced deployment permissions/restrictions as Premium**; verify actual workspace controls rather than relying solely on the `deployment: production` label.

### 4.3. What Secured Variables Mask—and What They Cannot Prevent

| State | Reasonable Expectation | Do Not Infer |
| --- | --- | --- |
| Variable marked **Secured** | Bitbucket masks matching values in logs and hides plaintext in settings UI. | "Nobody can access or exfiltrate the secret." |
| CI script receives variable | Runtime script can read the value to call authorized services. | "Only maintainers can view the secret, so scripts cannot send it out." |
| Logs show `$VAR` instead of value | Reduces accidental exposure for maskable formats. | "All base64/substring/error dumps are guaranteed masked." |
| Secret updated | Subsequent runs receive the new value per scope. | "The old token was automatically revoked at the provider." |
| Repository variable protected in UI | Prevents casual plaintext viewing. | "Anyone with Write and pipeline edit rights cannot abuse the secret." |

Atlassian warns that **anyone with repository write access can use secured variables via scripts**; thus **code review, branch restrictions, and pipeline execution controls** are mandatory safeguards. Never test masking by running `echo` on a real secret.

### 4.4. Naming and Scope Rules

Per documentation, user-defined variable names:

- Use **letters, digits, and underscores**, **never starting with a digit**.
- Are **case-sensitive**.
- Must not override system variables—in particular, never name one `PATH`.
- Have value/block size limits per docs; oversized secrets belong in a secret manager or runtime-provisioned file with tight permissions and lifecycle.
- Use descriptive names like `STAGING_PAYMENT_API_TOKEN` rather than `TOKEN1`/`PASSWORD`.

Never embed part of a secret inside the **variable name**; names routinely appear in configs and logs.

## 5. Bitbucket Pipelines Configuration Examples Without Hardcoding Secrets

### 5.1. Separating Unit Tests from Deployment

Goal: PRs run unit tests **without production secrets**; only an appropriately gated deployment step receives staging/production variables.

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests without production secrets
          script:
            - npm ci
            - npm test

  branches:
    main:
      - step:
          name: Build and validate
          script:
            - npm ci
            - npm run build

      - step:
          name: Approved staging deployment
          deployment: staging
          trigger: manual
          script:
            - 'test -n "$STAGING_PAYMENT_API_TOKEN"'
            - 'echo "Staging credential is configured; value not shown"'
            - ./scripts/deploy-staging.sh
```

**Usage conditions:**

- The repository contains `package.json`, `test`/`build` scripts, and `scripts/deploy-staging.sh` **that have passed code review**.
- `STAGING_PAYMENT_API_TOKEN` is managed separately under **staging deployment variables** and marked **Secured**.
- `deploy-staging.sh` must avoid writing credentials to logs, files/CLI args, artifacts, or unapproved network destinations.
- Permissions and restrictions for triggering the staging step are configured in Bitbucket per plan/org process.
- `trigger: manual` does not perform deployment automatically: it waits for an authorized user to initiate the step after the preceding build step finishes.
- **Do not run this example YAML as a production script**; it is an illustrative skeleton lacking full deployment implementation and verification.

A severe mistake looks like this:

```yaml
# ANTI-PATTERN - NEVER USE REAL CREDENTIALS
script:
  - 'export PAYMENT_API_TOKEN="THIS_IS_NOT_A_REAL_TOKEN"'
  - echo "Starting checkout integration"
```

Writing `export` in YAML commits the literal string into the repository and Git history. With a real secret, it propagates across clones, forks, PRs, and logs. When examples must show dummy values, use placeholders clearly marked **invalid** and unlike real token formats.

### 5.2. Never Use Custom Runtime Input as a Secret Store

In Bitbucket Cloud, `pipelines.custom` can accept parameters from whoever clicks **Run pipeline**, such as `TEST_SUITE=smoke` or `RELEASE_ID=abc`. These are **operational inputs**, not a credential management system.

Example using non-sensitive values only:

```yaml
pipelines:
  custom:
    choose-test-suite:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
      - step:
          name: Show selected test suite
          script:
            - 'case "$TEST_SUITE" in smoke|regression) ;; *) exit 1 ;; esac'
            - 'echo "Approved test suite selected"'
```

**Never** enter passwords, access tokens, or signing keys into user-supplied runtime variables. `allowed-values` constrains declared inputs, but **it is not an authorization boundary** or secret protection mechanism.

### 5.3. Scoping Variables by Environment

Suppose an organization uses the same name `SERVICE_AUTH_TOKEN` across environments. Ensure:

| Step | `deployment` | Token Needed | Must Never Receive |
| --- | --- | --- | --- |
| PR unit test | None | Harmless mock/test fixture | Production token. |
| Sandbox integration tests | `test`, if configured | Narrowly scoped sandbox token | Staging/prod tokens. |
| Staging deployment | `staging` | Staging token | Production token. |
| Production deployment | `production` | Production token behind permission gate | Repo-wide credential exposed to all PRs. |

Setting `deployment: production` alone **does not guarantee** unauthorized users cannot run that step. Verify **deployment permissions**, branch restrictions, and who can edit YAML; some environment controls require Bitbucket Premium.

### 5.4. Script Practices to Prevent Leakage

**Avoid:**

```bash
# Anti-patterns - never run with real secrets
echo "$SERVICE_AUTH_TOKEN"
env
printenv
set -x
curl "https://example.invalid/api?token=$SERVICE_AUTH_TOKEN"
```

Because:

- `echo`, `env`, and `printenv` can dump plaintext into logs.
- `set -x` prints commands after variable expansion.
- Secrets in URLs/query strings get logged by proxies, browser histories, and web servers.
- Passing secrets as CLI arguments exposes them to process inspection and telemetry.
- Third-party pipes, SDKs, or scripts may print partial credentials to stderr on error.

**Instead:**

- Disable debug/xtrace around commands handling secrets (and check child scripts).
- Pass auth via vendor-recommended methods—prefer **short-lived identities**, proper headers/SDKs, never URLs.
- Inspect **exit codes** and redacted error messages; avoid dumping full request bodies/headers.
- Restrict allowed destination hosts and enforce TLS/certificate validation.
- Limit third-party dependencies/pipes from accessing credentials unless vetted.

`set +x` disables current shell tracing but **does not guarantee** child processes, proxies, or SDKs won't log secrets; audit the entire path.

### 5.5. Artifacts, Caches, and Output Variables

| Mechanism | Intended Use | Common Secret-Leak Mistake |
| --- | --- | --- |
| **Artifacts** | Pass build outputs/test reports between steps | Including `.env`, credential JSON, or token-bearing logs in `artifacts`. |
| **Caches** | Speed up dependency installation | Caching credentials, registry auth, or sensitive config files. |
| **Output variables** | Share **non-sensitive** metadata like version or commit ref | Writing tokens/passwords into `BITBUCKET_PIPELINES_VARIABLES_PATH`. |
| **Docker images/layers** | Package release artifacts and runtime | Using `COPY .env`, `ARG PASSWORD`, or baking keys into layers. |
| **Test reports** | Summarize test outcomes | Snapshotting HTTP headers or test fixtures containing real PII/tokens. |

**Variable sharing** docs note that output variables can appear in logs and pass to subsequent steps; **never** use them to transfer secrets. If a later step needs a secret, inject it via a **secured variable or secret manager directly in that step**, with appropriate permissions and TTL.

### 5.6. Caution with Shared Pipeline Configs and External Scripts

If a workspace uses **shared Pipelines configurations**:

- Importing YAML from an exporter repo must go through review; pin versions/tags as appropriate.
- Upstream edits can inject new commands across many importer repositories.
- Importing a configuration **does not automatically clone scripts from the exporter**; fetching external scripts must pull from trusted sources.
- Never run `curl ... | bash` from unvetted URLs in steps holding production secrets.
- Reviewers must inspect the **final effective YAML**, images, pipes, steps, and data access.

A "shared" config is not automatically safer: compromising one exporter repo widens the blast radius across all importers.

## 6. Using OIDC to Reduce Long-Lived Cloud Credentials

### 6.1. What Problem Does OIDC Solve?

**OpenID Connect (OIDC)** lets a Bitbucket Pipelines step request a Bitbucket-issued **ID token** and exchange it with a configured trusted resource provider (such as cloud IAM) for **short-lived credentials**. Properly configured, this eliminates storing static AWS/GCP/Azure keys in workspace or repository variables.

```mermaid
sequenceDiagram
    participant B as Bitbucket Pipeline step
    participant I as Bitbucket OIDC issuer
    participant C as Cloud IAM / STS
    participant R as Resource API
    B->>I: Request ID token for authorized step
    I-->>B: ID token with claims/audience/expiry
    B->>C: Exchange ID token per trust policy
    C->>C: Verify issuer, audience, repo/branch/env
    C-->>B: Short-lived session credentials
    B->>R: Call resource within role permissions
    R-->>B: Result
    Note over B,C: Never print ID token or session secrets in logs
```

**Key takeaway:** OIDC does not automatically secure a pipeline if the cloud trust policy lets **any repo/branch** assume production roles. Security depends on **issuer + audience + claims + IAM role + workflow permissions**, not `oidc: true` alone.

### 6.2. YAML Enabling OIDC for a Step

```yaml
image: alpine:3.20

pipelines:
  custom:
    oidc-token-presence-check:
      - step:
          name: Verify OIDC token availability without printing
          oidc: true
          script:
            - 'test -n "$BITBUCKET_STEP_OIDC_TOKEN"'
            - 'echo "OIDC token present for this step (value withheld)"'
```

**This lab only verifies token presence**—it does not simulate cloud connections, store credentials in Git, or print tokens. Real implementations must configure **Bitbucket identity provider URL, audience, and repo/workspace/deployment claims** on the resource provider and run the corresponding SDK/STS exchange.

### 6.3. Secure Trust Configuration Workflow

1. Under **Repository settings → Pipelines → OpenID Connect**, retrieve the identity provider URL and audience per documentation.
2. Record exact **workspace UUID**, **repository UUID**, and where needed **deployment environment UUID**.
3. On the cloud provider, create a least-privilege IAM role/service principal scoped to one service/environment.
4. Configure the trust policy to accept only the exact **issuer**, **audience**, and supported/verified claims.
5. Separate **staging** and **production** roles; constrain permitted branches, environments, or execution paths.
6. Add `oidc: true` only to reviewed steps that genuinely require OIDC.
7. Exchange the token via SDK/STS over TLS for short-lived credentials; never echo the ID token.
8. Run **negative tests**: unauthorized branches/repos must be rejected.
9. Verify cloud IAM audit logs record the expected workload identity, expiration, and accessed resources.
10. Maintain a procedure to revoke or tighten the trust policy if token/role misconfiguration is suspected.

Never lock trust solely to a **workspace** if not every repository in that workspace is authorized for production. Restrict claims based on fields the provider genuinely validates, avoiding untrusted string matching.

### 6.4. OIDC Does Not Replace Runtime Controls

| Risk | Does OIDC Solve It Completely? | Necessary Additions |
| --- | --- | --- |
| Long-lived cloud secrets stored in Pipelines | Significantly reduced when federation is configured properly | Ensure no legacy keys linger in repos or runners. |
| Malicious CI code calling resources inside a valid session | No | Script reviews, trust restrictions, least-privilege IAM. |
| ID token printed to step logs | No | Never print env/JWT; audit and redact. |
| Compromised self-hosted runner | No | Isolate runners, patch hosts, restrict egress/permissions. |
| IAM trust policy permitting any branch | No | Restrict claims/audience and run negative tests. |
| PR pipeline from untrusted fork | Not automatically | Restrict secrets/roles; verify fork trigger rules. |

OIDC is a **tool for eliminating static secrets**, not an exemption from code review, merge checks, or incident response.

## 7. Connecting External Secret Managers

### 7.1. When to Use One

An organization may adopt **HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager**, or another approved service when:

- Secrets are shared across multiple systems/runners requiring centralized auditing.
- Credentials require **TTLs or dynamic rotation**.
- Production secrets must not reside directly inside Bitbucket variables.
- Ownership, approval, and policy should be separated from users who can edit repositories.
- Rapid revocation is needed if a pipeline or runner is compromised.

Atlassian documents **third-party secret providers** for Pipelines. Capabilities and integrations may require specific middleware or SDK setup; never assume one command fits all vaults.

### 7.2. Recommended Architecture

```text
Bitbucket runner
   |
   | OIDC/federated identity, mTLS, or short-lived identity
   v
Approved secret manager
   |
   | Policy: repo/step/environment/role + TTL
   v
Secret injected only into the step that needs it
   |
   v
External API or deployment orchestrator
```

Avoid fetching secrets using a **vault root token** stored in a workspace variable; that merely relocates a long-lived master secret without solving the underlying risk.

### 7.3. Workload-Identity Retrieval Pseudocode

```text
identity = get_verified_step_identity()
assert expected_repository_and_environment(identity)

lease = secret_manager.exchange_identity(
    identity=identity,
    role="checkout-staging-deploy"
)

assert lease.scope == "checkout/staging"
assert lease.ttl_is_short

try:
    deploy_using_secret_in_memory(lease.credential)
    verify_deployment_health()
finally:
    release_or_expire_lease_as_supported()
    clear_sensitive_temporary_files()
```

This is **pseudocode**, not an actual Bitbucket or Vault API. Memory-scrubbing guarantees vary by language and runtime; never claim a shell `unset` wipes all copies from RAM, logs, and child processes.

### 7.4. Do Not Fake Protection by Encrypting and Committing Ciphertext

Some teams keep **encrypted files** in Git using vetted tooling, which requires separate key management and strict access controls. Never treat "encrypting a file with a password stored in the same YAML" as security. Anyone able to read both ciphertext and key defeats the encryption immediately.

For introductory workflows, the default rule is **keep secret values out of repositories entirely**; use encrypted in-repo config only with formal key management, rotation, and review design.

## 8. Preventing Secret Leaks in Local Git Usage

### 8.1. What Does `.gitignore` Help With?

`.gitignore` prevents **untracked files** matching a pattern from being suggested or added to the Git index. It **does not**:

- Remove a file already committed earlier.
- Erase blobs from Git history.
- Revoke a token that was copied elsewhere.
- Stop a user from deliberately running `git add -f` or creating a patch containing values.
- Prevent secrets from being written into PR comments, build logs, or Docker layers.

**Distinguish prevention from incident response**: adding `.env` to `.gitignore` is essential, yet cannot be the final step if `.env` was already pushed.

### 8.2. Pre-Commit Checks Without Printing Secrets

Read-only Git commands that **do not display secret contents**:

```bash
git status --short
git diff --stat
git diff --cached --name-only
git ls-files .env '.env.*' '*.pem' '*.key'
git check-ignore -v .env
```

Explanation:

- `git status --short` lists modified paths rather than printing all contents.
- `git diff --cached --name-only` shows staged files; check whether `.env` or `credentials.json` appears.
- `git ls-files ...` lists paths **currently tracked by Git** matching those patterns.
- `git check-ignore -v .env` identifies which ignore rule covers the file (if present/ignored); already-tracked files require other checks.

**Never** paste `git diff` output of a secret-bearing file into chat or tickets. When scanning for traces, use tools configured to **redact** or output only filename, line number, and finding ID.

### 8.3. If a File Was Accidentally Staged (Not Yet Committed/Pushed)

In a sandbox repository, if `.env` was staged but not committed:

```bash
# Unstage the file ONLY; DO NOT delete the working-tree file.
git restore --staged .env

# Confirm .env is no longer staged and is ignored.
git status --short
git check-ignore -v .env
```

Then update `.gitignore` if needed and inspect remaining staged files. **If the secret already entered a commit or was shared in logs/PRs/chat, different handling applies**: follow the incident process below rather than merely unstaging.

### 8.4. Secret Committed Locally but Not Yet Pushed

Do not rush to push, and **never paste the token into support messages**. Procedure:

1. Hold off pushing and mark the machine/repository as containing sensitive data.
2. Verify whether the credential ever reached a remote, CI, PR, sync tool, or backup.
3. Notify Security/owner if the credential is real or readable by other applications.
4. Revoke/rotate if you cannot guarantee no one/nothing else accessed it.
5. Clean local history using an **organization-approved Git workflow**, re-verifying before pushing.
6. Retain minimal incident evidence per policy without storing the real secret.

**Never blindly run `git reset --hard` or delete `.git`** when unsaved work remains. A strictly local mistake allows lower-impact cleanup than rewriting shared remote history, yet credential safety still comes first.

## 9. Prevention Across Pull Requests, Pipelines, Webhooks, and Runners

### 9.1. Code Reviews Must Check Secret-Exposure Vectors

Reviewers should scrutinize changes to:

- Added/modified `bitbucket-pipelines.yml`, CI scripts, Dockerfiles, `pipe`s, or third-party actions.
- Added `.env`, JSON credentials, PEM/private keys, kubeconfigs, or Terraform variables.
- Changes to `logger`s, debug tracing, or HTTP client interceptors.
- Test fixtures containing real payloads, database dumps, or cURL requests with tokens.
- Code exporting configuration into browser/client bundles or source maps.
- New endpoints accepting credentials or shipping logs to third parties.
- Changes to SSH/Git auth rules, webhook receiver validation, or deployment scripts.

A PR from an untrusted fork/branch is **input under review**, not a command authorized to access production secrets. Gating must rely on permissions rather than informal comments saying "reviewed."

### 9.2. Branch Restrictions and Merge Checks

At a minimum:

1. Protect `main`/`release`, restricting direct pushes and force pushes per policy.
2. Require appropriate PRs/reviewers for the repo or sensitive CI/infra paths.
3. Use merge checks to require meaningful checks and genuine approvals.
4. Prevent disabling scanners/checks by editing one YAML line in the same PR without independent review.
5. Verify the **current source SHA**: a green scan on an older SHA does not clear new commits.
6. Execute scanners from trusted sources/versions, ideally reinforced outside the repo if an attacker could edit the YAML itself.

Merge checks govern **before merging**, whereas secret scanners/policies should guard **pre-push** and **inside/outside CI** where possible.

### 9.3. Secret Scanning: Do Not Confuse Bitbucket Cloud with Data Center

Teams may adopt organization-approved secret scanners such as **Gitleaks**, **TruffleHog**, or integrated SAST/secret detection tools. Depending on the tool, it can:

- Scan working trees, staged changes, or commit history.
- Run on PR creation or commit push in CI.
- Block merges on findings if enforced by policy.
- Send alerts to security and audit systems.

**Never assume Bitbucket Cloud always has built-in secret scanning enabled by default** unless verified against your actual features, plan, and integrations. Atlassian documentation on **native secret scanning for Bitbucket Data Center** does not automatically apply to **Bitbucket Cloud**. On Cloud, verify your exact enabled scanners, integrations, and repository policies.

### 9.4. Testing Scanners with Synthetic Data Before CI Rollout

Safe scanner rollout path:

1. Choose a tool and **pin the version** approved by Security.
2. Verify syntax/flags against documentation for that exact version.
3. Create a **synthetic canary string** with zero real privileges as an approved test fixture.
4. Scan staged changes or Git history within a defined scope.
5. Configure reporting to **redact values**, logging only finding type, file, line, and commit.
6. Establish false-positive triage and time-bound exceptions with owner approval.
7. Test negative/positive cases; confirm the pipeline fails on configured secret patterns.
8. Integrate into PR/merge checks and monitor scanner failures.

**Never upload full Git history** to an unapproved third-party scanning website just to test detection.

### 9.5. Runners, Forks, and Third-Party Code

For **self-hosted runners**:

- Treat the runner host as a **trust boundary**. Shell runners execute code directly on the host; Linux Docker runners still share the daemon/network depending on setup.
- Never grant production secret access to untrusted repositories or branches.
- Restrict egress and container image/package downloads to trusted registries.
- Patch runner agents/hosts and clean filesystem leftovers per runbook.
- For PRs from forks, check actual product behavior regarding secret injection—**never assume secrets are always injected or always blocked**; enforce protective policies before testing.
- Once a secret enters a **process/container**, child processes or malicious dependencies can read it; govern trust across every command executed.

Third-party **Pipes**, SDKs, plugins, actions, and AI agents can process code and environment variables; vet publishers, versions, network permissions, and data policies before granting secret access.

### 9.6. Webhook Signing Secrets and Bot Credentials

Webhooks fire on events like `repo:push`, `pullrequest:created`, or `pullrequest:fulfilled`. If the receiver uses HMAC verification, the **webhook signing secret** must also reside in the **receiver's** secret store, never hardcoded in a repository.

When webhook secret exposure is suspected:

1. Identify affected webhook URLs, receivers, event types, and scopes.
2. Rotate or revoke the secret on both sides using supported mechanisms.
3. Confirm the receiver validates signatures, timestamps/replay, and idempotency properly.
4. Audit event history for suspicious release jobs or bot actions.
5. Ensure the callback path rejects the old credential after cutover.

**Rotating a webhook secret does not audit already-processed requests.** A spoofed request may have created issues, triggered builds, or altered environments before revocation.

## 10. Detecting and Reporting a Secret Leak

### 10.1. Detection Sources

| Source | Example Alert | Minimum Evidence |
| --- | --- | --- |
| Developer | Notices `.env` staged/pushed or token pasted in comment | Repo name, branch/PR, commit SHA, path, and timestamp. |
| Pre-commit scanner | Flags credential-like string | Tool/rule ID, path, line, finding ID—**never the secret value**. |
| CI/PR scanner | Reports secret pattern on new commit | PR ID, run ID, affected SHA, scan scope. |
| Provider alert | Cloud/API vendor flags exposed key or anomalous usage | Credential ID/scopes/last-used and provider event ID. |
| Log monitoring | Detects authorization header/credential in build log | Run/step/time and restricted link; limit log exposure. |
| External report | Security researcher/customer spots string in public repo | Report channel, URL, timestamp, and propagation scope. |
| Incident investigation | Discovers credential copied into artifact/backup | Artifact ID, read permissions, retention, and consumers. |

A scanner alert **does not automatically prove exploitation**, yet suffices to **triage and respond**. If unsure whether a string is a real secret, never paste it into external tools just to "check."

### 10.2. What to Do in the First Few Minutes

When an **active** credential appears exposed:

1. **Never quote the secret value** in chat or tickets. Record **type**, **ID** (if non-sensitive), repo, commit/PR, file/line, time, and environment.
2. **Notify the owner and Security/Incident Response** via an organization-approved channel.
3. **Prioritize containment and disabling the exposed credential**, guided by impact; production/admin keys require urgent action.
4. Identify which systems consume the credential to plan **cutover**, without indefinitely delaying revocation out of fear of breaking jobs.
5. Limit further spread: restrict logs/artifacts/tickets and halt leaking pipelines per procedure.
6. Start an initial timeline and store required evidence in an **access-restricted** location per policy.
7. Assign someone to inspect audit logs to determine whether the credential was used.

**Deleting commits or force-pushing should not be your first move.** Those actions do not invalidate the old token and can destroy forensic evidence.

### 10.3. Practical Incident Triage Tiers

| Indicator | Reference Priority | Response |
| --- | --- | --- |
| Production/admin credential pushed to public repository | **Critical/urgent** | Rapidly revoke via owner/provider, isolate permissions, investigate abuse and data impact. |
| Credential printed in widely readable CI log | **High** or higher per scope | Restrict log access, revoke/rotate, trace users/apps that viewed it. |
| Read-only sandbox token in multi-member private repo | **Medium/High depending on impact** | Revoke/rotate, audit repo permissions and PR/CI. |
| Placeholder "NOT_A_REAL_TOKEN" flagged by scanner | **False positive if proven** | Close with evidence; do not suppress similar findings broadly. |
| `.env.example` containing only variable names/harmless placeholders | Typically not an incident | Verify no real values exist; tune scanner exceptions if needed. |

Severity levels are **internal prioritization rules**, not SLAs published by Atlassian. A sandbox token able to read a production mirror or pivot into cloud resources can still be Critical.

### 10.4. Incident Record That Does Not Re-Expose the Secret

Template:

```yaml
incident_id: "SEC-2026-042"
state: "TRIAGE"
reported_at_utc: "<ISO8601>"
reported_by: "<ROLE_OR_SAFE_USER_ID>"
secret_type: "Repository access token"
credential_identifier: "<NON_SECRET_ID_IF_AVAILABLE>"
owner: "Checkout Platform"
exposure:
  workspace: "acme-lab"
  repository: "checkout-api"
  commit: "<FULL_GIT_SHA>"
  pull_request: "<PR_ID_OR_NONE>"
  file_path: "config/credentials.local.json"
  first_possible_exposure_utc: "<ISO8601_OR_UNKNOWN>"
possible_copies:
  - "Git history"
  - "PR diff"
  - "Build logs"
containment: "<PENDING_OR_ACTION_WITH_TIMESTAMP>"
revocation: "<PENDING_OR_CONFIRMED_WITH_EVIDENCE>"
impact_assessment: "<PENDING_OR_FINDINGS>"
evidence_location: "<RESTRICTED_INCIDENT_VAULT_LINK>"
secret_value: "<DO_NOT_RECORD>"
```

**Omit the `secret_value` field in real records.** The snippet only reminds responders what must never be recorded. Unverified fields must stay `UNKNOWN` or `PENDING` rather than prematurely marked `DONE`.

## 11. Incident Response Runbook: Revoke Privilege First, Don't Just Hide Code

### 11.1. Ordered Response Flowchart

```mermaid
flowchart TD
    A["Suspected secret exposure detected"] --> B["Notify owner/Security<br/>limit distribution"]
    B --> C{"Likely a real, active<br/>secret?"}
    C -- "Uncertain" --> D["Triage safely without pasting<br/>value; contain if risk is high"]
    C -- "Yes" --> E["Prioritize revoke/disable<br/>or rotate to invalidate old key"]
    D --> E
    E --> F["Issue narrowly scoped new credential<br/>update legitimate consumers"]
    F --> G["Verify old key is rejected<br/>and systems run on new key"]
    G --> H["Investigate usage traces:<br/>Git, logs, artifacts, API audit"]
    H --> I["Clean copies/historical refs<br/>via approved plan"]
    I --> J["Re-verify + postmortem<br/>scanner/review/rotation"]
```

In real incidents, **containment and forensics can run in parallel**. When immediate revocation causes major disruption, the incident commander must pick a safe priority action—such as network/permission locking or controlled provider rotation—rather than leaving a leaked credential active indefinitely.

### 11.2. Step 1 — Triage and Scope Determination

Never collect plaintext secrets into reporting vaults. Record only:

- **Credential type:** API token, repository access token, cloud key, DB password, SSH private key, webhook signing secret, etc.
- **Issuer/provider:** Bitbucket, cloud IAM, payment sandbox, database, SSH service, secret manager, etc.
- **Environment:** test/staging/prod; region/cluster if applicable.
- **Scopes and permissions:** read/write/admin, target resources, and expiration date.
- **Owner:** responsible team/app or individual identity.
- **First possible exposure:** initial commit, PR, log/artifact, public exposure.
- **Likely active status:** already revoked/expired, or revocable immediately?
- **Abuse paths:** repo clone, read/writes, payment API, cloud resources, deployment, signing, etc.

For key pairs, seeing that "the public key still works" does not mean the private key wasn't read. If a **private key** appeared in public Git, treat it as compromised and **replace the key pair** per procedure.

### 11.3. Step 2 — Containment to Stop Ongoing Damage

Actions executed by authorized owners:

- **Revoke/disable** the credential at the **issuing provider**.
- Temporarily narrow scopes or lock the service identity if revoke/rotate cannot finish immediately, with a recovery plan.
- Pause jobs/scripts that keep printing the token or sending it to third-party services.
- Restrict read permissions on secret-bearing logs/artifacts; store incident evidence in a secure vault.
- Temporarily block production actions from a suspected compromised runner/identity.
- For cloud credentials, inspect active sessions/temporary tokens and IAM policies per provider; revoking a static key does not always terminate already-issued sessions.

**Do not unilaterally lock out accounts or delete shared multi-team runners** without proper authorization and impact assessment. Containment requires an accountable owner and recorded timestamps.

### 11.4. Step 3 — Revoke vs. Rotate: Two Different Concepts

| Action | Goal | Post-Action Verification |
| --- | --- | --- |
| **Revoke/disable** | Stop the **old** credential from granting access | Provider confirms revoked, authorized negative auth test fails, audit shows no valid new use of old key. |
| **Rotate** | Create/provision a **new** credential, update consumers, retire old value | Consumers work on new key; old key invalid per policy. |
| **Narrow scope** | Shrink permissions of service identity/token | Token cannot perform out-of-scope actions; still revoke if exposed. |
| **Expire TTL** | Limit remaining validity window | Check TTL and issued sessions; never rely on natural expiry in emergencies. |
| **Remove from Git** | Reduce exposure in source/history during coordinated cleanup | Shrinks reachable copies only; **never replaces revocation**. |

During an incident, you typically must **invalidate the old credential** and **issue/cut over to a new credential**. Some providers offer a **Rotate** button that creates a new secret while **keeping the old token valid during a grace period**. Understand the provider's exact semantics and never assume clicking Rotate invalidates the old key instantly.

### 11.5. Step 4 — Restore Legitimate Consumers

After invalidating the old credential:

1. Issue a **new identity/token with minimal scopes**; never clone an admin token.
2. Store it in the appropriate **secret manager/secured variable**, never in Git.
3. Update CI/deployment/service configs per workflow; reuse the **same variable name with the new value** where appropriate.
4. Restart/reload required consumers to pick up the new credential.
5. Verify legitimate functions: Git fetch/push, staging deploy, API calls, DB connections, webhook validation, etc.
6. Keep an audit trail of credential/consumer updates without logging plaintext.
7. Have a plan if a forgotten consumer fails on the revoked key rather than re-enabling the leaked key.

Never update CI with a credential **copied from an old commit**. If automated rotation is lacking, handle manually with approval and schedule post-incident automation improvements.

### 11.6. Step 5 — Assess Impact and Potential Abuse

Questions for Security/owners:

- Were there anomalous API requests since first possible exposure?
- Was the token used from unusual IPs/regions/user agents?
- Were there unexpected Git clones/fetches/pushes, branch/repo config edits, or new token creations?
- Were there suspicious Pipeline/deployment/webhook triggers, runner activity, or artifact downloads?
- Were cloud resources, object storage, IAM policies, or data read/modified?
- Were secondary sessions issued from the credential prior to revocation?
- Was customer data accessed, triggering legal/compliance notification duties?

**Never run "login tests" using the exposed secret against production** without owner sign-off and a safe plan. Negative checks should rely on provider audit/status, lab accounts, or minimal approved calls.

### 11.7. Step 6 — Remove Traces and Conduct Postmortem

Only after containment/rotation and impact evaluation does the organization decide on:

- Removing the string from the working tree / a new commit.
- Scrubbing credentials from PR descriptions/comments/tickets, CI logs/artifacts, and controlled copies.
- Whether **Git history rewrite** and coordination across forks/clones/refs are required.
- Updating scanners, code reviews, secret scopes, and deployment policies to prevent recurrence.

In many cases, **revocation and monitoring** are the core actions; history cleanup reduces residual exposure rather than proving the credential was safe.

## 12. Revoking Bitbucket Cloud Access Tokens at the Right Scope

### 12.1. Repository Access Token

Atlassian describes a **repository access token** as a single-repository automation credential with scopes and expiration, whose plaintext value cannot be viewed again after creation.

If exposed, a **repository admin** can:

1. Open the exact repository on `bitbucket.org`.
2. Select **Repository settings**.
3. Under **Security**, select **Access tokens**.
4. Locate the **token ID/name**, verifying owner, scopes, and consumers.
5. Select **Revoke** and confirm per incident procedure.
6. Update consumers with a new token or approved workload identity.
7. Confirm legitimate API/Git operations succeed and the old token is denied.

Paths and button labels may vary across UI updates. **Never** share the token value to ask others to identify it; use **name/ID**, access audits, and the secret owner.

### 12.2. Rotating a Token Does Not Necessarily Invalidate Immediately

Bitbucket Cloud supports **Rotate** for repository access tokens. Per Atlassian documentation:

- Expired token: old secret is already invalid.
- Token with **30 minutes or less** remaining: after rotation, it may remain valid until its original expiration.
- Token with **more than 30 minutes** remaining: the old token's remaining lifetime is shortened to **30 minutes**, providing a transition window.

**Crucial when a credential has leaked:** When immediate containment is required, **do not simply click Rotate and declare the old key invalidated**. Coordinate with the owner to **Revoke immediately** or restrict/isolate per procedure, accepting or mitigating brief downtime.

Routine scheduled rotation differs from **incident revocation**. In an incident, the criterion is that **the old key stops granting access** within the required response window.

### 12.3. Project and Workspace Access Tokens

Bitbucket also offers **project/workspace access tokens** depending on plan; per Atlassian these tiers relate to Premium features. If exposed:

- **Project admin** revokes at **Project settings → Security → Access tokens**.
- **Workspace admin** revokes at **Workspace settings → Security → Access tokens**.
- Review project/workspace scope prior to revocation to identify **all affected repos and automation consumers**.
- A broad-scope token increases incident severity and the number of systems to audit.
- Post-revocation, verify legitimate jobs run on new credentials or workload identities.

Never confuse repository/project/workspace access tokens with **Atlassian account API tokens**, **OAuth tokens**, **app passwords**, or vendor credentials; each has its **own management page and revocation flow**.

### 12.4. External Cloud/Vendor Tokens

If exposed:

- **AWS IAM access key:** disable/delete the key via IAM per procedure; audit CloudTrail, workloads, and sessions.
- **Azure service principal credential:** rotate/revoke at Microsoft Entra and inspect sign-ins/audits.
- **GCP service account key:** disable/delete in IAM; inspect Cloud Audit Logs and workloads.
- **Database password:** change in the DB/auth provider, update services, and monitor connections.
- **SSH private key:** replace key pair, remove the old public key from authorized endpoints/deploy keys per permissions.
- **Webhook secret:** update on both sender and receiver; check signatures, replay controls, and event history.

These examples illustrate **action categories**, not tested step-by-step instructions for every cloud. The respective owner/provider holds responsibility for exact procedures; Bitbucket cannot revoke an AWS token merely by deleting a CI variable holding it.

## 13. Cleaning Secrets from Git: Goals, Limits, and Risks

### 13.1. The First Step Is Not Rewriting History

A pushed credential can persist across:

```text
Branch HEAD
Historical commits
Tags and release branches
Open/closed PR references and patches
Forks and downstream clones
CI logs, artifacts, caches, Docker layers
Developer laptops and backups
Search/index/third-party integrations
```

Therefore:

1. Revoke/rotate the credential **first** per safety priority.
2. Open an incident/audit record and assign restricted handling.
3. Fix HEAD code so it **stops referencing** the literal secret.
4. Add ignore/scanner policies to block future commits.
5. Assess Git history and remaining accessible copies.
6. Execute remote history rewrites only with an **organizational plan, owner sign-off, and coordination**.

Adding `.gitignore` and removing the value at HEAD **protects future commits**, without deleting earlier copies from history.

### 13.2. If a File Is Already Tracked

After the **old credential is invalidated** and the owner approves source cleanup, you can untrack a local config file in the **next commit**:

```bash
# Illustrative only when keeping the local file while stopping Git tracking.
# Check paths, permissions, and data before running.
git rm --cached config/credentials.local.json

# Inspect staged file list; do not print credential contents.
git diff --cached --name-status
git status --short
```

Then commit the change through PR/review. **`git rm --cached` does not remove blobs from prior Git history.** It removes the file only from the index for the upcoming commit while keeping the local working-tree file intact. Copies in clones, PRs, and logs persist.

### 13.3. When Is Git History Rewrite Necessary?

History rewriting may be necessary when:

- Secret contents remain visible in old commits and the organization must reduce Git readability.
- Large private files/PII or prohibited data were committed.
- Legal/compliance or incident-response assessment mandates historical purging.

However, it carries risks:

- **Changes commit SHAs**, potentially breaking PRs, branch protections, tags, CI, deployment provenance, links, signatures, and clones.
- Requires coordinating **all branches/tags/forks** and users holding local clones.
- **Hidden refs, PR refs, caches, backups, and un-garbage-collected server objects** may remain.
- Force-pushing may be blocked by policy or disrupt collaboration.
- Some server-side historical states on hosting platforms cannot be purged solely via force-push; **Atlassian Support** or product-specific procedures may be needed.

**Never hand out `git push --force --all` as a "self-serve recipe" for a shared repository.** Such work requires a Git specialist/owner to plan, take safe backups, use version-appropriate tools like `git-filter-repo` or BFG, validate in a mirror sandbox, schedule a freeze window, and coordinate with the team.

### 13.4. Coordinated History Cleanup Steps

1. **Containment achieved:** old credential no longer grants access.
2. **Map refs/objects:** branches, tags, PR refs, forks, clones, backups.
3. **Select tool and scope:** scrub matching token patterns vs. removing paths—assess risk to legitimate files.
4. **Back up and preserve evidence securely:** use restricted storage to avoid creating new public copies.
5. **Freeze changes temporarily:** notify developers to avoid concurrent merges or force pushes.
6. **Test rewrite in an isolated clone:** verify CI, Git ref consistency, and unintended side effects.
7. **Execute under approval:** owner coordinates updating remotes, tags, and branch protections per plan.
8. **Coordinate team re-cloning/rebasing:** prevent accidental re-pushing of dirty history from local clones.
9. **Check server/PR/artifact/cache:** confirm whether old references remain reachable.
10. **Close incident with evidence**: secret revoked, impact assessed, follow-ups assigned.

Even after all steps, **you cannot prove all external copies are purged** if the repository was ever public or cloned. Revocation therefore remains the primary defense.

### 13.5. Rules for PRs Containing Secrets

If a token is spotted in an OPEN PR:

- **Do not merge** the PR.
- Alert owner/Security and revoke the credential.
- Avoid creating extra copies; never quote the literal token in comments.
- Author fixes code/commits to remove the secret and repair the pipeline.
- Verify PR diffs and commit history for remaining exposure; a comment saying "removed in new commit" does not erase earlier commits.
- If deep historical object removal is needed, coordinate admins/Support and a rewrite plan.
- Re-run scanners on the fixed revision, remembering **a pass does not prove the old token wasn't used**.

## 14. Cleaning Copies Outside Git: Logs, Artifacts, Runners, and Integrations

### 14.1. Pipeline Logs May Retain Secrets

If a CI script printed a secret:

1. **Identify pipeline run/step**, repository, commit SHA, and timeframe.
2. Restrict log access using supported mechanisms; record ticket/evidence.
3. **Revoke/rotate** the exposed credential at the issuer.
4. Check whether logs shipped externally to APM, SIEM, chat notifications, issue trackers, or email.
5. Evaluate deleting/shortening retention of exposed logs per permissions and policy; never destroy needed forensic evidence without approval.
6. Fix the script to stop printing credentials and retest in a sandbox using a **synthetic value**.
7. Ensure post-incident scanners/monitors do not copy raw secret values elsewhere.

**Never** broadcast secret-bearing logs to the whole team asking "can anyone see this?" Wider audiences need only metadata and remediation status.

### 14.2. Artifacts and Caches

Files that can accidentally harbor secrets:

```text
dist/config.json
build/debug-output.txt
coverage/test-fixtures.json
reports/http-requests.log
.npmrc
.docker/config.json
kubeconfig
service-account.json
```

Even when untracked by Git, `artifacts` and caches in Pipelines can transfer files across steps or hold them in temporary storage. During an incident:

- Inspect `bitbucket-pipelines.yml` and actual scripts to determine **which paths were saved**.
- Check artifact metadata and read permissions per run.
- Revoke secrets first, then handle artifacts/caches per product policy.
- Check image registries/layers if files were `COPY`-ed into containers.
- Sanitize files before publishing test reports or downloading artifacts.
- Produce a clean new build without secrets, backed by audit and checksums.

Never run broad Docker volume/cache wipe commands on a shared self-hosted runner without checking active workloads.

### 14.3. Logs in External Systems

A script passing a token in a query string can be logged by:

- Reverse proxies, API gateways, and web server access logs.
- Network monitoring / APM distributed tracing.
- CLI/debug stdout or shell history.
- Chat bots posting error summaries containing raw responses.
- Tickets, PR comments, or CI artifacts.

If a token reached those systems, **coordinate with each system's owner** to purge copies. Rewriting Git history will not clean proxy logs or already-emailed tickets.

### 14.4. Local Developer Machines

Risk-reduction rules:

- Use the OS keychain/credential manager where approved by the organization.
- Never copy private keys into cloud-synced folders or other repos.
- Protect file permissions via OS ACLs and disk encryption.
- Avoid saving secrets in shell history, clipboard managers, or screenshots.
- If a laptop is suspected compromised, work with IT/Security to inspect and revoke credentials rather than just deleting one file.
- When teams use local `.env` files, each developer gets a **dedicated sandbox identity**—never share a production token in group chat.

**Never treat `unset TOKEN` as revocation**: it clears only the current process's environment; other processes and the token-issuing server still accept the old credential.

## 15. Verifying After Revocation and Rotation

### 15.1. Criteria That Containment Is Achieved

For any credential, require at least:

| Condition | Expected Evidence |
| --- | --- |
| **Old credential invalid** | Provider status/audit or approved negative test confirms rejection of old key. |
| **Legitimate consumers work** | Pipeline/app runs with the **new** credential in the right environment without logging secrets. |
| **Permissions narrowed** | Active scopes/IAM policies reviewed; no excess privileges remain. |
| **Critical copies addressed** | Git HEAD, PRs, build logs/artifacts/runners, and downstream copies assigned owners/statuses. |
| **Abuse evaluated** | Audit logs and anomaly investigation completed for the exposure window. |
| **Root cause mitigated** | Scanners/checks, `.gitignore`, reviews, and runtime protections verified. |

**Never mark `DONE` solely because the new token works.** If the old key remains active, incident containment is incomplete.

### 15.2. Negative Tests Must Be Safe

A "negative test" verifies an identity **is denied** access to a resource. Execution:

- Prefer reading provider status/revocation records and audit logs.
- If policy permits testing auth with the old token, run against a **read-only/non-sensitive** endpoint within scope by an authorized owner, **never recording the token in CLI history/logs**.
- Never hammer production login endpoints or run write operations with an old token.
- Record outcome as `DENIED/INVALID/EXPIRED` plus timestamp—never save the token.
- Check for **lingering sessions** if the provider issues child tokens/sessions that need separate revocation.

Testing must occur within an approved incident response; **never** tell learners to copy exposed credentials into `curl` commands.

### 15.3. Positive Tests for the New Secret

A single `Successful` CI run does not automatically prove the new credential was exercised:

- Scripts might skip API calls due to a feature flag or mocked test.
- The pipeline may have run on a different SHA/branch.
- A step lacking `deployment: staging` may have picked up a variable from another scope.
- The new credential may be provisioned while the service has not reloaded/restarted.
- One node may still hold the old secret, causing intermittent failures.

Therefore, positive testing should:

1. Confirm exact **application/service, environment, consumer, and revision**.
2. Verify a narrow authorized action succeeds under the new identity.
3. Cross-check provider audit logs against test timestamp and expected identity/role.
4. Confirm out-of-scope actions remain denied.
5. Watch system metrics/errors after cutover.
6. Declare "restored" only after owner confirmation against real conditions.

### 15.4. Investigation Window and Audit Logs

A credential may have entered the repository at **T0**, been discovered at **T1**, and revoked at **T2**:

```text
T0: first possible exposure
    |--------- Audit review window ---------|
T1: discovered                         |
T2: old credential invalidated --------+
T3: new credential live and validated
T4: copies cleaned / postmortem
```

Teams must inspect **activity across the entire T0–T2 window**, not just after the alert fired. If T0 is unknown, record **UNKNOWN and expand the window reasonably** per policy. "Saw no strange requests" where logging is incomplete **does not prove** the credential wasn't abused.

### 15.5. When Data Exposure Is Possible

If the leaked permissions could read or alter data:

- Engage Security/privacy/legal and system owners per incident workflow.
- Assess accessed/modified data, backups, audit retention, and potential notification obligations.
- Keep evidence in access-restricted storage to support investigation without further exposure.
- Never promise "no data was exposed" without sufficient audit or network evidence.
- Draft a remediation plan covering privileges, monitoring, code review, access rotation, and customer notifications if required.

## 16. Scheduled Rotation and Breaking Dependence on Old Keys

### 16.1. Routine Rotation vs. Incident Rotation

| Criterion | Scheduled Rotation | Leak-Driven Rotation |
| --- | --- | --- |
| Purpose | Reduce credential age, meet policy | **Invalidate access that unauthorized parties may hold**. |
| Timing | Planned maintenance window | Urgent priority based on risk tier. |
| Cutover | Controlled overlap/grace window possible | Any window where old key stays active is **risk** to minimize. |
| Verification | Consumers run on new key; old key expired/revoked | Plus forensic investigation into old key usage. |
| Git history changes | Usually unnecessary | Possibly needed, though **never replaces revocation**. |

### 16.2. Create New Key Before Removing Old Key Pattern

For uncompromised credentials when the provider supports dual active keys:

```text
Review scopes / owner
       |
Create new restricted credential
       |
Update secret manager / Bitbucket secured variable
       |
Validate all consumers use new credential
       |
Revoke old credential
       |
Confirm no stale clients, record audit
```

During a **confirmed leak incident**, you may need to **revoke earlier** and accept brief downtime to halt abuse. Do not blindly follow routine rotation if Security requires immediate containment.

### 16.3. Safe Automation

Teams can reduce manual toil using:

- Secret managers supporting **automatic rotation, TTLs, and auditing**.
- OIDC/workload federation to eliminate long-lived keys.
- CI checks verifying expiration/access **without reading plaintext** where possible.
- Owner alerts prior to expiry and after secrets have zero active consumers.
- Connectivity checks in sandbox/staging before production cutover.
- Periodic **access reviews** to retire unused tokens.
- Offboarding processes revoking personal credentials and orphaned service identities.

**Never** write a 24-hour scheduled pipeline that `echo`es all environment variables to "verify tokens"—that creates a log repository full of secrets.

### 16.4. Managing Cross-System Dependencies

For example, `CHECKOUT_SERVICE_TOKEN` might be consumed by:

```text
Bitbucket staging pipeline
Local QA script
Integration test runner
Webhook receiver
Legacy scheduled job
```

Before rotating, the inventory must list every consumer needing updates. If one consumer is missed, never re-enable the compromised old credential; fix the service instead and monitor errors. Long-term, issue separate tokens per consumer or migrate to workload identities.

## 17. Case Study: Sandbox Payment Token Leaks into a Pull Request

### 17.1. Context

Checkout team using Bitbucket Cloud:

```text
Workspace: acme-lab
Repository: checkout-api (private)
Branch: feature/PAY-142-quantity-validation
PR: #84
Pipeline: pull-requests
Environment: staging / payment sandbox
Secret: PAYMENT_SANDBOX_API_TOKEN (treated as real in this fictional scenario)
Incident: SEC-2026-042
```

A developer wanting to run integration tests accidentally commits `config/payment.env` containing a sandbox token to the branch. PR #84 opens, a scanner flags a sensitive string in the file, and an earlier build log also printed the authorization header. **No usable token is shown in this lesson.**

### 17.2. State at Discovery

| Item | Simulated Observation | What Must Be Verified |
| --- | --- | --- |
| Repository | Private, many devs have Read | Were forks/clones/copies synced? |
| Token | Sandbox API token allowed to create test transactions | Is token still active, exact scopes, last-used? |
| Git | File committed/pushed once | Commit SHA, which refs/PRs hold the blob? |
| Pipeline | Run #426 finished, log holds header | Who can view logs; were logs exported? |
| Secrets management | Repo CI already has a secured variable of the same name, yet local file was committed | Are any consumers reading the token from Git? |
| Business | No unusual transactions seen yet | Is audit coverage complete enough to conclude that? |

Conclusions **never** to jump to: "private repo so it's fine," "only sandbox so it doesn't matter," "scanner false positive because pipeline is green."

### 17.3. First Minutes: Detection and Containment

1. Reviewer **does not approve/merge**, notifies Security/Checkout owner on an authorized channel.
2. Records PR ID, commit SHA, file path, rule ID, and pipeline log link **without plaintext**.
3. Secret owner checks token provider and **revokes/disables old token**, recording evidence.
4. Owner updates secret store / Bitbucket **secured staging variable** with a narrowly scoped new token.
5. QA switches sandbox tests to the new credential; verifies health and zero token logging.
6. Restricts viewing or handles logs/artifacts containing the token per runbook.
7. Security begins reviewing sandbox API audit logs across the **window from push to revocation**.

**Do not wait to close/delete the PR before revoking.** A token inside Git history after a PR closes remains valid until the provider revokes it.

### 17.4. Fixing Code and CI to Prevent Recurrence

The author:

- Removes `config/payment.env` from the index in a new commit per workflow.
- Adds ignore rules and an `.env.example` containing harmless placeholders.
- Updates the test script to read `PAYMENT_SANDBOX_API_TOKEN` from a scoped secured variable or secret manager.
- Removes all `echo`/debug tracing/token-bearing HTTP URLs from scripts.
- Adds scanner checks to PRs and requires reviewers to inspect YAML/scripts.
- Pushes the fix, runs scanners/tests on the new SHA; reviewer checks the diff and updates comments.

However, **Git history and build #426 still require separate cleanup planning**. A clean PR HEAD alone is insufficient.

### 17.5. Investigation and Recovery

Security/owner verifies:

1. Old token shows revoked/invalid status.
2. Whether any suspicious sandbox API calls occurred prior to revocation.
3. Whether any sandbox data/resources were modified.
4. Which pipeline runs, logs, artifacts, and external systems captured the token.
5. Whether team-coordinated Git history rewrite is needed or the revoked token stays archived strictly in access-restricted forensic evidence per policy.
6. Whether repo branch protections and runner permissions prevent unreviewed PR code from accessing production credentials.

Only when the incident owner approves all criteria is it marked **CONTAINED/RECOVERED**. If logs are incomplete, record **impact undetermined** rather than claiming nobody used the token.

### 17.6. Postmortem

Hypothetical root causes:

- Developer lacked an `.env.example` template and ignore rules.
- PR checks lacked an appropriate scanner.
- Debug script logged the authorization header.
- Sandbox token was shared by multiple developers, hindering individual attribution.

Prevention plan:

- Provide safe configuration templates and pre-commit scanners.
- Mandate review of `bitbucket-pipelines.yml` and integration scripts.
- Issue per-consumer scoped identities/short-lived tokens where supported.
- Add alerts on anomalous token usage and verify log redaction.
- Run periodic sandbox rotation drills.

### 17.7. Decision Table for Similar Cases

| Scenario | Right Action | Insufficient Action |
| --- | --- | --- |
| Token not committed, only staged accidentally | Unstage, fix ignore rules, check all sharing paths | Assuming 100% no other copies exist without checking. |
| Token pushed to private repo | Report to Security, revoke/rotate, audit, clean up | Making branch private (already private). |
| Token in public gist/PR | Urgent revoke, assess public exposure, coordinate with platform | Simply deleting the web page. |
| Token in CI log | Revoke, restrict logs, trace copies and job source | Enabling masking after the token was already printed. |
| Deploy bot SSH private key leaked | Replace key pair, remove old trust, audit Git/host access | Only changing Atlassian account password. |
| Webhook HMAC secret leaked | Rotate on both sender/receiver, audit/replay defense | Deleting secret from Bitbucket YAML while receiver still accepts it. |
| Production cloud key leaked | Urgent incident, disable/revoke, assess sessions/IAM/audit/data | Waiting for next month's scheduled rotation. |

## 18. Troubleshooting and Common Misconceptions

| Symptom or Misconception | Cause / Limitation | Proper Action |
| --- | --- | --- |
| "Repo is private, so committed tokens are safe" | Users with clone access, forks, CI, and dev machines can retain copies. | Revoke/rotate if a real secret leaked; assess scope. |
| "I deleted `.env` in a new commit" | Blob remains in prior Git history. | Revoke first, evaluate history cleanup/refs/copies afterward. |
| "I added `.env` to `.gitignore`" | Ignore rules do not affect already-tracked files. | Check `git ls-files`, untrack in a new commit, and handle history safely. |
| "I switched the public repo to private" | Downloaded/indexed copies may persist. | Revoke/rotate, audit usage, and check uncontrolled copies. |
| "Secrets in secured variables can never leak" | Anyone permitted to edit CI can access the secret at runtime. | Branch restrictions, script reviews, scoping, and short-lived identities. |
| "Logs masked it, so no need to revoke" | Secret could have been exfiltrated elsewhere or logs exported pre-masking. | Investigate incident, rotate/revoke if exposure suspected. |
| "Token still works after I clicked Rotate" | Provider may keep a **grace period**. | Check provider semantics; revoke immediately for instant incident cutoff. |
| "I deleted the repository variable, so the credential won't work" | External provider tokens remain active outside Bitbucket. | Revoke at issuer/provider; confirm old key is invalid. |
| "Production variable was used in a fork PR" | Scope/runner trust/pipeline permissions unprotected. | Isolate PR jobs, restrict secrets/deployments, review branch and environment controls. |
| "OIDC is enabled, yet anyone can assume the prod role" | Trust policy lacks repo/branch/deployment claim constraints. | Tighten issuer/audience/subject conditions and IAM permissions; run negative tests. |
| "Git scanner passed, so nothing is leaked" | Scanners can miss patterns/commits/logs or have false negatives. | Check coverage/rules, revoke exposed credentials, inspect copies. |
| "Scanner flagged a harmless placeholder" | False positive or test canary. | Triage with safe evidence, create reviewed/time-bound exception; never disable scanner globally. |
| "I just need to force-push a clean history" | PR refs, forks, clones, backups, and caches can retain secrets. | Coordinate cleanup with owners/Atlassian Support as needed; never replaces revocation. |
| "Changed cloud key, yet app still fails" | Consumers not updated/restarted or new IAM scope insufficient. | Check identity, deployment variables, and provider audit; never re-enable leaked key. |
| "New token works, incident over" | Old token may still work or data impact remains uninvestigated. | Positive test + negative/revoke confirmation + forensic review. |
| "I pasted the token into Run pipeline input" | Custom variables are not secret stores. | Replace/revoke token if saved/visible; move to secured variables or OIDC. |
| "Repository-scoped variable used instead of deployment variable" | Naming collision and context-dependent precedence. | Verify scope/precedence against current docs using dummy values. |
| "Deployment permission button missing" | Plan/feature/workspace policy may not support it. | Check Bitbucket Premium; govern access within actual capabilities. |
| "Need to upload `.env` as an artifact for next step" | Widens read surface and retention exposure. | Inject secrets independently per step via secured variables/secret provider. |
| "Prod runner compromised, only rotated one token" | Host/daemon/cache/processes may hold other rights or malware. | Host incident response, credential inventory, reimage/isolated recovery per policy. |
| "API credential pasted in PR comment" | Comments are outside Git blobs but stored and sent in notifications. | Revoke, handle comments/notifications per permissions, audit recipients. |
| "No strange requests, so no breach" | Audits may lack coverage, sampling, or retention. | Document evidence limits, investigate per risk scope; never make unverified guarantees. |
| "CI job needs all workspace secrets" | Huge blast radius across repos/PR scripts. | Separate per-repo/per-environment service identities, OIDC/manager where available. |

### 18.1. Diagnosing a Step Unable to Read a Secret

When a pipeline fails with `SERVICE_AUTH_TOKEN not set`:

1. Identify which context the step runs in (**PR/push/custom/deployment**).
2. Verify the exact workspace/repository/environment in Bitbucket settings.
3. Check the **exact variable name and capitalization**.
4. If a deployment variable, does the step specify `deployment: <environment>`?
5. If a scoped secret manager, are the identity/claims/role correct?
6. If OIDC, does the step have `oidc: true` and does the trust policy allow the role?
7. If using a runner, are network/identity services permitted to reach the secret manager?
8. Check whether the secret was recently revoked/expired or needs a consumer restart.
9. Log only **redacted metadata and errors**—never enable `set -x` or `env` to dump all variables.
10. Verify with a sandbox run and provider audit instead of sending tokens into a PR.

**Never "fix" this error by committing the secret into YAML** just to "get the pipeline green first."

### 18.2. Separating Authentication Errors from Authorization Errors

An API call can fail due to:

| Code / Situation | Likely Cause | Response |
| --- | --- | --- |
| **401 Unauthorized** | Invalid/expired credential or wrong auth syntax | Check issuer, rotation, credential store; never log token. |
| **403 Forbidden** | Valid identity lacks scope/role or blocked by resource policy | Review least privilege and access restrictions. |
| **429 Too Many Requests** | Rate limit, not necessarily wrong credential | Back off per policy; avoid aggressive retries. |
| **5xx / provider outage** | External service error | Check provider status/outages; avoid unnecessary mass token rotations. |
| **TLS / certificate error** | Network/trust store/mTLS issue | Fix CA/proxy safely; **never** disable TLS verification to test. |
| **Unknown / ambiguous** | Insufficient logs or SDK hides cause | Gather restricted metadata; use provider audit and sandbox negative tests. |

Never conclude solely from one HTTP status code that a credential was stolen or is completely safe.

## 19. Practical Lab: Prevention and Response Using Dummy Data

**Lab environment:** Hypothetical workspace `devops-lab`, repository `secret-safety-practice`, branch `feature/SEC-LAB-01`. Learners must use only **harmless dummy strings** supplied by the instructor—never active API keys, SSH keys, or DB passwords. Without Git/Bitbucket write access, perform analysis on simulated records; **never create a public repo to test dropping real keys**.

### Part A — Classifying Information

The instructor provides a simulated config file:

```dotenv
APP_ENV=local
PUBLIC_STATUS_URL=https://status.example.invalid
DEMO_TOKEN=NOT_A_REAL_TOKEN_LAB_ONLY
PAYMENT_API_TOKEN=REPLACE_WITH_OWN_SANDBOX_TOKEN
DATABASE_URL=REPLACE_WITH_LOCAL_TEST_DSN
```

Learners:

1. Classify which variables are public config and which **would hold secrets in real environments**.
2. Explain why `NOT_A_REAL_TOKEN_LAB_ONLY` is a harmless placeholder rather than real access.
3. Propose storage locations for real values: secret manager/secured variable/OS keychain.
4. Record owner, scope, environment, and TTL/rotation schedule **without recording values**.

### Part B — Setting Up Template Files and Ignore Rules

1. Create `.env.example` with **placeholders only**.
2. Use `.gitignore` to exclude `.env` and `.env.*` while keeping `!.env.example`.
3. Run `git status --short` and `git check-ignore -v .env`.
4. Run `git ls-files .env` to observe that ignore rules do not untrack already-tracked files.
5. Check `git diff --cached --name-only` prior to committing.
6. Create zero real tokens and paste no sensitive values into reports.

### Part C — Reviewing a Simulated PR

The instructor supplies a hypothetical diff:

```diff
+# bitbucket-pipelines.yml - example unsafe change
+- 'echo "$STAGING_PAYMENT_API_TOKEN"'
+- 'curl "https://example.invalid/api?token=$STAGING_PAYMENT_API_TOKEN"'
```

Learners must:

- Flag it as **BLOCKING** because the script prints the token and embeds it in a URL query string.
- Write a review comment proposing removal of both lines and using a proper client/SDK.
- Inspect `set -x`, artifacts/caches, and PR/runner permissions.
- Explain why **a secured variable does not make those commands safe**.
- Keep review comments simulated within the lab; never submit real tokens.

### Part D — Designing Scoped Variables

In a lab account if permitted, create a **dummy variable** at repository or staging environment scope:

```text
NAME: STAGING_LAB_PLACEHOLDER
VALUE: NOT_A_REAL_SECRET_LAB_ONLY
SECURED: enabled for exercise
SCOPE: staging/repository as assigned
```

Requirements:

1. Do not write the value into `bitbucket-pipelines.yml`.
2. Use a harmless custom pipeline to verify the **variable exists** without printing its value.
3. Explain why this variable **cannot deploy anything** since it is merely a placeholder.
4. Identify who can manage variables vs. who can edit YAML.
5. Delete the lab variable once the instructor/owner confirms completion.

Sample lab YAML:

```yaml
image: alpine:3.20

pipelines:
  custom:
    check-lab-variable:
      - step:
          name: Confirm sandbox placeholder exists without printing
          script:
            - 'test -n "$STAGING_LAB_PLACEHOLDER"'
            - 'echo "Sandbox placeholder configured"'
```

If the lab variable is placed **strictly in the staging deployment scope**, the verification step must include `deployment: staging` and adhere to configured controls/permissions; **do not assume deployment variables exist in a regular custom step**.

### Part E — Simulated Incident Drill

Scenario:

```text
10:00 UTC  Demo token X committed to feature branch
10:02 UTC  Developer pushes to private sandbox repository
10:03 UTC  PR #12 opened
10:05 UTC  Scanner flags finding in config/payment.env
10:07 UTC  Team opens ticket SEC-LAB-01
10:09 UTC  Owner simulates revoking X
10:12 UTC  Hypothetical consumer receives token Y
10:18 UTC  Simulated negative/positive tests pass
10:30 UTC  Cleanup & postmortem
```

Learners:

1. Write the exact timeline from first possible exposure (10:02) to invalidation (10:09).
2. Distinguish **detection**, **containment**, **rotation**, **cleanup**, and **postmortem**.
3. Draft an incident record **without containing X or Y**.
4. List places copies may reside: Git refs, PRs, logs, artifacts, forks, clones, backups.
5. Propose how to verify revocation **without using a real token**.
6. Explain why `git rm --cached` or history rewriting does not replace revocation.
7. Decide when and by whom affected parties should be notified.

### Part F — Alternative Scenario Analysis

| Scenario | Expected Decision |
| --- | --- |
| Unusable dummy key sitting only in an unshared local file | Verify origin/validity, clean locally, document policy; escalate if uncertain. |
| Usable production admin key exposed in a public PR | **Urgent revoke/containment**, incident commander/Security, audit and data impact assessment. |
| Bitbucket token rotated but still in grace period | Do not declare old token invalid; apply proper revocation/containment. |
| Scanner flags harmless canary string | Triage as false positive with evidence; do not trigger real leak incident. |
| Secret manager updated yet app still uses old key | Check consumer reload and provider audit; never restore compromised credential. |
| PR's latest source SHA is clean yet earlier commit held token | Token must be invalidated and historical refs/copies handled; do not look only at HEAD diff. |

### Part G — Drill Report

Template:

```text
LAB_NAME: Secure secrets outside source code
REPOSITORY: devops-lab/secret-safety-practice (sandbox)
PLACEHOLDERS_ONLY: YES
GITIGNORE_CHECK: [observed outcome]
PIPELINE_RUN: [real link if run; otherwise NOT RUN]
VARIABLE_SCOPE: [observed setting or simulated]
INCIDENT_ID: SEC-LAB-01
FIRST_POSSIBLE_EXPOSURE: [simulated timestamp]
CONTAINMENT_ACTION: [simulated, not actually revoked]
ROTATION_ACTION: [simulated, not actually created]
VALIDATION: [what was and was not verified]
COPIES_TO_REVIEW: [list]
LESSONS_LEARNED: [actions with owner]
NO_REAL_SECRET_USED: YES
```

**Never write "real token revoked" if the lab was only simulated.** Every conclusion must reference real observations or be explicitly marked simulated.

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| **Secret classification** | Identifies tokens/keys/passwords/webhook secrets and risk tiers. |
| **Storage outside Git** | Chooses secured variables, secret managers, OIDC, and OS keychains appropriately. |
| **`.gitignore`** | Understands tracked files do not vanish and history is not erased. |
| **Pipelines** | YAML contains variable references only, never hardcoded/printed plaintext. |
| **CI security** | Understands log-masking limits, pipeline edit risks, fork/runner trust. |
| **Response** | Prioritizes revoke/rotate, scoping/auditing, and consumer recovery. |
| **Git cleanup** | Explains history rewrite risks and copies outside Git. |
| **Verification** | Confirms old key invalid and new key valid via appropriate evidence. |
| **Honesty** | Uses placeholders only and marks all simulated steps clearly. |

## 20. Secret Governance and Incident Response Checklists

### 20.1. Before Creating or Issuing a Credential

- [ ] Is there an owner/team and specific purpose?
- [ ] Were real secrets distinguished from public configuration?
- [ ] Is the credential dedicated per application/service/environment rather than shared indefinitely?
- [ ] Are scopes/IAM roles restricted strictly to approved tasks?
- [ ] Is there a TTL, expiry, rotation schedule, or revocation condition?
- [ ] Can a long-lived key be replaced by **OIDC/workload identity**?
- [ ] Is storage in an appropriate secret manager, secured deployment/repository variable, or OS keychain?
- [ ] Avoided creating a workspace-wide admin credential merely for convenience?
- [ ] Does the inventory track **metadata** and owner without storing plaintext?
- [ ] Are usage audit logs available with restricted viewer permissions?

### 20.2. Before Committing/Pushing

- [ ] Are `.env` and private keys absent from `git status`/staging?
- [ ] Are `.gitignore` rules sound; checked **already-tracked** files if uncertain?
- [ ] No API tokens/passwords in `bitbucket-pipelines.yml`, Dockerfiles, tests, fixtures, or docs?
- [ ] No secrets in commit messages, branch names, or PR descriptions?
- [ ] No credential-bearing URLs or `echo "$TOKEN"`/`env`/`set -x` commands?
- [ ] Have `git diff --cached --name-only` and diffs been safely reviewed?
- [ ] Did an organization-approved scanner run over the right scope without exporting source/secrets externally?
- [ ] No overly broad scanner exceptions/allowlists or unreviewed scan-skip code?
- [ ] If a secret was ever committed/pushed, was an incident opened and the credential revoked per risk?

### 20.3. Before Allowing CI to Use Secrets

- [ ] Does the pipeline step run on a valid source SHA/branch/trust context?
- [ ] Is the secret scoped properly (**workspace/repository/deployment**), not repo-wide if staging/prod only?
- [ ] Are branch restrictions, required code reviews, and merge checks active for CI edits?
- [ ] Are permissions to edit YAML/scripts tightly controlled?
- [ ] Have runners, containers, images, pipes, and SDKs been vetted without untrusted dependencies?
- [ ] No secrets placed in output variables, artifacts, caches, or image layers?
- [ ] Do logs avoid printing headers, tokens, private keys, session IDs, or full environments?
- [ ] Does OIDC trust policy restrict issuer/audience/claims with least-privilege IAM if used?
- [ ] Are deployment permissions and manual gates enabled/checked per workspace capabilities?
- [ ] Is there an active revoke/rotation path and on-call owner for incidents?

### 20.4. Immediately Upon Suspected Secret Exposure

- [ ] Never quote/paste actual secrets in tickets or chats.
- [ ] Have an incident ID and proper Security/owner escalation channel?
- [ ] Recorded credential type, repo, SHA, file, timestamp, and severity?
- [ ] Identified issuer, scopes, consumers, and impact scope?
- [ ] Executed **revoke/disable or containment** at the provider per risk?
- [ ] If using Rotate with a grace period, verified **whether the old key remains alive**?
- [ ] Planned secret replacement and verification of legitimate consumers?
- [ ] Protected logs/artifacts/PRs/comments holding secrets from further spread?
- [ ] Investigated anomalous usage from first exposure to revocation?
- [ ] Documented evidence limits and unverified gaps explicitly?
- [ ] Avoided starting with force-pushes/commit deletion instead of revocation?

### 20.5. After Containment

- [ ] Provider confirms **old credential invalid**, with safe negative-check evidence?
- [ ] Narrowly scoped new credential issued securely and consumers healthy?
- [ ] Checked for active sessions, child tokens, and downstream permissions?
- [ ] Inspected Git refs, PR diffs/comments, forks/clones, and CI logs/artifacts/caches?
- [ ] History rewrite (if needed) had owner sign-off, backup, review, freeze, team notice, and server ref verification?
- [ ] Fixed code/scripts to eliminate the leak path?
- [ ] Evaluated any unauthorized data access/modification and notified per policy?
- [ ] Completed postmortem with action items, owners, and follow-up review date?
- [ ] Incident status NOT marked DONE while old keys remain valid or data impact stays unassessed?

## 21. Self-Check Questions

**1. What is a secret?**  
Data usable to authenticate, sign, decrypt, or grant privileged access—such as API tokens, SSH private keys, database passwords, and webhook signing secrets.

**2. Is a public service URL necessarily a secret?**  
No. It depends on policy and URL contents; URLs embedding tokens/queries or sensitive internal endpoints require protection.

**3. Why can a private repository still leak secrets?**  
Because users with clone/fork access, CI systems, runners, logs, artifacts, backups, and compromised endpoints can retain copies.

**4. Does `.gitignore` delete files committed previously?**  
No. It primarily ignores untracked files; it does not remove old files from Git history.

**5. Should `.env` holding real passwords be placed in a private repository?**  
No. Use a harmless `.env.example` template; store real secrets in a keychain, secret manager, or appropriate variables.

**6. What does a Bitbucket secured repository variable protect?**  
It reduces plaintext exposure in settings UI/logs via supported masking, yet **runtime scripts still receive the value** and can abuse it if CI edit rights are uncontrolled.

**7. When use a secured deployment variable instead of a repository variable?**  
When a credential is needed only in a specific environment like staging/production and should be restricted to matching deployment steps/permissions.

**8. What are the pros and cons of workspace-wide variables?**  
They enable reuse across repos, yet expand the blast radius to many repos/jobs; use only when truly needed with tight scope controls.

**9. Why shouldn't tokens be entered in custom Run pipeline inputs?**  
Because runtime inputs are operational parameters, not controlled/masked secret stores like secured variables.

**10. Why shouldn't you print a secret to test log masking?**  
Because masking does not guarantee every transformation or log path is masked, creating another leaked copy. Use dummy values or metadata checks.

**11. Is `BITBUCKET_PIPELINES_VARIABLES_PATH` appropriate for passing secrets between steps?**  
No. Output/shared variables are for non-sensitive metadata; steps needing secrets should fetch them independently from secured variables or a secret manager.

**12. How does OIDC replace long-lived cloud keys?**  
Bitbucket issues an ID token to an enabled step; the resource provider validates issuer/audience/claims and issues short-lived session credentials bound to a restricted IAM role.

**13. Why is `oidc: true` alone insufficient to protect production?**  
The cloud trust policy may be overly broad; you still need repo/branch/environment restrictions, least-privilege IAM, code review, and runner trust.

**14. Should a vault root token be placed in a workspace variable to fetch all secrets?**  
No. That creates a master secret with a massive blast radius; use narrow identities, short-lived tokens, or OIDC.

**15. Does a passing scanner guarantee zero secrets remain?**  
No. Scanners may miss secret types, skip history/logs/artifacts, or suffer false negatives.

**16. Can we assume every Bitbucket Cloud repo has secret scanning enabled by default?**  
No. Verify actual Cloud features, integrations, and plans; built-in **Data Center** secret scanning docs do not automatically apply to Cloud.

**17. If a real credential appears in a PR, is the first step deleting the commit or revoking the credential?**  
Prioritize alerting owner/Security, **containment, and revoking/rotating the credential** per risk; Git history cleanup is a separate follow-up.

**18. Why doesn't deleting the file in a new commit invalidate the old token?**  
Because tokens are validated by the issuer/provider; Git history still holds the copy and the provider honors it until revoked or expired.

**19. How do revoke and rotate differ?**  
Revoke disables the old key's access; rotate generates/switches to a new key. Some providers allow the old key to keep working during a grace window.

**20. How long can a rotated Bitbucket repository access token keep the old token active?**  
Per current repository token rotation docs, a token with more than 30 minutes remaining has its remaining lifetime shortened to **30 minutes**. For immediate invalidation, use **Revoke**/containment rather than Rotate alone.

**21. Does deleting a secured variable in Bitbucket invalidate an external AWS token?**  
No. You must disable/revoke the token at AWS/the original issuer; deleting the variable only removes the reference inside Bitbucket.

**22. Does a Git history rewrite remove all copies of a secret?**  
No. Forks, clones, PR refs, backups, caches, or server objects may retain data. Revoke and coordinate controlled cleanup.

**23. Why isn't `git push --force --all` a default remediation step?**  
Because it alters remote SHAs/refs, breaking PRs, tags, CI, clones, and teammates' work; it requires an owner, backups, freeze window, and plan.

**24. What do you do if a token leaks in a build log?**  
Revoke/rotate, restrict logs, identify downstream systems that ingested logs, fix the leaking script, and investigate usage since first possible exposure.

**25. Why inspect the T0–T2 window during an incident?**  
T0 is first possible exposure and T2 is when the old key became invalid; an attacker could have used the credential throughout that window.

**26. Does "no strange requests seen" prove no abuse occurred?**  
Not if audit coverage is incomplete, retention expired, or events were unlogged; explicitly document evidence limits.

**27. When can an incident be declared contained?**  
When the old key is invalidated/handled per policy, consumers run safely on new keys, related sessions/paths have been assessed, and evidence/owner sign-off exist.

**28. Why keep fork PR code away from production runners and secrets?**  
Because untrusted code can run on hosts holding network routes and privileged credentials, risking exfiltration or unauthorized mutations.

**29. If a webhook signing secret leaks, is updating it inside Bitbucket enough?**  
No. Update both sender and receiver, check signature/replay/idempotency logic, and audit already-processed events.

**30. Must Git history always be rewritten before closing an incident?**  
Depends on policy, risk, and feasibility; **revocation, impact review, and verification** are non-negotiable. If full copy cleanup isn't possible, document residual limits clearly.

**31. If the secret manager updated the token yet the pipeline still gets 401, what should you do?**  
Check exact issuer/secret path/scopes, consumer reload, OIDC trust, and provider audit—**never** copy the new token into Git or re-enable the leaked token.

**32. Why keep a secret inventory without storing secret values?**  
An inventory tracks owners, purpose, permissions, consumers, expiry, and revocation steps; storing plaintext creates another high-risk secret vault.

## References

1. [Variables and secrets — Bitbucket Cloud / Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Built-in, workspace/repository/deployment variables, Secured, precedence, and limits.
2. [Recommended practices for managing secret data in Bitbucket Pipelines — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/) — Secured variables, SSH private keys, risks of Write access, and third-party secret providers.
3. [Integrate Pipelines with resource servers using OIDC — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) — Bitbucket OIDC issuer/audience configuration, role federation, and `BITBUCKET_STEP_OIDC_TOKEN`.
4. [Step options — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `oidc: true`, `deployment`, manual trigger, artifacts, and runtime options.
5. [Set up and monitor deployments — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Deployment variables and plan-dependent restrictions/permissions.
6. [Variable sharing — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/) — Output variables, precedence, and limits; never use to pass secrets.
7. [YAML templating — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/) — Parse-time substituted variables; secured/deployment variables are unsuitable for this mechanism.
8. [Repository access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/) — Scopes and managing repository machine tokens.
9. [Revoke a repository access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/) — Admin steps to invalidate a leaked token.
10. [Rotate a repository access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/) — Rotation semantics and grace period for old tokens.
11. [Revoke a project access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/) — Revoking project-scoped tokens.
12. [Revoke a workspace access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/) — Revoking workspace-scoped tokens.
13. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks and branch/PR protection steps.
14. [Secret scanning — Bitbucket Data Center (not Cloud)](https://confluence.atlassian.com/bitbucketserver104/secret-scanning-1822591927.html) — Comparing features and product scope; **do not extrapolate Data Center to Cloud**.
15. [Git documentation — gitignore](https://git-scm.com/docs/gitignore) — Untracked file ignore mechanics and limitations.
16. [Git documentation — git-rm](https://git-scm.com/docs/git-rm) — `git rm --cached` and index impact versus working tree.
17. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Inventory, least privilege, secret lifecycle, rotation, and auditing.
18. [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html) — Supply-chain controls, runtime/runner isolation, and pipeline permissions.

## Summary

**Secrets do not belong in a Git repository.** On Bitbucket Cloud, store secrets in a **secret manager, properly scoped secured variables**, or use **short-lived OIDC/workload identities** where feasible; source code, `.env.example`, and `bitbucket-pipelines.yml` should hold only **variable names and placeholders**. Combine `.gitignore`, Cloud-appropriate secret scanning, pull request reviews, merge checks, runner isolation, deployment permissions, and least privilege to prevent untrusted code from accessing secrets. **Secured variables mask values on certain surfaces but do not stop runtime abuse.** When a credential leaks, prioritize **incident reporting, containment, revoking/rotating at the issuer, reissuance, and verifying old-key invalidation**, alongside investigating API audits and copies across Git, PRs, logs, artifacts, forks, and backups. Deleting files, making repos private, or rewriting history merely **reduces remaining copies** without invalidating old tokens. A process backed by clear ownership, timestamps, evidence, verification, and postmortems enables DevOps teams collaborating on Bitbucket to **protect secrets, recover access safely, and contain incident damage**.
