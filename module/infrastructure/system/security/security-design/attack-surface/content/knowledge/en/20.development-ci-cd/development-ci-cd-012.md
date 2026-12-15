# Preview environments: designing and securing preview deployments

## 1. Learning objectives

After this lesson, you can:

- Explain preview environments and distinguish them from development, test, staging, and production.
- Define the purpose, scope, and lifecycle of each preview environment.
- Identify the attack surface formed by public URLs, data, identities, secrets, network paths, and external integrations.
- Design preview isolation by pull request, branch, tenant, or user group.
- Apply controls for authentication, authorization, test data, and access permissions.
- Restrict network ingress, egress, DNS, storage, and connections to shared services.
- Integrate preview creation, updates, expiration, and teardown into CI/CD.
- Test configurations, monitor drift, and verify teardown completion.
- Handle risks when previews are exposed, compromised, or hold inappropriate data.

## 2. What is a preview environment?

### 2.1. Concept

A preview environment is an environment created to view and validate a software change before it is merged or broadly released. It is typically provisioned automatically from a pull request, merge request, branch, or specific build.

For example, when a developer opens a pull request modifying a checkout page, CI/CD spins up a dedicated URL for reviewers to inspect the UI, business flows, and integrations within an authorized scope. When the pull request closes or expires, the environment must be destroyed and associated resources revoked.

Previews may include:

- A temporary frontend application.
- APIs or services deployed from the branch.
- Dedicated databases or schemas.
- Object storage and queues for testing.
- Public or private URLs.
- Identities and access permissions for reviewers.
- Connections to shared services or vendor sandboxes.
- Logs, traces, and metrics for inspection.

### 2.2. Distinguishing environments

| Environment | Purpose | Lifecycle | Data and permissions |
|---|---|---|---|
| Development | Routine development | Relatively long-lived | Mock data; developer privileges |
| Test / QA | Functional and quality verification | Per test cycle | Controlled test datasets |
| Preview | Inspect a specific change | Ephemeral, typically per PR | Synthetic data; restricted access |
| Staging | Pre-production release validation | Per release or deployment wave | Controlled data; near-production config |
| Production | Serve real users | Continuous | Real data; strict controls |

Previews are not automatically safe merely because they are short-lived. Public URLs can be discovered, tokens can outlive the environment, or data can be copied into logging systems. Security must be designed in from environment creation.

### 2.3. Common preview models

- **Per pull request:** each PR gets an independent environment.
- **Per branch:** environments live for the branch's lifetime.
- **Per commit:** each commit creates a deployment potentially replacing the prior one.
- **Shared preview:** multiple teams share a single environment and namespace.
- **Tenant preview:** a shared deployment with data and permissions partitioned by tenant.
- **Local preview:** running on developer machines or internal environments.
- **External review preview:** reviewers outside the organization receive time-bound access.

The more resources a model shares, the stronger the controls required for tenant boundaries, namespaces, identities, and data.

## 3. Example context

### 3.1. Hypothetical system

BlueCart operates an e-commerce platform. Engineering automatically provisions previews for every pull request. Architecture includes:

- Git repositories and CI/CD pipelines.
- A preview controller receiving PR events.
- A Kubernetes cluster hosting preview namespaces.
- An ingress controller and wildcard DNS for preview URLs.
- API gateways and application services.
- Databases and object storage.
- An identity provider.
- Payment sandboxes and email sandboxes.
- A secret manager.
- Monitoring and logging platforms.

The team uncovered several issues:

1. Preview URLs were accessible from the Internet without requiring login.
2. Multiple previews shared one database schema.
3. A CI job could read production secrets.
4. Previews failed to self-destruct when PRs closed.
5. Some preview endpoints called external services using real credentials.

### 3.2. High-level flow diagram

~~~mermaid
flowchart TD
    DEV[Developer opens PR] --> GIT[Git repository]
    GIT --> CI[CI/CD pipeline]
    CI --> PC[Preview controller]
    PC --> NS[Isolated preview namespace]
    NS --> APP[Preview application]
    APP --> DB[(Preview database)]
    APP --> OBJ[Preview object storage]
    APP --> IDP[Identity provider]
    APP --> PAY[Payment sandbox]
    APP --> MAIL[Email sandbox]
    NS --> LOG[Monitoring and logs]
    REVIEWER[Authorized reviewer] --> EDGE[Preview access gateway]
    EDGE --> APP
    PRC[PR closed or TTL reached] --> CLEAN[Teardown controller]
    CLEAN --> NS
    CLEAN --> DB
    CLEAN --> OBJ
~~~

Diagrams must be supplemented with network boundaries, service account permissions, secret sources, DNS, certificates, and shared connections.

### 3.3. Security objectives

Previews must let reviewers inspect changes while ensuring:

- Unauthorized users cannot access the application.
- One preview cannot read or modify another preview's data.
- Previews have no unnecessary access to production.
- Secrets are provisioned only to required workloads and durations.
- Test data never discloses personal information or trade secrets.
- URLs, certificates, databases, volumes, and credentials are revoked at end-of-life.
- Logs suffice for investigation without recording secrets or sensitive data.

## 4. Step 1 — Inventory the preview attack surface

### 4.1. Assets and entry points

Inventory these components:

| Group | Examples | Security questions |
|---|---|---|
| URLs and DNS | `pr-184.preview.example.test` | Who can resolve and reach it? |
| Ingress | Host rules, load balancers | Are any routes exposed unintentionally? |
| Applications | Frontends, APIs, workers | Are debug routes or test endpoints present? |
| Identities | Reviewers, bots, service accounts | Who can deploy, view, and administer? |
| Data | Databases, buckets, queues | Do previews isolate data? |
| Secrets | API tokens, signing keys | Which secrets are issued and with what lifetimes? |
| Networking | Ingress, egress, service mesh | Where can workloads connect? |
| CI/CD | Workflows, runners, deploy jobs | What privileges do untrusted PRs hold? |
| Vendors | Payment, email, analytics | Are sandboxes or real credentials used? |
| Lifecycle | TTLs, cleanup jobs | Are resources and DNS revoked? |

### 4.2. Recording per-preview inventory

Each preview should maintain minimum metadata:

- Unique preview ID.
- Repository and source PR or branch.
- Deployed commit SHA.
- Owner and accountable team.
- Environment and namespace.
- URL and DNS records.
- Created resources.
- Identity and secret references.
- Data classification.
- Access policy.
- Creation timestamp, expiration timestamp, and status.
- Teardown status and completion evidence.

Never record secret values in inventories. Store only reference identifiers or secret names, access permissions, and expiries.

### 4.3. Identifying public and private entry points

Entry points can include:

- Preview URLs.
- API endpoints and GraphQL playgrounds.
- Swagger or OpenAPI documentation.
- Debug consoles and health endpoints.
- Object storage URLs.
- Database proxies or admin consoles.
- Webhook callbacks.
- CI preview dashboards.
- Log viewers and monitoring dashboards.

Reconcile DNS, ingress, load balancers, gateway routes, and cloud resources. Checking hostnames alone is insufficient because endpoints may be reachable directly via IP or alternate hostnames.

## 5. Step 2 — Risk analysis and attack paths

### 5.1. Unauthorized access to preview URLs

Hypothetical attack path:

1. Preview is created with a guessable URL or discoverable via DNS.
2. Public ingress does not require authentication.
3. Reviewers forward links or URLs get logged in public tickets.
4. Outsiders access incomplete functionality.
5. Test endpoints return data or permit unintended operations.

Risks include data leakage, exploiting incomplete features, and using previews as stepping stones to shared services.

Appropriate controls include access gateways, authentication, authorization, URL expiry, and exposure restrictions. Unguessable URLs only reduce discoverability; they do not replace authentication.

### 5.2. Previews sharing a database

Hypothetical attack path:

1. One preview has an authorization or configuration flaw.
2. Requests from Preview A access records belonging to Preview B.
3. Database relies solely on table names or IDs without tenant checks.
4. Data or state of another preview is read or altered.

Controls require dedicated databases/schemas or database-layer tenant isolation, separate identities, and cross-preview access testing.

### 5.3. Untrusted CI jobs accessing secrets

Hypothetical attack path:

1. Pull requests from forks or external contributors trigger workflows.
2. Jobs run on runners authorized to read secrets.
3. PR code executes during build steps.
4. Secrets leak through outputs, networks, or artifacts.
5. Credentials are used to access registries or other environments.

Separate workflows for untrusted PRs, withhold sensitive secrets, restrict token permissions, and isolate runners.

### 5.4. Previews calling production services

Hypothetical attack path:

1. Previews use environment variables or secrets copied from production.
2. Services call production payment, email, or APIs.
3. Tests generate real transactions, send real emails, or access real data.
4. Real accounts or data are impacted.
5. Logs and audits may fail to distinguish previews from production.

Use sandboxes, endpoint allowlists, dedicated credentials, and block network paths to production by default.

### 5.5. Previews surviving after PR closure

Hypothetical attack path:

1. PR closes, yet the cleanup event fails to fire.
2. Namespaces, ingress, and databases persist.
3. Old URLs remain accessible.
4. Dependencies are no longer updated or monitored.
5. Attackers exploit stale components or unrevoked secrets.

Implement TTLs independent of PR events, periodic reconciliation, and post-teardown resource verification.

## 6. Step 3 — Designing isolation boundaries

### 6.1. Isolation by risk level

Choose among these levels:

| Level | Design | Suitable scenarios |
|---|---|---|
| 1 | Dedicated namespace, dedicated policies | Previews sharing identical trust levels on a shared cluster |
| 2 | Dedicated namespace and identity, dedicated data store | Previews handling more sensitive data or functionality |
| 3 | Dedicated cluster or account | Untrusted code, high-privilege workloads, or strong isolation requirements |
| 4 | Private preview or local-only | Changes needing no Internet reviewers or external integrations |

Not every PR needs a dedicated cluster. Isolation strength must reflect code origin, data, privileges, and impact if compromised.

### 6.2. Namespaces alone do not create complete boundaries

When sharing clusters, inspect:

- RBAC and service accounts.
- NetworkPolicy ingress and egress.
- Pod security and runtime restrictions.
- Secret scopes and volume mounts.
- Resource quotas and limits.
- Admission policies.
- Ingress host routing.
- Node sharing and workload isolation.
- Cluster-level controllers and administrative permissions.

A dedicated namespace whose service account holds `cluster-admin` still carries a massive blast radius.

### 6.3. Naming and labeling conventions

Attach labels so policies can identify previews:

~~~yaml
metadata:
  labels:
    environment: preview
    repository: bluecart-web
    preview-id: pr-184
    owner-team: storefront
    source-commit: 7c91a2f
  annotations:
    expires-at: "2026-11-29T00:00:00Z"
    created-by: preview-controller
~~~

The example illustrates metadata, not a mandatory Kubernetes schema. Expiry and source commit values must be populated from real management systems.

### 6.4. Ingress and egress controls

Ingress:

- Publish only required hosts.
- Use TLS and managed certificates.
- Place an access gateway or identity-aware proxy in front of previews.
- Never publish databases, admin consoles, or debug endpoints.
- Set appropriate request size, rate, and timeout limits.
- Separate preview hosts from production domains where needed.

Egress:

- Default deny for unnecessary connections.
- Allow only internal services and approved vendor sandboxes.
- Block cloud metadata endpoints if workloads do not need them.
- Prohibit previews from connecting to production databases or control planes.
- Record flow logs and alert on policy modifications.
- Test DNS, proxies, and endpoint failovers.

## 7. Step 4 — Identity and access control

### 7.1. Reviewer authentication

Options:

- SSO via the organization's identity provider.
- MFA for reviewers holding sensitive permissions.
- Access gateways verifying identity before proxying requests.
- Allowlists of approved reviewer groups.
- Time-limited links solely for convenience sharing post-authentication.
- Provisioning workflows for external reviewers with owners and expiries.

Never rely solely on secret URLs or shared basic passwords.

### 7.2. Role-based authorization

| Role | Typical permissions |
|---|---|
| PR author | View preview status and permitted logs |
| Reviewer | Access application and test functionality |
| Maintainer | Manage preview lifecycle and policies |
| CI bot | Create, update, and tear down previews per workflow |
| Platform operator | Operate infrastructure per admin permissions |
| External reviewer | View only designated previews within time limits |

Separate viewing the application from viewing logs, secrets, databases, and administering clusters. Reviewers do not need infrastructure access merely to inspect UI changes.

### 7.3. Workload identities

Each preview or preview group requires its own identity per platform capabilities:

- Never use production service accounts.
- Never share credentials across previews of different trust levels.
- Scope strictly to needed resources.
- Use short-lived tokens or workload identities.
- Revoke identities when previews are destroyed.
- Audit creation and privilege assignment operations.

## 8. Step 5 — Protecting data and secrets

### 8.1. Preview data

Preferences:

1. Synthetic or generated data.
2. Approved de-identified datasets.
3. Policy-transformed data copies.
4. Real data only under exceptional circumstances with approvals and added controls.

Never copy whole production databases into previews merely for realism. Masking must cover copies, logs, exports, caches, backups, and object storage.

### 8.2. Data partitioning

- Dedicated database or schema per preview.
- Dedicated database role with least privilege.
- Dedicated prefix or bucket in object storage.
- Dedicated namespaces for queues and topics.
- Prevent previews from reading production snapshots or backups.
- Delete data at TTL and verify spawned copies.
- Use synthetic accounts, emails, and payment methods.

If sharing a database cluster, verify isolation via database-layer policies. Naming tables after the PR alone is insufficient.

### 8.3. Secret management

- Keep secrets out of source code and PR artifacts.
- Never expose secrets in build logs, debug outputs, or frontend bundles.
- Never grant production secrets to previews.
- Use dedicated secrets per environment and per preview when needed.
- Restrict credential scopes and lifetimes.
- Mask secrets in CI outputs.
- Revoke secrets and tokens during teardown.
- Monitor secret accesses and alert on anomalies.

Browser-executed frontends must never receive server secrets. Public configuration variables must be classified separately and contain no credentials.

### 8.4. External integrations

Use sandboxes for:

- Payment processors.
- Email and SMS.
- Shipping providers.
- Analytics and telemetry.
- Webhook receivers.
- OAuth clients and identity federation.

If sandboxes are unavailable, create controlled mocks or stubs. Never pass real credentials into previews merely to simulate vendor behavior.

## 9. Step 6 — Integrating previews into CI/CD

### 9.1. Preview creation flow

~~~mermaid
flowchart TD
    A[Pull request opened] --> B[Validate source and trust level]
    B --> C{Eligible for preview?}
    C -->|No| D[Build without external preview]
    C -->|Yes| E[Create isolated namespace and identity]
    E --> F[Provision data and sandbox integrations]
    F --> G[Build and deploy immutable artifact]
    G --> H[Apply access and network policy]
    H --> I[Run security and health checks]
    I --> J[Publish authenticated preview URL]
    J --> K[Monitor until expiry or PR close]
    K --> L[Revoke access and teardown]
~~~

### 9.2. Classifying PR sources

Not all PRs share identical trust levels:

- PRs from authenticated internal branches.
- PRs from external contributor forks.
- Bot-generated PRs.
- PRs editing workflows, build scripts, or dependencies.
- PRs editing infrastructure or policies.

Workflows must inspect PR origin and change types before granting privileges. Fork PRs must not automatically receive secrets capable of reaching registries or production clouds.

### 9.3. Per-job permissions

Separate jobs:

- Validate source: requires no secrets.
- Unit tests: mock data and least privilege.
- Build: read access only for required dependencies.
- Publish preview artifact: restricted registry write permission.
- Deploy preview: identity authorized only inside the preview namespace.
- Teardown: scoped, audited permission to delete preview resources.

Never use a single system-wide privileged token across the entire pipeline.

### 9.4. Example preview policy configuration

~~~yaml
preview_policy:
  enabled: true
  source:
    allowed_events:
      - pull_request
    require_trusted_workflow: true
    deny_secrets_for_forks: true
  lifecycle:
    ttl_hours: 48
    cleanup_on_pull_request_close: true
    periodic_reconciliation: true
  access:
    authentication_required: true
    allowed_groups:
      - engineering-reviewers
    external_reviewer_expiry_hours: 8
  isolation:
    namespace_per_preview: true
    dedicated_service_identity: true
    deny_production_network_paths: true
  data:
    use_synthetic_data: true
    production_data_copy: false
  integrations:
    payment: sandbox
    email: sandbox
  artifact:
    deploy_by_digest: true
    verify_provenance: true
~~~

This is a conceptual policy example. Live systems must map every attribute to the specific CI/CD, cloud, gateway, and cluster mechanisms in use.

### 9.5. Never trust PR data for privilege decisions

Branch names, PR bodies, contributor-applied labels, or unverified environment variables cannot serve as sole grounds to issue secrets or permissions. Privilege decisions must rely on CI/CD-verified metadata and maintainer-controlled policies.

## 10. Step 7 — Managing URLs, DNS, and certificates

### 10.1. Preview hostnames

Common patterns:

- **Per-PR subdomains:** `pr-184.preview.example.test`.
- **Randomized subdomains:** reduces guessability while still requiring authentication.
- **Private hostnames:** resolve only on internal networks or via access gateways.
- **Shared hostnames with path routing:** requires verifying path normalization and tenant boundaries.

Hostnames must never contain sensitive data such as customer names, private tickets, or personal data.

### 10.2. DNS lifecycle

When creating a preview:

- Record DNS entries and owners.
- Set TTLs suited to churn rates.
- Verify no record overwrites other environments.
- Confirm records point to the exact right ingress.

When destroying a preview:

- Delete corresponding records or routes.
- Check wildcards and caches.
- Verify no dangling DNS remains pointing to claimable resources.
- Monitor traffic to retired hostnames during transition windows.

### 10.3. Certificates

- Automatically provision and renew certificates per policy.
- Never share private keys across previews of differing trust levels.
- Revoke or expire certificates along appropriate lifecycles.
- Verify issued SANs and hostnames.
- Never bypass TLS verification merely because environments are ephemeral.

## 11. Step 8 — Preview security testing

### 11.1. Authentication and authorization

- Unauthenticated users cannot access previews.
- Undesignated reviewers cannot access private previews.
- Reviewers cannot view other PRs' previews if policy requires separation.
- PR authors cannot escalate privileges via untrusted metadata.
- Admin endpoints require dedicated roles.
- Sessions and access links expire per policy.

### 11.2. Data isolation

- Preview A cannot read or modify Preview B's data.
- Previews cannot access production databases.
- Object storage and queues are not shared outside design.
- Synthetic data contains no real information.
- Logs store no tokens, passwords, or sensitive payloads.
- Teardown deletes data and copies per policy.

### 11.3. Networking and cloud

- Disallowed egress is blocked.
- Metadata endpoints and control planes are protected.
- Previews cannot reach production admin services.
- Ingress opens only required hosts and ports.
- Network policies apply to the right namespaces.
- Resource quotas prevent previews from exhausting capacity.

### 11.4. CI/CD and artifacts

- Untrusted PRs receive no sensitive secrets.
- Build jobs lack production deploy permissions.
- Artifacts deploy by digest.
- Workflows and actions are pinned per policy.
- Previews cannot overwrite release artifacts.
- Logs and provenance trace back to commits and builders.

### 11.5. Abuse and availability checks

- Rate limiting protects public URLs.
- Limits cap concurrent previews per repository or team.
- Quotas cap CPU, memory, storage, and load balancers.
- Build and deployment timeouts exist.
- Mechanisms exist to terminate hung or resource-abusing previews.
- Costs are tracked by owner and PR.

## 12. Step 9 — Lifecycle, TTL, and teardown

### 12.1. Lifecycle events

A preview may be:

- Created when a PR qualifies.
- Updated on new commits.
- Paused on pipeline failures.
- Expired upon TTL.
- Destroyed when PR closes or merges.
- Emergency-revoked during incidents.
- Recreated from verified commits and artifacts.

Every event must be idempotent so retries neither create duplicate resources nor skip cleanup.

### 12.2. Teardown sequence

A teardown workflow may consist of:

1. Marking the preview as terminating.
2. Blocking new access at gateways and ingress.
3. Revoking sessions, tokens, and workload identities.
4. Stopping workloads and workers.
5. Deleting namespaces, databases/schemas, volumes, buckets, and queues.
6. Deleting DNS records and routes.
7. Revoking dedicated certificates or credentials if needed.
8. Verifying resources were deleted.
9. Recording audit logs and completion status.

Never delete logs required for forensics or audit retention. Teardown must comply with organizational retention policies.

### 12.3. Periodic reconciliation

PR webhook cleanup can fail if events drop or controllers error. Run a scheduled job to:

- Reconcile preview inventories against active PRs/branches.
- Identify previews past TTL.
- Detect namespaces lacking owners or metadata.
- Locate orphaned DNS, ingress, volumes, and secrets.
- Raise findings or auto-tear down per policy.
- Record evidence and notify owners.

### 12.4. Example preview state inspection

~~~yaml
preview_instance:
  id: pr-184
  repository: bluecart-web
  commit: 7c91a2f
  namespace: preview-pr-184
  url: pr-184.preview.example.test
  owner: storefront-team
  created_at: "2026-11-28T09:00:00Z"
  expires_at: "2026-11-30T09:00:00Z"
  status: active
  access:
    authenticated: true
    group: engineering-reviewers
  resources:
    database: preview-pr-184-db
    bucket: preview-pr-184-assets
    identity: preview-pr-184-workload
~~~

This is an illustrative record. Never store secret values in records; store only resource IDs or secret references.

## 13. Step 10 — Monitoring and incident handling

### 13.1. Events to monitor

- Previews created, updated, expired, or destroyed.
- Changes to ingress, DNS, network policies, and access policies.
- Changes to service accounts and role bindings.
- Secrets read or re-issued.
- Egress to destinations outside allowlists.
- Unauthorized access attempts or URL enumeration.
- Sudden spikes in requests, CPU, memory, or storage.
- Previews running past TTL.
- Cleanup failures or orphaned resources.
- Deployment digests altered outside expected pipelines.

### 13.2. Useful log fields

Record preview ID, repository, PR, commit SHA, actor, identity, action, resource, timestamp, result, and correlation ID. Never log secrets, access tokens, passwords, session cookies, or sensitive payloads.

### 13.3. When a preview is compromised

1. Identify preview, owner, commit, and affected resources.
2. Block access at gateways and ingress.
3. Revoke tokens, sessions, and workload identities.
4. Isolate workloads and egress per incident response procedures.
5. Retain logs, events, and artifacts needed as evidence.
6. Identify data, services, and other previews potentially affected.
7. Inspect pipelines and source if compromise indicators trace to PRs.
8. Destroy or rebuild environments from verified source.
9. Notify owners and stakeholders per procedure.
10. Update policies and inspect similar previews.

### 13.4. Prevent cleanup from destroying evidence

During an incident, automated teardown can erase forensic state. Maintain controlled holds or quarantine mechanisms to block access, isolate workloads, and preserve evidence per workflow. Complete cleanup only after the incident owner authorizes it.

## 14. Step 11 — Evaluation metrics

| Metric | Interpretation |
|---|---|
| Preview inventory coverage | Percentage of previews with owners, PRs, and commits |
| Authenticated preview coverage | Percentage of URLs requiring authentication |
| Isolation coverage | Percentage of previews enforcing data, identity, and network boundaries per policy |
| Secret exposure findings | Count of mis-provisioned or leaked secret findings |
| TTL compliance | Percentage of previews expiring on schedule |
| Teardown success rate | Percentage of teardowns verified complete |
| Orphan resource count | Preview resources lacking active owners |
| Production path violations | Policy-prohibited preview connections to production |
| Untrusted PR secret exposure | Count of untrusted jobs receiving sensitive secrets |
| Mean cleanup time | Elapsed time from PR closure to resource revocation |

Metrics require explicit scopes and denominators. For example, teardown success rate must be calculated across expired previews and verify cleanup of namespaces, DNS, secrets, databases, and storage as designed.

## 15. Case study: remediating BlueCart previews

### 15.1. Current state

BlueCart generated a preview URL per PR. Previews shared a cluster, shared a database schema, and were accessible from the Internet. Some workflows received production secrets to call payment services.

### 15.2. Analysis

- Unauthenticated public URLs created entry points for outsiders.
- Shared databases risked cross-preview data access.
- Production secrets in workflows enlarged the blast radius of untrusted PRs.
- Production payment services could receive test transactions.
- Cleanup relied solely on PR close events, risking orphaned resources.

### 15.3. New design

- Each preview receives a dedicated namespace, service identity, and database/schema.
- URLs sit behind an access gateway requiring SSO.
- Data uses synthetic datasets.
- Payment and email switch to sandboxes.
- Fork PRs receive no secrets.
- Preview builds and deployments use short-lived, narrowly scoped tokens.
- Default-deny egress opens only required endpoints.
- 48-hour TTL, teardown on PR closure, and periodic reconciliation.
- Inventory tracks owner, commit, resource IDs, and expiry.

### 15.4. Acceptance criteria

| Check | Expected outcome |
|---|---|
| Unauthenticated URL access | Denied |
| Reviewer outside permitted group | Inaccessible |
| Preview A reads Preview B data | Denied |
| Preview calls production payment | Blocked |
| Fork PR reads production secrets | No secrets provisioned |
| PR closed | Gateways, workloads, and resources revoked |
| Cleanup webhook lost | Reconciliation detects and remediates |
| Egress to out-of-policy endpoint | Blocked and logged |

### 15.5. Residual risks

- Access gateways or identity providers can become shared dependencies.
- Some vendor sandboxes differ in quotas or behavior from production.
- Shared clusters retain risk from cluster-level vulnerabilities.
- Synthetic data may not capture every edge case.
- Teardown may need to retain certain audit records per retention policy.

These risks require owners, compensating controls, and scheduled reviews.

## 16. Preview environment design checklist

- [ ] Owners, purposes, and TTLs exist for every preview.
- [ ] PR sources and trust levels are identified.
- [ ] URLs require authentication per policy.
- [ ] Reviewers hold access only to designated previews.
- [ ] Namespaces, identities, and data are isolated.
- [ ] No production secrets are granted to previews.
- [ ] Synthetic or approved data is used.
- [ ] Payment, email, and vendor integrations use sandboxes or mocks.
- [ ] Ingress and egress follow least privilege.
- [ ] Metadata endpoints and production control planes are protected.
- [ ] CI jobs hold least privilege and trust-appropriate runners.
- [ ] Artifacts deploy by digest with policy verification.
- [ ] DNS, TLS, and certificates have explicit lifecycles.
- [ ] Teardown revokes identities, secrets, and resources.
- [ ] Reconciliation detects overdue previews and orphaned resources.
- [ ] Logs contain no secrets or sensitive data.
- [ ] Quarantine workflows preserve evidence during incidents.
- [ ] Tests cover cross-preview, cross-tenant, and production isolation.
- [ ] Metrics track TTL, teardown, and orphaned resources.

## 17. Self-check exercises

**Exercise 1 — Fork PRs**

An external fork PR needs a preview so reviewers can inspect UI changes. Design a workflow and access policy enabling the preview without granting production secrets.

Hint: validate PR origin, maintainer-controlled trusted workflow, secret-free build jobs, isolated runners, synthetic data, sandbox integrations, and a reviewer access gateway.

**Exercise 2 — Shared database**

Multiple previews share a database cluster and schema. Analyze risks and propose the minimum verifiable isolation level.

Hint: dedicated database/schema or tenant, dedicated database role, data-layer row-level or tenant enforcement, cross-preview negative tests, and TTL cleanup.

**Exercise 3 — Preview not destroyed**

A PR has merged, yet its namespace and DNS remain active. Create an investigation and teardown plan.

Hint: identify owner, commit, resource graph, and access logs; block access; revoke credentials; delete ingress, namespace, data, and DNS; run reconciliation and record audits.

**Exercise 4 — Unrestricted egress**

Previews need to call payment sandboxes, email sandboxes, and telemetry. Design allowlists and verification tests.

Hint: default deny, open only needed FQDNs or service endpoints, test valid and prohibited flows, record flow logs, and verify no path exists to production.

## 18. Conclusion

Preview environments let reviewers validate changes early and tighten feedback loops, yet each new environment spawns new URLs, workloads, identities, data, secrets, and network paths. Secure design requires determining PR trust levels, isolating resources, enforcing authentication, using synthetic data and sandboxes, restricting CI/CD permissions, monitoring activity, and automatically revoking all resources at end-of-life. TTLs, teardowns, and reconciliation must be verified via inventories and live evidence so previews never turn into forgotten shadow-production environments.
