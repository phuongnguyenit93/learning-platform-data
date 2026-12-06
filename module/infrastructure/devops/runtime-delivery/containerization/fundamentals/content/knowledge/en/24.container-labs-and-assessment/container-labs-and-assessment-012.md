# Lab Upgrading Versions, Testing Graceful Shutdown, and Rolling Back Images

In the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter, learners combine image building, container lifecycle management, signal handling, preserving in-flight requests, and reverting to a prior version. An upgrade is complete only once the new image is verified, the service stops cleanly, in-flight work and data are preserved, and operations can revert to a stable artifact if release criteria fail.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lab simulates upgrading an application from an old image to a new image, testing graceful shutdown while an active request is running, and rolling back to the old image using the preserved tag and verifying the digest.

After completing this lab, learners will be able to:

- Record the image, container, configuration, and service status before making changes.
- Build two image versions from the same Dockerfile with different version metadata.
- Update the image and recreate the container in proper sequence.
- Send `SIGTERM` via `docker stop` and observe the application drain requests.
- Distinguish a graceful exit from forced termination caused by exceeding the stop timeout.
- Inspect logs, healthchecks, exit codes, image IDs, and restart counts.
- Roll back to a known-stable image.
- Verify the actual running image after rollback and record results in a change record.

## 1. Lab Objectives and Scope

The lab uses a small HTTP API running in a container. The API provides three endpoints:

| Endpoint | Function |
|---|---|
| `/version` | Returns the running image/application version |
| `/ready` | Returns readiness status for accepting requests |
| `/work?seconds=12` | Simulates a request taking a specified duration |

The application handles `SIGTERM` by:

1. Switching readiness to `false`.
2. Stopping acceptance of new connections.
3. Allowing in-flight requests to finish within an internal deadline.
4. Closing the server and exiting.

Docker is configured with `stop_grace_period` longer than the test request duration. This lets learners observe the container exit cleanly before the runtime must send `SIGKILL`.

The lab follows this flow:

~~~mermaid
flowchart TD
    BASE["Record baseline image v1"] --> BUILD["Build image v2"]
    BUILD --> DEPLOY["Recreate service with v2"]
    DEPLOY --> VERIFY["Verify version, health, and logs"]
    VERIFY --> REQUEST["Send long in-flight request"]
    REQUEST --> STOP["docker stop sends SIGTERM"]
    STOP --> DRAIN["Application drains request"]
    DRAIN --> EXIT["Container exits cleanly"]
    EXIT --> ROLLBACK["Simulate failed release and roll back to v1"]
    ROLLBACK --> CHECK["Verify version and image ID"]
~~~

The lab scope is a stateless service. For systems with databases or volumes, add backups, migration compatibility checks, and persistent data verification before rolling back.

## 2. Prerequisites

Requirements:

- Running Docker Engine.
- Docker Compose plugin.
- Permissions to build images and create containers.
- A terminal capable of running the Docker CLI.
- `curl` to send HTTP requests from the host; can be replaced with an equivalent HTTP client.

Check the environment:

~~~bash
docker version
docker compose version
docker info
curl --version
~~~

Record Docker Client and Server versions, OS/architecture, cgroup version, and storage driver. You do not need to export entire outputs externally; retain only fields relevant to your change record.

Create a dedicated lab directory and place the following files inside:

~~~text
container-upgrade-lab/
  Dockerfile
  compose.yaml
  server.js
  .env
~~~

Do not use a Compose project serving real data. Ensure port 8080 on the host is not already used by another application.

## 3. Creating the Sample Application with Graceful Shutdown

Create `server.js`:

~~~javascript
const http = require("node:http");
const { URL } = require("node:url");

const version = process.env.APP_VERSION || "dev";
const port = Number(process.env.PORT || 8080);
const shutdownLimitMs = 20000;

let shuttingDown = false;
let activeRequests = 0;

const server = http.createServer((req, res) => {
  activeRequests += 1;
  let completed = false;

  const markCompleted = () => {
    if (!completed) {
      completed = true;
      activeRequests -= 1;
      console.log("request completed; active=" + activeRequests);
    }
  };

  res.once("finish", markCompleted);
  res.once("close", markCompleted);

  const requestUrl = new URL(
    req.url,
    "http://" + (req.headers.host || "localhost")
  );

  if (requestUrl.pathname === "/ready") {
    const status = shuttingDown ? 503 : 200;
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify({
      ready: !shuttingDown,
      version
    }));
    return;
  }

  if (shuttingDown) {
    res.writeHead(503, { "content-type": "application/json" });
    res.end(JSON.stringify({ error: "server is shutting down" }));
    return;
  }

  if (requestUrl.pathname === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ version }));
    return;
  }

  if (requestUrl.pathname === "/work") {
    const requestedSeconds = Number(requestUrl.searchParams.get("seconds") || 10);
    const seconds = Math.min(25, Math.max(1, requestedSeconds));
    console.log("work started; seconds=" + seconds);

    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify({
          result: "completed",
          version,
          seconds
        }));
      }
    }, seconds * 1000);

    req.once("aborted", () => clearTimeout(timer));
    res.once("close", () => clearTimeout(timer));
    return;
  }

  res.writeHead(404, { "content-type": "application/json" });
  res.end(JSON.stringify({ error: "not found" }));
});

server.listen(port, "0.0.0.0", () => {
  console.log("api started; version=" + version + "; port=" + port);
});

function shutdown(signal) {
  if (shuttingDown) {
    return;
  }

  shuttingDown = true;
  console.log(
    "received " + signal +
    "; readiness=false; activeRequests=" + activeRequests
  );

  const forceTimer = setTimeout(() => {
    console.error("shutdown deadline exceeded; forcing connection close");
    server.closeAllConnections();
    process.exit(1);
  }, shutdownLimitMs);

  forceTimer.unref();

  server.close(() => {
    clearTimeout(forceTimer);
    console.log("graceful shutdown complete");
    process.exitCode = 0;
  });
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));
~~~

The application uses a Node.js HTTP server. Upon receiving `SIGTERM`, it flips readiness to `false` and invokes `server.close` to stop accepting new connections while waiting for current requests to finish. If 20 seconds elapse, a timer forces connections closed and exits with an error code.

This is a simulated application for the lab. Real applications must handle transactions, queues, connection pools, background tasks, and telemetry in the proper dependency order.

## 4. Creating the Dockerfile

Create `Dockerfile`:

~~~dockerfile
FROM node:22-alpine

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080

WORKDIR /app
COPY --chown=node:node server.js /app/server.js

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=5s --timeout=2s --start-period=2s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]

CMD ["node", "/app/server.js"]
~~~

Key points:

- `ARG APP_VERSION` accepts the version at build time.
- `ENV APP_VERSION` stores the version for the application to read at runtime.
- `USER node` runs the application as a non-root user.
- `STOPSIGNAL` defines `SIGTERM` as the stop signal.
- `HEALTHCHECK` checks the readiness endpoint.
- `CMD` uses exec form so Node becomes the container's main process.

The image tag will match `APP_VERSION`. When building a new version, the pipeline must pass the matching build argument and create a new tag.

## 5. Creating the Docker Compose File

Create `compose.yaml`:

~~~yaml
services:
  api:
    container_name: container-lab-api
    image: container-lab-api:$APP_VERSION
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: $APP_VERSION
    ports:
      - "8080:8080"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 2s
~~~

Create `.env`:

~~~dotenv
APP_VERSION=1.0.0
~~~

Compose reads `.env` to substitute `APP_VERSION` in the image reference and build args. Updating this file selects another application tag for the next build/recreate.

The stop grace period is 30 seconds, longer than the application's 20-second shutdown deadline. Test requests will run for 12 seconds so they have ample time to complete.

## 6. Checking Configuration Before Building

Run:

~~~bash
docker compose config
docker compose config --images
~~~

Verify:

- Image reference is `container-lab-api:1.0.0`.
- Build context points to the lab directory.
- Port mapping is `8080:8080`.
- Stop signal is `SIGTERM`.
- Stop grace period is 30 seconds.

Do not share `docker compose config` output if a real configuration contains resolved secrets. This lab uses no secrets.

## 7. Building and Running Baseline Version 1.0.0

Build and start:

~~~bash
docker compose up -d --build
~~~

Check status:

~~~bash
docker compose ps
docker compose logs --tail 50 api
~~~

Wait for the healthcheck to become `healthy`. Then test endpoints:

~~~bash
curl -i http://localhost:8080/ready
curl -i http://localhost:8080/version
~~~

Expected results:

- `/ready` returns HTTP 200.
- JSON shows `ready=true`.
- `/version` returns version `1.0.0`.
- Container is `running`.
- Health status is `healthy`.

If not yet `healthy`, check logs, ports, Dockerfile, and the healthcheck command before proceeding.

## 8. Recording the Baseline Before Upgrading

Save the following information into a change record:

~~~bash
docker compose ps --all
docker image inspect \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}' \
  container-lab-api:1.0.0
docker inspect \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} restart={{.RestartCount}} image={{.Image}}' \
  container-lab-api
~~~

Record:

- Application version: `1.0.0`.
- Image tag: `container-lab-api:1.0.0`.
- Image ID.
- OS/architecture.
- Container state and restart count.
- Health status.
- Timestamp recorded.

Image ID identifies the image configuration in the local Docker image store. If distributing via a registry, also save the registry digest so the exact artifact can be pulled in other environments.

Do not delete the `1.0.0` tag after building version `2.0.0`. The old tag serves as the rollback artifact in this lab.

## 9. Building Version 2.0.0

Update `.env`:

~~~dotenv
APP_VERSION=2.0.0
~~~

Build the new image:

~~~bash
docker compose build --pull api
~~~

`--pull` instructs Docker to check/update the base image for the declared tag. In real release environments, pin the base image by digest or record the digest used to ensure reproducibility.

Inspect the image:

~~~bash
docker image inspect \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}' \
  container-lab-api:2.0.0
~~~

Confirm image `2.0.0` exists and version metadata built cleanly. Image `1.0.0` must still remain on the machine.

## 10. Recreating the Service with the New Image

Run:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

This recreates the container from the newly resolved Compose image reference. `--no-deps` suits this lab because the service has no other dependencies; in real systems, use it only when dependencies are ready and require no changes.

Check:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
curl -i http://localhost:8080/ready
docker compose logs --tail 50 api
~~~

Expected results:

- `/version` returns `2.0.0`.
- `/ready` returns HTTP 200.
- Healthcheck reaches `healthy`.
- The new container has a different Image ID from the baseline since build contents changed.

`docker compose restart` does not rebuild a Dockerfile. In the lab, the image was built in the previous step, and `up --force-recreate` launches a new container from tag `2.0.0`.

## 11. Verifying the Actual Image and Container

Inspect the image reference and image ID used by the container:

~~~bash
docker inspect \
  --format 'configured={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' \
  container-lab-api
~~~

Compare the image ID:

~~~bash
docker image inspect --format '{{.Id}}' container-lab-api:2.0.0
~~~

The container's Image ID must match the ID of the newly built `2.0.0` tag. Do not rely solely on tag names because tags can be moved to point to different images.

When images are pushed to a registry, use the digest returned by the registry/buildx and deploy as `repository@sha256:digest`. Tags are convenient for humans, whereas digests lock artifact content.

## 12. Testing Graceful Shutdown with an In-Flight Request

Open two terminals in the lab directory.

### Terminal A: Send a Long Request

Run a request simulating 12 seconds of work:

~~~bash
curl --max-time 25 "http://localhost:8080/work?seconds=12"
~~~

Keep this terminal open and wait until the request starts processing. For clearer visibility, add `curl -v`.

### Terminal B: Request Container Stop

While the request is still in flight, run:

~~~bash
docker compose stop --timeout 30 api
~~~

Docker sends `SIGTERM` to the main process and waits up to 30 seconds. The application flips readiness to `false`, stops accepting new connections, and waits for the active request to finish.

### Observe Results

Terminal A should receive a successful response after 12 seconds. Terminal B returns once the container stops.

Read logs:

~~~bash
docker compose logs --tail 100 api
~~~

Expected logs include messages similar to:

~~~text
work started; seconds=12
received SIGTERM; readiness=false; activeRequests=1
request completed; active=0
graceful shutdown complete
~~~

Check state:

~~~bash
docker inspect \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  container-lab-api
~~~

Expected result: container `exited` with exit code `0` and `OOMKilled=false`. This proves the application completed graceful shutdown within the allotted grace period.

## 13. Observing Readiness During Shutdown

While the container begins shutting down, the readiness endpoint flips to HTTP 503. You can poll it in a loop from another terminal:

~~~bash
while true; do
  date -u
  curl -sS -o /dev/null -w '%{http_code}\n' http://localhost:8080/ready
  sleep 1
done
~~~

Once Docker closes the listener or the container stops, `curl` will receive `connection refused` instead of HTTP 503. That is normal after the process terminates.

`readiness=false` signals that the application should no longer receive new traffic. Standalone Docker Engine does not automatically remove containers from external load balancers merely because a healthcheck turns `unhealthy`; routing layers or orchestrators must integrate readiness checks via their own mechanisms.

## 14. Distinguishing Graceful Exit from Forced Termination

In the lab, the application has a 20-second internal shutdown deadline while Docker's stop timeout is 30 seconds. Hence the 12-second request has enough time to finish.

If the stop timeout is shorter than the request duration, Docker may send `SIGKILL` before the request completes. `SIGKILL` cannot be caught by an application to run cleanup handlers.

You can test this in a separate lab round:

1. Start the service again.
2. Send a 20-second request.
3. Run `docker stop` with a timeout shorter than the processing duration.
4. Observe the client connection dropping and shutdown logs lacking the clean completion message.
5. Inspect exit code and events.

Never run forced-termination tests against services holding real data. The purpose is to understand the consequences of insufficient timeouts.

An exit code of 137 typically indicates `SIGKILL` by shell convention, yet does not by itself prove OOM. Check `State.OOMKilled`, Docker events, kernel logs, and the timestamp of the `stop` operation before drawing conclusions.

## 15. Restarting the Service After the Shutdown Test

`docker compose stop` leaves the container in a stopped state. Start the existing container again:

~~~bash
docker compose start api
~~~

Verify:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
~~~

`start` resumes the existing container and the image already attached to it. To switch image tags or build settings, use `up` to recreate.

## 16. Simulating a Failed 2.0.0 Release

To practice rollback, assume image `2.0.0` failed a staging gate, such as:

- Latency exceeding an agreed threshold.
- Integration test failures.
- An incompatible native dependency.
- Elevated error rates after rollout.

In this lab, you do not need to intentionally break the application. Simply treat the rollback decision as a change-management exercise.

Before rolling back, confirm the old image still exists:

~~~bash
docker image ls container-lab-api
docker image inspect --format '{{.Id}}' container-lab-api:1.0.0
~~~

If image `1.0.0` was deleted, you would have to pull or rebuild it from the exact old source and metadata. Never use `latest` as a substitute for a known rollback artifact.

## 17. Rolling Back to Image 1.0.0

Update `.env`:

~~~dotenv
APP_VERSION=1.0.0
~~~

Instruct Compose to use the existing local image and recreate the container:

~~~bash
docker compose up -d \
  --no-deps \
  --force-recreate \
  --no-build \
  --pull never \
  api
~~~

`--no-build` prevents Compose from building an image during rollback. `--pull never` prevents pulling from a registry. If the old tag is missing locally, the command fails instead of silently fetching another artifact.

Verify:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
curl -i http://localhost:8080/ready
~~~

Expected results:

- `/version` returns `1.0.0`.
- `/ready` returns HTTP 200.
- Container is `running` and `healthy`.
- Container's Image ID matches the Image ID recorded before upgrading.

## 18. Verifying Rollback via Image ID

Get the old image ID:

~~~bash
docker image inspect --format '{{.Id}}' container-lab-api:1.0.0
~~~

Get the image ID attached to the running container:

~~~bash
docker inspect --format '{{.Image}}' container-lab-api
~~~

Both values must match. This is a suitable local verification method for the lab.

With a production registry, store the old image's digest before deploying. Roll back using a digest reference:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

Digests must come from actual registry/build output. Placeholders in examples cannot be used directly.

## 19. Reconciling the Change Record

Record the results table:

| Attribute | Before Upgrade | After Upgrade | After Rollback |
|---|---|---|---|
| App version | `1.0.0` | `2.0.0` | `1.0.0` |
| Image tag | `container-lab-api:1.0.0` | `container-lab-api:2.0.0` | `container-lab-api:1.0.0` |
| Image ID | Record actual value | Record actual value | Must match baseline |
| Container state | `running` | `running`/`stopped` during test | `running` |
| Health | `healthy` | `healthy` before shutdown | `healthy` |
| Graceful shutdown | Not tested | Exit 0, request completed | Can be retested |
| Rollback | Not applied | Not applied | Completed |

Do not enter fake values for image IDs or digests. Retrieve them directly from `inspect` and registry outputs.

## 20. Extension: Releasing and Rolling Back by Registry Digest

The local lab uses tags for simplicity. In real release pipelines, push images to a registry and record digests.

Build and push:

~~~bash
docker buildx build \
  --tag registry.example.com/lab/api:1.0.0 \
  --metadata-file build-v1.json \
  --push \
  .
~~~

Repeat for version `2.0.0` and save `build-v2.json`. Extract digests from metadata output per the pinned Buildx schema, then verify with:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/api:1.0.0
docker buildx imagetools inspect registry.example.com/lab/api:2.0.0
~~~

A release manifest should record:

- Version.
- Full Git commit SHA.
- Image repository.
- Registry digest.
- Base image digest.
- Build timestamp and CI run ID.
- Test results.
- Provenance/SBOM references if available.

Deploy and roll back by digest to prevent tags from shifting after testing.

## 21. Extension: Verifying Multi-Platform Images

If the application is released for AMD64 and ARM64, build an index:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/lab/api:2.0.0 \
  --push \
  .
~~~

Inspect the index:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/api:2.0.0
~~~

Confirm manifests exist for each platform. Run smoke tests on matching native runners if available. QEMU supports testing but does not completely replace testing on target hardware.

When rolling back, use the previous release's index digest so the runtime automatically selects the manifest matching the host architecture.

## 22. Extension: Services with Databases or Volumes

The API in this lab stores no persistent data. For real services with databases or volumes:

- Back up the database using a database-consistent backup tool.
- Test restores before maintenance.
- Use named volumes or storage outside the container's writable layer.
- Never use `docker compose down -v` as a routine rollback operation.
- Verify migrations are compatible with the previous version.
- Use expand-and-contract patterns for rolling deployments across multiple schema versions.
- Acknowledge messages only after job results are durably persisted per queue semantics.

Rolling back an image does not automatically roll back data or schemas. If the new version executed backward-incompatible migrations, you need a forward-fix plan or separate data recovery.

## 23. Lab Acceptance Criteria

The lab passes when all of the following conditions are demonstrated by output:

| Group | Criterion |
|---|---|
| Baseline | Version `1.0.0` running and `healthy` |
| Build | Image `2.0.0` built successfully |
| Upgrade | New container returns version `2.0.0` |
| Identity | Container's Image ID matches image `2.0.0` |
| Graceful shutdown | `SIGTERM` received and logs record shutdown start |
| Request drain | 12-second request completes before stop timeout |
| Exit | Container stops with exit code `0` and `OOMKilled=false` |
| Rollback | Container recreated using image `1.0.0` |
| Verification | Version, health, and Image ID match baseline |
| Evidence | Change record captures versions, Image IDs, timestamps, and outcomes |

If the request is aborted, the exit code is non-zero, or rollback runs the wrong Image ID, the lab has not passed. Identify the cause, restore the baseline, and repeat.

## 24. Operational Checklist

### Before Upgrading

- [ ] Record Engine version and host platform.
- [ ] Record current application image tag and digest/ID.
- [ ] Record base image reference and digest.
- [ ] Verify healthcheck and stop timeout settings.
- [ ] Confirm rollback artifact exists.
- [ ] Verify backup/restore if workload is stateful.
- [ ] Define maintenance window and abort criteria.

### During Upgrade

- [ ] Build new image from a defined source revision.
- [ ] Scan and run tests against the new image.
- [ ] Record Image ID/digest after build.
- [ ] Drain traffic/jobs before stopping old instances.
- [ ] Recreate service using the new image reference.
- [ ] Verify version, health, and logs.

### During Graceful Shutdown Test

- [ ] Active request is in flight before sending stop.
- [ ] Docker sends `SIGTERM`.
- [ ] Readiness switches to `false`.
- [ ] Application stops accepting new requests.
- [ ] In-flight request finishes within deadline.
- [ ] Logs record `graceful shutdown complete`.
- [ ] Container exits before stop timeout.

### After Rollback

- [ ] Compose selects the old image tag again.
- [ ] Container is recreated, not merely restarted on the wrong image.
- [ ] Version endpoint returns the old version.
- [ ] Image ID/digest matches baseline.
- [ ] Healthcheck is `healthy`.
- [ ] Logs show no startup errors.
- [ ] Persistent data and schema remain compatible.
- [ ] Change record captures outcome and rollback reason.

## 25. Common Errors and Troubleshooting

**Editing `.env` yet container still runs the old version.** Changing variables does not automatically update running containers. Run Compose `up` with `--force-recreate` to create a new container.

**Running `docker compose restart` after building a new image.** `restart` restarts the existing container. Recreate the container so it picks up the new image reference.

**New image tag points to the old image.** Check build args, image tags, and Image IDs via `docker image inspect`.

**Graceful shutdown always ends with `SIGKILL`.** Stop timeout may be too short, requests may hang, or signals may not reach PID 1 properly. Check Dockerfile exec form, `init`, app signal handler, and deadlines.

**In-flight request gets dropped.** Confirm the request began before `docker stop`, stop timeout is long enough, and `server.close` waits for active requests.

**Healthcheck turns `unhealthy` during shutdown.** This is expected when readiness becomes `false`. Distinguish this state from startup failures or process crashes.

**Exit code 137 immediately assumed to be OOM.** Cross-check `State.OOMKilled`, events, kernel logs, and `stop` timestamps. `SIGKILL` can come from several sources.

**Rollback picks the wrong image.** Check `.env`, Compose resolved image, Image ID, and digest. Never rely on `latest`/`stable` as rollback artifacts.

**Old image missing locally.** Pull by digest from the registry or rebuild from verified source and release manifest.

**Image rolled back yet data is incompatible.** Check schema migrations, backups, and data recovery plans; rolling back an image does not revert data changes.

## 26. Assessment Questions

1. Why must you record the Image ID or digest before upgrading?
2. How does `docker compose restart` differ from `docker compose up --force-recreate`?
3. What is the role of `STOPSIGNAL` in a Dockerfile?
4. Why does `CMD` exec form help an application receive `SIGTERM` directly?
5. What does readiness turning `false` mean when an application begins shutting down?
6. Why must `stop_grace_period` exceed request-draining and cleanup duration?
7. How can you prove an in-flight request completed before the container stopped?
8. Is exit code 137 sufficient to conclude OOM? What else must be checked?
9. Why does rolling back require recreating the container with the old image rather than just starting a stopped container?
10. Why can tags be unreliable for production rollbacks?
11. When must schema or data also be rolled back rather than only the image?
12. What evidence should accompany a change record after completing the lab?

## 27. Key Takeaways

- Record baseline Image ID/digest, version, container state, and health before upgrading.
- Build the new image with explicit versioning, inspect metadata, and test before deploying.
- Compose `restart` does not swap images; build/pull and then recreate the container.
- `docker stop` sends `SIGTERM`, waits for the grace period, and may send `SIGKILL` upon timeout.
- Applications must stop accepting new work, drain in-flight requests/jobs, and clean up within a finite deadline.
- Check logs, readiness, exit code, and `OOMKilled` to distinguish graceful exit from forced termination.
- Retain the old image as a rollback artifact and verify via Image ID or registry digest.
- Rollback must re-verify version, health, and image identity after recreation.
- For stateful workloads, preserve volumes, backups, and database migration compatibility.
- Keep a change record so others can reproduce the upgrade, testing, and rollback decisions.
