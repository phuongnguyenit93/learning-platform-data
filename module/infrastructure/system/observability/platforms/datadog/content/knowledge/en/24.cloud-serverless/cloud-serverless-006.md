# Observing AWS Lambda and the Roles of Extension, SDK, and Forwarder

Observing Lambda does not start with finding a host to install the Agent on. We need to know which signals come from AWS, which are generated inside the application runtime, and which component delivers data to Datadog. The Extension, SDK/Lambda Library, and Forwarder can appear in the same architecture yet perform different jobs.

This lesson focuses on standard Lambda Event Functions, using a lab function with known successful and failing invocations. Special compute/runtime modes—such as Managed Instances, Durable Functions, or newer Lambda types—must be checked against separate support documentation rather than applying every lifecycle assumption in this lesson.

## 1. Three Signal Layers in a Lambda Application

| Layer | Question | Typical Source |
|---|---|---|
| Platform/service | Is the function throttled, failing, or spiking in concurrency? | AWS Lambda/CloudWatch and AWS integration |
| Invocation/runtime | Which runs cold-started, how is memory used, how long did runtime take? | Lambda telemetry and enhanced metrics capabilities |
| Application | Which dependencies did the handler call, where did it error, which business operations ran? | Datadog SDK/Lambda Library and application logs |

A function having CloudWatch invocation metrics does not guarantee it has traces. Having application logs does not guarantee custom spans. Having a handler trace does not prove all surrounding queues, APIs, and databases are observed either.

Datadog provides paths for collecting CloudWatch metrics, enhanced metrics, and custom metrics for Lambda. Choose sources by question; do not sum metrics counting the same invocation population simply because they live in different namespaces. [Datadog AWS Lambda Metrics Documentation](https://docs.datadoghq.com/serverless/aws_lambda/metrics/).

A small observability contract should record function ARN, account/region, alias/version, `service`/`env`/`version`, metrics path, logs path, and runtime instrumentation method.

## 2. How Do SDK, Extension, and Forwarder Differ?

| Component | Where Does It Run? | Primary Role |
|---|---|---|
| Datadog SDK/Lambda Library | Inside the application runtime/package/compatible layer | Instruments handlers/libraries; creates traces/custom spans/custom metrics as supported |
| Datadog Lambda Extension | Same execution environment as the function | Receives/processes and sends telemetry from the Lambda environment to Datadog |
| Datadog Forwarder | A separate Lambda function | Receives configured AWS log/event sources and forwards data to Datadog |
| Datadog AWS integration | Cloud integration connection | Pulls CloudWatch metrics and configured metadata/permissions |

The SDK knows runtime context and application libraries. The Extension sits close to the invocation to receive and transport telemetry. The Forwarder lives outside the application Lambda's execution environment.

Do not use these three statements interchangeably:

```text
Added the Extension
Instrumented the application runtime
Configured a log subscription to the Forwarder
```

Each statement requires different evidence. Adding the Extension layer does not automatically prove a Python/Java/Node.js dependency emits spans.

## 3. Flow of Extension with SDK

```mermaid
flowchart LR
    H[Handler and application libraries] --> S[SDK or Datadog Lambda Library]
    S --> E[Datadog Lambda Extension]
    P[Lambda Telemetry API] --> E
    E --> D[Datadog metrics, logs, and traces]
    P --> C[CloudWatch per AWS configuration]
```

The Datadog Lambda Extension handles sending telemetry out of the execution environment, while the runtime-specific library collaborates to produce application data. Current documentation recommends the Extension for Lambda Serverless Monitoring. [Datadog Lambda Extension Documentation](https://docs.datadoghq.com/serverless/libraries_integrations/extension/).

Distinguish:

- Platform telemetry tells what happened to the Lambda environment/invocation.
- SDK instrumentation adds structural visibility inside the application.
- Successful transport does not guarantee instrumentation has sufficient coverage.

A function using libraries that are not auto-instrumented may still need custom spans for business logic. Conversely, creating spans for every line of code is not better; pick operation boundaries meaningful for investigation.

## 4. The Extension Uses the Lambda Lifecycle, Not a VM Agent

AWS external extensions run as separate processes in the execution environment and participate in init, invoke, and shutdown phases per supported mechanics. They share CPU, memory, ephemeral storage, and the execution role/security context with the function. [AWS Lambda Extensions API Documentation](https://docs.aws.amazon.com/lambda/latest/dg/runtimes-extensions-api.html).

Operational implications:

| Characteristic | What to Evaluate |
|---|---|
| Has startup/init | Cold-start behavior may change |
| Shares resources | Requires enough memory/CPU for both runtime and extension |
| Shares IAM role | Extension secret-read permissions belong to the function's role |
| Shares network path | Function VPC/egress settings affect telemetry |
| Uses flush/buffering | Time data reaches backend can differ from response time |

Do not install a Docker host Agent expecting `/proc`, Docker socket, and host networking inside Lambda. The Extension is packaged via a layer for ZIP deployments or included in a supported container image.

Also, do not assume every Lambda compute mode uses one invocation per environment or the same flush strategy. Check documentation for the actual mode/version when moving beyond standard lab Lambda functions.

## 5. Telemetry API and CloudWatch Are Not Mutually Exclusive

The AWS Telemetry API lets extensions subscribe to platform telemetry, function logs, and extension logs. Registering the extension does not turn off AWS sending logs/metrics to CloudWatch or traces to X-Ray when configured. [AWS Lambda Telemetry API Documentation](https://docs.aws.amazon.com/lambda/latest/dg/telemetry-api.html).

Thus, when using the Extension to send Lambda logs directly to Datadog, you still need to account for CloudWatch logging and existing subscriptions. “Not needing CloudWatch as an intermediate hop for this Datadog path” differs from “CloudWatch no longer stores logs.”

A duplicate-data scenario:

```text
Same application log
  → Extension → Datadog
  → CloudWatch subscription → Forwarder → Datadog
```

The two copies may differ in metadata or arrival time yet describe the same record. Do not treat them as two application errors just because a query returns two rows.

Pick one active path per log source when parallel collection has no clear purpose. Migrating paths requires verifying new data and checking duplicates before removing the old path.

## 6. The Forwarder Still Has a Role in the AWS Ecosystem

The Datadog Forwarder is a separate Lambda that receives CloudWatch/S3 logs and supported sources and forwards them to Datadog. For application Lambda telemetry, Datadog recommends the Extension; the Forwarder continues serving other AWS log sources and appropriate deployments. [Datadog Forwarder Documentation](https://docs.datadoghq.com/logs/guide/forwarder/).

Example architecture:

| Source | Chosen Path |
|---|---|
| Application Lambda logs/traces | SDK with Extension inside the function |
| API Gateway access logs | Configured cloud logging/Forwarder path |
| Service logs written to S3 | Trigger/delivery via appropriate Forwarder |
| CloudWatch Lambda service metrics | AWS integration |

You do not need to remove an account's entire Forwarder just because one function moved to the Extension. It may still serve other log groups or buckets.

The Forwarder must be deployed and wired with triggers/subscriptions to the right sources. An existing Forwarder stack with no feeding sources does not automatically collect all logs in the account.

When upgrading the Forwarder, check current version, architecture, template, and dependencies. Do not use a newer version's capabilities to assume an older Forwarder in the environment shares the same support.

## 7. Pick One Installation Path to Keep Configuration Sustainable

Datadog offers multiple ways to instrument Lambda, including tooling and runtime-specific IaC integrations. Pick an approach matching the function's management source so the next deployment does not overwrite enabled configuration. [Instrument AWS Lambda Applications Documentation](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/).

Before making changes, record:

```text
Function account/region/ARN and alias/version
Runtime, architecture, package type
Original handler or image command
Existing layers/extensions/tracers
Memory/timeout/concurrency settings
Execution role, network/VPC, and secret references
Current log path, including Forwarder subscriptions
IaC source or deployment pipeline
```

A direct change in the console can help iterate quickly on a lab function, but it must be brought back into the management source to persist. Conversely, never run a tool modifying all functions via a broad regex when the target is just one test function.

For layer ARNs, choose the right region, partition, architecture, and runtime support. Do not hardcode an ARN copied from another account/region and treat startup failures as application bugs.

## 8. Example Python Configuration Contract

The lab uses `app.py` with original handler `app.handler`. Using handler redirection supported by Python documentation, the final configuration looks like:

```yaml
Handler: datadog_lambda.handler.handler
Layers:
  - "<DATADOG_PYTHON_LIBRARY_LAYER_ARN>"
  - "<DATADOG_EXTENSION_LAYER_ARN>"
Environment:
  Variables:
    DD_LAMBDA_HANDLER: app.handler
    DD_SITE: "<DATADOG_SITE>"
    DD_API_KEY_SECRET_ARN: "<API_KEY_SECRET_ARN>"
    DD_TRACE_ENABLED: "true"
    DD_SERVERLESS_LOGS_ENABLED: "true"
    DD_ENV: lab
    DD_SERVICE: lambda-observability-lab
    DD_VERSION: "1.0"
```

This is a configuration fragment to merge, not a complete deployable template. Replace all placeholders and select matching versions/architecture before use. Secrets must follow the format required by this mechanism, and the role needs permission to read that secret. [Python Lambda Instrumentation Documentation](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/python/).

Inspect the two handlers separately:

| Handler | Role |
|---|---|
| `datadog_lambda.handler.handler` | Wrapper entry point under this installation method |
| `app.handler` in `DD_LAMBDA_HANDLER` | Actual application handler invoked by the wrapper |

Setting the wrapper without the package/layer can cause an import error before lab code runs. Renaming the original handler without updating the forwarding variable can also break the function.

For other runtimes, follow their respective guides; do not port the Python wrapper name to Java/Node.js/.NET. If wrapping in code instead of handler redirection, avoid double-wrapping unintentionally.

## 9. Lab Function Producing Known Evidence

Test code in `app.py`:

```python
import json
import time


def handler(event, context):
    event = event or {}
    mode = event.get("mode", "ok")

    print(json.dumps({
        "lab_marker": "lambda-observability-001",
        "lab_request_id": context.aws_request_id,
        "mode": mode,
        "stage": "handler_started"
    }))

    if mode == "slow":
        time.sleep(0.2)

    if mode == "error":
        raise RuntimeError("intentional_lambda_lab_error")

    return {
        "ok": True,
        "mode": mode,
        "request_id": context.aws_request_id
    }
```

The code only emits markers and simulated behavior; never log full events, authorization headers, or real payloads. `lab_request_id` is a lab field we chose, not a guarantee the parser automatically promotes it into a standard correlation field.

Three modes:

| Mode | Behavior Intentionally Triggered |
|---|---|
| `ok` | Handler returns success |
| `slow` | Adds a small sleep inside the handler |
| `error` | Raises a clearly named exception |

Sleep does not simulate all production latency types and does not demonstrate CPU pressure. It merely creates a known handler runtime duration for cross-checking.

Deploy the code using the lab's pipeline/IaC with the chosen instrumentation configuration. Never replace a production handler with this test code.

## 10. Invoke the Right Function/Version and Read Results

Before testing, verify AWS caller identity and region against the lab environment. Target a specific function/alias to avoid accidentally invoking a production-serving version.

AWS CLI v2 example, replacing placeholders:

```bash
aws lambda invoke \
  --region <AWS_REGION> \
  --function-name <LAB_FUNCTION_NAME_OR_ARN> \
  --cli-binary-format raw-in-base64-out \
  --payload '{"mode":"ok"}' \
  ok-response.json
```

Repeat deliberately with `slow` and `error`, using different response filenames to preserve evidence. The invoke command executes the function; only use a test function that does not modify real data.

Synchronous invocation returns invoke API metadata alongside the function response. An accepted API call does not prove the handler succeeded; inspect both the function error indicator and the response payload. [AWS Synchronous Invocation Documentation](https://docs.aws.amazon.com/lambda/latest/dg/invocation-sync.html).

Record:

```text
Invocation timestamp and time zone
Function ARN/qualifier and executed version
Mode sent
Request ID if present in response/logs
Handler outcome or intentional error
Deployed instrumentation revision
```

A response object containing an application-convention HTTP `statusCode` field does not automatically carry the same meaning as a Lambda function error. Separate API gateway/client response layers from runtime exceptions/outcomes.

## 11. Verify Across Three Telemetry Types

In Datadog, select the right organization/site and a timeframe after deployment/invocation. Narrow down using `service`/`env`/`version` and the actual function/account/region.

| Signal | Minimum Evidence |
|---|---|
| Metrics | New invocation/resource/runtime signal for the right function |
| Logs | Locate marker `lambda-observability-001` for the exact test run |
| Traces | Trace/span of handler or request per supported instrumentation |
| Error | Error-mode invocation tied to intentional error in matching data |
| Identity | Version/alias/account/region not mixed with another function |

Do not demand every invocation become a retained and searchable trace; sampling/retention and configuration affect queryable data. Conversely, an incrementing invocation metric does not prove the SDK loaded.

Check exact timestamps. A function showing historical data from an older instrumentation attempt does not prove the new configuration works.

If only logs arrive, check SDK/handler/tracing first. If traces are created yet submission fails, check Extension/site/network. If AWS metrics exist while all direct telemetry is missing, check execution-environment instrumentation and egress paths first.

## 12. CloudWatch Metrics and Enhanced Metrics Must Not Be Double-Counted

Suppose a batch of 100 invocations is observed by both CloudWatch and enhanced metrics. Total work remains 100 invocations under that definition, not 200.

| Source | What to Reconcile |
|---|---|
| AWS Lambda/CloudWatch | Service metric definition, dimensions, period/statistic, and latency |
| `aws.lambda.enhanced.*` | Metric type/aggregation, runtime metadata, and update timing |
| Custom business metric | Recording point in code, business unit, and tags |

AWS distinguishes invocations, function errors, and throttles; a throttled invocation request does not enter the denominator like an invocation whose handler ran. Error rates must have matching numerator/denominator semantics. [AWS Lambda Metric Types Documentation](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-types.html).

Do not compute an error rate with a numerator from enhanced metrics and a denominator from CloudWatch over a short window without assessing alignment/coverage. Sharing a namespace is insufficient if dimensions/function versions differ.

A business job may retry across multiple invocations; Lambda invocation counts differ from unique orders or finally completed messages. Emit custom metrics for business questions rather than renaming infrastructure metrics to mask differences.

## 13. Cold Starts and Overhead Require Multiple Time Milestones

Separate quantities:

```text
Client/end-to-end latency
Runtime/handler duration
Initialization/cold-start components
Post-runtime extension work
Billed duration and related resources
```

A synchronous response may return before the external extension finishes its work. However, the extension still shares resources and adds init overhead, so you cannot conclude instrumentation can never affect latency or resource usage.

Datadog provides metrics such as `aws.lambda.enhanced.runtime_duration` and `aws.lambda.enhanced.post_runtime_duration` to separate perspectives per provided definitions. Check actual units before comparing; do not assume every metric containing “duration” uses milliseconds.

Do not sum every available duration metric to produce end-to-end latency. Some phases overlap or measure different scopes; client/network/upstream time also sits outside the handler.

A useful comparison holds app code, traffic, memory, and version constant, recording both cold and warm samples. A single post-deploy invocation cannot represent workload p95.

Do not assert the second call definitely reuses the same environment. Scaling, lifecycle, and concurrency settings govern actual environments; use cold-start/initialization metadata to classify evidence.

## 14. Flush and Delayed Data Differ from Application Errors

Telemetry must be flushed out of the environment under specific lifecycle and buffering conditions. Extension versions/compute modes can alter flush strategy; follow version-matched docs instead of copying an old variable and assuming identical behavior.

Situations to examine:

| Observation | What to Check |
|---|---|
| Response returned but data not yet visible | Flush/ingest latency, timeframe, and site |
| Only the tail of an invocation is missing | Timeout/shutdown, buffers, and send errors |
| Low-traffic function has different latency than busy function | Flush behavior under workload/configuration |
| Enhanced metrics present without app spans | SDK/instrumentation support and sampling |
| Logs show Extension exceptions | Separate collector errors from handler errors |

Do not add long sleeps inside handlers just to give tracing “time to send” when using supported Lambda mechanisms. First verify lifecycle settings and diagnostics for the deployed version.

Nor does a successful invocation response guarantee telemetry can never be lost. Pipeline continuity must be verified via fresh data and collector errors.

## 15. Correlation Needs Proper Invocation and Trace Context

Identifiers play different roles:

| Identifier | What Does It Connect? |
|---|---|
| Function ARN/name | Function resource |
| Alias/executed version | Revision/traffic routing |
| AWS Lambda request ID | One specific invocation |
| Trace ID/span ID | Operation chain in distributed tracing |
| Business/message ID | Business item or event processed by the application |

A request ID is not automatically a trace ID. A distributed trace may span upstream/downstream callers, and one business event may spawn multiple invocations via retries.

Datadog correlates Lambda logs and traces depending on the Extension/Forwarder path and runtime/logger. Verify actually parsed fields rather than just finding two records sharing a service name. [Lambda Log Collection and Correlation Documentation](https://docs.datadoghq.com/serverless/aws_lambda/logs/).

In the lab, use request ID and timestamp to locate the exact invocation, then open its linked trace if present. If a log marker appears twice, verify the route before calling it an application retry.

Keep request IDs in appropriate logs/traces; do not attach each request ID as a tag on a long-lived custom metric. That inflates series counts without helping workload aggregation.

## 16. Extension IAM and Networking Differ from Forwarder

The Extension uses the application function's execution role/security context. The Forwarder has its own Lambda execution role and triggers. The AWS integration has its own cloud-reading role. These three identities are not interchangeable.

| Path | Permissions/Connectivity to Review |
|---|---|
| Function/Extension reading API-key secret | Secret ARN, `GetSecretValue`, and KMS permissions if applicable |
| Extension sending to Datadog | Site, DNS, TLS, proxy/egress/VPC routing |
| CloudWatch/S3 sending to Forwarder | Subscription/trigger/invoke permissions and source setup |
| Forwarder sending to Datadog | Forwarder credential, endpoint, and network |
| AWS integration reading service metrics | Role trust/policies and cloud scope |

Do not grant read access to all secrets just to conveniently configure one API key. Nor should you put an application key into the runtime if the goal is solely sending telemetry.

A Lambda inside a VPC does not automatically have outbound routes to all external endpoints. Check routes and NAT/private networking options for your environment, verifying both the secret path and telemetry path. A successful image/code deploy does not prove those two paths work.

When logs pass through the Forwarder, a send failure on the Forwarder can cause many application functions to lose logs in Datadog even while every handler runs normally.

## 17. Migrating from Forwarder to Extension Source by Source

Plan for a lab or canary function:

```text
Document current collection paths and list of subscriptions/triggers
Save handler/layers/env configuration before changing
Select compatible library/Extension versions
Deploy on one test function/alias
Prove new metrics/logs/traces from the Extension path
Check duplicate records if the Forwarder still serves the same log group
Switch or remove the exact unneeded subscription
Keep the Forwarder for other sources that still depend on it
```

Datadog describes the Extension as the recommended path for Lambda telemetry while the Forwarder still serves other AWS service logs. [Extension Migration Considerations Guide](https://docs.datadoghq.com/serverless/guide/extension_motivation/).

Do not disable the entire Forwarder upfront and then see which functions lack instrumentation. A migration can progress by function/alias group while tracking coverage per group.

When rolling back, restore handler/library/layers/environment and log routes together per dependencies. Removing the library while leaving the wrapper handler causes startup errors; re-enabling the Forwarder without turning off duplicate log paths leaves state ambiguous.

## 18. Sampling, Payloads, and Collection Cost Must Be Intentional

More observability does not mean capturing every payload and keeping every trace. A Lambda event may contain customer data, tokens, or message bodies that should not be shipped verbatim just to test correlation.

Decisions to document:

| Choice | Question |
|---|---|
| Trace sampling/retention | What workload representation is needed and how are errors retained? |
| Log route/filters | Which records aid investigation, and are paths duplicated? |
| Payload capture | Are specific fields needed and permitted to collect? |
| Custom metric tags | Are dimensions stable, or per-request varying IDs? |
| Memory/timeout | Sufficient for runtime and collector under varying load? |
| Layer/SDK/Extension versions | Is there an upgrade and overhead-testing plan? |

Measure observed usage/startup/duration after instrumenting before scaling out. Do not mechanically reduce memory to offset overhead; CPU allocation and execution speed also change with Lambda memory settings.

For batch/async functions, interpret retries and partial failures by source semantics. An error spike may reflect repeated attempts on the same business event rather than that many distinct customers.

## 19. Diagnosing by Responsible Component

| Symptom | First Check |
|---|---|
| Import error before handler runs | Library/layer/runtime and wrapper handler |
| Extension fails to initialize | Layer/image architecture, version, and startup diagnostics |
| Logs present, no traces | SDK loaded, handler wrapping, tracing config, and request |
| Traces created, fail to send | Extension credential/site/network |
| Only CloudWatch metrics appear | Cloud integration running; runtime instrumentation may not be active |
| Duplicate logs in Datadog | Extension and Forwarder on same log group/source |
| Many functions lose forwarded logs simultaneously | Forwarder errors/throttles/credential/trigger path |
| Duration increases after instrumenting | Separate init/runtime/post-runtime/client latency and resource usage |
| Error-mode failure missing expected metric | Same function/version/time, aggregation, and metric source |
| Request ID matches, no trace retained | Sampling/retention/instrumentation coverage |
| Layer update has no effect on test alias | Published version/alias routing and actually invoked config |
| Rollback causes handler import failure | Wrapper and library must be reverted together |

Read application logs, Extension diagnostics, and Forwarder status if used. A handler exception differs from a telemetry pipeline auth error.

Do not increase timeouts or widen IAM as a first reflex. Identify whether failure happens during import, invoke, flush, trigger, or backend query, then fix the exact hop.

## 20. Complete Lab Exercise

The lab covers four milestones:

1. Confirm lab function configuration: runtime/architecture, original handler, SDK/library, Extension, and log route.
2. Invoke `ok`, `slow`, and `error`, recording timestamps, request IDs, executed version, and responses.
3. Locate the new metric, log marker, and corresponding trace per capabilities/sampling; explain anything still missing.
4. Confirm no duplicate log collection via the Forwarder, and record overhead/limits and rollback steps.

A short lab report should include:

```text
Function account/region/ARN and alias/version
Datadog service/env/version/site
Library/SDK and Extension versions
Active log path
Results of the three invoke modes
New metric + log + trace evidence
How to distinguish handler errors from pipeline errors
Sampling/retention limits and unverified items
```

Clean up lab functions/resources via the management source when finished, keeping shared Forwarders/subscriptions still needed elsewhere. Do not delete all layers or production log groups to wrap up the lab.

You achieve the objective when you can explain what application context the SDK generates, what the Extension receives and sends inside the execution environment, and which external sources the Forwarder still serves. From there, any missing data or duplicate record has a specific verification path rather than being lumped into “Datadog Lambda is broken.”