# Protecting Secret Variables and Assessing Log Exposure Risks

## 1. Lesson Objectives

In **Bitbucket Cloud Pipelines**, a team may use CI to test pull requests (PRs), fetch private dependencies, run security scans, build artifacts, and deploy to staging/production environments. These jobs often require **tokens, service passwords, SSH keys, cloud credentials, certificates, or customer data**. Marking a variable **Secured** in Bitbucket restricts viewing its value in the UI and masks matching strings in build logs, yet **does not make every behavior of a script holding that variable safe**.

For example, suppose a pipeline receives a deployment token, and a pull request modifies the script to invoke an untrusted program. That program can read environment variables inside the process. Even if Bitbucket masks the value when printed in certain formats, the program can still use the token to access services or exfiltrate data elsewhere. **Masking is not an application-level authorization boundary inside the step.**

This lesson belongs to the **Advanced Pipelines** chapter of module `COLLABORATION_BITBUCKET`—learning team collaboration in Git workspaces/repositories, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release security.

After this lesson, you will be able to:

1. Identify secrets, sensitive data, and non-sensitive values that do not require masking across CI/CD workflows.
2. Configure **workspace, repository, deployment, and pipeline variables** and choose the appropriate scope.
3. Explain the limitations of **Secured variables** and **log masking**.
4. Assess leakage risks through **stdout/stderr, shell tracing, debug tools, artifacts, caches, test reports, Docker images, webhooks, and runners**.
5. Design a privilege boundary separating **PR verification** from **deployment**, especially for untrusted source branches.
6. Use **OIDC** to reduce long-lived secrets when integrating with cloud/Vault, with trust policies scoped to the exact repository and environment.
7. Manage SSH keys, bot/API tokens, and credentials separately using **least privilege**, rotation, and auditing.
8. Respond to suspected secret exposure in priority order: isolate, revoke, rotate, assess blast radius, and remediate.
9. Practice **using only dummy markers, never real credentials** to audit log risks and prove CI still works without printing secrets.

> **Scope:** Bitbucket **Cloud** at https://bitbucket.org; does not apply by default to Bitbucket Data Center. All repositories, variables, and endpoints in this lesson are illustrative examples; never test "secret leakage" with real tokens. UI menu names, deployment restriction capabilities, and OIDC modes depend on your workspace's current plan and settings.

## 2. Threat Model: Where Do Secrets Travel?

### 2.1. Secrets Are More Than Passwords

| Data category | Hypothetical example | Handling level |
| --- | --- | --- |
| **Privilege-granting credentials** | API tokens, PAT/app tokens, passwords, OAuth refresh tokens. | Secret; restrict permissions, lifetime, actors, and scope. |
| **Cryptographic keys** | Private SSH keys, private signing keys, TLS private keys. | Secret; require strong protection and rotation strategy. |
| **Long-lived cloud credentials** | Service account access keys. | Secret; prefer replacing with short-lived identities/OIDC where supported. |
| **OIDC ID tokens / temporary credentials** | Job-scoped token or STS credential. | Still sensitive credentials for the duration of their validity window. |
| **Non-secret configuration** | Public API base URL, project key, environment name. | Not inherently secret, though metadata sensitivity should still be reviewed. |
| **Sensitive business data** | Real orders, customer emails, responses containing PII. | Must be protected even though they are not credentials. |
| **Restricted operational details** | Internal hostnames, architecture diagrams, detailed exception traces. | May require audience restriction; avoid broad distribution. |
| **Dummy lab marker** | `LAB_ONLY_NOT_A_REAL_SECRET`. | Grants no privileges; used to safely exercise pipeline flows. |

**Classify by impact:** If a stranger obtained this data, what could they do? Could they read private repos, alter artifacts, deploy to production, access cloud resources, impersonate a bot, or identify users? Never assume a string is harmless merely because its variable name omits `TOKEN` or `PASSWORD`.

### 2.2. Secret Flow Diagram

~~~mermaid
flowchart TD
    Store["Bitbucket secured variable / secret manager / OIDC"] --> Step["Pipeline step running code"]
    Step --> Process["App, tools, subprocesses"]
    Step --> Stdout["stdout/stderr and build logs"]
    Step --> Files["Temp files, test reports, Docker layers"]
    Files --> Artifact["Artifacts / cache / image registry"]
    Process --> Network["APIs, webhooks, external services"]
    Step --> Runner["Runner host and runtime"]
    Stdout --> Viewer["Users permitted to read Pipelines logs"]
    Artifact --> Viewer
    Network --> External["Network destinations and receiving systems"]
~~~

**Masking** targets **selected values displayed in logs**—it does not directly block `Process → Network` or `Files → Artifact`. Therefore, protecting secrets requires **all of the following together**: controlling credential issuance, isolating execution environments, governing egress paths, and monitoring.

### 2.3. Four Questions to Ask When Reviewing a Pipeline

1. **Who can modify code executed in the step?** Users with branch write access? PR reviewers? Fork contributors? Package maintainers?
2. **Which secrets can the step receive?** Workspace, repository, or deployment variables, SSH keys, OIDC tokens, or runner host credentials?
3. **Where can secrets exit?** Console output, files, artifacts, caches, container images, DNS/HTTP requests, test reports, or webhooks?
4. **If exposed, what is the blast radius?** Just a lab environment? The entire workspace? Production? Multiple repositories sharing one credential?

Do not answer by guessing. Verify against **Bitbucket settings, repository permissions, YAML, target service permissions, CI logs, and operational procedures**.

## 3. Choosing Variable Scopes in Bitbucket Cloud Pipelines

### 3.1. Variable Levels and Precedence

Per Atlassian documentation, user-defined variables follow this **override order**:

~~~text
Pipeline variable > Deployment variable > Repository variable > Workspace variable
~~~

| Variable level | Typical configuration location | When to use | Risk if scoped too broadly |
| --- | --- | --- | --- |
| **Workspace** | `Workspace settings → Pipelines → Workspace variables`. | Shared values needed across multiple repos of equal trust. | One credential can be misused from many repos or steps. |
| **Repository** | `Repository settings → Pipelines → Repository variables`. | App- or repo-specific credentials, e.g., read-only package registry. | Any step in the repo can access it; contributors able to edit pipelines must be evaluated. |
| **Deployment** | `Repository settings → Pipelines → Deployments`, select environment. | Tokens/endpoints used only in `staging` or `production` steps. | Without deployment restrictions, anyone able to run the step can reach the credential. |
| **Pipeline/custom** | Variables passed when starting a custom/manual run. | Non-secret parameters like release candidate or approved region. | Can **override** other variables with the same name; never treat as a production secret store. |

**Design principle:** Production deployment secrets belong in the **production environment** or a secret manager, not at workspace or repository scope if only one deploy step needs them. Narrow the **set of steps authorized to access a secret**, not just the number of humans who can view it.

### 3.2. Precedence Can Also Cause Mistakes

Suppose `DEPLOY_ENDPOINT` is defined at both workspace and deployment scope. A step with `deployment: staging` picks up the staging value instead of workspace. If a custom pipeline variable shares that name, it takes **higher precedence**. Therefore:

- Choose clear semantic names; avoid vague names like `TOKEN`.
- Inspect **all variable tiers** before troubleshooting an "unexpectedly changed" value.
- Do not let manual pipeline triggers accept arbitrary parameter names that could override secrets or critical policies.
- Never use `PATH` to store config values: Atlassian warns overriding `PATH` can break command execution.

Naming rules: ASCII letters, digits, underscores; case-sensitive; cannot start with a digit. Never commit secrets into `bitbucket-pipelines.yml` as a "quick fix" for precedence bugs.

### 3.3. Enabling `Secured` on the Right Variables

For an example **repository variable** configured by an authorized administrator:

1. Open the repository in the right workspace.
2. Go to **Repository settings → Pipelines → Repository variables**.
3. Click **Add variable**.
4. Enter the variable name (e.g., `PACKAGE_READ_TOKEN`) and value from an authorized credential issuer.
5. Check **Secured** before saving.
6. Save and confirm the UI shows the padlock/secured indicator.
7. Verify the pipeline needing the variable operates under **the right permission scope**; never print the value to "confirm it's right."

**Permission warning:** Per Atlassian, secured variables are hidden in the UI and logs, yet **users with repository write access can write or run pipeline code that uses values provided to a step**. Never grant write access on the assumption that "they can't read the secret in Settings."

Once saved, a secured variable usually **cannot be viewed or edited in place**—you must **replace or delete and recreate** it via UI controls. When a token is suspected compromised, changing the value in Bitbucket **is insufficient**: you must revoke/rotate the token at **the issuing service**.

### 3.4. YAML Templating Is Not for Secured Secrets

Bitbucket can template certain **non-secured variables** into YAML configuration before execution. However, Atlassian documentation explicitly states **secured variables are not supported for YAML templating**. Consume secrets inside authorized runtime steps rather than trying to interpolate a secured variable into an image name, path, or URL at parse time.

Avoid placing secrets in:

- Step names, pipeline names, artifact names, or branch/tag names.
- YAML config keys committed to Git.
- Non-secret custom pipeline parameters or PR descriptions.
- Output variables used to pass data between steps.

Source: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 4. Secured Variables and Masking: What They Actually Do

### 4.1. What Does Bitbucket Mask?

Atlassian documents that the `Secured` option:

- Hides sensitive values in admin screens and **replaces strings matching the value** when displaying logs.
- Includes matching logic for **certain URL-encoded variants** of the value.
- Prevents casual viewers from reading stored values back from the settings page.

This is **a layer reducing accidental exposure** through output, not a comprehensive data loss prevention boundary. Do not test masking by deliberately printing a real token: doing so pushes sensitive data into stdout/stderr streams and risks leaking it elsewhere.

### 4.2. What Masking Does Not Guarantee

| Scenario | Is masking enough? | Why |
| --- | --- | --- |
| Using a token as a step environment variable | **No**. | Running processes can still use the token to call services. |
| Script writes token to a file and uploads it as an artifact | **No**. | Artifacts/files bypass log masking. |
| Debug tool prints transformed or truncated value | **Not guaranteed**. | Masking relies on string matching and cannot catch every encoding or slice. |
| Sending credential in a request to an untrusted host | **No**. | That is network egress, not UI log rendering. |
| Passing token in Docker build args/layers | **No**. | Secrets can remain in image layers, history, or caches. |
| Generating test reports containing customer response payloads | **No**. | PII does not match secured variables. |
| Sharing a secret in `output-variables` | **No**. | Data is exported via cross-step variable sharing. |
| Viewing logs of a normal command that prints the literal secret | **May mask matching text**. | Still avoid printing tokens and audit other log destinations. |

**Do not equate "not visible in the Pipelines UI" with "never existed in logs, files, or hosts."** Task output can flow through multiple layers—processes, shells, agents, artifacts, and external collectors—before reaching Bitbucket's UI.

### 4.3. Risky Patterns to Catch During Code Review

The items below are **anti-patterns to eliminate**, **not instructions to run with real secrets**:

~~~text
Avoid:
- Commands that dump all environment variables to logs.
- Enabling shell tracing/debugging in steps that hold credentials.
- Saving full stdout/stderr of cloud tools into public artifacts.
- Uploading raw .env config files containing credentials.
- Archiving home directories or secret directories into artifacts/caches.
- Putting tokens in URL query strings, filenames, CLI args, or issue/PR comments.
- Sharing one admin token across every repository in a workspace.
~~~

Risks can also come from **libraries or test frameworks** that automatically log headers, URLs, request bodies, env snapshots, or exception objects. Do not only grep YAML for `echo`.

## 5. Assessing Log Exposure Risks

### 5.1. Classifying Log Sources

| Source | Typical examples | What could leak? | Control |
| --- | --- | --- | --- |
| **Pipelines step logs** | Output from `npm test`, `pytest`, `gradle`. | Env vars, HTTP headers, fixtures with PII. | Lower verbosity, redact data, never print secrets. |
| **Shell debugging** | Tracing, command printing, variable expansion. | Command arguments and secrets used by commands. | Disable tracing in credentialed steps; debug without secrets. |
| **HTTP client logs** | Verbose request/response logs, retry dumps. | Authorization headers, cookies, URLs, sensitive payloads. | Disable verbose mode; redact in app and logs. |
| **Test failure reports** | Assertion diffs, stack traces, fixtures. | User data, tokens inside sample payloads. | Use synthetic data and sanitize/truncate output. |
| **Docker/build logs** | Build output, dependency installation. | Registry credentials, env vars, secrets via build args. | Use trusted images, proper secret mounts, inspect layers/history. |
| **Runner/host logs** | Agent diagnostics, container events. | Metadata, env/commands, or secret file paths. | Restrict host access, logging scope, and retention. |
| **Webhook/Slack/Jira logs** | Build alerts or automated failure notices. | Repositories, branches, artifact URLs, and payloads. | Send minimal metadata; never forward raw logs. |
| **External observability** | Log aggregators, error trackers. | Log copies stored outside Bitbucket. | Enforce access control, TTL, egress limits, and data policy. |

### 5.2. Checking Variable **Presence** Without Printing Values

In standard Linux shells, check whether a variable **is populated** without revealing its value:

~~~bash
# Run only in an authorized step, with shell tracing disabled.
if [ -n "$PACKAGE_READ_TOKEN" ]; then
  echo "Package credential is configured"
else
  echo "Package credential is missing"
  exit 1
fi
~~~

This is strictly a **presence check**; it does not prove the credential has the right scope, is unrevoked, or can reach the registry. **Never test by printing the token.** To verify actual permissions, call a safe read-only endpoint, check status/output carefully, and never dump sensitive response bodies.

### 5.3. Separating Secretless Debug Steps from Credentialed Steps

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate PR without deployment credentials
          script:
            - test -s README.md
            - echo "PR checks: no deployment needed"

  branches:
    main:
      - step:
          name: Check staging configuration only
          deployment: staging
          script:
            - test -n "$STAGING_ENDPOINT"
            - echo "Staging configuration is present"
~~~

**Meaning:** The PR step does not request `staging` deployment variables; only the step bound with `deployment: staging` receives variables configured for that environment. This example checks presence only—**it performs no deployment and does not test live authentication**.

**Important caveat:** If repository or workspace scope still holds broad credentials, PR steps **can still access those variables**. Achieving true isolation requires **moving sensitive secrets out of repository/workspace scope**, restricting branches/actors, reviewing scripts, and issuing per-step credentials appropriately. Adding `deployment: staging` alone without relocating legacy secrets leaves the trust boundary open.

### 5.4. Do Not Assume All Logs Pass Through Bitbucket's Masking Filter

Atlassian warns in support troubleshooting docs: **secured variable values may be masked in UI logs, yet redirecting output to a file preserves the plaintext value inside the file**. If that file is exported as an artifact, downloaded, or shipped to a log aggregator, authorized readers can view it in plaintext.

Therefore, data leak controls must trace **the entire path**: process → file → artifact/cache/registry → recipients—not just the Pipelines log viewer.

Source: [Atlassian — Generate support logs in Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/generate-support-logs/).

## 6. Artifacts, Caches, Shared Variables, and Docker Images

### 6.1. What Do Artifacts Retain?

Bitbucket Pipelines allows steps to declare **artifacts**—files inside the clone directory saved for downstream steps or authorized downloads. Per Atlassian docs, artifacts are downloaded automatically by subsequent steps by default and are typically retained for **14 days** under platform policy. Automatic expiration **does not** make an exposed secret harmless during those 14 days.

~~~yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Safe lab report
        script:
          - mkdir -p safe-results
          - echo "tests=passed; no credentials" > safe-results/summary.txt
        artifacts:
          - "safe-results/*.txt"
    - step:
        name: Read non-sensitive result
        script:
          - cat safe-results/summary.txt
~~~

Only store **secret-free** outputs such as test summaries, sanitized coverage, or vetted SBOMs. If a log file could contain tokens or PII, **never add it to `artifacts`** just for quick debugging. For steps that do not need upstream artifacts, configure artifact downloads appropriately to minimize unnecessary copies.

### 6.2. Caches Are for Speed, Not Secret Storage

Caches retain reproducible files and dependencies to speed up builds across runs. **Never** store `.env` files, private keys, cloud credential files, authenticated package configs, or cached credential helpers in caches. Dependency caches must also be trusted: tampered cache entries pose supply-chain risks even without containing secrets.

If a token enters a cache, rotating the token at the target service is priority one; also evaluate **where cached copies persist** and clear/purge them per policy.

### 6.3. Shared Pipeline Variables Are Not for Secrets

Bitbucket supports sharing output variables across steps via `BITBUCKET_PIPELINES_VARIABLES_PATH`. Atlassian mandates **using only non-sensitive values** here: output variables can appear in or traverse pipeline data structures. Never pass JWTs, private keys, or deployment tokens to later steps via output variables.

Sensible examples:

~~~text
Shared output: VERSION=1.8.2, BUILD_VARIANT=staging
Do not share as output: API_TOKEN, PRIVATE_KEY, OIDC_ID_TOKEN
~~~

### 6.4. Docker Layers and Build Arguments

Never pass secrets through **Docker build arguments (`ARG`)** consumed by layer-creating instructions; contents can persist in build logs, caches, or image metadata/history depending on how the image is built. With organization-approved tooling, prefer **BuildKit secret mounts or an appropriate secret provider** and verify no secrets remain in the final image.

Specifically avoid:

- Including `.env` files containing tokens in the build context.
- Running `COPY . .` when `.dockerignore` fails to exclude secret files.
- Writing credentials into package manager configs baked into the final image.
- Uploading `docker save` archives or full build contexts as artifacts without auditing.
- Assuming deleting a file in a later layer removes it from prior layers.

Source: [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/).

## 7. Trust Boundaries for PRs, Branches, and Write-Access Users

### 7.1. "Private Repository" Does Not Mean "Every Step Is Trusted"

Even inside a private repo, anyone able to push to a branch or edit `bitbucket-pipelines.yml` can introduce new commands into the pipeline. If a step receives high-privilege credentials, code authors gain the ability to influence how those credentials are used. **What matters is not just whether the repo is private, but who can modify code executing alongside secrets.**

| Context | Risk | Required control |
| --- | --- | --- |
| **PR from internal branch** | Users with write access can alter scripts or dependencies. | Review before granting broad permissions; keep production secrets out of PR tests. |
| **PR from fork** | Code originates from a lower-trust boundary. | Never run on runners/steps with production secrets; verify fork trigger rules. |
| **`main` branch post-merge** | Reviewed changes, yet still exposed to supply-chain risks. | Branch restrictions, approvals, CI, deploy gates, scoped cloud permissions. |
| **Staging deployment** | Can mutate test environments and affect synthetic/lab data. | Dedicated staging credentials, environment scoping, and clear owners. |
| **Production deployment** | Can deploy or access user data. | Least privilege, deployment permissions, manual approvals if needed, OIDC trust. |
| **Scheduled/custom pipeline** | Triggering user may select branch/variables or re-run old code. | Restrict actors, inputs, revisions, expiration, and auditing. |

### 7.2. Branch Restrictions and Merge Checks Are Separate Layers

**Branch restrictions** govern who can push/merge into protected branches; **merge checks** evaluate builds, approvals, tasks, and rules before merging. Even with both enabled, **secrets can leak before a PR is ever merged** if a branch or PR pipeline already ran with high-privilege credentials.

Therefore:

1. Never use production credentials in generic `default` or `pull-requests: '**'` pipelines.
2. Separate **secretless** test/lint/scan steps from deployment steps.
3. Restrict **branches and actors** permitted to deploy to sensitive environments.
4. Audit third-party pipes, Docker images, dependencies, and scripts that run with secret access.
5. Merge only when code reviews, builds, and policies pass; avoid direct push bypasses.

### 7.3. Deployment Permissions Depend on Plan and Configuration

Atlassian provides **deployment permissions** to restrict who and which branches can deploy. **Custom deployment permissions** (granular per user/group) are a **Premium** feature per current documentation. If your workspace lacks this capability, **do not assume** an equivalent gate is enforced; build boundaries at the target service and human approval workflow.

Even when a step declares `deployment: production`, **do not assume scripts cannot access other secrets stored at repository or workspace scope**. Audit all variable scopes and cloud roles.

Sources: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) and [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/).

## 8. OIDC: Eliminating Long-Lived Credentials, Still Requiring Trust Policies

### 8.1. How Does OIDC Work?

Bitbucket Pipelines supports **OpenID Connect (OIDC)** so a pipeline step receives an **ID token** asserting workload identity. The target service (such as AWS, GCP, or Vault) verifies the token and issues **short-lived credentials** per its policy, avoiding storing long-lived access keys in Bitbucket.

~~~mermaid
flowchart LR
    Step["Bitbucket Pipeline step: oidc true"] --> Id["Bitbucket OIDC ID token"]
    Id --> Trust["Target service verifies issuer/audience/claims"]
    Trust --> Policy{"Repo, environment, role allowed?"}
    Policy -- "Yes" --> Temp["Short-lived credential / session"]
    Policy -- "No" --> Denied["Access denied"]
    Temp --> Api["Invoke authorized operations"]
~~~

**Note:** OIDC **does not guarantee** all code inside the step is benign. If a step is granted an overly broad role, malicious code can still abuse the **temporary credential** while it remains valid. OIDC reduces static secret storage/leakage risk, but does not replace permission separation and code review.

### 8.2. Illustrative OIDC Configuration Without Printing Tokens

~~~yaml
image: atlassian/default-image:5

pipelines:
  branches:
    main:
      - step:
          name: Verify OIDC availability for staging
          deployment: staging
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC identity token is available; value is not printed"
~~~

This example only verifies **the token variable exists in an OIDC-enabled step**; it calls no cloud APIs and performs no deployment. For real usage, the target service must be configured with the **OIDC issuer, audience, trust/role policy**, and scoped permissions. In Bitbucket, Identity Provider URL and Audience details can be retrieved under **Repository settings → Pipelines → OpenID Connect**.

### 8.3. Trust Policies Must Be Narrower Than "Any Token from Bitbucket"

When configuring the target service, evaluate at minimum:

- Valid **issuer and audience**.
- Exact **repository/workspace identity** authorized.
- **Deployment environment UUID** or relevant claim when separating staging from production.
- **Token/session lifetime** and role permission boundaries.
- **Who can run the step** or edit YAML on allowed branches.
- **Network/resource restrictions** and auditing on the target service.

A trust policy allowing **any repository in a workspace** or **any step without an environment constraint** to assume a production role is far too broad for most organizations. Always verify the exact policy in AWS/GCP/Vault and test negative rejection of an **unauthorized** workload in a lab environment.

### 8.4. Do Not Confuse "Short-Lived Token" with "Safe to Expose"

`BITBUCKET_STEP_OIDC_TOKEN` is still an active credential during its validity window. Never:

- Print the JWT into build logs for debugging.
- Paste the token into Jira, PR comments, or Slack.
- Save the token into artifacts or caches for later steps.
- Allow untrusted PR sources to assume a production role.

Sources: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) and [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 9. SSH Keys, API Tokens, and External Service Credentials

### 9.1. Use Dedicated Machine/App Keys, Never Personal Keys

Bitbucket Pipelines can use an **SSH key** to fetch private dependencies or connect to an authorized host. Atlassian supports configuration at **Repository settings → Pipelines → SSH keys**, with the public key authorized on the remote service.

**Crucial point:** Atlassian warns that when a repository has a Pipelines SSH key, users with **write permission** on the repo can potentially use that key from Pipelines code to access the remote host. Therefore:

- Never use a developer's **personal SSH private key** as a CI key.
- Create a dedicated pipeline identity and restrict the public key's permissions on the target host.
- Prefer a **read-only repository access key** if jobs only pull dependencies.
- Separate staging and production keys; never share one key across environments.
- Verify the target server's fingerprint/`known_hosts` from a trusted source; never disable host key checking just to make clone/SSH succeed.
- Revoke the public key on the target server/Bitbucket repo immediately if the pipeline key is suspected compromised.

For multiple keys, Atlassian documents storing base64-encoded private keys in **secured variables**. Remember that **base64 is an encoding, not encryption**—any process holding that variable can decode it. Unless strictly necessary, avoid putting key material in env vars, filenames, or artifacts.

Sources: [Atlassian — Set up Pipelines SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-pipelines-ssh-keys-on-linux/) and [Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/).

### 9.2. API Tokens and Service Accounts Require Dedicated Governance

For example, CI uses a token to comment on PRs or update build statuses. Track these properties:

| Property | Question to answer |
| --- | --- |
| **Owner** | Who issued it, and who maintains it if a bot/owner leaves? |
| **Issuer** | Atlassian API token, OAuth access token, or third-party token? |
| **Permissions** | Repo read only, build status write, or admin/merge/deploy? |
| **Scope** | Single repo, workspace, project, or entire organization? |
| **Expiration** | Is there an appropriate expiry and rotation schedule? |
| **Storage** | Secured deployment/repo variable or secret manager? |
| **Usage** | Which exact steps run it, and on what code trust level? |
| **Revocation** | Who can revoke it at **the target service** and verify access is gone? |
| **Audit** | Which system records actions, request IDs, or linked builds? |

Never treat **marking a variable Secured** as an excuse to give a bot workspace-wide admin rights. If a job only updates build status, issue an identity/scope limited to that exact task—never merge, repo admin, or production deploy rights.

### 9.3. Secrets in Package Managers and Third-Party Tools

Dependency installation steps may require private registries. Check:

- Do `.npmrc`, `.pypirc`, `pip.conf`, `settings.xml`, or Docker auth configs contain credentials?
- Can those files be captured by `git add`, caches, or artifact globs?
- Does the package manager enable verbose logging or print registry URLs containing credentials?
- Do dependency lifecycle scripts execute inside an environment holding sensitive tokens?
- Have external images and pipes been reviewed and pinned to approved versions/digests?

One way to minimize exposure is **separating dependency preparation steps** from **steps holding deployment credentials**, rather than exposing production tokens to the entire test process. If private dependencies genuinely require a token, grant a **read-only registry credential**, never a token that can publish or delete packages.

## 10. Design Principles for Safer Pipelines with Secrets

### 10.1. Responsibility Matrix by Step Type

| Step | Needs production secrets? | Appropriate credential | Recommended trigger |
| --- | --- | --- | --- |
| **Lint/format/typecheck** | No. | None or read-only dependencies. | PR. |
| **Unit/integration tests with fake data** | No. | Isolated mock/test credentials if needed. | PR. |
| **Security static analysis** | Usually no. | Narrowly scoped scanner token when required. | PR / protected branches. |
| **Build artifact** | Usually no. | Repo-scoped registry read/push or OIDC. | `main` / release branch. |
| **Deploy staging** | Never production secrets. | Short-lived staging role. | Authorized branch, staging step. |
| **Deploy production** | Minimum production privileges only. | OIDC production role or tightly scoped secret manager. | Approved merge/release. |
| **Incident/debug** | Not by default. | Approved temporary permissions. | Manual/restricted run. |

Never attach `deployment: production` to a PR pipeline just to pull environment variables. Instead, design so **PR tests need no production access**, and deployments run only on authorized branches and actors under target environment policies.

### 10.2. A Lab YAML Checking Variable Availability Without Exposing Values

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify code without deployment secrets
          script:
            - test -s README.md
            - echo "PR smoke check completed"

  branches:
    main:
      - step:
          name: Inspect staging configuration safely
          deployment: staging
          script:
            - test -n "$STAGING_ENDPOINT"
            - echo "Staging configuration detected"
      - step:
          name: Prepare release summary
          script:
            - echo "No deployment credential needed in this step"
~~~

**Prerequisites:** `README.md` exists and is non-empty; `STAGING_ENDPOINT` holds only a **non-sensitive lab endpoint/marker**; the `staging` environment is configured. This YAML performs a smoke check only—**no live deployment**, no token validation, and no artifact uploads. The final step does not automatically receive the previous step's **deployment variables**; however, if broad repo/workspace variables exist, those remain a separate risk to remediate.

### 10.3. Review Pipelines YAML Changes Like Security-Critical Code

On any PR editing `bitbucket-pipelines.yml`, reviewers should verify:

1. Which new branches or PRs will trigger the scripts?
2. Are there **new steps reading credentials** or referencing production deployments?
3. Where do images, pipes, commands, scripts, and dependencies originate?
4. Does `runs-on` expose sensitive runners or alter container isolation?
5. Are new `artifacts`, caches, shared outputs, verbose/debug logs, or webhooks introduced?
6. Are OIDC roles, SSH keys, secret names, or variable scopes altered?
7. Could changes make build status or merge checks turn green without running real checks?
8. Who must approve changes to deployment paths?
9. Is there a rollback plan for YAML changes and integration revocation?

Even a "few-line" YAML change can **expose a stored secret to untrusted code**. Always involve reviewers knowledgeable in CI security, especially for edits to `deployment`, `oidc`, `runs-on`, and permissions.

### 10.4. Do Not Confuse Bitbucket Merge Checks with Secret Exposure Prevention

Merge checks enforce conditions before **merging**; Bitbucket Pipelines may already have executed on **the source branch or PR** before the merge occurs. If malicious code on a source branch runs alongside a secret, damage can happen before a reviewer rejects the PR. Therefore, **block secret access for untrusted code at the runner/cloud-role layer**, rather than relying solely on "two approvals required to merge."

## 11. Workflow for Assessing Log Exposure Risk Without Exposing Secrets

### 11.1. Step 1 — Inventory Sensitive Data Sources

Never write **real values** into audit notes. Record only:

~~~text
Variable name: PACKAGE_READ_TOKEN
Scope: Repository / Deployment / Workspace / Custom
Secured: Yes / No / Unknown
Privilege: Read-only package registry
Trusted steps: ...
Secret owner / rotation policy: ...
Last rotation: (if permitted to share)
~~~

For production, record **"deployment credential present"** rather than copying the credential. When values must be verified, use the organization's approved secret manager rather than PR comments.

### 11.2. Step 2 — Trace Where Variables Can Travel

Read **only authorized files** in the real repo during an operational audit (using a learning model here), including:

- `bitbucket-pipelines.yml` and scripts invoked by steps.
- Images, pipes, and dependencies, plus their sources and integrity pinning.
- Build output directories, artifact/report patterns, and cache paths.
- External CI jobs, webhooks, log shippers, Slack bots, and issue-tracker integrations.
- Runner configurations/host permissions and cloud trust policies.

You do not need to dump the entire environment to analyze exposure. An administrator-provided list of **variable names + scopes + consuming steps** suffices for most audits.

### 11.3. Step 3 — Prioritize Risk Findings

| Pipeline indicator | Suggested priority | Remediation |
| --- | --- | --- |
| Production secret accessible in generic PR step | **Critical**. | Narrow scope/role; block untrusted source access. |
| Debug/verbose logging in credentialed step | **High**. | Disable verbose flags; minimize output and use fake data. |
| Overly broad artifact glob capturing secret files | **High**. | Narrow glob to approved files, sanitize, review access. |
| Admin API token used for read-only check | **High**. | Issue a lower-privilege service identity. |
| Cache captures authenticated config directories | **High**. | Exclude from cache; rotate credential if distributed. |
| Unreviewed third-party pipe or image | **High**. | Pin trusted source/version; audit permissions and trust boundary. |
| Shell tracing in credential-free build with fake data | **Lower**, still review. | Restrict to temporary debugging with an owner. |
| Printing only build ID, SHA, and step status | **Typically low**. | Avoid adding out-of-scope PII or sensitive repo metadata. |

**This priority scale is a reference guide**, not a replacement for your company's risk framework. Actual likelihood and impact depend on log access controls, token scope, and environment data sensitivity.

### 11.4. Step 4 — Negative Testing in a Lab

A safe test **never needs** to print real secrets to prove they are protected:

1. Create a lab repository containing **only synthetic data**.
2. Define a test variable with the harmless marker `LAB_ONLY_NOT_A_REAL_SECRET`; **never use a real credential**.
3. Use `test -n` or an equivalent check to verify presence.
4. Inspect build logs; accept only **"configured/missing"** messages, with no marker value printed by the script.
5. Check declared `artifacts` and `caches`; ensure no file contains real tokens.
6. Test a PR with a normal source branch alongside a separate staging step; verify **the PR step does not receive the deployment variable**.
7. If testing OIDC, verify token **presence** without printing the token or sensitive claims.

Never deliberately trigger a real incident by printing a production token into logs just to test masking. Such an experiment is completely unnecessary for learning objectives.

## 12. Incident Response Workflow for Suspected Credential Exposure

Suppose a reviewer spots a secret-like string in build logs, an artifact, or a PR comment—or a token is used at an unexpected time or location. **Do not wait for 100% certainty before mitigating risk when a credential carries major privileges.**

### 12.1. Priority Actions

1. **Activate incident response and preserve evidence safely.** Notify the owner and security on-call via approved internal channels. Never paste the token into tickets or Slack asking if it is real; record the build ID, location, timestamp, and suspected scope.
2. **Isolate the leaking path:** stop the leaking job or disable the affected integration/runner per authorization; pause sensitive deployments if necessary.
3. **Revoke and rotate at the source:** revoke/rotate the API token, cloud key, SSH key, or target permission. If an OIDC trust policy is overly broad, tighten the policy and block unauthorized roles; assess previously issued tokens against their expiry window.
4. **Update variables in Bitbucket / secret manager:** replace with a properly scoped new token rather than just renaming the variable. Ensure stopped or rerun jobs cannot reuse old credentials.
5. **Assess spread:** inspect Pipelines logs, artifacts, caches, image registries, runner hosts, third-party log collectors, notification bots, Jira/PR comments, and Git history.
6. **Verify impact:** audit API, cloud, and server logs for anomalous usage, unauthorized writes/deployments, or customer data access. Legal/regulatory notification procedures may also apply depending on policy.
7. **Fix root cause:** remediate YAML, secret scopes, logging/debug flags, images/pipes, runner ACLs, OIDC trust, artifact globs, and branch/PR policies; add regression checks.
8. **Traceable postmortem:** document detection time, revocation time, verification steps, owners, and action items. Mark "resolved" only once the issuing target service confirms the old token no longer works.

### 12.2. Deleting Logs Is Not Enough

Even if a build log is deleted or hidden, data may already have been downloaded, backed up, sent to Slack, cached, or shipped to external log systems. **Revoking the credential at the target service is the decisive action** for privilege-granting tokens. For customer data that cannot be "rotated," assess exposure scope and follow dedicated data-breach procedures.

### 12.3. Avoid Accidentally Expanding the Incident

| Wrong reaction | Why it is dangerous | Better alternative |
| --- | --- | --- |
| Copying the real token into an issue to ask teammates | Creates another copy of the secret. | Share non-sensitive metadata over secure channels. |
| Printing the token again to test masking | Creates additional copies. | Verify using a dummy marker in a lab. |
| Only deleting the build log while keeping the token active | Token may already have been copied. | Revoke/rotate at the issuing source. |
| Pushing a new secret into Git to "hotfix" the pipeline | Secret enters repo history and PRs. | Use secret stores / properly scoped secured variables. |
| Disabling all merge checks for a "quick deploy" | Opens the door to unreviewed changes. | Follow approved incident change process with temporary controls. |
| Issuing a new admin token to the old bot | May repeat the incident with equal or worse impact. | Apply least privilege; fix root cause and trust boundaries. |

## 13. Secret Protection Review Checklist

| Area | Pre-approval question | PASS when |
| --- | --- | --- |
| **Inventory** | Which variables are credentials or sensitive data? | A **name and owner** inventory exists without real values. |
| **Scope** | Are workspace/repo/deployment/custom scopes minimized? | Secrets are accessible only where strictly needed. |
| **Secured** | Are Bitbucket-stored credentials marked `Secured`? | Verified in UI alongside replacement/rotation workflow. |
| **Actors** | Who can edit branches/YAML or run custom pipelines? | Identities match the sensitivity of accessible secrets. |
| **PRs** | Does PR verification require production secrets? | No; tests run cleanly without production credentials. |
| **Deployment** | Are production steps restricted? | Branch, actor, and service role enforce applicable policies. |
| **OIDC** | Can long-lived secrets be replaced with OIDC? | Trust policy constrains repo/environment, TTL, and minimal role. |
| **SSH** | Is the key a dedicated CI identity with minimal rights? | No personal private keys; host fingerprint verified. |
| **Logs** | Are shell tracing, verbose HTTP, env dumps, or crash dumps active? | Disabled or redacted per policy; never tested with real secrets. |
| **Artifacts** | Could artifact globs capture secrets or PII? | Only approved sanitized outputs are exported. |
| **Caches** | Do caches include credential/config directories? | No secrets or sensitive data stored in caches. |
| **Containers** | Could images or layers embed credentials? | No build args or layers holding secrets. |
| **External** | Do webhooks, Slack, or CI vendors receive sensitive logs/payloads? | Minimal metadata only, with ACLs and retention limits. |
| **Runners** | Do runner hosts enforce proper trust boundaries? | Untrusted code never runs with production networks/secrets. |
| **Incident** | Are revocation/rotation owners and audit procedures ready? | Escalation contacts and revocation rights verified. |

**How to record results:** `PASS` with observed evidence; `FAIL` if an actual risk exists; `NOT RUN` when untested; `BLOCKED` if lacking permissions or security approval. Never mark `PASS` solely because the pipeline build status is green.

## 14. Lab Exercise: Auditing Secret and Log Flows Using Dummy Data

### 14.1. Scenario

The team uses a **private lab repository** `training-team/pipeline-secrets-lab`, branch `feature/LAB-401-security`, targeting a PR to `main` with a non-empty `README.md`. The organization uses Bitbucket Pipelines; learners have permission to **read** configuration and modify only **dummy** variables in the lab repo.

**You must not and do not need to use** production repository credentials, real cloud production accounts, real customer records, personal private keys, or real service accounts in this lab.

### 14.2. Part A — Map Permission Boundaries

1. Open **Repository settings → Pipelines → Repository variables** in the lab repo with an authorized account.
2. Record **variable names, scopes, secured status, and purpose**; never copy real values.
3. Inspect **Workspace variables** and **Deployments** if permitted; mark `NOT RUN` if lacking access.
4. Identify who can edit `bitbucket-pipelines.yml`, who can merge to `main`, and who administers staging deployments.
5. Diagram data flow: which step receives which variables, and which outputs go to logs, artifacts, caches, or webhooks.

### 14.3. Part B — Create a Dummy Marker

In the lab repo (if permitted), create a secured variable `LAB_MARKER` with a **harmless** value:

~~~text
LAB_ONLY_NOT_A_REAL_SECRET
~~~

This marker **grants no access** to any system. The goal is practicing **configuration workflow**, not testing redaction by intentionally leaking real credentials.

Record:

~~~text
Variable: LAB_MARKER
Scope: Repository (lab)
Secured: Yes
Owner: ...
Environment: lab only
Has real privilege: No
~~~

### 14.4. Part C — Run a Pipeline **Without Printing the Marker**

Sample YAML for the lab repo:

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Check lab variable without exposing its value
          script:
            - test -s README.md
            - test -n "$LAB_MARKER"
            - echo "Lab marker is configured; value is intentionally hidden"
~~~

1. Open a lab PR with the YAML above.
2. Run the pipeline and verify **no command prints the marker**.
3. Inspect logs; verify `test -n` passed and the hidden confirmation line appeared.
4. Verify `artifacts` and `caches` are **not** declared in this example; no file containing the marker is published from the step.
5. If `test -n` fails, check the variable name, scope, and permissions—**never** enable tracing or print `env` to debug.

### 14.5. Part D — Theoretically Redesign a Risky Pipeline

Given this **hypothetical** scenario (do not execute leaking code):

~~~text
Source: PR from a feature branch.
Test step runs with a repository-scoped production API token.
Test runner logs full HTTP requests to a debug file.
Entire reports/ directory is uploaded as an artifact.
Build status displays SUCCESSFUL.
~~~

Answer:

1. Is the token scoped too broadly?
2. Why is `Secured` insufficient if requests are written to a file/report?
3. Who can read the artifacts or logs?
4. Could the long-lived token be replaced by a deployment-scoped credential or OIDC?
5. How do you separate credential-free PR tests from deployment steps?
6. If the token leaked, what are the top-priority revocation, rotation, and audit steps?
7. Why does a `SUCCESSFUL` build status not prove secrets are protected?

### 14.6. Part E — Optional: Verify OIDC **Without Printing the Token**

If the lab repo has OIDC permissions and an eligible staging environment, use the snippet from section 8 to verify `BITBUCKET_STEP_OIDC_TOKEN` **is present**. Never configure an overly broad trust policy just for a lab, and never call production cloud APIs. If lacking permissions, record `NOT RUN` and explain how the trust policy should restrict repo and environment.

### 14.7. Lab Report Template

~~~text
Workspace / repository (lab): ...
PR ID / source -> destination: ...
Pipelines / security review owner: ...
Variable scope inventory (names only): ...
LAB_MARKER secured setting: PASS / FAIL / NOT RUN
Did any Pipelines step print the value? No / Yes (dummy marker only)
Log inspection: PASS / FAIL / NOT RUN
Artifacts/cache inspection: PASS / FAIL / NOT RUN
Did PR step have production credentials? No / Yes / Unverified
Deployment permissions: PASS / FAIL / NOT RUN
OIDC trust review: PASS / FAIL / NOT RUN
SSH key/token risks: ...
Runner and external log risks: ...
Recommended privilege reductions: ...
Hypothetical incident: immediate first steps: ...
Blockers, owners, and next actions: ...
~~~

### 14.8. Evaluation Criteria

| Criterion | Meets standard when |
| --- | --- |
| **Secret classification** | Properly distinguishes credentials, PII, and sensitive metadata. |
| **Variable scopes** | Explains workspace/repo/deployment/custom scopes and precedence. |
| **Secured vs. masking** | Explains why log masking does not protect network, artifacts, or caches. |
| **Zero real exposure** | Lab uses harmless markers and never prints real tokens. |
| **CI architecture** | PR tests avoid production secrets; deploy steps are restricted. |
| **OIDC/SSH** | Understands trust policy conditions, dedicated keys, and least privilege. |
| **Incident response** | Prioritizes revoke/rotate, blast-radius assessment, and root-cause fix. |
| **Evidence** | Records real observations; logs `NOT RUN` when unexecuted. |

## 15. Failure Modes and Troubleshooting

| Symptom | Possible cause | Safe remediation |
| --- | --- | --- |
| Variable configured but step does not see it | Typo, wrong scope, missing deployment binding, or override. | Check name/scope; verify with `test -n` without printing value. |
| Secured variable appears "lost" after saving | UI hides value and disallows direct editing. | Replace/rotate per workflow; never try to dump it via debug logs. |
| Value works in staging but fails in production | Colliding deployment variable name or precedence. | Inspect scopes and step environment bindings. |
| PR script accesses overly broad credentials | Token sits at repo/workspace scope or runner holds host privileges. | Move secret to proper environment/manager; restrict source and actors. |
| Build log shows no secret so team assumes it's safe | Masking hides log display while files/processes/network still leak. | Audit artifacts, caches, and egress without printing tokens. |
| Artifact unexpectedly contains auth headers | Debug tool/HTTP dump wrote requests to an uploaded file. | Stop exporting, revoke token, audit artifacts and logging config. |
| External log collector holds data missing from Bitbucket UI | Collector captures raw logs or applies different transforms. | Trace source, lock down ACLs/retention, run incident process. |
| Docker image contains config with credentials | Build context, `ARG`, layer, or build cache. | Revoke token, rebuild clean image, audit registry and history. |
| Credential appears in shared pipeline variables | Misused `output-variables`. | Stop sharing, rotate if exposed, isolate secret handling. |
| OIDC step lacks token | OIDC not enabled on step or misconfigured. | Check `oidc: true` and environment; never print JWT. |
| OIDC token present yet cloud rejects it | Mismatched issuer, audience, claims, or trust policy. | Inspect non-sensitive policy/identity metadata without broadening roles blindly. |
| OIDC grants production role to every branch | Overly broad trust policy or missing deployment controls. | Constrain repo, environment, and actor; audit issued sessions. |
| SSH auth fails | Public key missing on remote or wrong host fingerprint. | Verify key and fingerprint from trusted source; never disable host verification. |
| Runner handling untrusted PRs reaches production network | Inadequate runner isolation, labels, or network ACLs. | Segregate runners/permissions; block secrets and egress. |
| Script enables verbose logging in production for debugging | Risk of dumping headers, env vars, or sensitive logs. | Reproduce with fake data in lab using minimal logging. |
| PR build is green yet security review incomplete | Build status does not verify secret exposure. | Require explicit security review and data-flow checks. |
| Token changed in Bitbucket yet old one still works | Old token never revoked at issuing service. | Revoke at source; audit usage and verify old credential fails. |
| Webhook/Slack sends more details than expected | Bot forwards full logs or payloads. | Send minimal metadata and authorized links only; audit subscriptions. |
| Nobody knows who owns an old token | Missing inventory; personal developer token used in CI. | Migrate to a dedicated service identity with owner and rotation schedule. |

## 16. Operational Rules for Development Teams

### 16.1. Minimum Criteria for "Pipeline Authorized to Hold Secrets"

A pipeline or step should receive sensitive credentials only if:

1. It has a **clear technical need** with no safer secretless or short-lived role alternative.
2. The secret owner and target service permissions are documented.
3. **Least-privilege scope**, TTL/rotation, and revocation procedure are verified.
4. Code executing in the step operates at an appropriate trust level with reviewed YAML, scripts, and images.
5. Deployment, runner, and network boundaries restrict execution to the right environment.
6. Logs, artifacts, caches, shared variables, and webhooks have been audited.
7. PR/merge check status, current build SHA, and target deployment environment are traceable.
8. An incident response plan exists for suspected leaks or incomplete checks.

### 16.2. Recommended Review Cadence

- **When adding a token/SSH key:** record owner, scope, expiration, and who can trigger its use in CI.
- **On every PR editing pipeline config:** security-aware reviewer checks variables, steps, runners, and artifacts.
- **Whenever changing cloud roles / OIDC trust:** verify exact claims and test rejection of unauthorized workloads.
- **On every release:** review production roles, deployment permissions, build artifacts, and rollback readiness.
- **Upon team offboarding:** revoke Bitbucket, runner, cloud, and secret manager access and rotate exposed shared credentials.
- **Upon suspected exposure:** execute the incident runbook immediately without waiting for scheduled reviews.

Review frequency depends on data sensitivity and organizational processes; this schedule is **a recommendation**, not an automated enforcement interval built into Bitbucket.

### 16.3. Meaningful Metrics

| Metric | What to track |
| --- | --- |
| Share of deployment credentials still using long-lived keys | Progress migrating toward OIDC and short-lived credentials. |
| Secrets unnecessarily placed at workspace/repository scope | Over-privileged scopes requiring narrowing. |
| Pipeline steps receiving secrets | Steps genuinely needing them vs. over-provisioned steps. |
| Incidents of secrets detected in logs or artifacts | Alerts, triage speed, and root causes. |
| Time to revoke upon suspected exposure | Incident response readiness. |
| Secrets lacking an owner or rotation date | Operational debt and offboarding risk. |
| Untrusted PRs running with sensitive privileges | Trust-boundary violations requiring urgent fix. |
| Excessive debug logging incidents in production steps | Need for training and safer tooling defaults. |

Never set your only KPI to "no token string visible in logs." A cleanly masked log can still conceal broken secret scoping or unauthorized network egress.

## 17. Key Takeaways

- **Secured variables** in Bitbucket mask values in the UI and some log paths, **but do not stop code inside a step from using or exfiltrating the secret**.
- **Variable precedence:** Pipeline > Deployment > Repository > Workspace. Production secrets should be restricted to the exact step/environment that needs them rather than shared across all repos and PRs.
- Exposure risks go well beyond `echo`: **shell tracing, verbose HTTP logging, test reports, artifacts, caches, Docker layers, shared outputs, webhooks, log aggregators, and runner hosts**.
- Never print real credentials to test masking. Use **`test -n`**, dummy markers, and safe log/artifact verification.
- **PR tests** should run without production secrets; **deployment steps** require separate permissions and trust levels. Merge checks do not protect secrets before a pipeline runs.
- **OIDC** eliminates static long-lived credentials where supported, yet temporary tokens remain sensitive and **trust policies must constrain repository, environment, and role**.
- **SSH keys and API tokens** should belong to dedicated CI identities following least privilege, ownership, rotation, and revocation—never personal keys or broad admin tokens for routine tests.
- Upon suspected exposure, **isolate and revoke/rotate at the issuing source** first, then audit logs, artifacts, caches, third-party copies, and root causes. Deleting logs alone is insufficient.
- Secret protection quality is measured by **permissions, data flow, technical evidence, detection, and response**, never by a green pipeline icon alone.

## Official References

- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Generate support logs in Pipelines (secure variables vs files)](https://support.atlassian.com/bitbucket-cloud/kb/generate-support-logs/)
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Atlassian — Set up Pipelines SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-pipelines-ssh-keys-on-linux/)
- [Atlassian — Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/)
- [Atlassian — Pipeline start conditions and PR pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
