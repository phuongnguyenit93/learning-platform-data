# Evidence Collection Workflow Across Platform, Broker, Data Store, and Provider

When a service broker encounters an incident, a single error log line rarely suffices to explain what happened. The platform may have sent the request multiple times; the broker may have returned `202` and handed the operation to a worker; the database may have committed state while the provider had not yet finished; the provider may have created the resource while the response timed out on the way back. Looking at only one component makes it easy for operations teams to draw wrong conclusions, retry unsafely, or delete the wrong resource.

With the `SPRING_CLOUD_SERVICE_BROKER` module, diagnostics must correlate evidence on a single timeline across four layers: **the platform calling the broker**, **the broker and workers**, **the broker's data store**, and **the cloud provider or Kubernetes control plane**. The workflow must preserve evidence, record sources and timestamps, protect sensitive data, and only then form hypotheses. Evidence collection is an observational activity; never mutate instance, operation, quota, or resource state while verifying.

## 1. Goals of the Investigation Workflow

A thorough investigation should answer:

- What action did the user or platform perform, and for which service, plan, instance, and binding?
- When did the platform send the request, how many times, and what HTTP status/error did it receive?
- How did the broker receive, authenticate, validate, persist the operation, and respond?
- Was the operation claimed by a worker? Which worker processed it, on which attempt, and what was the last checkpoint?
- Did database transactions commit or roll back? Are any reservations, outbox events, or state transitions incomplete?
- Did the provider receive the command? Is there a provider request ID, async job ID, or resource ID?
- Does actual resource state match the desired state stored by the broker?
- Which evidence is confirmed fact, which is only hypothesis, and what data is still missing?

The outcome is not just a plausible-sounding cause. You need a timeline, an evidence inventory, relationships between IDs, impact scope, and confidence levels for conclusions.

## 2. Starting with Incident Scope and Time Window

Before querying logs, create a brief incident record:

| Field | Details to Record |
|---|---|
| Incident ID | Internal incident ID used throughout |
| Service | Relevant service ID and plan ID |
| Resource | Instance ID, binding ID, or operation ID if known |
| Tenant/scope | Tenant reference, provider account/project, and region; store only necessary identifiers |
| Operation | `PROVISION`, `UPDATE`, `DEPROVISION`, `BIND`, `UNBIND`, or other action |
| Time | Start/end window in UTC and original timezone if needed |
| Platform | Cloud Foundry, Kubernetes, or calling platform |
| Blast radius | One resource, one tenant, one provider region, or the entire broker |
| Investigator | Collector and verifier |

Choose a time window wide enough to cover the initial request, retries, async polling, worker attempts, and provider operations. For example, if a user reports an error at 10:20, search requests prior to that time and subsequent retries instead of pulling logs for only one minute.

Specify timezones explicitly. Normalize the timeline to UTC while retaining original timestamps and timezones in evidence records. Never assume all logs, databases, and providers share synchronized clocks.

## 3. Identifying Correlating Identifiers

An OSB request can traverse multiple processes and produce multiple IDs. Before querying deeply, build a correlation table:

| Identifier | Origin | Used to Find |
|---|---|---|
| Correlation/trace ID | Gateway or broker ingress | Logs and distributed traces across services |
| HTTP request ID | Platform, ingress, or broker | One specific HTTP call |
| Service instance ID | Platform request | Provision, update, deprovision, and last operation |
| Binding ID | Platform request | Create/unbind binding |
| Operation key/ID | Broker response/state store | Async workers and last operation polling |
| Worker ID/attempt | Worker runtime | Claims, leases, checkpoints, and retries |
| Provider request ID | Provider API response/header | Provider audit logs and support |
| Provider resource ID | Provider | Describe/list resource and audit events |
| Database transaction/reference | Data access layer or database | Commits, rollbacks, locks, and row history |

Not every platform sends a standard correlation ID on OSB requests. The broker should generate an internal request ID if missing, record any ID received from the gateway, and propagate trace context across internal services. Do not regenerate IDs at every layer and lose the link.

For async operations, the operation key is the critical link across the HTTP `202` response, workers, the operation store, and the `last_operation` endpoint. For provider calls, record the provider request ID alongside the operation ID in logs/state so you can query the provider with an exact reference.

## 4. Preserving Evidence Before Analysis

Logs may rotate, Pods may be rescheduled, messages may expire from retention, and provider audit events may be kept only for a limited window. When an incident opens:

1. Record the collection time window and scope.
2. Export needed logs/traces/metrics for that window.
3. Record source, query/filter, export timestamp, and collector.
4. Keep originals in restricted-access storage.
5. Produce redacted copies to share with analysts.
6. Record checksums if organizational policy requires proof of immutability.
7. Never edit originals to add notes; put notes in a separate incident record.

An evidence ledger can be structured as:

| Field | Example |
|---|---|
| `evidence_id` | `EV-0042` |
| `source` | `broker-worker` log |
| `query/window` | operation ID, UTC start/end |
| `collected_at` | Export timestamp |
| `collector` | Person or system collecting |
| `original_location` | Controlled storage repository |
| `checksum` | SHA-256 if policy requires |
| `redaction` | Redacted fields |
| `limitation` | Missing 3 minutes of logs due to retention or deleted Pod |

Never post raw logs, database dumps, or provider responses containing secrets in public chat channels. Use approved evidence repositories and share redacted copies on a need-to-know basis.

## 5. Collecting Evidence from the Platform

The platform is the best source to confirm caller intent and what the platform observed. Collect:

- Request method, endpoint, path, and query parameters.
- Send timestamp, client-side timeout, and retry count.
- `X-Broker-API-Version` header sent by the platform.
- HTTP status and response body received.
- Service ID, plan ID, instance ID, or binding ID.
- `accepts_incomplete` value if the operation supports async.
- Operation key received from a `202` response.
- `last_operation` poll calls and `succeeded`/`failed`/`in progress` outcomes.
- Platform events/audit records for create, update, delete, or bind.
- Platform request ID, task ID, or job ID if available.

Do not collect raw `Authorization` headers. When authentication verification is needed, record the auth mechanism, normalized principal/client identity, and authentication outcome; never store Basic credentials, bearer tokens, or secrets.

### Reading the Request Sequence

An async provision sequence might look like:

    10:00:00 Platform sends PUT service_instances/inst-42
    10:00:01 Broker returns 202 and operation key op-91
    10:00:02 Platform polls last_operation op-91
    10:00:04 Broker returns in progress
    10:00:20 Platform polls again
    10:00:21 Broker returns failed

If the platform only keeps the final response, you may miss that the broker properly returned `202` and the operation failed later. Collect the full request/response sequence, not just the first request or the final poll.

### Distinguishing Retries from New Operations

Compare instance ID, binding ID, normalized request payload, idempotency key if supported by the broker, and timestamps. Two requests sharing an instance ID with different payloads may be a new update or a conflict, not automatically a retry. Keep redacted payloads or fingerprints; never copy parameters containing passwords/tokens into incident reports.

## 6. Collecting Evidence from the Broker HTTP Layer

At the ingress and HTTP handlers, look for:

- Request ID/correlation ID, method, route, and timestamp.
- Authentication/authorization outcomes, without credentials.
- API version negotiation.
- Parse/validation outcomes.
- Normalized service ID, plan ID, instance ID, and binding ID.
- HTTP status, OSB error code, and processing duration.
- Normalized exception type and restricted-access internal stack trace.
- Response write/connection reset if the client disconnected.

With Spring Cloud Open Service Broker, inspect logs at request-handling layers, service interface implementations, application services, and exception/error mappers. If the framework returns `422 AsyncRequired`, `409 Conflict`, or `5xx`, determine which exception or domain condition triggered that mapping.

Never arbitrarily enable debug logging of full request bodies in production. Service broker parameters can contain database passwords, usernames, certificates, webhook secrets, or customer data. If temporary logging is needed, use an allowlist of fields, bounded duration, restricted access, and verify redaction beforehand.

## 7. Collecting Evidence from Workers and the Operation Pipeline

For asynchronous operations, pull logs and state by operation ID:

- Timestamp when the operation was created and committed.
- Which worker claimed the operation and the attempt number.
- Lease expiry/renewal, owner ID, and fencing token if applicable.
- Checkpoints before and after each critical step.
- Which action/resource reference the provider adapter was invoked with.
- Provider request ID and response classification.
- Retry count, next attempt time, and last normalized error.
- Terminal state and completion timestamp.
- Message ID, redelivery count, or consumer lag if using a message broker.

Illustrative worker timeline:

| Time | Event | Meaning |
|---|---|---|
| 10:00:01 | Operation `op-91` committed `PENDING` | Broker accepted async work |
| 10:00:02 | Worker `w-3` claims attempt 1 | Processing owner assigned |
| 10:00:05 | Provider create request `req-p7` | Provider received command |
| 10:00:35 | Worker times out before checkpoint | Unknown whether side effect completed |
| 10:01:10 | Worker `w-5` claims attempt 2 | Operation taken over |
| 10:01:12 | Adapter describes resource | Reconciles before retrying create |

A timeout after a provider call does not prove the provider failed to create the resource. Look up the provider request ID or inventory before concluding the operation failed. Also check whether the old worker kept running after lease expiration; a fencing token may explain why a checkpoint write was rejected.

## 8. Collecting Evidence from the Database

The database is the authoritative source for broker desired state, operation state, quota ledgers, and outbox. Use read-only queries exclusively during collection.

Records typically needing inspection:

- Service instance: ID, tenant reference, service/plan ID, lifecycle status, provider resource ID, version.
- Binding: binding ID, instance ID, status, redacted credential reference.
- Operation: operation ID, type, status, attempt, owner, lease, checkpoint, and timestamps.
- Quota account/reservation: limit, committed, reserved, operation reference, and reservation status.
- Outbox/inbox: event ID, operation ID, publish/consume status, and timestamps.
- Idempotency record: key fingerprint, request fingerprint, stored result reference, and expiry.
- Audit/state transition history if stored separately by the broker.

Illustrative query inside a read-only transaction:

~~~sql
BEGIN TRANSACTION READ ONLY;

SELECT instance_id, tenant_ref, service_id, plan_id,
       status, provider_resource_id, version, updated_at
FROM broker_service_instance
WHERE instance_id = :instance_id;

SELECT operation_id, operation_type, status, attempt,
       owner_id, lease_until, fencing_token,
       next_attempt_at, created_at, updated_at
FROM broker_operation
WHERE operation_id = :operation_id;

ROLLBACK;
~~~

Table/column names are illustrative, not mandatory Spring Cloud Open Service Broker schemas. Use your project's actual schema and a read-only account. If the database does not support the transaction syntax above, use the equivalent read-only mechanism prescribed by your DBA. Never run `UPDATE`, `DELETE`, manual unlocks, or quota edits during evidence collection.

### Points to Verify

- Was the instance created before the operation?
- Do the operation and outbox share the same transaction boundary?
- Is there an `ACTIVE` reservation? Which operation is it tied to?
- Are multiple active lifecycle operations present on the same instance?
- Do row versions or fencing tokens increment properly?
- Did transaction rollbacks, deadlocks, or lock timeouts occur?
- Was the outbox event published yet unprocessed by consumers, or never published?
- Does the idempotency record match the request fingerprint of the retry?

A database snapshot captures state at a single point in time. Record the timestamp and isolation semantics if comparing against provider inventory. Avoid full-table scans or heavy joins on the primary during peak hours; coordinate with your DBA and use a replica/read endpoint if available.

## 9. Collecting Evidence from the Provider

The provider is the source of truth for actual resource state and API call outcomes. Collect by provider account/project, region, resource ID, and operation/request ID:

- Provider audit events or activity logs.
- API request ID, job/operation ID, and status.
- Resource describe/get responses and timestamps.
- Inventory/list results with pagination and filters documented.
- Resource tags/labels/ownership metadata.
- IAM/authorization denials, quota exceeded, throttling, and rate limits.
- Network/connectivity errors, TLS failures, or DNS resolution evidence.
- Provider maintenance, incidents, or regional degradation during the relevant window.

Distinguish outcomes:

| Provider Result | Investigative Meaning |
|---|---|
| Accepted/in progress | Provider accepted the work but has no final outcome yet |
| Succeeded | Provider confirmed success; cross-check resource ID/state |
| Failed | Terminal error; capture error code and request reference |
| Timeout/connection reset | Unknown whether provider executed side effects |
| Not found | Resource may be gone; verify account, region, ID, and consistency |
| Access denied | Broker credentials/role/policy may lack permissions |
| Rate limited | Inspect `Retry-After`, concurrency, and retry policy |

Do not treat a timeout as proof the provider never received the request. Do not treat an inventory list missing a resource immediately after creation as proof creation failed; providers can exhibit eventual consistency. Inspect the resource directly by ID or provider operation reference if the API supports it.

## 10. Collecting Evidence from Kubernetes or Cloud Foundry

If the broker or provider adapter runs on Kubernetes, collect:

- Namespace, Deployment, ReplicaSet, Pod name, and Pod UID.
- Pod restart count, termination reason, exit code, and previous container logs.
- Events around the incident timestamp.
- Readiness/liveness probe failures.
- Resource pressure, `OOMKilled`, CPU throttling, and node conditions.
- Services, Ingresses, and NetworkPolicies related to the broker or worker.
- HPA/rollout history and Pod scale/replacement timestamps.

The commands below are read-only; replace placeholders with the appropriate namespace, Pod, and time window:

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --since=2h
kubectl logs <pod-name> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl rollout history deployment/<deployment-name> -n <namespace>
~~~

Do not put output containing environment variables or secret mounts into incident reports. Pod descriptions and events may contain internal images, nodes, volumes, or annotations; share only what is necessary.

With Cloud Foundry, collect app/process instances, route mappings, recent app logs, staging/crash events, health status, and platform request/audit references per operator permissions. Do not restart or restage apps just to see if the error clears before preserving necessary evidence.

## 11. Assembling the Timeline Across Four Layers

After collection, build a unified timeline. Each row must include UTC timestamp, source, correlation/operation ID, event, and evidence reference:

| UTC | Source | Correlating ID | Event | Evidence |
|---|---|---|---|---|
| 10:00:00.120 | Platform | request p-17, instance i-42 | Sends provision | EV-01 |
| 10:00:00.260 | Broker API | request b-91, instance i-42 | Auth and validation succeeded | EV-02 |
| 10:00:00.410 | Broker DB | operation o-55 | Committed operation and reservation | EV-03 |
| 10:00:00.700 | Broker worker | worker w-2, attempt 1 | Claimed operation | EV-04 |
| 10:00:01.050 | Provider | request pr-8 | Received resource creation command | EV-05 |
| 10:00:30.000 | Broker worker | worker w-2 | Timed out waiting for provider | EV-06 |
| 10:01:00.000 | Provider | request pr-8 | Resource became ACTIVE | EV-07 |

This example illustrates why concluding that provisioning failed from a worker timeout can be wrong: the provider completed afterward. The broker must reconcile the resource and finish the operation per its state machine.

If timestamps drift between systems, record the original timestamp, estimated offset, and confidence. Use request IDs/operation IDs to order events when clock skew makes timestamp ordering uncertain.

## 12. Analyzing Distributed Traces and Metrics

Traces show a request moving through ingress, application services, repositories, provider adapters, and workers. However, async workers typically run in a new trace after the HTTP request finishes. Propagate the operation ID and link trace context from events/outbox to the worker trace.

When reading traces:

- Find spans with error status and dependency names.
- Compare queue wait time against actual processing duration.
- Separate failures in broker code from failures in provider calls.
- Check retry spans and number of provider calls.
- Verify trace IDs are linked across async boundaries.
- Cross-check spans with logs and provider request IDs.

Metrics help pinpoint scope and start time:

- 4xx/5xx rates by endpoint and OSB error code.
- Provision/update/deprovision latency.
- Operation age, queue depth, retry counts, and stuck operations.
- Provider request latency, timeouts, throttling, and error rates.
- Database pool saturation, transaction duration, lock waits/deadlocks.
- Worker concurrency, restart counts, and lease expirations.
- Quota rejections, reservation age, and reconciliation findings.

Metrics are typically aggregated data and insufficient to identify a specific instance. Use metrics to bound the time window and blast radius, then use logs, traces, and state records to investigate an individual operation.

## 13. Distinguishing Errors at Each Layer

Certain symptoms provide initial direction:

| Symptom | Layer to Check First | Evidence to Confirm |
|---|---|---|
| Platform cannot connect to broker | DNS, route, ingress, TLS, network policy | Platform/gateway logs, ingress access logs, certificate events |
| 401/403 | Authentication/authorization | Principal, credential rotation, security decision logs |
| 400 or parse failure | Request schema/serialization | Redacted request, API version, validation result |
| `422 AsyncRequired` | Sync/async capability | `accepts_incomplete`, execution policy, response body |
| `409 Conflict` | Instance/operation state | Active operation, state version, idempotency fingerprint |
| 202 with no progress | Outbox, queue, worker, lease | Operation record, message status, worker logs |
| Worker timeout | Provider/network | Provider request ID, describe resource, timeout traces |
| 5xx from broker | Application/database/provider adapter | Exception mapping, transactions, dependency health |
| Unexpected quota exceeded | Quota ledger/reservations | Committed, reserved, adjustment history |
| Resource remains after deprovision | Provider cleanup/reconciliation | Provider inventory, delete jobs, ownership tags |

This is an initial triage order, not an automatic conclusion. For instance, a `409` can come from an idempotency fingerprint conflict or an active operation; read domain errors and state records to tell them apart.

## 14. Protecting Sensitive Data During Collection

Service brokers can handle sensitive credentials and parameters. Before exporting or sharing evidence:

- Strip `Authorization` headers, passwords, tokens, private keys, and secret values.
- Redact credentials in request/response bodies and provider payloads.
- Replace tenant/customer identifiers with pseudonymous references if real names are unnecessary.
- Never export the entire database; pull only relevant records and columns.
- Never put secrets on command lines, in shell history, or in tickets.
- Restrict evidence access by incident role.
- Record who viewed/exported evidence and retention limits per policy.
- Keep originals in secure storage; share only redacted copies.

Never delete or alter original logs to scrub data. If secrets are discovered in logs, preserve originals per incident process, restrict access, and escalate to your organization's secret-exposure/rotation procedure.

## 15. Separating Facts, Hypotheses, and Conclusions

In incident reports, label clearly:

- **Fact:** directly supported by evidence, e.g., database operation status was `RUNNING` at snapshot time.
- **Inference:** deduced from multiple facts, e.g., the worker may have lost its lease before writing a checkpoint.
- **Hypothesis:** a possibility requiring verification, e.g., the provider created the resource while the response was lost.
- **Unknown:** missing data, e.g., provider audit logs aged out of retention.

Example hypothesis table:

| Hypothesis | Supporting Evidence | Counter-Evidence / Missing Data | Status |
|---|---|---|---|
| Provider created resource while broker timed out | Provider request ID and `ACTIVE` resource | Missing adapter log after response | Verifying |
| Stale worker overwrote state | Lease expiry and incremented fencing token | Missing rejected-update log | Insufficient evidence |
| Quota held by orphaned reservation | Long-lived `ACTIVE` reservation, terminal operation | Not yet compared against provider actual state | Likely |

Do not state "provider error" as root cause if you have only observed a timeout. Clearly distinguish what is proven from what still needs provider support or DBA verification.

## 16. Step-by-Step Investigation Workflow

A runbook can proceed in this order:

1. **Open incident:** record scope, severity, time window, and investigators.
2. **Identify resources:** pinpoint relevant service/plan/instance/binding and operation.
3. **Build correlation map:** link platform request ID, broker request ID, operation ID, worker attempts, and provider request/resource IDs.
4. **Export platform evidence:** requests/responses, retries, polling, and platform events.
5. **Export broker evidence:** ingress, application, worker, exception mapping, traces, and metrics.
6. **Read state store:** instance, binding, operation, reservation, outbox, and idempotency records via read-only queries.
7. **Read provider evidence:** audit events, operation status, resource describe/inventory, and quota/rate limits.
8. **Assemble timeline:** normalize to UTC, noting clock skew and evidence references.
9. **Test hypotheses:** confirm or rule out each hypothesis using independent sources.
10. **Assess impact:** determine which resources/tenants were affected and whether any data or credentials were exposed.
11. **Propose actions:** specify owner, risks, preconditions, and post-action verification.
12. **Close incident:** archive evidence, root cause, contributing factors, remediation references, and lessons learned.

If the incident is still active, separate evidence collection from mitigation decisions. Authorized operators may need to apply mitigation separately, recording the exact timestamp and action so pre- and post-mitigation evidence remain distinct.

## 17. When to Escalate

Escalate to specialized teams when:

- Signs of unauthorized access, credential exposure, or cross-tenant data access appear.
- The provider reports a resource created/deleted yet broker state cannot reconcile.
- The database exhibits deadlocks, corruption, replication lag, or abnormal transactions.
- Multiple tenants/regions fail simultaneously, indicating a potential platform-wide incident.
- Provider audit/request IDs indicate control-plane or account quota errors.
- Orphan resources contain customer data or have unverifiable ownership.
- Evidence is missing due to retention or disrupted log pipelines.

An escalation package should include the incident ID, UTC time window, blast radius, pseudonymized service/plan/resource references, timeline, evidence IDs, relevant request/operation/provider IDs, tested hypotheses, and specific questions for the receiving team. Never send credentials or raw customer payloads.

## 18. Sample Evidence Checklist

Before concluding, verify the required items:

- [ ] Recorded incident ID, scope, and UTC time window.
- [ ] Identified service ID, plan ID, and instance/binding ID.
- [ ] Correlated platform requests with broker request/correlation IDs.
- [ ] Collected request/response statuses and retry history.
- [ ] If async, collected operation key, polling calls, and worker attempts.
- [ ] Collected broker application/worker logs and distributed traces.
- [ ] Read instance, binding, operation, reservation, and outbox state via read-only queries.
- [ ] Collected provider request IDs, audit events, and actual resource state.
- [ ] Inspected platform runtime/pod events if relevant.
- [ ] Documented clock skew, missing logs, and retention limitations.
- [ ] Redacted secrets and customer data in shared copies.
- [ ] Recorded evidence source, collector, `collected_at`, and checksums per policy.
- [ ] Separated facts, inferences, hypotheses, and unknowns.
- [ ] Evaluated impact scope and escalation requirements.

This checklist is an investigative tool, not a mandate to collect every source for every incident. Gather only data relevant to the symptoms, access permissions, and least-necessary principle.

## 19. Example: Provision Reports Timeout Yet Resource Already Exists

Suppose the platform reports provisioning instance `inst-42` timed out. Investigate by operation:

1. Platform logs show `PUT` provision was sent once and the client timed out after 30 seconds.
2. Broker ingress logs show the request passed authentication and validation.
3. Database has operation `op-91` in `RUNNING`, instance in `PROVISIONING`, and storage reservation still `ACTIVE`.
4. Worker logs show provider create called with request ID `pr-8`, followed by an HTTP client timeout.
5. Provider audit logs show request `pr-8` succeeded; resource `db-77` was created.
6. Provider describe confirms `db-77` is `ACTIVE` and its ownership tag points to `inst-42`.
7. A new worker attempt claimed the operation, yet the checkpoint lacks the provider resource ID.

From these facts, you can conclude the provider created the resource while the broker failed to record the outcome due to a timeout between the side effect and the checkpoint. The next step is letting the workflow reconcile the resource via ownership metadata and complete the operation using its designed idempotent mechanism. Never send a new create command just because the old worker failed to write its checkpoint. If remediation must modify state, execute it through a separate audited operational procedure after evidence is preserved.

## 20. Common Mistakes

- Reading only broker logs without pulling platform requests/responses.
- Checking only operation status without checking provider actual state.
- Searching by instance ID while ignoring operation keys and provider request IDs.
- Comparing timestamps across different timezones without normalization.
- Assuming a timeout means the provider never executed side effects.
- Querying the database with statements that lock or overload the primary.
- Enabling full request-body logging and exposing credentials.
- Sharing raw logs or database dumps over unsecured channels.
- Editing operations, releasing quotas, or deleting provider resources before preserving evidence.
- Treating a transient inventory list as the sole source of truth.
- Merging facts and hypotheses into an unqualified conclusion.
- Failing to document source, query, collector, and export timestamp.
- Failing to note limitations when Pods/logs aged out of retention.

## Conclusion

Reliable service broker diagnostics require assembling evidence from the platform, broker/workers, database, and provider onto one timeline. Start with incident scope and a correlation map; collect requests/responses, operation attempts, state records, provider audits/resource state, and runtime events with read-only access. Preserve originals, record sources and timestamps, normalize to UTC, redact credentials, and separate facts from hypotheses. Especially for async operations, timeouts, or worker restarts, verify actual provider state before concluding failure or repeating side effects. A structured evidence package helps operations teams isolate issues quickly, escalate to the right team, and recover the broker without losing audit trails or creating duplicate resources.
