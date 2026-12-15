# Bounding testing scope

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Verification framework** chapter. It guides how to define boundaries, assets, activities, and permitted conditions prior to performing security testing. Clear scope keeps assessment teams focused on approved targets, prevents unintended impact on external systems or third parties, and generates reproducible, cross-referenceable evidence.

## 1. What is testing scope?

**Testing scope** is the set of assets, environments, accounts, interfaces, methods, timeframes, and impact bounds authorized during a security verification activity. Scope must answer three questions: what to test, how to perform it, and under what conditions to stop.

A scope typically includes:

- Authorized assets: domains, hostnames, IPs, APIs, applications, cloud accounts, clusters, devices, or repositories.
- Environments: production, staging, test, sandbox, or dedicated lab.
- Identities and privileges: test accounts, roles, tenants, service identities, and granted permissions.
- Activities: configuration checks, scans, authentication verification, authorization checks, bounded fuzzing, or business logic testing.
- Time windows, source IPs, rates, request caps, and operational conditions.
- Excluded assets, third parties, sensitive data, and prohibited activities.
- Approvers, emergency contacts, stop conditions, and reporting procedures.

A product name or a top-level domain is insufficient to define scope. For example, permission to test `api.example.test` does not automatically include every subdomain, IP address, tenant, CDN origin, or SaaS service used by that domain.

## 2. Why bound testing scope?

Security testing can generate load, modify data, lock accounts, trigger alerts, send messages to partners, or disrupt business workflows. Scope controls these impacts and ensures results tie to assets the organization authorized for assessment.

| Lack of bounds | Risk |
|---|---|
| Failing to verify IP or domain ownership | Testing assets belonging to customers, vendors, or other organizations by mistake |
| Failing to distinguish production and staging | Modifying real data or disrupting live services |
| Failing to specify methods | High-intensity scans or destructive probes exceeding objectives |
| Lacking test accounts and tenants | Accessing real data or crossing privileges between tenants |
| Lacking time windows and load thresholds | Causing availability incidents or impacting users |
| Lacking stop conditions | Continuing activity after observing unintended impact |
| Lacking third-party procedures | Violating provider contracts or terms of service |

Bounding scope also makes results more reliable. Knowing exact versions, environments, testing origins, and privileges used allows teams to explain results and reproduce them under equivalent conditions.

## 3. Defining testing objectives and questions

Before listing assets, define the questions testing must answer. Examples:

- Do public APIs require authentication and proper per-resource authorization?
- Can a workload access databases or metadata endpoints beyond its needs?
- Does a configuration change expose administrative ports to the Internet?
- Can a tenant A user access tenant B data?
- Are secrets leaked into artifacts, logs, or responses?

Objectives should tie to specific security requirements, risks, controls, or findings. Avoid overly broad goals like "test the entire system" without matching inventory and authority.

Identify the assessment type: architecture review, configuration review, vulnerability scan, penetration test, API test, cloud posture assessment, authorization testing, or tabletop. Each type carries different methods, access rights, and impact bounds.

## 4. Listing in-scope assets

In-scope assets must be described precisely enough for testers to verify exact targets. A list may include:

| Asset type | Identifiers to record | Attributes to confirm |
|---|---|---|
| Domain/hostname | Specific FQDNs and wildcards if permitted | Owner, DNS records, environment, included/excluded subdomains |
| IP/network | CIDR or specific addresses | Owner, region, routing, NAT, shared hosting |
| Web/API | Base URLs, versions, routes, or API collections | Auth method, tenant, test accounts, rate limits |
| Cloud | Organization/account/project/subscription and region | Resource IDs, test roles, shared services |
| Container/platform | Cluster, namespace, workload label, or service ID | Cluster owner, node/shared tenancy, production boundary |
| Endpoint/device | Asset ID, hostname, or serial per inventory | Location, owner, state, and permitted methods |
| Source/build | Repository, branch, commit, pipeline, or artifact | Read/write permissions, secret handling, build environment |

For each asset, record owner, approver, environment, effective dates, and verification source. If assets change addresses or are created dynamically, use stable identifiers such as resource IDs, account IDs, or workload labels with verification conditions.

## 5. Defining out-of-scope and shared assets

The out-of-scope list is as important as the in-scope list. Explicitly record assets or activities barred from testing, such as:

- Domains, IPs, tenants, or subscriptions belonging to other customers.
- Provider-managed SaaS systems or cloud control planes without separate approval.
- Production databases holding real data when testing is restricted to staging.
- Payment systems, SMS/email senders, phone calls, shipping, or partner systems with side effects.
- OT/ICS equipment, medical devices, or physical safety systems.
- Administrative services, backups, identity providers, or out-of-scope shared infrastructure.
- Denial of service, data destruction, persistence, social engineering, or phishing unless explicitly authorized.

Shared assets must be flagged separately. A single load balancer, DNS zone, cluster, database, or identity provider may serve multiple applications. Altering or scanning shared assets can impact out-of-scope users. Test only owner-confirmed portions and define impact isolation measures.

Do not infer testing authorization from technical reachability. Seeing an IP or endpoint on the Internet does not prove the asset belongs to the organization or is authorized for testing.

## 6. Distinguishing technical scope and legal scope

Testing authorization must be verified by ownership, contracts, and terms of service. If assets belong to vendors, customers, partners, or other units, obtain approval matching the activity type and testing timeframe.

For cloud or SaaS:

- Check provider security testing policies and acceptable use terms.
- Confirm accounts, subscriptions, projects, regions, and resources under organizational control.
- Check advance notification or testing registration requirements.
- Confirm restricted methods, especially high load, DoS, phishing, malware simulation, or control-plane access.
- Retain provider approval evidence where needed.

For third-party integrations, identify allowed APIs, tenants, credentials, and data. Test integration flows only within contractual boundaries. Evaluating third-party systems requires separate authorization from their authorized owners.

## 7. Specifying testing methods and intensity

Scope must specify permitted methods and depth. Examples:

| Method | Details to specify |
|---|---|
| Passive review | Readable data sources, read privileges, and evidence protection |
| Asset discovery | IP/domain ranges, query sources, rate, and enumeration caps |
| Vulnerability scanning | Scanner, profile, probe types, concurrency, retries, and run hours |
| Authenticated testing | Accounts, roles, tenants, access rights, and test data |
| API testing | Collections/versions, endpoints, request limits, test data, and side effects |
| Fuzzing | Components, input boundaries, duration, rate, and stop criteria |
| Penetration testing | Permitted techniques, excluded techniques, escalation, and evidence handling |
| Social engineering | Targets, channels, content, timing, and participant safeguards |

Do not apply a single concurrency or request rate across all systems. Set thresholds based on service capacity, baseline traffic, SLAs, and monitoring capability. For tests risking side effects, use test accounts, sandboxes, synthetic data, and mock endpoints.

## 8. Timeframes, testing origins, and operational conditions

Rules of engagement must record:

- Start/end dates and time zones.
- Testing windows, blackout hours, or peak business periods.
- Source IPs, scanner identities, accounts, and user agents if identification is needed.
- Request rate, concurrency, timeouts, retries, and load caps.
- Monitors and communication channels when alerts trigger.
- Procedures for notifying when testing sources change or scope expansion is needed.
- Pause, resume, and termination workflows.

If testing from cloud runners or third parties, record variable source IPs and verification methods. Prevent activity from unlisted sources from being mistaken for authorized testing team activity.

## 9. Test data and information protection

Prefer synthetic or explicitly approved test data. Specify:

- Data types used and sensitivity classification.
- Test tenants, accounts, and records.
- Whether reading, modifying, deleting, or exporting data is permitted.
- Cloning, masking, reset, and cleanup procedures.
- Access rights, storage locations, and evidence retention periods.
- Redaction rules for tokens, passwords, cookies, private keys, and personal data.

Do not use real customer data if objectives can be met with synthetic data. If verifying a vulnerability requires real data, obtain separate approval, impose strict minimization, and follow evidence-handling rules. Omit sensitive data from reports or tickets whenever unnecessary.

## 10. Defining stop conditions and emergency contacts

A stop condition is a signal requiring testing to pause or end to avoid unintended impact. Examples:

- Availability, latency, error rate, or queue depth exceeds agreed thresholds.
- Out-of-scope real data or unauthorized tenant access is encountered.
- Tasks cause data modification, transactions, or messages sent to real users.
- Scanners generate abnormal load, systems restart, or instability signs appear.
- Real credentials, secrets, or personal data appear in output.
- Signs emerge that a third party or out-of-scope asset is affected.
- Coordinators, owners, or providers order a halt.
- Activity risks destroying evidence or interfering with active incident response.

Scope must include emergency contacts, communication channels, individuals empowered to order a halt, and acknowledgment procedures. When a stop condition occurs, halt related activity, preserve minimal evidence, notify coordinators, and resume only after clearance.

## 11. Scope changes and version management

Scope may change when new assets are uncovered, endpoints move, environments shift, or a dependency needs verification. Every change must be logged and approved prior to execution.

Scope change workflow:

1. Describe the new asset or method and the rationale for adding it.
2. Verify ownership, dependencies, third-party involvement, and impact.
3. Re-evaluate risks, data, methods, and stop conditions.
4. Obtain approval from the proper owners and stakeholders.
5. Update scope version, effective period, and out-of-scope list.
6. Notify testers, SOC, SRE, and impacted teams.
7. Execute new activities only after the updated scope takes effect.

Do not expand scope based solely on technical findings mid-test. If an unapproved yet seemingly related asset is discovered, record minimal metadata, stop active interaction, and ask the owner for confirmation.

## 12. Example: testing a multi-tenant platform API

A team is tasked with assessing a SaaS platform's API in staging. Scope covers `staging-api.example.test`, two test tenants A/B, three user/admin accounts, and profile read/update endpoints. The goal is verifying authentication, object-level authorization, validation, and response minimization.

**In-scope:** staging API version v2, two test tenants, owner-provided accounts, agreed max request rate, synthetic data, and scheduled window. Permitted to send invalid schemas, swap IDs between the two test tenants, and inspect responses/errors.

**Out-of-scope:** production domains, customer tenants, real payment gateways, email/SMS delivery, DoS, phishing, cloud configuration changes, and testing provider systems.

**Stop conditions:** latency or error rate exceeds threshold, production data appears, requests create real transactions, credentials leak, or owners order a stop. If cross-tenant data leakage is observed, stop related requests, save request IDs and redacted responses, and notify the incident contact.

Sample scope record:

```yaml
assessment: API-STAGING-2026-04
purpose: verify-authz-and-data-exposure
environment: staging
in_scope:
  domains:
    - staging-api.example.test
  api_version: v2
  tenants:
    - test-tenant-a
    - test-tenant-b
  identities:
    - test-user-a
    - test-user-b
    - test-admin
allowed_methods:
  - authenticated-api-testing
  - input-validation
  - object-authorization-checks
  - response-schema-review
out_of_scope:
  - production
  - customer-tenants
  - real-payment-and-notification-side-effects
  - denial-of-service
stop_conditions:
  - production-data-observed
  - service-health-threshold-exceeded
  - owner-or-incident-commander-stop
```

This is a structural example, not actual authorization. Asset lists, methods, limits, and approvers must match the organization's authorization documentation.

## 13. Evidence, reporting, and reproducibility

Every testing activity should reference the scope version and record:

- Test ID, objectives, timestamp, and executor.
- Asset ID, hostname, endpoint, environment, and tenant.
- Testing origin, account/role, and methods used.
- Results, redacted requests/responses, log/trace IDs, and control status.
- Observed impact, any stop conditions triggered, and notified parties.
- Discrepancies between approved scope and actual assets.
- Findings, priority, owner, and retest evidence.

Reports must explicitly state limitations: untested assets, prohibited methods, short observation windows, or missing permissions. Do not conclude the entire system is secure merely because one set of in-scope endpoints passed checks.

## 14. Pre-start scope quality check

Before releasing scope to testers, review:

1. Each asset has an owner and sufficiently precise identifiers.
2. In-scope and out-of-scope lists do not conflict or leave ambiguity.
3. Environments, tenants, regions, and versions are distinguished.
4. Testing authorization covers methods, windows, and execution origins.
5. Third parties have granted approval where required.
6. Test accounts and test data are ready without unintended reliance on real data.
7. Request rates, concurrency, and impact are bounded.
8. Stop conditions and emergency contacts are reachable during testing hours.
9. Evidence preservation and incident reporting procedures are agreed upon.
10. A workflow exists to update scope before expanding activities.

## 15. Checklist for bounding testing scope

- [ ] Testing objectives and questions are specifically defined.
- [ ] In-scope list includes asset IDs, owners, environments, and validity periods.
- [ ] Out-of-scope list and shared assets are explicitly documented.
- [ ] Ownership, authorization, and provider requirements are confirmed.
- [ ] Permitted methods and prohibited methods are explicitly listed.
- [ ] Test accounts, roles, tenants, and synthetic data are provisioned within scope.
- [ ] Time windows, source IPs, rates, and concurrency are specified.
- [ ] Side effects, sensitive data, and cleanup requirements are controlled.
- [ ] Stop conditions, emergency contacts, and halt authority are defined.
- [ ] Scope changes follow an approval and versioning workflow.
- [ ] Evidence, logs, reports, and retention periods are defined.
- [ ] Results explicitly note limitations and untested portions.

## Conclusion

Bounding testing scope clearly establishes the assets, methods, timeframes, and impact limits allowed during security verification. Good scope separates in-scope from out-of-scope, confirms ownership and third-party approvals, specifies test data, load caps, stop conditions, and change procedures. Recording scope versions alongside evidence keeps testing safe, reproducible, and aligned with approved boundaries.
