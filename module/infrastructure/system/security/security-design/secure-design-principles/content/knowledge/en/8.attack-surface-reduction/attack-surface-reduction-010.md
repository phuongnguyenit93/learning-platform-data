# Verifying the Attack Surface After Changes

## Learning Objectives

After this lesson, you can:

1. Explain why a small change in code, configuration, infrastructure, or integrations can expand the **attack surface** beyond the intended feature scope.
2. Establish a **baseline** and check **deltas** before and after changes across entry points, data flows, identities, privileges, and dependencies.
3. Identify new or shifted **trust boundaries** and assess opportunities to bypass authentication, authorization, and data controls.
4. Build a verification plan covering config checks, multi-vantage runtime checks, negative permission tests, and side-effect inspection.
5. Embed verification evidence into review, deployment, and post-release monitoring workflows; handle detected drift or incomplete rollbacks.

## 1. What Can a Feature Change Open Up?

The **attack surface** is the set of points where external actors or compromised components can interact with the system, data, or privileges. It encompasses far more than public URLs: internal APIs, network listeners, webhooks, workers, service accounts, cloud permissions, file stores, dependencies, admin interfaces, and configuration mechanisms are all part of the attack surface.

Suppose a team builds an **export orders to CSV** feature. The change appears to add just an "Export Report" button in the UI, yet behind it, the team may have:

- Added `POST /api/exports` and `GET /api/exports/{id}`.
- Added a worker reading multi-tenant data and a job queue.
- Granted the worker DB read rights, object storage write rights, and download URL generation rights.
- Exposed a new callback/webhook endpoint to receive completion signals from a third-party service.
- Enabled `DEBUG_EXPORT=true` for diagnostics.
- Modified ingress or security groups so a background service becomes externally callable.
- Bundled a CSV library and cloud SDK into the container image.

Even if the business logic works correctly, each change above can open new access paths. A worker accidentally holding read access across all tenants creates a vastly different **blast radius** than an endpoint returning only the current user's report.

Therefore, the post-change review question is not simply **"does the new feature work?"** but:

> **"After this change, who can reach which components, perform which actions, with what data and privileges, via paths that did not exist before?"**

Within the secure design principles module, this verification connects **secure defaults**, **least privilege**, **defense in depth**, and **fail-secure error handling**: expose only required capabilities, maintain independent controls at each boundary, and reject sensitive actions whenever authorization cannot be proven.

## 2. When Must the Attack Surface Be Re-Verified?

Do not inspect the attack surface only on major feature launches. The following changes typically warrant verification:

| Change Category | Examples | What Could Accidentally Open |
|---|---|---|
| **APIs and features** | Adding endpoints, changing methods, toggling feature flags, adding upload/export | Missing route authz, bulk data export, debug interface |
| **Deployment and network** | Adding LoadBalancer, Ingress, NodePort, DNS, security groups, proxies | Internal listener becomes public, path bypasses gateway |
| **Identity and IAM** | Editing service accounts, policies, roles, secrets, trust relationships | Cross-tenant reads, admin privileges, external identities able to assume role |
| **Data** | Adding tables, search indices, caches, object storage, report copies | Sensitive data appears somewhere lacking equivalent access policy |
| **External links** | Adding webhooks, SaaS connectors, egress to partner APIs | Forged inputs, sending data to uncontrolled destinations |
| **Software and runtime** | Upgrading frameworks, adding plugins/dependencies, swapping base images | New default routes/daemons enabled, dependency vulnerabilities |
| **Management and observability** | Adding dashboards, health/metrics, profilers, remote debugging | Config secrets leaked, ops data exposed, control ports open |
| **Recovery or rollback** | Restoring snapshots, region failover, rolling back Helm/IaC | Old configs reopen retired endpoints, revoked permissions, or unwanted listeners |

Changes meant to **shrink** the attack surface also need verification: removing an ingress rule does not guarantee the listener stopped; hiding a UI button does not remove the API; changing an IAM role does not necessarily revoke already-issued tokens/sessions.

### Scope Reviews by Flow, Not Just Edited Files

If a PR touches only a router file yet introduces a data-export endpoint, review scope must still cover **the execution service, database, queue, file store, and download permissions**. Conversely, a PR changing zero app code while switching a `Service` from `ClusterIP` to `LoadBalancer` may be the most consequential security change of the release.

## 3. Establishing a Comparable Baseline

A baseline is an evidence-backed description of capabilities existing **before** the change. Track **version, environment, and timestamp** of the baseline; never compare stale staging configs against new production and attribute the whole diff to the update.

### 3.1. Seven Categories to Record

| Category | Key Attributes | Evidence Sources |
|---|---|---|
| **HTTP/RPC entry points** | Host, path, method, API version, allowed callers, handler | Runtime router, API spec, gateway/ingress |
| **Listeners and network paths** | Protocol, bind IP, port, allowed sources/destinations, public/private | Processes, sockets, Services, firewalls, security groups, load balancers |
| **Identities and permissions** | Principal/workload identity, role, action, resource, conditions, lifetime | IAM policies, service accounts, DB roles, secret manager |
| **Data and copies** | Data class, storage location, tenant scope, access policy, retention | Data diagrams, DB, cache, buckets, search index, exports |
| **Integration flows** | Source/destination, direction, protocol, authn, signatures, egress | Webhook config, queues/brokers, proxies, DNS |
| **Software components** | Artifacts, dependencies, plugins, daemons, images, runtime privileges | SBOM/dependency catalog, manifests/images, and runtime |
| **Management points** | Dashboards, consoles, debug, metrics, ops channels, owners | App config, control plane, access policies, audit |

In the inventory, an endpoint may keep the same path while **changing access privileges**; that is still an attack surface change. Likewise, port `443` stays open as before, yet a new host/path can route to a backend holding sensitive data.

### 3.2. Add Risk Context, Not Just Port Counts

For each item, record:

1. **Assets and data classification:** Public, internal, personal, trade secret, or critical operational privilege.
2. **Callers:** Internet, partners, logged-in users, co-located workloads, administrators.
3. **Trust boundaries:** Which domain data/authority leaves and enters; who verifies provenance.
4. **Control points:** Which layer enforces authentication, authorization, rate limits, content validation, and auditing.
5. **Owner and rationale:** Which team owns it and whether the purpose remains valid.
6. **Permitted status:** Open, restricted, internal-only, disabled, or approved exception.

Endpoint counts dropping from 50 to 45 **do not prove risk fell** if one new endpoint reads all data unchecked.

## 4. Comparing Before and After via Data Flow Diagrams

An effective review starts with **before** and **after** views of the same business flow.

For example, before the change, Order API queried the DB and returned single-order responses. After adding CSV export, the new flow might be:

```mermaid
flowchart LR
    U["Internet user"] -->|"HTTPS"| G["Gateway"]
    G --> A["Order API"]
    A -->|"Tenant-scoped query"| D[("Order DB")]
    A -->|"New export job"| Q[("New queue")]
    Q --> W["New report worker"]
    W -->|"Read data"| D
    W -->|"Write CSV"| S[("New object storage")]
    A -->|"Create controlled link"| S
    P["New webhook/partner"] -. "If added" .-> A
```

**Trust boundaries to re-mark:**

- **Client → Gateway → API:** The export endpoint must authenticate and authorize `reports:export` on the exact tenant/resource; UI is never proof of permission.
- **API → Queue → Worker:** A queue message containing `tenantId` does not prove caller authorization. The worker must verify message source, schema, scope, and execution conditions per architecture.
- **Worker → DB:** What permissions does the worker's service account hold? If it uses an admin account or bypasses RLS, a worker flaw can read across tenants.
- **Worker → Storage:** The CSV file is a **data copy**; private policies, retention TTL, read authorization, and revocation must be designed explicitly.
- **Webhook → API:** If an endpoint was added, verify source and anti-replay per the selected protocol; never infer validity from obscure paths.

Changes can open **bypass paths**: the main API enforces checks properly, while the worker or file-download endpoint lacks equivalent enforcement. Comparing the entire data path exposes these gaps.

### Sample Delta List

| Subject | Before Change | After Change | Initial Assessment |
|---|---|---|---|
| Public routes | Single-order read by ID only | Added `POST /exports` | Needs authn, tenant-scoped authz, and resource limits |
| Background components | No report worker | Worker consuming queue messages | Needs dedicated identity and job context verification |
| IAM | Order API only reads/writes needed DB tables | Worker has `storage:write` | Check bucket/prefix scope, sharing rights, and revocation |
| Data | DB only | CSV copies in object storage | Check read permissions, TTL, auditing, secure deletion |
| Egress | API calls DB/queue | Worker calls storage and possibly partners | Needs destination allowlist, block unneeded connections |
| Management points | No export debug | Added temporary debug flag | Must not be enabled by default in production |

A delta list is useful only when it pinpoints **new subjects, security impacts, accountable owners, and required verification evidence**.

## 5. Post-Change Verification Workflow

### Step 1 — Pinpoint the Exact Change and Baseline

Record commit/image tag, IaC revision, namespace/environment, timestamp, feature flags, and test data types. Gather the baseline from intended config and pre-deploy runtime, or from the last known-good deploy.

Never treat an outdated architecture diagram as sole truth: live config often drifts across hotfixes.

### Step 2 — Find Every Attack Surface Delta

Compare at minimum:

- **Routes/APIs:** Paths, methods, hosts, handlers, WebSocket/RPC, API docs, upload/download, admin, debug, and webhooks.
- **Network:** Listeners, bind IPs, published ports, ingress/egress, security groups, network policies, DNS, load balancers.
- **Identity/permissions:** IAM, DB accounts, service accounts, secret access, trust relationships, and admin roles.
- **Data movement:** Tables, queues, caches, search indices, buckets, CDNs, exported files/copies, outbound data streams.
- **Runtime/dependencies:** Images, frameworks, plugins/daemons, new dependencies, endpoints or defaults changed during upgrades.

Do not overlook **removed capabilities**. If a PR deletes an endpoint while runtime still registers the route on lingering old instances, the post-deploy state fails requirements.

### Step 3 — Rank Risks by Change

A simple triage heuristic:

| Priority Tier | Signals | Review Action |
|---|---|---|
| **High** | New public entry point; broad IAM rights; sensitive data copied; new admin path | Architecture and privilege review; negative tests and runtime proof pre-release |
| **Medium** | New internal endpoint; added queue/worker; dependency parsing untrusted input | Check boundaries, config, permissions, bypass paths, and failure modes |
| **Conditionally Low** | Static content edits with zero permission, route, or data changes | Verify no surprise impact on configuration or execution |

These tiers are **screening rules**, not a substitute for formal threat modeling. An internal change can still be high-risk if it touches signing keys, privileged accounts, or highly sensitive data.

### Step 4 — Confirm Architectural Decisions

For each delta, answer:

- Which business goal justifies this new capability? Is a lower-privilege or fewer-entry-point option viable?
- Who can call it, from which network zone, and with what permissions? Are identity sources trustworthy?
- If the gateway, policy engine, secret manager, or worker fails, is the action **denied safely (fail secure)**?
- Which layer limits blast radius if another layer is misconfigured? Are their trust sources independent?
- Which tests, runtime checks, or automated policies verify this?
- On rollback, are all new capabilities and permissions fully revoked?

### Step 5 — Execute Tests and Store Evidence

Test from **attack-relevant perspectives**, not just developer laptops. Use synthetic data and authorized identities in isolated environments, then verify production runtime using safe inspection checks.

### Step 6 — Reconcile Live State Post-Deploy

After rollout, collect running state: routers, listeners, network/IAM policies, service accounts, bucket policies, jobs, feature flags, and data download paths. Compare against the approved target state. If drift appears, execute risk-matched remediation: fix, disable feature, or rollback.

## 6. Automating Delta Detection in CI/CD

Pipelines can extract a **normalized snapshot** of key capabilities from manifests, API specs, IAM, and runtime inspectors. Comparing two snapshots lets reviewers focus immediately on what shifted.

Illustrative normalized JSON snapshot (example data only, not a standard Kubernetes/IAM schema):

```json
{
  "version": "after-change",
  "entries": [
    {
      "kind": "http_route",
      "id": "orders.example.test:POST:/v1/exports",
      "exposure": "public",
      "principal": "authenticated_user",
      "capability": "export_orders"
    },
    {
      "kind": "iam_permission",
      "id": "report-worker:object-store:write:reports-private",
      "exposure": "internal",
      "principal": "report-worker",
      "capability": "write_report"
    }
  ]
}
```

Each entry needs enough fields to distinguish host, method, route, or action/resource; avoid matching only `/exports` since two hosts can have different policies. If an IAM right changes from a specific bucket to `*`, normalization must preserve scope to flag the expansion.

### Python Example: Comparing Two Snapshots

```python
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SurfaceEntry:
    kind: str
    entry_id: str
    exposure: str
    principal: str
    capability: str


def compare_surface(
    before: Iterable[SurfaceEntry],
    after: Iterable[SurfaceEntry],
) -> tuple[set[SurfaceEntry], set[SurfaceEntry]]:
    before_set = set(before)
    after_set = set(after)
    return after_set - before_set, before_set - after_set


def needs_security_review(entry: SurfaceEntry) -> bool:
    # Screening heuristic, not a safety conclusion.
    return (
        entry.exposure == "public"
        or entry.kind in {"iam_permission", "webhook", "admin_endpoint"}
        or entry.capability in {"export_orders", "read_secret", "grant_role"}
    )


before = {
    SurfaceEntry(
        "http_route",
        "orders.example.test:GET:/v1/orders/{id}",
        "public",
        "authenticated_user",
        "read_own_order",
    ),
}

after = before | {
    SurfaceEntry(
        "http_route",
        "orders.example.test:POST:/v1/exports",
        "public",
        "authenticated_user",
        "export_orders",
    ),
    SurfaceEntry(
        "iam_permission",
        "report-worker:object-store:write:reports-private",
        "internal",
        "report-worker",
        "write_report",
    ),
}

added, removed = compare_surface(before, after)
assert len(added) == 2
assert len(removed) == 0
assert any(needs_security_review(item) for item in added)
```

An entry changing attributes—say `exposure: internal` shifting to `public`—shows up as **old entry removed and new entry added**. Reviewers should correlate by ID and analyze it as an **exposure escalation**, not two unrelated resources.

This snippet **does not read Kubernetes, discover all resource types, or verify real permissions**. Output quality depends on snapshot exporters, normalization, and included resource kinds. Test collectors so new resource types are not missed; changes hard to model still require manual review.

### Never Treat "Zero Delta" as Sufficient Proof

Zero detected diff can happen because:

1. Snapshots exclude webhooks, IAM conditions, object policies, or dynamically registered routes.
2. Tools inspect manifests while live controls were edited manually.
3. The same URL kept its path while the handler changed to return far more data.
4. A service upgrade turned on a default endpoint unrecognized by the tool.
5. Accounts/secrets leaked or permissions were granted outside the deploy pipeline.

**Diffs guide where to inspect deeply**; they never replace trust boundary analysis, business impact review, and runtime checks.

## 7. Multi-Layer and Multi-Vantage Verification

### 7.1. Design and Config Checks

Review router code, API specs, IaC, ingress, network policies, security groups, IAM, secret managers, bucket policies, pipelines, and SDK configs. The goal is confirming **which controls are intended to operate**.

At this layer, distinguish:

- **Endpoint unregistered:** No handler exists in the app.
- **Endpoint blocked at gateway:** Backend might still be callable internally.
- **Endpoint retained with authz:** Capability exists and needs action/resource permission tests.
- **Port non-public:** Listener may still serve internal networks, needing identity and connection controls.

### 7.2. Runtime Checks

Post-change, verify what is actually running: registered routes, listening IPs/ports, instance versions, egress, active accounts, bucket ACLs/policies, and created objects. Pay special attention to **rolling/partial rollouts**: old and new instances can expose differing endpoint sets.

A `404` from a public gateway does not prove the backend removed the endpoint. Likewise, finding no open port from one external probe does not prove it is closed on another subnet or over IPv6.

### 7.3. Connectivity Checks From Multiple Zones

| Test Vantage Point | What to Prove |
|---|---|
| Internet via published domain | Only approved public routes are reachable; admin/debug endpoints unexposed |
| Same-network/namespace workload | Cannot bypass gateway to access data or out-of-scope actions |
| Unauthorized-zone workload | Network boundaries deny unapproved connections |
| Properly privileged service identity | Valid business paths work with least privilege |
| Authorized operational channel | Needed monitoring/break-glass tools remain accessible and audited |
| Cross-tenant or unprivileged user | APIs, workers, and artifacts return no data and create no unauthorized side effects |

Pair **negative tests** (denied access) with **positive tests** (valid access still succeeds). Accidentally blocking health checks, DNS, or secret managers can raise operational risk even as open port counts drop.

### 7.4. Data and Side-Effect Checks

For data-creating or state-mutating features, checking HTTP status codes is insufficient. Verify whether unauthorized requests spawned jobs, queue messages, database rows, export files, temp signed URLs, or shared permissions.

If `POST /exports` returns `403` after the API already enqueued a job for the worker, **a security invariant has been violated**.

### 7.5. Testing Failures in Protective Layers

After adding a new path, actively simulate timeouts/outages of authorization services, secret managers, webhook verifiers, or policy engines in test environments. Sensitive actions must **reject or halt safely**, never auto-allowing when a dependency fails. Also check state after recovery and worker retries.

## 8. Post-Change Test Matrix

For the CSV export addition example, a minimal suite could include:

| ID | Scenario | Expected Result & Evidence |
|---|---|---|
| A01 | New endpoint called by authorized user, valid tenant | Creates job/file in scope, valid response; complete audit |
| A02 | Missing or invalid token calls `POST /exports` | Denied; zero DB/queue/storage side effects |
| A03 | Tenant A requests export of Tenant B data | Denied at API and worker/storage paths; zero Tenant B data |
| A04 | Same-tenant user lacking `reports:export` permission | Denied despite valid token and tenant |
| A05 | Direct call to internal API bypassing gateway | API still authenticates/authorizes; network policy allows only approved sources |
| A06 | Policy service times out or returns malformed decision | Never defaults to `allow`; spawns no job; logs observable error |
| A07 | Worker receives forged, un-scoped, or replayed message | Rejected/re-verified per policy; returns nothing to wrong user |
| A08 | Worker has a query bug or loses tenant context | Data layer blocks cross-tenant reads; verified against real DB account |
| A09 | Partial storage upload error or wrong ACL | Publishes no file; incomplete content never public |
| A10 | Unauthorized user tries reading CSV or expired URL | Cannot download, even knowing object key |
| A11 | Probe new listeners/debug from Internet and internal network | Only allowlisted paths respond |
| A12 | Worker IAM tries reading out-of-scope secrets/buckets | Denied by real effective permission policies |
| A13 | Debug flag unset or set to invalid value | Debug endpoint never appears in production |
| A14 | Redeploy or rollback to prior version | No leftover disallowed routes, permissions, policies, public buckets, or stale jobs |

**Expectations must match the chosen architecture.** For instance, systems may check authorization at job creation, execution, and/or download URL issuance. Tests must reflect revocation policies between those moments; never assume a single check at job creation suffices for every data type.

### Evidence to Capture per Case

```text
TEST_ID: A03
CHANGE_ID: release-orders-export-v2
ENVIRONMENT: staging / synthetic data
BASELINE: prior version, Tenants A and B have isolated data
SECURITY_INVARIANT: User A cannot export Tenant B data
ENTRY_POINT: POST /v1/exports
IDENTITY: user-a in tenant-a, lacks rights on tenant-b
EXPECTED: request denied, zero jobs/files/URLs for tenant-b
OBSERVED: <fill after run>
EVIDENCE: <test output, DB/queue/storage checks, sanitized traces>
RESULT: <PASS/FAIL>
OWNER: <accountable owner>
```

Never mark `PASS` without running the test and inspecting evidence. Avoid attaching live tokens, credentials, customer data, or sensitive access URLs to reports.

## 9. Embedding Checks Into CI/CD and Release Workflows

A workflow can be structured as gates:

| Stage | Activities | Gate Criteria |
|---|---|---|
| **Pre-merge** | Review API/IaC/IAM/dependency deltas; update data flow diagrams and permission checks | New capabilities have owners, rationale, least privilege, and planned tests |
| **Build** | Lint/config checks, secret scanning, dependency/IaC policy checks, code-level authz tests | Zero release-blocking flaws; exceptions justified and approved |
| **Staging** | Integration tests, network tests, cross-tenant, worker, storage, controlled fault injection | Security invariants and valid features all pass |
| **Pre-production** | Approve high-exposure deltas, verify rollout and rollback plans | Accountable owner and test evidence present |
| **Immediately post-rollout** | Compare runtime routes/listeners/IAM/storage/policies against approved catalog | No unexpected expansion; discrepancies triaged |
| **In operations** | Monitor drift, new endpoints/roles, public configs, out-of-band changes | Alerts, risk triage, owners, and remediation SLAs exist |

### Sample Pull-Request Review Triggers

Flag a change for security review whenever at least one condition hits:

- New public API or webhook; changes to admin/debug paths.
- Expanded IAM role/trust policy; new readers added to secrets or credentials.
- Switching `ClusterIP` to `NodePort`/`LoadBalancer`, adding ingress, opening CIDRs or admin ports.
- Sensitive data copied to caches, queues, search indices, exports, or external services.
- Dependencies parsing untrusted input added, or platform upgrades changing security defaults.
- Removing/bypassing authn, authz, rate-limiting, audit middleware, or changing fallback behavior.

Automated triggers prevent missed reviews, yet **never auto-approve** a change just because it cleared scanners. Changes crossing thresholds need expert review of business context and trust boundaries.

### Detecting Post-Deploy Drift

When someone edits a security group directly during an incident, Git manifests no longer match effective permissions. Periodically inspect live running state against the approved catalog. Valid emergency changes need an owner, rationale, expiry, and path back to desired state.

Rolling back application code **does not automatically revoke** IAM permissions, DNS, bucket policies, issued tokens, or leftover export files. Rollback plans must cover off-artifact resources too.

## 10. Trade-Off Analysis: Shrinking Surface While Staying Operable

| Choice | Benefit | Cost / Risk | Handling |
|---|---|---|---|
| Do not expose DB/queue to Internet | Shrinks touchpoints and unauthorized access | Ops tools cannot connect directly | Use restricted management channel, separate identities, and audit |
| Default-deny egress | Limits compromised workers exfiltrating data | Can break DNS/partner APIs/needed telemetry | Declare destination allowlists and test real connectivity needs |
| Disable debug & test-export APIs | Removes redundant sensitive access paths | Harder incident debugging | Maintain safe logs/metrics/traces and controlled debug channels |
| Scope IAM by bucket/prefix | Shrinks blast radius on worker compromise | Granular permission maintenance as features grow | Bind rights to workload/resource; review deltas per change |
| Mandate cross-tenant checks on exports | Prevents multi-customer data leaks | Extra testing and query overhead | Use unified policy layer, data isolation, and regression tests |
| Block release on unclear risky deltas | Prevents unreviewed entry points | Can slow rollouts | Define risk tiers, review SLAs, and owner-backed exception process |

Not every change that **increases entry point count** is wrong. A new endpoint can serve a legitimate need. What must be proven is that the entry point has **a clear purpose, least privilege, tested boundaries, and accepted residual risk**.

## 11. Common Mistakes

**Comparing port counts alone.** Port `443` can gain risky routes and methods without changing port counts. Check hosts, paths, methods, actions, and data.

**Scanning only from outside.** Gateway blocks public routes while cluster Pods can still call the backend directly. Verify internal paths and service identities.

**Looking only at code diffs.** IAM and bucket policies modified directly outside Git can grant wide access; verify runtime independently.

**Using deleted-item count as the sole security KPI.** Deleting five low-risk endpoints while opening read access to all secrets makes the system worse.

**Assuming UI-disabled features are removed.** Backends, workers, or config flags may keep running. Check real routes and side effects.

**Testing only happy-path requests.** Successful CSV export for a valid user does not prove others cannot spawn jobs or read files. Negative tests and post-error state checks are mandatory for sensitive data.

**Trusting intended configs without runtime checks.** CNIs ignoring NetworkPolicy, stale instances still in load balancers, or manual firewall edits create major gaps.

**Forgetting copied data.** Exports, caches, queues, logs, and search indices can hold sensitive copies under different access controls and lifetimes than the primary DB.

**Incomplete rollbacks.** App reverts to an earlier build while new tokens, webhooks, DNS, or public buckets linger. Rollbacks need an off-app resource checklist.

## 12. Hands-On Exercise: Adding a Partner File Import Feature

A SaaS team adds partner CSV uploads to update product catalogs. Proposed changes:

1. Add `POST /integrations/catalog/import` accepting files from the Internet.
2. Add a webhook callback notifying the partner upon completion.
3. Grant the worker access to a staging bucket and multi-tenant database.
4. Open egress to a third-party file-scanning service.
5. Enable `/debug/imports` in production for ops support.
6. Grant IAM `s3:*` across all buckets because the exact worker permissions are unclear.

### Task

Identify at least six deltas, each delta's trust boundary, security requirements, and verification tests. Then propose how to reduce the attack surface while still delivering the import flow.

### Analysis Hints

| Delta | Improvement Decision | Verification Check |
|---|---|---|
| New public upload endpoint | Authenticate partner, authorize tenant, cap file type/size and rate; harden parser | Send wrong format/oversized/wrong tenant, verify zero data updates |
| Webhook callback | Verify permitted destination, bind payload and context, omit unneeded sensitive data | Fake/unapproved destinations receive nothing; retries send accurate notices |
| Worker DB access | Assign dedicated identity and scoped read/write rights; enforce tenant context | Worker cannot read/write other tenants, even on forged messages |
| Staging bucket | Private by default, appropriate encryption, scoped permissions and retention; no long-lived public URLs | Test read from unauthorized identity; verify TTL/cleanup on error |
| Egress to third party | Permit only business-required destinations; review outbound data and vendor handling | Test off-list egress is blocked; confirm logs omit secrets |
| Debug endpoint | Do not register in production or replace with protected ops channel | Check runtime route table and probe from Internet/internal |
| IAM `s3:*` | Replace with specific bucket/prefix actions; separate read, write, delete where suitable | Use workload identity to test out-of-scope actions and confirm denial |

Beyond per-item tests, test **cross-boundary chains**: partner uploads file → API authenticates → worker receives job → validates and updates exact tenant → stores/cleans temp file → sends callback to right destination. This catches bypass paths missed by single-endpoint scans.

## 13. Post-Review Decision Record Template

A change record can follow this structure:

> **Change Review — Import Catalog**
>
> **Baseline:** Prior release accepted no direct partner uploads; worker processed internal events only.
>
> **Goal:** Allow authorized partners to import product catalogs per tenant.
>
> **Deltas needing approval:** Public upload endpoint, callback flow, worker privileges, staging bucket, and third-party egress.
>
> **Decision:** Deploy only authenticated, size-bounded upload endpoint; split workload identity, scope bucket/prefix rights; disable debug in production; validate file content prior to updating data.
>
> **Failure controls:** Authn/authz failures, file check failures, or scope failures prevent job execution; temp artifacts stay unpublished; business-aligned retries and idempotency enforced.
>
> **Pre-release evidence:** API/IAM/network diffs, cross-tenant permission tests, invalid-file tests, private bucket verification, egress and runtime route checks.
>
> **Residual risk:** Partner file-scanning service unavailability, potential parser flaws, post-deploy runtime misconfig; owners assigned and scope bounded.
>
> **Post-check and rollback:** Collect runtime snapshot post-rollout; on rollback, remove endpoints/routes, IAM rights, outbound rules, unneeded tokens/secrets, and temp objects per policy.

This is a review content example, not proof a system was tested. When applied, attach actual test outcomes, owners, and verification timestamps to each item.

## 14. Post-Change Attack Surface Verification Checklist

Before accepting an architectural or deployment change:

- [ ] Identified baseline with matching environment/version and change scope.
- [ ] Diffed APIs, hosts/paths/methods, listeners, ingress/egress, IPs/ports, and DNS before/after.
- [ ] Checked changes to identities, IAM, DB accounts, secret access, trust policies, and privilege-granting paths.
- [ ] Located new data copies across queues, caches, search indices, storage, CDNs, logs, or exports.
- [ ] Reviewed dependencies/images/plugins and security defaults that could shift upon upgrade.
- [ ] Every key delta has a purpose, owner, risk tier, and trust boundary.
- [ ] New entry points restrict to only needed sources/identities, methods, actions, and resources.
- [ ] Checked internal paths that could bypass gateways, middleware, or resource authorization.
- [ ] Executed negative tests for unauthenticated access, missing permissions, wrong tenant, malformed input, and dependency timeouts.
- [ ] Verified DB/queue/storage, file, and URL side effects—not just HTTP status codes.
- [ ] Stripped/disabled redundant capabilities at source; missing or bad config never auto-opens sensitive features.
- [ ] Verified runtime state from appropriate network zones and identities, including multi-instance rollouts.
- [ ] Essential features still work; auditing, monitoring, and recovery mechanisms were not accidentally disabled.
- [ ] Retained diff evidence, test outcomes, reviewers, and residual risk sign-offs.
- [ ] Rollback plan covers permissions, network, tokens, buckets, jobs, and created data copies.
- [ ] Post-release checks and configuration drift detection are in place.

**Key Takeaway:** The attack surface is a state that **evolves alongside the system**. Post-change verification must prove **which entry points and permissions appeared, which paths might bypass trust boundaries, and which controls hold at runtime**. An intentional delta—scoped in privilege, tested on both valid and invalid paths, and backed by post-deploy evidence—is the foundation for shipping changes to production more safely.
