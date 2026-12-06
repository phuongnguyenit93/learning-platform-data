# Preventing Secrets from Appearing in Git, Logs, Rendered Manifests, and Diagnostics

> **Chapter:** Secret  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Designing Kubernetes Secret management flows so credentials **never enter Git, pipeline logs, rendered manifests, diagnostic tools, or incident evidence**.

Kubernetes orchestrates applications from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling according to **desired state**. Yet a healthy Deployment does not mean its authentication data is safe. A token committed to Git and passed through Helm can travel across **commit history, CI logs, rendered manifests, the Kubernetes API, application logs, and incident tickets**. Even a single leak along that path allows credentials to be copied and outlive the Pods using them.

This lesson focuses on **preventing secrets from appearing on unauthorized surfaces** and **investigating incidents without spreading credentials yourself**. All illustrative values in this lesson are placeholders or dummy lab strings, **not valid passwords, tokens, or keys**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Kubernetes Secrets** from **ConfigMaps**, understanding that base64 `data` **is not encryption** and Secrets still require access, storage, and lifecycle controls.
2. List leak paths across Git, Git history, commits/PRs, build artifacts, CI logs, Helm/Kustomize renders, `kubectl`, applications, audit logs, dumps, and diagnostic bundles.
3. Design manifests containing only **Secret names and key names**—never real passwords/tokens in YAML, Helm values, or shared outputs.
4. Establish layered controls: out-of-repository secret storage, pre-commit and CI secret scanning, log/artifact restrictions, RBAC, and code reviews.
5. Supply Secrets to Pods via `secretKeyRef` or volumes without printing values to stdout/stderr or logs.
6. Explain the distinct risks of environment variables, file mounts, `subPath`, debug/`exec` commands, CI debug mode, and `RequestResponse` audit logging.
7. Apply diagnostic runbooks displaying only **metadata, status, key names, and needed error codes**, never exposing `Secret.data`.
8. Simulate leak detection and incident response: **revoking/rotating credentials, isolating exposure sources, scoping blast radius, cleaning history when appropriate, and verifying app recovery**.

## 1. Threat Model: Where Can a Secret Travel?

Suppose `payments-api` uses a token to call a payment gateway. You want to deliver the token to the container while ensuring **the token value never appears** in any of the following places:

- **Git repositories:** YAML files, `values.yaml`, `.env`, scripts, test fixtures, commits, branches, tags, pull requests, or Git history.
- **Build/CI:** stdout/stderr, step logs, debug traces, job environments, caches, artifacts, test reports.
- **Rendered manifests:** `helm template` output, `helm install/upgrade --dry-run --debug`, GitOps/IaC templates, or JSON/YAML exported by apps.
- **Kubernetes diagnostics:** `kubectl get secret -o yaml/json`, `kubectl exec ... env`, `printenv`, `set -x`, support bundles, audit logs, and tool-specific events/annotations.
- **Runtime:** application logs, exceptions, HTTP request/response bodies, stack traces, process environments, crash dumps, profilers, host files, and container filesystems.
- **Sharing channels:** tickets, chat, emails, screenshots, monitoring systems, pastes into AI tools, shell history, and clipboards.

~~~mermaid
flowchart TD
    SRC["Credential source: secret manager / issuing system"] --> CI["CI/CD and GitOps"]
    CI --> R["Rendered manifests / release artifacts"]
    R --> API["Kubernetes API / Secret"]
    API --> POD["Pod: env or volume"]
    POD --> APP["Application consumes credential"]
    CI -. "Leak risk" .-> LOG["Logs / artifacts / PRs"]
    R -. "Leak risk" .-> LOG
    API -. "Leak risk" .-> DIAG["kubectl / audit / support bundles"]
    POD -. "Leak risk" .-> DIAG
    APP -. "Leak risk" .-> LOG
~~~

Secure design ensures the **authorized path** between the secret manager, Kubernetes, and the application works reliably, while side channels into Git, logs, public renders, and diagnostics are **blocked or minimized**.

### 1.1. What Counts as a "Secret"?

| Data Type | Examples | If Exposed |
| --- | --- | --- |
| Service access credentials | API tokens, OAuth client secrets, access keys | Can be used to call APIs or impersonate services |
| Connection passwords | Database passwords, broker credentials | Enables unauthorized data access or mutations |
| Private cryptographic keys | TLS private keys, signing keys | Enables identity/signature spoofing or decryption in context |
| Short-lived tokens | ServiceAccount tokens, session tokens | Valid while unexpired; short TTL alone does not make exposure harmless |
| Connection strings | `postgres://user:password@host/db` | Embeds passwords even when the field is named a URL |
| Auth headers | `Authorization`, `Cookie`, `X-API-Key` | Allows replaying sessions or permissions |
| Recovery material | Backup encryption keys, recovery codes, webhook signing secrets | Loss of control/recovery or signature forgery |

**Classify by content and impact**, not filename. `application.properties`, `values.yaml`, or `LOGGING_URL` can easily contain tokens or passwords.

### 1.2. The Four-Boundary Model

1. **Source-control boundary:** who can inspect commits/PRs and all repository clones?
2. **Build boundary:** who can view CI job logs, artifacts, caches, and runners?
3. **Cluster boundary:** who can read Secrets via the API or create Pods that mount Secrets?
4. **Diagnostic boundary:** who can download support bundles, view logs, traces, dumps, and read tickets?

A secure secret origin **does not make the remaining boundaries safe automatically**. For instance, fetching a credential cleanly from a cloud secret manager only to echo it into a CI log is still a leak.

## 2. A Kubernetes Secret Is an API Object, Not an "Impenetrable Vault"

A Kubernetes Secret is a namespaced object holding data for Pods. Structural example—**for schema recognition only**, containing no real info:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-runtime-credentials
  namespace: demo
type: Opaque
data:
  client-token: <BASE64_VALUE_NOT_FOR_GIT>
~~~

**Do not apply the YAML snippet above**: `<BASE64_VALUE_NOT_FOR_GIT>` is an invalid placeholder. Replacing it with a real base64-encoded token and committing it creates an exposure incident.

### 2.1. Base64 `data` Is Encoding, Not Encryption

Kubernetes Secrets can use:

- `data`: byte values represented as **base64** in API YAML/JSON.
- `stringData`: accepts plaintext strings on create/update and converts them into `data` server-side; unsuitable for holding real secrets in manifests committed to Git.
- `type`: format/intent, such as `Opaque`, `kubernetes.io/tls`, or specialized credential types.

**Base64 is trivially reversible.** Anyone allowed to read `data` can decode it. Naming an object `Secret` does not mean it is encrypted across every storage or export surface.

### 2.2. Mandatory Protections to Evaluate

| Protection Layer | What to Do | Limitations |
| --- | --- | --- |
| Kubernetes RBAC | Restrict `get/list/watch secrets` and Pod create/patch rights that access Secrets | Misconfigured RBAC or compromised workloads can still expose values |
| Encryption at rest | Configure encryption for Secret data in etcd or supported KMS | Does not block authorized API callers or app log leaks |
| TLS/API access | Secure client–API server and kubelet traffic per config | Does not protect stdout or pipeline artifacts |
| Namespace separation | Isolate environments and admin scopes | Namespaces do not block `cluster-admin` privileges |
| Workload least privilege | Mount only required keys, ServiceAccounts/tokens, and capabilities | Containers receiving credentials can still read and use them |
| Rotation & expiration | Short-lived tokens, minimal scopes, timely revocation | Rotating without updating apps causes outages |
| Secret scanners | Catch leaks in Git/CI | Cannot guarantee detection of every format or copy |
| Log/artifact policies | Never log values; restrict read access and retention | Pattern-based redaction can miss encoded or transformed variants |

### 2.3. Pod Creation Rights Are Also a Path to Secrets

Suppose a user lacks `get secrets` via the API, yet can **create Pods** in the namespace holding the Secret. Depending on admission policies and other permissions, they can launch a Pod **mounting the Secret** and read it from inside the container.

Therefore:

- Never check only `kubectl auth can-i get secrets`.
- Also inspect permissions to create/edit Pods, Deployments, Jobs, debug/`exec`, and ServiceAccounts in the namespace.
- Apply admission policies, namespace isolation, workload identities, and tight RBAC.
- Restrict shell/`exec` access into Pods holding credentials.

**RBAC `get secrets = no` does not mean "Secret data cannot be accessed under any circumstances."**

## 3. Stopping Secrets at Git and Commit History

### 3.1. Never Commit Plaintext Credentials—Even to Private Repos

Anti-patterns to avoid:

~~~yaml
# ANTI-PATTERN: illustrated with dummy values, DO NOT use real ones.
database:
  user: demo-user
  password: TRAINING_PLACEHOLDER_NOT_A_PASSWORD
~~~

~~~dotenv
# ANTI-PATTERN: dummy learning value only.
PAYMENT_TOKEN=TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

~~~yaml
# ANTI-PATTERN if placeholder is replaced with real base64 and committed.
apiVersion: v1
kind: Secret
metadata:
  name: credentials
type: Opaque
data:
  api-token: BASE64_TRAINING_PLACEHOLDER
~~~

Even when a repository is private:

- Anyone with read access can clone and retain copies.
- Pull requests, forks, mirrors, backups, and CI runners multiply copies.
- Secrets persist in **Git history** even after deleting lines in newer commits.
- Earlier builds, caches, and artifacts do not vanish automatically.

**Any committed credential must be assumed compromised.** Deleting the line in a follow-up commit is never enough.

### 3.2. `.gitignore` Blocks Some New Files, Not Already-Tracked Files

Reference rules:

~~~gitignore
# Local development only — adjust to match repository layout.
.env
.env.*
!.env.example
*.pem
*.p12
*.pfx
local-secrets/
private-values.yaml
~~~

**Limitations:**

- `.gitignore` **does not stop secrets committed inside non-ignored files** such as `values.yaml` or `deployment.yaml`.
- Files already tracked by Git remain tracked even after adding an ignore rule.
- Some certificate/keystore files might be valid fixtures; review rules so legitimate files aren't blindly hidden.
- `git add -f` can bypass ignore rules deliberately.
- Ignoring files does not scan code, comments, test logs, or generated files for tokens.

Thus **`.gitignore` is only one layer**, not a Secret security strategy.

### 3.3. Commit References Only, Never Values

Safer Deployment manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: example.invalid/payments-api:v1
          env:
            - name: PAYMENT_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: payments-runtime-credentials
                  key: client-token
                  optional: false
~~~

`example.invalid/payments-api:v1` is a **dummy illustrative image**; do not apply directly. Only the **Secret name and key name** live in Git—zero tokens. A separate Secret-provisioning workflow creates `payments-runtime-credentials` in the right namespace before the app starts.

**Key names and metadata can still hint at system internals**, so review them per organizational policy, though the risk is far lower than embedding real credentials.

### 3.4. Proper `.env.example` Templates

Committable example files should contain only **variable names and non-functional placeholders**:

~~~dotenv
# .env.example — contains no active credentials.
PAYMENT_API_TOKEN=REPLACE_WITH_LOCAL_DEV_VALUE
PAYMENT_API_ENDPOINT=https://sandbox.example.invalid
LOG_LEVEL=info
~~~

**Never place active test secrets** in `.env.example` just because they are labeled "test." If a sandbox account can touch real data or payment flows, its credentials still require protection.

### 3.5. Layered Secret Scanning

A reliable pipeline uses:

| Check Layer | Purpose | Limitations |
| --- | --- | --- |
| Editor/IDE or pre-commit | Catch files, key strings, private keys before committing | Users can skip local hooks |
| Pre-push | Scan diffs/commits before pushing | Misses older secrets already in history |
| CI on pull requests | Block merges matching secret/token patterns | Scanner logs and artifacts also need protection |
| Server-side/repo push protection | Block pushes containing secrets at the Git server | May not recognize every token format |
| Full Git history scan | Hunt secrets leaked in older commits | Generates false positives; scanners don't know all formats |
| Provider/token monitoring | Detect anomalous credential use and aid revocation | Effective only if the provider emits telemetry/alerts |

Teams commonly use **Gitleaks**, **TruffleHog**, or native Git platform secret scanning. Verify tool versions, token verification settings, runner rights, and rulesets; never treat **0 findings** as proof a repo is completely secret-free.

**Important:** Scanner outputs sometimes include **snippets of matched values**. Never print full matches to public CI logs. Configure **redaction**, tight report permissions, short retention, and private triage workflows.

### 3.6. Inspecting Filenames and Staged Changes Without Exposing Contents

Read-only commands inside repositories you own:

~~~bash
# Check which files are staged for commit without printing secret contents.
git diff --cached --name-only

# Check which files are currently tracked, including potentially sensitive ones.
git ls-files

# Check status without printing file contents.
git status --short
~~~

Avoid putting a **full `git diff`** of a suspected secret-containing file onto shared screens or tickets. If content inspection is needed, run a redacting scanner inside an authorized environment and share metadata-only reports.

### 3.7. What If It Was Already Committed?

**Never just delete the line and push a new commit.** Prioritize:

1. Report the incident via internal security channels, limiting who sees the value.
2. **Revoke or rotate the credential immediately** at the issuing authority; issue a new least-privilege credential.
3. Audit for unauthorized usage during the exposure window.
4. Trace all copies: commits, branches/tags, forks, PRs, CI caches, artifacts, logs, and mirrors.
5. After containment, evaluate **history rewriting** or content purging per repo policy; coordinate with admins and cloners because rewriting history disrupts everyone.
6. Verify the secret is no longer used by pipelines/apps and no other leak paths remain.

Even after a successful Git history rewrite, **you cannot guarantee** all external clones, caches, screenshots, or logs were erased. **Revocation/rotation is what protects access**, not history cleanup.

## 4. Keeping Credentials Out of Application Logs and CI/CD Logs

### 4.1. Never Log Requests/Responses Containing Credentials

Fields frequently logged by mistake:

- HTTP `Authorization`, `Cookie`, `Set-Cookie`, and `X-API-Key`.
- Query parameters like `access_token`, `api_key`, `signature`, `password`.
- Request bodies with `password`, `refresh_token`, `client_secret`.
- Database URLs containing usernames/passwords.
- HTTP client exceptions dumping full headers/bodies.
- JWTs, bearer tokens, OAuth authorization codes, signing material.
- Environment dumps on application startup or error crashes.

**Unsafe log example (using dummy placeholders):**

~~~text
ERROR payment failed
authorization=Bearer TRAINING_PLACEHOLDER_NOT_A_TOKEN
databaseUrl=postgres://demo:TRAINING_PLACEHOLDER@db.invalid/payments
~~~

**Structured, minimal safe log example:**

~~~json
{
  "level": "error",
  "event": "payment_upstream_request_failed",
  "trace_id": "trace-demo-001",
  "http_status": 503,
  "upstream": "payment-provider",
  "error_code": "UPSTREAM_UNAVAILABLE",
  "credential_present": true,
  "credential_value": "[REDACTED]"
}
~~~

Safe logs capture **event type, status, correlation ID, timestamp, app version, and technical reason**, never raw credentials.

### 4.2. Prefer Allowlists When Logging

Two common approaches:

- **Denylist/redaction:** build full logs and scrub sensitive field names. Risk: missing newly named fields, encoded/transformed strings, or credentials embedded in URLs or blobs.
- **Allowlist:** emit logs constructed strictly from **explicitly approved safe fields**. This is far stronger for API auth, request bodies, exceptions, and payment systems.

Recommendations:

1. Include only pre-classified safe fields in log events.
2. Never call `toString()` on entire request/response/config objects if they can hold credentials.
3. Never run HTTP debug middleware dumping full headers/bodies in production.
4. Never log container environment variables, even on startup crashes.
5. Test redaction using dedicated **dummy strings**, never real tokens.
6. Separate read permissions for production logs, limit retention, and audit exports.

### 4.3. Shell Debugging Can Print Secrets into CI Logs

**Anti-pattern:**

~~~bash
# Never run with real secrets:
# set -x
# curl -H "Authorization: Bearer $PAYMENT_TOKEN" https://api.example.invalid/...
# env
# printenv
~~~

With `set -x` (xtrace) enabled, the shell prints commands **after variable expansion**, exposing tokens in logs. Commands passing secrets as arguments can also be observed via process inspection or CI step metadata.

**Never assume `set +x` afterward cleans it up**: the value may already be written to output. Better practices:

- Never enable xtrace around credential-handling steps.
- Pass secrets via file descriptors, stdin, or native client/SDK flows to keep them off command lines, while also controlling temp file paths and client request logging.
- Separate secret-fetching steps from ordinary build/test steps under least privilege.
- Never enable verbose raw HTTP body/header logging in CLI clients.
- Never export secrets into CI job output variables or persisted summaries.

### 4.4. CI Masking Is Not an Absolute Shield

CI platforms let you mark values as secret to mask them in logs, yet masking has limits:

- Tokens can be split, URL-encoded, or base64-encoded and printed in transformed form.
- Some tools print values in stack traces/exceptions before filters match.
- Secrets can appear in artifacts, caches, or build files **outside log streams**.
- Untrusted PR pipelines can manipulate steps or try exfiltrating secrets.
- Values not explicitly registered with the masking mechanism can slip through.

**The better rule is never printing values to output in the first place**, using masking strictly as a backup defense.

### 4.5. Secrets and the CI Environment

A secure model:

| Concern | Recommended Control |
| --- | --- |
| PRs from untrusted sources | Never pass production credentials into PR-triggered jobs |
| Image builds | Never bake secrets into Dockerfile `ARG`/`ENV` or image layers/caches; use build-tool secret mounts when needed |
| Deploy jobs | Separate deployment rights; fetch credentials just-in-time with short lifetimes |
| Registry authentication | Use short-lived identities / OIDC workload identity where supported |
| Helm/template renders | Never send rendered Secrets to stdout/logs or public artifacts |
| CI artifacts | Store only non-sensitive outputs; restrict access and retention |
| Debugging/re-runs | Disallow verbose env dumps; restrict who can re-run jobs with secret access |
| Runners | Use trusted, isolated runners; wipe workspaces per policy |

### 4.6. Kubernetes Pod Logs Are Also a Leak Path

When an app logs Secrets to stdout/stderr, running:

~~~bash
kubectl -n demo logs deployment/payments-api
~~~

can **re-spread** the secret to terminals, log aggregators, and session recordings. Application logger hygiene must be the **default**, rather than relying on telling SREs "don't run `kubectl logs`."

When logs are suspected of containing a token, restrict access to authorized responders, never paste raw logs into issues, and **redact before sharing** while checking whether centralized log storage was exposed.

## 5. Keeping Secrets Out of Rendered Manifests

### 5.1. Source Manifests and Rendered Manifests Are Distinct Surfaces

Suppose Git contains:

~~~yaml
api:
  image:
    repository: example.invalid/payments-api
    tag: "1.0.0"
  existingSecret: payments-runtime-credentials
~~~

When the chart references `existingSecret`, the rendered Deployment contains only the name:

~~~yaml
env:
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
~~~

**This is a good pattern:** neither Git nor the rendered Deployment **carries token values**. The Secret is created and managed via a separate workflow.

Conversely, if a chart accepts values like:

~~~yaml
# ANTI-PATTERN — dummy illustrative placeholder.
api:
  token: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

and a template generates:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-runtime-credentials
stringData:
  client-token: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

then **rendered output** contains plaintext tokens even if values were injected into Helm from outside Git. Output from `helm template` or `--dry-run --debug` immediately becomes a leak surface.

### 5.2. Treat Rendering Tools as Handling Sensitive Data

| Tool / Flow | Risk | Mitigation |
| --- | --- | --- |
| **Helm template** | Prints Secret objects/`stringData`/`data` to stdout or rendered files | Reference existing Secrets whenever possible; never store/publish rendered Secrets openly |
| **Helm dry-run/debug** | Can display manifests and values containing credentials | Run only in controlled environments; verify tool version's secret-hiding behavior rather than relying blindly on masking |
| **Kustomize build** | Can render Secrets from generators/literals/files | Never keep plaintext secret sources in repo; restrict output artifacts |
| **GitOps controllers** | Read encrypted manifests, render/sync, and write logs/events | Separate decryption rights, keep keys out of repos, minimize logs and access |
| **Terraform/Pulumi/IaC SDKs** | Can store secrets in state/plans/logs | Use sensitive-value flags, state encryption/ACLs, never publish raw plans/state |
| **Support bundles** | Collect rendered manifests or Secret objects | Use allowlists, redaction, and mandatory pre-send review |

**Tool flags like `noLog` or hide-secret options do not replace pipeline controls**; versions vary in what they mask. Test real behavior with dummy credentials in a controlled environment.

### 5.3. Never Dump Entire Releases into Artifacts Unclassified

Risky commands:

~~~bash
# WARNING: when charts contain real Secrets, output can be sensitive.
# helm template payments ./chart -f private-values.yaml
# helm install payments ./chart --dry-run --debug
# kubectl get all,secret,configmap -A -o yaml
~~~

Never run these with real credentials and upload outputs to chat/tickets. Note that `kubectl get all` **omits some resource types**, yet once you **explicitly add `secret`**, output includes `Secret.data`.

Instead:

1. Render and validate inside jobs with appropriate read access.
2. Use **dummy values** for public previews.
3. Disable logging full rendered YAML in CI.
4. If sensitive rendered artifacts must be saved, encrypt them, tighten ACLs/retention, and avoid wide distribution.
5. Publish only safe summaries: image digests, namespaces, resource names, change types, policy/test results, and rollout status.

### 5.4. Encrypted Manifests Still Need Key Management

Solutions like **SOPS** or **Sealed Secrets** allow storing encrypted payloads in Git under specific models; other organizations use **External Secrets Operator** to sync values from external secret managers. Even so:

- Track **who holds private keys or KMS decrypt rights**.
- Never commit decryption keys into the same repository.
- Protect logs, debug output, and artifacts at the **decryption and rendering steps**.
- Scope GitOps controller rights and deployment environments per namespace/cluster.
- Rotate/revoke **real credentials**, not merely ciphertext files.
- Monitor the lifecycle of synced Kubernetes Secrets if the mechanism creates native Secrets.

**Encrypted-at-rest-in-Git does not mean safe after decryption.** A pipeline can store ciphertext cleanly yet still leak plaintext via debug commands or support bundles.

### 5.5. Keep Secrets Out of Metadata

**Annotations, labels, Pod/Secret names, ConfigMaps, and release notes** routinely show up in `kubectl describe`, audits/events, dashboards, and monitoring. Never put tokens or credentials into:

- `metadata.annotations["token"]` or `labels["password"]`.
- Secret/Pod names embedding sensitive identifiers.
- Checksums derived from short/guessable secrets published as "secure hashes."
- Docker image labels or automated Helm release notes.

To track configuration versions, use an **opaque revision ID** generated independently—never raw values or hashes of low-entropy secrets.

## 6. Diagnosing Kubernetes Without Printing Secrets to Screen

### 6.1. Principle: "Metadata First, Contents Never"

When a Pod reports `CreateContainerConfigError` due to a missing Secret, you usually **do not need to read the token value** to diagnose it. Answer:

1. Is the Pod in the right cluster and namespace?
2. Does the Secret **exist** with the exact name?
3. Does the referenced key **exist**?
4. Do the Pod/Deployment reference the exact `secretKeyRef` or volume?
5. Do Events report mount, key, or permission errors?
6. Are the ServiceAccount, admission, and CSI/external controllers working properly?

These questions can almost always be answered from **metadata, Pod specs, Events, and controller statuses**.

### 6.2. Commands Whose Output Must Not Be Pasted into Tickets

~~~bash
# HIGH LEAK RISK — do not run and share output:
# kubectl -n demo get secret payments-runtime-credentials -o yaml
# kubectl -n demo get secret payments-runtime-credentials -o json
# kubectl -n demo get secret payments-runtime-credentials \
#   -o jsonpath='{.data.client-token}'
# kubectl -n demo exec pod/payments-api-xyz -- env
# kubectl -n demo exec pod/payments-api-xyz -- printenv
# kubectl -n demo exec pod/payments-api-xyz -- cat /var/run/secrets/.../token
~~~

**Base64 in output is still secret data.** Pasting it into tickets, Slack, or chat is an exploitable leak.

In addition, `kubectl get secret -o yaml` exposes annotations/metadata. Never use it as a default check merely to see "if a Secret exists."

### 6.3. Relatively Safe Inspection Commands

In namespace `demo`, Secret `payments-runtime-credentials`:

~~~bash
# Confirm context and namespace.
kubectl config current-context
kubectl get namespace demo

# Check Secret existence without printing data.
kubectl -n demo get secret payments-runtime-credentials \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# Verify Deployment name, replicas, and status; never fetch Secret.data.
kubectl -n demo get deployment payments-api
kubectl -n demo get pods -l app=payments-api -o wide

# Inspect conditions/Events for a specific Pod.
kubectl -n demo describe pod POD_NAME
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

**Reminder:** `describe pod` shows images, inline env vars, and metadata; in real environments, **review/redact outputs** before sharing. It is unsafe if the Pod spec contains plaintext secrets in `env.value`.

### 6.4. Checking Key Existence Without Printing Values

In many cases, `kubectl describe secret` prints **key names and byte lengths** without printing `data` values like `get secret -o yaml`. Still, key names and metadata can be sensitive, and output formats can vary by version and policy. Run only in trusted terminals and do not share raw output blindly.

Alternatively, query with **strictly scoped JSONPath fields**:

~~~bash
# Print only Secret name and type.
kubectl -n demo get secret payments-runtime-credentials \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\n"}'
~~~

To check whether a required key exists **without printing its value**, an authorized script can verify key presence in `data` and output only `present`/`absent`. **Never print objects or values in errors, and never log raw API responses.** Scripts must be reviewed and tested rather than improvising `kubectl get secret -o json` and pasting raw JSON into external analyzers.

### 6.5. Checking References in Pod Specs

~~~bash
kubectl -n demo get deployment payments-api -o yaml
kubectl -n demo describe pod POD_NAME
~~~

**View or share only after confirming manifests do not embed plaintext secrets.** A Deployment referencing a Secret via:

~~~yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
~~~

shows only **names**, not values. Conversely, if a Deployment uses:

~~~yaml
# ANTI-PATTERN — dummy value; never use with real secrets.
env:
  - name: PAYMENT_API_TOKEN
    value: TRAINING_PLACEHOLDER_NOT_A_TOKEN
~~~

then `get deployment -o yaml` already holds plaintext data and can leak in support bundles.

### 6.6. Common Missing-Secret Failures

| Symptom | Possible Cause | Diagnosis Without Viewing Values |
| --- | --- | --- |
| `CreateContainerConfigError` | `secretKeyRef` points to missing Secret/key | `describe pod`, Events, Secret metadata, Pod references |
| `FailedMount` | Secret volume missing, wrong `items` key, CSI driver error | Pod Events, Secret name, volume spec, CSI controller status |
| `ImagePullBackOff` | Wrong registry credential/`imagePullSecret` or missing image | Pod Events, `imagePullSecrets` name, registry permissions; avoid printing docker config |
| App Running yet HTTP 401/403 | Wrong/expired/under-scoped Secret | Provider error code, config revision, non-sensitive credential ID, rotation history |
| New Pods have token, old Pods do not | Env snapshot vs. reload differences | Pod UID, rollout history, Secret revision metadata (if permitted) |
| `kubectl get secret` returns `Forbidden` | RBAC forbids reading Secrets | `kubectl auth can-i get secrets`, contact authorized owner |
| Key exists yet app doesn't see it | Wrong env name, `mountPath`, permissions, or app config | Pod spec, redacted app logs, file existence/permissions without reading content |

**You never need to put real tokens into logs to prove authentication failures.** Providers typically return error codes or request IDs usable for correlation at the issuing system.

### 6.7. `kubectl exec` / `debug` Are High-Privilege Actions

Anyone allowed to `exec` into a container holding credentials can inspect:

- Process environment variables within OS permissions.
- Mounted Secret files.
- Process metadata, crash dumps, or caches if accessible.

Ephemeral debug containers must also be governed because they expand inspection and execution power inside Pods depending on runtime configuration. **Never install ad-hoc debug tools in production Pods** or copy Secret files out for a "quick check."

When debugging, prefer:

1. Safe Status and Events.
2. Redacted telemetry.
3. Checks of existence, byte size, permissions, and revision hashes **not derived directly from weak secrets**.
4. Audited, time-bound break-glass procedures when viewing values is unavoidable.

## 7. Secrets Entering Pods: `env`, Volumes, and Remaining Leak Paths

### 7.1. Injecting a Single Key via `env`

~~~yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-runtime-credentials
        key: client-token
        optional: false
~~~

**Pros:** simple for apps expecting environment variables. **Risks:** apps may dump env vars, debug libraries may capture config, child processes inherit env, and `exec env` reveals values. Env is frozen at **container creation**; updating the Secret does not change running process environments.

### 7.2. Using `envFrom.secretRef`

~~~yaml
envFrom:
  - prefix: AUTH_
    secretRef:
      name: payments-runtime-credentials
~~~

This turns **multiple Secret keys** into environment variables. Use it only if the application genuinely needs that set of keys. Broad `envFrom` expands the credentials a container can read and accidentally print. If any key name is invalid as an environment variable under runtime rules, the Pod may emit an Event or skip the key; verify cluster version behavior.

**Prefer selecting exact keys with `secretKeyRef`** when only one or two credentials are needed instead of injecting entire Secrets.

### 7.3. Mounting Secrets as Files

~~~yaml
spec:
  containers:
    - name: api
      image: example.invalid/payments-api:v1
      volumeMounts:
        - name: runtime-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: runtime-credential
      secret:
        secretName: payments-runtime-credentials
        items:
          - key: client-token
            path: client-token
~~~

The container reads `/run/credentials/client-token` per granted permissions. This approach:

- Avoids placing secrets in the **environment** when SDKs/apps support reading files.
- Allows scoping keys via `items`.
- Simplifies file permissions and mounting strictly into needed containers.
- Yet **cannot stop** a process or attacker inside the container with file read rights; the credential still lives at runtime.

**Never print file contents to stdout/stderr**, transfer them via `kubectl cp`, or attach them to support bundles without strict need and authorization.

### 7.4. Secret Updates and `subPath`

Standard Secret volume mounts can be updated by kubelet after a delay when the Secret changes. Applications must **re-read/reload**, and updates are never synchronous. Secret volumes mounted via `subPath` **do not receive automatic updates** in the same way.

Conversely, env from `secretKeyRef`/`envFrom` is a snapshot at container startup. A reliable rotation workflow verifies:

1. The new credential exists at the issuing source.
2. Secret objects/volumes/env are updated according to the app's consumption path.
3. The application **actively uses** the new credential.
4. The old credential is revoked at a moment ensuring zero unnecessary disruption.

### 7.5. Image Pull Credentials Are Also Secrets

With `imagePullSecrets`, registry tokens are used by kubelet to pull images. They do not appear inside application container env automatically, yet they remain credentials requiring:

- Narrow registry permissions.
- Provider-managed rotation.
- Matching namespace and ServiceAccount/Pod references.
- Keeping `.dockerconfigjson` out of logs and rendered manifests.
- Avoiding `docker login` commands that leak passwords on command lines or unsecured caches.

### 7.6. Secrets Are Not the Only Option

For cloud-hosted apps, **workload identity/federation** can grant short-lived access tied to workload identity instead of static Secrets in Kubernetes, if supported by services and SDKs. Other platforms use the Secrets Store CSI driver or external secret controllers to deliver credentials from vaults/secret managers.

**These methods reduce long-lived credential storage yet do not eliminate runtime secrets entirely.** Identity permissions, issued tokens, CSI mounts, and application logs still require protection.

## 8. Secure CI/GitOps: References in Repo + Provisioning Outside Repo

### 8.1. Target Architecture

~~~mermaid
flowchart LR
    G["Git: Deployment, Secret name/key, policy"] --> CD["Least-privilege GitOps / CI"]
    SM["Secret manager: real credentials"] --> SC["Secret sync / CSI / workload identity"]
    SC --> KS["Kubernetes Secret or runtime mount"]
    CD --> DP["Deployment Pod template holds reference only"]
    DP --> PO["New Pods"]
    KS --> PO
    PO --> APP["Application consumes credential"]
    PO -. "Never log values" .-> L["Telemetry holds metadata/redaction only"]
~~~

**Principle:** real values never need to be stored in Git, Helm values, or rendered Deployments if the application simply references an independently provisioned Secret.

### 8.2. External Secrets Referencing External Stores

Some organizations use a custom resource such as **`ExternalSecret`** to describe:

- The name of the Secret to be created in the namespace.
- The authorized secret store/provider to read from.
- The key name/identifier inside the secret manager.
- Sync rules and refresh intervals.

**No single `ExternalSecret` YAML fits every cluster:** CRDs, API versions, providers, policies, and authentication depend on the installed operator. Never apply dummy CRDs blindly to production. Verify schemas using `kubectl api-resources`/`kubectl explain` or your operator's documentation.

Crucially for leak prevention, the GitOps object typically holds only a **reference to the remote key**, while the controller uses its authorized identity to sync values directly to the target. Remote key names can reveal metadata and still require review, yet they are not credentials.

### 8.3. Ordered Deployment Contract

| Stage | Conditions to Verify | Risk if Skipped |
| --- | --- | --- |
| Pre-build | Repo/PR contains no plaintext credentials | Secrets enter Git history |
| Build | No secrets copied into images/layers/caches | Credentials persist in image registry |
| Render | Charts/Kustomize output only references, never plaintext | Secrets in build logs/artifacts |
| Provision | Secret manager/sync/identity grants rights to exact namespace | Pod errors or over-privileged controller |
| Deploy | Pods reference exact Secret name/key without printing values | `CreateContainerConfigError` or data leak |
| Observe | Logs/metrics hold metadata only; redaction tested | Tokens leak into logging backend |
| Rotate | App adopts new credential; old credential is revoked | Outage or old token remains usable |

### 8.4. GitOps Can Revert Manual Changes

If you create or edit a Secret/Deployment directly with `kubectl` while a GitOps controller manages them, reconciliation may revert your change back to Git state. Before modifying:

1. Identify the **source of truth** and owner.
2. Update references or remote secrets in the authoritative system.
3. Verify decrypt/sync permissions.
4. Ensure new/reloaded Pods pick up the right version.
5. Monitor application health and backend authentication.

**Never repeatedly hand-patch Secrets** in a race against GitOps reconciliation. That complicates auditing and easily causes rotation errors.

## 9. Protecting Audit Logs, Support Bundles, and Diagnostic Tools

### 9.1. Kubernetes Audits Can Capture Request/Response Bodies

Kubernetes audit policies support different recording levels. At levels capturing **request/response payloads** such as `RequestResponse`, Secret creation, update, or read operations can cause audit logs to record Secret data, depending on the audit policy, pipeline, and related components.

**Never assume "because it's a Secret, audit logs record only its name."** For sensitive objects:

- Craft audit policies minimizing or excluding **request/response bodies** for Secrets per requirements and platform capabilities.
- Protect read access, retention, encryption, and querying on the audit backend.
- Balance investigating `who did what` against avoiding credential collection.
- Check whether admission controllers, webhooks, or proxies log raw objects.

In managed Kubernetes, audit access and policies may be provider-managed; verify your organization's supported configuration rather than guessing.

### 9.2. Events Are Not a Place for Logging Tokens

Kubernetes Events typically report scheduling, image, mount, probe, and RBAC errors. Never put secret data into:

- Event messages emitted by custom operators/controllers.
- Annotations or labels collected by diagnostic tools.
- Logs of webhooks, controllers, or CSI/secret-sync components.
- Error messages returned to clients when Secret resolution fails.

Good messages report only: `secretRef missing`, `key not found`, `permission denied`, `provider authentication failed`, plus a **safe correlation identifier**—never secret values.

### 9.3. Support Bundles Need Explicit Allowlists

A Kubernetes diagnostic bundle might include:

- `kubectl describe nodes/pods`.
- Pod/deployment manifests.
- Controller logs.
- Container logs.
- Events.
- Configuration snapshots.
- `kubectl get ... -A -o yaml`.

If a collector sweeps up **Secrets, config values, environments, raw HTTP headers, database URLs, or crash dumps**, the bundle becomes a credential trove. Before sending a bundle to a vendor:

1. Configure collectors to **allowlist** resources, excluding `Secret` and sensitive fields.
2. Redact `env.value` tokens from Pod specs if any plaintext slipped in.
3. Inspect logs, annotations, and embedded manifests.
4. Store bundles only in protected locations with short retention and identified recipients.
5. Have a reviewer check redacted outputs before export.
6. If a Secret slipped into an exported bundle, treat it as an incident and revoke the credential.

### 9.4. Do Not Use Raw Hashes of Weak Passwords to "Hide" Passwords

Some people replace a secret with `SHA-256(secret)` and print the hash to compare versions. For low-entropy or predictable passwords/secrets, a published hash enables **offline guessing attacks**. Moreover, fixed hashes allow correlating uses of the same secret.

To track configuration changes, use instead:

- **Version IDs** issued by the secret manager, containing no secret material.
- Deployment revisions / Pod template annotations **not derived directly from weak secrets**.
- Controlled timestamps, actors, and rotation event metadata.
- Metrics like `credential_active_version` populated with non-sensitive system-assigned IDs.

Never emit raw checksums of real credentials to public metrics just to "avoid printing plaintext."

## 10. Responding When a Secret Appears on an Unauthorized Surface

### 10.1. First: Cut the Credential's Remaining Lifetime

Suppose someone spots a real bearer token in a CI log. **Never copy the token into the ticket** for illustration; record only the credential name, timeframe, and protected log location.

Prioritize:

1. **Notify security/on-call and the credential owner** through approved incident channels.
2. Identify the token's permissions, TTL, issuing source, and affected systems.
3. **Revoke/disable/rotate** the credential per urgency and application runbook, coordinating to prevent avoidable outages.
4. Tighten ACLs and access on the logs/artifacts/repos holding the value to stop further copying.
5. Review audit/provider logs for signs of misuse.
6. Deploy the new credential over a secure channel; monitor health and backend auth.
7. Purge exposed content from Git history/artifacts/logs/bundles per policy, **never treating cleanup as a substitute for revocation**.

### 10.2. Classifying Exposure Scope

| Where Found | Additional Checks Needed | What Not to Do |
| --- | --- | --- |
| Git commit/PR | Branches/tags/forks/clones/mirrors, CI runs on commit, commit history | Simply commit a line deletion and declare it safe |
| CI logs | Job viewers, artifacts/caches, runners, debug/xtrace, retention | Screenshot logs containing tokens into team chat |
| Rendered manifests | Helm/Kustomize outputs, artifacts, release records, GitOps logs | Paste full `helm template` output into issues |
| Pod logs | Aggregation backends, exports/dashboards, retention, logger code | Keep debug mode enabled to reproduce with real tokens |
| `kubectl` output | Terminal recordings, screen shares, clipboards, shell history, tickets | Paste `Secret.data` into public analysis tools |
| Support bundles | Recipients, vendor backups, share links | Assume bundles are safe because an internal tool built them |
| Image layers | Registries, build caches, mirrors, deployed digests | Edit the Dockerfile without rotating and purging artifacts |

### 10.3. Avoid Causing Secondary Leaks During Investigation

Example incident report template **containing zero secret values**:

~~~text
Incident: SEC-TRAINING-001
Detected at: 2026-11-29T00:00:00Z (illustrative example)
Exposure surface: CI job log, deployment pipeline
Affected credential: payment-provider-token / version-id-17
Value: [NOT RECORDED]
Scope: namespace demo, deployment payments-api
Credential status: revoked; new version provisioned
Evidence location: restricted incident record
Downstream check: no unauthorized request found within available telemetry
Remediation: removed debug echo, added scanner and protected logs
Next verification: post-rotation auth success and no recurrence
~~~

**When evidence is incomplete**, never write `no unauthorized request found` as if investigation is finished; mark `under investigation` or note telemetry limits. The template above uses dummy data solely to illustrate report structure.

### 10.4. Log Deletion and History Rewriting Have Limits

Removing a file from the current Git branch lowers risk for future clones, yet **old history, forks, caches, and mirrors** still exist. Rewriting history disrupts clones, commit references, PRs, tags, and audit chains; coordinate strictly with security and repository admins.

Similarly, asking a log vendor to purge log records containing secrets takes time and may leave backups/retention copies untouched. **Incident policy must assume leaked values could already have been copied.**

### 10.5. Rotation Is More Than Updating a Secret Object

Proper rotation coordinates across layers:

~~~text
Create new credential at provider
     ↓
Deliver to secret manager / Kubernetes in target namespace
     ↓
App reloads files or rolls out new Pods to receive env
     ↓
Verify app authenticates cleanly with new credential
     ↓
Revoke old credential per runbook/scope/dependencies
     ↓
Monitor auth errors, backlogs, retries, and access audits
~~~

In severe incidents, **immediately revoking the old credential** may outweigh zero-downtime goals; follow the playbook and risk owner's call. If the system supports a safe **dual-credential** overlap, use it for seamless cutover—never extend an exposed token indefinitely.

## 11. Hands-On Lab: Reference-Only Deployment and Non-Disclosing Diagnostics

This lab **uses zero real credentials** and **requires no external provider access**. You will create a Secret from a local file holding an **inert training string**, reference it in a Pod, verify only **presence** (never printing the value), inspect a missing-key error, and clean up properly.

### 11.1. Prerequisites and Scope

- Lab cluster, authorized `demo` namespace, rights to create Pods/Secrets and read status.
- Verified kubeconfig/context before every command.
- No existing identically named Secret/Pod owned by others.
- BusyBox image from an authorized registry; adjust for your organization's Pod Security Standards if needed.
- Never use production environments or active sandbox tokens.

### 11.2. Pod Manifest Containing Only Secret References

Save as `secret-safe-demo.yaml`; this manifest **can safely live in a lab Git repo** because it contains only references and a length check:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-safe-demo
  namespace: demo
  labels:
    app: secret-safe-demo
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: verifier
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ -n "$DEMO_TOKEN" ]; then
            echo "credential present; value intentionally suppressed"
          else
            echo "credential absent"
            exit 1
          fi
          exec sleep 3600
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-safe-credential
              key: demo-token
              optional: false
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Code goal:** check only "is a value present?" and print `credential present`, **never printing `$DEMO_TOKEN`**. This tests presence, **not business-level token validity**.

### 11.3. Create the Dummy Secret Outside the Manifest

In your local lab shell (e.g., Bash) against the authorized namespace:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo

# Create a temporary file outside Git with a dummy string, NO real permissions.
umask 077
printf '%s' 'TRAINING_ONLY_NO_REAL_PERMISSION' > ./demo-token-local.txt
chmod 600 ./demo-token-local.txt

# Lab namespace only; create Secret from file without printing contents.
kubectl -n demo create secret generic demo-safe-credential \
  --from-file=demo-token=./demo-token-local.txt

# Verify metadata only (no -o yaml).
kubectl -n demo get secret demo-safe-credential \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
~~~

**Warning:** `./demo-token-local.txt` should sit in a **lab directory outside any Git repository** whenever possible. Before running, verify no important file of the same name exists. The string above is dummy; **never swap in a real token for practice**. For real secrets, use a secret manager or approved provisioning workflow—never put real credentials in shell commands or history.

The local demo file creates a copy on disk; clean it up afterward per local hygiene. Never copy it to Git or upload it as an artifact.

### 11.4. Create the Pod and Inspect Safely

~~~bash
kubectl apply -f secret-safe-demo.yaml
kubectl -n demo wait --for=condition=Ready pod/secret-safe-demo --timeout=120s

kubectl -n demo get pod secret-safe-demo -o wide
kubectl -n demo describe pod secret-safe-demo
kubectl -n demo logs pod/secret-safe-demo -c verifier --tail=10
~~~

Expected log:

~~~text
credential present; value intentionally suppressed
~~~

You **do not need** to run:

~~~bash
# DO NOT RUN / DO NOT SHARE:
# kubectl -n demo exec secret-safe-demo -- printenv DEMO_TOKEN
# kubectl -n demo get secret demo-safe-credential -o yaml
~~~

Those commands print the value, even though here it is dummy. The goal is building the habit of **troubleshooting without inspecting secret values**.

### 11.5. Simulate a Nonexistent Key Reference

**Do not edit the live Pod to swap keys**: many Pod spec fields are immutable. To test the failure, create a **second Pod** named `secret-missing-demo` with a mismatched key:

~~~yaml
metadata:
  name: secret-missing-demo
spec:
  containers:
    - name: verifier
      env:
        - name: DEMO_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-safe-credential
              key: intentionally-missing-key
              optional: false
~~~

The snippet above **shows only the changed fields relative to the full manifest**; keep all other fields matching the base template in a separate lab file `secret-missing-demo.yaml`.

Then run:

~~~bash
kubectl apply -f secret-missing-demo.yaml
kubectl -n demo get pod secret-missing-demo
kubectl -n demo describe pod secret-missing-demo
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Expect the Pod to stay in `CreateContainerConfigError` because the required key does not exist. **Events and key name references are enough to diagnose it**, without decoding or printing Secret values.

### 11.6. Clean Up Only Your Lab Resources

~~~bash
# Delete only the two lab Pods and one dummy Secret you created.
kubectl -n demo delete pod secret-safe-demo secret-missing-demo --ignore-not-found
kubectl -n demo delete secret demo-safe-credential --ignore-not-found

# Verify metadata of lab resources.
kubectl -n demo get pods -l app=secret-safe-demo
~~~

For the **local dummy file** `demo-token-local.txt`, verify the exact path and dummy content before deleting it manually. Ordinary file deletion **does not guarantee physical erasure** across filesystems/backups, which is another reason this lab never uses real secrets.

Never delete the `demo` namespace if it is shared; never run `kubectl delete secrets --all -A` or clean up Secrets you do not own.

## 12. Case Study: Token Printed During Helm Dry-Run

### 12.1. Context

A team deploys `billing-api` with Helm. The Git repository holds no real tokens, yet the pipeline pulls a token from a secret manager and passes it into the chart so Helm renders a Kubernetes Secret. A member enables `--dry-run --debug` to investigate a deploy error. The rendered manifest and debug output are captured into widely readable CI logs.

~~~text
Git repo: chart holds no tokens
     ↓
CI fetches real token
     ↓
Helm values receive token at runtime
     ↓
Helm renders Secret object
     ↓
CI --debug prints rendered manifest
     ↓
Credential appears in CI logs/artifacts
~~~

**Why is this still an incident?** Keeping tokens out of Git was right, yet the **rendering/logging path** wrote a plaintext or base64 copy onto an unauthorized surface. Base64 is still trivially decodable.

### 12.2. Investigating Without Repeating the Leak

Instead of re-running the pipeline with a real token to collect evidence:

1. Identify the job ID, timestamp, release, runner, and who has log read access.
2. **Never paste log snippets containing the token** into tickets.
3. Work with the credential owner to revoke/rotate it.
4. Use a **dummy token** in a controlled environment to reproduce whether the chart and flags print Secrets.
5. Inspect Helm templates/values paths, logging settings, and CI artifact retention rules.
6. Refactor the chart to use `existingSecret` or an external secret reference so the pipeline never handles plaintext.
7. Disable logging raw rendered manifests in CI, lock down debug mode, and add scanning/redaction policies.
8. Verify `billing-api` rolls out cleanly with the new credential and check backend auth metrics.

### 12.3. Recommended Revised Design

~~~yaml
# values.yaml — reference metadata only, embeds no credentials.
api:
  existingSecret:
    name: billing-api-credential
    key: access-token
~~~

~~~yaml
# Rendered Deployment template — Secret reference only.
env:
  - name: BILLING_ACCESS_TOKEN
    valueFrom:
      secretKeyRef:
        name: billing-api-credential
        key: access-token
~~~

Secret `billing-api-credential` is provisioned by the secret manager/sync/workload-identity flow per cluster policy. CI can validate **object existence, permissions, reference names, and readiness** without ever embedding tokens into rendered YAML.

**What still requires protection:** permissions of the secret-sync controller, the Kubernetes Secret object, Pod runtime, app loggers, audit policies, rotation, and log access controls.

## 13. Self-Check Exercises

### Exercise 1 — Is Base64 Safe in Git?

Someone writes a Kubernetes Secret YAML with `data.api-key` containing the base64 of a real API token and commits it to a private repository. Is it safe because there is no plaintext?

**Suggested answer:** **No.** Base64 is reversible encoding. Anyone reading the YAML can decode it; Git history, PRs, and caches retain it long-term. You must revoke/rotate the token if committed.

### Exercise 2 — `.gitignore` After a File Is Already Tracked

`private-values.yaml` was committed five times. The team then adds it to `.gitignore`. Do older commits disappear automatically?

**Suggested answer:** No. Ignore rules neither erase history nor stop tracking already-committed files. Address the exposure, revoke credentials, and clean up per repository procedures.

### Exercise 3 — Secret Not in Git, Yet in CI Logs

CI fetches a token from Vault and passes it to Helm templates; `helm --dry-run --debug` prints the Secret value. The repo scans clean. Is it safe?

**Suggested answer:** No. The credential leaked via logs/rendering. Revoke/rotate it, tighten log ACLs/retention, switch the chart to references / cut verbose output, and audit the entire pipeline.

### Exercise 4 — Diagnosing a Missing Key

A Pod references `secretKeyRef.key: oauth-client-secret` and hits `CreateContainerConfigError`. Do you need `kubectl get secret -o yaml` to view the value?

**Suggested answer:** Usually no. Inspect `describe pod`, Events, Pod references, and Secret metadata/key names without printing `data`; pinpoint whether the Secret name, key, or namespace is wrong.

### Exercise 5 — Env Unchanged After Rotation

A Secret token was updated, yet running Pods continue sending the old `PAYMENT_API_TOKEN`. Why?

**Suggested answer:** Environment variables are a snapshot from container startup. Recreate containers/Pods via an appropriate rollout and verify apps adopt the new credential before revoking per runbook.

### Exercise 6 — Secret Volumes and `subPath`

A Pod mounts a Secret file using `subPath`. The secret manager syncs a new value into the Kubernetes Secret, yet the file inside the Pod stays old. Is this abnormal?

**Suggested answer:** This is expected behavior because `subPath` does not receive automatic projection updates. Use normal directory mounts plus app reload, or roll out Pods, depending on the app.

### Exercise 7 — RBAC `get secrets` Denied

A developer lacks `get secrets`, yet can create and `exec` into Pods in the namespace holding the Secret. Can you claim they cannot read the Secret?

**Suggested answer:** No. Pods can mount Secrets if admission/policies allow; workload creation/`exec` rights are access paths too. Scope RBAC and admission across all related actions.

### Exercise 8 — Logging Request Bodies

A logger records full HTTP request bodies to debug payments, capturing `card_token` and `client_secret`. Is CI masking sufficient?

**Suggested answer:** No. Runtime logs travel to aggregators and tickets where CI masking never runs. Enforce allowlists, avoid logging sensitive bodies, test redaction, and enforce log access/retention policies.

### Exercise 9 — Rendered Manifest Artifacts

A pipeline saves `helm template` output as an artifact downloadable by all developers while the chart generates `kind: Secret` with real data. What is the risk?

**Suggested answer:** The artifact contains plaintext or decodable base64 credentials. Never export/publish renders containing credentials; use dummy previews, `existingSecret`, strict ACLs/retention, and run incident response if already saved.

### Exercise 10 — Hashing Secrets as Fingerprints

To avoid printing a password, a team logs the SHA-256 hash of a 6-character password. Is that safe?

**Suggested answer:** Not recommended. Low-entropy passwords can be cracked offline from hashes and fixed hashes link repeated uses. Use an independent system-generated version ID or safe metadata.

### Exercise 11 — `RequestResponse` Auditing

A cluster runs an audit policy recording full request/response bodies when users create or read Secrets. What should change?

**Suggested answer:** Revise the policy to lower or exclude Secret bodies while protecting the audit backend, retention, and read access, retaining actor/action metadata needed for security investigations.

### Exercise 12 — Handling an Exposed Token

You find a real token in Git history. Should you rewrite history first before revoking the token?

**Suggested answer:** Prioritize **revoking/rotating and containment** per incident response. History rewriting is only cleanup; it cannot guarantee forks, clones, PRs, or existing logs were cleared.

### Exercise 13 — ConfigMap Name Isn't Secret, Yet the Value Is

A team uses `kind: ConfigMap` with key `DATABASE_URL` holding a URL with username/password. Is it safe because the key isn't named `PASSWORD`?

**Suggested answer:** No. Evaluate **content**. A URL embedding a password is a credential; store it in a Secret/secret manager and never log it.

### Exercise 14 — Secret Provisioned by Cloud Secret Manager

An app uses an external secret controller, so the repo stores only a remote key reference. Can you skip log reviews and RBAC now?

**Suggested answer:** No. Credentials still live at runtime, may sync into native Secrets, can be read/logged by Pods, or leak via controller debug output. Maintain RBAC, scoped identities, logging/redaction, audits, and rotation.

### Exercise 15 — Investigating 401 Without Printing Tokens

An API gets 401 from its backend after rotation. What should you record in the ticket instead of pasting the token?

**Suggested answer:** Trace/request ID, timestamp, HTTP 401 status, non-sensitive credential version ID, Deployment/Pod revision, namespace, and rotation outcomes; cross-check provider audits and whether the app reloaded the new credential.

### Exercise 16 — Pod Logs Containing Framework-Leaked Tokens

Application code never calls `logger.info(token)`, yet the HTTP client's verbose logger prints the `Authorization` header on exceptions. Is this a leak path that must be blocked?

**Suggested answer:** Yes. Dependency and framework logging are still application logs. Disable verbose header logging, enforce allowlists/redaction, and test with dummy values—never assume avoiding explicit print statements is enough.

## 14. Secure Secret Deployment and Operations Checklist

### Before Commit / Build

- [ ] Zero passwords, tokens, private keys, or credential-bearing connection strings in code, YAML, Helm values, test fixtures, or `.env.example`.
- [ ] `.gitignore` applied for local secret files, while never relying on it as the sole defense.
- [ ] Scanners running pre-commit/push and in CI; reports redacted with zero full matches printed.
- [ ] Zero real secrets in image layers, Dockerfile `ARG`/`ENV`, build caches, or test artifacts.
- [ ] Jobs running untrusted PR code never receive production credentials.
- [ ] Git manifests/values hold only references or encrypted payloads with properly governed keys.

### During Render and Deployment

- [ ] Helm/Kustomize/IaC never print plaintext/base64 credentials to logs, debug output, or broadly readable artifacts.
- [ ] Secrets provisioned from secure sources with narrow rights in the exact namespace.
- [ ] Pods mount/`secretKeyRef` only needed keys; avoid overly broad `envFrom`.
- [ ] Evaluated Pod creation/`exec`/debug rights, not solely `get secrets`.
- [ ] Kubernetes Secrets protected by RBAC, encryption at rest, and appropriate audit policies.
- [ ] Rotation/expiration workflows and app reload or rollout strategies verified.
- [ ] Clear Secret ownership: GitOps, operator, CSI, external manager, or manual procedure.

### During Monitoring / Diagnostics

- [ ] Never run/export `get secret -o yaml/json` or `exec env/printenv` to share outputs.
- [ ] `describe pod`, Deployment YAML, and support bundles scrubbed for sensitive values before sharing.
- [ ] Apps never log credential headers/bodies, env dumps, connection strings, or raw exceptions containing tokens.
- [ ] Metrics/dashboards use safe version/correlation IDs, never hashes of weak secrets.
- [ ] CI log/artifact retention and view permissions restricted.
- [ ] Audit/admission/controller logs avoid capturing Secret bodies per security policy.
- [ ] Alerts for credential misuse and incident playbooks in place.

### Upon Discovering a Leak

- [ ] Stop re-printing the value and restrict viewers.
- [ ] Notify owners/security, classify permissions/TTL, and assess impacted systems.
- [ ] Revoke/rotate the credential per urgency and confirm apps adopt the new version.
- [ ] Audit provider logs, signs of unauthorized use, and every possible copy.
- [ ] Clean Git history, PRs, CI logs/artifacts, and support bundles per workflow without treating cleanup as replacing revocation.
- [ ] Strengthen scanner, logging, render, and RBAC guardrails to prevent recurrence.

## 15. Conclusion

Secrets are **access-governed data**, not merely YAML objects labeled `kind: Secret`. Kubernetes Secrets help distribute credentials to Pods, yet **do not hide values from Git, manifest renders, CI logs, stdout/stderr, debug commands, or support bundles**. Base64 is not encryption, a committed token lingers in Git history, and a vault-fetched credential can still leak in Helm debug output.

| Surface | Concise Rule |
| --- | --- |
| **Git** | Commit only references/placeholders or properly key-managed ciphertext—**never active credentials** |
| **Logs** | Emit allowlisted metadata and error codes—**never sensitive tokens/headers/bodies** |
| **Manifest renders** | Use existing Secrets/references and never publish rendered Secrets |
| **`kubectl`/diagnostics** | Inspect names, keys, Events, and Pod status—**never dump `Secret.data`** |
| **Pod runtime** | Supply exact needed keys, tighten permissions/container access, and design proper reload/rotation |
| **Incidents** | Revoke/rotate first, limit copies, scope impact, and fix the leak source |

**Safest operational principle:** design pipelines so **credentials never need to pass through places unauthorized to hold them**. In Kubernetes, separate secret provisioning from source control, use references instead of values in Pod templates, restrict people and processes with access, monitor desired state without printing sensitive data, and trace the full path from **secret manager → Secret/runtime → application → logs/diagnostics**. That is the foundation for securing credentials while deploying, updating, monitoring, autoscaling, and troubleshooting cluster workloads under desired-state principles.
