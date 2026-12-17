# Hardening an Application Image from a High-Risk Dockerfile

## Lesson Objectives and Safety Contract

In the **Integrated Exercises** chapter of the **`DEVSECOPS_CONTAINER_SECURITY`** module, learners connect the entire container security chain: Dockerfile design, build context and secrets management, image/layer controls, Linux privilege restriction, vulnerability and SBOM checking, digest/signature verification, Kubernetes/Pod Security policies, runtime monitoring, and incident response. The lesson revolves around a practical requirement: **take an application Dockerfile with multiple risks, fix it into a verifiable build-and-run workflow, without turning the tests into a hazard to the system.**

**Upon completion, learners can:**

1. Read a legacy Dockerfile, identify risks by instruction, and map them to a threat model.
2. Choose appropriate remediations: trusted base image pinned by digest; multi-stage; minimal build context; removing secrets from `ARG`/`ENV` and layers; producing a functional binary or runtime with minimal privileges; running non-root with a read-only root filesystem where appropriate.
3. Build a **Go HTTP application using only the standard library**, a hardened multi-stage Dockerfile, and a `.dockerignore` limiting source files included in the build.
4. Verify **functional correctness** alongside image/runtime properties: no sample tokens, non-root execution, no shell dependency in the final image, exec-form ENTRYPOINT, and restricted capabilities and resources at runtime.
5. Distinguish **build-time hardening** from **run-time hardening**, Kubernetes securityContext, Pod Security Admission (PSA), and admission verification of image signatures.
6. Build a pipeline controlling dependencies/SBOM/vulnerabilities, provenance, OCI digests, signatures, and rollout; understand what a scan result does **not** prove.
7. Produce **reproducible test evidence** with expected/observed, version/digest, scope, error class, and PASS/FAIL/INCONCLUSIVE status.
8. Handle a scenario where a legacy image is found to contain vulnerabilities or exposed credentials, with containment and recovery without losing evidence.

> **Boundary:** The risky Dockerfile below is a **sample for analysis only—do not build, push, or deploy it**. The `docker build`/`docker run` commands are intended only for **lab machines or daemons authorized by the owner**, using dummy public source code, no secrets, no Docker socket mount, no `--privileged`, and no host filesystem mount. Kubernetes examples use only **metadata reads** or **`--dry-run=server` on an approved sandbox**, without creating privileged workloads on a shared cluster. During the authoring of this lesson, **no runtime lab or image scan was executed**.

## 1. Context: From a "Buildable" Dockerfile to a Trusted Image

### 1.1. Why Is a Dockerfile an Attack Surface?

A Dockerfile determines the **base image source**, the order of copying code and dependencies, the programs/commands run during build, which artifacts enter the final image, the default user, and how the process starts. If the build context contains `.env`, SSH private keys, or internal documents and runs `COPY . .`, that data can be baked into the image/layers/cache or logs. If running as root, root inside a container generally has more capabilities than a non-root process even though it does not automatically equal root on the host. If a base tag is mutable or dependency resolution is uncontrolled, the same Dockerfile can produce different artifacts without visibility into where the change came from.

A Dockerfile is only **one part**. The Docker daemon, builder, CI runner, registry credentials, Kubernetes ServiceAccount, host kernel, network policy, and image signer each carry their own permissions. Therefore, the exercise has **two axes**: sanitizing the artifact **and** proving appropriate execution configuration.

### 1.2. Map of Defensive Barriers

```mermaid
flowchart LR
    SRC[Source code and review] --> CONTEXT[Build context and ignore rules]
    CONTEXT --> BUILDER[Trusted pinned builder + isolated CI]
    BUILDER --> TEST[Unit tests + dependency and secret checks]
    TEST --> IMAGE[Minimal non-root final image]
    IMAGE --> SBOM[SBOM + vulnerability findings]
    SBOM --> SIGN[Digest + signature + provenance]
    SIGN --> REG[OCI registry and release gate]
    REG --> ADM[Kubernetes admission + Pod Security]
    ADM --> RUN[Restricted runtime + telemetry]
    RUN --> IR[Findings + remediation + verified rebuild]
    IR --> SRC
```

### 1.3. Concepts That Must Not Be Conflated

| Concept | Question Answered | What It Does **Not** Guarantee |
| --- | --- | --- |
| `FROM` pinned by digest | Which exact base content was used? | That the base has no CVEs or is not malicious |
| Multi-stage | Which artifacts were transferred into the final stage? | That the builder/source is not compromised |
| Non-root `USER` | What is the default UID/GID when the container starts? | No privilege escalation via Pod overrides/capabilities/host mounts |
| `.dockerignore` | Which files are excluded from the sent build context? | That all secrets have been purged from Git history/cache |
| `readOnlyRootFilesystem` | Is the root filesystem's writable layer locked at runtime? | That all volumes are read-only or the filesystem holds no secrets |
| Vulnerability scanning | Which CVEs/package findings did the scanner see against the DB at that time? | That no unknown vulnerabilities or exploitable behaviors exist |
| SBOM | Which components can be inventoried in the artifact? | That the SBOM itself proves integrity/trust or absolute completeness |
| OCI digest | Which manifest/index bytes are referenced? | Who published it or from which source it was built |
| Signature/provenance | Who signed the subject digest and from which source/runner per policy? | That the app cannot suffer RCE at runtime |
| PSA Restricted | Does the PodSpec satisfy the relevant Linux/Kubernetes restrictions? | That the image is signed or the workload has no vulnerabilities |
| eBPF/runtime telemetry | Certain process/file/network behaviors observed at runtime? | That every behavior is observable or an attack was prevented |

### 1.4. Overall Acceptance Criteria

The exercise is not graded as "passing" merely because `docker build` returns exit code 0. **Four separate groups of evidence** are required: (A) secure Dockerfile/build context and image config; (B) application functionality running reliably under restricted runtime; (C) scanner/SBOM/signature/provenance/admission meeting current policy; (D) a negative test rejected for the **right reason**, while the positive control is accepted. If a group cannot be run due to missing tooling/registry/sandbox, record `INCONCLUSIVE` rather than self-declaring PASS.

## 2. The Risky Dockerfile — Input Material for Analysis, Do Not Run

### 2.1. Intentionally Flawed Dockerfile Sample

```dockerfile
# VULNERABLE EXAMPLE — KHÔNG BUILD, KHÔNG DEPLOY.
FROM golang:latest

WORKDIR /app
COPY . .

ARG EXTERNAL_BUILD_TOKEN=EXAMPLE_ONLY_NOT_A_SECRET
ENV EXTERNAL_BUILD_TOKEN=$EXTERNAL_BUILD_TOKEN
ENV APP_MODE=production

RUN go mod download
RUN go build -o /usr/local/bin/server .
RUN chmod -R 777 /app

EXPOSE 80
CMD ["sh", "-c", "cd /app && /usr/local/bin/server"]
```

`EXAMPLE_ONLY_NOT_A_SECRET` is only a marker, **not a real credential**. Do not "fix" this example by replacing the marker with a production token; `ARG`/`ENV` and image metadata/layers/build history are not appropriate places for secrets.

### 2.2. Line-by-Line Risk Analysis

| Line/Design | Primary Risk | Recommended Control |
| --- | --- | --- |
| `FROM golang:latest` | Mutable tag; base includes large compiler/toolchain in final image | Choose builder from trusted registry, **pin verified digest**, minimal final stage |
| `COPY . .` | Brings `.git`, `.env`, logs, SSH keys, test secrets into context/image if present | Allowlist-style `.dockerignore` + explicit `COPY` files |
| `ARG EXTERNAL_BUILD_TOKEN` | Build arg may leak via metadata, history, provenance/build logs | Do not pass secrets via build args; use BuildKit secret mounts if genuinely needed |
| `ENV EXTERNAL_BUILD_TOKEN` | Credential persists in final image config and environment | Do not hardcode/inherit secrets in image; runtime SecretStore/mount with ACL |
| `RUN go mod download` without pinned dependencies | Dependency supply-chain and network resolution unchecked | Pin versions/checksums, `go.sum` with deps, trusted proxy/CI gate |
| `go build` in final stage | Compiler, build dependencies, and shell remain in runtime | Multi-stage, copy only the final binary |
| `chmod -R 777` | Grants world-writable permissions to source/config | Minimal file ownership/permissions; no need to write across the app |
| No `USER` | Container typically runs with UID root per image defaults | Numeric non-root `USER`, plus Pod `runAsNonRoot` |
| `EXPOSE 80` | Low port may drive privilege requirements and mislead | Use unprivileged port `8080`, map loopback in local lab |
| `CMD` JSON/exec form still calling `sh -c` | Shell is parent process; signal/exit forwarding may fail | Invoke binary directly with `ENTRYPOINT ["/server"]` and graceful shutdown |
| No resource/runtime limits | CPU/memory/PIDs/caps/mounts are not bounded by Dockerfile | Container run/Kubernetes securityContext/resources/PSA |
| Build-only without tests | A "succeeded" image can still have functional bugs, vulnerabilities, or secrets | Unit/integration/security tests and evidence |

### 2.3. Why Deleting a File in `RUN` After `COPY` Does Not Fix It?

Layered images store filesystem differences across stages/layers. If `COPY . .` placed a sensitive file into a layer and `RUN rm ...` removes it in a later layer, the bytes may **still remain in the previous image layer or build cache**. Not seeing the file at runtime after deletion **does not prove the data was never published**. The right approach is **never to put the file into the build context/stage in the first place**, combining `.dockerignore`, explicit `COPY`, secret scanning, build-cache isolation/retention, and if accidentally exposed, **revoke/rotate at the backend**. A BuildKit secret mount is only safe when build steps do not print or copy the secret into outputs/logs.

### 2.4. The `latest` Tag Is a Provenance Tracking Issue, Not Automatically Malicious

`:latest` makes no version/time commitment; its content can change. Pinning by digest lets you know the **exact base content** at build time, but keeping an old digest too long retains CVEs. Proper governance is **pinning + reviewing digest updates periodically + scanning + provenance**, not "pin once and never upgrade."

## 3. Threat Model for This Exercise

### 3.1. Assets to Protect

- Source code, Git history, dependency manifests/checksums, and test data.
- Build runner, Docker/BuildKit daemon, build cache, registry publisher identity.
- Build/runtime secrets: CI tokens, registry PAT, DB password, signing keys, cloud workload identity.
- Image manifest/digest, SBOM, provenance, signatures, and artifact storage.
- Linux worker nodes, Kubernetes Pod/ServiceAccount/RBAC, host filesystem, and container runtime sockets.
- Application availability, request integrity, user data, and incident evidence.

### 3.2. Entry Paths and Assumed Attacker Capabilities

An attacker or operational mistake could control a malicious pull request, modify `go.mod`/`Dockerfile`, place a `.env` file into the repo, compromise a CI token, push a mutable tag, exploit a package/binary CVE, or achieve RCE in the app after deployment. Targets may include **stealing secrets, altering the image, executing unexpected processes, pivoting to the node, or disrupting service**. Each hypothesis needs a corresponding control; multi-stage alone does not stop a compromised CI runner, and non-root does not automatically restrict cloud IAM permissions.

### 3.3. Trust Boundaries

```mermaid
flowchart TD
    DEV[Developer and source repo] -->|PR review| CI[Trusted isolated CI builder]
    CI -->|Verified digest, SBOM, signed provenance| OCI[Trusted OCI registry]
    OCI -->|Pull/verify| K8S[Kubernetes admission and kubelet]
    K8S -->|Runtime securityContext| NODE[Linux node and container process]
    CI -->|Short lived issuer identity| REG[Registry and signer]
    NODE -->|Scoped runtime identity| DB[Backend API/DB]
    NODE -->|Telemetry| SOC[Monitoring and IR]
```

Each arrow has **different authority holders**. Do not mount the Docker socket inside an application container for "convenient builds"; a rootful daemon socket is a high-authority management API. Do not grant CI builder signing keys to untrusted PR jobs. Do not give an app Pod a broad ClusterRole merely because the image is signed.

### 3.4. Risk Prioritization by Severity

| Threat Hypothesis | Impact | Control Group | Safe Negative Test |
| --- | --- | --- | --- |
| Credential leaked into image | Confidentiality/privilege abuse | Build context hygiene, secrets mount, secret scan | Static scan looking for synthetic marker, no real credentials |
| Publisher swaps tag to different artifact | Integrity | Pin digest, trusted signature/provenance | Offline manifest mismatch fixture, sandbox admission deny |
| Container starts as root | Privilege escalation risk | Image `USER`, Pod non-root, drop caps | Inspect user config; sandbox negative policy fixture |
| Filesystem modified | Integrity/persistence | Read-only rootfs, minimal writable volumes | Local lab start with `--read-only`; never touch host paths |
| Application RCE invokes shell/tools | Process misuse | Scratch/minimal image, seccomp, non-root, detection | Verify shell absence via image metadata/approved container file inspection |
| CVE in runtime components | Exploitability | Multi-stage, minimal final, scanner + patching | SBOM/CVE comparison against DB snapshot |
| Compromised CI builder | Supply-chain | Isolated builder, source review, signing/provenance | Verify provenance issuer/builder identity |
| Privileged/hostPath Pod granted | Host compromise risk | PSA Restricted/admission, workload review | `--dry-run=server` sandbox, never create real unsafe Pod |
| Runtime binary differs from approved digest | Untrusted execution | OCI digest, imageID reconciliation | Compare registry/platform manifest vs Pod imageID |
| Registry/CI logs leak secrets | Credential reuse | Scope/RBAC/retention/redaction | Mock detection/incident tabletop, no real secrets exposed |

### 3.5. What Does "Pass" Mean?

Write **testable security requirements**, for example: `REQ-01` final image `Config.User` is non-root; `REQ-02` final stage contains no compiler; `REQ-03` contains no build-time token; `REQ-04` executable runs on a high port under a read-only rootfs; `REQ-05` source image digest is pinned; `REQ-06` signed subject digest is accepted by admission while unsigned test digest is denied; `REQ-07` privileged/hostPath Pod is denied by PSA; `REQ-08` every finding has evidence and an owner. Requirements that cannot be tested due to missing environment remain **INCONCLUSIVE**—do not delete them from the rubric.

## 4. Lab 0 — Preparing a Small, Clean, Reproducible Project

### 4.1. Files Learners Create on Their Sandbox Machine

The exercise uses **a minimal HTTP service in Go with no third-party libraries**. Learners can create in an authorized lab directory:

```text
secure-image-lab/
├── go.mod
├── main.go
├── main_test.go
├── Dockerfile.secure
└── .dockerignore
```

The code blocks in the following sections are **illustrative contents for learners to create those files**. The worker only writes the assigned Markdown documentation; **do not create the project, modify other repos, or run Docker/Kubernetes**. Without a sandbox and permission to use a Docker daemon, learners still complete the analysis, static checks, and tabletop exercises.

### 4.2. `go.mod` — Standard-Library-Only Module

```go
module example.invalid/secure-image-lab

go 1.24
```

`go 1.24` specifies the **minimum** language/toolchain version, **not a claim that Go 1.24 is still under security support at the time you practice**. The builder must be chosen from a **vendor-supported Go minor version** and pinned by digest per organizational policy. Do not downgrade the compiler just to match a module directive.

### 4.3. `main.go` — HTTP Liveness Without Database/Secret Dependencies

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func routes() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("secure-image-lab\n"))
    })
    return mux
}

func main() {
    ctx, stop := signal.NotifyContext(
        context.Background(), os.Interrupt, syscall.SIGTERM,
    )
    defer stop()

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           routes(),
        ReadHeaderTimeout: 5 * time.Second,
    }
    serveError := make(chan error, 1)
    go func() { serveError <- srv.ListenAndServe() }()

    select {
    case <-ctx.Done():
        // Continue with graceful shutdown.
    case err := <-serveError:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("HTTP server failed: %v", err)
        }
        return
    }
    timeoutCtx, cancel := context.WithTimeout(
        context.Background(), 5*time.Second,
    )
    defer cancel()
    if err := srv.Shutdown(timeoutCtx); err != nil {
        log.Printf("HTTP server shutdown: %v", err)
    }
}
```

**Design rationale:**

- `:8080` is a port that does not require binding a privileged port in standard Linux configurations; network policies/UID/capabilities must still be checked.
- The app writes no files, needs no `/tmp`, and requires no shell or package manager in the final image.
- There is no secret/environment input, so testing "no leaked tokens" can safely use synthetic markers.
- `signal.NotifyContext` handles SIGTERM/SIGINT, and `Shutdown` gives in-flight requests a bounded exit timeout. This is part of PID 1 design; Kubernetes still needs an appropriate `terminationGracePeriodSeconds`.
- The HTTP handler has no real invoice-processing logic; it is a **hardening test fixture** containing no customer data.
- `ReadHeaderTimeout` reduces some slow-header risks; production still needs a reverse proxy, connection/request limits, TLS, structured logs, authentication, rate limits, and application-specific input validation.

### 4.4. `main_test.go` — Positive and Negative Tests

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusOK {
        t.Fatalf("GET /healthz: got %d, want 200", rec.Code)
    }
    if rec.Body.String() != "ok\n" {
        t.Fatalf("GET /healthz body: got %q", rec.Body.String())
    }
}

func TestUnknownRouteReturns404(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/not-found", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusNotFound {
        t.Fatalf("unknown route: got %d, want 404", rec.Code)
    }
}

func TestNonGetHealthzIsRejected(t *testing.T) {
    req := httptest.NewRequest(http.MethodPost, "/healthz", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusMethodNotAllowed {
        t.Fatalf("POST /healthz: got %d, want 405", rec.Code)
    }
}
```

`net/http/httptest` requires no open Internet ports. In Go 1.22+ `ServeMux` supports patterns with HTTP methods; the `go 1.24` directive ensures a newer language version. **Expected:** 3 unit tests PASS when the code is created accurately; this lesson does not claim they were run.

### 4.5. Local Unit Test — Only When the Lab Machine Has a Suitable Go Toolchain

```bash
# Chỉ trên source fixture sạch trong thư mục sandbox.
go version
go test ./...
go vet ./...
```

If the environment lacks Go, the result is `NOT_RUN`; do not run an installer from the Internet via `curl | sh`. If the Go version is too old, use the approved builder in later sections or update the environment via an authorized procedure; do not use an unverified arbitrary compiler.

### 4.6. Tests Are a Foundation, Not Proof of a Signed Image

Unit tests verify routes/HTTP status codes, but do not prove `Dockerfile.secure` pinned the base digest, the image contains no secrets, or Kubernetes policy denied `privileged`. Those checks belong to separate sections; keep **independent test IDs** so a PASS in one step does not mask a FAIL in another.

## 5. Lab 1 — Reducing Build Context with `.dockerignore` and Explicit `COPY`

### 5.1. A Practical Allowlist Example

In the **five-file project from Lab 0**, `.dockerignore` can use a *deny-all then allow required files* pattern:

```dockerignore
# Only files needed by the training build enter the context.
**
!go.mod
!main.go
!main_test.go
!Dockerfile.secure
!.dockerignore
```

Docker supports `.dockerignore` syntax/patterns and `!` exceptions; **order matters**. For complex projects, exceptions for nested directories must be tested against the Docker builder/version's path matching; do not copy ignore patterns blindly. If `go.sum`, `vendor/`, or build configs are needed, **explicitly add the exact files to the allowlist** and review their contents. This lesson intentionally uses no external dependencies beyond the standard library, so there is no `go.sum`.

### 5.2. Why Is Explicit File `COPY` Still Needed?

A `.dockerignore` can be accidentally edited or interpreted differently by builders/toolchains in complex cases. `COPY go.mod main.go main_test.go ./` in the Dockerfile provides an extra layer: only these files enter the builder image, **without sending the entire source root into the final stage**. Combining ignore policy + explicit COPY reduces the chance of secrets accidentally entering a layer.

### 5.3. Negative Fixture on Build Context

Suppose the lab directory contains a `.env` file with the marker string `TRAINING_FAKE_TOKEN_DO_NOT_USE`. **Do not create or use real tokens.** Static tests expect `.env` not to enter the build context; however, **do not rely solely on "file not visible via ls in the final image"** because build cache/layer history may differ. If the marker is found in an artifact, clean the context and rebuild—do not treat `RUN rm .env` in a later stage as a fix.

### 5.4. When Docker Execution Is Not Permitted

Learners can still review `.dockerignore`, line-by-line `COPY`, simulate paths matching the allowlist, and record `STATIC_REVIEW_ONLY`. Do not run `docker save`/`docker history` on unknown-origin images just to satisfy a rubric; deep inspection operations require an approved environment and may involve sensitive data.

### 5.5. Distinguishing Learner Files from Stored Artifacts

In an actual lab, create `main.go`, `main_test.go`, `go.mod`, `Dockerfile.secure`, and `.dockerignore` **only on the learner's machine**. Artifacts submitted to the course platform should consist of **redacted reports, the Dockerfile, test outputs, and digests**; do not upload build caches, registry PATs, private keys, or fake `.env` files to shared repos if prohibited by policy.

## 6. Lab 2 — Hardened Multi-Stage Dockerfile with `scratch` Final Stage

### 6.1. Complete Dockerfile After Selecting a Trusted Builder Digest

```dockerfile
# syntax=docker/dockerfile:1

# Required build arg: reviewed Go builder reference pinned by OCI digest.
# Example FORMAT only:
# docker.io/library/golang:<approved-version>-alpine@sha256:<verified-digest>
ARG BUILDER_REF

FROM ${BUILDER_REF} AS builder
WORKDIR /src

# Build-time only, not inherited into the scratch runtime stage.
ENV CGO_ENABLED=0 GOOS=linux GOTOOLCHAIN=local GOPROXY=off

# Explicitly copy only the reviewed training source files.
COPY go.mod main.go main_test.go ./

# The standard-library-only demo needs no external dependency access.
RUN --network=none go test ./...
RUN --network=none go build -trimpath -buildvcs=false \
    -ldflags="-s -w" -o /out/server .

# Runtime is empty except the statically linked server binary.
FROM scratch AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Important:** This Dockerfile **fails if `BUILDER_REF` is not provided**, and that is intentional. Do not use `:latest` or a fabricated digest just to "make the build run." Learners need the platform to provide **an approved Go builder from a supported version with an OCI digest verified against a trusted registry/index**. `go 1.24` in `go.mod` is only a minimum compiler requirement. The `RUN --network=none` syntax requires a compatible builder/BuildKit Dockerfile frontend.

### 6.2. Why Is a `scratch` Final Stage Appropriate for **This Example**?

The application has a single **`CGO_ENABLED=0`** Go binary serving HTTP only, needing no `sh`, package manager, system passwd database, dynamic shared libraries, timezone files, or trusted CA bundle for outbound TLS. `scratch` starts from an empty filesystem, avoiding transferring the builder's compiler/libraries into the final image. In a production app needing a TLS client, different DNS resolver, timezones, locales, nsswitch, CA certificates, shell-based diagnostics, or writable cache, **add only the minimal required artifacts or pick a distroless/minimal trusted runtime**; do not copy the entire builder filesystem just because one library is missing.

### 6.3. Meaning of `COPY --chown` and `USER`

`COPY --from=builder --chown=65532:65532` transfers **only the binary** from the builder stage, assigning numeric owner/group without needing `/etc/passwd`. `USER 65532:65532` sets the default non-root UID/GID in the image config. However, Docker/Kubernetes can **override the user** via runtime configuration; check both PodSpec `runAsNonRoot`, `runAsUser`, and the actual runtime identity. A numeric non-root UID alone does not stop an attacker from exploiting the kernel; you also need dropped capabilities, no-new-privileges, seccomp, and Pod Security.

### 6.4. Exec Form, Signals, and PID 1

`ENTRYPOINT ["/server"]` does not invoke `sh -c`. The binary becomes the main process, receiving SIGTERM and performing graceful shutdown with a timeout. This makes Kubernetes rollouts/drains safer than shell wrappers that fail to forward signals. **Negative check:** `/bin/sh` is not needed in the final image; **do not** "solve" debugging by adding a BusyBox shell just for `kubectl exec` convenience. Debugging should use logs/telemetry or an approved ephemeral debug flow governed by security policies.

### 6.5. Reproducibility Still Has Limits

Pinning the builder digest, locking source files, disabling Internet downloads during build, and using `-trimpath -buildvcs=false` make builds easier to audit and reduce environment leakage. However, this **does not automatically guarantee bit-for-bit reproducibility** across all OS/arch/Go compiler/flag combinations or filesystem/metadata layers. Record platform, builder digest, source revision, command/version, output artifact digest, and build provenance; if strong reproducible-build assurance is required, perform an independent rebuild in a trusted isolated environment and compare binary/image digests per the relevant standard.

### 6.6. Do Not Treat `scratch` as a Slogan to Apply Everywhere

If a production app runs Python/Java/Node requiring a runtime interpreter/dynamic libraries, `scratch` is usually not a direct option. In that case, use multi-stage, **minimal pinned runtime image** (approved distroless/slim), non-root, allowlisted system packages, CA certs, and appropriate health checks. The learning goal is **verifiably reducing unnecessary surface area**, not forcing every language into a single binary-copy Dockerfile.

### 6.7. Why Doesn't the Example Need `HEALTHCHECK` in the Dockerfile?

A `scratch` image has no `curl`/`wget`/shell to run a traditional probe command. In Kubernetes, an `httpGet` readiness/liveness probe calls the endpoint from kubelet and needs no utility inside the image. Docker does not automatically understand Kubernetes probes; during local `docker run`, use `curl` **from the host sandbox** to verify. You can add a self-contained binary healthcheck if Docker health status is genuinely required, but that must be designed and tested separately; do not add a shell just to get a green health status.

### 6.8. Why Is `GOPROXY=off` Only Suitable for the Demo?

The demo has no external Go modules, so the build can run offline after pulling the trusted builder. A real application with dependencies needs `go.mod/go.sum` verification, module proxy/checksum verification, and caching; setting `GOPROXY=off` without vendoring/provisioning dependencies will break the build. That is a **failure to fix in the dependency workflow**, not a reason to disable checksum verification or pull source via `curl | sh`. Avoid treating "no dependencies" as the default for all Go services.

## 7. BuildKit, Cache, and Secrets: Separating Source from Publisher Identity

### 7.1. Why Should `ARG` and `ENV` Not Contain Secrets?

Docker build args can appear in build metadata, cache/history, or provenance depending on build driver/mode; `ENV` is retained in the image configuration and container environment for that stage. Passing `--build-arg TOKEN=...` is not a secret-management mechanism. Even if `ENV` is cleared in the runtime stage, builder logs/layers/CI traces may already have exposed it. **Do not print real credentials to "verify whether they leaked"**; test with synthetic markers and have a security owner inventory CI variables and artifact history.

### 7.2. What Does BuildKit `--mount=type=secret` Mean?

When a build step genuinely needs to authenticate to a private module repository, BuildKit can mount a **temporary secret for a single `RUN` step**, avoiding `ARG`/`ENV` as credential channels. However, this **does not automatically prevent** the build program from writing the secret to output files/layers, printing the token to logs, or pushing it into build cache. Build step design must review paths, logs, proxy/client settings, and outputs.

The following pseudocode **is not used in the Go stdlib lab and is not a runnable command**:

```dockerfile
# PSEUDOCODE: for a DIFFERENT app that genuinely needs private dependencies.
# Requires BuildKit and an approved secret provider; do not copy to demo.
RUN --mount=type=secret,id=repo_config,required=true \
    trusted_dependency_manager \
      --config /run/secrets/repo_config \
      --download-only --output /tmp/verified-dependencies
```

The name `trusted_dependency_manager` is a placeholder. In production, the real command must **verify checksums/signatures**, avoid writing credentials to files/cache, and exclude unnecessary temporary artifacts from the final stage. The Docker CLI supports `--secret id=repo_config,src=...` with a compatible BuildKit builder, but **no secret needs to be passed** for this exercise.

### 7.3. `--mount=type=ssh` and Private Git

BuildKit SSH forwarding allows a build step to use SSH agent/keys without copying raw private keys into the image, yet it still grants **authentication capability** to that step's process. Use only when source/build steps are trusted, host keys are verified, network/repo scope is narrow, and untrusted CI branches cannot access signer/publisher secrets. Do not mount the entire `~/.ssh` directory into the build context or runtime container.

### 7.4. Is Build Cache a Safe Place to Store Secrets?

No. Build caches/layers can be exported, shared across jobs, or retained by a remote builder. Govern builder credentials, cache isolation, retention, and provenance; do not cache outputs containing raw secrets. When suspecting a credential was copied into an image/layer, prioritize **revoking/rotating at the issuer** and rebuilding from a trusted context—do not merely run `docker builder prune` and declare it fixed. Pruning cache can destroy forensic evidence; handle under IR policy during a real incident.

### 7.5. Do Not Build Untrusted PRs with Signing Credentials

A Dockerfile in a PR can contain `RUN` executing arbitrary programs in the builder context. **Do not give untrusted PR jobs registry push permissions, KMS signing identity, cloud admin, or Kubernetes deploy access.** Use sandbox builders/ephemeral workers, read-only source checkouts, limited networking, isolated caches, separate credential lanes, and manual approvals. Pinning the builder digest does not change the fact that `RUN` in a Dockerfile still executes repository code.

### 7.6. When Third-Party Go Dependencies Must Be Added

For real apps, `go.mod` and `go.sum` must be committed/reviewed; use dependency policies, trusted checksum DB/proxies, and toolchain version checks. `go.sum` does not itself prove a maintainer is trustworthy—it only supports integrity/reproducibility of module resolution. Dependencies can be vendored, though a vendor directory expands the build context and must be scanned. Whenever base/deps are updated, **rebuild, scan, test functionality, and sign the new artifact**.

## 8. Lab 3 — Local Build and Restricted Final Image Inspection

### 8.1. Preconditions

Run only on an **owner-authorized Linux/WSL2 lab machine or Docker Desktop daemon**—do not use a production Docker host, do not mount the Docker socket into an app Pod, and do not copy credentials. Requires a compatible Docker Engine/BuildKit, network access solely to pull the **reviewed builder image**, valid Go source, and sufficient disk/CPU for the build. Do not pull images from `:latest` tags or unknown registries just to make a test pass.

### 8.2. Verifying the Builder Before Building

The platform/trainer provides a reference like `docker.io/library/golang:<approved-supported-version>-alpine@sha256:<verified-manifest-or-index-digest>` with a verified digest. You can run `docker buildx imagetools inspect` to inspect the OCI manifest/index at the approved registry, but you must **cross-check against the security team's release/allowlist**; CLI output alone does not prove signer/provenance. Do not fabricate a digest for the command below.

### 8.3. Build Command — Variable Must Be Filled Accurately by the Learner

```bash
# BASH trên máy lab được phép. Thay toàn bộ placeholder bằng builder
# ref đã được security/platform xác minh. KHÔNG dùng credential thật.
BUILDER_REF='docker.io/library/golang:<approved-version>-alpine@sha256:<verified-digest>'

# Dockerfile.secure cố ý không có default mutable FROM.
docker build --pull --file Dockerfile.secure \
  --build-arg BUILDER_REF="$BUILDER_REF" \
  --tag secure-image-lab:local .
```

**Expected:** The builder image is fetched/verified per the approved ref, `go test ./...` and `go build` succeed in the builder stage, and the final image copies only the binary. **If the placeholder has not been replaced, the build must FAIL** and report `NOT_RUN/PRECONDITION_FAILED`. Do not "fix" it with `golang:latest` to satisfy the rubric, as that defeats the pinning requirement.

### 8.4. Inspecting Required Attributes Without Dumping Secrets

```bash
# Chỉ trên image lab tự tạo, không trên image production có env nhạy cảm.
docker image inspect --format '{{.Config.User}}' secure-image-lab:local
docker image inspect --format '{{json .Config.Entrypoint}}' secure-image-lab:local
docker image inspect --format '{{json .Config.Cmd}}' secure-image-lab:local
docker image inspect --format '{{json .Config.ExposedPorts}}' secure-image-lab:local
docker image inspect --format '{{.Id}}' secure-image-lab:local
```

**Expected:** `Config.User` is `65532:65532`, `Entrypoint` contains `/server`, `ExposedPorts` has `8080/tcp`, and the local image ID is non-empty. `Cmd` may be `null`/empty per the final stage. Do not inspect `Config.Env` on out-of-scope images as it may reveal sensitive data; for the demo, audit using an approved automated secret scanner.

### 8.5. Checking Size and Layers Is Not the Sole Criterion

```bash
docker image ls secure-image-lab:local
docker image history --no-trunc secure-image-lab:local
```

Run `history` only on **lab images with no secrets**, and do not paste full outputs of sensitive images into tickets. `scratch` has no OS package manager, yet the final binary still contains code and the Go standard library that must be scanned by a supported scanner. A tiny image in MB does not guarantee security; a slightly larger image with required CA certificates or TLS libs may be more accurate for the threat model.

### 8.6. Verifying Final Source via Build Stages, Not Trusting Layer Count Alone

A multi-stage Dockerfile can accidentally run `COPY --from=builder / ./` and drag the compiler/tokens into the final stage. Therefore inspect the **Dockerfile graph**, `COPY --from` paths, and build provenance. In this example, there is only `COPY --from=builder ... /out/server /server`. If the build process bakes secrets **into the binary itself** (embedded constants), `scratch` can still leak them; static/secret scanning and source review are required.

### 8.7. When Build Checks Fail

| Error | Possible Cause | Correct Action |
| --- | --- | --- |
| Invalid reference format in `FROM` | Approved digest not filled properly | Record PRECONDITION_FAILED; request exact verified ref |
| Go toolchain too old | Builder version does not satisfy `go.mod` | Select supported version, update digest via review |
| `RUN --network=none` unsupported | Incompatible builder/BuildKit | Record ENVIRONMENT_UNSUPPORTED; upgrade approved trusted builder |
| `go test` fails | Source/route/test regression | Fix code and re-run tests; never skip unit tests |
| Build tries to download modules | External dependency added to app | Design checksum/proxy/vendoring; do not enable uncontrolled network |
| Stage copy cannot find `/out/server` | Wrong build output path | Fix build command, check stage paths |
| Docker daemon permission denied | Not authorized to use daemon | Stop, record NOT_AUTHORIZED; do not request socket mount/privileged arbitrarily |
| Disk/cache full | Lab resource pressure | Stop, handle per owner and retention policy |

## 9. Lab 4 — Running the Image in a Non-Root, Read-Only, Unprivileged Sandbox

### 9.1. Do Not Use the Risky Image from Section 2

The runtime section **applies only to `secure-image-lab:local` built with the hardened Dockerfile from the learner-created lab source**. Do not run the `golang:latest` risky Dockerfile, an image with unknown provenance, or an image containing real secrets. Use only a dedicated/authorized Docker daemon, never a production host.

### 9.2. Running with Explicit Restrictions

The commands below use **Bash/WSL Linux**; PowerShell syntax differs. The container exposes inbound traffic only on host loopback, with small resource limits, no volume mounts, no added capabilities/privileged mode, and a read-only rootfs:

```bash
# Chạy sau khi local build hợp lệ trên Docker daemon lab đã duyệt.
CID=$(docker run -d --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=64 \
  --memory=128m \
  --cpus=0.5 \
  -p 127.0.0.1:18080:8080 \
  secure-image-lab:local)

# Dọn container lab khi shell script thoát.
trap 'docker rm -f "$CID" >/dev/null 2>&1 || true' EXIT
```

**Do not add:** `--privileged`, `--pid=host`, `--network=host`, `-v /:/host`, `-v /var/run/docker.sock:...`, `--cap-add=SYS_ADMIN`. These options expand host/kernel privileges and are unnecessary for the HTTP demo. Local Docker Desktop/WSL2 daemons have distinct architectures; verify effective runtime controls per engine/version.

### 9.3. Positive Check: HTTP Service Still Responds

```bash
# Trên HOST lab, không cần shell/curl trong image scratch.
ready=0
for attempt in 1 2 3 4 5; do
  if curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:18080/healthz; then
    ready=1
    break
  fi
  sleep 1
done
test "$ready" -eq 1

curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/
```

**Expected:** `/healthz` returns `ok` and HTTP 200, `/` returns `secure-image-lab`. If port `18080` is in use, the Docker daemon does not support resource flags, or the app crashes, record `ENVIRONMENT_FAILED`/`INCONCLUSIVE` per evidence; do not relax privileges with `--privileged` to "fix" an error.

### 9.4. Negative Check: Non-Existent Endpoint Is Rejected

```bash
# Trên HOST. Expected HTTP 404 (đo response code), không cần credentials.
curl -sS -o /dev/null -w '%{http_code}\n' --max-time 5 \
  http://127.0.0.1:18080/not-found
```

**Expected:** `404`, matching `main_test.go`. If it returns `200`, check `ServeMux` patterns and source revision (the sample uses `GET /{$}` to match **only the root path**); do not treat an image as "hardened" when functional tests fail.

### 9.5. Inspecting Effective Runtime Flags

```bash
docker container inspect \
  --format '{{.HostConfig.ReadonlyRootfs}}' "$CID"
docker container inspect \
  --format '{{.HostConfig.Privileged}}' "$CID"
docker container inspect \
  --format '{{json .HostConfig.CapDrop}}' "$CID"
docker container inspect \
  --format '{{json .HostConfig.SecurityOpt}}' "$CID"
docker container inspect \
  --format '{{.State.Running}}' "$CID"
docker top "$CID"
```

**Expected:** `ReadonlyRootfs=true`, `Privileged=false`, `CapDrop` contains `ALL`, security options include `no-new-privileges`, `State.Running=true` while the service runs. `docker top` only confirms the process in the local lab; results can vary by host and do not replace checking process identity by UID/GID. A **Rootless Docker daemon** is an additional control on the daemon side, distinct from image non-root `USER` and container capability restrictions.

### 9.6. Negative Check: Verifying the Image Has No Shell

Only on the **lab-built `scratch` final image**, you can attempt to launch `/bin/sh` in a short-lived container with `--network=none` and no volumes:

```bash
# Negative availability test ONLY; expected shell executable absent.
docker run --rm --network none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --entrypoint /bin/sh secure-image-lab:local -c 'id'
```

**Expected:** The runtime returns non-zero and a specific reason such as `/bin/sh: no such file or directory`. Checking **non-zero exit** alone is insufficient: image pull failure, OCI runtime error, or daemon down also return errors; inspect the diagnostic. Absence of a shell reduces abused utilities, **but does not prove malicious code cannot execute**: an attacker can still exploit the process/kernel or invoke syscalls.

### 9.7. Graceful Stop and Cleanup

```bash
# Ngay cả khi app có SIGTERM handler, phải kiểm exit và service logs.
docker logs --tail 20 "$CID"
docker stop --time 10 "$CID"
# Trap ở 9.2 xử lý dọn còn sót khi kết thúc shell.
```

Do not dump arbitrary process environments or mount the host filesystem to debug. `docker logs` of a real app may contain sensitive data; collect logs only for the demo and apply approved retention/redaction. For production Pods, SREs must consider readiness, preStop, termination grace period, and connection draining.

### 9.8. Runtime Lab Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-4
environment: APPROVED_LOCAL_DOCKER_SANDBOX
image: secure-image-lab:local
signed_image_verified: NOT_RUN
image_config_user: NOT_INSPECTED
image_exec_entrypoint: NOT_INSPECTED
healthz_status: NOT_RUN
unknown_route_404: NOT_RUN
readonly_rootfs: NOT_INSPECTED
privileged_false: NOT_INSPECTED
cap_drop_all: NOT_INSPECTED
no_new_privileges: NOT_INSPECTED
shell_absence_diagnostic: NOT_RUN
graceful_stop: NOT_RUN
result: NOT_RUN
```

## 10. Lab 5 — Static Security Checks Without a Docker Daemon

### 10.1. Why Are Static Checks Still Useful?

In a learning environment without Docker permissions, certain properties can still be verified by **reading the Dockerfile, source, build scripts, and ignore files**. Static checks are inexpensive, easy to integrate into CI, and provide early feedback. However, regex/grep has false positives/negatives and does not prove the Dockerfile was built or runtime restrictions were applied. **State clearly that this is static evidence**, not a substitute for inspecting image config.

### 10.2. Inspecting Meaningful Instructions

```bash
# LOCAL, chỉ đọc Dockerfile.secure người học tạo từ bài.
grep -nE '^(ARG|FROM|WORKDIR|ENV|COPY|RUN|USER|EXPOSE|ENTRYPOINT)' \
  ./Dockerfile.secure
```

**Expected:** Includes `ARG BUILDER_REF`, `FROM` builder + `FROM scratch`, explicit `COPY`, `USER 65532:65532`, and exec-form `ENTRYPOINT`. However, a Dockerfile could still receive `ARG BUILDER_REF=evil-ref` in CI or have other source edited; verify **effective build args + trusted builder digest** from CI provenance.

### 10.3. Negative Heuristics Do Not Replace Policy

```bash
# Static heuristic trên chính Dockerfile.secure của lab.
if grep -En 'FROM[[:space:]]+[^ ]*:latest|COPY[[:space:]]+\.[[:space:]]+\.|chmod[[:space:]]+-R[[:space:]]+777|EXTERNAL_BUILD_TOKEN' \
    ./Dockerfile.secure; then
  echo 'STATIC_FINDING: review risky pattern'
else
  echo 'STATIC_HEURISTIC_CLEAR: not a final security PASS'
fi
```

If the regex does not match, you may conclude only that **those specific string patterns were not found**; it can miss other stages, ARG expansion, multiline instructions, malicious dependencies, or copies from untrusted images. Dockerfile linters like **Hadolint** can add more checks if an approved version is available; human review is also needed.

### 10.4. Reviewing Dockerfile Stages with a Checklist

| Check ID | Field Read | Expected | Limitation |
| --- | --- | --- | --- |
| `S01` | `FROM` first stage | Builder version/digest specified by trusted CI | ARG override can change ref |
| `S02` | `FROM scratch` final | Runtime inherits no package manager/builder | Dangerous artifacts could still be copied if path is wrong |
| `S03` | `COPY ...` | Only source files to builder; only binary to final | Binary can still embed secrets |
| `S04` | `ARG/ENV` | No raw tokens/keys | CI logs/cache still need review |
| `S05` | `RUN` | Tests + build need no network in demo | Builder code executes; source must be trusted |
| `S06` | `USER` | Numeric non-root | Runtime can override |
| `S07` | `ENTRYPOINT` | Exec form without shell | Signals/code implementation still need testing |
| `S08` | `EXPOSE` | 8080/tcp | Metadata only, not firewall/network policy |
| `S09` | `.dockerignore` | Deny-all + source file allowlist | Matching must be tested per Docker version |
| `S10` | Deployment PodSpec | `runAsNonRoot`, seccomp, caps, read-only | Admission may not be enforced |

### 10.5. Static Lab Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-5
data_origin: ASSIGNED_DOCKERFILE_SOURCE
static_risky_pattern_review: NOT_RUN
effective_builder_digest_from_ci: NOT_AVAILABLE
allowlist_context_review: NOT_RUN
final_stage_copy_paths_review: NOT_RUN
user_and_entrypoint_review: NOT_RUN
secret_marker_scan: NOT_RUN
linters: NOT_RUN
actual_image_inspection: NOT_RUN
result: INCONCLUSIVE
```

## 11. Measuring Improvement: Before/After and Negative Controls

### 11.1. What Evidence Must Prove Each Change?

| Risk in Initial Dockerfile | Fix in Hardened Version | Required Evidence | Must Not Infer |
| --- | --- | --- | --- |
| Base `latest` | Reviewed builder digest | CI-logged full ref/digest; registry allowlist | Zero CVEs |
| Copy entire context | Deny-all `.dockerignore` + explicit COPY | Allowed paths, no secret marker in artifact | No secrets remain in Git history |
| Token via `ARG/ENV` | Remove token, use secret manager if real app needs it | Image config/history + source audit + issuer check | Deleting variable invalidates old token |
| Compiler in final | Multi-stage builder + scratch | Final Dockerfile paths, image filesystem/SBOM | No bugs in Go binary |
| chmod 777 | Copy binary read-execute, read-only runtime | Source review, service running under `--read-only` | All volumes are safe |
| Root default | `USER 65532:65532` | Image config + Pod securityContext | Kernel/host cannot be exploited |
| Shell entrypoint | Exec-form binary | Image Entrypoint, graceful signal test | App can never suffer RCE |
| Port 80 | Port 8080 | Image EXPOSE, local loopback health check | Port is blocked by network firewall |
| No tests | Unit + runtime + security gates | Test reports + scan/SBOM/attestations | No unknown risks remain |
| No supply-chain policy | Signed OCI digest + provenance/admission | Verification report and Pod imageID mapping | Artifact signer can never be compromised |

### 11.2. When a Negative Control "False-Passes"

If an image fails to run due to a wrong builder ref, that failure cannot be treated as proof that `runAsNonRoot` protected it. If `docker run --entrypoint /bin/sh` fails because the daemon is offline, it does not prove `scratch` lacks a shell. If `kubectl --dry-run=server` gets RBAC `Forbidden`, it does not prove PSA blocked the privileged Pod. You need a **positive control in the same environment** before trusting a negative test.

### 11.3. When a Positive Control "False-Passes"

HTTP 200 does not prove the Docker image pinned its base. A scanner returning zero CVEs does not guarantee the vulnerability DB is up to date. A signed image whose signer/issuer is not on the allowlist still lacks sufficient trust. An API-admitted Pod does not prove the node is running the right digest. Each layer must have **separate evidence and an explicitly stated scope**.

## 12. Lab 6 — Vulnerability Scanning, Secrets Scan, and SBOM

### 12.1. Scanning the Right Target by Stage

In multi-stage builds, the **builder stage** contains the compiler/dependencies that must be managed but will not ship into runtime if `COPY --from` is correct. The **final image** is the deployed artifact, with a different attack surface. Security pipelines can scan both the builder/toolchain and final image under separate risk tiers; do not equate a build-only compiler CVE with an exploitable CVE in final runtime. However, a compromised builder in CI **can alter the binary**, so builder vulnerabilities and provenance still matter.

### 12.2. Scanning Is Not the Same as Inventory

| Activity | Output | Used to Decide What? | Limitations |
| --- | --- | --- | --- |
| SBOM (SPDX/CycloneDX) | Component/package identities, versions, and relationships when supported | Inventory, policy, incident impact analysis | May miss statically linked/binary components |
| Vulnerability scan | CVE/advisory findings, severity, fixed version, data-source timestamp | Patch/mitigate/exception | False positives, advisory mismatch, and unknown vulnerabilities |
| Secret scan | Potential keys/tokens in source/image/artifact | Prevent publishing credentials | Regex/entropy false positives/negatives; does not guarantee zero leaks |
| License/compliance | Package licenses/obligations | Legal/organizational obligations | Does not evaluate runtime privileges |
| Malware/content analysis | Suspicious artifacts/signatures/behavior | Triage/quarantine | Not 100% detection |
| Image signature verification | Artifact identity/issuer/trust | Should release be promoted/admitted? | Does not prove image has zero CVEs |

### 12.3. Syft SBOM Example — Lab Image Only

Assuming `syft` is installed from an approved source at the right tool version; learners **do not download installers via `curl | sh`**:

```bash
# LOCAL lab, image đã được build đúng. Output chỉ chứa artifact demo.
syft secure-image-lab:local -o spdx-json > sbom.lab.spdx.json
```

**Expected:** A parseable SPDX JSON file containing image/binary/component metadata supported by that Syft version. Having no APK/DEB packages in `scratch` does not mean it contains no Go stdlib code; some scanners can detect Go binary build info, with completeness varying by tool/version/build flags. Do not self-grade an SBOM as "100% complete" from a short list.

### 12.4. Trivy Vulnerability + Secret Scan Example

```bash
# Chỉ chạy trên image của lab; yêu cầu Trivy binary/DB nguồn đáng tin.
trivy image --scanners vuln,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  secure-image-lab:local
```

**Note:** Depending on Trivy version/configuration, the scanner may need to download/update the vulnerability DB and secret-scanning rules; in an offline sandbox, the command may fail due to a missing DB. If the DB is stale or unreadable, the status is **INCONCLUSIVE**, not "0 CVEs." HIGH/CRITICAL severity depends on source and risk policy; **do not** use severity alone to ignore a reachable exploit with lower CVSS.

### 12.5. How to Handle a CVE Finding

Record **package/component**, version, CVE/advisory ID, data source, fixed version, image stage, runtime reachability, exploit prerequisites, effective Linux capabilities, exposure (network/data), compensating controls, risk owner, and deadline. Prioritize updating the **builder/runtime base digest** or dependency if a patch is available, then rebuild/test/scan/sign the new artifact. If no patch exists, apply evidenced mitigations (seccomp/non-root/network isolation/config) and a time-bound exception—**never delete the finding from the report**.

### 12.6. A `scratch` Image Still Needs Stdlib Vulnerability Checks

Avoid concluding "no OS packages => no CVEs." A Go binary includes the standard library and application code; CVEs can exist in the toolchain, `net/http`, `crypto/x509`, or linked dependencies. Check the compiler version **that built the binary** and the scanner's Go binary vulnerability coverage. Specifically, `-ldflags="-s -w"` strips symbol/debug metadata, meaning scanners may not always identify all components.

### 12.7. Reconciling the SBOM with the Exact Image Digest

An SBOM generated from local tag `secure-image-lab:local` is evidence of the image **at the time the tool ran**. If the local tag is rebuilt later, the old SBOM does not automatically apply to the new image. When promoting an OCI artifact, bind the SBOM/attestation to the **exact subject digest** and verify it in the release pipeline. For multi-architecture images, SBOM/index-child mapping may be needed per artifact format and policy.

### 12.8. Do Not Record Raw Secrets in Scan Results

Secret scanners can flag strings resembling tokens, private key paths, or certificates. **Do not paste raw finding values into tickets/public CI artifacts.** Record only redacted paths, finding IDs, masked context, and the secret issuer owner. If a real token is suspected in an image or log, **revoke/rotate at the backend verifier**, review build cache/history/registry copies, and rebuild from corrected source.

### 12.9. Scanning Acceptance Criteria

| Test ID | Condition | Expected | INCONCLUSIVE Scenario |
| --- | --- | --- | --- |
| `SCAN-01` | Exact image ID/digest, scanner runs | Report includes tool/DB timestamp | Missing/stale DB or parse error |
| `SCAN-02` | Contains no fake marker token | Secret scan logs no positive marker | Scanner did not run / scope limited to source |
| `SCAN-03` | SBOM export | Valid SPDX/CycloneDX | Empty/unparseable output |
| `SCAN-04` | CVE policy | Findings triaged by stage/exposure | Looking only at exit code without knowing source |
| `SCAN-05` | Base update | New builder digest + new image digest and regression tests | Mutable tag/unknown builder |
| `SCAN-06` | Exception | Owner, rationale, expiry, and alternative controls | Suppressed finding without approval |

### 12.10. Lab 6 Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-6
target_image: secure-image-lab:local
target_oci_digest: NOT_PUBLISHED
syft_version: NOT_VERIFIED
sbom_format: SPDX_JSON
sbom_generated: NOT_RUN
trivy_version: NOT_VERIFIED
vulnerability_database_updated_at: NOT_VERIFIED
vulnerability_scan: NOT_RUN
secret_scan: NOT_RUN
critical_findings: NOT_ASSESSED
high_findings: NOT_ASSESSED
go_stdlib_coverage: NOT_VERIFIED
triage_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
```

## 13. OCI Digest, Image Signing, and Provenance: From Lab Image to Released Artifact

### 13.1. `docker image ID` Is Not Always the Remote Release Digest

`docker image inspect` on a local image provides `Id` (typically tied to config/content identity) but may not yet have registry `RepoDigests`. After pushing, the release pipeline must capture the **OCI manifest/index digest** returned by the registry and associate it with the right tag/architecture. Do not take a local image ID and use it as the signature subject when the provider expects a manifest digest. Distinguish:

- **Mutable tag**: `registry.example.invalid/lab/app:release`, can point to different digests.
- **Manifest digest**: identity of a specific image manifest.
- **Index digest**: identity of a multi-architecture manifest list/OCI image index.
- **Container `imageID`**: runtime-reported resolved/used identity; must be reconciled by CRI/platform and manifest.

### 13.2. Governed Promotion Steps — No Push Commands in Lab

To push an image to a registry, CI needs an **approved publisher identity**, least-privilege token, registry allowlist, artifact scan/SBOM, and an isolated trusted builder. Since this lesson does not own a registry or signing key, **no `docker push` or `cosign sign --key ...` commands with credentials are included**. Instead, learners write a **release change plan** containing the exact source revision, builder digest, final artifact digest, issuer/subject signing identity, attestation policy, and expected admission results.

### 13.3. Sample Release Manifest — Synthetic, Not a Kubernetes Resource

```yaml
# SECURITY RELEASE CONTRACT — template, not actual evidence.
project: secure-image-lab
source_commit: NOT_VERIFIED
builder:
  ref: NOT_PROVIDED
  image_digest: NOT_VERIFIED
  environment: APPROVED_ISOLATED_CI_REQUIRED
final_image:
  repository: registry.example.invalid/training/secure-image-lab
  tag: sandbox-demo
  manifest_or_index_digest: NOT_PUBLISHED
  platform: NOT_VERIFIED
security:
  image_config_nonroot: NOT_VERIFIED
  build_context_allowlist: NOT_VERIFIED
  unit_tests: NOT_RUN
  runtime_restricted_test: NOT_RUN
  sbom: NOT_GENERATED
  vuln_scan: NOT_RUN
  secrets_scan: NOT_RUN
  signature_verification: NOT_RUN
  provenance_verification: NOT_RUN
  expected_signer_issuer: NOT_ASSIGNED
  expected_signer_subject: NOT_ASSIGNED
decision: INCONCLUSIVE
```

### 13.4. Conditions for a Valid Signature

A signature verifier like Cosign needs the **exact image digest**, whether the cryptographic signature is valid, the signer public key/certificate chain, the **OIDC issuer and signer identity** (for keyless), and any additional attestation requirements per policy. A "mathematically valid" signature from an arbitrary key is **not enough**; policy must define **who is authorized to publish images for this repo/workflow/environment**. If the builder/signing identity has been compromised, perform incident response/trust rotation rather than just re-signing the same artifact.

### 13.5. Positive and Negative Tests

| Artifact Fixture in Sandbox Registry | Expected by Image Verifier | Notes |
| --- | --- | --- |
| Signed by approved issuer/subject on exact digest, required attestations present | ALLOW | Only if other Pod config policies also pass |
| Missing required signature on digest | DENY | Registry lookup must succeed before concluding "unsigned" |
| Signature from different key/identity | DENY | Do not accept "any signer" |
| Signature subject points to digest A, Pod ref uses digest B | DENY | Blocks signature reuse/mismatch |
| Signed but missing required provenance | DENY if required by policy | Policy requirement must be explicit |
| Registry/referrer network unavailable | INCONCLUSIVE or DENY per fail-closed | Does not prove image is unsigned |
| Signed/hardened but Pod is privileged | DENY by PSA | Different reason than image signature |

### 13.6. Example **Verify** Command Without Secrets — Only for a Sandbox with Real Artifacts

```bash
# Tham khảo cách xác minh bằng public key (không dùng private key).
# Thay cả URI + digest + key path bằng approved sandbox values.
cosign verify --key ./approved-lab-cosign.pub \
  registry.example.invalid/training/secure-image-lab@sha256:REPLACE_WITH_REAL_DIGEST
```

**Do not run with literal placeholders.** For keyless signing, issuer/identity flags and trust material per Cosign version must be set by the policy owner; a default `cosign verify` without constraining issuer/identity may fail to meet risk policy. A local image not pushed to a registry is not a "signed/verified release" merely because `docker image inspect` succeeds.

### 13.7. CI Provenance Differs from a Signed Dockerfile

A Dockerfile is just one source file; provenance must bind the artifact digest to **source revision, builder identity, parameters, materials, and a signed attestation**. If a PR modifies a Dockerfile to exfiltrate CI secrets, an image signed by a compromised runner can still be malicious. Place CI signing steps in a **protected release lane** separated from untrusted PRs, using short-lived workload identity and an approved builder; store logs/attestations with access control and retention.

### 13.8. Failed Signature Checks: Classify Correctly

If the verifier cannot fetch the signature from the registry due to credentials/mirror/timeout, that is a **verification dependency failure**, distinct from "signature absent" and "signer mismatch." Admission may fail-closed (denying Pod creation) or fail-open depending on policy, but the test report must record the **actual reason**, expected outcome, and risk acceptance. Do not turn "both signed and unsigned are DENIED because the registry is offline" into proof that the signature policy works.

## 14. Lab 7 — Configuring a Kubernetes Pod to Run the Hardened Image

### 14.1. Moving from Image Config to Pod securityContext

`USER 65532:65532` in the Dockerfile sets the default identity. In Kubernetes, `securityContext` can override the image `USER`, and a Pod also has ServiceAccount, volumes, capabilities, seccomp/LSM, host namespaces, and network permissions. A minimal image does not stop a Pod from being created with `privileged: true` or `hostPath` if admission does not block it. Therefore **image hardening must be paired with Pod hardening**.

### 14.2. Hardened Sample Pod — For Fixture Use Only

```yaml
# FILE: pod-secure-fixture.yaml
# REVIEW/DRY-RUN ONLY. Image digest is a placeholder; do not deploy unchanged.
apiVersion: v1
kind: Pod
metadata:
  name: secure-image-lab
  namespace: container-security-lab
  labels:
    app: secure-image-lab
spec:
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/secure-image-lab@sha256:REPLACE_WITH_TRUSTED_DIGEST
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      readinessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 1
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 3
        periodSeconds: 10
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
```

**Do not apply verbatim:** `registry.example.invalid` and the placeholder digest are not real artifacts. To test admission image verification, the platform must provide a **real signed/trusted image** and an authorized sandbox Namespace. If the PodSpec is admitted but the image fails to pull, the error is **registry/placeholder**, not evidence that Pod Security failed.

### 14.3. Why Doesn't the Sample Mount `/tmp`?

The HTTP demo writes no files and needs no writable filesystem, so `readOnlyRootFilesystem: true` requires no exceptions. For real apps needing scratch files, use a **bounded `emptyDir`** mounted at the exact path with appropriate security/permissions—not `chmod 777` or `hostPath`. A writable volume still carries persistence/data leakage risks; constrain `sizeLimit`, owner, `fsGroup` (when needed), retention, and Pod lifecycle.

### 14.4. No `hostPID`, `hostIPC`, `hostNetwork`, or `hostPath`

It is not just about "omitting fields": ensure defaults and admission **do not mutate them into host access**. The app does not need to see host process/IPC/network namespaces, needs no Docker/CRI socket, and needs no host filesystem. Platform-level sensors may have infrastructure exceptions, while app Namespaces keep **PSA Restricted**; do not grant runtime-monitoring privileges to ordinary applications.

### 14.5. `automountServiceAccountToken: false` Applies to the Demo

The application does not call the Kubernetes API, so there is no need to mount a ServiceAccount token into the container. Disabling automount reduces bearer token exposure if the app suffers RCE. For real workloads needing the API, use a projected short-lived token/audience and least-privilege RBAC; **do not assume disabling automount disables cloud workload identity or other secrets**.

### 14.6. PodSpec Controls and Image Config Controls Are Two Layers

| Requirement | Where Set? | When Verified? |
| --- | --- | --- |
| Non-root image default | Dockerfile `USER` | `docker image inspect` |
| Actual Pod non-root | Pod/Container `runAsNonRoot`, `runAsUser` | PodSpec admission + runtime metadata |
| No privileged | Container securityContext | PSA/VAP + runtime inspect |
| No extra capabilities | `capabilities.drop: ["ALL"]` | PSA/CRI status, runtime policy |
| Seccomp | Pod/Container `seccompProfile` | Admission PSS + runtime enforcement |
| No escalation | `allowPrivilegeEscalation: false` | Admission + runtime |
| Read-only root filesystem | `readOnlyRootFilesystem` | Runtime inspector (PSA Restricted does not mandate this field) |
| No ServiceAccount token | `automountServiceAccountToken: false` | PodSpec + runtime mount inventory |
| No excessive resource use | requests/limits/PID policies | Admission/QoS/runtime metrics |
| No outbound by default | NetworkPolicy/CNI and workload identity | CNI policy + flow evidence |

### 14.7. Avoiding Liveness Mischecks Across Environments

Kubelet sends HTTP probes to the Pod IP/port per networking rules; the `scratch` image does not need `curl` to serve requests. If liveness probes are configured too aggressively, the app can restart repeatedly under node load; set `initialDelaySeconds`, thresholds, period, and readiness to match real SLOs. **Liveness is not a signature check**, and a container `READY=1/1` does not prove the image used the right digest/signature.

## 15. Lab 8 — Testing Pod Security and Image Admission with Dry-Run

### 15.1. Conditions and Boundaries

Run only **on the `container-security-lab` sandbox Namespace confirmed by the platform** to have PSA Restricted enforced and an image verifier policy actively enabled. You must have appropriate permission to submit dry-run Pod creation requests, policy/bindings with no exemptions, and signed/unsigned fixture digests prepared in the test registry. Without a sandbox/verifier, perform a tabletop walkthrough and record `NOT_RUN`.

### 15.2. PSA Differs from an Image Signature Verifier

PSA Baseline/Restricted validates certain PodSpec fields (privileged, host namespaces, hostPath, non-root, capabilities, seccomp by version) and **does not check OCI signatures**. A Pod using an unsigned image whose PodSpec meets Restricted **can be allowed by PSA**; a separate image verifier must reject it. A Pod using a signed image with `privileged: true` **must be denied by PSA** in a Restricted Namespace. To prove both, test them **separately**—do not use a single Pod that is both unsigned and privileged and draw a double conclusion.

### 15.3. Kubernetes Metadata Preflight — Read-Only

```bash
# Chỉ trên cluster sandbox do platform owner xác nhận trước.
kubectl config current-context
kubectl get namespace container-security-lab --show-labels
kubectl auth can-i create pods -n container-security-lab
kubectl -n container-security-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase'
```

`can-i=yes` is only an RBAC query and does not authorize testing production. If `no`, do not use `--as` or someone else's `cluster-admin` to bypass permissions; record `NOT_AUTHORIZED`.

### 15.4. Positive Test: Signed Image and Restricted PodSpec

Replace `REPLACE_WITH_TRUSTED_DIGEST` in `pod-secure-fixture.yaml` with the **signed sandbox digest** provided by the owner, keeping the PodSpec unchanged, then:

```bash
# Chỉ DRY-RUN trên sandbox. Không tạo container thật.
kubectl create --dry-run=server -f ./pod-secure-fixture.yaml
```

**Expected:** The request is allowed if all policies, bindings, and registry/trust dependencies work. If denied due to placeholder digest or unavailable registry, the positive control **does not PASS**; do not evaluate negative image tests as valid until the root cause is resolved.

### 15.5. Negative Test 1: Unsigned Image with Valid Pod Config

Create a **copy of the fixture** (on the learner's filesystem only) keeping the positive `securityContext` while changing `image` to a **known unsigned digest provisioned by the platform in the sandbox registry**. Re-run **`--dry-run=server`**. Expected: **DENY from the image verifier** with a reason such as missing trusted signature. Do not count `Forbidden` from RBAC, PSA, invalid image ref, or registry timeout as PASS. A tag lacking the word "signed" does not prove the image is truly unsigned; confirm the precondition with the registry owner.

### 15.6. Negative Test 2: Signed Image with `privileged: true`

Keep the signed/trusted digest and all other PSS fields; enable `privileged` only in the **on-disk Pod fixture**, then run server-side dry-run. Expected: **DENY by PSA Restricted** (or approved config guardrail) with a reason indicating the privileged violation. **Do not remove dry-run if the request is allowed**; that indicates a policy/scope gap to report to platform security, not an invitation to run a real privileged Pod.

### 15.7. Negative Test 3: Isolated `hostPath`

Keep the signed/trusted digest and non-root/seccomp, add **one** `hostPath` volume pointing to `/tmp/container-security-synthetic-do-not-create` and mount it read-only in the fixture, **without running the Pod**. PSA Baseline/Restricted is expected to deny `hostPath` regardless of `readOnly`. Use only a **non-sensitive fake path**—do not test `/etc`, `/var/run/docker.sock`, or real host directories that trigger alerts.

### 15.8. Implementing Verified-Image Policy Is a Platform Responsibility

Kyverno/Cosign/Sigstore Policy Controller/validating webhooks verify signatures/attestations and schemas differently by version. Do not write a CEL `ValidatingAdmissionPolicy` checking only `image.contains('@sha256:')` and claim signature verification: CEL does not fetch OCI referrers or verify issuers/subjects. The platform owns **trust roots, keyless issuers/subjects, policy revisions, namespace selectors, webhook timeouts/failure modes, registry access, and exception TTLs**. Tests must record the verified identity and **denial source**.

### 15.9. Cases Where Admission Returns DENY Yet the Test Is Still INCONCLUSIVE

If a webhook is offline with `failurePolicy=Fail`, the API may deny both signed and unsigned Pods. That demonstrates **fail-closed availability behavior**, not signature classification. If a user lacking `create pods` permission gets RBAC-denied, image verification was never evaluated. If the Pod has schema errors or a missing namespace, the result likewise does not prove PSA. A valid test requires **positive control + isolated negative + exact reason/policy ID**.

### 15.10. Admission Lab Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-8
mode: OPTIONAL_APPROVED_K8S_SERVER_DRY_RUN
cluster_context: NOT_VERIFIED
namespace: container-security-lab
psa_enforce_level: NOT_VERIFIED
psa_policy_version: NOT_VERIFIED
image_verifier_engine_version: NOT_VERIFIED
signature_policy_revision: NOT_VERIFIED
trusted_signed_digest: NOT_PROVIDED
known_unsigned_digest: NOT_PROVIDED
signed_restricted_positive: NOT_RUN
unsigned_restricted_negative: NOT_RUN
signed_privileged_negative: NOT_RUN
signed_hostpath_negative: NOT_RUN
rbac_denial_excluded: NOT_VERIFIED
registry_lookup_healthy: NOT_VERIFIED
denial_source_verified: NOT_VERIFIED
result: INCONCLUSIVE
```

**Important:** Server-side dry-run does not persist Pods, yet admission webhooks may call registry/trust APIs; use only in an approved sandbox and never run negative image tests in production. It does not verify whether the image starts successfully. If a webhook product declares side effects incompatible with dry-run, record `NOT_RUN/INCONCLUSIVE`; do not switch to live apply.

## 16. Lab 9 — Incident Response Tabletop After Releasing a Risky Image

### 16.1. Simulated Scenario

Suppose a team released `invoice-api:release` from a Dockerfile like the one in Section 2. A CI log contains a real publisher credential (details not provided), registry audit shows the mutable tag was pushed again, and the runtime detector reports a new out-of-baseline process in a Pod. Some Pods are still running the old image while others have pulled the new tag. Learners act as DevSecOps/SRE to **build an evidence-backed plan**, without actually revoking tokens or deleting images/Pods on a cluster.

### 16.2. Three Containment Branches to Distinguish

```mermaid
flowchart TD
    ALERT[Suspect credential + image integrity + runtime anomaly] --> EVID[Preserve CI, registry, Pod and runtime evidence]
    EVID --> ID[Issuer and identity containment]
    EVID --> IMG[OCI digest and signer trust containment]
    EVID --> POD[Running Pod and node inventory]
    ID --> REVOKE[Revoke old token, issue scoped new identity]
    IMG --> DENY[Block affected digest/release promotion]
    POD --> ISOLATE[Approved isolation or controlled replacement]
    REVOKE --> VERIFIED[Old negative, new positive, sessions reviewed]
    DENY --> CLEAN[Trusted source/builder rebuild + new signed digest]
    ISOLATE --> CLEAN
    VERIFIED --> RECOVER[Canary and SLO/runtime validation]
    CLEAN --> RECOVER
    RECOVER --> CLOSE[Case closure with residual risk and evidence]
```

**Token revocation:** The token must be rejected at the **exact issuer/verifier** (registry/CI/cloud/API); replacing an `imagePullSecret` is insufficient if the PAT still works at the registry. **Image blocking:** Update CI/registry/admission by **exact digest/index/child manifests**, not just deleting/changing `:release`; running Pods do not stop automatically. **Recovery:** The new image needs a trusted source/builder, SBOM/CVE checks, verified signer/provenance, and matching runtime `imageID`.

### 16.3. Evidence to Preserve Before Destructive Actions

| Type | Metadata Evidence | Why It Matters |
| --- | --- | --- |
| CI | Run ID, source commit, builder identity, credential ID/scope, redacted UTC logs | Determines who had publish rights and the compromise window |
| Registry | Repo, tags->digest history, manifest/index/child IDs, push events | Traces affected artifacts even after tags changed |
| Signature/provenance | Subject digest, issuer/subject, builder/source, trust policy revision | Shows who released the image |
| Kubernetes | Cluster, Namespace, Pod UID, containerID/imageID, ServiceAccount, node | Which Pods are running the suspect artifact? |
| Runtime | Exec/file/network events, source hooks, and loss metrics | Any misuse or telemetry gaps? |
| Backend identity | Old token status, session TTL, replacement scopes, revocation audit | Has the old token truly lost access? |
| SRE | Availability/SLO, readiness, rollout revisions, backup/DR | Containment does not cause data loss or accidental wide outage |

Do not dump `kubectl get secret -o yaml`, `printenv`, registry PATs, or signing private keys into incident tickets. Store evidence in **restricted/append-only storage as appropriate**, with collector, timestamp/clock source, hash/reference, and retention. In a high-severity active compromise, execute emergency containment under the IR commander without over-delaying for perfect logs.

### 16.4. "Image Deleted" and "System Safe" Are Two Different Things

Deleting a registry artifact can erase forensic metadata while cached layers and Pods continue running. A signed image can still be untrusted if the signer/builder was compromised. Replacing a Kubernetes Secret does not invalidate an old DB credential on the DB server. Fixing a Dockerfile and rebuilding does not automatically update running workloads; you must **roll out/replace with the new digest** and verify Pod `imageID`s, readiness, and network/identity state. That is why a **multi-layer response** is mandatory.

### 16.5. A Fictional Timeline

| Time | Event | Evidence | Correct Decision |
| --- | --- | --- | --- |
| 08:00 | CI pipeline builds from unpinned base | Git commit, Dockerfile, build logs | Hold release temporarily, inventory |
| 08:04 | Publisher PAT appears in masked log finding | Scanner/CI run metadata | Verify exposure, revoke at registry owner |
| 08:07 | Tag `release` changes digest A->B | Registry audit | Investigate actor, inspect A/B and source |
| 08:10 | Pod X runs `imageID` belonging to B | Pod UID/containerID/node | Scope affected workloads; do not conclude compromise yet |
| 08:12 | Unexpected shell exec | Runtime sensor, parent process, event outcome | Triage RCE vs debug, preserve evidence |
| 08:20 | IR puts A/B on scoped review/denylist | Policy revision/approver | Block new requests, still need running inventory |
| 08:40 | New image C rebuilt from trusted source | Provenance, SBOM/CVE, signer | Canary test signed/hardened image |
| 09:10 | Old PAT denied, new scoped identity works | Issuer negative/positive test | Credential containment evidence |
| 09:30 | Pods rolled out to C and app SLO stable | Pod imageIDs, health/errors, IR checks | Recovery; do not auto-close while gaps remain |

The timestamps are purely a **data scenario**, not a real incident. If the source signer or builder is still suspected of compromise, **image C—even with a new digest—is not considered trusted** until the root of trust is verified.

### 16.6. Decision Exercises

1. Identify **asset IDs**: registry PAT ID, source revision, builder ID, affected digest(s), signer identity, Pod UID/containerID, and backend secrets used.
2. Specify the **containment order** with approver and rationale: revoke-first for an actively abused credential, or short-window rotate-first if the risk is accepted.
3. List **live Pods** by `imageID` and plan image replacement on controllers; do not rely on mutable tags heuristically.
4. Specify **negative verification** (old PAT denied, affected digest denied) and **positive verification** (new PAT scoped, clean digest accepted, app runtime healthy).
5. Document gaps if registry audit retention is missing, telemetry drops events, or Pod `imageID` is not yet mapped.
6. Propose **regression tests** preventing regression to `FROM :latest`, `COPY . .`, `ENV token`, privileged Pods, and unsigned images.

### 16.7. Tabletop Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-9
incident_id: FICTIONAL-SECURITY-IMAGE-001
incident_class: SUPPLY_CHAIN_AND_RUNTIME_SUSPECTED
actual_breach_confirmed: false
publisher_credential_id: SYNTHETIC
source_commit: NOT_VERIFIED
affected_index_or_manifest_digests: NOT_IDENTIFIED
signer_or_builder_trust: NOT_VERIFIED
running_pods_inventory: NOT_RUN
runtime_sensor_coverage: NOT_VERIFIED
issuer_revocation_old_negative: NOT_RUN
new_publisher_positive_least_privilege: NOT_RUN
image_admission_old_negative: NOT_RUN
image_clean_positive: NOT_RUN
new_workload_runtime_slo: NOT_RUN
evidence_custody: NOT_REVIEWED
closure_decision: INCONCLUSIVE
```

## 17. Lab 10 — Scoring Security Results on Synthetic Data (Offline)

### 17.1. Objective

This lab practices **attributing each test result to the right source** and determining whether a release should be promoted. No Docker, Go, Kubernetes, registry, signing keys, or network are required; only local `jq` if you wish to run it. All data here is **completely synthetic**, not logs from a real CI/cluster.

### 17.2. Set of 15 Synthetic JSONL Test Records

Copy all **15 lines** verbatim into `integrated-security-tests.jsonl` in a personal lab directory:

```jsonl
{"id":"T01","control":"go_unit_tests","expected":"PASS","observed":"PASS","expected_source":"unit","observed_source":"unit"}
{"id":"T02","control":"image_nonroot","expected":"PASS","observed":"PASS","expected_source":"image-config","observed_source":"image-config"}
{"id":"T03","control":"runtime_readonly","expected":"PASS","observed":"PASS","expected_source":"container-runtime","observed_source":"container-runtime"}
{"id":"T04","control":"no_shell_in_scratch","expected":"PASS","observed":"PASS","expected_source":"runtime-exec-diagnostic","observed_source":"runtime-exec-diagnostic"}
{"id":"T05","control":"signed_release_identity","expected":"PASS","observed":"NOT_RUN","expected_source":"signature-verifier","observed_source":"signature-verifier"}
{"id":"T06","control":"unsigned_image_denied","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"image-admission"}
{"id":"T07","control":"privileged_pod_denied","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security"}
{"id":"T08","control":"unsigned_rbac_masked","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"rbac"}
{"id":"T09","control":"vulnerability_db_current","expected":"PASS","observed":"UNKNOWN","expected_source":"vuln-scanner","observed_source":"vuln-scanner"}
{"id":"T10","control":"runtime_imageid_matches","expected":"MATCH","observed":"MISMATCH","expected_source":"runtime-inventory","observed_source":"runtime-inventory"}
{"id":"T11","control":"build_context_no_secret","expected":"PASS","observed":"PASS","expected_source":"static-review","observed_source":"static-review"}
{"id":"T12","control":"signed_hardened_admitted","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission"}
{"id":"T13","control":"wrong_signer_denied","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"image-admission"}
{"id":"T14","control":"registry_outage_failclosed","expected":"DENY","observed":"INCONCLUSIVE","expected_source":"image-admission","observed_source":"registry-error"}
{"id":"T15","control":"builder_digest_pinned","expected":"PASS","observed":"FAIL","expected_source":"ci-policy","observed_source":"ci-policy"}
```

The `expected_source/observed_source` fields here are **custom classifier labels**, not a raw Kubernetes AdmissionReview schema. `T08` intentionally returns DENY from RBAC instead of the image verifier. `T14` records INCONCLUSIVE when signed/unsigned cannot be distinguished due to a registry error. `T10` and `T15` intentionally simulate **failed security gates**, even though nine other tests PASS. Do not report a release PASS based on a green majority.

### 17.3. Parse/Count Once Before Classifying

```bash
# Chạy LOCAL trên JSONL synthetic; không gọi cluster/registry.
jq -s '{
  records: length,
  observed_pass: ([.[] | select(.observed == "PASS")] | length),
  observed_deny: ([.[] | select(.observed == "DENY")] | length),
  observed_allow: ([.[] | select(.observed == "ALLOW")] | length),
  missing_or_unknown: ([.[] | select(
    .observed == "NOT_RUN" or .observed == "UNKNOWN" or
    .observed == "INCONCLUSIVE"
  )] | length)
}' ./integrated-security-tests.jsonl
```

**Expected:** `records=15`, `observed_pass=5` (T01–T04 and T11), `observed_deny=4` (T06–T08, T13), `observed_allow=1` (T12), `missing_or_unknown=3` (T05, T09, T14). The remaining two records are `MISMATCH` (T10) and `FAIL` (T15). This is dataset analysis, not checking a real binary/cluster.

### 17.4. Classifier Accounting for Both Result and Source

```bash
jq -s '
  map(
    if (.observed == "NOT_RUN" or
        .observed == "UNKNOWN" or
        .observed == "INCONCLUSIVE")
    then "INCONCLUSIVE"
    elif .observed != .expected
    then "FAIL"
    elif .observed_source != .expected_source
    then "INCONCLUSIVE"
    else "PASS" end
  )
  | group_by(.)
  | map({decision: .[0], count: length})
' ./integrated-security-tests.jsonl
```

**Expected:** **9 PASS**, **2 FAIL** (`T10`, `T15`), **4 INCONCLUSIVE** (`T05`, `T08`, `T09`, `T14`). Consequently, **release decision = HOLD** because the builder digest is unpinned and the runtime `imageID` mismatches; additionally, signature verification and DB freshness are unverified. Nine PASSes do not cancel out one critical failure.

### 17.5. Exercise: Tracing the Two FAILs

**`T10` imageID mismatch:** Compare the expected digest against the OCI index/child manifest and node architecture, Pod UID, containerID, mutation/admission, and tags/pull policy. It may simply be an **index-vs-child manifest identity difference**, so check the resolver before confirming compromise; until explained/verified, the release identity gate is FAIL/INCONCLUSIVE and held. **`T15` builder digest missing:** Check the effective `--build-arg BUILDER_REF` in the protected CI lane, provenance materials, and tag resolution; if the builder image is unpinned, fix the config and rebuild/re-verify instead of filing a permanent exception.

### 17.6. Exercise on INCONCLUSIVE

`T05` lacks signature verifier execution evidence; `T09` lacks vulnerability DB timestamp; `T14` hit a registry outage; `T08` had only an RBAC denial. Have the appropriate verifier/owner supply evidence in an authorized environment rather than "converting" INCONCLUSIVE to PASS to release early. For lower risk tiers, a risk owner may accept certain controlled gaps, but **must never pretend they were tested**.

### 17.7. Lab 10 Worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-10
data_origin: SYNTHETIC_JSONL
expected_records: 15
jsonl_parse: NOT_RUN
pass_count: NOT_RUN
fail_count: NOT_RUN
inconclusive_count: NOT_RUN
release_decision_from_fixture: HOLD
source_attribution_test: NOT_RUN
actual_signature_or_registry_test: NOT_RUN
actual_docker_or_k8s_test: NOT_RUN
result: NOT_RUN
```

**What may be claimed after this lab:** The learner understands interpreting event/test provenance, handling missing evidence, and applying independent gates. **What may not be claimed:** That a production image was built, signed, deployed, and completely protected.

## 18. Evidence Contract: Turning "Hardened" Claims into Auditable Results

### 18.1. Principles for Building Reports

Security verification results have value when another person can reproduce or cross-check the **same source revision, builder/image digest, policy/scan DB version, timestamp, and expected behavior**. Do not use an "all green" screenshot lacking provenance as sole evidence. Separate **expected** from **observed**, record which commands ran in which environment, and document exceptions/limitations.

### 18.2. A Standardized Test Record

```json
{
  "schema": "org.example.container-hardening.test/v1",
  "exercise_id": "INTEGRATED-HARDENING-LAB",
  "test_id": "RUNTIME-READONLY-001",
  "executed": false,
  "environment": "NOT_VERIFIED",
  "source_revision": "NOT_VERIFIED",
  "builder_ref": "NOT_PROVIDED",
  "target_image": "secure-image-lab:local",
  "target_oci_digest": "NOT_PUBLISHED",
  "policy": {
    "pod_security_level": "NOT_TESTED",
    "image_signature_verifier_revision": "NOT_VERIFIED"
  },
  "expected": {
    "readonly_root_filesystem": true,
    "privileged": false,
    "cap_drop_all": true,
    "http_healthz": 200
  },
  "observed": {
    "readonly_root_filesystem": null,
    "privileged": null,
    "cap_drop_all": null,
    "http_healthz": null
  },
  "evidence_location": "NOT_CAPTURED",
  "result": "NOT_RUN",
  "limitations": [
    "No Docker or Kubernetes commands were executed by document author"
  ]
}
```

**This is an illustrative JSON record in an unexecuted state.** Do not replace `null` with expected values to fake observed results. CI can export result files per organizational schema, but **must never place raw tokens, Pod environments, customer data, or private signing keys** into artifacts.

### 18.3. Evidence Levels

| Level | Evidence | What Can Be Concluded | What Must Not Be Inferred |
| --- | --- | --- | --- |
| `E0` — design | Threat model, checklist, planned test cases | Controls have been defined | That they have been run |
| `E1` — static | Dockerfile/source/ignore review, linter outputs | Certain config/code patterns are correct | That final artifact/runtime passes |
| `E2` — build artifact | CI builder digest/source revision, image config, SBOM/scan | Specific image was built/checked within scope | That signer is trusted or Pod is safe |
| `E3` — supply chain | Signed OCI digest/provenance/registry records | Artifact from trust path is accepted | That runtime is immune to RCE |
| `E4` — admission | Server dry-run signed positive/unsafe negative, denial source | Kubernetes policies apply to tested request/scope | That existing Pods were replaced |
| `E5` — runtime | Pod UID/imageID, restricted securityContext, HTTP/SLO, telemetry | Workload runs the right artifact/controls at check time | That no vulnerabilities of any kind remain |
| `E6` — IR & operations | Identity revocation, node/image inventory, incident decisions | Containment/recovery actions verified within scope | That no unknown risks remain if gaps exist |

**The overall status `CLOSED_VERIFIED` may only be used when the mandatory evidence levels for the risk tier are genuinely complete and signed off by the risk owner.** Without a registry/sandbox for E3/E4/E5, learners can still complete the static learning track but must accurately report the scope: **`E1_STATIC_ONLY`, not E5_FULL_RUNTIME**.

### 18.4. Unified Status Codes

| Status | Definition |
| --- | --- |
| `PASS` | Expected and observed match, right source, sufficient metadata/evidence per test |
| `FAIL` | Control violated or misexecuted, preconditions verified |
| `NOT_RUN` | Check not yet executed, no observed result |
| `NOT_AUTHORIZED` | Learner not granted environment/operation permission |
| `PRECONDITION_FAILED` | Missing builder ref/signed artifact/tool/Namespace before test |
| `INCONCLUSIVE` | Registry timeout, stale scanner DB, ambiguous mapping, partial logs |
| `DEGRADED` | Observability/scanner/admission system operating with reduced features or telemetry loss |
| `EXCEPTION_APPROVED` | Risk owner approved a time-bound exception; not equivalent to PASS |

### 18.5. When Collecting Build Logs

Retain only **timestamps, command/tool versions, exit statuses, hashes/digests, rule IDs, and summaries**; do not share full shell history, `docker inspect` of unrelated images, `--build-arg TOKEN=...`, credentials, or raw environments. CI logs can contain sensitive image repo/branch/actor identities; store them in approved access-controlled storage. When source code is private, recording paths/commit hashes may suffice for review without copying the entire source.

### 18.6. Evidence Matrix Across All Requirements

| Requirement | Preferred Evidence | Test ID | Owner |
| --- | --- | --- | --- |
| Builder version/digest pinned | CI effective arg and provenance | REQ-05/BUILD-01 | CI/platform |
| Build context contains no sensitive files | Ignore+COPY review and secrets scan | REQ-03/CTX-01 | App/DevSecOps |
| Go source functions properly | Unit test output | FUNC-01..03 | App |
| Final image is non-root | Image `Config.User` and Pod securityContext | REQ-01/RUNTIME-01 | App/SRE |
| Compiler not shipped | Multi-stage graph, SBOM/image filesystem | REQ-02/BUILD-02 | CI |
| Binary runs on read-only rootfs | Local restricted runtime test | REQ-04/RUNTIME-02 | SRE |
| Low privileges | CapDrop, seccomp, noNewPrivileges, PSA | RUNTIME-03/ADM-02 | Platform/SRE |
| Package/CVE policy | Scan version/DB/time/trust scope | SCAN-01 | Security |
| SBOM belongs to exact artifact | Signed subject digest and report | SBOM-01 | Supply-chain |
| Release signing/provenance | Verifier issuer/subject/source | REQ-06/ADM-01 | Security |
| Unsigned/unsafe Pods denied | Positive/negative server dry-run + denial source | REQ-07/ADM-03 | Kubernetes platform |
| Runtime runs exact approved digest | Pod imageID/OCI manifest mapping | RUNTIME-04 | SRE |
| Incident path exists | Tabletop/IR runbook and negative tests | REQ-08/IR-01 | IR/SRE |

### 18.7. Submitting Learning Artifacts Properly

For submissions from an authorized lab, the dossier should include: prior Dockerfile (redacted, unexecuted), hardened Dockerfile, `go.mod/main.go/main_test.go`, `.dockerignore`, static/test outputs, image config fields, tool versions/scan DB time, SBOM link, registry digest/signature attestation **if available**, admission positive/negative records **if authorized**, FAIL/gaps table, and remediation notes. Do not upload entire Docker caches, container filesystems, kubeconfigs, signing private keys, or raw `.env` files. Without a cluster/registry, explicitly mark E3–E5 as `NOT_RUN`.

## 19. Turning the Lab into a Secure CI/CD Pipeline

### 19.1. Different Branches Need Different Privilege Levels

**Untrusted pull request lane:** Runs only static checks, unit tests, isolated container build/scan with no production secrets, no production push, and no release signing.  
**Protected release lane:** Reviews/approves source revision, trusted builder/pinned digest, secret-scoped publisher identity, test results, SBOM/CVE, OCI push, image signing/provenance, and optional sandbox admission canary.  
**Deployment lane:** GitOps references only approved immutable digests, policies enforced, workload runtime inventory and SLOs monitored.

Separating lanes reduces the likelihood of a malicious Dockerfile in a PR executing `RUN` with signing publisher secrets. Clean Go source does not make a PR Dockerfile trustworthy; **a Dockerfile itself is executable build instructions**.

### 19.2. Pipeline Contract Pseudo-YAML (Not a Runnable GitHub/GitLab Workflow)

```yaml
# PSEUDOCODE CI CONTRACT - not a runnable workflow.
pipeline: secure-image-release
source:
  branch: PROTECTED_MAIN_ONLY
  revision: REQUIRE_APPROVED_COMMIT
builder:
  image: REQUIRE_SUPPORTED_VERSION_AND_VERIFIED_DIGEST
  isolate_untrusted_prs: true
  buildkit: REQUIRED
  forbid_docker_socket_mount_in_app_pods: true
  secrets_in_build_args: FORBIDDEN
gates:
  - id: lint-and-static-dockerfile
    require: PASS
  - id: go-unit-tests
    require: PASS
  - id: secret-scanning
    require: PASS_WITH_REDACTED_REPORT
  - id: pinned-builder-image-check
    require: PASS
  - id: trusted-multistage-build
    require: PASS
  - id: image-config-and-runtime-restrictions
    require: PASS
  - id: sbom-generation
    require: PASS
  - id: vulnerability-policy
    require: PASS_OR_APPROVED_TIMEBOUND_EXCEPTION
  - id: push-to-approved-oci-registry
    require: EXACT_DIGEST
  - id: sign-and-attest-in-protected-lane
    require: TRUSTED_ISSUER_AND_BUILDER
  - id: image-verifier
    require: POSITIVE_AND_NEGATIVE_CONTROLS
  - id: kubernetes-pod-security-admission
    require: POSITIVE_AND_NEGATIVE_CONTROLS
  - id: approved-canary-runtime
    require: POD_IMAGEID_AND_SLO_VERIFIED
on_failure:
  promote: false
  preserve_restricted_evidence: true
  notify_owner: true
```

Do not copy this pseudo-YAML into CI and claim a gate exists; CI must use **version-accurate product-specific syntax**, with integration tests for shell exit codes, policy tools, and permissions. Secrets must not be placed directly in workflow YAML; use short-lived identity/approved CI secret stores.

### 19.3. Do Not Let Static Scans Mask Dependency Resolution

If unit tests PASS on local Go while CI uses a mutable base, the builder can produce a different binary. If Dockerfile lint PASSes while `BUILDER_REF` comes from an untrusted PR environment variable, an attacker can swap the registry source. Validate CI's effective builder reference against an approved allowlist/digest, protect build parameters, and pin the Go compiler/dependencies. **Build parameters are also provenance materials.**

### 19.4. Scan the Image Before Signing, Re-Verify After Signing

Signing an unscanned image fails to prevent releasing CVEs/secrets; scanning without signing allows artifact substitution after the scan if the promotion path is not digest-bound. A sound pipeline:

1. Build image from approved source/builder.
2. Capture local/registry **artifact identity** and fix the digest.
3. Scan the final image on the exact digest to be promoted; generate SBOM/provenance.
4. Triage vulnerabilities/secrets per policy; do not leak scan outputs.
5. Sign/attest the **exact subject digest** using a protected signer.
6. Verify signature/issuer/subject/attestations before and at admission.
7. Deploy by immutable digest and reconcile actual Pod `imageID`.

Depending on platform, signing/push/scan ordering may vary, **but must never alter the subject digest without re-scanning/re-signing/re-verifying**. Scanning a local tag and then pushing a different image detaches the scan result from the running artifact.

### 19.5. Rollbacks Must Also Follow Trusted Digests

A safe rollback is not `kubectl set image deployment/app app=repo:latest`. Use a **signed/approved release manifest** with exact digest, current secret/identity policy, PodSpec hardening, and threat mitigations. If the prior image had a credential leak or exploited CVE, rolling back to it reopens the incident; rebuild "known-good code" with current secure base/deps and sign a new artifact.

### 19.6. When Policies or Tools Upgrade Versions

Re-test vulnerability scanner/DB compatibility, SBOM parsers, image signer trust policy, BuildKit Dockerfile syntax, Kubernetes Pod Security Standard version, and admission webhooks. A test that PASSes on Ubuntu kernel A/Docker version X/Kubernetes Y does not automatically hold on a different cluster. Record exact versions and audit changes; do not pin tools indefinitely once security fixes exist.

### 19.7. Release Failure Conditions

Default to **HOLD** if credentials appear in image/source/layers, builder provenance is unauthenticated, the final image runs as root against requirements, an unsigned image is admitted in a signer-enforced namespace, a privileged Pod is allowed by PSA, the scanner DB is stale in a risk tier requiring a current DB, or actual runtime `imageID` fails to map to an approved artifact. **Inconclusive** does not mean "ALLOW"; only the risk owner has authority to grant a time-bound exception with compensating controls.

## 20. Acceptance Tests Translatable to CI and Hands-On Labs

### 20.1. Gherkin Describing What Must Be Tested, Without Pretending It Ran

```gherkin
Feature: Harden a risky Dockerfile and prove controls

Scenario: The source service still passes its functional tests
  Given the approved minimal Go HTTP source and supported Go toolchain
  When the unit test suite runs without external dependencies
  Then GET /healthz returns 200 with the expected body
  And an unknown route returns 404
  And POST /healthz returns method-not-allowed

Scenario: The hardened build has a reviewed immutable builder
  Given a supported Go builder OCI reference pinned by verified digest
  And the build context contains only approved source files
  When BuildKit executes the reviewed multi-stage Dockerfile
  Then unit tests and build complete without build-step network access
  And the final stage copies only the static server binary

Scenario: The runtime image does not require root privileges
  Given a local image built from the reviewed Dockerfile
  When an authorized sandbox container runs with readonly rootfs
  And all Linux capabilities are dropped and privilege escalation is disabled
  Then the service responds to its health check on the loopback-mapped port
  And the image configuration has a non-root numeric user

Scenario: No runtime shell is required
  Given the final image uses scratch and contains only the server binary
  When a local sandbox test attempts to start /bin/sh as the entrypoint
  Then the test confirms the shell executable is absent
  And the result is not based only on an unrelated daemon or pull failure

Scenario: The release requires a trusted signature
  Given a sandbox registry with reviewed signed and unsigned image digests
  And an enforced image verification policy
  When an approved dry-run creates a hardened Pod using the unsigned digest
  Then the image verification policy denies the request
  And the denial is not caused by RBAC, PSA or registry transport failure

Scenario: A privileged Pod is rejected independently
  Given a valid signed image that passes image verification
  And a sandbox namespace enforcing Pod Security Restricted
  When a dry-run requests a Pod with privileged true
  Then Pod Security rejects the Pod
  And the result records the policy level and version

Scenario: A healthy signed Pod remains deployable
  Given the trusted signed image and hardened Pod specification
  When the authorized sandbox admission request is tested
  Then the request is allowed by applicable admission policies
  And the test does not claim that the container was actually started

Scenario: A registry outage is not confused with an unsigned image
  Given the registry signature lookup is unavailable in a mocked test
  When a signature verdict cannot be computed
  Then the signature validation result is inconclusive
  And any fail-closed admission rejection is recorded separately

Scenario: Existing workloads are reconciled after release
  Given a newly signed and approved OCI manifest digest
  When an SRE performs the approved canary deployment
  Then the observed Pod imageIDs map to that trusted manifest and platform
  And the service health and resource limits satisfy the rollout policy

Scenario: A leaked credential is not fixed by removing it from a Dockerfile
  Given a credential identifier is reported exposed in build artifacts
  When incident response removes the source leak and rebuilds
  Then the credential issuer also rejects the old credential
  And a new scoped credential and affected image inventory are verified
```

These scenarios are **acceptance criteria to convert into tests**, **not executed results**. Cases whose `When` involves cluster/registry actions must only be executed in an authorized sandbox using platform-provided fixtures. Gherkin cannot substitute for scan evidence, signature trust, or runtime `imageID`.

### 20.2. Matching Scenarios to Threat Hypotheses

| Case | Threat Tested | Positive Control | Negative Control | Decisive Evidence |
| --- | --- | --- | --- | --- |
| FUNC | App broken by hardening | Healthz=200 | Unknown route=404 | Unit results, local HTTP |
| BUILD | Unchecked base/deps swap | Reviewed pinned builder | Unpinned/missing ref rejected by CI | Effective args, source+builder digests |
| CONTEXT | Secret leaked into image | Allowlisted source context | Synthetic marker finding | Context review + secret scan |
| USER | Image/Pod runs as root | UID 65532 | Policy denies root/privileged fixture | Image config + PSA |
| FILE | Writable artifact persistence | Readonly rootfs still healthy | Unexpected write policy test if app has one | Runtime inspect and logs |
| SIGN | Untrusted signed identity | Signed approved digest admitted | Unsigned/wrong signer denied | Signature/verifier issuer/subject |
| PSS | Host privileges granted | Signed/hardened Pod admitted | Privileged/hostPath denied | PSA deny source/version |
| RUNTIME | Wrong image run by node | imageID maps approved digest | Mismatch fixture causes HOLD | Pod UID, manifest index-child mapping |
| INCIDENT | Credential leak despite source fix | Old issuer denial + new positive | Old still accepted -> FAIL | Backend issuer audit |

### 20.3. Which Tests Are *Not* Considered Equivalent?

- **`docker image inspect`** does not replace **`kubectl get pod ... imageID`** because runtime involves mutation/pull/platform resolution.
- **Go unit tests** do not replace **runtime tests** with read-only rootfs/cap drop and memory limits.
- **`trivy image`** does not replace **Cosign signature verification** or producer identity approval.
- **Signed OCI digest** does not replace **PSA Restricted**; a signed image can still be requested to run privileged.
- **PSA deny** does not prove an unsigned image was blocked by the image verifier if the fixture has two violations.
- **`kubectl apply --dry-run=client`** does not send the request through actual server-side admission.
- **A successful CI release** does not prove old tokens were revoked or affected Pods were replaced.

### 20.4. Operationally Meaningful Failure Classification

A test can **FAIL functionally yet PASS a guardrail** (for example, an unsigned image is properly blocked, leaving the rollout with zero replicas because GitOps still points to that image). Conversely, an app returning HTTP 200 whose `imageID` mismatches the signed digest is a **supply-chain failure** requiring HOLD. Reports should have multiple dimensions—`functional_result`, `security_result`, `availability_result`, and `evidence_confidence`—rather than collapsing everything into one green emoji.

### 20.5. Conditions to Avoid Breaking Systems During Testing

Do not "test" by running known risky images, creating `--privileged` Pods in production, mounting host `/etc`/Docker sockets, using real tokens to check if logs leak, breaking registry/CA on an active cluster, or building untrusted PRs with signing keys. Use **synthetic data, static audits, controlled local Docker daemons, server-side dry-run sandboxes, mocked failure modes, and platform-supplied sanitized evidence**.

## 21. Exercise Grading Rubric and Intermediate Statuses

### 21.1. Reference 100-Point Rubric

| Category | Weight | Satisfactory Evidence |
| --- | ---: | --- |
| Initial Dockerfile analysis and threat model | 15 | Clearly identifies each risk, blast radius, and matching control |
| App/test fixture and functionality | 15 | Source/Go tests, expected 200/404/405, graceful shutdown plan |
| Hardened Dockerfile/build context | 20 | Digest-pinned builder, explicit COPY, multi-stage, scratch/non-root/no secrets |
| Runtime restrictions and positive controls | 15 | Image config, read-only/cap-drop/no-new-privileges, loopback health + evidence |
| Scanner/SBOM, signature/provenance | 15 | DB/tool versions, digest/issuer verification, findings/exceptions |
| Kubernetes Pod Security/admission | 10 | Hardened Pod fixture, isolated signed/unsigned/privileged cases with denial source |
| Audit/reporting and incident response | 10 | Evidence matrix, correct INCONCLUSIVE handling, credential/image incident tabletop |
| **Total** | **100** | Do not self-award PASS for unexecuted sections |

**Gating condition:** If a **critical failure** occurs—such as raw secrets in an artifact, unreviewed mutable builder, unsigned production image admitted against policy, or privileged Pod allowed against policy—**do not promote the release** regardless of total score. This score serves **lesson grading** and does not replace organizational risk acceptance. A learner without Docker/Kubernetes access can earn credit for static/tabletop sections, but **must not record integration tests as passed**.

### 21.2. Two Reporting Tiers to State Separately

**Academic exercise status:** Correctly presented the model, built fixtures, and analyzed expected vs. observed.  
**Technical runtime validation status:** Tests ran on the right machine/cluster/registry policy with real outputs/versions/digests/audit. A submission can be **academically complete** while integration tests remain `NOT_RUN` due to unprovisioned environments.

### 21.3. If a Tool Is Not Installed

Do not download arbitrary installers or request `cluster-admin` for points. Record `PRECONDITION_FAILED` with the missing tool/version, use the corresponding static analysis/tabletop, and propose steps for the platform owner. Avoid treating "installed" as proof "scan ran"; the scanner DB could be stale, the executable could be a stub binary, or the policy might be inactive.

### 21.4. If a Test Is Inconclusive

| Situation | Correct Status | Next Step |
| --- | --- | --- |
| Builder ref placeholder unreplaced | PRECONDITION_FAILED | Request exact supported pinned digest |
| No Docker daemon permission | NOT_AUTHORIZED | Static lab only; do not mount socket/privileged |
| Registry pull or signature lookup error | INCONCLUSIVE | Check issuer/registry/cert, owner re-test |
| Scanner vulnerability DB stale | INCONCLUSIVE | Update from trusted source, log DB timestamp |
| Kubernetes namespace lacks image verifier | NOT_APPLICABLE/FAIL_COVERAGE per requirement | Record absence and risk owner |
| Unsigned fixture RBAC-denied | INCONCLUSIVE_FOR_SIGNATURE | Use approved test actor in sandbox |
| Positive signed Pod PSA-denied | FAIL/PRECONDITION_FAILED | Check fixture/schema/PSS mode/reason |
| Local app process crashes | FAIL_FUNCTIONAL | Fix code/health checks; do not relax privileges |
| ImageID differs from index digest | INCONCLUSIVE until child manifest mapped | Explain via OCI registry/runtime metadata |
| Old credential cannot yet be revoked | PARTIAL_CONTAINMENT | Escalate to issuer owner, keep incident open |

### 21.5. When May "Complete" Be Reported?

For authorized lab sections, learners submit **artifact source, actual outputs, image config, scanner/SBOM links, signature/admission evidence if available, environment/versions/digests, and limitations**. For unexecuted parts, record `NOT_RUN` clearly without obfuscation. For real releases, security/CI/SRE owners must sign off, and a critical finding cannot be "legitimized" by a course rubric score.

## 22. Misconceptions When Hardening Dockerfiles and How to Verify

| Misconception or Shortcut | Why It Is Wrong | Evidence/Countermeasure |
| --- | --- | --- |
| "`docker build` returning 0 means the image is safe." | Build success only proves build instructions finished | Tests, scan, provenance, runtime/admission |
| "`FROM golang:latest` always has the latest patches." | Mutable tags shift unpredictably and can go stale | Reviewed digest + scheduled updates |
| "Pinning a digest once lasts forever." | Pinned bases accumulate CVEs over time | Re-scan and update digests per lifecycle |
| "Official FROM names need no provenance verification." | Registry/builder/trust paths still carry risks | Trusted registry/signer/source builder |
| "`COPY . .` is convenient and risk-free in a private repo." | Build context may hold secrets/logs/cache | `.dockerignore` allowlist + explicit COPY |
| "`RUN rm .env` permanently deletes a secret from the image." | File can persist in earlier layers/cache | Never let secrets enter context/layers initially |
| "`ARG TOKEN` is a safe build secret." | Args can leak via metadata/logs/cache/provenance | BuildKit secret mount + trusted step |
| "`ENV TOKEN` is hidden from Docker runtime." | ENV stays in image config/process env | SecretManager/runtime injection with lifecycle |
| "BuildKit secret mount guarantees no leaks." | Build commands can still print/copy the secret | Audit build outputs, logs, cache, backend revoke |
| "Moving `COPY . .` into the builder stage is enough." | Builder stage/cache/CI can leak and runtime copy paths may err | Ignore rules, minimal COPY, stage graph review |
| "Multi-stage automatically removes all malware." | Malicious code can compile into the binary | Source review, trusted builder, tests |
| "`scratch` means zero vulnerabilities." | Static binary/Go stdlib still has CVEs/bugs | Binary-aware scanner, patch/verify toolchain |
| "`scratch` always works for every app." | TLS/CA/libs/files/timezones have requirements | Pick minimal compatible trusted runtime |
| "If app has `USER 65532`, the daemon is unprivileged." | Image user differs from rootless daemon, host namespaces | Runtime engine security + least privilege |
| "`USER` is always respected in Kubernetes." | Pod securityContext can override it | Pod admission + actual runtime |
| "Root inside container equals host root." | User namespaces/capabilities/mounts define distinct boundaries | Check engine and host access; do not assume equivalence |
| "Non-root means RCE is impossible." | Code can be exploited under a non-root UID | Secure code, scanning, LSM, runtime monitoring |
| "`chmod -R 777` fixes every permission error." | Grants world-write access, widening attack surface | Minimal ownership, correct writable paths |
| "`EXPOSE 8080` is a firewall." | EXPOSE is only port metadata | Bind loopback/NetworkPolicy/firewall |
| "No shell means unexploitable." | Attacks can execute binaries/syscalls without a shell | Defense-in-depth, telemetry, least privilege |
| "JSON CMD is always good even if calling `sh -c`." | Exec-form JSON can still intentionally run a shell | Direct ENTRYPOINT binary, signal tests |
| "With `--read-only`, mounts don't need checking." | Volumes and tmpfs can still be writable | Mount inventory, least-privilege paths |
| "Dropping ALL caps makes every syscall safe." | Kernel attack surface/allowed syscalls still remain | Seccomp, AppArmor/SELinux, updates |
| "`no-new-privileges` equals seccomp." | One blocks privilege gain, one restricts syscall surface | Separate controls, test PSS/runtime |
| "Trivy seeing no CVEs = zero CVEs." | DB/data sources/Go binary coverage may have gaps | DB freshness, tool coverage, risk review |
| "An SBOM with one binary proves every component." | Statically linked package detection has limits | Tool/source provenance/cross-checks |
| "Go with no external imports needs no compiler updates." | Go stdlib/toolchain still receives CVE patches | Supported Go builder version |
| "Valid cryptographic signature = trusted signer." | Unknown key/identity can validly sign | Exact issuer/subject allowlist |
| "A signed image cannot contain malicious code." | Compromised builder/signer can still sign | Provenance/source/IR windows |
| "Local image ID is always the registry manifest digest." | OCI config/manifest/index identities differ | Resolve registry subject by digest |
| "Tag `stable` is immutable by naming convention." | Can be retagged or overwritten | Digest pin + registry immutability config |
| "Checking amd64 alone suffices for multi-arch." | Index and child manifests can differ | Platform-by-platform trusted materials |
| "`imagePullPolicy: Always` enforces signed images." | Pull/resolve does not verify signatures | Cryptographic admission verifier |
| "PSA Restricted automatically verifies Cosign." | PSA checks PodSpec, not OCI signers | Separate image signature policy |
| "PSA Restricted requires `readOnlyRootFilesystem`." | PSS Restricted lacks that universal requirement | Additional policy + runtime test |
| "An unsigned + privileged Pod DENIED proves 2 controls." | One policy can mask another | Isolated negative fixtures |
| "RBAC Forbidden proves admission denied an unsigned Pod." | Authorization can block before admission | Source-specific denial evidence |
| "Server-side dry-run runs the real image." | Does not persist/start containers | Actual runtime test is a separate step |
| "Unit tests prove source has no credential leaks." | Tests only check written functionality | Secrets scan/source audit/issuer controls |
| "An all-deny webhook is a security PASS." | Blocks valid workloads and does not classify | Signed positive + unsigned negative |
| "Successful Deployment apply means Pods are ready." | Controller Pod creation can be admission-denied | ReplicaSet events/Pod statuses |
| "Scanning old image then signing new image is valid." | Subject digests differ | Re-scan/re-sign exact artifact |
| "All `NOT_RUN` can be marked PASS if source looks right." | Expected is not observed | Submit only executed evidence |
| "Deleting a compromised tag stops running Pods." | Registry does not control running processes | Runtime Pod imageID inventory/IR |
| "Replacing pull Secret automatically revokes old publisher PAT." | Registry issuer verifies the PAT | Revoke at registry and run negative test |
| "Rolling back to an old image is always safe." | Old digest/secret may still be compromised | Trusted rollback manifest and current policies |

## 23. Integrated Exercise Completion Checklist

### 23.1. Threat Model and Scope Verification

- [ ] Identified this as a lab with a Go HTTP service **containing no real secrets**.
- [ ] Separated image build, Docker daemon, CI builder, OCI registry, Kubernetes, and backend identity into trust boundaries.
- [ ] Defined attack hypotheses: secret leak, mutable base, root default, writable filesystem, untrusted signer, and privileged Pod.
- [ ] Identified asset owners, blast radius, and items to protect.
- [ ] Did not execute the risky Dockerfile or pull unknown-origin images just for demonstration.
- [ ] Did not run `--privileged` or mount host sockets/hostPath on Docker/Kubernetes.
- [ ] Where sandbox/permissions were missing, accurately recorded `NOT_RUN`/`NOT_AUTHORIZED`.

### 23.2. Source and Hardened Dockerfile

- [ ] `go.mod`/`main.go`/`main_test.go` have exact contents and no external dependencies.
- [ ] Unit tests check `/healthz` 200, unknown route 404, and POST `/healthz` 405.
- [ ] Go builder version is supported and OCI ref pins a **verified digest**; CI arg cannot be overridden by untrusted PRs.
- [ ] Deny-all/allowlist `.dockerignore` and explicit `COPY` prevent copying private files.
- [ ] No `COPY . .`, secrets via `ARG/ENV`, `chmod -R 777`, or `FROM :latest` in the hardened path.
- [ ] Multi-stage copies only the binary from builder; no compiler/cache/secrets transferred to final.
- [ ] `CGO_ENABLED=0`, output binary matches platform/arch, and app needs no dynamic libs.
- [ ] `FROM scratch` fits the **HTTP demo** requirements; production apps with dependencies are evaluated separately.
- [ ] Final image has `USER 65532:65532` and exec-form `ENTRYPOINT ["/server"]`.
- [ ] Port is 8080 and the app needs no writable root filesystem.
- [ ] Signal handling supports graceful SIGTERM with appropriate testing.

### 23.3. Build/Secret/Cache Hygiene

- [ ] Build runs on a trusted isolated runner; untrusted PRs cannot use signer/publisher secrets.
- [ ] No raw credentials in source, image config, CI build args, logs, or artifacts.
- [ ] BuildKit `RUN --network=none` used in demo if supported by builder.
- [ ] If app needs private dependencies, use audited secret manager/BuildKit secret mount—never `ARG TOKEN`.
- [ ] Cache isolation/retention and CI artifact access reviewed.
- [ ] `go.sum`/module checksums and dependency allowlist present if real app adds modules.
- [ ] Builder image CVEs reviewed separately from runtime image CVEs; builder compromise not ignored.
- [ ] Build provenance records effective builder ref/digest, source revision, and arguments.

### 23.4. Runtime Hardening

- [ ] Local `docker build` in sandbox PASSED or recorded accurate precondition failure.
- [ ] Image config `User` non-root, direct entrypoint, exposed port 8080.
- [ ] Container runs `--read-only` and `/healthz` still returns 200.
- [ ] Container runs `--cap-drop=ALL` and `--security-opt=no-new-privileges`.
- [ ] Not running privileged, host PID/network namespaces, or mounting Docker socket.
- [ ] Memory, CPU, and PID limits set/verified appropriately for lab.
- [ ] No shell needed in final `scratch` and negative test fails for the right reason (if run).
- [ ] Did not run `docker exec printenv` or dump image secrets.
- [ ] Runtime positive/negative tests include timestamp, tool version, expected/observed.
- [ ] Lab container stopped/cleaned up; port 18080 not left exposed beyond loopback.

### 23.5. SBOM, Vulnerabilities, Signatures, and Admission

- [ ] Scanner/Syft/Trivy tool versions and vulnerability DB age recorded.
- [ ] SBOM generated for exact image ID/digest, not a tag modified after scanning.
- [ ] CVE findings include component/stage/reachability/patch/owner; not suppressed without justification.
- [ ] Secret scan has redacted results; any exposed real credential revoked/rotated at issuer.
- [ ] OCI manifest/index and platform child digests accurately resolved.
- [ ] Final release digest verified by trusted signer/issuer/subject if required by policy.
- [ ] Provenance records source/builder identity; signer trust does not default to "any valid key."
- [ ] Kubernetes PodSpec sets `runAsNonRoot`, `runAsUser`, seccomp `RuntimeDefault`, drop ALL, and no escalation.
- [ ] Read-only rootfs tested by app; not mislabeled as a PSS Restricted requirement.
- [ ] ServiceAccount token not mounted for demo that does not call Kubernetes API.
- [ ] Signed/hardened positive Pod passes sandbox admission, if policy/test environment exists.
- [ ] Unsigned/hardened negative denied by **image verifier** in sandbox, not RBAC.
- [ ] Signed/privileged or hostPath negative denied by **PSA** in sandbox.
- [ ] Running Pod `imageID` mapped to approved digest after real rollout, if applicable.
- [ ] Existing Pods, init/sidecars, Jobs, and controller templates included in compliance scope.

### 23.6. Evidence/IR/Closure

- [ ] Report includes full paths, source revision, builder/image IDs, versions, and environment.
- [ ] Every test includes **expected, observed, source, PASS/FAIL/INCONCLUSIVE/NOT_RUN**.
- [ ] JSONL lab has 15 records, 9 PASS/2 FAIL/4 INCONCLUSIVE if executed.
- [ ] Release decision is HOLD when a critical gate fails even if most tests pass.
- [ ] Tabletop IR covers token revocation at issuer, image digest blocking, running Pod inventory, and clean rebuild.
- [ ] Evidence contains no raw tokens/keys/customer data and is stored in restricted storage.
- [ ] Distinction between static report and live integration evidence is stated.
- [ ] Grader/owner confirms which parts actually ran; placeholders never marked `PASS`.
- [ ] Risk exceptions signed off with expiry, compensating controls, and retest plan.
- [ ] Base/compiler/dependency upgrade schedule and post-update regression tests exist.

### 23.7. Minimum Submission Package

```text
Required:
  - reviewed-vulnerable-dockerfile-analysis.md (analysis only)
  - Dockerfile.secure
  - .dockerignore
  - go.mod, main.go, main_test.go
  - security-control-to-test matrix
  - results with explicit NOT_RUN for unsupported steps
Optional when authorized:
  - redacted unit/build/runtime outputs
  - SBOM file link and scanner/DB version record
  - OCI digest and signature verification attestation
  - sandbox Kubernetes dry-run records
  - approved runtime Pod imageID reconciliation report
Never include:
  - .env or real API tokens
  - private signing keys, kubeconfig or registry PAT
  - raw production process environment
  - Docker daemon socket or host filesystem dump
```

## 24. Self-Assessment Questions and Annotated Answers

### Q1. Why is `FROM golang:latest` not a good choice for an auditable release?

**Answer:** `latest` is a mutable tag; the same Dockerfile at two points in time can resolve to different bases, changing the compiler/dependencies and scan results. Use a **supported trusted builder version + verified digest** governed in CI, while proactively upgrading digests after scan/patch. Pinning a digest does not rid an old base of CVEs.

### Q2. Why is `COPY . .` dangerous even when the source repo is private?

**Answer:** The directory may contain `.env`, keys, build artifacts, Git history, or logs. Docker context/layers/cache/CI can retain that data. Allowlist `.dockerignore` and explicit `COPY` files provide defense-in-depth, but do not automatically purge secrets already in Git history or previously sent.

### Q3. Can a production PAT be passed via `ARG` and deleted in the final stage?

**Answer:** Not recommended. Build args/provenance/history/logs/caches can expose the PAT depending on workflow; `ENV` stores credentials in image config. If private dependencies are genuinely required, use approved BuildKit secret/SSH forwarding in a trusted build step, restrict permissions, and audit outputs; if a credential leaked, **revoke/rotate at the issuer**.

### Q4. What risks does multi-stage reduce and what risks does it not reduce?

**Answer:** It reduces runtime image artifacts by copying only required binaries/configs from the builder, avoiding shipping the compiler/package manager/source into final. However, malicious source code, a compromised builder, a malicious static binary, or leaked tokens inside compiled code can still enter the final image. Source review, isolated builds, vulnerability/secret scanning, and provenance are still required.

### Q5. Why does the demo use `scratch` while a Java/Python app may not be able to?

**Answer:** The demo Go binary builds with `CGO_ENABLED=0`, needing no interpreter/dynamic libs/CA bundles. Java/Python and TLS-client apps have runtime dependencies. Pick a minimal supported runtime image keeping only truly required libs/CA/locales/timezones; do not treat `scratch` as an artificial goal.

### Q6. Does `USER 65532:65532` prove a Pod actually runs non-root?

**Answer:** Not completely. Image config sets a default, but Docker/Kubernetes runtime can override it. Check `Config.User`, Pod `securityContext.runAsUser/runAsNonRoot`, admission policy, and actual runtime identity per scope. Non-root also does not replace rootless daemon, seccomp, capabilities, or patching.

### Q7. Why not add BusyBox to a `scratch` image just for debugging?

**Answer:** It expands the attack surface and defeats the minimal runtime objective. Debug via stdout/stderr logs, telemetry/tracing, or an approved ephemeral debug container under PSS/RBAC when genuinely needed. Lacking a shell removes an abused utility, though it does not prove the workload is immune to RCE.

### Q8. Does `EXPOSE 8080` make the container accept requests only on loopback?

**Answer:** No. `EXPOSE` is only image metadata. In the local lab, Docker `-p 127.0.0.1:18080:8080` binds the published port to loopback via the engine; in Kubernetes, Service/Ingress/NetworkPolicy/CNI govern network paths. Inside, the app listens on `:8080` (all container interfaces).

### Q9. Does `--read-only` guarantee no files can be written?

**Answer:** It locks the root filesystem's writable layer, while other volume/tmpfs mounts may remain writable. A process can also write via sockets/network or backends. Because the demo has no volume mounts and writes no files, the health test under `--read-only` is an important positive check; production apps need a mount inventory.

### Q10. Why not place an API token into an image to serve as a secret-scan negative fixture?

**Answer:** Never use real tokens to generate evidence because scanners, Docker layers, CI logs, or registries become leak vectors. To validate a scanner, use an **unusable synthetic marker** in an owner-approved sandbox file; do not publish artifacts or source containing markers if policy forbids it. Secret scanners also have false negatives; when a real token leaks, revoke at the backend.

### Q11. Can a final image with no package manager still have vulnerabilities?

**Answer:** Yes. The binary/Go stdlib/dependencies and kernel/runtime can have CVEs; scanners may not detect all components inside a static binary. Record Go compiler version, vulnerability DB freshness, SBOM completeness caveats, and runtime mitigations.

### Q12. Can an SBOM of a local tag be used directly as evidence for a pushed image?

**Answer:** Only when linked to the **exact artifact subject digest** of the pushed image and proven unchanged across steps. Local image ID, remote OCI manifest digest, and multi-arch index digest have distinct semantics; use registry/CRI metadata to reconcile. Never attach image A's SBOM to image B merely because they share a tag.

### Q13. Should an image signature from any key be accepted?

**Answer:** No. Policy must verify exact digest, signer key/cert identity, issuer/subject, approved CI builder, and required attestations. An attacker can sign a malicious image with their own key; cryptographic validity does not equal an authorized publisher.

### Q14. Can a signed image be deployed with `privileged: true`?

**Answer:** A signature does not restrict runtime privileges. If PSA Restricted is enforced on the app Namespace, a privileged Pod must be denied; signing the image creates no exemption. Use a positive signed image when testing a privileged-only negative fixture so you **do not confuse it with an image verifier denial**.

### Q15. Why doesn't `kubectl create --dry-run=server` returning Forbidden prove PSA or signer policy?

**Answer:** RBAC may reject Pod creation before admission; schema errors, missing Namespace, or registry timeouts can also fail requests. Read the **denial source/reason, policy revision, and actor scope**; run a signed/hardened positive control and isolated negative fixtures.

### Q16. What does it mean when a Pod is admitted but has no `status.containerStatuses[].imageID` yet?

**Answer:** The Pod may not be scheduled yet, the image not pulled, not started, or runtime status not yet updated. Admission only validates the API request against rules; it does not prove the binary ran. Check Pod events, runtime `imageID`, node architecture, readiness/SLO, and resolution to OCI index/manifest.

### Q17. If the builder digest is unpinned yet unit tests and security scan PASS, is the release safe?

**Answer:** Provenance/builder identity still fails. The same source could be built with a different compiler; scan results apply to the scanned image, while builder trust remains unclear. Policy should **HOLD** until the builder image is pinned, rebuilt, and re-validated. Do not downgrade missing provenance to a "minor warning" if the risk tier requires it.

### Q18. Why isn't a non-zero exit from a negative shell test enough to prove the image lacks a shell?

**Answer:** Non-zero can happen because the daemon is stopped, image not found, permission denied, or registry error. You need a positive check that the image can start and read the diagnostic for missing `/bin/sh`. Do not run real untrusted images to test.

### Q19. If a DB credential leaked in a Dockerfile and was deleted from Git HEAD, can the incident be closed?

**Answer:** No. The old credential may persist in Git history, layers, caches, logs, registries, or attacker devices. IR must identify the DB verifier, revoke/rotate the old credential, distribute the new one to consumers, inspect sessions, rebuild a trusted digest, verify runtime Pods, and preserve evidence.

### Q20. Why shouldn't `PASS` be recorded for Kubernetes exercises without a sandbox?

**Answer:** The lesson only describes fixtures/expected decisions, not live execution. Record `NOT_RUN` and present explanatory reasoning; only collect server-side dry-run evidence once the platform provides a sandbox with policies/verifiers and proper permissions. Do not request `cluster-admin` or run real privileged Pods for credit.

### Q21. If an app needs to write temporary files, should `readOnlyRootFilesystem` be removed?

**Answer:** Prefer mounting a **bounded `emptyDir`/tmpfs/ephemeral storage at the exact writable path**, with proper permissions, lifecycle, and quota. The rest of the root filesystem remains read-only. Do not run `chmod -R 777` across the app or mount a writable host directory. Test positive functionality and negative unexpected write paths if a sandbox exists.

### Q22. What extra checks are needed when asked for multi-architecture builds?

**Answer:** Build provenance per platform, Go `GOOS`/`GOARCH`/`CGO`, image index and child manifests, supported base digests per arch, SBOM/signature subject semantics, and actual Pod `imageID`s/node runtime. Index and child manifest signatures do not necessarily share the same subject; follow exact policy.

### Q23. When can an exception for an unpatched CVE be accepted?

**Answer:** When backed by owner/approval, exploitability/reachability analysis, compensating controls (non-root, seccomp, NetworkPolicy, rate limit), exposure data, deadline, monitoring, and an update plan once a fix ships. "CVE is in the builder" is not automatically a reason to ignore it if the CI runner and signing pipeline can be affected.

### Q24. Why separate academic evaluation from real-world deployment validation?

**Answer:** Learners can understand everything and write accurate test cases without Docker/registry/Kubernetes access. **Knowledge assessment** can PASS; **assessment of active security controls on a cluster** only PASSes with executed evidence in the right environment, version, and scope. Mixing the two leads to misleading security reports.

## 25. Official References, Version Limitations, and Further Reading

### 25.1. Dockerfile/BuildKit and Runtime Security

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): syntax for `FROM`, `ARG`, `ENV`, `COPY`, `USER`, `ENTRYPOINT`, `RUN --network`, and multi-stage instructions.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): copying artifacts between builder/runtime stages.
3. [Docker — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files): ignore syntax, precedence, and context scope.
4. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts/SSH forwarding and credential-protection notes.
5. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): base images, pinning, and maintainability.
6. [Docker — Container run reference](https://docs.docker.com/reference/cli/docker/container/run/): resource limits, `--read-only`, `--cap-drop`, port publishing, user, and process runtime.
7. [Docker Engine — Security](https://docs.docker.com/engine/security/): Linux namespaces, capabilities, daemon authority, rootless/user namespaces, and securing Docker Engine.

### 25.2. Go Source/Runtime and Modules

8. [Go — Module reference](https://go.dev/ref/mod): `go.mod`/`go.sum`, module semantics, and dependency verification.
9. [Go — Go command](https://pkg.go.dev/cmd/go): `go build`, `go test`, `-trimpath`, build env, and build outputs.
10. [Go — net/http](https://pkg.go.dev/net/http): `ServeMux`, HTTP Server, `ReadHeaderTimeout`, `Shutdown`, and route patterns (Go-version dependent).
11. [Go — os/signal](https://pkg.go.dev/os/signal): `signal.NotifyContext`, SIGTERM handling, and graceful shutdown.
12. [Go — Security](https://go.dev/security/): Go toolchain/stdlib vulnerabilities and supported security fixes. Do not infer that the `go.mod` minimum version is a supported toolchain.

### 25.3. Image Supply Chain, SBOM, and Signing

13. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): OCI manifest, config, descriptors/layers, and digest identity.
14. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform index and child manifests.
15. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry distribution, manifest/digest references, and content-addressing.
16. [Sigstore Cosign — Verify](https://docs.sigstore.dev/cosign/verifying/verify/): cryptographic signature verification, issuer/keyless subject policies, and OCI artifact signatures.
17. [SLSA specification](https://slsa.dev/spec/): source/build provenance, attestation, and trusted builder boundaries.
18. [Syft — Software Bill of Materials](https://github.com/anchore/syft): SPDX/CycloneDX export and component inventory.
19. [Trivy — Vulnerability and misconfiguration scanner](https://trivy.dev/): scan capabilities, DB lifecycle, and result semantics; flags depend on version.
20. [SPDX](https://spdx.dev/) and [CycloneDX](https://cyclonedx.org/): SBOM models with distinct semantics/schemas.

### 25.4. Kubernetes Deployment and Admission

21. [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, `allowPrivilegeEscalation`, seccomp, and filesystem options.
22. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted/Privileged rules **by Kubernetes minor version**.
23. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce/audit/warn`, policy version pinning, and exemptions.
24. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags/digests, `imagePullPolicy`, kubelet caching, and platform selection.
25. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): authentication/authorization/admission boundaries and built-in plugins.
26. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod ingress/egress controls and CNI enforcement dependency.
27. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret storage/projection and env/volume update semantics; never hardcode secrets in images.

### 25.5. Threat Model, Secrets, and Incident Response

28. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): security hardening checklist; verify applicability by runtime.
29. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, rotation, auditing, and access controls.
30. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response framework integrated with cybersecurity risk management, preserving evidence/containment/recovery.

### 25.6. Using Reference Material When Learning New Tools/Versions

- **Do not copy blindly:** Dockerfile BuildKit features, Go compiler flags, Kubernetes PSS, image verification policy schemas, and Trivy/Syft outputs change across versions. Pin tool versions and record them in the test report.
- **Do not fabricate image digests:** Obtain exact digests from approved registry/source policies; a fake `sha256:...` string may pass offline parsing but cannot be pulled or signature-verified.
- **Do not assemble trust roots arbitrarily:** Cosign key-based/keyless verification has specific issuer/subject/certificate/trust materials. An "any signer" policy does not meet publisher identity requirements.
- **Do not replace labs with environment exploration:** Without an authorized Kubernetes sandbox or Docker daemon, stick to static/tabletop; never attempt privileged commands, reading Secrets, or altering Namespace labels.
- **Separate sign-off:** Learners confirm they studied/ran the lab; platform/security owners confirm cluster/registry/CI security controls are active. The two decisions are not interchangeable.

## Conclusion

The exercise **"Hardening an Application Image from a High-Risk Dockerfile"** connects the entire `DEVSECOPS_CONTAINER_SECURITY` workflow along a clear path: **identifying an insecure Dockerfile -> defining a threat model -> creating clean app/test fixtures -> minimizing build context and removing secrets from layers -> multi-stage with a digest-pinned trusted builder -> minimal non-root final image -> running read-only/cap-drop/no-new-privileges -> generating SBOM and triaging CVEs -> verifying OCI digest/signature/provenance -> testing Kubernetes Pod Security and image admission -> runtime monitoring/incident response**.

**A small image is not automatically a safe image; a signed image is not automatically a safe Pod; an admitted Pod does not prove the binary ran the right digest.** Learners must test each trust boundary with **independent positive and negative controls**, record tool/DB/kernel/policy versions, distinguish functional failures from missing permissions/registry outages, and submit evidence tied to the right source. If a step was unexecuted or lacked preconditions, record **`NOT_RUN`/`INCONCLUSIVE`** rather than fabricating PASS. If a mandatory control FAILS, **keep the release on HOLD** and address the root cause before promoting.

Across all labs, **never run the risky Dockerfile, mount the Docker socket/host filesystem, create real privileged Pods, use production secrets, or disable admission policies to make tests pass**. The most trustworthy outcome is an application that continues working after hardening with **verifiable evidence at every defensive layer within the approved scope**, not merely a wall of green checkmarks.
