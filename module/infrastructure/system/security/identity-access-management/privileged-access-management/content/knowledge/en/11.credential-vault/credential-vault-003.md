# Tenant Separation in the Vault

## 1. A Tenant Is a Management and Trust Boundary

In a Privileged Access Management (PAM) system, a vault protects credentials for administrative accounts, service identities, and sensitive infrastructure. When multiple units share a platform, it must be clear who is allowed to manage, use, and view each party's data. A tenant is a boundary that helps organize those rights and responsibilities.

A tenant may represent a service provider's customer, a business unit, or an administrative domain with independent requirements. Production and test environments may also form separate boundaries depending on the model. Never infer a tenant solely from a folder name, secret prefix, or user-editable label; boundaries must be defined in the security model and enforced across relevant components.

Tenant separation in the vault means ensuring a subject performs only permitted operations within its authorized tenant, while controlling cross-effects on data, administration, and operational resources. Dividing the UI into two folders is insufficient if APIs, rotation jobs, backup stores, or accounts on target systems still permit cross-access.

For example, the Payments team and Analytics team share a PAM platform. An Analytics vault administrator must not read Payments database passwords, grant themselves read access, or instruct a Payments connector to reset an administrative account. Conversely, a failure event in Payments should not leak Payments secrets or resource details into logs viewable by Analytics.

This lesson belongs to the Vault section and focuses on least privilege, JIT/JEA provisioning, rotation, session monitoring, and audit evidence in multi-tenant architectures. The goal is to design verifiable boundaries, understand what remains shared, and identify explicitly who still holds platform-level privileges.

## 2. Defining Isolation Objectives

Tenant isolation has multiple dimensions. A design must state guarantees along each dimension rather than relying merely on a "multi-tenant" label.

| Isolation Dimension | What Must Be Protected | Example Failure |
|---|---|---|
| Secrets and metadata | Credential values, versions, resource names, owners | Tenant A guesses an ID and reads Tenant B's secret |
| Administrative authority | Policies, memberships, granting mechanisms, security configs | Admin A edits Tenant B's policy |
| Credential lifecycle | Verify, rotate, reconcile, issue, and revoke credentials | Job A uses Connector B to reset Account B |
| Encryption and keys | Decryption key usage rights, encrypted data, copies | An overly broad key or role permits decrypting multiple tenants |
| Sessions and effective rights | Target accounts, grants, brokers, active sessions | Tenant A's credential can also open Tenant B's resource |
| Evidence | Logs, session contents, reports, search, and exports | UI filters properly, but the exported file contains Tenant B's data |
| Availability | API, rotation, connection, and storage quotas | One tenant generates heavy load, preventing all tenants from retrieving credentials |
| Recovery and offboarding | Backups, restores, migrations, and offboarding | Restoring Tenant A's backup into Tenant B and reactivating old permissions |

Threat actors must be defined: users of another tenant, admins of another tenant, compromised workloads, abused connectors, or platform administrators. An architecture that blocks cross-access by ordinary users may not withstand someone authorized to modify service code, read memory, or alter KMS policies.

Guarantee limits must be declared openly in the design. If platform administrators can access data across multiple tenants, that privilege requires separate controls through separation of duties, time-bound grants, approvals, and appropriate evidence.

## 3. Choosing the Tenant Separation Level

Multiple separation levels can be combined based on risk and operational cost.

| Model | Primary Mechanism | Benefits | What Still Must Be Controlled |
|---|---|---|---|
| Single service, logical separation by tenant and policy | Every object and request carries a tenant; authorization checked on all operations | Shared infrastructure, centralized operations | Authorization bugs, caches, background tasks, and broad admin roles |
| Platform-supported partitions or namespaces | Separates data and policy domains per product capabilities | Reduces scope-confusion risk, eases administration | Parent permissions, shared features, backups, and practical limits |
| Separate services or clusters per tenant group | More independent service and data infrastructure | Reduces blast radius of certain incidents | IdP, KMS, networks, deployment pipelines, and admin rights may remain shared |
| Dedicated deployment per tenant | Dedicated operational resources by design | Clear operational boundaries, custom policies possible | Cost, configuration consistency, and control over shared layers |

A namespace or path does not prove cryptographic isolation. Two namespaces may still share the same process, storage system, or decryption mechanism. Similarly, two separate clusters can still be affected simultaneously by a broadly privileged infrastructure administrator account.

Choices should reflect sensitivity, administrative independence requirements, acceptable blast radius, recoverability, and operational capacity. No single model fits every tenant.

## 4. Reference Architecture and Enforcement Points

```mermaid
flowchart TD
    U[User or workload] --> A[Identity authentication]
    A --> C[Establish authorized tenant]
    C --> P[Policy enforcement point]
    P --> V[Vault service]
    V --> D[(Tenant-scoped and versioned data)]
    V --> K[KMS / key protection mechanism]
    V --> Q[Tenant-scoped task queue]
    Q --> R[Authorized worker / connector]
    R --> T[Target account and resource]
    B[Session broker] --> P
    B --> T
    V --> E[Tenant-scoped audit]
    R --> E
    B --> E
```

Tenant boundaries must travel with the request through authentication, authorization, storage, queues, connectors, and evidence. Do not place all responsibility on an API gateway filter while internal paths access data without scope checks.

Additional controls at the data layer, such as mandatory tenant-scoped queries or database row-level restrictions, can be used where appropriate. Understand which privileged roles can bypass those restrictions. Data-layer controls support defense in depth; they do not replace operation-level authorization in the service.

A principle for normal operations is:

```text
Subject is authenticated
AND has rights in the active tenant
AND the object genuinely belongs to that tenant
AND the action is permitted by policy on that object
AND the usage context remains valid
```

Cases involving shared resources or cross-tenant administration require a separate, explicitly scoped, and recorded delegation relationship. Do not relax general rules with a wildcard allowing all tenants to access them.

## 5. Establishing Tenant Context from Trusted Identity

### 5.1. Selecting a Tenant Does Not Mean Being Authorized for It

Users may send a tenant name in a URL, header, or request body. This is scope-selection input, not proof of authorization. The service must verify that the selected tenant lies within the authenticated identity's scope and current entitlements.

If a token includes a tenant claim, still verify its signature or equivalent integrity guarantee, issuer, intended audience, validity window, and claim semantics against trust configuration. A `tenant_id` field in a client-crafted token carries no security value.

Do not infer membership solely from email suffixes or display names. Different identity systems may contain colliding usernames; identities must be bound to the appropriate issuer and subject, then mapped to managed memberships.

### 5.2. A Single User Belonging to Multiple Tenants

A support engineer may be authorized to work in both Payments and Analytics. Every operation still requires an explicit tenant context; do not merge all permissions into one broad set for convenience.

When switching tenants in the UI, clearly display the active scope and refresh or clear open data, grants, or requests. Changing a dropdown must not cause cached Payments credentials to appear in the Analytics view. Security decisions remain server-side, never reliant on UI state.

For cross-tenant support accounts, require selecting the tenant, task, duration, justification, and risk-appropriate approval. Evidence must show the original identity and delegated authority used, rather than replacing support staff with an untraceable shared account.

### 5.3. Workloads and Service Identity

Workloads need verifiable identities and tenant scopes. If a runner serves multiple tenants, each run must be bound to the exact tenant and permissions of that task. Do not let customer-supplied environment variables determine which secrets an all-powerful system token reads.

A broadly privileged service identity can become a confused deputy: using its own privileges on behalf of an unauthorized party. To prevent this, verify both the requester's permissions and the service's authorized scope, while binding tenant context to objects, tasks, and evidence.

Tenant context must accompany every request and job. Do not store it in a shared variable across requests or rely on leftover values on a reused execution thread.

## 6. Authorizing by Object and Operation

### 6.1. Server-Side Checks

Every access path must enforce tenant checks, including reading secrets, viewing old versions, listing, searching, creating, modifying, deleting, exporting, rotating, reconciling, restoring, and editing policies. Blocking current-value reads while allowing old-version downloads still leaks credentials.

The following pseudocode illustrates a typical read operation, not the API of a specific product:

```text
authorize_read(authenticated_principal, requested_tenant, object_id):
    tenant = resolve_canonical_tenant(requested_tenant)
    require tenant.state == ACTIVE
    require current_membership_allows_tenant(authenticated_principal, tenant)

    object = find_object_within_tenant(tenant.id, object_id)
    if object is absent:
        return non_disclosing_error

    require policy_allows(authenticated_principal, "read", object)
    require current_context_is_acceptable()
    audit_decision_without_secret()
    return authorized_object_reference
```

Objects must be looked up within the verified tenant scope. Do not fetch an object globally by ID and then trust a user-supplied tenant field to make authorization decisions. For related versions, attachments, or leases, verify they genuinely belong to the authorized object and tenant.

Hard-to-guess IDs reduce enumeration risk but do not replace authorization checks. Parameterized queries and identifier normalization are also required; do not concatenate arbitrary path strings into policies and assume matching prefixes share the same scope.

### 6.2. Separating Tenant and Platform Administration Roles

| Illustrative Role | Potentially Permitted Scope | Privileges That Should Not Be Implied |
|---|---|---|
| Tenant A secret consumer | Read or use granted objects in A | Modify policies, read all of A's secrets, or access B |
| Tenant A administrator | Manage users and policies within A's assigned scope | Change owning tenant of objects, administer B, or escalate to platform admin |
| Tenant A rotation agent | Rotate and verify A's delegated credentials | Read arbitrary secrets of B or reset out-of-scope accounts |
| Tenant A audit viewer | View granted evidence of A | View logs, session contents, or exports of B |
| Platform administrator | Operate assigned components, with elevation when needed | Default permission to read all tenants' secrets merely from operational access |

Some architectures cannot completely eliminate platform administrator access possibilities. When that is the case, document the limits, narrow standing privileges, and apply appropriate granting and monitoring controls. Do not promise isolation from an actor who can actually modify decryption code or key policies.

### 6.3. Listing, Errors, and Caching

Tenant filtering must occur before pagination, aggregation, and export according to the appropriate data model. If filtering occurs only in the UI, total counts, search suggestions, or downloaded files can still leak another tenant's information.

Responses for nonexistent objects and out-of-scope objects must avoid unnecessary disclosure. This does not mean changing an error message alone prevents all inference channels; examine error codes, supplementary data, and API behavior as well.

Caches for data and authorization decisions must include sufficient scope in their keys, such as tenant, object reference, version, action, and relevant identity context. Never use `db-admin` alone as a cache key because that name can appear across multiple tenants. When policies or memberships change, define explicit invalidation or staleness bounds; cache TTL directly impacts revocation latency.

## 7. Tenant Separation at the Encryption Layer

### 7.1. Encryption Does Not Replace Authorization

Encryption at rest helps protect against disk theft or data copies under the corresponding key model. However, if the service can decrypt and return Tenant B's secret to Tenant A's user due to an authorization flaw, encryption still does not stop that cross-access.

Document who can request decryption, how authentication to the key system works, usage conditions, and key management privileges. Data using separate keys where every decryption request runs under one identity with universal key access still leaves a significant shared boundary.

### 7.2. Per-Tenant Keys and Envelope Encryption

A model may use data encryption keys per object or data group, then protect those keys with per-tenant wrapping keys. Granularity choices depend on architecture and key-management capabilities; distinct key names alone do not prove usage permissions are separated.

Using authenticated associated data such as tenant ID, object ID, and version in an appropriate encryption scheme can reduce ciphertext swapping across contexts. However, associated data does not authenticate the user. Services and key policies must still prevent a subject from choosing another tenant's context for decryption.

Per-tenant keys can support independent rotation, narrower blast radius, and independent lifecycle management. Yet permissions to modify KMS policies, use all keys, or access decryption processes can still cross that boundary. Control both usage and administrative privileges.

### 7.3. Key Backup and Destruction

Rotating data-protection keys differs from rotating passwords, SSH keys, or API keys on target systems. Changing a wrapping key does not automatically revoke a compromised password.

Tenant recoverability must include required key privileges and material, protected and tested by design. Conversely, do not claim data is deleted merely because a key record was deleted in the UI: also examine key versions, replicas, backups, exported data, and key recovery capabilities. If using key destruction as cryptographic erasure, specify the exact scope rendered undecryptable and avoid impacting other tenants.

## 8. Preserving Boundaries Across Queues and Connectors

Rotation, reconciliation, JIT credential issuance, and exports are often background tasks. This is where tenant context is easily lost because workers run under broadly privileged system identities.

A job must carry tenant, object reference, operation type, appropriate version or conditions, requesting identity, and operation ID. Payloads must have integrity and origin protection per queue mechanisms; workers must still verify against authoritative data and check current state and delegation when executing.

For instance, an Analytics user submits a job with tenant Analytics but an object ID belonging to Payments. The worker must reject it before retrieving credentials or calling a connector. Trusting the tenant in the payload solely because it passed the gateway leaves a vulnerability if another internal submission path exists.

Idempotency keys and result states must include tenant scope so two customers using the same request ID do not receive each other's results. Operations on the same real account also need appropriate concurrency control. If two tenants accidentally manage the same target credential, isolating orchestration locks per tenant will not prevent two controllers from overwriting each other; fix the ownership and lifecycle management model.

Events may arrive late or duplicated. Workers and brokers must prevent stale events from reviving revoked permissions. Depending on the task, re-verify membership, tenant state, policies, and grant expiration at activation time. Do not treat an "approved" event as authorization to read any secret sharing the same name.

## 9. Target Credentials and Accounts Must Also Be Scoped

The vault is only one part of the privilege path. If Tenant A's and Tenant B's secrets both contain the password for the same system-wide admin account, anyone obtaining one copy can affect both tenants. Separating two vault records does not create two permission scopes on the target.

Prefer designing identities, roles, and target resources scoped appropriately to each tenant. When a shared platform account is necessary, treat it as a shared resource with its own access process, rather than describing it as a fully isolated standard tenant credential.

Items to verify include:

- Does the database account only access the corresponding tenant's data and operations?
- Can an SSH key, public key, or certificate log into accounts outside the approved resource list?
- Can Tenant A's reconciliation identity reset Tenant B's account?
- Do cloud credentials or API keys hold platform-wide permissions broader than the tenant?
- Is the endpoint called by a connector verified against registered resources rather than arbitrarily overridden by the caller?

Never let users pick an arbitrary endpoint and instruct a connector to send administrative credentials there. The binding between tenant, credential, account, and target resource must be verified against an authoritative source, alongside host identity verification and appropriate network controls.

Session brokers must also verify the tenant of the grant, beneficiary, secret, and target. An approved diagnostic session for Payments must not allow switching the resource ID to Analytics when opening the session. JEA restrictions or read-only roles must be enforced at the appropriate point; a policy name in the vault does not by itself restrict actions on the target system.

When credentials or JIT rights expire, enforcement must occur where real access can be blocked. Revoking a vault token does not invalidate an already-read password, revoke issued certificates, or close all running sessions. Designs must specify the mechanism, latency, and termination evidence for each credential type.

## 10. Tenant-Scoped Audit, Search, and Export

Audit data also has tenant boundaries. Account names, production resources, operation timestamps, and session contents can be sensitive even when logs contain no passwords.

Events should be tagged with tenant from server-verified context. Never allow callers to supply an arbitrary tenant field that dictates where events appear. For permitted cross-tenant activities, record the resource's tenant, executing identity, and relevant delegation scope per the defined event model.

| Data | How to Keep Scope | Risk If Omitted |
|---|---|---|
| Authorization decision logs | Tenant, actor, object reference, action, outcome | Cannot trace who performed cross-access |
| Connector logs | Bind exact job and tenant; strip secrets from content | Technical errors expose another party's resources or credentials |
| Session contents | Viewing permissions per tenant, resource, and investigation purpose | Viewer authorized for one tenant downloads another tenant's session |
| Search and reporting | Enforce permissions before filtering, aggregation, and export | UI results look fine, but totals or exported files leak data |
| Support tools | Grant temporary access with justification and evidence | Support staff can view all tenants by default |

A centralized store can serve multiple tenants if read access, queries, retention, and administrative rights are properly designed. Separating indexes or buckets can support isolation, but you must still examine permissions of search services, backup accounts, and infrastructure administrators.

Do not store secrets, usable tokens, or key material in audit logs. Evidence must be sufficient to correlate requests, decisions, grants, activations, sessions, and rotation results without storing credential values. Protect platform admin audits against unauthorized modification or deletion, and avoid letting the person who granted access erase all traces.

## 11. Backup, Restore, and Tenant Lifecycle

### 11.1. Creating and Activating a Tenant

A new tenant should have a canonical ID, owner, identity configuration, default policies, key mechanism, connectors, audit, and appropriate quotas before activation. Do not enable secret reads while authorization or identity sources remain in a provisional state.

An operational lifecycle may follow:

```text
PROVISIONING -> VALIDATED -> ACTIVE -> SUSPENDED -> OFFBOARDING -> RETIRED
```

This is a reference model. Each state transition must carry enforceable meaning. For example, `SUSPENDED` must define blocking new credential issuance and handling existing tokens, leases, and sessions; updating a database label alone is insufficient.

### 11.2. Backup and Recovery

Backups may contain encrypted secrets, metadata, memberships, and policies for multiple tenants. Rights to take backups and use recovery keys require commensurate controls; do not treat backup files as harmless technical data.

When restoring, verify backup origin, integrity, tenant scope, restore destination, and authorization. A Tenant A backup must not automatically activate inside Tenant B simply because an operator picked a different target name. If restoring into an investigation or test environment, enforce isolation, decryption restrictions, and production connectivity blocks per approved purpose.

Credential data in a backup may be older than target systems. Restoring an old password into the vault does not revert the target password to that old value. Retain a needs-reconciliation state, verify in a controlled manner, and use authorized rotation or reconcile workflows.

Old policies, memberships, or grants can also revive revoked permissions. Recovery designs must handle authorization staleness and associated tokens, leases, or sessions; do not assume all states from a backup remain valid. Audit history must be preserved per policy, avoiding overwriting or losing track of the restore operation.

### 11.3. Moving Objects Between Tenants

Moving an account from one unit to another changes an administrative boundary, not merely a path. Verify the new owner, old and new permissions, connectors, data-protection keys, consumers, and evidence to retain.

You may need to create a new object or execute a controlled ownership transfer, re-encrypt under the target key model, transition consumers, and revoke permissions at the source. If people in the old tenant previously knew the credential, moving the record does not erase that knowledge; rotation or revocation on the target may be needed to establish the new boundary.

Do not rewrite audit history to the new tenant to make it appear the object always belonged there. Preserve event provenance and define who can access evidence before, during, and after the transfer. Caches, queues, and pending tasks must be reconciled so stale permissions are not used after the object changed scope.

### 11.4. Tenant Offboarding

Offboarding must address memberships, tokens, credentials, target accounts or permissions, active sessions, connectors, data, and backups within policy scope. Do not merely delete a namespace and conclude all access has vanished.

Distinguish data retained as evidence from operational access that must be terminated. Key destruction must account for blast radius and remaining copies; do not destroy another tenant's data through shared keys or shared backups.

## 12. Availability and Quotas

One tenant can impact another without reading secrets: generating high request volumes, rotations, connections, or audit data to exhaust shared resources. Therefore, isolation must include operational limits.

Quotas can be applied per tenant for API rates, concurrent sessions, rotation jobs, retries, export sizes, and storage capacity. Coordinate these with system-wide limits to protect the platform while preventing a single long queue from starving critical tasks of other tenants.

Retries should have bounds, backoff, and fault isolation. For instance, an Analytics connector losing connectivity should not exhaust all workers and prevent Payments from executing scheduled rotations. Monitor latency, error rates, and resource consumption per tenant using standardized labels, without putting secrets or arbitrary data into metrics.

If the policy or key service is unavailable, new grant paths must follow defined failure behavior. Caching, if permitted, must limit staleness and scope; never fall back to another tenant's secret or skip tenant checks to maintain availability.

Break-glass access must also preserve tenant scope, identity, justification, duration, and evidence. If platform-level emergency rights exist, represent them clearly as broader-scope privileges with dedicated governance. Do not issue a shared emergency credential freely across all tenants and consider boundaries intact.

## 13. Example: Payments and Analytics Sharing a Platform

Suppose an organization chooses a shared vault service with logical tenant separation, service-layer authorization, data scoping, and protection keys per the defined model. The two tenants have distinct canonical IDs, admin teams, workloads, and target database accounts.

| Component | Payments | Analytics |
|---|---|---|
| Tenant ID | `tenant-payments` | `tenant-analytics` |
| Workload | `payments-reporting` | `analytics-reporting` |
| Object reference | `cred-payments-reporting` | `cred-analytics-reporting` |
| Target account | Account with Payments reporting rights only | Account with Analytics reporting rights only |
| Connector | Identity and bindings scoped to Payments | Identity and bindings scoped to Analytics |
| Audit | Authorized viewers see Payments evidence | Authorized viewers see Analytics evidence |

Names in the table are illustrative data, not secrets. Tenant separation must be demonstrated by behavior, such as:

1. The Payments workload is permitted to request use of the correct Payments credential for the defined task.
2. The same workload switching a header to Analytics or submitting the Analytics object reference is denied; it obtains no values, old versions, or rotation results.
3. An Analytics administrator can only edit policies within their assigned scope and cannot change the owning tenant of Payments objects or add themselves to Payments membership.
4. A Payments rotation job invokes the correct Payments connector, account, and target; all binding data is verified against authoritative sources.
5. A support engineer without specific authorization cannot read secrets merely by holding a platform operations account.
6. When a support engineer holds temporary authorization for a Payments task, the grant remains limited to that task, resource, and duration; Analytics access is never inferred from this grant.

If the organization also has a platform-wide database admin account capable of affecting both tenants, it requires a shared administrative scope with its own owner and access workflow. Do not copy that password into both tenants and then use the table above to claim target accounts are isolated.

The example must also state limitations: the shared service still holds decryption rights per integration design, infrastructure administrators may be able to affect processes, and both tenants still share some operational resources. Controlling those privileges and residual risk is part of the design.

## 14. Tenant Boundary Test Matrix

Test in an authorized environment using dummy secrets and separate test identities. Include both permitted operations to prove the system functions and prohibited operations to prove boundaries. Do not verify solely that the UI hid a button.

| Scenario | Expected Outcome | Evidence to Inspect |
|---|---|---|
| Workload A uses valid Object A per policy | Succeeds within granted scope | Decision, object, tenant, and task outcome |
| Workload A switches tenant selector to B | Denied if lacking B permissions | Server-side decision, not just UI error |
| User A guesses B's object ID or version ID | No data or excess info readable | Response and protected decision log |
| User A lists, searches, aggregates, and exports | Contains only authorized data | Result pages, totals, and exported file |
| Admin A modifies B's policies, memberships, or keys | Denied | B's data unchanged and appropriate event recorded |
| Two tenants share the same secret name | No data mix-up in cache or API | Object reference and tenant of each response |
| Two tenants use the same idempotency key | Do not receive each other's task results | Properly scoped task records |
| Job A carries B's object or resource | Denied before secret fetch or target change | Job state and evidence of no modification |
| Grant A passed to broker to open session B | Session does not open | Decision at activation point and no out-of-scope session |
| Membership revoked while job is queued | Handled per freshness and authorization policy; does not continue on stale rights | Revocation timestamp, runtime decision, and published bounds |
| Restore A's backup into B outside scope-transfer flow | Does not auto-activate A's data or rights in B | Restore decision and target state |
| Suspend Tenant A | Blocks new grants and handles existing rights per design | Reconciled tokens, leases, sessions, and tasks |
| Tenant A generates heavy load within test limits | Quotas and isolation mechanisms operate per design | Latency, queues, errors, and resources across tenants |

For denied attempts, evidence returned to the requester must not disclose real information about another tenant just to explain the reason. Security teams may require broader investigative data, but that access must be managed separately.

Check alternative paths such as internal APIs, other API versions, support tools, scheduled reports, and recovery tasks. A passing primary endpoint does not prove all read and admin paths are equally controlled. For load testing or privilege changes, operate within approved scopes and bounds so results are operationally meaningful.

## 15. Design Acceptance Criteria

Use the following checklist when handing over a multi-tenant configuration:

- [ ] Tenants have canonical IDs, owners, lifecycles, and clearly defined isolation guarantee levels.
- [ ] Human and workload identities map from trusted sources; tenant selectors do not grant permissions.
- [ ] The service validates tenant, object, version, and action on every required access path.
- [ ] Tenant admins cannot exceed assigned scope or alter security-attribute sources to self-escalate.
- [ ] Platform admin, support privileges, and break-glass have appropriate scope, duration, approval, and evidence.
- [ ] Caches, queues, idempotency, connectors, and background tasks preserve tenant context and handle stale states.
- [ ] Credentials, managed identities, and target accounts are reconciled for scope; shared resources are governed separately.
- [ ] Encryption key models state who can decrypt, who administers keys, and which boundaries remain shared.
- [ ] Audit, search, session contents, and exports enforce permissions and contain no secrets.
- [ ] Backups, restores, tenant transfers, and offboarding do not revive stale rights or impact the wrong tenant.
- [ ] Quotas, retries, alerts, and incident handling prevent one tenant from easily exhausting shared resources.
- [ ] The test matrix includes evidence for both permitted actions and blocked cross-access, plus unverified limits.

Each critical boundary must tie to its enforcing component and corresponding evidence. For example, secret-read restrictions are verified at the vault service, decryption restrictions at the key mechanism, session limits at the broker or target, and exfiltrated credentials require revocation mechanisms on real systems.

## 16. Design Practice Exercise

Design a PAM platform serving Payments and Analytics using dummy data. No real vault access is required; deliverables are diagrams, permission tables, and a test plan.

1. Select a tenant separation model, list shared infrastructure components, and state which threat actors the model can or cannot defend against.
2. Diagram the path of a workload retrieving or using a credential: authentication, tenant context, policy, object, decryption key, connector or broker, and target.
3. Build a permission matrix for users, tenant admins, rotation workers, audit viewers, and platform support. Indicate which capabilities require separate authorization.
4. Handle a job carrying Tenant A with an object belonging to B; identify where it is rejected and what audit data is visible to each party.
5. Design a restore of Tenant A from an older backup, including checks for target credentials, revoked policies, grants, and key usage rights.
6. Describe migrating an account from A to B when Tenant A personnel previously knew the password. State required actions beyond changing tenant in data records.
7. Select tests from the matrix and specify which evidence proves the boundary is enforced.

A complete design must connect identity tenant to data tenant and effective target privilege scope. Every shared component needs either a control mechanism or a clearly documented limitation so the organization can assess the vault's isolation level.
