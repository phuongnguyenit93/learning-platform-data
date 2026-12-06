# Running Smoke Tests on Newly Built Images Before Release

In the **Integrating Images into Continuous Integration and Delivery** chapter, this lesson explains how to run smoke tests on newly built images to confirm the artifact can start up and execute basic workflows before release. Smoke tests catch packaging mistakes, wrong entrypoints, missing files, unsuitable runtime configurations, unresponsive ports, or failing application startups early. Tests must run against the exact candidate image slated for release so results reflect the actual artifact rather than just source code or the build environment.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Smoke testing bridges building and releasing: it exercises the image under near-production runtime conditions, establishing a fast quality gate before an image is tagged for release, signed, pushed to a registry, or rolled out broadly.

## Learning Objectives

After this lesson, learners can:

- Explain the purpose and limitations of smoke tests for container images.
- Distinguish smoke tests from unit tests, integration tests, end-to-end tests, and vulnerability scans.
- Identify the exact candidate image and ensure tests run on the artifact being released.
- Launch temporary containers from newly built images.
- Verify processes, exit codes, startup behavior, health endpoints, ports, and basic functionality.
- Provision minimal dependencies via isolated networks or Compose test environments.
- Validate runtime configurations such as user, filesystem, environment variables, and entrypoint.
- Collect logs, status, and diagnostic details when tests fail.
- Safely clean up containers, networks, and test data.
- Integrate smoke testing as a CI/CD quality gate.
- Record the image ID/digest and test results to trace the verified artifact.

## 1. What Does a Smoke Test Verify?

A smoke test is a short suite focused on minimal conditions confirming a build can run and perform a few essential operations. The term comes from quickly checking whether a system powers on without immediate catastrophic failure.

For container images, smoke tests typically answer:

- Does the runtime recognize the image and create a container?
- Do the entrypoint and command execute properly?
- Does the main process start and remain running as expected?
- Does the application open its required port or endpoint?
- Does a simple request return the expected response?
- Are configuration files, libraries, and essential assets present inside the image?
- Does the application run under the defined user and permissions?
- Does the container exit immediately due to runtime errors, missing env vars, or wrong paths?

Smoke tests should be fast, deterministic, and easy to interpret. They do not prove every business feature works, do not replace deep functional tests, and do not prove the image is free of security vulnerabilities.

## 2. Where Smoke Tests Fit in the Pipeline

A typical image pipeline might look like this:

~~~mermaid
flowchart TD
    A["Checkout source"] --> B["Build candidate image"]
    B --> C["Record image ID"]
    C --> D["Smoke test on candidate image"]
    D --> E{"Smoke test pass?"}
    E -->|No| F["Collect logs and mark build failed"]
    E -->|Yes| G["Unit / integration / security gates"]
    G --> H{"All gates pass?"}
    H -->|No| F
    H -->|Yes| I["Apply release tag / sign image"]
    I --> J["Push to registry"]
    J --> K["Deploy by digest"]
~~~

Exact ordering depends on organizational workflow. Some pipelines run unit tests before building the image; others run scans before or after smoke tests. Crucially, the smoke test must test the exact candidate image and its outcome must gate the release step.

A common flow:

1. Build the image with a pipeline-unique candidate tag.
2. Record the image ID and build metadata.
3. Start a container from that image in a test environment.
4. Wait for the application to complete startup within a bounded timeout.
5. Send a request or perform a minimal operation.
6. Verify status codes, responses, and process state.
7. Collect logs upon failure.
8. Stop and remove test resources.
9. Allow release steps to run only when the smoke test passes.

Never apply release tags or update production tags before gates pass. If your workflow must push a candidate image first to test from the registry, use a dedicated staging repository/tag and promote only the verified digest.

## 3. Distinguishing Smoke Tests from Other Test Types

| Test Type | Scope | Example | Core Question |
|---|---|---|---|
| Unit test | Small functions or components | Testing parsers or service methods | Is the unit logic correct? |
| Integration test | Component interactions | API connecting to database or broker | Do components work together properly? |
| Smoke test | Minimal flow on the artifact | Running the image, calling health endpoint | Does the image start and work at a basic level? |
| End-to-end test | Full user or business workflows | Placing an order across multiple services | Does the system fulfill business workflows? |
| Security scan | Known risky components and configs | Scanning CVEs, secrets, misconfigurations | Are there findings requiring remediation? |
| Performance test | Load and throughput | Load tests, stress tests | Does the system meet load targets? |

Smoke tests typically do not require complex datasets or many services. They catch defects invisible to unit tests, such as missing config files in the image, runtime binaries lacking execute permissions, or containers listening on the wrong port.

Conversely, a smoke test can pass while a critical business feature remains broken. It is a fast gate within a broader test strategy, never the sole evidence for release.

## 4. Verifying the Exact Candidate Image

The most critical rule is testing the exact artifact. If a pipeline builds image A, tests image A, and then rebuilds image B to push, the smoke test results no longer prove image B was verified.

One approach is using a unique candidate tag:

~~~bash
IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG=ci-4821
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .
docker image inspect "$IMAGE_REF"
~~~

After building, record the image ID:

~~~bash
IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
printf 'IMAGE_REF=%s\nIMAGE_ID=%s\n' "$IMAGE_REF" "$IMAGE_ID"
~~~

The image ID identifies the image config/content in the local engine. Tags can be reassigned to another image, so do not rely solely on tag names to prove the artifact did not change.

After testing, verify the tag still points to the recorded image ID:

~~~bash
CURRENT_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
test "$CURRENT_ID" = "$IMAGE_ID"
~~~

If they differ, the pipeline tested one image but is about to release another. Halt promotion and investigate the build/tag steps.

### Avoid Candidate Tag Collisions

Never share a single tag like `test` across concurrent pipelines. Two jobs can overwrite each other's tags. Use unique tags tied to build number, commit SHA, or run ID; then record the digest of the published artifact.

Unique tags simplify lookup, while digests provide the immutable content reference required for deployment.

## 5. Launching a Temporary Container

Suppose the image is an HTTP API listening on port 8080. Run the container in detached mode so the pipeline can wait for readiness and send requests:

~~~bash
docker run -d \
  --name smoke-orders-api \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE_REF"
~~~

Meaning:

- `-d` runs the container in background mode.
- `--name` sets a predictable name for logs and cleanup commands.
- `-p` publishes the container port to the host loopback interface.
- `IMAGE_REF` is the newly built candidate image.

Binding to `127.0.0.1` restricts access to the host loopback under appropriate Docker configurations. Do not publish to all interfaces when tests only run locally.

Check status:

~~~bash
docker ps --filter name=smoke-orders-api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' smoke-orders-api
~~~

If the container exits immediately, inspect logs:

~~~bash
docker logs smoke-orders-api
~~~

You can check the exit code after the container stops:

~~~bash
docker inspect --format '{{.State.ExitCode}}' smoke-orders-api
~~~

For batch-job images, the process may finish and exit by design. In such cases, smoke tests should check exit codes and outputs rather than waiting for an HTTP listener.

## 6. Waiting for Startup with a Bounded Timeout

Do not send requests immediately after `docker run` and declare failure if the app needs startup time. Conversely, do not wait indefinitely if the application hangs.

A simple shell polling loop:

~~~bash
ATTEMPTS=30
READY=0

for attempt in $(seq 1 "$ATTEMPTS"); do
  if curl --fail --silent --show-error \
      --connect-timeout 2 --max-time 5 \
      http://127.0.0.1:18080/health/ready; then
    READY=1
    break
  fi

  if [ "$(docker inspect --format '{{.State.Running}}' smoke-orders-api)" != "true" ]; then
    echo "Container stopped before becoming ready"
    docker logs smoke-orders-api
    exit 1
  fi

  sleep 2
done

if [ "$READY" -ne 1 ]; then
  echo "Application failed to become ready in time"
  docker logs smoke-orders-api
  exit 1
fi
~~~

The example waits up to roughly one minute, excluding individual request durations. Tune attempt counts and timeouts according to measured startup times.

Key notes:

- Set per-request timeouts so a single `curl` call cannot hang indefinitely.
- Check that the process is still running while polling.
- Capture final logs if the timeout expires.
- Distinguish startup timeouts from endpoints returning error status codes.
- Never inflate wait timeouts excessively just to mask slow or broken startups.

## 7. Checking Endpoints and Responses

An HTTP smoke test should verify at least:

- Connecting to the expected host and port.
- Returning the expected HTTP status code.
- Valid minimal response structure.
- Key fields reflecting expected version or status.
- No unexpected authentication prompts or failures.

Example:

~~~bash
HTTP_CODE=$(curl --silent --output response.json \
  --write-out '%{http_code}' \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:18080/health/ready)

test "$HTTP_CODE" = "200"
~~~

If the API returns JSON, validate a key field using tools available on the runner:

~~~bash
jq -e '.status == "UP"' response.json
~~~

Do not merely check whether `curl` exited `0`. If the server responds with HTTP 500 over an established connection, the test must fail.

### Health Endpoints and Minimal Business Endpoints

Health endpoints confirm readiness. A smoke test can add a safe operational check such as:

- Reading the service's version or metadata endpoint.
- Sending a pure computation request that does not mutate state.
- Creating and deleting a test record in a CI-dedicated database.
- Verifying a critical route returns a valid minimal response schema.

Never hit endpoints with side effects on production data. If data creation is needed, use an isolated database or namespace provisioned specifically for the job.

## 8. Checking Entrypoint, Command, and Process Behavior

An image can build cleanly yet fail to run due to a wrong entrypoint, missing file, or incorrect execute permissions.

Inspect image configuration:

~~~bash
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' \
  "$IMAGE_REF"
~~~

Smoke tests should verify:

- Does the entrypoint exist in the filesystem?
- Does the binary/script have execute permissions?
- Is the working directory right?
- Does the default command start the service?
- Does the main process run in the foreground?
- Are stop signals forwarded to the application?
- Does the container exit prematurely because a wrapper script terminates?

Images using shell wrappers must handle signals properly. Use `exec` in shell scripts to replace the shell with the main process where appropriate:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
~~~

If a script starts the app in the background and exits, PID 1 exits and the container stops even if child processes spawned. Smoke tests catch such packaging errors when the container fails to stay running as expected.

## 9. Checking Ports and Networking

A container can start running while the application binds to `127.0.0.1` inside the container instead of `0.0.0.0`, rendering host port publishing unreachable.

For services accepting connections from outside their network namespace, the app usually must bind to `0.0.0.0` or its designed interface.

Check mappings:

~~~bash
docker port smoke-orders-api
~~~

Check sockets inside the container if tools exist:

~~~bash
docker exec smoke-orders-api sh -c 'ss -lnt'
~~~

Minimal images may lack a shell or `ss`. Do not install extra packages into the candidate image solely for smoke testing if doing so alters the artifact. Test from the host through the published port instead.

For service-to-service tests, create an isolated network:

~~~bash
docker network create smoke-net
docker run -d --name smoke-api --network smoke-net "$IMAGE_REF"
~~~

A test client container can attach to that network to reach the service via container name or alias. Using an isolated network avoids interference from developer environments or other host services.

## 10. Dependencies and the Test Environment

Real APIs often depend on databases, caches, or message brokers. Smoke tests should spin up only the minimal dependencies needed for the minimal flow under test.

Docker Compose can be used with a unique project name:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: smoke
      POSTGRES_PASSWORD: smoke-only
      POSTGRES_DB: smoke
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U smoke -d smoke"]
      interval: 3s
      timeout: 2s
      retries: 20

  api:
    image: example/orders-api:smoke
    environment:
      DATABASE_URL: jdbc:postgresql://db:5432/smoke
      DATABASE_USER: smoke
      DATABASE_PASSWORD: smoke-only
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:8080"
~~~

This example illustrates a test environment; adjust variable names for your application. Never reuse sample passwords outside isolated test networks/jobs. For sensitive data, use secret injection rather than committing credentials.

Run Compose:

~~~bash
docker compose -p smoke-4821 up -d
docker compose -p smoke-4821 ps
docker compose -p smoke-4821 logs --no-color
~~~

After testing, tear down the dedicated project:

~~~bash
docker compose -p smoke-4821 down --volumes --remove-orphans
~~~

Only pass `--volumes` when the project exclusively owns those test volumes and holds no data needing retention. Never run cleanup against shared project names or environments with real data.

### Right-Sizing Dependencies

Smoke tests do not need to replicate an entire production cluster. Identify the minimal dependencies required to test the baseline flow:

- Database with a small schema and minimal seed data.
- Broker with job-scoped topics or queues.
- Cache with isolated namespaces/key prefixes.
- External APIs replaced with mocks or sandboxes where appropriate.
- Avoid unnecessary external service dependencies just to verify container startup.

If tests rely on flaky external systems, failures become noisy and no longer reflect image quality alone.

## 11. Checking Runtime Configuration and Permissions

Smoke tests should run containers with production-like settings, especially user and filesystem permissions.

Example checking the default user:

~~~bash
docker image inspect --format '{{.Config.User}}' "$IMAGE_REF"
~~~

If policy mandates non-root execution, verify the actual UID via an endpoint or appropriate test command. Never override the user to root just to make tests pass if production runs non-root.

Useful checks:

- Can the app read mounted configuration files?
- Do writable data directories have proper permissions?
- Can the root filesystem run read-only if required by policy?
- Does the app accidentally write to non-writable paths?
- Does the container require capabilities beyond the minimum set?
- Are required environment variables passed correctly?
- Are timezones, CA certificates, and locales present if needed?

You can test production-like constraints:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  "$IMAGE_REF" \
  --smoke-check
~~~

This command is a template; not every app provides `--smoke-check` or supports all constraints without writable paths. Apply real runtime policies and document justifications for any granted writable paths or capabilities. Smoke tests can exercise multiple profiles, clearly separating basic functionality from production-hardening profiles.

## 12. Checking Environment Variables and Secrets

Images should not embed build-time or runtime secrets. Smoke tests can verify that applications fail properly when required variables are missing and accept configuration through approved mechanisms.

Example passing non-sensitive variables:

~~~bash
docker run -d \
  --name smoke-api \
  -e APP_PROFILE=smoke \
  -e LOG_LEVEL=INFO \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE_REF"
~~~

Never put passwords, tokens, or private keys directly in commands printed to CI logs. Use platform secret stores, restricted-permission secret files, or appropriate injection mechanisms.

A thorough smoke test can verify:

- Missing mandatory variables cause fail-fast behavior with clear errors.
- Valid configurations allow startup.
- Secrets are not printed to stdout/stderr.
- Secrets are not baked into image layers.
- The app does not fall back to dangerous defaults when credentials are absent.

Never write real secret values into test report artifacts.

## 13. Smoke Tests for Short-Lived Task Images

Not every image runs an HTTP server. For workers, migration tools, or batch jobs, smoke tests verify process behavior:

- Container starts and terminates cleanly.
- Exit code is `0` on valid input.
- Expected outputs or result artifacts appear.
- Invalid inputs yield a non-zero exit code.
- Processes do not hang indefinitely.
- Tasks do not modify data outside the test scope.

Example:

~~~bash
docker run --rm \
  --name smoke-migration \
  "$IMAGE_REF" \
  --validate-only
~~~

Check exit code:

~~~bash
docker run --rm "$IMAGE_REF" --validate-only
STATUS=$?
test "$STATUS" -eq 0
~~~

For longer tasks, enforce runner or wrapper timeouts. On timeout, gather logs before stopping the container whenever possible.

Do not assume every container must stay in a `running` state after a smoke test. For batch images, completing and exiting cleanly is the expected outcome.

## 14. Smoke Test Script with Cleanup

A script with a `trap` cleans up containers whether tests pass, fail, or get interrupted. Bash example:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

IMAGE_REF="$1"
if [ -z "$IMAGE_REF" ]; then
  echo "Usage: smoke-test.sh IMAGE_REF" >&2
  exit 2
fi

CONTAINER_NAME="smoke-api-$$"
HOST_PORT=18080
BASE_URL="http://127.0.0.1:$HOST_PORT"

cleanup() {
  docker logs "$CONTAINER_NAME" 2>/dev/null || true
  docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
}

trap cleanup EXIT

docker run -d \
  --name "$CONTAINER_NAME" \
  -p "127.0.0.1:$HOST_PORT:8080" \
  "$IMAGE_REF"

ready=0
for attempt in $(seq 1 30); do
  if curl --connect-timeout 2 --max-time 5 \
      --fail --silent "$BASE_URL/health/ready" >/dev/null; then
    ready=1
    break
  fi

  running=$(docker inspect --format '{{.State.Running}}' "$CONTAINER_NAME")
  if [ "$running" != "true" ]; then
    echo "Container exited before becoming ready" >&2
    exit 1
  fi

  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness timeout" >&2
  exit 1
fi

curl --fail --silent --show-error "$BASE_URL/api/version"
echo "Smoke test passed for $IMAGE_REF"
~~~

This script assumes a Bash runner with Docker CLI, `curl`, and daemon access, and assumes the application listens on port 8080 with those two endpoints. Replace with your application's actual contract.

Cleanup notes:

- Including PID in container names reduces collisions across concurrent jobs on the same daemon.
- `trap` triggers cleanup on normal exit or shell error.
- Logs are collected prior to container removal.
- `docker rm -f` targets only the job's named container.
- For deep debugging, you can add a controlled preserve-on-failure mode.

If a runner is hard-killed or the host loses power, `trap` may not execute. Therefore, label test resources with job identifiers and schedule periodic orphan cleanup.

## 15. How Much Should a Smoke Test Cover?

Keep smoke suites small yet meaningful. For an API, this might include:

1. Container creation succeeds.
2. Process stays alive after startup.
3. Readiness endpoint succeeds.
4. Version endpoint returns expected version/build metadata.
5. One critical read-only request returns the minimal expected schema.
6. Container stops cleanly on termination signal if shutdown testing is needed.

Do not cram an entire regression suite into a smoke test. If a suite takes tens of minutes and requires numerous dependencies, it belongs in integration or end-to-end testing.

A helpful rule of thumb: when a smoke test fails, readers should quickly pinpoint whether the image broke on startup, configuration, port binding, or minimal request handling.

## 16. Running Smoke Tests in CI/CD

Pipelines must assign a unique tag per run and pass that image reference to the test script.

Shell example:

~~~bash
set -euo pipefail

IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG="ci-$CI_PIPELINE_ID"
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .

IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
printf 'Built image ID: %s\n' "$IMAGE_ID"

./ci/smoke-test.sh "$IMAGE_REF"

CURRENT_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
test "$CURRENT_ID" = "$IMAGE_ID"

echo "Smoke test passed for image ID $IMAGE_ID"
~~~

`CI_PIPELINE_ID` depends on the CI platform. On PowerShell or other shells, adjust syntax accordingly. Ensure Docker daemons, networks, and test ports do not conflict across concurrent jobs.

After smoke tests succeed, the pipeline can:

- Run scanners and policy gates.
- Sign images or generate attestations.
- Push candidates to the registry.
- Promote the same digest to release repositories/tags.
- Store image ID, digest, commit SHA, and test reports.
- Deploy only approved artifacts.

Do not rebuild the image at the release step if your goal is shipping the exact tested artifact. If a rebuild is unavoidable, treat it as a new artifact and re-run required gates.

## 17. Local Image Tests vs. Post-Push Registry Tests

Local smoke tests verify freshly built images inside the local engine, catching mistakes quickly before pushing. However, post-push distribution can introduce differences:

- Corrupted registry manifests or layers.
- Misconfigured runtime pull credentials or policies.
- Mirroring or promoting the wrong digest.
- Multi-platform manifests missing a target architecture.
- Production runtimes using different daemons, networks, or security policies.

Pipelines can therefore use two layers:

**Local smoke test:** runs the newly built image by local image ID or candidate tag.

**Registry smoke test:** pushes a candidate image to a staging registry, pulls it back by digest, and runs smoke tests on the distributed artifact.

Registry smoke tests additionally verify the pull path and artifact integrity via the registry. For multi-architecture images, test each architecture or at least inspect the manifest and test critical platforms.

## 18. Testing Multi-Platform Images

Images may be built for `linux/amd64` and `linux/arm64`. Passing a smoke test on an `amd64` machine does not prove the `arm64` variant runs.

With Buildx, build multiple platforms and push a manifest list:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:ci-4821 \
  --push .
~~~

Then inspect the manifest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:ci-4821
~~~

To smoke test each platform, use corresponding native runners or configured, accepted emulation environments. Emulation has performance differences and does not fully substitute for testing on target hardware.

Record which platforms were tested. Never mark an entire multi-platform artifact as smoke-tested if only one architecture ran without additional verification.

## 19. Smoke Testing in Near-Production Conditions

Smoke tests should closely resemble the deployment environment enough to catch configuration bugs while staying isolated from live systems.

Attributes to consider:

- Same default user and security options.
- Same port/container command.
- Same filesystem layout and writable paths.
- Same environment/config injection method.
- Same baseline resource limits if they affect startup.
- Comparable network policies and DNS where necessary.
- Sandbox/test instances for dependencies.
- Zero access to production secrets or live data.

You do not need to duplicate all of production. The more external dependencies involved, the flakier and slower tests become. Include only conditions directly relevant to smoke-test goals.

## 20. Diagnosing Smoke Test Failures

When tests fail, preserve enough evidence to pinpoint the root cause:

~~~bash
docker ps -a --filter name=smoke-api
docker inspect smoke-api
docker logs --timestamps smoke-api
docker image inspect "$IMAGE_REF"
~~~

Common failure categories:

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Container fails to create | Wrong image reference, platform, or runtime error | Check build output and inspect |
| Container exits immediately | Broken entrypoint, missing file, bad config | Read exit code and logs |
| Container runs but endpoint unreachable | Wrong port, bind address, or app not ready | Check port mapping and listeners |
| Health endpoint returns 500 | Dependency/config/startup failure | Read app logs and dependency state |
| Request timeout | Deadlock, slow dependency, wrong route | Check logs, timeouts, and network |
| Permission denied | User lacks read/write permissions | Check owner, mode, and mounts |
| Passes locally, fails in CI | Port conflict, missing secret, different network or Docker context | Compare runner environments |
| `amd64` passes, `arm64` fails | Incompatible image platform or binary | Inspect manifest and native dependencies |
| Test passes, deploy fails | Config/runtime/registry mismatch | Reconcile digests and deployment settings |

Never weaken tests to silence failures just to turn the pipeline green. If a smoke test no longer matches the real contract, update the test and document why.

## 21. Flaky Smoke Tests and Reducing Noise

A smoke test that intermittently passes and fails on an unchanged image usually stems from environment or test design issues:

- Variable startup times due to CPU contention.
- Host ports claimed by competing jobs.
- Test dependencies still initializing.
- Transient DNS or registry errors.
- Health endpoints depending on external systems.
- Tests using fixed `sleep` durations instead of polling state.
- Incomplete cleanup leaving stale resources behind.
- Test data shared across parallel jobs.

How to reduce flakiness:

- Use dynamic ports or job-scoped port ranges.
- Use unique container/network/project names.
- Poll readiness with timeouts instead of fixed sleeps.
- Isolate dependencies with their own healthchecks.
- Keep tests idempotent with isolated data.
- Set overall job timeouts.
- Collect logs on failure.
- Bound retries; retries must never mask systemic bugs.
- Track flakiness rates and causes over time.

If retries are used, log the initial failure and retry reason. Pipelines passing only after multiple attempts can mask genuine instability.

## 22. Security During Smoke Testing

Smoke tests execute candidate images, so assume an image could contain bugs or unexpected behavior. Test environments must restrict privileges and data access.

Principles:

- Never mount the Docker socket into the container under test.
- Never grant `--privileged` unless genuinely required by the application.
- Never use production credentials or live data.
- Use isolated networks and expose only needed ports.
- Enforce CPU, memory, and runtime limits.
- Run with unprivileged users per policy.
- Revoke secrets and tear down resources after tests.
- Never print tokens or sensitive environments into reports.
- Run untrusted-origin images on isolated runners with no access to sensitive infrastructure.

Smoke tests are not complete security sandboxes. Suspected malicious images require dedicated, tightly locked analysis environments.

## 23. Recording Results and Tracing Artifacts

Useful smoke test results clearly identify which image was tested and which tests ran.

Recommended metadata:

| Field | Purpose |
|---|---|
| Repository and candidate tag | Human-readable image locator |
| Image ID | Confirms local image executed |
| Registry digest | Identifies distributed artifact |
| Commit SHA | Links image to source |
| Build/run ID | Pipeline traceability |
| Platform | Identifies tested architecture |
| Test suite/version | Identifies exact smoke suite |
| Timestamp and runner | Investigates environment differences |
| Result and duration | Evaluates pass/fail and stability |
| Log/artifact report | Investigation evidence |

Example report:

~~~text
IMAGE=registry.example.com/team/orders-api:ci-4821
IMAGE_ID=sha256:...
SOURCE_COMMIT=...
PLATFORM=linux/amd64
SMOKE_TEST=PASS
TESTED_ENDPOINTS=/health/ready,/api/version
DURATION_SECONDS=18
RUN_ID=4821
~~~

Never record secrets, tokens, or personal data in reports. After pushing, append the registry digest to tie smoke test results to the promoted artifact.

## 24. Pre-Release Image Checklist

- [ ] Build candidate image with a pipeline-unique tag.
- [ ] Record image ID and source commit.
- [ ] Ensure tests run against the exact candidate image.
- [ ] Launch container with production-like command and user.
- [ ] Configure overall and startup timeouts.
- [ ] Confirm main process does not exit unexpectedly.
- [ ] Verify readiness/health endpoint.
- [ ] Execute at least one meaningful minimal request or operation.
- [ ] Verify status codes and required responses.
- [ ] Verify ports, networking, and minimal dependencies.
- [ ] Check critical file/config/runtime permissions.
- [ ] Grant no production secrets or excessive privileges.
- [ ] Collect logs upon failure.
- [ ] Safely clean up test containers, networks, and volumes.
- [ ] Verify tag still points to the tested image ID.
- [ ] If testing registry artifacts, pull back by digest and verify.
- [ ] Record results alongside image ID/digest, commit, and platform.
- [ ] Block release if smoke tests fail.
- [ ] Promote only the exact artifact that passed quality gates.

## Common Misconceptions

### "A successful build means the image runs."

Building only confirms image creation steps finished. Entrypoints, runtime files, permissions, and configuration can still fail at container startup.

### "Testing source code is enough; no need to test the image."

Unit tests miss packaging defects. Smoke tests run the actual artifact to verify what the runtime receives.

### "A container in `running` state means the API is ready."

A process can be alive while still warming up or before binding endpoints. Wait for readiness and verify responses.

### "`curl` exiting 0 is enough."

`curl` can connect cleanly while the server returns HTTP 500. Fail on HTTP error status codes and validate response bodies as needed.

### "Testing a tag and then rebuilding for release produces the same artifact."

Rebuilding can produce a different image due to changed dependencies, timestamps, or build inputs. Release the exact tested image ID/digest or re-run gates for the new artifact.

### "Smoke tests must cover all business logic."

Keep smoke tests brief and focused on minimal flows. Regression and end-to-end suites cover deeper business scenarios.

### "Docker `HEALTHCHECK` automatically replaces smoke tests."

`HEALTHCHECK` evaluates runtime health once running. Smoke tests are pipeline verification workflows incorporating assertions and cleanup.

### "Passing smoke tests proves the image is secure."

Smoke tests verify basic functionality. Dedicated gates are needed for vulnerabilities, secrets, signatures, provenance, and policies.

### "A fixed `sleep` is enough to wait for the app."

Startup durations fluctuate. Polling readiness with a timeout avoids testing prematurely or waiting unnecessarily long.

### "Cleanup doesn't matter for temporary containers."

Leftover containers, networks, and volumes consume resources, cause name/port collisions, and break subsequent jobs. Cleanup must be part of the test lifecycle.

## Self-Check

1. How do image smoke tests differ from unit tests and integration tests?
2. Why must smoke tests run on the exact candidate image being released?
3. How do image IDs and tags differ in role?
4. Beyond establishing a connection, what must an HTTP smoke test verify?
5. Why poll for readiness instead of sleeping for a fixed duration?
6. How do you detect containers exiting early due to broken entrypoints or commands?
7. When an image runs a batch job, what outcomes should a smoke test evaluate?
8. When should dependencies be spun up with Docker Compose?
9. Why must production secrets or live data never be used in smoke tests?
10. How do you prevent port and resource conflicts across concurrent CI jobs?
11. What differences do local smoke tests vs. registry smoke tests catch?
12. Why does testing `linux/amd64` not prove a `linux/arm64` image works?
13. Which metadata should be recorded to bind test results to the released image?
14. If a smoke test fails, what evidence should be captured before cleanup?
15. Design a build, smoke test, promote, and deploy pipeline ensuring the released image is the exact artifact tested.

When smoke tests execute on the exact candidate image, check a minimal flow with clear timeouts and cleanup, the pipeline catches packaging bugs early and promotes only artifacts that clear basic verification gates.
