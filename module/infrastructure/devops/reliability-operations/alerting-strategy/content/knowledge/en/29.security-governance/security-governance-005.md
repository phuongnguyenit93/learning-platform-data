# Isolating Data, Access Permissions, and Channels Between Tenants

In a shared monitoring platform, multiple independent customers or business units may send metrics, logs, alerts, and notifications into the same system. If tenants are distinguished only by a label while query permissions, APIs, silences, rules, and receivers are not scoped accordingly, users from one tenant can view another tenant's data or receive another tenant's notifications. This is a security boundary failure, not just a dashboard misconfiguration.

In `DEVOPS_ALERTING_STRATEGY`, multi-tenant design must protect the entire alerting lifecycle: ingestion, storage, querying, rule evaluation, alert/silence management, routing, and notification delivery. This lesson covers how to establish a trustworthy tenant identity, choose an isolation model, enforce tenant and resource permissions, isolate channels, manage secrets, apply quotas, maintain an audit trail, and test cross-tenant access scenarios.

## 1. Defining Tenant Boundaries and Assets to Protect

A tenant is an independent administrative and data domain, such as a SaaS customer, a business unit, or an organization sharing the platform. A tenant does not necessarily match an operations team. One tenant may have multiple teams; a platform team may manage infrastructure for multiple tenants while only accessing data according to granted permissions.

Before designing, identify the assets belonging to each tenant:

- Source metrics, logs, traces, and events.
- Alert rules, recording rules, alert instances, and firing/resolved history.
- Silences, inhibition policies, and tenant-managed route configurations.
- Dashboards, query history, reports, and exports.
- Notification payloads, incidents/tickets, and acknowledgement history.
- Receiver endpoints, channel memberships, credentials, and secrets.
- Audit logs, retention policies, and billing/quota data.

A secure tenant boundary must answer: who may write data for which tenant, who may query which data, who may edit which rules/silences/routes, and which endpoints notifications may target. Simply adding `tenant_id` to metrics or JSON payloads without enforcing controls at these layers is insufficient.

## 2. Authenticating Tenant Identity from a Trusted Source

Tenant identity must be derived from an authenticated principal or a trusted gateway. Never trust a client-supplied tenant ID in query parameters, arbitrary headers, alert labels, or notification payloads.

A secure ingest flow can be:

1. The client authenticates with a credential/service identity issued for the tenant.
2. The API gateway verifies the credential and maps it to a tenant ID in a registry.
3. The gateway attaches the tenant context to internal metadata or a signed token.
4. The ingestion service verifies that context and binds the tenant identity to the data.
5. The storage layer persists data in the tenant's namespace/partition.
6. Query and notification services read tenant context from the authorization layer, never from user-chosen parameters.

Example internal metadata:

```json
{
  "tenant_id": "tenant-acme",
  "principal_id": "svc-monitoring-ingest",
  "environment": "production",
  "auth_context_version": 3
}
```

This is an example of post-authentication context, not a payload a client is allowed to set itself. If a tenant ID in a header mismatches the tenant bound to the credential, reject the request and log an audit event. Never silently write data to the tenant named in the payload.

## 3. Choosing the Right Isolation Model

Multiple isolation levels exist. Choose based on security requirements, scale, operational cost, and platform capabilities:

| Model | Organization | Pros | What needs control |
|---|---|---|---|
| Dedicated stack | Each tenant gets its own Prometheus/Alertmanager or stack | Clear operational boundary, lower cross-query risk | Cost, upgrades, capacity, and config management scale with tenants |
| Dedicated namespace/storage | Shared control plane with separate namespaces or buckets/databases | Stronger data isolation at moderate cost | Every API/query path must enforce namespace scope |
| Shared multi-tenant backend | Shared backend with tenant-aware auth, authorization, and query enforcement | Resource efficiency, easier management for large tenant counts | Gateway and storage enforcement become critical security boundaries |
| Hybrid | Large/sensitive tenants on dedicated stacks, others on shared backend | Balances isolation and cost | Must maintain consistent policies across models |

No single model fits every organization. If the platform lacks proven tenant-aware enforcement, dedicated stacks or separate namespaces reduce bug surface area. With a shared backend, tenant scoping must apply across ingest, query, rule evaluation, alert state, silence APIs, and notification dispatch.

## 4. Do Not Treat Labels or External Labels as Security Controls

Prometheus labels and external labels are useful for classification, federation, and routing. They do not create an access boundary by themselves.

Example:

```yaml
global:
  external_labels:
    tenant: tenant-acme
    environment: production
```

A `tenant` label helps identify data, yet if users can query the backend directly without authorization or write arbitrary labels, they can still view or spoof another tenant's data. External labels also do not replace authentication, authorization, or storage partitioning.

If a shared backend uses a tenant label:

- Tenant context must be attached by a trusted gateway.
- The backend must force tenant scope on every query.
- Clients must not be allowed to overwrite the authenticated tenant label.
- Query APIs must not allow stripping the tenant selector by removing matchers.
- Test instant queries, range queries, federation, remote read, and exports.

A label useful for routing is not synonymous with a security boundary.

## 5. Isolating Data at Storage and Query Layers

Every read path must restrict data to the authenticated tenant. Implementations may use separate databases/schemas, partitions/buckets, row-level security, or a tenant-aware query gateway.

Example table with a tenant key:

```sql
CREATE TABLE alert_events (
    tenant_id       VARCHAR(100) NOT NULL,
    event_id        VARCHAR(200) NOT NULL,
    alert_name      VARCHAR(200) NOT NULL,
    occurred_at     TIMESTAMP NOT NULL,
    payload         JSONB NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);
```

Every query must include tenant context from the authorization layer:

```sql
SELECT event_id, alert_name, occurred_at, payload
FROM alert_events
WHERE tenant_id = :authorized_tenant_id
  AND occurred_at >= :from_time
  AND occurred_at < :to_time;
```

Never take `authorized_tenant_id` from the request body. The value must come from the authenticated principal. For databases supporting row-level security, database policies can serve as a defense-in-depth layer; still verify connection pools do not leak context between two requests/transactions.

Query paths to review include dashboards, APIs, ad hoc queries, alert rule evaluation, report exports, search, backup restores, and support tooling. One overlooked export endpoint can break isolation even when dashboards filter properly.

## 6. Preventing Tenant Context Leakage Through Connection Pools and Caches

Connection pools and caches retain state across requests. If tenant context is stored in a session or transaction without being reset, tenant B's request may inherit tenant A's context.

Principles:

- Set tenant context inside a transaction before executing queries.
- Use transaction-local settings if the database supports them.
- Reset session state before returning connections to the pool.
- Never use global or thread-local variables without guaranteed cleanup.
- Include tenant scope in cache keys whenever data is not shared.
- Preserve tenant identity during cache invalidation and background refreshes.
- Never share objects containing tenant-specific data across requests for different tenants.

Safer cache key example:

```text
cache_key = tenant_id + ":" + resource_type + ":" + resource_id
```

If a resource is genuinely shared across tenants by product design, define an explicit sharing policy and permission check; never drop tenant from cache keys merely to boost hit rates.

## 7. Designing Tenant- and Resource-Scoped RBAC/ABAC

Roles must constrain both actions and data scope. Example:

| Role | Scope | Typical permissions |
|---|---|---|
| Tenant Viewer | One tenant | View tenant dashboards, alerts, and incidents |
| Tenant Responder | One tenant | Acknowledge/annotate incidents and view granted runbooks |
| Tenant Alert Admin | One tenant | Manage rules, silences, and receivers within allowed policies |
| Tenant Security Admin | One tenant | Manage members, credentials, and audit exports per permissions |
| Platform Operator | Assigned tenants | Operate platform; access tenant data per task and audit |
| Platform Security Admin | Platform-wide | Manage policies and investigate incidents with special controls |

RBAC can be augmented with ABAC using attributes such as `tenant_id`, `environment`, `service`, `region`, and sensitivity level. For instance, a responder may only acknowledge incidents for their own tenant and assigned production environment.

Apply least privilege:

- Viewers cannot create silences or change routes.
- Responders cannot modify receiver credentials.
- Tenant admins cannot view other tenants.
- Platform operators do not automatically read all sensitive payloads.
- Service accounts have only the permissions needed to ingest or send notifications.

Enforce permissions at the server/API, never relying on hiding UI buttons. Every endpoint must verify principal, tenant scope, resource ownership, and action.

## 8. Isolating Alert Rules and Configuration Change Permissions

Tenant rules must have a defined owner and namespace. With a shared rule engine, each rule group must carry a tenant scope that other tenants cannot edit or spoof.

Design questions:

- Who can create, edit, delete, and deploy rules?
- Can a rule query data outside the tenant?
- Do recording rules preserve tenant scope after aggregation?
- Under which service identity does rule evaluation run?
- Can a tenant set `team`, `receiver`, or `severity` labels to bypass policy?
- Does rule validation check selectors and resource limits?

If tenants can author arbitrary PromQL on a shared backend, queries must be restricted by tenant at the execution layer rather than relying on authors remembering to add a matcher. Enforce limits on query time, series count, range, and concurrency so one tenant cannot exhaust resources for others.

For platform-managed configurations, separate authoring rights from production deployment rights. Changes to routes, inhibitions, or receivers can affect multiple tenants and require review under platform-wide policy.

## 9. Isolating Alert State, Silences, and Inhibitions

Alert state and suppression policies are also tenant data. If Alertmanager or an admin API is shared, ensure one tenant cannot view, create, update, or expire another tenant's silences.

Options:

- Run a dedicated Alertmanager instance per tenant.
- Use a product/backend with explicitly supported multi-tenancy and authorization.
- Place a tenant-aware gateway in front of APIs and UIs, enforcing tenant scope on every request.
- Partition silence storage and policy namespaces by tenant if architecture permits.

Do not assume a `tenant` label in alerts automatically makes the Alertmanager API tenant-aware. Verify the actual capabilities of your deployed version or product. If authorization cannot be enforced at the Alertmanager layer, do not expose the API directly to tenants; provide a controlled API facade or separate instances.

Inhibition sources and targets must preserve tenant scope. An alert source from tenant A must never inhibit a target from tenant B simply because `cluster` or `service` names collide. Tenant identity can be included in matchers/equalities when architecture supports it, yet enforcement must remain at a trusted boundary.

## 10. Isolating Notification Channels and Receivers

A common flaw is isolating alert data while still routing notifications to a shared channel. Page contents can expose service names, tenants, regions, incident IDs, dashboard URLs, or sensitive operational details.

Each tenant should have an explicit receiver/channel scope:

- Receivers map to authenticated tenants and environments.
- Credentials/API tokens are dedicated per tenant or managed by a tenant-scoped integration service.
- Channel memberships include only users authorized by that tenant.
- Webhook endpoints are registered and ownership-verified.
- Notification templates expose only data the recipient group is allowed to view.
- Tickets/incidents are created in the matching tenant's workspace/project.

Illustrative receiver configuration:

```yaml
receivers:
  - name: tenant-acme-paging
    webhook_configs:
      - url: "https://notify.example.invalid/tenant-acme/paging"
        send_resolved: true

  - name: tenant-contoso-paging
    webhook_configs:
      - url: "https://notify.example.invalid/tenant-contoso/paging"
        send_resolved: true
```

These URLs are placeholders, not real endpoints. In production systems, credentials must live in a secret manager or secure secret store; never commit tokens into YAML. If using a shared receiver service, that service must verify tenant context and select credentials/channels from a trusted registry.

## 11. Preventing Tenants from Routing Notifications to Arbitrary Endpoints

If tenants can configure arbitrary webhook URLs, the system can become an SSRF vector or data-exfiltration channel. Endpoints could point to internal addresses, metadata services, or another tenant.

Before allowing a receiver to be registered:

- Verify endpoint ownership via challenge or admin approval workflow.
- Block loopback, link-local, private network, and metadata addresses per policy.
- Resolve DNS and re-verify target addresses at connection time to mitigate DNS rebinding.
- Allow only approved schemes/ports.
- Enforce TLS and verify certificates.
- Restrict or disallow redirects depending on the integration.
- Limit payload size, timeouts, concurrency, and retries.
- Never send secrets or another tenant's data in test notifications.
- Audit creation, modification, and deletion of receivers.

If the platform supports only centrally managed channels, keep that allowlist and provide a change-request workflow. Never skip endpoint checks merely because the user is logged in.

## 12. Managing Per-Tenant Secrets and Credentials

Tenant A's credentials must never be used to send notifications or query data for tenant B. Secrets need owners, scopes, expiration, and rotation procedures.

Core rules:

- Each tenant/integration has its own secret or explicitly scoped token.
- Store secrets in a secret manager, never plaintext in Git, alert labels, or annotations.
- Only the notification worker delivering to a receiver may read its corresponding secret.
- Logs must not record tokens, authorization headers, or URLs with embedded credentials.
- Rotation can proceed without dropping pages during cutover.
- Secret revocation must disable the integration and emit an audit event.
- Test credentials must never be shared with production.

If a shared credential is used at an intermediary gateway, the gateway must enforce tenant-to-destination mapping and forbid callers from choosing arbitrary credentials. This is a concentrated risk point requiring strict monitoring and access review.

## 13. Protecting Notification Content and Sensitive Data

Alert notifications typically traverse external systems such as chat, email, SMS, or paging providers. Include only the minimum data needed for recipients to recognize and act.

Avoid sending:

- Access tokens, passwords, connection strings, or secrets.
- Request/response payloads with personal or financial data.
- SQL text or stack traces containing sensitive data.
- Dashboard URLs with embedded tokens or access grants.
- Incident IDs or tenant metadata from another organization.

Send normalized summaries, tenant-scoped service/region, severity, timestamp, protected runbook links, and a reference to open the incident through an authenticated system. Links must enforce authorization on access; never treat an obscure URL as security.

Templates must handle untrusted data safely to avoid Markdown/HTML injection, spoofed links, or misleading text. Escaping must match the target channel format.

## 14. Separating Routing Policies by Tenant

The route tree must determine the tenant before selecting a receiver. With a shared Alertmanager, a tenant label can assist routing without replacing authorization.

Illustrative route example:

```yaml
route:
  receiver: platform-unrouted-alerts
  routes:
    - matchers:
        - tenant="tenant-acme"
      receiver: tenant-acme-paging
      routes:
        - matchers:
            - severity="critical"
          receiver: tenant-acme-paging

    - matchers:
        - tenant="tenant-contoso"
      receiver: tenant-contoso-paging
```

This illustrates routing structure only, not a complete security boundary. Confirm that the tenant label is stamped by a trusted gateway and cannot be spoofed by tenants. The default route must send alerts missing a tenant or carrying an invalid tenant into a safe triage queue, never into a random tenant's receiver.

Do not let `continue: true` or sibling routes copy one tenant's notifications to another tenant's receiver. Test route matching with valid tenants, non-existent tenants, missing labels, and spoofed labels.

## 15. Managing Tenant-Scoped Silences and Maintenance

Tenant responders should create silences only within their granted tenant scope. Silences must record tenant identity, principal, reason, matchers, start/end times, and change/incident reference.

A silence for tenant A must never match alerts for tenant B even if `service`, `cluster`, or `alertname` collide. In a shared namespace, matchers must carry trusted system-stamped tenant scope; the authorization layer must also prevent tenant A from querying or modifying tenant B's Silence IDs.

Do not let tenants create indefinite silences or platform-wide silences. Broad maintenance requires platform approval, explicit scope, an accountable owner, and an audit trail. When a tenant is suspended or deleted, clean up or expire silences and alert state per lifecycle policy so stale configs do not keep suppressing alerts.

## 16. Quotas and Noisy-Neighbor Prevention

A tenant may accidentally or deliberately generate excessive series, alerts, silences, queries, or notifications. If all tenants share resources without quotas, one noisy tenant can degrade alerting reliability for everyone else.

Set per-tenant quotas/limits on:

- Active time series and ingestion rate.
- Alert rule count, rule evaluation cost, and query concurrency.
- Alert instances and notification groups.
- Active silences and maximum duration.
- Webhooks/receivers and delivery attempts.
- Queue depth, retry budget, and API rate.
- Storage retention and export volume.

Quotas should include warning alerts before thresholds, clear feedback when exceeded, and protections for platform capacity. Never apply a global shared limiter that lets one tenant starve another tenant's critical alerts. Reserve system capacity for platform meta-alerts and urgent pages.

Rate limiting must not silently drop critical notifications. When a tenant hits a quota, record the event, notify that tenant's admins, and provide a path to raise quotas or fix the root cause. Monitor quotas to stop a single tenant from degrading the entire service.

## 17. Audit Logs for Security and Operational Actions

Audit the following actions:

- Creation/modification/deletion of API keys, service accounts, and role assignments.
- Changes to tenant membership or platform operator permissions.
- Creation/modification/deletion of alert rules, routes, inhibitions, and silences.
- Registration or edits to receivers, webhook URLs, channel memberships, and secrets.
- Queries/exports of sensitive data or cross-tenant support actions.
- Changes to retention, quotas, or tenant lifecycle state.
- Access denials caused by tenant mismatches or authorization failures.

Audit events should record actor, tenant scope, action, resource ID, timestamp, outcome, correlation ID, and reason. Never write secrets or sensitive payloads into audit logs. Logs must be tamper-resistant to the required degree, have explicit retention, and be readable only by authorized groups.

Cross-tenant support access requires a ticket/incident reference, reason, time bound, and auditing. Break-glass access must be approved per policy, time-limited, and reviewed afterward.

## 18. Tenant Lifecycle: Provisioning, Changes, Suspension, and Deletion

Tenant boundaries must hold throughout the entire lifecycle:

**Provisioning:** create an immutable tenant ID, namespace/storage, default roles, quotas, receiver registry, and audit scope before ingesting data.

**Configuration change:** changes to routes, receivers, or permissions require an owner, review, and audit. Avoid reusing deleted tenant IDs.

**Suspension:** block new credentials, decide which alerts still need delivery for security/billing, drain or handle backlogged queues, and notify tenant admins per policy.

**Offboarding/deletion:** define retention, export, data deletion, secret revocation, webhook de-registration, silence cleanup, and completion evidence. Never purge mandatory audit records.

**Restore:** when restoring backups, preserve tenant ownership and verify namespaces or credentials are never mixed across tenants.

Tenant IDs should be immutable and never reassigned to another organization. If a tenant's name changes, keep the internal ID and update the display name in the registry.

## 19. Testing Cross-Tenant Access

Isolation testing must verify both allowed access and denied access. Include at least these cases:

1. Tenant A principal queries A's metrics/alerts: allowed.
2. Tenant A principal queries B via query parameters or matchers: denied or returns only A's data per policy.
3. Tenant A submits payload claiming `tenant_id=B`: ingest rejects or writes to A per authenticated context, never to B.
4. Tenant A accesses B's dashboards/exports/reports: denied.
5. Tenant A reads, edits, or expires a Silence ID belonging to B: denied.
6. Tenant A modifies B's routes/receivers: denied.
7. Tenant A alert fires: notification delivers only to A's channel/receiver.
8. Tenant A spoofs labels or route fields to target B's receiver: blocked.
9. Tenant A uses a cache key colliding with B's resource ID: cannot read B's cached data.
10. Requests for A and B share a connection pool: transaction context does not leak.
11. Tenant A exceeds quota: does not exhaust B's critical queues or query capacity per policy.
12. Platform support uses break-glass: scoped permissions, full audit, and timely expiration.
13. Tenant is suspended: credentials, receivers, and silences follow lifecycle policy.
14. Backup restore: data remains owned by the original tenant and does not appear in another tenant.

Tests should use two fixture tenants with easily distinguishable synthetic data containing no real info. Check API responses, database queries, notification receivers, and audit logs; UI testing alone is insufficient.

## 20. Testing Notification Channel Isolation

To verify channels do not mix:

- Create separate test alerts per tenant with distinct marker text.
- Route firing and resolved events through a real staging pipeline.
- Verify receiver A receives only marker A, and receiver B receives only marker B.
- Attempt altering tenant labels, route matchers, receiver names, and webhook destinations.
- Confirm notification templates do not expose other tenants' metadata.
- Test non-allowlisted webhook endpoints and private/internal addresses.
- Verify credential rotation does not divert tenant A's events to channel B.
- Confirm tickets/incidents are created in the right tenant's workspace.
- Verify retries/duplicates preserve original tenant identity.

Save correlation IDs and test outcomes for auditing. Never send test notifications containing real tenant data to production channels.

## 21. Common Mistakes

- **Trusting client-sent `tenant_id`:** callers can impersonate another tenant.
- **Using external labels for authorization:** metadata alone does not prevent cross-tenant access.
- **Filtering only in dashboards:** APIs, exports, queries, or Alertmanager silence endpoints may still leak data.
- **Sharing receiver credentials:** mapping bugs can send pages or payloads to the wrong tenant.
- **Letting tenants set arbitrary webhooks:** creates SSRF and exfiltration risks.
- **Omitting tenant from cache keys:** previous request's data can be returned to another tenant.
- **Not resetting connection pool context:** session state leaks across requests.
- **Inhibitions lacking tenant scope:** A's source alert can suppress B's target alert.
- **Unauthenticated/unauthorized Silence IDs:** a tenant can alter another tenant's silences.
- **Unsafe default routes:** alerts missing a tenant can land in one tenant's channel.
- **Missing quotas:** noisy neighbors degrade shared platform reliability.
- **Over-privileged platform operators:** support access without justification or auditing.
- **Overloaded notification contents:** external channels expose sensitive details.

## 22. Pre-Production Tenant Readiness Checklist

For each tenant, verify:

- Is tenant identity derived from trusted credentials/principals and immutable?
- Does ingest prevent clients from overriding tenant scope?
- Do storage, queries, dashboards, exports, and rule evaluation all enforce tenant boundaries?
- Do RBAC/ABAC restrict actions and resources by tenant?
- Are alert state, silences, inhibitions, and routes isolated or behind a proven authorization facade?
- Are receivers, channel memberships, webhook URLs, and credentials separately scoped?
- Do notification templates contain minimal data and authenticated links?
- Are webhook destinations verified, allowlisted, and SSRF-protected?
- Do caches, connection pools, and background workers preserve tenant context safely?
- Are quotas and noisy-neighbor protections active?
- Do audit logs record sensitive actions without leaking secrets?
- Does the tenant lifecycle cover provisioning, suspension, deletion, and restore policies?
- Have cross-tenant query, silence, routing, cache, connection pool, and notification tests passed?
- Does break-glass access require approval, expiry, and post-review?

Isolating data, access permissions, and channels between tenants requires authenticated tenant identities enforced at every boundary. When storage/queries, alert state, silences, routes, receivers, secrets, and notifications are each scoped; quotas and audits operate continuously; and active testing checks cross-tenant paths, a platform can share infrastructure while preserving privacy and reliability for every tenant.
