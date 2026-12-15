# Function Endpoint: Inventorying and Protecting Cloud Function Entry Points

A **function endpoint** is the interface through which clients, other services, or the cloud platform invoke a function running in a managed environment such as serverless functions, cloud functions, or Function-as-a-Service (FaaS). Entry points can be HTTP/HTTPS URLs, API Gateway routes, webhooks, event subscriptions, queue triggers, object-storage notifications, schedulers, or a cloud provider's native invoke interface.

In cloud attack surface management, function endpoints include both direct entry points and indirect activation paths. A function without a public URL can still receive events from queues, buckets, event buses, or other services; if an event source can be influenced, the function can still be invoked with untrusted data. Conversely, a function URL protected by IAM or an identity provider still requires business-level permission checks.

Inventorying must identify who can invoke the function, via which endpoints or triggers, where inputs originate, which execution identity the function runs with, which resources it can access, and where results go. Distinguish **invocation permissions** from **execution role permissions**: a caller allowed to invoke does not inherit the execution role's full permissions, yet a function with an overly broad execution role can become a bridge enabling callers to affect more resources than intended.

## 1. Function endpoints in the cloud attack surface

FaaS allows deploying processing units without managing underlying servers. The platform receives requests or events, provisions execution environments, runs handlers, and manages load scaling. This reduces infrastructure operations overhead while introducing endpoints, triggers, roles, policies, and integrations requiring control.

A function endpoint can perform critical actions:

- Returning customer or internal data via HTTP APIs.
- Processing webhooks from partners or SaaS platforms.
- Creating, modifying, or deleting database records.
- Reading/writing object storage, processing images and documents.
- Creating accounts, granting permissions, or orchestrating workflows.
- Receiving messages from queues/event buses and triggering downstream tasks.
- Running scheduled jobs, reconciliations, sending notifications, or processing payments.
- Calling internal APIs, cloud services, or third-party systems.

If an endpoint is unintentionally public, weakly authenticated, lacks load limits, or runs with overly broad permissions, a small request can impact many resources. Risk comes not only from handler source code; invocation settings, triggers, IAM, networking, secrets, deployment, and logging are all in scope.

### 1.1. Distinguishing endpoints, triggers, and function runtimes

| Component | Role | Security question |
|---|---|---|
| Endpoint | Address or API to send requests/invocations | Who can call it and from where? |
| Trigger/event source | Event causing the function to run | Who can create or alter events? |
| Function handler | Data processing logic | How are inputs validated and authorized? |
| Execution identity | Identity the function uses when accessing other services | What cloud permissions does the function hold? |
| Runtime/environment | Execution environment, env vars, and dependencies | How are secrets, filesystems, networks, and resources constrained? |
| Downstream integration | Databases, storage, queues, APIs, or SaaS called | How are outputs and access permissions controlled? |

A function may have multiple triggers and endpoint versions. The inventory should capture each invocation path rather than collapsing everything into one function name.

## 2. Types of function endpoints and triggers

### 2.1. HTTP endpoints and function URLs

HTTP-triggered functions receive requests via URLs supplied by the platform or a gateway. Endpoints may be exposed on the public Internet, accessible only via private networks, or protected by IAM, API keys, JWT/OIDC, mTLS, or provider-native mechanisms.

Points to check:

- Is the endpoint public, private, or internal-only?
- By what mechanism are callers authenticated and how are identities mapped?
- Are there routes bypassing API Gateway to hit the function URL directly?
- How are methods, headers, paths, queries, bodies, and content types constrained?
- Are rate limits, quotas, timeouts, payload sizes, and concurrency limits enforced?
- Which origins is CORS configured for, and is it confused with authentication?

### 2.2. API Gateway and HTTP integrations

An API Gateway, ingress, or edge service can sit in front of a function to handle routing, TLS, authentication, authorization, quotas, WAF, request validation, and logging. However, a gateway only establishes a trust boundary if the function has no unintended direct invocation path and the backend properly validates forwarded identity info.

If the gateway injects headers such as user ID, tenant ID, or role, ensure external clients cannot supply identical headers to spoof identity. The gateway must strip or overwrite client-supplied headers, and the function must trust only authenticated calling sources. Whenever possible, use signed contexts/tokens or platform-supported identity propagation mechanisms.

### 2.3. Webhooks and event-driven triggers

Webhooks typically receive requests from partners or external services. Verify signatures, timestamps, event IDs, sending sources, and protect against replay. Do not rely solely on IP addresses because sources can change or requests may transit proxies/CDNs.

Other triggers include:

| Trigger | Example | Risks to inventory |
|---|---|---|
| Queue/message | Queues, topics, or message brokers | Spoofed messages, poison messages, replays, and retry loops |
| Event bus | Resource or business change events | Publish/subscribe rights, event spoofing, and invalid schemas |
| Object storage | Object uploads or metadata changes | Malicious files, untrusted keys/paths, looping events |
| Scheduler | Cron or periodic schedules | Altered schedules, functions running with wrong rights or overlapping |
| Database change stream | Insert/update/delete events | High-velocity data changes, read permissions, and ordering handling |
| Stream | Event streams or log streams | High throughput, partitions, checkpoints, and poison data |
| Cloud service integration | Auth events, audit events, notifications | Permissions to emit events and cross-service trust |

Having no public HTTP URL does not mean a function lacks an attack surface. An event source can receive user-influenced data through multiple intermediate steps.

## 3. Trust boundary model and data paths

A typical function flow starts from a client or event source, passes through a gateway/trigger, reaches the handler, and then calls databases, storage, or other APIs. Each step can alter identity, format, and data trust levels.

```mermaid
flowchart LR
    A[Client / partner / cloud event] --> B[API Gateway or event source]
    B --> C[Invocation authorization]
    C --> D[Function endpoint / handler]
    D --> E[Input validation and business authorization]
    E --> F[Execution identity / IAM role]
    F --> G[Database / storage / queue / API]
    G --> H[Response or downstream event]
    D --> I[Logs, metrics and traces]
    J[Secrets manager / config] --> D
```

Distinguish at least three decisions:

1. **Invocation authorization:** who is allowed to invoke the function or create triggers?
2. **Business authorization:** is the authenticated caller permitted to perform the action on the specific object/tenant?
3. **Execution authorization:** which cloud resources is the function permitted to access while running?

A request can pass the invocation policy yet still lack rights to read a specific account or edit a specific record. Similarly, a function can be legitimately invoked while its execution role holds permissions to read entire buckets or write to unnecessary databases. All three layers must be evaluated separately.

### 3.1. Direct invoke and indirect invoke

Direct invoke occurs when clients call function URLs or APIs directly. Indirect invoke occurs when another service emits an event, message, or job causing the platform to trigger the function. For each trigger, document principals permitted to publish, configure subscriptions, and supply payloads.

If a function receives events from multiple sources, identify which sources are allowed to emit events and which schemas are accepted. Do not assume all events share the same trust level just because they come from the same event bus or cloud account.

## 4. Inventorying functions and endpoints

The inventory should hold a record per function along with a separate record for each endpoint/trigger if they carry differing policies or data sources.

| Group | Fields to capture | Questions to answer |
|---|---|---|
| Identification | Function ID, name, account/project/subscription, region | Where does the function reside and which environment? |
| Endpoint | URL, route, method, protocol, visibility | Via which paths can it be called? |
| Trigger | HTTP, queue, event bus, storage, schedule, stream | Which events activate the function? |
| Caller | Users, service principals, workload identities, partners | Who can invoke/publish? |
| Invocation policy | IAM/resource policies, gateway authorizer, function keys | Where are call permissions enforced? |
| Runtime | Language, runtime version, architecture, timeout, memory | In what environment does the function run? |
| Code/dependencies | Artifacts, source repos, packages, build identities | Where do code and libraries originate? |
| Execution identity | Role/service account/managed identity | What permissions does the function have at runtime? |
| Network | VPC/VNet, subnets, egress, private endpoints | Where can the function connect? |
| Data | Request schemas, event schemas, PII, classification | What are the input and output data? |
| Secrets/config | Secret references, env vars, config sources | How is sensitive info retrieved and protected? |
| Downstream | Databases, buckets, queues, APIs, SaaS | Which systems can the function affect? |
| Abuse controls | Rate limits, quotas, concurrency, payload sizes | Can it be abused to generate load or cost? |
| Observability | Logs, metrics, traces, audits, alerts | Can activities be detected and investigated? |
| Ownership/lifecycle | Owner, state, versions, aliases, review date | Who is accountable and is the function still needed? |

If a field is unverified, record `unknown` or `pending-validation` and assign the owner to check. Do not infer an endpoint is private merely because its URL is hard to guess or hidden from the UI.

## 5. Invocation permission and execution role

These are two distinct permissions and are frequently confused.

**Invocation permission** defines which principals can call the function. Permissions may stem from the caller's identity policy, the function's resource-based policy, an API Gateway authorizer, a private endpoint policy, or provider equivalents.

**Execution role** is the identity the function uses when accessing databases, object storage, queues, secret managers, logging, or other cloud services. The execution role should not hold permissions broader than the handler's actual needs.

### 5.1. Common misconfigurations

- Allowing anonymous/public invocation when functionality is intended only for logged-in users.
- Resource policies allowing overly broad principals or accounts.
- API Gateway enforcing auth while the function URL remains directly callable.
- Callers able to invoke administrative functions using only a shared API key.
- Execution roles holding `*` permissions or account/project-wide admin rights.
- Multiple unrelated functions sharing one oversized role.
- Functions able to read unnecessary secrets or buckets.
- Event publish permissions allowing untrusted sources to trigger sensitive functions.

### 5.2. Permission granting principles

- Grant invoke permissions to specific principals, routes, and functions.
- Separate permissions across dev, staging, and production.
- Use dedicated execution roles per function or functional group sharing identical needs.
- Grant only necessary actions and resources; constrain specific resource ARNs/IDs, projects, buckets, queues, or secrets.
- Use conditions by source, VPC endpoint, organization, tenant, or context when supported by the platform and verifiable.
- Review both identity-based policies and resource-based policies because access decisions can depend on both.
- Revoke triggers, roles, and permissions when functions are retired.

Do not rely on secret URLs or long-lived function keys as the sole protection for sensitive APIs. API keys can assist client identification and quotas, but do not replace user authentication and object-level authorization.

## 6. Authentication and authorization for HTTP functions

### 6.1. Authentication at gateway or handler

Authenticate using OIDC/OAuth 2.0, JWT, mTLS, cloud IAM, or an approved identity provider mechanism. Verify signatures or introspection per design, along with issuer, audience, expiry, token type, and scope. Never merely decode a JWT and trust its claims.

If a gateway performs authentication, the function should trust the identity context only when direct calling paths are restricted and context data cannot be spoofed by clients. If the function URL remains public, requests can bypass the gateway and send forged headers. Verify actual invocation permissions and network paths.

### 6.2. Object- and tenant-level authorization

After authenticating the caller, the handler must still verify caller permissions on each object. For instance, a user holding scope `documents.read` is not automatically authorized to read every document. The server must check owner, tenant, ACL, classification, and resource status.

Do not trust `tenant_id`, `user_id`, `role`, `owner`, or `is_admin` self-declared in request bodies/headers. Derive identity from verified tokens/contexts, then check permissions against server-side data. Inspect read, write, delete, export, and bulk operation paths.

### 6.3. CORS is not authentication

CORS specifies whether browsers allow JavaScript from another origin to read responses. CORS does not block non-browser clients, does not authenticate callers, and does not replace authorization. Never set `Access-Control-Allow-Origin: *` with credentials on APIs serving sensitive data. Allowlist only genuinely required origins and verify cookie/credential policies.

### 6.4. Request validation

Define schemas for methods, paths, queries, headers, and bodies. Constrain sizes, data types, lengths, element counts, enums, and nested depth. Reject unsupported content types and handle errors without exposing stack traces or internal info.

Syntactic validation does not replace business validation. A validly formatted ID can still belong to another tenant; a type-valid amount can still exceed limits or violate transaction state.

## 7. Webhooks and event trigger protection

Webhooks and event triggers often receive data from external sources or other services. Verify source and integrity prior to taking action.

Controls to consider:

- Verify HMAC signatures or asymmetric signatures per the provider's protocol.
- Compare timestamps against an accepted time window to mitigate replay.
- Use event IDs/idempotency keys to detect duplicate events.
- Verify issuer, tenant, event type, and schema version.
- Verify publishing sources using IAM/resource policies or workload identity.
- Do not trust bucket names, object keys, queue message attributes, or headers without source authentication.
- Cap payload sizes, event counts, and sending rates.
- Handle event ordering, retries, and duplicates according to business state.
- Use dead-letter queues or failure destinations to isolate failing messages.

Do not rely solely on IP allowlists for webhooks if the provider's IPs change. When using IP allowlists, combine them with signature verification and application-layer request checks.

### 7.1. Poison messages and retry loops

A failing message can be redelivered repeatedly and trigger the function continuously. Enforce retry limits, backoff, appropriate visibility timeouts/acknowledgements, dead-letter queues, and controlled replay processes. Never automatically replay an entire dead-letter queue into production without classifying root causes and checking idempotency.

### 7.2. Object storage triggers

If a function processes newly uploaded objects, verify bucket/container, prefix, event source, and object creation permissions. Check object version, size, content type, metadata, and key paths. Prevent loops when a function writes outputs into the same prefix that triggers it; separate input/output buckets or prefixes and apply explicit filters.

## 8. Input protection and handler code

Function endpoints must treat all requests/events as untrusted data unless source and integrity are verified. Handlers should perform validation, authorization, and resource limiting before calling downstream systems.

Common risk categories:

- **Injection:** SQL/NoSQL, command, template, search query, or expression injection.
- **SSRF:** user-supplied URLs or hostnames causing functions to call metadata services, private APIs, or internal endpoints.
- **Path/object confusion:** object keys, file paths, or resource names escaping permitted scopes.
- **Deserialization:** untrusted serialized data or event objects triggering dangerous logic.
- **Mass assignment:** requests mapping directly onto objects/models and altering sensitive fields.
- **Business logic abuse:** repeated calls, out-of-order sequences, exceeding limits, or bypassing approvals.
- **Sensitive data exposure:** responses, exceptions, traces, or logs exposing internal data.

Controls:

- Use parameterized queries and structured APIs; never concatenate inputs into commands or query languages.
- For user-supplied URLs, use hostname/scheme allowlists, block loopback, link-local, and private ranges per business requirements; validate DNS resolution and redirects to mitigate DNS rebinding/SSRF.
- Disallow functions from reaching unneeded metadata endpoints or private services; use network egress policies and platform metadata protections.
- Map requests to allowed DTOs/schemas; do not directly bind entire bodies to sensitive entities.
- Enforce server-side authorization checks per object and per action.
- Standardize errors and never return stack traces, secrets, internal URLs, or raw exceptions.
- Use idempotency for impactful actions and log audits by request/event ID.

## 9. Network boundaries, egress, and private connectivity

Cloud-hosted functions are not inherently isolated from internal networks. Depending on configuration, a function may reach the Internet, VPCs/VNets, private endpoints, databases, metadata services, or internal services. Inventory both ingress and egress.

Questions to answer:

- Which VPC/VNet or subnets is the function attached to?
- Can ingress arrive from the Internet, gateways, private endpoints, or specific service identities?
- Does egress go straight to the Internet, or via NAT, firewalls, proxies, or service endpoints?
- Which databases, caches, admin ports, metadata endpoints, or control planes can the function reach?
- Do DNS resolvers and route tables allow reaching out-of-scope resources?
- Are network policies/security groups applied per function or function group?
- Do private endpoints have policies restricting principals and resources?

Attaching a function to a VPC does not automatically make its endpoint private. Ingress and egress are distinct directions; a function can accept public requests while connecting downstream solely over private networks. Inspect endpoint/gateway settings separately from subnet/network attachments.

### 9.1. Egress control

An exploited function can leverage its network access to reach other systems or exfiltrate data. Constrain egress to necessary destinations and ports, route through proxies/firewalls or service endpoints where appropriate, monitor outbound DNS/HTTP, and avoid permitting access to all internal networks unnecessarily.

### 9.2. Metadata services and runtime credentials

Some platforms supply temporary credentials or metadata to the runtime. Do not expose metadata-reachable endpoints via SSRF or arbitrary proxies. Use platform metadata protections, constrain network paths, and avoid forwarding runtime credentials into logs or responses. Prefer workload identities/managed identities over static credentials in environment variables.

## 10. Secrets, environments, and sensitive data

Functions often need secrets to call databases, APIs, or third-party services. Secrets may be configured via environment variables, secret managers, mounted files, or runtime identities. Document secret sources, read permissions, rotation, and usage scopes.

Principles:

- Prefer secret managers and workload identities; avoid hardcoding secrets in source code, packages, or container images.
- Separate secrets by function, environment, and downstream service.
- Grant read permissions only to specific secrets; never let an execution role read an entire vault.
- Rotate credentials, revoke old secrets, and track active versions.
- Do not log environment dumps, request Authorization headers, tokens, or secret values.
- Limit sensitive data placed in event payloads and function contexts.
- Define retention and access controls for temporary storage, `/tmp`, caches, and execution logs.

Environment variables are not automatically secret vaults. If runtimes or logs can display configurations, restrict who can view function configurations and deployment artifacts. Never pass secrets in URL query strings because URLs can surface in logs, browser history, or telemetry.

## 11. Resource exhaustion, concurrency, and cloud costs

Serverless scales automatically under rising load. This benefits responsiveness yet introduces risks of cost spikes, downstream overload, and quota exhaustion. An unbounded public endpoint can be invoked repeatedly to inflate invocation, compute, logging, egress, or dependent-service costs.

Limits to enforce:

- Request body/payload sizes and element counts in events.
- Timeouts and maximum execution duration.
- Memory, CPU, ephemeral storage, and file descriptors per runtime.
- Reserved/provisioned concurrency or equivalent invocation limits.
- Rate limits, quotas, and burst controls at gateways or triggers.
- Concurrent messages processed and batch sizes.
- Retry counts, backoff, and dead-letter thresholds.
- Database connection pools, downstream concurrency, and circuit breakers.
- Per-tenant/client costs and anomaly alerts.

Function concurrency caps do not replace per-caller rate limits. If a function calls a database, high concurrency can exhaust connection pools or degrade other workloads. Coordinate quotas across gateways, functions, and downstream services.

## 12. Runtimes, dependencies, and deployment supply chain

Functions are commonly deployed from packages, artifacts, or container images. Compromised dependencies or untrusted build pipelines can inject malicious code into valid endpoints.

Controls to consider:

- Supported runtime/language versions with an update process.
- Pinned/version-locked dependencies, vulnerability scanning, and vetted package sources.
- Build artifacts with checksums/provenance stored in trusted registries.
- CI/CD identities with least privilege, avoiding personal or broad admin credentials.
- Separation of deployment permissions and invocation permissions.
- Production deployments requiring appropriate approvals, auditing, and rollback.
- Container images/base images scanned, signed, or verified per policy.
- Managed function versions/aliases/revisions; never deploy new code without knowing which endpoints point to which versions.
- Secrets excluded from artifacts, source maps, or build logs.

### 12.1. Versions and aliases

A function may have multiple versions or aliases, such as stable, canary, and production. Endpoints or triggers may point to different aliases. The inventory should capture the versions actually invoked, traffic shifting behavior, and rollback capability. Older versions can remain present and invokable if permissions or routes are not revoked.

## 13. Logging, auditing, and monitoring

Logs must trace requests/events from origin to function and downstream without leaking credentials or sensitive payloads.

Fields to record:

- Function ID, version/alias, region, and environment.
- Request ID, trace ID, event ID, or idempotency key.
- Normalized caller principal, source type, and authentication result.
- Route/method or event type, verified tenant, and policy decision.
- Execution duration, memory/CPU if available, cold starts, timeouts, and retry counts.
- Downstream dependencies, latency, error categories, and business outcomes.
- Execution role or service identity as an identifier, never as credentials.
- Changes to endpoint configs, triggers, IAM, networks, secret references, and deployments.

Do not log access tokens, function keys, webhook secrets, passwords, full request bodies, or personal data unless needed. Where logs must retain payloads for investigation, apply redaction, encryption, access controls, retention, and separate approval processes.

Useful alerts:

- Endpoints or functions shifting from private/authenticated to public/anonymous.
- Invocation spikes or calls from unexpected callers/regions.
- Rising rates of authentication failures, authorization denials, or schema rejections.
- Function timeouts, concurrency, retries, or costs exceeding thresholds.
- Execution roles or resource policies expanding.
- Functions beginning to access new secrets, buckets, databases, or network destinations.
- Growing dead-letter queues or repeated processing of identical event IDs.
- New deployments changing runtimes, dependencies, handlers, or version routing.
- Functions called directly bypassing the expected API Gateway.

## 14. Scoped function endpoint testing

Testing must define the account/project/subscription, region, function, endpoint, trigger, tenant, environment, and permitted actions. Use test functions/endpoints, test principals, and mock data; avoid sending heavy load or events capable of triggering real transactions.

Appropriate verification steps:

1. Reconcile endpoints/triggers with the inventory and confirm public/private visibility.
2. Test invocation permissions with authorized and unauthorized principals.
3. Verify function URLs cannot bypass the gateway if policy requires all requests to transit the gateway.
4. Check JWT/OIDC/mTLS/IAM validation, issuers, audiences, expiry, and scopes per design.
5. Use two test tenants to verify object-level and tenant authorization.
6. Check schemas, content types, payload sizes, methods, and disallowed fields.
7. Test webhook signatures, timestamps, replays, and duplicate events using benign fixtures.
8. Verify the execution role accesses only necessary resources; test denied permissions in test environments.
9. Test egress, SSRF protections, and reachability to metadata/private endpoints within approved scope.
10. Simulate timeouts, downstream failures, retries, and dead-letter handling.
11. Verify rate limits, concurrency, and quotas do not overload downstream services.
12. Inspect logs/traces to ensure no tokens, secrets, or sensitive payloads appear.
13. Verify versions/aliases, rollbacks, and revocation of old endpoint permissions.

Do not attempt to invoke functions belonging to out-of-scope accounts or tenants. Do not use live webhooks to trigger payments, send mass notifications, or alter production data. For resource limit testing, use low thresholds in staging and confirm downstream protections.

## 15. Prioritizing findings and remediation

| Finding | Potential impact | Initial remediation |
|---|---|---|
| Unneeded public/anonymous HTTP function | Outsiders can invoke, generate load, or execute business actions | Restrict invocation, add auth and appropriate gateway |
| Gateway enforces auth but function URL is directly callable | Bypasses authentication, rate limits, or WAF | Lock direct invoke or enforce identical policy at function |
| Checking only API key/function key | Leaked key permits calls without user authorization | Use identity auth and object-level rights; use keys only for client/quotas if appropriate |
| Overly broad execution role | Handler exploit impacts many cloud resources | Split roles and narrow actions/resources |
| Caller-controlled tenant/user ID | Cross-tenant or cross-object data access | Derive identity from verified context and check server-side ACLs |
| Webhooks lacking signature/replay verification | Forged or replayed events trigger actions | Signatures, timestamps, event IDs, and idempotency |
| CORS treated as authentication | Non-browser clients still call endpoint | Enforce authentication and authorization independently of CORS |
| Function has broad egress and accepts arbitrary URLs | SSRF or access to internal services | Destination allowlists, network egress controls, and URL validation |
| Unbounded concurrency/timeouts/payloads | Resource exhaustion, rising costs, and downstream overload | Quotas, rate limits, concurrency, timeouts, and payload caps |
| Hardcoded secrets or overly broad env reads | Credential leaks via artifacts, configs, or logs | Secret manager, workload identity, and specific read rights |
| Unbounded retries or non-idempotent handlers | Duplicate transactions, queue backlogs, and rising costs | Retry policies, idempotency, and dead-letter queues |
| Unsupported runtime/dependencies | Elevated risk of known vulnerability exploitation | Upgrade runtimes, pin dependencies, and verify artifacts |
| Legacy function versions still invokable | Outdated code or old permissions stay active | Review routes/aliases and revoke unused endpoints/permissions |

Prioritize high when public endpoints can modify sensitive data, execution roles hold broad permissions, gateways can be bypassed, or triggers can be generated by untrusted principals. A public endpoint is not automatically a vulnerability if authentication, authorization, rate limits, and business controls are properly designed; evaluate based on actual impact.

## 16. Example function endpoint record

The example below describes an HTTP function handling customer profile reads via an API Gateway. Values illustrate inventory structure only.

```yaml
function_endpoint:
  id: FUNC-CUSTOMER-READ-001
  service: customer-profile-api
  cloud:
    provider: cloud-provider
    account_or_project: production-account
    region: primary-region
  function:
    name: get-customer-profile
    runtime: supported-runtime-version
    handler: application.handler
    version: production-alias
    timeout: policy-defined
    memory: policy-defined
  endpoint:
    type: http-api-integration
    route: GET /v1/customers/{customer_id}
    visibility: public-through-gateway
    direct_function_invoke: disabled
  invocation:
    caller: authenticated-api-client
    authentication: oidc-jwt
    issuer: configured-trusted-issuer
    audience: customer-profile-api
    required_scope: customers.read
  authorization:
    tenant_source: verified-identity-context
    object_level_acl: enforced
    sensitive_fields: allowlisted
  execution_identity:
    role: customer-profile-reader
    permissions:
      - read-customer-profile-records
      - write-application-logs
    broad_admin_access: prohibited
  network:
    ingress: api-gateway-only
    egress: required-private-services-only
    metadata_access: restricted
  secrets:
    source: managed-secret-store
    secret_scope: function-specific
    values_in_logs: prohibited
  abuse_controls:
    rate_limit: per-client-and-tenant
    max_payload: policy-defined
    concurrency: policy-defined
    timeout_and_retry: bounded
  observability:
    request_id: enabled
    audit: enabled
    sensitive_payload_logging: disabled
  ownership:
    owner_team: customer-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: gateway-route-function-policy-and-runtime-config
    validation_status: owner-confirmed
```

During verification, confirm direct function invocation is genuinely locked, the gateway is the sole calling path, tokens are verified for issuer/audience/scope, `customer_id` is checked against tenant/ACL, and the execution role holds read permissions only on the right resources. `policy-defined` fields must be reconciled against actual configuration.

## 17. Example HTTP handler with input and permission checks

The Python example below illustrates handler structure; token verification and data query functions are assumed to be implemented with maintained libraries/SDKs. Do not decode JWTs manually and trust claims.

```python
def handler(event, context):
    request_id = context.request_id

    # Verify token signature, issuer, audience, expiry and scopes
    # with the configured identity provider or trusted gateway context.
    principal = verify_authenticated_principal(event)
    if principal is None:
        return response(401, {"error": "unauthorized"})

    if "customers.read" not in principal.scopes:
        return response(403, {"error": "forbidden"})

    customer_id = validate_customer_id(
        event.get("pathParameters", {}).get("customer_id")
    )
    if customer_id is None:
        return response(400, {"error": "invalid_request"})

    # Authorization is checked against server-side ownership/ACL data.
    if not can_read_customer(principal, customer_id):
        return response(404, {"error": "not_found"})

    profile = load_minimal_customer_profile(customer_id)
    log_access(request_id, principal.subject, customer_id)

    return response(200, serialize_allowed_profile_fields(profile))
```

In real deployments, `verify_authenticated_principal`, `can_read_customer`, queries, and logging must use organization-approved mechanisms. Do not log tokens or full events. Returning `404` vs. `403` for unauthorized objects must align with the application's anti-enumeration policy.

## 18. Lifecycle and exception management

Function endpoints are often spun up rapidly via infrastructure-as-code or the console and rarely reviewed as functionality evolves. Embed inventorying into function creation, release, modification, and retirement workflows.

A reference lifecycle:

1. **Register:** define purpose, owner, endpoint, triggers, account/project, and data.
2. **Classify:** evaluate visibility, caller types, data, and business actions.
3. **Design:** select auth, authorization, execution role, networking, secrets, and abuse controls.
4. **Review:** inspect code, dependencies, policies, triggers, routes, and downstream systems.
5. **Approve:** confirm public access, broad permissions, exceptions, and external integrations.
6. **Deploy:** version code/configs, audit, and verify live endpoints.
7. **Operate:** monitor invocations, errors, latency, costs, roles, and event sources.
8. **Periodic review:** verify callers, permissions, secrets, runtimes, and triggers are still needed.
9. **Decommission:** remove routes/triggers, revoke invoke permissions, roles, and secrets, then verify no call paths remain.

Exceptions need an owner, rationale, specific endpoint/function, principal, expiration date, compensating controls, and auditing. Never leave public/anonymous flags or admin permissions active indefinitely from a test or migration.

Changes triggering a review include new public URLs, new triggers, new API Gateway routes, expanded execution roles, new secrets, runtime/dependency changes, expanded egress, version/alias traffic shifts, and added downstream integrations.

## 19. Function endpoint inventory checklist

- [ ] Listed all HTTP URLs, API Gateway routes, webhooks, and event triggers.
- [ ] Distinguished direct invocation from indirect invocation.
- [ ] Each endpoint/trigger has caller, owner, environment, region, and visibility.
- [ ] Invocation permissions are constrained to specific principals and functions.
- [ ] No unintended direct invoke paths bypass the gateway.
- [ ] Authentication verifies issuer, audience, expiry, token type, and appropriate scopes.
- [ ] Authorization is checked server-side by tenant, object, and action.
- [ ] CORS is not used in place of authentication or authorization.
- [ ] Webhooks/events enforce signatures, timestamps, replay protection, and idempotency.
- [ ] Event schemas, payload sizes, retries, and dead-letter policies are defined.
- [ ] Execution roles/service accounts are dedicated and hold least privilege.
- [ ] Network ingress/egress, VPC/VNet, private endpoints, and metadata access are reviewed.
- [ ] Secrets come from secret managers/workload identities and are absent from artifacts/logs.
- [ ] Inputs are validated; injection, SSRF, deserialization, and mass assignment are addressed.
- [ ] Timeouts, memory, payloads, concurrency, rate limits, and quotas are capped.
- [ ] Runtimes, dependencies, artifacts, build identities, and deployment approvals are governed.
- [ ] Legacy versions/aliases and unused permissions are revoked.
- [ ] Logs, audits, traces, and alerts do not expose sensitive data.
- [ ] Testing uses principals, accounts, regions, and data within approved scope.
- [ ] Exceptions for public access, broad roles, or external triggers have owners and expirations.

## Conclusion

Function endpoints form the invocation surface of cloud functions, spanning HTTP URLs, API Gateways, webhooks, and event-driven triggers. Inventorying must separate invocation permissions from execution roles, track direct and indirect invocations, and verify caller identities, tenant/object permissions, and input data. Combining gateway policies, least-privilege IAM, network egress controls, secret managers, concurrency caps, idempotent event handling, and safe logging reduces the risk of functions becoming bridges from public endpoints to internal cloud resources. Managing versions, triggers, permissions, and exceptions across the lifecycle ensures every invocation path has an owner, scope, and control evidence.
