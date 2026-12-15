# Trust boundary crossing

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Attack path** chapter. It focuses on identifying points where data, identities, permissions, or commands cross boundaries between zones with different trust levels. When mapping attack paths, each boundary crossing can create opportunities for spoofing, data tampering, privilege expansion, or asset exposure. Therefore, understand clearly what is being trusted, who owns the controls, and which conditions must be verified at each transition point.

## 1. What is trust boundary crossing?

A **trust boundary** is a boundary between two domains that have different security assumptions, controls, or policies. A **trust boundary crossing** occurs when data, requests, identities, credentials, commands, or control flow move from one domain to the other. At that point, the receiving side must re-evaluate trust conditions before allowing the data or action to proceed.

Trust boundaries can appear in many places:

- From a user's browser or mobile device into a public API.
- From the Internet through a reverse proxy, WAF, or API gateway into an internal service network.
- Between two microservices with different identities, permissions, or owners.
- From a workload in one VPC, subnet, or cloud account to another data zone.
- From an application to a message broker, queue, worker, or background processing system.
- From internal systems to SaaS, payment providers, or partner APIs.
- From one tenant to another, or from a standard user to administrative functions.
- From a build/deploy pipeline to registries, production environments, or control planes.

Boundaries do not necessarily align with network perimeters. Two services on the same subnet can still belong to different trust domains if they have different owners, identities, data, or permissions. Conversely, a proxy sitting between two networks may fail to establish a meaningful security boundary if every request continues to be trusted unchanged.

## 2. Identifying trust domains

Do not assign trust levels merely from zone names like `internal`, `private`, or `production`. Describe each domain using verifiable attributes:

| Attribute | Questions to answer |
|---|---|
| Owner | Which team or organization is responsible for operating this domain? |
| Principals | Which users, service accounts, workloads, or partners can send requests? |
| Assets | Which data, APIs, keys, resources, or functions exist inside the domain? |
| Permissions | What can principals read, write, execute, or administer? |
| Controls | Which authentication, authorization, data validation, and monitoring mechanisms apply? |
| Exposure | Can the domain be reached from the Internet, internal networks, other tenants, or pipelines? |
| Consequence | If the domain is compromised, which assets can an attacker reach next? |

For example, a system might include domains for uncontrolled clients, edge gateway, business services, sensitive data, administrative systems, and external vendors. Each domain needs its own policy. Never assume that once a request passes the gateway, all downstream services can trust that request blindly.

## 3. Crossing points and flows across boundaries

A crossing point is where a request or data transfers from a source domain to a destination domain. Catalog crossing points across both data flows and control flows. For each point, record source, destination, data type, principal, protocol, required permissions, pre-forwarding controls, and captured evidence.

```mermaid
flowchart LR
    subgraph EXT[External domain]
        C[Browser / Mobile]
    end
    subgraph EDGE[Edge domain]
        G[Gateway / WAF]
    end
    subgraph APP[Application domain]
        A[API service]
        W[Background worker]
        Q[(Message queue)]
    end
    subgraph DATA[Data domain]
        D[(Sensitive database)]
    end
    C -->|1. Untrusted request| G
    G -->|2. Principal and policy verified at edge| A
    A -->|3. Message with schema and context| Q
    Q -->|4. Worker validates message and permissions| W
    W -->|5. Queries under granted permissions| D
```

The diagram illustrates multiple distinct boundaries. The gateway controls traffic at the edge, yet the API must still verify principal, audience, resource permissions, and data. The worker must also verify message source, message type, tenant, and action permissions; a message sitting in a queue does not automatically become trustworthy.

For each crossing point, answer these questions:

1. Which data or commands are crossing? Are any fields controlled by users or external systems?
2. How is the sender's identity proven? Does the receiver verify issuer, audience, expiration, and credential purpose?
3. Which permissions are required? Are those permissions constrained by resource, tenant, action, and time?
4. Is data validated for schema, size, format, state, and business relationships?
5. Are mechanisms in place against spoofing, tampering, replay, or duplicate delivery?
6. If checks fail, is the request rejected, quarantined, or routed to a handling flow?
7. Is the event audited thoroughly enough for investigation without exposing secrets?

## 4. Why do crossings create attack paths?

Attackers rarely need to break every defensive layer. They find one crossing point with weak controls, then leverage the gained privilege or position to reach the next domain. An attack path can span multiple steps:

```text
Controlled client
    -> sends request with user-modified tenantId
    -> gateway only checks valid token
    -> API trusts tenantId in body
    -> service reads data of another tenant
    -> response returns sensitive information
```

In this example, a valid token proves only an authenticated identity. It does not prove the caller is authorized to access the tenant specified in the body. The flaw occurs at the crossing from the client domain to the application domain and propagates to the data domain because the API fails to enforce resource-level authorization.

Attack types commonly tied to crossing points:

| Attack type | Flaw at boundary | Impact |
|---|---|---|
| Spoofing | Accepting unverified identity or sender source | Attacker impersonates a user, service, or partner |
| Tampering | Accepting data without verifying integrity or schema | Data, state, or commands are altered |
| Repudiation | Missing traces of principal, source, and action | Difficult to determine who performed an operation |
| Information disclosure | Permitting data to cross into an unauthorized domain | Data leakage across tenants, services, or organizations |
| Denial of service | Failing to bound size, rate, or processing cost | Resource exhaustion in the destination domain |
| Elevation of privilege | Trusting source-domain privileges or propagating broad rights | User or workload gains higher privileges than intended |

This is how STRIDE is applied to examine each crossing. A single point can carry multiple risk types simultaneously. For example, a forged webhook involves both spoofing and potential tampering of payment state.

## 5. Designing controls at each boundary

### Identity and context verification

The receiver must verify identity using an appropriate mechanism: verified session, access token, workload identity, certificate, or message signature. For tokens, verify signature, issuer, audience, expiration, and required claims. Never accept self-asserted `userId`, `role`, `tenantId`, or service names from the request as proof of identity.

An authenticated identity must be bound to clear context: principal, tenant, client type, action, resource, and purpose. When forwarding requests to another service, propagate only necessary claims and restrict the token's audience to the exact receiving service. When privilege scope changes are needed, use token exchange or controlled delegation rather than passing raw high-privilege credentials.

### Authorization in the destination domain

The destination domain must enforce authorization by resource and action. Never infer permissions from network location, queue name, proxy-added headers, or the fact that a request came from an internal service. Apply default-deny, least privilege, and tenant checks at the data-processing layer.

For example, a worker holding `invoice:read` does not automatically hold `invoice:refund`. A service authorized to call APIs in tenant A cannot use the same credential to read tenant B. If an intermediate service acts as a deputy, it must verify the original principal's permissions and bound actions performed on their behalf.

### Data and protocol validation

Validate data right at the receiving point before using it in queries, authorization decisions, or business operations. Use explicit schemas, field allowlists, size, type, length, value ranges, and contract versions. Distinguish parsed data from validated data: valid JSON can still contain an unauthorized command.

During protocol or format translation, define explicitly which fields are preserved, stripped, or derived. Never let unverified data become trusted headers, permission claims, commands, file paths, or resource names. Use parameterized queries, context-aware output encoding, and appropriate injection defenses.

### Integrity protection and replay prevention

For messages, webhooks, or state-changing requests, use signatures or MACs per agreed protocol, verify timestamps or nonces when appropriate, and record event IDs for idempotent processing. For workload-to-workload connections, TLS and mTLS protect the channel and authenticate peers; application-layer authorization is still required.

Do not treat transport encryption as proof that content is valid. TLS protects the pipe between endpoints, yet does not stop a legitimate client from sending bad data or a compromised service from abusing existing permissions.

### Rate and impact limiting

Apply rate limits, quotas, timeouts, concurrency limits, request size caps, and processing budgets at abusable crossing points. Separate queues by trust level or criticality when necessary. When verification fails, fail closed or quarantine; never automatically fall back to a mode that skips checks.

### Auditing and monitoring

Log the verified principal, source domain, destination domain, action, resource, policy decision, correlation ID, and timestamp. Protect logs from unauthorized modification, restrict read permissions, and strip tokens, secrets, and unnecessary sensitive data. Monitor denial rates, signature failures, cross-tenant access attempts, permission changes, anomalous traffic, and policy overrides.

## 6. Do not confuse network location with trust level

An internal system can be compromised via workstations, dependencies, service accounts, pipelines, or application vulnerabilities. Therefore, requests from private networks are not inherently trustworthy. Zero trust principles require explicit verification of identity, device or workload, context, and authorization for every protected access.

Network segmentation remains useful for reducing lateral movement and limiting blast radius. However, segmentation is only one layer of control. Every service needs its own identity, bounded permissions, and policy enforcement where resources are accessed. Avoid sharing a single secret or service account across multiple workloads because if one workload is compromised, an attacker can use that credential to cross many boundaries.

## 7. Example: request crossing API, queue, and worker

Suppose a user requests an invoice export. The flow spans browser, API, queue, worker, and database. Each step is a crossing with its own trust conditions.

**Browser to API:** The API verifies session or token, extracts the principal from the credential, checks `invoice:export` permission on the tenant and invoices, and constrains filters and record counts. Never trust tenant IDs or admin flags in the request body.

**API to queue:** The API constructs a message with an explicit schema and version, recording initiating principal, tenant, resource scope, and correlation ID. The message is published using a workload identity authorized to publish to that exact queue. Never place user access tokens or secrets in the payload.

**Queue to worker:** The worker authenticates the broker identity or message origin, validates schema, job type, tenant, and state. The worker re-verifies required permissions or uses short-lived, narrowly scoped delegation. Never assume a message produced by the API is always safe; a queue can hold stale, duplicate, or messages sent by another authorized producer.

**Worker to database:** Queries are constrained by tenant and permitted invoice set. The worker holds read access only to exportable fields. The output file is saved in a private area, encrypted, assigned a TTL, and served via a short-lived download link. File generation and access are both audited.

Simplified pseudocode for the API:

```text
principal = verify_session_or_token(request.credential)
input = validate_export_request(request.body)

authorize(principal, "invoice:export", input.tenant_id)
scope = resolve_allowed_invoice_scope(principal, input)

message = {
    "job_id": new_job_id(),
    "tenant_id": principal.tenant_id,
    "principal_id": principal.id,
    "scope_id": scope.id,
    "schema_version": 1,
    "correlation_id": request.correlation_id
}

publish_with_workload_identity("invoice-export", message)
```

This pseudocode illustrates control points. Real implementations must address message protection, worker-side authorization checks, delegation lifetimes, duplicate job handling, and output file access permissions. If user permissions are revoked before the worker runs, policy must specify whether the worker re-checks current permissions or honors valid delegation issued at job creation.

## 8. Mapping attack paths across multiple crossings

To find attack paths, start from a controllable entry point and follow reachable permissions and connections. At each step, record conditions needed to cross the boundary and controls blocking that step.

| Step | Source domain → destination domain | Assumption or weakness to check | Expected control |
|---|---|---|---|
| 1 | Client → API | Client modifies ID or tenant | Verify principal and resource permissions |
| 2 | API → Queue | Producer can publish arbitrary messages | Workload identity, queue ACLs, and schema |
| 3 | Queue → Worker | Worker trusts all messages or processes replays | Verify origin, version, event ID, and idempotency |
| 4 | Worker → Database | Worker has read access across all tenants | Query scoping, row-level policy, and least privilege |
| 5 | Database → Export storage | File stored publicly or link long-lived | Bucket policy, encryption, and expiring URLs |

Evaluate both successful paths and failure branches. A path might require simultaneous conditions, such as a stolen token combined with overly broad API permissions and misconfigured queue ACLs. Clearly record exploitation conditions, target assets, impact, detectability, and chain-breaking controls.

Prioritize remediation by sensitivity of the final asset, reachability from entry points, attainable privilege level, number of boundaries crossed, and ease of detection. A weak crossing leading to public data is typically less severe than a weak crossing leading to a secret store or control plane.

## 9. Testing crossing points

Test both boundary by boundary and end-to-end along the path. Execute only against authorized systems, tenants, and environments. A baseline test suite includes:

1. Send requests missing credentials, with invalid signatures, expired, wrong issuer, or wrong audience; the destination domain must reject.
2. Use a valid principal while altering tenant, resource ID, role, or scope; the destination domain must not permit privilege escalation.
3. Send requests from the internal network or another service account; callers must not automatically gain permissions just by originating from a private network.
4. Send messages with invalid schema, wrong version, oversized payloads, or unsupported privilege fields; the worker must reject or quarantine.
5. Replay messages, webhooks, or sensitive commands; no repeated side effects beyond idempotency policy.
6. Attempt using workload A's credential to access APIs or queues granted only to workload B; access must be denied.
7. Simulate a compromised intermediate service and inspect permission boundaries, egress, data scope, and blast radius.
8. Inspect logs to confirm principals and crossing points are traceable without leaking tokens or sensitive data.
9. Revoke permissions while a job is queued; verify the worker enforces the intended delegation and current-permission policy.
10. Test failure paths such as timeouts, queue retries, dead-letter queues, and policy errors to ensure no branch bypasses checks.

Results should be logged by crossing ID, source domain, destination domain, principal, test input, expected policy, actual result, and evidence. When defects are found, identify missing controls and downstream attack paths they could open.

## 10. Trust boundary crossing review checklist

- [ ] Trust domains are defined by owner, principals, assets, permissions, and controls.
- [ ] Crossing points are cataloged for both data flows and control flows.
- [ ] Every crossing verifies identity and appropriate audience.
- [ ] Destination domains check authorization by resource, tenant, and action.
- [ ] Data is validated for schema, size, version, and business state.
- [ ] Permissions are never inherited solely from private networks, gateways, or queue placement.
- [ ] Tokens, messages, and credentials have appropriate scopes, lifetimes, and replay protection.
- [ ] Rate limits, quotas, timeouts, and impact caps exist at abusable points.
- [ ] Logs and audits trace crossings sufficiently without leaking secrets.
- [ ] Attack paths are evaluated from entry points to final assets with chain-breaking controls.
- [ ] Spoofing, tampering, replay, cross-tenant, and privilege escalation cases have been tested.
- [ ] Boundaries and policies are reviewed when architecture, owners, permissions, or data flows change.

## Conclusion

Every time data, an identity, or a command crosses a trust boundary is a checkpoint requiring verification. Clearly define source and destination domains, prove identity, enforce authorization where resources are used, validate data, and audit outcomes. When crossing points are consistently defended, attackers find it far harder to pivot from an initial entry point to higher-value assets.
