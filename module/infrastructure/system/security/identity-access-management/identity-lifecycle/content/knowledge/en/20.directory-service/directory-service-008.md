# Directory Availability in IAM: Maintaining Ready Directory Services and Trustworthy Identity State

**Directory availability** is the capability of a **directory service** to keep serving essential identity system operations—such as searching objects, looking up attributes, verifying account information, retrieving groups, or recording changes—**on time, within the right scope, and with sufficiently reliable results**. In an enterprise, the directory may be **Active Directory Domain Services (AD DS)**, an **LDAP**-based directory service, or the managed directory component of an identity platform.

Availability is not proven merely by a server keeping an LDAP port open or responding on the network. Users can fail to sign in if **DNS cannot locate a Domain Controller (DC)**, **Kerberos/KDC is down**, **TLS certificates expire**, **replicas lack recent updates**, or **the IdP cannot retrieve attributes needed for policies**. Conversely, an operational directory server may still return **an employee's old role after a transfer** or **an active status for a departed worker** if synchronization lags.

This lesson belongs to the **Directory service** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** on **Joiner–Mover–Leaver (JML)** identity lifecycle management: user verification, account creation, access provisioning, reviews, and revocation when roles or employment relationships change. An available directory service with controlled **data freshness** keeps **IdP/SSO, SCIM, RBAC/ABAC, service accounts, and auditing** functioning accurately. When designing HA/DR, the objective is not only "never interrupting logins" but also **never sustaining policy-violating residual access**.

**Core message:** Directory availability must be evaluated across **service reachability, data quality, change freshness, and IAM policy enforcement effectiveness**. A system that is "still up" yet misses Leaver events or serves stale permissions creates severe security risk.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain directory availability and distinguish **uptime, operational readiness, latency, consistency, and data freshness**.
2. Identify dependencies including **LDAP/LDAPS, DNS, Kerberos, IdP/SSO, networking, TLS, databases, and replica sync**.
3. Design **multi-node, multi-site, failure-detection, and connection-failover** models suited to directory services.
4. Assess why **replication lag**, caches, and out-of-order events can prevent Joiner/Mover/Leaver from reaching desired states.
5. Determine which operations may continue in **degraded mode** without inadvertently **failing open** for sensitive access.
6. Build monitoring plans grounded in **SLIs/SLOs, synthetic probes, readback, and sync health**.
7. Describe **backup, disaster recovery, failover testing, and consistency recovery** procedures.
8. Connect availability decisions to **least privilege, MFA, RBAC/ABAC, SCIM, service accounts, and audit evidence**.

## 2. Which Functions Does a Directory Service Provide?

A **directory service** is typically a structured data store and access interface for **users, groups, computers, service accounts, and related attributes**. Platforms may use different protocols/mechanisms:

| Function | Example | Impact when unavailable |
|---|---|---|
| **User/object lookup** | Finding accounts by ID, DN, or attributes | Applications cannot map identities |
| **Group/role-related attribute lookup** | Fetching memberships or department info | Policies lack data or rely on stale data |
| **Authentication dependency** | Appropriate LDAP bind or AD/Kerberos | Logins may fail even while apps stay up |
| **Writing changes** | Creating users, disabling accounts, editing groups | Joiner/Mover/Leaver events stall or fail |
| **Replication** | Syncing objects across DCs/replicas | Different nodes return divergent data |
| **Discovery and connectivity** | DNS SRV, service names, TLS endpoints | Clients cannot locate healthy servers |
| **Data for IdP/IAM** | Syncing users/groups from directory to IdP | Claims or login status may become stale |
| **Inventory/reconciliation** | Reading back account and permission state | Cannot verify provisioning/revocation finished |

**LDAP** is a protocol for accessing directory data; an **LDAP server** does not necessarily share AD DS's architecture. For **AD DS**, many identity operations also depend on **DNS, Kerberos/KDC, Global Catalog (GC), DCs, and specialized coordination roles**. A cloud directory platform has a different HA model and may not expose underlying DCs/replicas to administrative users.

**Never equate:** "Directory online" ≠ "IdP working" ≠ "SSO logins work" ≠ "SCIM finished syncing" ≠ "User holds exact entitlements."

## 3. Multiple Dimensions of Availability

A directory system may succeed along one dimension while failing along another.

| Dimension | Question to answer | Failure example |
|---|---|---|
| **Reachability** | Can clients reach the right directory endpoint? | Network partition, firewall, wrong DNS |
| **Service readiness** | Can the endpoint perform required LDAP/Kerberos operations? | TCP opens, yet bind/query fails |
| **Authentication availability** | Can users/apps authenticate per policy? | KDC down, invalid TLS trust |
| **Read availability** | Do user/group queries return suitable results? | Overloaded replica or broken index |
| **Write availability** | Can users be created/disabled and groups edited on writable nodes? | Only read-only replicas remain |
| **Consistency/freshness** | Do results include changes required at the current moment? | Leaver disabled on DC A, yet DC B hasn't received it |
| **Authorization correctness** | Do RBAC/ABAC decisions use valid current state? | Stale role cache still grants access |
| **Recoverability** | Can data and services be restored within committed targets? | Corrupt backup or untested runbook |

### Example Difference Between Uptime and Readiness

A DC accepts TCP connections on the LDAPS port; infrastructure dashboards show "healthy." Yet group queries on that DC time out due to overload, and **services needed for SSO fail**. From the user's perspective, the directory is **unavailable**, even though the host is online.

Another scenario: a new user is created on DC A, yet an application querying DC B does not see them yet. **Read availability may remain high, while data freshness fails Joiner targets.** For a Leaver, stale data can keep access paths open past deadline.

## 4. Reference Architecture: Dependency Layers

~~~mermaid
flowchart TD
    H["HR / VMS<br/>JML event source"] --> I["IAM / IGA<br/>Identity + desired entitlements"]
    I --> W["Provisioning<br/>LDAP / API / SCIM"]
    W --> D1["Directory node / DC A<br/>Site 1"]
    W --> D2["Directory node / DC B<br/>Site 2"]
    D1 <-->|"Replication and state"| D2
    N["DNS / service discovery"] --> D1
    N --> D2
    D1 --> P["IdP / Kerberos / SSO"]
    D2 --> P
    P --> A["Applications / APIs<br/>RBAC + ABAC"]
    I --> A
    A --> O["Audit, readback, and<br/>reconciliation"]
    D1 --> O
    D2 --> O
    O --> I
~~~

This is a **conceptual model**. Some directory services use multiple writers; others use leader/replica, asynchronous sync, managed control planes, or other mechanisms. **Do not force one topology onto every product.** Design must clarify **which nodes accept reads/writes, consistency guarantees, replica capabilities, client failover, and recovery procedures**.

### Pre-Deployment Architectural Questions

- Which applications require **LDAP bind**, which use **Kerberos/SSO**, and which only receive accounts via **SCIM**?
- If Site A loses connectivity, can Site B handle **reads, authentication, and writes**, or only a subset?
- Which specialized Global Catalog/roles does the business depend on, and are they location-sensitive?
- When is a Leaver change considered **in effect across permission-enforcement points**?
- When the directory is unreachable, how do IdP/applications handle **existing sessions, new users, admin access, and refresh tokens**?
- Is observing **actual state** across DCs, IdP, and application targets consistent?

## 5. The Access Path Depends on More Than LDAP

With AD DS, a single sign-in flow may involve **DNS service discovery, DC locator, Kerberos KDC, time synchronization, trusts, and LDAP/GC**. Checking a single network port does not reflect the whole picture.

| Dependency | Role | Visible symptoms on failure |
|---|---|---|
| **DNS A/AAAA/SRV** | Locate site/domain-appropriate DCs/LDAP/Kerberos | Cannot locate DC, wrong-site routing |
| **Network connectivity** | Path among clients, DCs, IdP, and sites | Timeouts, partial service loss |
| **LDAP/LDAPS** | Query and update directory per policy | Bind/search/write errors |
| **Kerberos/KDC** | Issue and validate tickets in AD/realm | Cannot acquire tickets or auth failures |
| **System clocks** | Skew limits and ticket/certificate validity windows | Kerberos or TLS failures from clock skew |
| **TLS/certificate chain** | Protect directory connections and verify servers | Clients reject LDAPS/StartTLS |
| **GC and forest data** | Support certain AD queries/group logins | Specific lookups or membership checks impacted |
| **Replication/DB** | Ensure needed data reaches nodes | Account/group divergence across replicas |
| **Service credentials** | App clients connecting and querying the directory | Bind fails when secret/certificate expires |
| **IdP/SSO/applications** | Consume identity info and enforce access | Directory healthy while login/authz fails |

### 5.1. DNS and Site Awareness

In AD, clients and services can use **DNS SRV records** alongside DC/site selection mechanisms. If SRV records are stale or DNS fails to resolve, clients may connect to distant DCs, increasing latency or hitting suboptimal nodes.

**Never create a simple DNS alias and consider it sufficient HA** if clients actually use a different discovery mechanism. Inspect resolver behavior, TTLs, caches, network segmentation, and query types for every client.

### 5.2. LDAP Bind, TLS, and Kerberos

LDAP is used to read/update directories and supports bind operations. In AD, many domain logins are handled via **Kerberos** rather than apps sending passwords directly over LDAP.

For connections requiring protection, use **LDAPS or LDAP StartTLS** per product/policy, verifying hostnames and certificate chains; never "fix availability" by disabling TLS verification or falling back to sending credentials over insecure connections.

## 6. High Availability: Multiple Nodes and Failure Domains

**High Availability (HA)** aims to sustain service when a component fails. Design must eliminate **single points of failure** within feasible bounds without introducing unmanageable operational complexity.

| Layer | Common measures | Limitations to evaluate |
|---|---|---|
| Directory nodes | Multiple DCs/replicas or HA clusters per product | All nodes may share one network, storage array, or bad config |
| Site/zone | Distributed across sites/fault domains | Replication, latency, write capability, inter-site links |
| DNS | Multiple resolvers, validated service records | DNS caches or site configs may still misroute |
| KDC/GC/roles | Distributed services suited to AD specifics | Not all roles fail over instantly and automatically |
| Certificates/secrets | Renewal and rotation plans | Simultaneous certificate expiry can still cause outages |
| Clients | Endpoint failover, timeouts, retries | Bad retries can trigger request storms or duplicate writes |
| Network | Redundant paths, proper routing | Network partitions can cause inconsistent data |
| Operations | Monitoring, runbooks, owners, drills | HA on a diagram does not prove real failover |

### 6.1. Read Replicas Are Not Equivalent to Writable Nodes

Some directories deploy **read-only replicas**. In AD, a **Read-Only Domain Controller (RODC)** has distinct mechanisms and constraints; it cannot be assumed to replace a writable DC for all provisioning tasks.

If only read-only replicas survive, **users may continue certain lookup/login operations**, while **disabling accounts, editing groups, or creating users** may be disallowed on that node. Assess reachability to writable DCs and change propagation to access-enforcement points.

### 6.2. Not All Roles Have Identical Redundancy

AD DS uses **FSMO roles** for specialized functions. Multiple DCs allow routine operations to continue when one node fails, yet **specific operations** can be impacted if a role or path to it is unavailable.

Never claim "two DCs make every operation HA." Inventory **role-dependent functions**, define fault tolerance per operation, and test accordingly. Transferring or seizing roles must follow explicit administrative procedures—never automatically triggered by a brief probe timeout.

## 7. Replication: Available, Yet Data May Be Stale

**Replication** copies directory data across nodes. It improves availability during node failures while introducing **unpropagated changes** and **inconsistent authorization decisions**.

### 7.1. Time from Write to Observation

Suppose IAM writes a change on DC A at `t0`:

~~~text
t0:  HR/VMS emits Leaver
t1:  IAM writes user disabled / removes groups on DC A
t2:  DC B still holds old record because replication hasn't finished
t3:  IdP or app queries DC B -> observes stale state
t4:  Replication to DC B completes
t5:  Caches/sessions at application finally refresh or expire

The interval t1 → t5 is the risk window to evaluate,
not merely the API returning "success" at t1.
~~~

**Replication lag** is not automatically an outage, yet latency can exceed business thresholds when users need new access immediately or when organizations enforce tight revocation deadlines.

### 7.2. Read-After-Write and Consistency

Directory systems offer differing consistency guarantees. A successful write on one node **does not guarantee all replicas reflect the change immediately**. For critical processes:

1. Write changes at the proper writable endpoint.
2. Check what the response means: accepted, committed locally, or synced.
3. Read back from the endpoint **the IdP/application actually uses**, not only the same write source.
4. Assess replication and downstream caches/sessions.
5. If unmet, retain **`PENDING_VERIFICATION`/`DEGRADED`** state and apply compensating controls per policy.

In AD, replication algorithms and object/attribute conflict resolution have specific rules; never lump all LDAP models into "eventual consistency definitely settles in seconds."

### 7.3. Reconciliation and Authoritative Sources

A replica or connector may receive late events. IAM must know the **authoritative source per attribute**, version, or effective timestamp to prevent:

- Late-arriving Joiner events reactivating a Leaver.
- Mover from a prior department overwriting a new role.
- Groups removed in one place getting re-synced from stale data.
- Expired contractors keeping local grants via sponsor or app.

**High availability cannot compensate for poor data quality.** An HA system synchronizing wrong permissions faster is still insecure.

## 8. Availability and the Boundary Between Authentication and Authorization

When a directory is temporarily unavailable, many applications want caches to avoid disrupting users. However, clarify **what is cached, when it may be used, and whether it risks preserving revoked access**.

### 8.1. Distinct Scenarios

| Scenario | How systems may continue | Risk |
|---|---|---|
| User holds an active valid session | Certain actions may work within approved session lifetime | Permissions/engagement changed after session creation |
| User initiates a new login | IdP may require directory to authenticate/check status | Cannot confirm account remains valid |
| API checks permissions per request | If policy store/attributes are down, deny or use approved mode | Fail-open may grant expired rights |
| Previously signed-in device | May support local offline sign-in per platform | Device sign-in does not equal new network/API access |
| Workload holds valid credentials | Machine-to-machine traffic may continue per token TTL | Revoked machine account/secret not yet seen by cache |
| Leaver just took effect | Must block ungrounded access | Stale replicas/sessions/tokens still trusted |

**Safety principle:** Never automatically turn "directory unavailable" into "allow all." For sensitive actions or when user eligibility cannot be proven, policy should choose **fail-closed or safe degraded functionality**. For low-risk functions, organizations may permit continuing already-authenticated sessions within **approved bounds**, provided cache age, exception lists, and emergency Leaver blocking are explicitly defined.

### 8.2. Offline Sign-In Differs from Online Permissions

Enterprise devices may use **cached credentials/offline logon**. Users may enter the OS when disconnected from the directory per configuration, yet that **does not prove they still hold rights to call APIs, open sensitive network shares, or use VPN**.

If someone becomes a Leaver while their laptop is offline, enforce dedicated policies for **local machine access, data encryption, device management, certificates, sessions, and revocation upon reconnect**. Directory disabling alone cannot cover everything.

## 9. Designing a Safe Degraded Mode

**Degraded mode** is a state where only partial functionality remains while continuing to operate under pre-defined policies.

| Function | When directory cannot verify fresh data | Design action to consider |
|---|---|---|
| New login to sensitive system | Insufficient account/policy state | Reject or require approved alternative verification |
| Display profile lookup | Short-lived low-sensitivity cache possible | Bound cache age and use only non-privilege attributes |
| Granting new admin rights | Uncertain current privileges | Defer or block; separate emergency mechanism |
| Revoking Leaver access | Target unavailable for writes | Escalate priority; block at controllable adjacent layers |
| Workflows running with old tokens | Tokens may remain valid per RS rules | Enforce token lifetimes and live status checks when needed |
| Group/permission updates | Cannot write to writable directory | Controlled queuing with post-recovery reconciliation |
| Production service accounts | Critical operational dependencies | Fallback plans avoiding privilege expansion or secret exposure |

### 9.1. Recovery Priority Order

An illustrative model:

1. **Block unauthorized access:** ensure critical privileges do not fail open during directory errors.
2. **Maintain verifiable valid authentication paths:** backup nodes, working KDC/IdP, valid trusts.
3. **Maintain/restore security-write capability:** disable users, revoke groups, process Leaver events.
4. **Reconcile replicas and caches:** ensure application read endpoints observe current state.
5. **Drain backlogs:** process Joiner/Mover/Leaver in valid order and version.
6. **Verify business flows:** test end-to-end login and authorization using test data.

Exact ordering depends on risk and architecture. **Never treat "the server rebooted" as "all of IAM has recovered."**

## 10. Directory and IdP/SSO: Who Depends on Real-Time Queries?

Not every IdP must query LDAP on every login. Common designs:

- IdP queries the directory directly for authentication or attributes.
- IdP **syncs data** to an internal store and serves sessions from snapshots.
- IdP uses **federation** to another authentication system.
- Applications hold local accounts and use SSO only when needed.
- Clients present AS-issued JWTs verified locally by RSs without calling the directory.

Each model alters **dependency chains and revocation limits**.

| Architecture | Availability benefit | Risks to manage |
|---|---|---|
| IdP queries directory directly | Decisions can use fresh data if queries succeed | Directory outage impacts logins immediately |
| IdP has its own synced store | Logins can continue during brief directory outages | Accounts/groups/Leavers may be stale |
| Self-contained JWTs | RSs can validate tokens when AS/directory fails | Old tokens stay valid until expiry without extra checks |
| Token introspection/status checks | RSs verify near-real-time status | Network/AS dependency and introspection caching |
| Local app accounts | Reduces login dependency for certain systems | Out-of-IAM accounts easily missed on Leaver |

**Document source-of-truth and final authority explicitly.** Particularly with caches or self-contained tokens, enforce lifetimes and termination mechanisms aligned with committed revocation SLAs.

## 11. Directory Availability in the Joiner Lifecycle

A new hire is HR-approved, identity proofing passes, and IAM requests account creation. If the directory lacks full readiness:

- User creation succeeds on Node A, yet isn't visible on Node B queried by the IdP.
- The account is created, yet role groups have not synced.
- The user receives activation instructions, yet login fails.
- The user reaches the IdP, yet the target app hasn't received the account via SCIM.
- The account is pre-start-date, yet a cache/default group opens access early.

### Verifying Readiness for Joiner

1. Confirm event from authoritative HR/VMS source with exact identity and effective timestamp.
2. Verify account creation in the directory **with a stable ID** and proper status.
3. Verify data appears at **the read endpoint used by the IdP/connectors**.
4. Verify baseline groups/attributes and desired permission set.
5. Read back account and entitlements at mandatory SCIM/API apps.
6. Verify the user can authenticate per policy at the permitted time.
7. Separate states **`PROVISIONED`**, **`PENDING_REPLICATION`**, **`PENDING_APPLICATION`**, and **`READY`** rather than simply reporting "created."

**Never blindly retry CREATE for a new user** when querying another replica doesn't show the account yet. Use idempotency and identity–account mappings to avoid duplicate creation due to replication lag.

## 12. Directory Availability in the Mover Lifecycle

An employee transferring departments or locations may still log in successfully yet retain **old privileges** because groups haven't synced or apps hold pre-change tokens.

| Scenario | Symptom | Control |
|---|---|---|
| New group hasn't reached IdP's read DC | User lacks permissions for new duties | Monitor replication and read endpoints |
| Old group not yet removed on a replica | User keeps prior privileges | Read back along actual access paths |
| Group updated, yet app holds cache | Application still applies old role | Cache TTL policies, invalidation, reconciliation |
| Old token holds old claims | API still accepts expired rights | Bound token lifetimes / live status checks |
| Wrong department/site source | Syncs fast, yet grants wrong access | Authoritative source, versions, reviews |
| Lost writable directory | Cannot update permissions | Controlled queues, exceptions, risk reduction |

**Mover must compute both permissions to add and permissions to revoke.** Never mark the event "complete" simply because the new group appeared. Confirm old groups/rights are no longer effective at apps and APIs once ungrounded.

## 13. Directory Availability in the Leaver Lifecycle

**Leaver is the most critical test of combining availability and security.** If the directory is unavailable to disable accounts or fails to sync status, someone whose employment ended may still access resources.

~~~mermaid
sequenceDiagram
    autonumber
    participant H as HR / VMS
    participant I as IAM / IGA
    participant A as Directory A (writable)
    participant B as Directory B / replica
    participant P as IdP / SSO
    participant R as App / API

    H->>I: Leaver event with effective timestamp
    I->>A: Disable user + revoke grants
    A-->>I: Write accepted / committed on A
    A-->>B: Asynchronous replication
    I->>B: Read back at access-serving endpoint
    B-->>I: May still hold stale state
    I->>I: Hold PENDING_VERIFICATION state
    I->>P: Revoke sessions/tokens per supported mechanism
    I->>R: Revoke entitlements / local sessions
    B-->>I: Updated state after replication
    I->>B: Re-read back
    B-->>I: Disabled + grants revoked
    I->>R: Verify effective permissions at app
    R-->>I: Access denied per policy
    I->>I: Close only when mandatory criteria met
~~~

### 13.1. Do Not Check Only `user.disabled`

A `disabled=true` flag in the directory **does not prove**:

- Old JWT access tokens are invalidated at RSs.
- Local application sessions are terminated.
- Personal access tokens, API keys, or machine credentials are revoked.
- Direct shares and app roles are gone.
- Replicas/connectors have received the updated state.

Leaver plans must cover **IdP/SSO, SCIM/APIs, sessions/tokens, RBAC/ABAC, app permissions, and related service accounts**. Until evidence arrives from mandatory targets, workflows must hold an appropriate state with an assigned owner.

### 13.2. During an Outage Preventing Revocation Writes

If the directory cannot immediately disable the account, IAM must **raise errors and prioritize compensating controls at controllable layers** per policy—such as revoking sessions/tokens in the IdP, blocking the account in applications, or locking VPN/ZTNA or physical access. These measures must be verified and do not substitute for updating the directory. Upon recovery, resume writes, read back, and reconcile end-to-end.

## 14. Service Accounts and Hidden Operational Dependencies

Directories are regularly accessed by **service accounts, bind accounts, or workload identities**. These accounts have lifecycles distinct from workforce personnel.

| Scenario | Availability risk | Control |
|---|---|---|
| Bind account password/secret expires | Mass application LDAP bind failures | Owner, secret management, rotation, testing |
| Service account disabled by mistake | Provisioning/IdP sync halts broadly | Map workload dependencies, change control |
| LDAPS certificate expires | Clients reject secure connections | Monitor expiry, renew, read back |
| Sync job relies on single credential | Operational single point of failure | Policy-compliant credential recovery plan |
| Service account operator leaves | Machine account loses owner; secret may be known | Transfer owner, assess rotation and admin rights |
| Excessive directory privileges | Leaked credential enables out-of-scope edits | Least privilege, read/write separation, scope limits |
| Continuous bind retries on error | Overloads directory or locks accounts | Backoff, circuit breakers, alerts |

**Never use domain admin accounts as routine directory-reading bind accounts** when only lookups are required. Client/service account rights must be minimal and auditable. On the other hand, **never recklessly delete a service account** serving production workloads just because its creator left; identify the workload/owner and safely manage permissions and credentials.

## 15. Monitoring Directory Availability with SLIs and SLOs

A **Service Level Indicator (SLI)** measures actual service quality; a **Service Level Objective (SLO)** is the agreed target for that indicator. For directories, monitor both **authentication experience and state freshness**, not merely host pings.

| SLI | Suggested measurement | Failure signal |
|---|---|---|
| **Directory query success** | Rate of valid binds/searches completing within threshold | Timeouts, LDAP errors, expected object missing |
| **Authentication dependency health** | Test transactions using safe test accounts | Broken LDAP/Kerberos/IdP login |
| **Query latency** | Appropriate percentile latency per site | Remote site, overload, index issues |
| **Write success** | Create/edit/disable test objects in permitted environment | No writable endpoint, policy failures |
| **Replication freshness** | Age of updates not yet reaching replicas; replication health | Group/Leaver lagging past threshold |
| **DNS/service discovery correctness** | Returns site-appropriate endpoints, valid DNS SRV | Wrong or unhealthy DC selected |
| **TLS readiness** | Secure handshake, valid certificate/hostname | Expired cert, broken trust chain |
| **End-to-end IAM readiness** | IdP→app test with limited-privilege test account | Directory green while login/app fails |
| **JML convergence** | From event until target access reflects desired rights | Stuck Joiners, stale Mover rights, active Leavers |
| **Deprovision verification coverage** | Percentage of mandatory targets with readback | Request succeeded, yet actual access unknown |

### 15.1. Reliable Synthetic Probes

**Synthetic monitoring** should simulate real operations, such as querying a test object or authenticating via a permitted channel—not merely opening a TCP socket to an LDAP port.

Probe pattern:

~~~text
Per site, on an appropriate schedule and rate limit:
  1. Resolve directory DNS names / service discovery.
  2. Connect to permitted endpoint over TLS where applicable.
  3. Perform bind/test auth using restricted test credentials.
  4. Query sentinel record: expected ID, groups/attributes.
  5. Measure latency, error codes, and exact endpoint hit.
  6. Check replication/freshness from appropriate management sources.
  7. Emit metrics and alerts; never log passwords or tokens.
~~~

**Probe credentials** must be protected, owned, and scoped appropriately (read-only); avoid generating traffic that adds load or locks accounts en masse during incidents. For **write/disable** tests, use test objects inside approved scopes/tenants with cleanup—never run them against real user accounts.

### 15.2. Alerts Must Reflect Impact

One failed DC might not cause an outage if remaining nodes serve clients. However, it may **lose write capability or increase replication lag**, causing Leavers to miss SLA. Alerts should classify **node failure, site loss, lost capability, sync lag, and sensitive access impact**.

## 16. Measuring Data Freshness and JML Convergence

A directory may meet read SLOs yet miss **permission convergence** goals. Track the lifecycle from **authoritative event to application outcome**.

~~~mermaid
flowchart LR
    E["JML event<br/>HR / VMS"] --> I["IAM policy<br/>Desired state"]
    I --> W["Directory write<br/>Committed state"]
    W --> P["Replication<br/>Replica state"]
    P --> D["IdP / SSO / Connector<br/>Consumed state"]
    D --> A["Applications / APIs<br/>Effective access"]
    A --> V["Readback + audit<br/>Verified convergence"]
~~~

### 16.1. Timestamps to Distinguish

| Milestone | Meaning |
|---|---|
| `eventReceivedAt` | IAM received the event from source |
| `effectiveAt` | Timestamp when change must take effect per policy |
| `directoryWriteAt` | Write operation confirmed at write endpoint |
| `replicaVisibleAt` | Relevant read endpoints observe the change |
| `idpAppliedAt` | IdP/connector applies new state |
| `appAppliedAt` | Application updates account/permissions |
| `accessVerifiedAt` | Actual permissions have been verified |
| `closedAt` | Workflow closed after criteria met |

**Latency from event to write command** differs from **latency to actual permissions**. For Leavers, set verification targets anchored to **`effectiveAt` and security requirements**, not just API response speed KPIs.

### 16.2. Readback Must Target the Right Endpoints and Sources

If IAM writes to DC A and reads back only from DC A, checks may PASS while the IdP queries an unsynced DC B. Therefore, readback must account for **actual access paths and mandatory replicas/targets**.

If every replica cannot be queried directly, apply approved indirect verification or compensating controls; never claim full verification when observing only a single source.

## 17. Backup and Disaster Recovery (DR) Planning

HA sustains service during component failures, yet **does not replace backups**. Accidental deletions, ransomware, bad config changes, or corruption can **propagate across replication to many nodes**. To recover, organizations need a **Disaster Recovery (DR)** plan tailored to each directory type.

| Item | Preparation needed |
|---|---|
| **Backups** | Protected copies via supported backup methods, covering directory and critical configs |
| **Recoverability** | Periodic restore drills in isolated environments following vendor procedures |
| **RTO** | Target recovery time to restore service per impact tier |
| **RPO** | Maximum acceptable data loss window per policy |
| **Trusts/keys/certificates** | Secure recovery plans for secrets/keys/certs with clear ownership |
| **DNS/network** | Recovery sequencing for essential dependencies |
| **Replication** | Plan to reintroduce replicas safely without propagating bad data |
| **IAM connectors** | Restarting sync, draining backlogs, handling late events |
| **Audit/forensics** | Logs, change trails, and post-incident investigation readiness |

### 17.1. Active Directory Specifics

Restoring AD DS must follow **vendor-supported backup/restore methods**, including **system state**, DC status, replication, retention limits, and proper recovery modes. Never copy database directories or restore arbitrary VM snapshots into production without evaluating risks like **replication inconsistency/USN rollback** and version safeguards.

Object recovery, **authoritative/nonauthoritative restores**, domain/forest recovery, or FSMO handling are specialized operations requiring tested runbooks and authorized personnel. This lesson omits direct recovery commands to avoid environment damage.

### 17.2. Recovery Does Not End at "LDAP Service Is Up"

After restoring:

1. Verify DNS, network, TLS/Kerberos, and that directory endpoints actively serve requests.
2. Verify replication, data state, and health of every node/site.
3. Reconcile JML events that occurred during the outage/recovery window.
4. Never replay old events in ways that reactivate Leaver accounts or restore old groups.
5. Reconcile IdP/SCIM/applications, tokens/sessions, and effective permissions.
6. Archive recovery evidence, remaining risks, and sign-off to fully reopen services.

## 18. Runbook for Handling Directory Unavailability

An incident response workflow should separate **detection, containment, recovery, and permission verification**.

### Phase A — Scope the Outage

- Is the failure on **one DC**, one site, the entire directory, DNS, KDC, or specific applications?
- Are clients failing on **bind/search, Kerberos, password changes, group lookups, or provisioning**?
- Is impact specific to new users, existing users, service accounts, or admins?
- Which **urgent Leaver/lock** events are queued?
- Has traffic actually failed over to healthy endpoints?

### Phase B — Protect and Mitigate Impact

- Ensure **no downgrade to unencrypted LDAP** or disabling TLS/SSO checks just to "get things running."
- Enforce approved degraded-mode policies; block sensitive actions when state is unverifiable.
- For urgent Leavers, evaluate **blocking at IdP, RS, VPN/ZTNA, or applications** if the directory cannot accept writes.
- Curb retry storms using bounded backoff; protect probe/service account credentials.
- Assign an incident coordinator and maintain a status-change log.

### Phase C — Remediate Root Cause

- Inspect DNS and endpoint discovery; rule out wrong site/host routing.
- Inspect network paths, TLS, certificates, system clocks, and Kerberos where applicable.
- Assess load, connection pools, timeouts, storage, and services on failing nodes.
- Inspect writable endpoints, replication health, backlogs, and firewall rules.
- Redirect clients/fail over per supported runbooks; avoid ad-hoc setups that risk split-brain or data conflicts.

### Phase D — Post-Incident Reconciliation

- Test end-to-end sign-in and directory queries using test accounts.
- Verify fresh and prior data converge across relevant access points.
- Process Joiner, Mover, Leaver backlogs using **current version/state from authoritative sources**.
- Read back permission grants/revocations and evaluate residual tokens/sessions.
- Close the IAM incident only when mandatory functional and security criteria pass; open items must have owners and deadlines.

## 19. Practical Scenarios

### Scenario A — DC A Fails, Yet Logins Still Succeed

**Context:** An enterprise runs DC A and DC B. DC A loses power, and existing staff can still SSO via DC B. However, helpdesk cannot create new accounts because the connector points exclusively to DC A for writes.

**Analysis:** **Authentication works, yet write availability fails.** Never report "full directory HA" just because logins work. Verify writable DC design, connector service discovery, and safe retry/failover, then test creating and reading back a test account.

### Scenario B — User Departed, Yet Replica Has Not Seen Disable

**Context:** IAM disables a contractor on DC A at 18:00. The IdP queries DC B, which hasn't received the update. An existing token/session can still read project documents.

**Analysis:** This combines **replication lag and session/token staleness**. Track propagation to B, block tokens/sessions or app permissions as policy requires, and **read back actual access**. LDAP write success on A does not prove Leaver completion.

### Scenario C — LDAP Port Open, Yet IdP Cannot Bind

**Context:** Infra monitoring reports the DC healthy because TCP 636 is open. Yet the IdP reports TLS handshake failures after the LDAPS certificate expired.

**Analysis:** The **endpoint is reachable, not service-ready**. Check certificate chain, hostname, expiry, trust, and renewal automation. Never disable TLS validation as a permanent workaround.

### Scenario D — Mover Suffers Privilege Accumulation

**Context:** Linh transfers from Project A to Project B. The new group synced, yet Project A permissions persist in an application cache and a direct ACL.

**Analysis:** Directory writes/replication do not remove app-level rights across all sources. IAM must recalculate **desired vs. effective entitlements**, revoke ungrounded Project A grants, clear caches/sessions, and verify at the API. Never treat Project B's group appearing as Mover completion.

### Scenario E — Multiple DCs Sharing a Single Point of Failure

**Context:** Two DCs run on separate VMs yet share one storage host and one network uplink. When storage fails, both go down together.

**Analysis:** This is **HA on paper without fault-domain isolation**. Assess infrastructure dependencies, placement, networking, DNS, backups, and off-cluster recovery. No fixed node count guarantees availability if all share a single failure point.

### Scenario F — Service Account Loses Owner During DR

**Context:** After directory recovery, a reconciliation job must bind with a service account. Its previous owner left; credentials sit in config with no accountable owner.

**Analysis:** Never reactivate the service account with legacy admin rights. Verify the workload and current owner, issue/rotate credentials securely per risk with least privilege and readback, and resume the job only when technical and security checks pass.

## 20. Self-Check Exercises

**Question 1:** DC pings and LDAP port checks pass. Can you conclude the directory is ready for IAM?

**Hint:** Not yet. Probe real LDAP/Kerberos/IdP operations, DNS, TLS, write capability where needed, and replication freshness.

**Question 2:** A user is created on DC A, yet the IdP querying DC B doesn't see them. Should you immediately re-run CREATE?

**Hint:** No. Check IDs and mappings, replication lag, and readback; keep retries idempotent to avoid duplicate users.

**Question 3:** When the directory is unreachable, an app defaults to allowing all admins with open sessions to operate. What is wrong?

**Hint:** This is a **fail-open** hazard. Enforce approved degraded-mode/authorization policies, restrict privileges, and check session/cache validity.

**Question 4:** Why don't two DCs guarantee all AD DS operations keep running when one DC fails?

**Hint:** Availability depends on DNS/networking, specialized roles, writable capabilities, KDC/GC, replication, and client DC selection.

**Question 5:** A user record is disabled in the directory, yet an old self-contained token remains accepted by an API. Is Leaver done?

**Hint:** Insufficient evidence. Verify tokens/sessions and effective access at RSs/apps against revocation criteria.

**Question 6:** Directory read SLOs look great, yet Mover takes two hours to revoke old permissions. Where is the gap?

**Hint:** Read-only availability SLIs miss **JML convergence**, caches, connectors, and app entitlements. Measure end-to-end.

**Question 7:** AD DS backup restoration succeeded and LDAP queries return data. What else must be verified?

**Hint:** Check replication, DNS/Kerberos, account/permission states, JML events since the backup point, IdP/SCIM, and sessions/tokens.

**Question 8:** A directory-binding service account breaks, and ops wants to switch it to Domain Admin and write the password into a file. Is this appropriate?

**Hint:** No. Use least-privilege owned credentials, protect secrets, and fix the underlying bind/TLS/rotation root cause without unnecessary privilege escalation.

## 21. Directory Availability Design and Operations Checklist

- [ ] **Scope:** Have HA-critical operations been classified: authentication, lookup, groups, create/disable, replication, and readback?
- [ ] **Identity sources:** Do HR/VMS, directory, and IAM have clear authoritative data boundaries?
- [ ] **Failure domains:** Are DCs/replicas, storage, sites, DNS, networks, and write capabilities free of unmitigated single points of failure?
- [ ] **Discovery:** Are valid endpoint selection, DNS/SRV, and site awareness verified?
- [ ] **Connection security:** Are LDAP/TLS, certificates, Kerberos/time sync, and service credentials managed?
- [ ] **Read/write:** Are read, authentication, and write endpoints distinguished, with failover tested for each?
- [ ] **Replication:** Are freshness SLIs, late changes, and guards against old events overwriting new state in place?
- [ ] **IdP/SSO:** Are live queries vs. caches/sync defined, with session/token revocation bounds?
- [ ] **SCIM/API:** Do provisioning and deprovisioning have safe retries, readback, and partial-failure alerts?
- [ ] **RBAC/ABAC:** Do authorization policies rely on valid active states without failing open on directory errors?
- [ ] **Degraded mode:** Are permitted/blocked actions, cache age limits, escalation, and emergency overrides explicitly defined?
- [ ] **Joiner:** Are accounts created for the right person, at the right milestone, visible at read endpoints, without lag-induced duplicates?
- [ ] **Mover:** Are new permissions granted and old permissions revoked across actual apps/sessions?
- [ ] **Leaver:** Are disabling, entitlements, sessions/tokens, and residual access verified at mandatory targets?
- [ ] **Service accounts:** Do bind/workload accounts have owners, credential lifecycles, least privilege, and plans when operators depart?
- [ ] **Monitoring:** Are realistic synthetic probes, per-site SLIs/SLOs, write health, and JML convergence monitored?
- [ ] **HA/DR:** Are supported backups/restores, RTO/RPO targets, failover/recovery drills, and runbooks maintained?
- [ ] **Auditing:** Are events, timestamps, endpoints, readback outcomes, exceptions, and owners logged without exposing credentials?
- [ ] **Post-outage recovery:** Are JML backlogs, replication, caches, roles, and tokens reconciled before declaring recovery complete?
- [ ] **Privacy:** Do probes/logs avoid storing passwords, secrets, tokens, or personal data beyond stated purpose?

**Key takeaway:** **Directory availability** is more than having an LDAP/AD server running. A trustworthy IAM system must ensure **access paths, auth/lookup/write capability, sufficiently fresh replication, authoritative data, and accurate authorization outcomes**. HA, DNS/Kerberos, monitoring, failover, and DR improve continuity; **IdP/SSO, SCIM, RBAC/ABAC, service account management, readback, and auditing** protect access accuracy. A complete design keeps **Joiners ready on time, Movers free of accumulated old privileges, and Leavers verifiably revoked**, even during directory disruptions.
