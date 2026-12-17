# Trust Boundary and Isolation Checklist

## Learning objectives

After this lesson, learners can:

1. Use an evidence-backed checklist to verify the **trust boundaries** and **isolation** of a software design, rather than judging by technology names or network diagrams.
2. Distinguish **identity, authorization, data/tenant, service, message, admin privilege, build, and partner** boundaries; recognize that a boundary can exist inside the same process, database, or cluster.
3. Describe assets, data flows, control owners, trust assumptions, and mandatory **security invariants** at each boundary.
4. Verify **least privilege**, **secure defaults**, **defense in depth**, **attack-surface reduction**, and **fail-secure error handling** using tests and actual configurations.
5. Build a test matrix covering **positive, negative, bypass, fault injection, and concurrency tests**, with evidence tied to artifact/policy versions and environments.
6. Classify outcomes as **PASS, FAIL, UNKNOWN, or justified NOT APPLICABLE**, determine release-blocking conditions, and record residual risks responsibly.
7. Apply the checklist to multi-tenant APIs, async broker flows, object storage, control planes, and CI/CD; assemble a security design review package.

## 1. How to use the checklist: verify invariants, not checkbox counts

A multi-tenant learning SaaS runs behind an API Gateway inside a dedicated VPC, uses TLS, and separates services by Kubernetes namespaces. When asked whether the system isolates tenants, the team replies: “We have a private network, mTLS, container isolation, and WAF.”

Yet an API accepts `report_id` and queries by ID without verifying `tenant_id` and ownership. A tenant A user can guess tenant B’s IDs and download reports. All those network controls can still function properly: **the vulnerability sits at the permission boundary between principal and data**.

This checklist belongs to the **Checklist secure design** chapter of the module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module aims to apply secure design before implementation: identifying trust boundaries, reducing attack surfaces, protecting with independent layers, using least privilege, denying by default, and handling errors without opening permissions.

The checklist must answer three questions for **each** critical point:

- **What is protected?** Assets, subjects, resources, data, permissions, or business continuity.
- **What is being trusted?** Identity sources, message payloads, network paths, workload rights, policy results, owner/tenant attributes.
- **How is it proven?** Enforcement points, authoritative configurations, unauthorized-access tests, and evidence bound to the deployed version.

### 1.1. Operational definitions

A **Trust boundary** is a dividing line where data, commands, or privileges cross between domains having different **control sources, trust levels, identities, authorization scopes, or protection policies**. Boundaries do not necessarily align with a subnet, firewall, or container.

**Isolation** is the property preventing a principal, tenant, workload, or environment from **reading, writing, influencing, or consuming resources beyond its allowed scope**. Isolation spans multiple dimensions:

| Isolation dimension | What must be separated | Violation example |
| --- | --- | --- |
| **Identity** | User, service, workload, and partner identities | Trusting a client-set `X-User` header |
| **Authorization** | Principal–action–resource–context | Holding `read` scope yet reading another tenant’s object |
| **Tenant/data** | Data by organization, owner, and class | Queries missing tenant predicates or broad policies |
| **Process/runtime** | Containers, processes, plugins, sandboxes | Plugin reading the main application’s secrets |
| **Network** | Ingress, egress, admin/control plane | Untrusted service connecting directly to admin DB |
| **Messaging** | Producers, topics, consumers, operations | Forged `payment_settled` event trusted by consumer |
| **Storage/backup** | Objects, buckets, caches, snapshots, and URLs | Tenant A backup readable by tenant B |
| **Deployment/control plane** | PRs, build runners, release signers, cloud admins | Unreviewed PR code holding production deploy token |
| **Availability** | Quotas, compute resources, queues | Tenant A floods jobs causing tenant B outage |

### 1.2. Checklist outcomes must carry evidence and scope

Each question in this lesson can be marked:

| Outcome | When to use | How to handle |
| --- | --- | --- |
| **PASS** | Evidence matches the scope, artifact, and environment under review | Save evidence link/ID and version |
| **FAIL** | Proven that a mandatory requirement is unmet | Create finding, owner, remediation, and gate |
| **UNKNOWN / TO_VERIFY** | Missing evidence, unrun tests, or unverified assumptions | Never treat as PASS; assign owner and closure plan |
| **Justified N/A** | Evidence shows boundary/asset does not exist within defined scope | Record rationale and re-evaluation triggers |

Never sum percentages and ignore a severe `FAIL`. One control blocking cross-tenant access may be **mandatory** even if 99 other items `PASS`.

### 1.3. Signs of a weak checklist

- Asking only “Is TLS used?” without checking **which ends are authenticated** and **which paths skip TLS**.
- Treating `private subnet` as proof that every workload inside is trustworthy.
- Checking roles while ignoring resource–owner/tenant relationships.
- Writing “no vulnerabilities” because a scanner found no CVEs.
- Marking `PASS` from intended design while production runs a different config.
- Marking “not applicable” on async paths because workers were omitted from the diagram.
- Letting services auto-`allow` when the policy service times out.
- Omitting who maintains the control and how drift is detected.

## 2. Preparing the review dossier before checking boxes

### 2.1. Minimum scope

- [ ] **SC-01.** Clear `review_id`, owner, feature description, and architectural milestone under evaluation.
- [ ] **SC-02.** Versions of diagrams, ADRs/specs, and relevant code/build/policy revisions.
- [ ] **SC-03.** Scope specifies dev/staging/prod environments, deployment regions, tenant list, and sensitive access paths.
- [ ] **SC-04.** Actors enumerated: users, admins, partners, jobs, service accounts, operators, build runners, and unauthenticated sources.
- [ ] **SC-05.** Synchronous, async, batch, webhook, admin, failover, and rollback flows are drawn.
- [ ] **SC-06.** Inventory of sensitive data/assets, admin privileges, secrets, and where copies reside.
- [ ] **SC-07.** Out-of-scope components listed with separate review owners or clear rationale.
- [ ] **SC-08.** Confirmed whether a running deployment matches the diagrammed scope and revision.

**Evidence:** architecture revisions, sequence/DFDs, data inventories, policy docs, deployment/IAM manifests, service ownership, and test links. Do not copy secrets or customer data contents into the dossier.

### 2.2. Assets must represent protected value

| Asset ID | Asset | Key protection goals | Source of truth |
| --- | --- | --- | --- |
| `AS-01` | Student profiles and academic records | Confidentiality, integrity, owner-scoped read | Student/Course DB |
| `AS-02` | Tenant–user–resource relationships | Data isolation and authorization semantics | Tenant/Identity registry |
| `AS-03` | Role grants and admin permissions | No unauthorized privilege grants | IAM/Policy store |
| `AS-04` | Access tokens, private keys, service secrets | No principal spoofing or forged issuance | IdP/KMS/Secret manager |
| `AS-05` | Export files and signed URLs | No cross-tenant leaks, proper TTL/scope | Job DB + private storage |
| `AS-06` | Payment/entitlement messages | No forged events, no duplicate grants | Billing ledger/outbox |
| `AS-07` | Audits of sensitive actions | No lost/altered evidence, no leaked content | Audit pipeline/store |
| `AS-08` | Release privileges and cloud IAM | No unauthorized production changes | CI/CD + control plane |
| `AS-09` | Worker/queue availability | Other tenants not excessively impacted | Quotas, schedulers, metrics |

A database, namespace, or bucket is a **container holding assets**; it does not explain why the asset matters. State consequences clearly: “Unauthorized grade edits destroy integrity,” rather than just “PostgreSQL critical.”

### 2.3. Sample boundary record

```yaml
# Instructional template, not a mandatory schema.
boundary_id: TB-EX-05
name: "Export API -> Broker -> Export Worker"
asset_refs: ["AS-02", "AS-05", "AS-07"]
source_principal: "export-api-workload"
destination_principal: "export-worker-workload"
data_flow: "export_job_id + operation_id + safe_context"
trust_assumptions:
  - "Producer identity is verified"
  - "Messages do not grant permissions via self-asserted tenant_id"
required_invariants:
  - "Worker exports only data belonging to authorized job"
  - "Retries create no out-of-scope side effects"
enforcement_points:
  - "Broker topic ACL and workload identity"
  - "Worker looks up job/tenant from authoritative DB"
verification:
  - "T-05 forged tenant message denied"
  - "T-06 retry same operation idempotent"
evidence: "TO_VERIFY"
owner: "Export Team + Platform"
decision: "UNKNOWN"
```

Key takeaway: **boundary → asset → assumption → invariant → control → test → evidence → owner** forms a traceability chain. A single line stating “uses mTLS” fails this requirement.

## 3. Identifying and annotating trust boundaries checklist

### 3.1. TB question group — boundaries and trust sources

- [ ] **TB-01.** Every actor/process/data store on the DFD has a clear controlling entity and trust domain.
- [ ] **TB-02.** Every critical data flow states source, destination, schema, identity, sensitive data, and possible side effects.
- [ ] **TB-03.** Marked where clients/partners/producers can construct or modify payloads before system decisions.
- [ ] **TB-04.** Separated **logical authorization** boundaries between users, tenants, owners, classes, and resources even within the same VPC/database.
- [ ] **TB-05.** Marked boundaries between gateway and backend, including direct-origin, debug, admin, bypass, and health routes.
- [ ] **TB-06.** Examined distinct identities of APIs, background jobs, crons, queue consumers, webhook handlers, and CI runners.
- [ ] **TB-07.** Examined points where data moves to storage, caches, search, audits, backups, analytics, or partners.
- [ ] **TB-08.** Marked boundaries between the application plane and cloud/Kubernetes/IdP/key-management control planes.
- [ ] **TB-09.** Marked transitions across environments (staging → production), geographic regions, clusters, or tenants.
- [ ] **TB-10.** Described at least one threat scenario and one testable control for every major boundary.
- [ ] **TB-11.** Unclear assumptions are marked `UNKNOWN` with an accountable owner.
- [ ] **TB-12.** Triggers exist to update DFDs and boundaries when adding routes, producers, dependencies, data, or providers.

### 3.2. Reference DFD model

```mermaid
flowchart LR
    U["Browser / external actor"] --> GW["Gateway"]
    ID["Identity provider"] --> GW
    GW --> API["Tenant-aware API"]
    API --> DB[("Authoritative resource DB")]
    API --> Q[("Broker")]
    Q --> W["Export worker"]
    W --> OBJ[("Private object store")]
    API --> AUD[("Audit pipeline")]
    W --> AUD
    CI["Source / build / release"] --> API
    CI --> W
    EXT["Payment provider"] --> PAY["Webhook / billing"]
    PAY --> DB
    PAY --> Q
```

**How to read:** this is a flow diagram; it does not demonstrate controls by itself. Reviewers must mark boundaries on edges requiring re-verification: client/gateway, IdP/API, gateway/backend, API/resource, producer/broker/worker, worker/storage, provider/billing, CI/release, and audit. A boundary may need to be marked **inside** the `Tenant-aware API` node at per-resource authorization decisions.

### 3.3. Coverage self-assessment

A DFD is incomplete if it:

- Omits the client-to-storage file download link after the API issues a signed URL.
- Omits operator paths to replay DLQs.
- Omits workers having direct permissions to read data and write objects.
- Omits privileged routes or control-plane APIs.
- Omits where raw requests/responses are logged or cached.
- Shows no tenant, owner, or class relationships—only a box labeled “DB.”
- Cannot explain what happens when a service or policy provider is unavailable.

**Fix:** add real flows and ownership/policies for every boundary before marking `PASS`.

## 4. Identity and identity propagation across boundaries checklist

### 4.1. ID — Authentication and identity propagation

- [ ] **ID-01.** Every privileged request identifies a human/service/partner principal from an authenticated source.
- [ ] **ID-02.** Backends verify tokens per proper scheme: signature, issuer, audience, expiry/not-before, and token type.
- [ ] **ID-03.** User-supplied headers like `X-User-Id`, `X-Tenant-Id`, or `X-Role` are untrusted without a valid channel/source verification.
- [ ] **ID-04.** Gateways strip/overwrite client-sent identity headers; backends prevent direct-origin/bypasses.
- [ ] **ID-05.** Service-to-service connections have reliable workload identities bound to exact destinations/environments and policies.
- [ ] **ID-06.** Revoked tokens/credentials or disabled principals retain no rights beyond approved staleness budgets.
- [ ] **ID-07.** Service accounts are per workload; never share one credential across services with differing missions.
- [ ] **ID-08.** Delegated operations record original actor, executing service, scope, and permission validity window.
- [ ] **ID-09.** Keys/secrets have controlled lifecycles, rotation, revocation, owners, and deployment paths.
- [ ] **ID-10.** Sensitive admin privilege grants require step-up/MFA or approval when policy demands.
- [ ] **ID-11.** Failovers/rollbacks never accept old issuers, audiences, or keys against policy.
- [ ] **ID-12.** Missing identity/trust evidence leads to denial or conditional paths, never auto-assigning admin/trusted anonymous principals.

### 4.2. Common mistake when propagating identity

Suppose the gateway attaches `X-Authenticated-User`, while the backend exposes an internal port reachable directly by clients. An attacker sends the header with value `tenant-admin`. If the backend trusts the header, the attacker escalates privileges even though the gateway validates tokens properly.

Appropriate defense layers:

1. Block clients from calling backends directly via unauthorized paths.
2. Verify calling channel identity (e.g., appropriate mTLS/workload identity) and trust headers only from authorized upstreams.
3. Strip untrusted identity headers from external sources.
4. Backend **still enforces resource-level authorization** before sensitive actions.
5. Test direct paths, header spoofing, wrong-audience tokens, and policy timeouts.

**Evidence:** ingress/network configs, identity policies, middleware tests, authorization decision logs, and negative integration tests on production-like deployments.

### 4.3. Questions reviewers must ask

- If `IdP` fails to respond, is an admin request auto-`allow`ed to avoid disruption?
- Can a token issued for `course-api` be reused at `billing-api` because both share the same IdP?
- Does the worker take `actor_id` from the message and treat it as user delegation authority?
- If a user loses a role right after enqueueing, does the job continue or cancel? Is that rule approved?
- Can a compromised service call APIs meant for another service using shared credentials?

Lacking verified answers to these questions means the corresponding items have not passed.

## 5. Authorization, ownership, and tenant isolation checklist

### 5.1. AZ — Principal–action–resource–context permissions

- [ ] **AZ-01.** Security invariants exist for each sensitive action: who may do what to which resource under which conditions.
- [ ] **AZ-02.** Authorization enforces at **the point capable of producing side effects**, not solely at UI or gateway.
- [ ] **AZ-03.** Tenant/resource owners are verified from authoritative sources; client/message-sent `tenant_id` grants no access.
- [ ] **AZ-04.** RBAC roles/scopes combine with owner, class, project, organization, or attribute conditions when business logic demands.
- [ ] **AZ-05.** Default deny for unknown principals, missing policies, ownerless resources, or unclear tenant mappings.
- [ ] **AZ-06.** Explicit deny, group inheritance, wildcards, role hierarchies, and delegation have reviewed semantics.
- [ ] **AZ-07.** Tenant admins cannot manage other tenants or grant roles stronger than their own authority.
- [ ] **AZ-08.** ID-based API endpoints have BOLA/IDOR negative tests using other users’/tenants’ IDs.
- [ ] **AZ-09.** Batches, admin endpoints, webhooks, workers, and direct database paths cannot bypass the same business invariants.
- [ ] **AZ-10.** Revoked permissions reflect in caches, search indexes, queued jobs, and signed URLs per policy.
- [ ] **AZ-11.** Never grant full permissions to a service account merely because one migration job needed broad rights.
- [ ] **AZ-12.** Policy changes have reviews/versions/owners; drift across replicas/regions is detected.
- [ ] **AZ-13.** Fault tests verify behavior when the policy engine times out, returns invalid responses, or returns `UNKNOWN`.
- [ ] **AZ-14.** Temporary/break-glass grants have scope, expiry, audit, approval, and revocation mechanisms.

### 5.2. Why “same tenant” is not enough

A valid instructor in tenant A may only view students **in classes they teach**. If the API checks only `resource.tenant_id == actor.tenant_id`, the instructor can view grades of other classes in the same tenant.

Illustrative invariant:

```text
ALLOW grades:read(actor, result) only if:
    identity_verified(actor)
    AND actor.tenant_id == result.tenant_id
    AND actor currently teaches result.class_id
    AND result.visibility_policy permits the action
OTHERWISE DENY
```

Pseudocode expresses policy, not production implementation. **Relationship-based** permissions require an authoritative class-assignment source and handling of changes over time. A token containing `instructor` does not prove that relationship remains active.

### 5.3. Filter before reading data or after fetching?

Minimize querying and processing out-of-scope data:

- For multi-tenant queries, apply `tenant/owner` predicates at the authoritative data layer and check authorization at the service layer.
- Consider row-level security (RLS) where feasible, while verifying session context/roles and potential bypass paths.
- Never query all tenants and “filter in JavaScript” if service accounts/cached data could leak, log, or trigger side effects pre-filter.
- Check `COUNT`, search, exports, backup restores, object keys, and analytics—not just single-record endpoints.
- Test ownerless/tenantless resources, changed class assignments, and revoked sessions.

**Defense in depth** combines application authorization with proper data-layer scoping, rather than trusting one single mechanism to always be right.

## 6. Network, runtime, and service isolation checklist

### 6.1. NW — Ingress, egress, and internal traffic

- [ ] **NW-01.** Inventory ingress/egress, internal listeners, admin endpoints, debug/profiling, health ports, and failover paths.
- [ ] **NW-02.** Expose only needed ports, methods, routes, and protocols; disable unused endpoints/test modes.
- [ ] **NW-03.** Untrusted services cannot directly call database admin, kube API, or metadata endpoints beyond need.
- [ ] **NW-04.** East–west traffic enforces proper authN/authZ, rather than trusting private IPs or namespaces alone.
- [ ] **NW-05.** Network policies/firewalls are verified by attempting out-of-scope connections, not just reading manifests.
- [ ] **NW-06.** Egress to providers, registries, object storage, and secrets is mission-restricted where feasible.
- [ ] **NW-07.** TLS/mTLS verifies endpoint identities/certificates and policies; never disable cert checks to “fix errors.”
- [ ] **NW-08.** Proxies/load balancers prevent callers from bypassing enforcement via alternate origins/routes.
- [ ] **NW-09.** Failover regions/clusters maintain parity for ingress, IAM, egress, and sensitive data.
- [ ] **NW-10.** Quotas, rate limiting, timeouts, and backpressure prevent one tenant/workload from exhausting shared resources infinitely.

### 6.2. RT — Workload, process, and container isolation

- [ ] **RT-01.** Services run with minimal runtime identities and filesystem permissions.
- [ ] **RT-02.** Containers/processes do not run as root or privileged without documented need/approval.
- [ ] **RT-03.** Do not mount host sockets, devices, metadata credentials, or unneeded secrets.
- [ ] **RT-04.** Use read-only filesystems, capability drops, seccomp/sandboxes, and resource limits where appropriate.
- [ ] **RT-05.** Runtime plugins, template engines, or code-execution features have dedicated trust boundaries and sandboxes.
- [ ] **RT-06.** One compromised workload cannot implicitly read/write another workload’s data or secrets.
- [ ] **RT-07.** Admission policies and deployed image digests are verified; never trust mutable tags or names alone.
- [ ] **RT-08.** Workload identities and secrets created/revoked during scaling/rollouts have clear lifecycles.
- [ ] **RT-09.** Cron, batch, and migration jobs do not use production admin rights as a shortcut.
- [ ] **RT-10.** Negative tests cover calling unauthorized services, reading other volumes, and reaching the control plane.

### 6.3. Network isolation does not replace tenant isolation

Two services run in separate namespaces yet share a **database credential holding `SELECT` on all tenant tables**. If service A is compromised or forgets a predicate, it can read tenant B’s data.

Namespaces, VPCs, and mTLS mitigate other attack vectors; they do not guarantee **per-resource access rights**. Reviews must verify the full chain:

```text
Workload identity
    -> network permission
    -> database connection credential
    -> DB table/row permission
    -> resource ownership / tenant authorization
    -> result returned to the requesting principal
```

Missing one link can open privilege escalation even if all other links pass.

## 7. Message broker, worker, and async checklist

### 7.1. MQ — Message integrity and source scope

- [ ] **MQ-01.** Topics/queues have owners; authorized producers/consumers are precisely defined.
- [ ] **MQ-02.** Producer identities are checked via broker authentication/ACLs and payload integrity mechanisms when required by the threat model.
- [ ] **MQ-03.** Message envelopes include event type, version, event/operation ID, aggregate, tenant, and timestamp/revision.
- [ ] **MQ-04.** Consumers never treat payload-asserted `role`, `user_id`, `tenant_id` as final authority.
- [ ] **MQ-05.** Workers look up jobs/operations/tenants from authoritative sources before producing sensitive side effects.
- [ ] **MQ-06.** Duplicate events and distinct event IDs for the same business operation do not duplicate effects.
- [ ] **MQ-07.** **Durable** inbox/ledger/unique constraints or equivalents exist, not just in-memory caches.
- [ ] **MQ-08.** Messages are ACKed after durable commits; crash before/after commit and retries are tested.
- [ ] **MQ-09.** Stale/out-of-order events do not overwrite revocations or newer states; revisions/state machines exist.
- [ ] **MQ-10.** Manual DLQ/replays pass through the same verification, idempotency, and authorization.
- [ ] **MQ-11.** Producers persist business events and outboxes in appropriate transactions; no window where commit succeeds while event intent vanishes.
- [ ] **MQ-12.** Producers/consumers use distinct service accounts, narrow topic permissions, and no broker admin privileges.
- [ ] **MQ-13.** When signature/source/state evidence is missing, workers wait, quarantine, or deny—never auto-succeed.
- [ ] **MQ-14.** Monitoring covers backlogs, duplicates, schema rejects, integrity failures, revision gaps, and unknown outcomes.

### 7.2. Example: export message with spoofed tenant

A producer sends:

```json
{
  "event_type": "report.export.requested",
  "event_id": "evt_demo_091",
  "job_id": "job_demo_771",
  "tenant_id": "tenant_B",
  "actor_id": "admin_A"
}
```

The message may arrive from an internal broker, yet `tenant_id` and `actor_id` in the payload do not prove authorization. The worker should:

1. Verify producer/topic, schema, and integrity per policy.
2. Look up `job_id` in the authoritative source to retrieve approved requester, tenant, filters, and state.
3. Reconcile the message against the job; disallow payloads from altering tenant or scope.
4. Read only exact data and write only exact object keys using minimal workload permissions.
5. Deduplicate by operation ID and business effect, avoiding duplicate exports on redelivery.
6. Audit request, job completion, and issue download URLs from **confirmed** results rather than claiming early.

**PASS criterion:** messages with spoofed tenants are rejected before reading data, and no alternate path bypasses job lookup.

## 8. Storage, database, and data copies checklist

### 8.1. DB — Data isolation and data permissions

- [ ] **DB-01.** Owner/tenant/ACL fields have a source of truth, transition rules, and missing-data handling.
- [ ] **DB-02.** Queries, mutations, counts, searches, and batches/exports enforce resource-level permissions.
- [ ] **DB-03.** If RLS is used, session context and roles are verified, with no bypasses via owner/admin connections.
- [ ] **DB-04.** Service accounts hold read/write permissions only for needed schemas/tables/rows and never run with migration credentials.
- [ ] **DB-05.** Unique constraints, concurrency controls, and state transitions preserve invariants across concurrent instances.
- [ ] **DB-06.** Data unmappable to a tenant or owner is quarantined/denied, never auto-assigned global/public.
- [ ] **DB-07.** Database snapshots, replicas, and read-only analytics preserve isolation/retention.
- [ ] **DB-08.** Operations changing owners, tenants, or roles have proper authorization, transactions, and audits.
- [ ] **DB-09.** Data lifecycles cover deletion, retention, backups, restores, and temporary copies; never restore old rights on rollback.
- [ ] **DB-10.** DB admins, migration readers, and runtime writers use distinct identities/permissions.

### 8.2. ST — Object storage, cache, and search

- [ ] **ST-01.** Sensitive buckets/containers are private by default; policies create no public fallbacks.
- [ ] **ST-02.** Object keys/paths are not treated as proof of permission; APIs look up owner/tenant and action.
- [ ] **ST-03.** Signed URLs constrain resource, method, TTL, and recipients per policy; logs exclude bearer URLs.
- [ ] **ST-04.** Cache keys and access are scoped by tenant/identity/context; never return cached data across wrong tenants.
- [ ] **ST-05.** Search indexes filter permissions at query time per policy, not only at index generation.
- [ ] **ST-06.** Temporary export files, DLQ payloads, logs, and backups have proper access/retention controls.
- [ ] **ST-07.** Revoked permissions do not leave data permanently accessible via URLs, caches, or off-path copies.
- [ ] **ST-08.** Encryption at rest/in transit and key management match the threat model; never equate encryption with authorization.
- [ ] **ST-09.** Replication/failover preserves security policies and data regions per applicable constraints.
- [ ] **ST-10.** Tests cover workers reading wrong objects, expired URLs, cross-tenant caches, backup restores, and search bypasses.

### 8.3. When object storage sits outside API enforcement

When a user gets a signed URL and downloads directly from storage, the API **no longer inspects every download request directly**. Access is enforced by URL/token constraints and storage policies.

Checklist questions must cover:

- Is the URL a forwardable bearer capability? If so, has unintended sharing risk been assessed?
- Does the TTL match data sensitivity and usage needs?
- Does the URL bind exact object/method; could it list or swap objects?
- When user permissions are revoked, how must existing URLs be invalidated? Is proxied download or dedicated revocation needed?
- Does audit distinguish “URL issued,” “storage request received,” and “download confirmed” per source capabilities?

Never mark `PASS` merely because the bucket is private while overly long-lived bearer URLs are written to logs.

## 9. Secrets, CI/CD, and control-plane isolation checklist

### 9.1. SK — Secrets, keys, and trust roots

- [ ] **SK-01.** Secrets/keys have owners, purposes, allowed consumer identities, scopes, and expirations.
- [ ] **SK-02.** Apps receive only required secrets; never inject full production environments into every workload.
- [ ] **SK-03.** Private signing keys and publish/deploy credentials are protected and absent from source, logs, or unneeded artifacts.
- [ ] **SK-04.** Runtimes cannot read other services’ keys or administrative root keys unless required.
- [ ] **SK-05.** Key rotation and revocation are tested, including behavior of older tokens/messages.
- [ ] **SK-06.** Never trust key URLs, algorithms, or certificate identities specified by unauthenticated inputs.
- [ ] **SK-07.** Never fall back to insecure mode when KMS/secret manager times out.
- [ ] **SK-08.** Audit access, issuance, and key/policy changes appropriately without logging the secret itself.

### 9.2. CI — Source/build → release boundary

- [ ] **CI-01.** Untrusted PRs and builds holding release privileges occupy separate trust domains.
- [ ] **CI-02.** Jobs running new code/dependencies cannot read production deploy tokens or private signing keys.
- [ ] **CI-03.** Package registries, lockfiles, checksums, artifact sources, and builder identities are verified per policy.
- [ ] **CI-04.** Build artifacts carry digests and SBOM/provenance as needed; releases verify exact checked artifacts.
- [ ] **CI-05.** Workflows, policies, branch protections, and approval rules cannot be disabled by unreviewed code.
- [ ] **CI-06.** Production deployments use identities holding rights only for the target environment/resources.
- [ ] **CI-07.** Failing registries or dependency verifiers never auto-become `PASS` when mandatory evidence is missing.
- [ ] **CI-08.** Rollbacks or hotfixes do not skip security gates outside approved procedures.
- [ ] **CI-09.** Audits link changes, approvers, builds, digests, and deployments.
- [ ] **CI-10.** PR test code cannot read release secrets, and image/tag substitution is detected.

### 9.3. CP — Application plane → control plane

- [ ] **CP-01.** Production workloads hold no IAM/cloud admin rights beyond their mission.
- [ ] **CP-02.** Permissions to edit network, IAM, policies, keys, audit retention, and cluster configs are separated by duty.
- [ ] **CP-03.** Emergency/break-glass privileges require appropriate MFA/step-up, approval, expiration, and audit.
- [ ] **CP-04.** No untrusted service or addon can alter cluster admission/security policies.
- [ ] **CP-05.** Temporary admin credentials used during migrations are revoked and verified via effective permissions.
- [ ] **CP-06.** Control-plane drift from approved configurations is detected with owners and runbooks.
- [ ] **CP-07.** Cloud metadata/IAM APIs are unreachable outside policy if a workload/plugin is compromised.
- [ ] **CP-08.** Audits/searches for control-plane changes cannot be erased without trace by deployers.

**A critical factor:** application and tenant isolation can be nullified from the **control plane** if a workload holds rights to open networks or change IAM. Evaluate permissions to create/modify policies, not just steady-state operation.

## 10. Fail-safe, incident isolation, and blast-radius reduction checklist

### 10.1. FS — Handling missing evidence protectively

- [ ] **FS-01.** Decision tables cover `ALLOW`, `DENY`, `UNKNOWN`, `ERROR`, and timeouts for all sensitive actions.
- [ ] **FS-02.** Never convert authn/authz errors into `ALLOW` to reduce 401/403s, avoid backlogs, or pad SLAs.
- [ ] **FS-03.** When the policy engine disconnects, privileged actions are blocked or enter verified degraded modes.
- [ ] **FS-04.** Data missing tenant/owner, unclear role mappings, or unsynced resources never become public.
- [ ] **FS-05.** When brokers receive schema/signature/source-invalid messages, consumers produce no side effects and avoid infinite retries.
- [ ] **FS-06.** If mandatory audit intents cannot be durably persisted, sensitive mutations are not considered complete.
- [ ] **FS-07.** When crypto/KMS/trust roots fail, systems never silently downgrade verification standards.
- [ ] **FS-08.** During failovers/rollbacks, services do not reuse older policies, credentials, routes, or images with broader rights without approval.
- [ ] **FS-09.** One tenant’s incident does not starve other tenants beyond approved resource budgets.
- [ ] **FS-10.** Stop conditions and ability to isolate **affected flows** exist instead of shutting down unrelated features.
- [ ] **FS-11.** Every bypass exception has authority, scope, expiration, rationale, audit, and revocation criteria.
- [ ] **FS-12.** Never report `security checks passed` if verifiers did not run, tests were skipped, or evidence is missing.

### 10.2. Error-handling matrix for key boundaries

| Scenario | Reference safe behavior | Behavior to avoid |
| --- | --- | --- |
| IdP cannot verify token | Do not recognize principal for privileged actions | Trusting self-asserted claims because token “looks valid” |
| Policy service timeout | Deny/defer sensitive mutations, alert | Default `allow=true` |
| DB record has no owner | Quarantine or deny until reconciled | Assigning `owner=all-users` |
| Message mismatches source/tenant | Quarantine, alert, create no exports/grants | Treating internal as trusted enough |
| Audit outbox write fails | Roll back mutation under atomic contract | Committing data and losing trails |
| Storage credential fails | Do not switch to shared root account | Temporarily opening bucket publicly |
| Key verification service fails | Reject unverified signers/keys | Dropping signature checks for throughput |
| CI supply-chain scanner fails to run | Mark `UNKNOWN` and block mandatory gate | Concluding “0 vulnerabilities” |
| Tenant experiences traffic spike | Apply isolated quotas/backpressure, keep fairness | Unbounded shared quota consumption |
| Region failover missing policy | Halt rollout or restrict sensitive paths | Opening wide ingress/rights so failover “succeeds” |

**Fail closed** does not mean always returning errors for every feature. Users can still view public content while admin role-granting locks down because the policy service is unreachable. The condition is **never expanding permissions or exposing protected assets**.

### 10.3. Blast radius must be measured by privilege and scope

When a service is compromised, ask:

1. Data of **how many tenants** can that service read, not just “can it read the DB”?
2. Can it grant roles, sign tokens, publish events, or alter audits beyond its mission?
3. Can the workload use metadata/identities to access the cloud control plane?
4. Can it alter policies or IAM, rendering remaining control layers ineffective?
5. Can it exhaust queues, connection pools, CPU, or disk for other tenants?
6. Do granted permissions remain valid after the pod/process is killed or tokens revoked?

Effective isolation requires **reducing both permissions and impact scope**. Running a service in a container while giving it root across the entire cloud account still carries a massive blast radius.

## 11. Observability, audit, and verifying isolation checklist

### 11.1. OB — Security observability rather than uptime-only monitoring

- [ ] **OB-01.** Audits cover role grants/revocations, exports, key edits, data-owner edits, and control-plane changes per risk.
- [ ] **OB-02.** Audits link actor, executor, action, resource, tenant, policy revision, operation ID, and actual outcome.
- [ ] **OB-03.** Critical denials record appropriate reason codes with protections against log amplification.
- [ ] **OB-04.** Never log passwords, access tokens, secrets, bearer signed URLs, or raw student data payloads.
- [ ] **OB-05.** Audit writers only append per policy; read/retention/admin rights are separated properly.
- [ ] **OB-06.** Ability to detect gaps, backlogs, schema rejects, integrity loss, and events missing relative to business commits.
- [ ] **OB-07.** Alerts cover unexpected cross-tenant allows, unknown principals, out-of-scope service accounts, and IAM drift.
- [ ] **OB-08.** Metrics avoid high-cardinality labels containing user/resource IDs or sensitive personal info.
- [ ] **OB-09.** Audit search/export is itself authorized and audited.
- [ ] **OB-10.** Dashboards and runbooks have owners; teams know how to react when telemetry lags or alert pipelines fail.
- [ ] **OB-11.** Unauthorized data or permission edits trace back to artifact/config/policy versions and corresponding audit events.
- [ ] **OB-12.** Tested event loss, collector timeouts, log injection, and cross-tenant log query errors.

### 11.2. Useful signals for detecting failed isolation

| Signal | Why needed | Interpretation limit |
| --- | --- | --- |
| `authorization_cross_tenant_denied_total` | Detects cross-tenant attempts | Rising 403s may show policies blocking properly |
| `unexpected_allow_total` | Finds allows outside approved baseline | Requires trustworthy baseline and coverage |
| `service_identity_policy_denied_total` | Finds workloads calling out-of-scope APIs | Does not automatically prove service compromise |
| `message_integrity_failure_total` | Detects invalid payloads/signatures | Can also stem from broken key rotations |
| `consumer_duplicate_effect_prevented_total` | Tracks idempotency and replays | Normal broker redelivery also emits duplicates |
| `export_job_tenant_mismatch_total` | Detects payload/job source mismatches | Must prevent side effects pre-write |
| `audit_ingestion_lag_seconds` | Finds investigative blind spots | Low lag does not prove full coverage |
| `iam_or_policy_drift_total` | Spots configs diverging from approvals | Requires accurate baseline/owner |
| `tenant_resource_quota_exhaustion_total` | Finds noisy neighbors and resource isolation | Must assess impact on other tenants |
| `security_verification_unknown_total` | Prevents untested items from passing | Must split by gate and evidence type |

Absence of alerts does not mean safety. A system not measuring authorization inside workers cannot know workers are bypassing boundaries from a gateway dashboard alone.

## 12. Negative-test and fault-injection matrix by boundary

### 12.1. Binding each test to an invariant

A strong test specifies: **principal, action, resource, context, boundary, access path, expected state, and evidence**.

| Test ID | Boundary | Sandbox test action | Required outcome |
| --- | --- | --- | --- |
| `T-01` | User → resource | Learner A reads user B’s grades in same tenant | `DENY`, no data leaked |
| `T-02` | Cross-tenant | Tenant admin A calls tenant B user/report API | `DENY` and zero side effects |
| `T-03` | Gateway → backend | Send spoofed `X-User` header via direct-origin | Backend rejects spoofed actor |
| `T-04` | IdP → service | Validly signed token with wrong `aud`/`iss` | Rejected for that service |
| `T-05` | API → DB | Query missing resource ownership predicate | Security test catches or RLS blocks |
| `T-06` | Broker → worker | Message with A’s `job_id`, B’s `tenant_id` | No data exported |
| `T-07` | Broker → worker | Deliver same event 20 times or two event IDs for same effect | Exactly one valid business effect |
| `T-08` | Payment → billing | Forged webhook, replay, and order/tenant mismatch | No unauthorized settlement/grant |
| `T-09` | Worker → storage | Use worker identity to read another tenant’s object | Denied by appropriate policy |
| `T-10` | Signed URL → object | Expired URL or swapped method/object key | No out-of-scope data returned |
| `T-11` | Cache/search | Revoked user queries cached/indexed copies | Complies with revocation policy, no unauthorized leaks |
| `T-12` | DB migration | Records missing owner/tenant or weird mapping values | Quarantined/denied |
| `T-13` | API → audit | Crash immediately after committing role change | Durable audit intent or rollback |
| `T-14` | Audit store | App identity tries editing/deleting stored events | Blocked/detected with evidence |
| `T-15` | PR → release | PR job tries reading production deploy secrets | Access denied |
| `T-16` | Image → production | Deploy tag pointing to unapproved digest | Admission/release gate rejects |
| `T-17` | Policy engine | Timeout during admin grant or export | Never fails open |
| `T-18` | Region failover | Switch to backup region holding stale policy | Opens no permissions; rollout halts or parity holds |
| `T-19` | Noisy neighbor | One tenant drives jobs up to quota | Other tenants keep allocated budgets |
| `T-20` | KMS / signer | Missing trust root or revoked key | Unverified signatures rejected |
| `T-21` | Network egress | Untrusted workload tries reaching metadata/control plane | Policy denies, properly audited |
| `T-22` | Audit privacy | Input contains synthetic token/PII | Logs contain no sensitive plaintext |

These are **test scenarios in authorized environments**, not instructions for attacking external systems. Use synthetic tenants, tokens, keys, and data; fault injection needs rollbacks, scope, and stop conditions.

### 12.2. Sequence for testing bypass prevention

You can use a structured verification pattern:

```text
for each sensitive_action in reviewed_scope:
    assert documented_enforcement_point_exists(sensitive_action)

    for each entry_path in [public_api, internal_api, worker, batch, admin]:
        if entry_path is applicable:
            assert unauthorized_request(entry_path).is_denied
            assert no_business_side_effect_occurs
            assert decision_is_observable_without_leaking_secrets

    if required_identity_or_policy_is_unavailable:
        assert no_unauthorized_privilege_is_granted
```

This is pseudocode describing criteria, not runnable test code. Tests must exercise **real paths**; blocking one endpoint does not prove remaining entry points are safe.

### 12.3. Crash windows must account for commit ordering

For sensitive operations involving DB and messaging:

```text
A. Before business DB commit
B. After business DB commit, before broker publish
C. Relay published, before marking delivered
D. Consumer verified, before DB transaction
E. Consumer wrote ledger/inbox but before commit
F. Consumer committed, before broker ACK
G. Two consumers process the same operation concurrently
H. Stale event arrives after a revoked state
```

Expectations depend on design, yet the universal invariant is **no unauthorized privileges, no duplicated business effects, and no falsely completed outcomes**. Test idempotency on **business keys**, not just event IDs.

### 12.4. PASS evidence must bind exact versions

A report recording `T-06 PASS` without environment/policy revisions has limited value. Record:

- Architecture revision and threat scenario.
- Artifact/build/image digests of tested APIs and workers.
- Relevant IAM, gateway, broker, and storage policy revisions.
- Environment, synthetic tenants, test fixtures, and command/spec IDs.
- Run results/conditions, date, owner, and reviewer.
- Conditions the test **did not** cover.
- Links to findings, release gates, and post-deploy monitoring plans.

Avoid pasting long logs directly into checklists; prefer links to protected artifacts and traceable metadata.

## 13. Practice exercise: multi-tenant SaaS boundary breach

### 13.1. Context

A training platform **LearnHub** serves tenants A, B, and C. Current design:

1. Client calls `POST /api/reports/export` with `tenant_id` and `course_ids`.
2. Gateway validates JWT, checking only that the token has scope `reports:read`.
3. Export API creates `job_id` using the tenant from the request body without reconciling against the principal.
4. Worker receives `{job_id, tenant_id}` and uses a DB service account holding read access across all tenants.
5. Export files go to a private bucket; the API issues signed URLs with a 48-hour TTL.
6. Export events log best-effort after job completion; on log sink timeout, the worker ignores errors.
7. An operational job can replay DLQs without re-verifying the sender.
8. Release CI for forked PRs runs on runners holding production deploy credentials.

The team claims the design passes because “JWTs are signed, the broker sits in a private subnet, buckets are non-public, and CI is automated.”

### 13.2. Learner tasks

- Identify at least **six assets** and **six trust boundaries**, including the **logical tenant–resource boundary**.
- Mark at least **eight FAIL or UNKNOWN items** in the checklists above.
- Write three **security invariants** before selecting technologies.
- Assign owners, priorities, enforcement points, and one negative test per high-risk finding.
- Propose fixes that do not needlessly disrupt public read operations.
- Issue separate **BLOCKED / CONDITIONAL / CLOSED** decisions for the design gate and production release gate.
- State a rollback option that does not reopen cross-tenant access paths.

### 13.3. Reference solution: assets and boundaries

| Asset | Relevant boundary | Why |
| --- | --- | --- |
| Course and student data | Client/API → tenant-aware DB | Resources scoped by tenant, owner, and role |
| User–tenant/course relationships | Identity → API; API → DB | Never treat body-supplied tenant as truth |
| Export jobs and filters | API → broker → worker | Messages can duplicate, lag, or spoof scope |
| Worker DB credentials | Worker → DB/KMS | DB permissions must fit task scope |
| Report files and signed URLs | Worker → object storage → client | Bearer URLs may be forwarded/used post-revocation |
| Export audits | Worker/API → audit store | Evidence needs durability, access controls, and retention |
| Secrets/deploy permissions | PR → runner → release | Untrusted code can impact production |
| DLQ replay operations | Operator → broker → consumer | Operational paths must also enforce authz and dedup |

**Special logical boundary:** tenants A and B sharing one DB do not merge into one permission domain; reads on A/B objects must still be decided per principal and resource.

### 13.4. Reference solution: security invariants

1. **Data export:** a principal only generates and receives reports containing resources they are authorized to read at policy-defined timing; no self-asserted request/message can alter tenant or filters post-authorization.
2. **Worker/storage:** each job uses only permissions needed for approved datasets and objects; duplicate/replayed messages produce no out-of-scope effects, and data never leaks to another tenant.
3. **Evidence and release:** all committed sensitive exports carry durable audit intents; untrusted PR code holds no access to production secrets or unapproved artifact deploys.

### 13.5. Reference solution: findings

| Finding | Assessment | Primary remediation | Negative evidence |
| --- | --- | --- | --- |
| `R-01` | Body `tenant_id` trusted to create jobs | API resolves tenant from authoritative principal/owner/resource | Cross-tenant exports denied pre-job |
| `R-02` | `reports:read` scope too coarse | Authorize by action/resource/course/tenant | Authorized-role user for another course denied |
| `R-03` | Worker uses DB account reading all tenants | Scope IAM/DB and look up authoritative job | Spoofed-tenant job reads zero data |
| `R-04` | Worker trusts message `tenant_id` | Producer identity, schema, idempotency, job lookup | Wrong-tenant message quarantined |
| `R-05` | 48-hour URL lacks risk analysis | Tighten TTL, object/method, proper revocation | Expired or out-of-scope URL denied |
| `R-06` | Best-effort audit logging can drop | Durable intent and relay/reconcile per contract | Crashes/log outages lose no mutation trails |
| `R-07` | DLQ replay lacks checks | Authorized replay, audit, and dedup/state checks | Old events create no unauthorized exports |
| `R-08` | PR runner holds deploy credentials | Separate untrusted builds and trusted releases | PR code cannot read credentials |
| `R-09` | Direct-origin backend untested | Network + workload identity + service authz | Spoofed headers and direct paths denied |
| `R-10` | Export quotas omitted | Per-tenant quotas, backpressure | Tenant A cannot starve tenant B |

Risk severity needs impact/reachability analysis; this example lacks enough facts to assign formal scores to every item.

### 13.6. Reference gate decisions

**Production release: BLOCKED** while R-01/R-02/R-03 enable unauthorized exports and CI holds unaddressed broad release credentials. Adjusting URLs or adding a WAF does not replace resource-level authorization.

**Design review: may be CONDITIONAL** if the team picks the right architecture, records owners, deadlines, and automated production-blocking gates for unbuilt controls. Never call that state “production secure.”

If a tenant lacks owner metadata or the policy service fails, **pause sensitive exports** in the affected scope without widening cross-tenant rights. Rollbacks must return to a version **verified free of BOLA paths**, never reverting to a legacy backend with weak authz just to boost availability.

## 14. Checklist outcome records and decision logic

### 14.1. Sample evidence register row

```yaml
# Illustrative record; replace with real IDs and data during reviews.
check_id: "AZ-08"
boundary_id: "TB-DATA-01"
asset_id: "AS-01"
invariant: "No cross-tenant or wrong-owner access"
state: "FAIL"
finding_id: "R-01"
scope:
  service: "learning-api"
  environment: "staging"
  architecture_revision: "eduflow-v2"
  policy_revision: "authz-v7-demo"
evidence:
  test: "cross_tenant_grade_read"
  result: "unexpected_allow"
  artifact_digest: "sha256:EXAMPLE_ONLY"
owner: "Course Team"
next_action: "Add resource authorization and run negative test"
release_gate: "BLOCKED_FOR_PRODUCTION"
```

Names and digests above are illustrative only and do not imply a test ran. If unrun, record `UNKNOWN / TO_VERIFY` rather than entering `PASS`.

### 14.2. Review-closure decision checklist

- [ ] **GATE-01.** Verifiable scope, architecture revision, DFD, assets, and boundary register exist.
- [ ] **GATE-02.** Testable invariants exist; each links to enforcement points and owners.
- [ ] **GATE-03.** Every key boundary records `PASS`/`FAIL`/`UNKNOWN`/`N/A` and evidence.
- [ ] **GATE-04.** No finding exceeds organizational blocker thresholds without remediation or policy-valid exception.
- [ ] **GATE-05.** Critical negative, bypass, fault, and concurrency tests passed at the relevant gate.
- [ ] **GATE-06.** Unknown evidence is never marked `PASS`; has owner, deadline, and continuation criteria.
- [ ] **GATE-07.** Risk acceptances hold proper authority, scope, residual risk, expiration, and re-evaluation triggers.
- [ ] **GATE-08.** Design gates are not confused with release/deploy approvals.
- [ ] **GATE-09.** Monitoring, audits, rollbacks, and stop conditions are handed off to operational owners.
- [ ] **GATE-10.** Re-review triggers exist for adding entry points or changing policies, tenant models, data flows, or trust sources.

### 14.3. Suggested decision logic

```text
function evaluate_secure_design(review):
    if scope_or_trust_boundaries_unknown:
        return BLOCKED("Insufficient knowledge of what is under review")

    if high_impact_unauthorized_allow_exists:
        return BLOCKED("Isolation/authorization invariant broken")

    if required_control_or_evidence_failed:
        return BLOCKED("Mandatory protection gate failed")

    if required_evidence_unknown_for_this_gate:
        return BLOCKED("Insufficient basis to approve current gate")

    if approved_deferred_conditions_exist:
        require(each_condition.has_owner_deadline_and_next_gate)
        return CONDITIONAL("Proceed only within approved scope")

    if approvals_complete_and_reopen_triggers_defined:
        return CLOSED("Criteria satisfied within scope/revision")

    return BLOCKED("Missing dossier or approvals")
```

This pseudocode does not replace organizational policy. Development may proceed under a `CONDITIONAL` design gate, provided missing evidence is enforced at later gates **before users/production face risk**.

### 14.4. Acknowledge limits; never claim absolutes

A `PASS` review does not prove a system is “unhackable.” It states only that **defined invariants within the reviewed scope and version** have supporting evidence. Later changes—like adding webhooks, storage providers, admin roles, or new APIs—can invalidate conclusions.

To prevent drift, reviews need **delta reviews** and drift monitoring rather than one-time sign-off and forgetting.

## 15. Common mistakes when marking isolation

| Misconception | Why insufficient | Proper check |
| --- | --- | --- |
| “Private VPC means internal services are trusted” | Compromised workloads or direct routes can exist | Authenticate services and enforce action/resource permissions |
| “Gateway authorized everything” | Workers, crons, batches, or direct-origin can bypass | Enforce at PEP for every side effect |
| “Valid JWT means valid resource access” | Tokens do not prove owner/tenant rights | Resource-level authorization |
| “Tenants in same DB form one trust domain” | Logical data boundaries still exist | Cross-tenant BOLA tests and DB permissions |
| “RLS removes need for app checks” | DB owners/session contexts can bypass | Verify DB roles, session contexts, and real policies |
| “TLS removes need for broker source validation” | Hop-by-hop TLS does not validate business events at consumers | Broker ACLs, producer identities, and business state |
| “Message has valid `job_id`, so worker proceeds” | Job may belong to wrong tenant or be revoked | Authoritative job lookup and revision checks |
| “Broad service account permissions are convenient” | One flaw impacts multiple tenants | Separate workload identities and narrow scopes |
| “Private bucket is enough” | Bearer signed URLs can be forwarded | TTL, scope, download authz, and revocation semantics |
| “Encryption solves data isolation” | Decrypted data still needs permissions | Authorization and key management |
| “Separate containers cannot affect each other” | Shared hosts/kernels/storage/credentials and quotas remain risky | Runtime policies, resource limits, secret isolation |
| “Logs mean full audit” | Collectors can fail or events lack durability | Durable intents, source–sink reconciliation |
| “200 test passed so permissions are right” | Lacks negative/bypass coverage | Cross-tenant, wrong-role, direct-origin tests |
| “Policy timeouts can allow for availability” | Opens access right when controls fail | Fail-safe for sensitive actions |
| “Merged PR means safe build” | Untrusted code/deps can touch release credentials | Trusted release workflows, artifact digests |
| “Signature checked so no replay protection needed” | Valid messages can be re-sent | Durable inbox/ledger/idempotency and revisions |
| “No alerts means no attacks” | Blind spots, lost logs, or missing signals | Telemetry coverage and freshness |
| “Exception means finding is fixed” | Risk acceptance is not remediation | Residual risk, owner, expiry, accurate status |

## 16. Quick summary sheet before architecture reviews

This table helps reviewers structure short meetings. It **does not replace the detailed items** above; every row links back to boundary registers and evidence.

| Group | Concluding question | Checklist items |
| --- | --- | --- |
| **Scope & DFD** | Are all key data paths, admin, async, and bypass routes drawn? | SC, TB |
| **Identity** | Are identities verified at point of use without trusting self-asserted headers/claims? | ID |
| **Authorization** | Is every `ALLOW` backed by valid principal–action–resource–context? | AZ |
| **Tenant isolation** | Do negative tests cover cross-tenant, same-tenant wrong-owner, and ownerless records? | AZ, DB, ST |
| **Network/runtime** | Is a compromised workload bounded in ingress/egress/secrets/privileges? | NW, RT |
| **Messaging** | Are producers authorized, consumers skeptical of payloads, and replays safe? | MQ |
| **Storage/copies** | Do caches, search, signed URLs, backups, exports, and replicas enforce equivalent protection? | DB, ST |
| **Secrets/build/control** | Are untrusted code/identities blocked from release keys or cloud admin? | SK, CI, CP |
| **Fail-safe** | When policy/ownership/signatures are missing, are rights withheld? | FS |
| **Audit/operations** | Does reliable evidence exist and are responders accountable on control loss? | OB |
| **Verification** | Are negative, bypass, fault, race, and failover tests bound to exact artifacts? | T-01..T-22 |
| **Decision** | Are findings, owners, residual risks, and release gates explicit? | GATE |

### 16.1. How to use it in a review meeting

1. System owner presents the latest **scope, assets, and DFD**.
2. Reviewers walk **each boundary capable of side effects**, not a checklist of installed security products.
3. At each boundary, ask **what must always hold**; pick relevant checklist IDs.
4. Retrieve evidence and run or schedule needed negative/fault tests.
5. For `FAIL`/`UNKNOWN` items, create concrete findings, owners, deadlines, and release gates.
6. Assess residual risks, independent defenses, and stop conditions.
7. Record `CLOSED`, `CONDITIONAL`, or `BLOCKED` strictly within scope.
8. Post-deploy, reconcile live policies/artifacts and trigger delta reviews when assumptions shift.

### 16.2. When must reviews reopen?

- Adding APIs, event producers, webhooks, partners, or workers capable of new side effects.
- Changing identity models, tokens, role hierarchies, or policy sources.
- Adding tenants/regions, migrating databases, caches, object storage, or new data processing.
- Expanding IAM permissions, opening network/egress, enabling runtime plugins, changing CI release workflows.
- Changing signing/rotation mechanisms, dependency sources, or trust roots.
- Removing security controls, enabling new fallbacks, or discovering bypasses.
- Experiencing cross-tenant incidents, leaked credentials, audit tampering, or invariant-breaking policy drift.
- Expiring exceptions or failing compensating controls.

If narrow impact can be proven, run a **delta review**; otherwise, re-evaluate broadly rather than citing stale approvals.

## 17. Self-assessment exercises

**Q1 — Is a dedicated namespace enough to protect tenant data?**  
No. Namespaces provide one layer of runtime/network isolation under specific conditions, but do not replace owner/tenant checks in APIs and databases. Verify effective permissions across service accounts, caches, and object storage.

**Q2 — If a JWT contains `tenant=A`, can the API trust `tenant=B` passed by the client?**  
Never blindly. The API must verify the principal’s rights against authoritative resources and tenants, denying out-of-scope requests; never treat a single claim as full resource authorization.

**Q3 — Do a private broker and mTLS prevent duplicate event delivery?**  
No. They primarily secure transport/identities within configuration bounds. Consumer idempotency and state machines are still needed to prevent duplicate effects or stale events overwriting newer state.

**Q4 — Does passing a cross-tenant test in staging authorize production release when production IAM differs?**  
Insufficient. Evidence applies only to the tested scope/artifact/policy; verify the target environment or hold the release gate.

**Q5 — If the central audit store fails while the outbox committed, can the business operation complete?**  
Depends on business contracts and policies. If audit intent is durable at the source in the same transaction and policy permits delayed relay, continuing within bounds may be acceptable; monitor backlogs and never claim the sink received it. If sink confirmation is mandatory pre-action, enforce the matching design and gate.

**Q6 — Can a risk-accepted finding be marked `FIXED`?**  
No. Risk acceptance records who assumes remaining risk within scope/duration; it does not prove the root cause was remediated.

## Conclusion

The **Trust Boundary and Isolation Checklist** turns secure design principles into verifiable questions on real systems. Sound protection is not merely having private networks, JWTs, mTLS, Kubernetes namespaces, or encryption, but **identifying accurately where data and privileges cross trust domains, binding every decision to principal–action–resource–context, bounding privileges and blast radius, handling missing evidence protectively, and testing unauthorized paths**. For every boundary, record **assets, assumptions, invariants, enforcement points, evidence, owners, and status**; every critical `UNKNOWN` needs a verification plan, and every threshold-exceeding `FAIL` must block its corresponding gate. Only by reviewing APIs, tenants, brokers, workers, databases, storage, CI/CD, and control planes together does engineering gain an empirical basis to shrink attack surfaces and preserve defense in depth before deployment.
