# Selecting Controls to Reduce Surface: Designing an Attack Surface Reduction Case Study

## 1. Learning Objectives

After this lesson, you can:

- Analyze a sample system to identify assets, entry points, data flows, and trust boundaries that form the attack surface.
- Distinguish technical symptoms from root causes that expand the attack surface.
- Select controls based on risk, attack paths, exposure levels, business impact, and deployability.
- Compare surface-reduction options across application, API, network, cloud, identity, and supply chain layers.
- Build a prioritization matrix, phased rollout plan, and acceptance criteria.
- Verify control effectiveness using before-and-after evidence.
- Manage trade-offs, exceptions, and residual risk after implementation.

## 2. Case Study Context

### 2.1. Hypothetical System

Northwind Retail operates an e-commerce platform serving customers, customer support staff, and shipping partners. The platform runs on the cloud, is built as a multi-service architecture, and deploys via CI/CD.

Key components:

- Customer website allowing login, search, ordering, and order tracking.
- Mobile API serving mobile applications.
- API gateway receiving Internet requests and routing to services.
- Order service managing orders and payment states.
- Customer service storing customer profiles.
- Admin portal for operations and customer support staff.
- Identity provider authenticating users and employees.
- Databases, object storage, and a message broker.
- Integration service connecting payment and delivery partners.
- Kubernetes cluster running production workloads.
- CI/CD pipeline building images and deploying releases.
- Monitoring platform ingesting logs, metrics, and audit events.

Several endpoints created during earlier testing remain active. A few services hold broad network access configured for integration convenience. Operations also discovered service accounts shared across multiple jobs.

### 2.2. Conceptual Component Diagram

~~~mermaid
flowchart TD
    U[Internet Customers] --> W[Web and Mobile]
    P[Partners] --> G[API Gateway]
    W --> G
    E[Employees] --> A[Admin Portal]
    A --> G
    G --> I[Identity Provider]
    G --> O[Order Service]
    G --> C[Customer Service]
    O --> D[(Order Database)]
    C --> D2[(Customer Database)]
    O --> M[Message Broker]
    M --> X[Integration Service]
    X --> V[Payment and Delivery Providers]
    O --> S[Object Storage]
    CI[CI/CD Pipeline] --> K[Kubernetes Cluster]
    K --> G
    K --> O
    K --> C
    K --> X
    K --> L[Monitoring Platform]
~~~

The diagram shows only primary components and flows. In an actual assessment, add subnets, security groups, ingress, egress, workload identities, secret stores, DNS, certificates, and administrative flows.

### 2.3. Business Goals and Constraints

The enterprise wants to reduce compromise likelihood and limit damage if one component is taken over. The system must still maintain:

- Continuous ordering and payment capabilities.
- Role-based employee access.
- Integrations with approved partners.
- Rapid deployment of bug fixes.
- Scaling during peak seasons.
- Auditing and transaction traceability for investigations.

These constraints influence control selection. For instance, shutting down all public APIs would reduce exposure but halt sales. The goal is to eliminate unnecessary entry points and tightly control those that must remain.

## 3. Step 1 — Inventorying the Current Attack Surface

### 3.1. Identifying Assets and Entry Points

The project team builds an inventory from the service catalog, cloud inventory, DNS, API gateway, ingress controller, firewalls, CI/CD, and owner confirmations.

| Asset or Entry Point | Current State | Initial Observation |
|---|---|---|
| **shop.example.test** | Public website | Must remain; must protect sessions and data |
| **api.example.test** | Public API gateway | Primary entry point for mobile and partners |
| **admin.example.test** | Public admin portal | Sensitive functionality; needs exposure reduction |
| **old-api.example.test** | Old API version still resolves | Unclear whether consumers still use it |
| **debug.example.test** | Debug endpoint still exists | No clear production need |
| Kubernetes ingress | Multiple host rules | Some services published directly |
| SSH bastion | Accessible from broad IP ranges | Needs identity and source restriction |
| CI/CD runner | Rights to deploy across multiple namespaces | Large blast radius if runner is compromised |

The inventory must record owner, environment, exposure, business criticality, processed data, and verification timestamp. Having a DNS record for a hostname does not mean the service still needs to exist; conversely, a service may still be reachable via IP or cloud endpoint even after DNS is removed.

### 3.2. Classifying Entry Points

Entry points can be categorized by source and interaction type:

- Public web: website, login pages, forms, and file upload features.
- Public API: REST, GraphQL, webhooks, and mobile endpoints.
- Partner interface: callbacks, API keys, allowlists, and VPN connections.
- Administrative interface: console, bastion, dashboards, and admin APIs.
- Cloud control plane: resource management APIs, metadata endpoints, and identity federation.
- Build interface: source repositories, package registries, runners, and deployment controls.
- Internal service interface: service-to-service, message broker, and database listeners.

Classification helps determine the right control layer. An administrative endpoint should not be protected solely by API gateway rate limiting; it requires identity controls, authorization, and a dedicated network path.

### 3.3. Classifying by Need to Retain

Each entry point receives an initial disposition:

| Category | Meaning | Handling Direction |
|---|---|---|
| Required | Clear business need and owner | Retain, control, and monitor |
| Replaceable | Function needed, but can move to another endpoint or architecture | Plan replacement |
| Temporary | Needed only for a limited timeframe or environment | Set expiration date and auto-remove |
| Unused | No valid consumers or purpose after verification | Decommission |
| Unknown | Unclear owner or purpose | Keep under investigation; constrain exposure within safe bounds |

Do not immediately delete entry points in the unknown state. Verify through owners, logs, contracts, configurations, and business cycles before deciding.

## 4. Step 2 — Identifying Attack Paths and Risks

### 4.1. Scenario A: Old API and Data Access Rights

**old-api.example.test** remains public. The API uses the same identity provider as the new API, yet several old routes do not enforce order ownership checks consistently.

Hypothetical attack path:

1. Attacker discovers the old hostname via DNS or documentation.
2. Old endpoint accepts a valid token.
3. A route checks only whether the user is logged in.
4. Requests altering the order ID may return another customer's data.
5. Order data and personal information face unauthorized access risk.

Root risks include an unneeded endpoint, inconsistent authorization, and missing consumer inventory. Adding only a WAF rule fails to address the root cause that the old API is still running.

### 4.2. Scenario B: Broadly Exposed Admin Portal

**admin.example.test** is reachable from the Internet. Employees log in through the identity provider, yet access conditions requiring managed devices or an administrative network are missing.

Hypothetical attack path:

1. Attacker discovers the admin page.
2. Uses leaked credentials or phishing.
3. Logs into an employee account.
4. Abuses broad permissions to look up or alter orders.
5. Can cause changes affecting many customers.

Controls must focus on reducing reachability, strong authentication, authorization, and monitoring privileged actions.

### 4.3. Scenario C: Broad Workload Egress

The Order service can open outbound connections to many Internet addresses. An exploited dependency or process could exfiltrate data or reach unintended external services.

Hypothetical attack path:

1. Attacker exploits a flaw in a service.
2. The process holds permissions to read order data.
3. Workload opens an outbound connection to an external endpoint.
4. Data is exfiltrated or the workload accesses other resources.

Appropriate controls include need-based egress allowlists, workload identities, restricted data permissions, DNS controls, and telemetry. Blocking only a single IP observed in an incident is insufficient if the workload can still connect to any other destination.

### 4.4. Scenario D: Overly Broad CI/CD Deployment Privileges

A shared runner has rights to read numerous secrets and deploy to all production namespaces. If a pipeline or token is compromised, an attacker could alter many services.

Hypothetical attack path:

1. Malicious code or an unauthorized change enters the pipeline.
2. Runner executes the job with broad privileges.
3. Secrets or deployment tokens are extracted.
4. Malicious artifacts are released.
5. Multiple production workloads are impacted.

Controls must limit runner permissions, separate environments, protect artifacts, and verify build provenance.

### 4.5. Contextual Risk Assessment

Do not prioritize based solely on port counts or CVSS. Consider:

- Entry point reachability.
- Authentication capability and exploitation preconditions.
- Privileges of the affected component.
- Data sensitivity.
- Potential to pivot to other assets.
- Availability of compensating controls.
- Operational impact of closing or replacing the entry point.

| Scenario | Exposure | Potential Impact | Initial Priority |
|---|---|---|---|
| Old API missing object authorization | Public | Exposure of many customers' data | Urgent / High |
| Public admin portal | Public | Data alteration and privileged actions | High |
| Unrestricted workload egress | Internal workload with outbound | Exfiltration and external endpoint access | High |
| Runner deploying across many namespaces | Build trust boundary | Supply chain and production compromise | High |
| Debug endpoint without clear owner | Public | Information leak or unintended actions | Urgent to verify and remove if unneeded |

This is a hypothetical case study assessment. In real environments, priority must rely on evidence and organizational policy.

## 5. Step 3 — Setting Control Selection Principles

### 5.1. Eliminate Before Hardening

Decision order should start by asking whether an entry point needs to exist:

1. Remove functions, endpoints, accounts, or resources no longer needed.
2. Consolidate duplicate entry points where feasible.
3. Limit exposure of entry points that must remain.
4. Reduce component privileges and data scope.
5. Add authentication, authorization, validation, and protocol protections.
6. Monitor, alert, and verify periodically.

Removing unnecessary entry points reduces the number of paths requiring defense. However, verify dependencies and rollback readiness before decommissioning.

### 5.2. Selection Principles

A selected control should satisfy these criteria:

- **Risk reduction:** lowers exploitability or impact of a concrete attack path.
- **Coverage:** protects the exact in-scope assets and flows.
- **Enforceability:** enforceable and testable, not reliant solely on guidelines.
- **Least privilege:** restricts permissions and reachability to actual needs.
- **Resilience:** avoids introducing a single point of failure or degrading service.
- **Observability:** provides logs and evidence confirming control operation.
- **Operability:** operations teams can maintain, update, and handle exceptions.
- **Measurability:** has before-and-after metrics to gauge effectiveness.

### 5.3. Distinguishing Preventive, Detective, and Corrective Controls

| Control Type | Role | Example |
|---|---|---|
| Preventive | Blocks unauthorized entry points or behaviors | Remove old endpoints, private admin access, deny-by-default |
| Detective | Detects violations or anomalous changes | DNS inventory alerts, audit logs, egress anomalies |
| Corrective | Recovers or limits impact after detection | Revoke credentials, isolate workloads, roll back deployments |

A strong design combines all three. Preventive controls reduce occurrence probability; detective controls catch what slips through; corrective controls limit incident duration and impact.

## 6. Step 4 — Selecting Controls for Each Scenario

### 6.1. Old API: Decommission and Standardize Authorization

**Options Considered**

- Remove DNS and ingress for the old API.
- Block old routes at the gateway.
- Migrate valid consumers to the new API.
- Standardize object-level authorization in services.
- Restrict token audience and scope per API.
- Monitor requests to the old hostname during transition.

**Case Study Selection**

The project team confirms no valid business consumers remain after the final partner migrates to the new API. The old API enters decommission change management. The team performs:

1. Freezes new integrations with the old API.
2. Notifies identified consumers and confirms migration timing.
3. Blocks old routes at the gateway within a change window.
4. Deletes ingress and DNS records after confirming no valid flows remain.
5. Removes the service deployment and unneeded dedicated secrets.
6. Re-scans the inventory to verify the endpoint is no longer exposed.
7. Retains logs and evidence per retention policy.

For the new API, the team adds ownership and tenant checks at the service layer. The gateway continues validating tokens, while the service enforces business permissions per object.

**Why Selected**

- Completely removes an entry point with no remaining purpose.
- Reduces routes needing maintenance and testing.
- Fixes the root cause of inconsistent authorization.
- Reduces risk of old APIs being forgotten after new releases.

**Conditions and Risks**

If logs do not span the business cycle or partners have not confirmed, do not delete immediately. Use an observation window and rollback plan; do not treat low traffic as sole proof.

### 6.2. Admin Portal: Reduce Exposure and Strengthen Identity Protection

**Options Considered**

- Move the admin portal behind a private network or zero-trust access gateway.
- Require phishing-resistant MFA for privileged accounts.
- Enforce device posture and managed devices.
- Restrict privileges by role and job duty.
- Require step-up authentication for sensitive actions.
- Separate administrative accounts from daily-use accounts.
- Log audits and alert on privileged actions.

**Case Study Selection**

The admin portal moves behind a private access gateway. Staff gain access only after authenticating via the identity provider, completing MFA, and using a device meeting management policy. Roles split into customer support, order supervisor, and platform administrator.

Actions like refunds, post-confirmation shipping address edits, and permission changes require step-up authentication or additional approval. Backend API services still check permissions independently rather than relying wholly on the gateway.

**Why Selected**

- Reduces outsiders' ability to reach administrative pages.
- Increases identity and device assurance.
- Limits blast radius if an account is compromised.
- Produces an audit trail for business-impacting actions.

**Conditions and Risks**

Controlled emergency access procedures are needed if the identity provider or access gateway fails. Break-glass accounts must be protected, monitored, and periodically tested. Never let fallback mechanisms become uncontrolled standing access paths.

### 6.3. Workload Egress: Restrict Connection Destinations

**Options Considered**

- Default deny outbound at the namespace or workload level.
- Allowlist FQDNs or service endpoints per need.
- Separate DNS resolvers and inspect DNS queries.
- Use workload identities instead of static credentials.
- Limit data and secret read permissions.
- Log network flows and alert on anomalous egress.

**Case Study Selection**

The team determines the Order service only needs to reach the internal message broker, the payment provider via the Integration service, and specific telemetry endpoints. Egress policies are designed around those destinations. The Order service cannot connect directly to arbitrary Internet addresses.

The Integration service has its own identity, partner secret access is restricted, and outbound traffic is limited to required endpoints. DNS and network flows are monitored to detect changes.

**Why Selected**

- Reduces direct exfiltration capability from workloads.
- Limits endpoints reachable after service exploitation.
- Creates a clear boundary between internal business logic and external integrations.
- Aids detection of anomalous connections.

**Conditions and Risks**

IP-only allowlists are hard to maintain when providers change addresses. FQDN allowlists require proper enforcement mechanisms and DNS protection. DNS, TLS, failover, and backup endpoints must be tested before production rollout.

### 6.4. CI/CD Runner: Limit Privileges and Deployment Scope

**Options Considered**

- Separate runners by environment and trust level.
- Use short-lived tokens or workload identities.
- Grant deploy permissions only to required namespaces or services.
- Separate build, sign, and deploy stages.
- Protect branches, reviews, and pipeline definitions.
- Verify artifact provenance and image digests.
- Scope secrets per job and execution window.

**Case Study Selection**

Production runners are separated from development runners. Build jobs have no production deployment permissions. Deploy jobs receive short-lived tokens scoped only to assigned namespaces. Artifacts are built, signed or provenance-verified per process, and deployed using exact approved digests.

**Why Selected**

- Reduces blast radius if a pipeline or runner is compromised.
- Prevents untrusted build code from inherently gaining production access.
- Improves traceability of artifacts to source and approvals.
- Reduces storage of long-lived static deployment keys.

**Conditions and Risks**

Separating runners raises operational overhead. Runner images, patching, caching, and secret delivery must be standardized. Short-lived tokens can still be abused within their validity window, so audience, scope, and lifetime must be restricted.

## 7. Step 5 — Comparing and Prioritizing Controls

### 7.1. Selected Control Matrix

| Attack Path | Primary Control | Supporting Controls | Expected Outcome |
|---|---|---|---|
| Public old API | Decommission endpoint | Inventory, consumer migration, DNS/ingress review | Eliminates an unnecessary entry point |
| API missing object authorization | Server-side authorization | Token scope, negative tests, auditing | Reduces unauthorized data access |
| Public admin portal | Private access gateway | MFA, device posture, role separation | Reduces reachability and takeover risk |
| Broad workload egress | Default deny and allowlist | Workload identity, DNS/flow monitoring | Reduces exfiltration and external access |
| Overprivileged CI/CD runner | Runner isolation and least privilege | Short-lived tokens, artifact provenance | Reduces supply chain blast radius |
| Public debug endpoint | Remove endpoint or disable debug | Deployment policy, external discovery | Eliminates unneeded functionality |

### 7.2. Assessing Benefit, Cost, and Deployment Risk

| Control | Risk Reduction | Relative Cost | Deployment Risk |
|---|---|---|---|
| Remove old API | High if endpoint is unneeded | Low to medium | May affect undiscovered consumers |
| Service authorization | High | Medium | Policy bugs may wrongly block or miss objects |
| Private admin access | High | Medium to high | May impact staff and emergency workflows |
| Egress allowlist | High | Medium | May block valid integrations or failovers |
| Runner isolation | High | Medium to high | Increases pipeline complexity and maintenance |
| Remove debug endpoint | High when endpoint is unneeded | Low | May hinder diagnostics if alternatives are lacking |

Cost ratings are relative within the case study. Organizations must factor in engineering effort, licensing, operations, complexity, migration time, and downtime impact.

### 7.3. Priority Ranking

A pragmatic ranking combines:

- Risk reduction achieved.
- Number of assets or attack paths covered.
- Implementation time.
- Verifiability.
- Operational impact.
- Dependencies on other changes.

Avoid mechanical point-summing without an approved scale. Document ranking rationale and decision owners.

In the case study, suggested order:

1. Remove the debug endpoint after confirming it is unneeded.
2. Decommission the old API after completing migration and consumer checks.
3. Add object-level authorization to the new API.
4. Move the admin portal to private access and complete MFA/role separation.
5. Roll out per-workload egress policies.
6. Separate CI/CD runners and permissions by environment.
7. Add discovery, drift detection, and periodic reviews to prevent surface re-emergence.

Actual execution order may shift if active exploitation evidence exists. Controls stopping ongoing harm take priority under incident response.

## 8. Step 6 — Planning Implementation

### 8.1. Phase 0: Verification and Preparation

- Lock down the entry point inventory and owners.
- Verify consumers, contracts, and business cycles.
- Create change records and assess impact.
- Select test environments and test cases.
- Define stop criteria, rollback procedures, and approvers.
- Record baseline metrics for exposure, traffic, permissions, and operational errors.

### 8.2. Phase 1: Eliminating Unnecessary Entry Points

- Disable the debug endpoint.
- Remove old routes and services after migration.
- Delete unused DNS, ingress, and load balancer rules.
- Remove unneeded credentials, secrets, and bindings.
- Check for leftover dangling DNS or orphaned resources.
- Update the inventory and service catalog.

### 8.3. Phase 2: Reducing Privileges and Exposure

- Move the admin portal to private access.
- Enable MFA and device posture checks.
- Separate roles and service identities.
- Enforce authorization in services.
- Restrict egress per workload.
- Separate runners and deployment permissions.

### 8.4. Phase 3: Automation and Monitoring

- Periodically scan public endpoints and DNS.
- Reconcile cloud inventory with the service catalog.
- Detect new ingress, port, and egress rules.
- Alert on shared secrets or credentials.
- Track changes to IAM, runners, and network policies.
- Automatically generate findings when controls drift from baseline.
- Re-evaluate controls after every major architectural change.

### 8.5. Sample Rollout Plan

~~~yaml
attack_surface_reduction:
  scope: northwind-retail-production
  workstreams:
    - id: remove-unused-entrypoints
      owner: platform-team
      actions:
        - retire-debug-endpoint
        - migrate-consumers-from-old-api
        - remove-old-api-ingress-and-dns
      acceptance:
        - no-approved-consumer-on-old-api
        - no-public-debug-endpoint
    - id: protect-administration
      owner: iam-and-platform
      actions:
        - move-admin-portal-to-private-access
        - enforce-phishing-resistant-mfa
        - separate-administrative-roles
      acceptance:
        - admin-access-requires-approved-identity-and-device
        - privileged-actions-are-audited
    - id: constrain-workloads
      owner: cloud-security
      actions:
        - apply-egress-default-deny
        - allow-required-service-destinations
        - use-workload-identity
      acceptance:
        - required-flows-pass
        - unapproved-egress-is-blocked
    - id: harden-delivery
      owner: devsecops
      actions:
        - isolate-production-runners
        - issue-short-lived-deployment-identity
        - verify-artifact-digest
      acceptance:
        - build-runner-cannot-deploy-to-production
        - deployment-scope-is-limited
~~~

This is an illustrative plan template, not a schema for a specific change-management tool. In execution, add deadlines, dependencies, change IDs, rollback plans, and evidence per organizational process.

## 9. Step 7 — Testing and Verifying Controls

### 9.1. Verifying Entry Point Removal

- DNS no longer resolves retired hostnames per target state.
- No public ingress, load balancer, or gateway routes remain.
- No target services or resources are left behind.
- No valid consumers continue calling the old endpoint.
- External discovery does not rediscover the endpoint within test scope.
- Inventory and service catalog reflect the new state.

Do not rely on a single DNS query. Account for TTL, resolver caches, IPv4/IPv6, CDN, and direct-access endpoints.

### 9.2. Verifying Authorization

- Users can read only objects within their permitted scope.
- Tenant A users cannot access tenant B data.
- Support roles cannot perform out-of-scope administrative actions.
- Modifying IDs in requests does not expose other objects.
- API enforces permissions server-side.
- Negative tests and audit logs match expected results.

### 9.3. Verifying Admin Access

- Unqualified Internet access attempts are denied.
- Identities lacking MFA or compliant devices are blocked.
- Standard accounts cannot access privileged functions.
- Step-up authentication is prompted on sensitive operations.
- Break-glass access is monitored and audited.
- Logs capture enough detail to trace user, device, and action.

### 9.4. Verifying Egress

- Flows to approved destinations continue working.
- Flows to unauthorized destinations are blocked.
- DNS queries and flow logs correlate back to workloads.
- No workload uses broad egress outside policy.
- Failover endpoints and certificate validation work properly.
- Alerts fire when policies change or anomalous flows occur.

### 9.5. Verifying CI/CD

- Development runners cannot deploy to production.
- Deployment tokens hold only required scope and lifetime.
- Build jobs cannot read out-of-scope secrets.
- Artifact digests are verified prior to deployment.
- Pipeline changes undergo review and auditing.
- Commits, workflows, runners, and approvers for releases are traceable.

## 10. Step 8 — Measuring Before-and-After Effectiveness

### 10.1. Baseline and Metrics

Record the baseline prior to rollout. After rollout, measure using the same scope and methodology for comparison.

| Metric | Hypothetical Baseline | Post-Change Target |
|---|---:|---:|
| In-scope public hostnames | 18 | 10 |
| Public API versions remaining | 3 | 1 |
| Public admin interfaces | 1 | 0 |
| Public debug endpoints | 2 | 0 |
| Workloads with unrestricted egress | 12 | 0 |
| Runners with multi-environment deploy rights | 4 | 0 |
| Shared service accounts | 7 | 1 or fewer by exception |
| Entry points without an owner | 5 | 0 |

Numbers are hypothetical exercise figures. Targets should be tuned to service requirements, environments, and risk appetite.

### 10.2. Control Effectiveness Metrics

- Number of unneeded entry points removed.
- Percentage of public endpoints with valid owners and purposes.
- Percentage of workloads enforcing egress policies.
- Percentage of services using workload identities or dedicated credentials.
- Percentage of admin access meeting MFA and device policies.
- Number of findings for dangling DNS or orphaned endpoints.
- Count of control drift or bypass occurrences.
- Time to detect new entry points.
- Number of incidents caused by control changes causing disruption.
- Percentage of remediations verified by testing.

Reducing port or hostname counts alone is insufficient to conclude better security if remaining endpoints hold broad privileges or sensitive data. Measure both exposure and control quality.

### 10.3. Interpreting Results Cautiously

If public hostnames drop from 18 to 10 yet four remaining hostnames are sensitive APIs, risk may still be high. If egress is blocked yet workloads can reach an open proxy, the control missed its goal. If the admin portal moves behind a private network yet admin accounts remain overprivileged, blast radius is unresolved.

Re-evaluate attack paths after changes to see if attackers still have equivalent or bypass routes.

## 11. Managing Trade-Offs and Residual Risk

### 11.1. Surface Reduction May Impact Availability

- Egress allowlists may block provider backup endpoints.
- Private admin access may hinder on-call incident responders.
- Decommissioning old APIs may disrupt unmigrated partners.
- Separating runners may lengthen deployment times.
- MFA or device posture may block unmanaged devices.

Each change must define impact scope, rollout window, rollback plan, and support owner.

### 11.2. Residual Risk

After rollout, some items may remain:

- Endpoints that must stay public.
- Partners requiring fixed IPs or hostnames.
- Legacy workloads lacking workload identity support.
- Break-glass procedures requiring maintenance.
- Dependencies not yet upgradeable.
- Egress to providers needing broader scopes due to service behavior.

Each residual risk must have a description, owner, compensating controls, approver, and review date. Never use exceptions to rubber-stamp unimplemented controls without a plan.

### 11.3. Preventing Surface Re-Emergence

- Use IaC and policy-as-code to govern ingress/egress.
- Require owners and expiration dates for temporary endpoints.
- Periodically scan DNS and public assets.
- Inspect new cloud resources and public exposure.
- Enforce service templates with security baselines.
- Check service account and CI/CD permissions inside pipelines.
- Tie change reviews to the attack surface inventory.
- Alert upon detecting out-of-baseline endpoints, ports, or trust relationships.

## 12. Case Study Outcome and Final Decisions

The Northwind Retail team selects the following control combination:

1. Remove the debug endpoint and old API after verifying consumers.
2. Add service-layer authorization for objects and tenants.
3. Move the admin portal to private access, MFA, and role separation.
4. Enforce per-workload default-deny egress allowing only required destinations.
5. Isolate production runners, restrict deployment identities, and verify artifacts.
6. Maintain inventory, discovery, and drift detection to prevent endpoint re-emergence.

These decisions shrink public entry points, curb lateral movement from a compromised workload, cut pipeline privileges, and improve change detection. Customer-facing public endpoints remain active with commensurate controls.

No single control solves every attack path. Effectiveness comes from removing redundant entry points, narrowing privileges, segmenting flows, verifying identities, and maintaining observability.

## 13. Attack Surface Reduction Control Selection Checklist

- [ ] Inventory of assets, endpoints, services, and owners exists.
- [ ] Required, replaceable, temporary, unused, and unknown entry points are distinguished.
- [ ] Attack paths and exploitation preconditions are described.
- [ ] Exposure, permissions, data, and blast radius are evaluated.
- [ ] Entry point removal was considered before adding protective layers.
- [ ] Controls clearly tie to the risks being reduced.
- [ ] Coverage, enforceability, and operability are evaluated.
- [ ] Dependencies, impact, and rollback plans are identified.
- [ ] Owners and deadlines are assigned for each control.
- [ ] Positive and negative tests exist for expected behaviors.
- [ ] Before-and-after change evidence exists.
- [ ] Remaining attack paths and bypass possibilities are checked.
- [ ] Exceptions have compensating controls and review dates.
- [ ] Drift and surface re-emergence monitoring is in place.

## 14. Self-Check Exercises

**Exercise 1 — Selecting Controls for an Old Endpoint**

An old API still sees low traffic but lacks a clear owner. Identify the steps needed before deciding to remove the endpoint.

**Hint:** verify the inventory, logs across business cycles, consumers, contracts, and owner. Classify traffic, notify, and plan migration. Remove only with evidence that no valid dependencies remain and with rollback prepared.

**Exercise 2 — Selecting Controls for an Admin Portal**

An admin portal has MFA yet remains public and shares roles between customer support and platform administration. Select additional controls and explain priority order.

**Hint:** reduce exposure via private access or zero-trust gateway, separate roles, apply least privilege, step-up authentication, and auditing. Check break-glass and emergency access procedures.

**Exercise 3 — Selecting Controls for Egress**

A workload needs to call a payment provider, internal message broker, and telemetry endpoint. Propose an egress policy and verification method.

**Hint:** default deny, allowlist destinations by function, workload identity, DNS/flow monitoring, and testing both permitted and forbidden flows. Account for backup endpoints and provider DNS changes.

**Exercise 4 — Comparing Two Approaches**

Operations proposes deploying a WAF across all endpoints. Architecture proposes removing unneeded endpoints, restricting admin access, and enforcing service authorization. Analyze protection scope, cost, and gaps of each option.

**Hint:** a WAF helps filter certain requests but does not replace decommissioning, identity controls, or business authorization. Evaluate controls against attack paths and combine appropriate layers.

## 15. Conclusion

Selecting controls to reduce attack surface begins with the inventory and attack paths, then determines which entry points must stay, which can be replaced, and which should be eliminated. The case study shows effective measures combine retiring redundant endpoints, lowering admin interface exposure, restricting egress, enforcing least privilege, and securing the supply chain. Each control needs an owner, test criteria, evidence, and drift tracking. Measuring effectiveness via actual changes in exposure, permissions, and attack paths ensures the surface shrinks while services continue meeting business needs.
