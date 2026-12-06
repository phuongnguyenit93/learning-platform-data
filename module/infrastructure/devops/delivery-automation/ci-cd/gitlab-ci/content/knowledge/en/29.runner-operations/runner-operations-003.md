# Collecting Logs, Metrics, and Job Pickup Status

GitLab Runner is the component that executes pipeline jobs. When jobs remain pending for a long time, start slowly, fail frequently, or a Runner disappears from the list, operators need to pinpoint where the problem lies: is the Runner service running, can the Runner connect to GitLab, does GitLab consider the Runner available, is the Runner picking up matching jobs, or has the execution host run out of resources?

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners design pipelines with `.gitlab-ci.yml` from jobs, stages, rules, and Runners through building, testing, packaging, and deploying, while managing artifacts, caches, secrets, merge requests, and release environments. Runner operations give those pipelines reliable execution capacity and diagnosability when incidents happen.

This lesson focuses on three sources of evidence: Runner process logs, metrics for tracking trends, and job pickup status displayed by GitLab. These sources complement one another; no single indicator is enough to conclude that the entire Runner is healthy.

## 1. Distinguishing Status Layers

When stating that a Runner is "working," clarify which layer is being referenced:

| Layer | Question | Inspection Source |
| --- | --- | --- |
| Process/service | Is the Runner process running on the host or inside a container? | Service manager, Docker/Kubernetes, `gitlab-runner status` |
| GitLab connectivity | Can the registered Runner authenticate and communicate with GitLab? | `gitlab-runner verify`, service logs, API request metrics |
| Status in GitLab | Has GitLab received recent contact? Is the Runner paused? | Build > Runners or Admin > CI/CD > Runners |
| Job pickup capability | Does the Runner have matching scope, tags, protected settings, and available capacity to accept jobs? | Runner settings, job details, `config.toml`, metrics |
| Execution capability | Can the executor create containers, pods, VMs, or shell processes and reach dependencies? | Runner logs, executor logs, host/cluster metrics |
| Operational quality | Are queue time, job duration, API errors, and resources within thresholds? | Prometheus, Grafana, alerting |

These states are related but not synonymous. The service may be running while the token is no longer valid. GitLab may show the Runner as online while the Runner is paused. A Runner may be online and accept a job, yet the executor cannot create a pod due to insufficient quota. A job may sit pending because no matching Runner exists even though all other Runners are healthy.

Therefore, start from the specific symptom and correlate logs, status, and metrics over the same time window.

## 2. Runner Status in the GitLab UI

In the Runners list, GitLab displays status based on the Runner's most recent contact:

| Status | Meaning |
| --- | --- |
| `online` | The Runner has contacted GitLab within the last 2 hours |
| `offline` | The Runner has not contacted GitLab for more than 2 hours |
| `stale` | The Runner has not contacted GitLab for more than 7 days |
| `never_contacted` | The Runner has never contacted GitLab |

`offline` and `stale` are contact states. The `paused` attribute is a separate control: when paused, a Runner does not pick up new jobs even if its process is still running and contacting GitLab. Therefore, check both status and pause state.

In the project or group UI, open Settings > CI/CD > Runners to view Runners available for that scope. For instance-level Runners, administrators check Admin > CI/CD > Runners. Inspect:

- Name/description, Runner type, and scope (project, group, or instance).
- Status and Last contact timestamp.
- Whether the Runner is paused.
- Tags, option to run untagged jobs, and protected status.
- GitLab Runner version and upgrade warnings if shown.
- Number of jobs run and the Runner managers attached to that configuration.

`online` only confirms GitLab received recent contact. It does not prove the executor has sufficient CPU, RAM, disk, network, or quota to run every job type.

## 3. Distinguishing CLI `status`, `verify`, and `list`

Three commands are commonly confused:

~~~bash
gitlab-runner status
gitlab-runner verify
gitlab-runner list
~~~

| Command | What Does It Check? | What Does It Not Prove? |
| --- | --- | --- |
| `gitlab-runner status` | Status of the Runner service on the machine; exit code 0 when running, non-zero when stopped | Does not confirm GitLab allows the Runner to pick up jobs |
| `gitlab-runner verify` | Whether registered Runners can connect to GitLab | Does not confirm the active Runner service is using those configurations to run jobs |
| `gitlab-runner list` | Runners saved in the local configuration file | Does not confirm connectivity or online status in GitLab |

For example, `verify` may report the Runner is alive while the service has not been started. Conversely, `status` may show the service running while `verify` fails due to token, URL, DNS, or TLS issues.

You can validate the configuration further before restarting:

~~~bash
gitlab-runner lint --config /etc/gitlab-runner/config.toml
gitlab-runner list
gitlab-runner verify
gitlab-runner status
~~~

`gitlab-runner lint` checks TOML syntax, certain semantic errors, and invalid/misspelled keys. Passing `lint` does not replace verifying connectivity and running an actual test job.

On Linux running systemd, use permissions appropriate for your installation:

~~~bash
sudo systemctl status gitlab-runner.service
sudo journalctl --unit=gitlab-runner.service -n 100 --no-pager
~~~

On Docker:

~~~bash
docker ps --filter name=gitlab-runner
docker logs --tail 100 gitlab-runner-container
~~~

On Kubernetes:

~~~bash
kubectl get pods -n gitlab-runner-system
kubectl logs -n gitlab-runner-system deployment/gitlab-runner --tail=100
~~~

Replace the example namespace, deployment, or container names with your actual names. For Runners running as a Windows service, open Event Viewer > Windows Logs > Application and filter by Source `gitlab-runner`.

## 4. Collecting Structured Logs

Runner logs trace events over time: starting polling, accepting jobs, preparing the executor, fetching source, restoring cache, downloading artifacts, running scripts, and sending traces/results to GitLab.

Common log levels:

| Level | When Used |
| --- | --- |
| `error` | Failures preventing an operation or component from continuing |
| `warn` | Unusual events requiring attention while the Runner can still continue |
| `info` | Normal operations: startup, polling, job lifecycle, and state transitions |
| `debug` | Detailed diagnostics when standard logs are insufficient |

You can set the log level and format in the global section of `config.toml`:

~~~toml
log_level = "info"
log_format = "json"
check_interval = 3
~~~

`log_format = "json"` enables log aggregation systems to parse individual fields and filter by `level`, `job`, `runner`, `system_id`, or `correlation_id`. The default `runner` format may include ANSI color escape codes; when forwarding to log aggregation, prefer `json` or `text`.

In a centralized system, retain at least these fields:

- Timestamp and log level.
- Runner name/ID and `system_id`.
- Job ID or pipeline ID when present.
- Executor and execution host/pod/VM.
- `correlation_id` for API requests.
- Endpoint, HTTP status, and retry count for connection errors.
- Error message and active job stage.

Do not log runner authentication tokens, CI job tokens, access keys, private keys, or secret values. Retain logs according to your organization's security policy and investigation requirements.

## 5. Using Correlation IDs to Link Runner and GitLab Logs

The Runner generates a correlation ID for each API request. When GitLab's response includes an `X-Request-Id` header, the Runner logs that ID; if no ID is received in the response, the Runner logs a UUID it generates itself.

Correlation IDs connect events across layers: Runner, proxy/WAF/load balancer, Workhorse, and the GitLab API. When a job request or trace upload fails, record:

- `correlation_id`.
- Runner name/ID and `system_id`.
- Job ID if the request belongs to a job.
- Timestamp and endpoint.
- HTTP status, such as 401, 403, 429, or 5xx.
- Related host/proxy/network path.

If the correlation ID is a Runner-generated fallback UUID, the request may never have reached GitLab Workhorse; inspect intermediate hops such as proxies, WAFs, CDNs, or load balancers. If GitLab returned `X-Request-Id`, use that ID to locate the corresponding event in server-side logs.

Do not draw conclusions from a single `Checking for jobs...` line. Read the log sequence before and after it to see whether the Runner is polling normally, getting rate limited, losing connectivity, or picking up jobs.

## 6. Debug Logging: Enable Only Under Control

Debug logging can be enabled temporarily in `config.toml`:

~~~toml
log_level = "debug"
~~~

After investigating, revert to `info` or an appropriate level and restart/reload according to your deployment method. Debug logging can expose variables and secrets passed to jobs. Masked variables do not protect secrets everywhere, especially in container logs or data printed directly by applications.

Do not leave debug enabled long-term on Runners handling production secrets. Do not send unfiltered debug logs to third-party services. Do not arbitrarily run `gitlab-runner --debug run` manually on a Shell executor: running manually can change the user/service context and cause jobs to run with unintended permissions. Prefer setting the log level in the existing service config, capturing a short reproduction, redacting sensitive data, and turning debug off.

## 7. Enabling Prometheus Metrics for GitLab Runner

GitLab Runner provides a built-in Prometheus metrics endpoint at `/metrics`. The endpoint is exposed only when the metrics HTTP server is configured. Declare `listen_address` in the global section of `config.toml`:

~~~toml
listen_address = "127.0.0.1:9252"
~~~

After adding or changing `listen_address`, restart the Runner process so the HTTP server binds to the new address. Verify locally on the host:

~~~bash
curl --fail http://127.0.0.1:9252/metrics
~~~

`127.0.0.1:9252` listens only on the Runner machine's loopback interface. If Prometheus runs on another machine, configure an appropriate private address and restrict access with firewalls, security groups, or network policies.

For example, `:9252` listens on all network interfaces. Do not use that without network controls. The metrics endpoint has no authentication by default; anyone able to reach the endpoint can inspect the Runner's internal state. `pprof` endpoints on the same HTTP server are also unauthenticated and can expose command-line arguments or process profiling data.

For Helm chart deployments, configure metrics in `values.yaml` and expose the port/service according to your chart version. On Kubernetes, you can use Prometheus Operator's ServiceMonitor/PodMonitor to scrape the metrics port. Ensure the selector, namespace, and port name match the Runner manager pods.

Example Prometheus scrape config for VM-installed Runners:

~~~yaml
scrape_configs:
  - job_name: gitlab-runner
    metrics_path: /metrics
    scrape_interval: 30s
    static_configs:
      - targets:
          - runner-01.internal:9252
        labels:
          runner_name: linux-docker
      - targets:
          - runner-02.internal:9252
        labels:
          runner_name: windows-build
~~~

The hostnames and labels above are examples. Each Runner should have a stable identifying label to distinguish metrics when aggregating multiple managers into the same Prometheus instance.

## 8. Metrics to Monitor

GitLab Runner exposes metrics covering job activity, API requests, concurrency, autoscaling, and process resources. Available metrics may vary by Runner version; inspect the `/metrics` endpoint of your running version to confirm exact names and labels.

| Metric | Operational Meaning |
| --- | --- |
| `gitlab_runner_jobs` | Number of currently executing jobs, scoped by labels |
| `gitlab_runner_jobs_total` | Total number of executed jobs |
| `gitlab_runner_job_duration_seconds` | Histogram of job durations |
| `gitlab_runner_job_queue_duration_seconds` | Histogram of time jobs waited in the queue |
| `gitlab_runner_acceptable_job_queuing_duration_exceeded_total` | Number of times jobs exceeded the configured acceptable queue time threshold |
| `gitlab_runner_concurrent` | Global concurrency configuration value |
| `gitlab_runner_limit` | Job limit per runner entry |
| `gitlab_runner_request_concurrency` | Current number of concurrent requests fetching new jobs |
| `gitlab_runner_request_concurrency_exceeded_total` | Number of times request concurrency limit was exceeded |
| `gitlab_runner_errors_total` | Counter of error/warning logs recorded by the Runner |
| `gitlab_runner_api_request_attempts_total` | Number of API attempts, labeled with endpoint, method, and status |
| `gitlab_runner_version_info` | Runner build/version information |
| `process_cpu_seconds_total` | CPU time consumed by the Runner process |
| `process_resident_memory_bytes` | Resident memory used by the Runner process |
| `process_open_fds` | Number of open file descriptors |

For autoscaling Runners, also track machine creation, machine states, warm-up, and idle counts. For example, `gitlab_runner_autoscaling_machine_creation_duration_seconds` shows VM provisioning duration trends; `gitlab_runner_autoscaling_machine_states` reports machine counts across states such as creating, idle, acquired, used, or removing.

A useful dashboard should include panels for:

- Availability: Prometheus scrape target `up=1`, recent Runner contact, and Runner not paused.
- Queue: waiting job count, p50/p95/p99 queue duration, and threshold breaches.
- Capacity: running jobs compared against `limit`/`concurrent`.
- Stability: rate of `gitlab_runner_errors_total`, API 429/5xx statuses, and connection errors.
- Host/manager: CPU, memory, file descriptors, disk, network, and restart counts.
- Autoscaling: VM/pod creation time, idle machine count, and provisioning failures.

For the Kubernetes executor, job pods are created and deleted continuously. Monitor both the Runner manager pod and cluster resources; manager metrics do not replace worker node, job pod, or Kubernetes API metrics.

## 9. Reading Metrics to Find Bottlenecks

Illustrative PromQL queries:

~~~promql
# Rate of Runner errors/warnings by level
sum by (level) (rate(gitlab_runner_errors_total[5m]))

# P95 Runner job queue wait time
histogram_quantile(
  0.95,
  sum by (le) (rate(gitlab_runner_job_queue_duration_seconds_bucket[5m]))
)

# API requests rate limited over 10 minutes
increase(gitlab_runner_api_request_attempts_total{status="429"}[10m])

# Verify Prometheus is still scraping the Runner
up{job="gitlab-runner"}
~~~

Adapt queries to your actual labels and scrape setup. When aggregating histograms across multiple Runners, deliberately preserve or drop labels so distinct groups are not accidentally merged. For counters, use `rate()` or `increase()` instead of reading cumulative values as a rate.

Do not enable high-cardinality metrics solely for extra detail. `gitlab_runner_job_stage_duration_seconds` can generate a large number of time series and is disabled by default in some configurations. Enable it only when explicit stage-level analysis is needed, and restrict labels or relabel/drop unneeded series.

## 10. Understanding Job Pickup Status and Capacity

Three key settings control job counts and requests:

| Setting | Scope | Effect |
| --- | --- | --- |
| `concurrent` | Entire Runner process | Maximum jobs running concurrently across all runner entries in the config file |
| `limit` | Single `[[runners]]` entry | Maximum jobs that specific entry can run concurrently; for autoscaling, exact meaning depends on executor |
| `request_concurrency` | Single `[[runners]]` entry | Concurrent requests sent to GitLab to request new jobs |

`check_interval` defines how frequently the Runner checks for new jobs; the current default is 3 seconds. Long polling can hold a job request open for a duration configured by GitLab Workhorse. When long polling is enabled, imbalanced `concurrent`, `limit`, and `request_concurrency` values can tie up workers on requests and delay other jobs from starting.

Illustrative configuration example:

~~~toml
concurrent = 6
check_interval = 3
log_level = "info"
log_format = "json"
listen_address = "127.0.0.1:9252"

[[runners]]
  name = "linux-docker"
  url = "https://gitlab.example.com"
  token = "<runner-authentication-token>"
  executor = "docker"
  limit = 4
  request_concurrency = 2
~~~

The token in the example is a placeholder; never put real tokens into documentation or shared logs. Real configurations must balance CPU/RAM, job types, provisioning speed, disk, and API limits. Do not copy example numbers without load testing.

If `concurrent` is smaller than the number of runner entries or `request_concurrency` is set to 1 on a high-load Runner, long polling can create a bottleneck. GitLab Runner may log a `Long polling issues detected` warning with remediation suggestions. Raising concurrency is not always right: if the host is already out of CPU/RAM or disk I/O, running more concurrent jobs will slow jobs down and increase failures.

## 11. Why Is a Job Pending Even Though the Runner Looks Online?

When a job is not picked up, check in order:

1. **Scope:** Does the Runner belong to the right project/group/instance and is it enabled for the project?
2. **Pause:** Is the Runner paused?
3. **Tags:** Which tags does the job specify? Does the Runner have all required tags?
4. **Untagged:** If the job has no tags, is the Runner configured to pick up untagged jobs?
5. **Protected:** Is the job running on a protected branch/tag, or does the Runner only accept protected refs? Check the Runner's protected setting.
6. **Capacity:** Are `concurrent`, `limit`, or executor resources full?
7. **Polling:** Is the Runner requesting jobs, and are `check_interval` and `request_concurrency` reasonable?
8. **Connectivity:** Do logs show DNS, TLS, proxy, 401/403, 429, or 5xx errors?
9. **Executor:** Are the Docker daemon, Kubernetes API, quotas, image registries, and storage available?
10. **Version:** Is the Runner version compatible with GitLab and the pipeline features in use?

A job with multiple tags requires a Runner carrying all of those tags. A Runner matching only a subset of tags will not match. `run_untagged` is a separate setting; being online does not make a Runner automatically accept untagged jobs.

Runner status is also not a queue measurement. If a Runner is online while queue times climb, inspect `gitlab_runner_jobs`, `gitlab_runner_limit`, `gitlab_runner_job_queue_duration_seconds`, and polling logs to distinguish capacity exhaustion from job-matching issues.

## 12. Alerting and Operational Thresholds

Alerts should be based on sustained conditions and organizational baselines rather than isolated error samples. Examples of alertable signals:

| Signal | What to Investigate |
| --- | --- |
| Prometheus target `up=0` continuously | Metrics endpoint, Runner process, firewall, or service discovery |
| Runner transitions to `offline` | Lost service/host, token/network error, or manager failing to contact GitLab |
| Queue p95 exceeds SLO | Insufficient capacity, spike in job demand, tag mismatch, or polling bottleneck |
| `gitlab_runner_errors_total` rising rapidly | API, executor, autoscaling, or configuration errors |
| Surge in API 429s | Rate limiting; check job request volume and GitLab policy |
| CPU/RAM/disk near threshold | Saturated host, oversized workspace/cache, or excessive job concurrency |
| Machine creation duration rising | Cloud quota, provider API, image provisioning, or insufficient warm pool |
| Manager pod restarts/OOM | Resource requests/limits, log volume, concurrency, or memory leak |

Route alerts with runner name, `system_id`, environment, and executor group so on-call operators know which component is impacted. In a large fleet, distinguish a single-manager failure from a GitLab-wide or shared network outage.

## 13. Procedure for Investigating an Unclaimed Job

Suppose a job stays pending for a long time:

**Step 1 — Check job conditions.** Open the job details, read the pending message, tags, branch/tag, protected status, and project scope. Note the pipeline ID, job ID, and wait start time.

**Step 2 — Check the GitLab Runner list.** Verify whether a matching Runner is online, along with last contact, paused state, tags, untagged option, and protected setting. If no Runner matches, intentionally update the scope/tags or job configuration.

**Step 3 — Check the Runner process.** Use `gitlab-runner status`, the service manager, or pod/container status. Then run `gitlab-runner verify` to test whether the registered runner can connect to GitLab. These two commands answer two distinct questions.

**Step 4 — Read logs at the exact timestamp.** Look for polling entries, API errors, correlation IDs, rate limits, or executor errors. Cross-reference with GitLab/proxy logs if available.

**Step 5 — Read metrics.** If `gitlab_runner_jobs` equals capacity, the Runner may be saturated. If queue duration is high while running jobs are low, check polling, tags/scope, and API connectivity. If provisioning errors rise, inspect the cloud/Kubernetes executor.

**Step 6 — Check execution infrastructure.** Inspect CPU, RAM, disk, Docker daemon, Kubernetes quotas, node pressure, registries, and networking. For autoscaling, check instance creation times and idle/creating/used counts.

**Step 7 — Test a small job with matching tags.** Run a simple diagnostic job without secrets or production access. If the small job succeeds, compare executor, image, services, and resource requirements against the pending job.

Record your findings, timestamps, and correlation IDs for future comparison. Avoid mass-restarting Runners before identifying the root cause, as that can discard ephemeral logs and interrupt running jobs.

## 14. Maintaining Runners Without Interrupting Active Jobs

When maintenance is needed, you can instruct the Runner to stop picking up new jobs and wait for current jobs to finish via graceful shutdown. On Linux, `SIGQUIT` is used for this purpose:

~~~bash
sudo kill -SIGQUIT <runner-main-pid>
~~~

With systemd, use the configured service procedure to send the graceful signal. Do not use `pkill` or `killall` indiscriminately with Shell/Docker executors, as they can kill child processes handling jobs, artifact uploads, or caching.

`SIGINT`/`SIGTERM` instruct the Runner to abort running builds and exit sooner; sending them twice can force an immediate shutdown. Choose the signal matching your maintenance goal. Before editing configuration, back up `config.toml`, run `gitlab-runner lint`, deploy batch by batch, and monitor metrics once the service returns to duty.

## 15. Hands-On Exercise

Create an isolated lab Runner that does not handle production secrets. Run `gitlab-runner status`, `gitlab-runner list`, and `gitlab-runner verify`, and write down the specific question each command answers. Open the GitLab Runner list and compare `online`/`offline` status against the `paused` attribute and last contact timestamp.

Configure logging at `info` level with JSON format. Run a small pipeline whose tags match the Runner, then locate the job ID, runner name, and correlation ID in the logs. Collect logs from your OS or executor. Temporarily enable `debug` in the lab environment to compare verbosity, then turn `debug` back off and verify logs contain no credentials.

Enable the metrics endpoint on loopback port 9252. Use `curl` to read `/metrics` and locate metrics for jobs, queue duration, concurrency, API attempts, and errors. Configure Prometheus to scrape the endpoint, add Runner labels, and build a dashboard displaying queue p95, running jobs, error rate, API 429s, and manager CPU/RAM.

Create a job with mismatched tags to observe the pending state. Fix the tags or Runner scope, then trigger an untagged job while the Runner disallows untagged jobs. Confirm the difference between a matching failure and a service failure. Temporarily lower concurrency in the lab environment to observe queue time rising, then restore the original config afterward.

Finally, simulate a connectivity or executor failure in the test environment, gather logs, metrics, and correlation IDs, identify the failing layer, and document the fix. Wrap up the exercise with a short runbook containing inspection commands, dashboards, alert thresholds, owners, and recovery steps.

## References

- [GitLab Docs: Monitor GitLab Runner usage](https://docs.gitlab.com/runner/monitoring/)
- [GitLab Docs: Troubleshooting GitLab Runner](https://docs.gitlab.com/runner/faq/)
- [GitLab Docs: Advanced Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: GitLab Runner commands](https://docs.gitlab.com/runner/commands/)
- [GitLab Docs: Manage runners and runner statuses](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Docs: Plan and operate a runner fleet](https://docs.gitlab.com/runner/fleet_scaling/)
