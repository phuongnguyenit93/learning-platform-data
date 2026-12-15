# LDAP errors, slow synchronization, or incorrect mappers

## 1. Objectives and scope

Keycloak can integrate with LDAP or Active Directory to leverage an organization's existing identities while providing centralized sign-on for applications. When the integration encounters issues, outward symptoms can look alike: users cannot log in, attributes are stale, groups are missing, or synchronization takes a long time. However, the cause may lie in networking, TLS, the bind account, search scope, mappers, caches, or the tokens held by the application itself.

This lesson guides layer-by-layer diagnosis based on actual data. Examples use LDAP with a structure similar to OpenLDAP; when applying to Active Directory, compare against AD's schema, security policies, and corresponding attributes. The content applies to Keycloak systems in general, independent of application language or framework.

After this lesson, learners can:

- Distinguish connection, bind, search, password authentication, sync, and data mapping errors.
- Read federation configuration properly by Users DN, filters, identifiers, and edit/storage modes.
- Test a single user and a single group before running broad synchronization.
- Measure causes of slow synchronization rather than just raising timeouts or resources.
- Verify data from LDAP through Keycloak to tokens and permissions at the application.

Option names and provider capabilities may vary across versions. Consult documentation matching the running Keycloak and directory versions; record version, vendor, mappers, and effective configuration when filing incident records.

## 2. Separating the integration steps

```mermaid
flowchart LR
    N[DNS and network path] --> T[TLS or StartTLS]
    T --> B[Bind with service account]
    B --> Q[Search by base DN, scope, and filter]
    Q --> U[Identify and link user]
    U --> M[LDAP mapper]
    M --> K[Keycloak user, group, role model]
    K --> P[Protocol mapper and client scope]
    P --> J[New token or assertion]
    J --> A[Permission check at application]
```

User password authentication is a separate branch involving the directory. A service account binding successfully does not prove a user's password is valid; syncing users successfully does not prove every user can log in.

| Layer | Question to answer | Example failure |
| --- | --- | --- |
| Network/TLS | Can Keycloak connect securely to the right host? | Wrong DNS, firewall, untrusted certificate |
| Bind | Can the query identity authenticate? | Wrong Bind DN or password, locked service account |
| Search | Can that account find the right entry? | Wrong Users DN, filter excludes user, missing read rights |
| Identification | Which Keycloak user corresponds to the entry? | Username collision, wrong ID attribute, linked to wrong provider |
| LDAP mapper | How are attributes and memberships read/written? | `mail` mapped wrong, member DN treated as username |
| Sync/cache | When do changes become visible? | Sync schedule has not run, stale cache, partial sync failure |
| Token | Is data present on the user actually emitted? | Missing protocol mapper, client scope not applied |
| Application | How are emitted claims consumed? | App holds stale token or checks wrong role |

Do not jump straight from "missing claim" to editing the LDAP filter. First pinpoint up to which layer the data remains accurate.

## 3. Understanding data sources and modes

### 3.1. Import Users is not a full identity backup

Import Users lets Keycloak store a user representation from LDAP in its local database. Users may be imported on lookup/login or via configured synchronization. Importing does not copy LDAP passwords into Keycloak. [LDAP provider storage and synchronization](https://www.keycloak.org/docs/latest/server_admin/index.html#_ldap)

Do not assume seeing a user in the Admin Console means LDAP is no longer needed. Read and authentication paths may still call LDAP; caches, mappers, and credential modes govern actual behavior.

In a system with local passwords or an edit mode allowing local changes, identify which credentials are actually used. Do not conclude all passwords were imported simply because one user can still log in during a directory outage.

### 3.2. Edit Mode and authoritative sources

| Mode | Diagnostic meaning to consider |
| --- | --- |
| Read only, often shown as `READ_ONLY` or version equivalent | Mapped attributes cannot be edited freely as local data |
| `WRITABLE` | Supported changes can be written back to LDAP if permissions and schema allow |
| `UNSYNCED` | Changes may be kept locally by design; do not assume they are pushed back to LDAP |

Provider and mappers must be read together. When changing Edit Mode or Import Users after creating a provider, do not assume existing mappers automatically adjust to match. Keycloak docs highlight that initial mappers depend on configuration at creation time. [Edit mode and initial mapper configuration](https://www.keycloak.org/docs/latest/server_admin/index.html#_ldap)

Before editing, explicitly document the authoritative source for each field:

```text
username            -> LDAP
email               -> LDAP
department          -> LDAP
application attrs   -> Keycloak or another system per design
membership          -> selected LDAP mapper
business roles      -> organization mapping and governance rules
```

If two systems are both allowed to write the same field without conflict-resolution rules, "values reverting on their own" may be a consequence of data source design rather than a random bug.

## 4. Building a small reference dataset

Suppose the sample directory contains:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    └── cn=support
```

An abbreviated user read result:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.com
departmentNumber: support
employeeType: active
```

Sample group:

```ldif
dn: cn=support,ou=groups,dc=example,dc=com
objectClass: groupOfNames
cn: support
member: uid=alice,ou=people,dc=example,dc=com
```

This is illustrative data for reading outputs, not a requirement to import into production. A stable identifier supplied by the directory, such as `entryUUID` or a vendor equivalent, must also be checked when verifying user links.

Expected provider configuration table:

| Attribute | Sample value |
| --- | --- |
| Connection URL | `ldaps://ldap.example.com:636` |
| Users DN | `ou=people,dc=example,dc=com` |
| Username LDAP attribute | `uid` |
| User object classes | Matching the example's `inetOrgPerson` schema |
| Additional filter | `(employeeType=active)` if that is the intended policy |
| Bind DN | Service account with read access within assigned scope |
| Group branch | `ou=groups,dc=example,dc=com` |
| Membership attribute | `member`, with DN values in the example |

Do not use these values as defaults for Active Directory. AD has its own schema and username/identifier choices; verify what the organization actually uses, such as short logon names or UPN-style names.

## 5. Diagnosing network, TLS, and bind

### 5.1. Testing from the environment closest to Keycloak

A command succeeding on a laptop does not prove a Keycloak container or node shares the same DNS, network policy, truststore, and network route. Where authorized, test from a diagnostic environment with an equivalent network path; compare nodes if only a subset of requests fail.

Track each milestone:

```text
DNS resolution
    -> open connection to host:port
        -> establish TLS if used
            -> bind
                -> search
```

Ping or TCP connection only tests part of the chain. The directory can accept the connection and reject TLS or bind afterward.

### 5.2. Distinguishing LDAPS and StartTLS

LDAPS starts a TLS session immediately upon connecting; StartTLS upgrades a plain LDAP connection to TLS via a protocol operation. Choose URL, port, and options consistently with the directory. Do not mix TLS modes arbitrarily just because both options appear in the UI.

Inspect the certificate hostname, CA chain, certificate expiration, and trust policy. TLS on Keycloak's browser login URL differs from outbound TLS from Keycloak to LDAP. [TLS in OpenLDAP](https://www.openldap.org/doc/admin26/tls.html)

With internal CAs, configure trusted certificates per the running Keycloak version's guide. Never disable certificate verification to turn a trust error into a "successful" connection. [Configuring Keycloak trusted certificates](https://www.keycloak.org/server/keycloak-truststore)

Errors appearing right after certificate rotation typically require checking the CA chain sent by the directory, trust on each node, and when the new config was loaded. Do not assume the bind password broke simply because the integration just stopped working.

### 5.3. A successful bind is not enough

Distinguish:

- **Connectable:** transport works to the degree confirmed by the test tool.
- **Service account binds:** query credentials are accepted.
- **User found:** base DN, scope, filter, and read permissions align.
- **User can log in:** user authentication path and related policies pass.

If using Test connection/Test authentication buttons in Admin Console, read the exact scope of each check in the running version. Do not treat them as a full test of all mappers and users.

A service account Bind DN may be syntactically valid yet lack read permission on needed branches or attributes. That account can also expire, lock, or have its password rotated while Keycloak's secret reference was not updated.

## 6. Reading LDAP result codes by operation

| Typical LDAP code | Protocol meaning | Investigation direction |
| --- | --- | --- |
| `49 invalidCredentials` | Credentials rejected | Which bind is failing: service account or user? |
| `50 insufficientAccessRights` | Insufficient permissions for operation | Search/read/write permissions on exact entry and attribute |
| `32 noSuchObject` | Target object does not exist in operation | Base DN, entry DN, and moves/deletions |
| `34 invalidDNSyntax` | Malformed DN syntax | How the DN is constructed or escaped |
| `3 timeLimitExceeded` | Search time limit exceeded | Filter, indexing, load, and directory limits |
| `4 sizeLimitExceeded` | Result count limit exceeded | Search scope, pagination, and server policy |
| `51 busy` or `52 unavailable` | Directory cannot serve under current conditions | Server health, load, maintenance, and failover |

These codes are defined in LDAP; diagnostic messages are server-specific and have no mandatory universal format. A vendor may return extra details on account state or policy. Consult corresponding directory docs and logs before concluding from a brief error string. [LDAP result codes, RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html)

Do not retry logins infinitely with wrong credentials. That can lock the service account or user and add a second failure cause atop the initial incident.

## 7. User not found: check search before mappers

### 7.1. Reproducing a narrow query

Example read command using `ldapsearch` in an environment configured to trust the CA:

```bash
ldapsearch -x \
  -H 'ldaps://ldap.example.com:636' \
  -D 'cn=keycloak-reader,ou=services,dc=example,dc=com' \
  -W \
  -b 'ou=people,dc=example,dc=com' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(uid=alice)(employeeType=active))' \
  dn uid cn sn givenName mail departmentNumber entryUUID modifyTimestamp
```

The command only illustrates comparing read parameters. `-W` prompts interactively for the password, avoiding putting passwords directly in commands. Do not request password attributes. An LDAP CLI trusting the right CA does not automatically configure Keycloak's truststore.

The expectation is finding Alice's exact entry with no duplicate entries in the search scope. For other vendors, substitute supported schema, identifier, and change-tracking attributes.

### 7.2. Comparing four components

1. **Base DN:** does the user reside under the configured Users DN?
2. **Search scope:** one-level or subtree matching the directory tree?
3. **Effective filter:** does combining object classes, username lookup, and custom filter exclude the user?
4. **Read permissions:** can the bind account see the entry and required attributes?

For example, Alice moved to `ou=contractors`, while the provider only searches under `ou=people`. That is a search scope issue; fixing email mappers will not make the user reappear.

A filter like `(employeeType=active)` can also intentionally exclude new hires because HR provisioning has not populated the attribute yet. Decide whether that is a source data gap or a policy-mismatched filter, instead of deleting the filter without assessing which users should enter the realm.

### 7.3. Filters and DNs have different escaping rules

LDAP search filters have their own syntax; special characters in values must be escaped per filter rules. DNs also have their own syntax and rules. Never concatenate external username input directly into a filter or use a DN escaping function in place of a filter escaping function. [LDAP filter strings, RFC 4515](https://www.rfc-editor.org/rfc/rfc4515.html)

If users have diacritics, spaces, or special characters, inspect the incoming data and the actual query. Do not bulk-rename users to dodge an encoding or filter-building bug.

### 7.4. Duplicate users and provider links

Check whether a local user or a user from another provider shares the same username/email. Identify the exact object actually resolved and the provider linked to it; do not merely compare names on screen.

Do not assume a failing provider will fail over to another provider as a backup for the same identity. Multiple directories containing colliding usernames can yield unexpected outcomes. Search order and identity boundaries must be explicitly designed.

Specifically, never edit stable identifier attributes or bulk-delete and re-import users just to "refresh" data. Keycloak users may hold roles, groups, sessions, and application data; changing links requires separate planning and testing.

## 8. Diagnosing incorrect mappers

### 8.1. Distinguishing LDAP mappers and protocol mappers

```text
LDAP attribute
    -> LDAP mapper
        -> attribute/membership in Keycloak user model
            -> protocol mapper + client scope
                -> claim in token or attribute in SAML assertion
```

If `departmentNumber` exists in LDAP yet the Keycloak user lacks `department`, check the LDAP mapper. If `department` is right on the user yet new tokens lack the claim, check protocol mappers and client scopes. The two mapper types handle two separate legs.

### 8.2. Building an explicit mapping table

| Sample LDAP data | Expected Keycloak target | What to inspect |
| --- | --- | --- |
| `uid` | Username | Uniqueness, normalization, and lookup attribute |
| `mail` | Email | Populated, valid type, single vs. multi-valued |
| `givenName` | First name | Mapper reads exact attribute |
| `sn` | Last name | Not confused with full `cn` |
| `departmentNumber` | Attribute `department` | Target name and authoritative source |
| Group `member` | Group membership | DN values and membership retrieval strategy |

This is the contract of the sample dataset, not a mandatory automatic mapping. Inspect existing mappers, not only mappers expected to have been created.

For an attribute mapper, check at minimum:

- Are the LDAP attribute name and target attribute name exact?
- Does the attribute exist and does the bind account have read rights?
- Is handling of missing values, multi-valued attributes, or data types appropriate?
- Does the mapper read LDAP directly or use stored values, and when does it update?
- Is another mapper also writing to the same target attribute?
- Are read-only/write rules and provider mode consistent?

Do not treat a stale value in the local database as proof the current mapper still works. It may have been written by an import prior to a config change.

### 8.3. Group membership easily breaks on schema differences

The sample group uses:

```text
member = uid=alice,ou=people,dc=example,dc=com
```

The value is a DN, not the username string `alice`. If the mapper interprets membership as a username or searches the wrong group branch, members will be missing even though LDAP holds the data.

Points to compare:

| Component | Question |
| --- | --- |
| Groups DN | Does the group reside under the searched branch? |
| Group object class | Does it match the real schema? |
| Group name attribute | Which attribute supplies the Keycloak group name? |
| Membership attribute | Is data on the group like `member`, or another mechanism? |
| Membership value type | DN, username, or vendor-specific type? |
| Nested groups | Does the system require direct membership or inherited relationships too? |
| Mapper mode | Is membership read directly, imported, or managed under what mode? |

Do not assume `memberOf` always exists on every LDAP server. It can be an attribute generated by configuration/vendor, and nested group handling varies as well. Test with a direct user in a small group before testing multi-level groups.

### 8.4. Missing or excessive permissions

Group mappers, role mappers, and protocol mappers are not the same step. A user belonging to a group in Keycloak does not guarantee tokens contain group claims; a correctly named group does not guarantee it carries expected business roles.

Conversely, a hardcoded mapper or locally assigned role can leave a user with permissions even after LDAP membership changed. Check all effective role sources, including inherited groups and composite roles, before concluding LDAP granted excessive rights.

With updated data, obtain a fresh token/assertion to verify. Old tokens do not mutate when mappers or memberships are edited.

## 9. Slow synchronization: separating latency from runtime

Two different questions:

```text
How long does it take for an LDAP change to become visible to applications?
How long does a single synchronization run take to finish?
```

A fast job running only once an hour still has high latency. A job triggered frequently that runs longer than its interval will not yield near-real-time data either.

Observed latency can be modeled as:

```text
Latency to application
≈ wait for sync schedule or appropriate read
+ query and processing time
+ cache delay
+ time until next token/assertion issuance
+ application cache if present
```

This formula aids analysis and is not a Keycloak SLA guarantee. Individual mappers and modes may read data at different times.

### 9.1. Full sync vs. changed-users sync

Full sync evaluates all users in the configured scope. Changed-users sync processes only the set of users identified by change detection. Do not treat changed sync as a real-time change stream for every relationship and data type.

Determine:

- Which directory attribute or mechanism detects changed users?
- Can the bind account read that data?
- Has the directory replica Keycloak reads received the change yet?
- Does editing only a group put the user into the changed-users set?
- Did the previous sync succeed completely or fail partially?

For instance, editing `member` on a group does not necessarily update a user's modification timestamp in the way the user-picking job expects. When memberships fail to update, inspect the group mapper's sync mechanism and operations rather than just re-running changed-users sync.

Do not assume full sync automatically resolves every deletion, move, unlink, or membership revocation. Read the exact provider/mapper behavior and options for missing entries, and test with sample users first.

### 9.2. Timing each stage

| Stage to measure | Observable symptoms |
| --- | --- |
| Connection/TLS/bind | Long delay before first query |
| User search | Slow filter response, directory scanning many entries |
| Membership search | Users with few groups are fast, users with many groups very slow |
| Mapper processing | Queries multiply per user or per group |
| Keycloak database writes | Directory is fast yet job stays slow; DB waits/locks |
| Pagination/batching | Stops at result limits or load spikes per batch |
| Resource contention | Sync overlaps login traffic peaks or backups |

A useful before/after table includes users evaluated, users created/updated, error count, total duration, throughput, and impact on login latency. Do not look only at a "sync finished" message.

## 10. Optimizing based on measured causes

### 10.1. Filters, scope, and indexing

Searching the entire tree with unindexed filter predicates can be expensive. Narrow base DN and filters per policy; work with the directory team to verify whether real queries use appropriate indexes.

Do not add arbitrary indexes on a live directory or alter filters solely to shrink result counts. Every optimization must preserve the exact set of identities permitted to use the realm.

### 10.2. Pagination and batch size

Pagination queries large result sets page by page; LDAP provides the Simple Paged Results control for this. It does not bypass all server limits or make a slow filter fast. [LDAP paged results, RFC 2696](https://www.rfc-editor.org/rfc/rfc2696.html)

Distinguish LDAP page size from the sync job's processing/write batch size if the version exposes both. Larger batches can increase memory and transaction time; smaller batches can increase round trips. Choose by measuring in a representative environment.

### 10.3. Connection pooling and timeouts

Reusing connections reduces connection and TLS handshake overhead. However, consider directory connection limits, network device idle timeouts, and stale closed connections. Pooling cannot fix filters or mappers generating excessive queries.

Distinguish connect timeout, read timeout, and directory search time limits. Raising timeouts only allows waiting longer; it does not prove throughput or health improved.

If errors only occur after idle periods, check when the directory/proxy closes idle connections and how the client detects dead sockets. If only one node fails, check network config, CA trust, and provider config on that node first.

### 10.4. Scheduling and concurrent load

Do not trigger back-to-back full syncs to "push" data while a job is already causing load. Measure single-run duration, contention with logins, and how the version coordinates sync schedules across a cluster.

Choose schedules based on freshness requirements per field. Email or department may have different tolerances than revoking sensitive permissions. If permission revocation must happen faster than sync intervals and token lifespans, a supplementary design is needed rather than assuming LDAP sync covers it.

## 11. Login succeeds but data stays stale

Trace a concrete change, such as changing Alice's `departmentNumber` from `support` to `finance`:

| Checkpoint | Expectation |
| --- | --- |
| LDAP replica read by Keycloak | Returns `finance` |
| Query with provider's bind account | Sees attribute and new value |
| Keycloak user model after appropriate update path | Target attribute is `finance` |
| Fresh token/assertion for the right client | Target claim/attribute contains `finance` |
| Application receiving fresh token | Enforces policy using new data |

If LDAP is right yet Keycloak is stale, inspect mode, mappers, cache, and synchronization. If Keycloak is right yet new tokens lack it, inspect protocol mappers/client scopes. If new tokens are right yet the app still displays old data, inspect app caches or sessions.

Do not wipe all caches or restart the cluster as a first move. First record which layer holds stale data and test a scoped refresh path. Caches can explain latency, but clearing caches will not fix a mapper reading the wrong source.

When the directory locks a user or removes membership, the user may still hold an SSO session or issued tokens. Data synchronization and session/token revocation are related but distinct tasks. Measure new logins, new tokens, and requests using old tokens separately.

## 12. Controlled incident-handling workflow

### Step 1: Pick one user and one operation

Record realm, provider, sample user, timestamp, node, and failing operation: login, search, sync, attribute update, or token issuance. Do not start by dumping the entire directory tree locally.

### Step 2: Classify the first failing layer

From logs and read queries, determine whether failure is at transport, bind, search, mapper, sync, or claim issuance. A sync failure caused by TLS does not require editing email mappings.

### Step 3: Reproduce the minimal query

Use the exact server, bind account, base, scope, filter, and attribute set. If standalone reads are already slow or missing data, work with the directory team before scaling Keycloak resources.

### Step 4: Compare provider and mappers

Check authoritative source, Import Users, Edit Mode, stable identifiers, group schema, and recent edits. Inspect existing mappers rather than assuming they were regenerated under a new mode.

### Step 5: Change one evidence-backed cause

For example, fix the CA chain, update the bind secret reference, fix the intended base DN, or adjust membership type. Verify with the sample user before expanding scope.

### Step 6: Verify through to the application

Do not stop when Admin Console shows the right email. Sign in properly, fetch a fresh token, and verify policy enforcement at the identity-consuming service.

### Step 7: Document root cause and limits

Conclusions must state which layer failed, evidence, applied change, and unverified boundaries. If you only tested one user, do not report that the entire directory was reconciled.

Do not use Remove imported users, Unlink users, deleting the provider, or bulk re-import as a routine refresh step. These operations affect identity links and data; they require dedicated plans with defined impact and recovery.

## 13. Logs and evidence records

A minimal record should include:

- Keycloak version and directory vendor.
- Realm, provider, node, and timestamp with timezone.
- Operation, result codes, and measured stage durations.
- Sanitized Base DN/filter/schema.
- Relevant mappers, mode, and attribute sources.
- Number of users/groups in test scope, sync results, and partial errors.
- Comparison across LDAP, user model, and new tokens.

Scoped LDAP logging can be raised to observe queries and mapper configurations when needed; verbose logs can contain DNs, filters, attributes, and personal data. Enable briefly, restrict access, and sanitize before sharing. Never put bind credentials, user passwords, or tokens in records.

You do not need to log everyone's entire group memberships to prove a query is slow. Group counts, nesting depth, and one anonymized example are usually better initial evidence.

## 14. Illustrative scenarios

### Scenario A: Test authentication succeeds, yet new user is invisible

The bind account is valid, but the new user sits in `ou=contractors` outside Users DN. Queries using the current base also do not return the user.

Fix depends on policy: add the approved scope or configure a provider suitable for the new branch. Do not open the whole tree if only one approved branch should join the realm.

### Scenario B: Membership sync fails to update despite changed-users sync reporting success

The directory team only edited the `member` list on a group. The changed-users detector did not pick up Alice as expected, while the group mapper has its own sync or read path.

Check which changes the detector sees and when the mapper runs. Test a sample group/user using the mapper's exact mechanism, then verify membership and fresh tokens. Running changed-users sync repeatedly will not add events the user selector does not see.

### Scenario C: Full sync slows down after adding a group mapper

Logins for users with few groups remain fast, yet users in many groups with deep inheritance become noticeably slow. Membership queries spike.

Measure mapper queries and group topology, and check schema-appropriate indexes/filters/membership strategies. Increasing user batches or adding Keycloak nodes may place more load on the directory without lowering per-user cost.

### Scenario D: Editing department in Keycloak reverts to the old value

The actual authoritative source remains LDAP and the mapper reads values from the directory. Local edits do not match the data source contract.

Fix the value in the authoritative system or intentionally change the governance design for that field. Switching the whole provider to `UNSYNCED` just so one field is not overwritten can cause broader drift.

## 15. Practice exercise and completion criteria

Use a test directory with two users and one group, never production data. Design the mapping table and designate authoritative sources before running.

Execute:

1. Read Alice using the provider's exact bind account and filter.
2. Verify basic data maps to Keycloak and fresh tokens.
3. Modify an attribute in LDAP and measure when each layer sees the change.
4. Add/remove Alice from a group and identify the membership update mechanism.
5. Intentionally craft a filter excluding Alice to distinguish empty search results from password errors.
6. Introduce a scoped mapper error, identify which stage breaks, then fix the exact mapper.
7. Measure a sync run on the test set and record counts, duration, errors, and login impact.

The exercise passes when the learner can pinpoint up to which layer data is accurate, which query proves it, and which change fixes the root cause. Results must include untested limits, especially user deletion, nested groups, directory failover, and permission revocation propagation on already issued tokens.
