# Decommissioning an Unnecessary Endpoint

## Practice Objectives

Endpoints no longer serving business needs can still expose entry points to users, services, or external systems. A legacy route may remain published via an API gateway, ingress, load balancer, reverse proxy, or cloud configuration; an internal endpoint may still be called by scheduled jobs or low-frequency integrations. Removing it hastily without identifying consumers risks service disruption. Removing a route at only one layer may leave access paths intact at other layers.

This practice guides handling an endpoint identified as no longer needed: verifying scope and owners, locating consumers, assessing impact, planning the change, decommissioning the endpoint layer by layer, verifying unreachability across access paths, and updating inventory. The goal is to shrink the attack surface while preserving legitimate services and ensuring rollback capability if overlooked dependencies surface.

After this lesson, learners can:

- Identify candidate endpoints for decommissioning using inventory and usage evidence.
- Trace consumers, dependencies, privileges, and associated data.
- Distinguish unnecessary endpoints from rarely invoked or periodic endpoints.
- Design a decommissioning plan with approvals, impact controls, and rollback procedures.
- Apply changes at the appropriate deployment layers and verify the endpoint is unreachable.
- Update baselines, documentation, alerts, and evidence upon completion.

## 1. Practice Scope and Principles

Perform this exercise in a lab environment or systems the team is authorized to manage. Choose a specific endpoint confirmed by its owner to have no remaining business purpose. Never decommission production endpoints, partner endpoints, or endpoints owned by other systems without formal approval and a change plan.

An endpoint can span multiple layers:

| Layer | Examples | What to Verify |
|---|---|---|
| Application | Route in controller, handler, or router | Is the route still registered and used by consumers? |
| API gateway | Host/path/method and upstream mapping | Are legacy routes, policies, or versions present? |
| Ingress/reverse proxy | Virtual host, path rule, and backend | Are alternative exposure paths pointing to the same service? |
| Load balancer | Listeners, target groups, and health checks | Does the listener serve only this endpoint or share multiple routes? |
| Cloud/network | Function URLs, firewalls, security groups, and routes | Is there direct access bypassing the gateway? |
| DNS/certificate | Hostnames and related records | Is the hostname still needed by other services? |
| Consumers | Web/mobile clients, batch jobs, partners, or services | Are legitimate callers still active? |

Decommissioning an endpoint does not necessarily mean deleting the entire service or hostname. Identify the exact target to remove and any shared resources prior to making changes.

## 2. Selecting Candidate Endpoints

Compile a list of endpoints showing signs of obsolescence. Discovery sources may include:

- Inventory/API catalog marking `deprecated` or unowned status.
- Access logs and telemetry showing zero requests across an observation window.
- Source code or configs containing legacy routes lacking business documentation.
- Gateways/ingresses holding routes pointing to decommissioned services.
- DNS records or listeners lingering after a migration completed.
- Owner confirmation that functionality was superseded or an integration ended.
- Attack surface review findings indicating the endpoint grants unnecessary access.

Never rely solely on "no traffic observed" to conclude an endpoint is unused. Endpoints may run only at period close, during emergencies, for reconciliation, or for seasonal consumers. Define an observation window covering business cycles and verify log completeness before deciding.

Example candidate endpoint in a lab:

```text
Service: customer-profile
Environment: staging
Endpoint: GET /v1/customer/export-preview
Exposure: internal
Owner: customer-platform
Last observed request: 120 days ago
Documented replacement: GET /v2/customers/{id}/export
Candidate reason: old route appears superseded
```

This forms only a hypothesis. Prior to decommissioning, confirm the legacy route has no remaining consumers, is unused by fallback workflows, and holds no dependencies in other environments.

## 3. Verifying Endpoint Identity and Owners

Normalize endpoint identifiers to avoid confusing similar routes. Record hostname, path pattern, method, protocol, API version, environment, gateway, upstream, and service ID. For parameterized routes, use route templates rather than concrete IDs.

Confirm ownership on both sides:

- **Provider owner:** team responsible for the application or service exposing the endpoint.
- **Consumer owner:** team owning the client, job, integration, or service calling the endpoint.

If an endpoint has multiple owners or sits on a shared platform, designate a change coordinator and final approver. Inspect change records, API catalogs, repositories, IaC configs, and cloud resources to confirm the exact target. Never rely solely on a route path to delete because multiple services may share paths.

## 4. Locating Consumers and Dependencies

Trace who calls the endpoint and which components the endpoint depends on. Combine sources:

| Source | How to Find Dependencies |
|---|---|
| Access logs/API gateway | Caller identity, client ID, source, method, path, and timestamps |
| Service mesh/network flows | Calling workloads, receiving workloads, and connection edges |
| Application telemetry | Traces, spans, request IDs, and operation names |
| Repositories/source code | URLs, SDKs, route references, feature flags, and integration configs |
| CI/CD and schedulers | Scheduled jobs, pipelines, smoke tests, and automation |
| API consumer catalog | Registered consumers and owner contacts |
| Partner/integration records | Webhooks, callbacks, contracts, and migration schedules |
| Support/operations runbooks | Endpoints used in support, emergencies, or recovery |

Compile lists of confirmed consumers, probable consumers, and unknown consumers. Record evidence, observation windows, and confidence. If logs omit caller identity or sample traffic, mark this as a blind spot and supplement with owner confirmation.

Also inspect indirect dependencies: an endpoint may be invoked by a gateway calling another service, or an internal job may call it to feed downstream workflows. Check retries, callbacks, webhooks, caches, queues, and fallback paths—not just synchronous requests.

## 5. Assessing Risk and Impact of Decommissioning

Before making changes, answer:

- Does the endpoint have public, partner, internal, or management exposure?
- Does it access sensitive data or privileged functionality?
- Do any legitimate consumers, batch jobs, or emergency workflows still call it?
- Could removal impact SLAs, contracts, reconciliation, recovery, or support?
- Has a replacement endpoint been deployed and verified?
- Does the endpoint share hostnames, listeners, policies, or upstreams with other functions?
- Can removal be staged and monitored for errors?
- Which evidence must be preserved prior to changing anything?

Weigh both risk dimensions together: risk of keeping the endpoint (redundant entry point, missing owner, stale policy, exploitation risk) and risk of removing it (consumer disruption, lost fallback, broken integrations). Prioritize removal once surface reduction benefits are clear and dependencies are resolved.

## 6. Planning Endpoint Decommissioning

The change plan should cover:

| Item | Requirement |
|---|---|
| Target | Exact hostname, path, method, version, environment, and resource ID |
| Rationale | Evidence endpoint is unneeded and risks if retained |
| Owner/approvals | Provider owner, consumer owner, and approver |
| Dependencies | Confirmed consumers, unknowns, and migration plan |
| Change scope | Application, gateway, ingress, load balancer, cloud, or DNS |
| Timing | Change window, business cycle alignment, and monitoring period |
| Pre/post checks | Legitimate requests, blocked requests, logs, and health checks |
| Rollback | Trigger conditions and configuration restoration steps |
| Communications | Affected teams, notices, and support contacts |
| Evidence | Baseline, before/after configs, change ID, and verification results |

If valid consumers remain, announce deprecation and migrate consumers to the replacement endpoint prior to removal. For partner integrations, confirm cutover times and contacts. High-risk public endpoints may warrant accelerated timelines while adhering to authorized incident/change governance.

## 7. Executing Layer-by-Layer Decommissioning

Execute inside the approved window following dependency order. Reference sequence:

1. **Freeze related changes:** avoid concurrent deployments that obscure root cause.
2. **Notify and migrate consumers:** confirm clients, jobs, and integrations have stopped calling the old route or moved to the replacement.
3. **Remove route in application:** unregister the handler or return the planned rejection status.
4. **Remove gateway/ingress mapping:** delete the endpoint's route and dedicated policies after verifying nothing else shares them.
5. **Remove dedicated listeners or resources:** only if the listener/resource exclusively served the removed endpoint.
6. **Handle DNS/certificates:** remove records or certs only after confirming no other host or service depends on them.
7. **Update network policies:** revoke rules or paths dedicated solely to this endpoint.
8. **Update inventory:** transition lifecycle to `retired`/`removed`, storing change ID and evidence.

Never delete a shared listener, hostname, or service when only one route is unneeded. Removing the specific route while retaining shared infrastructure for other endpoints suffices. Apply changes through pipelines/IaC or formal configuration management to avoid drift and support rollback.

## 8. Lab Configuration Example

Suppose an API gateway defines a legacy route:

```yaml
routes:
  - id: customer-export-preview-v1
    host: api-staging.example.test
    path: /v1/customer/export-preview
    methods: [GET]
    upstream: customer-profile
    auth_policy: employee-session
    owner: customer-platform
```

After the owner confirms the route has been superseded, change review removes this exact entry from managed configuration. This is an illustrative example; real structures depend on the organization's gateway and repository.

Before applying:

- Confirm the route ID and host/path/method match the approved target.
- Verify whether the upstream serves other endpoints.
- Verify whether the `employee-session` policy is shared by other routes.
- Run configuration validation and review the diff.
- Prepare the pre-change configuration version for rollback.

After deploying the new configuration, inspect live gateway state and verify remaining routes continue working. Never treat deleting a config line as proof the endpoint vanished from every access path.

## 9. Verifying Endpoint Decommissioning

Verify across multiple layers and observational sources:

| Check | Expected Outcome |
|---|---|
| Route in application/router | Old route no longer registered in target environment |
| API gateway/ingress | Old mapping gone or returns defined denial behavior |
| Load balancer/proxy | No dedicated rule pointing to closed endpoint |
| Cloud/network policy | Endpoint-only rules revoked; other paths unaffected |
| DNS/hostname | Record removed only if no service depends on it |
| Requests from formerly valid sources | Denied or unrouted per design |
| Requests to replacement endpoint | Succeed with proper authentication/authorization |
| Access logs/telemetry | Zero legitimate requests hitting old route post-cutover |
| Shared endpoints | Continue functioning normally |

Execute non-destructive verification requests from authorized environments. Inspect response codes and bodies, without relying solely on `404` since a gateway may return a generic `404` while the backend remains directly reachable. If direct backend bypasses exist, verify from appropriate network zones per plan.

Monitor post-change logs across an observation window covering identified business cycles. If traffic hits the legacy route, trace the caller to determine whether it is a retry, unmigrated consumer, or anomalous access. Never automatically re-open an endpoint upon seeing traffic; verify owner and purpose first.

## 10. Rollback and Handling Overlooked Dependencies

Rollback requires explicit triggers, such as critical consumer failure, replacement inadequacy, or unintended disruption to shared endpoints. Upon activation:

- Record failure signals, timestamp, and impact.
- Restore saved config version or deploy the approved fallback.
- Re-open the route only within the required scope and timeframe.
- Ensure authentication, authorization, logging, and source restrictions remain enforced.
- Notify owners and change coordinators.
- Investigate the missed dependency and reschedule decommissioning.

If an endpoint is temporarily re-opened, set an expiration date, owner, source restriction, and monitoring alert. Document the rollback reason and retry conditions. Never let temporary restorations become permanent unreviewed configs.

## 11. Complete Practical Example

The platform team spots `GET /v1/customer/export-preview` with zero requests for 120 days. The API catalog lists it as `deprecated`, and product docs reference only `/v2/customers/{id}/export`. Rather than immediately assuming it is unused, the team inspects logs across business cycles, traces, schedulers, source repositories, and consumer lists.

The owner confirms the web app migrated to v2, reconciliation jobs do not use the preview route, and no partner integration depends on it. The team verifies the old route is exposed solely via the gateway with no dedicated listener or separate backend. They file a change record, notify support, prepare rollback, and validate config changes in staging.

After removing the route from the gateway and application, the team sends verification requests to the old path from an authorized internal network and confirms it is unrouted. The v2 endpoint continues functioning with customer object-level authorization. During the monitoring window, no legitimate consumers hit the old route; a lone scanner probe is triaged separately. Inventory updates to `retired`, with the change record attaching diffs, test outputs, and verification timestamps.

Had a legacy batch job still been calling the endpoint, the team would pause further removal, coordinate with the owner to migrate the job to v2 or retire the obsolete job, and resume decommissioning after verification. This avoids disrupting business workflows due to low-frequency dependencies.

## 12. Evidence to Preserve

Preserve sufficient records to prove proper endpoint selection, change approval, and path removal:

- Pre-change inventory with endpoint ID, host, path, method, owner, and exposure.
- Usage/non-usage evidence along with observation timeframe and log limitations.
- Confirmed consumer list and owner sign-offs.
- Impact assessment, change approval, and rollback plan.
- Source/IaC/gateway/ingress diffs and release IDs.
- Pre/post configuration check results.
- Verification requests, responses, logs, and test sources.
- Post-change monitoring and residual traffic analysis.
- Updated inventory showing lifecycle, closure date, and verifier.

Keep tokens, cookies, customer data, and sensitive payloads out of reports unless required. Redact PII and store raw evidence in controlled repositories per retention policies.

## 13. Metrics and Completion Criteria

An endpoint is deemed fully closed only with evidence of both configuration change and runtime verification. Useful metrics:

| Metric | Evaluation Method |
|---|---|
| Endpoint retirement completion | Percentage of approved endpoints closed and verified across all relevant layers |
| Consumer confirmation coverage | Percentage of consumers confirmed migrated or retired |
| Residual request count | Number of requests hitting the endpoint post-closure |
| Verification coverage | Percentage of route, gateway, network, and shared-endpoint checks completed |
| Rollback rate | Percentage of changes rolled back due to missed dependencies or impacts |
| Time to retire | Duration from obsolescence confirmation to verified closure |
| Attack surface reduction | Count of unnecessary endpoints/exposures/routes removed with evidence |

Minimal completion criteria:

- Owner and decommissioning rationale confirmed.
- Consumers migrated or confirmed no longer reliant.
- Change approved and deployed within exact scope.
- Endpoint no longer served across relevant access paths.
- Replacement endpoints and shared functions remain operational.
- Zero unresolved business errors during the monitoring window.
- Inventory, documentation, and evidence updated.

## 14. Common Mistakes

- **Closing solely due to zero recent traffic:** misses batch jobs, seasonal tasks, or emergency workflows. Check business cycles and owners.
- **Deleting routes only in source code:** gateways, ingresses, or backend bypasses may still serve the endpoint. Verify all exposure paths.
- **Deleting shared listeners:** disrupts sibling routes. Map dependencies before changing shared infra.
- **Skipping consumer checks:** old clients or partners keep calling the route. Use logs, catalogs, repositories, and owner confirmation.
- **Omitting rollback plans:** prolongs outages if missed dependencies surface. Save prior configs and recovery criteria.
- **Relying on a single 404 response:** may reflect only gateway behavior. Check backends and alternative access paths.
- **Neglecting post-closure monitoring:** misses retries or unmigrated consumers. Monitor residual traffic over an appropriate cycle.
- **Failing to update inventory:** closed endpoints still appear active or get recreated. Update lifecycle and link change IDs.
- **Ignoring auxiliary resources:** dedicated DNS, firewall rules, tokens, or secrets may linger. Audit and revoke within scope.
- **Failing to store evidence:** hinders proving changes and verifying effectiveness. Save diffs, approvals, tests, and runtime outcomes.

## 15. Endpoint Decommissioning Checklist

- [ ] Select exact endpoint, method, host, path, version, and environment.
- [ ] Confirm provider owner and consumer owners.
- [ ] Collect logs spanning business cycles; note blind spots.
- [ ] Trace clients, services, jobs, partners, retries, callbacks, and fallbacks.
- [ ] Confirm replacement endpoint and verify its functionality.
- [ ] Assess exposure, data, privileges, and impact of removal.
- [ ] Inspect shared resources such as hostnames, listeners, gateways, and upstreams.
- [ ] Secure change approval, timing, notices, and rollback plan.
- [ ] Remove routes/configs at proper layers via change management.
- [ ] Test requests to both legacy and replacement endpoints from appropriate sources.
- [ ] Verify shared endpoints and functions remain operational.
- [ ] Monitor residual traffic and errors during the post-change window.
- [ ] Revoke unnecessary auxiliary rules and resources.
- [ ] Update inventory, lifecycle, owners, change ID, and evidence.

## Conclusion

Decommissioning an unnecessary endpoint is a controlled lifecycle change in attack surface management. It requires verifying the exact endpoint, understanding consumers and dependencies, assessing impact, securing approval, deploying across all relevant layers, and verifying runtime state post-change. With a clear rollback plan, residual traffic monitoring, and updated inventory and evidence, organizations can eliminate redundant entry points while safeguarding continuity for legitimate services.
