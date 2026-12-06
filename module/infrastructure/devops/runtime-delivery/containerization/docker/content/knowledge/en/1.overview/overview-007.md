# Docker Across Development, Testing, and Deployment Environments

Docker packages an application along with its runtime, libraries, and default configuration into an **image**, and then creates **containers** from that image across different environments. In a DevOps workflow, Docker's greatest value is building a single deployment unit that can be tested, distributed, and traced. To achieve consistency, the team must manage the image, runtime configuration, data, networking, resources, and the release process together.

After this lesson, you will be able to:

- Distinguish the roles of Docker Engine, images, containers, and registries in the application lifecycle.
- Design a development environment convenient for editing code, a repeatable testing environment, and a controlled deployment environment.
- Use multi-stage Dockerfiles, BuildKit, and Docker Compose to build, run, and test a sample application.
- Build a CI/CD flow that releases the exact tested image with traceability back to the source code version.
- Recognize common pitfalls in networking, volumes, configuration, resources, and security when promoting across environments.

## 1. General Model: One Image, Multiple Runtime Environments

Docker Engine accepts build, pull, create, run, and stop commands; it manages containers, images, networks, and volumes on the Docker host. A Dockerfile describes how to build an image; BuildKit executes the build and optimizes caching; Docker Compose declares how to run one or more services; a registry stores and distributes images among developer machines, CI, and deployment hosts.

~~~mermaid
flowchart LR
    A["Source code + Dockerfile"] --> B["BuildKit builds image"]
    B --> C["Image registry"]
    B --> D["Dev: container + bind mount"]
    B --> E["Test: ephemeral container"]
    C --> F["Staging: image by digest"]
    C --> G["Production: same image digest"]
    D --> H["Code edit feedback"]
    E --> I["Test results"]
    F --> J["Pre-release verification"]
~~~

An **image** is a read-only template consisting of layers and metadata; a **container** is a running or stopped instance with its own writable layer, process state, and network/resource settings. One image can spawn multiple independent containers. When a container is deleted, data stored only in its writable layer is lost too; data that must persist belongs in a volume, external storage, or a dedicated service.

| Aspect | Development (dev) | Testing (test/CI) | Deployment (staging/production) |
| --- | --- | --- | --- |
| Goal | Fast code edits and feedback | Repeatable results, catching bugs | Stability, security, observability, and recovery |
| Source code | Can bind-mount code from developer machine | Packaged inside image, unchanged at runtime | Uses released image, no source bind mounts |
| Tag/digest | Local mutable tags | Build tied to commit | Locked by digest or tightly governed tag |
| Configuration | Dev-specific environment variables | Isolated test env vars and test data | Config and secrets from operations systems |
| Dependencies | Mock services or local database | Ephemeral services, freshly initialized data | Durable services with a backup plan |
| Lifecycle | Easy to start, stop, delete, recreate | Automated spin-up and teardown per run | Health checks, resource limits, rollout, and rollback |

The core principle is **build once, test that artifact, and deploy the exact tested artifact**. Each environment can supply different environment variables, secrets, endpoints, and resources; those changes do not require editing or rebuilding the source code inside the image.

Docker does not automatically guarantee identical environments. The kernel, CPU architecture (`amd64`/`arm64`), network configuration, mounts, system time, and external services can still differ. Linux containers use the host's Linux kernel; on Docker Desktop, Docker runs inside a Linux environment managed underneath the personal OS.

## 2. End-to-End Example: Packaging a Node.js API

We will use a small HTTP API with a `GET /healthz` endpoint to see clearly how the same source code moves across all three environments. This example requires no database; in real systems, you can add PostgreSQL, Redis, or other services via Compose for integration testing.

Project structure:

~~~text
demo-api/
├── .dockerignore
├── Dockerfile
├── compose.yaml
├── compose.test.yaml
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── test/
    └── health.test.js
~~~

`package.json`:

~~~json
{
  "name": "demo-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "dev": "node --watch src/server.js",
    "start": "node src/server.js",
    "test": "node --test"
  }
}
~~~

Generate `package-lock.json` via `npm install --package-lock-only` and commit the lockfile to Git. `npm ci` inside the Dockerfile requires the lockfile to match `package.json`; this ensures dependencies are installed at pinned versions.

`src/server.js`:

~~~javascript
const http = require('node:http');

function createServer() {
  return http.createServer((req, res) => {
    if (req.method === 'GET' && req.url === '/healthz') {
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    res.writeHead(404);
    res.end();
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT || 3000);
  const server = createServer();
  server.listen(port, '0.0.0.0', () => {
    console.log('Listening on port ' + port);
  });
  process.on('SIGTERM', () => server.close());
}

module.exports = { createServer };
~~~

The application listens on `0.0.0.0` so sibling containers or published ports can connect; if it listens only on `127.0.0.1` inside the container, external connections to the container will generally fail.

`test/health.test.js`:

~~~javascript
const test = require('node:test');
const assert = require('node:assert/strict');
const { createServer } = require('../src/server');

test('GET /healthz returns HTTP 200', async () => {
  const server = createServer();
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));

  try {
    const port = server.address().port;
    const response = await fetch('http://127.0.0.1:' + port + '/healthz');
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { status: 'ok' });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
~~~

The test uses Node.js's built-in `node:test` runner. The sample API writes no data; real applications must also test database interactions, timeouts, dependency errors, and graceful shutdown.

## 3. Multi-Stage Dockerfiles and BuildKit

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM deps AS dev
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]

FROM deps AS test
COPY . .
RUN npm test

FROM deps AS prod-deps
RUN npm prune --omit=dev && mkdir -p node_modules

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000
COPY package.json package-lock.json ./
COPY --from=prod-deps /app/node_modules ./node_modules
COPY --from=test /app/src ./src
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 CMD node -e "fetch('http://127.0.0.1:3000/healthz').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
CMD ["node", "src/server.js"]
~~~

Each stage serves a distinct purpose:

1. `deps` installs dependencies from the lockfile. Copying only the manifests first ensures source code edits do not automatically bust the install cache.
2. `dev` retains development tooling and allows running in watch mode.
3. `test` runs unit tests during the build; if this stage fails, building `runtime` also fails because `runtime` copies code from `test`.
4. `prod-deps` strips dev-only dependencies; `runtime` receives only what is needed to run, omitting test suites and build tooling.

Common commands:

~~~bash
docker build --target dev -t demo-api:dev .
docker build --target test -t demo-api:test .
docker build --target runtime -t demo-api:local .
docker run --rm -p 127.0.0.1:3000:3000 demo-api:local
~~~

Verify from another terminal:

~~~bash
curl --fail http://127.0.0.1:3000/healthz
~~~

`EXPOSE 3000` only records port metadata; `-p` publishes the port from the host to the container. Here the host port is bound to `127.0.0.1` so only the local machine can reach it. For public production services, a reverse proxy or load balancer typically sits in front.

Create `.dockerignore` to keep unnecessary files and sensitive data out of the build context:

~~~dockerignore
.git
node_modules
coverage
npm-debug.log*
.npmrc
.env
.env.*
!.env.example
~~~

BuildKit supports cache mounts like `RUN --mount=type=cache` above. The cache speeds up dependency downloads across builds, yet **does not become part of the final image**. When a build needs tokens to access a private repository, use a secret mount instead of `ARG` or `ENV`:

~~~dockerfile
# Separate example for a project using a private npm registry:
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm npm ci
~~~

~~~bash
docker build --secret id=npmrc,src=.npmrc --target runtime .
~~~

The secret mount snippet is a replacement variant for the `npm ci` command in the `deps` stage when a private registry is required; do not add two parallel install commands. The `.npmrc` file containing secrets must stay out of Git and be excluded from the build context. The secret mount exists only during that `RUN` step; do not print secret values to layers or logs.

In strict environments, pin the base image by digest after evaluating version and vulnerabilities. A tag like `node:24-bookworm-slim` is convenient for exercises, yet tags can point to updated content over time.

## 4. Development Environment: Fast Edits, Explicit Dependencies

`compose.yaml` for a developer workstation:

~~~yaml
services:
  api:
    build:
      context: .
      target: dev
    init: true
    command: npm run dev
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      NODE_ENV: development
      PORT: "3000"
    volumes:
      - .:/app
      - node_modules:/app/node_modules

volumes:
  node_modules:
~~~

Run inside the `demo-api` directory:

~~~bash
docker compose up --build
docker compose exec api npm test
docker compose logs --tail=100 api
docker compose down
~~~

The bind mount `.:/app` makes source edits on the developer's host immediately visible inside the container. The `node_modules:/app/node_modules` volume keeps dependencies tailored to the container's Linux environment, avoiding collisions with a host-installed `node_modules`; Docker initializes a fresh volume from the contents already present in the image. If the lockfile or dependencies change, re-run `npm ci` inside the container and verify the volume state.

Docker Compose automatically creates a network for the project; services on the same network can reach each other by service name as hostname (e.g., `postgres:5432`). Inside the `api` container, `localhost` refers to the `api` container itself, not the host and not the database container. Environment variables should carry the actual endpoints for each target environment.

Development notes:

- Do not place real passwords in `compose.yaml` or commit `.env`; `environment`/`env_file` are suitable for non-secret settings or controlled dev environments.
- File watchers over bind mounts can behave differently between Linux and Docker Desktop; check your tool's watch/polling options if file edits fail to trigger reloads.
- Dev volumes hold ephemeral state that can be recreated. Use `docker compose down --volumes` only when you intentionally want to wipe project volume data.
- Run applications with exec-form `CMD` (JSON array) so processes receive stop signals; `init: true` helps reap child processes in dev.

## 5. Testing Environment: Build It, Run It, Tear It Down

Container testing spans multiple layers. Unit tests verify functions or modules; integration tests verify connections to dependent services; smoke tests verify that the final image starts and returns minimal expected responses; load and security tests evaluate the app under other conditions. Running `npm test` on the host is not enough to prove the production image works.

First, CI builds the `test` target to run unit tests:

~~~bash
docker build --target test -t demo-api:test .
~~~

Next, build a **candidate image** from the `runtime` target and run a smoke test against that exact image on an internal network:

~~~bash
docker build --target runtime -t demo-api:candidate .
~~~

Create `compose.test.yaml`:

~~~yaml
services:
  api:
    image: demo-api:candidate

  smoke:
    image: node:24-bookworm-slim
    depends_on:
      api:
        condition: service_healthy
    command:
      - node
      - -e
      - |
        fetch('http://api:3000/healthz')
          .then(r => process.exit(r.ok ? 0 : 1))
          .catch(() => process.exit(1))
~~~

~~~bash
docker compose -f compose.test.yaml up --no-build --abort-on-container-exit --exit-code-from smoke
docker compose -f compose.test.yaml down --volumes
~~~

The Dockerfile defines a `HEALTHCHECK` on the `runtime` image. Compose waits until `api` reports healthy before starting `smoke`; `smoke` reaches `api` by service hostname on the Compose network, without publishing ports to the host. `--no-build` prevents rebuilding the candidate image; `--exit-code-from smoke` propagates the test runner's exit status so CI can determine pass/fail. When CI runners span different machines, you can push the candidate image to a staging registry, run smoke tests by digest, and promote that exact digest once checks pass.

A passing health check does not prove the app is ready for every request type. Here `/healthz` only checks that the HTTP server responds; real applications may need a readiness endpoint verifying required dependencies. `depends_on` manages startup ordering and initial readiness, not every downstream failure after startup.

For integration tests with a database, add an ephemeral database service, a database health check, and test fixtures in the test Compose project. Each run should use a fresh database or schema; never point CI at a production database or depend on leftover state from prior runs.

## 6. From CI to Staging and Production: Keeping the Same Artifact

A real-world release pipeline might look like this:

~~~mermaid
flowchart LR
    A["Commit code + lockfile"] --> B["Unit test + build"]
    B --> C["Smoke/integration test"]
    C --> D["Scan image + SBOM"]
    D --> E["Push to registry"]
    E --> F["Capture digest + record release"]
    F --> G["Deploy staging"]
    G --> H["Verify and approve"]
    H --> I["Deploy production"]
    I --> J["Observe + rollback if needed"]
~~~

| Control gate | What is verified | On failure |
| --- | --- | --- |
| Build | Dockerfile builds cleanly, dependencies match lockfile | Stop pipeline |
| Test | Unit, integration, smoke tests, and key API contracts | Do not release image |
| Security | CVE scan, secret scan, configuration and image policy checks | Block or require remediation by risk level |
| Publish | Image tagged with commit; digest and metadata recorded | Do not proceed to deploy |
| Staging | Service connectivity, migrations, health/readiness, logs, metrics | Do not promote to production |
| Production | Phased rollout, error rate and performance verification | Roll back to known-good digest |

Example CI tagging and pushing a **candidate image that passed smoke tests** for commit `abc1234` without rebuilding:

~~~bash
docker tag demo-api:candidate registry.example.com/team/demo-api:abc1234
docker push registry.example.com/team/demo-api:abc1234
docker buildx imagetools inspect registry.example.com/team/demo-api:abc1234
~~~

The registry returns a digest formatted as `sha256:...`. Record the image or platform-specific manifest digest in the release record. Use `registry.example.com/team/demo-api@sha256:...` when deploying to staging and production; replace `...` with the real digest from the registry. Tags can be reassigned to different content, whereas a digest pins the artifact content.

A minimal Compose setup for a **single deployment host**, e.g., `compose.prod.yaml`:

~~~yaml
services:
  api:
    image: registry.example.com/team/demo-api@sha256:REPLACE_WITH_REAL_DIGEST
    restart: unless-stopped
    init: true
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    mem_limit: 256m
    cpus: 1.0
    env_file:
      - ./runtime.env
    ports:
      - "127.0.0.1:3000:3000"
~~~

This is an illustrative template: digest and resource limits must be tuned to your artifact, actual workload, and target host. `runtime.env` holds host-specific config and is not committed with source code; production secrets should come from a secret manager or tightly permissioned files. Environment variables can be read by anyone with container admin access, so do not treat them as absolute secret protection.

Operational workflow on the sample host:

~~~bash
docker compose -f compose.prod.yaml config
docker compose -f compose.prod.yaml pull
docker compose -f compose.prod.yaml up -d
docker compose -f compose.prod.yaml ps
docker compose -f compose.prod.yaml logs --tail=100 api
~~~

`docker compose config` validates the Compose file after interpolation. Never share its output if it contains sensitive values. For public production services, place a reverse proxy or load balancer in front of the API's loopback port and configure TLS, domain routing, timeouts, and rate limiting at the appropriate layer.

**Rollback** means switching the image reference back to a previously tested digest and redeploying. If a release included backward-incompatible database migrations, rolling back the image alone may not suffice; design backward-compatible migrations and a data recovery plan.

Docker Compose fits local development, testing, and many single-host deployments. When you need multi-node scheduling, cluster-level self-healing, load distribution, and advanced rollouts, adopt an orchestrator matching those needs; Compose alone does not provide full multi-host orchestration.

## 7. Environment Differences You Must Design Explicitly

### Networking and Service Discovery

- `docker run -p 8080:3000` routes host port 8080 to container port 3000; `EXPOSE` does not create this mapping.
- Containers on the same Compose network connect using service name and container port, such as `http://api:3000`, not the host-published port.
- `localhost` inside a container means that container itself. Connecting from a container to the host requires the platform-appropriate host gateway address or mechanism.
- Do not publish databases or admin services on all interfaces if only internal containers need access.

### Data and Volumes

- **Bind mounts** fit source code during development; file contents and permissions are affected by the host.
- **Named volumes** fit data that must survive container deletion/recreation, such as single-host database storage; backups and restores still need a dedicated plan.
- **Container writable layers** fit transient data. Replacing a container discards this data; backing up an image does not back up volumes.
- Production should treat the application filesystem as immutable; uploads, logs, and business data belong in appropriate storage systems.

### Resources and System Signals

- Cap CPU, memory, PIDs, and open file descriptors according to real needs. Uncapped workloads can starve sibling workloads on the same host.
- Hitting a memory limit can trigger an OOM kill; monitor `docker stats`, container exit codes, and host metrics.
- Applications must handle `SIGTERM` to stop accepting new work and drain active tasks within the grace window. In Dockerfiles, prefer `CMD ["node", "..."]` over shell form, which often fails to forward signals.
- `HEALTHCHECK` reports `healthy`/`unhealthy` status. Docker Engine does not restart a container by default merely because it becomes unhealthy; recovery must be handled at the deployment/orchestration layer.

## 8. Image and Supply Chain Security

Containerization does not automatically make an application secure. Enforce controls from dependency sources through runtime:

1. **Image provenance:** use official/vetted images, manage patch updates, and consider pinning base images by digest.
2. **Dependencies:** commit lockfiles, run `npm ci`, and scan packages; never download arbitrary dependencies at container startup.
3. **Build:** narrow build context with `.dockerignore`; inject build secrets via BuildKit secret mounts; never leak tokens into `ARG`, layers, artifacts, or logs.
4. **Artifacts:** scan for vulnerabilities, generate a Software Bill of Materials (SBOM), record commit, digest, CI results, and provenance; sign images or verify provenance when required by policy.
5. **Runtime:** run as non-root, drop unnecessary Linux capabilities, prefer read-only filesystems, set resource limits, and expose only required ports.
6. **Access privileges:** do not mount `/var/run/docker.sock` for ordinary apps, avoid `--privileged`, and enforce least privilege on registries, secrets, hosts, and pipelines.

Not every hardening flag fits every app out of the box: for example, `read_only: true` breaks applications that write to directories lacking a volume or tmpfs mount. Identify write paths, user permissions, and mount targets up front, then validate in staging.

## 9. Diagnosing Common Errors

| Symptom | Common cause | Verification and resolution |
| --- | --- | --- |
| Build fails at `npm ci` | Missing or out-of-sync `package-lock.json`; platform-incompatible dependency | Sync lockfile; inspect build logs and Node/base image versions |
| Code changes in dev don't reflect in container | Wrong bind mount path, file watcher missing events, stale image | Run `docker compose config`, inspect mounts with `docker compose exec`, check watch/polling |
| API unreachable from host | Missing `-p`, process binds `127.0.0.1` inside container, or wrong port | Check `docker compose ps`, port mappings, and app bind address |
| API cannot reach database | Used `localhost` instead of service name; DB not ready | Use service hostname, inspect network, logs, health, and bounded retries |
| Container works in dev but fails in prod | Dev bind mount masked missing image files; missing env var or write permissions | Test `runtime` target without code bind mounts and with prod-like config |
| Container restarts continuously | Main process exits; config error, missing secret, insufficient resources | Check `docker compose logs`, `docker inspect`, exit code, and `docker stats` |
| Image runs on one machine but fails on another | Different CPU architecture, native libraries, or OS dependencies | Verify target platform; build/test explicitly for `linux/amd64` or `linux/arm64` |
| Data disappears after container recreation | Data written to writable layer instead of volume or external storage | Inspect mounts, backups, and restore procedures before replacing containers |
| Health check reports unhealthy | Wrong endpoint, app not ready, timeout too short | Inspect via `docker inspect` and query endpoint directly inside container |

Basic inspection commands:

~~~bash
docker compose ps
docker compose logs --tail=100 api
docker compose exec api node -v
docker stats
docker inspect --format='{{.State.ExitCode}}' demo-api
docker inspect --format='{{json .State.Health}}' demo-api
~~~

The last two `docker inspect` commands require the actual container name or ID. With Compose, find the name/ID via `docker compose ps` or use `docker compose ps -q api`; do not assume the container is named `demo-api`. Application logs should write to stdout/stderr for centralized collection rather than relying on SSHing into containers to read log files.

## 10. Hands-On Exercise and Completion Criteria

Follow these steps in order:

1. Create the sample project using the files in Sections 2, 3, and 4; generate the lockfile. Run `docker compose up --build`, call `/healthz`, then edit the response message to confirm dev auto-reload works.
2. Run unit tests via `docker build --target test .`. Intentionally break a test once to observe the build pipeline halt at the right stage.
3. Run the smoke test using `compose.test.yaml`; verify that the `smoke` container calls `api` over the internal network and returns the expected exit code.
4. Build the `runtime` target and run it without bind-mounting source code. Verify the process runs as non-root, the endpoint responds, the health check passes, and the app runs cleanly with a read-only filesystem plus an appropriate `/tmp` mount.
5. Tag with a commit identifier, push the image to an accessible test registry, capture the digest, and deploy the **exact same digest** to staging and a simulated production environment. Document how to roll back to a prior digest.

A setup meets the lesson criteria when anyone can check out the code and lockfile to spin up dev; CI tests the image independently of developer workstation state; staging and production run an artifact pinned by digest; configuration, secrets, data, and resource limits are injected externally; and logs, health checks, and a clear rollback path are in place.

### References

- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Optimize build cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Compose documentation](https://docs.docker.com/compose/)
- [Docker Engine security](https://docs.docker.com/engine/security/)
