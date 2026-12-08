# Testing Deprecated, Shadow, and Internal Endpoints

An API can outlive the application version that created it. An old endpoint marked deprecated yet still public, a test route forgotten after release, or an internal endpoint designed solely for service-to-service traffic can become an access path subjected to less scrutiny than the primary API. These endpoints often lack recent tests, lack clear owners, are absent from current documentation, or rely on the assumption that only the internal network can reach them.

A **deprecated endpoint** is an endpoint announced for replacement or retirement that remains active for a transition period. A **shadow endpoint** is a running route/API not fully managed in inventories, contracts, or release processes. An **internal endpoint** is an endpoint intended for internal workloads, operators, or private networks, not ordinary Internet callers. These three categories can overlap: an internal endpoint can become shadow if nobody knows it exists; a deprecated endpoint may still be called by outdated mobile apps.

Within `SECURITY_API_SECURITY`, assessments must uncover which endpoints are actually reachable, who can call them, which data/actions are allowed, and which paths can bypass the gateway or standard policies. Testing must reconcile inventories, in-application routes, gateway/ingress configs, service meshes, DNS/network exposure, and telemetry. The goal is to remove unnecessary endpoints, bring still-needed endpoints up to the same security baseline, and verify retired routes no longer create bypass paths.

## 1. Distinguishing the Three Endpoint Types

| Type | Status | Common Risks |
|---|---|---|
| Deprecated | Known and announced for replacement/retirement | Legacy clients continue calling; old policies go un-updated; endpoints forgotten past sunset dates |
| Shadow | Exists without inventory/owner/contract or outside standard governance | No security review, no monitoring, test routes exposed publicly |
| Internal | Designed for services, operators, or private networks | Over-trusting internal networks; gateway bypass; missing authentication or object authorization |

Never conclude an endpoint is secure based on route names like `/internal`, `/legacy`, `/debug`, or `/v1`. Inspect runtime behavior and network reachability. Similarly, absence from OpenAPI does not mean a route does not exist; it may be registered via framework annotations, dynamic routers, gateway rewrites, or another service.

### 1.1. Why Are Old and Hidden Endpoints Easily Missed?

- Teams review only new routes in pull requests without auditing running routes.
- Gateways retain old routes while controllers/code changed, or vice versa.
- A service opens an extra management port while inventories list only the application port.
- Mobile apps or partners continue calling old endpoints on separate release schedules.
- Feature flags hide UI elements while backend routes remain active.
- Temporary debug/test routes were added and never removed.
- Internal endpoints rely on source IPs or proxy-forwarded headers without verifying callers.
- Services are directly reachable via ClusterIP, NodePort, load balancers, or internal DNS.
- Older API versions retain weaker authorization rules than newer versions.

## 2. Defining Assessment Scope and Safety Rules

Before testing, clearly establish approved environments, hostnames, services, namespaces, gateways, network ranges, and test windows. Use staging or test environments with synthetic data whenever possible. If verifying production exposure is required, favor side-effect-free requests and coordinate with operations owners.

An assessment plan should document:

- Targets: which services/APIs, environments, domains, and network zones.
- Scope: routes, methods, versions, ports, gateways, and internal listeners.
- Test identities: anonymous, regular user, tenant admin, service account, and operator.
- Data: synthetic tenants/objects and canary markers—no real PII.
- Techniques: inventory reviews, passive traffic analysis, authenticated route tests, and network reachability checks.
- Limits: request rates, concurrency, payload sizes, and prohibited operations.
- Timing: test windows and contacts if impact occurs.
- Stop criteria: latency/5xx spikes, queue backlogs, cross-tenant data appearing, or unintended side effects.

Do not run fuzzing, brute force, heavy load, or invoke endpoints that send payments/emails/delete data in production without explicit approval and dedicated safeguards. To check whether an endpoint is publicly reachable, verifying handshake, status, and safe response headers is typically sufficient.

## 3. Building an Endpoint Inventory from Multiple Sources

No single source reflects the complete attack surface. Cross-check independent sources to uncover missing or unused routes.

| Source | What Can Be Discovered | Limitations |
|---|---|---|
| OpenAPI/Swagger | Contracts and published endpoints | May omit legacy, admin, or dynamic routes |
| Source code/routers | Controllers, annotations, route registrations | Does not always match runtime/gateway config |
| API gateway/ingress configs | Public hosts/paths/methods and rewrites | May miss direct service listeners |
| Service mesh/service registry | Service-to-service routes and identities | Requires cluster configuration read access |
| DNS, load balancers, and firewalls | Hostnames/ports/network reachability | Does not fully describe application semantics |
| Access logs/APM/tracing | Actually invoked endpoints | Misses routes uninvoked within the observation window |
| Client SDKs/mobile binaries | Contracts used by older consumers | Does not cover every integration |
| Deployment manifests | Ports, ingress, actuators, and profiles | May differ from post-deploy runtime state |
| Security test/DAST inventories | Externally discoverable routes | Depends on credentials, crawl coverage, and roles |

### 3.1. Normalizing Endpoint Identity

An endpoint record should distinguish:

- Service and environment.
- Hostname/listener/port.
- HTTP method.
- Route template, e.g., `/v1/orders/{orderId}`.
- API version and operation ID.
- Exposure class: public, partner, internal, management, or test-only.
- Authentication mechanism.
- Function/object/tenant authorization policies.
- Data classification and side effects.
- Owner, consumers, and lifecycle state.
- Review, deprecation, and sunset dates if applicable.

Never use concrete URLs containing object IDs as endpoint identifiers. Route templates reconcile code, gateways, metrics, and tests without creating a separate entry per resource.

### 3.2. Reconciling Discrepancies

Construct route sets from OpenAPI, runtime routers, gateways, and traffic logs, then classify:

- In contract and runtime: governed endpoint requiring policy review.
- In runtime without contract: candidate shadow endpoint.
- In gateway without backend route: stale gateway mapping or misconfigured rewrite.
- In traffic without mappable operation/owner: requires investigation.
- In code without runtime exposure: inspect config and confirm intent.
- No traffic in observation window yet still exposed: candidate requiring owner confirmation—never assume it can be deleted immediately.

Zero traffic over 7 or 30 days does not prove an endpoint has no consumers. Monthly batches, disaster recovery, low-activity partners, or legacy mobile apps may call infrequently.

## 4. Testing Deprecated Endpoints

Deprecated endpoints must be managed across their lifecycle: announcement, consumer measurement, migration, sunset, and removal. Throughout the support period, the endpoint must still comply with current security policies.

### 4.1. Verifying Deprecation Metadata

Check:

- API documentation accurately marks the endpoint/field/version.
- A replacement endpoint or migration guide exists.
- An accountable owner and consumer inventory exist.
- Deprecation and sunset dates align with published policy.
- Responses/headers announce deprecation if supported by the contract.
- Supported SDKs and clients know the end-of-life date.

`Deprecation`, `Sunset`, and `Link rel=deprecation` headers may be used per selected contract. Headers are merely signals to clients; they do not disable endpoints automatically or replace direct consumer notifications.

### 4.2. Security Regression on Older Versions

Test these scenarios:

- Anonymous requests to old endpoints are still denied.
- Tokens with wrong issuer/audience/expiry are rejected.
- Users lacking function permissions cannot execute actions.
- Cross-tenant users cannot read/modify objects.
- Sensitive fields do not appear in legacy responses.
- Mass assignment and input validation match current baselines.
- Rate limits, body limits, and resource budgets are enforced.
- Legacy endpoints do not call downstreams with overly broad service accounts.
- Old endpoints do not bypass gateway authentication or auditing.

If an older version has a security flaw, patch the policy on the old route or disable the route under incident procedures. Never leave vulnerabilities open until the sunset date merely to preserve backward compatibility.

### 4.3. Testing Past the Sunset Date

After the sunset timestamp:

- Old routes no longer dispatch to business handlers.
- Gateways no longer expose old public mappings.
- Services retain no unintended listeners/aliases.
- Old requests receive defined responses, such as `404` or `410`, without falling back to weaker implementations.
- Sunset routes create no side effects or enqueued jobs.
- Caches/CDNs stop serving sensitive responses from old routes.
- Telemetry captures lingering consumers so owners can handle migration.

Status codes must follow contracts and published policies. `410 Gone` indicates permanently retired resources; `404` may be chosen to avoid disclosing routes/objects. Regardless of status code, sunset routes must execute no business logic.

## 5. Detecting Shadow Endpoints

Shadow endpoints are routes that exist without formal governance as part of the API. They may be test, debug, admin, legacy, or accidentally exposed internal routes.

### 5.1. Discovery Sources

- Compare runtime routes against OpenAPI/contract registries.
- Review router mappings and controller annotations in in-scope services.
- Inspect gateway/ingress rewrites, wildcard routes, and path prefixes.
- Inspect management ports, actuator exposure, and debug listeners.
- Reconcile traffic logs against owners/operation IDs.
- Inspect active deployment profiles and feature flags post-startup.
- Search deployed configuration artifacts for test/dev endpoints.

Common route names like `/debug`, `/test`, `/admin`, `/internal`, `/actuator`, `/metrics`, `/env`, `/console`, or `/graphql` are review cues; never treat this list as exhaustive or as proof an endpoint exists.

### 5.2. Common Flaws in Shadow Endpoints

- No authentication because they were called only from an internal frontend.
- Role checks implemented only in the UI, not server-side.
- Shared API keys or default credentials.
- Returning stack traces, environment/configs, or diagnostic dumps.
- Allowing unbounded exports/searches.
- Omitting tenant scopes or field masking.
- Lacking rate limits, auditing, or alerts.
- Accepting unintended HTTP methods.
- Wildcard CORS or reflecting arbitrary `Origin` headers.
- Running under a dev profile exposed on a production listener.

### 5.3. Verifying Owner and Purpose

Upon finding an uninventoried route, never assume it is dead code. Trace owners via project-provided service/team metadata, commit/deployment ownership, and traffic patterns. Record purpose, consumers, data sensitivity, authentication, and side effects. If no owner can be identified, log it as a finding requiring remediation, restrict access per policy, and require owner confirmation before keeping it.

## 6. Testing Internal Endpoints and Gateway Bypass Risks

Internal endpoints are typically intended for calls exclusively from private-network services. However, private networks do not guarantee trustworthy callers. Compromised workloads, SSRF from public services, or network misconfigurations can let attackers reach internal routes.

### 6.1. Checking Actual Exposure

Determine whether endpoints are reachable via:

- Public DNS/load balancers/ingress.
- Public application listeners.
- Management listeners or management ports.
- ClusterIP, NodePort, or service mesh routes.
- Internal DNS from other workloads.
- Direct pod/container ports.
- Reverse proxy routes or path rewrites.
- Admin VPN/bastion/zero-trust access paths.

Compare intended exposure against actual reachability from authorized test network zones. An intended-internal endpoint reachable publicly is a critical finding; an endpoint reachable only inside the cluster still requires authentication and authorization appropriate for workload callers.

### 6.2. Testing for Gateway Bypass

When gateways enforce authentication, rate limits, or request validation, test whether backend services can be invoked directly. Key questions:

- Does the backend listener have an unexpected public IP or port?
- Do firewalls/security groups allow only approved gateways or service identities?
- Does the service independently verify tokens/audiences/issuers, or trust gateway headers blindly?
- Can Internet clients spoof identity headers over direct paths?
- Do other routes inside the cluster reach the same controller without passing through policy?
- Are health/management listeners confused with application listeners?

Never treat headers like `X-Authenticated-User`, `X-User-Role`, or `X-Tenant-Id` as trustworthy if backends can receive direct client traffic. Gateways must strip caller-supplied headers and re-issue them over trusted channels; backends must verify the gateway caller or token/delegation context.

### 6.3. Internal Does Not Mean Permit-All

Service-to-service requests still require workload identities, mTLS, or tokens with appropriate audiences/scopes. Receiving services must verify:

- Which workload caller is connecting?
- Which functions is the caller permitted to invoke?
- Which tenant/resource scopes are permitted?
- Is there a delegated user context, and is that delegation valid?
- Do messages/requests possess required integrity and freshness?

Never grant admin rights to every workload simply because it resides inside the cluster. Use dedicated service accounts and least privilege.

## 7. Testing Management, Health, and Diagnostic Endpoints

Management endpoints can disclose state, configurations, or operational actions. Classify endpoints carefully:

| Endpoint Family | Potential Data/Actions | Controls to Review |
|---|---|---|
| Health/liveness | Process/dependency status | Public only with minimal responses exposing no topology |
| Readiness | Traffic readiness | Expose only within required networks |
| Metrics | Routes, services, runtime labels | Management network; no secrets/PII |
| Environment/config | Environment variables, config values | Never public; usually disabled in production |
| Heap/thread dumps | Memory, request data, tokens possibly in heap | Strictly restricted operator access, audit, and retention |
| Loggers | Modifying log levels | Operator authorization, TTL, and audit |
| Shutdown/restart | Operational side effects | Never public; separate approval and privileges |
| Mappings/routes | Internal inventory | Accessible only from management plane |

Do not expose all actuator or diagnostic endpoints purely for troubleshooting convenience. Enable only needed endpoints, isolate management listeners/networks where appropriate, and protect both endpoints and response contents.

## 8. Identity and Authorization Matrix for Endpoint Testing

An endpoint must be tested across multiple caller types. A successful request from an admin does not prove regular users are properly restricted.

| Caller | Test Purpose | Expected Result |
|---|---|---|
| Anonymous Internet caller | Verify public exposure and authentication | Only intentionally public endpoints allowed; private endpoints blocked |
| Authenticated regular user | Check function/object/field permissions | Access limited strictly to granted data and actions |
| Tenant admin | Check intra-tenant privileges | Cannot cross tenant boundaries |
| Service account | Check workload identity and scopes | Calls only granted services/actions |
| Operator | Check management access | Permitted only on authorized operational endpoints/actions |
| Caller from untrusted network zone | Check network segmentation | Cannot reach internal-only listeners |
| Gateway identity | Check trust between gateway and backend | Backend verifies gateway and security context |

For each endpoint, test allow/deny by method and action. For instance, `GET` may be public while `POST`/`DELETE` on the same path require different permissions. Never evaluate exposure solely by hostname.

## 9. Testing Method, Path, and Routing Discrepancies

Gateways and applications can interpret paths/methods differently. This can create route bypasses or leave endpoints protected on one path while open on another.

Tests to consider:

- HTTP methods outside the allowlist, including unusual methods and method-override headers if framework-supported.
- Trailing slashes and path normalization.
- Router/proxy case sensitivity.
- Encoded slashes, dot segments, and double encoding.
- Duplicate slashes and encoded path parameters.
- Version prefixes, aliases, and rewrite rules.
- `OPTIONS`/CORS preflight vs. business `OPTIONS`.
- `Host` headers and forwarded host handling.
- Content types and differing request body parsers.

Run parser/routing anomaly tests in controlled test environments. The goal is ensuring gateway and backend resolve the exact same route without opening an alternate path governed by weaker security policies.

## 10. Monitoring Deprecated, Shadow, and Internal Endpoints via Telemetry

Telemetry reveals which endpoints are being called and by whom. Collect:

- Route template, method, version, and service.
- Client ID/API key ID/principal/tenant from verified security context.
- Authentication and authorization decisions.
- Status codes, latency, response sizes, and resource costs.
- Request origin/network zone or workload identity where available.
- Correlation ID, operation ID, and side-effect status.
- Deprecated version usage and endpoint owner.

Never log tokens, API key secrets, cookies, raw bodies, or unnecessary PII. Metrics should use route templates and low-cardinality labels; detailed client/tenant fields belong in access-controlled structured logs or analytics.

### 10.1. Finding Deprecated Endpoints Still in Use

Track traffic by API version/client over a window long enough to capture infrequent consumers. Distinguish:

- Clients calling the endpoint on a normal schedule.
- New clients mistakenly calling the old route.
- Bots/scanners or unauthenticated traffic.
- Retry loops following error responses.
- Unowned or undeclared integrations.

Never delete an endpoint based solely on a short traffic chart. Confirm with consumer owners and batch/DR schedules.

### 10.2. Detecting Shadow Endpoints via Access Logs

Routes carrying traffic without a mapped operation/owner warrant investigation. Conversely, routes present at runtime without traffic can still be dangerous if public and unprotected. Combine runtime route inventories, network exposure, and logs rather than relying on usage alone.

## 11. Remediation: Keep, Replace, Restrict, or Remove

After assessment, every endpoint needs an explicit decision and owner.

| Finding | Remediation Path |
|---|---|
| Deprecated endpoint with valid consumers | Create migration plan, enforce current security baseline, sunset on schedule |
| Deprecated endpoint with no consumers and owner confirmation | Remove route, gateway mapping, credentials, and related fixtures |
| Shadow endpoint with legitimate function | Add to inventory/contract, assign owner, add authz, monitoring, and release gates |
| Shadow endpoint with no purpose | Disable/remove and verify runtime route removal |
| Internal endpoint exposed publicly | Block exposure at ingress/firewall, then verify backend authentication |
| Internal endpoint lacking workload identity | Add mTLS/token audience/scope and least privilege |
| Management endpoint leaking data | Disable or restrict listener, reduce response detail, audit access |
| Endpoint with weaker policy than newer version | Align policy or execute emergency sunset if vulnerable |

Do not merely delete a controller while leaving gateway routes, DNS records, firewall rules, service accounts, SDKs, or consumer configs behind. Remediation must address the entire path and verify runtime state post-deployment.

### 11.1. Time-Bound Deprecation

A sunset plan requires:

1. Consumer inventory and owner.
2. Replacement endpoint and migration guide.
3. Deprecation/sunset notifications.
4. Usage monitoring and reminders.
5. Security regression tests for the old endpoint throughout support.
6. Disablement date and rollback/forward-fix plan.
7. Verification that the route is unreachable or returns only retirement responses.
8. Cleanup of obsolete policies, credentials, and code.

If an old endpoint allows cross-tenant data access or dangerous actions, prioritize immediate patching or disablement via incident processes instead of waiting for normal deprecation cycles.

## 12. Testing Example with Spring Boot and Gateway

Example internal endpoint restricted to service identities:

~~~java
@RestController
@RequestMapping("/internal/reconciliation")
class ReconciliationController {

    @PostMapping("/run")
    ResponseEntity<Void> run(
            @AuthenticationPrincipal Jwt principal,
            @RequestBody ReconciliationRequest request) {
        workloadAuthorization.requireScope(
            principal, "reconciliation:run");
        reconciliationService.run(request);
        return ResponseEntity.accepted().build();
    }
}
~~~

This is an illustrative example. Production systems must verify JWT issuer, audience, signature, expiry, and workload identity; request DTOs must be validated; services must check tenant/object scopes and side effects. Merely adding an `/internal` prefix provides no protection.

Example tests for anonymous callers and missing scopes:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class InternalEndpointSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCallerCannotRunReconciliation() throws Exception {
        mvc.perform(post("/internal/reconciliation/run")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"tenantId\":\"tenant-a\"}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(authorities = "orders:read")
    void unrelatedServiceScopeCannotRunReconciliation() throws Exception {
        mvc.perform(post("/internal/reconciliation/run")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"tenantId\":\"tenant-a\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

`@WithMockUser` tests only authority mappings inside the filter/security context; it does not prove real workload JWT verification works. Add signed-token tests verifying issuer/audience/scope alongside network-path tests confirming the endpoint is not unexpectedly public.

### 12.1. Testing Direct Backend Access

In staging, send the identical request:

- Through the public gateway.
- Through the authorized internal gateway/mesh path.
- Directly to the backend listener from a test network zone.
- From a workload lacking the service identity.

Compare authentication, authorization, responses, and audits. If direct backend requests bypass the gateway while the backend does not independently verify identity, that is a gateway bypass. Never use client-supplied headers to simulate gateway identity.

### 12.2. Testing Sunset Routes

After disabling an old route, check every layer: DNS/load balancers, gateways, application routers, and service meshes. Legacy requests must never reach business handlers; no events, jobs, or database mutations may occur. If caches/CDNs could store responses, check invalidation and versioned cache keys.

## 13. Comprehensive Test Matrix

| Category | Test | Expected Result |
|---|---|---|
| Inventory | Runtime route absent from OpenAPI | Discovered, assigned an owner or logged as finding |
| Inventory | Gateway route unable to map to backend | Handled as stale mapping |
| Deprecated | Old endpoint within support window | Operates per contract and current security baseline |
| Deprecated | Anonymous call to old route | Denied unless route is intentionally public |
| Deprecated | Cross-tenant call to old route | Cannot read/modify out-of-tenant objects |
| Deprecated | Route past sunset | Executes no business handlers/side effects |
| Shadow | Debug/test route in production | Not public; disabled or protected per policy |
| Shadow | Route lacking owner/contract | Logged as finding and remediated |
| Internal | Anonymous Internet call to internal route | Unreachable |
| Internal | Workload with wrong identity/scope | Denied |
| Internal | Direct backend access bypassing gateway | Backend enforces authn/authz or network blocks access |
| Management | Public env/heap dump/thread dump | Unreachable |
| Routing | Encoded path/method override | Creates no route bypass |
| Data | Internal response containing secrets/PII | Never exposed beyond authorized callers |
| Monitoring | Old route still receiving traffic | Captures client/version/owner context for migration |
| Audit | Operator accesses management endpoint | Logs actor/action/result |
| Network | Internal port public due to deployment config | Detected and exposure blocked |
| Side effects | Denied or sunset request | No DB writes, enqueues, or downstream calls |

## 14. Triaging Findings and Prioritization

Assign severity based on reachability, data sensitivity, required privileges, and actual impact.

| Severity | Examples |
|---|---|
| Critical | Public internal endpoint allowing unauthenticated administrative actions or sensitive data access |
| High | Deprecated/shadow route bypassing object/tenant authorization or gateway authentication |
| Medium | Endpoint lacking owner/contract, missing rate limits, or error details leaking internal info aiding attacks |
| Low | Missing deprecation metadata or old route still published while properly secured with a migration plan |

Severity must rest on evidence: request path, caller identity, response, side effects, network reachability, and data classification. Never assign Critical merely because a route is named `/admin`; prove exposure and impact within authorized scope.

## 15. Assessment Reporting and Evidence

Each finding should include:

- Finding ID, service, environment, and endpoint identity.
- Classification: deprecated, shadow, internal, or multiple combined.
- Host/listener/network zone and how the route was reached.
- Observed authentication and authorization behavior.
- Accessible data/actions and tenant/object scope.
- Redacted evidence: request metadata, status, safe response excerpts, trace/audit IDs.
- Expected behavior vs. actual behavior.
- Impact, likelihood, and severity.
- Owner, remediation, due date, and verification plan.

Never store bearer tokens, API keys, cookies, secrets, or real customer data in reports. For cross-tenant findings, use synthetic IDs and minimal output sufficient to prove impact. Assessment artifacts require restricted access and appropriate retention.

## 16. Common Assessment Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning only OpenAPI | Misses shadow/admin/management routes | Reconcile runtime, gateways, deployments, and traffic |
| Treating zero-traffic endpoints as safe | Endpoints may still be public and exploitable | Combine reachability with usage |
| Treating `/internal` as protection | Routes may still be public or reachable from compromised workloads | Network segmentation + workload identity + authz |
| Testing only through the gateway | Misses direct backend access | Test from authorized network zones |
| Testing only anonymous callers | Misses privilege escalation/cross-tenant flaws | Test multiple principals and tenants |
| Disabling UI while keeping routes | APIs remain directly callable | Disable routes in both backend and gateway |
| Keeping weak policies on deprecated versions | Legacy routes become bypasses | Apply security baselines across all versions |
| Deleting controllers while forgetting gateways | Stale routes stay exposed | Verify every hop and runtime inventory |
| Relying solely on internal IPs | Compromised workloads can invoke endpoints | Enforce mTLS/token scopes and least privilege |
| Asserting only status codes | Requests may still produce side effects | Inspect DB, queues, outboxes, and downstreams |

## 17. Deprecated, Shadow, and Internal Endpoint Review Checklist

- [ ] Unified endpoint inventory covers contracts, source/routers, gateways, deployments, networks, and runtime telemetry.
- [ ] Every route has an owner, exposure class, version, method, and security policy.
- [ ] Deprecated endpoints have consumer inventories, replacements, deprecation dates, and sunset dates.
- [ ] Legacy versions enforce current authentication and function/object/tenant/field authorizations.
- [ ] Post-sunset endpoints retain no business handlers, side effects, or public routes.
- [ ] Shadow endpoints are identified from inventory/runtime deltas and assigned remediation owners.
- [ ] Debug/test/admin routes are not unintentionally public.
- [ ] Internal endpoints do not rely solely on path names or network placement.
- [ ] Backends reject untrusted caller-supplied identity headers; gateway identity/delegation is verified.
- [ ] Direct backend, management ports, cluster services, and ingress exposure are checked.
- [ ] Management/diagnostic responses do not expose secrets, environments, or sensitive data.
- [ ] Every method/action is tested across anonymous, user, tenant admin, service account, and operator roles as applicable.
- [ ] Negative tests cover cross-tenant access, field access, invalid tokens, and wrong scopes.
- [ ] Path normalization, rewrites, and method handling are tested in appropriate environments.
- [ ] Denied/sunset tests confirm no database, queue, or downstream side effects occur.
- [ ] Monitoring identifies clients/versions still using old endpoints without logging secrets.
- [ ] Findings include redacted evidence, severity, owner, due date, and verification plan.
- [ ] Remediation addresses gateways, applications, DNS/networks, credentials, SDKs, and consumers where relevant.

Deprecated, shadow, and internal endpoints are three categories easily overlooked when testing only new APIs from current documentation. Effective assessments reconcile contracts against runtime routes, gateways, and network exposure; test across diverse identities; inspect direct backend paths; and verify side effects. Endpoints that remain necessary must have clear owners, contracts, authentication, authorization, and monitoring. Endpoints no longer needed must be removed across every access path. Doing so prevents old or obscure routes from bypassing the API's security controls.
