# Avoiding Storing Secrets in Templates, Git, Artifacts, and Job History

## 1. A Secret Can Replicate Across the Entire Golden Path

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is built as an **internal product**: developers use the **service catalog, software templates, self-service APIs**, and standardized paths (*golden paths*) to create services, provision resources, deploy, and operate. This yields lasting value only when the platform helps them finish their work **without copying passwords, tokens, or private keys** through intermediate systems.

Consider a common scenario: a developer scaffolds **orders-api** from a template, provisions staging PostgreSQL, and deploys it. If the wizard prompts for a database password and renders that password into configuration files, that value can continue appearing in:

- Repository contents and **commit history**, even after the file is deleted in a later commit.
- Pull requests, diffs, review bot comments, forks, or repository clones.
- Docker build contexts, image layers, build caches, build logs, or source-containing artifacts.
- CI/CD environments, command arguments, script outputs, logs, caches, artifacts, and job history.
- Self-service request records, workflow states, retry payloads, event buses, webhooks, or audit trails.
- Catalog search indexes, telemetry, traces, crash dumps, and support tickets.

This is a **data propagation problem**, not merely picking a secret manager. Once plaintext has passed through a component with storage, search, backups, or broad access, **removing it from the current screen does not erase it from history**.

> **Core principle:** never put secret values where only **usage intent, secret references, statuses, permissions, and verification results** are needed. Protect data **before it enters** templates, Git, builders, artifacts, and workflow history; scanning and masking are only secondary defense layers.

### Learning Objectives

After this lesson, learners can:

1. Recognize credential forms and often-overlooked propagation paths.
2. Design software templates and self-service APIs that never collect, serialize, or render secret values.
3. Explain why deleting a file or adding `.gitignore` **does not erase Git history**.
4. Prevent embedding secrets in container images, artifacts, build caches, and software supply chain metadata.
5. Design CI/CD, workflow engines, logs, and task history to retain only safe metadata.
6. Deliver credentials at runtime via secret references and workload identities.
7. Establish secret scanning, positive/negative tests, and guardrails for golden paths.
8. Respond responsibly when credentials are already exposed, including in historical commits or immutable artifacts.

## 2. Classifying Data Before Designing Templates and Pipelines

Not every field named "config" is harmless. Nor is every Base64-encoded string protected. Classify data **by how it could be abused if leaked**, not merely by field name or file extension.

| Data Type | Examples | Allowed in Templates / Git / Artifacts / Job History? |
| --- | --- | --- |
| **Secret value** | Password, bearer token, API key, refresh token, webhook signing secret | **No**, except within dedicated secret boundaries; not golden path metadata |
| **Private key** | TLS/mTLS private key, SSH private key, JWT/artifact signing key | **No** in repos/images/logs; prefer keystore/KMS/HSM or runtime secret delivery |
| **Credential-bearing URL** | Database URL with user/password, signed URL, token in query | **No**, even if placed in an endpoint field |
| **Sensitive session/cookie/header** | Authorization header, session cookie, cloud credentials | **No** in logs, traces, artifacts, and task history |
| **Logical secret reference** | `orders-db-writer-staging` | Permitted in manifests/metadata **if** non-authoritative on its own and access-controlled |
| **Operational info** | Service ID, owner, purpose, environment, binding status | Per catalog view permissions and classification |
| **Public certificate** | Public X.509 certificate, public key | Distributable for valid purposes; SANs/hostnames may still be sensitive metadata |
| **Managed ciphertext** | Secret manifest encrypted via approved GitOps workflow | Only with controls over keys, decryption, policy, lifecycle, and permissions |
| **Non-sensitive config** | Port, non-sensitive feature flag, resource profile | Can be stored per normal standards |

### 2.1. Easily Misidentified Forms

A credential is still a credential inside:

- JSON/YAML/TOML, `.env` files, XML config files, or Helm values.
- URLs, command-line flags, Docker `ARG`s, build labels, or CI variables.
- Base64-encoded, URL-encoded, or compressed contents exported as artifacts.
- Multiline private keys, PFX/PKCS#12 files, or password-protected keystores.
- Notebook files, output cells, test logs, screenshots, or pull request comments.
- Objects in a workflow engine's state/history.

**Base64 is not encryption.** Renaming a variable to `TOKEN_MASKED` or prefixing asterisks before storage does not block access to the original value if the backend, artifact, or event still holds it.

### 2.2. References Must Also Be Evaluated for Permissions

A reference should be a **non-authoritative identifier**: anyone knowing the reference must still be separately authenticated and authorized at the secret manager/runtime. Even so, reference names can reveal tenants, endpoints, or privileged accounts. For sensitive items, the catalog/UI should show only generic aliases or status metadata to the rightful owner.

A **signed URL carrying authority** or token embedded inside a "reference" **is not a safe reference**. It is a bearer credential and must be protected as a secret value.

## 3. Mapping Data Flow from Service Creation Request to Runtime

Before deploying a template, ask **which step receives the value, who can read it, and whether it persists after the job ends**.

~~~mermaid
flowchart TD
    A[Developer selects template and workload] --> B[IDP portal / self-service API]
    B --> C[Template engine and workflow orchestrator]
    C --> D[Repository / Pull Request / Git history]
    D --> E[CI runner and build context]
    E --> F[Artifact / Container registry / Build cache]
    F --> G[Deployment / Runtime]
    B --> H[Job state / retry / task history]
    C --> H
    E --> I[Logs / traces / test report]
    G --> I
    H --> J[Catalog / audit / support views]
    I --> J
    K[Secret manager / PKI] -->|Deliver value by identity and policy| G
    B -.->|Only intent, owner, scope, reference| K
~~~

**The right path:** portal/API receives **intent and logical references**; control plane verifies owner/policy; secret store manages values; runtime with an authorized identity fetches values at the right moment. Git, images, logs, and job history hold only **reference configs or authorized metadata**, never raw credentials.

### 3.1. Trust Zones and Retention

| Storage Point | Why Values Persist Long-Term | Who Typically Reads It | Rule |
| --- | --- | --- | --- |
| Form input / client state | Browser/network tools, session replay, analytics | Users, scripts/plugins per scope | Never collect plaintext unless essential |
| Git commit/PR | Immutable commit contents, forks/clones | Repo readers and clone holders | Never render secret values into source |
| Image/registry | Layers, cache, pulls, replication, retention | Runners, nodes, image readers | Never include secrets in build stages/layers |
| CI logs / test reports | Job retention, search, and exports | Developers, operators, partners per scope | Never echo values; scanning/redaction as backup |
| Workflow state/history | Retries, queues, event replay, audits | Platform, workers, support systems | Metadata-only payloads; never save raw responses with secrets |
| Monitoring/support | Traces, exceptions, tickets, screenshots | SREs, support, on-call | Never write credentials into labels/stack traces |
| Secret store/runtime | Needs to deliver values to right consumer | Workload identity, privileged roles | IAM, lifecycle, TTL, audit, protected channels |

**Retention is part of the threat model.** A log or artifact with tight permissions today may be archived, replicated, or opened to broader access later. If secrets never enter it, the organization avoids massive historical cleanup and incident revocation work.

## 4. Software Templates Should Accept Intent, Not Passwords

A software template can generate repositories, pipelines, manifests, catalog entries, and resource provisioning flows. If a template asks developers for passwords or tokens to "fill out config files," it pushes **plaintext through components that have no need to know**.

### 4.1. Safe Input for a Template

~~~yaml
# Illustrative golden-path input/contract; not a specific provider schema.
template: http-api-with-database
template_version: "2.0"
service:
  id: orders-api
  owner_group: orders-team
  environment: staging
database:
  profile: standard-small
  access_purpose: read-write
secret_binding:
  logical_alias: orders-db-writer
  delivery_mode: workload-identity
deployment:
  target: staging
~~~

The template knows **which service**, **what access type**, **which environment**, and **how to reference it**. It does not need `DB_PASSWORD`, cloud root tokens, or private keys. The IDP control plane and secret manager handle permissions, issuance, and bindings separately.

### 4.2. Inputs That Must Be Disallowed

~~~yaml
# ANTI-PATTERN: inert placeholders only, NEVER use for production.
template: http-api-with-database
parameters:
  database_password: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  partner_api_token: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  tls_private_key: "DUMMY_DO_NOT_STORE_IN_TEMPLATE"
  database_url: "postgresql://user:FAKE_VALUE@db.example.invalid/app"
~~~

Even a field marked `secret` can still be saved in **request history**, logged on validation failure, sent to analytics, or used to open a Pull Request. The primary fix is not marking the field as a password input or hiding it with asterisks, but **removing secret values from the standard journey's input contract**.

### 4.3. Separating Scaffolding Steps

| Step | Platform Creates | Data Retained |
| --- | --- | --- |
| Receive request | Service ID, owner, workload/profile | Intent metadata |
| Check policy | Permission and quota decision | Decision code, rule version, no values |
| Create repo | Code and pipeline using references | Service metadata and alias |
| Provision database | Resource and identity | Resource ID, owner, status |
| Create credential | Secret manager issues/stores version | Binding metadata, no values in catalog |
| Deploy | Runtime receives reference config | Deployment state, image digest |
| Verify | Workload tests connection within scope | Pass/fail, safe reason code |

The platform team must design **transaction boundaries**: if repo creation succeeds yet provisioning fails, the workflow reports an incomplete state without saving secret values for "easy retries," while providing cleanup/reconciliation for created resources.

## 5. Controlling the Template Engine and Generated Code

Shifting from plaintext to references must be enforced across **inputs, renderers, and outputs**. One minor template change can inadvertently add a sensitive field to hundreds of service repositories.

### 5.1. Schema Allowlist Instead of Freeform Inputs

Templates accept only **required, approved fields**. Reject unexpected fields such as `raw_password`, `private_key_pem`, `token`, `connection_string_with_credentials`, `provider_response`, or arbitrary environment maps without controls.

A seemingly convenient `extra_params: {...}` object easily turns into a tunnel putting secrets into workflow state. Where advanced configuration is genuinely required, define explicit schemas, value types, authorization checks, and zero raw payload logging.

### 5.2. Safe Sample Files

~~~yaml
# application-config.example.yml: safe sample file to commit.
service_id: orders-api
environment: staging
database:
  host_ref: orders-db-endpoint
  credential_binding: orders-db-writer
  connection_pool_size: 10
security:
  use_workload_identity: true
~~~

Never make lines like `password: REPLACE_ME_AND_COMMIT` part of routine setup. If an app needs local configuration, provide **instructions to fetch short-lived test credentials** and controlled storage paths instead of asking developers to type secrets into generated templates.

### 5.3. Validation on Both Renderer and Repository Output

A trustworthy golden path should:

1. Validate input schema and ownership before rendering.
2. Render into a restricted temporary workspace.
3. Scan generated files with a secret scanner and rules banning literal credentials.
4. Verify template-generated manifests use only references and expose no provider responses.
5. Create commits/PRs only after outputs pass guardrails; clean temporary areas and logs per retention.
6. Return status, failure reason, and remediation steps without sending copies of sensitive files to history.

**Secret scanning has false positives and false negatives.** It helps detect issues, not prove secrets are absent by design. **Never let workflows fail open** by disabling scanners or auto-waiving alerts just to boost service creation metrics.

### 5.4. Avoid Metadata Accidentally Carrying Credentials

Never embed plaintext in:

- Repository names, branches, tags, commit messages, or PR titles.
- Template output paths and filenames.
- Catalog YAML annotations.
- READMEs with instructions showing real production tokens.
- Sample `curl` URLs carrying bearer credentials.
- Stored CI workflow inputs or command arguments.

These places are typically **indexed and exposed far more broadly** than secret stores, making them unsafe even for short-lived secrets.

## 6. Git: Secrets in Commits Do Not Vanish When Files Are Deleted

Git is a content store and **version history**. Once a credential is committed, its blob remains reachable through commits, branches, tags, pull requests, forks, mirrors, and clones. Deleting the token line in a subsequent commit changes only **current state**, not prior copies.

### 6.1. Locations to Account For

| Location | What Can Happen | Protection Notes |
| --- | --- | --- |
| Working tree | `.env` or key file created locally | Never generate from templates; ignore rules and local perms are backup only |
| Git index/staging | Sensitive file staged before commit | Scan before commit/push; never rely on filename alone |
| Commit history | Value remains in historical objects | Rotate/revoke if exposed; rewrite history afterward |
| Branches/tags | Commit kept alive by another ref | Do not fix only the default branch |
| Pull requests/diffs | Reviewers, bots, notification services receive content | PR checks, limit raw diffs, incident response |
| Forks/clones/mirrors | Copies exist outside origin repo | Rewriting origin does not purge external clones |
| Git hosting search | Search index may retain older content | Check provider purge processes |
| Backups/caches/archives | Independent stored copies exist | Retention, access controls, coordinated incident response |

### 6.2. `.gitignore` Blocks Only Part of the Path

A `.gitignore` file helps avoid accidentally adding untracked files. However, it **does not**:

- Remove secrets from files already tracked by Git.
- Stop users from committing tokens into ordinary YAML/JSON files.
- Erase earlier commit history.
- Inspect PR comments, build artifacts, or CI logs.
- Replace secret scanning and access reviews.

Therefore, the **root solution** is generating repos with zero credentials, having runtime fetch secrets from a separate store, and having CI check changes before they spread.

### 6.3. Local Development Should Not Copy Production Secrets

A golden path can provide:

- An **.env.example** file containing only variable names and inert placeholders.
- Instructions to run with local profiles, test credentials, or a managed sandbox.
- A path to request **narrowly scoped, TTL-bounded credentials** via CLI/identity broker when needed.
- Warnings against placing secrets in git, notebooks, terminal recordings, or screenshots.
- Mechanisms to refresh and revoke local credentials per policy.

Never put production accounts in a README so "everyone can test it." If developers need local access to a shared resource, grant access by identity and purpose rather than sharing one team password.

### 6.4. PRs and Code Review Are Pre-Spread Checkpoints

A protected repository should enforce:

1. Scanners on changed contents **before or during push**, where tooling supports.
2. PR checks covering added files, deleted files, and relevant history scope.
3. Mandatory review on changes to templates, CI workflows, secret references, and IAM bindings.
4. False-positive triage with owner-approved, time-bounded exceptions—never disabling scanners org-wide.
5. Zero raw detected secrets in bot comments or notification emails.
6. Incident response procedures whenever a credential appears, even on unmerged PRs.

A secret on an **unmerged branch** has already been pushed to the remote and replicated. Do not wait for merge before considering rotation/revocation.

## 7. GitOps: Describing Secrets in Source Is Not Storing Secrets

GitOps stores manifests describing **desired state**. For credentials, multiple patterns achieve desired state without placing plaintext in Git. Distinguish **references**, **encrypted secret documents**, and **plaintext Secrets**.

### 7.1. Three Representation Patterns

| Storage Style | Potentially Suitable? | What to Verify |
| --- | --- | --- |
| **Reference-only** | Usually the best default | Secret manager/runtime handles identity, binding, refresh |
| **Encrypted secret manifest** | Can work in approved GitOps models | Who holds decryption keys, where decryption happens, ciphertext lifecycle, rotation |
| **Plaintext or Base64 credentials** | Unsuitable for commits | Base64 provides zero protection; Git keeps history |

Example manifest referencing an already provisioned Secret:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.invalid/orders-api:illustrative
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
~~~

The manifest contains no password. Still, the **Kubernetes Secret** holds the value in the Kubernetes API/etcd or configured storage; enforce RBAC, backup controls, encryption at rest as required, node isolation, and rotation. If the app receives passwords via env vars, restarts/rollouts are usually needed to pick up updates.

### 7.2. Encrypted Secrets Do Not Eliminate Controls

With approved manifest encryption workflows (e.g., SOPS or similar mechanisms), organizations still must govern:

- Separating **encrypt** and **decrypt** permissions if needed.
- Where decryption keys reside, who can access them, and whether they bind to workload/CI identity.
- Whether CI/render tasks emit **temporary plaintext files, logs, diffs, artifacts, or caches**.
- Whether someone able to edit manifests can abuse a privileged controller to decrypt out-of-scope secrets.
- How keys/credentials rotate and how historical ciphertext is handled.
- Access controls on backups, forks, mirrors, and test environments.

Ciphertext remains valuable to attackers if **decryption keys leak** or a controller acts as a privileged decryption oracle. Never use Git encryption as an excuse to drop least privilege or output checks.

### 7.3. Protecting Outputs During Render/Decrypt

Even when Git inputs hold only ciphertext, render/decrypt stages can accidentally write:

- Uncleaned temporary files in workspaces.
- Debug logs and shell traces.
- Build runner or GitOps controller caches.
- Pull request previews displaying decrypted manifests.
- Exported build outputs or packaged charts.

Confine decryption within authorized boundaries, lock down file permissions, suppress value printing, avoid plaintext-containing artifacts, and define cleanup. Never claim deleting a temp file guarantees wiping all traces from storage or snapshots.

## 8. Container Images: One Wrong COPY Traps Secrets in Layers

An image is more than the final container filesystem at runtime. Builds create **layers, history, caches, and metadata**. A secret `COPY`ed into an early layer and removed via `RUN rm` in a later layer **can still be recovered from the earlier layer**.

### 8.1. Anti-Pattern: Secrets in the Build Context

~~~dockerfile
# ANTI-PATTERN: never use in production.
FROM alpine:3.20
COPY . /app
RUN rm -f /app/.env
CMD ["sh"]
~~~

If `.env` holds credentials and enters the build context, `RUN rm` in a subsequent layer does not erase data from earlier layers in layered image builds. If packed into artifacts or scanned in CI, it can spread via other paths too.

### 8.2. Anti-Pattern: Passing Secrets via ARG or ENV

~~~dockerfile
# ANTI-PATTERN: never pass secrets as build args or ENV.
FROM alpine:3.20
ARG API_TOKEN
ENV PARTNER_TOKEN=$API_TOKEN
RUN echo "build step"
~~~

Build `ARG` and `ENV` **are not safe secret-delivery paths**: values can appear in image configs, history, provenance, logs, or build metadata depending on engine and usage. Never assume a variable being "unused later" cleans it from the image.

### 8.3. Image Build Principles

- **Never** include secrets in the build context unless strictly required.
- Use `.dockerignore` properly to lower risk of sending local files to builders, without treating it as a substitute for content/artifact scanning.
- Avoid broad `COPY .` when workspaces contain `.env`, keys, provider credentials, or CI outputs.
- Never use Docker `ARG`/`ENV` to pass passwords/tokens into builds.
- Never write secrets in `RUN` commands, stdout/stderr, package manager configs, or caches.
- Include only **files genuinely needed at runtime** in the final image; exclude logs, test dumps, or dev configs.
- Scan final images, metadata, and build outputs; inspect intermediate images/caches where feasible.
- **Runtime secret delivery** should be the default for application credentials.

### 8.4. When Builds Genuinely Need External Auth

Some builds must read private package registries or fetch dependencies. Instead of `ARG`/`ENV`, use tool-supported **build-time secret mounts** with tight permissions and TTL.

Illustrative BuildKit syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=registry_token,target=/run/secrets/registry_token \
    test -s /run/secrets/registry_token
~~~

This illustrates **temporary secret mounting**, not a complete package-fetching Dockerfile. Configure BuildKit, approved secret sources, and builder permissions. **Secret mounts keep values out of ordinary Dockerfile/image layers, yet cannot stop a malicious build step from reading and printing or copying the secret.** Therefore also verify Dockerfile sources, dependencies, CI runner permissions, network egress, and logs.

### 8.5. Do Not Confuse a Secret-Free Final Image with a Safe Build Chain

A final image with zero plaintext may still accompany:

- Build logs containing tokens.
- Caches or intermediate layers holding sensitive config files.
- Side artifacts like test reports, source bundles, or debug bundles.
- Provenance/metadata containing sensitive build args or environments.
- Runner workspaces left uncleaned after jobs.

**Success criteria** go beyond checking the final image filesystem. Inspect the **entire build graph and all retained outputs**.

## 9. Artifacts, Registries, Caches, and Software Supply Chain Metadata

Artifacts include **JARs, wheels, ZIPs, Helm charts, binaries, source maps, frontend bundles, test results, SBOMs, build attestations, and OCI images**. They are pushed to shared repositories, retained long-term, and replicated across regions.

### 9.1. Locations Prone to Carrying Secrets

| Artifact / Output | Leak Example | Control |
| --- | --- | --- |
| Package/binary | Resource config with password, embedded key | Scan package contents; avoid bundling secrets |
| Source map / frontend bundle | Sensitive API key or server credential bundled into client code | Keep server secrets out of frontend builds; inspect outputs |
| Helm chart | `values.yaml` holding password or private key | Approved reference/encrypted flows; scan chart packages |
| Test reports | Stack traces, response headers, snapshots with tokens | Mask at source and scan reports before upload |
| OCI image | `.env` in layer, `ENV` holding token | Build context controls, layer/metadata scanning |
| Cache | Package config, registry auth, temp files | Cache scoping/retention; avoid caching secrets |
| SBOM/provenance | Build invocation, env, or paths containing credentials | Approved attestation metadata only; verify serializers |
| Debug bundle | Memory dumps, logs, process env | Never auto-publish to registries/support buckets |

### 9.2. Signing Artifacts Differs from Embedding Signing Keys

Pipelines may sign artifacts to verify provenance. That never justifies `COPY`ing a private signing key into images or artifacts. Use an **organization-approved signing service, KMS/HSM, or workload-identity/keyless signing mechanism** scoped to the exact repo/job/environment.

Even when private keys are non-exportable, **sign permission** remains sensitive. Protect principals allowed to invoke signing, artifact digests, release environments, and audits. Never grant broad production signing powers to untrusted builds.

### 9.3. Artifact Retention and Immutability

If a secret enters an artifact:

1. Halt distribution of the affected version per procedure.
2. Prioritize **revoking/rotating** the potentially exposed credential.
3. Identify all registries, caches, mirrors, and consumers holding copies.
4. Rebuild from cleaned source; inspect image/layers/outputs.
5. Restrict or delete old artifacts as far as retention/legal policies and registries allow.
6. Verify workloads run the new artifact and no longer use the old credential.

Never assume deleting a tag deletes every digest/layer from a registry; examine how garbage collection, caches, and replicas behave on the actual system.

## 10. CI/CD: Keeping Secrets Out of Logs, Outputs, Caches, and Job History

CI/CD systems typically hold **sensitive permissions while broadly storing and distributing outputs**. Runners temporarily receive credentials to pull dependencies, deploy, or sign artifacts, while console output, job artifacts, workflow parameters, and logs often outlive the session.

### 10.1. Common Leakage Paths

- Printing environment variables to debug, such as dumping the entire runner environment.
- Enabling shell debug/trace, exposing commands and expanded arguments in logs.
- Placing tokens into checkout, registry login, or HTTP request URLs.
- Passing secrets via command-line flags captured in command/process listings.
- Writing credentials into **job outputs** or step outputs to pass between jobs.
- Uploading workspaces, test fixtures, provider configs, or temp files as artifacts.
- Caching home directories, package manager configs, or credential helpers.
- Running untrusted plugins/actions with access to production secrets.
- Using long-lived runners that leave files or tokens behind for subsequent jobs.
- Attaching full unredacted logs to support tickets.

### 10.2. Avoid Printing Values at the Source

A good pipeline never needs to print passwords to prove an app can connect. It can log:

~~~text
case_id=deploy-orders-staging-204
stage=verify_database_connectivity
service_id=orders-api
environment=staging
result=passed
binding_alias=orders-db-writer
credential_value_logged=false
~~~

These lines are **illustrative**, not real pipeline output. Secrets **must never** become metric labels or log payloads just for on-call debugging. On failure, emit safe `reason_code` and correlation IDs instead of raw provider responses.

### 10.3. Masking Is the Last Line of Defense, Not Primary Design

CI systems often mask sensitive strings. However:

- Encoded or split tokens can slip past masking rules.
- Secrets inside JSON objects or multiline PEM certificates may be partially missed.
- Build tools can print credentialed URLs derived after another variable was masked.
- Values can enter artifacts/caches before console masking runs.
- Masking never fixes pipelines granted **overly broad read permissions**.

Therefore, enforce **no logging at source**, issue job-scoped short-lived tokens, and scan outputs before publishing. Never test masking effectiveness by printing real production secrets to stdout.

### 10.4. Job-Scoped Runners and Tokens

For CI/CD:

1. Authenticate **workflow origin**: repository, branch/tag, pull request trust, trigger actor/conditions.
2. Issue identities/tokens strictly for the **job needing the specific action**.
3. Constrain tokens by environment, resource, action, and TTL.
4. Never expose production secrets to untrusted branches or unit-test-only jobs.
5. Never allow jobs to arbitrarily edit pipeline policies while reading secrets.
6. Isolate runners/workers; avoid sharing sensitive workspaces or caches across untrusted boundaries.
7. Revoke temporary credentials and verify cleanup when jobs finish.
8. Audit permission grants and deploy/sign actions without storing tokens.

**Workload identity/federation** reduces reliance on long-lived static cloud keys in CI. Yet short-lived tokens still hold authority while valid; verify trust policies and stop untrusted jobs from impersonating production identities.

### 10.5. Pipeline Outputs Must Be Metadata Only

If job A provisions a database and job B deploys the app, they can pass:

~~~json
{
  "provision_job_id": "job-provision-019",
  "resource_ref": "db-orders-staging",
  "secret_binding_ref": "orders-db-writer",
  "state": "configured",
  "policy_version": "staging-standard-v2"
}
~~~

Never pass **passwords/tokens/private keys/credential-bearing URLs** through job outputs. When job B is authorized to access the credential, let runtime/identity broker fetch it from the secret manager separately; job A should never act as a **plaintext courier**.

## 11. IDP Job History: An Often Overlooked Data Store

An IDP often uses a workflow engine for long-running tasks: creating repos, provisioning databases, registering secrets, checking policies, deploying, retrying, and cleaning up. To aid debugging, engines typically persist **inputs, outputs, state transitions, exceptions, worker logs, and retry records**. If a secret value enters any step, history may keep far more copies than expected.

### 11.1. Distinct Risks Across History Layers

| Storage Layer | Data Often Retained | Design Solution |
| --- | --- | --- |
| **Task input** | Raw request body containing passwords/tokens | Accept intent and aliases only; schema allowlist |
| **Task output** | Provider response with credentials upon resource creation | Project into `resource_ref`, `binding_id`, and state |
| **Workflow state** | Serialized payloads from prior steps | Keep secret values out of state machine |
| **Retry queue / dead-letter** | Copies of failed requests | Reference operation IDs, never raw secrets |
| **Error history** | Exceptions with request/response headers | Structured errors with safe reason codes |
| **Event bus** | `resource-created` events with overly rich metadata | Metadata-only event contracts; consumer auth |
| **Webhook** | Forwarding raw provider JSON | Allowlisted serialization; no plaintext in integrations |
| **Approval record** | Full payload snapshot for reviewer decision | Target/action/scope and impact only, no values |
| **Audit record** | "Who did what" with raw bodies | Record identity/action/decision/timestamp, no credentials |
| **Support replay** | Re-running jobs from old saved inputs | Request references and current policy; never replay revoked tokens |

### 11.2. Provisioning Step Anti-Pattern Example

~~~json
{
  "task": "create_database_credential",
  "provider_response": {
    "username": "orders_service_user",
    "password": "FAKE_VALUE_MUST_NOT_BE_SAVED_TO_HISTORY"
  },
  "workflow_next_step": "create_catalog_entry"
}
~~~

This is an **anti-pattern with inert placeholders**. If the workflow engine serializes step outputs, the provider response enters history, backups, and potentially catalog/status APIs. Do not fix this by "masking password on the task detail page"; **keep raw provider responses out of persisted state**.

### 11.3. Safe Workflow Response

~~~json
{
  "task": "create_database_credential",
  "operation_id": "issue-credential-0084",
  "resource_ref": "db-orders-staging",
  "binding_id": "sb-orders-db-staging",
  "state": "binding_configured",
  "provider_status": "succeeded",
  "credential_value": null,
  "next_step": "verify_workload_access",
  "correlation_id": "trace-930"
}
~~~

Better yet, **omit the `credential_value` field entirely** from persisted history schemas—even as `null`—to prevent future code changes from populating it. The illustration intentionally shows no value; real schemas should drop the field completely.

### 11.4. Designing Secret-Handling Steps Without Persisting Plaintext

When a backend issues a credential and stores it in the secret store:

1. A narrowly privileged component executes issuance inside a controlled boundary.
2. The value transfers to the store or runtime integration over a secure channel, **never becoming a persisted workflow return value**.
3. The step returns only **operation ID, binding ID, state, and verification results**.
4. If issuance/storage fails mid-way, use **reconciliation** via provider transaction/operation ID.
5. Audit **actions and outcomes**, not secrets.
6. On retry, inspect current state and idempotency; never replay raw secrets.

This requires designing **APIs and workflow contracts together**. A wrapper redacting only at API response time fails if internal state already persisted the value.

### 11.5. Special Rule for Retries

Never treat task history as a secret snapshot to "re-run everything." Credentials may have expired, rotated, or been revoked. On retry, workflows must:

- Determine **how far the operation progressed**.
- Re-check policy/ownership **at resumption time** for sensitive actions.
- Use references or re-issue within scope.
- Avoid creating duplicate unowned resources or credentials.
- Report `blocked`/`recovering` states when accountable human action is required.

**Replaying an old secret value from history** is wrong both for security and operational correctness.

## 12. Metadata-Only State Machine Architecture for Self-Service

One way to shrink leakage risk is building workflow state solely from **identifiers and statuses needed for orchestration**:

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validating
    validating --> denied: unauthorized / policy violation
    validating --> provisioning: valid
    provisioning --> binding_configured: backend accepted binding
    provisioning --> reconciling: timeout / uncertain state
    reconciling --> provisioning: safe retry after reconciliation
    binding_configured --> verifying
    verifying --> usable: workload access verified
    verifying --> failed: criteria not met and terminal
    provisioning --> failed: unrecoverable
    usable --> [*]
    denied --> [*]
    failed --> [*]
~~~

### 12.1. Fields Permitted in Workflow State

- `case_id`, `operation_id`, `correlation_id`.
- `service_id`, `environment`, owner or reference to ownership registry.
- Logical `resource_ref`, `secret_binding_ref`.
- Profile, purpose, policy decision/version, and status.
- Timestamps, retry counts, non-sensitive `reason_code`.
- Authorized recovery/cleanup info containing no credentials.

### 12.2. Fields Excluded from State

- Passwords/tokens/private keys or decryption outputs.
- Raw `Authorization` headers, cookies, signed URLs, provider credential responses.
- Database connection strings containing passwords.
- Full environment dumps, unfiltered stdout/stderr.
- Temporary credentials used to talk to backends.
- Sensitive request payloads copied while "waiting for approval."

### 12.3. Task History Read Permissions Must Be Separate

Someone allowed to view a **job's status** does not automatically have permission to view every technical input/output. Build role-scoped projections for developers, service owners, platform operators, and security. Guessing a request ID must never grant permission to read all job history or download artifacts.

In both APIs and UIs, enforce authorization on the backend. Never ship raw state to the frontend and hide fields with CSS; clients, browser extensions, and network inspectors still see everything sent.

### 12.4. Do Not Merge Job History and Policy Audits into "Log Everything"

**Workflow history** needs enough context to orchestrate, resume, and explain failed steps. **Security audits** need which principal acted on which resource under which allow/deny rule. Neither needs plaintext credentials. They can differ in retention, access controls, and integrity; never dump raw request/response blobs for every purpose.

## 13. Logs, Traces, Metrics, and Support: Secrets Can Leak While Troubleshooting

Developers naturally need to debug when database connections fail. Suggesting "print the connection string to see what's wrong" pushes secrets straight into logs, SIEMs, APMs, and support tickets.

### 13.1. Frequently Overlooked Sources

- Exception messages from HTTP clients or database drivers containing endpoints/user info.
- Request/response logging middleware capturing `Authorization`, `Cookie`, or raw bodies.
- Trace attributes, span events, and baggage.
- Metric labels using secret paths, tokens, or connection URLs.
- Crash dumps, heap dumps, thread dumps, notebook outputs.
- Browser analytics/session replay capturing forms and URLs.
- Logging SDKs automatically scraping environment variables.
- Support systems receiving full log bundles.
- Terminal recordings or screenshots pasted in tickets.

### 13.2. Structured Errors Instead of Raw Dumps

Example of a safer error response:

~~~json
{
  "case_id": "job-create-orders-472",
  "stage": "verify_database_access",
  "status": "blocked",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "service_id": "orders-api",
  "environment": "staging",
  "binding_ref": "orders-db-writer",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-642"
}
~~~

Return only metadata the caller is permitted to know. If the caller cannot know a resource exists, trim details to prevent **resource enumeration**. When authorized operators need deep diagnostics, provide authorized dashboards/audits rather than a "Show raw password" button.

### 13.3. Schema-Based Redaction at the Source

**Best:** never send credentials into events/logs in the first place. Where external inputs are hard to control, add:

- Field allowlists per event type.
- Sensitivity filters for headers/cookies/queries/bodies.
- URL and error scrubbing prior to logging.
- Secret scanning on sample logs/test reports.
- Access/retention bounds and copy handling.
- Testing across binary, encoded, multiline, and nested structured formats.

Text masking has false negatives; never treat "logs are encrypted at rest" as sufficient when many roles can read decrypted entries.

### 13.4. Metrics Must Never Use Secrets as Labels

Fields like passwords, tokens, credential-bearing URLs, or sensitive physical paths do not belong in metric labels. Beyond leak risk, high-variability labels cause **cardinality explosions**, hurting cost and queryability.

Use standardized **`journey_id`, `stage`, coarse `environment`, `status`, and `reason_code`**; keep granular service/binding IDs authorized or inside narrower logs/audits.

### 13.5. Self-Service Support Without Sending Secrets

When escalating, developers should share:

1. Permitted service ID and environment.
2. Case/correlation ID.
3. Stage, reason code, and failure timestamp.
4. Symptom description, steps attempted, and impact.
5. Links to authorized dashboards/runbooks.

**Never request** passwords, tokens, private keys, raw JWTs, full env dumps, or screenshots containing credentials. Support intake should warn clearly if users accidentally paste secrets.

## 14. Delivering Secrets to Runtime Without Leaving Them in Artifacts

To keep secrets out of build time, apps need a way to fetch credentials **when running**. Yet a proper runtime delivery path also requires identity, authorization, scope, and lifecycle.

### 14.1. Common Delivery Patterns

| Delivery Pattern | Advantages | Limits to Understand |
| --- | --- | --- |
| **Direct SDK or API** | Workload identity verified at read; supports TTL refresh | App manages caches, timeouts, rate limits |
| **Agent/sidecar** | Centralizes secret delivery/renewal | Must protect agent sockets, files, and identity |
| **CSI/file mount** | App reads files with tight permissions | Verify refresh and app reload; node/filesystem is a boundary |
| **Sync to Kubernetes Secret** | Compatible with apps using `secretKeyRef`/volumes | Creates copies inside Kubernetes; RBAC/backups/encryption required |
| **Runtime env injection** | Supports legacy apps | Process env, debug, crash dumps, restart needed on rotation |
| **Dynamic leased credentials** | Shrinks credential lifespan and blast radius | Must handle lease expiry, reconnects, outages |
| **KMS/HSM crypto operations** | Uses keys without exporting them | Signing/decrypt permissions remain sensitive and audited |

Choose based on workload, criticality, data classification, and support constraints; never assume one pattern fits all.

### 14.2. Binding Contract

~~~yaml
# Illustrative data model, not a provider schema.
kind: ManagedCredentialBinding
metadata:
  service_id: orders-api
  owner_group: orders-team
  environment: staging
spec:
  credential_purpose: database-write
  logical_alias: orders-db-writer
  consumer_identity_ref: workload-orders-staging
  delivery_mode: runtime-secret-integration
status:
  binding_state: configured
  access_verified: false
~~~

This is metadata storable under authorization. **No password or physical locator** needs broad exposure. Once runtime connects to the database with scoped permissions, status updates to `access_verified`. Never equate `configured` with `usable`.

### 14.3. Knowing an Alias Does Not Grant Read Permission

Workloads receive secrets only when verified identity and policy permit the resource/action/environment/purpose. The IDP must never expose a "resolve alias" API returning plaintext to anyone permitted to browse the catalog.

When the secret manager fails, never fall back to static passwords in Git/images. Design cache TTLs, retries/backoff, startup behavior, fail-closed rules, and recovery matching criticality. Availability is a requirement to test, not an excuse to weaken security boundaries.

### 14.4. Runtime Must Not Turn Secrets into Arbitrary Data

Secret values may reside in memory/files/env of authorized processes, yet apps and platforms must restrict:

- Never print credentials to logs/debug endpoints.
- Never return credentials in API responses or errors.
- Never embed them in metric labels/traces.
- Never write to shared volumes or test snapshots.
- Never copy to object storage as "backups."
- Never grant overly broad filesystem/process introspection rights.
- Never leave old versions usable indefinitely after rotation/revocation.

## 15. Guardrails at Every Stage of the Golden Path

A single pre-merge check is insufficient. Different stages need **controls matched to that stage's data types and permissions**.

### 15.1. Prevention and Detection Policies

| Stage | Design-Time Prevention | Detection / Verification |
| --- | --- | --- |
| **Portal/template input** | No raw credential fields; allowlist validation | Test form/API payloads and request history |
| **Template rendering** | Output references only; renderer never calls decrypt | Scan generated repos and temporary outputs |
| **Git/PR** | Branch controls, avoid committing secrets, training | Pre-commit/pre-receive/PR scans as supported |
| **GitOps** | References or encrypted workflows with key controls | Test decryption boundaries and registry perms |
| **Build** | No tokens via `ARG`/`ENV`; isolated build secrets when needed | Scan contexts/layers/build logs/caches |
| **Artifact publish** | Publish allowlisted outputs only | Artifact content scans and metadata checks |
| **CI/CD** | Least-privilege tokens, runner isolation, no echo | Log/job output/cache tests and audits |
| **Workflow engine** | History schema has no secret fields | Contract tests on input/output/retry/DLQ |
| **Observability/support** | Structured errors, omit raw request headers | Secret marker tests and data-access reviews |
| **Runtime** | Identity-based delivery, TTL/rotation, no out-of-scope copies | Authorized/denied access tests, consumer checks |

**Stopping leaks earlier reduces blast radius.** Once data hits a Git host or artifact store, downstream checks may catch it after it has already replicated. Prioritize input/template contracts before writing, followed by Git and build scanning as defense-in-depth.

### 15.2. Do Not Re-Broadcast Secrets in Scanner Alerts

A scanner might detect a token and post a comment like:

> Secret detected: token = [plaintext value].

The alert itself leaks the value. Instead, scanners should report only:

- File or risky location within the viewer's permitted scope.
- Pattern/credential provider type if safe to disclose.
- Finding ID and severity.
- Remediation instructions: **never share the value**, contact security/owner, rotate/revoke as needed.
- Trace and policy-compliant false-positive review status.

Never post full secret-containing lines in chat alerts, emails, PR comments, or tickets. If a scanner stores fingerprints/matched material for deduplication, govern permissions, retention, and protections tightly.

### 15.3. Who May Bypass?

False alarms need a review workflow, yet:

- Never let arbitrary developers disable scanners on production repos via a flag.
- Overrides require roles, justification, scope, and audits.
- Never waive "real exposed secret, but CI is urgent" as a false positive.
- Adjust placeholders/test fixtures to cut false positives.
- Exceptions must carry review dates or expiration deadlines.
- No bypass makes a real secret safe to keep committed.

### 15.4. Pipeline Stop Conditions

Based on risk policy, pipelines must halt or block publishing when **clear secret values** are found in source/artifacts/history. Never log a mere dashboard warning and publish the image anyway to a broadly accessible registry.

If halting blocks an urgent production hotfix, use an **authorized exception process**, never a global policy switch; alternatively adjust the build path to exclude the sensitive data before releasing.

## 16. End-to-End Non-Leakage Testing with Synthetic Data

Never use production credentials to test leak paths. Use **non-authenticating dummy markers** inside test environments, paired with schema tests and permission checks.

### 16.1. Fixture Suite

~~~json
{
  "scenario": "golden_path_no_secret_persistence",
  "fixture_marker": "FAKE_NONFUNCTIONAL_CREDENTIAL_5812",
  "service_id": "orders-api-test",
  "expected": {
    "catalog_contains_marker": false,
    "generated_repository_contains_marker": false,
    "git_commit_contains_marker": false,
    "build_artifact_contains_marker": false,
    "image_metadata_contains_marker": false,
    "ci_log_contains_marker": false,
    "workflow_history_contains_marker": false,
    "webhook_contains_marker": false
  }
}
~~~

This test example represents **expectations**, not executed results. Test fixtures must place the marker **strictly in the test secret source**, then verify unauthorized steps **never** persist or return it.

### 16.2. Required Test Cases

| Case | Test Action | Expected Result |
| --- | --- | --- |
| Template input | Submit disallowed password field | API rejects or routes through non-persisting boundary |
| Renderer output | Scaffold test project | Zero literal credentials in generated repo |
| Git history | Inspect commit/branch/PR fixtures | No secret markers or forbidden sensitive content |
| Build context | Build from workspace with dummy file outside allowed dirs | File excluded from outputs and layers |
| Build secret | Use approved test secret mount | No marker in layers, history, logs/artifacts |
| Artifact publish | Scan packages/images/reports/caches | No markers or forbidden credential patterns |
| Workflow state | Simulate backend returning dummy credential | State/history/DLQ contain only IDs, statuses, reason codes |
| API/status | Authorized user views test job | No plaintext even via debug/expand |
| Logs/traces | Trigger controlled test error | Structured error carries no values |
| Negative auth | User knows binding ID without authorization | Cannot read credential from secret store |
| Rotation | Issue new version in fixture | Independent consumer verification; old/new values unlogged |

### 16.3. Do Not Equate Secret Scanning with Proof of Security

Pattern scanners can:

- Miss custom or encoded credentials.
- Misflag test fixtures and placeholders.
- Miss encrypted/compressed layers or nested archives.
- Miss data in runner memory or remote caches.

Combine **schema allowlists, secure API contracts, data-flow reviews, negative auth tests, artifact scanning, and live journey checks**. Best of all is **having no path sending plaintext into broad storage in the first place**.

### 16.4. Gherkin for the Standard Journey

~~~gherkin
Feature: Safe IDP service creation without secret persistence

Scenario: Developer creates an API with a managed database binding
  Given the developer may create a standard staging service
    And the platform provides a managed secret-binding capability
  When the developer submits workload and resource intent
  Then the template creates source and deployment references without secret values
    And Git, build outputs, CI logs and workflow history contain no credential value
    And the authorized workload can retrieve its credential from the secret manager
    And the platform verifies database access without logging the credential

Scenario: Unexpected credential field is submitted to the template API
  Given the template contract does not accept raw credentials
  When a request includes a credential value in an unapproved field
  Then the request must be rejected or safely handled without persisting the value
    And logs, status and error details must not echo the submitted value

Scenario: Provider returns a credential during resource provisioning
  Given the backend uses a privileged credential-issuing operation
  When the provider response is received
  Then the credential is confined to the approved secret-delivery boundary
    And the workflow history records only identifiers and status
    And the status API never serializes the provider credential
~~~

These are **illustrative specifications**, not executed tests. Convert them into toolchain-specific assertions paired with real permissions and test fixtures.

### 16.5. Test Suite Permissions

Security tests must run strictly with **test identities, test secret stores, and permitted test resources**. Never turn tests into a channel pulling production secrets. Isolate and clean up test runners so test markers/tokens do not outlive the run.

## 17. Responding When Secrets Are Stored: Invalidate Risk First, Not Just Delete Files

When a real secret has been committed, packaged, logged, or saved into workflow history, two distinct issues exist:

1. **Active authority of the credential:** anyone holding a copy can use it until expiration/revocation, depending on type.
2. **Distributed copies of the value:** Git, artifact registries, caches, and backups may still hold the credential after current files are fixed.

**Merely deleting traces does not invalidate the credential.** On suspected exposure, revoking authority and scoping exposure are far more urgent than tidying history.

### 17.1. Responsible Incident Response Workflow

1. **Stop further spread:** block pipelines or releases emitting secrets to artifacts, logs, webhooks, or registries; never copy secrets further while investigating.
2. **Notify owners/security:** classify credential type, environment, permissions, and impact; open an incident/case with a safe ID.
3. **Assess exposure:** where data landed, who had access, whether indexed, forked, mirrored, exported, or backed up.
4. **Revoke/rotate or replace keys** per policy and urgency; for sensitive credentials, assume potential misuse.
5. **Verify consumer cutover:** applications, batch jobs, replicas, and external integrations use new scoped credentials.
6. **Clean copies:** handle Git history, PRs, images/registries/caches, CI logs, workflow history, support tickets, and backups **within system feasibility and retention/legal policies**.
7. **Verify effectiveness and evidence:** old access fails, new artifacts are clean, scanners work, root cause fixed.
8. **Post-incident review:** update templates/APIs/data flows, permissions, tests, and docs to prevent recurrence.

Never publish, email, or paste plaintext credentials into incident reports. Use **access-controlled credential identifiers or finding IDs**, credential type, and minimized evidence.

### 17.2. Different Credentials Require Different Handling

| Type | Evaluation Action on Exposure | Challenges |
| --- | --- | --- |
| API token | Revoke/reissue token, update consumers, check audits | Immediately usable if unexpired |
| Database password | Rotate or swap account/role, check connections and grants | Many consumers/pools or infrequent jobs |
| Cloud access key | Disable/revoke, check activity and IAM permissions | Blast radius can span beyond one service |
| TLS private key | Replace keypair/cert, verify rollout/trust, revoke per process | Multiple endpoints/replicas and client trust |
| Signing key | Depending on impact, plan key rollover, review issued signatures and trust stores | Affects already-signed tokens/artifacts |
| OAuth refresh token | Revoke session/grant and reissue per policy | Token can mint new access tokens |
| Encrypted secret + exposed key | Identify affected ciphertexts, replace key and likely inner secrets | Re-encrypting alone may be insufficient |

Never assume rotation **immediately invalidates every previously issued credential**. Behavior depends on backends, caches, leases, token semantics, and clients; verify reality and choose matching responses.

### 17.3. Cleaning Git History in the Right Order

A workflow may require:

1. Revoke/rotate real credentials before treating Git contents as harmless.
2. Identify commits/branches/tags/PRs/forks/mirrors and distribution reach.
3. Use **history rewrite** tools like `git-filter-repo` or provider-supported workflows **coordinated by the repository owner**.
4. Notify anyone holding clones/branches; rewrites alter commit IDs and impact PRs, CI, signatures, and integrations.
5. Address provider cached views, PR diffs, forks, backups, and copies per policy.
6. Enable guardrails against re-commits; scan repos and controlled copies.

Never force-push a shared repository without coordinating stakeholders. And **never claim a secret is wiped from the Internet/all systems** merely because origin history was rewritten.

### 17.4. Handling Artifacts and CI History

For images/artifacts/logs:

- Identify affected digests/build IDs, registries, releases, caches, runners, and mirrors.
- Revoke credentials, fix the build, and publish verified clean artifacts.
- Halt deployments of affected artifacts; check if running containers hold old credentials.
- Remove or restrict affected artifacts/logs/history per provider permissions and procedures.
- Check caches, test environments, object storage, and backups for copies.
- Verify registry digest/layer and cache lifecycles before claiming cleanup is complete.
- Document places unpurgeable due to retention, audit, or legal holds; mitigate via credential revocation and access restriction.

### 17.5. Workflow History May Not Allow Deleting Individual Events

Some workflow engines use immutable event logs for replay/auditing. When raw credentials are recorded:

1. **Stop the leaking serializer or worker**.
2. **Rotate/revoke** credentials and restrict history viewing rights.
3. Identify affected histories, dead-letter queues, replicas, event consumers, and backups.
4. Apply purge/redaction/retention mechanisms supported and permitted by policy.
5. If single records cannot be deleted, follow incident/retention procedures and record limitations explicitly.
6. Redesign state/history to store identifiers only and never accept values again.

Do not arbitrarily edit historical blobs in ways that break workflow reconciliation or destroy audit evidence. Coordinate across workflow owners, security, and data governance.

## 18. Scenario A: Token Committed to Repo by Scaffolding Template

### 18.1. Hypothetical Context

An HTTP API software template includes a `partner_api_token` form field. When a user creates a service, the template inserts the token into a config file and opens an automated PR. A secret scanner catches it before merge, yet the PR was already pushed to the Git host.

### 18.2. Why "Unmerged PR" Does Not Mean Safe

The token already exists in:

- The remote branch/commit pushed to the host.
- PR diffs, notifications, and bots permitted to read content.
- Hosting system indexes, caches, logs, or replicas.
- Clones/forks pulled by authorized people or automation while the PR existed.

Treat this as a **potential exposure incident**, not a mere code-review nit. Assess/rotate tokens based on risk even though the default branch never received the commit.

### 18.3. Remediation and Root Fix

| Action | Purpose | Evidence |
| --- | --- | --- |
| Isolate PR and stop related sub-pipelines | Stop further replication | Affected builds/jobs halted properly |
| Identify owner/token type and exposure reach | Prioritize response | Metadata-only incident record |
| Rotate/revoke real token | Prevent misuse of exposed copy | Provider confirms old state invalid per semantics |
| Replace template field with logical binding | Stop plaintext input | API/schema rejects raw tokens |
| Fix generated config | Let runtime fetch token itself | Repo holds only aliases/references and tests |
| Coordinate Git/PR history cleanup | Shrink accessible traces | Per repository/provider procedure |
| Re-verify scanners and outputs | Preventive defense | Template + PR tested with safe fixtures |

**Never solve this by adding the file to `.gitignore` while keeping the template password field.** The core defect is the input contract and renderer sending credentials into Git.

### 18.4. Acceptance Criteria

From the next scaffolding onward, developers pick service/credential purpose, the control plane creates bindings, and runtime fetches tokens via identity. **No tokens appear in request history, generated repositories, commit/PR diffs, build logs, or artifacts**. When eligibility conditions are unmet, the workflow returns status and support guidance without asking users to paste tokens over chat.

## 19. Scenario B: Docker Image Deleted `.env`, Yet Credential Remains in Layer

### 19.1. Hypothetical Context

A build job runs `COPY .` from a workspace containing a `.env` file with a real test/access token, then runs `RUN rm .env` and pushes the image to a registry. Scanning the final container filesystem finds no `.env`, yet inspecting layers/caches recovers the data.

### 19.2. What Went Wrong

**Deleting in a later layer does not guarantee wiping earlier layer contents.** Moreover, the credential may have passed through the build context, registry cache, intermediate images, and logs. If the token holds real authority, treat the artifact as potentially secret-bearing rather than shipping it simply because `ls` on the final container omits the file.

### 19.3. Remediation

1. Quarantine affected images/digests/builds and deployed versions by risk level.
2. Revoke/rotate tokens per incident policy.
3. Fix the build context: avoid writing secret files in workspaces or exclude them from context; prefer runtime secrets.
4. If builds must authenticate to private registries, use narrow-scoped build-time secret mounts instead of `ARG`/`ENV`; verify build steps never copy or log them.
5. Rebuild clean images and inspect layers/metadata/artifacts.
6. Handle old registry images, build caches, and replicas per retention.
7. Verify consumers run valid images and credentials.

### 19.4. Completion Evidence

No real credentials exist in inspectable build inputs/outputs, scanners and reviews pass, exposed tokens are handled per policy, apps run with runtime-managed credentials, and no old build keeps shipping unintentionally.

## 20. Scenario C: Provisioning Workflow Persists Password in Job History

### 20.1. Hypothetical Context

An IDP backend provisions a database by profile. The provider API returns **username/password**; the worker puts the raw response into the result object. The workflow engine serializes results automatically for retries. The status UI masks the password on render, yet backend job history and event exports still store plaintext.

### 20.2. Where the Boundary Failed

- **Credential issued** inside a privileged component, yet the **raw value** crossed into workflow history.
- **UI masking** leaves backend persisted history untouched.
- Accounts authorized to debug tasks can inspect raw results without holding secret-manager read permissions.
- Retry queues/event replays can copy credentials into downstream systems.

### 20.3. Redesigning the Contract

| Component | Before | After |
| --- | --- | --- |
| Issuer | Returns raw username/password to workflow state | Handles inside protected boundary; returns operation/binding ID |
| Workflow output | JSON containing provider response | Metadata-only: resource, binding, state |
| Retry | Replays raw response/password | Reconciles status by operation ID |
| UI/API | Receives plaintext and masks | Receives only status and reason codes |
| Audit | Logs detailed request/response | Records principal/action/policy/outcome without values |
| Verification | Marks issue as success | Workload connects via authorized identity with verified check |

### 20.4. When Data Has Already Been Saved

Assess who has access to task history, retry/DLQ, backups, and exports; rotate potentially exposed credentials; apply policy-compliant redaction/purging; and assess replay impact. Never manually delete critical records without checking workflow consistency. To prevent regression, add **contract tests** failing builds if task output schemas contain raw secret fields, plus an integration test using a synthetic canary.

### 20.5. Impact on Developer Experience

After fixing, developers still receive:

- Current request state.
- Whether the binding is configured, awaiting permissions, or accessible.
- On error, `reason_code` and accountable owner.
- Endpoint/database connectivity verification path.
- Evidenced completion outcome.

They **do not need** passwords in status output for a great experience. That is the boundary between a true self-service IDP and a system broadcasting secrets across channels.

## 21. Terminal, CLI, and Command History on Developer Machines

A golden path CLI helps power users. Yet if the CLI requires entering tokens on the command line, secrets can leak **before** reaching the secret store: in shell history, terminal recordings, process arguments, command runner logs, or example docs.

### 21.1. Actions That Easily Leave Traces

| Input Method | Risk | Design Direction |
| --- | --- | --- |
| Pass token directly via CLI flag | Shell history / process list / logs may capture | Use identity-based login or secret references |
| Put token in URL | Browser history, access logs, shell history | Never place bearer credentials in URLs |
| Export token as long-lived env var | Child processes / debug / dumps can access | Tight scope / short TTL; unset after use; prefer identity |
| Paste token in local file and commit | Git and backups | Guide fetching sandbox credentials via safe mechanisms |
| Screenshot debug commands | Tickets/chat preserve values | Share only statuses, error codes, and metadata |
| Enable shell trace | Commands printed with arguments | Keep secrets out of commands; disable trace around sensitive steps |
| Include credentials in copy-paste docs | Readers reuse or commit them | Use inert placeholders only; show how to create references |

### 21.2. Intent-Based CLI Example

Self-service usage **can** look like:

~~~text
idp resource request database
  --service orders-api
  --environment staging
  --profile standard-small
  --credential-purpose database-write
  --binding-alias orders-db-writer
~~~

This is **illustrative syntax**, not a real CLI. The lesson is **parameters contain zero passwords or tokens**. The CLI uses SSO or workload identity to submit requests; the backend authenticates and returns a request ID and status.

When the CLI must interact with specialized resources outside standard self-service, never instruct users to "pass `--password` and save it in history." Route them to a dedicated flow with scope/authorization/TTL and no value logging.

## 22. Measuring Results and Operating Guardrails

A platform team should never report "secret scanner installed" as proof of safety. Measure **whether users finish their jobs, whether secrets enter improper storage surfaces, and how quickly risks are remediated**.

### 22.1. Suggested Metrics

| Goal | Metric | Notes |
| --- | --- | --- |
| Golden paths collect no plaintext | % of templates/APIs using **reference-only contracts** in scope | Verify from schemas and outputs, not docs alone |
| Prevent Git leaks | Valid findings blocked pre-push/pre-merge | Separate false positives; zero findings ≠ absolute safety |
| Prevent artifact leaks | % of artifacts/images checked under policy pre-publish | Must cover layers/caches/metadata in scope |
| Clean job history | % of workflow types with **metadata-only state/output** | Backed by schemas and contract tests |
| Rapid containment on leak | Time to revoke/contain by credential type and risk | Requires no plaintext recording to compute |
| Usable at runtime | % of in-scope bindings reaching `access_verified` | Never treat `configured` as complete |
| True self-service | % of eligible cases finishing without manual secret handoffs | Distinguish valid support from out-of-band workarounds |
| Complete rotations | % of rotations consumer-verified before deadline | Do not count issued versions alone |
| Credential debt | Unowned, orphan, overdue secrets/bindings | Never auto-revoke production by age without dependency checks |
| Operational load | Secret-related tickets/cases and support hours | Never cut tickets by closing support channels |

### 22.2. Separating Policy Enforcement from Experience

A request rejected for containing a raw password in template inputs shows a **working guardrail**, not **task completion**. The IDP must return the reason and next step, such as "select managed secret binding." If users do not understand how to proceed, security worked yet UX failed.

A database provisioning case completes only when the workload uses the resource with proper permissions, catalog/status match reality, and no credentials entered improper stores. Measure **time to verified usability**, not just backend password creation time.

### 22.3. Avoid Arbitrary Targets

Build baselines from comparable job types, environments, and permission tiers. Distinguish:

- Eligible, out-of-scope, policy-denied, technical-failure, abandoned, and still-open cases.
- Before/after template or credential-delivery changes.
- Scanner false positives and false negatives.
- Incident detection time and time to verify old credentials were invalidated.

A "0 secret findings" target is easily gamed by **not scanning**. Report both **test/scan coverage and guardrail effectiveness**, backed by authorized case reviews.

### 22.4. Distinguishing SLIs, SLOs, and Acceptance Criteria

- **Acceptance criterion:** a job produces a usable outcome with no improperly persisted secrets in tested scope.
- **SLI:** proportion of eligible jobs achieving outcome or resource provisioning latency, per measurement definition.
- **SLO:** internal target for an SLI over a clear window, grounded in baselines and criticality.
- **Guardrail:** non-negotiable condition such as zero unauthorized access and zero plaintext in Git/images/history.

Never "trade off" a hard guardrail violation for faster pipelines. SLAs, where applicable, are formal inter-party service agreements; do not call every KPI an SLA.

## 23. Workshop Exercise: Designing a Secret-Free Golden Path

### 23.1. Scenario

An organization is building an IDP for three groups:

**Group A** wants to create a staging HTTP API with PostgreSQL using software templates, the service catalog, and CI/CD.

**Group B** owns a legacy production service; a partner token currently sits in CI variables and once appeared in Git history. The team wants to onboard into the catalog and migrate to the secret manager.

**Group C** maintains a container build pipeline passing private package registry credentials via Docker build `ARG`.

All teams want self-service and fewer tickets, yet the platform must guarantee **no secret values stored in templates, Git, artifacts, or workflow history**.

### 23.2. Task A — Map the Data Paths

For each group, diagram or describe:

1. What is the secret, and who genuinely needs to **use** its value?
2. Which components currently receive plaintext?
3. Which systems can **store, index, cache, back up, or export** that data?
4. What read permissions does each component hold, and are they broader than the secret manager's?
5. Where can plaintext be replaced with intent/references?
6. Which points require tests proving credentials are never returned or serialized?
7. On failure, which reason codes will users see instead of raw values?

### 23.3. Task B — Write Template and Workflow Contracts

Fill in the table:

| Component | Allowed Inputs | Allowed Outputs | Forbidden Data |
| --- | --- | --- | --- |
| Template form | ... | ... | Passwords/tokens/private keys |
| Template renderer | ... | ... | Configs containing credentials |
| Git/PR | ... | ... | Literal secrets and signed URLs |
| CI job | ... | ... | Raw tokens in outputs/logs/caches |
| Build artifact | ... | ... | Secrets in layers/packages/metadata |
| Provisioning task | ... | ... | Provider credential responses in history |
| Catalog/status API | ... | ... | Raw secret values |
| Runtime integration | ... | ... | Exporting values outside scope |

For each row, list **owner, verification method, and response on violation**.

### 23.4. Task C — Design Three Negative Tests

1. **Forbidden field:** submit a synthetic marker via an unapproved `raw_password` field. The API must never log or persist it in history.
2. **Artifact contamination:** place a non-authenticating fixture file outside allowed build context paths; verify exported artifacts/images/caches lack the marker.
3. **Workflow provider response:** mock a provider returning a synthetic credential; verify task history, status API, and events contain metadata only.

Add a permission check: anyone knowing a secret binding ID without a valid workload identity **cannot read the value**, even with catalog or CI job visibility.

### 23.5. Task D — Handle a Hypothetical Incident

Suppose a production token is discovered in a commit from three weeks ago. Plan how to:

- Classify the token and its permission scope.
- Identify where it may have replicated: branches/tags/PRs/clones, builds, logs, artifacts, backups.
- Coordinate **revocation/rotation** and consumer updates.
- Coordinate Git history cleanup with the repo owner; avoid reckless force-pushes.
- Inspect artifacts/CI history and handle per retention/policy.
- Fix templates/pipelines/data flows and add regression tests.
- Present risk-reduction evidence **without putting real tokens** into reports.

No real credentials or live production interaction are needed to complete this exercise.

### 23.6. Design Decision Template

~~~yaml
# Workshop template; not a production configuration.
decision_id: no-secrets-in-build-or-history
scope:
  service: orders-api
  environment: staging
data_contracts:
  template_inputs: [service_id, owner_group, resource_profile, binding_alias]
  workflow_history: [case_id, operation_id, state, reason_code]
  catalog: [service_id, owner_group, binding_alias, lifecycle_status]
forbidden:
  - plaintext_password
  - access_token
  - private_key
  - credentialed_url
  - raw_provider_response
boundaries:
  secret_value_owner: approved_secret_manager
  consumer: authorized_workload_identity
  build_artifact_contains_credential: false
verification:
  - input_schema_rejects_raw_secrets
  - generated_repository_scanned
  - image_and_artifacts_checked
  - workflow_history_metadata_only
  - runtime_access_verified
  - unauthorized_read_denied
responsibilities:
  template_owner: platform-developer-experience
  security_policy_owner: security-platform
  runtime_owner: orders-team
status: proposed_for_pilot
~~~

### 23.7. Self-Check Questions

1. Why does deleting a password from a file in a new commit fail to eliminate risk from older commits?
2. What can `.gitignore` protect against, and what can it not protect against?
3. Why can an unmerged PR still expose a token?
4. Does Docker `RUN rm` erase secret contents `COPY`ed into an earlier layer?
5. Why is using `ARG`/`ENV` for build secrets risky?
6. What do build-time secret mounts solve, and what do they **not** solve?
7. Why is a password-free final image insufficient to conclude a build is clean?
8. What risks arise from encrypted secrets in Git if keys or controllers are over-privileged?
9. How can workflow history keep credentials even when the status page shows asterisks?
10. Why should task retries use operation IDs instead of replaying saved passwords?
11. May a log with encrypted storage record raw bearer tokens? Why or why not?
12. When a committed credential is discovered, what is the priority order between rotate/revoke and history rewrite?
13. Why can cleaning origin never guarantee every fork, clone, and backup is purged?
14. Can self-service succeed without developers ever viewing plaintext?
15. How do you know components are sufficiently tested to claim the outcome without relying on a single scanner?

## 24. Common Mistakes and Corrections

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Software template asks users to paste passwords | Plaintext enters forms, job payloads, renderers | Accept intent and managed bindings only |
| Template writes credentials into generated repo | Secrets enter commits/PRs/clones | Generate references; runtime fetches via identity |
| Treating `.gitignore` as complete protection | Fails on tracked files and history | Schema checks, scanners, reviews, incident workflows |
| Deleting token line in new commit and calling it done | Old commits/forks/indexes still hold token | Rotate/revoke and assess all copies |
| Uncoordinated force-push history rewrites | Breaks PRs/CI/clones while forks/caches stay | Coordinate repo owner and provider per plan |
| Committing Kubernetes Secret `data` in Base64 | Easily decoded by repo readers | Reference-only or approved encrypted workflow |
| Trusting ciphertext in Git unconditionally | Decryption keys/controllers can leak or be abused | IAM, key rotation, scope, decryption boundaries |
| `COPY .` then deleting `.env` in next layer | Secrets remain in earlier layer | Exclude secrets from build context from the start |
| Passing tokens via Docker `ARG`/`ENV` | Can leak in image/history/provenance/logs | Runtime injection or controlled build secret mounts |
| Using build secret mounts while step prints token | Secret still leaks into logs/artifacts | Inspect scripts, builder permissions, and outputs |
| Scanning only final image filesystem | Misses layers, caches, side artifacts | Inspect full build graph and scoped outputs |
| Signing artifacts with keys embedded in repo/image | Private key distributed broadly | KMS/HSM/signing service or scoped identity |
| Writing tokens into CI job outputs | Secrets spread to logs and downstream jobs | Pass references, operation IDs, statuses |
| Printing full environment on failure | Leaks CI and runtime secrets | Structured diagnostics, reason codes, correlation IDs |
| Using unisolated shared runners | Subsequent jobs read leftover workspaces/caches | Isolation, cleanup, TTL, and cache policies |
| Workflow state stores raw provider responses | Leaks secrets in retries/history/backups | Metadata-only outputs; separate secret boundary |
| UI masks passwords while API returns plaintext | Clients/network still receive secrets | Remove values from API schemas/serialization |
| Saving raw requests for approvals | Reviewers/history receive credentials | Snapshot target/action/scope/impact without values |
| Replaying old credentials from history | Uses revoked/expired versions, increases risk | Retry by operation ID and verify current policy |
| Passing tokens in URLs/CLI flags | Leaks via history, logs, process lists | Identity logins, references, short-lived access |
| Putting raw exceptions/HTTP headers in traces | Spreads tokens to observability | Field allowlists and redaction at source |
| Secret scanner comments exact offending line | Alert itself creates another copy | Finding ID, scoped location, zero plaintext |
| Disabling scanner over false positives | Drops guardrails and builds security debt | Owner-approved, scoped, time-bound exception review |
| Deleting artifact tags and assuming purged | Digests/layers/replicas/caches may remain | Manage retention and inspect registry lifecycle |
| Only deleting secrets from Git after leak | Credentials remain active | Prioritize revoke/rotate and usage investigation |
| Asking devs for passwords in tickets to debug | Secrets enter broad-audience support systems | Reason codes, binding IDs, authorized audit links |
| Treating HTTP 202 / provisioned as task success | Resource not yet usable | Verify workload access and end-to-end outcome |

These mistakes share one root cause: **placing secret values into systems meant only for metadata**, then trying to contain the fallout with masking, deletion, or view restrictions. The better design is **never creating that data path**.

## 25. Acceptance Checklist Before Opening a Golden Path to Multiple Teams

### 25.1. Template and Self-Service API Contracts

- [ ] Templates **never require** plaintext passwords, tokens, private keys, or credential-bearing URLs on standard paths.
- [ ] Input schemas allowlist intent, service ID, owner, resource profile, and logical reference fields.
- [ ] Extra/unknown fields that could carry secrets are rejected or confined to separate safe boundaries.
- [ ] Engines never serialize raw secrets into request history, events, retry payloads, or approval records.
- [ ] Generated repositories contain only non-sensitive configs and non-authoritative references.
- [ ] Template owners, versions, and change review processes are defined.
- [ ] Outputs are checked before commit/PR creation; failures never print credentials in alerts.

### 25.2. Git and GitOps

- [ ] Local development guides never rely on committed production credentials.
- [ ] Sample files contain inert placeholders only, zero real secrets.
- [ ] Pre-push/PR or server-side checks exist where supported, with governed exceptions.
- [ ] Scanners cover new files, diffs, and required history scope.
- [ ] Neither `.gitignore` nor unmerged PRs are treated as proof against exposure.
- [ ] GitOps references are not bearer tokens; encrypted workflows enforce key access/rotation policies.
- [ ] Runbooks exist for credentials in commits, branches/tags, PRs, forks/clones, and caches.
- [ ] History rewrites are coordinated, never unplanned force-pushes.

### 25.3. Builds, Artifacts, and Registries

- [ ] Secrets are excluded from build contexts or scoped out before reaching builders.
- [ ] Docker `ARG`/`ENV` are not used to pass build/runtime credentials by default.
- [ ] Where build-time secrets are needed, dedicated mechanisms and tight step/runner rights are used.
- [ ] Secrets are never `COPY`ed into one layer and merely deleted in a later layer.
- [ ] Artifacts/packages, OCI images, layers, and metadata are checked within defined scope.
- [ ] Test logs, source maps, Helm charts, SBOMs/provenance, and debug bundles contain no secrets.
- [ ] Caches enforce appropriate scoping/retention and are never shared across mismatched trust domains.
- [ ] Artifact publish/pull/sign permissions are scoped by repo/job/environment.
- [ ] Procedures exist to quarantine and replace artifacts if secrets are accidentally bundled.

### 25.4. CI/CD, Workflow History, and Observability

- [ ] CI jobs receive job-scoped short-lived permissions/tokens, never shared admin tokens.
- [ ] Credentials are never passed via command lines, job outputs, URLs, or shell traces.
- [ ] Runners, workspaces, caches, and artifacts are controlled and properly cleaned up.
- [ ] Logs, metrics, traces, and exceptions constrain fields at source; masking is supplementary.
- [ ] Workflow step outputs are metadata-only, with no raw provider responses carrying credentials.
- [ ] Retries/dead-letter/replays never store or reuse old secret values.
- [ ] Status APIs, events/webhooks, approvals, and audits never return raw credentials.
- [ ] Separate authorization governs viewing job history, never treating request IDs as bearer credentials.
- [ ] Support workflows take case/correlation IDs and reason codes, never asking for passwords.
- [ ] Retention and historical remediation processes exist when stored credentials are discovered.

### 25.5. Runtime, Verification, and Incident Response

- [ ] Secret manager/PKI/KMS manages values, versions, rotation, and revocation under authorization.
- [ ] Runtime workload identities are authenticated; knowing a reference never suffices to read credentials.
- [ ] Delivery mechanisms fit applications with reload/refresh/TTL and outage handling.
- [ ] No fallback path writes plaintext into Git, images, or the catalog.
- [ ] Completion criteria require **consumers actually using credentials under policy**, not just binding creation.
- [ ] Negative authorization tests cover mismatched principals/scopes and policy denials.
- [ ] Synthetic canary tests span templates, repos, artifacts, CI logs, workflow history, catalog, and events.
- [ ] Real secrets are never used in unit/integration tests or workshop documentation.
- [ ] Revoke/rotate workflows, blast-radius scoping, and consumer checks exist for leaks.
- [ ] Owners are assigned for Git/CI/artifact/workflow/secret-store remediation.
- [ ] Incident records hold minimized evidence, never plaintext.
- [ ] Metrics track verified completion, scanner coverage, findings, time-to-revoke, and support load.
- [ ] Pilot halt criteria exist if leaks, policy bypasses, or severe errors occur.

## 26. Applied Conclusion

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, a golden path for creating services and provisioning resources succeeds only when developers can **complete their jobs without transporting secrets** through templates, Git, images, artifacts, CI/CD, or task history. The **service catalog** describes metadata and ownership; the **self-service API** receives intent, enforces policy, and tracks status; the **secret manager/PKI** manages values; and **runtime integration** delivers credentials to workloads with verified identity and permissions.

Risk does not end when a file is deleted or a log is masked. Git retains history and copies; container images retain layers/caches; artifact registries retain digests/replicas; workflow engines retain event/retry history; support systems retain tickets and exports. Design **plaintext out of those systems from the start**, then verify with schemas, scanning, negative tests, audits, and live outcome observation.

When an incident does happen, prioritize **stopping spread, assessing and revoking/rotating credentials, verifying consumers, addressing history where feasible, and fixing root causes**. A trustworthy IDP not only makes developers faster, it helps organizations **cut secret copies, narrow access, and govern the full service lifecycle safely**.
