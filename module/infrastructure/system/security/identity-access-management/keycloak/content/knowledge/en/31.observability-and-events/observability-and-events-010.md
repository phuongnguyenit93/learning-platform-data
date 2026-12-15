# Limiting Personal Data and Log Access Permissions

Keycloak logs help detect login errors, investigate permission changes, and spot anomalous behavior. Those same logs can centralize usernames, emails, IP addresses, user identifiers, sessions, and security configurations in an easily searchable place. If credentials or tokens are also logged, the observability system can even become an unauthorized entry path into the identity platform.

The goal is not to keep all data and merely lock down the viewing UI. You must limit data at collection time, protect copies across pipelines, and grant viewing permissions scoped by role, realm, tenant, and time needed. This lesson shows how to do that for Keycloak and associated log, event, and trace stores.

## 1. Learning Objectives

After this lesson, you can:

- Identify direct identifiers, indirect identifiers, and secrets appearing in log sources.
- Design lists of retained fields, excluded fields, and appropriate pseudonymization.
- Distinguish event viewing rights in Keycloak from access rights in external log platforms.
- Build viewing permissions scoped by realm/tenant, business purpose, and time.
- Manage retention, exports, backups, and emergency access.
- Test authorization across APIs, queries, dashboards, and export paths.

## 2. Mapping the Entire Data Path

Identity logs do not reside only inside the Keycloak Admin Console.

```mermaid
flowchart LR
    K[Keycloak] --> E[User events and admin events]
    K --> R[Runtime logs]
    P[Ingress or reverse proxy] --> A[Access logs]
    C[Applications and APIs] --> L[Integration logs and traces]
    E --> G[Collector or pipeline]
    R --> G
    A --> G
    L --> G
    G --> S[Log store and SIEM]
    G --> T[Trace store]
    S --> D[Dashboards, search, and alerts]
    S --> X[Exports, reports, and backups]
    T --> X
```

A field redacted in Keycloak can still leak at a proxy or application. For example:

- Authorization codes appear in callback query strings logged verbatim by access logs.
- `Authorization` headers are captured in traces by HTTP client instrumentation.
- Emails appear in user event details or administrative requests.
- Admin events store resource representations containing numerous user attributes.
- Alerts post full sensitive records to broadly read channels.
- Investigators export results to personal machines and share them beyond the original scope.

Therefore, policy must cover sources, transit, stores, reading tools, and exported copies.

## 3. Classify Data Before Deciding to Retain It

### 3.1 Not Only Email Can Identify a User

| Category | Examples in identity systems | Initial assessment |
|---|---|---|
| Direct identifiers | Email, phone number, real-name username | Retain only with clear purpose; restrict readers |
| Indirect identifiers | User ID, session reference, IP, behavior-linking trace ID | Can still identify or track; requires protection |
| Security context | Realm, client, role, group, flow, device | Can reveal org structure, permissions, and behavior |
| User content | Profile attributes, form values, display names | Do not collect wholesale merely for convenience |
| Secret material | Passwords, OTPs, secrets, tokens, codes, cookies | Exclude from routine logs |
| Operational data | Timestamps, node, version, stage, error category | Generally useful yet still requires context review |

Realm or client names may also contain customer or user names if named that way. Never assume all technical metadata is automatically public.

A random trace ID contains no username, yet if it links multiple operations of one account, it retains behavioral linkage value. Protect it according to actual purpose and access controls.

### 3.2 Data to Exclude from Routine Observability Paths

- Passwords, OTPs, recovery codes, and authenticator secrets.
- Access tokens, ID tokens, refresh tokens, and SAML assertions.
- `Authorization` headers, client secrets, and identity-source credentials.
- Authorization codes, code verifiers, and session cookies.
- Request/response bodies containing credentials or unnecessary profile data.
- URLs, query strings, or referrers that may carry codes, state, or personal data.
- Private keys and keystore passwords.
- Decoded token data or credentials placed into custom error messages.

Base64 or JWT decoding does not strip sensitivity. Encrypting a log file containing credentials also does not make logging credentials a valid design; anyone permitted to open the file can still use them.

## 4. Minimize Based on Questions to Answer

### 4.1 Start from Purpose

For example, answering “which client has failing code exchanges after deployment?” usually requires timestamp, realm/client, stage, outcome, error category, and version. It does not require passwords, tokens, or full user profiles.

Investigating a compromised account may require more detailed identifiers and IPs over a bounded timeframe. That is a different scope from day-to-day operations dashboards.

| Purpose | Fields typically useful | Fields not automatically needed |
|---|---|---|
| Post-deploy error tracking | Stage, error category, version, node, scoped realm/client | Email, tokens, form contents |
| Latency measurement | Timestamp, duration, normalized route, dependencies | Cookies, full queries, profiles |
| Single-login support | Attempt reference, timestamp, client, normalized outcome | Credentials and data of all users |
| Anomalous access investigation | Appropriate actor, IP per policy, timestamp, action type | Full bodies of every request |
| Permission change auditing | Actor, target, change type, timestamp, outcome | Unrelated attributes of the target |

Field lists should be reviewed when adding new flows, providers, or integrations. Fields safe on one endpoint may be unsafe on another.

### 4.2 Use an Allowlist

Designing around an explicit list of allowed fields is easier to govern than “log everything and search for secrets to delete.” A new field added by an upgrade will not automatically leak outward.

Example **custom-designed policy schema**, not a direct Keycloak configuration:

```yaml
dataset: identity-events-normalized
allowed_fields:
  - occurred_at
  - event_type
  - stage
  - outcome
  - error_group
  - realm_reference
  - client_reference
  - node_reference
  - runtime_version
  - support_reference
conditional_fields:
  actor_reference: pseudonymize_and_restrict
  source_ip: restricted_short_retention
drop_categories:
  - credentials
  - tokens
  - session_cookies
  - raw_request_body
  - raw_response_body
  - unfiltered_query_string
```

Illustrative policies must be mapped onto concrete pipelines. Merely committing a policy file does not mean collectors enforce it.

### 4.3 Filter as Early as Possible

Prefer preventing sensitive data from being written at the source. Add filtering at collectors and stores for defense in depth, bearing in mind data written to local files or stdout may already be copied by other agents before central collectors filter it.

For URLs, retain normalized routes/paths and explicitly permitted parameters. For headers, keep needed metadata rather than the entire header map.

Internal errors and exceptions must also be checked: a custom message can embed request bodies or user input even when access log formatting is safe.

### 4.4 Normalize Input Data

Usernames or error fields may be caller-supplied. Bound sizes, sanitize control characters, and use structured logging formats to prevent log injection or line breaking.

Normalization must retain necessary investigative meaning without creating uncontrolled raw copies. If an incident demands preserving special artifacts, place them in a separate scoped investigation store.

## 5. Masking, Hashing, Pseudonymization, and Anonymization Differ

### 5.1 Display Masking Does Not Protect Originals

A dashboard displaying `a***@example.test` helps support staff, yet if the search API still returns full emails or exports contain originals, data access is not actually restricted.

Masking must be enforced at the layer matching the goal. When the goal is preventing viewers from receiving original fields, the server must enforce it across both UI and APIs.

### 5.2 Plain Hashing Has Limits

Emails, phone numbers, and usernames typically occupy predictable value spaces. An unkeyed hash can be matched using guessed candidate lists.

To link an actor across events without displaying original IDs, use keyed pseudonymization or a controlled mapping service. Conceptual example:

```text
actor_reference =
    keyed_pseudonym(
        protected_key,
        environment || realm_identifier || stable_subject_identifier
    )
```

This is a design illustration. Use proper libraries and key management; never place keys in logs or public config repositories.

Including environment and realm prevents colliding two subjects sharing an ID across boundaries. Sharing or separating keys across tenants and time periods must be decided based on investigative needs and linkage bounds.

### 5.3 Pseudonymization Still Enables Behavioral Tracking

A stable token allows linking multiple events to the same actor. Therefore, it still requires access controls, retention limits, and purpose restrictions.

If a lookup table or re-identification service exists, permissions to use it should be separate from daily log reading. Re-identifying someone must tie to a specific task and be audited.

Rotating pseudonymization keys limits long-term linkability, yet impacts historical queries. Manage key versions and cross-period investigation methods rather than rotating keys arbitrarily and breaking needed correlation.

### 5.4 IPs and Aggregated Data

Full IPs can be kept in a restricted set briefly and then coarsened or summarized, if operationally justified. Truncating addresses does not guarantee data is unidentifiable, especially when combined with other attributes.

Aggregated data in small cohorts can also reveal an individual user or tenant. When sharing reports broadly, evaluate cohort sizes, time granularity, and cross-source linkability.

Never call data “anonymous” simply because emails were replaced with hash strings.

## 6. Viewing Rights Inside and Outside Keycloak Are Separate Domains

### 6.1 Realm Event Viewing Rights

In versions using the `realm-management` authorization model, `view-events` is a permission associated with event viewing tasks. Verify exact effective scope on your running version and UI/API, including which event types a reader can access.

Do not grant broad administrative permissions just so support staff can view login history. Event viewing rights differ from modifying event storage config, modifying users, editing clients, or administering realms.

An account inside the target realm, a central admin account, and a cross-realm account may have very different scopes. Inspect effective permissions of the specific principal rather than looking solely at role names.

### 6.2 Permissions Do Not Automatically Follow Copies

Once events enter a log store or SIEM, Keycloak permissions no longer protect those copies. External platforms need their own authentication and authorization.

For example, someone restricted to viewing events of realm A in Keycloak can still read all realms if granted an index-wide search role in the log store. Conversely, revoking a role in Keycloak may not immediately revoke active sessions or independently granted permissions in observability tools.

Manage permission lifecycles across both domains, covering offboarding, role changes, task completion, and emergency revocation.

### 6.3 Configuration Rights and Read Rights Should Be Separated

Evaluate permissions separately for:

- Reading aggregated operational metrics.
- Searching detailed events.
- Viewing original identifiers or full IPs.
- Exporting results.
- Using pseudonym re-identification services.
- Modifying pipelines, filters, and retention.
- Deleting data or altering immutability policies.
- Administering accounts, keys, and storage.

Someone who modifies pipelines can intentionally or accidentally expose data even without current read access. Someone who deletes logs can impair investigations. Do not treat these merely as variants of a “viewer” role.

## 7. Designing Permissions by Role and Scope

### 7.1 Illustrative Permission Matrix

| Job function | Default data scope | Restrictions to maintain |
|---|---|---|
| Service operations | Metrics and normalized events for owned systems | No default access to credentials, full IDs, or all tenants |
| User support | Events for assigned cases/realms with minimal fields | Cannot search full history of all users |
| Security investigation team | Detailed data needed for specific incidents in defined windows | Purpose-bound, scoped, and access-audited |
| Tenant admin | Permitted data of that tenant only | Cannot infer other tenants' data via search or aggregates |
| Auditors | Records and timeframes per mandate | Read-only, export-controlled, excluding unrelated data |
| Log platform admin | Storage operational functions per mandate | Separate content/key access where possible; monitor privileged actions |

This is a design matrix, not built-in Keycloak roles. Map it to real permissions in your active tools.

A highly privileged platform administrator may bypass UI controls or read storage directly. Designs must acknowledge this boundary, minimize who holds such privilege, separate keys where feasible, and strengthen auditing. Never claim a dashboard filter protects data from every infrastructure administrator.

### 7.2 Realm Does Not Always Equal Tenant

If each tenant has a separate realm, realm is usually an easier partitioning boundary to apply. Still, central admin accounts or shared pipelines can create cross-realm access paths.

If multiple tenants share one realm, filtering by realm is insufficient. Clients also do not always map 1:1 to tenants because one client can serve multiple tenants and a journey can involve shared resources.

Tenant references used for authorization must come from trusted mappings or context. Never rely solely on a caller-supplied field, query parameter, or unverified attribute to authorize log reads.

### 7.3 Server-Side Enforcement

Controlled data-reading flow:

```mermaid
flowchart TD
    U[Authenticated reader] --> P[Check current permissions and job scope]
    P --> Q[Enforce realm or tenant bindings server-side]
    Q --> F[Restrict fields and time window]
    F --> S[Execute query with scoped store credentials]
    S --> R[Filter results and control exports]
    R --> A[Audit data access]
```

Filters in a dashboard URL are not an authorization boundary. Users can edit URLs, call APIs, use query tools, or open different dashboards.

Enforce corresponding limits in query services and stores per platform capabilities. If a log store cannot cleanly enforce document/field-level controls, separate datasets, indexes, data streams, or access accounts.

Choose separation models based on security guarantees and operational overhead; do not assume one shared index is always safe or one index per tenant is always optimal.

### 7.4 Frequently Overlooked Paths

Inspect as well:

- Query autocomplete suggestions while typing.
- Realm/client dropdown lists or document counts.
- Global statistics and comparison charts.
- Downloads, CSV exports, and search APIs.
- Shared dashboard links or snapshots.
- Email, chat, and webhook alert payloads.
- Reports generated by broadly privileged service accounts.
- Search result caches after a reader's permissions are revoked.

Someone blocked from viewing another tenant's event contents might still infer activity via result counts or client names appearing in search autocomplete.

## 8. Detailed Data Access During Incidents

### 8.1 Time- and Purpose-Bounded Access

During investigations, responders may need broader scope than daily operations. Grant access specifying:

- Incident ticket or business purpose.
- Dataset, realm/tenant, and field groups.
- Event time window readable.
- Grant validity duration.
- Responsible person or role.
- Export permission if genuinely required.

This is an operational control design, not a requirement to re-request permission for every routine dashboard view. Routine tasks should hold minimal standing access; sensitive expansions must be governed by risk level.

### 8.2 Emergency Access

Maintain a break-glass access path usable when the identity system or SSO fails. This access must have clear scope, expiration, credential protection, and auditing.

An emergency account that exists yet whose credentials cannot be retrieved when Keycloak is down fails its purpose. Conversely, a non-expiring shared account kept “just in case” creates ungoverned privilege.

After use, verify elevated access is revoked, active sessions or credentials are handled, and any exports created are brought under governance.

### 8.3 Auditing Who Viewed Logs

Log-store access audits should capture who read which dataset, when, query scope or purpose, export actions, and outcomes. You need not store raw queries verbatim if queries contain emails or personal data; store normalized forms and safe references per design.

Readers of sensitive events must not be able to arbitrarily delete audits of their own reads. Audit stores need commensurate protection and privileged-access monitoring.

Auditing log reads does not replace authorization: detecting unauthorized reads after data was already exfiltrated still carries cost and impact.

## 9. Retention Must Follow Datasets and Copies

### 9.1 Do Not Use One Retention Period for All Data

Detailed data, normalized data, and statistics serve different purposes. Lifecycles can differ based on investigative needs, organizational policy, and applicable obligations.

Hypothetical example illustrating tiering:

| Dataset | Illustrative duration | Permitted readers |
|---|---|---|
| Events with full IPs for near-term investigation | 7 days | Restricted investigation team |
| Normalized events with pseudonymized actors | 30 days | Scoped operations teams |
| Statistics assessed for re-identification risk | 90 days | Trend-reporting teams |

These numbers are not Keycloak defaults or universal recommendations. Set durations from concrete purposes and requirements while checking volume and recovery capability.

### 9.2 Expiration in Keycloak Does Not Delete External Copies

Realm user-event expiration policies, if enabled, do not automatically purge data from:

- Central log stores and SIEMs.
- Trace backends.
- Object storage.
- Search caches or dashboard snapshots.
- Investigator exports.
- Backups and recovery replicas.
- Alert channels or ticketing systems.

Inventory destinations and confirm real expiration mechanisms for each. Test with tagged synthetic data rather than only reading configurations.

### 9.3 Backups and Immutable Stores

Immutable storage protects evidence from tampering/deletion, yet can complicate selective per-record deletion. Design retention upfront in alignment with data obligations.

Never promise that deleting from primary systems instantly purges every backup. Know which copies persist, how access is restricted, when they expire, and which policies must reapply upon restore.

Cryptographic erasure (deleting encryption keys) can render a dataset unreadable in some designs, yet does not selectively delete one user if all data shares a single key. Also inventory copies of keys and exported data.

### 9.4 Data Preserved for Incidents

When a subset of data must be held for an active investigation, create a separate scope and storage location with an owner, reason, read controls, and review date. Never silently disable retention across the entire log store for one case.

Upon closure, disposition data per agreed policy and record the outcome. Specific retention or deletion requirements must align with regulations actually governing your organization, rather than guessing from generic timelines.

## 10. Exports, Alerts, and Sharing

### 10.1 An Export Is Issuing a Copy of Data

Viewing permission does not imply bulk download permission. Exports lose source filters and controls once files open in external tools.

Bound:

- Record count and time range.
- Exported fields.
- Recipients and destinations.
- Retention lifetime.
- Storage and transfer methods.
- Auditing of each export.

Exports must continue enforcing the requester's realm/tenant scope. A service account generating reports must never bypass recipient limits simply because it holds broad read rights.

### 10.2 Alerts Should Carry Minimal Data

An alert can include error category, service scope, timestamp, and a link to an authentication-gated interface. Do not paste full events with IPs, emails, and session details into broad channels.

Links to data also require read authorization; knowing a URL or support code is not permission to access data. Shareable links opening data need expiration and matching policies.

Ticketing or chat systems have separate retention and reader pools. An event well protected in a SIEM leaks if alert payloads are copied verbatim elsewhere.

### 10.3 User Support

Provide a secret-free support reference code for users reporting errors. Support staff use that code to look up records within their permitted scope.

Never ask users to send passwords, OTPs, or tokens to “find the exact log.” If screenshots are needed, instruct them to avoid URLs, cookies, or credential contents; support tools themselves should also minimize sensitive capture.

## 11. Testing Viewing Permissions and Minimization

### 11.1 Access Test Suite

Use test accounts with varying permissions and test data across at least two realms/tenants:

| Test case | Expected result |
|---|---|
| Viewer of realm A queries realm B | Receives no out-of-scope data |
| Viewer alters dashboard parameters | Server still enforces authorization |
| Calling API directly instead of UI | Same data and field restrictions apply |
| Exporting results | Preserves scope limits and export permissions |
| Viewing query autocomplete/statistics | Leaks no names or activity outside scope |
| Elevated grant expires | Can no longer read or export under old grant |
| Revoking rights while session is open | Revocation behavior meets defined policy |
| Using shared link with another account | Must pass corresponding authorization checks |
| Viewer tries editing retention or deleting logs | Rejected |
| Log reader tries deleting log-access audits | Cannot exceed privileges |

Verify server-side and at actual stores. A screenshot showing a hidden menu does not prove a user cannot call the API.

### 11.2 Data Test Suite

In a controlled environment, use non-real-secret markers to verify:

- Whether callback query strings are logged verbatim.
- Whether headers/bodies are filtered at sources and collectors.
- Whether custom exceptions embed form values into messages.
- Whether admin event representations contain unneeded fields.
- Whether traces capture token endpoint requests/responses.
- Whether alerts and exports retain prohibited fields.
- Whether expired data actually disappears from sets due for deletion.
- Whether pipelines handle new post-upgrade fields according to allowlists.

Never use real production passwords or tokens to test filters. Synthetic markers catch leaks without creating real credential incidents.

### 11.3 Periodic Reviews and Post-Change Checks

Re-verify after upgrading Keycloak, swapping listeners, enabling debug, adding providers, changing collectors, adding dashboards, or changing alerting tools. Such changes can introduce new fields or output paths.

Periodically review permissions against current roles, dataset owners, and unclosed emergency grants. Do not retain historical permissions merely because an account still exists.

## 12. Responding When Secrets Enter Logs

A token string in logs is not merely “too much data.” It can be a compromised credential.

Response must address both emission sources and copies:

1. Stop further logging at emitters and pipelines.
2. Restrict access to affected datasets.
3. Identify secret types, timeframe, and where records were copied/exported/alerted.
4. Execute rotation, revocation, or appropriate response per credential type.
5. Handle copies per procedures and evidence-preservation requirements.
6. Verify updated filter configs work using safe test data.
7. Review potential accessors and related audits.

Deleting a log line does not invalidate tokens or secrets. For access tokens verified locally by APIs, validity depends on lifetimes and architectural revocation/validation mechanisms. Coordinate with actual token consumers.

Do not keep intact raw credentials in tickets “as evidence” unless strictly required. Keep minimal investigative trails inside controlled storage.

## 13. Real-World Scenario

A platform uses three realms for three customer groups. Keycloak grants per-realm event viewing, yet the pipeline ships all events into one shared index. The support dashboard only filters realms via URL parameters.

A support agent alters the URL parameter and sees usernames and IPs from another realm. Upon export, the file even includes fields the dashboard masked. The flaw lay in log-store permissions and export paths, even though Keycloak permissions were originally configured right.

The design was fixed by enforcing realm scope in the query service/store, restricting fields server-side, separating export rights, and testing with accounts from each realm. Routine support uses pseudonymized actor IDs and support codes; detailed identities open only under authorized tasks.

Later, operations discovered callback access logs still contained authorization codes. They fixed proxy and application configs, inventoried copies, assessed exposed credentials, and ran marker tests to confirm sensitive queries were no longer logged.

Two independent issues required two layers of defense: limiting collected data and limiting who can read what remains.

## 14. Practice Exercise

Design a logging policy for a Keycloak deployment with two dedicated realms and one multi-tenant shared realm. Data flows to a SIEM, trace backend, and alerting system.

Prepare:

1. A table of data sources, sensitive fields, and where copies can appear.
2. An allowlist of fields retained for routine operations.
3. Actor pseudonymization design and re-identification permissions when needed.
4. A permission matrix for operations, support, tenant owners, and security investigations.
5. Trusted tenant boundaries inside the shared realm.
6. Lifecycles for detailed data, normalized data, exports, and backups.
7. A test suite covering UI/API/exports/shared links and expired permissions.
8. A response plan if refresh tokens appear in traces.

A satisfactory design answers which data is kept, why it is kept, who can actually read it across every path, and when data or access rights expire. These answers must be proven through system behavior, not merely by a “viewer” label or a dashboard that masks emails.