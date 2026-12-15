# New endpoint monitoring

## Objectives

New endpoints can appear when teams deploy services, add API routes, create hostnames, enable administrative features, open ingresses, modify gateways, or connect third-party services. An unrecorded endpoint can create an unexpected entry point, bypass centralized authentication, or expose internal data and functionality. Therefore, organizations need to continuously track endpoints that are created, modified, published, and put into use.

New endpoint monitoring is the activity of collecting signals from design, source code, deployment configurations, and live traffic; comparing them against an approved baseline; and then verifying new endpoints and assessing their impact on the attack surface. The goal is early detection of unowned, unreviewed, unexpectedly exposed, or under-protected endpoints.

After this lesson, learners will be able to:

- Identify the types of endpoints and data sources to monitor.
- Establish an endpoint baseline linked to assets, owners, environments, and timestamps.
- Detect new endpoints from configuration changes, DNS, gateways, cloud, and runtime telemetry.
- Classify endpoint exposure, access permissions, data, and risk.
- Design alerts, verification workflows, remediation, and coverage metrics.

## 1. Endpoints as attack surface entry points

An endpoint is an address or interface that clients, users, services, or external systems can call to access a function or resource. Depending on the architecture, an endpoint may be a hostname, URL, API route, ingress rule, service listener, webhook, callback, administrative endpoint, cloud function URL, or device control interface.

Not every new endpoint is public on the Internet. Internal endpoints can also create risk if a compromised workload can call them, if access permissions are overly trusting, or if the endpoint handles sensitive data. Administrative-only endpoints still require inventorying and protection because they often carry elevated privileges.

Endpoint types to include in monitoring scope:

| Type | Examples | Security context to record |
|---|---|---|
| Public Web/API | Hostname, REST route, GraphQL endpoint | Authentication, authorization, data, rate limits, and Internet exposure |
| Internal API | Service-to-service route, gRPC service | Workload identity, network policy, trust boundary, and consumers |
| Administrative/operational | Admin console, health/debug endpoint | Privileged permissions, access sources, and logging |
| Webhook/callback | Endpoint receiving partner events | Signature verification, replay protection, and sender restrictions |
| Cloud-managed | Function URL, API gateway, load balancer listener | Cloud account, policy, public access, and associated roles |
| Service mesh/cluster | Ingress, route, virtual service | Namespace, service account, mTLS, and network segmentation |
| Data/file endpoint | Upload, download, export, or import API | Object authorization, data type, and resource limits |
| Device/IoT/OT | Management API, telemetry endpoint | Network zone, physical impact potential, and control permissions |

When recording endpoints, distinguish physical addresses, logical routes, and business functions. Multiple routes may share a hostname and listener while having different permissions, data, and risk levels.

## 2. Defining monitoring scope

Scope should include systems owned or managed by the organization: domains and subdomains, repositories, cloud accounts, clusters, gateways, load balancers, service meshes, applications, APIs, and partner integrations. Include production as well as test environments accessible from external networks or using real data.

Start from the existing asset inventory and architecture. For each system, identify:

- Managed domains, hostnames, IPs, or endpoint identifiers.
- The application/service owning the endpoint and the responsible team.
- Environment, cloud account, region, cluster, and namespace.
- Publication point: CDN, WAF, API gateway, ingress, load balancer, or service mesh.
- Intended consumers: users, applications, services, partners, or devices.
- Data types and functions the endpoint can access.
- Authentication, authorization, and network controls.
- Approval process for new endpoints and where evidence is stored.

Establish clear monitoring boundaries. Do not actively scan or send requests to third-party systems without authorization. For partner endpoints, use inventory data, integration contracts, configurations, and authorized telemetry; any active verification must stay within agreed scope.

## 3. Establishing an endpoint baseline

A baseline is the known and approved state of endpoints at a point in time. The baseline must reflect both designed endpoints and actually active endpoints. Relying solely on documentation can miss runtime endpoints; relying solely on access logs can miss rarely called endpoints.

A baseline record should include:

| Field | Purpose |
|---|---|
| Endpoint ID | Stable identifier for the route or interface |
| Hostname/path/method/protocol | Identifies the address and operation |
| Service and owner | Assigns accountability for handling changes |
| Environment/account/region | Identifies deployment location |
| Exposure | Internet, partner, internal, management, or isolated |
| Authentication/authorization | Required authentication mechanism and permissions |
| Data/function | Data types and actions the endpoint performs |
| Network path | Gateway, ingress, proxy, listener, and upstream |
| Lifecycle | Planned, active, deprecated, retired, or unknown |
| Approval/evidence | Change ID, commit, review, and verification timestamp |

Normalize hostnames, paths, methods, protocols, and versions. For parameterized routes, store path templates rather than specific ID values. Link endpoints to asset IDs or service IDs to track them when display names change. Store configuration digests or versions if supported by the source for accurate state comparison.

Baselines must be updated through the change management process after endpoints are approved and deployed. Do not automatically accept every newly appearing endpoint as the new baseline; doing so turns unauthorized changes into trusted states.

## 4. Signal sources for detecting new endpoints

Combine pre-deployment, control-plane, and runtime data:

| Source | Detectable signals | Blind spots to note |
|---|---|---|
| Source code/route registry | New routes, controllers, handlers, and API versions | May not be deployed yet or may be generated dynamically at runtime |
| Pull request/commit | Changes to routes, middleware, annotations, and configs | Does not prove the endpoint is active |
| API gateway/ingress | New hosts, paths, upstreams, and rules | Does not see endpoints bypassing the gateway or internal networks |
| Load balancer/reverse proxy | New listeners, virtual hosts, and backends | May lack operation-level semantics |
| DNS/certificate inventory | New hostnames, subdomains, and certificates | Does not prove the hostname has an active endpoint |
| Cloud audit/configuration | New API gateways, function URLs, public endpoints, and resources | Must collect across all accounts/regions |
| Kubernetes/service mesh | New ingresses, services, routes, and workload endpoints | Must handle ephemeral workloads and new namespaces |
| Access logs/telemetry | Routes actually receiving requests, callers, and responses | Reflects only traffic within the log retention window |
| Service discovery | Newly registered services or address changes | May contain experimental services or short-lived instances |
| WAF/edge telemetry | New hosts/paths passing through the edge layer | Does not cover internal endpoints or non-edge flows |

Each source needs an owner, collection frequency, retention, reliability, and connection status. Record creation, update, deletion, and exposure-change events. An existing endpoint can become a new risk when switching from internal to public or when authorization middleware is removed.

## 5. Detecting and reconciling changes

The detection pipeline should normalize data before comparison:

1. Collect endpoints from design, control-plane, and runtime sources.
2. Normalize hostname, path, method, protocol, version, and service identity.
3. Deduplicate records while retaining links to each evidence source.
4. Compare against the approved baseline by environment and asset.
5. Classify changes: added, removed, modified, exposed, hidden, or owner-changed.
6. Enrich events with identity, network, asset, vulnerability, and data classification data.
7. Route alerts to the owner and corresponding review process.

Example diff:

```text
Service: customer-profile
Environment: production
Change: cfg-2026-1184

ADDED    GET  /v3/export/{customerId}
HOST     api.example.internal -> api.example.com
EXPOSURE internal -> internet
AUTH     session-required -> no-auth-observed
OWNER    customer-platform
```

The diff shows a new export route simultaneously published to the Internet with no authentication observed in telemetry. This signal requires urgent verification. Before concluding the endpoint genuinely lacks authentication, inspect the gateway layer, middleware, identity propagation, and how logs represent authentication state.

Endpoint deletion events also need tracking. A route may be removed from the gateway while remaining on the load balancer, DNS, or internal service. Reconcile across layers to confirm the endpoint has stopped operating and no alternate access paths remain.

## 6. Assessing the risk of a new endpoint

Do not assess solely by whether an endpoint is new. Consider the following dimensions:

| Dimension | Questions |
|---|---|
| Exposure | Is the endpoint accessible from the Internet, partners, or untrusted networks? |
| Authentication | By what mechanism must callers prove identity? |
| Authorization | Are permissions checked per operation, object, tenant, and data field? |
| Function | Does the endpoint read, write, delete, export, administer, or execute actions? |
| Data sensitivity | Does the endpoint handle public, internal, confidential, or restricted data? |
| Network path | Does it traverse required WAF, gateway, mTLS, segmentation, and policies? |
| Dependencies | Which services, queues, storage, or third-party APIs does the endpoint call? |
| Abuse controls | Are rate limits, quotas, timeouts, and resource limits present? |
| Monitoring | Are actor, operation, result, request ID, and anomaly alerts logged? |
| Ownership | Are owner, change record, and approval clearly established? |

A new public endpoint may be valid if reviewed, yet still requires checks on authentication, authorization, input validation, and abuse controls. New internal endpoints also warrant review because network location does not replace authorization. Administrative or data-export endpoints require higher scrutiny due to potential impact.

Prioritize alerts when endpoints lack owners, lack change records, increase exposure, lack authentication, access sensitive data, expose admin functionality, or bypass approved gateways. Combine exploitability and impact to avoid alerting on every new route at the same severity.

## 7. Alert design and verification workflow

A new-endpoint alert should provide enough context for the owner to act:

- The new or modified endpoint and operation.
- Service, asset ID, environment, account, and region.
- Discovery source and first-observed timestamp.
- Before/after baseline and change type.
- Related exposure, auth, authorization, data, and functionality.
- Change ID, commit, or deployment configuration if found.
- Owner, priority, evidence, and safe verification guidance.

Triage workflow:

1. **Confirm the event:** check whether the record is a truly new endpoint or simply a different representation of an existing route.
2. **Find the change source:** trace commits, pipelines, cloud audits, gateway configs, or administrative actions.
3. **Check approval:** identify change records, reviewers, and owners.
4. **Security assessment:** verify exposure, auth, permissions, data, network path, and logging.
5. **Decision:** accept and update the baseline; require fixes; restrict access; or block/withdraw the endpoint per process.
6. **Post-action verification:** verify the live endpoint and access paths, retain evidence, and close the alert.

If an unapproved endpoint is found with access to sensitive assets, escalate to the appropriate response or containment workflow. Do not delete configurations immediately before capturing necessary evidence and assessing operational impact, unless an active threat requires emergency action under proper authority.

## 8. Controls in pipelines and runtime

Monitoring is effective when pre-release checks and post-deployment reconciliation work together.

### Pre-deployment

- Analyze routes and API specs in pull requests.
- Require owner, purpose, data classification, and exposure for new endpoints.
- Review authentication, authorization, rate limits, and network paths.
- Compare gateway/ingress/IaC diffs against policies.
- Block administrative or public endpoints lacking proper approval.

### During deployment

- Collect change events from gateways, cloud control planes, clusters, and service registries.
- Tie endpoints to specific builds, releases, and configurations.
- Compare actual endpoints against the approved list before opening traffic.
- Verify routes, middleware, and policies are applied in the right environment.

### Post-deployment

- Observe access logs, WAF, service mesh, and network telemetry.
- Detect active endpoints missing from the catalog.
- Monitor changes to exposure, auth, owners, and consumers.
- Run periodic reconciliation to find drift and rarely called endpoints.

Pipelines should not automatically build baselines from every build output. Only endpoints that pass review and satisfy policies should be recorded as the desired state. Runtime monitoring must continue because changes can arise outside pipelines via manual actions or cloud management APIs.

## 9. Managing false positives and blind spots

Some changes can produce false signals: differently parameterized routes, hostname aliases, canary deployments, ephemeral instances, or health-check endpoints. Normalize and correlate data to reduce duplicates. Do not suppress alerts solely based on path or hostname; preserve service identity, environment, method, and exposure.

Distinguish a new endpoint from a newly observed endpoint. An old route may simply start receiving traffic after a new client release. Likewise, an endpoint absent from logs does not mean it has been removed. Record observation windows, log coverage, and evidence sources for accurate interpretation.

Assess each source's blind spots: logs do not cover direct backend traffic; gateways do not see bypassing endpoints; DNS does not prove routes; source code does not reflect runtime configs; cloud inventory may miss regions or accounts. Periodically check source completeness and alert when collection pipelines are disrupted.

## 10. Example: new export endpoint published

A team releases a customer profile export feature. The pull request adds route `GET /v3/customers/{id}/export`; initial gateway configuration intended access only via the partner network. After deployment, monitoring detects a new hostname appearing in public DNS and the route bound to an Internet-facing listener.

Correlation with cloud audits shows the listener was updated during the same deployment window, but the change record only approved partner exposure. Gateway logs record requests from Internet sources with profile data in responses. An alert is routed to the owner and security team with the configuration diff, endpoint, timestamp, and request IDs.

The team verifies that the network policy was over-widened. They restrict the listener to approved partner sources, confirm the endpoint enforces customer-object and tenant authorization, inspect access logs during the mis-exposure window, and reconcile DNS, gateway, and load balancer again. The baseline is updated to match the approved configuration, and events and evidence are linked to the change record.

## 11. Operational metrics

Measure monitoring quality with metrics that have clear denominators:

| Metric | Meaning |
|---|---|
| Endpoint inventory coverage | Percentage of in-scope services/hosts with up-to-date endpoint inventories |
| Owner coverage | Percentage of active endpoints with an identified owner |
| Approval coverage | Percentage of new endpoints with valid change records and reviews |
| Detection latency | Time from when an endpoint appears to when it is detected |
| Triage latency | Time from alert to owner confirmation and classification |
| Unapproved endpoint count | Number of active endpoints lacking valid approval |
| Exposure drift | Number of endpoints unexpectedly changing from internal/partner to public |
| Source health | Percentage of data sources collecting successfully and updating on time |
| Remediation time | Time from confirmation to when the endpoint is fixed or withdrawn |

Do not optimize by reducing alert volume at all costs. Also track missed endpoints, wrongly closed alerts, and lifespan of unowned endpoints. Evaluate detection patterns by source to understand unobserved areas.

## 12. Common mistakes

- **Monitoring only DNS:** a new hostname does not reveal routes, permissions, or backends. Combine gateway, source, cloud, and runtime telemetry.
- **Reading only API specs:** endpoints may be added directly in configuration or exist at runtime. Reconcile multiple sources.
- **Auto-accepting every new route:** destroys baseline value. Require review and approval before updating desired state.
- **Treating internal endpoints as safe:** ignores compromised services and overly broad permissions. Evaluate identity and authorization at every trust boundary.
- **Not distinguishing routes from operations:** multiple methods on the same path have different permissions and impacts. Record methods and operations separately.
- **Not monitoring exposure changes:** an existing endpoint can become public without adding a new route. Detect changes to listeners, policies, and network paths.
- **Not assigning owners:** alerts go unhandled. Link the service catalog and escalation workflows.
- **Relying on logs to conclude an endpoint disappeared:** rarely used or bypassed endpoints may not appear. Cross-check configuration and active inventories.
- **Not monitoring source health:** lost logs or cloud audits create prolonged blind spots. Alert when data sources stop updating.

## 13. New endpoint monitoring checklist

- [ ] Identify in-scope domains, services, cloud accounts, clusters, gateways, and environments.
- [ ] Inventory endpoints by hostname, path, method, protocol, and version.
- [ ] Attach owner, asset, exposure, auth, data classification, and consumers.
- [ ] Collect signals from source, pull requests, gateways, ingresses, DNS, cloud audits, and runtime.
- [ ] Establish an approved baseline with clear timestamps/versions.
- [ ] Detect added, removed, modified, exposed, and owner-changed events.
- [ ] Correlate events with change records, commits, and deployment configs.
- [ ] Prioritize endpoints without owners, without approvals, unexpectedly public, or lacking auth.
- [ ] Design alerts with evidence, owner, and verification guidance.
- [ ] Check false positives, blind spots, and data source health.
- [ ] Verify endpoints after remediation and update the baseline.
- [ ] Track detection latency, approval coverage, drift, and remediation time.

## Conclusion

New endpoint monitoring helps organizations detect new entry points and changes that expand the attack surface. An effective program combines an approved baseline with signals from source code, control planes, and runtime; links endpoints to owners, exposure, permissions, and data; and verifies and handles them according to risk. Maintaining data source health and continuous drift checks reduces forgotten endpoints and catches unexpected changes early.
