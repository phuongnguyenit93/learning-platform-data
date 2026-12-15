# Directory Replication – Replicating Directory Data in the IAM Lifecycle

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **directory replication** is, why identity data must be replicated across directory servers, and distinguish it from **LDAP queries**, **HRIS–IdP synchronization**, **SCIM provisioning**, and backups.
- Describe how **Active Directory Domain Services (AD DS)** replicates data between domain controllers; distinguish **domain, site, naming context/partition, Global Catalog (GC)**, and **Read-Only Domain Controller (RODC)**.
- Understand **multi-master**, **eventual consistency**, **replication topology**, **update sequence number (USN)**, **invocation ID**, **high-watermark**, **up-to-dateness vector**, change metadata, deleted objects, and conflicts.
- Recognize replication models of other LDAP directory systems, such as **OpenLDAP syncrepl**, without conflating the LDAP protocol with a single replication algorithm.
- Analyze the impact of replication delay on **Joiner–Mover–Leaver (JML)**, **IdP/SSO**, authentication, **RBAC/ABAC**, **SCIM** synchronization, service accounts, and access revocation.
- Propose architectures, security controls, monitoring, troubleshooting, and audit evidence for distributed directory systems.

## 1. What Is Directory Replication?

**Directory replication** is the process of **propagating and applying changes to directory data across replicas** so that servers handling queries and authentication converge toward a consistent state per the directory system's mechanism.

Data commonly managed in a directory service includes:

- User, group, and computer objects.
- Identity attributes: object IDs, names, organizational units, departments, account status.
- Group memberships and certain authorization-related data.
- Policy objects, configuration, or platform-dependent resources.
- Non-human identities: service principals, service accounts, computer accounts, certain groups, or credential metadata.

**Example:** An organization has two domain controllers (DCs) located in Hanoi and Ho Chi Minh City. IAM disables a departed employee's account on one DC. If the other DC has not yet received the change, an application querying the older replica may continue seeing the account in its pre-disable state.

Replication helps DCs **converge data**, but does not mean all DCs immediately share the exact same state at every instant. The pre-convergence window poses a particularly significant risk for **access revocation after a Mover or Leaver event**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, replication is the infrastructure layer supporting digital identities across **Joiner–Mover–Leaver**. It does not replace identity proofing, HR source governance, authorization, or actual permission reconciliation across applications.

### 1.1. Why Are Multiple Replicas Needed?

| Need | Value of replication | Limits requiring control |
| --- | --- | --- |
| **Availability** | If one DC goes down, another DC continues serving within system limits | Surviving replicas may lack the latest updates |
| **Performance** | Users query/authenticate against a closer DC | DC selection affects when changes become visible |
| **Geographic distribution** | Multiple sites share required identity data | WAN, replication schedules, and topology introduce latency |
| **Centralized management** | Changes made at authorized points propagate to replicas | Never assume all IAM components use the same source |
| **Resilience** | Data resides in multiple places and continues serving if one node fails | Replication is not backup or a recovery method for all mistakes |

**Erroneous changes also replicate very quickly.** If an administrator accidentally adds a user to a privileged group, replication spreads that erroneous state; it does not verify whether the change was approved.

## 2. Replication vs. Query, Synchronization, Provisioning, and Backup

| Activity | Primary purpose | Example |
| --- | --- | --- |
| **Directory query** | Read existing data from a directory server | Application calls LDAP search to find user and groups |
| **Directory replication** | Propagate changes across replicas within the same directory mechanism | AD DS replicates objects from DC A to DC B |
| **Directory synchronization** | Transform/sync data across different systems or domains | HRIS updates attributes into AD or AD syncs to a cloud IdP |
| **Account provisioning** | Create, modify, grant access, or disable accounts in target systems | IAM uses SCIM to disable a SaaS user |
| **Federation/SSO** | Consume IdP authentication outcomes for applications | OIDC/SAML SSO into a reporting portal |
| **Backup/restore** | Maintain recovery points for failures, accidental deletions, or major incidents | System State backup or product-supported backups |
| **Reconciliation** | Compare desired access/accounts against actual state | Read back AD and SaaS to detect residual permissions |

**LDAP does not define a single universal replication mechanism.** LDAP is a protocol for accessing and modifying directory data; AD DS, OpenLDAP, and other products use different replication models, topologies, metadata, and conflict resolution.

**SCIM is not a replication protocol between AD domain controllers.** SCIM manages accounts/groups across system boundaries. SCIM returning success also does not prove every DC or every application has converged data.

### 2.1. Example of Two Change Propagation Paths

~~~text
HRIS source emits Leaver
   |
   v
IAM / IGA / provisioning
   |
   +--> AD DS on DC-A
   |       |
   |       +--(AD replication)--> DC-B
   |       +--(AD replication)--> DC-C
   |
   +--(SCIM/API)--> SaaS X
   +--(SCIM/API)--> SaaS Y
   +--(Cloud IAM API)--> Cloud permissions
~~~

The two sets of arrows serve different purposes. DC-B receiving the change from DC-A **does not guarantee** SaaS X received its deprovision command. Conversely, SaaS X disabling the user does not prove every DC has updated.

## 3. What Data Resides in a Directory?

A directory system typically organizes data into **objects** and **attributes**. For example:

| Object | Attributes or links | Why it impacts IAM |
| --- | --- | --- |
| **User** | Persistent ID, name, UPN, account status, org info | Authentication and identity mapping |
| **Group** | Group ID, group type, membership | Many RBAC policies rely on membership |
| **Computer / device** | Machine ID, related trusts | Device authentication and conditional access |
| **Service account** | Account serving jobs or services | Must have owner, permissions, and credential lifecycle |
| **Organizational Unit (OU)** | Org structure and policy delegation | Affects administration and certain policies |
| **Directory configuration** | Schema metadata, topology, platform policies | Governs how the system operates |
| **Deletion metadata** | Deleted state and markers supporting replication | Tells other DCs the object must be removed |

**Distinguished Name (DN)** locates an object in the LDAP tree, yet can change when the object is renamed or moved across OUs. In AD, distinguish DNs from **objectGUID**, **objectSID**, and business identifiers. Never rely solely on DN or email as the unique key for account linking across JML.

### 3.1. Example User Representation in LDAP

~~~ldif
dn: cn=an.nguyen,ou=Employees,dc=example,dc=org
objectClass: inetOrgPerson
cn: an.nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org
employeeNumber: 1042
~~~

This LDIF snippet only **illustrates LDAP data formatting**. It is not an AD DS record ready for verbatim import; AD's schema has different object classes, attributes, and rules. `employeeNumber` may change or carry business constraints; do not assume it is always an enterprise-wide persistent ID.

## 4. Replication in Active Directory Domain Services

**AD DS** is a widely used example of a directory service supporting replication across **domain controllers**. In a typical domain, DCs can accept changes on writable replicas and replicate them to partners according to a system-managed topology.

### 4.1. Key Data Scopes

| Scope | Description | Replication notes |
| --- | --- | --- |
| **Domain naming context** | Users, groups, and objects within one domain | Replicated among DCs hosting that domain's partition |
| **Configuration partition** | Forest-wide configuration | Replicated across DCs in the forest |
| **Schema partition** | Object class and attribute definitions | Replicated across the forest |
| **Application partition** | Application-specific data using a dedicated partition | Replicated only to DCs designated to host that partition |
| **Global Catalog (GC)** | Full copy of local domain plus partial copy of other domains in forest | Does not hold every attribute of every domain |

**Not every DC in a forest stores a writable copy of every domain.** A typical DC stores its own domain partition and other partitions according to configured roles. A GC holds a **partial attribute set** for other domains, so sensitive attributes cannot be assumed readable from a GC by default.

### 4.2. RODC – Read-Only Domain Controller

A **Read-Only Domain Controller (RODC)** holds a read-only copy under the AD DS model and applies specific rules regarding cached data/credentials. RODCs fit branch offices with lower physical trust.

Distinguish clearly:

- An RODC **receives** replicated data per system model; it does not accept writes like a writable DC.
- **Password Replication Policy** and secret/attribute protections govern which sensitive data may be cached on an RODC.
- Applications needing to write data must be routed to an appropriate writable DC.
- A disconnected RODC may continue serving certain operations from existing data, yet must not be treated as the latest JML data source.

An RODC **is not** a substitute for application offboarding. Permissions remaining in SaaS sessions or cloud APIs must still be handled separately.

## 5. Topology: Replication Between DCs and Sites

**Replication topology** is the set of connection relationships enabling replicas to receive changes. In AD DS, **site, subnet, site link** configurations and automated connection generation support selecting replication paths.

~~~mermaid
flowchart LR
  subgraph HA["Hanoi Site"]
    A["DC-HN-01"]
    B["DC-HN-02"]
    A <-->|"Intra-site"| B
  end
  subgraph HCM["HCMC Site"]
    C["DC-HCM-01"]
    D["DC-HCM-02"]
    C <-->|"Intra-site"| D
  end
  B <-->|"Site link / WAN"| C
  IAM["IAM / HRIS workflow"] -->|"Update user"| A
  APP["App in HCMC"] -->|"LDAP / auth query"| D
~~~

This diagram depicts an illustrative logical topology. Real topologies can be more complex, as AD recalculates and adjusts them dynamically based on connectivity, sites, or DC health.

### 5.1. Intra-Site and Inter-Site

- **Intra-site replication:** typically optimized so changes propagate quickly within well-connected sites.
- **Inter-site replication:** governed by site links, schedules, link costs, and appropriate topology mechanisms.
- **Knowledge Consistency Checker (KCC):** an AD DS component that generates and manages replication connection topology.
- **Bridgehead/connection objects:** participate in transporting changes between partners/sites in AD structures.

**A site is not a domain.** One domain can span multiple sites, and one site can contain DCs from multiple domains. Never design IAM permissions assuming "users in the same domain always read the same DC."

### 5.2. Consequences of WAN Latency

If a user is disabled at 18:00 on DC-A, but another site has an unstable WAN link, DC-B may continue holding old data until replication succeeds. This affects components depending on **which replica is queried** and **which authentication mechanism is used**.

Never treat the time a command was sent to DC-A as proof that all sites have updated. For high-risk operations, strategies must include **access overrides at the application/API layer**, session revocation, and convergence monitoring.

## 6. Multi-Master, Single-Writer, and Replication Direction

### 6.1. What Is Multi-Master?

In a **multi-master** model, multiple replicas can accept writes and changes propagate outward. AD DS supports multiple writable DCs for many kinds of directory data, rather than relying on a single server for all object writes.

Advantages:

- Changes can be performed closer to where users or applications operate.
- No single point of failure for all write operations.
- Improved continuity when one DC fails.

Challenges:

- **Two competing updates** may occur on the same object/attribute.
- DCs do not always observe updates in the same order.
- Systems require metadata, conflict resolution rules, and deduplication mechanisms.

### 6.2. Multi-Master Does Not Mean Every Operation Is Multi-Master

AD DS also has **Flexible Single Master Operations (FSMO)** roles for specialized operations such as schema, domain naming, RID allocation, PDC emulator, and infrastructure master. Therefore:

**Never conclude "AD is multi-master, so any change can be written on any DC without constraints."** Object/attribute types, roles, write permissions, and business rules may constrain where updates occur.

### 6.3. Single-Provider or Consumer Replicas in Other Products

An LDAP product may use a **single writable provider with multiple consumers**, or custom multi-provider topologies. Never apply the exact same reconciliation algorithm across technologies merely because they all speak LDAP.

## 7. Change Mechanisms and Convergence in AD DS

AD DS does not simply copy the entire database file periodically. It tracks changes and metadata to transmit only necessary updates to replication partners.

### 7.1. Key Concepts

| Concept | Meaning | What not to confuse it with |
| --- | --- | --- |
| **Update Sequence Number (USN)** | Sequential change number managed within the context of one DC/database | USN is not a globally increasing clock across the forest |
| **Invocation ID** | Identifier of a specific instance of the AD database on a DC | Not permanently synonymous with the DC's hostname or objectGUID |
| **High-watermark** | Watermark helping a partner know which updates it received from a specific source | Insufficient to infer all DCs have converged |
| **Up-to-dateness vector** | Tracking data for known originating updates to avoid redundant resends | Must be interpreted per source and partition |
| **Originating update metadata** | Metadata about the originating update, version, and source | Not identical to local user wall-clock time |
| **Replicated update** | Change received from a partner and applied to the replica | Does not indicate a brand-new business event |
| **Link-value replication** | How AD replicates certain multi-valued linked attributes such as membership | Do not treat all group memberships as a single plain text blob |

### 7.2. USN Is Local, Not an HRIS Event ID

One DC having USN 150000 and another having USN 500000 **does not prove the second DC is "newer"** for all objects. A USN tracks changes for a specific replica within its own scope.

When IAM administration needs to check whether a user is a Leaver, **never compare USNs between two DCs and pick the larger number**. Read state from the authoritative source and observe replication health across relevant replicas.

### 7.3. Invocation ID and Caution Scenarios

The Invocation ID distinguishes a database instance during replication. When databases are restored or undergo specific state transitions, Invocation ID and USN semantics must be protected by the system to prevent **USN rollback** or lost change tracking.

**Never restore a DC by arbitrarily copying disk/VM snapshots and letting it run as a normal replica** outside supported backup/restore workflows and AD DS/hypervisor capabilities. Recovery design must follow vendor guidance and inspect replication metadata.

### 7.4. What Does Replication Metadata Help Investigate?

Object-level or attribute-level metadata helps answer:

- Which DC originated the change?
- When did `department`, `userAccountControl`, or group membership change?
- Did another change overwrite it afterward?
- Which replication partner has not yet received sufficient updates?
- Is the failure **unreplicated data**, **conflicting updates**, or **replicated data while the app still caches permissions**?

**Business audits still need separate sources.** Replication metadata may show where an attribute changed, yet rarely captures **why**, who approved it, which ticket authorized it, or which permissions should exist.

## 8. Replication Timeline and Latency Example

Suppose:

~~~text
17:59:55  HRIS emits Leaver for identity person-1042
18:00:00  IAM sends disable-account command to DC-HN-01
18:00:02  DC-HN-01 commits the change
18:00:03  Application A queries DC-HN-01 -> account disabled
18:00:04  Application B queries DC-HCM-02 -> still sees old state
18:00:12  Replication to DC-HN-02 succeeds
18:01:30  Inter-site replication to DC-HCM-01 succeeds
18:01:32  Replication to DC-HCM-02 succeeds
18:01:34  Application B re-queries -> account disabled
~~~

Timestamps are **illustrative assumptions**, not default AD DS SLAs. Actual latency depends on site topology, configuration, network health, partners, load, and change notification mechanisms.

### 8.1. Three Timestamps That Must Not Be Merged

1. **RequestedAt:** IAM requested the change.
2. **AppliedAt:** the target DC applied the write.
3. **Converged/VerifiedAt:** replicas within the **required scope** have been checked and match the desired state.

For a Leaver, add another milestone: **AccessRevokedAt** at applications/APIs/sessions. It does not necessarily coincide with all DCs converging, due to caches, tokens, or systems independent of AD at access time.

### 8.2. Eventual Consistency

**Eventual consistency** means replicas may diverge temporarily while converging toward the same state as updates propagate and conflicts resolve per system rules.

This **does not guarantee**:

- That convergence time is always a fixed constant.
- That every LDAP query returns the newest state.
- That all SaaS apps update when DCs converge.
- That active user sessions automatically lose access when directory data updates.
- That a valid change can be considered complete while a broken replica stays stale indefinitely without remediation.

## 9. Handling Competing Updates and Conflicts

In a multi-master system, two DCs can receive nearly simultaneous updates for the same object or attribute. Systems need **conflict resolution** based on metadata.

### 9.1. Attribute Contention

Example:

~~~text
DC-A: An's department changed from Support -> Finance
DC-B: An's department changed from Support -> Operations

Both updates originate before either DC receives the other's update.
The directory mechanism must settle on a final state.
~~~

In AD DS, conflict resolution uses metadata such as **version, timestamp, and originating identifier** according to change type and system rules. Do not oversimplify this as "first DC wins" or "largest wall clock always wins" for every scenario.

**A technically converged state can still be wrong from a business standpoint.** If two integrations both have write access to `department`, AD can pick a final value, yet that does not prove it is the value **approved by HRIS**.

### 9.2. Conflict Resolution Does Not Replace Source of Truth

To avoid business conflicts:

- Specify the authoritative system per attribute.
- Restrict write permissions on connectors and administrators.
- Do not let HRIS, custom scripts, and self-service portals simultaneously write attributes with independent ownership policies without orchestration.
- Use versions, correlation IDs, and business audits when applying multi-source updates.
- Reconcile directory state against HRIS/IGA after convergence.

### 9.3. Group Membership and Concurrent Updates

Groups may be updated by multiple people or systems. For certain multi-valued linked attributes in AD, **link-value replication** handles membership updates per link rather than overwriting the entire list as a plain text blob.

Even so, if a privileged group receives a wrong member, replication still spreads that membership. **Least privilege, approvals, and SoD checks** must protect write permissions and group assignment workflows.

## 10. Object Deletion, Tombstones, and Lingering Objects

Deleting a user or group in a distributed directory is not simply removing a record on one server. Other DCs must **learn that the object was deleted** so they do not treat it as a new record to resurrect.

### 10.1. Tombstones and Deletion State

AD DS uses deletion and garbage collection states/metadata; retention and recovery of objects are governed by settings such as **tombstone lifetime** and **Active Directory Recycle Bin** when enabled.

Key concepts to distinguish:

- **Disable account:** account still exists, but login is restricted per status/policy.
- **Delete account:** object enters the deletion lifecycle; deletion info must replicate.
- **Tombstone/deleted object:** representation telling replicas that the deletion happened.
- **Garbage collection:** at the end of retention, data is purged per system mechanism.
- **Recycle Bin:** when supported/enabled, helps restore certain objects/attributes under conditions; not a substitute for full system backups.

**Never rush to delete as a substitute for Leaver.** Offboarding typically requires blocking access, handing over data, enforcing retention, and auditing before deleting accounts per policy.

### 10.2. Lingering Objects

A **lingering object** can appear when a DC misses deletion updates for an extended period—for instance, staying offline longer than the applicable window—while deletion metadata has already been purged on other replicas.

Why is it dangerous?

- The stale DC retains objects other DCs consider deleted.
- Replication processes may detect/reject the inconsistent state.
- Queries from a site hitting the stale DC may surface accounts that should not exist.
- Improper cleanup can cause data loss or object resurrection.

**Never attempt to fix lingering objects by editing metadata or toggling risky replication flags without a valid runbook and backups.** Assess forest health, offline duration, strict replication consistency, and vendor operational docs before acting.

### 10.3. Backup Is Not Replication

If an administrator accidentally deletes an OU, that valid deletion replicates to every DC. **Replication propagates mistakes**, whereas proper backups and controlled recovery procedures restore state per policy.

## 11. OpenLDAP and Other Replication Models

AD DS is not the only directory with replication. For example, **OpenLDAP** supports replication configurations based on **syncrepl**; depending on design, there may be one provider and multiple consumers or configured multi-provider topologies.

### 11.1. Syncrepl at a Conceptual Level

- **Provider:** supplies LDAP state/changes to consumers.
- **Consumer:** replica receiving and applying data from the provider.
- **refreshOnly:** consumer syncs periodically on a schedule.
- **refreshAndPersist:** consumer maintains ongoing change tracking after the initial refresh phase.
- **Cookie/CSN:** tracks synchronization progress of the consumer/source per product model.
- **Delta-syncrepl:** can use change-log data for delta synchronization in suitable configurations.

Logical flow example:

~~~text
IAM application writes to OpenLDAP Provider
           |
           v
Provider updates entry/attribute
           |
           +--(syncrepl)--> Consumer A
           +--(syncrepl)--> Consumer B
           |
           v
Consumer updates and saves sync progress
~~~

**Do not use AD terms like USN/high-watermark to explain every OpenLDAP case.** Metadata like `contextCSN`, cookies, and sync behavior must be interpreted according to the actual OpenLDAP version and configuration.

### 11.2. Multi-Provider Requires Conflict Design

When configuring multiple writable providers, operations teams must understand the solution's limits around conflict resolution, uniqueness, and attribute ownership rules. **Never assume syncrepl is a consensus protocol** or guarantees strict total serialization of all business changes.

### 11.3. When to Choose Which Technology?

Choosing AD DS, OpenLDAP, or another directory depends on infrastructure architecture, required LDAP/Kerberos apps, identity schemas, replication mechanisms, security, monitoring, and operations. **This lesson focuses on replication principles**, rather than recommending replacing one product with another over a single feature.

## 12. Impact on Authentication, SSO, and IdP

An IdP may read accounts, groups, or status from a directory, yet replication's impact depends on the specific architecture.

### 12.1. LDAP Bind, Kerberos, and Directory Lookup

A system may:

- Use LDAP to look up accounts and attributes.
- Use authentication mechanisms backed by directory/AD DS, such as Kerberos.
- Sync identities to a cloud IdP and authenticate in the cloud.
- Use OIDC/SAML federation through an IdP while apps maintain their own sessions.

**Not every OIDC/SAML login queries a DC directly at login time.** A cloud IdP may rely on previously synced data or its own credential store. Thus, when evaluating a Leaver, know the **actual path from directory to access decision**.

### 12.2. Group Replicated, Yet Tokens May Hold Old Rights

A membership removed in AD may take time to:

1. Replicate to the DC actually used by the login service.
2. Be re-read or re-synced by the IdP or application.
3. Refresh related tokens, tickets, or caches/sessions.
4. Take effect on authorization at the final resource.

In some Kerberos environments, group info may be embedded in tickets/PACs and remain meaningful for the ticket's lifetime. With OIDC, group claims in ID/access tokens can also go stale. **Completed replication resolves only one layer**, and does not mean all sessions have lost access.

### 12.3. SSO Does Not Replace Deprovisioning

If an account is disabled in the directory while a SaaS app retains local users, API tokens, and independent sessions, the Leaver workflow needs **SCIM/API deprovisioning, token/session controls, and reconciliation** alongside directory changes.

## 13. Directory Replication and Cloud/Hybrid Synchronization

In hybrid environments, data may traverse multiple pipelines:

~~~mermaid
flowchart TD
  HR["HRIS / IAM"] --> A["AD DC-A"]
  A <-->|"AD replication"| B["AD DC-B"]
  A --> SYNC["Hybrid identity synchronization"]
  SYNC --> CLOUD["Cloud IdP"]
  CLOUD -->|"OIDC / SAML"| SAAS["SaaS SSO"]
  CLOUD -->|"SCIM or native API"| TARGET["SaaS accounts / groups"]
  TARGET --> VERIFY["Observed state / audit"]
  B --> VERIFY
  SAAS --> VERIFY
~~~

Distinguish clearly:

- **AD DC replication:** updates among AD DS replicas.
- **Hybrid synchronization:** transforms/maps changes from an on-prem directory to a cloud IdP per tool capabilities.
- **Cloud directory internal replication:** cloud provider's internal mechanism; customers typically do not manage individual DCs as in on-prem AD.
- **SCIM provisioning:** manages users/groups in target SaaS apps.
- **Federation/OIDC/SAML:** login authentication via the IdP.
- **Authorization:** roles/permissions enforced at applications/APIs.

**A "sync succeeded" checkmark in a hybrid pipeline is not enough to prove all SaaS apps revoked access and all local sessions expired.** End-to-end latency and target state must be evaluated.

### 13.1. Key Design Questions

- Which attributes are sourced from HRIS, and which are managed by AD or the cloud IdP?
- When the same person has both on-prem and cloud accounts, which key verifies the identity/account map?
- If AD replication is broken, which DC does hybrid sync read and how fresh is that data?
- If the pipeline stalls, are there alerts for delayed Leavers?
- Do SaaS apps hold local permission data or JIT accounts outside SCIM?
- Who owns remediation when AD is correct yet cloud/SaaS remains out of date?

## 14. Joiner: Replicating New Accounts and Activation Conditions

In the Joiner lifecycle, HRIS or a contract source confirms someone is starting work. IAM can then create the directory account, assign groups, and sync to applications.

### 14.1. Illustrative Joiner Flow

1. Verify source, `identityId`, relationship type, **`effectiveAt`**, and manager.
2. Perform identity proofing and link the exact account to be created.
3. IAM creates the user object and allowed attributes on a writable DC.
4. Directory replication propagates the change to in-scope DCs.
5. IdP/SSO and apps pull data via SCIM/API provisioning or JIT per design.
6. RBAC/ABAC calculates least-privilege access and required approvals.
7. Reconciliation verifies actual accounts/entitlements at each target.

### 14.2. Pre-Start-Date Account Creation

Organizations may **pre-provision** accounts before `effectiveAt` while restricting login/permissions. Even if the account has replicated across DCs, that **does not validate opening access before the start date**.

If HRIS changes the start date or cancels the hire:

- Cancel the old activation schedule.
- Update the prepared account and groups.
- Ensure the cancellation/disable replicates to relevant DCs.
- Revoke accounts/permissions already provisioned in other applications.
- Ensure late events or old workflows do not recreate the account.

### 14.3. Account Visible on One DC, Missing on Another

For a Joiner, lag can cause a new user's login to fail if the app hits a DC that has not received the user yet. This may be a **temporary `MISSING_ACCOUNT`**, yet must be distinguished from source errors, account linking bugs, site routing issues, or missing app permissions.

**Never fix this by creating a second account on another DC** when the cause is replication lag. That easily causes duplicate identities and account-linking failures.

## 15. Mover: Groups, Attributes, and Residual Access

A **Mover** occurs when a user changes department, role, project, manager, legal entity, or duties. A single change can affect simultaneously:

- **Department / manager / OU** and policies using those attributes.
- **Group membership** in the directory.
- **Application roles** mapped from groups.
- **RBAC/ABAC** at APIs and resources.
- **Sessions/tokens** carrying stale claims.
- **Service account ownership** if the user manages workloads.

### 15.1. Role Transfer Example

~~~text
Before Mover:
  department = Support
  group      = CRM-SupportReaders
  app role   = SupportRead

After approved Mover:
  department = Finance
  group      = FinanceReaders
  app role   = FinanceRead

On DC-A:
  Support group = removed; Finance group = added

On DC-B (not yet converged):
  Support group = present; Finance group = missing

In SaaS:
  SupportRead remains due to stale session or slow provisioning
~~~

Looking only at DC-A can mislead IAM into thinking Support access is gone, yet the user may retain access via DC-B or SaaS. Monitor **both directory convergence and effective permissions** at targets.

### 15.2. Privilege Accumulation Pattern

A flawed strategy is only **adding new groups** on Mover. Across multiple transfers, users accumulate groups, causing **privilege creep**.

Proper execution:

1. Compute **desired access** from current roles/attributes/approvals.
2. Compare against **observed access**, including directory groups, direct roles, and SaaS rights.
3. Revoke permissions that are no longer valid.
4. Verify replication and application state.
5. Handle old tokens/sessions when policy demands rapid revocation.
6. Store audits from the HRIS event to final verification evidence.

## 16. Leaver: Deactivation Speed and Residual Access Risk

**Leaver** is when replication data has its clearest security impact. Even a small lag in **enabled/disabled** status or privileged groups can leave an access window open.

### 16.1. A Leaver Flow Requiring Layered Controls

~~~mermaid
flowchart TD
  HR["HRIS: Effective Leaver"] --> IAM["IAM: compute state to revoke"]
  IAM --> AD["Disable / remove groups on writable DC"]
  AD --> R["Directory replication across DCs"]
  IAM --> S["SCIM/API: revoke SaaS and cloud"]
  IAM --> T["Revoke in-scope sessions/tokens/credentials"]
  R --> V["Reconciliation"]
  S --> V
  T --> V
  V --> X{"Required access paths blocked?"}
  X -->|"Not yet"| E["Exception + owner + escalation"]
  X -->|"Evidenced"| F["Close workflow + audit"]
  E --> V
~~~

### 16.2. Disabled Status Alone Is Not Proof of Completion

An account may be disabled on the primary DC while:

- A DC at another site has not received the change.
- The cloud IdP has not synced.
- A SaaS app retains a local account.
- Established OIDC/SAML sessions stay active.
- API tokens, SSH keys, certificates, or standalone cloud IAM permissions remain unhandled.
- Privileged groups were removed in the directory, yet inherited rights or caches persist.

Therefore, **never declare a Leaver complete based on a single LDAP modify command or an `HRIS TERMINATED` record**. Prove that in-scope access paths have been disabled or mitigated by appropriate controls.

### 16.3. Additional Measures for Urgent Revocation

For suspected account compromise or high-risk termination, waiting for replication convergence may not suffice. Depending on architecture and authority, organizations may need to:

- Disable the account across critical control planes.
- Terminate sessions and revoke revocable tokens.
- Remove/lock direct permissions in cloud/SaaS/applications.
- Increase live permission checks on backends for sensitive actions.
- Restrict credentials or dedicated device access paths.
- Track unconverged DCs/targets and manage exceptions until evidence arrives.

**Never treat a "force replicate" action as a substitute for urgent deprovisioning** on systems that do not share the directory.

## 17. RBAC/ABAC and Data Freshness

### 17.1. Group-Based RBAC

Many applications map directory groups to roles. When a group is added or removed:

- Replication must carry group membership to relevant DCs.
- The IdP/application may need to re-read or re-sync groups.
- Old tokens/tickets or sessions may retain pre-change claims.
- The final resource must still enforce appropriate roles/permissions.

That is why **completed directory replication does not equal authorization convergence**.

### 17.2. Attribute-Based ABAC

Illustrative policy:

~~~text
ALLOW invoice.read IF
  identity.lifecycleStatus == ACTIVE
  AND identity.department == resource.ownerDepartment
  AND identity.hasApprovedRole("FinanceReader")
  AND session.assuranceSatisfies(requiredAssurance)
ELSE DENY
~~~

If **department** has not replicated or token data is stale, ABAC may decide using old attributes. Policies must specify:

- Which source is authoritative for department.
- Maximum acceptable data age.
- Whether live permission/attribute queries are needed before sensitive actions.
- How to respond if the source is unavailable.
- Blocking mechanisms during Leaver or locked-account incidents.

### 17.3. Effective Entitlements Differ from Stored Membership

A person may hold the `FinanceReaders` group in the directory yet still be denied by the app due to a **resource scope mismatch**. Conversely, someone removed from the group may retain direct rights in the app.

Thus, reconciliation must verify **effective entitlements** at targets, not just AD groups.

## 18. Replication for Service Accounts and Non-Human Identities

**Service accounts, computer accounts, group-managed service accounts (gMSAs), workload identities**, or connector principals have their own lifecycles.

### 18.1. What Can Be Replicated?

Depending on technology, the directory may hold:

- Service account or computer objects.
- Group memberships and permission-related attributes.
- Metadata for system credential/secret mechanisms.
- Attributes identifying which machines/services are authorized to use a principal.

**Not all workload credentials are stored or replicated inside AD DS.** Cloud managed identities, secret manager keys, or OAuth client credentials may reside in separate control planes.

### 18.2. Risks and Controls

| Scenario | Risk | Control |
| --- | --- | --- |
| Service account owner Mover/Leaver | Former owner's admin access lingers | Transfer owner, remove former owner's access, verify across systems |
| Secret/credential rotation | Old replica or consumer hasn't updated | Monitor convergence and app dependencies |
| Workload decommissioned | Service account/group stays active | Inventory, end-of-life, revoke rights, and audit |
| Replication fails at workload site | Service reads stale data | Define RPO/availability targets and recovery procedures |
| Service principal holds high replication rights | Attacker can extract sensitive directory data | Least privilege, strict permissions, behavior and credential monitoring |
| RODC at branch office | Risk of credential exposure if device compromised | Configure Password Replication Policy and protect hardware |

**Do not use an owner's Leaver event to immediately delete a production workload account.** Remove the departed person's rights, transfer ownership, and manage credentials without unintended disruption.

## 19. Protecting Replication Channels and Sensitive Data

Directory replication can transmit data critical to the entire organization. Compromising a DC or an account with high replication privileges can have wider impact than a single application breach.

### 19.1. Core Controls

1. **Restrict administrative rights:** only accounts/services genuinely needing them should hold replication or topology-change permissions.
2. **Protect DC identities:** OS hardening, patch management, physical security, and key/credential protection.
3. **Protect channels:** use platform-supported authenticated and secure protocols for replication; avoid security-downgrade settings.
4. **Network segmentation:** permit only required replication traffic between DCs/sites per network architecture and policy.
5. **Monitor privileged changes:** track privileged group additions, replication permission edits, authentication policy changes, and trusts.
6. **Credential management:** protect secrets/keys per product guidance; never log secret data.
7. **Protect backups:** access control, encryption, restore testing, and incident response procedures.
8. **Protect audits:** log configuration edits, admin identities, replication errors, and exception handling.
9. **Limit exposed DCs/sites:** evaluate RODCs, credential caching, and branch delegation.
10. **Define authoritative sources:** replication is not responsible for validating erroneously written business data.

### 19.2. Caution with Sensitive Data Replication Rights

Certain replication rights in AD permit reading highly sensitive directory data via directory-specific mechanisms. Never grant broad replication permissions merely so a connector can read a few basic attributes.

**Never equate normal LDAP read rights with privileged replication rights.** When connectors or service principals hold elevated rights, classify risk, monitor closely, and enforce rotation/revocation.

### 19.3. Privacy and Auditing

Directories may contain emails, org details, managers, employee IDs, and sensitive attributes. Replication logs must not become copies of full personal data or secrets. Store **object reference, timestamp, change type, status, accountable owner, and correlation ID** at the necessary level.

## 20. Monitoring Replication and Diagnosing Errors

### 20.1. Signal Categories

| Signal | Goal | Risk if ignored |
| --- | --- | --- |
| **Replication health** | Know which DC/partition pairs fail or are overdue | Replicas hold stale data |
| **Last successful replication** | Measure elapsed time since last successful sync | Leaver may fail to reach a site |
| **Replication queue/backlog** | Track pending changes | Latency climbs even while network stays up |
| **Topology/site link health** | Check links, schedules, partners | Sites become isolated |
| **DNS/DC locator** | Ensure apps and DCs locate the right services | Hitting unintended DCs or connection failures |
| **Authentication/time health** | Support security protocols and metadata handling | Kerberos/RPC failures or skewed diagnostics |
| **Lingering object/tombstone warnings** | Detect DCs missing deletion data for too long | Stale objects persist or replication stalls |
| **Provisioning vs. observed data** | Reconcile IAM and directory | Commands succeed while permissions stay wrong |
| **Token/session propagation** | Detect residual paths after Mover/Leaver | Replication completes while access continues |

### 20.2. AD DS Inspection Tool Examples

The commands below are for **illustrating diagnostic/troubleshooting commands only**, not executed in this lesson, and require appropriate permissions and tools in real operations:

~~~powershell
# Summarize replication status across DCs.
repadmin /replsummary

# View inbound replication status on the relevant DC.
repadmin /showrepl DC-HN-01

# Test replication health with dcdiag.
dcdiag /test:Replications

# Active Directory PowerShell module example when available:
Get-ADReplicationPartnerMetadata -Target "DC-HN-01" -Scope Server
~~~

**Interpret results against the actual forest/domain/site/partition.** A clean report on one DC does not prove all other DCs or applications have converged.

### 20.3. OpenLDAP Approach

Inspect provider/consumer status, syncrepl outcomes, **`contextCSN`** tracking values if exposed, and relevant logs.

Do not assume **`contextCSN` behaves like AD's USN** or that comparing a single timestamp string proves full content consistency. Account for read permissions, scope, cookies/CSN, and product mechanisms.

## 21. Replication Failure Response Workflow

### 21.1. Safe Investigation Steps

1. **Scope:** DC, site, domain, partition, objects, and when divergence started.
2. **Assign risk severity:** does it involve a Leaver, admin privileges, credentials, or sensitive data?
3. **Check business source:** what state does HRIS/IGA demand? Are there newer Mover/Leaver events?
4. **Read state across relevant replicas:** verify object IDs and values rather than comparing emails alone.
5. **Check replication health:** partners, last success, network, DNS, time sync, auth errors, and backlog.
6. **Assess topology/site links:** identify isolated sites or unsuitable schedules.
7. **Classify the failure:** transient lag, access permissions, conflict, deleted objects, broken snapshot/restore, or lingering objects.
8. **Select a runbook-backed fix:** fix connectivity/config or recover per vendor docs; avoid destructive commands before confirming root cause.
9. **Read back and reconcile:** verify directory and target systems, including tokens/sessions where required.
10. **Close incident with audit:** root cause, detection time, actions, approver, and convergence evidence.

### 21.2. Classifying Failures for Remediation

| Symptom | Likely causes | Checks/coordination |
| --- | --- | --- |
| In-site DC has new user, others do not | Replication lag or partner failure | Check link state and replication timing |
| No changes cross between two sites | WAN, site link, schedule, topology | Check site/network, schedules, and partners |
| Only one object/attribute type mismatches | Partition scope, GC/RODC, schema, ACL, or mapping | Check attribute/partition and replica capabilities |
| Deleted object persists at an old site | Extended offline period, deletion metadata, lingering object | Investigate per runbook; avoid risky replication overrides |
| IdP sees old department despite updated AD DC | Hybrid sync/cache or reading a different replica | Check end-to-end sync path |
| Wrong role despite accurate AD group | Mapping, local permissions, stale tokens/sessions | Check RBAC/ABAC and target application |
| Old Joiner overwrites a Leaver event | Missing version guard in provisioning | Block stale tasks; compare against current source state |
| Service account lacks owner | Missing handover/IGA process | Assign owner and review credentials; avoid blind deletion |

### 21.3. Do Not Treat "Force Sync" as a Cure-All

Triggering immediate replication can help under the right conditions, yet if the root cause is **wrong attribute source, account linking, token caches, or SCIM failure**, re-running replication will not fix the underlying bug. Verify the **exact failing layer** before remediating.

## 22. Designing IAM Metrics and SLAs

| Metric | How to interpret | Meaning |
| --- | --- | --- |
| **Replication success rate** | Proportion of successful sync cycles in monitored scope | Directory reliability |
| **Replication latency** | Interval from originating change to application on relevant replicas | Exposes stale-data window |
| **Last successful replication age** | Elapsed time since last successful partner sync | Detects isolated DCs/sites |
| **Backlog size** | Pending changes or delta backlog per tools | Risk of slow convergence |
| **JML provisioning latency** | From `effectiveAt` until target account/rights match | Impacts Joiner readiness |
| **Mover revoke latency** | From when old rights lose validity until verified removed | Measures privilege creep |
| **Leaver access revocation latency** | From Leaver effective time until evidence of blocked access | Measures residual access |
| **Inconsistent replica count** | Replicas outside desired state within scope | Data blind spots |
| **Account-linking exceptions** | Unlinked or ambiguously linked accounts | Risk of wrong subject |
| **Unresolved replication incidents** | Incidents past remediation SLA | Accumulating operational risk |
| **Stale authorization evidence** | Access decisions relying on overly stale claims/sessions | Gap between directory and apps |
| **Workload owner coverage** | Proportion of service identities with valid owners | Reduces orphaned principals |

**Never set one universal SLA number across all components** and assume AD/LDAP guarantees it natively. Define targets by **site, change type, sensitivity, and final access path**.

For example, staging a Joiner user may allow longer convergence than revoking production admin access in an urgent incident. Systems requiring near-instant revocation must enforce **checks at the enforcement point**, rather than relying solely on eventual consistency.

## 23. Comprehensive Scenario: Joiner, Mover, and Leaver Across Two Sites

Suppose an enterprise operates DC-A in Hanoi and DC-B in Ho Chi Minh City, a directory-integrated IdP, and a SaaS app with SCIM provisioning.

### 23.1. Joiner – First Day of Work

Employee **Lan** starts on Dec 1, 2026.

- HRIS confirms source, effective date, Finance department, and manager.
- IAM creates the account on DC-A and assigns the `FinanceReaders` group.
- DC-B has not received the change due to a brief WAN disruption.
- In HCMC, the user tries signing into an app querying DC-B and gets a user-not-found error.
- Operations checks replication instead of creating a second account for Lan.
- Once DC-B converges, the IdP and app receive proper data; reconciliation verifies accurate account/rights.

**Conclusion:** creating an account successfully on DC-A does not mean every query point already sees the user.

### 23.2. Mover – Transferring to Operations

Three months later, Lan transfers from Finance to Operations:

- IAM removes `FinanceReaders` and adds `OperationsReaders` in the directory.
- One site receives the update late; the IdP retains Finance claims in an existing session.
- SaaS still holds `FinanceReportRead` despite current directory claims changing.
- Reconciliation flags `EXTRA_ACCESS` in SaaS and triggers revocation.
- For sensitive data, APIs verify live permissions rather than trusting stale tokens alone.

**Conclusion:** group replication and updating app tokens/roles are separate steps. Step-up auth, if present, only increases authentication assurance; **it never substitutes for revoking permissions**.

### 23.3. Leaver – Departure

Lan leaves at 18:00 per HRIS:

- IAM issues account disable on a writable DC while simultaneously deprovisioning SaaS.
- DC-B has a replication error and still reflects pre-18:00 state.
- Emergency offboarding blocks IdP/SaaS sessions where supported, revokes sensitive app roles, and opens an exception for DC-B.
- After connectivity recovers, DC-B receives the change; operations reads back state and compares against desired state.
- Audits record **requestedAt, appliedAt, verifiedAt**, blocked paths, and closed exceptions.

**Conclusion:** looking solely at a "disable user succeeded on DC-A" log does not suffice to prove Leaver completion.

## 24. Directory Replication Implementation Checklist

| Question | Expected evidence |
| --- | --- |
| Are in-scope domains, DCs, sites, and partitions identified? | Managed topology and DC inventory |
| Are AD DS replication, LDAP queries, and SCIM provisioning distinguished? | Data flow diagrams and owners |
| Is GC/RODC data scope understood? | Partition/attribute/credential caching policies |
| Are site links, schedules, and WAN capacity configured appropriately? | Per-site health and latency |
| Are USN/invocation ID/metadata tracked in proper context? | Replication reports without raw cross-DC USN comparisons |
| Are tombstones and long-offline DCs monitored? | Alerts and lingering-object runbooks |
| Are AD DS-supported backup/restore workflows in place? | Tested backups and approved runbooks |
| Do connectors use least privilege to read/write the directory? | Roles/ACLs, inventory, and audits |
| Are privileged replication permissions protected? | Access reviews, monitoring, credential security |
| Is source-of-truth synchronized per attribute? | HRIS/IGA ownership and conflict handling |
| Is latency measured from HRIS to each critical replica? | `EffectiveAt`, `appliedAt`, `verifiedAt` |
| Is account linking verified via persistent IDs? | `identityId`, scoped `objectGUID`/`SID`, target IDs |
| Does Joiner avoid duplicate accounts during lag? | Idempotent retries and identity verification |
| Does Mover remove old groups/roles across all necessary targets? | Desired vs. observed, reconciliation |
| Does Leaver block tokens/sessions independent of the directory? | Session controls, SCIM/APIs, and audits |
| Are GC, token caches, and SSO checked for sensitive access? | Appropriate live permission check policies |
| Are service accounts/gMSAs and owners governed? | Inventory, permissions, and credential lifecycles |
| Are unreadable replicas/connectors reported as `UNKNOWN`? | Completeness flags and owned exceptions |
| Have WAN outages and DC restores been tested? | Incident plans and test results |
| Are KPIs tracked for latency, failures, backlogs, and residual access? | Risk- and site-based dashboards |

## 25. Common Misconceptions

1. **"LDAP includes a single built-in replication algorithm."** LDAP is an access protocol; replication mechanisms are product-defined.
2. **"Writing to one DC means every DC updated."** Replication can lag or fail.
3. **"A higher USN means a newer DC."** USN only has meaning within a DC/database context, not as a global counter.
4. **"Multi-master means any attribute/operation can be written on any DC."** Account for FSMO, schemas, partitions, and permissions.
5. **"The Global Catalog stores every attribute of every domain."** GC stores a partial set of attributes for other domains per AD design.
6. **"An RODC can write all user changes like a writable DC."** RODCs follow a read-only model with specific replication rules.
7. **"Deleting a user on one DC means it cannot remain on an old DC."** Deletion metadata and lingering objects must be managed.
8. **"Replication is backup."** Erroneous deletions and bad configs also replicate.
9. **"Completed AD replication means SaaS is disabled."** SCIM/APIs and local accounts have separate pipelines.
10. **"Disabling at the IdP automatically terminates all OIDC/Kerberos sessions."** Sessions and tickets/tokens have distinct lifecycles.
11. **"Removing a group means no effective permissions remain."** Old tokens or local roles may persist.
12. **"Forcing sync fixes every IAM error."** Wrong sources, mappings, JIT accounts, or caches require different fixes.
13. **"Not seeing an account on one replica means it was deleted."** Could be lag, wrong partition, partial GC, or query failure.
14. **"Replication knows which HRIS update is correct."** Technical conflict resolution never replaces business source of truth.
15. **"A service account must become a Leaver along with its owner."** Workloads have their own lifecycles; focus on owner transfer and revoking the former owner's access.

## 26. Self-Assessment Questions

1. What need does directory replication address, and why is it not synonymous with LDAP search or backup?
2. Distinguish writable AD DCs, Global Catalogs, and Read-Only Domain Controllers.
3. How do Domain naming contexts, Configuration, and Schema partitions differ?
4. Why can intra-site and inter-site replication exhibit different latencies?
5. Why should you not compare USNs across two DCs to decide which replica is fresher?
6. What do Invocation ID, high-watermark, and up-to-dateness vectors help manage?
7. In multi-master setups, what IAM risk arises when two DCs edit the same department?
8. Why does conflict resolution not guarantee the final attribute matches the authoritative HRIS value?
9. What problem do tombstones/deletion metadata solve, and when do lingering objects typically appear?
10. How does OpenLDAP syncrepl differ from assuming a universal replication mechanism across all LDAP systems?
11. Why might a new user fail to log into DC-B after their account was created on DC-A?
12. When Mover removes a Support group on one DC, which additional layers need verification before concluding access is revoked?
13. Why does Leaver require SCIM/APIs, session revocation, and app checks rather than just disabling the directory user?
14. If hybrid sync reads an unconverged DC, how can cloud IdP or SaaS apps be impacted?
15. A gMSA owner leaves the company. What steps reduce risk without disrupting the workload?
16. When a replica appears broken, why should you not arbitrarily restore a snapshot?
17. Which metrics measure end-to-end directory latency and residual access?
18. If AD replication is healthy yet SaaS still holds old roles, which layer should be investigated?

## 27. Key Takeaways

**Directory replication** replicates **objects, attributes, and changes** across replicas of a directory service to improve availability and serve distributed lookups. In **AD DS**, understanding **DCs, domains/sites/partitions, topology, USNs, invocation IDs, metadata, and deletion lifecycles** enables diagnosing inconsistencies; in **OpenLDAP**, understand **syncrepl** and dedicated provider/consumer configs. **LDAP does not imply a single replication protocol.**

For IAM **Joiner–Mover–Leaver**, replication is just one layer in the update flow. **HRIS/IGA** establishes identities and business states, the **directory** holds a copy of data, **IdP/SSO** handles authentication, **SCIM/APIs** manage app accounts, **RBAC/ABAC** govern permissions, and **reconciliation/audits** prove permissions were granted, updated, or revoked. Because data can temporarily diverge and sessions/tokens have independent lifecycles, **a successful write on one DC does not prove all access paths are blocked**. Safe designs monitor convergence, handle exceptions, protect privileged replication rights, and verify actual permissions to curb **orphaned accounts, privilege creep, and residual access**.
