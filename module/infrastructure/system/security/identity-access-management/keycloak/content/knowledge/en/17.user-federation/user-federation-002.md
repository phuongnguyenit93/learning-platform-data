# Connecting LDAP or Active Directory

An organization that already manages employees and passwords in LDAP or Active Directory usually does not want to create another independent account store for each application. Keycloak can connect to that user store via **User Federation**, and then provide OIDC or SAML login for applications.

A successful configuration is not just opening the LDAP port. The system must locate the right users, authenticate via an appropriate mechanism, maintain stable identification when an account is renamed, protect credentials, and handle directory changes or outages.

This lesson belongs to the **User federation** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Its content focuses on directories, protocols, and shared identity operations, independent of Java, Spring, or application frameworks.

## 1. Understanding the Relationship Between LDAP, AD, and Keycloak

**LDAP** is a directory access protocol. **Active Directory Domain Services** is Microsoft's directory service that supports LDAP along with many other capabilities. Therefore, connecting to AD over LDAP does not mean all Windows login or Kerberos capabilities have been configured.

In a common federation model:

```mermaid
flowchart LR
    U[User] --> A[Application]
    A --> K[Keycloak]
    K --> L[LDAP or Active Directory]
    L --> K
    K --> T[OIDC or SAML Result]
    T --> A
```

Keycloak looks up users and coordinates authentication with the directory. Applications continue to trust Keycloak over OIDC/SAML; applications do not need to know the Users DN, bind account, or LDAP service password themselves.

Distinguish this from identity brokering:

| Model | What Does Keycloak Connect To? | Typical Journey |
|---|---|---|
| LDAP/AD user federation | Directory and user data | User interacts with Keycloak's flow; backend communicates with LDAP |
| Identity brokering | IdP issuing OIDC/SAML authentication results | Browser is redirected to the IdP; result returns to the broker |

If the enterprise wants all authentication to occur at an existing IdP, brokering may be more appropriate than having Keycloak directly accept passwords for LDAP authentication. Choose based on responsibility boundaries, MFA requirements, sessions, and organizational policy.

## 2. Agree on Data Ownership Before Connecting

Before entering a host and Bind DN, answer:

- Is LDAP/AD the authoritative source for username, email, and account status?
- Should Keycloak only read, or is it allowed to modify profiles and passwords?
- Are new users created in the directory or in Keycloak?
- Which groups are purely organizational data, and which groups affect application permissions?
- Within what timeframe must a locked, expired, or deleted account lose access?
- Are local accounts allowed to duplicate usernames/emails of directory accounts?
- When the directory is unreachable, what is the behavior for existing sessions and new logins?

A simple responsibility table:

| Data/Function | Proposed Source in Read-First Example |
|---|---|
| Corporate password | Directory |
| Username and directory identifier | Directory |
| Name, work email | Directory via mappers |
| Roles specific to the learning app | Governed authorization workflow |
| Additional MFA in Keycloak | Authentication flow and credentials per design |
| Profiles not present in directory | Determine whether local storage is allowed per federation mode |

Do not treat a user import as transferring full ownership to Keycloak. Nor should you treat a directory group named `admin` as a reason to grant realm admin privileges.

## 3. Essential LDAP Concepts

### 3.1. DN, RDN, and Search Scope

**Distinguished Name**, abbreviated DN, indicates an entry's location in the directory tree. Example:

```text
CN=Linh Nguyen,OU=Learning,OU=People,DC=example,DC=com
```

In this example, the first component is an RDN of the entry within its parent container. A Users DN might be:

```text
OU=Learning,OU=People,DC=example,DC=com
```

Search scope determines whether to search one level or the entire subtree. A subtree configuration that is too broad can pull in service accounts, test accounts, or users outside the application's scope. A one-level configuration that is too narrow can miss people in child OUs.

### 3.2. Username Is Not an Immutable Identifier

Username is how a user is searched or logs in per configuration. RDN is the naming component in the tree. The UUID attribute is the way to identify an entry stably across directory-supported changes.

With AD, `objectGUID` remains unchanged when an object is renamed or moved within a forest; DN can change with location. If an object is deleted and recreated, do not treat the new object as the old object merely because the username is the same. [Microsoft: Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities).

Some common choices:

| Attribute | AD in a Common Configuration | Other LDAP, Schema-Dependent |
|---|---|---|
| Username LDAP attribute | `sAMAccountName` or policy-selected attribute | For example `uid` |
| RDN LDAP attribute | Usually `cn` for AD users | Can be `uid` or `cn` |
| UUID LDAP attribute | `objectGUID` | For example `entryUUID` when provided by server |
| Email | Usually `mail` if governed | Per actual schema and mappers |

This table is an example, not a universal value set for every directory. Choosing the right vendor helps Keycloak suggest some defaults, but you still need to verify against the actual schema and data.

### 3.3. Service Bind and User Authentication

The **service bind** account enables Keycloak to read or perform directory operations within its granted scope. It is distinct from the account of the user logging in.

A common password authentication mechanism uses the service account to find the entry, then verifies the user's credentials against the directory via the provider. A successful service bind does not prove a specific user was found or that their password was accepted.

Do not use a domain-wide admin account as the bind account just because a lab tutorial used it. Grant the necessary read permissions for the user scope and attributes; only grant write permissions when the design actually requires them.

## 4. Protecting the Connection Path with TLS

There are two common connection approaches:

- **LDAPS:** starts a TLS connection directly, typically using URL `ldaps://...:636`.
- **LDAP with StartTLS:** starts with LDAP and then upgrades the connection to TLS per both sides' configuration.

You must choose the mechanism the server actually supports. Do not enable StartTLS on a direct TLS connection just to "encrypt twice." Port, protocol, and options must match.

Example URL for a test directory:

```text
ldaps://dc1.example.com:636
```

Required checks:

1. Keycloak nodes can resolve the hostname and reach the correct endpoint.
2. The certificate is valid for the hostname being used.
3. The certificate chain is trusted per Keycloak's configuration.
4. The TLS and bind mechanisms match directory policy.
5. Every node has the same connectivity and required certificate sources.

Keycloak provides mechanisms to configure trusted certificates for outbound connections; use the approach appropriate for your deployment version. [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).

Do not fix trust errors by disabling hostname verification or accepting all certificates. If using an internal CA, distribute the CA and manage its lifecycle according to operational procedures.

With AD, LDAP signing policies and related security requirements can cause clients using incompatible mechanisms to be rejected. Cross-check domain controller policies and choose a compatible secure configuration rather than relaxing domain-wide policies just to connect. [Microsoft: LDAP signing](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/enable-ldap-signing-in-windows-server).

## 5. Creating an LDAP Provider in Keycloak

In a test realm, go to **User Federation** and add an LDAP provider. Field names or groupings in the Admin Console may vary across versions; configuration decisions still need full verification.

### 5.1. Connection and Authentication Group

| Field | Meaning | Illustrative Example |
|---|---|---|
| Vendor | Server characteristics to select appropriate behavior | Active Directory |
| Connection URL | Directory endpoint | `ldaps://dc1.example.com:636` |
| Bind Type | Bind mechanism per design | Simple when using username/password over TLS |
| Bind DN | Service account granted permissions | `CN=svc-keycloak-read,OU=ServiceAccounts,DC=example,DC=com` |
| Bind Credential | Service account credential | Entered via secret workflow, not recorded in documentation |
| Connection/Read Timeout | Wait limits for connection or reads | Chosen based on latency and operational requirements |
| Connection Pooling | Connection reuse per provider capability | Tested against real infrastructure and failover |

When rotating secrets, verify distribution and connection lifecycle across all nodes. Do not treat masked dots in a password box as proof that a new credential was saved or is actively used.

### 5.2. Search and Data Group

Illustrative read-first configuration example for an AD branch:

```text
Vendor: Active Directory
Edit Mode: READ_ONLY
Users DN: OU=Learning,OU=People,DC=example,DC=com
Username LDAP attribute: sAMAccountName
RDN LDAP attribute: cn
UUID LDAP attribute: objectGUID
Search Scope: Subtree
Import Users: chosen intentionally based on local data requirements
Sync Registrations: OFF in the read-only example
```

This is an illustrative value list for discussion, not an Admin API import file. Users DN and attributes must match the actual test environment directory.

Check User Object Classes against the schema. An object existing in an OU is not guaranteed to be the user type the provider is searching for. Conversely, an overly broad filter can include entries that should not log in to the realm.

### 5.3. Filtering the User Set

If scope must rely on an AD group, a custom user filter can use an appropriate attribute. Example illustrating only direct membership conditions:

```text
(memberOf=CN=Learning-Users,OU=Groups,DC=example,DC=com)
```

Verify that the group and attribute exist, read permissions are sufficient, and membership semantics are appropriate. A direct `memberOf` condition does not automatically prove nested groups are handled. For non-AD LDAP, attributes and membership mechanisms may differ.

Provider filters do not replace roles or resource-level authorization policies. They define the set of entries the provider considers within the integration scope.

Never concatenate raw user input directly into a custom filter. LDAP filter escaping syntax differs from DN escaping; special characters must be handled in the proper context. [RFC 4515: LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).

## 6. Choosing Edit Mode and Import Users from the Start

### 6.1. Edit Mode Determines the Write Path

| Mode | Design Meaning | What to Verify |
|---|---|---|
| `READ_ONLY` | Does not allow modifying data/credentials managed under the LDAP provider's read mode | Profile or password update UI must not create false expectations |
| `WRITABLE` | Supported changes can be written back to LDAP | Write permissions, schema, password policy, and rollback capability |
| `UNSYNCED` | Changes can be kept locally instead of writing back to the directory per configuration | Divergent data sources and local credential behavior |

In new deployments, a read-first configuration usually helps validate schema, scope, and authentication before adding write permissions. If product requirements demand writes immediately, there must still be sufficient test environments and data to verify the impact.

Do not treat `UNSYNCED` as an option that only affects display names. It can change where data and credentials are managed, so it requires an explicit policy rather than accidentally creating an extra local authentication path.

Keycloak creates initial mappers based on vendor, edit mode, and import settings. Changing the mode afterward does not guarantee all existing mappers switch to the new semantics. [Edit mode and mappers of the LDAP provider](https://www.keycloak.org/docs/latest/server_admin/#_ldap).

### 6.2. Import Users Is Not Copying Passwords

Importing can create a user representation and link in the local store so Keycloak can use appropriate capabilities. In directory-based password authentication, importing profiles does not mean Keycloak downloaded all password hashes for offline login.

Evaluate options for creating or changing local credentials separately, especially when using unsynced mode. Do not conclude all federated accounts share identical behavior from a single import toggle.

When import is disabled, the ability to store attributes absent from LDAP and some features relying on local data are restricted depending on provider and version. Check actual requirements for profiles, required actions, and credentials instead of treating this solely as a storage-saving option.

### 6.3. Sync Registrations Is a Separate Decision

Allowing user creation in Keycloak and writing it to LDAP is a different function from allowing profile edits for existing users. You must know which branch new entries are created in, which mandatory attributes exist, and what permissions the bind account holds.

Do not enable Sync Registrations just to make a registration button display properly without a user governance workflow in the directory. In enterprise AD, account provisioning is typically tied to HR systems and workflows outside Keycloak.

## 7. Layered Testing, Not Just Clicking Test Connection

### 7.1. Connectivity

Use **Test connection** as an initial diagnostic signal per your version's capabilities. Do not treat its result as proof that all TLS, read permissions, search filters, and user passwords have been verified.

If it fails, check from Keycloak's actual network path: DNS, port, firewall, protocol, and endpoint. An LDAP host reachable from an admin workstation is not guaranteed to be reachable from a container or node running Keycloak.

### 7.2. Service Bind

Use **Test authentication** to verify bind configuration per the deployed version's functionality. When changing URLs or secrets, ensure the configuration state is saved and tested accurately via the deployment's interface.

A successful service bind still does not prove the service account can read the intended Users DN and all necessary attributes. Proceed to look up a set of known test users.

### 7.3. User Lookup and Mappers

Test several representative accounts:

- A user directly inside Users DN.
- A user in a child OU when using subtree scope.
- A user outside the filter scope.
- A user missing an email or having international characters in their name.
- A user who was renamed or moved between OUs within the designed scope.

Cross-check username, linked user ID, name, email, and required data. Do not automatically merge a local account with an LDAP account merely because emails match.

### 7.4. Logging In with a User Account

Test both valid and invalid passwords through a test OIDC or SAML client. Check both directory account status and Keycloak MFA/required action steps if present.

A successful service bind does not replace this test case. Likewise, one successful login does not test account locking or password changes in the directory.

### 7.5. Only Test Writes When Allowed by Design

With `WRITABLE`, use a test account to test changing individual attributes and passwords. Verify data in the directory after the operation, rather than just looking at Keycloak's success screen.

With AD, password changes and attribute updates may be subject to different permissions and policies. Grant the proper delegated permissions and use a secure connection; do not elevate the bind account to domain admin.

## 8. Synchronization, Caching, and Account Lifecycle

Full sync or changed-users sync updates local representations per supported mechanisms. They do not automatically resolve all group changes, account deletions, or session revocations within the same timeframe.

Before wide synchronization:

1. Verify Users DN, search scope, and filters on a small subset.
2. Check the stable identifier key and username/email conflicts.
3. Understand where mappers read from and write to.
4. Check pagination capabilities, server limits, and expected load.
5. Evaluate how missing users are handled.
6. Have a reconciliation plan for counts and data after sync.

Be especially careful with options to delete or disable invalid/missing users. A mistyped Users DN or changed read permission can make many accounts appear to vanish even though the directory still holds the data.

Caching can cause status-change tests to produce different results across attempts. When locking or deleting a user in the directory, measure when Keycloak and applications reflect the change per configuration, including existing sessions and issued tokens.

Do not assume disabling an account in AD immediately invalidates every access token already signed by Keycloak. If short-timeframe revocation is required, design and test session management, token lifecycles, and corresponding API enforcement points.

## 9. Specific Considerations When Connecting Active Directory

### 9.1. Login Names and Multiple Domains

`sAMAccountName`, UPN, and email serve different purposes. Do not assume `linh`, `linh@corp.example`, and an email address are always equivalent values.

If connecting multiple domains or multiple providers, decide upfront how username collisions are handled. Search priority should not become a random way of picking one person's account instead of another's.

Do not add a domain controller from an independent directory as a "failover server" for another provider merely because it has similar usernames. Entry identifiers and policies can be completely different.

### 9.2. Account States Must Be Tested

AD has states such as disabled, locked out, password expired, or password change required. Examine how the provider, mappers, and authentication flow handle each case.

Do not deduce that mapping an `enabled` flag covers the entire account lifecycle. Also do not copy an error code from logs and display raw directory details to public users.

### 9.3. Groups Are Not Automatically Application Permissions

AD groups may serve mail distribution, organizational structure, or authorization in another system. If using a group mapper to bring data into Keycloak, choose the scope, membership rules, and target names.

Only map groups that have a clear authorization contract. Do not turn every group name into a realm role, and do not let a regular user group grant platform admin rights.

### 9.4. Kerberos Is an Additional Design

Connecting LDAP to AD does not automatically create seamless login from Windows sessions. If Kerberos/SPNEGO is needed, dedicated configuration, service identities, client environments, and test cases are required.

Do not enable a Kerberos option just to work around an LDAP bind error without defining the desired authentication mechanism.

## 10. High Availability and Error Handling

If the version and design use multiple LDAP URLs for failover, the endpoints must be replicas of the same directory and keep entry identifiers consistent. Do not use independent data stores with different UUIDs as fallback paths for the same user population.

Test both new connections and existing connections when one server stops. A failover mechanism during connection creation does not guarantee an in-flight operation will switch and succeed automatically.

Common error categories:

| Symptom | Causes to Check |
|---|---|
| Cannot connect | DNS, port, firewall, timeout, wrong host or protocol |
| TLS failure | Hostname, certificate, CA, trust, or StartTLS/LDAPS config |
| Service bind failure | DN, secret, service account status, LDAP policy |
| Bind succeeds but users not found | Users DN, scope, filter, object class, or read permissions |
| User found but login fails | Credentials, account status, username attribute, and auth mechanism |
| Incomplete or slow sync | Pagination, server limits, filter, load, and read permissions |
| Intermittent failures | Different nodes, replicas, caches, secret sources, or network paths |
| Profile cannot be edited | Edit mode, mappers, write permissions, and schema |
| Renamed user unexpectedly becomes a new account | UUID mapping or incorrect identification rules |

Do not work around outages by disabling TLS, opening broad anonymous bind, or mass-creating local passwords. Fallback mechanisms and break-glass admin accounts must be prepared, controlled, and tested beforehand.

When logging, avoid passwords, bind credentials, and directory data beyond what is needed. Search queries or DNs may contain personal data; restrict view permissions and retention periods per operational design.

## 11. Pre-Expansion Test Suite

| Test Case | What to Verify |
|---|---|
| Valid user in the right branch | Found and logs in with the right account |
| User outside filter or OU | Does not slip into the designed federation set |
| Wrong password | Does not log in and does not alter account state outside policy |
| Bind account expired/secret rotated | Diagnosable error; recovers properly across nodes |
| Invalid certificate | Connection rejected, does not silently downgrade security |
| Missing email or username with special chars | Does not cause mis-mapping or unhandled filter errors |
| Duplicate email/username with local or other provider | Does not merge or select the wrong account |
| Rename or OU move | Preserves identity linkage within supported scope |
| Lock/disable/delete user | Login, cache, and session behavior meet required timeframes |
| READ_ONLY | Does not write LDAP data outside design |
| WRITABLE when used | Only authorized attributes and operations are written |
| Wide synchronization | Counts, pagination, and missing-user status reconciled |
| One replica or node fails | Failover does not change identity or create duplicate accounts |
| Group membership change | Permissions update per agreed mechanism and timeframe |

Do not just verify "got a token." Cross-check the subject, profile, permissions, and internal account of the signed-in user. For directory impacts, verify data in the authoritative source.

The lab exercise is to build a read-only provider for a small LDAP/AD branch, testing one valid account, one out-of-scope account, and one disabled account. Next, create a data-source table for each attribute and describe what happens when the directory temporarily loses connectivity. Only expand to the full user population once you can explain both the successful login path and how identity errors, connectivity failures, and account lifecycle changes are handled.