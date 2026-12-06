# Distinguishing Function Versions, Invocation Points, and Platform Routing Mechanisms

> **Chapter:** Serverless Deployment  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** distinguishing immutable function versions from aliases/revisions/slots, HTTP and event-driven invocation points, and platform-specific routing mechanisms; designing Recreate, Rolling Update, Blue-Green, and Canary for serverless; observing, checking compatibility, and rolling back at the right layer.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between function code version, deployment revision, alias, stage, slot, and function invocation endpoint.
2. Identify whether a request enters a function via API Gateway, Function URL, queue, stream, scheduler, event bus, or workflow.
3. Explain which layer performs traffic routing and which layer orchestrates the rollout.
4. Compare how AWS Lambda, Google Cloud Run/Functions, and Azure Functions identify and shift traffic at a conceptual level.
5. Choose an appropriate mechanism for Recreate, Rolling Update, Blue-Green, and Canary.
6. Design test routes, health checks, metrics, and business gates for a new function.
7. Verify event schemas, idempotency, retries, concurrency, and side effects before shifting traffic.
8. Roll back an alias, route, revision, or slot appropriately using the platform's mechanism.
9. Recognize why changing a function version does not automatically update every trigger or endpoint.

## 2. Why Do We Need to Distinguish Version, Invocation Point, and Routing?

In a serverless architecture, a function can be invoked from many places: an HTTP API, function URL, queue, stream, scheduler, event bus, or workflow. The same function can have multiple existing versions; each version can be invoked directly or through an alias, stage, route, or slot.

If operators only look at the function name, they may not know which version is receiving requests. One endpoint might invoke the production alias, while another event source mapping points directly to a specific version. Changing the alias in that case only shifts part of the traffic.

Three layers must be separated:

| Layer | Question | Example |
|---|---|---|
| **Function version/revision** | Which specific code and deployment configuration build is it? | Lambda version 42, Cloud Run revision, package build |
| **Invocation point** | Which component invokes the function and at what address? | API Gateway route, Function URL, SQS mapping, EventBridge rule |
| **Routing mechanism** | Which version receives the distributed request/event? | Lambda alias weight, Gateway route weight, Cloud Run traffic split, slot routing |

General diagram:

```text
Client / Event producer
        |
        v
Invocation point
(API route / Function URL / Queue / Event bus)
        |
        v
Routing mechanism
(Alias / Stage / Revision split / Slot)
        |
        +---------------------+
        |                     |
        v                     v
  Function version A    Function version B
        |                     |
        +----------+----------+
                   |
                   v
       Logs / Metrics / Traces
                   |
                   v
       Promote / Pause / Rollback
```

A function version is the execution target. An invocation point is the entry point. A routing mechanism decides which version receives the invocation. The three concepts are related but not interchangeable.

## 3. Function Version and Deployment Revision

### 3.1. Immutable Versions

Many platforms allow creating a deployment version with its own identifier after building or publishing. A published version is typically treated as immutable: to change code or configuration belonging to that snapshot, a new version must be created.

Examples of identifiers:

- AWS Lambda: versions are published with incrementing numbers; `$LATEST` is an updatable state.
- Google Cloud Run: each deployment creates a new revision of the service.
- Google Cloud Functions: how revisions and traffic are managed depends on the product generation and deployment model; for Gen 2, the runtime is based on Cloud Run, so you need to check the traffic management capabilities of the corresponding resource.
- Azure Functions: a deployment package/function app can be released via deployment slots or pipeline versioning mechanisms; the model is not identical to Lambda aliases.

A release record should record the function name, version/revision, artifact digest, config version, runtime, region, triggers, and release timestamp.

### 3.2. Why You Should Not Use a Mutable Pointer as Version Evidence

A name such as `latest`, `prod`, or `current` can point to different targets over time. It is convenient for routing, but it does not precisely identify an artifact.

You should store all of the following:

- Immutable artifact digest or package version.
- Function version/revision ID.
- Which version the alias/stage/slot currently points to.
- Config/secret references.
- Event source mappings and route integrations.
- Release ID and source commit.

When investigating an incident, you must be able to answer which code a specific request executed. Storing only the alias name is insufficient because the alias may have been updated after the request occurred.

### 3.3. Code Version Does Not Equal the Entire Runtime State

A function version does not necessarily package everything an invocation depends on:

- Secrets and credentials may be fetched dynamically from a secret manager.
- Database schemas and data live outside the function package.
- IAM roles/policies can change independently.
- API Gateway routes, event source mappings, and schedules are separate resources.
- Environment variables, layers/extensions, runtime, timeout, and memory have different snapshot semantics depending on the platform.
- Concurrency limits, retry policies, DLQs, and network configurations may be managed on other resources.

Therefore, reproducing a release requires storing both the function version and its associated configuration and triggers.

## 4. How Do Alias, Stage, Revision, and Slot Differ?

Platforms use different terminology. They should not be treated as the exact same feature.

| Concept | Common Meaning | Role |
|---|---|---|
| Function alias | A stable name pointing to one or more function versions | Decouples logical endpoint from a specific version; may support weighted routing |
| API stage | An environment or API deployment snapshot such as dev/staging/prod | Manages API configuration, endpoints, and stage settings; not automatically synonymous with function version |
| Cloud Run revision | A deployment snapshot of a service | Can receive a percentage of the service's traffic |
| Deployment slot | A parallel deployment environment of an app/function app | Test, warm-up, swap, or route a portion of traffic depending on the platform/plan |
| Route/integration | Configuration connecting an invocation point to a backend | Selects the target function, alias, revision, or slot |
| Event source mapping | Configuration that reads events from a queue/stream and invokes a function | Controls batching, concurrency, filtering, retries, and target function |

### 4.1. Alias

An alias typically creates a stable name such as `production` pointing to a specific version. Clients can invoke the alias ARN instead of having to update the version number everywhere.

If the platform supports weighted routing, an alias can distribute invocations between a primary version and a secondary version by percentage. An alias is still a routing pointer; it is not a new code version.

### 4.2. Stage

An API stage typically represents an environment or deployment state of API Gateway. A stage can have its own endpoint, stage variables, logging, and throttling. A stage may integrate with a specific function alias, but changing an API stage and changing a Lambda alias are two different operations.

For example: the `prod` stage still exists, while its integration URI is updated from alias `v1` to alias `v2`. Conversely, the API stage still points to the `production` alias, while that alias is switched from version 41 to 42. The two approaches have different blast radii and audit trails.

### 4.3. Revision

A Cloud Run revision is a deployment of a service. A service can split traffic across multiple revisions. This mechanism is close to service-level version routing, but revisions must still be distinguished from the URL/service endpoint and IAM policy.

### 4.4. Slot

Deployment slots allow parallel deployment environments. Slot swaps or traffic routing can shift requests between a production slot and a staging slot. Specific capabilities, traffic percentage support, and hosting plan support must be verified for the platform in use.

## 5. Invocation Point: Where Do Requests Enter the Function?

A function can have multiple invocation types. Each type has its own semantics for retries, timeouts, authentication, ordering, and traffic routing.

### 5.1. HTTP API or API Gateway

Clients call a URL/route. The gateway can perform:

- TLS termination.
- Authentication/authorization.
- Request validation and transformation.
- Throttling/rate limiting.
- Routing by host, path, method, or header.
- Integration to a function or alias.
- Logging and tracing at the gateway layer.

You need to identify which route invokes which alias/version. Testing the function directly does not prove that the API Gateway integration, authorizer, mapping template, or timeout is configured correctly.

### 5.2. Function URL or Direct HTTP Endpoint

Some platforms provide a URL to invoke a function/service directly. This endpoint may be attached to a function, alias, or revision depending on the provider. Check:

- Which target the endpoint is pointing to.
- Authentication mode and IAM/public access.
- CORS, throttling, and timeout.
- Whether traffic splitting is supported or requires going through another routing layer.
- Whether the endpoint remains stable when publishing a new version.

Do not assume a URL always invokes the latest version or always invokes the production alias.

### 5.3. Queues and Streams

For example, SQS, Pub/Sub, Kafka, or stream triggers. An event source mapping/trigger reads messages and invokes the function in batches or per event.

Important factors:

- Batch size and batching window.
- Concurrency/parallelization.
- Retries and visibility timeout.
- Partial batch response.
- Ordering and partition key.
- Dead-letter queue or retry topic.
- Backpressure and backlog.
- Idempotency when events are redelivered.

Traffic splitting for a queue is not like HTTP request splitting. If two versions process the same queue simultaneously, they may handle different messages based on concurrency, batching, and partitioning. You must ensure both versions understand the event schema and produce compatible side effects.

### 5.4. Event Bus and Scheduler

An event bus such as EventBridge or a scheduler can target a function, alias, or another integration depending on the platform. Check the target ARN/URI and permissions. A rule may continue invoking the old function even if the API route has already been switched to a new alias.

### 5.5. Workflow/Orchestration

Step Functions, Durable Functions, or a workflow engine can invoke functions at each step. A running workflow execution may retain its definition/version or invoke the target configured at execution time depending on the platform. When deploying, inspect the workflow definition, function targets, and in-flight executions.

### 5.6. Direct Invocation from Another Service

A service can invoke a function using an SDK or cloud API. The invocation target may be a function name, a version-qualified ARN, or an alias ARN. Search code and configuration to identify the target; changing API Gateway does not affect this direct invocation path.

## 6. Platform-Specific Routing: Reading the Right Resource

### 6.1. AWS Lambda

Common model:

- `$LATEST`: code/configuration currently being edited, mutable.
- Published version: snapshot with a numeric identifier.
- Alias: pointer to a version; can additionally configure a weighted version.
- Invocation ARN: can invoke a function, version, or alias.
- API Gateway integration: must point to the correct ARN.
- Event source mapping: has its own target function ARN/qualified ARN and batch/concurrency/retry configuration.

An alias can keep the invocation ARN stable while switching the version behind it. However, you must verify whether every invocation point actually calls that alias or pins a version or `$LATEST` directly.

Illustrative example:

```text
checkout-function:$LATEST
       |
       +-- publish --> version 41 (immutable)
       |
       +-- publish --> version 42 (immutable)

alias "production" ---> version 41
                    \-> additional weight to version 42
```

If the `production` alias points to version 41 and configures version 42 with a 10% weight, invocations to the alias are distributed according to the alias's routing config. Clients calling version 41 directly will not go through this weight.

### 6.2. Google Cloud Run and Cloud Functions

A Cloud Run service can have multiple revisions. The service endpoint can distribute traffic across revisions according to the traffic allocation configuration. A revision receives its own deployment configuration and has a clear identifier.

Distinguish between:

- Service URL or custom domain.
- Revision name.
- Traffic allocation between revisions.
- Tag/URL dedicated to a specific revision if configured.
- IAM invoker and ingress settings.

For Cloud Functions, especially across different product generations, revision and traffic management may differ from a direct Cloud Run service. Verify the resource and traffic-splitting capabilities of the product and region in use before designing a Canary.

### 6.3. Azure Functions

Azure Functions are commonly deployed in a Function App. Deployment slots on supported hosting plans can be used to deploy, warm up, and swap between slots. A slot is an app deployment environment, not a function version alias equivalent to Lambda.

Verify:

- Whether the hosting plan supports the required slot/traffic routing.
- Which app settings and connection strings are marked slot-sticky.
- Whether triggers/listeners run on both slots.
- Whether queue/timer triggers could cause duplicate processing while both slots are active.
- How swapping affects hostnames, settings, and warm-up.
- Whether traffic can be routed back to the old slot after a swap.

For event-driven functions, trigger ownership must be managed so two slots do not unintentionally consume from the same event source simultaneously.

### 6.4. Conceptual Comparison Table

| Platform | Deployment Identifier | Common Pointer/Routing | Invocation Point |
|---|---|---|---|
| AWS Lambda | Published function version | Alias and weighted alias routing | API Gateway, Function URL, SDK, event source mapping |
| Google Cloud Run | Service revision | Service traffic allocation, revision tags/URL | HTTPS service URL, Gateway/LB, event integration |
| Google Cloud Functions | Function deployment/revision by generation | Traffic mechanism depending on generation/integration | HTTP trigger, event trigger, Eventarc |
| Azure Functions | Function App package/deployment | Deployment slots/swap/traffic routing depending on plan | HTTP trigger, Event Grid, queue, timer, workflow |

This table describes the conceptual model. Resource names, features, and limits depend on the service version, region, hosting plan, and deployed controller/integration.

## 7. Traffic Routing: Invocation Percentage Does Not Equal User Percentage

When configuring a 10% Canary, determine 10% of what:

- 10% of HTTP requests.
- 10% of users/sessions.
- 10% of messages/events.
- 10% of partitions/shards.
- 10% of workflow executions.
- 10% of invocation attempts including retries.

A router may select a backend randomly per request. In that case, a single user can hit both Stable and Candidate within the same session. If the application holds state in memory or versions have incompatible logic, this causes hard-to-reproduce bugs.

### 7.1. Request-Based Routing

An HTTP Gateway can distribute traffic by weight, header, cookie, or cohort. Check session affinity and how retries are routed. A 10% weight does not guarantee exactly 10% of unique users over a short window.

### 7.2. Event-Based Routing

For queues/streams, splitting may rely on consumer mappings, subscriptions, filters, or routing rules. Ensure messages are not processed twice unintentionally and both consumers do not compete improperly for the same partition/lease.

A safe strategy can be creating a separate queue/subscription for the Candidate and routing an event cohort to it, or running the Candidate consumer in shadow/read-only mode before executing real side effects.

### 7.3. Retries Affect Traffic Weight

If the Candidate fails and events are retried, the Candidate's invocation count can exceed the initial weight percentage. Do not read raw invocation ratios as original event ratios. Measure all of the following:

- Original event count.
- Invocation attempts.
- Retry count.
- Successful processing.
- DLQ count.
- Duplicate/idempotency outcomes.

### 7.4. Sticky Routing and Cohorts

For critical sessions or tenants, you can route deterministically by header/cookie/tenant cohort. When using cohorts, ensure data and authorization are not split incorrectly. Avoid using sensitive IDs as metric labels; you can use a cohort identifier with bounded cardinality.

## 8. Choosing a Release Strategy for Serverless

Recreate, Rolling Update, Blue-Green, and Canary still apply in serverless, but the implementation depends on platform routing.

### 8.1. Recreate

Recreate replaces the serving target with the new target at a single point in time. A brief disruption can occur if the endpoint, function package, or trigger is updated in a stop-then-start manner.

Appropriate when:

- Low-traffic internal workload or during a maintenance window.
- Brief disruption is acceptable.
- Two versions do not need to run in parallel.
- Triggers and configuration can be cut over simply.

Prepare endpoints, permissions, warm-up, secrets, event mappings, and health tests before cutover. A serverless platform may keep an endpoint stable while replacing code, but you should not assume every trigger and provider achieves zero downtime.

### 8.2. Rolling Update

Rolling Update gradually deploys instances/containers/workers or updates consumer groups. In serverless, a function package can be published as a new version and traffic shifted gradually via an alias/route. For queue consumers, rollout can happen through concurrency and mappings.

Appropriate when:

- Blast radius needs to be reduced incrementally.
- Old and new versions can run concurrently.
- Payloads, schemas, and side effects are mixed-version compatible.
- Metrics exist to separate versions.

Not all function platforms provide rolling percentages for function versions in the same way. Orchestration via aliases, routes, deployment slots, or event subscriptions may be needed.

### 8.3. Blue-Green

Blue-Green maintains two separate targets:

- Blue is the currently serving version.
- Green is the newly deployed and tested version.
- The router shifts all traffic from Blue to Green when gates pass.

For HTTP, two aliases/revisions/slots or two backends can coexist. For events, two separate subscriptions/mappings, filters, or targets may be needed; ownership must be managed so an event is not processed twice.

Blue-Green provides a clean cutover and a path to route back to Blue, but it requires resources for two environments and compatibility with shared data. Keeping Blue does not mean Green's side effects are automatically reversible.

### 8.4. Canary

Canary sends a portion of traffic/invocations to the Candidate before increasing gradually.

Example steps of 1%, 5%, 10%, 25%, 50%, 100% are illustrative; steps and observation windows must be based on traffic, SLOs, and risk level.

Requires:

- A router supporting traffic splitting or a cohort mechanism.
- Metrics distinguishing Stable/Candidate.
- Minimum sample size and observation window.
- Error/latency gates.
- Business correctness gates.
- Idempotency and retry strategy for events.
- Clear abort/rollback target.

Canary is especially useful for changes to pricing, payment, authorization, or event-processing logic, though it does not eliminate risk when the Candidate writes to datastores or triggers external side effects.

## 9. Health Checks and Promotion Gates for Functions

Functions may not run continuously like traditional services. Health checks must be designed around invocations.

### 9.1. Checks Before Receiving Traffic

- Function version is published and invokable.
- Runtime, architecture, and layers/extensions are compatible.
- IAM roles and permissions to dependencies are correct.
- Environment config/secret versions are loaded.
- VPC/network/DNS/egress are working.
- Timeout, memory, concurrency, and quotas are appropriate.
- Cold start/warm-up is within limits.
- Test event payloads pass contract checks.

### 9.2. Smoke Testing the Right Invocation Point

Do not invoke only the function directly. Test through the real paths:

- API Gateway stage/route or Function URL.
- Queue/event source mapping.
- EventBridge/Eventarc rule.
- Scheduler.
- Workflow step.
- Custom domain, authorizer, and request mapping.

Smoke tests must confirm the right version using release metadata or traces. If you invoke the Candidate version directly while the production route still points to the old version, the test does not prove the cutover works.

### 9.3. Metric Gates

Monitor at a minimum:

- Invocation count by version/revision.
- Error/exception/throttle rate.
- Duration p50/p95/p99.
- Cold start/init duration.
- Concurrent executions and throttling.
- Retries, timeouts, DLQs, and queue age.
- Downstream dependency errors/latency.
- Business outcomes and correctness invariants.
- Cost per invocation/processed event.

A function can return HTTP 200 yet process data incorrectly. For payments/pricing/orders, business metrics such as duplicate transactions, amount mismatches, rejected events, or reconciliation differences are needed.

### 9.4. Evaluation Results

- **PASS:** sufficient samples, correct invocation target, health and business gates met; eligible for promotion.
- **FAIL:** hard invariant violated, error/latency exceeds thresholds, or confirmed regression caused by Candidate; abort/rollback.
- **INCONCLUSIVE:** insufficient samples, telemetry does not distinguish versions, trigger has not fired, or tests did not pass through the real invocation point; hold the current percentage and gather more evidence.

Do not promote automatically just because a timer expired if the result is still INCONCLUSIVE.

## 10. Event Compatibility and Side Effects

Serverless often processes events asynchronously, so rollback must consider events already received, retrying, and already processed.

### 10.1. Event Schema Compatibility

If the new version adds fields, changes data types, or changes semantics:

- Can the old consumer safely ignore new fields?
- Can the new consumer read old events?
- Do old and new producers share the same contract?
- Could an event retried after deployment be processed by the other version?
- Have the schema registry and contract tests been updated?

Prefer additive changes, schema versioning, and mixed-version support during the transition window.

### 10.2. Idempotency

Queues/events can be redelivered. Both Candidate and Stable may receive retries, or a workflow may re-invoke an already executed step.

Use an idempotency key per logical event/transaction, persist processed results, and design controllable side effects. Do not assume exactly-once execution merely because a queue or function platform advertises a specific delivery mode.

### 10.3. External Side Effects

An invocation can:

- Charge a payment.
- Send email/SMS/push notifications.
- Write to a database.
- Emit events to another topic.
- Call a partner webhook.
- Create files/objects.

Rolling back code does not undo completed side effects. Use outbox, idempotency, compensation, or business reconciliation. With Canary, avoid letting the Candidate write production data in a schema that Stable cannot read.

### 10.4. Queue Backlog and In-Flight Execution

When switching consumers:

- Inspect in-flight messages.
- Check visibility timeout and retry count.
- Identify batches that may be retried after the version changes.
- Maintain compatibility for old messages.
- Monitor age of oldest message and DLQ.
- Have a controlled plan to drain or disable the mapping.

Do not disable an event source mapping abruptly if doing so causes the backlog to breach SLAs or leaves workflows stranded.

## 11. AWS Lambda Example: Publishing Versions and Switching Aliases

Example workflow:

1. Deploy code/config to the function.
2. Run tests against the unpublished state.
3. Publish an immutable version.
4. Update the `production` alias.
5. If Canary is needed, configure additional weight to the secondary version.
6. Monitor metrics by executed version.
7. When PASS, point the alias completely to the new version.
8. When FAIL, point the alias back to the old version and verify event source mappings/API integrations.

Illustrative commands:

```bash
aws lambda publish-version \
  --function-name checkout-handler

aws lambda update-alias \
  --function-name checkout-handler \
  --name production \
  --function-version 41

aws lambda update-alias \
  --function-name checkout-handler \
  --name production \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{"42":0.1}}'
```

In this example, the primary alias still points to version 41 and 10% of invocations are routed to version 42 via the weighted alias configuration. When cutting over completely, update the primary version to 42 and remove the additional weight.

Commands must be adapted for your actual account, region, role, and version. Do not use illustrative version numbers in production.

### 11.1. Verifying Aliases and Invocation Targets

Before and after updating:

```bash
aws lambda get-alias \
  --function-name checkout-handler \
  --name production

aws lambda get-function-configuration \
  --function-name checkout-handler \
  --qualifier 41
```

Check other invocation points:

- API Gateway integration URI.
- Function URL association.
- Event source mapping target ARN.
- EventBridge targets.
- SDK/direct invokes in other services.
- Workflow definitions and scheduled jobs.

If a trigger invokes version 41 directly, switching the `production` alias does not change that trigger.

## 12. Example: HTTP API Invoking an Alias

An API Gateway integration can be configured to invoke an alias ARN instead of a version number or unqualified function ARN.

Model:

```text
POST /checkout
    |
    v
API Gateway stage: prod
    |
    v
Integration URI -> checkout-handler:production
    |
    v
Alias production
    |
    +--> version 41
    |
    +--> version 42 (weighted)
```

Key points:

- Stage `prod` is the API environment.
- Integration URI is the target function.
- Alias `production` is the routing pointer.
- Version 41/42 are function snapshots.
- API Gateway authorization, mappings, and throttling still need separate testing.

If a stage has a different integration from the test stage, you cannot infer that production invokes the right version from a direct invoke test.

## 13. Example: Event Source Mapping with a Queue

With a queue trigger, the mapping is a separate resource and can reference a function target. You must verify whether the mapping invokes a function ARN, alias ARN, or version-qualified ARN.

Fields to inspect depending on the provider:

- Batch size.
- Maximum batching window.
- Enabled/disabled state.
- Maximum concurrency.
- Scaling configuration.
- Partial batch response.
- Filter criteria.
- Retry/maximum record age.
- Destination/DLQ.
- Function target.

If the mapping invokes an alias, alias routing can act as an invocation distribution layer depending on platform capabilities. If the mapping pins a version, changing the alias has no effect on the mapping. Verify the actual ARN and test in a staging environment.

## 14. Example: Google Cloud Run Traffic Split

Cloud Run can deploy a new revision and distribute traffic at the service level. Conceptual model:

```text
checkout-service
    |
    +-- revision checkout-00041 (90%)
    |
    +-- revision checkout-00042 (10%)
```

A stable service URL can remain the invocation point while the service traffic allocation changes across revisions. Verify that the new revision receives traffic, request identity/IAM, ingress settings, startup health, min/max instances, and per-revision metrics.

Cloud Functions and Cloud Run have their own resource models; do not copy commands or assume Cloud Run's traffic split applies to every type of function trigger.

## 15. Example: Azure Functions Deployment Slots

A Function App can have a production slot and a staging slot when the hosting plan supports it. Conceptual workflow:

1. Deploy the new package to the staging slot.
2. Configure slot settings and secret references.
3. Warm up and run HTTP smoke tests on staging.
4. Verify trigger behavior to avoid both slots processing events unintentionally.
5. Swap staging with production or use traffic routing if supported.
6. Monitor invocations/errors/duration.
7. If errors occur, swap back or deploy the known-good package per the runbook.

Do not assume every trigger operates safely when two slots run concurrently. Timer, queue, and Event Hub triggers require checking host IDs, leases, singletons, and slot settings to avoid duplicate processing.

## 16. Rolling Back at the Right Layer

Serverless rollback requires identifying the failing layer and the layer controlling traffic.

| Failing Layer | Common Recovery Action | What Must Be Verified |
|---|---|---|
| Function code version | Switch alias/revision/slot back to known-good build | Version still exists and schema is compatible |
| API route/integration | Restore integration/route target | Stage, auth, mapping, and custom domain |
| Alias/traffic weight | Reset pointer/weight back to Stable | Whether triggers invoke the alias or pin a version |
| Event source mapping | Restore target/config or pause mapping | Backlog, in-flight events, retries/DLQ |
| Function config/secret | Restore compatible config/secret version | Process reloaded and credentials remain valid |
| Workflow/scheduler | Revert definition/target | Running executions and next scheduled run |
| Data/schema/side effect | Compensation, forward migration, or recovery | Cannot simply roll back code |

### 16.1. Rolling Back Alias/Revision

If the invocation point calls the `production` alias, you can point the alias back to the old version. With Cloud Run, you can adjust traffic allocation back to the old revision. With deployment slots, you can swap or route back to a known-good slot if configuration and hosting plan allow.

Verify that routes actually use that pointer. Direct invocations using a version ARN do not automatically follow the alias.

### 16.2. Rolling Back an Event Consumer

For queues/streams, rolling back a version can cause partially processed messages to be retried. Check:

- Batch failures and partial batch responses.
- Checkpoints/offsets/sequences.
- Visibility timeout and retry policy.
- DLQ and poison messages.
- Idempotency records.
- Schemas of emitted messages.

Do not purge a queue backlog just to clean up dashboards. Retain messages and handle them according to a recovery plan.

### 16.3. Roll-Forward When Data Is No Longer Compatible

If the Candidate has already emitted events or written data that the old version cannot read, rolling back code can make the system worse. You may need:

- To roll forward a fix.
- An adapter that reads both old and new schemas.
- To replay events once a compatible consumer is in place.
- Compensation for side effects.
- Reconciliation to repair business data.

Decisions must be based on actual data and side effects, not solely on deployment status.

## 17. Runbook: Canary Function Causes Errors After Increasing Traffic

**Context:** `checkout-handler` version 42 was given 10% traffic via the `production` alias. After increasing the weight, the error rate rose and some events were processed twice. Version 41 is the known-good build.

### Phase A — Contain Blast Radius

1. Pause weight increases.
2. Record release ID, alias config, function version, and invocation sources.
3. Determine whether errors occur in HTTP, queue, or both.
4. Distinguish Candidate errors from shared dependency issues.
5. Save metrics, traces, event IDs, and retry counts.

### Phase B — Verify Targets

1. Check the `production` alias primary version and additional weight.
2. Check whether the API Gateway integration calls the alias.
3. Check whether the event source mapping calls the alias or pins a version.
4. Check Function URL, EventBridge, and direct SDK invocations.
5. Check what data or side effects the Candidate has already written or emitted.

### Phase C — Roll Back Routing

1. Reset the alias weight back to version 41 or the previous routing configuration.
2. If separate routes exist, switch API integrations back to the known-good alias/target.
3. For event mappings, pause/change targets per the appropriate runbook if needed.
4. Verify that new requests/invocations no longer reach version 42.
5. Do not delete retrying events or messages in the DLQ.

### Phase D — Verify Recovery

1. Run HTTP smoke tests through the controlled API Gateway production route.
2. Send safe test events through the right queue/topic.
3. Check errors/duration/throttles and queue age.
4. Reconcile duplicate side effects using idempotency keys.
5. Verify metrics by version 41 and invocation source.
6. Close the incident only when business flows have recovered and a backlog handling plan is in place.

### Phase E — Postmortem

- Determine why the Candidate produced duplicates.
- Review retry and idempotency logic.
- Identify whether API and queue share a release pointer.
- Retain version 42 and release metadata for investigation.
- Fix contracts/tests and rehearse again before the next Canary.

## 18. Hands-On Exercise: Identifying Invocation Targets and Rolling Back at the Right Layer

**Context:** `checkout-handler` has versions 41 and 42. API Gateway stage `prod` invokes the `production` alias. An EventBridge rule invokes the alias, but an SQS event source mapping points directly to version 41. A Function URL is attached to another alias named `preview`. After switching the `production` alias to version 42, the HTTP API runs v42, while the queue consumer still runs v41.

### Tasks

1. Draw a diagram of the function versions, aliases, API stage, Function URL, and event source mapping.
2. Identify which invocation points call the `production` alias, the `preview` alias, and version 41 directly.
3. Explain why changing the `production` alias did not switch the SQS mapping to v42.
4. Create release records for v41/v42 including digest, config version, and schema compatibility.
5. Design separate smoke tests for API Gateway, Function URL, and SQS.
6. Configure a Canary weight for HTTP traffic and verify metrics by executed version.
7. Propose a rollout for the SQS consumer without duplicate message processing.
8. Check idempotency, retries, DLQ, and partial batch failure.
9. Simulate v42 writing a new event schema; evaluate the ability to roll back to v41.
10. Perform a rollback of the `production` alias to v41 and inspect every invocation point.
11. Identify which routes/triggers need to be changed independently.
12. Document the runbook and promotion criteria for the next release.

### Test Matrix

| Invocation Point | Configured Target | Version Receiving Invocations | How to Verify |
|---|---|---|---|
| API Gateway prod | `production` alias | Follows alias routing | Trace + executed version |
| EventBridge | `production` alias | Follows alias routing if target supports it | Event ID + version metric |
| SQS mapping | Version 41 directly | Version 41 | Mapping ARN + log version |
| Function URL preview | `preview` alias | Follows `preview` alias | HTTP response metadata |
| Direct SDK invoke | Function/version/alias called by code | Follows target ARN | Code/config search + trace |

### Self-Check Questions

1. **How do a function version and an alias differ?**  
   *A version is a deployment snapshot; an alias is a stable pointer that can point to a version and carry routing weights.*

2. **Does changing the `production` alias automatically switch every trigger?**  
   *No. Only invocation points calling that alias follow it; triggers pinning a version or another target must be updated separately.*

3. **Is the API `prod` stage a function version?**  
   *No. A stage manages the API environment/configuration; a stage's integration may point to an alias or target function.*

4. **Why is a 10% Canary not always equivalent to 10% of users?**  
   *The router may split by request or invocation; session affinity, retries, event partitions, and traffic mix make actual proportions differ.*

5. **Does rolling back function code undo payments or emitted events?**  
   *No. Completed side effects require separate idempotency, compensation, or reconciliation.*

6. **When should an event consumer not immediately revert to the old version after a rollback?**  
   *When new messages/data are no longer compatible or side effects need handling; an adapter, roll-forward, or recovery plan is needed.*

## 19. Pre-Release Checklist for Serverless

**Version and release record**

- [ ] Artifacts/packages are immutably identified.
- [ ] Function version/revision/slot is explicitly recorded.
- [ ] Which target each alias/stage/route points to is saved.
- [ ] Config, secret references, runtime, and permissions are versioned.
- [ ] Schema/API/event contracts are compatible with old versions.
- [ ] A release ID links artifacts, configs, and invocation sources.

**Invocation and routing**

- [ ] Complete inventory of APIs, Function URLs, queues, streams, event buses, schedulers, and workflows.
- [ ] Verified whether each target ARN/URI calls an alias, revision, or version directly.
- [ ] Verified that the router actually supports the required traffic split.
- [ ] Checked session affinity/cohort and event routing semantics.
- [ ] No direct invocations outside the inventory.
- [ ] Test route confirms the correct Candidate version.

**Health and observability**

- [ ] Health/smoke tests pass through the actual invocation point.
- [ ] Metrics distinguish version/revision/alias/route.
- [ ] Errors, duration, cold starts, throttles, and concurrency are tracked.
- [ ] Retries, DLQ, queue age, and duplicate metrics are tracked.
- [ ] Business correctness gates exist.
- [ ] Minimum sample size and observation window are defined.
- [ ] PASS/FAIL/INCONCLUSIVE states are defined.

**Promotion and rollback**

- [ ] Pause and traffic-increment steps follow policy.
- [ ] Stable version still exists and can be invoked.
- [ ] Alias/route/slot rollback has been tested.
- [ ] Event source mappings have a dedicated plan.
- [ ] Data/schema/side effects have a compensation or roll-forward plan.
- [ ] Owners and runbooks exist for each invocation point.
- [ ] Rollback has been rehearsed via the corresponding production endpoints.

**Conclusion:** safe serverless deployment requires distinguishing the function version from its invocation points and routing layer. The function version/revision determines the code executed; the invocation point determines where requests or events enter; the alias, stage, route, traffic allocation, or slot decides which target receives the invocation. Changing an alias does not automatically switch triggers calling a version directly, and rolling back code does not reverse completed events or side effects. Inventory every invocation point, pin immutable artifacts, verify routing and event compatibility, observe per version, and then promote or roll back.
