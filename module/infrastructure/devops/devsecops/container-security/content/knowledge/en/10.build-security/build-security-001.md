# Builder Trust Boundaries and Build Context

> **Chapter:** Build Security  
> **Module:** DEVSECOPS_CONTAINER_SECURITY — Container security across build, distribution, and workload execution, covering images, vulnerability scanning, SBOM, registries, privileges, secrets, Kubernetes policies, runtime monitoring, and incident response.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **build context**, **Dockerfile**, **build client**, **builder/BuildKit**, and **output image**; pinpoint when data crosses a trust boundary.
2. Explain why a Dockerfile or source code from a pull request can execute dangerous commands on the builder even when the final image looks normal.
3. Restrict data sent into the context by choosing the right directory, designing `.dockerignore`, and declaring explicit `COPY` instructions.
4. Identify risks of shared builders, remote builders, cache, network inputs, and credentials in CI/CD pipelines.
5. Practice reproducing a simulated data leak, fixing it, using BuildKit secret mounts, and verifying the result themselves.

**Scope:** This lesson focuses on the *boundary before and during the build*. Image scanning, SBOM, image signing/distribution, Pod policies, and runtime security are related protective layers, but they do not replace controlling the builder and context.

## 1. Why Is a Build a Trust Boundary?

The command `docker buildx build -t example/app:dev .` looks like it only creates an image. In reality, it allows a code-execution system (the builder) to read selected inputs, download additional software, run `RUN` commands, create layers/cache, and potentially push the result to a registry. Where the command is issued and where it executes can be two different machines or two different administrative domains.

A **trust boundary** is the point where data, code, access rights, or ownership crosses from a domain of one trust level to another. Across every boundary, you must ask: *Who controls the input? What permissions does the receiving component have? What data can be read or sent outside? What evidence helps verify it?*

~~~mermaid
flowchart LR
  A["Developer / CI<br/>workspace, checkout"] -->|"filtered context"| B["Builder / BuildKit<br/>RUN, COPY, cache"]
  D["Dockerfile + scripts<br/>potentially modified by PR"] -->|"executed commands"| B
  E["Registry, Git, package repo<br/>external inputs"] -->|"base image / dependencies"| B
  S["Secret store / CI identity"] -->|"scoped secret mount"| B
  B -->|"image, metadata"| R["Image store / Registry"]
  B -->|"logs, cache export"| C["Log / Cache store"]
  R -->|"deploy"| P["Runtime / Kubernetes"]
~~~

The diagram does not imply that all components are trustworthy. A builder may trust the Dockerfile but not a dependency; a CI machine may trust code on a release branch but not code from an external fork; a registry may hold an image with the right name whose contents have been replaced if only a mutable tag is referenced.

### Components to Distinguish

| Component | Who provides/controls it? | What can it do? | What to verify |
| --- | --- | --- | --- |
| **Build client** (Docker CLI/Buildx, runner) | Developer or CI system | Select context, Dockerfile, builder, secrets, push permissions, and build parameters | CI identity, token permissions, actual command, and selected builder |
| **Build context** | Local directory, Git URL, tarball, or other source | Provide data for `COPY`, `ADD`, and certain mounts | Correct root directory, ignore rules, allowed file set |
| **Dockerfile and build scripts** | Repo, dependencies, PR submitter | Control `RUN` commands, fetch data over the network, create layers | Who modified it, who reviewed it, install script behavior |
| **Builder/BuildKit** | Local machine, Docker daemon, Kubernetes pod, or build service | Execute build steps, access sources, store cache/logs, and receive secrets | Driver, endpoint, isolation configuration, host/network permissions |
| **Inputs outside context** | Registry, package manager, Git server, URL | Supply base images, packages, additional sources | Digest/commit, origin, checksums/policy for dependencies |
| **Output and cache** | Builder, image store, registry, cache backend | Store layers, metadata, artifacts; can be reused | Read/write permissions, cache origin, traceability, leaked contents |

### Three Commonly Confused Questions

- **"If a file doesn't appear in the final image, does that mean it's safe?"** No. The file may have already been transferred to the builder, read during `RUN`, written to logs, cache, intermediate layers, or transmitted over the network before the final image was created.
- **"The build runs in a container, so it can't touch the host?"** You cannot conclude that. The isolation level depends on the builder type, configuration, and privileges; a runner exposing the Docker socket or a privileged builder has a very large blast radius.
- **"If I use secret mounts, can any Dockerfile be trusted?"** No. Secret mounts restrict how secrets are *stored* in the image; code running in a step with a mount can still read and intentionally exfiltrate the secret.

## 2. Build Context: The Input Set Allowed Across the Boundary

In a Docker command, the final argument defines the **context**, not the Dockerfile path:

~~~bash
# The entire current directory is the context.
docker buildx build -f Dockerfile -t demo:local .

# Only ./service is the context; the Dockerfile is placed inside service.
docker buildx build -f service/Dockerfile -t demo:service ./service

# The context is source code fetched from Git, not the current workspace.
docker buildx build -t demo:git https://github.com/example/project.git
~~~

In the second example, `COPY src/ /app/src/` looks for `src/` under `./service`. Changing the Dockerfile location with `-f` **does not automatically change the context root directory**. With a Git/tarball context, the builder can fetch data from a remote source; data is not necessarily sent from the machine running the command.

A normal Dockerfile cannot use `COPY ../secret.txt /tmp/` to escape the context. However, that does **not** block all ways of pulling in extra data: the Dockerfile can use network sources (for example `ADD` URL, downloading packages in `RUN`), or the build command can declare a **named context**:

~~~bash
docker buildx build --build-context docs=./internal-docs -t demo:docs .
~~~

A Dockerfile can reference a named context via `COPY --from=docs ...` or a BuildKit mount. Therefore, when auditing inputs, you must inspect both the default context argument **and** `--build-context`, `--secret`, `--ssh`, Git URLs, external download commands, and CI configuration files.

### 2.1. `.dockerignore` — Filtering Before Data Is Supplied to the Builder

Place `.dockerignore` at the **context root**. Docker excludes files matching the patterns from the context; this reduces the risk of accidentally sending sensitive data and reduces transfer overhead, especially when the builder is remote.

Example of a *deny-by-default, allow-only-needed-inputs* policy for an application with an `app/` directory:

~~~dockerignore
# Everything is excluded by default.
*

# Allow only the source tree needed for packaging.
!app/
!app/**

# Allow additional dependency files if the Dockerfile truly needs them.
!requirements.txt
~~~

Points to remember:

- The `!` character opens an exception; the **last matching rule** decides whether a file is included or excluded. When allowing a subdirectory, you must also allow any necessary parent paths.
- Patterns like `**/*.pem` can be used to ignore key files at every directory level, but denylist-style patterns easily miss new filenames. For fixed builds, an allowlist is usually easier to audit.
- If there are multiple Dockerfiles, a `build.Dockerfile.dockerignore` file placed next to `build.Dockerfile` has **higher precedence** than the root `.dockerignore`. You must read the exact ignore file that applies to the actual build.
- The Dockerfile and required ignore files are still transferred to drive the build even when excluded by patterns; when excluded that way, they cannot be `COPY`/`ADD`ed into the image.
- `.dockerignore` does **not** remove secrets from Git history, logs, old caches, old images, or systems that have already received them. Nor does it substitute for protecting secret mounts and additional data sources.

**Good implementation habit:** choose the smallest feasible context, write `COPY` with explicit paths, and maintain `.dockerignore` as an additional defensive layer. For instance, prefer `COPY app/ /opt/app/` and `COPY requirements.txt /opt/app/` rather than `COPY . .` in release builds.

### 2.2. Boundary Between Source Checkout and External Sources

Even if the context is well filtered, the build still depends on `FROM`, `apt`, `pip`, `npm`, `curl`, or Git. These operations create a **second boundary**: code on the builder consumes content from registries/package repositories that the source submitter does not necessarily control.

Example:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ /app/
CMD ["python", "main.py"]
~~~

`RUN pip install` can download many additional packages and execute code during the build; you cannot treat them as harmless data simply because `requirements.txt` is in a reviewed repo. When moving to release, apply lockfiles or pin versions and hashes when supported by the ecosystem; for base images, prefer verified digests (`FROM image@sha256:...`) and maintain a controlled update process. Pinning inputs aids reproducibility, **not** by itself guaranteeing they contain no malicious code.

## 3. Builder: Where Build Commands Actually Run

Docker Buildx uses the BuildKit backend. The driver determines where BuildKit runs; depending on the environment, it can be `docker`, `docker-container`, `kubernetes`, `remote`, or a managed build service. Do not assume that running a command on a laptop means every `RUN` step executes on that laptop.

To identify the exact builder in use:

~~~bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
~~~

**How to read the output:**

1. In `docker buildx ls`, the `*` usually marks the selected builder; check the `DRIVER/ENDPOINT` column.
2. In `docker buildx inspect --bootstrap`, inspect `Driver`, `Endpoint`, BuildKit version, nodes/platforms, and builder-related settings. `--bootstrap` may start the builder if it is not yet running.
3. If the endpoint belongs to a remote machine, Kubernetes, or a shared service, treat the builder as **a separate domain that receives data and executes code**: evaluate access permissions, operator, isolation, logging, policy, and cache storage.

| Builder environment | Trust boundary characteristics | Security questions |
| --- | --- | --- |
| Local Docker daemon | BuildKit attached to the daemon or a BuildKit container on the local machine/VM | Who has access to the Docker socket? What host permissions does the build process have? |
| CI runner with ephemeral builder | Source/secrets are received for the duration of the job | Is the runner reused for other PRs? How long do credentials persist? |
| Shared Kubernetes builder | Multiple builds may share a cluster, cache, or network | How are namespaces/nodes separated? Are privileged pods, hostPath, or overly powerful service accounts used? |
| Remote/managed builder | Context and secrets may traverse the network to another administrative domain | Who operates the endpoint? How is the connection authenticated? Are logs/caches exported to third parties? |

Running a **rootless** builder can reduce impact if a process is compromised, but it does not automatically stop a `RUN` command granted a secret from reading that secret. Similarly, using the container driver does not guarantee that the Docker daemon/host socket is safely isolated. Direct access to the Docker socket can be equivalent to host control in many deployments: never mount it arbitrarily into jobs receiving untrusted code.

### Why Is a Dockerfile Executable Code?

~~~dockerfile
FROM alpine:3.21
COPY scripts/ /scripts/
RUN sh /scripts/install-deps.sh
RUN apk add --no-cache curl
~~~

The snippet above allows scripts in the repo to execute commands with the permissions, filesystem, and network granted by the builder. The script can install dependencies, read files in the context, alter artifacts, corrupt cache, or connect outward. If a pull request author modifies `scripts/install-deps.sh` or the Dockerfile, they can change builder behavior without modifying a single line of application code.

Many package managers also run *lifecycle scripts* while installing dependencies. Therefore, you must control **both** the Dockerfile and the commands/scripts/dependencies that the Dockerfile invokes.

## 4. Threat Model by Boundary Crossing

| Scenario | Boundary crossing point and impact | Pre-build controls | How to verify |
| --- | --- | --- | --- |
| Workspace has `.env`, keys, config files with tokens; Dockerfile uses `COPY . .` | Files enter the context and then image layers; may be distributed via registry/cache | Minimal context, `.dockerignore` allowlist, explicit `COPY`, repo secret scanning | Check ignore rules, scan image/layers, and test with fake secrets |
| PR from a fork modifies Dockerfile or build script | `RUN` executes code controlled by the PR author; can read secrets, make network calls | PR jobs must not receive production secrets/push rights; separate builder and cache; review before release | Compare job permissions, secret mounts, network, Dockerfile/script diff |
| Using a remote builder with unclear operator | Context and credentials travel to another environment; logs/cache may be stored | Approved builder, authenticated connection, restricted permissions and data retention | `docker buildx ls`, `inspect`, endpoint configuration, and IAM |
| Using `ARG TOKEN`, `ENV TOKEN`, or `RUN echo "$TOKEN"` | Secrets can persist in metadata, history, logs, or layers | BuildKit `--secret`/`--ssh`, never print or copy secrets | Review Dockerfile, `docker history`, image config, logs, cache |
| Sharing exported cache between untrusted builds and release | Artifacts or build state can be poisoned, sensitive data can be exported to cache | Separate caches by trust domain, restrict write permissions, pick trusted `--cache-from` sources | Inspect cache backend and job read/write permissions |
| `FROM` mutable tag, `curl \| sh`, uncontrolled dependencies | Builder pulls external code; dependencies are swapped or poisoned | Pin digest/commit/checksum, lock versions, review sources and egress | Record input digests/commits, inspect lockfiles/provenance |
| Builder has privileged mode or host Docker socket | A compromised build can affect the runner/host and other workloads | Least privilege, isolation, ephemeral runners, avoid unnecessary entitlements | Check builder/runner config, host mounts, `security.insecure`/`network.host` |

**Processing priorities:** (1) keep secrets and release privileges out of untrusted build paths; (2) minimize data in the context; (3) restrict builder privileges; (4) ensure exported images/cache have verifiable provenance. A single layer of defense is rarely enough.

## 5. Practice A — Observing Data Leaked Through the Build Context

**Objective:** Create a fake secret, build an image with a `COPY . .` bug, prove the fake data leaks into the image, add `.dockerignore`, and verify again. Do not use real API keys, passwords, or keys.

**Prerequisites:** Docker Engine/Desktop and Buildx capable of running Linux containers; a Bash shell (Linux/macOS/WSL/Git Bash). The files below belong in an **isolated lab directory**; do not run on repositories or projects containing real secrets. You may replace `alpine:3.21` with an Alpine base image approved by your organization.

### Step 1. Create a Risky Setup

~~~bash
mkdir -p build-boundary-lab/app
cd build-boundary-lab
printf 'Xin chao tu ung dung mau\n' > app/message.txt
printf 'TRAINING_FAKE_TOKEN=NOT_A_REAL_SECRET\n' > .env.fake

cat > Dockerfile <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY . .
CMD ["sh", "-c", "cat /opt/demo/app/message.txt"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -t build-boundary:unsafe .
docker run --rm --entrypoint sh build-boundary:unsafe \
  -c 'test -f /opt/demo/.env.fake && echo LEAK_CONFIRMED'
~~~

**Expected result:** Prints `LEAK_CONFIRMED`. The file `.env.fake` only contains a dummy string, but it demonstrates how unintended files end up in a layer. Even if the Dockerfile subsequently runs `RUN rm /opt/demo/.env.fake`, the data can still exist in the previous layer: deleting in a later layer is **not** a way to undo a leak that already happened.

### Step 2. Restrict the Context and Rebuild

~~~bash
cat > .dockerignore <<'EOF'
*
!app/
!app/**
EOF

docker buildx build --load --no-cache --progress=plain \
  -t build-boundary:safe .
docker run --rm --entrypoint sh build-boundary:safe \
  -c 'test ! -e /opt/demo/.env.fake && test -f /opt/demo/app/message.txt && echo PASS'
~~~

**Expected result:** Prints `PASS`; the main program is still present and the fake file is absent from the newly built image. In the `--progress=plain` output, the `load build context` step lets you observe the amount of data transferred, yet **a small context byte count or the absence of the file in the image does not by itself prove the builder never saw the secret**. Boundary evidence comes from inspecting the ignore policy, context path, Dockerfile, and other input sources.

### Step 3. Explanation and Critique

1. Without `.dockerignore`, `COPY . .` picks up files created outside `app/` because the context is `.`.
2. When the allowlist is added, `.env.fake` is excluded from the context. The build still succeeds because `app/message.txt` is permitted.
3. The `build-boundary:unsafe` image still exists separately; building the safe version **does not automatically delete** old images/layers/cache or previously pushed data. With real secrets, treat credential exposure as an incident and revoke/rotate the secret.
4. In practice, change the Dockerfile to `COPY app/ /opt/demo/app/` to make the required file set explicit in the `COPY` instruction while keeping `.dockerignore` as a second line of defense.

**Try further:** Change the context argument from `.` to `./app` while still using the old Dockerfile. The build may fail because the Dockerfile is no longer at the default location; adjust `-f` accordingly and observe the `COPY` paths. The lesson is that changing the context changes the path root and the set of files the builder can read.

## 6. Practice B — Secret Mounts Reduce Leakage into the Image

In real builds, a step may need access to a private package registry or Git repository. Do **not** write tokens into `ARG`, `ENV`, `RUN curl -H "Authorization: ..."`, or copy secret files into the image. Use a secret mount scoped to **a single RUN command**.

In the same lab directory, create a separate Dockerfile (keeping `.dockerignore` from Part A):

~~~bash
cat > Dockerfile.secret <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=training_token,required=true \
    sh -eu -c 'test -s /run/secrets/training_token; echo "Secret da duoc nap trong mot RUN"'
CMD ["sh", "-c", "echo image started"]
EOF

# Allow the second Dockerfile in the allowlist to make lab auditing easy.
printf '!Dockerfile.secret\n' >> .dockerignore

export TRAINING_TOKEN='NOT_A_REAL_SECRET'
docker buildx build --load --no-cache --progress=plain \
  --secret id=training_token,env=TRAINING_TOKEN \
  -f Dockerfile.secret -t build-boundary:secret .
unset TRAINING_TOKEN

docker run --rm --entrypoint sh build-boundary:secret \
  -c 'test ! -e /run/secrets/training_token && echo PASS_SECRET_NOT_IN_RUNTIME'
docker image inspect build-boundary:secret --format '{{json .Config.Env}}'
docker history --no-trunc build-boundary:secret
~~~

**Expected result:** The build succeeds when `TRAINING_TOKEN` is supplied; prints `PASS_SECRET_NOT_IN_RUNTIME` when checking the running image; image config and history do not contain the fake secret value. If `--secret ...` is omitted or the environment variable is missing, the build must fail due to `required=true`. Checking history/config is only **one part** of the assessment, because a script can deliberately copy the secret to another file/layer or print it to logs.

Distinguishing the options:

| Delivery method | Behavior and risks |
| --- | --- |
| `ARG API_TOKEN` / `ENV API_TOKEN` | Unsuitable for secrets: values can leak in metadata, history, cache, or the image. |
| `COPY .npmrc /root/.npmrc` then delete | The file existed in a layer/context; deleting afterward does not guarantee cleanliness. |
| `--secret id=...,env=...` + `RUN --mount=type=secret` | Mounted temporarily during the requesting step; not automatically written to layers/images. Code in that step **can still read** the secret. |
| `--ssh` + `RUN --mount=type=ssh` | Allows a build task to use an SSH agent/socket when private Git access is needed; grant only to trusted steps and code sources. |

**Remaining security boundary:** If a PR modifies the Dockerfile to add a `RUN` command that sends `/run/secrets/training_token` over the internet, secret mounts cannot prevent that intentional exfiltration. The solution is to **never grant secrets to untrusted builds**, review code running in steps that use secrets, restrict token permissions, and restrict network egress. For steps that do not need networking, consider `RUN --network=none ...`; steps downloading dependencies need appropriate destination policies.

**Environment note:** In PowerShell, replace the three Bash environment variable commands with `$env:TRAINING_TOKEN = 'NOT_A_REAL_SECRET'` before the build and `Remove-Item Env:\TRAINING_TOKEN` after the build. The `docker buildx build --secret id=training_token,env=TRAINING_TOKEN ...` command remains the same.

## 7. Designing CI/CD Around Two Trust Domains

Consider a system that accepts pull requests from external forks and also publishes images to an internal registry. You should use **two build paths** with different privileges:

~~~mermaid
flowchart TB
  PR["PR/fork — untrusted code"] --> U["Checks / verification build<br/>ephemeral builder, no secrets, no push"]
  MAIN["Protected branch<br/>reviewed"] --> T["Release build<br/>managed builder"]
  T --> L["Short-lived, least-privilege token<br/>only in required steps"]
  T --> G["Registry, provenance, quality gates"]
~~~

**Untrusted PR path:**

- Allow compile/test/build with an identity that has read-only access solely to truly required resources; do not inject release credentials, personal SSH agents, production secrets, or registry push permissions.
- Use isolated runners/builders, preferably ephemeral; avoid host Docker sockets and unnecessary privileged entitlements. Restrict networking as needed.
- Do not grant untrusted PR builds write access to the same cache namespace that releases trust; consider separate caches and explicit policies for `--cache-from`/`--cache-to`.
- Inspect changes to Dockerfiles, ignore files, build scripts, dependency lockfiles, CI workflows, and context paths; these are all security-sensitive changes.

**More trusted release path:**

- Trigger only after code and build configuration have been reviewed under branch protection policies.
- Bind the builder to the pipeline identity; use short-lived, least-privilege tokens and expose secrets only in the exact job/step that needs them.
- Record the source commit, Dockerfile, base image digest, dependency lock, and builder/config; verify artifacts before pushing.
- Control caches, logs, registries, and attestations. Provenance/SBOM aid source and component traceability, but they cannot make a compromised builder trustworthy.

### Decision Scenario

A PR changes `RUN npm ci` to `RUN npm ci && sh scripts/after-install.sh`. The new script connects to an external service. The PR job runs on a builder shared with releases and holds a registry push token.

**Analysis:** The primary risk occurs *before the image is scanned*: PR-controlled code has already executed inside a builder holding a token. Inspecting only the final image misses the fact that the token could have been sent over the network. The right action is to lock down token permissions on PRs, isolate builders/caches, review the diff, and grant release permissions again only after the code is approved.

## 8. Auditing a Build Before Approval

A useful audit must answer the concrete questions below; this can serve as a checklist for pull requests or pipelines.

| Question | Evidence to collect | When it fails |
| --- | --- | --- |
| What is the exact context? | `docker buildx build` command, final argument, `-f`, named contexts, Git URL/tarball | Context points to an overly broad repo root or an unidentified source |
| Which files can get in? | `.dockerignore`/Dockerfile-specific ignore, `COPY`/`ADD`, project layout | Secrets/keys/logs/sensitive test fixtures are allowed into the context unnecessarily |
| Who can modify build commands? | Diffs of Dockerfile, shell scripts, dependency manifests, CI workflows | Untrusted PR modifies commands with network/secrets on a release builder |
| Where is the builder and what privileges does it have? | `docker buildx ls`, `inspect`, runner/cluster IAM, entitlements/host mounts | Unknown endpoint, privileged builder, Docker socket exposed in untrusted job |
| How are secrets delivered? | Job permissions, secret mounts, token scope, and `RUN` commands using secrets | `ARG/ENV` holds secrets, secrets exposed to all PR jobs, logs contain tokens |
| Are external inputs controlled? | Base image digests, package locks, Git/URL sources, network policies | Unmonitored mutable refs, external scripts of unclear origin |
| Where do artifacts and caches go? | Image tags/digests, push targets, cache backends, log/attestation policies | PR can write to release cache; image/cache contains sensitive data |
| Is there test evidence? | Demo with fake data, image/history/config scan, CI results, review | Relying only on "build passed" or "file not seen in final image" |

You can use the following commands to collect information **without altering configuration** (except that `--bootstrap` can start an idle builder):

~~~bash
docker buildx ls
docker buildx inspect
docker image inspect build-boundary:safe
docker history --no-trunc build-boundary:safe
~~~

`docker image inspect` and `docker history` inspect an **existing** image; they cannot read every piece of data the builder ever received. If you suspect a secret has leaked into the context, layers, cache, or logs, first revoke/rotate the secret, isolate the builder, and investigate access scope; deleting the file in the next commit does not address data already exposed.

## 9. Self-Assessment Exercises

**Question 1.** A repo has `.env.production` at the root. The command runs `docker buildx build -f docker/Release.Dockerfile .`. The file `docker/Release.Dockerfile` sits inside `docker/`. Where is the root context?

**Question 2.** The root `.dockerignore` excludes `*.pem`, but the repo has a different `docker/Release.Dockerfile.dockerignore`. Which file must be checked before concluding a PEM key is excluded from the context?

**Question 3.** Why is `RUN --mount=type=secret` insufficient to protect a token if an unreviewed PR is allowed to modify the Dockerfile?

**Question 4.** A build step `COPY`s a fake key into the image and then runs `RUN rm` in a later layer. Scanning the final container's filesystem does not show the file. Can we conclude the key was never present in the exported artifact?

**Question 5.** When a build uses a Git URL/named context and a dependency downloaded inside `RUN`, does reviewing the local directory's `.dockerignore` cover all inputs?

### Suggested Answers

1. The context is `.` where the command is run. The `-f` flag only changes the Dockerfile path.
2. The ignore file specific to `Release.Dockerfile` has higher precedence than the root file. You need to inspect its patterns/exceptions and the actual context location.
3. Code inside a `RUN` command with a secret mount **is allowed to read the secret**; if the code is untrusted, it can intentionally send it outside.
4. No. The data may reside in an earlier layer, build cache, logs, or have already been sent to the builder. It must be treated as a leakage risk.
5. No. Those are separate input sources; you must verify the Git sources, named contexts, URLs, package registries, and builder permissions.

## 10. Reference Documentation and Technical Conclusion

- [Docker Docs — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/): context definition, ignore-file precedence, Git/named contexts.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, and Git context authentication.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): Docker, container, Kubernetes, remote, and managed builders.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile): semantics of `COPY`, `ADD`, `RUN --mount`, and networking.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): local cache, registry cache, and cache export paths.
- [Docker Docs — docker buildx inspect](https://docs.docker.com/reference/cli/docker/buildx/inspect/): viewing driver, endpoint, and builder status.

A controlled build requires **clear data going in**, **clear code being executed**, **clear builder privileges**, and **clear destinations for artifacts and cache**. This is the foundation that enables subsequent steps—such as image scanning, SBOM, provenance, image signing, and registry protection—to form a verifiable container security chain.
