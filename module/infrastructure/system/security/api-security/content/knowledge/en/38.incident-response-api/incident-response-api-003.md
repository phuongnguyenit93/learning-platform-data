# Blocking Endpoints or Clients with Minimal Scope

In the **Incident Response API** chapter of the `SECURITY_API_SECURITY` module, containment is the step that limits impact when an API, credential, client, or business flow is actively exploited. The goal is to stop dangerous behavior from continuing while keeping unrelated functionality operating normally. If only one client's API key is known to be exposed and the entire API is shut down, the system can cause greater disruption than the initial incident. Conversely, if only one IP is blocked while the attacker uses multiple credentials or proxies, containment is insufficient.

Select the smallest blocking point provably sufficient: a credential, an OAuth client, an operation, a route/version, a tenant, a type of side effect, or a dependency. Scope must be justified by evidence, applied at the enforcement point that actually protects requests, have an owner, have a review deadline, and include a way to verify bypass paths no longer work.

Containment does not replace root-cause investigation or vulnerability remediation. It is a controlled temporary measure to reduce damage, preserve operational capability, and buy time for safe fixes.

## 1. Why Is Least-Scope Containment Necessary?

An API typically serves multiple clients, tenants, and operations on shared infrastructure. An incident may affect only a small subset of that surface:

- One partner exposes an API key dedicated to their integration.
- One export endpoint has an object authorization flaw while other read/write endpoints remain safe.
- One OAuth client is compromised while other clients using the same API remain normal.
- One tenant abuses an expensive report-generation endpoint.
- An older version lacks new validation while the newer version is already patched.
- One outbound integration is abused for SSRF against internal network ranges.
- One mutation type causes duplicate side effects due to retries while read operations are unaffected.

If containment is too broad, consequences can include outages for unrelated customers, disrupted in-flight transactions, SLA breaches, backlogs, or obstructed investigations. If containment is too narrow, the attacker can switch credentials, route aliases, tenant contexts, or invocation methods to continue exploitation.

### 1.1. Scope Selection Principles

1. **Block the exact harmful behavior:** identify the exploited operation, action, resource, and side effect.
2. **Bind to verified identity:** use server-authenticated credential, client, or workload identities; do not trust self-declared `clientId` values in bodies or headers.
3. **Narrow based on evidence:** restrict by tenant, client, or route only when data supports that scope.
4. **Preserve security invariants:** never open a weaker path to maintain availability.
5. **Ensure observability and reversibility:** every containment change needs auditing, metrics, an owner, and removal criteria.
6. **Expand quickly when needed:** if evidence shows initial scope is insufficient, increase blocking levels using predefined escalation criteria.

### 1.2. Availability Must Not Come at the Cost of Dropping Authorization

During an incident, it may be necessary to pause an operation or switch to read-only mode. Never drop object authorization, tenant isolation, signature verification, or authentication just to "keep the API running." A fallback that exposes data or permits unauthorized writes can turn a localized incident into a wider breach.

If permissions for a sensitive operation cannot be verified, fail closed on that operation and keep independent operations running only if they can be proven safe.

## 2. Identifying the Right Target to Block

Before modifying gateway or application configurations, describe the incident using verifiable dimensions. Do not use vague terms like "API under attack" as the blocking scope.

### 2.1. Common Scope Dimensions

| Dimension | Example | When Appropriate |
|---|---|---|
| Credential | An API key, refresh token, certificate fingerprint | A specific secret is exposed or used without authorization |
| OAuth client/workload | Verified `client_id`, service account, workload identity | An application/service is compromised |
| Principal | Specific user or service principal | A specific identity performs abnormal behavior |
| Tenant/account | A single tenant or customer account | Evidence shows behavior or data relates only to that tenant |
| Operation | `orders.export`, `users.invite`, `payment.refund` | A specific feature has a bug or is being abused |
| Route/method/version | `POST /v1/reports`, legacy alias | A specific HTTP path is exploited |
| Resource scope | A project, object family, or region | Flaw affects only one resource group and policy supports restricting it |
| Side effect/dependency | SMS send, export job, URL fetch, payment provider | Dangerous behavior can be stopped at a downstream boundary |
| Network source | Egress IP, CIDR, mTLS peer | Only when the network source is a reliable and stable signal |
| Global service | Entire API or service | Only when narrow scoping cannot be made safe or compromise is systemic |

### 2.2. Do Not Confuse Client Identity with Caller-Supplied Headers

Headers such as `X-Client-Id`, `X-Tenant-Id`, `X-User-Id`, or JSON fields with the same names are merely untrusted inputs until bound to a verified credential. Client-scoped containment must rely on identity derived from OAuth client authentication, an API key registry, mTLS certificate mapping, or verified workload identity.

If a gateway verifies a credential and injects an internal identity header, ensure the gateway strips any identically named headers sent from the Internet and that services accept traffic only across protected trust boundaries. If a service can be called directly, it must authenticate upstream callers itself or require service-to-service credentials; never trust a header merely because it begins with `X-Internal-`.

### 2.3. IP Addresses Are Only One Signal

Blocking IPs can help when attack traffic originates from a concentrated source, but IPs can be shared across NATs, proxies, or mobile carriers, or change constantly. An attacker can rotate IPs; conversely, blocking an IP can disrupt many legitimate customers.

Prioritize verified credentials/principals and per-operation behavior. Use IP/CIDR as a supplementary layer when supported by evidence, with a time limit and collateral impact assessment. Never use client-supplied `X-Forwarded-For` values as a blocking basis unless the proxy chain is properly configured and verified.

### 2.4. Distinguishing Abuse from Legitimate Traffic Spikes

A tenant can generate high request volume due to batch jobs, client retries, or business campaigns. Before disabling a client, correlate operations, rates, errors, credentials, user-agents, timestamps, deployments, and business events. Where possible, apply quota or concurrency caps before locking out an entire client.

## 3. Choosing the Smallest Effective Containment Control

Containment should be applied where sufficient context exists and along every path reaching the dangerous behavior. Multiple layers may be used, each with a clear justification.

### 3.1. Decision Table

| Evidence | Priority Control | Expected Scope |
|---|---|---|
| Specific API key exposed | Revoke/rotate key; keep other clients active | Credential |
| OAuth client compromised | Disable client or revoke grants/tokens by client | OAuth client |
| User account taken over | Revoke sessions/refresh tokens, step-up, or disable principal | Principal |
| Operation has BOLA/IDOR | Pause operation or tighten policy at service boundary | Operation/resource |
| Old route version bypasses controls | Block old route/version after checking aliases | Route/version |
| Tenant generates abnormal load | Tenant-scoped rate/concurrency/quota limits | Tenant + operation |
| URL fetch abused for SSRF | Temporarily disable URL-fetch operation or deny destination class | Side effect/destination |
| Provider causes retry storm | Circuit breaker/queue pause for that dependency | Dependency/queue |
| Multiple services compromised via shared trust root | Disable trust root/credential family; potentially expand globally | Identity boundary |
| Scope unknown and data actively exfiltrated | Block sensitive operations or affected listeners; escalate | Temporarily broader |

### 3.2. Block the Credential Before Blocking the Entire Client

If a client holds multiple credentials and only one key is exposed, revoke that exact key. If an attacker gained permission to create new keys or compromised the entire client secret, disable the OAuth client/service account and handle related tokens/grants. Verify key rotation does not destroy evidence or inadvertently leave the old credential active.

### 3.3. Block the Operation Before Blocking the Entire API

If an export endpoint has a bug, temporarily return `503`/`404` per contract for that operation, disable the export feature, or require additional approval. Unrelated read/write operations can continue operating if the shared security boundary is verified safe.

Operation-based blocking must cover all route aliases, methods, API versions, GraphQL mutations, RPC methods, and background jobs capable of triggering the same side effect. Do not block only one obvious path at the gateway.

### 3.4. Block by Tenant When Evidence Is Tenant-Scoped

Tenant-level containment fits when abuse is tied to a verified tenant. Apply limits or suspensions on the server-authenticated tenant context. Never extract the tenant ID from the body or query to decide which tenant to block, as an attacker can alter that value to evade policy or trigger denial of service against other customers.

If the incident is a cross-tenant authorization bug, review all potentially affected operations and tenants; blocking only the tenant sending abnormal requests does not prevent an attacker from reading other tenants' data via another tenant account.

### 3.5. Block Side Effects at the Downstream Boundary

When an API sends SMS, processes payments, exports files, triggers webhooks, or performs outbound URL fetches, that side effect can be paused via circuit breakers, queue pauses, provider quotas, or adapter policies. This is useful when requests still need to be accepted and recorded without executing external effects.

Clearly define what status the API returns: reject immediately, `202` with pending status, or `503` for client retry. Never return success if the side effect did not occur; never retry automatically if the prior call's outcome is unknown.

## 4. Runbook: From Detection to Containment

A concise runbook with clear owners prevents ad-hoc actions under time pressure.

### 4.1. Step 1 — Confirm Signal and Urgency

Gather minimal details:

- Start time and detecting system.
- Affected API family, operation, method/path/version, or message type.
- Verified credential/client/principal/tenant if available.
- Indicators: abnormal access, data exposure, privilege escalation, SSRF, resource abuse, or duplicate side effects.
- Request count, success/failure rate, and potentially affected data or tenants.
- Recent deployments or configuration changes near the start time.

Do not wait for full root cause before containing if active exfiltration or dangerous side effects are occurring. Clearly distinguish verified facts from hypotheses.

### 4.2. Step 2 — Preserve Evidence Before and During Changes

Save relevant logs/audits/traces per retention and incident procedures; snapshot gateway configs, policies, key registries, and deployment versions before editing if possible. Log timestamps, operators, and changes. Do not export sensitive payloads into unprotected tickets or chats.

If a credential is likely exposed, never copy the secret value into incident notes. Record a fingerprint/key ID or safe reference. When emergency revocation is needed, prioritize revoking before completing full analysis.

### 4.3. Step 3 — Write a Containment Statement

Before applying changes, state the plan in a single verifiable sentence:

> Block `POST /v2/reports/export` for verified OAuth client `reporting-partner-17` because its credential was exposed; other clients and report-read operations remain permitted under current policy.

A good containment statement specifies:

- What is blocked.
- Who/which conditions are blocked.
- At which enforcement point.
- Why evidence supports that scope.
- Owner and re-evaluation time.
- What test proves the block works without impacting out-of-scope traffic.

### 4.4. Step 4 — Apply Controls and Verify Immediately

After making changes:

1. Send test requests using the blocked credential/client/operation in a test environment or permitted canary.
2. Send requests using unrelated clients/operations to confirm no unintended blocking occurs.
3. Test aliases, versions, methods, or equivalent async paths.
4. Check that downstream side effects have stopped or are bounded.
5. Verify metrics, audits, and logs confirm the new policy is enforced.

Never conclude containment succeeded just because the control plane reported "configuration updated." Require proof from the data plane or live requests.

### 4.5. Step 5 — Monitor and Adjust Scope

Track blocked requests, impacted legitimate traffic, queue backlogs, provider costs, error rates, and signs of the attacker shifting to other credentials or routes. If the attacker pivots, expand scope in a targeted way. If false positives arise, adjust based on evidence and audit the change; never disable the entire control simply to reduce alert noise.

## 5. Containment by Credential and Client Identity

Credential compromise typically requires rapid action because the attacker can continue calling the API like a legitimate client.

### 5.1. API Keys

When an API key is exposed:

1. Identify the key by key ID/fingerprint in the secret registry; do not search by copying secrets into logs.
2. Revoke the exposed key at the actual verification point.
3. Check whether the key is shared across multiple integrations/tenants.
4. Issue a new key over a secure secret-delivery channel to the legitimate owner.
5. Monitor requests from both old and new keys, including caches or replicas that may still hold stale state.
6. Verify the old key is no longer accepted at gateways, applications, or auxiliary services.

Never create a new key while leaving the old key active indefinitely. If an overlap period is required for migration, enforce a short deadline, restricted scope, and alerts when the old key continues to be used.

### 5.2. OAuth 2.0 Clients

If a `client_id` or client secret is compromised, disable the client or revoke credentials/grants per authorization server capabilities. Check issued access tokens:

- Opaque tokens can be invalidated via introspection/session state if resource servers check status.
- Stateless JWTs may remain valid until `exp` if resource servers only check signatures and claims. Evaluate `jti` denylists, client block policies, token lifetimes, or introspection for early revocation.
- Refresh tokens must be revoked/rotated; detect reuse if supported.
- Client credentials grants require rotating secrets or certificates and verifying all replicas pick up the new configuration.

Never assume disabling a client automatically invalidates all issued access tokens. Verify the actual semantics of both the authorization server and resource servers.

### 5.3. mTLS Certificates and Workload Identities

When a certificate is exposed, revoke the certificate/serial or update trust policies and check OCSP/CRL/caches per infrastructure mechanics. When using SPIFFE/workload identity or cloud workload identity, disable the compromised principal or binding. Verify service meshes, gateways, and direct services all enforce the revocation state.

Certificate rotation can disrupt legitimate workloads. Prepare replacement certificates through trusted channels and check identity mappings before restoring traffic.

### 5.4. User Sessions and Refresh Tokens

For compromised users, revoke sessions/refresh tokens and require re-login or step-up authentication per risk policy. If only a single session was exposed, locking the entire account is not always necessary; if evidence indicates account takeover or compromised recovery channels, expand containment across the account and related credentials.

Never use a request ID or a URL user ID as the basis for revocation. Actions must rely on verified principal, session, or token identifiers.

## 6. Containment by Endpoint, Operation, and API Version

When a vulnerability resides in one function, blocking that specific operation causes less impact than shutting down the whole service.

### 6.1. Blocking at the Gateway

Gateways can apply deny rules by method, route template, version, client identity, or scope. Conceptual configuration example:

```yaml
emergencyPolicy:
  id: incident-2026-041
  expiresAt: "2026-11-18T23:00:00Z"
  match:
    clientIdentity: "reporting-partner-17"
    method: "POST"
    routeId: "reports-export-v2"
  action: DENY
  response:
    status: 503
    code: "OPERATION_TEMPORARILY_DISABLED"
```

This is pseudoconfiguration; syntax and semantics depend on the gateway. `clientIdentity` must be derived by the gateway from verified credentials. `routeId` should reference a managed route identifier rather than an arbitrary path regex. Rules need an expiry, owner, audit trail, and tests for out-of-scope traffic.

### 6.2. Blocking Inside the Application Service

If an operation has multiple entry points (REST, GraphQL, RPC, workers), policy at the application service/domain boundary covers paths better than the gateway alone. For example, an `ExportPolicy` can reject exports in incident mode for a verified client or tenant.

Do not just add an `if` check in a single controller. The same business logic may be invoked by scheduled jobs, message consumers, internal endpoints, or other API versions. Centralize policy at the service boundary and test all adapters.

### 6.3. Controlled Feature Flags / Kill Switches

Kill switches can temporarily disable an operation. They require:

- A specific key/operation, not an ambiguous global boolean.
- Owner, incident reason, modifier, and timestamp.
- Mandatory expiry or review deadline.
- Safe default value if the config store is unavailable.
- Known propagation time and enforcement status per instance.
- Audits and metrics on blocked requests.
- Tests confirming only the intended operation is affected.

Never use `disableSecurity=false` or `skipAuthorization=true` as containment patterns. Kill switches must reduce permissions/behavior, never bypass controls.

### 6.4. Legacy API Versions and Route Aliases

When V1 has a vulnerability but V2 is safe, V1 or the affected operation can be temporarily blocked while guiding consumers to migrate. Before applying, check:

- Paths, hosts, header-based version negotiation, and aliases.
- HTTP methods and method overrides if supported.
- Gateway rewrites and direct service routes.
- GraphQL fields/mutations or RPC methods invoking the same service.
- Background jobs or message consumers that may trigger legacy logic.

Never automatically redirect V1 requests to V2 if semantics, authorization, or payload mappings differ. Redirects can cause clients to resend credentials/bodies to unintended endpoints.

## 7. Containment by Tenant, Quota, and Resource Abuse

When a tenant or integration causes abnormal load, throttling or restricting an operation may be preferable to immediately disabling the entire account.

### 7.1. Throttling Escalation Order

Depending on severity, consider:

1. Reducing concurrency for resource-intensive operations.
2. Lowering quotas per verified tenant/client.
3. Capping batch sizes, export sizes, or processing durations.
4. Pausing enqueuing of new jobs while still allowing status reads on existing jobs.
5. Blocking a specific operation.
6. Suspending the client/tenant if abuse continues or data is at risk.

This is not a mandatory sequence for all incidents. If data is actively being exfiltrated or unauthorized payments are occurring, deny immediately rather than rate-limiting. Select controls based on impact, not implementation convenience.

### 7.2. Rate Limits Must Use Trusted Identity

Buckets can be keyed by client, principal, tenant, and operation. These keys must come from verified authentication context. Never let callers change `tenantId` or `clientId` to obtain a fresh bucket.

Combine request counts with cost units: one export request can cost far more than one metadata read. Also monitor concurrency, queue age, and provider usage; gateway-only rate limits may fail to stop downstream fan-out.

### 7.3. Preserving Essential Flows

If a tenant must be suspended, identify essential operations such as reading incident status, downloading contractually required data, or account administration endpoints. Any exceptions must have explicit authorization, auditing, and limits; never create a generic "support bypass" with read access across all tenants.

## 8. Containment for SSRF and Outbound Requests

When a URL fetcher or integration endpoint is exploited, containment should sit at the outbound boundary so all calling paths are protected.

### 8.1. Pause Fetch Functionality by Operation

If URL policy safety cannot yet be proven, temporarily disable preview, import, or callback validation features that accept URLs. APIs that perform no outbound requests can stay online. Error messages must not reveal internal IP ranges or specific rules that attackers could use for probing.

### 8.2. Block Destination Classes at Egress

Egress firewalls/proxies can block loopback, private, link-local, metadata, and unapproved destinations. This is a supplementary layer; the application must still validate schemes, DNS results, redirects, ports, and pin request addresses. Do not rely solely on static IP blocklists if cloud/network environments use specialized ranges.

### 8.3. Do Not Forward Credentials or Correlation Data to Untrusted Hosts

During containment, audit outbound headers. Never forward Authorization headers, Cookies, internal request IDs, trace baggage, or service credentials to user-configured URLs. If secrets were sent to an untrusted host, treat it as a credential exposure: revoke/rotate and inspect receiver-side logs if applicable.

## 9. Containment for Async Jobs, Queues, and Side Effects

An HTTP endpoint may return `202` before a worker executes the action. Blocking the producer route does not automatically stop already-enqueued messages.

### 9.1. Stop Enqueueing and Handle Backlogs

If jobs are causing harm:

- Pause producers or operations creating the jobs.
- Pause specific consumers or handlers if needed.
- Retain messages in queues/quarantine; do not bulk-delete them.
- Identify which messages are processed, in-flight, pending, or have unknown outcomes.
- Prevent automatic redrives during the investigation.
- Reconcile side effects with providers/databases before resuming.

### 9.2. Do Not Delete Evidence to Clean Queues

Messages can be vital evidence. Use quarantine/DLQs with ACLs, retention, and auditing. If payloads contain secrets/PII, protect or redact working copies per incident procedures while keeping necessary evidence under controlled access.

### 9.3. Idempotency and Ambiguous Outcomes

If a payment, email, or SMS might have been received by a provider before a timeout, do not blindly retry when restarting consumers. Look up provider references, idempotency keys, and business state. Record `UNKNOWN`/reconciliation states when outcomes cannot yet be determined.

### 9.4. Controlled Redrive

Redrive only after root causes are fixed and current schemas/authorizations are verified. Preserve original message IDs, and check expiry, tenant, and permissions at execution time. Start with small batches, rate limits, and stop conditions; never replay the entire backlog at once.

## 10. Spring Example: Operation Kill Switch and Client Policy

The example below illustrates placing a policy at the service boundary. It does not replace authentication or object authorization.

```java
public record VerifiedClient(String clientId, String tenantId) {}

public interface IncidentPolicy {
    void requireOperationEnabled(
            String operation,
            VerifiedClient client);
}

@Service
public class ReportExportService {
    private final IncidentPolicy incidentPolicy;
    private final ReportAuthorization authorization;
    private final ReportRepository reports;

    public ReportExportService(
            IncidentPolicy incidentPolicy,
            ReportAuthorization authorization,
            ReportRepository reports) {
        this.incidentPolicy = incidentPolicy;
        this.authorization = authorization;
        this.reports = reports;
    }

    public ExportResult export(
            UUID reportId,
            CurrentPrincipal principal,
            VerifiedClient client) {

        incidentPolicy.requireOperationEnabled("reports.export", client);
        Report report = reports.findByIdAndTenantId(
                reportId, principal.tenantId())
            .orElseThrow(ResourceNotFoundException::new);
        authorization.requireCanExport(principal, report);
        return createExport(report, principal);
    }
}
```

`VerifiedClient` must be constructed from verified authentication context; never bind it directly from request bodies or headers. `IncidentPolicy` only decides whether the operation is under containment. Object authorization and tenant-scoped lookups still execute afterward. If a client cannot be identified in context, the policy must fail closed for operations requiring client identity.

### 10.1. Policies with Expiry and Audit

A policy record can include `incidentId`, operation, client/tenant scope, action, owner, `createdAt`, `expiresAt`, reason code, and version. Upon expiration, a sensitive operation should not automatically reopen without review; it can transition to requiring incident owner confirmation. Creation, modification, disabling, and expiry must all be audited.

### 10.2. Avoid Overly Long Policy Caching

If each instance caches incident policies, revocations/denies may not take effect immediately. Use short TTLs, push invalidations, or a control plane with well-understood consistency. For severe incidents, local emergency deny lists or independent egress/gateway controls may be needed. Monitor config versions and propagation lag across instances.

### 10.3. Do Not Make the Control Plane a Single Point of Failure

If the policy store is unavailable, behavior must be defined per operation class. Sensitive operations can fail closed; read-only/low-risk operations may use last-known-good policies for a bounded window if allowed by the threat model. Never allow stale caches indefinitely or default to allow when failing to fetch an emergency deny policy.

## 11. Verifying Containment at the Data Plane

A configuration change does not prove the attacker is blocked. Both blocked paths and legitimate paths must be tested.

### 11.1. Negative Verification

- Revoked credentials fail authentication across all gateways and regions.
- Disabled OAuth clients cannot obtain new tokens; old tokens follow verified semantics.
- Blocked operations are denied across all versions, aliases, methods, and protocol adapters.
- Throttled tenants/clients cannot alter headers/bodies to obtain fresh buckets.
- URL fetch cannot reach blocked destinations via redirects or DNS variations.
- Queue consumers do not execute messages falling within containment scope.

### 11.2. Positive Verification

Call with unrelated clients, tenants, and operations to confirm they are not blocked inadvertently. Verify read-only operations still work if kept enabled. Confirm health/monitoring paths continue serving operations without exposing sensitive information.

### 11.3. Side-Effect Verification

For mutations, exports, payments, or outbound calls, verify no new side effects occur after the containment timestamp. Inspect databases, outboxes, queues, provider dashboards/references, and audit events. An HTTP `403`/`503` alone is insufficient if the request already enqueued a job before being blocked.

### 11.4. Checking Fallback/Direct Enforcement Points

Verify requests cannot reach services directly via internal load balancers, alternate ports, legacy hostnames, alternate gateways, or debug routes. If the gateway is the sole enforcement point, network policies must block gateway bypass. If services enforce directly, verify every instance has received the policy.

## 12. Communication, Ownership, and Containment Changes

Incident response needs accountable owners for decisions and re-evaluation times. Never let emergency rules become forgotten permanent configurations.

### 12.1. Recording the Containment Record

Each change should capture:

- Incident/reference ID.
- Evidence and confidence level.
- Blocked scope and preserved scope.
- Enforcement points and policy/config versions.
- Requester, approver, and executor per organizational procedure.
- Effective time and expiry/review time.
- Negative, positive, and side-effect verification results.
- Customer/consumer impact and communication owner.
- Conditions for rollback or reopening.

Never record secrets, tokens, or raw PII in the record. Use key IDs, certificate serials, or masked references.

### 12.2. Notifying Affected Consumers

Notifications should state the affected operation/client scope, timeframe, response codes, required actions, and support channels. Do not disclose exploit details, detection thresholds, or network topology that could help an attacker adapt. Never send external notifications without approval from incident/comms owners per procedure.

### 12.3. Managing Exceptions

If a consumer needs a temporary exception, scope it by identity, operation, tenant, and duration. Exceptions require an owner, justification, compensating controls, auditing, and expiry. Never create generic bypasses based on IP or secret headers.

## 13. Service Recovery and Lifting Containment

Lifting a rule is also a security decision. Never automatically reopen simply because alerts dropped or a TTL expired.

### 13.1. Reopening Criteria

Before lifting containment, verify:

- Root cause is fixed or an approved compensating control is in place.
- Credentials are rotated/revoked and legitimate clients have moved to new credentials.
- Authorization, validation, SSRF, or quota policies have been tested across all entry paths.
- Backlogs/queues are triaged; expired or duplicate messages are handled.
- Data/provider reconciliation is complete for side effects with unknown outcomes.
- Monitoring/alerts are ready to detect recurrence.
- Consumers and support know the conditions for returning to normal operation.

### 13.2. Stepwise Reopening

1. Enable for a canary client/tenant with verified identity.
2. Enable the operation with low quota/concurrency if appropriate.
3. Observe error rates, authorization denials, abuse signals, and downstream side effects.
4. Expand in small batches while guardrails remain stable.
5. Remove temporary rules after verifying all instances are synchronized.
6. Close the incident containment record and store evidence.

If signs of recurrence appear, halt the rollout and return to the known-safe containment state. Never let conflicting rules coexist without an owner.

### 13.3. Never Roll Back to a Vulnerable Configuration

Rolling back an application can reintroduce versions lacking authorization or validation. Before rolling back, verify the security invariants of the older version. If the older version is unsafe, keep controls at the gateway/service boundary or deploy a compatible hotfix; never reintroduce a vulnerability just to restore availability.

## 14. Sample Scenarios

### 14.1. Partner API Key Exposed

**Evidence:** Authentication logs show one key ID belonging to Partner A used from an unusual source and time; other Partner A keys show no signs of exposure.

**Containment:** Revoke that exact key ID, issue a new key via secure secret delivery, and keep other clients running. If the partner runs multiple integrations, check key scopes and usage before deciding to disable the entire OAuth client.

**Verification:** Old key fails across all regions; new key holds only granted scopes; no new side effects from the old key; alerts monitor continued use of the revoked key.

### 14.2. Export Endpoint Has Object Authorization Flaw

**Evidence:** A Tenant A user can export Tenant B reports by changing IDs. Other read endpoints check tenant scope, but the export path calls a separate repository.

**Containment:** Temporarily disable the export operation or block the exact route/mutation and job handler; keep unrelated read operations running if verified safe. Do not merely block the user who triggered the bug, as any user can exploit the same flaw.

**Verification:** Test Tenant A/B via REST, GraphQL, aliases/versions, and workers; verify no export files/jobs are created and no signed URLs leak. After fixing shared authorization, reopen via canary and then roll out.

### 14.3. Tenant Causes Retry Storm Against SMS Provider

**Evidence:** A verified tenant generates massive send requests; the provider returns `429`; consumers retry in lockstep and queue age rises.

**Containment:** Lower SMS concurrency/quota per tenant and provider, open a circuit breaker, and keep messages in bounded delayed retry. Status-read APIs and other tenants continue operating. Do not purge the backlog or replay immediately when the provider recovers.

**Verification:** Downstream call rate drops; per-tenant budgets enforce limits; messages are not lost; reconcile already-sent SMS and idempotency before redrive.

### 14.4. URL Preview Exploited for SSRF

**Evidence:** Destination policies log requests to link-local/private addresses; redirects or DNS variations may bypass validation.

**Containment:** Disable preview/fetch operations or apply egress denies for destination classes; keep unrelated internal uploads/downloads active. Revoke/rotate credentials if outbound requests sent secret headers to untrusted hosts.

**Verification:** Test redirects, A/AAAA, CNAME, IPv4/IPv6, and DNS rebinding using an isolated resolver/transport; verify no connections reach blocked destinations.

### 14.5. Legacy Version Bypasses New Controls

**Evidence:** V2 enforces tenant authorization while V1 keeps a legacy route reaching the same service.

**Containment:** Block V1 operations/aliases at gateway and application boundaries and notify consumers of migration per procedure. Check header-based versioning, rewrites, and direct routes.

**Verification:** All V1 routes/aliases are blocked; V2 continues enforcing authorization; no automatic fallback routes to legacy paths.

## 15. Monitoring During Containment

Monitor both blocking effectiveness and side effects. A rule may block the attacker while also blocking many legitimate consumers.

Metrics and events should include:

- Blocked request counts by incident rule, operation, and identity category.
- Blocked request rates by verified client/tenant.
- Continued usage of old credentials after revocation.
- Requests shifting to alternate versions, aliases, or routes.
- Downstream side effects before vs. after containment.
- False-positive signals and support errors from legitimate consumers.
- Policy propagation lag and count of instances not yet on the new version.
- Queue backlogs, oldest message age, DLQ depth, and provider costs.
- Changes in `401`, `403`, `404`, `429`, and `503` rates per operation.

Never use tokens, emails, raw payloads, or correlation IDs as metric labels. Use access-controlled events/logs for detailed investigation and bounded-cardinality aggregate metrics.

### 15.1. Alerting When Containment Is Ineffective

Alert when blocked requests continue arriving via another route, revoked credentials remain accepted, policy versions diverge across instances, or side effects keep rising after disabling producers. These indicate enforcement points do not cover every path or caches have not updated.

### 15.2. Alerting When Containment Is Too Broad

Monitor legitimate request rejection rates, impacted unrelated tenants/clients, backlogs, and SLAs. If collateral impact exceeds thresholds, the incident owner should review scope and select a narrower control if doing so preserves blocking effectiveness.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Shutting down the entire API when one key leaks | Disrupts unrelated clients | Revoke the exact credential/client |
| Blocking only by IP | Attacker changes IPs; NAT harms other customers | Base on verified identity; IP as a secondary layer |
| Trusting `X-Client-Id` from request | Attacker spoofs clients or triggers wrong lockouts | Derive identity from authentication context |
| Blocking only one path | Aliases, versions, GraphQL, or workers remain active | Inventory all adapters and side effects |
| Blocking at gateway while service has direct routes | Enforcement point bypassed | Network isolation and service-side policy |
| Disabling whole tenant when one operation is abused | Wide impact and hard recovery | Operation-scoped quota/deny first if sufficient |
| Disabling authorization to keep availability | Expands data exposure | Fail closed on sensitive operations |
| Disabling JWT client while old tokens remain valid | Attacker keeps using issued tokens | Verify revocation semantics/JTI/TTL/introspection |
| Kill switches without expiry/owner | Emergency rules become permanent config | Owner, audit, expiry, and review |
| Control plane reports updated but data plane unchanged | Requests pass through stale instances/caches | Verify across every region/instance |
| Deleting queues to stop abuse | Loses evidence and legitimate transactions | Pause/quarantine, triage, and reconcile |
| Redriving whole backlog at once | New retry storm and duplicate side effects | Batching, rate limits, idempotency, stop conditions |
| Reopening just because alerts dropped | Root vulnerability remains | Root-cause fix and security regression before recovery |

## 17. Containment and Recovery Checklist

### When Starting an Incident

- [ ] Identify affected operations, routes/versions, side effects, and data.
- [ ] Verify client/principal/tenant from authentication context, not self-declared inputs.
- [ ] Record evidence, timestamps, confidence, and unverified hypotheses.
- [ ] Preserve logs/audits/config snapshots per incident procedure.
- [ ] Write a containment statement specifying scope, enforcement point, owner, and review time.

### When Applying Containment

- [ ] Select the smallest effective credential/client/operation/tenant/dependency control.
- [ ] Revoke credentials at the actual verification point; check issued tokens and caches.
- [ ] Cover route aliases, API versions, methods, GraphQL/RPC, and async workers.
- [ ] Maintain authentication, authorization, tenant isolation, and validation.
- [ ] Kill switches have owners, audits, expiry/review, and fail-safe behavior.
- [ ] Verify blocked requests fail and unrelated requests still succeed.
- [ ] Verify database, queue, provider, and outbound side effects.
- [ ] Monitor propagation lag, false positives, and signs of attackers pivoting paths.

### When Recovering

- [ ] Root cause is fixed or an approved compensating control is active.
- [ ] New credentials issued; old credentials invalidated across all enforcement points.
- [ ] Authorization/validation/SSRF/resource policies have regression tests.
- [ ] Backlogs and ambiguous outcomes reconciled; redrives bounded.
- [ ] Canary client/tenant enabled first; guardrails and stop conditions active.
- [ ] Temporary rules removed with audits; never roll back to weaker config.
- [ ] Incident record contains owners, evidence, impact, changes, and post-incident lessons.

## Conclusion

Effective API containment starts by identifying the exact affected credentials, clients, principals, tenants, operations, and side effects. Choose the smallest enforcement point sufficient to stop dangerous behavior, uphold security invariants, preserve evidence, and verify both blocked requests and unrelated traffic. For credential compromise, inspect already-issued tokens; for async and outbound integrations, address backlogs and in-flight side effects; during recovery, reopen via canaries only after root causes are fixed. Every emergency rule needs an owner, audit trail, and review deadline so temporary measures never turn into long-lived ambiguous configurations.
