# Micro-perimeter

## 1. What is a micro-perimeter?

A **micro-perimeter** is a small-scope protective boundary around a resource or a group of related resources. At that boundary, the system controls which principals may access it, which actions may be performed, and which conditions must be satisfied.

In this lesson, a resource can be an API, service, workload, database, or group of components sharing protection requirements. Micro-perimeter is a way of organizing control boundaries; it is not the name of a specific protocol or product.

This approach aligns with Zero Trust principles focusing on protecting resources and granting no implicit trust solely from network location. A connection arriving from the internal network still needs evaluation against corresponding access permissions. [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final).

For example, an application has a document service, a search service, and an identity administration service. A user being allowed to access the document service does not mean that user may connect directly to the database or call the identity administration API.

The goal of a micro-perimeter is to narrow what a single grant permits and limit unnecessary access paths between resources. If one component experiences an incident or compromise, remaining boundaries can limit spread to other components.

## 2. From one large perimeter to resource-oriented boundaries

A model built primarily around a network perimeter can create the assumption that once inside the internal network, users or hosts are permitted to reach many internal resources.

```text
Model with broad internal zone:

User → Network gateway → Internal zone
                           ├── Document service
                           ├── Identity administration service
                           └── Database
```

If too many internal connections are permitted by default, a compromised account or workload can serve as a launchpad for reaching other resources. Moving from one compromised point to another is commonly called **lateral movement**.

With micro-perimeters, each required access path is defined more explicitly:

```text
User → Document control point → Document service
                                       ↓
                         Separate permissions to document data

Administrator → Admin control point → Identity service

Search worker → Indexing API control point → Document service
```

The diagram only illustrates logical boundaries. Control points can be implemented using diverse components; not every resource requires its own dedicated network appliance.

A small boundary also does not create unconditional trust for everything inside it. If multiple components are grouped inside one micro-perimeter, clearly understand the permissions and flows remaining between them. Putting the whole application and all data into one zone and merely renaming it a micro-perimeter does not shrink effective access scope.

## 3. Distinguishing closely related concepts

| Concept | Focus | Relationship to micro-perimeter |
|---|---|---|
| Network segmentation | Dividing network into zones and controlling flows between zones | Can create one boundary layer, yet does not fully describe permissions on business objects |
| Micro-segmentation | Controlling flows at smaller scope, such as workloads or workload groups | Can help form micro-perimeters around resources |
| Authentication | Verifying principal or identification evidence | Supplies identity for evaluating access at the boundary |
| Authorization | Deciding which actions are permitted on a resource | Defines specific permissions enforced at the boundary |
| Micro-perimeter | Protective scope around a resource and its access paths | Combines checkpoint placement with policies and permission limits |
| Tenant data boundary | Data boundary between tenants | Must be protected even when multiple tenants share one service inside the same micro-perimeter |

For example, a firewall permits the search service to connect to the document service's API port. That rule does not answer which tenant's documents the search service may read, which endpoints it may call, or whether it may edit documents. Those decisions require identity and authorization controls at a layer that understands request semantics.

Conversely, permission checks inside an application do not automatically secure administrative ports or database connection paths. Network controls and IAM controls complement rather than fully replace each other.

## 4. What must a micro-perimeter define?

### 4.1. Protected resources

Know precisely what the boundary surrounds: document-reading APIs, export features, admin ports, or storage repositories. One service may hold both ordinary and privileged functions, so a service name alone cannot express all permission levels.

Resource identification must also include secondary access paths: internal endpoints, admin ports, background tasks, data replicas, and operational support tools.

### 4.2. Principals permitted to cross

Principals can be users, devices, applications, or workloads. Distinguish real identity from a network address or a client-asserted label.

For example, policy may allow workload `search-indexer` to read a set of documents for indexing. It should not allow every machine on the same subnet to do so simply because the valid workload happens to sit in that subnet.

### 4.3. Actions and data scope

A successful connection is not permission to perform every operation. Policy must describe action, resource, and data scope, such as:

```text
search-indexer:
  Allowed to read necessary content via the indexing API.
  Only within assigned tenant and task scope.
  Not allowed to edit roles, delete documents, or query the database directly.
```

For users, roles must also be interpreted within the corresponding tenant or organization scope. An administrator of tenant An Phu has no permission to administer tenant Binh Minh just because both tenants are served by the same API.

### 4.4. Policy enforcement point

A **policy enforcement point**, abbreviated **PEP**, is where access decisions are applied. In a given design, this may be a proxy, gateway, host-level component, or in-application check.

A policy provides protection only when actual requests pass through an appropriate control point. If callers have a direct path to the backend bypassing the gateway, checks at the gateway do not cover that path.

### 4.5. Conditions, lifecycle, and auditing

Access rights may depend on account state, authentication freshness, device state, or workload credentials. Boundaries need ways to reflect permission changes, expirations, and revocations.

Audits must show who requested, which resource was targeted, which action was allowed or denied, and which policy was applied. Do not place full tokens or secrets in logs as a substitute for identifiers and trace IDs.

## 5. IAM brings identity into protective boundaries

A boundary relying solely on IP addresses may fail to track workloads as they are newly created, moved, or share infrastructure. IAM helps tie access to principals and the permissions granted to them.

At the application architecture level, consider the identities of both users and calling services alongside appropriate network controls. This aligns with the approach presented in NIST's access model for cloud-native applications. [NIST SP 800-207A](https://csrc.nist.gov/pubs/sp/800/207/a/final).

### 5.1. User calling an application

The user logs in to obtain an appropriate session or credential. When calling an API, the system must verify credential, principal, tenant, and permissions for the specific action.

A token accepted for the document service should not automatically be accepted at the identity administration API. The receiving service must verify whether the credential was issued for a purpose and target audience it accepts, in addition to checking expiration and authenticity.

If a gateway passes identity via headers to a backend, a clear trust model is required. The backend must not accept a header like `X-User-Role: admin` from just any client. Transport paths, authorized information creators, and ways of stripping or verifying externally sent data must be designed consistently.

### 5.2. Service calling service

A workload needs its own identity and credentials sufficient for its assigned task. Sharing a single admin credential across all services makes it hard for micro-perimeters to distinguish principals and enlarges the blast radius if the credential leaks.

If service A calls B on behalf of a user, B needs to know where the call's authority comes from: user, workload, or a specific delegation mechanism. Do not use A's broad permissions as a reason to fulfill any request any user sends to A.

For instance, a user is only allowed to export An Phu's documents. The export worker has technical permissions to generate files, yet a user's request must not arbitrarily turn into a Binh Minh data-export task.

### 5.3. mTLS does not automatically create business permissions

TLS protects transport channels per the configuration and verification used. With mTLS, two ends can verify each other's certificates. However, having a valid certificate within a trust domain does not mean being allowed to call every endpoint or read all data.

The system must still map connection evidence to an accepted identity, then check that identity's permissions against the resource and action. A workload may be allowed to call the indexing endpoint yet be denied at the admin endpoint, even when both use the same protected connection.

## 6. Controlling ingress, lateral, and egress paths

### Ingress paths to resources

Ingress covers requests from users or other systems reaching a resource. Define who may reach it, which protocols are used, and which actions are allowed after connection establishment.

An API gateway can block invalid credentials or disallowed routes. Backend applications may still need per-document permission checks because the gateway lacks full document-ownership or current-membership context.

### Lateral paths between workloads

Two workloads running in the same environment do not implicitly have permission to call each other. Explicitly specify relationships such as `document-api → document-store`, rather than letting every workload connect to every internal port.

A valid dependency also needs permission scope. Permission to connect to a database should not mean permission to alter schemas, read every table, or administer identities if business logic only needs to read a limited dataset.

### Egress paths leaving the boundary

Outbound or egress control helps limit which destinations a resource may connect to. For example, an export worker may need to write files to a designated store without needing to send data to arbitrary external services.

Egress restrictions can help reduce certain unauthorized data-transfer paths, yet they do not guarantee eliminating all leakage risks. A compromised component can still abuse legitimately permitted destinations and actions. Combine destination limits, data permissions, observability, and incident response.

Supporting dependencies such as name resolution, time synchronization, or log collection must also be considered. Missing them can cause outages; allowing too broadly just to avoid outages weakens the boundary.

## 7. Design example for a document service

Suppose the system has four components:

- `document-api`: handles reading and updating documents.
- `search-indexer`: reads data needed for indexing.
- `export-worker`: generates export files from approved tasks.
- `identity-admin-api`: administers identities and role bindings.

The document database and export file store are resources needing separate permissions. An illustrative access matrix might look like:

| Principal | Target | Permitted action | Limits |
|---|---|---|---|
| Tenant member | `document-api` | Read or edit per role | Right tenant and granted documents |
| `search-indexer` | Indexing API of `document-api` | Read fields needed for indexing | Exact task scope; no editing roles or documents |
| `export-worker` | Export data API | Read assigned export dataset | Valid task, right tenant and approved scope |
| `export-worker` | Export file store | Create result files | Tie file to right tenant and job |
| `document-api` | Document data store | Access per application responsibility | Use appropriate data permissions and tenant context |
| Authorized administrator | `identity-admin-api` | Administer per current permissions | Privileged, tenant, and authentication controls |

Relationships with no business need must be denied by default policy. For example, `search-indexer` does not need direct database access and does not need to call `identity-admin-api`.

### Illustrative policy

```yaml
policy:
  resource: document-indexing-api
  defaultDecision: DENY
  allow:
    principal: search-indexer
    action: document.index.read
    conditions:
      credentialAcceptedForThisApi: true
      workloadIdentityActive: true
      tenantMatchesAssignedJob: true
      documentWithinAssignedScope: true
```

This describes policy intent, not syntax of a directly applicable product. Condition values must be computed from trusted server-side sources; clients must not send `tenantMatchesAssignedJob: true` themselves and have it treated as met.

Policy must also be divided according to where sufficient information resides. The network layer can limit which workloads connect to the API. The identity layer verifies the workload. The application layer checks job, tenant, and document. Never assume a connectivity-control layer can enforce all business conditions in the table on its own.

### Request evaluation flow

```text
1. Verify caller source and credential used for target API.
2. Identify workload identity and represented user, if any.
3. Extract job and tenant from verified context.
4. Check action and permitted document scope.
5. Apply current conditions and permission state.
6. Execute access within that scope and log necessary audit records.
```

Underlying data access paths must also preserve tenant context. An API that checked the right tenant yet executes a query missing tenant scope can still return wrong data.

## 8. Bypass paths that must be closed

A micro-perimeter does not cover a resource if another path still allows reaching the same data with weaker controls.

| Bypass path | Risk | Design approach |
|---|---|---|
| Backend accepts direct connections outside intended gateway | Bypasses gateway checks | Restrict reachability and verify caller source at backend per trust model |
| Admin port uses default credentials or overly broad permissions | Privileged access outside main IAM flow | Apply identity, separate permissions, access limits, and auditing |
| Periodic task uses shared admin account | One small job can access all data | Separate workload identities and task-scoped permissions |
| Export files placed in public download location | Bypasses business API permissions | Control file permissions, expirations, and download-link issuance process |
| Backup or support tools read all data | A broad access path outside drawn boundaries | Define privileged scope, operational process, and separate audit evidence |
| Legacy endpoint not yet brought under policy | New policy covers only part of resources | Inventory actual routes, protocols, ports, and access paths |

If using signed download links, verify permissions before issuance and restrict exact object and expiration. Revoking permissions at the API does not automatically expire all previously issued links; revocation capability depends on file delivery design.

Do not regard a function as safe simply because it is labeled "internal." Prove which call paths are permitted, who may use them, and which decisions are applied.

## 9. Limiting damage when a component is compromised

Suppose `search-indexer` is compromised. Under the boundaries and permissions in the example, the party controlling the workload may try to exploit whatever permissions the workload currently holds. Micro-perimeters do not make a compromised workload trustworthy again.

The design expects to block out-of-task paths: the workload cannot call the identity administration API, cannot connect directly to the data store, and cannot exfiltrate data to arbitrary destinations merely by being on the internal network.

Damage scope also depends on granted permissions. If `search-indexer` was originally permitted to read all documents across all tenants, small network boundaries will not shrink that read permission. Reducing impact requires reviewing document scope, what data actually needs indexing, and per-job authority.

When an incident is detected, it may be necessary to revoke the workload identity or credentials, update policy, and sever open accesses within system capabilities. Rotating credentials does not automatically ensure previously issued credentials are rejected immediately by all services.

Likewise, a micro-perimeter does not prevent every logic bug inside an otherwise permitted action. If an API allows a workload to read documents yet the query has a tenant bug, the flaw still travels over a connection-wise valid path. Thus, boundary controls must go hand in hand with resource authorization and data-processing correctness.

## 10. Operating micro-perimeters

### Policy consistency

Multiple enforcement points may receive policies at different times. Track policy versions, rollout progress, and revocation latency to know which resources still run older policies.

If a decision is cached, cache keys must express sufficient context such as principal, tenant, resource, action, and relevant versions. A decision allowing a workload to read one document should not be reused as permission to read all documents.

### Connection and session state

A boundary may be checked at connection open while the connection outlives granted permissions. Define when to re-evaluate, how to close channels, and how to handle in-flight operations.

Blocking new connections does not equate to blocking all existing connections. Revocation also does not reclaim data already returned to the caller.

### Identity or policy source failures

An operation lacking mandatory evidence should not be allowed simply because the checking service is failing. If the product accepts limited operation using cached policy, clearly define actions, duration, and applicability conditions.

Emergency mechanisms, if any, need separate scope and auditing. Never use connection failures to the policy component as an implicit switch opening every micro-perimeter.

### Boundary administration privileges

Anyone able to modify policies, routing, or workload identities can alter the effect of boundaries. Administrative privileges over those components must be protected commensurately, with change logging and proper review processes.

A system with many boundaries yet one shared, easily obtained, unmonitored admin credential still possesses a very broad privilege point.

## 11. Step-by-step rollout and verification

Start from one valuable resource and relatively clear access flow rather than creating too many boundaries before understanding dependencies.

1. **Inventory resources and access paths:** including APIs, data, admin ports, workers, backups, and export files.
2. **Attach identity to flows:** identify which users or workloads call, which credentials are used, and where permissions originate.
3. **Describe required flows:** specify source, destination, action, tenant, and data. Existing traffic is evidence to investigate, not automatically legitimate traffic.
4. **Choose appropriate enforcement points:** place controls where paths can be blocked and sufficient context exists for the corresponding decision.
5. **Apply scoped policies:** separate connectivity, application, and data permissions; control admin paths too.
6. **Verify and expand:** confirm legitimate access still works, out-of-scope access is blocked, and no known bypass paths remain.

Useful test scenarios:

| Scenario | What to verify |
|---|---|
| Valid workload calls granted action | Accesses exact approved scope |
| Different workload on same subnet calls same API | Not granted permissions solely for sharing network location |
| Valid certificate yet lacks action permission | Denied at appropriate authorization layer |
| Token issued for another service | Rejected outside permitted target audience |
| User holds role in another tenant | Cannot cross tenant boundary |
| Direct call to backend or admin port | Cannot bypass intended control |
| Permission revoked while connection or job is active | Behavior reflects defined revocation policies and limits |
| Policy source unreachable | Does not open permissions beyond approved fallback mechanisms |

Operational metrics should reveal which boundaries are actually effective: inventoried access paths, enforcement points receiving the right policy, remaining privileged credentials, and time for permission changes to take effect. Raw rule counts or isolated block counts do not prove full resource coverage.

## 12. Self-check questions

1. Why is splitting into multiple subnets insufficient to decide which tenant's documents a workload may read?
2. What problem arises when a gateway checks login while the backend still leaves a direct path open?
3. Why does a valid mTLS certificate not mean permission to call the admin API?
4. When `search-indexer` is compromised, which limits still help reduce blast radius and which valid permissions can still be abused?
5. Why must backups, exports, and policy-editing privileges be brought into micro-perimeter design scope?

Micro-perimeters help place clearer control boundaries around resources. Their effectiveness depends on trustworthy identities, scoped permissions, enforcement points covering access paths, and the ability to maintain those limits as the system changes.
