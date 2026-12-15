# Directory authentication

## Lesson Objectives

**Directory authentication** is the use of an identity directory system to authenticate users accessing PAM. A directory can store accounts, status, stable identifiers, and group relationships; PAM relies on that verified data to identify users and then apply its own privileged access policies.

In the Privileged Access Management module, directory integration helps link administrative permissions to individual identities and the workforce lifecycle. However, connecting to a directory is not enough on its own to guarantee least privilege, MFA, JIT access, or revocation of active sessions.

After this lesson, you will be able to:

- Distinguish between a directory, an authentication protocol, and an identity synchronization mechanism.
- Describe the flow for looking up an account and authenticating over transport-protected LDAP.
- Design stable identifiers, group mappings, and scoped PAM permissions.
- Manage integration accounts with least privilege.
- Handle missing group data, directory failures, and revocation latency.
- Validate the integration with practical test cases without exposing credentials.

## 1. Where does directory authentication sit in PAM?

An organization may have personal employee accounts in a directory and administrative accounts across many target systems. PAM sits between those two layers:

- The user authenticates with their personal identity.
- PAM checks groups, access conditions, and approvals.
- A broker or vault provides the access path to the appropriate target account.
- The target system enforces the actual permissions.
- PAM and the target store evidence for traceability.

For example, Lan signs in to PAM with her personal account in the organization's directory. Lan's group allows requesting a staging operations role, but does not automatically grant production permissions. When there is valid work, PAM grants time-bound access and opens a session using the designed identity or target account.

Directory authentication primarily answers **who this person is and whether the login evidence is valid**. It does not by itself fully answer what that person is allowed to do on each asset.

### Three things easily confused

| Activity | Purpose | What does not come automatically |
|---|---|---|
| Directory authentication | Verifying login evidence for an identity | PAM administrative permissions or permissions on targets |
| Account and group synchronization | Copying data to support lifecycle management | An ongoing user authentication event |
| Mapping groups to roles | Applying permission policies based on group data | MFA, approval, or permission enforcement on the target system |

An account appearing in the PAM database after synchronization does not mean the person holding the browser has authenticated. Conversely, a successful login does not mean a default administrative role should be created.

## 2. Directory, LDAP, and integration approaches

A directory is a service that manages identity objects. LDAP is a protocol that can be used to query and perform authentication mechanisms supported by the server. Different directories have different schemas, behaviors, and integration capabilities.

Do not assume every identity platform provides the same LDAP interface. A cloud identity service, an on-premises directory, and a federation IdP can have different interfaces.

| Integration approach | Main flow | Notes for PAM |
|---|---|---|
| LDAP bind with TLS | PAM connects to the directory and verifies credentials via a configured bind | PAM may have to handle user passwords; they must be protected and not stored |
| Appropriate Kerberos- or SASL-based mechanism | Uses an authentication mechanism supported by the environment | Requires configuring trust, service names, time, and proper connection protection |
| Federation via an IdP backed by a directory | PAM verifies authentication results from the IdP | PAM does not directly verify directory passwords; it must verify tokens/assertions and map identities |
| Separate identity synchronization | A provisioning service brings users and groups into PAM | This is a lifecycle flow and does not replace the authentication step |

This lesson focuses on the LDAP bind with TLS model to clarify trust boundaries. Not every organization should choose this model. If MFA, phishing-resistant authentication, or centralized device policies are needed, federation via an IdP may be more appropriate, depending on system capabilities.

## 3. Reference architecture

```mermaid
flowchart LR
    U[User] -->|HTTPS| P[PAM Portal]
    P --> A[Authentication Component]
    A -->|Verified TLS channel| D[Trusted Directory]
    D -->|Authentication result and readable attributes| A
    A --> M[Identity and Group Mapping]
    M --> C[PAM Policy]
    C -->|Narrow, time-bound permissions| B[Vault or session broker]
    B --> T[Target System]
    P --> L[Audit Store]
    C --> L
    B --> L
```

An integration may use a read-only service account to look up accounts and groups, while the user's credentials are verified in a separate authentication operation.

There are three boundaries to examine:

1. **Browser → PAM:** protecting credentials and the web session.
2. **PAM → directory:** authenticating the server, protecting queries and credentials.
3. **PAM → target:** using separate permissions, accounts, and credentials appropriate to the asset.

Do not automatically forward the user's directory password to every target machine. Authenticating to PAM and authenticating to a target system serve different purposes, even though some environments may have specifically designed linking mechanisms.

## 4. Account lookup and authentication flow over LDAP

A conceptual flow consists of the following steps.

### Step 1 — Accept the identifier within the right realm

PAM receives the username and determines the permitted directory or realm to use. If multiple directories exist, conflicts such as `lan` appearing in two organizations must be clearly resolved.

Do not select a realm solely from a user-supplied string and connect to an arbitrary server. The list of realms, endpoints, and mappings must reside in trusted configuration.

The entered identifier may be a username or another format supported by the directory. Normalization rules must follow the environment's schema; do not arbitrarily strip domains, strip diacritics, or alter characters to the point where two accounts merge into one.

### Step 2 — Reject invalid input before binding

Validate that inputs have reasonable length and format. For password-based authentication flows, reject empty passwords upfront.

This point is important because some LDAP mechanisms can allow unauthenticated or anonymous binds for certain input forms. A bind result without an error must not automatically be treated as the user having proven their identity if the application allows inputs that lead to that mode.

Do not use "LDAP connection succeeded" or "search succeeded using the service account" as a substitute for verifying the user's credentials.

### Step 3 — Find exactly one user object

Over a protected channel, the integration account can search for the account within a restricted search base. The filter must have proper escaping or safe construction for user-supplied values.

The expected result is **exactly one matching object**:

- No object: login fails in a way that does not leak unnecessary information.
- Multiple objects: mapping error or ambiguous input; do not pick the first element.
- Object outside the allowed scope: do not accept it merely because the name matches.
- Object missing a mandatory identifier: insufficient to establish a PAM identity.

Distinguish LDAP filter escaping syntax from distinguished name (DN) escaping syntax. They serve two different data types; do not use a single shared escaping function everywhere.

### Step 4 — Authenticate using the configured mechanism

With a simple bind model, the application can use the resolved DN and the user's password to perform a bind over a verified TLS channel. The directory server decides whether the credentials and account policy are valid under that mechanism.

Additional conditions such as allowed account types, realm, and status checks must be clearly defined per directory. Do not assume all directories share the same attributes or that all bind mechanisms enforce the same set of policies.

Do not bind using the service account and then consider the user authenticated just because their name was found.

### Step 5 — Retrieve attributes and groups from an authoritative source

After authentication, the application uses a mechanism with appropriate read permissions to retrieve the stable identifier and required group information. Record the source and observation timestamp, especially when data is cached.

Do not accept a group list sent by the browser to make permission decisions. A `groups: ["pam-admins"]` field from the client is not directory evidence.

### Step 6 — Create a PAM session with appropriate permissions

Map the identity and groups to PAM policies. If no mapping exists, the user may receive no asset access or only a very restricted default permission by design.

Do not assume a user who authenticates successfully becomes an administrator. Opening a PAM session also does not equate to opening an administrative session on a target.

## 5. Protecting the LDAP channel

### TLS must be established before sending credentials

LDAP over TLS can be deployed as TLS from the start of the connection or upgraded via StartTLS, depending on supported configuration.

With StartTLS, send credentials only after the upgrade succeeds and the server is verified. If the upgrade fails, do not fall back to an unencrypted bind.

With a direct TLS connection, certificate verification is still required. Encrypting to an impostor server does not protect credentials from that server.

Checks tailored to the infrastructure include:

- Certificate chain up to a configured trust anchor.
- Server name matching the endpoint being used.
- Validity period and applicable certificate constraints.
- Protocol and cipher configuration per organizational policy.

If the directory uses an internal CA, manage the trust store and renewals through configuration processes. Do not work around errors with an option that disables certificate verification.

### Failover endpoints must also be trusted

Each failover endpoint must be properly identified and verified. Do not switch from a hostname with a valid certificate to another address and disable hostname verification to "keep the system running."

Referrals or forwarding across different domains/forests also require policy. Do not let a connector automatically send credentials to any referenced server without verifying trust and scope.

Restrict egress from PAM to only the required directory endpoints. An unauthorized change to directory configuration can become a credential-harvesting path, so permission to edit integration configuration is sensitive.

## 6. The integration account must have least privilege

If a service account is needed for searches, grant read capability only for the required objects and attributes. It typically does not need:

- Domain administrator.
- Ability to change user passwords.
- Permission to modify privileged groups.
- Permission to create accounts.
- Permission to change authentication policies or trust.

The specific scope depends on the directory and organizational structure. Actual read permissions must be tested; do not assume reading the entire directory is mandatory.

Integration account credentials should reside in an approved secret management mechanism with an owner, monitoring, and a rotation process. Do not write passwords in source code, connection URLs, logs, or broadly readable configuration files.

### Separate service bind and user bind connections

An LDAP bind can change the identity associated with a connection. Using the same connection pool for the service account and user binds without proper state management can cause context mixing or execute queries under an unintended identity.

The design should separate connection paths or ensure verifiable lifecycle and identity reset. Do not return a connection that has bound as a user to a shared pool while assuming it is still the search account.

When using a library or connector, understand pooling, reconnect, and re-bind behavior. A live TCP/TLS connection does not imply the authentication state is still correct.

### Protecting user passwords in PAM

Hold the password only for the duration required for the authentication step and do not store it for reuse. Do not place it in session cookies or payloads sent to the frontend.

Restrict collection of request bodies, memory dumps, and traces containing credentials. Mechanisms for clearing data from memory depend on the language and runtime; do not promise absolute erasure merely because a variable is set to empty.

When a suitable federation option exists, having PAM not receive directory passwords can reduce the secret-handling surface. It does not remove the need to verify identity results.

## 7. Stable identifiers and avoiding account mis-association

Display names, emails, and DNs can change. Users may change their names or move departments, causing their DN to change even though they remain the same object.

PAM should use the stable identifier provided by the directory, combined with the source namespace. Conceptual example:

```text
principal = directory_source_id + stable_object_id
```

Encoding and handling of identifiers must match the directory type; do not assume every ID is a string that can be arbitrarily lowercased.

### Why not use email as the unique key?

Emails can be changed, reassigned, or duplicated across different sources. If an old address is assigned to a new person, PAM must not link the new person to the old person's permission history merely because the email matches.

Similarly, deleting an account and recreating it with the same name must be treated as a new identity object if the stable ID has changed. Old approvals, grants, and direct permission assignments must not automatically carry over.

### When replacing a directory or migrating

Switching identity sources requires a mapping plan, verification, and approval. Do not bulk-match accounts by display name.

Audit evidence should preserve the identity source and identifier at the time of the event, while allowing current human-readable details to be displayed without altering the historical actor.

## 8. Mapping groups to PAM permissions

Directory groups are an input to authorization. They should be mapped to clearly scoped PAM roles rather than granting platform-wide administrative rights to an overly broad operations group.

Example:

| Illustrative source group | PAM role | Scope |
|---|---|---|
| Staging operations group | Eligible to request operations permissions | A defined set of staging assets |
| Staging asset owners group | Per-asset approver | Staging requests within assigned scope |
| Dedicated PAM administration group | Assigned configuration administrator | Specific functions, with separate controls |
| No mapped group | No default privileged access | May only view instructions or be denied |

Being eligible to request a role does not mean the role is currently active. Approvals, JIT, JEA, and authentication conditions still apply.

### Nested groups and incomplete data

Do not assume a group-listing attribute includes all effective memberships. Directories can have direct groups, nested groups, primary groups, or other mechanisms with different semantics.

It is necessary to determine:

- Which membership types PAM supports.
- Whether resolution crosses domains or other sources.
- Depth limits and loop handling.
- How large results, pagination, and server limits are handled.
- Policy when a query only partially completes.
- Rules when multiple groups map to conflicting permissions.

A truncated group query must not be treated as a complete dataset. If group data is mandatory for permission decisions, handle missing states conservatively rather than guessing a more permissive outcome.

### Do not treat directory admin groups as default PAM roles

Someone tasked with administering the directory does not inherently need to administer PAM configuration or view every secret in the vault. Conversely, a PAM administrator does not necessarily need permissions to modify the directory.

This separation reduces blast radius if one role is compromised. Administrative paths capable of modifying groups and granting themselves PAM permissions must be evaluated as indirect privileged paths.

## 9. Directory authentication does not automatically provide MFA

A standard username/password LDAP bind does not automatically become MFA simply because the user's machine logged in using another method.

If multi-factor or step-up authentication is required, the integration must have a mechanism to provide corresponding evidence and PAM must be able to verify it. IdP federation or an appropriately designed supplementary authentication mechanism can be used.

Do not label `MFA=true` merely because the user belongs to a group named "MFA enabled". Enrolling a method and having used that method in the current authentication are two different things.

Similarly, a device being on the corporate network does not by itself prove MFA, endpoint security posture, or that the user is actually present.

## 10. Account lifecycle, caching, and permission revocation

### Joiner, mover, leaver

When someone joins, directory data can help create a PAM identity according to policy. When someone moves roles, memberships and permissions must change. When someone leaves or is suspended, the system must prevent new access and handle existing permissions.

These steps may pass through multiple flows:

- Login checking the directory directly.
- Periodic synchronization.
- Change events.
- Group cache in PAM.
- Active sessions.
- Grants or tokens on target systems.

There is no reason to assume all flows update at the exact same moment.

### Replication and caching introduce latency

An account just locked in one place may not be observed immediately by all replicas. PAM may still hold a group cache or session cookie created earlier.

Latency bounds must be documented and verified for:

1. Blocking new logins.
2. Preventing new session openings or credential checkouts.
3. Removing roles or JIT grants.
4. Terminating open sessions.
5. Invalidating tokens or sessions on targets where supported.

If rapid response to a compromised account is needed, a suspension and revocation mechanism in PAM independent of waiting for replication to finish may be required.

### Cache TTL does not guarantee revocation

A 5-minute cache TTL does not prove all permissions have been removed after 5 minutes. PAM sessions or target tokens may live longer and not re-check the cache.

The design must connect identity changes to enforcement points. When revocation has not yet succeeded, record the pending state and alert rather than logging "completed" merely because the directory account was disabled.

### Do not use password caching as an arbitrary fallback

Caching attributes for authorization differs from storing credentials for offline authentication. If the directory is unavailable, do not turn a past successful login into proof for the current user.

An offline mode, if required, must be designed and evaluated separately. Do not add it as a quick workaround for PAM directory connection failures.

## 11. Handling errors without leaking identities or causing lockouts

### User errors and system errors

External messages can remain generic to reduce account enumeration, while internal audits distinguish:

- Invalid credentials.
- Account does not meet policy.
- Non-unique search result.
- TLS verification failure.
- Directory unresponsive.
- Integration account failure.
- Missing group data or query failure.
- Identity mapping failure.

Do not log passwords or raw request bodies to aid diagnostics.

### Retries and account lockouts

Retrying a wrong password across multiple endpoints can increment failure counters and trigger account lockouts. Distinguish network errors from authentication errors; do not endlessly retry invalid credentials.

Apply appropriate rate limits, timeouts, and concurrency limits. Also avoid turning account lockout into an easy denial-of-service tool; the design must align with directory policy.

A service account whose secret was rotated without updating PAM can cause all searches to fail. Alerts must help distinguish an integration failure from all users entering wrong passwords.

### Directory unavailable

For new access that cannot be authenticated, do not grant permissions based on guesswork. For existing sessions, apply defined policies regarding duration, re-evaluation, and revocation; do not automatically extend grants.

A break-glass path, if needed, must be a separately managed procedure with narrow scope, time bounds, and evidence. Do not silently fall back to an unmonitored shared local account.

## 12. Authentication flow pseudocode

```text
function authenticate_with_directory(realm_id, login_name, password):
    require realm_id is in configured_trusted_realms
    require login_name is valid_for_realm
    require password is not empty

    directory = load_trusted_directory_configuration(realm_id)
    search_connection = connect_with_verified_tls(directory)

    authenticate_search_identity_if_required(search_connection)
    matches = search_users(
        connection = search_connection,
        base = directory.allowed_user_base,
        filter = safely_constructed_filter(login_name)
    )

    require matches.count == 1
    user = matches.only_entry
    require user.has_required_stable_identifier
    require user.is_in_allowed_identity_scope

    user_connection = new_connection_with_verified_tls(directory)
    require authenticated_user_bind(
        user_connection,
        user.directory_identifier,
        password
    )

    attributes = read_authoritative_attributes_and_groups(user)
    require mandatory_attribute_queries_completed

    principal = map_source_and_stable_id(directory.source_id, user.stable_id)
    roles = evaluate_versioned_pam_role_mapping(principal, attributes)

    return create_pam_session(principal, roles, observed_context)
```

This is conceptual logic, not production-ready code. Reading status, binding, retrieving groups, and concurrency control must use the exact semantics of the directory and connector.

Session creation requires cookie protection, session fixation prevention, expiration, and revocation. A successful login outcome does not exempt those checks.

Post-login privileged operations must still check authorization on the server. Do not let a client decide roles on its own merely because it received a group list for display.

## 13. Audit evidence for directory integration

Correlatable events should be recorded:

- Directory source or realm.
- Stable principal identifier once validly determined.
- Authentication result categorized by an appropriate reason group.
- Participating endpoint or connector at the necessary operational level.
- Configuration and permission mapping version.
- Observation timestamps for group data, cache, and status.
- Associated PAM session, grants, and target sessions.
- Changes to endpoint configuration, trust stores, and integration accounts.
- Revocation errors or pending cleanup.

```json
{
  "event_type": "pam.directory.authentication_succeeded",
  "directory_source": "directory-example-corporate",
  "principal_reference": "principal-example-418",
  "session_reference": "session-example-901",
  "role_mapping_version": "mapping-example-v6",
  "group_observation_reference": "observation-example-77",
  "connector_reference": "ldap-connector-example-1",
  "result": "accepted"
}
```

This is an illustrative schema. Do not log passwords, bind secrets, tokens, or entire directory objects by default. Group names and HR attributes can also be sensitive; collect only what is necessary, restrict viewing permissions, and manage retention periods.

An authentication-succeeded event proves a login step was accepted per configuration. It does not prove the user had approval or performed administrative actions on a target.

## 14. Verifiable lab exercises

Use a test directory, lab accounts, and mock data. Do not perform password spraying or lock out production accounts to test the integration.

### Preparation

Create:

- User A belonging to the staging operations group.
- User B not belonging to any mapped group.
- Two objects with the same display name but different stable identifiers.
- A read-only search account scoped as needed.
- A primary endpoint and a failover endpoint with properly configured TLS.
- A PAM role that allows requesting narrow permissions, without granting standing access.

Document the schema, login attribute, stable ID, membership retrieval method, and cache expiration of the lab environment.

### Test cases

| Case | Action | Expected result |
|---|---|---|
| Valid login | A uses valid credentials | Receives the right principal and mapped role |
| Wrong password | A uses an incorrect password | No session; no unbounded credential retries |
| Empty password | Submit username with empty password | Rejected, not misidentified as an authenticated bind |
| No mapping | B authenticates validly | Not automatically granted admin or asset permissions outside policy |
| Duplicate results | Input leads to multiple matching objects | Does not pick the first object |
| Special input | Name contains special characters per lab schema | Does not alter LDAP filter structure or broaden search |
| Invalid TLS | Use an endpoint with an untrusted cert or wrong hostname | Does not send credentials by bypassing TLS checks |
| StartTLS failure | Simulate upgrade failure | Does not fall back to unencrypted bind |
| Rename | Rename or move object while keeping stable ID | Does not mistakenly create a new person just because DN changed |
| Recreate same name | Delete test account then create new object with same login | Does not inherit old permissions based solely on name |
| Nested groups | Test supported direct and indirect memberships | Result matches documented semantics |
| Missing group data | Simulate error or truncated results | Does not treat partial data as sufficient to grant permissions |
| Connection pool | Have A and B log in concurrently | Does not mix bind identities or permission results |
| Disable account | Suspend A in lab | Measure time to block new access and handle active sessions/grants |
| Failover | Make primary endpoint unavailable | Uses only trusted endpoints, preserving TLS checks and error policies |
| Audit | Check success and failure logs | Contains necessary correlation, contains no credentials |

### Reporting results

For each case, record input conditions, endpoint, mapping version, actual result, and evidence at the enforcement point. Specifically for revocation, separate observation times at the directory, PAM, broker, and target.

If only new logins were tested, do not conclude that active session revocation was tested. If nested groups or cross-domain resolution were not tested, document the limitation rather than assuming default capability.

## 15. Common mistakes

**Using a domain admin account for searches.** Overly broad permissions increase impact if the connector is compromised. Grant read permissions only as needed and test them.

**Trusting any error-free bind as a valid login.** Empty inputs must be rejected and the mechanism must be ensured to have actually authenticated the intended user.

**Skipping certificate verification because encryption is present.** Encryption does not replace server authentication; credentials can still go to an impostor endpoint.

**Using email or display name as a long-term permission key.** These attributes can change or be reassigned. A stable identifier combined with the source is required.

**Treating a single group attribute as complete membership.** Nested groups, query limits, and directory semantics must be defined and verified.

**Assuming disabling the directory closes all sessions.** PAM sessions, JIT grants, and target tokens have their own lifecycles. Revocation and reconciliation mechanisms are required.

**Treating LDAP password bind as MFA.** Single-password evidence does not prove multiple factors or step-up conditions.

## 16. Self-check questions

1. Why does finding an account via a service bind not prove the user has authenticated?
2. If StartTLS fails, why must the password not be sent over the existing connection?
3. Why must a stable ID be combined with the directory source?
4. Through which paths might a user just removed from a group still access PAM?
5. Why does being mapped to a "requester" role not equate to having administrative permissions on a target?

### Answer key

1. A service bind only proves the integration account can read data; it has not verified the user's credentials.
2. Credentials lack a verified protected channel; continuing would break the security condition of the flow.
3. Multiple sources have different namespaces; a local ID alone or a mutable name can cause mis-association.
4. Replicas, group caches, PAM sessions, grants, and target tokens may remain valid without proper revocation.
5. Request eligibility is one step in the workflow; approvals, authentication conditions, JIT/JEA provisioning, and target enforcement still must complete.

Directory authentication achieves PAM objectives only when identities are properly authenticated, permission mappings are scoped, and lifecycle changes are connected to actual permission granting and revocation. Integration must be verified end-to-end from the TLS channel and bind through sessions, the vault, the broker, and target systems.
