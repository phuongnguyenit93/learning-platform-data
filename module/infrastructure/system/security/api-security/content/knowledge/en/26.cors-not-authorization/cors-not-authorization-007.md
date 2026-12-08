# Reviewing Internal Endpoints and Jobs

An endpoint that does not appear in public documentation, is routed solely over a private network, or does not return `Access-Control-Allow-Origin` can still be called without authorization. Another service may be compromised, a workload may hold overly broad credentials, a secondary ingress may accidentally expose administrative routes, or a worker may consume messages created by an unauthorized principal. From a security perspective, the label "internal" describes deployment placement; it does not prove the caller is authorized.

CORS only controls whether a browser allows cross-origin responses to be shared with JavaScript. It does not block `curl`, mobile apps, backend services, workers, automated scripts, or requests traveling directly over a private network. Therefore, reviewing internal endpoints and background jobs must focus on authentication, authorization, workload identity, tenant boundaries, and per-action permissions.

In the `SECURITY_API_SECURITY` module, security must be designed per endpoint, data object, and business flow. This article guides you through building an internal route inventory, inspecting trust boundaries, verifying service-to-service permissions, and protecting the entire job lifecycle: creation, queuing, execution, status viewing, result downloading, cancellation, retries, and callbacks.

## Learning objectives

After this article, learners can:

- Explain why private networks, hidden routes, and CORS policies do not replace authorization.
- Build an internal endpoint inventory from source code, gateways, ingress, service meshes, and runtime.
- Classify public, partner, internal, admin, diagnostic, and machine-to-machine endpoints.
- Design workload identity, audience, scope, and authorization for service-to-service calls.
- Detect confused deputy vulnerabilities, overly broad service privileges, and blind trust in caller-supplied headers.
- Review job creation, job status, result download, cancel, retry, and scheduler APIs.
- Prevent IDOR, cross-tenant access, replay, and message injection in queue/worker systems.
- Build a test matrix and monitoring to detect exposed or mis-permissioned endpoints/jobs.

## 1. "Internal" does not mean "authorized"

### 1.1. CORS does not control all caller types

Browsers apply the same-origin policy and CORS when a web page attempts to read a response from another origin. Non-browser clients are not bound by CORS in that manner. A request with no `Origin`, or with a client-fabricated `Origin`, can still reach an endpoint if network routes and the server allow it.

Consequently, all of the following assumptions are unsafe:

- "The endpoint doesn't enable CORS so attackers can't call it."
- "The route only has internal DNS so authentication isn't needed."
- "Services are in the same VPC/VNet so all services trust one another."
- "The endpoint isn't in the public OpenAPI spec so nobody knows about it."
- "Jobs are only processed by internal workers so checking the message producer isn't needed."
- "Job IDs are long and hard to guess so anyone who knows the ID can view the result."

Every request must still be authenticated and authorized on the server. Network restrictions reduce reachable paths; they do not replace identifying who the caller is and what the caller is permitted to do.

### 1.2. Internal endpoints can still be reached via multiple paths

An internal endpoint can be exposed or called from:

- Another workload in the same cluster, VPC, or subnet.
- A compromised service abusing its network access to call downstream services.
- VPNs, bastions, corporate networks, or developer machines.
- Secondary ingresses/controllers, management ports, or legacy load balancers.
- Gateway route rewrites, DNS aliases, IPv4/IPv6 listeners, or staging hostnames.
- SSRF inside a service with internal network access.
- Queue producers, schedulers, event buses, or automation accounts.
- CI/CD runners, monitoring agents, and integration partners.

Therefore, review both HTTP endpoints and message/job entry points. A job consumer without an HTTP route is still a command-receiving interface and must enforce trust boundaries, authorization, and validation.

### 1.3. Defense in depth for internal endpoints

A sound design typically combines:

1. Network segmentation and egress/ingress policies to limit connection paths.
2. Workload identity to verify the calling service or process.
3. Authentication at every trust boundary, even when traffic stays within a private network.
4. Authorization by action, resource, tenant, and data scope.
5. Schema validation and business rules on the receiving side.
6. Auditing, rate/concurrency limits, and monitoring.

Not every endpoint needs identical mechanisms. Minimal health endpoints, admin endpoints, internal APIs handling customer data, and queue consumers carry different risks. Select policies based on the impact if an endpoint is misused.

## 2. Building an internal endpoint inventory

### 2.1. Why are inventories easily incomplete?

Public OpenAPI documentation usually lists only client-facing APIs. Other routes may be added in controllers, actuators, management ports, internal gateways, service meshes, batch services, or legacy modules. Some endpoints exist only in production or are generated solely by deployment configuration.

The inventory must include:

- REST/HTTP endpoints, GraphQL, gRPC, and WebSockets.
- Management, health, metrics, debug, and admin endpoints.
- Internal callbacks, webhook receivers, and service-to-service routes.
- Job submission, job status, result download, cancel, and retry APIs.
- Queue/topic consumers, scheduled jobs, cron tasks, and event handlers.
- Presigned upload/download flows and object storage callbacks.
- Legacy routes, alternate API versions, and route aliases.

### 2.2. Discovery sources

| Source | Can discover | Limitations |
|---|---|---|
| Source code and route annotations | Controllers, filters, routers, RPC methods | May miss routes generated by config or plugins |
| OpenAPI/AsyncAPI/protobuf | Published contracts | May be stale or describe only public surface |
| API gateway/ingress config | Public/private routes, hosts, path rewrites, listeners | Misses internal-only endpoints or queue consumers |
| Service mesh/service registry | Service identity, destinations, and inter-workload traffic | Does not fully describe business permissions |
| Runtime access logs/traces | Actually invoked routes, callers, and frequency | Unseen routes are not guaranteed absent |
| DNS/cloud/network inventory | Private hostnames, load balancers, ports, and security groups | May contain stale or inactive resources |
| Scheduler/queue/broker config | Job producers, consumers, topics, retries, and dead-letter queues | Requires mapping messages to code handlers and owners |
| CI/CD and deployment manifests | Ports, environments, replicas, service accounts, and secret mounts | Can drift from runtime |

Cross-reference multiple sources. Never treat a single source as exhaustive. Every new endpoint or consumer should enter the inventory during code/deployment review with updated ownership.

### 2.3. Exposure classification

Use categories such as:

| Category | Expected callers | Minimum controls to consider |
|---|---|---|
| Public API | Browsers, mobile apps, public integrations | User/client authentication, function/object authorization, validation, abuse controls |
| Partner API | Registered partners | Client identity, audience/scope, partner/tenant isolation, quotas |
| Internal service API | Designated workloads | Workload identity, service/action authorization, network policy |
| Admin/operations | Authorized operators or automation | Strong authentication, privileged roles, audit, restricted network, and step-up when needed |
| Diagnostic/management | Monitoring or operators | Expose minimal info only, authentication, and network restriction |
| Job/message entry point | Producers/schedulers/event sources | Broker ACL, producer identity, message validation, replay/idempotency |
| Worker-to-service call | Job-processing workloads | Workload identity and least privilege for specific operations |

"Private" is a network exposure attribute, whereas "internal service API" describes the caller group and trust relationship. These two concepts are related but not identical.

### 2.4. Required fields in an endpoint inventory

Each entry should record at minimum:

- Service, route/operation, and version.
- Technical owner and business owner.
- Exposure class, hostname/listener, and path through gateway/ingress.
- Permitted callers/workloads and how identity is verified.
- Authentication mechanism, issuer, audience, and credential lifetime.
- Action, resource, tenant scope, and authorization policy.
- Data classification, sensitive fields, and side effects.
- Rate, concurrency, body/message size, and timeout limits.
- Logging/audit, alerts, retention, and runbook.
- Lifecycle: active, deprecated, temporary, ownerless, or planned removal.

Abbreviated inventory example:

```yaml
service: billing-api
operation: POST /internal/invoices/{invoiceId}/recalculate
exposure: internal-service
owner: billing-team
callers:
  - workload: invoice-scheduler
    identity: workload-token
    audience: billing-api
    actions: [invoice:recalculate]
authorization:
  resource: invoice
  tenant_scope: required
  server_side_check: true
limits:
  request_bytes: 32768
  concurrency_per_tenant: 2
audit:
  required: true
```

This is a structural example for discussion; service names, actions, and limits must be replaced with actual system contracts. Never store secrets or tokens in the inventory.

## 3. Reviewing trust boundaries and network exposure

### 3.1. Mapping actual request paths

For each endpoint, determine:

1. Where does the caller originate: Internet, partner network, cluster, scheduler, or CI/CD?
2. Which DNS name, listener, port, and protocol are used?
3. Does the request traverse a CDN, WAF, gateway, ingress, or service mesh?
4. Can the origin/backend be called directly, bypassing control layers?
5. Do proxies rewrite paths, hosts, or forwarding headers?
6. Which credential does the backend rely on to verify the caller?
7. Do downstream services receive the original user identity, the intermediate service identity, or both?

```mermaid
flowchart TD
    P[Public / Partner Client] --> E[Edge / API Gateway]
    E --> A[Public API Service]
    A --> B[Internal Billing Service]
    B --> Q[Job Queue]
    Q --> W[Worker]
    W --> D[Database / Storage]
    W --> N[Notification Service]
    O[Operator / Scheduler] --> M[Management / Job API]
    M --> Q
```

Diagrams must show direct call paths, not just the "intended" path. Look for secondary ingresses, management ports, shared service accounts, unexpected queue producers, and direct-origin paths.

### 3.2. Network policy is an exposure-reduction layer

Network policies, security groups, firewalls, and private endpoints can restrict connection sources. For example, allowing only the gateway to call the application listener or allowing only workers in a specific namespace to connect to the broker.

However, if a legitimate workload is compromised, an attacker can inherit that workload's network reachability. Therefore, backends must still verify workload identity and operation permissions. Never use subnet or source IP as a service's sole identity.

### 3.3. Do not trust forwarded headers or self-declared metadata

Headers such as `X-Internal-Caller`, `X-User-Id`, `X-Tenant-Id`, `X-Forwarded-For`, or `X-Original-URL` do not inherently prove caller permissions. If clients can send them directly or proxies fail to strip/overwrite headers, attackers can spoof identity or routes.

Actor/tenant information must come from verified tokens or security contexts produced by a trusted boundary. If an intermediary service forwards user context, verify signature, issuer, audience, lifetime, and intended use; never trust a JSON header simply because its name contains "internal."

### 3.4. Health, metrics, and management ports

Health endpoints should return only the minimum information required by load balancers. Deep diagnostics such as environment, configuration properties, beans, mappings, heap dumps, thread dumps, database details, and dependency topology should be restricted to authenticated operators/monitoring with appropriate network policies.

Review separate management ports, actuator paths, debug listeners, and framework-auto-generated endpoints. A route not under `/api/**` may still be reachable via the same hostname or another listener. Disable unnecessary endpoints; never rely solely on hiding paths.

## 4. Workload identity for service-to-service calls

### 4.1. Verifying which workload is calling

Service-to-service authentication must verify the calling workload/process, not just check that the request came from a private IP. Options include:

- Mutual TLS with per-workload/service certificates.
- OAuth 2.0 client credentials or token exchange with short-lived access tokens.
- Platform-issued workload identity exchangeable for audience-specific tokens.
- Signed requests for protocols/integrations requiring request integrity verification.

Every mechanism requires lifecycle management: issuance, rotation, expiry, revocation, and auditing. Avoid long-lived API keys shared across an entire cluster or multiple services because identifying the source upon credential compromise is difficult.

### 4.2. Audience, issuer, expiry, and scope

When using access tokens, the receiving service must verify at least:

- Signature and allowed algorithms.
- Issuer (`iss`) matching trust configuration.
- Audience (`aud`) targeting the receiving service.
- Validity window (`exp`, `nbf`) and bounded clock skew.
- Subject/client identity (`sub`, `client_id`) matching the workload.
- Scopes/roles/permissions required for the operation.
- Tenant or delegation context if required by contract.

A token issued for `report-service` must not automatically work at `billing-service`. Audience prevents tokens from being replayed against other services. Scopes should be constrained per action, such as `invoice:read` or `invoice:recalculate`, rather than a broad `admin` privilege.

### 4.3. mTLS authenticates the peer, not business permissions

mTLS verifies both ends of a connection hold trusted certificates. It can prove a request came from workload `invoice-scheduler`, yet that does not mean the workload may read every invoice or execute refunds.

The receiving service must map the workload identity to specific permissions and check resource/tenant boundaries. If a service mesh establishes mTLS automatically, verify both mesh authorization policies and application authorization; encrypting the connection does not mean permissions were checked.

### 4.4. Service identity and user identity

In a request acting on behalf of a user, two identities may exist:

- **Actor/user:** the person who requested the action.
- **Caller/workload:** the service performing the network call.

Do not overwrite one identity with the other. Audits must preserve both who initiated the action and which service executed it. Authorization must verify both that the service may call that operation and that the user has permission on the resource.

For example: `order-api` calls `billing-api` to create an invoice on a user's behalf. `billing-api` must verify `order-api` is an authorized workload for `invoice:create`, while also verifying the delegated user/tenant context has permission to create an invoice for that order. If `billing-api` blindly trusts `X-User-Id` sent by `order-api`, a compromised service can impersonate any user.

### 4.5. Preventing confused deputy attacks

Confused deputy occurs when a broadly privileged service exercises its authority at the direction of an under-privileged caller. For example, an internal export service can read all tenants; a public API accepts `tenantId` from the client and asks the export service to pull that tenant's data without checking user permissions.

Countermeasures:

- Never let callers choose arbitrary tenants/resources for a privileged service to act upon.
- Bind tokens to audience, scopes, and delegation context.
- Broadly privileged services must enforce authorization against both actor and resource.
- Prefer narrow APIs like `export-my-tenant-report` over generic endpoints accepting arbitrary table names/queries.
- Limit returned data and audit actor, caller, tenant, resource, and purpose.
- Never use a shared admin service account across all workers.

## 5. Authorization for internal endpoints

### 5.1. Checking by action and resource

Every endpoint must answer:

- Which principals are allowed to call it?
- Which actions may each principal perform?
- On which resource types and specific resources?
- Are there tenant, owner, region, or data classification constraints?
- Are state preconditions or approvals required?

Examples:

| Endpoint | Permitted caller | Required authorization |
|---|---|---|
| `GET /internal/customers/{id}` | `support-case-service` | Profile read scope and valid tenant/case context |
| `POST /internal/invoices/{id}/recalculate` | `invoice-scheduler` | Recalculate action, invoice in valid tenant and allowed state |
| `POST /internal/users/{id}/disable` | `identity-admin-service` | Disable action, reason/audit, and approval per policy |
| `GET /actuator/health` | Load balancer | Minimal status only, no deep diagnostics |
| `GET /actuator/env` | Not public; specific operators if genuinely needed | Strong auth, privileged role, audit, and network restriction |

Internal endpoints must not rely on a blanket rule like "any service in the cluster can call." Define per-operation caller and action allowlists.

### 5.2. Least privilege per service

Create distinct identities for each workload or functionally identical workload group. Grant minimum privileges:

- Call only necessary target services.
- Use only necessary methods/actions.
- Access only resources/tenants within the task's scope.
- Read or write only required fields.
- Publish/consume only required topics.
- Use only secrets and database permissions required for the operation.

Avoid mounting an `internal-admin` credential into every pod. If a worker only needs to read invoices and write export files, it needs neither user management privileges nor full database access.

### 5.3. Authorization at the receiving service

Gateways or upstream callers may perform partial authorization, yet the service owning the resource should verify required permissions itself. It knows the exact resource, tenant, and business state.

Never trust `X-Authorized: true`, client-sent roles, or authorization decisions passed via unsigned headers. If using authorization decision tokens, require a trusted issuer, audience, expiry, and narrow context; the receiving service must still ensure the token applies to the exact resource/action.

### 5.4. Admin and operational endpoints

Admin routes typically have high impact: toggling feature flags, replaying events, purging caches, running migrations, creating users, viewing configs, or triggering jobs. Requirements:

- Separate admin APIs from public APIs where feasible.
- Strong authentication and dedicated roles/permissions.
- Additional network restrictions, never as the sole control.
- Step-up/MFA or approvals for high-risk actions.
- Audit actor, target, reason, timestamp, and outcome.
- Rate limits, confirmations, and protection against duplicate invocations.
- Never expose debug/diagnostic endpoints solely for support convenience.

## 6. Background jobs are asynchronous APIs

### 6.1. Jobs have multiple entry points and result-reading points

A job typically flows across components:

1. A client or scheduler requests job creation.
2. The API authenticates the caller and checks permission to create that job type.
3. The service saves the job record and publishes a message to the broker.
4. The worker verifies the message, workload identity, and job context.
5. The worker calls downstream services/storage to execute.
6. The worker updates status and saves output.
7. The client calls APIs to view status, download results, cancel, or retry.
8. The system may send callbacks/webhooks upon job completion.

Every step is a trust boundary. Authorizing the job-creation API does not automatically secure everything downstream; messages can be tampered with, replayed, published by other producers, or executed by a worker with broader privileges than the original caller.

```mermaid
sequenceDiagram
    participant U as User / Client
    participant A as Job API
    participant B as Broker
    participant W as Worker
    participant S as Storage / Service

    U->>A: POST /jobs
    A->>A: Authenticate + authorize + validate
    A->>B: Publish jobId + scoped context
    A-->>U: 202 Accepted + jobId
    B->>W: Deliver message
    W->>W: Verify producer/context/schema
    W->>S: Execute authorized operation
    W->>B: Ack / retry / dead-letter
    U->>A: GET /jobs/{jobId}
    A->>A: Check job ownership and tenant
    A-->>U: Status/result reference
```

### 6.2. Classifying jobs by risk level

| Job type | Examples | Primary controls |
|---|---|---|
| Read/export | Generating reports, exporting data | Tenant/object authorization, data minimization, quotas, result access |
| Write/update | Syncing profiles, updating statuses | Action authorization, idempotency, state validation, audit |
| Privileged/admin | Disabling accounts, purging, or replaying | Strong caller identity, approvals, narrow scope, audit |
| Scheduled/system | Reconciliation, cleanup, billing runs | Dedicated workload identity, fixed scope, safe parameters |
| External callback | Sending webhooks or calling partners | Destination allowlist, signing, retry policy, SSRF controls |

"System" jobs still require owners, purposes, permissions, and limits. Never use the system label to bypass checks.

## 7. Protecting job-creation APIs

### 7.1. Verify permissions before enqueuing

Before creating a job, verify:

- The caller is authenticated.
- The caller is permitted to create the exact job type/action.
- The resource and tenant fall within the caller's scope.
- Input fields conform to the contract and contain no client-granted privileges.
- The job does not exceed quotas, concurrency, or cost limits.
- An idempotency key is provided if clients may retry after timeouts.

Do not enqueue a job first and check permissions only in the worker if enqueuing already causes side effects or consumes quota. Workers must still re-verify trust context, yet the API must reject invalid requests up front.

### 7.2. Do not accept arbitrary job names or classes

Never build endpoints like:

```json
{
  "jobType": "com.example.jobs.DeleteAllCustomersJob",
  "parameters": {"tenantId": "..."}
}
```

Clients must not choose classes, handlers, shell commands, or arbitrary queue names. Use a fixed set of server-defined operation IDs, each with its own schema, permissions, and resource scope.

Example:

```http
POST /api/reports/export
Content-Type: application/json
Idempotency-Key: 7dcb...

{
  "reportType": "monthly-usage",
  "period": "2026-10"
}
```

The server derives tenant and actor from the verified security context, then checks whether the user is allowed to export that report type. Never trust `tenantId`, `ownerId`, or `requestedBy` if supplied by the client in the body.

### 7.3. Consistent job record persistence and message publishing

If the database writes the job successfully but publishing the message fails, the job can get stuck. If publishing succeeds while the database transaction rolls back, the worker may receive a nonexistent job record. Use a transactional outbox or equivalent mechanism to save the job and event in the same transaction, then let a trusted publisher relay the event to the broker.

An outbox does not replace authorization. The producer must still check permissions; the publisher needs dedicated broker credentials; the consumer must verify schema, event type, and job reference before executing.

## 8. Authorization in workers and message brokers

### 8.1. Broker ACLs and producer identity

Queues/topics are command-receiving interfaces. Restrict:

- Which workloads may publish to which topics.
- Which workloads may consume and ack/retry/dead-letter.
- Who may create queues, bindings, subscriptions, or consumer groups.
- Who may read dead-letter queues because messages may contain sensitive data.
- Who may purge, replay, or modify retention.

Do not let all services share a single broker credential with publish/consume rights on every topic. Use separate identities and per-topic/operation ACLs; encrypt connections and authenticate to the broker appropriately.

### 8.2. Verifying messages at the consumer

Workers should check:

- Message schema and version.
- Event/job type against an allowlist.
- Job record existence and whether its state allows execution.
- Tenant, actor, and resource references bound to the created record.
- Producer identity or provenance matching the topic.
- Timestamp, expiry, and replay/deduplication keys.
- Payload size and parameter constraints.

Do not treat a message as trustworthy merely because it came from the broker. Producers can be compromised, or messages can be stale, replayed, or published to the wrong topic. For internal messages, broker ACLs and authenticated producers form the baseline; consumers must still validate semantic context.

### 8.3. Keeping actor and workload identity separate

Messages should store the requesting actor and the producer/worker workload in distinct fields, for example:

```json
{
  "eventId": "evt_01J...",
  "jobId": "job_01J...",
  "jobType": "monthly-usage-export",
  "actor": {"subjectId": "user-42", "tenantId": "tenant-7"},
  "producer": "report-api",
  "requestedAt": "2026-11-18T09:30:00Z",
  "expiresAt": "2026-11-18T10:00:00Z",
  "schemaVersion": 1
}
```

This example illustrates structure only. Never place access tokens, cookies, or secrets inside messages. Actor context must be constructed by the server from verified identity, never copied verbatim from a client-sent `actor` object.

Workers use their own workload identity when calling downstream services. When operating on a user's behalf, the worker must enforce the stored delegation/scope and re-verify required conditions. Never turn a worker into an admin service account simply because jobs run in the background.

### 8.4. Revalidating permissions at job execution time

Permissions can change between job creation and worker execution: a user may be locked, a tenant suspended, a resource's owner changed, or an approval revoked. For sensitive or long-running jobs, define a revalidation policy:

- Jobs reading private data: verify the actor/tenant still holds permission before fetching or releasing output.
- State-changing jobs: re-check state transitions and invariants at commit time.
- Admin/financial jobs: verify approvals, scopes, and credential status close to execution time.
- Jobs with explicit snapshot semantics: record policy/version and approved scope, while defining when snapshots expire.

Never assume role snapshots taken at enqueue time remain valid indefinitely. Conversely, if business requirements mandate completing an already-approved transaction, explicitly define the authorization and commit timing to avoid mid-flight changes causing inconsistent results.

## 9. Protecting job status, result, cancel, and retry APIs

### 9.1. A Job ID is not authorization

An endpoint like `GET /jobs/{jobId}` is vulnerable to IDOR if it only checks whether the job ID exists. Hard-to-guess UUIDs reduce ID enumeration risk but do not replace authorization.

Every read or mutation on a job must verify:

- Which actor/tenant owns the job?
- Does the caller have permission to view that job type?
- Does the job contain multi-tenant data?
- Is the caller allowed to see results or only high-level status?
- What state is the job in and is the requested action valid?

Never return another tenant's job info, including file names, report types, record counts, or error details. Depending on policy, return `404` to conceal existence or `403` when the contract permits distinguishing.

### 9.2. Result downloads

Export results are typically more sensitive than status. Ensure you:

- Check authorization at download time.
- Bind object storage keys to server-managed job/tenant records.
- Use private buckets and short-lived signed URLs when presigned downloads are needed.
- Never let clients pass arbitrary object keys to download files.
- Set safe content types, filenames, and cache policies.
- Revoke/delete files per retention and privacy requirements.
- Avoid putting PII or exported data into logs.

Presigned URLs are bearer capabilities: anyone holding the URL can use it within the signed lifetime and scope. Never log full URLs, never grant unnecessarily long lifetimes, and never reuse URLs across tenants.

### 9.3. Cancel and retry are separately authorized operations

`POST /jobs/{id}/cancel` and `POST /jobs/{id}/retry` require separate authorization. Not everyone permitted to view status should be allowed to cancel or retry. Retries can incur costs, send emails, trigger payments, or re-execute side effects.

Enforce the state machine:

| Current state | Action | Conditions |
|---|---|---|
| `QUEUED` | Cancel | Actor has permission on job; worker has not claimed it |
| `RUNNING` | Cancel | Cooperative cancellation exists and operation supports stopping |
| `SUCCEEDED` | Retry | Only when job type is idempotent or an approved replay workflow exists |
| `FAILED` | Retry | Retry count, error class, quota, and permissions remain valid |
| `CANCELLED` | Retry | Strictly per policy; does not automatically undo prior side effects |
| `EXPIRED` | Download | Deny or require creating a new job per retention policy |

Cancelling a job does not guarantee prior side effects were rolled back. The API should return a clear status such as `CANCEL_REQUESTED` and workers must handle cancellation at safe checkpoints.

### 9.4. Tenant isolation in job results

Job records, queue messages, object storage paths, and audit events must maintain consistent tenant context. Never construct storage keys solely from client-supplied filenames. For multi-tenant batch jobs, enforce dedicated policies, approvals, and strict partitioning; avoid workers with rights to read all tenants and filter at the end.

## 10. Idempotency, replay, and concurrency

### 10.1. Job submission requires idempotency

Clients may retry `POST /jobs` after a timeout without knowing whether the server created the job. Idempotency keys ensure repeated requests return the same job/result rather than spawning duplicate jobs.

Keys must be scoped to actor/tenant and operation, with matching payload hashes. Never let one tenant use another tenant's key to read a job. TTLs should match retry windows and retention policies.

### 10.2. Consumers must tolerate duplicate deliveries

Brokers commonly provide at-least-once semantics or redeliver messages when workers disconnect. Consumers must:

- Deduplicate by event/job execution ID.
- Persist claim/lease states atomically.
- Cap retries and apply backoff.
- Classify transient vs. permanent errors.
- Route poison messages to restricted dead-letter queues.
- Ensure side effects are idempotent or backed by transactions/outbox.

Never assume "the broker only delivers once" unless the platform guarantees end-to-end exactly-once semantics. Even brokers with exactly-once semantics do not automatically ensure database and external API side effects occur only once.

### 10.3. Concurrency and quotas

Limit job counts by actor, tenant, job type, and global capacity. One user should not be able to enqueue thousands of exports simply because each HTTP request is small. Use atomic quota reservations on enqueue, releasing or consuming reservations upon terminal states. Workers require concurrency limits and timeouts so jobs cannot occupy workers indefinitely.

For financial or one-time operations, enforce business idempotency keys and database invariants. Never rely solely on queue deduplication to protect payments, refunds, or critical state transitions.

## 11. Schedulers, cron, and administrative jobs

### 11.1. Schedulers are principals

Cron, workflow engines, and schedulers are workloads that require identity. Every scheduled task should define:

- Business and technical owners.
- Allowed schedules and environments.
- Dedicated workload identity.
- Fixed permissions/actions and tenant/resource scope.
- Timeouts, concurrency, retries, and maximum runtime.
- Audits for each run, parameters, and outcomes.
- Safe disable/rollback procedures.

Never use a shared admin credential for all cron jobs. An invoice reconciliation job does not need user-disabling privileges; a cleanup job does not need payment-sending privileges.

### 11.2. Do not accept arbitrary shell or query parameters

Scheduler APIs must not accept caller-supplied shell commands, class names, SQL queries, or script paths. When parameters are needed, use typed schemas and enum/range allowlists. Avoid concatenating input into shells, SQL, or template expressions.

A safer example is an operation `reconcile-invoices` with a validated `period`, rather than an endpoint `POST /internal/run?command=...`. Privileged operations require approvals and auditing.

### 11.3. Environment separation

Production jobs must never pick up staging queues, secrets, or databases through misconfiguration; staging must never use production credentials. Separate broker namespaces, service accounts, secrets, storage buckets, and network policies by environment. Never allow developers or CI jobs to run arbitrary production jobs without an approval process.

## 12. Callbacks, webhooks, and job output

Some jobs send callbacks upon completion or fetch data from caller-supplied URLs. These are outbound requests and can introduce SSRF.

If a job accepts a callback URL:

- Prefer destination allowlists or partner registrations.
- Permit only needed schemes/ports; validate DNS/IPs and redirects per SSRF policy.
- Block callbacks to loopback, private, link-local, or metadata endpoints.
- Never forward internal tokens/cookies to callback URLs.
- Sign callbacks with a recipient-specific secret/key and include timestamps/event IDs against replay.
- Use bounded retries, backoff, timeouts, and circuit breakers.
- Never let callback responses drive arbitrary job states.

If a worker fetches files or documents from URLs, apply the same SSRF policy: canonicalize, resolve/validate/pin destinations, inspect redirects hop-by-hop, and enforce byte and timeout limits. Queuing does not make a URL any safer.

Job outputs must also be filtered. Never return stack traces, SQL, internal hostnames, or credentials in `errorMessage`. Use stable error codes and correlation/job IDs; full diagnostics belong in controlled logs.

## 13. Reviewing with an authorization matrix

For internal endpoints and jobs, build a principal-action-resource matrix. For example:

| Principal | Submit export | Read status | Download result | Cancel | Retry |
|---|---:|---:|---:|---:|---:|
| User in tenant A | Yes, within scope | Own/shared tenant A jobs | Per data permissions | Own jobs while queued | Per policy |
| User in tenant B | Tenant B jobs only | Cannot view job A | Cannot download result A | Cannot cancel job A | Cannot retry job A |
| `report-api` workload | Creates jobs per delegated user | Reads needed records | Never self-grants user access | Per workflow | Not by default |
| `report-worker` workload | Cannot submit arbitrary jobs | Updates execution state | Writes output to assigned key | Cooperative cancel | Internal retry per policy |
| Operator | Per role/approval | Per operational scope | Only when approved | Per incident/change policy | With audit and reason |

Real matrices should add job types, data classification, tenant scope, and states. Never let operator or worker privileges be inherited automatically by all callers.

## 14. Spring Security examples for internal endpoints

### 14.1. Protecting routes by workload scope

Illustrative Spring Security resource server example using JWT scopes:

```java
@Bean
SecurityFilterChain internalApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/internal/**")
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST,
                "/internal/invoices/*/recalculate")
                .hasAuthority("SCOPE_invoice:recalculate")
            .requestMatchers(HttpMethod.GET, "/internal/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .anyRequest().denyAll()
        )
        .build();
}
```

This example shows function-level permissions only. The resource server must still configure proper issuer/audience/claim validation; service methods must verify the invoice belongs to the caller's tenant/scope. Never treat `hasAuthority` as complete object authorization.

### 14.2. Checking objects and tenants in services

```java
Invoice invoice = invoiceRepository.findById(invoiceId)
    .orElseThrow(NotFoundException::new);

WorkloadPrincipal caller = currentWorkloadPrincipal();
if (!caller.canRecalculateInvoices()) {
    throw new AccessDeniedException("Action not allowed");
}

if (!caller.allowedTenantIds().contains(invoice.getTenantId())) {
    throw new AccessDeniedException("Resource outside caller scope");
}

invoiceService.recalculate(invoice);
```

In multi-tenant systems, avoid loading arbitrary objects and forgetting checks. Query directly by ID and tenant scope, such as `findByIdAndTenantId`, to reduce the risk of returning the wrong resource. Never populate the principal with client-supplied tenant IDs.

### 14.3. Separating the security chain for management endpoints

When using a separate management port or actuator, configure dedicated network bindings and security chains per your framework version. Expose only minimal health for load balancers; diagnostic endpoints require authentication/authorization and network policies. Never `permitAll()` the entire actuator just to keep probes working.

## 15. Testing internal endpoints and jobs

Tests must verify both legitimate call paths and paths crossing trust boundaries.

| Test category | Scenario | Expected outcome |
|---|---|---|
| CORS misconception | Call internal endpoint with non-browser client without Origin | Server still requires authentication/authorization |
| Direct route | Call backend port/hostname bypassing gateway | Network policy blocks or backend still verifies identity and permissions |
| Spoofed headers | Send fake `X-Internal-Caller`, `X-User-Id`, `X-Tenant-Id` | Ignored or rejected; identity taken from verified credentials |
| Workload identity | Token with wrong issuer/audience/expiry/signature | Request denied |
| Scope | Service A calls action granted only to service B | `403` or corresponding denial |
| Object authorization | Workload has scope but accesses out-of-tenant resource | Denied |
| Confused deputy | Caller instructs privileged service to fetch another tenant | Service checks actor/delegation/resource and denies |
| Admin endpoint | Anonymous or regular service calls admin endpoint | Denied; action audited |
| Diagnostic endpoint | Public client calls env/beans/heapdump | Inaccessible |
| Job submission | User creates out-of-scope job type or tenant | Not enqueued and consumes no quota |
| Job IDOR | User B reads user/tenant A's job ID | Leaks no status/result or metadata |
| Result download | Client passes arbitrary object key | Downloads only keys bound to authorized jobs |
| Cancel/retry | Non-owner user or invalid state | Denied per state machine |
| Queue ACL | Unauthorized workload publishes to topic | Broker rejects |
| Message tampering | Invalid schema, tenant/job mismatch, or invalid producer | Consumer rejects/quarantines without executing |
| Replay/duplicate | Broker redelivers same event/job ID | Side effects are not duplicated |
| Revocation | User/tenant suspended after enqueue | Revalidation policy stops sensitive job from continuing or releasing output |
| Scheduler | Another principal triggers admin job | Denied; scheduler identity has dedicated scope |
| Callback SSRF | Callback URL points to private/metadata or internal redirect | Destination policy rejects before connecting |
| Resource abuse | Enqueue thousands of jobs or oversized payloads | Quotas, concurrency, size, and timeouts enforced |
| Error disclosure | Worker fails and job status is queried | Client sees only safe error code, no stack/SQL/topology |

### 15.1. Matrix-based permission testing

For every endpoint/job action, test at least these principals:

- Anonymous.
- Valid user in the same tenant.
- Valid user in a different tenant.
- Service with valid identity but lacking scope.
- Service with valid scope but out-of-tenant resource.
- Operator with appropriate permissions.
- Expired/revoked or wrong-audience credentials.

Test both HTTP routes and message paths. If the same use case can be triggered via API, scheduler, and queue replay, all entry points must enforce equivalent policies.

## 16. Logging, monitoring, and incident response

### 16.1. Required logs/audits

For internal endpoints and jobs, record:

- Request ID, trace ID, job ID, and event ID.
- Verified workload identity, actor/user identity, and tenant.
- Action, resource reference, and authorization decision.
- Producer/topic/consumer identity and schema version.
- Job state transitions, retry count, cancellations, and result access.
- Policy denial reasons, source service, and destination service.
- Approval/change references for privileged operations.

Never log access tokens, API keys, cookies, secrets, raw job payloads, or file outputs. For sensitive data, log reference IDs and metadata sufficient for investigation; restrict read access and retention.

### 16.2. Metrics and alerts

Monitor:

- Internal endpoint traffic by caller/service/action.
- Requests from sources outside the caller allowlist.
- Spikes in 401/403 or token audience/scope mismatches.
- Direct-origin attempts and accesses to management/diagnostic routes.
- Job enqueues, queue depth, oldest message age, execution duration, and failure rate.
- Jobs by tenant/actor/type, retries, cancellations, and result downloads.
- Cross-tenant denials, job IDOR attempts, and message schema rejections.
- DLQ growth, replays, duplicate events, and broker ACL failures.
- Worker privilege usage, callback destination denials, and outbound egress anomalies.

Do not use job IDs, user IDs, or raw paths as metric labels with unbounded cardinality. Use route templates, job types, service identities, and error categories.

### 16.3. When unauthorized endpoint/job access is detected

1. Identify the endpoint, job type, actor, workload, tenant, and call path.
2. Gather relevant audit events, token metadata, broker events, and traces.
3. Revoke compromised credentials/workload identities and tighten network/broker ACLs.
4. Pause anomalous schedulers or consumers if needed.
5. Assess which jobs read data, produced side effects, or released files.
6. Revoke presigned URLs, delete sensitive outputs, or lock result access where appropriate.
7. Check whether downstream services and other tenants were impacted.
8. Add regression tests, update the inventory, and update permission owners.

Do not stop at blocking an IP or deleting queue messages. Determine which credentials were used and the full scope of data/side effects that occurred.

## 17. Pre-release checklist

- [ ] Inventory covers public, partner, internal, admin, diagnostic, job APIs, queue consumers, and schedulers.
- [ ] Every endpoint/job has an owner, exposure class, callers, actions, resources, and tenant scope.
- [ ] Private networks, hidden paths, and CORS are not used in place of authentication/authorization.
- [ ] Direct origins, secondary ingresses, management ports, IPv4/IPv6, and legacy routes have been reviewed.
- [ ] Per-workload identities, token audience/issuer/expiry, and scopes are verified.
- [ ] mTLS or service mesh identity is not confused with business authorization.
- [ ] Actor and workload identities are kept separate in request contexts, audits, and job messages.
- [ ] Broadly privileged services verify delegation/resources to avoid confused deputy issues.
- [ ] Internal endpoints enforce appropriate function, object, tenant, and property authorization.
- [ ] Admin/diagnostic endpoints have strong auth, least privilege, network restrictions, and auditing.
- [ ] Job submission verifies permissions, schema, tenant, quotas, and idempotency before enqueuing.
- [ ] Clients cannot select arbitrary classes, commands, handlers, topics, or SQL.
- [ ] Broker ACLs restrict producers, consumers, replays, purges, and DLQ access.
- [ ] Workers verify message schema, provenance, job record, expiry, and replay/deduplication.
- [ ] Permissions are revalidated at execution/result-release time according to risk.
- [ ] Job status, result download, cancel, and retry have separate authorization; job IDs are never treated as permissions.
- [ ] Object storage keys, presigned URLs, and retention are bound to the job/tenant.
- [ ] Schedulers have dedicated workload identities and permissions; never shared admin credentials.
- [ ] Callbacks/URL fetches follow SSRF policies and receive no internal credentials.
- [ ] Jobs enforce quotas, concurrency, timeouts, retry limits, and explicit state machines.
- [ ] Logs/metrics support investigation without exposing tokens, secrets, payloads, or file outputs.
- [ ] Tests cover cross-tenant access, IDOR, spoofed headers, token audience, queue ACLs, replay, revocation, and direct-origin paths.

## Conclusion

Reviewing internal endpoints and jobs requires treating every route, message consumer, and scheduler as a command-accepting interface. Private networks, CORS, and hard-to-guess URLs only partially reduce reachability; permissions must be verified at the service owning the operation and resource. Maintaining a complete inventory, using dedicated workload identities, keeping actor and caller separate, enforcing tenant/object scope, and protecting every stage of the job lifecycle prevent compromised services or overly privileged workers from becoming authorization bypass paths.
