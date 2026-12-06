# Reporting Stability, Response Time, and Failures by Job Group

A pipeline can contain multiple job groups with distinct roles and characteristics: build, testing, security scanning, packaging, and deployment. When pipelines are slow or frequently failing, looking only at overall status does not tell you which job group is causing the problem. You need to collect job data, group it by name, stage, and Runner, and compute metrics consistently across time windows.

GitLab provides CI/CD Analytics to track pipeline trends and the Jobs/Pipelines REST APIs to fetch detailed data. You can combine Job Events and Pipeline Events webhooks to receive status changes in near real time. Good reporting separates a job's final result from its retry attempts, execution time from Runner wait time, and pipeline-blocking failures from allowed-to-fail errors.

## 1. Define the questions the report must answer

A job-group report typically needs to answer four questions:

1. **Stability:** Which job groups frequently succeed, fail, get canceled, or require retries?
2. **Response time:** How long does a job take to execute once a Runner picks it up? How long does a job wait for a Runner before starting?
3. **Failure source:** Do jobs fail due to scripts, Runners, timeouts, configuration, or dependent services?
4. **Trends:** Are metrics degrading over time, or on specific branches, pipeline sources, or Runner types?

Scope must be defined before calculating:

- Project or list of projects included in the report.
- Time range, such as the last 7 days or a sprint.
- Branches/refs and pipeline sources being compared.
- Whether child pipelines are included.
- Whether the report measures final job outcomes or every individual execution attempt.
- Which statuses belong in the denominator of success/failure rates.

Do not merge projects, branches, or pipeline types with different characteristics into a single rate if they have different execution policies. A scheduled pipeline running full integration suites should not be compared directly against a merge request pipeline running only lint and unit tests.

## 2. Data sources in GitLab

| Source | Key data | When to use |
|---|---|---|
| Analyze > CI/CD analytics | Pipeline counts, success/failure rates, median and P95 duration. | Quick pipeline trend monitoring in the UI. |
| Jobs API | Job name, stage, status, duration, queued_duration, failure_reason, Runner, pipeline, and timestamps. | Building job-group reports and detailed failure analysis. |
| Pipelines API | Pipeline status, source, ref, SHA, duration, queued duration, created/started/finished times. | Listing pipelines over a time range and joining jobs with pipelines. |
| Job Events webhook | Job status changes and retry counts. | Updating reports in near real time. |
| Pipeline Events webhook | Pipeline status changes. | Tracking pipeline completion or status transitions. |
| Job logs | Actual commands and error messages. | Investigating root causes once metrics pinpoint problematic job groups. |

### Built-in CI/CD Analytics

In a project, open **Analyze > CI/CD analytics**. GitLab provides pipeline metrics such as total pipeline runs, median duration, failure rate, success rate, and other status percentages like canceled/skipped. The duration chart displays median (P50) and P95; the status chart shows the distribution of successful, failed, and other runs.

CI/CD Analytics is available across Free, Premium, and Ultimate on GitLab.com, Self-Managed, and Dedicated. However, **CI/CD job performance metrics** have specific prerequisites:

- Introduced in GitLab 18.9 in limited availability.
- Currently documented for GitLab.com Premium/Ultimate.
- Not available by default on GitLab Self-Managed or Dedicated; requires ClickHouse configuration to view job performance metrics.
- The table by job name displays P50 duration, P95 duration, and failure rate.

If your instance lacks job performance metrics, you can build your own report from the Jobs API. Do not assume the feature is available simply because a project has the CI/CD Analytics page.

## 3. API fields to collect

The Jobs API returns enough fields to build group-level reports:

| Field | Meaning | Usage in reports |
|---|---|---|
| **id** | Unique job ID. | Deduplication and job tracing. |
| **name** | Job name in the pipeline. | Grouping jobs by function. |
| **stage** | Job stage. | Grouping build/test/deploy or custom stages. |
| **status** | success, failed, canceled, skipped, pending, running... | Counting outcomes and waiting states. |
| **allow_failure** | Whether the job may fail without blocking the pipeline. | Separating soft failures from pipeline-blocking failures. |
| **failure_reason** | Failure reason recorded by GitLab. | Initial incident categorization. |
| **duration** | Job execution duration in seconds. | Median, P95, and runtime trends. |
| **queued_duration** | Wait time before starting. | Measuring latency caused by Runner capacity or scheduling. |
| **created_at** | Job creation timestamp. | Filtering time ranges and measuring pre-start delay. |
| **started_at** | Execution start timestamp. | Computing runtime and checking missing data. |
| **finished_at** | Completion timestamp. | Including only finished jobs in completion metrics. |
| **runner / runner_manager** | Runner, manager, platform, architecture, and status. | Comparing stability across Runner pools. |
| **pipeline.id, pipeline.sha, ref, source** | Pipeline context, commit, branch, and trigger source. | Grouping by pipeline/ref/source. |
| **tag_list** | Runner/job tags in the API response. | Comparing Runner groups by tag. |

The Pipelines API additionally provides status, source, ref, SHA, created_at, started_at, finished_at, duration, queued_duration, and web_url. Use `pipeline_id` to join jobs to their parent pipeline.

## 4. Distinguishing execution time from queue wait time

In reports, avoid collapsing all intervals into a single "response time" metric.

| Metric | Interpretation | Common causes when increasing |
|---|---|---|
| Job execution duration | Actual time the job runs after starting. The Jobs API provides `duration` in seconds. | Heavy builds/tests, large dependencies, inefficient scripts, slow CPU/disk/network. |
| Job queued duration | Time the job waits for a Runner to pick it up. The Jobs API provides `queued_duration` in seconds. | Insufficient Runners, low concurrency, mismatched tags, offline Runners, or high load. |
| Pipeline duration | Aggregate pipeline time as calculated by GitLab. | Sequential stages, slow jobs, dependencies, or gaps between job groups. |
| API collection latency | Time the reporting system spends calling REST APIs and receiving responses. | API rate limits, networking, GitLab load, or excessive pagination. |

A job can run fast yet wait a long time for a Runner. Tracking only `duration` hides capacity problems. Conversely, low `queued_duration` paired with high `duration` usually points to workload or script optimization needs.

Pipeline duration does not equal the sum of all job durations. Many jobs run in parallel, so summing durations double-counts time. GitLab computes total pipeline duration as the union of job execution intervals; pending/queued time is excluded. For retried jobs, the initial run is excluded from total pipeline duration and only the latest run is counted.

## 5. Defining stability metrics

To allow comparison across teams, publish the exact formulas and denominators. A straightforward way to measure final job outcomes:

| Metric | Formula | How to interpret |
|---|---|---|
| Completed jobs | Count of jobs in a terminal status that have finished. | Sample size in the period. |
| Success rate | success / (success + failed) × 100% | Share of jobs ending in success among success/failed jobs. |
| Failure rate | failed / (success + failed) × 100% | Share of failing jobs among success/failed jobs. |
| Canceled rate | canceled / completed jobs × 100% | Share of canceled jobs. Report separately so it is not confused with script failures. |
| Retry rate | logical jobs with at least one retry / logical jobs × 100% | Share of jobs requiring retries. |
| Soft-failure count | Count of failed jobs with `allow_failure=true`. | Failures that do not block the pipeline but still warrant tracking. |

For success/failure rates, the denominator excludes canceled, skipped, manual, pending, running, and unfinished states. Display those statuses separately so readers understand why percentages do not sum to 100%.

A job with `allow_failure=true` still has status `failed`. Keep it in the raw failure count and report soft failures separately; counting only failed pipelines can mask these errors.

### Distinguishing final outcomes from individual retries

By default, the pipeline Jobs API omits retried jobs. Set `include_retried=true` to retrieve earlier attempts. Use the two modes for two distinct purposes:

- **Final outcomes:** use the default `include_retried=false`. This is the right view for measuring final job outcomes in pipelines.
- **Retries and execution stability:** use `include_retried=true` or Job Events containing `retries_count` to count retries and identify jobs that frequently need retrying.

Do not mix every retry attempt into the primary success/failure denominator without stating so explicitly. For example, a job that fails once and then passes on retry can be counted as one final successful outcome alongside one retry. Reports should show both figures so instability is not hidden.

When using `include_retried=true`, group attempts by pipeline ID and full job name (including matrix expansions if any). Groups with multiple job IDs were retried; retry count equals the number of attempts minus one. With Job Events, you can use `retries_count` from the event and reconcile with current state via the Jobs API.

## 6. Measuring duration with P50 and P95

Averages can be skewed by a few outlier jobs. Use percentiles to understand typical durations and slow outliers:

- **P50 (median):** half of the jobs have durations less than or equal to this value; the other half are greater than or equal.
- **P95:** 95% of jobs finish in this duration or less; 5% are slower.
- **P99:** useful for large workloads, though noisy when sample sizes are small.

Calculate P50/P95 separately for `duration` and `queued_duration`. Example:

| Job group | Samples | P50 run | P95 run | P50 queue | P95 queue |
|---|---:|---:|---:|---:|---:|
| unit_tests | 240 | 42 s | 96 s | 3 s | 18 s |
| build_image | 80 | 180 s | 420 s | 8 s | 65 s |
| deploy_staging | 32 | 55 s | 88 s | 5 s | 12 s |

The figures in the table only illustrate presentation. Always show sample counts alongside percentiles. A P95 over just 3 runs is far less reliable than a P95 over hundreds of runs.

Include only jobs with valid `started_at`, `finished_at`, and `duration` in duration analysis. Pending jobs or jobs canceled before starting may lack `duration`. Never substitute 0 seconds for null values, as that artificially lowers percentiles.

## 7. Categorizing errors by job group

The `failure_reason` field is a starting point for grouping incidents:

| Cause category | Example values | Investigation direction |
|---|---|---|
| Script/application | `script_failure` | Inspect job log, test assertions, command exit codes, and commit changes. |
| Runner/system | `runner_system_failure` | Check Runner manager, executor, host, container runtime, and network. |
| Timeout/stuck | `stuck_or_timeout_failure`, `job_execution_timeout` | Check queue time, configured timeout, job duration, and Runner state. |
| API/scheduler | `api_failure`, `scheduler_failure` | Check GitLab API, scheduler, dependent services, and timing. |
| Runner configuration | `runner_configuration_error` | Check executor, image, volumes, tags, and Runner configuration. |

`failure_reason` values can vary across GitLab versions and error types. Preserve the raw value in your raw dataset, then map it to internal analysis categories. When `failure_reason` is null or insufficiently detailed, read the job log to identify the cause.

Never include full job logs inside summary reports. Logs may contain sensitive data or accidentally printed secrets. Store the job ID and URL so authorized people can open the log in GitLab when investigating.

## 8. Choosing how to group jobs

Grouping by `name` and `stage` is the starting point:

| Grouping key | When to use |
|---|---|
| project_id + name | Tracking a logical job across pipelines of the same project. |
| project_id + stage + name | Same job name may appear in different stages. |
| project_id + name + runner_type | Comparing a job across different Runner/executor types. |
| project_id + name + ref | Comparing default branch with merge request or release branches. |
| project_id + name + source | Comparing push, merge request, schedule, web, and trigger pipelines. |

Consistent job naming keeps historical data comparable. Renaming a job can split its historical time series into a new group. For matrix jobs, actual names may include matrix values; normalize them into a job family via a managed mapping—for example, `test:linux:node22` and `test:linux:node24` both map to `unit_tests`.

Do not group solely by stage. A `test` stage can hold unit tests, integration tests, security tests, and performance tests with vastly different durations, failure rates, and remediation steps.

## 9. Collecting data with the Pipelines API and Jobs API

Use a token with only the necessary API read permissions. Store the token in a secret manager or protected CI/CD variable; never write tokens into source code, URLs, logs, or artifacts. The examples below use the environment variable `GITLAB_READ_API_TOKEN`.

### Fetching pipelines within a time range

Project pipelines listing endpoint:

~~~text
GET /api/v4/projects/:id/pipelines
~~~

Example:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?created_after=2026-11-24T00:00:00Z&created_before=2026-12-01T00:00:00Z&per_page=100&order_by=id&sort=desc"
~~~

The Pipelines API supports filtering by `created_after`, `created_before`, `ref`, `source`, `status`, and several other attributes. The project pipelines endpoint uses page/per_page pagination; default is 20 results, max 100 per page. Follow the `Link` header to fetch subsequent pages.

Child pipelines are not returned by default. If your report needs child pipelines, make an additional call with `source=parent_pipeline` and deduplicate by pipeline ID. Once you have pipeline IDs, the pipeline Jobs API returns jobs for each pipeline.

### Fetching jobs within each pipeline

Endpoint:

~~~text
GET /api/v4/projects/:id/pipelines/:pipeline_id/jobs
~~~

Example fetching final results:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=false"
~~~

To investigate retry attempts:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=true"
~~~

The jobs-by-pipeline endpoint is also paginated. For pipelines with many jobs, fetch all pages before calculating counts, rates, or percentiles.

### Fetching full project job history

Endpoint:

~~~text
GET /api/v4/projects/:id/jobs
~~~

The Jobs API supports filtering by status scopes. The project jobs endpoint supports both offset and keyset pagination; when fetching many consecutive pages, GitLab recommends keyset pagination:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs?pagination=keyset&per_page=100&order_by=id&sort=desc"
~~~

Use the `Link` header to follow the `rel="next"` URL returned by GitLab. Never construct cursors manually or guess the next page number. The project jobs endpoint lacks time-range filters like the Pipelines API; when using it for time-windowed reports, filter `created_at` or `finished_at` on the collector side and store a watermark so you do not scan full history repeatedly.

## 10. Near-real-time collection with webhooks

You can configure a project webhook to receive:

- **Job events:** sent when a job's status changes.
- **Pipeline events:** sent when a pipeline's status changes.

Job events provide the job ID, status, status-change timestamp, retry count, and failure reason. Starting in GitLab 19.7, payloads include `build_status_changed_at` and `build_status_changed_at_iso`; `retries_count` indicates whether the job was retried.

Webhooks provide fast updates, but should not be your sole data source:

- Events can arrive delayed; under certain webhook processing configurations and high load, events can arrive out of order.
- Some events may not be processed if the actor is blocked.
- Trigger jobs are excluded from Job Events.
- Webhooks emit only events occurring after configuration and do not replace historical backfills.

Design an idempotent consumer:

1. Store the raw payload and arrival timestamp.
2. Use project ID, job ID, status, and `build_status_changed_at_iso` as keys/metadata for deduplication.
3. Do not assume events arrive in order.
4. When receiving an event older than the current state, do not overwrite the newer state.
5. Query the Jobs API to fetch current state whenever conflicts or missing events occur.
6. Run periodic reconciliation jobs to detect dropped webhooks.

Combined architecture:

~~~mermaid
flowchart TD
    A["GitLab Job/Pipeline Events"] --> B["Webhook receiver"]
    B --> C["Queue and deduplication"]
    C --> D["Job/Pipeline event store"]
    E["Scheduled collector"] --> F["Pipelines API"]
    F --> G["Jobs API"]
    G --> H["Backfill and reconciliation"]
    H --> D
    D --> I["Aggregate by job name/stage/Runner"]
    I --> J["Report P50/P95, success/failure, retry"]
    J --> K["Dashboard and alerts"]
~~~

## 11. Handling pagination, rate limits, and large datasets

A long-running active project can accumulate hundreds of thousands of jobs. Collectors should:

- Use `per_page=100` where supported by the endpoint.
- Prefer keyset pagination for the Project Jobs API when reading sequential history.
- Follow the `Link` header and advance only using URLs returned by GitLab.
- Save a watermark of the last successful sync, such as the maximum processed `updated_at` or `created_at`.
- During incremental syncs, rewind the watermark slightly to catch late-updating jobs and then deduplicate.
- Limit concurrent requests; avoid making one request per job when a pipeline-level endpoint can batch multiple jobs.
- On HTTP 429 Too Many Requests, honor `Retry-After`, slow down, and retry with backoff.
- Record API request durations separately to distinguish slow APIs from slow jobs.

The pipeline list endpoint uses offset pagination, whereas the Project Jobs endpoint supports keyset pagination. Do not assume every endpoint uses the same pagination style or supports the same filters. Check the API docs for your running GitLab version before deploying a collector.

## 12. Data model for reporting

A normalized job table might contain:

| Column | Example | Notes |
|---|---|---|
| project_id | 42 | Project key. |
| pipeline_id | 84521 | Pipeline containing the job. |
| job_id | 912345 | Unique key of the job run. |
| job_name | unit_tests | Original job name. |
| job_family | unit_tests | Normalized logical group if needed. |
| stage | test | Job stage. |
| status | failed | Job status. |
| allow_failure | false | Whether the job is allowed to fail. |
| failure_reason | script_failure | Preserved raw value. |
| duration_seconds | 42.7 | Execution duration. |
| queued_seconds | 8.3 | Runner wait time. |
| runner_id | 18 | Runner that picked up the job. |
| runner_platform | linux | Runner manager platform. |
| ref | main | Branch/tag. |
| source | push | Pipeline source. |
| commit_sha | a81f... | Related commit. |
| created_at | ISO 8601 | Job creation timestamp. |
| started_at | ISO 8601 | Start timestamp. |
| finished_at | ISO 8601 | Completion timestamp. |
| collected_at | ISO 8601 | Collector ingestion timestamp. |

Keep raw JSON or original payloads in a restricted-access store for reconciliation when schemas evolve. Never store job logs, secrets, or unnecessary personal data in analytics tables.

## 13. Example report aggregation in Python

The following example reads a `jobs.json` file collected from the Jobs API. It groups by stage and name, counts final outcomes, computes success/failure rates, and calculates P50/P95 for runtime and queue wait time. This is a local processing snippet; API calls and pagination happen beforehand.

~~~python
import json
import math
from collections import defaultdict


def percentile(values, p):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    position = (len(values) - 1) * p
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


with open("jobs.json", encoding="utf-8") as file:
    jobs = json.load(file)

groups = defaultdict(list)
for job in jobs:
    key = (job.get("stage"), job.get("name"))
    groups[key].append(job)

report = []
for (stage, name), rows in sorted(groups.items()):
    # Count only terminal states; track canceled/skipped separately.
    success = sum(row.get("status") == "success" for row in rows)
    failed = sum(row.get("status") == "failed" for row in rows)
    canceled = sum(row.get("status") == "canceled" for row in rows)
    skipped = sum(row.get("status") == "skipped" for row in rows)
    soft_failed = sum(
        row.get("status") == "failed" and row.get("allow_failure") is True
        for row in rows
    )

    finished = success + failed
    run_times = [
        row.get("duration")
        for row in rows
        if row.get("started_at")
        and row.get("finished_at")
        and row.get("duration") is not None
    ]
    queue_times = [
        row.get("queued_duration")
        for row in rows
        if row.get("started_at") and row.get("queued_duration") is not None
    ]

    report.append({
        "stage": stage,
        "job": name,
        "success": success,
        "failed": failed,
        "canceled": canceled,
        "skipped": skipped,
        "soft_failed": soft_failed,
        "success_rate_pct": round(success * 100 / finished, 1) if finished else None,
        "failure_rate_pct": round(failed * 100 / finished, 1) if finished else None,
        "p50_duration_s": round(percentile(run_times, 0.50), 1) if run_times else None,
        "p95_duration_s": round(percentile(run_times, 0.95), 1) if run_times else None,
        "p50_queue_s": round(percentile(queue_times, 0.50), 1) if queue_times else None,
        "p95_queue_s": round(percentile(queue_times, 0.95), 1) if queue_times else None,
    })

print(json.dumps(report, ensure_ascii=False, indent=2))
~~~

This illustrative script assumes `jobs.json` already contains final outcomes—that is, data fetched with `include_retried=false`. If using data containing retries, construct a logical job key and compute the retry rate separately; do not treat each retry attempt as an independent job in the final-outcome denominator.

With production data, add validation for schema, time range, project ID, pipeline ID, and statuses before aggregating. You can export the output to CSV or feed it into a dashboarding system.

## 14. Example of reading a report and locating bottlenecks

Suppose a weekly report shows:

| Job group | Success rate | Retry rate | P50 run | P95 run | P95 queue | Top failure reason |
|---|---:|---:|---:|---:|---:|---|
| lint | 99.4% | 0.8% | 12 s | 21 s | 4 s | script_failure |
| unit_tests | 96.2% | 8.5% | 48 s | 130 s | 9 s | script_failure |
| build_image | 98.7% | 2.1% | 190 s | 510 s | 74 s | runner_system_failure |
| deploy_staging | 99.0% | 1.0% | 58 s | 82 s | 7 s | api_failure |

These are illustrative sample figures:

- `unit_tests` has high failure and retry rates: inspect flaky tests, test data, dependent services, and test isolation.
- `build_image` has high P95 queue time: check Runner tags, concurrency, image pull times, and capacity. High P95 runtime may also reflect Docker build cache or slow registries.
- `deploy_staging` has `api_failure`: correlate failure timestamps against the target API, rate limits, and network.
- `lint` is stable yet still has failures: open a few representative job logs to see if failures concentrate on a specific rule or branch.

Do not conclude root cause from a single metric. For instance, P95 queue time rising alongside an offline Runner is a much stronger signal than P95 queue rising in isolation. Join job data with Runner status, infrastructure deployment timestamps, and pipeline configuration changes.

## 15. Setting alert thresholds

Alerts should reflect anomalous changes and real impact:

| Signal | Example alert condition | Initial response |
|---|---|---|
| Failure rate spike | Failure rate of `unit_tests` exceeds threshold across 3 consecutive windows with sufficient sample size. | Open job failures, group by `failure_reason` and commit. |
| Retry rate spike | Retry rate doubles the 4-week baseline. | Check flaky tests, Runners, and external services. |
| P95 duration spike | P95 of `build_image` rises >30% over baseline. | Compare cache, image size, dependencies, and Runner resources. |
| Queue time spike | P95 `queued_duration` breaches SLO. | Check concurrency, tags, Runner capacity, and pending jobs. |
| Runner failure spike | Rate of `runner_system_failure` surges suddenly. | Check Runner manager, executor, host, and network. |
| Missing report data | No job events received or API collector fails to advance watermark. | Check webhook delivery, API auth, rate limits, and pagination. |

Percentage thresholds are examples only; establish baselines from your own project's data. Enforce a minimum sample count so a single failed job in a rarely run group does not page needlessly. Use rolling windows and compare matching day types/branches/sources if schedules are cyclical.

## 16. Common mistakes when building reports

| Symptom | Cause | How to fix |
|---|---|---|
| Unusually high success rate | Counting only pipeline status, ignoring failed jobs with `allow_failure=true`. | Report job failures and soft failures separately. |
| Fewer jobs than in pipeline UI | Pipeline Jobs API omits retried jobs by default or collector did not fetch all pages. | Use `include_retried=true` for retry analysis and follow all `Link` pagination pages. |
| Report missing child pipelines | Pipelines API omits child pipelines by default. | Also query pipelines with `source=parent_pipeline` and deduplicate by ID. |
| P95 duration is 0 or too low | Null fields replaced with 0 or unstarted jobs included. | Exclude samples missing timestamps/duration and report valid sample counts. |
| Pipeline duration does not equal sum of job durations | Jobs run in parallel and GitLab takes the union of execution intervals. | Never sum job durations to derive wall-clock pipeline duration. |
| Error rate shifts after job retries | Report mixes individual attempts with final outcomes. | Separate final-result metrics from attempt/retry metrics. |
| Jobs with same function split into multiple groups | Job renamed or matrix adds values to names. | Maintain a job-family mapping and preserve normalized group names. |
| High queue time with low runtime | Insufficient Runner capacity or mismatched tags. | Analyze `queued_duration` by Runner, tag, and timestamp. |
| Job failed with unclear `failure_reason` | Actual error exists only in trace or status lacks reason. | Store job URL/ID and inspect logs with appropriate permissions. |
| Webhook regresses status backward | Events arrived out of order or were resent. | Use status timestamps, idempotency, and reconcile via the Jobs API. |
| API collector receives 429 | Too many requests or scanning full history continuously. | Honor `Retry-After`, use watermarks, keyset pagination, and limit concurrency. |
| API reporting time rises while jobs are not slower | Conflating API collection latency with job duration. | Measure both latencies independently. |

## 17. Lab exercise

Create a 7-day report for a test project:

1. Create a Project Access Token or API read credential with the minimal required scope; store it securely in the collector's environment.
2. Fetch the pipeline list via the Pipelines API with `created_after`, `created_before`, and `per_page=100`.
3. Follow `Link` headers to retrieve all pages.
4. Fetch child pipelines using `source=parent_pipeline` if the project uses parent-child pipelines.
5. For each pipeline ID, call the Jobs API to retrieve jobs and their `duration`, `queued_duration`, `status`, `failure_reason`, `allow_failure`, and `runner` fields.
6. Fetch a second dataset with `include_retried=true` to measure retry rate.
7. Normalize job names into job families and group by stage.
8. Compute success/failure rates, canceled/skipped counts, soft failures, retry rates, and P50/P95 runtime and queue time.
9. Export a report table including sample counts and collection timestamps.
10. Configure a Job Event webhook in the test project; verify your consumer deduplicates and handles out-of-order events.
11. Create a test job that intentionally fails and then retry it; confirm the final-result report reflects the final outcome while retry metrics record the retry attempt.
12. Create a long-running job or lower Runner concurrency in a test environment; observe the difference between `duration` and `queued_duration`.
13. Cross-check several failed jobs against their GitLab logs and verify whether `failure_reason` reflects the actual root cause.
14. Set up a test alert for P95 or failure rate and confirm the alert includes project, job name, pipeline ID, and job URL context.

Do not create load-generating or failing jobs on production Runners. Use dedicated projects, Runners, and webhook endpoints for exercises.

## 18. Self-check

- [ ] I know CI/CD Analytics displays pipeline success/failure, median, and P95 duration.
- [ ] I know the availability constraints of CI/CD job performance metrics across GitLab offerings/tiers.
- [ ] I can retrieve pipelines and jobs using the REST API.
- [ ] I fetch complete data via pagination and handle child pipelines.
- [ ] I distinguish a job's final result from its retry attempts.
- [ ] I compute success/failure rates with a clearly stated denominator.
- [ ] I report canceled, skipped, and `allow_failure` jobs separately.
- [ ] I distinguish `duration`, `queued_duration`, pipeline duration, and API collection latency.
- [ ] I use P50/P95 and display sample counts.
- [ ] I can group jobs by name, stage, Runner, ref, and pipeline source.
- [ ] I use `failure_reason` for error categorization and job logs for deep investigation.
- [ ] I design idempotent webhook consumers and reconcile via the API.
- [ ] I handle rate limits, watermarks, retries, and late-arriving data.
- [ ] I can build reports and alerts traceable down to specific pipelines/jobs.

## References

- [GitLab Docs: CI/CD analytics](https://docs.gitlab.com/user/analytics/ci_cd_analytics/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: REST API pagination](https://docs.gitlab.com/api/rest/#pagination)
- [GitLab Docs: Webhook events](https://docs.gitlab.com/user/project/integrations/webhook_events/)
- [GitLab Docs: How pipeline duration is calculated](https://docs.gitlab.com/ci/pipelines/#how-pipeline-duration-is-calculated)
- [GitLab Docs: API rate limits](https://docs.gitlab.com/administration/instance_limits/)
