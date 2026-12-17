# Protecting Intermediate Artifacts and Build Logs

In the **DEVSECOPS_CONTAINER_SECURITY** module, container security is examined across the full **build → distribution → workload execution** lifecycle: image design, vulnerability scanning, SBOM generation, registry protection, Linux privilege restrictions, secret management, Pod/Kubernetes policies, runtime monitoring, and incident response. Within the **Build Security** chapter, one point is frequently underestimated: a clean final image does not guarantee that **intermediate artifacts** and **build logs** are safe.

Builds can generate unreleased binaries, installer packages, source maps, test reports, diagnostic data, temporary config files, image layers/caches, and CI tool logs. Some of that data holds internal details, system paths, dependency trees, security check results, or even accidentally logged credentials. These are often stored across **builders, CI runners, artifact stores, registry caches, and logging systems**, each with distinct retention periods and access controls.

The goal of this lesson is to design pipelines that **retain and publish only what is necessary**, while making build results verifiable and traceable without exposing sensitive data.

## Learning Objectives

After this lesson, you can:

1. Classify intermediate artifacts, release artifacts, caches, and build logs by sensitivity level.
2. Describe leakage paths from CI workspaces, multi-stage builds, BuildKit caches, artifact uploads, and logs.
3. Design Dockerfiles that carry only required outputs into the final image, while understanding the limits of multi-stage builds.
4. Apply least-privilege, sharing-scope, and retention controls to artifacts and logs.
5. Establish secure build/logging workflows in CI; inspect image contents and run a verification lab using dummy data.
6. Know how to respond when tokens or sensitive data are discovered in logs or artifacts.

## 1. What Are Intermediate Artifacts and Build Logs?

**Artifacts** are data produced or processed during a build. Separate two concepts:

- **Intermediate artifacts:** used solely for compiling, testing, analyzing, or packaging; generally never distributed to runtime environments.
- **Release artifacts:** outputs selected and verified for distribution, such as binaries, OCI images, manifests, SBOMs, or policy-compliant attestations.

Not every artifact is a file sitting in `dist/`. Build-stage layers, compiler/package-manager caches, CI snapshots, and job attachments can also retain data.

| Location / data type | Examples | Common leak paths | Controls |
| --- | --- | --- | --- |
| CI runner workspace | `.env`, config files, temp binaries, test fixtures | Uploading whole directory by mistake, reused runners, uncontrolled backups | Isolated runners; upload allowlists; avoid creating secret files |
| Dockerfile intermediate stages | Source code, compilers, debug reports, dependencies | Overly broad `COPY --from`, builder caches, debug build outputs | Copy exact outputs; restrict retained stages/caches; inspect final image |
| Build layers/cache | `RUN` outputs, filesystem snapshots, compiler cache data | Misconfigured shared builders/cache registries; writing credentials to layers | Never write credentials; permissioned and lifecycle-managed cache |
| CI artifacts | Test logs, coverage, core dumps, source maps, archives | Downloaded by unauthorized users; public links or overly long retention | Classify; filter contents; encrypt and enforce short retention |
| Build and job logs | stdout/stderr, shell commands, registry errors, paths | `set -x`, verbose HTTP, printing env vars, centralized logs | Never print secrets; read ACLs, masking, retention, pre-storage scanning |
| Release metadata | Image labels, SBOMs, provenance, manifests | Contains internal paths, internal URLs, private package names | Inspect metadata fields and restrict distribution access |

**Real-world example:** A Go pipeline uses a token to fetch private modules, compiles a server, runs tests, and pushes an image. If `go env` or a debug script prints credentials to stdout, even though the final image lacks the token, CI logs still preserve it. If an upload step runs with `path: .`, `.env` files and internal reports in the workspace can be bundled into a CI artifact. Both are build-phase security incidents.

## 2. Mapping the Build Data Lifecycle

Do not ask only "what is in the final image?" Identify **who creates data**, **where it is stored**, **who can read it**, **when it gets deleted**, and **verification mechanisms**.

```mermaid
flowchart LR
    A["Source and dependencies"] --> B["Runner / CI workspace"]
    B --> C["BuildKit / build stages"]
    C --> D["Final image"]
    C --> E["Builder cache"]
    B --> F["Reports / intermediate artifacts"]
    C --> F
    B --> G["stdout, stderr, build logs"]
    C --> G
    D --> H["Registry / deploy environment"]
    F --> I["CI artifact store"]
    G --> J["CI logs / logging backend"]
    E --> K["Local cache or cache exporter"]
```

In the diagram, **H, I, J, and K are independent storage locations**. Deleting a file in the final container does not delete copies in the artifact store, log backend, or cache. Each storage location can also enforce its own ACLs, retention rules, and backup mechanisms.

A minimal inventory should record:

| Question | Examples to answer |
| --- | --- |
| Which assets are produced? | `server`, `coverage.out`, `test-results.xml`, OCI image, cache |
| How sensitive are they? | Public, internal, restricted; contain secrets or personal data? |
| Where are they stored? | Runner, builder, artifact store, registry, object storage, log backend |
| Who can view/download? | Developers, CI service accounts, security team, external parties |
| How long must they be kept? | Short debug window, release window, or audit policy |
| How are leaks detected? | Secret scanning, file-list checks, image inspect, audit logs |

Do not assign the same retention window to every data category. For example, release binaries may need longer retention for rollbacks, whereas crash dumps containing memory state must be strictly reviewed and kept far shorter.

## 3. Threat Model and Design Principles

### Actors and Scenarios to Consider

1. **Readers of CI logs or artifacts:** have build access yet must not see secrets belonging to other environments or projects.
2. **Untrusted pull requests:** PR modifications can cause build, test, or post-install scripts to print data, call networks, or copy secrets into outputs.
3. **Shared builders or runners:** caches and workspaces from multiple jobs can coexist on one machine; control isolation, accounts, and cleanup.
4. **Users authorized to download caches or artifacts:** could download copies containing sensitive files without direct access to secret stores.
5. **Actors able to alter artifacts:** could replace binaries or reports if artifact stores lack integrity and authenticity controls.

### Six Protective Principles

- **Data minimization:** generate, copy, upload, and retain only genuinely needed files.
- **Isolation:** separate jobs holding secrets from untrusted code; isolate builder/cache permissions by project and sensitivity.
- **Least privilege:** CI accounts hold only necessary dependency-read or artifact-write rights; log viewers do not automatically get to download every artifact.
- **Time limits:** use short-lived credentials, ephemeral runners, and explicit retention/expiration deletion policies for artifacts and logs.
- **Protect in transit and at rest:** authenticated/TLS connections; encrypted storage, ACL enforcement, and platform access audits.
- **Integrity and traceability:** record versions, commits, digests, build sources, and publishers; verify checksums/signatures as required.

**Key rule:** Never treat "redact after logging" as a primary solution. Prevent secrets from being emitted at the source; masking/scanning steps act only as fallback mitigation for mistakes.

## 4. Protecting Artifacts in Dockerfiles and BuildKit

### 4.1 Multi-Stage Builds and Selective Copying

Multi-stage Dockerfiles allow toolchains in a compilation stage while delivering only needed outputs to the runtime image. Example for a Go project with `go.mod`, `go.sum`, and `./cmd/server`:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /
COPY --from=build --chown=65532:65532 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Here, the runtime image receives solely `/out/server`. Toolchains, source code, `/root/.cache`, and intermediate reports are not explicitly copied to the runtime stage. `USER 65532:65532` constrains runtime process privileges in the final image. The example uses a static Go binary (`CGO_ENABLED=0`), assuming matching project layout; real systems should digest-pin base images to vetted digests and maintain update workflows.

**Never copy an entire build directory without knowing everything inside it**:

```dockerfile
# Avoid if /src contains source, internal configs, and reports
# COPY --from=build /src /app

# Prefer output allowlisting
COPY --from=build /out/server /server
```

Check for `coverage`, `*.map`, `*.log`, `*.test`, `*.pem`, `*.key`, `.env`, and cloud/registry configs before packaging. Source maps may be needed for debugging, yet should be handled deliberately—for instance stored separately under strict ACLs rather than shipped by default with websites/images.

### 4.2 Limiting Data in the Build Context

`.dockerignore` reduces files sent into the context and prevents `COPY . .` from inadvertently sweeping up private data:

```gitignore
.git
.env
.env.*
**/*.pem
**/*.key
**/id_rsa
**/.npmrc
secrets/
reports/
coverage/
tmp/
node_modules/
*.log
```

This list is an example; tailor it to your project structure. If a build genuinely requires one of these files, design a safe delivery mechanism rather than casually deleting rules. `.dockerignore` is not a repository access policy: you still need `.gitignore`, secret-scanning reviews, and repository permissions.

### 4.3 Never Turn Secrets into Layer Files

A severe mistake is writing a secret in one `RUN` and deleting it in the next `RUN`:

```dockerfile
# WRONG: secret can persist in layers/cache and leak via logs/history
ARG ACCESS_TOKEN
RUN printf '%s' "$ACCESS_TOKEN" > /tmp/token
RUN rm /tmp/token
```

Deleting in a new layer does not guarantee removing data written in earlier layers. With BuildKit, pass secrets via temporary mounts **solely to the step that needs them**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS fetch
COPY scripts/fetch-private.sh /usr/local/bin/fetch-private.sh

RUN --mount=type=secret,id=artifact_token,required=true \
    sh /usr/local/bin/fetch-private.sh /run/secrets/artifact_token
```

Build example once `ARTIFACT_TOKEN` is securely provided by the secret store/CI:

```bash
docker buildx build \
  --secret id=artifact_token,env=ARTIFACT_TOKEN \
  -t example/internal-app:dev \
  --load .
```

The script must read the token from the mount file **without printing its value, Authorization headers, or token-bearing URLs** to logs or writing the token into artifacts. Secret mounts do not govern the behavior of scripts running inside the mount; scripts can still copy data to outputs. When SSH is needed, use `RUN --mount=type=ssh` with an appropriate agent instead of `COPY`ing private keys.

### 4.4 Understanding Cache Boundaries Properly

Distinguish three locations:

| Cache type | Example | Notes |
| --- | --- | --- |
| **Builder layer/snapshot cache** | Filesystem results of `COPY`, `RUN` | Can hold sensitive outputs intentionally written by commands; manage builder permissions and cleanup |
| **Cache mount in RUN** | `RUN --mount=type=cache,target=/root/.cache/go-build` | Persists on the builder across builds; never use to store credentials |
| **Cache export/import** | `--cache-to type=registry,...`; `--cache-from` | Exposure scope depends on exporter/mode; treat cache as an artifact with ACLs and retention |

Example exporting cache to accelerate builds:

```bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=min \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

`mode=min` generally exports layers needed for the final image, narrowing exposure compared to `mode=max` (which can export additional intermediate layers). **This is not a zero-leak guarantee:** if exported layers hold sensitive data, they can still be exposed. Never blindly enable `mode=max` or share caches across teams without evaluating access controls, stage data, and cache lifetimes. Some cache mounts store data differently from layer caches and are not necessarily pushed to registries by exporters; still protect the builder hosting them.

## 5. Protecting Build Logs at the Source

Logs must provide enough detail to diagnose failures without becoming credential stores. Values that accidentally surface include tokens/API keys, SSH private keys, cookies, HTTP headers, signed URLs, environment variables, config file contents, internal paths, user identities, and security scan findings.

### 5.1 Commands and Behaviors Prone to Leakage

| Avoid in jobs holding secrets | Why dangerous | Alternative |
| --- | --- | --- |
| `set -x` or `bash -x` around commands with credentials | Shell trace prints commands after variable expansion | Use `set -eu` only; disable tracing during sensitive operations |
| `env`, `printenv`, `cat .env` for debugging | Prints verbatim environment/secret files | Check existence with `test -n` / `test -s`; never print values |
| `curl -v`, printing HTTP headers | Can expose Authorization headers or signed URLs | Log summaries omitting headers/payloads; inspect client errors carefully |
| `echo "token=..."`, literal tokens on CLI | Leaks into stdout, script traces, history, or metadata | Use secret mounts/stdin/file descriptors per tool |
| Unchecked upload of `*.log`, `reports/**` | Logs/reports may carry credentials or personal data | Allowlist filtered files, classify before upload |
| Relying solely on CI masking | Masking can miss encoded, transformed, or split tokens | Prevent printing secrets, inspect outputs, limit viewers |

**Basic safe shell example** (no trace enabled, verifies only file existence):

```sh
set -eu
if [ ! -s /run/secrets/artifact_token ]; then
  printf '%s\n' 'Build credential is unavailable' >&2
  exit 1
fi

# Script is itself responsible for keeping credentials out of requests and stdout/stderr.
./scripts/fetch-private.sh /run/secrets/artifact_token
printf '%s\n' 'Private artifact fetch completed'
```

When logging failure causes, print **error codes, step names, and non-sensitive correlation IDs**. Avoid logging API response bodies or full HTTP requests without inspecting contents. BuildKit's `--progress=plain` only prints more detailed build logs; it does not automatically print secret mounts, yet will display whatever commands inside actively write to stdout/stderr.

### 5.2 Log Storage and Access Rules

- Restrict log read access by project/team. Users allowed to trigger jobs do not necessarily need access to all historical logs.
- Set retention per data classification and investigative needs; logs from builds with credentials or sensitive data require stricter policies.
- Encrypt transport to log backends, enforce storage permissions, and audit access where supported.
- Never place secrets in job labels, artifact names, build arguments, branch names, or publicly searchable metadata.
- Scan for secret patterns in logs and artifacts inside trusted environments; report only redacted locations/types, never echoing the matched token into scanner logs.
- When shipping logs to SIEM or centralized observability, scrub before storage and review who can query them.

**Logging and traceability can coexist:** record `run ID`, commit, builder ID (if appropriate), artifact digest, status, and timestamp; you never need verbatim credentials to prove a build ran.

## 6. Designing Artifact Uploads in CI

In CI, upload steps are typically where workspace data moves to storage with different lifetimes and access permissions than the runner.

### 6.1 Allowlist Paths Instead of Uploading the Whole Workspace

In a Go project, suppose the pipeline only needs to publish the `server` binary and a checksum file. This GitHub Actions example shows explicit file selection, checksum verification, and short retention:

```yaml
name: Build curated release artifact
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version-file: go.mod

      - name: Build release binary
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p release
          CGO_ENABLED=0 go build -trimpath -o release/server ./cmd/server
          (cd release && sha256sum server > SHA256SUMS)

      - name: Verify selected files
        shell: bash
        run: |
          set -euo pipefail
          (cd release && sha256sum -c SHA256SUMS)
          test -s release/server

      - name: Upload only approved outputs
        uses: actions/upload-artifact@v4
        with:
          name: server-${{ github.run_id }}
          path: |
            release/server
            release/SHA256SUMS
          if-no-files-found: error
          retention-days: 3
```

This example targets a Go project with `./cmd/server`; the build does not fetch private dependencies without proper auth configured. `retention-days: 3` is illustrative and bounded by organizational/repo policy. In strictly governed environments, pin actions by vetted commit SHA. To preserve Unix executable bits across artifact downloads, consider archiving in `tar` before upload since some artifact stores do not preserve file modes.

Avoid configurations such as:

```yaml
# NOT RECOMMENDED: uncontrolled upload of entire workspace
- uses: actions/upload-artifact@v4
  with:
    name: debug-everything
    path: .
```

Audit CI artifact download permissions, including behavior on branch/PR runs, third-party actions, and link sharing. Never run steps holding sensitive secrets on unvetted code changes.

### 6.2 Managing Integrity and Provenance

Checksums detect tampering when compared against a **trusted reference value**:

```bash
cd release
sha256sum server > SHA256SUMS
sha256sum -c SHA256SUMS
```

If an attacker can alter **both the binary and `SHA256SUMS`**, a standalone checksum cannot prove who built the artifact. For high-assurance supply chains, sign artifacts/images or emit build provenance attestations, store digests in access-controlled systems, and verify at deployment. SBOMs/provenance provide auditability, yet metadata itself can expose private package lists, URLs, paths, or infrastructure details needing classification.

For OCI images, prefer publishing and referencing by **digest** rather than mutable tags alone. Authenticity, origin, and non-sensitive contents are independent conditions: signing an artifact containing a secret does not make the secret safe.

### 6.3 Artifact Lifecycle Policies

| Group | Recommended policy | Verification point |
| --- | --- | --- |
| Release binaries/images | ACL-protected store, tamper/delete protection, provenance/digest; retain per rollback needs | Digest matches deployed artifact, emitted by authorized pipeline |
| Test/coverage reports | Upload only review essentials, restrict viewers and retention | No request payloads, credentials, or unnecessary personal data |
| Core dumps, traces, internal source maps | Store in restricted zones only if genuinely needed; short retention, audit downloads | Scan for sensitive info before granting access |
| Builder/package caches | Isolate by project/trust; cleanup procedures and anti-poisoning controls | No tokens written as files; govern cache exports |
| Build/job logs | Sufficient diagnostic facts yet scrubbed; appropriate read ACLs and retention | No tokens in stdout/stderr, no secrets in metadata fields |

Never assume CI auto-expiry deletes every copy immediately: logs, registry caches, backups, and reporting backends may follow different policies. Verify each storage system separately when timed deletion is required.

## 7. Practice: Publishing Only Selected Outputs and Checking Logs

This lab uses **dummy data** and needs no private registry account. Environment: Docker with Buildx/BuildKit and Bash on Linux or WSL; needs initial access to the Alpine base image. Run inside an isolated test directory. Objectives:

1. Generate an internal file in the build stage without carrying it into the runtime image.
2. Supply a dummy secret via BuildKit mount without writing it to logs/layers.
3. Verify both the file and secret are absent from the runtime stage; scan build logs for the dummy pattern.

### Step 1 — Create the Test Dockerfile

```bash
mkdir -p artifact-log-lab
cd artifact-log-lab
cat > Dockerfile <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS build

RUN --mount=type=secret,id=demo,required=true \
    test -s /run/secrets/demo \
    && mkdir -p /export /work \
    && printf '%s\n' 'release-ok' > /export/result.txt \
    && printf '%s\n' 'internal-only-qa' > /work/diagnostics.txt

FROM alpine:3.23 AS runtime
COPY --from=build /export/result.txt /app/result.txt
USER 65534:65534
CMD ["cat", "/app/result.txt"]
EOF
```

Create dummy data and restrict the build context:

```bash
printf '%s\n' 'LAB_FAKE_CREDENTIAL_NOT_REAL' > demo-token.txt
chmod 600 demo-token.txt

cat > .dockerignore <<'EOF'
demo-token.txt
lab-build.log
.git
*.env
EOF
```

`demo-token.txt` is excluded from the context by `.dockerignore` yet deliberately delivered via `--secret src=...`. The secret appears only during the first `RUN` of the build stage and the Dockerfile prints no value. `/work/diagnostics.txt` holds harmless internal text to illustrate intermediate artifacts that can remain in build stages/caches.

### Step 2 — Build and Verify Zero Log Leakage

```bash
if ! docker buildx build \
  --no-cache \
  --secret id=demo,src=./demo-token.txt \
  --progress=plain \
  --load -t artifact-log-lab:local . > lab-build.log 2>&1; then
  printf '%s\n' 'FAIL: Docker build failed; inspect local lab log' >&2
  exit 1
fi

if grep -q 'LAB_FAKE_CREDENTIAL_NOT_REAL' lab-build.log; then
  printf '%s\n' 'FAIL: marker found in build log' >&2
  exit 1
else
  printf '%s\n' 'PASS: no fake credential marker in build log'
fi
```

Because the lab uses a **dummy** token, scanning the log this way is safe. **Never** save full logs potentially holding real credentials inside the workspace and upload them to CI. In real environments, run scanners inside trusted zones and report masked matches only. If the build fails, inspect relevant error lines of `lab-build.log` without printing sensitive values; mark PASS only when the build exits cleanly.

### Step 3 — Inspect the Final Image

```bash
docker run --rm artifact-log-lab:local

docker run --rm artifact-log-lab:local sh -c \
  'test ! -e /work/diagnostics.txt &&
   test ! -e /run/secrets/demo &&
   grep -qx release-ok /app/result.txt'

docker image inspect artifact-log-lab:local --format '{{json .Config.Env}}'
docker history --no-trunc artifact-log-lab:local
```

**Expected result:** container prints `release-ok`; existence checks exit 0; neither `/work/diagnostics.txt` nor `/run/secrets/demo` exists in the final container filesystem. Image config/history contain no dummy secret value.

Verification limits note: `docker history` of the final image and runtime filesystem checks **do not prove** builder caches, registry caches, CI artifact stores, or log backends are clean. Intermediate stages can still persist in builder cache, and files written by scripts into layers could sit there. This lab primarily verifies output boundaries and no active printing of the dummy marker.

### Step 4 — Controlled Failure Test

Rebuild while intentionally **omitting** the secret:

```bash
docker buildx build --no-cache --load -t artifact-log-lab:missing .
```

The build must fail at `RUN --mount=type=secret,id=demo,required=true`. This is *fail-closed* behavior preventing silent runs missing auth inputs. Imagine adding `COPY --from=build /work /work` to the runtime stage: `/work/diagnostics.txt` would appear and the non-existence check in Step 3 would catch that regression.

After the lab, delete `demo-token.txt` and `lab-build.log` from your **test directory** per local cleanup procedures; never push them to a repository. On shared builders, cache cleanup follows administrator policies—never arbitrarily wipe caches belonging to other projects or users.

## 8. Additional Checks for Real Pipelines

The lab proves one case. In real applications, place checks before publishing artifacts/images:

| Check | Action | Passing condition |
| --- | --- | --- |
| Output inventory | List files in `dist/`, `release/`, `reports/` before upload | Only approved files remain; no hidden files, backups, or unneeded dumps |
| Secret scan | Scan binaries, image filesystems, artifacts, and collected logs in trusted zone | Zero unhandled leak findings; never echo literal matches to logs |
| Dockerfile review | Inspect `COPY`, `ADD`, `ARG`, `ENV`, `RUN`, `--secret` | No secrets in build args; selective `COPY --from` across stages |
| Cache review | Check builder config, `cache-to`, `cache-from`, and registry permissions | Sensitive intermediate caches never exposed beyond trusted groups |
| CI permissions | Review tokens, PR triggers, runner privileges, and who can download artifacts/logs | Least privilege; no secrets given to untrusted workflows/code |
| Artifact integrity | Hash outputs, bind commit/build ID, sign/verify per policy | Artifacts handed to deploy are verified from trusted origin |
| Retention | Audit retention windows for artifacts, logs, builder/registry caches, and backups | Matches policy and has assigned owners |

Never rely solely on simple string searches to conclude "no secrets": credentials can be base64-encoded, split across chunks, embedded in pre-signed URLs, or compiled into binaries. Use dedicated tools (pattern + entropy detection) alongside manual review, still keeping matched values out of logs.

### Suggested Pre-Publish Control Gate

```mermaid
flowchart TD
    A["Build / test"] --> B["Inventory outputs"]
    B --> C{"Disallowed files present?"}
    C -- "Yes" --> X["Fail and remediate"]
    C -- "No" --> D["Scan secrets and assess metadata"]
    D --> E{"Unhandled findings?"}
    E -- "Yes" --> X
    E -- "No" --> F["Verify digests / provenance"]
    F --> G{"Permission and retention policies met?"}
    G -- "No" --> X
    G -- "Yes" --> H["Publish artifact / image"]
```

Typically run these checks before pushing to broader repositories. When systems cannot inspect every byte before publish, document limits, narrow read permissions, and establish rapid revocation.

## 9. Incident Response When Logs or Artifacts Expose Data

Suppose a pipeline accidentally prints a registry access token to logs and also uploads a debug file containing the token. Response does not stop at deleting one log line:

1. **Isolate the leak source:** stop or fix the offending job/script, disable sharing on related artifacts/links, and restrict log viewership via platform controls.
2. **Invalidate credentials:** revoke/rotate tokens immediately per risk severity; if a key holds broad privileges, coordinate with system owners to re-issue least-privilege replacements.
3. **Determine storage scope:** check job logs, centralized logs, CI artifacts, images/layers, builder caches, registry caches, backups, and recorded downloads. Deleting in one place does not erase copies elsewhere.
4. **Assess access and abuse:** inspect audit logs, artifact downloads, credential usage events, and registry activity during the exposure window.
5. **Sanitize and re-release:** fix scripts/Dockerfiles, rebuild cleanly in a trusted environment, verify outputs/logs, yank affected artifacts, and replace released references as appropriate.
6. **Document and prevent:** build a timeline, describe affected data, add checks and access restrictions, update runbooks, and follow organizational notification processes if sensitive data was exposed.

When collecting investigative evidence, never copy verbatim tokens into tickets, chats, screenshots, or reports. Use redacted identifiers, hashes, or non-sensitive fingerprints in authorized evidence vaults.

## 10. Common Misconceptions

| Claim | Accurate explanation |
| --- | --- |
| "Using multi-stage builds eliminates all intermediate artifacts." | Final images may be minimal, yet builder caches, workspaces, and CI artifact stores have independent lifecycles. |
| "Secret mounts mean no script can leak the secret." | Mounts prevent automatic layer commits; scripts can still print, send, or copy secrets to files. |
| "Deleting a file in the next `RUN` removes it from all layers." | Prior layers can retain contents; prevent writing sensitive data in the first place. |
| "Logs are masked, so they're definitely safe." | Masking can miss transformed tokens, signed URLs, headers, or copies in log backends. |
| "A checksum proves the artifact came from official CI." | Checksums only help when the reference itself is trusted; provenance requires proper signing/attestation. |
| "We only need to set retention on uploaded artifacts." | Job logs, runner disks, caches, registries, and backups must be evaluated independently. |
| "SBOMs and provenance can always be public." | Metadata can reveal private packages, internal URLs, and layouts; classify by contents. |

## 11. DevSecOps Project Adoption Checklist

- [ ] Inventoried build outputs and storage locations: runner, builder cache, CI artifact store, registry, log backend, backups.
- [ ] Classified artifacts/logs by sensitivity with clear owners, ACLs, and retention.
- [ ] Dockerfiles use appropriate multi-stage designs and allowlisted `COPY --from`; release only needed files.
- [ ] `.dockerignore` blocks secrets, local configs, and unneeded reports/dumps from context.
- [ ] Build-time secrets use temporary injection mechanisms; never in `ARG`/`ENV`/layers, never printed to stdout/stderr.
- [ ] No shell tracing or verbose HTTP enabled during credentialed steps; error logs expose no sensitive values.
- [ ] CI uploads only an approved file list after content checks; never upload the whole workspace by default.
- [ ] Builders/caches have proper access controls; cache exports/imports evaluated, especially intermediate layers.
- [ ] Artifacts/images bound to digests, build ID/commits, and origin verification as required; metadata reviewed.
- [ ] Never grant secrets to builds from untrusted code; runners and CI service accounts hold only needed privileges.
- [ ] Secret scanning and artifact verification integrated into pipelines; never log verbatim matches.
- [ ] Procedures ready to revoke secrets, tighten log/artifact access, and locate copies during incidents.

## Self-Check Questions

1. Why can outputs deleted before the final stage still appear in builder cache?
2. What distinguishes a `cache mount`, a `layer cache`, and a `CI artifact`?
3. When should source maps or debug reports be kept, and who should be allowed to download them?
4. If no token appears in `docker history`, where else must you check?
5. When a token leaks into CI logs, why must the token still be revoked even after deleting the log?
6. How do you design a control gate that releases only verified artifacts with authenticated provenance?

**Key focus:** protecting intermediate artifacts and build logs means **controlling the entire data path**, not simply shrinking the final image. When outputs are curated deliberately, secrets are never written down, caches/logs are governed by permissions and retention, and digest/provenance checks are in place, builds produce trustworthy evidence supporting downstream scanning, SBOMs, registry protection, and safe workload deployment.
