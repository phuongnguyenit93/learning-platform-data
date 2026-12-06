# Post-deployment health checks before marking completion

A deployment command returning success only indicates that the deployment tool finished its operation as it understood it. It does not prove the application is serving users. Pods may have been created without becoming ready for traffic, services may point to the wrong version, endpoints may return errors, or the application may start up yet fail to connect to the database and message broker.

A post-deployment health check confirms that the newly released version has started, is ready to serve, and satisfies critical behaviors from the consumer's perspective. In GitLab CI/CD, this step should be a condition of the release workflow: only when the checks pass should the pipeline mark the deployment job successful and allow subsequent release steps to proceed.

This lesson explains how to distinguish health probes from smoke tests, verify rollouts and actual running versions, set bounded retries and timeouts, observe post-deployment metrics, and handle health check failures.

## 1. Why verify after deploying?

A deployment workflow typically transitions through multiple states:

1. The pipeline builds and packages the artifact.
2. The deployment tool sends configurations or images to the target environment.
3. The platform creates or replaces instances, pods, or processes.
4. The application starts and loads configuration.
5. Instances become ready to receive traffic.
6. Real requests flow through ingress, load balancer, service, and application.
7. Critical business behaviors and dependencies function normally.

A successful `kubectl apply`, `helm upgrade`, or deploy API call usually only confirms that configuration was accepted. It does not prove later steps completed. Even a successful `kubectl rollout status` mainly confirms the rollout reached a state Kubernetes considers complete; it does not replace end-to-end checks through the URL users actually access.

Post-deployment health checks help detect early:

- Containers failing to start, crash-looping, or failing readiness.
- Services/Ingresses pointing to the wrong port, hostname, route, or certificate.
- Applications running an older version due to caching, mutable tags, or incomplete rollouts.
- Missing configuration or secrets in the target environment.
- Unresponsive databases, caches, queues, or supporting services.
- Critical business requests returning wrong results even when the basic health endpoint is green.
- Performance or error rates degrading once traffic increases.

## 2. Distinguishing startup, liveness, and readiness

In Kubernetes, three probe types serve distinct purposes:

| Probe | Question to answer | On failure |
| --- | --- | --- |
| Startup probe | Has the application finished starting up? | Kubernetes keeps waiting as configured; once the failure threshold is exceeded, the container is restarted |
| Liveness probe | Is the process alive and able to keep operating? | Kubernetes restarts the container after exceeding the failure threshold |
| Readiness probe | Can this instance receive traffic right now? | The instance is removed from traffic-receiving endpoints until readiness succeeds |

Startup probes are helpful for slow-starting applications. Once a startup probe is declared, Kubernetes does not run liveness and readiness probes for the container until the startup probe succeeds. This prevents a liveness probe from restarting the application while it is still performing legitimate data loading or warm-up.

Liveness should check internal process health, such as whether an event loop responds or the application is not deadlocked. Avoid making liveness depend directly on every external service. If a database temporarily drops connections and liveness fails too, Kubernetes can restart all instances at once, worsening the outage.

Readiness should reflect ability to serve requests. It can include essential dependencies such as databases or message brokers, but clarify which dependencies are truly mandatory for serving requests. If minor optional dependencies make every replica become not-ready, the system can take away all serving capacity during an auxiliary outage.

Example probe configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/order-api:release
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

The endpoints in the example are contracts provided by the application, not paths automatically created by Kubernetes. Choose paths, ports, timeouts, and thresholds according to your framework and the application's actual startup duration.

## 3. Health endpoints must have a clear contract

A useful health endpoint should have stable behavior and schema. Example:

~~~http
GET /health/ready
~~~

Response when ready:

~~~json
{
  "status": "UP"
}
~~~

When the application is not ready, the endpoint can return a non-2xx HTTP status or JSON with a status other than `UP`, according to the agreed contract. The CI job must inspect both the HTTP response and the response payload.

Health endpoints should not return passwords, tokens, connection strings, environment variables, or sensitive infrastructure information. If deep diagnostics are needed, write details to access-controlled logs/metrics. Public endpoints should return only the minimal required information.

Separate endpoints by purpose:

- `/health/live`: process is still running.
- `/health/ready`: instance can serve requests.
- `/health/startup`: startup process has completed.
- `/version` or `/build-info`: running version, commit SHA, or build identifier.

Do not use a single endpoint to check liveness, readiness, all dependencies, and every business flow at once. Different objectives require different timeouts, failure thresholds, and reactions.

## 4. Verifying rollouts and checking from the user's perspective

In Kubernetes, you can wait for the Deployment rollout:

~~~bash
kubectl rollout status deployment/order-api \
  --namespace production \
  --timeout=180s
~~~

This command waits for the Deployment's rollout status. If it times out or the rollout fails, the job exits with a non-zero code. Verify the right cluster context, namespace, and deployment name before running.

After rollout, check the endpoint via the access path consumers actually use:

~~~bash
curl --fail --show-error --location \
  --connect-timeout 3 \
  --max-time 10 \
  https://app.example.com/health/ready
~~~

Calling a ClusterIP or Pod IP directly tests only part of the path. If users access the app via DNS, TLS, ingress, API gateway, or load balancer, run checks from a Runner with matching network routing and call that external hostname.

When individual replicas need verification, you can inspect pod status and individual readiness. However, end-to-end checks through the service/ingress remain essential because that is the path real requests traverse.

## 5. Verifying the exact deployed version

A health endpoint returning `UP` might still be responding from an old version. Therefore, health checks should verify the build identifier or commit SHA.

Example endpoint:

~~~http
GET /version
~~~

~~~json
{
  "version": "8f3c2a1b...",
  "buildTime": "2026-12-01T10:30:00Z"
}
~~~

The pipeline can compare the `version` field against `CI_COMMIT_SHA`:

~~~bash
curl --fail --silent --show-error --location \
  https://app.example.com/version \
  --output version.json

jq -e --arg expected "$CI_COMMIT_SHA" \
  '.version == $expected' version.json
~~~

Do not use mutable tags such as `latest` as the sole proof of version. For container images, record and deploy by digest. For JAR/ZIP artifacts, embed the commit SHA in build metadata and expose it via the version endpoint.

In multi-replica systems or rolling deployments, requests may briefly still hit an older version. Define completion criteria clearly: all new replicas are Ready, the service has shifted traffic according to the deployment strategy, and the version endpoint returns the expected build identifier.

## 6. Bounded retries and clear deadlines

Right after deployment, the application may need a few seconds to register with a service, update DNS, warm caches, or finish startup. An immediate check might fail even while the deployment is progressing normally.

Instead of infinite retries, set:

- Maximum number of attempts.
- Connection timeout per request.
- Total timeout per request.
- Interval or backoff between attempts.
- Overall deadline for the entire health check step.
- Clear logging of attempt number, endpoint, and error type without printing secrets.

Example script waiting for readiness and verifying version:

~~~bash
#!/usr/bin/env sh
set -eu

BASE_URL="$1"
EXPECTED_VERSION="$2"
ATTEMPT=1
MAX_ATTEMPTS=12

while [ "$ATTEMPT" -le "$MAX_ATTEMPTS" ]; do
  if curl --fail --silent --show-error --location \
      --connect-timeout 3 --max-time 5 \
      "$BASE_URL/health/ready" --output ready.json \
    && jq -e '.status == "UP"' ready.json >/dev/null \
    && curl --fail --silent --show-error --location \
      --connect-timeout 3 --max-time 5 \
      "$BASE_URL/version" --output version.json \
    && jq -e --arg expected "$EXPECTED_VERSION" \
      '.version == $expected' version.json >/dev/null; then
    echo "Readiness and deployed version verified."
    exit 0
  fi

  echo "Health check attempt $ATTEMPT/$MAX_ATTEMPTS failed." >&2
  if [ "$ATTEMPT" -lt "$MAX_ATTEMPTS" ]; then
    sleep 5
  fi
  ATTEMPT=$((ATTEMPT + 1))
done

echo "Post-deployment health check did not pass before the deadline." >&2
exit 1
~~~

In the example, each request has a time limit and the job tries up to 12 times. Because each attempt calls two endpoints sequentially, total maximum time can approach three minutes, excluding job initialization time. Tune attempt counts, sleep intervals, and timeouts to match the system's startup time and SLA; do not extend indefinitely just to mask failures.

Retries suit transient errors such as connection refused during service startup or brief gateway errors. HTTP 401/403 usually requires checking credentials; HTTP 404 may mean a wrong route or an unready app; version mismatches or invalid JSON responses should be logged clearly. Do not turn a logic bug or version mismatch into a pass by retrying endlessly.

## 7. Smoke tests after basic health checks

Health endpoints test only part of the application's state. Smoke tests should exercise a few minimal behaviors through the API or interface consumers use.

Example for an order management service:

1. Call an endpoint that reads public configuration or a test catalog.
2. Create a test order using identifiable test data.
3. Read back the order and verify its initial status.
4. If asynchronous processing exists, wait for completion with a bounded timeout.
5. Delete the test data or mark it for independent cleanup reclamation.

Smoke tests should be small, fast, use dedicated data, and avoid unintended side effects. Do not use real customer accounts or real payment operations in release checks. If a test creates external resources, apply ownership/TTL tags to handle canceled jobs.

Distinguish the checks:

| Check | Scope |
| --- | --- |
| Readiness | Can the instance receive traffic? |
| Version check | Is the newly deployed build/commit running? |
| Smoke test | Do core behaviors function? |
| Synthetic monitoring | Simulated user behavior executed periodically from an observation point |
| Metrics/observability gate | Are error rates, latency, saturation, and dependencies within acceptable thresholds? |

## 8. Observing metrics in a post-deployment window

Some bugs appear only under real traffic. For example, requests slow down as connection pools exhaust, error rates spike when a dependency receives load, or memory climbs steadily after new instances begin serving traffic.

With Prometheus or an equivalent observability platform, you can evaluate:

- HTTP 5xx rates or business error rates.
- p95/p99 latency against thresholds and pre-deploy baselines.
- CPU, memory, thread/worker pools, and connection pools.
- Queue lag and retry/dead-letter message counts.
- Success rates of essential dependencies.
- Restart counts, unready pods, or missing replicas.

Set an observation window after traffic shifts to the new version. For instance, wait a few minutes and inspect metrics over a span large enough to capture a representative request volume. Durations and thresholds must reflect traffic, SLOs, and application characteristics; there is no single universal number for every system.

Avoid checking only averages because p95/p99 can degrade while averages still look fine. Avoid drawing conclusions from overly small sample sizes; if traffic is low, use controlled synthetic requests to generate signal.

## 9. Making health checks a condition of the GitLab deployment job

GitLab creates a deployment record bound to the job declaring `environment`. If the deploy job completes successfully before health checks run in another job, the deploy job's deployment record may already show success even if the later verification step fails.

If the requirement is to record a deployment as complete only after application health is confirmed, run the health check commands inside the same deployment job before the script finishes successfully. When the health check exits with an error, the deployment job fails and dependent release steps do not proceed.

Example:

~~~yaml
stages:
  - deploy

deploy-staging:
  stage: deploy
  image: registry.example.com/ci/deploy-tools:1.0
  environment:
    name: staging
    url: https://staging.example.com
  resource_group: staging
  timeout: 25m
  interruptible: false
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
    - kubectl rollout status deployment/order-api --namespace staging --timeout=180s
    - ./ci/wait-for-health.sh "$CI_ENVIRONMENT_URL" "$CI_COMMIT_SHA"
    - ./ci/smoke-test.sh "$CI_ENVIRONMENT_URL"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

The image in the example is an internal tooling image containing shell, `kubectl`, `curl`, `jq`, and required clients. Pin the image by a controlled version/digest. `deploy.sh` must deploy the artifact/image for the exact commit; `wait-for-health.sh` performs readiness and version checks; `smoke-test.sh` runs minimal behaviors.

`resource_group: staging` serializes deployment jobs targeting the same environment so two pipelines do not modify it concurrently. `interruptible: false` prevents auto-canceling redundant pipelines under interruptible policies once the deploy job has started; it does not prevent manual cancellation, force cancellation, or Runner failures.

`rules` in the example deploys only when the commit is on the default branch. For production, you typically also need a protected environment, appropriate deployment permissions, and release conditions per organizational policy. Do not place credentials directly in YAML; use protected/masked variables or external secrets with least privilege.

## 10. If separating health checks into a dedicated job

Health checks can be separated into a distinct job when a different Runner or network zone is required. In that case:

- The verify job must depend on the deploy job via `needs` or stage ordering.
- The overall pipeline/release gate is considered complete only after the verify job succeeds.
- The verify job must check the exact environment URL, commit SHA, and release identifier.
- If the deployment record must reflect the health gate, design a dedicated final status recording step or keep mandatory checks inside the deployment job.

Example of a separate job:

~~~yaml
stages:
  - deploy
  - verify

post-deploy-check:
  stage: verify
  image: registry.example.com/ci/health-check-tools:1.0
  needs:
    - job: deploy-staging
  script:
    - ./ci/wait-for-health.sh https://staging.example.com "$CI_COMMIT_SHA"
    - ./ci/smoke-test.sh https://staging.example.com
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

A separate job is useful when checking from a consumer network or running a larger test suite. However, the preceding deployment job has already finished and may already be recorded as successful. Therefore, clearly distinguish "deployed" from "deployed and verified healthy"; the overall release gate must wait for the verify job.

## 11. Handling health check failures

When checks fail, the job should exit with a non-zero code and retain non-sensitive evidence:

- Endpoint and received status code.
- Response time and attempt count.
- Expected commit SHA and actual version.
- Rollout status, Ready replica count, and restart count.
- Application logs, Kubernetes events, and relevant traces.
- Pre/post-deploy metrics if available.

Do not assume every health check failure requires an automatic rollback. A DNS issue or a Runner unable to reach the ingress may be a check-path failure; rolling back the application in that situation could complicate the incident.

A decision workflow can include:

1. Determine whether the endpoint is reachable from the right network zone.
2. Check rollout, pod readiness, restarts, and events.
3. Verify the actual version and configuration.
4. Check dependencies and metrics to distinguish application bugs from environment issues.
5. If there is evidence that the new version is causing the failure and rollback is safe, execute rollback per established procedures.
6. After rollback, re-verify readiness, the old version, and smoke tests; a rollback command succeeding does not mean the service is healthy.

Rollbacks must use a previously released artifact/image with an immutable identifier. Database migrations should be backward-compatible or have a dedicated recovery plan; do not assume rolling back a binary will reverse schema or data changes.

## 12. Troubleshooting health check failures

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Rollout status timeout | Pods not Ready, image pull errors, scheduling, or slow startup | Check pod events, image, resource requests, and startup probe |
| `/health/ready` returns 503 | App not ready yet or essential dependency is down | Check readiness details, logs, and dependencies |
| Liveness repeatedly restarts container | Liveness probe too aggressive or process hung | Check restart count, probe timeout, thread dumps, and resources |
| Health endpoint returns 200 yet smoke test fails | Health check only confirms basic process/readiness | Check routes, auth, data, and business behaviors |
| Health endpoint green yet wrong version | Traffic still hitting old instances, mutable tags, or incomplete rollout | Check replicas, image digests, and version per instance |
| Runner cannot reach URL | DNS, firewall, proxy, routing, or TLS certificate | Check from a Runner/network zone matching consumers |
| Only some requests fail | One bad replica, inconsistent routing, or flaky dependency | Check individual replicas, load balancer, and per-instance metrics |
| Health check passes yet latency rises | Check is too shallow or observation window too short | Monitor p95/p99, saturation, and dependencies during post-deploy window |
| Rollback command succeeds yet service still fails | Older version also depends on new migration/config or traffic not stabilized | Verify version after rollback and rerun smoke/metrics gates |

When debugging, do not print secrets, tokens, or the entire environment. Keep filtered logs and metadata sufficient to correlate pipeline, job, deployment, commit, and resource.

## 13. Practice

Create a lab application with three endpoints: `/health/live`, `/health/ready`, and `/version`. The readiness endpoint returns `UP` when the application is ready; `/version` returns the commit SHA embedded at build time. Configure Kubernetes startup, liveness, and readiness probes to match the application's startup duration.

In GitLab, create a deployment job with `environment`, `resource_group`, and `interruptible: false`. After the deploy command, wait for rollout completion, call the health endpoint through the ingress, confirm the version matches `CI_COMMIT_SHA`, and run a smoke test that reads test data.

Test failure scenarios in the lab environment: make readiness return 503, intentionally deploy an old image, make the version endpoint return a different SHA, disconnect a dependency, and misconfigure the ingress. Confirm the job succeeds only when rollout, readiness, version, and smoke tests all pass. Record the status code, duration, attempt count, and cause of each failure.

Finally, add a metric observation step over a short window suited to the lab. If verification fails due to the new version, perform a rollback following the defined procedure and re-verify the health of the previous version. Clearly record deployment status, health verification status, and release gate status.

## References

- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Kubernetes Docs: Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Prometheus Docs: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
