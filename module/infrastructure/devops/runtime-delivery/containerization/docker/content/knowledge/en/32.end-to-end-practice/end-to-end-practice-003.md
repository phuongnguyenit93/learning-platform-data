# Optimizing Build Cache by Changing Source Code and Dependency Files

A Dockerfile may build correctly, yet every time a developer edits a single line of code, the pipeline spends several minutes downloading and installing all dependencies again. A properly ordered Dockerfile **reuses the dependency installation step** when only source code changes, while still **reinstalling dependencies at the right time** when `package.json` or `package-lock.json` changes.

This end-to-end lab uses a Node.js application with an HTTP endpoint and unit test, two contrasting Dockerfiles, BuildKit/Buildx, and intentional file edits. Learners observe `CACHED` logs, timings, and actual runtime outputs to distinguish **instruction/layer cache**, **cache mounts**, **build context**, **CI external cache**, and cases where cache must be invalidated.

This lesson belongs to the **End-to-End Practice** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, connecting Docker Engine, image layers, Dockerfile, BuildKit, Compose, registries, resource controls, and supply-chain security. The goal is not "forcing Docker to always report CACHED," but **reusing valid work without serving stale data from the wrong cache**.

> **Principle:** Place infrequently changing inputs earlier and frequently changing inputs later; separate manifest/lockfile from source code; when reinstallation is genuinely needed, leverage BuildKit cache mounts to reduce package download overhead.

## 1. Objectives and Evidence to Collect

After this lesson, learners can:

1. Explain why placing `COPY . .` before `RUN npm ci` causes source changes to miss the dependency install cache.
2. Use `COPY package.json package-lock.json` before install, and `COPY src/` and `COPY test/` after install.
3. Distinguish a **layer cache hit** (command does not run) from **cache mount reuse** (command runs, but package archives are already present).
4. Create `.dockerignore` to exclude `node_modules`, logs, temporary files, and secrets.
5. Generate a lockfile with npm and explain why `npm ci` fails when the manifest and lockfile are out of sync.
6. Use a multi-stage `deps → unit-test → runtime` design, testing the required stage with `--target`.
7. Run controlled measurements: initial build, repeated build, source change, lockfile change, and ignored file change.
8. Record `CACHED`/execution status for each step and measure **real** timings without fabricating numbers.
9. Explain cache impacts from `ARG`, base image, Dockerfile instructions, platform, and different builders.
10. Verify HTTP health and test results, avoiding "optimizing cache" by skipping tests.
11. Know when to use `--no-cache` and `--pull`, and when not to `prune` on a shared host.
12. Apply external registry caching in CI without granting cache write access to untrusted PRs.
13. Connect caching to secure builds, provenance, digests, SBOMs, vulnerability scanning, and reproducibility.

| Scenario | Changed input | Unoptimized Dockerfile | Optimized Dockerfile |
| --- | --- | --- | --- |
| A: first run | No matching cached state yet | Installs dependencies | Installs dependencies |
| B: immediate repeat | No changes to files/flags/builder | CACHED appropriate steps | CACHED appropriate steps |
| C: source edit | `src/greeting.js` and test | `COPY . .` misses → `npm ci` typically reruns | `deps` stays CACHED; only test/runtime source changes |
| D: dependency change | `package.json` + `package-lock.json` | `npm ci` reruns | `npm ci` reruns; npm download cache can be reused |
| E: ignored file | `build-logs/notes.txt` | Does not affect `COPY` when properly ignored | Does not affect image build |
| F: runtime verification | Built image | HTTP response/health valid | HTTP response/health valid |

**Note:** The table reflects expected dependency cache behavior when keeping base image, Docker context, builder, platform, and build inputs constant. Exact durations or step numbers are not guaranteed across machines.

## 2. How BuildKit Checks and Reuses Results

~~~mermaid
flowchart TD
    INPUT["Build context: package.json, lockfile, src, test"] --> IGNORE[".dockerignore: exclude unnecessary files"]
    IGNORE --> GRAPH["Dockerfile → BuildKit build graph"]
    GRAPH --> LOOKUP{"Valid cache key and data present?"}
    LOOKUP -->|Yes| HIT["CACHED: reuse result, skip command"]
    LOOKUP -->|No| EXEC["Execute instruction, store new result"]
    EXEC --> MOUNT{"RUN has cache mount?"}
    MOUNT -->|Yes| PKG["Package manager reuses archive if present"]
    MOUNT -->|No| NET["May download packages from network"]
    HIT --> OUTPUT["Next step / image output"]
    PKG --> OUTPUT
    NET --> OUTPUT
~~~

Build cache lives in the **builder**. The builder compares each step and caches dependencies; when a step changes, downstream dependent steps may have to rerun. Do not assume every Dockerfile line creates a separate filesystem layer: `CMD`, `ENV`, or `USER` may only alter image metadata, while BuildKit optimizes the graph and snapshots.

### 2.1. Inputs that affect caching

| Input | Impact on cache |
| --- | --- |
| Base image digest | Changing the base prevents downstream results from being reused |
| Dockerfile instruction content | Changing `RUN`, `COPY`, or flags changes the cache key |
| `COPY`/`ADD` sources | Builder computes checksums from relevant content/metadata |
| `RUN --mount=type=bind` | Relevant source metadata affects the cache key |
| Build ARG/ENV when used | Different values can invalidate the using step and downstream steps |
| Unignored files in context | If copied/bound, they can trigger invalidation |
| Target OS/architecture | Stage/base/build outputs differ by platform |
| Builder and cache store | A new builder or garbage collection may lack cached results |
| BuildKit/frontend version | Can affect graph structure/cache compatibility |

**Important detail:** according to Docker Docs, **mtime is not included in the checksum** for `COPY`/`ADD` (and related file inputs). Merely touching a timestamp with `touch` without changing content or other metadata usually **does not** invalidate the cache. To test a "source edit," you must change **actual content**.

### 2.2. Why `COPY . .` before install causes cache misses

~~~mermaid
flowchart LR
    BASE["FROM node"] --> ALL["COPY . .<br/>package files + source + tests"]
    ALL --> INSTALL["RUN npm ci"]
    INSTALL --> APP["CMD application"]
    CHANGE["Edit src/greeting.js"] --> ALL
    ALL -.-> MISS["COPY miss"]
    MISS -.-> REDO["RUN npm ci rerun"]
~~~

Changing `src/greeting.js` alters the state produced by `COPY . .`. The `RUN npm ci` step sees a different preceding filesystem and cannot rely on its previous cached result in that build path, even though `package-lock.json` did not change.

### 2.3. Layer cache and package download cache are different

| Property | Instruction/layer cache | `RUN --mount=type=cache` |
| --- | --- | --- |
| Question | Does this step need to run again? | When running again, is previously downloaded/computed data available? |
| When dependencies do not change | `RUN npm ci` may show `CACHED` | Command does not run; no need to read npm cache |
| When lockfile changes | `RUN npm ci` must rerun | Previously downloaded tarballs can be reused |
| Storage location | Internal BuildKit builder cache | Separate directory in builder storage |
| Included in final image? | RUN output may become layers | **Mount contents are not automatically in image layers** |
| Subject to GC? | Yes | Yes |
| Exported via `--cache-to`? | Build cache records/layers depend on backend | **Cache mount contents are not automatically exported** |
| Useful when every build differs? | Limited | Potentially useful if package cache remains |
| Must be safe with empty mount? | Not applicable | **Yes, builds must succeed with an empty mount** |

Example:

~~~dockerfile
RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund
~~~

- `target=/root/.npm`: npm's download cache directory in a build stage running as root.
- `id=npm-cache-003`: dedicated cache ID for this lab.
- `sharing=locked`: concurrent builds sharing this cache wait on writes to avoid simultaneous access races; a conservative choice, not strictly required for every npm workload.
- `npm ci`: installs the exact dependency tree from the lockfile; does not pick random versions from the cache mount.
- `--omit=dev`: installs production dependencies; the lab tests use the built-in Node test runner so devDependencies are unnecessary.
- `--no-audit --no-fund`: keeps logs/timings more consistent; **does not replace CI scanners or security policies**.

If `RUN npm ci` prints `CACHED`, it did not execute the command. If `RUN npm ci` executes while the npm cache mount holds package archives from a prior run, download speed may improve. Do not call both phenomena a "cache hit" without specifying which kind.

## 3. Lab Design and Safety

The lab runs in **Bash on Linux or WSL 2** with a Docker Linux Engine and Buildx. macOS or PowerShell have different `sed -i` and bind-mount syntax, so adjust file-editing commands for your shell. Do not use a production daemon or a host with critical workloads to test state-changing commands.

~~~text
docker-cache-lab-003/
├── package.json
├── package-lock.json         (generated by npm)
├── .dockerignore
├── Dockerfile.bad
├── Dockerfile.good
├── src/
│   ├── greeting.js
│   └── server.js
├── test/
│   └── greeting.test.js
└── build-logs/               (excluded from context)
~~~

### 3.1. Preflight

~~~bash
docker context show
docker version
docker buildx version
docker buildx ls
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
~~~

Requirements: Engine running Linux containers, access to pull `node:24-alpine` and reach the npm registry, permission to create images and a test container, and host port `127.0.0.1:18093` unused. **Use the exact same Docker context and builder** across all measurements; otherwise cache results are no longer comparable.

A remote Docker context may build fine yet **fail to mount the host path `$PWD`** when generating the lockfile. When using a remote daemon, run Node/npm on the machine holding the source or choose another suitable builder/test host.

### 3.2. Create a dedicated directory

~~~bash
mkdir -p docker-cache-lab-003/src docker-cache-lab-003/test \
         docker-cache-lab-003/build-logs
cd docker-cache-lab-003
pwd
~~~

If the directory already contains data, choose another directory/name before proceeding. Do not modify an active work project to practice these measurements.

## 4. Create Source, Manifests, and Tests

### 4.1. package.json

~~~json
{
  "name": "docker-cache-lab-003",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --test"
  },
  "dependencies": {
    "lodash": "4.17.21"
  }
}
~~~

This is a cache-learning example with a fixed dependency version. Do not equate "pinned = secure"; real CI still requires CVE scanning, license checks, and version review.

### 4.2. src/greeting.js

~~~javascript
"use strict";

const startCase = require("lodash/startCase");

function formatGreeting(name) {
  return "Hello " + startCase(name) + " from Docker cache lab";
}

module.exports = { formatGreeting };
~~~

`lodash` is actually used by the app to convert `build_cache` into `Build Cache`.

### 4.3. src/server.js

~~~javascript
"use strict";

const http = require("node:http");
const { formatGreeting } = require("./greeting");
const port = Number(process.env.PORT || "3000");

http.createServer((req, res) => {
  res.setHeader("content-type", "text/plain; charset=utf-8");
  if (req.url === "/health") {
    res.writeHead(200);
    res.end("ok\n");
    return;
  }
  res.writeHead(200);
  res.end(formatGreeting("build_cache") + "\n");
}).listen(port, "0.0.0.0", () => {
  console.log("listening on 0.0.0.0:" + port);
});
~~~

`/health` returns `ok`, `/` returns the greeting; this is an illustrative app without production TLS/auth/rate-limiting.

### 4.4. test/greeting.test.js

~~~javascript
"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { formatGreeting } = require("../src/greeting");

test("formatGreeting normalizes a name", () => {
  assert.equal(
    formatGreeting("build_cache"),
    "Hello Build Cache from Docker cache lab"
  );
});
~~~

The unit test verifies the code and dependency in the same install stage; it does not replace a smoke test of the final image.

### 4.5. .dockerignore

~~~dockerignore
.git
node_modules
build-logs
coverage
dist
.env
.env.*
secrets
*.pem
*.key
*.log
.DS_Store
~~~

`.dockerignore` is part of the experiment. `build-logs/` holds logs from each run; if not ignored, `Dockerfile.bad` using `COPY . .` would suffer cache misses **simply because the previous build's log changed**. Host `node_modules` can carry native binaries incompatible with Linux/target architecture and bloat the context. `.env`, private keys, and secrets should never be sent to the context/image.

### 4.6. Generate package-lock.json without Node on the host

Inside the lab directory containing `package.json`:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  --env npm_config_cache=/tmp/npm-cache \
  --mount "type=bind,src=$PWD,dst=/work" \
  --workdir /work \
  node:24-alpine \
  npm install --package-lock-only --ignore-scripts --no-audit --no-fund

test -s package-lock.json
grep -n '"lodash"' package-lock.json | head
~~~

This runs npm in a helper container, writing the lockfile into the lab directory. `--package-lock-only` creates/updates the lock without installing `node_modules` on the host; `--user`, `HOME=/tmp`, and a temporary npm cache help avoid permission issues on Linux bind mounts. On Docker Desktop/WSL or remote filesystems, ownership/mount paths may need environment-specific adjustment; **never use `chmod 777`**.

`npm ci` requires compatible manifest and lockfile. Do not hand-edit the lockfile to make it "look right": when dependencies change, use npm to update both and review the diff.

## 5. Two Contrasting Dockerfiles

### 5.1. Dockerfile.bad: intentionally placing COPY in the wrong position

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app

# Bad: source changes also affect npm ci cache.
COPY . .
RUN npm ci --omit=dev --no-audit --no-fund

ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

~~~mermaid
flowchart LR
    A["FROM node"] --> B["COPY . .: manifests + src + tests"]
    B --> C["RUN npm ci"]
    C --> D["CMD"]
    E["Only edit src/greeting.js"] --> B
    B -.-> F["COPY miss → npm ci miss"]
~~~

**This is an intentional anti-pattern.** It still builds correctly, but editing any unignored file in the context invalidates `COPY . .`; `npm ci` usually has to rerun even though the dependency manifest did not change.

### 5.2. Dockerfile.good: dependencies first, source after

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund

# Runs only when building --target unit-test.
FROM deps AS unit-test
COPY src/ ./src/
COPY test/ ./test/
RUN npm test

FROM node:24-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=deps --chown=node:node /app/node_modules ./node_modules
COPY --chown=node:node package.json ./package.json
COPY --chown=node:node src/ ./src/
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

~~~mermaid
flowchart TD
    BASE["node:24-alpine"] --> MAN["deps: COPY package.json + lock"]
    MAN --> INSTALL["deps: RUN npm ci<br/>layer cache + npm download cache"]
    INSTALL --> UNIT["unit-test: COPY src, test → npm test"]
    INSTALL --> RT["runtime: COPY node_modules"]
    SRC["Edit source"] --> UNIT
    SRC --> COPY["runtime: COPY src"]
    COPY --> IMAGE["runtime image"]
    RT --> IMAGE
    LOCK["Edit lockfile"] --> MAN
~~~

**Important:** `unit-test` does not run automatically when only building `--target runtime`, because `runtime` does not reference the `test` stage. You must **explicitly build `--target unit-test`** in the lab/CI for unit tests to actually execute. The following steps build both the test and runtime targets and then smoke-test runtime.

### 5.3. Why is Dockerfile.good both optimized and safer?

- The dependency layer depends on `package.json` + `package-lock.json`, not source/test files.
- `npm ci` enforces the version tree according to the lockfile.
- The test stage uses the installed modules and source; runtime does not carry test files.
- Runtime copies only necessary modules and source instead of a broad `COPY . .`.
- Non-root `node` user for runtime; npm install runs in an isolated root build stage.
- Cache mounts do not bake package sources/tokens into the final image by default.
- When the lockfile changes, the dependency layer **must** invalidate. Speed optimization must not compromise correctness.

**Note:** `node:24-alpine` is a convenient lab tag whose digest can change over time. Production should pin base digests and have a controlled base-update/scan process. `--no-audit` only disables npm audit output in the lab build, not CI vulnerability gates.

## 6. First Measurement: Building Both Dockerfiles

At the start of the lab, **do not** run `docker builder prune` or delete a Buildx builder to simulate a "cold cache." The builder may be used by other projects. If an identical image was built previously, some steps may be `CACHED` from the start; record what actually happens and proceed to compare the **controlled edits**.

### 6.1. Verify directory/context/builder

~~~bash
pwd
test -s package.json
test -s package-lock.json
test -s src/greeting.js
test -s src/server.js
test -s test/greeting.test.js
test -s .dockerignore
test -s Dockerfile.bad
test -s Dockerfile.good

docker context show
docker buildx ls
~~~

`test -s` only checks that files exist and are non-empty, not that source/lockfiles are syntactically valid. If a preflight check fails, stop and fix the lab file before running builds.

### 6.2. Build Dockerfile.bad

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.bad \
  --tag cachelab003:bad \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-bad.log

printf 'A1 bad elapsed: %s seconds\n' "$SECONDS"
~~~

Expected on an uncached run: `COPY . .` and `RUN npm ci` execute, and npm downloads/installs `lodash`. `--load` loads the **single-platform** image into the local Engine so it can run. `--progress=plain` prints detailed BuildKit logs instead of a progress bar.

**Note:** image pulls or npm registry fetches depend on network/CDN/caches and can be fast or slow regardless of Dockerfile order. Do not compare raw A1 vs. B1 wall-clock times to claim optimization; those are two different build graphs with cross-warmup of base/caches. Comparing whether **the install step reruns when only source changes** is the discriminating experiment.

### 6.3. Build Dockerfile.good target unit-test first

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.good \
  --target unit-test \
  --tag cachelab003:test \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-good-test.log

printf 'A1 good test elapsed: %s seconds\n' "$SECONDS"
~~~

This command actually executes `RUN npm test` in the `unit-test` stage. If tests fail, **do not** continue building runtime as if the quality gate passed. In real CI, tests and artifact builds can be structured per policy, but test results must be enforced by exit code.

### 6.4. Build Dockerfile.good target runtime

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --tag cachelab003:good \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-good-runtime.log

printf 'A1 good runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Because `unit-test` was just built, `deps` has already been built in the **same builder**, so the runtime build may print `CACHED` on `npm ci` even on your first build of target `runtime`. This is expected behavior, **not** a failed lab.

### 6.5. Reading logs properly

Condensed log example, **not actual measurements from your machine**:

~~~text
#8 [deps 3/3] RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm ... npm ci ...
#8 2.4s added 1 package, and audited 2 packages

#9 [unit-test 3/3] RUN npm test
#9 ... 1 test passed
~~~

On a repeat run:

~~~text
#8 CACHED [deps 3/3] RUN --mount=type=cache ... npm ci ...
#9 CACHED [unit-test 3/3] RUN npm test
~~~

**Step numbers (`#8`, `#9`) vary by BuildKit version and build graph.** Do not grade by fixed step numbers; grade by the `RUN npm ci` step description and its `CACHED`/executed status.

### 6.6. Questions before the next run

- Is there exactly one `npm ci` in each build graph?
- Does `Dockerfile.good` copy manifests before source?
- Did `--target unit-test` actually run `npm test`, rather than just having the instruction sit in the Dockerfile?
- Does the runtime image copy test files?
- Is `build-logs` excluded by `.dockerignore`?
- Do your logs record the Docker context, builder, and timestamps for comparison?

## 7. Measurement B: Rebuild Without Changing Inputs

Keep all files, Docker context, builder, and build options unchanged. Repeat both:

~~~bash
set -o pipefail

SECONDS=0
docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-bad-repeat.log
printf 'B bad elapsed: %s seconds\n' "$SECONDS"

SECONDS=0
docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-good-test-repeat.log
printf 'B test elapsed: %s seconds\n' "$SECONDS"

SECONDS=0
docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-good-runtime-repeat.log
printf 'B runtime elapsed: %s seconds\n' "$SECONDS"
~~~

When inputs do not change and the builder retains its cache, `RUN npm ci` in both should show `CACHED`. The `unit-test` stage `RUN npm test` can also show `CACHED`. BuildKit **does not rerun tests** when cache is valid, because the test stage output is reused.

This is a point worth remembering: when a CI policy requires tests **to always execute** on a fresh schedule, letting `RUN npm test` stay cached may not satisfy that intent. In that case, use an **external test command outside Docker build** or an intentional invalidation mechanism for the test stage, rather than arbitrarily busting the dependency cache across the entire build.

### 7.1. Reading the evidence

~~~bash
grep -n -E 'CACHED|npm ci|npm test|COPY ' \
  build-logs/B-bad-repeat.log \
  build-logs/B-good-test-repeat.log \
  build-logs/B-good-runtime-repeat.log
~~~

A line containing `RUN npm ci` **does not** by itself mean the command ran. You must check whether `CACHED` or actual npm execution output appears next to it.

### 7.2. Why is elapsed time still not 0?

Even when steps are cached, Docker CLI still has to:

- Initialize a Buildx/BuildKit session.
- Inspect input context, metadata, and resolve the cache graph.
- Load/export the image via `--load`.
- Query base/registry depending on flags and cache state.
- Write logs, network, and filesystem metadata.

So "B is faster than A" is helpful, but **raw speed** is not the sole proof. Inspecting each `RUN` step is more important.

## 8. Measurement C: Change Only Source Code and Unit Tests

This is the **most important** experiment. The goal is to change actual source content **without changing `package.json`/`package-lock.json`**.

In the lab, update the greeting string:

~~~text
Before:
Hello Build Cache from Docker cache lab

After:
Hello Build Cache from Docker cache practice
~~~

On Linux Bash/GNU sed:

~~~bash
sed -i 's/from Docker cache lab/from Docker cache practice/' \
  src/greeting.js test/greeting.test.js

grep -n 'from Docker cache' src/greeting.js test/greeting.test.js
~~~

On macOS BSD sed or another editor, edit the two files manually to match the exact content above; **do not edit the lockfile**. The unit test is updated for the new output so it continues to PASS.

### 8.1. Rebuild Dockerfile.bad after source change

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-bad-source-change.log

printf 'C bad elapsed: %s seconds\n' "$SECONDS"
~~~

Expected:

~~~text
[COPY . .]         → not cached, because src/test changed
[RUN npm ci]       → reruns even though package-lock did not change
[CMD / metadata]   → builds a new image
~~~

The purpose of this step is to expose **redundant re-installation**. `Dockerfile.bad`'s `npm ci` lacks a BuildKit cache mount in the sample, so it may have to re-download packages (depending on package registry/base image/other caches). Do not assume it hits the network every time without checking npm logs/network activity.

### 8.2. Rebuild the test stage of Dockerfile.good

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-good-test-source-change.log

printf 'C test elapsed: %s seconds\n' "$SECONDS"
~~~

Expected:

~~~text
[deps COPY package.json package-lock.json]  → CACHED
[deps RUN npm ci]                          → CACHED
[unit-test COPY src/]                      → reruns
[unit-test COPY test/]                     → reruns
[unit-test RUN npm test]                   → reruns, tests PASS
~~~

`npm test` rerunning **is correct** because source/test code changed; never try to cache tests across a source change just to achieve a misleading "optimization."

### 8.3. Rebuild the runtime stage of Dockerfile.good

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-good-runtime-source-change.log

printf 'C runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Expected:

~~~text
[deps COPY package manifests]    → CACHED
[deps RUN npm ci]                 → CACHED
[runtime COPY --from=deps]        → CACHED or reused
[runtime COPY src/]              → reruns
[final image metadata/export]    → reflects new source
~~~

**Verifiable conclusion:** `Dockerfile.good` successfully **decoupled dependency installation from source-only changes**. It does not make every step cached; it **invalidates only what needs to be invalidated**.

### 8.4. Preserve evidence sources

Record in your table:

| Log | `RUN npm ci` cached? | `npm test` cached? | Measured elapsed (s) |
| --- | --- | --- | --- |
| `C-bad-source-change.log` | Expected **No** | No test stage | Fill from your machine |
| `C-good-test-source-change.log` | Expected **Yes** | Expected **No** | Fill from your machine |
| `C-good-runtime-source-change.log` | Expected **Yes** | Not in this build target | Fill from your machine |

Do not replace `Fill from your machine` with made-up numbers in reports. If results differ from expectations, the troubleshooting section will help locate changed builder/base/context/lockfile inputs.

## 9. Runtime Smoke Test After Source-Only Change

No matter how optimized the cache is, the application must **run properly**. In the lab, the two images can be tested one at a time to avoid container name/port conflicts.

### 9.1. Test Dockerfile.good

~~~bash
docker run -d \
  --name cachelab003-api \
  --publish 127.0.0.1:18093:3000 \
  cachelab003:good

docker ps --filter name=cachelab003-api
docker logs --tail 30 cachelab003-api

curl --fail --silent --show-error http://127.0.0.1:18093/health
curl --fail --silent --show-error http://127.0.0.1:18093/
~~~

Expected:

~~~text
ok
Hello Build Cache from Docker cache practice
~~~

This is **illustrative output**, depending on the exact files you edited. If `curl` fails, check `docker logs` and `docker inspect .State` instead of immediately blaming the cache.

### 9.2. Clean up the container before testing the bad image

~~~bash
docker rm -f cachelab003-api
~~~

`rm -f` deletes the container, so only run it when certain this name belongs to the lab; do not use it on other containers. Images and build cache remain intact for the next experiment.

### 9.3. Test Dockerfile.bad

~~~bash
docker run -d \
  --name cachelab003-api \
  --publish 127.0.0.1:18093:3000 \
  cachelab003:bad

curl --fail --silent --show-error http://127.0.0.1:18093/health
curl --fail --silent --show-error http://127.0.0.1:18093/
docker rm -f cachelab003-api
~~~

If both respond identically, **functionality** is equivalent in this lab scenario; the main difference lies in **how many times dependencies were installed** and the caching structure. Do not conclude "Dockerfile.bad does not run properly" solely because its cache design is suboptimal.

### 9.4. What has and has not been verified?

Verified:

- Test stage runs code against the production dependency tree.
- Runtime container runs under `USER node`.
- Host port is published only on `127.0.0.1`.
- HTTP health/response are accurate after source changes.

Not yet verified: image vulnerability policy, rootless runtime, multi-platform artifacts, high-concurrency performance, load testing, OOM behavior, TLS, SBOM/provenance. The CI/security sections later in this lesson explain how to extend verification.

## 10. Measurement D: Change Dependencies and Lockfile

Unlike run C, run D must **properly force a dependency install cache miss**. Add a package, e.g., `dayjs@1.11.13`, to **package.json and package-lock.json**.

In the lab, we do not use the new package in the app so the change remains **isolated to dependency manifests**. This is solely for the caching experiment; in real products, unused dependencies should not be kept.

### 10.1. Create a consistent change

Using npm inside the helper container on Linux Bash:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  --env npm_config_cache=/tmp/npm-cache \
  --mount "type=bind,src=$PWD,dst=/work" \
  --workdir /work \
  node:24-alpine \
  sh -c 'npm pkg set dependencies.dayjs=1.11.13 &&
         npm install --package-lock-only --ignore-scripts --no-audit --no-fund'

grep -n '"dayjs"' package.json package-lock.json | head
~~~

**Do not edit source/test in run D.** `npm pkg set` updates `package.json`, then `npm install --package-lock-only` syncs the lockfile. If the package registry is unavailable, fix network/lockfile issues before continuing; do not delete the lockfile or casually switch to `npm install` in `Dockerfile.good` to bypass errors.

### 10.2. Rebuild Dockerfile.good test target

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test --progress=plain --load . \
  2>&1 | tee build-logs/D-good-test-deps-change.log

printf 'D test elapsed: %s seconds\n' "$SECONDS"
~~~

Expected:

~~~text
[deps COPY package manifests]  → cache miss
[deps RUN npm ci]               → RERUNS
[unit-test RUN npm test]        → RERUNS / depends on new state
~~~

If `npm ci` does not rerun after actually changing `package.json` and the lockfile, investigate whether you are building the **right context**, whether files were saved, and whether the Dockerfile/target points to the real manifests.

### 10.3. Rebuild runtime target

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good --progress=plain --load . \
  2>&1 | tee build-logs/D-good-runtime-deps-change.log

printf 'D runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Because `deps` was just built by the test target, `RUN npm ci` in the runtime build may already show **CACHED**; do not misinterpret this as "the lockfile changed yet npm did not rerun." Always inspect `D-good-test-deps-change.log`, the **first build after modifying manifests**.

### 10.4. Understanding the cache mount difference

In run D, BuildKit is not allowed to reuse the old install result because the dependency tree is new. However:

- The old `lodash` tarball/version may already exist in the `/root/.npm` cache mount.
- npm may only need to download `dayjs`.
- `node_modules` is rebuilt accurately by `npm ci` from the lockfile into the new image layer.
- A cache mount **does not guarantee** 0 network calls; registry metadata/revalidation, missing archives, and settings may still require network access.
- npm cache data can be garbage collected; the first run after switching builders will not have it.

**Proper optimization:** `RUN npm ci` **reruns because the lockfile changed**, while speed can benefit from the package download cache. Trying to force `RUN npm ci` to stay cached by omitting the lockfile or removing dependency metadata from the cache key **breaks correctness**.

### 10.5. Compare with Dockerfile.bad

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/D-bad-deps-change.log

printf 'D bad elapsed: %s seconds\n' "$SECONDS"
~~~

This time, both Dockerfiles must reinstall dependencies. However, `Dockerfile.good` has a cache mount while the sample `Dockerfile.bad` **does not**. To isolate the effect of the cache mount from the effect of `COPY` ordering, create a third Dockerfile with the same good ordering but without the cache mount; **do not attribute the entire time difference between bad and good solely to the cache mount**.

### 10.6. Verify the new package is in the runtime image

~~~bash
docker run --rm cachelab003:good \
  node -e 'console.log(require("dayjs")().isValid())'
~~~

Expect `true`, confirming the package was installed per the lockfile. This is a command executed inside the **lab image**, not a security scan. Do not leave an unused dependency inside a production image just to test caching.

### 10.7. When package.json and package-lock.json are out of sync

A learning failure case:

~~~text
package.json:         dayjs = 1.11.13
package-lock.json:    not yet updated with dayjs
RUN npm ci:           FAIL
~~~

This is **what should happen** so CI does not silently alter the dependency graph. Proper fix: regenerate the lockfile with npm, review the diff, commit it together with the manifest, and rebuild. Never switch from `npm ci` to `npm install` merely to make the pipeline green.

## 11. Measurement E: Modify a File Excluded by .dockerignore

This section proves that **context hygiene** not only shrinks data sent to the builder, but also prevents cache invalidation caused by unrelated local files.

### 11.1. Write a file solely for this measurement

~~~bash
printf 'This file is deliberately ignored by Docker build context.\n' \
  > build-logs/notes.txt

test -s build-logs/notes.txt
~~~

`.dockerignore` already contains:

~~~dockerignore
build-logs
~~~

Therefore, `COPY . .` in `Dockerfile.bad` **does not** copy this file. With everything else unchanged, modifying `notes.txt` does not alter the source checksum used by `COPY . .`.

### 11.2. Rebuild and observe

~~~bash
set -o pipefail

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/E-bad-ignored-file.log

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/E-good-ignored-file.log
~~~

Expected: when no other files change, `COPY . .` in bad and `deps`/`COPY src` in good can all show `CACHED`. If results are unexpected, check `.dockerignore`, builder/cache state, and whether any **unignored** file changed.

### 11.3. What if you forget to ignore build logs?

A real-world mistake:

~~~text
Dockerfile: COPY . .
CI: build ... | tee build.log
Build log changes every run
COPY . . picks up build.log
→ context changes → cache miss even though app source didn't change
~~~

The same happens when the build context accidentally includes:

- Host `node_modules/`.
- `coverage/` generated by tests.
- `.DS_Store` or editor swap/temp files.
- Local `.env` or credential files.
- `.git/` (Git metadata, refs, hooks), if the application does not need it.
- Old `dist/` build artifacts.
- Logs from `docker buildx` commands.

**Do not "fix" this by disabling tests or logging.** Manage the build context and instruction ordering properly.

### 11.4. Why shouldn't `.dockerignore` use an overly broad rule?

If you write:

~~~dockerignore
*
~~~

without sufficient exceptions, the Dockerfile may not see `package.json`, `package-lock.json`, `src/`, or `test/`, causing `COPY failed: file not found`. Ignore rules must **keep all sources needed for the build** and **exclude what is unnecessary**.

In real projects with generated code or vendored dependencies, determine what is committed, what is generated during the build, and what must exist in the context. Do not treat `*.json` as "junk" when `package-lock.json` is the cache boundary.

## 12. Measurement F: Change Only Timestamp, Content Unchanged

On Linux, after confirming the previous build succeeded and no one else edited files:

~~~bash
touch src/greeting.js

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/F-touch-source.log
~~~

According to Docker Docs, file `mtime` for `COPY` is not included in the cache checksum. Thus **changing only mtime** typically does not cause `COPY src/` to miss cache.

If the cached result is not reused, check:

1. Did an editor/formatting tool accidentally alter file **content or mode**?
2. Did `ARG`, Dockerfile, builder/context, base image, or platform change?
3. Was the builder garbage-collected, or did cache import/export differ?
4. Did you use the right `Dockerfile.good` and `--target runtime`?

**Do not rely on timestamps as a reliable signal to force a rebuild.** If you genuinely need to invalidate a step, use an intentional, auditable mechanism.

## 13. Measurement Summary Table (Fill from Actual Logs)

Extract information from `build-logs/`. Legend:

- `HIT`: `RUN npm ci` step shows `CACHED`.
- `MISS`: `RUN npm ci` step actually executed.
- `N/A`: build target does not traverse that step or step does not exist.
- `? `: log lacks information; re-check needed.
- **Elapsed** is the time measured on your machine; do not fill with expected numbers.

| Case | Log | `npm ci` HIT/MISS | `npm test` HIT/MISS | Elapsed (actual seconds) | Notes |
| --- | --- | --- | --- | --- | --- |
| A1 bad | `A1-bad.log` | Fill in | N/A | Fill in | Initial baseline |
| A1 good test | `A1-good-test.log` | Fill in | Fill in | Fill in | Stage with tests |
| A1 good runtime | `A1-good-runtime.log` | Typically HIT after test stage | N/A | Fill in | Reuses deps |
| B bad | `B-bad-repeat.log` | Typically HIT | N/A | Fill in | No source changes |
| B good test | `B-good-test-repeat.log` | Typically HIT | Typically HIT | Fill in | No source changes |
| B good runtime | `B-good-runtime-repeat.log` | Typically HIT | N/A | Fill in | No source changes |
| C bad | `C-bad-source-change.log` | Typically MISS | N/A | Fill in | Source/test edited |
| C good test | `C-good-test-source-change.log` | **Expected HIT** | **Expected MISS** | Fill in | Only source/test edited |
| C good runtime | `C-good-runtime-source-change.log` | **Expected HIT** | N/A | Fill in | Runtime COPY src changed |
| D good test | `D-good-test-deps-change.log` | **Expected MISS** | Typically MISS | Fill in | Manifest+lock changed |
| D good runtime | `D-good-runtime-deps-change.log` | Typically HIT after D test | N/A | Fill in | Same builder |
| D bad | `D-bad-deps-change.log` | MISS | N/A | Fill in | Dependency changed |
| E bad/good | `E-*-ignored-file.log` | Expected HIT | N/A | Fill in | Only ignored file changed |
| F good | `F-touch-source.log` | Expected HIT | N/A | Fill in | Only mtime |

### 13.1. Log filtering commands

~~~bash
grep -n -E 'CACHED|npm ci|npm test|COPY ' \
  build-logs/C-bad-source-change.log \
  build-logs/C-good-test-source-change.log \
  build-logs/C-good-runtime-source-change.log \
  build-logs/D-good-test-deps-change.log

# Inspect a full log to see steps with data:
less build-logs/D-good-test-deps-change.log
~~~

**Do not blindly grep for `CACHED` and count lines to claim successful optimization.** You must inspect **the specific dependency install step** and its relevant inputs.

### 13.2. Quantifying effectiveness properly

A report can record:

~~~text
Metric 1: Did npm ci have to run on a source-only change? (Yes/No)
Metric 2: Rebuild duration after a source-only change.
Metric 3: Dependency install duration after a lockfile change.
Metric 4: Bytes transferred in build context; final image size.
Metric 5: Any test failures or mismatched package versions?
Metric 6: Are SBOM/provenance and proper policy gates present at release?
~~~

**A valid conclusion** holds only when the build meets functional/security requirements and cache steps are verified. A single faster run due to a closer registry or idle CPU is not sufficient proof.

### 13.3. Do not compare "cold builds" when the cache is not truly cold

For instance, `docker buildx build --no-cache` skips instruction layer cache for that build, yet the npm cache mount **may still exist**. Thus that command does not accurately simulate a brand-new runner with zero cache, and does not provide a clean network baseline for `npm ci`.

To measure cold starts rigorously, use **a dedicated test builder/VM with a planned setup and cleanup**, rather than pruning a shared builder serving other work. Record builder/cache state before measuring.

## 14. Advanced Cache Keys: ARG, Environment, and Misplaced Steps

### 14.1. Why can ARG cause a cache miss?

~~~dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=dev
RUN echo "label=$BUILD_LABEL"
~~~

If `BUILD_LABEL` changes at build time, the associated `RUN` step may invalidate. For an `ARG` declared before `RUN`, changing its value can miss cache starting from where it is used/injected into `RUN`'s environment per Dockerfile semantics.

An anti-pattern:

~~~dockerfile
FROM node:24-alpine
ARG GIT_COMMIT
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
~~~

If the pipeline changes `--build-arg GIT_COMMIT` on every commit, letting `ARG` affect `RUN npm ci` early **can bust the dependency cache** even when the lockfile never changes.

Better: declare/use build metadata only at **the final steps**, or generate OCI labels via the appropriate release/exporter workflow rather than placing a cache-busting build arg before an expensive dependency install.

### 14.2. Environment variables affecting package installation

If you change:

~~~dockerfile
ENV NODE_ENV=production
RUN npm ci --omit=dev
~~~

compared to an environment without `NODE_ENV` declared, the cache graph and npm behavior can differ. Do not toggle env/flags back and forth across measurements and attribute differences to source edits.

### 14.3. Ordering COPY while forgetting the lockfile

Anti-pattern:

~~~dockerfile
COPY package.json ./
RUN npm install
COPY package-lock.json ./
COPY src/ ./src/
~~~

The dependency install step **does not depend on the lockfile at the right time**, risking a different dependency tree than CI expects. "Optimizing cache" by removing the lockfile from the dependency step **breaks reproducibility**. Always `COPY package.json package-lock.json ./` before `RUN npm ci`.

### 14.4. Build scripts can write to cache or introduce native dependencies

In real Node projects, `npm ci` may run lifecycle scripts and build native modules. If dependencies compile native `.node` addons, they must match the runtime **OS/architecture/libc**. Never copy `node_modules` from a macOS host into Linux Alpine just to save time; `node:alpine` uses musl, unlike many glibc images.

Cache keys and BuildKit stages must respect `linux/amd64`, `linux/arm64`, and target platforms. An ARM64 `node_modules` installation must never be reused as a valid artifact for amd64. For multi-platform builds, build dependency stages per target platform and test each platform.

## 15. BuildKit Cache and Image Layers Are Not a "Single Store"

At least four areas must be distinguished:

| Layer | Example | Who manages it? |
| --- | --- | --- |
| BuildKit instruction cache | `COPY` and `RUN` result snapshots | Buildx builder |
| BuildKit cache mount | `/root/.npm` tarball cache | BuildKit builder local storage |
| Local Engine image store | `cachelab003:good` after `--load` | Docker daemon |
| External build cache | Registry `:buildcache-main` or GitHub Actions cache | Registry/CI backend, builder import/export |

`docker image ls` lists images in the **Engine**, not all internal BuildKit cache records. `docker buildx du` can show cache size for the selected builder; `docker system df` reports Docker Engine objects and may not reflect all cache mounts on a different builder backend.

### 15.1. Inspecting builder and disk usage without deleting anything

~~~bash
docker buildx ls
docker buildx du
docker image ls --filter reference='cachelab003:*'
docker system df
~~~

`docker buildx du` and `docker system df` are mainly observational; numbers can vary by driver, Docker Engine version, containerd image store, and GC state.

### 15.2. Why does cache remain after deleting an image?

Deleting `cachelab003:good` from the local image store does not necessarily delete BuildKit snapshots or the npm cache mount. Conversely, BuildKit GC may evict cache records even while an image tag still sits in the Engine. Do not use the image tag list as a proxy for cache hit certainty.

### 15.3. Isolated Buildx builders

`docker buildx ls` may show builders using `docker`, `docker-container`, remote, or Kubernetes drivers. Switching builders means switching cache stores (except what was externalized/imported), so a new build will not see old cached results. Running `docker context use` can also switch the effective daemon/builder context.

In this lab, **do not switch builders between B, C, D, E, and F**. If forced to switch, note the cache reset as an environment change rather than blaming a source edit.

## 16. When to Use `--no-cache`, `--no-cache-filter`, and `--pull`?

These flags serve different purposes:

| Flag/measure | Purpose | Limitation |
| --- | --- | --- |
| `--no-cache` | Do not reuse instruction cache for that build | Does not guarantee cache mounts/network caches are empty |
| `--no-cache-filter deps` | Selectively invalidate stage `deps` when supported by backend/version | Necessary downstream stages still rebuild |
| `--pull` | Check/fetch a newer base image when needed | Does not automatically run a vulnerability scan |
| Edit `package-lock.json` | When the dependency tree is legitimately updated | Intentionally misses the install layer |
| Edit Dockerfile instruction | When build logic/options change | Invalidation can cascade downstream |
| Builder/CI cache reset | When a cold measurement is required or to fix corrupt cache | Should not be done on shared infrastructure |
| `docker buildx prune` | Clean cache within an intentional scope | **Can wipe other projects' caches and slow down CI** |

### 16.1. Example of `--no-cache-filter`

~~~bash
# Only in the lab, when wanting to test the dependency stage specifically
docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --no-cache-filter deps \
  --progress=plain \
  --load \
  --tag cachelab003:good \
  .
~~~

When doing this, do not report "source-only change caused a miss" because you just **intentionally forced the deps stage to rebuild**. This is a diagnostic tool, not benchmark C.

### 16.2. `--pull` and mutable base tags

Base image tags can be updated. If you write:

~~~dockerfile
FROM node:24-alpine
~~~

a later build may pull a new digest or keep using a cached base depending on builder state and flags. When the base changes, the dependency stage may need to rebuild even if package manifests did not change. In production releases, usually pin the base digest and establish safe version-bump automation/policies instead of "just keeping old cache."

### 16.3. Do cached `RUN apt-get update` or `npm install` detect new CVEs automatically?

No. BuildKit cache lookup for `RUN` **does not automatically inspect external package repository states**. If `RUN apk add ...` or `RUN apt-get update ...` is cached, the command does not rerun to pick up security updates. Similarly, a cached `RUN npm ci` will not "check new advisories" for locked packages.

You need an **SBOM/image scanning process against current advisory DBs**, intentional base/version upgrades, and building a new image digest. Never rely on "built today" as proof that all packages are up to date.

## 17. Applying to CI: Why Is Local Cached While a New Runner Is Slow?

When running sequentially on a laptop, `Dockerfile.good` reuses the `deps` layer from BuildKit's local cache. In CI, each job may spin up a fresh VM/runner, a fresh Buildx builder, and empty cache storage.

~~~mermaid
flowchart TD
    CI1["CI run #1, runner A"] --> BUILD1["Build image<br/>deps cache generated"]
    BUILD1 --> END1["Runner A terminated<br/>local cache may be lost"]
    CI2["CI run #2, runner B"] --> MISS["New builder:<br/>lacks deps cached layer"]
    REG["OCI registry cache<br/>:buildcache-main"] --> IMPORT["--cache-from"]
    IMPORT --> CI2
    CI2 --> EXPORT["--cache-to mode=max<br/>after authorized build"]
    EXPORT --> REG
~~~

**Layer ordering alone solves only half the CI problem.** If the builder has no cache between runs, even with `COPY package.json` first, the runner still has to redo package installation. Consider **external BuildKit cache** to import/export across builds.

### 17.1. Registry cache with Buildx

**Illustrative example only**; do not run without registry access:

~~~bash
IMAGE="ghcr.io/your-org/cachelab003"
CACHE_REF="ghcr.io/your-org/cachelab003:buildcache-main"
CANDIDATE_TAG="candidate-replace-with-commit"

docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --platform linux/amd64 \
  --cache-from "type=registry,ref=$CACHE_REF" \
  --cache-to "type=registry,ref=$CACHE_REF,mode=max" \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

This command modifies a remote registry; only use `IMAGE` and `CACHE_REF` belonging to an authorized repository. Do not use `your-org` literally and do not attempt to write to someone else's image repository.

### 17.2. Why `mode=max`?

- `mode=min`: exports cache needed for the final image output according to the cache backend model.
- `mode=max`: exports cache for more intermediate stages, useful for **multi-stage Dockerfiles** with `deps`/`test`/`runtime`.
- For pipelines exporting only the final stage, many cache entries for other stages may be missing under `mode=min`.
- `mode=max` typically costs more storage/bandwidth, trading off against rebuild speed.

Registry cache is **a separate cache object/reference**, and should not reuse the release image tag. Overwriting the cache ref with an image ref breaks the semantics of both.

### 17.3. Backend/driver requirements

Per Docker documentation, the registry cache exporter with the default `docker` driver depends on the **containerd image store** being enabled; otherwise, choose a supported Buildx driver such as `docker-container` or configure the Engine accordingly.

Do not assume "Docker buildx is installed" means every cache exporter works. When an exporter reports unsupported, check:

~~~bash
docker buildx version
docker buildx ls
docker info
~~~

On a shared host, do not change the default builder/daemon storage backend yourself just to pass an exercise. Coordinate with the administrator and use a CI-managed builder.

### 17.4. External cache does NOT automatically include npm cache mounts

This is a common distinction:

~~~text
CI run A:
  deps RUN npm ci → creates image layer and stores npm tarballs in cache mount

Export --cache-to registry:
  may export BuildKit result/layers of deps
  DOES NOT automatically export /root/.npm cache mount data

CI run B:
  imports image layers from registry → deps RUN can be CACHED
  if lockfile changes → deps RUN reruns
  runner B's npm download cache mount may be empty
~~~

Thus, layer caching can work across CI runs while the **npm package download cache mount is absent** on a fresh runner. Do not describe `--cache-to` as automatically sharing all contents of `RUN --mount=type=cache`.

Mechanisms/workarounds exist to transfer cache mount data separately, but they require reviewing security, concurrency, quotas, and platform dependencies. For most pipelines, prioritize **clean layer boundaries** and **valid registry caching** before adding complex workarounds.

## 18. CI Sample: Test First, Build Candidate, Controlled Cache

The GitHub Actions example below illustrates a basic release-ready structure (replace repository, permissions, and versions per your organization). The workflow triggers only on a protected `main` branch; untrusted pull requests **must not be permitted** to write to the cache ref trusted by release jobs.

~~~yaml
name: docker-cache-lab

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    env:
      IMAGE: ghcr.io/your-org/cachelab003
      CACHE_REF: ghcr.io/your-org/cachelab003:buildcache-main
    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Setup Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to registry
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Run unit-test stage
        uses: docker/build-push-action@v7
        with:
          context: .
          file: Dockerfile.good
          target: unit-test
          push: false
          cache-from: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main

      - name: Build/push candidate image
        uses: docker/build-push-action@v7
        with:
          context: .
          file: Dockerfile.good
          target: runtime
          platforms: linux/amd64
          push: true
          tags: ghcr.io/your-org/cachelab003:candidate-${{ github.sha }}
          cache-from: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main
          cache-to: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main,mode=max
          provenance: mode=min
          sbom: true
~~~

**Preconditions for use:**

- Replace `your-org` with a GitHub organization/repository with GHCR package push rights.
- The example uses Action version tags for readability; **production must pin each Action by an approved full commit SHA** and manage dependency updates.
- GHCR `GITHUB_TOKEN` must have `packages:write` and appropriate repository/package permissions.
- Registry and build cache operations can fail due to permissions, network, or backend drivers.
- The `push: false` test job with target `unit-test` runs `npm test`; the runtime job **does not rerun the test stage**. If tests fail, GitHub Actions halts before pushing.
- This template **does not yet include smoke tests on the candidate digest**, vulnerability policy gates, Cosign verification, approvals, and deployment. Do not call it a complete release security pipeline.
- A candidate image is only eligible for release after verifying **the exact OCI digest** of the pushed image in a complete workflow.

### 18.1. Add artifact-level testing and scanning, without rebuilding

After `docker/build-push-action`, grab `steps.<build_id>.outputs.digest`, construct `registry/image@sha256:...`, and then:

1. `docker pull image@digest` and run HTTP smoke/integration tests against **the exact pushed image**.
2. Scan `registry://image@digest` with Docker Scout or a scanner enforcing policy/exit codes.
3. Inspect SBOM/provenance and platform coverage.
4. Sign/verify if required by release policy.
5. Apply the release tag to **that exact digest** without rebuilding.
6. Deploy by `image@digest`.

Rationale: external cache makes builds faster, but does not prove the release is the exact tested artifact. **Cache optimization and supply-chain security must go hand in hand.**

### 18.2. Do not allow untrusted pull requests to write to the shared release cache

A shared `:buildcache-main` cache written by pipelines running untrusted code creates risks of cache poisoning or race/overwrite issues. A safer design:

| CI source | Read cache | Write cache |
| --- | --- | --- |
| PR from fork/untrusted branch | Read-only from approved sources if policy permits | **Never** write to shared protected cache |
| Trusted main branch | Read controlled cache | Allowed to write protected cache ref |
| Release signing/promotion | May read trusted cache during build | Should not arbitrarily overwrite or alter release artifacts |
| Scheduled rebuild/security patch | Read cache per policy | Write ref/version within approved trust domain |

If your organization uses `type=gha`, also understand GitHub Actions cache scopes, API tokens, quotas, read/write restrictions, and the caveat that cache mounts are not automatically exported. Never embed secrets into cache keys or cache tarballs.

## 19. Cache and Security: Fast Is Not Enough

### 19.1. Do not put tokens into ARG/ENV

Anti-pattern:

~~~dockerfile
ARG NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken "$NPM_TOKEN" \
    && npm ci
~~~

`ARG` data can appear in build metadata/provenance/logs, and the token can persist inside npm config files or layers. **Do not apply this example** with real credentials.

Instead, BuildKit provides secret mounts for private npm configuration:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    --mount=type=cache,id=npm-private-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund
~~~

When building, pass the secret from an authorized source:

~~~bash
# NPMRC_PATH points to a secure file supplied by the CI secret manager in an appropriate environment
docker buildx build \
  --secret id=npmrc,src="$NPMRC_PATH" \
  --tag cachelab003:private-demo \
  --load \
  .
~~~

This is a **separate sample**, not meant to be run unmodified against the lab's `Dockerfile.good` (`Dockerfile.good` currently **requires no secret**). Mounting a secret file does not prevent scripts from logging/copying the token themselves. The npm download cache may contain metadata/artifacts of private packages; restrict access and retention of cache mounts/external caches to the proper trust boundary.

### 19.2. Secret contents do not automatically trigger invalidation

BuildKit **does not automatically include the bytes of a secret mount in the cache key**. If a token/secret rotates, the `RUN` step may remain `CACHED` because the command and public inputs did not change. This protects the secret's content, though if a build outcome genuinely needs to rerun after rotation, invalidate the step **intentionally** using a **non-secret** parameter, such as a policy/credential epoch counter, and record an audit trail.

Do not put raw passwords/tokens into `--build-arg CACHEBUST=...`. Build ARG values can be stored in metadata/provenance; cache-bust values must be non-sensitive.

### 19.3. Cache poisoning and base source risks

- A `FROM` base referencing an uncontrolled tag can be swapped to a different digest; pin digests and verify registry provenance when required.
- Package tarballs in the npm cache mount undergo integrity checks against the lockfile, yet dependency sources, scripts, and supply-chain policies must still be validated.
- BuildKit cache imported from a registry requires commensurate **trust/permissions**; never let untrusted jobs write to a protected cache.
- Cache exporters are not places to store secrets or signing keys.
- `npm ci --no-audit` does not equal "CVE-free"; scan the runtime image after build.
- A cached `npm ci` does not automatically update old packages when new CVEs appear; use approved lockfile/base updates + rebuilds.
- The `COPY src` stage must not be skipped just because "dependencies were cached"; the application needs a fresh artifact reflecting the new source.

### 19.4. Multi-platform and native dependencies

If adding `--platform linux/amd64,linux/arm64`:

- Each platform must have its own image manifest and runnable runtime.
- Node native addons may need compilation for the target architecture and glibc/musl ABI.
- Never copy `node_modules` installed on macOS or amd64 into an ARM64 image simply because you selected a platform tag.
- The npm cache mount stores archives that may be reusable across some packages, **not an installed `node_modules` shared across all architectures**.
- Buildx builders may need native nodes/QEMU/cross-compilers; measure cache per platform.
- Scanners/CI must test every required platform, not just amd64.

## 20. Troubleshooting: Unexpected Cache Hits or Misses

| Symptom | Common cause | Check and resolution |
| --- | --- | --- |
| `npm ci` reruns after every source edit in bad | `COPY . .` before install | Separate `COPY package manifests` before `RUN npm ci` |
| Good still reruns npm after source edit | Changed builder, base, ARG, manifests, or actual Dockerfile | Check `buildx ls`, `COPY` logs, diff manifests |
| Good `COPY src` does not update after `touch` | mtime is not in checksum | Edit actual content and re-read source |
| Good misses code edits | Building wrong context/path or excluded by ignore | Check `pwd`, build context `.`, `.dockerignore`, Dockerfile COPY paths |
| `npm ci` reports package-lock mismatch | Edited `package.json` without updating lock | Regenerate lockfile via npm, commit/review |
| `npm ci` reports ENOENT package-lock | Lock not created or ignored | `test -s package-lock.json`, `.dockerignore` |
| `npm ci` reruns even though lock unchanged | Earlier `ARG`/instruction changed | Read Dockerfile history and verbose logs |
| Image missing module | Runtime copied modules from wrong path or installed with wrong flags | Check `COPY --from=deps`, `npm ci` logs, module requires |
| App runs but tests never executed | Only built `--target runtime` | Explicitly build `--target unit-test` |
| Node tests fail yet CI stays green | Exit code swallowed by pipe/CI step | `set -o pipefail`, no `|| true` |
| Changing build logs causes bad to always miss | Logs copied by `COPY . .` | Ignore `build-logs/` |
| Cache mount exists yet still downloads | Cache GC'd/missed or new package added | Inspect npm logs, builder, network, lockfile |
| Cache mount empty in new CI runner | Cache mounts are not exported externally by default | Import layer cache; consider separate mount persistence |
| `cache-to type=registry` unsupported | Incompatible builder driver/containerd store | Check `buildx ls`, cache backend docs |
| Registry cache not imported | Wrong ref, auth, missing cache, offline | Check `cache-from` logs, permissions, verify ref |
| Untrusted PR overwrote protected cache | Misconfigured cache IAM/workflow permissions | Separate trust scopes; only trusted main writes |
| `docker image ls` does not show BuildKit cache | Engine image store differs from builder cache | `docker buildx du`, builder selection |
| `--load` loses multi-platform index | Classic image store/exporter limits | Use `--push` with OCI registry for multi-platform |
| `--no-cache` yet npm is still fast | Cache mount/download caches still present | Do not treat as truly cold |
| `--pull` rebuilds everything | Base digest updated | This can be a valid security patch |
| Using mtime to cache-bust does not work | Docker ignores mtime for COPY checksum | Change version/input intentionally |
| Secret file appears in image | `COPY . .`, ARG/ENV, not ignored | Audit context, rotate, use BuildKit secrets |
| Differences between amd64 and arm64 | Native deps or wrong stage platform | Check manifest, native modules, target tests |
| Build succeeds but runtime HTTP fails to start | Startup, port, process exited | Check `docker logs`, inspect, port binding |
| `docker buildx prune` affects other jobs | Shared cache deleted | Do not prune shared host; use managed GC |

### 20.1. Decision tree when results differ from expectations

~~~mermaid
flowchart TD
    A["After source edit, npm ci RERUNS"] --> B{"Using Dockerfile.bad?"}
    B -->|Yes| FIX["Reorder COPY per Dockerfile.good"]
    B -->|No| C{"Did package.json / lockfile change?"}
    C -->|Yes| EXPECT["Reinstalling dependencies is CORRECT"]
    C -->|No| D{"Same builder/context/platform/base?"}
    D -->|No| RESET["Different cache store or base changed"]
    D -->|Yes| E{"Other copied/bound files or ARG changed?"}
    E -->|Yes| INPUT["Trim build context / move ARG appropriately"]
    E -->|No| CACHE["Inspect detailed BuildKit logs and cache availability"]
    EXPECT --> VERIFY["Unit test + runtime smoke test"]
    FIX --> VERIFY
    RESET --> VERIFY
    INPUT --> VERIFY
    CACHE --> VERIFY
~~~

**Never fix a cache issue by skipping tests or dropping the lockfile.** If dependencies truly changed, a cache miss is a correctness feature.

## 21. Lab Completion Criteria

To consider the practice successful, merely having an image build PASS is not enough. Submit **evidence** in each group:

### 21.1. Source and dependency correctness

- [ ] `package.json` specifies `lodash` with an explicit version.
- [ ] `package-lock.json` was generated by npm and stays in sync with the manifest.
- [ ] `npm ci` succeeds before and after adding `dayjs`.
- [ ] `npm test` actually ran in the `unit-test` target.
- [ ] After source edits, unit tests assert the new message and PASS.
- [ ] Final runtime `cachelab003:good` runs and `/health` returns `ok`.
- [ ] Runtime runs as `USER node`, without root.
- [ ] `node_modules` was not copied from the host into the image.

### 21.2. Verifying cache behavior

- [ ] Saved logs A1, B, C, D, E, and F in an ignored directory.
- [ ] Accurately marked the `RUN npm ci` step and its `CACHED`/executed state.
- [ ] Source-only edit: bad misses install cache, good keeps dependency layer cached.
- [ ] Dependency/lockfile change: good reinstalls at the right time instead of reusing an old install layer.
- [ ] Can explain how npm cache mount reuses tarballs without caching mismatched `node_modules` versions.
- [ ] Editing a file under `build-logs/` does not affect the build context when `.dockerignore` is configured properly.
- [ ] Merely running `touch` on a file is not treated as a content change.
- [ ] Timings in reports come from the actual practice machine, never fabricated.
- [ ] Kept builder/context/platform/flags constant across comparisons.

### 21.3. Safety and operations

- [ ] Did not run `docker builder prune`/`docker system prune` on a shared daemon.
- [ ] Did not put `.env`, private keys, or tokens into build context/layers.
- [ ] Did not pass real tokens via `ARG`/`ENV`.
- [ ] Understands that external cache does not automatically carry cache mount contents.
- [ ] CI allows only trusted sources to write to protected caches.
- [ ] Does not conclude a cache hit means an image passed vulnerability scanning.
- [ ] If releasing, scan/sign/verify **the final artifact's OCI digest**, rather than rebuilding from the same source and calling it the same package.
- [ ] Have a cleanup plan targeting only the lab's images/containers.

## 22. Controlled Extension Challenges

### 22.1. Challenge 1 — decouple the effects of COPY ordering and npm cache mount

Currently the two Dockerfiles differ in **two dimensions**: COPY ordering and presence/absence of a cache mount. To draw a grounded conclusion about each factor individually, design a 2×2 matrix:

| Variant | COPY manifests before source? | npm cache mount? |
| --- | --- | --- |
| A | No | No |
| B | Yes | No |
| C | No | Yes |
| D | Yes | Yes |

Use the same base image, flags, lockfile, and builder. After a source-only change, compare `RUN npm ci` cache hits along the **COPY ordering** axis. After a lockfile change, compare package download times along the **cache mount** axis. Never change multiple variables at once and attribute all differences to a single cause.

**No need to add extra variants to this lesson's module data**; this challenge is an exercise in the learner's own lab.

### 22.2. Challenge 2 — edit the test file without editing source

Change only the assertion message/test name in `test/greeting.test.js` (without changing package manifests). Predict:

- `Dockerfile.bad` `COPY . .` misses → reinstalls dependencies.
- `Dockerfile.good` `deps` stays cached.
- `Dockerfile.good` `unit-test` reruns `RUN npm test`.
- `Dockerfile.good` `runtime` can remain cached because the `runtime` stage **does not copy `test/`** and does not depend on `unit-test`.

This is a useful separation: **changed test inputs do not mean production runtime bytes must change**. Still, CI must run the new test check before releasing.

### 22.3. Challenge 3 — add a data file to source

Add `src/message.txt` and update the server to read it. Because `Dockerfile.good` already uses `COPY src/ ./src/`, the new file is included in runtime while the dependency stage stays unchanged. If a Dockerfile only copied specific fixed `.js` files, the new file would be missing. Cache optimization must never drop required application assets or configs.

### 22.4. Challenge 4 — change the base image digest

Pin an approved base image digest, record it, and then update it per policy to a new digest. Predict cache invalidation and verify that the new image is scanned/tested rather than merely seeing cached dependency output. Do not use a shifting `:latest` base without logging, which makes experiments hard to reproduce.

### 22.5. Challenge 5 — controlled Buildx registry cache

On an authorized lab registry/staging environment:

1. Use a builder supporting `type=registry`.
2. Build/push once with `--cache-to ...mode=max`.
3. Use a fresh lab builder/runner and `--cache-from` with the same ref.
4. Prove `RUN npm ci` can be `CACHED` from the imported result when the lockfile has not changed.
5. Modify the lockfile; observe `RUN npm ci` rerunning while the npm cache mount may still be empty on the fresh builder.
6. Audit who can write to the cache, inspect import/export logs, and scan the exact final image digest.

This exercise **impacts registries and IAM**. Do not run it against protected production caches without authorization.

## 23. Clean Up Exact Lab Objects and Retain Evidence

### 23.1. Check before deleting

~~~bash
docker ps -a --filter name=cachelab003-api
docker image ls --filter reference='cachelab003:*'
docker buildx ls
~~~

Confirm that container/image names belong to the lab. If names collide with another project, **do not** run deletion commands based solely on a prefix.

### 23.2. Delete lab containers and images (optional)

~~~bash
# Only if this container was genuinely created by the lab and still exists
docker rm -f cachelab003-api

# Only remove exact local image tags created by the lab, once no containers reference them
docker image rm cachelab003:bad cachelab003:good cachelab003:test
~~~

The commands may return `No such container`/`No such image` if already cleaned up; that does not mean you should delete other resources.

**Do not run:**

~~~bash
# Dangerous commands for shared environments: DO NOT run in the lab
docker system prune --all --volumes
docker buildx prune --all
~~~

They can affect caches, unused images, volumes, and data belonging to other workloads. Cache mounts/npm archives remaining in the builder can be garbage-collected under administrative policy; **you do not have to destroy the entire builder to clean up three image tags**.

### 23.3. Keep build logs for evaluation

`build-logs/` contains the A–F comparison evidence and is already ignored from the build context. You may keep it locally in the lab until completing the practice. Before sharing externally, review for sensitive registry hosts, image names, private paths, network information, or package metadata.

Do not include `build-logs` in the image or release artifact. Never commit npm credentials, `.env` files, or Docker config auth tokens.

## 24. Self-Check Questions

1. **Why does `COPY . .` before `npm ci` cause a cache miss when source changes?** Because the input state of the install step changes.
2. **Why is `COPY package.json package-lock.json` before source better?** It establishes a separate cache boundary for dependencies.
3. **When only source changes, what should `RUN npm ci` in Dockerfile.good do?** Cache hit if builder/cache/base/flags remain unchanged.
4. **When the lockfile changes, should `RUN npm ci` stay cached?** No; it must install the new dependency tree.
5. **How does a cache mount help when the install layer misses?** It reuses preserved package download caches.
6. **Does a cache mount place `node_modules` into the final image?** Not automatically; the `npm ci` step creates modules inside the build stage layer.
7. **Does `--cache-to type=registry` automatically export the `/root/.npm` mount?** No.
8. **How does `npm ci` differ from `npm install` in CI?** It installs strictly from the lockfile and fails if manifest/lockfile are out of sync.
9. **Why not copy host `node_modules`?** Different OS/architecture, uncontrolled artifacts, and polluted context/cache.
10. **When does editing a file under `build-logs/` affect the cache?** When the file is not ignored and gets copied/bound into the build graph.
11. **Can `touch` reliably force a cache miss for COPY?** No; mtime is not part of the checksum.
12. **What does `CACHED` on `RUN npm ci` mean?** The command did not execute; BuildKit reused a prior result.
13. **If `RUN npm ci` actually runs yet downloads few packages, what likely helped?** A populated cache mount/npm tarballs.
14. **Do new source tests run if you only build the runtime target of Dockerfile.good?** No; the `unit-test` stage must be built explicitly.
15. **Why must unit tests rerun when source changes?** To verify the new behavior; a stale test cache hit is insufficient.
16. **Does Dockerfile.good runtime copy the `test/` directory?** No.
17. **After a source change, can both bad and good still run the app accurately?** Yes; cache optimization does not dictate application logic.
18. **How do you measure time without fabricating numbers?** Save logs and record `SECONDS`/`time` from the actual machine.
19. **Does a faster build run automatically prove a layer cache hit?** No; you must inspect the BuildKit log.
20. **Why use the same builder across comparisons?** Cache storage belongs to the builder; switching builders invalidates the comparison.
21. **Does switching Docker context affect caching?** Potentially, because the effective daemon/builder differs.
22. **Why isn't `docker image ls` enough to inspect BuildKit cache?** The Engine image store is separate from the builder cache store.
23. **What is `docker buildx du` used for?** Inspecting the selected builder's cache disk usage.
24. **Does `--no-cache` delete the npm cache mount?** Not necessarily.
25. **What does `--no-cache-filter deps` do?** Intentionally invalidates the `deps` stage where supported.
26. **Does `--pull` mean the image has been scanned?** No; it relates to updating the base image.
27. **Can changing the base digest cause the install layer to miss?** Yes.
28. **Do cached `RUN apk`/`apt`/`npm` steps automatically fetch new CVE patches?** No; you must scan and intentionally bump versions.
29. **If `ARG GIT_COMMIT` changes before install, what happens?** It can invalidate `RUN` install even when manifests do not change.
30. **Why shouldn't you drop the lockfile to "improve caching"?** Because doing so sacrifices resolution control and reproducibility.
31. **Does `.dockerignore` hide secrets from all build metadata?** No; secret managers and context audits are still needed.
32. **Why not use ARG for NPM_TOKEN?** Risk of exposure in metadata, logs, layers, and provenance.
33. **Does a BuildKit secret mount automatically invalidate when the credential rotates?** Not based on secret content.
34. **Why shouldn't untrusted PRs write to a protected registry cache?** Cache poisoning and trust-boundary risks.
35. **What is `mode=max` external cache useful for?** Intermediate multi-stage cache records.
36. **Why is a fresh CI runner slow despite an optimized Dockerfile?** It lacks local builder cache; external cache import is needed.
37. **Why might registry layer cache import work while npm download cache is empty?** Cache mount contents are not exported with external layer exporters.
38. **Do Node native modules care about platform?** Yes; installed binaries can depend on architecture/libc.
39. **Should you run `docker system prune --volumes` at the end of the lab?** Not on a shared host; it can cause data loss.
40. **Does cache optimization allow skipping container smoke tests?** No; caching and functional correctness are separate goals.
41. **Is a cached image that passed an earlier CVE scan sufficient for today's release?** No; scanning must match the current digest, policy, and advisories.
42. **When dependencies change, is an "npm ci cache miss" an error or correct behavior?** Correct behavior; it is necessary invalidation.
43. **Why should CI pin base image digests?** To control build input changes and supply-chain provenance.
44. **What is the key takeaway of this lesson?** Source changes keep dependency layers cached; dependency changes force dependency updates; cache mounts speed up downloads.
45. **How do you prove that conclusion?** BuildKit logs, controlled file edits, unit tests, smoke tests, and actual measurement tables.

## 25. Official References

- [Docker Docs – Docker build cache](https://docs.docker.com/build/cache/): build caching model and layer dependencies.
- [Docker Docs – Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cache keys, COPY/ADD/RUN behavior, mtime, ARG, and secrets.
- [Docker Docs – Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): layer ordering, `.dockerignore`, bind/cache mounts, and external caches.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `RUN --mount=type=cache`, `--mount=type=secret`, arguments, and stages.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating deps/tests/runtime and copying stage artifacts.
- [Docker Docs – .dockerignore and build context](https://docs.docker.com/build/concepts/context/#dockerignore-files): shrinking context and controlling sources.
- [Docker Docs – Cache storage backends](https://docs.docker.com/build/cache/backends/): inline, registry, local, and GHA cache availability.
- [Docker Docs – Registry cache](https://docs.docker.com/build/cache/backends/registry/): `mode=max` and OCI registry cache exporter.
- [Docker Docs – GitHub Actions cache management](https://docs.docker.com/build/ci/github-actions/cache/): scope, permissions, backends, and cache-mount caveats.
- [Docker Docs – GitHub Actions with Docker Build](https://docs.docker.com/build/ci/github-actions/): `build-push-action` and workflow examples.
- [Docker Docs – Docker Build secrets](https://docs.docker.com/build/building/secrets/): protecting credentials during build stages.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): target architectures, QEMU/native builders.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance and registries/exporters.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): scanning OCI images for vulnerabilities and enforcing policies.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--progress`, `--target`, `--load`, cache flags.
- [Docker Docs – docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): inspecting builder cache usage.
- [Docker Docs – docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/): cache deletion scope and warnings.
- [npm CLI – npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci): lockfile-based clean install and CI behavior.
- [npm CLI – npm install](https://docs.npmjs.com/cli/v11/commands/npm-install): package/lockfile changes.
- [npm CLI – npm pkg](https://docs.npmjs.com/cli/v11/commands/npm-pkg): controlled package manifest editing.

**Mental model to remember:** **Proper Docker build cache optimization separates inputs by rate of change.** For Node.js: **COPY package manifests → RUN npm ci (with cache mount) → COPY src/test → RUN tests → export runtime image**. When only source changes, `RUN npm ci` should be **CACHED**; when the lockfile changes, `RUN npm ci` **must rerun**, while the cache mount can cut down package re-downloads. `.dockerignore` prevents unintended files from altering the context; CI needs external caching, though it does not automatically export cache-mount bytes. Every test must record **real** logs/timings, and the final image must still be tested, scanned, and published by **OCI digest** before use in critical environments.
