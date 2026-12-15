# External directory — Integrating an external directory with an IAM system

## 1. What is an external directory?

An enterprise already manages employees in a centralized directory. When deploying a project management application, the enterprise wants employees to use existing identities instead of creating an independent account and password for every application.

For the project management application, that centralized directory is an **external directory**: an identity source located outside the account store directly managed by the application. The directory may belong to the same enterprise, another business unit, or a service provider.

"External" describes an administrative and integration boundary, not necessarily that the directory sits on the Internet. An LDAP service on an internal network is still an external directory to an application that connects only to look up or authenticate.

An external directory can provide:

- Identifiers of users or supported object types.
- Profile attributes, account status, and organizational relationships.
- Groups and membership relationships.
- Mechanisms for verifying credentials, if the service supports it and the integration chooses to use it.
- Data or events to create, update, and disable accounts in other systems.

Integrating a directory does not by itself solve all of IAM. The application still needs to know who is permitted to participate, which source data is trusted, how permissions are mapped, and which access paths must be revoked when relationships end.

For example, the application might find Minh in a partner's directory without yet allowing Minh into every enterprise project. Existing at the source differs from permission to access a specific resource.

## 2. Distinguishing directory, identity store, and identity provider

| Concept | Primary role | What should not be inferred |
| --- | --- | --- |
| Directory | Organizes objects and attributes for lookup and management per service model | Every directory issues OIDC tokens |
| Identity store | Stores identity or account data serving a system | All data stored there is the authoritative source |
| Identity provider, IdP | Provides authentication results and identity info to relying parties via suitable integration | The IdP decides all business permissions in the application |
| Connector | Connects, reads, writes, or transforms data across systems | The connector inherently trusts every attribute |
| Provisioning service | Creates, updates, and deprovisions accounts or permissions at targets | Successful provisioning equals successful login |
| Authorization service | Evaluates permissions on actions and resources | Finding a user in the directory suffices to allow access |

One product may perform multiple roles. However, when designing, separate responsibilities so you know which component manages passwords, which manages groups, and which decides permissions.

LDAP is a directory access protocol with operations like bind, search, and data modification. It does not dictate the entire permission policy of an application using the directory. [IETF — RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html)

An application might not call LDAP directly. An IdP may use the directory behind the scenes, and the application receives login results via a federation protocol. In that case, the application integrates with the IdP on the login path, while data may still originate from the directory.

## 3. Common integration patterns

### 3.1. Direct directory lookup

The application or IAM service queries the directory when needing to find users, fetch attributes, or resolve membership.

```text
Application
  -> connector with limited read permissions
  -> external directory
  -> lookup result
  -> application policy
```

This pattern keeps data close to the source at query time, but places the directory on the request's dependency path. Timeouts, query limits, and incomplete results must be managed.

Looking up a profile does not mean the user has proved control over the account. Search and authentication are two different things.

### 3.2. Using the directory to verify credentials

An integration may receive a user's login credentials and verify them with the directory using a supported mechanism. With LDAP, one must distinguish binding a technical account for lookup from authenticating the user's identity.

Crucially, the application is participating in credential handling. It must protect transport, avoid logging secrets, and accurately understand the protocol's returned outcomes.

If the enterprise requires MFA or centralized session conditions, a single name-and-password check against the directory does not prove additional conditions were completed.

### 3.3. Federated authentication via IdP

The application delegates login to a trusted IdP. The IdP may use a directory to authenticate and fetch data, then issue results to the application.

```mermaid
flowchart LR
    U["User"] --> A["Application"]
    A --> I["Federated IdP"]
    I --> D["External directory"]
    I -->|"Authentication result and claims per contract"| A
    A --> P["Application permission policy"]
```

In federation, the relying party consumes assertions from the IdP under an established trust relationship. NIST SP 800-63C describes the roles of IdP and relying party in this model. [NIST — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)

The directory and IdP do not have to be the same service. The relying party also must not assume every attribute in the message is authoritative to grant every internal role.

### 3.4. Synchronization or provisioning into a local store

A connector reads source data and creates or updates accounts in the application. The application can use the local copy for lookups and part of permission evaluation.

```text
External directory
  -> synchronization or provisioning
  -> accounts and attributes at application
  -> access decisions
```

This model avoids querying the source on every request, yet introduces lag and copy management responsibilities. One must define what happens when the source changes groups, locks accounts, or deletes objects.

SCIM is an HTTP protocol for cross-domain identity management; it can be used in the provisioning path when supported by the parties. SCIM does not replace a login protocol merely because it handles User resources. [IETF — RFC 7644](https://www.rfc-editor.org/rfc/rfc7644.html)

### 3.5. Provisioning on first login

The application may create a local account after the first federated login. This pattern is often called just-in-time provisioning.

It creates accounts just in time, but needs clear conditions on source, tenant, eligible principals, and initial permissions. A valid login from a partner does not automatically authorize creating an administrative account.

First-login provisioning also does not create a complete revocation process. Someone who stops logging in may still have an account, sessions, or permissions in the application; a separate lifecycle path is required.

## 4. Determining needs before choosing an integration approach

A question like "does the application support external directories?" is not specific enough. One must clarify whether the goal is fetching data or delegating authentication, whether write-back is needed, and what the revocation requirements are.

| Need | Component to clarify |
| --- | --- |
| Use existing identity to sign in | Authentication or federation mechanism |
| Have profile prior to first login | Source-driven or on-demand provisioning |
| Use source groups to grant permissions | Group schema, membership semantics, and permission mapping |
| Revoke after source disables user | Events, sync, sessions, tokens, and processing time bounds |
| Edit information in application | Per-field ownership and write-back rules |
| Support multiple organizations | Source keys, tenant scope, and separate trust |
| Continue serving when source fails | Cache policy, missing evidence handling, and emergency operation paths |
| Record permission provenance | Change history, mappings, and authorization evidence |

Patterns can be combined. For instance, an application uses federation for login, provisioning for account lifecycle, and a group service to verify sensitive operations.

Combining patterns is only helpful when paths do not contradict each other. If an account disabled by provisioning gets unconditionally reactivated by a first-login flow, the revocation goal is broken.

## 5. Data ownership between source and application

An external directory is not necessarily the authoritative source for all data. Responsibilities must be divided by attribute and scope.

An example:

| Data | Managing party in example | Application behavior |
| --- | --- | --- |
| Object identifier at directory | Directory | Stores link key, does not alter it itself |
| HR relationship status | Approved organizational source | Accepts per contract and freshness |
| Source group membership | Directory or group governance system | Uses only approved sets and semantics |
| UI preferences | User at application | Allows editing per local policy |
| Application business roles | Policy store or managed mapping mechanism | Does not accept arbitrarily from client |
| Local emergency lock flag | Authorized application admin component | Can restrict access per policy |
| Source password | System responsible for authentication | Not copied to application by default |

A local lock can act as an independent restriction control. The directory reporting an active account does not force the application to ignore a suspension placed by the application itself due to an incident.

Conversely, profile forms must not overwrite source state with self-declared values. Avoid two places writing the same field without conflict-resolution rules.

### 5.1. Write-back is a separate permission

A connector needing only to read names and groups should not be given capability to modify the entire directory. If the application must modify an attribute at the source, allowed fields, objects, and workflows must be defined.

Writing back passwords, account state, or membership has different impact from reading profiles. These require suitable mechanisms and authority, and should not appear as a default consequence of enabling integration.

### 5.2. Syncing data does not mean syncing passwords

An application having local profiles does not mean it must have a copy of passwords or password hashes. Authentication responsibility can remain at the source or IdP.

If a solution has specific password-related functions, it must be evaluated under its concrete design. Do not turn on secret syncing just to work around data integration errors.

## 6. Identity link keys must be durable and scoped

An application needs to distinguish Lan's account in directory A from an account with the same username in directory B.

An internal key may comprise:

```json
{
  "sourceId": "partner-directory-a",
  "sourceScope": "organization-a",
  "externalObjectId": "object-145",
  "localPrincipalId": "principal-820"
}
```

This is an illustrative application model, not a mandatory schema of LDAP, OIDC, or SCIM. `sourceId` must point to a server-managed integration; clients must not swap the source and reuse the same externalObjectId to hijack another link.

### 6.1. Username, email, and display name

These values can change or be reused. They are useful for search and display, but should not be the sole basis for automatically merging two profiles that carry permissions.

For example, Minh leaves the partner and Minh's email address is assigned to someone else. The application should not automatically hand Minh's account and data to the new person just because the email matches.

### 6.2. DN is not always a stable key

In LDAP, a distinguished name represents an entry's name in the directory structure. When an entry is renamed or moved, its DN can change.

RFC 4530 defines the `entryUUID` operational attribute to distinguish objects and assist relocating them after renaming; the document also notes DN is not a stable identifier. Which attributes a specific directory supports must be verified. [IETF — RFC 4530](https://www.rfc-editor.org/rfc/rfc4530.html)

Do not assume `entryUUID` is built into every type of directory. Other sources may use different keys; the connector needs the exact source's identifier contract.

### 6.3. Linking accounts is more than finding a matching value

A linking operation can attach an external identity to an account that already has permissions. Therefore, one must verify the actor has permission over the existing account and the external identity being linked, following a designed workflow.

Do not merge accounts solely on name or email, especially when one account holds higher privileges. A deleted source account recreated with the same name also does not automatically inherit the old link.

## 7. Connector trust boundaries

A connector typically holds network paths and credentials to reach many profiles. It must be managed as a privileged component, not merely a data-reading library.

Limits to define:

| Limit | Purpose |
| --- | --- |
| Approved endpoints | Prevent requests from choosing an arbitrary server |
| Search scope | Read only objects needed for integration |
| Returned attributes | Restrict unnecessary data and secrets |
| Technical account permissions | Only operations fitting the task |
| Tenant or source domain | Prevent one source's data from affecting another scope |
| Query duration and counts | Avoid hanging requests or overloading the source |
| Handling referrals and redirects | Do not extend trust beyond approved targets |
| Permission to edit connector config | Control who can change sources and mappings |

If a client sends a directory URL in a request and the server connects using its own secrets, the request could steer network paths or send secrets to an unintended destination. Integration sources must be server-managed configuration.

### 7.1. Transport protection

When using password mechanisms, protect secrets in transit and verify the exact target server. With StartTLS configs, if upgrading channel protection fails, do not fall back to sending credentials over a weaker channel.

Do not disable certificate validation just to silence connection errors. Trust stores, endpoint identity, and channel configuration must match real infrastructure.

RFC 4513 describes LDAP security and authentication mechanisms, distinguishing session authentication states. Deployments must apply current security configurations approved for the environment rather than mechanically copying every historical parameter in protocol documents. [IETF — RFC 4513](https://www.rfc-editor.org/rfc/rfc4513.html)

### 7.2. Technical accounts do not represent end users

A connector may use a technical account to find a DN or read user attributes. The technical account's successful login does not prove the user entering a name has been authenticated.

Two outcomes to distinguish:

```text
Connector can read Minh's profile
  = lookup service is permitted and found data.

Minh is authenticated
  = login mechanism verified Minh's appropriate evidence.
```

Do not use the ability to read an entry to issue a login session to anyone who can guess that entry's username.

## 8. LDAP lookup: right scope and right outcome

A query needs to specify base, search scope, filter, and attributes to return.

Example intent:

```text
Source: configured directory
Base: user tree of organization A
Object type: user type specified by integration schema
Condition: uid equals user-supplied value
Attributes to read: source identifier and minimal display info
Expectation: exactly one matching object
```

Do not assume usernames are unique across the whole directory if uniqueness is only guaranteed within one branch. Also do not widen search across all branches when no result is found without assessing permissions and identifier collision risks.

### 8.1. Avoid concatenating input directly into filters

LDAP filters have their own syntax; special characters must be handled in context. RFC 4515 describes filter string representation. [IETF — RFC 4515](https://www.rfc-editor.org/rfc/rfc4515.html)

In Java JNDI, the search overload taking an expression and an argument array allows passing string values as literals; the LDAP provider performs necessary escaping for those arguments. Filter structure and attribute names must still be controlled by the application. [Oracle — Context Search Methods](https://docs.oracle.com/javase/jndi/tutorial/ldap/search/search.html)

### 8.2. Java example for lookup only

The code snippet below illustrates a query under a sample schema with `inetOrgPerson`, `uid`, and `entryUUID`. It is not a universal configuration for all directories.

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class ExternalDirectoryLookup {

    static SearchResult findExactlyOne(
            DirContext directory,
            String trustedBase,
            String username) throws NamingException {

        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Username is required");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
                new String[]{"entryUUID", "uid", "cn"});
        controls.setReturningObjFlag(false);
        controls.setCountLimit(2);
        controls.setTimeLimit(2000);

        NamingEnumeration<SearchResult> results = directory.search(
                trustedBase,
                "(&(objectClass=inetOrgPerson)(uid={0}))",
                new Object[]{username},
                controls);

        try {
            if (!results.hasMore()) {
                return null;
            }

            SearchResult first = results.next();
            if (results.hasMore()) {
                throw new NamingException("Ambiguous directory identity");
            }

            return first;
        } finally {
            results.close();
        }
    }
}
```

Assumptions of the example:

- `directory` was created via approved endpoint configuration, protected channel, and lookup permissions.
- `trustedBase` comes from server configuration, not arbitrarily from the client.
- The lookup account is permitted to read requested attributes.
- Connect timeout, read timeout, and referral options are managed at the connector layer.
- The caller will verify the required source identifier before creating an internal link.

`SearchControls` lets you bound scope, attributes, entry count, and search time. The 2,000 ms duration in the sample is illustrative, not an overall time guarantee for all network activity. [Oracle — SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html)

If the enumeration throws an error due to limits, timeout, or incomplete results, the exception propagates up. The caller must not turn every exception into "no user" or pick the first entry as a verified unique result.

A null return in the sample represents only a completed query finding no matching result within the configured scope. It does not prove the identity does not exist in all sources.

### 8.3. Lookup is not password verification

The sample only searches data; it does not verify passwords or issue sessions. Do not perform authentication by searching a password attribute against input or trying to read secrets into the application.

If the integration uses name/password bind, zero-length passwords must be blocked in that flow. LDAP has an unauthenticated bind mechanism with a non-empty DN and empty password; a success response in that mechanism does not mean the DN was authenticated. [IETF — RFC 4513, Section 5.1.2](https://www.rfc-editor.org/rfc/rfc4513.html#section-5.1.2)

Do not trim or transform passwords to work around this; what must be distinguished is empty input versus intact credentials under the supported mechanism.

When managing connection pools, avoid changing the bind identity of a shared context and letting another request accidentally use that state. Technical-account lookups and user credential checks must be separated or have their state properly managed per connector.

## 9. Source groups and application permissions

Directories often have groups, yet source groups do not automatically decide permissions in the application.

A mapping may be:

| Source group key | Target tenant | Local role | Scope |
| --- | --- | --- | --- |
| source-a / group-readers | tenant-a | project-reader | Projects of tenant-a per policy |
| source-a / group-maintainers | tenant-a | project-maintainer | Defined operations |
| source-b / group-readers | tenant-b | project-reader | Projects of tenant-b per policy |

Do not accept every group named Administrators from every source and grant platform-wide administration. A partner's group manager may be authorized to decide their memberships without being granted administrative rights over the relying party's system.

### 9.1. Membership semantics must be agreed upon

It is necessary to know whether received data is:

- Direct membership or already expanded for nested groups.
- All groups or only groups selected for the application.
- Complete or partial results.
- Live data or a periodic copy.
- Stable group key or display name.

An attribute with the same name in two directories does not guarantee the same computation. Do not assume every LDAP schema has one group field with identical semantics.

If checking a specific group, a resolution mechanism supported by the source can be used. If traversing or listing multiple results, one must know whether the result completed the required scope.

### 9.2. Membership governance can indirectly grant permissions

If a group is mapped to production deployment permissions, anyone able to add themselves to that group can affect privileges. Hence, permissions to edit membership or attributes used for dynamic groups must be managed alongside application mappings.

A resource policy may still require additional conditions like exact tenant, exact project, sufficiently strong session, or not approving one's own actions. Having a group must not become a bypass around these constraints.

## 10. Data synchronization is a stateful process

Synchronization needs to track at least three pieces of information:

1. State observed at the source.
2. Desired state per application policy.
3. Actual state confirmed at the target system.

Example:

```json
{
  "sourceId": "partner-directory-a",
  "externalObjectId": "object-145",
  "sourceStatus": "DISABLED",
  "desiredLocalStatus": "SUSPENDED",
  "actualLocalStatus": "ACTIVE",
  "reconciliationState": "RETRY_REQUIRED"
}
```

This is illustrative data. It shows that reading source state does not equate to the target change having succeeded.

### 10.1. Retried requests and lost responses

A connector may create an account successfully yet time out before receiving the response. If retries always create a new account, duplicate accounts will be spawned.

Stable correlation keys, idempotent retry handling, and reconciliation matching system capabilities are needed. Do not assert an operation failed at the target just because the network response did not arrive.

### 10.2. Out-of-order events

Suppose an old activation event arrives after a new disable event. If applied by arrival order, the connector could resurrect a stopped account.

Versioning, change markers, or re-checking current state supported by the source must be used. Do not compare counters from two different sources as if they share the same meaning.

### 10.3. Pagination is not an immutable snapshot

When an API returns multiple pages, reading one page is insufficient to conclude all objects were seen. For SCIM, RFC 7644 describes stateless pagination and warns that results may change between requests. [IETF — RFC 7644, Section 3.4.2.4](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.4.2.4)

An incomplete listing, changed read permissions, or misconfigured filter can make many users vanish from results. Do not assume those people were deleted at the source.

If the design uses full-list comparison to detect deleted users, conditions confirming completeness, scope, and trustworthiness of the read are required before applying broad effects.

### 10.4. Deletion, disabling, and falling out of sync scope

These three events can carry different meanings:

- The object was deleted at the source.
- The object still exists but was disabled.
- The object no longer matches the synced filter or branch.

The application must prescribe behavior for each case. Do not automatically delete business data just because an account failed to appear in one query.

## 11. Permission lifecycle and revocation

A complete integration needs to handle joining, changing duties, and ending relationships.

### 11.1. Upon joining

Check source, principal, tenant participation conditions, and initial permissions. Creating the account may be a preparatory step; activation conditions and permission grants may be separate steps.

Do not let an accepted email domain become sufficient evidence for all permissions when the source and organizational relationship have not been verified.

### 11.2. Upon changing duties

Adding new groups is not enough. Old groups, roles, and permissions must be evaluated to see if they are still needed, while considering local permissions not managed by the directory.

Someone moving from development to support might retain deployment permissions if the system only adds memberships without revoking old permission paths.

### 11.3. Upon ending the relationship

Disabling at the external directory must translate into concrete effects at the application:

```text
Source confirms eligibility ended
  -> receive and verify change
  -> update account state or policy
  -> revoke permissions and handle sessions per design
  -> reconcile target systems
  -> record actual outcome
```

Removing an account at the source does not automatically prove all access tokens or application sessions have expired. An application checking the directory only at login may keep accepting requests on previously created sessions.

Revocation targets must be set by access path and time: how new connections, active sessions, tokens, temporary grants, and independent credentials are to be handled.

### 11.4. Accounts and identities may have multiple relationships

One person may leave tenant A while still holding a valid relationship with tenant B. Revocation must be properly scoped, rather than mechanically deleting or disabling the entire identity if the design manages multiple relationships.

Conversely, do not keep tenant A permissions just because that person remains a valid user in another directory.

## 12. When the external directory is unavailable

A source error is neither an authentication result nor a membership conclusion.

| Result | Meaning within integration scope |
| --- | --- |
| Exactly one valid object found | Sufficient data to continue checks |
| Not found after complete query | No matching object within query scope |
| Multiple matching objects | Unique identity not yet determined |
| Timeout or connection error | Insufficient results from source |
| Lacking read permission | Connector lacks permission or cannot read required data |
| Invalid schema or data | Result fails contract |
| Limited/truncated result | Full set to evaluate is unknown |
| Authentication rejected | Authentication mechanism rejects provided evidence |

User-facing messages may be designed to avoid disclosing whether an account exists. Internally, however, the system must preserve the true reason so infrastructure errors are not turned into wrong business conclusions.

### 12.1. Caches must have purpose and expiration

A stale profile record may suffice to render a name in the UI, yet is insufficient to confirm a special permission remains valid.

When caching, record source, object key, observation timestamp, and result semantics. Reading from cache does not make evidence fresh.

Both positive and negative results must be managed:

- Stale membership cache can retain removed permissions.
- Overly long "not exists" cache can block newly provisioned users from joining.
- Caching data by username without `sourceId` can mix two sources.
- Caching an error as an empty group set can cause negative policies to mis-evaluate.

Freshness requirements should match decision type. Querying the directory for every avatar is unnecessary, whereas sensitive operations need a verification path meeting policy.

### 12.2. Do not fall back to local passwords when the source fails

If an account is designed to authenticate only at the directory, the application should not allow using a forgotten local password when the directory loses connectivity.

A fallback path may be designed intentionally, yet that is a separate authentication policy requiring management, testing, and logging. It must not appear silently as a way to bypass source authentication.

Emergency operational accounts, if required by the organization, need separate identities, limited permissions, proper protections, and traceability. Do not grant emergency mode to every user with a cached profile.

### 12.3. Limiting blast radius of source outages

Connectors need sensible timeouts and retries so a slow source does not exhaust application resources. Circuit breaking calls to a failing source can help stabilize the system, yet that state must still be handled by policy as missing data.

Do not create unbounded retry loops for every login. Monitor error rates, concurrency limits, and recovery status to avoid overloading the directory further.

If multiple applications share one source dependency, know the actual impact scope. A replica still responding does not prove it holds the latest revocation data.

## 13. Multiple sources and multiple tenants

A platform may support an internal directory, partner A's directory, and partner B's directory. Each integration needs clear boundaries for principals, attributes, and created permissions.

An intent configuration may be:

```text
source-a
  -> eligible objects of organization A
  -> accounts belonging to tenant-a
  -> approved group mappings for tenant-a

source-b
  -> eligible objects of organization B
  -> accounts belonging to tenant-b
  -> approved group mappings for tenant-b
```

This is not product configuration syntax. It expresses the relationships that policy must preserve.

### 13.1. Login source choice is not permission to enter a tenant

The UI may let users select an enterprise or enter an email to route to a login source. Routing information is not evidence that the person is permitted to join the corresponding tenant.

After authentication, the server still must verify the source is approved and the principal is eligible under tenant policy.

### 13.2. Partner directories have their own scope of authority

A partner may manage their own employee list. That does not mean they are allowed to assert platform administrative rights at the relying party.

If the relying party maps a partner group to a local role, understand that whoever has permission to edit the partner group can indirectly grant that role. Mapping scope must match the actual level of delegation accepted.

### 13.3. Changing sources requires a link migration process

If an enterprise switches directories or reorganizes management domains, external identifiers may change. Do not auto-merge all accounts by email to "keep permissions intact."

An evidence-backed mapping plan is needed, checking privileged accounts, resolving duplicates, and keeping trails. During transition, two active sources should not let one person automatically receive the union of all permissions from both without policy.

## 14. End-to-end scenario: enterprise project portal

An enterprise deploys a project portal for internal staff and two partners. Each organization has its own identity source.

Design of the example:

- Login via linked IdPs.
- Each source has managed keys and tenant scope.
- Provisioning prepares accounts and updates status at the portal.
- Source groups map only to certain basic roles.
- Permissions to individual projects are checked by portal policy.
- Platform administration permissions are granted through a separate process.

### 14.1. Minh joins a project

Partner A adds Minh to the set of objects eligible for the portal. The connector creates a local account tied to Minh's stable identifier at `source-a`.

When Minh logs in, the portal verifies the message per integration and locates that link. Minh can enter `tenant-a`, yet sees only projects allowed by role and resource relationships.

If the IdP returns group `Project-Administrators`, the portal applies only the mapping approved for `tenant-a`. The group name does not automatically create platform-wide administration rights.

### 14.2. Minh changes username

Minh's username at the source changes. The connector still identifies the exact object via the stable key per contract and updates display attributes.

Do not create a new principal just because the username differs. If this really is a newly recreated object, the application must also not treat it as the old Minh merely because display names match.

### 14.3. Minh switches projects

Minh leaves project X's group and joins project Y's group. The system updates permissions managed by source groups while checking permissions granted directly at the portal.

If permission X was granted independently and has no revocation reason yet, decide per policy rather than assuming all permissions come from the directory. If that permission served only the old assignment, the duty-transfer process must handle it.

### 14.4. Partner A's source temporarily fails

A sync run only reads the beginning of the list. The system records an incomplete run and does not apply bulk deletions based on unseen objects.

For an administrative operation requiring a fresh permission check from the source, the portal handles missing evidence per policy. Pages already permitted to display via cached data may continue under separate rules.

### 14.5. Minh ends collaboration

Partner A's directory disables Minh. The portal receives the change, updates status, revokes scoped permissions, and handles sessions per set targets.

Example of a timeline to measure, not a default product guarantee:

```text
Source confirms disable
  -> connector observes change
  -> target confirms suspension
  -> access paths denied per policy
```

When the connector reports receiving an event differs from when all target systems confirm completion. Logs and reports must reflect these milestones accurately.

## 15. Observability, reconciliation, and investigation

An integration needs to log enough to trace identities and decisions without leaking secrets.

Useful information may include:

- Source ID and object key within permitted scope.
- Linked local account ID.
- Operation type: lookup, authentication, create, update, suspend, or remove permissions.
- Source observation time and target confirmation time.
- Related mapping or policy version.
- Correlation ID, outcome, and error reason.
- Completeness status of the sync run.

Do not log raw passwords, bind credentials, access tokens, or refresh tokens. Also do not copy entire directory profiles into every event when only a reference is needed for investigation.

### 15.1. Meaningful operational metrics

| Metric or signal | What it helps detect |
| --- | --- |
| Latency from source to confirmed target state | Permission changes propagating slowly |
| Count of target accounts not yet at desired state | Provisioning errors or reconciliation needed |
| Count of ambiguous lookup results | Incorrect scope or uniqueness |
| Connector account authentication errors | Issues with connector secrets or permissions |
| Sudden spike in disappearing objects | Filter errors, read permissions, pagination, or major source changes |
| Count of mapping and source scope changes | Unexpected permission expansion |
| Source timeout and rate-limit rates | Overload or unstable dependency |

Do not use "connector is running" as proof that all accounts are synced. A healthy process can still have a backlog of errors or be reading the wrong scope.

### 15.2. Layer-by-layer diagnosis

| Symptom | Points to check |
| --- | --- |
| Cannot connect to directory | Network path, endpoint, DNS, protected channel, and service status |
| Connects but cannot search | Bind permissions, base, filter, schema, and attributes |
| Finds user yet login fails | User authentication mechanism and integration status |
| Can sign in yet lacks permissions | Memberships, mappings, tenant, and resource policies |
| User locked at source yet still has access | Sync lag, tokens, sessions, and local permissions |
| New user does not appear | Participation conditions, filter, pagination, and provisioning status |
| Duplicate accounts appear | Link keys, retry handling, and first-login provisioning logic |
| Breaks after rename or branch move | Using DN or username as a fixed key |

Do not fix every error by escalating connector permissions or giving users admin roles. Identify which layer lacks conditions and fix the right scope.

## 16. Connector governance and integration lifecycle

Permission to edit external directory configurations can affect many accounts. Manage who is allowed to:

- Add or swap source endpoints.
- Change accepted sources for a tenant.
- Modify base, filter, or provisioned object sets.
- Edit attribute, group, and role mappings.
- Change handling when users disappear or sources fail.
- Issue or rotate connector credentials.
- Enable write-back or expand directory permissions.

A directory-reading account serving one application should not be shared uncontrolled across multiple integrations. When an integration is decommissioned, secrets and permissions it no longer needs must be revoked.

### 16.1. Preview scope changes before broad application

A small filter edit can drop thousands of objects from the sync set. Preview impact and verify large changes before applying corresponding revocation policies.

Verification should be based on organizational workflow and impact level, not just checking whether filter syntax is valid.

### 16.2. Limiting data copying

Import only attributes needed for approved purposes. Directories may contain personal information, organizational structures, and sensitive groups unnecessary for the application.

Read permissions, copy-storage permissions, and onward-issuance permissions to other systems are responsibilities to define. A connector being able to read a field does not mean every client of the application is allowed to see that field.

### 16.3. Decommissioning a source link

When ending an integration, handle links, accounts, permissions, and sessions belonging to that source per policy. Do not just delete the endpoint configuration and leave local accounts operating unmanaged.

If valid reasons exist to keep an account, transfer ownership or authentication mechanisms via a clear workflow. Do not automatically turn all federated accounts into local-password accounts.

## 17. Integration verification matrix

The table below is a test design for a deployment, not results executed on a live directory:

| Case | Outcome to verify |
| --- | --- |
| Valid user from right source and tenant | Processed per participation policy and resource permissions |
| Same username in two sources | Accounts are not mismatched |
| Email changed or reassigned | Does not automatically transfer old person's permissions |
| Entry changes DN while keeping source identifier | Link is not lost or falsely duplicated |
| New object has deleted object's name | Does not automatically inherit old permissions |
| Lookup returns multiple results | Does not arbitrarily pick the first entry |
| Filter receives value with special characters | Input treated as data per API and contract |
| Empty password in name/password bind flow | Does not create an authenticated session |
| Protected channel fails to establish | Does not automatically send secrets over weaker path |
| Source times out or lacks read permission | Not treated as a successful authentication result |
| Incomplete sync run | Does not infer all unseen objects were deleted |
| Old activation event arrives after new disable | Does not improperly resurrect account |
| Retry after lost response | Does not create duplicate accounts or unintended repeated permissions |
| Group removed at source | Permissions derived from that mapping change within revocation targets |
| Source disables user | Login paths, sessions, and tokens handled per design |
| Partner group named Administrators | Receives only permissions in approved mappings |
| Source unlinked | Leaves no ownerless access paths behind |

Verify both evidence and reasons. For instance, a rejected request due to a disabled API does not prove group mapping is correct; a successful login via a local account does not prove the external directory authentication path is working.

## 18. Analysis exercises

### Scenario 1: Found user, so issued a session

An application uses a technical account to search usernames. If an entry exists, it issues a session to whoever entered that username without further checks.

**Analysis:** Search only proves the connector can read data. The user has not proved control of the identity. An appropriate authentication mechanism and continued participation checks are needed; do not substitute lookup results for login results.

### Scenario 2: Incomplete read causes mass suspension

The directory has multiple pages of users. The connector errors after the first page yet still compares against the local list and suspends every unseen user.

**Analysis:** An incomplete read was treated as complete source state. Errors must be recorded, keeping scope and reconciliation policy conditions intact; do not infer deletion or loss of eligibility from incomplete results.

### Scenario 3: Changing email creates a new account

The application uses email as the unique key to match the external directory. An employee changes email and gets a different local account.

**Analysis:** A mutable attribute was used as a stable identifier. Proper source keys and a verified link-updating process are required, along with auditing permissions and data on duplicate accounts.

### Scenario 4: Removed user at source, yet API still accepts token

The application checks the external directory only at login. A previously issued access token continues to be accepted by APIs within its lifetime.

**Analysis:** Source changes do not automatically affect every access path. Revocation targets, token and session management, and status-checking mechanisms at APIs or policies must be reviewed per design.

### Scenario 5: Partner grants admin group with matching name

A partner adds a user to group Administrators. The application sees the group name and grants platform-wide administration rights.

**Analysis:** The application granted too much authority to an external group and omitted scoping. Mappings by source, group identifier, and tenant are needed; platform administration rights must have a separate granting basis.

## 19. What learners should be able to do

Learners should distinguish external directories from IdPs and local stores, and identify lookup, authentication, provisioning, and authorization paths in a concrete architecture.

For each integration, specify link keys, ownership of each data type, connector scope, group semantics, and behavior when the source fails. When lifecycle changes occur, track real impact at targets, including remaining sessions and credentials.

An external directory helps reuse identities and centralize management, yet permission consistency is achieved only when trust boundaries, synchronization, and revocation are clearly designed and verified across real access paths.
