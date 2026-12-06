# Maintaining Links to Dashboards, Logs, Configurations, and Support Contacts

During routine operations, a dashboard or runbook link may still open from an old browser bookmark. During an incident, however, on-call responders need the exact dashboard for the failing service and environment, the exact logs for the relevant time window, the currently deployed configuration, and the exact team accountable for support. A broken link, missing permission, or pointer to an outdated document version can stall investigation, cause responders to modify the wrong environment, or page the wrong contact.

**Maintaining links to dashboards, logs, configurations, and support contacts** is the practice of organizing, verifying, and maintaining the operational references needed so authorized staff can move smoothly from a service or alert to authoritative information sources. These references may include dashboards, log queries, trace explorers, deployment configs, repositories, change records, runbooks, service catalogs, on-call schedules, ticket queues, vendors, and incident communication channels.

In the DevOps Reliability Operations module, links are part of handover capability and incident response. They must tie to a service, environment, owner, purpose, access method, and version. Operations teams must know which link is the source of truth, who is responsible when a link breaks, how to access info during emergencies, and how to update links after every change. Operational Readiness Review (ORR) must confirm on-call staff can locate and open the right docs, telemetry, configurations, and support contacts using their assigned permissions.

## 1. Why Must Operational Links Be Managed?

When an alert fires, responders quickly need answers to a chain of questions: Which service is impacted? What symptoms do users see? Where is observability data? What version is running? What just changed? Where is the canonical configuration? Who can help? If answers sit scattered across chats, personal bookmarks, or ownerless docs, investigations rely on tribal memory.

Well-managed operational links enable teams to:

- Navigate from the service catalog to overview and drill-down dashboards.
- Open log or trace queries scoped to the right service, environment, and time window.
- Inspect desired configuration versus actual runtime configuration.
- Locate commits, builds, artifact digests, and deployment records.
- Open the right runbook for an alert or failure mode.
- Find owners, on-call rotations, escalation paths, and support queues.
- Check dependencies, maintenance windows, and provider status.
- Locate evidence for ORR, change reviews, and incident postmortems.
- Reduce search time and avoid acting on the wrong environment.

### A Broken Link Is an Operational Defect

A URL may still return HTTP 200 yet load an empty dashboard, an outdated doc page, or a support form for a disbanded team. Therefore, link checks must go beyond checking whether a URL opens. You must verify content, scope, freshness, access permissions, and real-world usability.

For example, a latency alert might point to the staging dashboard instead of production. The link loads, yet misleads responders. A runbook might point to an old config with renamed secrets; following it wastes time or causes additional errors.

### Links Must Serve an Action

Every reference should clarify what the operator will do upon opening it:

| Link Type | Action Supported |
|---|---|
| Service catalog | Identify service, owner, criticality, and dependencies |
| Service overview dashboard | Assess overall health and user impact |
| Metrics dashboard | Inspect SLIs/SLOs, latency, errors, and saturation |
| Log query | Search errors by service, version, trace, or incident window |
| Trace explorer | Follow requests across dependencies |
| Configuration source | Identify canonical config and active revision |
| Runtime configuration view | Confirm actual values currently applied |
| Deployment history | Find releases, actors, digests, and change timestamps |
| Runbook | Execute diagnostics, mitigation, and recovery |
| On-call directory | Contact accountable responders |
| Support portal | Create or track requests with platform/providers |
| Incident channel | Coordinate updates and incident response |
| ORR evidence | Review test results and readiness decisions |

## 2. Building a Per-Service Link Inventory

Avoid maintaining one loose list of URLs for an entire module. Organize links by service or capability so on-call responders know which references apply to the component in front of them.

### Core Link Groups

A service profile may contain these groups:

1. **Service identity:** service name, description, criticality, environment, and owner.
2. **Observability:** overview dashboard, SLI/SLO, metrics, logs, traces, and alert definitions.
3. **Configuration:** repositories, manifests, IaC, feature flags, secret references, and runtime config views.
4. **Release:** source revisions, CI pipelines, artifact registries, deployment history, and rollback records.
5. **Operations:** runbooks, SOPs, maintenance procedures, backup/restore, and capacity plans.
6. **People and support:** service owner, on-call rotation, escalation contacts, platform team, and vendor support.
7. **Governance:** change process, risk register, security reviews, ORR, and postmortems.
8. **Dependencies:** databases, queues, identity providers, network, external APIs, and upstream/downstream services.

Not every service needs every group. Where inapplicable, explicitly note so rather than leaving readers guessing whether a link is missing.

### Service Landing Page Model

An operational landing page can follow this flow:

~~~text
Service: order-api
  Overview
    - Service catalog
    - Ownership and criticality
    - Dependency map
  Observe
    - Production overview dashboard
    - SLI/SLO dashboard
    - Logs and traces
    - Alert definitions
  Change
    - Configuration source
    - Deployment history
    - Release and artifact records
  Operate
    - Primary runbook
    - Common failure procedures
    - Backup and recovery
    - Capacity and maintenance
  Contact
    - Primary on-call
    - Service owner
    - Platform escalation
    - Vendor support
  Govern
    - ORR evidence
    - Change approvals
    - Incident history
~~~

The landing page should have a stable URL placed in alerts, the service catalog, and handover docs. Child links may evolve with tooling, while the landing page remains the canonical entry point.

## 3. Recording Metadata for Every Link

A bare URL is not enough. Record purpose, owner, scope, and usage so links can be reviewed and replaced.

### Recommended Metadata

| Field | Meaning |
|---|---|
| Link ID | Stable identifier in the inventory |
| Title | Operator-friendly display name |
| Type | Dashboard, log, config, runbook, contact, or support |
| Purpose | Question or action the link supports |
| Target | URL, repository path, or resource reference |
| Service scope | Applicable service or capability |
| Environment | Production, staging, development, or shared |
| Region / tenant scope | Geographic or tenant scope if applicable |
| Owner | Team accountable for content and availability |
| Audience | Groups permitted to use it |
| Access method | SSO, role, VPN, JIT, or support account |
| Source of truth | Whether it is canonical or just a reference copy |
| Version / revision | Revision, branch, release, or policy version |
| Last verified | Timestamp of most recent check |
| Review due | Next scheduled check timestamp |
| Fallback | How to find the resource if the primary link fails |
| Sensitivity | Data classification or restriction tier |
| Status | Active, deprecated, broken, or pending validation |

### Naming Links by Action

Titles like "Dashboard 1" or "Logs" are unclear. Use specific names:

- Production overview — `order-api`.
- SLI/SLO — checkout completion and latency.
- Error logs — `order-api` production.
- Deployment configuration — production overlay.
- Current release and artifact digest.
- Runbook — database connection saturation.
- Primary on-call — payments service.
- Platform escalation — managed database.

Names must include service and scope to prevent opening the wrong link across multiple environments or regions.

### Canonical Sources vs. Reference Copies

An exported dashboard image or a config file pasted into a ticket can serve as evidence, yet it is not the source of truth. The inventory must distinguish:

- Canonical source: where official edits and revisions reside.
- Read-only view: interface for viewing data or status.
- Snapshot/evidence: point-in-time capture for a specific review or incident.
- Fallback reference: backup source when primary systems are unreachable.

If multiple links share similar names, identify which is canonical. Never leave on-call staff choosing among conflicting copies without knowing which one is authoritative.

## 4. Maintaining Links to Dashboards and Telemetry

Dashboards must open to the right service, environment, region, and time range. Overview dashboard links should act as the primary entry point; specialized dashboards support symptom-based drill-down.

### Dashboards Need Context

A good dashboard link should:

- Specify production vs. staging.
- Specify service and region if the dashboard spans multiple scopes.
- Include an appropriate default time range for investigation.
- Use variables or filters with safe defaults.
- Display the latest data timestamp.
- Link to related SLIs/SLOs and alerts.
- Contain no credentials in the URL.
- Never broaden access merely because the dashboard was shared.

If links carry query parameters, verify they contain no tokens, secrets, or sensitive data. Never embed bearer tokens in URLs.

### Bidirectional Links Between Dashboards and Alerts

Alerts should open the corresponding dashboard pre-filtered by service/environment/alert labels. Dashboards should link back to alert definitions, runbooks, and owners. This lets responders move cleanly between detection, diagnosis, and action without manual hunting.

An alert record may reference:

- Alert rule and severity.
- Service and environment.
- Relevant dashboard panel.
- Log query or trace search.
- Runbook and escalation path.
- Owner and support channel.

Re-verify links whenever metric names, labels, folders, or dashboard UIDs change.

### Checking Freshness

A dashboard may load yet show stale data because a collector failed or queries no longer match schemas. The link inventory should explain how to confirm:

- Last successful scrape/ingestion.
- Data freshness or ingestion lag.
- Missing series or empty results.
- Whether dashboard variables select the right service.
- Whether metrics/queries still exist after instrumentation changes.

Never conclude a system is healthy merely because a dashboard shows no alerts or flat lines. Verify the telemetry pipeline itself.

## 5. Maintaining Links to Logs and Traces

Logs and traces are heavily queried during incidents, yet links must preserve context without exposing sensitive data.

### Log Query Links

A log link should specify:

- Backend or dataset.
- Service and environment.
- Namespace, cluster, or region if needed.
- Time range.
- Severity or error category.
- Trace ID, request ID, or correlation ID if already known in the incident.
- Query version or saved-search identifier.
- Query owner.

Prefer query templates with safe filters rather than URLs containing overly broad free-text queries. Queries must bound time ranges and scope to avoid full scans or displaying unnecessary payloads.

### Trace Explorer Links

Trace links may point to a specific trace ID or a saved query by service, operation, and latency/error. Note that trace IDs can act as identifiers linked to user activity; share only within authorized boundaries.

General trace search links should include:

- Service and operation.
- Environment/region.
- Error or latency filters.
- Time window.
- Sampling caveats if traces are sampled.
- Instructions to find correlated logs via correlation IDs.

### Access Control and Sensitive Data

Never place raw payloads, tokens, cookies, or personal data in URLs. When log backends require elevated roles, the inventory should state how to request JIT access or access via incident procedures. Responders need to know upfront which accounts hold access and who approves.

If the telemetry backend goes down, fallbacks may include collector buffers, archive queries, or platform team support procedures. Fallbacks must be tested, not just listed as unverified backup URLs.

## 6. Maintaining Links to Configurations and Actual State

Operational configurations live across multiple places: repositories, IaC, deployment manifests, config services, secret managers, and runtime environments. Distinguish desired configuration from actual runtime state.

### Configuration Categories to Reference

- Infrastructure as Code.
- Kubernetes manifests, Helm values, or deployment overlays.
- Application configuration.
- Feature flags.
- Network policies and firewall rules.
- IAM/RBAC policies.
- Autoscaling and resource limits.
- Database parameter groups.
- Queue/topic configurations.
- Certificate metadata.
- Secret references and rotation procedures.
- Runtime configuration view.

The inventory stores only references to secrets—never secret values or links exposing secrets. Secret access follows dedicated policies.

### Desired State vs. Actual State

Desired state is canonical configuration managed in source or control planes. Actual state is what runs in the environment. During incidents, the two can diverge due to drift, hotfixes, or rollout failures.

Provide links to both where needed:

- Desired state: repository, revision, change approval.
- Actual state: deployment view, cluster resource, config version, or provider console.
- Drift report: discrepancies and owning team.
- Reconcile status: whether the controller has applied desired state.

Never use an old config snapshot in place of the canonical source. If saving a snapshot for an incident, record timestamp and revision.

### Preventing Environment Confusion

File or dashboard names can look identical across dev, staging, and production. Links must clearly state environment and resource scope. Production configurations should have distinct paths or clearly filtered views. Before acting, responders must verify account, cluster, namespace, region, and resource ID.

## 7. Maintaining Links to Release and Change History

When an incident starts right after a deployment, responders must connect the alert to the latest change. Release history links must provide enough detail to identify version and actor.

### Release References

- Source revision or commit.
- Pull request/change review.
- CI build run.
- Artifact registry and immutable digest.
- SBOM/provenance/signature evidence if applicable.
- Promotion approval.
- Deployment events and rollout status.
- Feature flag changes.
- Configuration revisions.
- Rollback records.

### Change Timeline

Maintain a page or query correlating:

- Deployment start/completion.
- Config changes.
- IAM/network policy changes.
- Database migrations.
- Feature flag updates.
- Provider maintenance.
- Certificate rotations.
- Incident or alert start times.

Timestamps must use explicit timezones synchronized with telemetry. If change records show local time while logs use UTC, display or convert consistently.

### Point Evidence Links to Immutable Revisions

In postmortems or incident evidence, a link to "latest pipeline run" changes on the next build. Store specific build IDs, commit SHAs, artifact digests, or release IDs. Dynamic links work well for overview pages, whereas event evidence requires immutable references.

## 8. Maintaining Links to Runbooks and Operating Procedures

Runbooks guide on-call diagnostics and remediation. Runbook links must attach to specific alerts, failure modes, or services rather than pointing to a generic documentation homepage.

### What Should Runbooks Link To?

- Symptoms and blast radius.
- Dashboards and metrics to inspect.
- Relevant log/trace queries.
- Configurations or releases to compare.
- Diagnostic steps.
- Mitigation and stop conditions.
- Recovery and rollback.
- Post-action validation.
- Owners and escalations.
- Change record or incident templates.

### Linking to the Right Runbook Version

When procedures evolve, you must know which version on-call followed. Use a canonical page with version history or link to an approved revision. For a specific incident, record a snapshot or revision reference so decisions can be reconstructed later.

Runbooks should not embed credentials or commands containing secrets. Dangerous commands must state environment, preconditions, expected results, and rollback. Linking to a command console does not mean whoever opens it holds permission or authorization to execute commands.

### Runbooks Must Remain Accessible When Primary Systems Fail

If all operational docs reside on a system sharing an identity provider or network with production, an outage of that system can block access to runbooks. Define suitable fallback access—such as a controlled read-only mirror or protected offline copies. Backup copies need sync timestamps and stale-age alerts.

## 9. Maintaining Support Contacts and Escalation Paths

Support contacts must be managed as lifecycle operational data. Phone numbers or names written directly in docs easily go stale after team reorganizations.

### Contact Inventory

Each contact entry should record:

- Role: service owner, primary on-call, secondary on-call, platform owner, security, database/network team, or vendor.
- Team or rotation name.
- Primary contact channel.
- Backup channel if the primary fails.
- Support hours: 24/7, business hours, or contractual terms.
- Severity or escalation conditions.
- Response SLA, if defined.
- Accountable maintainer.
- Most recent verification date.

Prefer links to managed on-call schedules or directories over hardcoded individual names. If personal contacts must be listed, define backups and update processes when roles change.

### Escalation Path

An escalation chain may include:

1. Primary on-call for the service.
2. Secondary on-call or Service Owner.
3. Platform team managing dependencies.
4. Security/Incident Commander if security indicators or broad impact appear.
5. Vendor/provider support per severity and contract.
6. Business owner or communications lead when user-facing decisions are needed.

Not every incident requires paging every team. Runbooks must state triggers, wait thresholds, required handoff details, and who coordinates.

### Vendor Support References

For managed databases, cloud providers, or SaaS, support links should capture:

- Customer/tenant/account reference in a secure location.
- Support portal and severity definitions.
- Entitlement or support plan.
- Affected region/service.
- Details to prepare before opening a ticket.
- Who is authorized to file or update tickets.
- Escalation contact if no response arrives.

Never put account secrets, tokens, or sensitive details into URLs or broadly readable documents.

## 10. Controlling Access to Links

A working link does not mean everyone should view the target data. The inventory must document audience and access methods, and authorization must be enforced at the destination system.

### Role-Based Access

| Role | Typical Needed Access | Limits |
|---|---|---|
| Developer | Service dashboards and authorized logs | No default access to other tenants' data or secrets |
| On-call | Dashboards, logs, traces, runbooks, and config views within on-call scope | Restricted raw data may require JIT |
| Service owner | Evidence, release history, operational configs, and contacts | Production modifications still require change authorization |
| Platform operator | Platform dashboards/configurations within managed scope | No default reading of business payloads |
| Security responder | Security telemetry and evidence per incident | Case-scoped and audited access |
| Auditor | Read-only evidence | Cannot edit configs or logs |
| Vendor support | Minimum shareable dataset | No full-system access |

### Testing Actual Permissions

Verify:

- Intended audience members can open links via expected SSO/roles.
- Out-of-scope users are denied.
- JIT access can be requested and auto-expires.
- Links contain no credentials in query strings.
- Dashboard sharing does not leak cross-service/tenant data.
- Exports or downloads comply with access policies.
- Fallback links enforce identical or appropriate permission levels.
- Responders can reach runbooks under fallback procedures when the primary identity provider fails.

Hiding a link in a UI is not access control. Authorization must be enforced by the target system.

## 11. Designing Stable Links and Avoiding Personal Bookmarks

Links break when hostnames, projects, dashboard UIDs, repositories, or folders change. Prefer stable URLs and use redirects or managed updates.

### Stable Entry Points

Use:

- Stable service catalog URLs.
- Internal documentation landing pages.
- Dashboard UIDs rather than folder-dependent URLs where platforms support them.
- Repository permalinks to specific revisions.
- Official support portal URLs.
- Directory/rotation links instead of ad-hoc chat rooms or individual names.
- Organization-managed redirect aliases.

Do not use personal session URLs, temporary share links, or queries containing expiring tokens as canonical references.

### Canonical URLs and Aliases

If a dashboard moves, update the canonical link and maintain redirects during transition if supported. Mark old links `deprecated` with owner and retirement date. Avoid leaving multiple aliases without signaling which is canonical.

### Dynamic Links vs. Immutable Links

Both serve distinct purposes:

- **Dynamic link:** opens current state, such as service overview or on-call rotation.
- **Immutable link:** opens a specific revision, build, incident record, or snapshot.

The inventory must label link types so operators do not confuse "latest" with historical event evidence.

## 12. Validating Links and Detecting Broken References

Links must be checked periodically and upon change. Links break when resources are deleted, permissions shift, domains change, dashboard UIDs regenerate, or queries fall out of schema compatibility.

### Validation Levels

**Syntactic check**

- Well-formed URL or resource path.
- Secure scheme.
- No credentials or secrets in query strings.
- No truncated hostnames or paths.

**Availability check**

- Destination reachable from appropriate network and identity.
- Valid DNS/TLS.
- Redirects stay within policy-approved domains.
- Resource does not return 404/410 or unexpected permission errors.

**Semantic check**

- Destination matches target service and environment.
- Dashboard holds fresh data.
- Queries return expected results.
- Runbook describes current versions and operations.
- Contacts/rotations remain active.
- Config link points to the canonical source.
- Release link opens the exact digest/revision.

**Authorization check**

- Authorized audience holds access.
- Out-of-scope users are denied.
- JIT/break-glass paths work per procedure.
- Link does not grant broader access than intended.

### Link Checkers Should Not Hold Overly Broad Privileges

Automated checkers can use service identities restricted to reading metadata or health endpoints. Do not grant full admin rights just to crawl every link. For resources requiring personal SSO or JIT, schedule manual checks or test using a representative role in a suitable environment.

### Validation Output

Each check should record:

- Link ID.
- Target and resource identity.
- Timestamp.
- Checker identity or role.
- Availability result.
- Semantic result.
- Authorization result.
- Errors or redirect chains.
- Owner and remediation ticket on failure.

An HTTP 200 does not count as PASS if the dashboard is blank or points to the wrong environment.

## 13. Change Management and Link Lifecycle

Link inventories evolve alongside services, tooling, teams, and processes. Embed link updates into change management.

### Triggers Requiring Inventory Updates

- Changing dashboards, folders, metrics, or log backends.
- Moving repositories or changing branch conventions.
- Changing deployment configs or IaC locations.
- Changing service owners or on-call rotations.
- Changing support portals, vendors, or support plans.
- Changing identity providers or access groups.
- Changing clusters, accounts, projects, regions, or environments.
- Updating runbooks post-incident.
- Decommissioning services or dependencies.

### Update Process

1. Identify affected links.
2. Identify owners and consumers.
3. Create new links and verify permissions.
4. Verify destination content and context.
5. Update canonical inventory.
6. Update alerts, service catalog, and referencing docs.
7. Mark old links `deprecated` or add redirects.
8. Verify automation and system bookmarks.
9. Record revision, change reference, and timestamp.
10. Notify on-call teams if changes affect incident workflows.

### Do Not Delete Old Links Before Checking Dependencies

A single runbook may be referenced by multiple alerts or service profiles. Before deleting, search for dependent references within authorized scope and plan the transition. For operational links, ensure the new link is tested before retiring the old one.

## 14. Organizing Fallbacks When Link Platforms Fail

Observability, documentation, or identity systems can go down alongside the service. Provide safe fallback paths so responders retain minimum critical info.

### Minimum Information Needed

- Service name and criticality.
- Primary/secondary owners and escalations.
- Summary of critical dependencies.
- How to identify environments and resources.
- Runbooks for primary failure modes.
- How to reach fallback telemetry or archives.
- Active changes/releases.
- Incident coordination channel.
- Approved break-glass instructions.

### Offline or Read-Only Copies

Maintain read-only copies of essential documentation in an independent location with proper access control and encryption. Copies need:

- An owner and sync schedule.
- Update timestamps and revisions.
- Zero secrets or unnecessary data.
- Revocation procedures when no longer needed.
- Access testing during drills.
- Stale-age alerts.

Never turn an offline copy into an editable config source applied directly to production. It is a read-only fallback; operational changes still require established workflows and canonical sources.

### Fallback Contacts

If chat or ticketing goes down, responders must know backup communication channels per incident policy—such as a phone bridge or provider emergency line. Test these periodically and share only with authorized audiences.

## 15. Embedding Links into Alerts, Runbooks, and the Service Catalog

An inventory delivers maximum value when links appear exactly where operators need them.

### Alert Annotations

An alert can include:

- Service landing page.
- Relevant dashboard panel.
- Alert-rule-specific runbook.
- Owner/on-call route.
- Log query or trace search.
- Change/deployment view.

Build links from stable labels such as service, environment, region, and alert name. Avoid concatenating untrusted values into URLs where they could cause injection or broken queries.

### Runbook Navigation

Runbooks should link back to:

- Dashboards.
- Logs and traces.
- Config sources.
- Deployment history.
- Dependency health.
- Support contacts.
- Related procedures.

When a runbook step instructs inspecting configuration, the link must open the right source and revision. If commands make changes, the runbook must document preconditions and authorization.

### Service Catalog

The service catalog is the overall lookup hub. Every service entry should link to:

- Owners and on-call.
- Architecture/dependency map.
- SLIs/SLOs and dashboards.
- Alert inventory.
- Runbooks.
- Config/repositories.
- Release history.
- Support/escalation.
- ORR and risk records.

The catalog needs a consistent schema or template so entries do not depend on each team's ad-hoc naming.

## 16. Process for Building and Maintaining a Link Inventory

A practical workflow:

1. **Select service scope.** Identify service, environment, region, and owner.
2. **List operational questions.** What responders need to view, do, and whom to contact.
3. **Collect canonical references.** Gather dashboards, logs, configs, releases, runbooks, and contacts from owners.
4. **Record metadata.** Type, purpose, scope, audience, owner, source of truth, and review dates.
5. **Verify context.** Confirm service/environment/time range or revision.
6. **Verify permissions.** Test with representative roles and verify out-of-scope denials.
7. **Embed into entry points.** Service catalog, alert annotations, and runbooks.
8. **Test fallbacks.** Validate procedures for when primary links or platforms fail.
9. **Set review schedule.** Choose review cadence and change-based triggers.
10. **Monitor failures.** Run link checkers, assign owners, and enforce remediation SLAs.
11. **Preserve evidence.** Record semantic/access test outcomes, revisions, and approvals.
12. **Include in ORR.** Confirm on-call staff can locate and use the links.

~~~mermaid
flowchart TD
    A["Select service and owner"] --> B["Identify operational questions"]
    B --> C["Collect canonical links"]
    C --> D["Record scope, purpose, audience, and metadata"]
    D --> E["Verify content and context"]
    E --> F["Verify authorization"]
    F --> G["Attach to catalog, alerts, and runbooks"]
    G --> H["Test fallbacks"]
    H --> I["Monitor links, reviews, and changes"]
    I --> J["Save evidence for ORR"]
~~~

## 17. Link Inventory Template

The template below shows how to organize operational references. URLs and resource names are placeholders, not real platform addresses.

~~~yaml
operational_links:
  service: order-api
  environment: production
  owner_team: commerce-platform
  landing_page: "https://ops.example.invalid/services/order-api"

  links:
    - id: order-api-overview
      title: "Production overview dashboard"
      type: dashboard
      purpose: "Assess overall health and user impact"
      target: "https://observe.example.invalid/d/order-api-overview"
      environment: production
      owner: commerce-platform
      audience:
        - oncall
        - service-owner
      source_of_truth: true
      access_method: sso
      last_verified: "YYYY-MM-DD"
      review_due: "YYYY-MM-DD"
      fallback: "read-only-ops-index"

    - id: order-api-error-logs
      title: "Production error logs"
      type: logs
      purpose: "Investigate errors by service, version, and time range"
      target: "https://logs.example.invalid/search/order-api-errors"
      environment: production
      owner: commerce-platform
      audience:
        - oncall
        - security-responder
      access_method: sso-jit
      sensitivity: confidential
      last_verified: "YYYY-MM-DD"

    - id: order-api-runtime-config
      title: "Runtime configuration view"
      type: configuration
      purpose: "Compare desired state against actual state"
      target: "https://platform.example.invalid/apps/order-api/config"
      environment: production
      owner: platform-operations
      audience:
        - oncall
        - service-owner
      source_of_truth: false
      canonical_source: "https://scm.example.invalid/commerce/order-api-config"
      access_method: role-based
      last_verified: "YYYY-MM-DD"

    - id: order-api-runbook
      title: "Primary operations runbook"
      type: runbook
      purpose: "Diagnostics, mitigation, and recovery"
      target: "https://docs.example.invalid/runbooks/order-api"
      owner: commerce-platform
      audience:
        - oncall
        - service-owner
      revision: "approved-revision"
      last_verified: "YYYY-MM-DD"

    - id: order-api-oncall
      title: "Primary on-call rotation"
      type: contact
      purpose: "Contact on-call responder and escalation"
      target: "https://oncall.example.invalid/rotations/commerce-platform"
      owner: commerce-platform
      audience:
        - oncall
        - incident-commander
      last_verified: "YYYY-MM-DD"

  review:
    inventory_owner: commerce-platform
    review_interval_days: 90
    last_reviewed: "YYYY-MM-DD"
    next_review: "YYYY-MM-DD"
~~~

Fields in the template can be adapted to your service catalog or documentation tooling. Never enter secrets, tokens, private keys, or unnecessary personal info. `example.invalid` URLs are illustrative only; substitute verified canonical targets.

## 18. Example: On-Call Responder Handling an Order API Alert

An alert reports rising p99 latency on Order API. The on-call engineer opens the alert and finds the service landing page, dashboard, log query, runbook, and on-call owner.

### Investigation Steps

1. Open the production overview dashboard and confirm the affected region.
2. Open the SLI/SLO dashboard to inspect success rate, p95/p99, and error budget.
3. Open the trace query scoped by service and alert time range.
4. Use the log query over the matching time window to locate errors and correlation IDs.
5. Open deployment history to spot releases or config changes near onset.
6. Open configuration source to compare canonical revision against runtime state.
7. If the database dependency shows saturation, open the database dashboard and runbook.
8. Contact database on-call via the escalation path once conditions are met.
9. Record links and evidence in the incident record.

### What Happens When a Link Breaks?

Suppose the database dashboard moved to a new folder. The old link still opens an overview page, yet the connection-wait panel is missing. The responder might mistakenly assume the database has no issues.

A link inventory with owners and semantic validation catches that the panel or query no longer exists. The fallback points to the database service catalog and the new dashboard link. The owner updates the canonical link, tests with an on-call role, and updates related runbooks. Alert annotations sync so future incidents avoid the trap.

### What Happens When Permissions Are Missing?

The responder can open dashboards yet cannot view raw logs. The inventory specifies the log dataset carries `confidential` classification and requires JIT access. The runbook guides submitting a request with incident ID and approver. Once granted, queries are audited and permissions automatically expire per policy.

## 19. Measuring Quality and Operating the Link Inventory

The link inventory itself must be monitored as an operational asset. Without metrics, broken links linger silently until an incident hits.

### Metrics to Track

- Link availability rate.
- Semantic validation pass rate.
- Authorization test pass rate.
- Broken link count.
- Links overdue for review.
- Median age since last verification.
- Time to repair a broken critical link.
- Percentage of alerts carrying runbook and dashboard links.
- Percentage of services with primary and fallback contacts.
- Percentage of critical links accessible to on-call roles.

Do not optimize solely for HTTP 200 URLs. Semantic accuracy and authorization reveal whether links actually work.

### Criticality Classification

- **Critical:** service landing page, primary dashboard, incident runbooks, on-call contacts, and dependency dashboards for critical services.
- **Important:** release history, configuration sources, SLIs/SLOs, and support portals.
- **Reference:** background docs, historical reports, or rarely used links.

Critical links need more frequent checks and verified fallbacks. Exact cadences depend on service criticality, tooling churn, and release frequency.

### Ownership and Remediation

When a critical link fails:

1. File an issue or ticket to the owner.
2. Assess impact on incident response.
3. Provide a verified temporary fallback.
4. Fix the canonical link and related references.
5. Verify permissions and semantic context.
6. Close the issue after confirmation by a representative user.
7. Document root cause if caused by change-process gaps or missing ownership.

## 20. Integrating Results into Operational Readiness Review

ORR must confirm responders can find and use essential resources without relying on personal bookmarks or a single team member.

Questions to answer:

- Does the service have a canonical landing page or inventory?
- Do dashboards, logs, traces, configs, releases, and runbooks match the right service/environment?
- Does each link have purpose, owner, audience, and source-of-truth status?
- Do links point to immutable revisions or releases when used as evidence?
- Can on-call staff open them with their intended role?
- Are raw data, secrets, and restricted evidence protected?
- Do alerts link to matching dashboards and runbooks?
- Do runbooks link to configs, telemetry, and escalations?
- Have contacts and on-call rotations been verified recently?
- Are fallbacks tested if documentation, observability, or identity platforms fail?
- Do link checkers verify semantics and authorization?
- Do critical links have owners, review dates, and remediation paths?
- Do dashboard, repository, team, or vendor changes trigger inventory updates?
- Does evidence exist of link testing during drills or ORR?

Three readiness states may be used:

| Status | Criteria Related to Operational Links |
|---|---|
| **Ready** | Critical links accurate, owned, authorized, contextually correct, and fallbacks tested |
| **Ready with actions** | Minor links or incomplete fallbacks remain, with owners, deadlines, and compensating controls |
| **Not ready** | On-call cannot find essential dashboards/runbooks/owners, or links point to wrong environments, configs, or leak data |

A service does not need hundreds of links to be ready. It needs the right references enabling on-call staff to understand impact, investigate, act, and escalate safely.

## 21. Common Mistakes

**Storing URLs without owners.** Nobody takes responsibility when a link breaks. Require owners and review dates.

**Using personal bookmarks as canonical sources.** Bookmarks vanish when responders leave or switch machines. Use a shared service catalog or landing page.

**Omitting environment scope.** Links may open staging during a production incident. Require explicit scope and context checks.

**Checking only HTTP status.** Pages can load empty or show the wrong service. Run semantic validation.

**Using dynamic links as historical evidence.** "Latest" pages change after subsequent releases. Use immutable revisions, digests, or records.

**Embedding tokens in URLs.** URLs leak via browser history, referrers, or logs. Use SSO and proper access controls.

**Granting broad access so everyone can open links.** Exposes raw logs or configs. Enforce audience restrictions and JIT access.

**Hardcoding people's names instead of rotations.** Staff switch teams or leave. Use managed directories/on-call rotations and backup contacts.

**Failing to update links after changes.** Dashboards, repos, and runbooks move. Add triggers to the change process.

**Having no fallback when primary platforms fail.** Responders can lose both telemetry and runbooks at once. Maintain tested backup options.

**Never testing links with an on-call role.** Links may work for the author yet fail for on-call. Test with representative roles.

**Leaving deprecated links uncleaned.** Operators may open obsolete docs by mistake. Manage lifecycles, redirects, and retirement dates.

## Conclusion

Maintaining links to dashboards, logs, configurations, and support contacts is an operational capability, not merely documentation editing. Each link needs a purpose, service/environment scope, owner, audience, canonical indicator, revision or status, verification date, and appropriate fallback.

An inventory becomes valuable when on-call responders can move from alerts to dashboards, logs/traces, configs, releases, runbooks, and support contacts with valid permissions; destinations hold accurate, fresh content; and critical links undergo availability, semantic, and authorization checks. Integrating the inventory into the service catalog, alerts, runbooks, and change processes helps ORR verify that teams can locate the exact information and contacts needed to operate, investigate, and recover services safely.
