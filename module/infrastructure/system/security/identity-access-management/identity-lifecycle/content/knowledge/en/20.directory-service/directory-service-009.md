# Directory Query in IAM: Querying Identities, Groups, and Lifecycle State

An IAM system must answer seemingly simple questions: "Does this employee have an account in the directory yet?", "Which groups do they belong to?", "Is someone who just changed departments still in their old group?", or "Has a departed employee's account actually been disabled?". Without the ability to query actual state from the directory, an organization easily confuses **sending a change request** with **the change taking effect**.

**Directory query** is the activity of searching or reading objects and attributes in a **directory service** under a defined scope, filter, and access permissions. In Identity and Access Management (IAM), directory queries support finding accounts, linking identities, analyzing groups/permissions, verifying provisioning, operating **Joiner–Mover–Leaver (JML)**, and generating evidence for reconciliation.

This lesson belongs to the **Directory service** chapter of the **Identity Lifecycle** module. It focuses on **LDAP search**, query parameters, filtering and result mapping, security, and query performance. Practical sections connect directories to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

> **Core principle:** A directory query result is merely an **observation at one source, at one point in time, under one specific set of read permissions**. It does not prove all access permissions across every application are correct.

## 1. What Is a Directory Query?

A **directory service** organizes objects such as users, groups, computers, or technical accounts under a structured identity model, enabling systems to search and consume those objects' attributes.

Some directory deployments use **LDAP (Lightweight Directory Access Protocol)** as the protocol for querying and managing directory data. Examples of LDAP-supporting systems include OpenLDAP-based directories and Active Directory Domain Services (AD DS). Schemas, available attributes, and operational policies may differ.

**Directory query** is typically a **read** operation, including:

- Finding an account from a stable ID or verified attribute.
- Looking up profile details and account status.
- Checking which groups a user belongs to.
- Listing members of a group.
- Finding accounts lacking an owner or source record.
- Reading data to reconcile against IdP, HRIS, or target applications.
- Checking provisioning/deprovisioning outcomes after a JML event.
- Detecting data discrepancies across sources.

Directory queries **differ** from creating, modifying, or deleting directory objects. For instance, **LDAP Search** reads data; LDAP Add/Modify/Delete alter state and require separate permissions and controls.

### 1.1. Why Is a Directory Organized by Objects and Attributes?

An entry represents an object, such as a user:

```ldif
dn: uid=lan01,ou=people,dc=example,dc=invalid
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan01
cn: Lan Nguyen
sn: Nguyen
mail: lan01@example.invalid
employeeNumber: E1045
```

This is **illustrative LDIF data**, not a real record. LDAP entries typically have:

- **DN (Distinguished Name):** identifies the entry's position in the directory tree.
- **objectClass:** schema classes that the entry conforms to.
- **Attributes:** attribute-name and one-or-more-value pairs, such as `uid`, `cn`, `mail`.
- **Schema rules:** constraints applying to entry types and attributes.

Not every LDAP directory uses the exact same attributes as the example. For instance, `employeeNumber` exists only when supported by the schema and source data.

### 1.2. Which Role Does the Directory Play in IAM?

A directory can be:

1. **Authentication/object source:** system storing accounts the IdP uses to authenticate.
2. **Centralized attribute store:** holding groups, attributes, and account relationships.
3. **Provisioning target:** receiving updates from HR/IAM systems.
4. **Observed source for reconciliation:** read back after modification operations.
5. **Reference source:** holding synced data, though not necessarily the authority for every attribute.

**Never assume the directory is the authoritative source for all data.** For example, HRIS may be the authority for employment status, while the directory holds a copy for the IdP to consume. SaaS apps may hold internal roles not represented in the directory.

## 2. Where Does Directory Query Sit in an IAM Architecture?

A typical architecture:

```mermaid
flowchart LR
    HR["HRIS / contractor registry<br/>HR source"] --> IAM["IAM / IGA<br/>JML + policy"]
    IAM -->|"Provision / sync"| DIR["Directory service<br/>LDAP entries, groups"]
    DIR -->|"Read/Search"| IDP["IdP / SSO"]
    DIR -->|"Query/reconciliation"| IAM
    IAM -->|"SCIM / API"| SAAS["SaaS / target applications"]
    IDP -->|"SAML / OIDC"| SAAS
    SAAS -->|"Read back target rights"| IAM
    IAM --> AUD["Audit / Monitoring"]
    DIR --> AUD
```

**LDAP**, **SSO**, and **SCIM** serve different functions:

| Mechanism | Primary function | Example |
|---|---|---|
| **LDAP Search** | Read entries and attributes from directory. | Look up user and group memberships. |
| **LDAP Bind** | Establish authentication context for LDAP connection per server mechanism. | App authenticates its directory-reading account. |
| **SAML/OIDC** | Exchange federated authentication results between IdP and app. | User logs into a SaaS app. |
| **SCIM** | Manage User/Group objects across supporting systems. | Sync accounts or groups to SaaS. |
| **RBAC/ABAC** | Compute allow/deny access decisions. | Only Finance group views Finance reports within scope. |
| **Reconciliation** | Compare desired vs. actual state. | Detect Leaver still holding an active account. |

An application may use an LDAP query to locate a user and then continue issuing an SSO session; however, **a Search result does not authenticate the user**. An existing DN does not mean the caller proved ownership of that account.

## 3. Directory Tree Structure: DN, RDN, Base DN

In LDAP, an entry is identified by its **Distinguished Name (DN)**. The DN describes a position in the **Directory Information Tree (DIT)**.

Example:

```text
dc=example,dc=invalid
├── ou=people
│   ├── uid=lan01
│   └── uid=minh02
├── ou=groups
│   ├── cn=finance-readers
│   └── cn=support-operators
└── ou=service-accounts
    └── uid=iam-reader
```

A full DN might be:

```text
uid=lan01,ou=people,dc=example,dc=invalid
```

Key terms to remember:

- **RDN (Relative Distinguished Name):** relative name part of the entry under its parent, e.g., `uid=lan01`.
- **DN:** full identification path in the DIT.
- **Base DN:** root entry of the search region, e.g., `ou=people,dc=example,dc=invalid`.
- **Search scope:** specifies whether to search just the base entry, immediate children, or the entire branch.

**A DN can change when an entry is moved in the tree or renamed.** Never treat DN as a person's sole immutable identifier if the product offers a dedicated stable ID. In many designs, IAM uses an employee ID or internal identifier and maps it to the directory's account ID.

### 3.1. DN vs. Email and uid

| Attribute/concept | Example | Notes |
|---|---|---|
| DN | `uid=lan01,ou=people,dc=example,dc=invalid` | Entry location identifier; can change on move/rename. |
| `uid` | `lan01` | Attribute governed by schema and provisioning rules. |
| `mail` | `lan01@example.invalid` | Can change, collide, or be reused per policy. |
| Personnel ID | `E1045` | Trustworthy only when source authority and stability rules are clear. |
| System ID | E.g., `entryUUID`/`objectGUID` if supported by deployment. | Must know stability scope and lifecycle of each ID type. |

In AD DS, attributes like `objectGUID` are **product-specific**; many other LDAP directories use `entryUUID`. Never assume two systems share the same schema.

## 4. Core Parameters of LDAP Search

An LDAP Search request typically specifies:

1. **Base object:** starting DN.
2. **Scope:** search breadth.
3. **Filter:** entry-matching condition.
4. **Attributes:** set of attributes to return.
5. **Size/time limits:** result resource bounds.
6. **Deref aliases:** alias-handling behavior, if supported.
7. **Controls:** extensions such as paging or sorting, depending on the LDAP server.

### 4.1. Three Common Scopes

| Scope | Meaning | Example searching from `ou=people,...` |
|---|---|---|
| `base` | Only the exact entry specified as base. | Read attributes of `ou=people`. |
| `one` | Direct child entries of the base. | Find `uid=lan01` without descending into deeper branches. |
| `sub` | Entire subtree, including base and descendants. | Find users across multiple child OUs. |

Some servers/controls support extended variants, yet **`base`, `one`, and `sub`** are the core scopes to understand LDAP Search.

### 4.2. Query Example Using ldapsearch

The example below uses `ldapsearch` syntax common on systems with OpenLDAP clients. Domains and data are fictitious:

```bash
ldapsearch -LLL \
  -H ldaps://directory.example.invalid:636 \
  -D "uid=iam-reader,ou=service-accounts,dc=example,dc=invalid" \
  -W \
  -b "ou=people,dc=example,dc=invalid" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan01))" \
  dn uid cn mail employeeNumber
```

Explanation:

- `-H`: server URI; `ldaps://` indicates LDAP protected by TLS from connection start per supported config.
- `-D`: DN of the binding account.
- `-W`: prompts interactively for the password instead of placing secrets on the command line.
- `-b`: base DN.
- `-s sub`: subtree scope.
- String `(&(objectClass=inetOrgPerson)(uid=lan01))`: search filter condition.
- Trailing list: **projection** of attributes to read.

Other tools may use different flags. Do not run samples against real users/hosts without granted read permissions, and never use a directory-wide admin account when a read-only account suffices.

### 4.3. What Does a Search Result Contain?

A query may return:

- **SearchResultEntry:** matching entry along with viewable attributes.
- **SearchResultReference:** referral/reference info in partitioned or redirected designs.
- **SearchResultDone:** final status of the search operation, including result code.

Fictitious result example:

```ldif
dn: uid=lan01,ou=people,dc=example,dc=invalid
uid: lan01
cn: Lan Nguyen
mail: lan01@example.invalid
employeeNumber: E1045
```

A result **omitting an attribute** may happen because: the attribute does not exist, it is restricted by ACL, it was not requested, or the server has specific schema behavior. Never assume "field missing" means a boolean `false`.

## 5. LDAP Filter Syntax

An LDAP Search Filter is a **conditional expression**, not an SQL clause. When writing filter strings, adhere to LDAP syntax and escaping rules.

### 5.1. Basic Filter Forms

| Form | Example | Meaning |
|---|---|---|
| Equality | `(uid=lan01)` | Attribute value matches per matching rule. |
| Presence | `(mail=*)` | `mail` attribute is present. |
| Substring | `(cn=Lan*)` | Value starts with matching substring. |
| Greater or equal | `(modifyTimestamp>=20261101000000Z)` | Compares per matching rule if supported; not guaranteed equivalent to delta sync. |
| Less or equal | `(employeeNumber<=E2000)` | Meaningful only per attribute's matching rule/syntax; not numeric comparison by default. |
| AND | `(&(objectClass=inetOrgPerson)(uid=lan01))` | All conditions true. |
| OR | `(|(uid=lan01)(uid=minh02))` | At least one condition true. |
| NOT | `(!(mail=*))` | `mail` attribute absent per filter semantics. |
| Extensible matching | Depends on matching rule and server. | May support specialized checks like nested group relations. |

Not every attribute supports every comparison operator. **Schemas, matching rules, indexing, and ACLs** determine which filters are meaningful and performant.

### 5.2. Combining Conditions

Example finding only people entries with an employee number:

```text
(&(objectClass=inetOrgPerson)(employeeNumber=*))
```

Example finding either of two users using OR:

```text
(&(objectClass=inetOrgPerson)(|(uid=lan01)(uid=minh02)))
```

Example finding entries with mail but no telephone number:

```text
(&(objectClass=inetOrgPerson)(mail=*)(!(telephoneNumber=*)))
```

**Never label someone an "active employee" merely because their entry has `employeeNumber` or `mail`.** Lifecycle status must be defined via authoritative source attributes, schemas, and organizational policy.

### 5.3. Watch for Empty Values and Multi-Valued Attributes

An attribute can hold **multiple values**, such as group `member` or multiple `mail` addresses in certain schemas. Therefore:

- Never assume there is only one `member` or one `mail`.
- An equality filter matching one value does not prove the entry lacks other values.
- Never join multi-valued attributes into one string for arbitrary text matching.
- When calculating effective group membership, understand how the system models relationships and nested groups.

## 6. Preventing LDAP Injection and Handling Inputs Safely

**LDAP injection** occurs when an application concatenates untrusted input directly into a filter or DN, altering the query's semantics.

### 6.1. Bug Example

Suppose an internal portal takes `username` from a request and builds a filter like:

```text
filter = "(&(objectClass=inetOrgPerson)(uid=" + username + "))"
```

If `username` contains filter syntax metacharacters, the expression may no longer mean "`uid` equals exact username." The system can return the wrong person, return excessive records, or create a security vulnerability.

### 6.2. Safe Approaches

- Use a maintained and tested **LDAP filter builder/encoder**.
- Escape **values** per LDAP filter rules; never concatenate raw user-supplied syntax.
- If the app lets callers pick attribute names, restrict them via a **fixed allowlist**; value escaping alone does not make attribute names safe.
- Validate IDs and namespaces against schema, bounding input length and format.
- Limit returned entries and attributes as needed.
- Never use a directory-wide read account for a public-facing endpoint.
- Never leak raw LDAP errors or sensitive DNs to end users.

### 6.3. LDAP Filter Escaping Differs from DN Escaping

Per LDAP Search Filter string representation, special characters in **filter values** must be escaped, for example:

| Literal character | Escaped representation in filter |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash | `\5c` |
| NUL | `\00` |

For example, to search for literal `team*blue` **containing a literal asterisk**, the filter is:

```text
(cn=team\2ablue)
```

If written `(cn=team*blue)`, the asterisk acts as a **substring wildcard**, not a literal star inside the name.

**Note:** **DN escaping rules** differ from **filter escaping rules**. When constructing a DN, use a DN encoder adhering to DN syntax rules rather than reusing a filter-escaping function. Escaping must happen at the exact syntactic layer with proper encoding, not by blindly stripping special characters.

### 6.4. Querying with Verified IDs

An internal account-lookup endpoint should:

1. Accept an app identifier validated for format and caller authorization.
2. Map the app identifier to a **stable subject/account ID** in the registry.
3. Select base DN and attributes from **trusted configuration**, never arbitrary request inputs.
4. Escape the filter value using the LDAP library.
5. Limit results to the minimal count needed and handle 0/1/multiple results.
6. Return only attributes the caller is allowed to see.
7. Write minimal audit logs without leaking sensitive data.

Never treat the first result as "the right person" if a filter returns multiple entries. That bug frequently leads to **account confusion** and wrongful access grants.

## 7. Bind, TLS, and Directory Read Permissions

A syntactically valid query still poses risk if connections and querying accounts are poorly controlled.

### 7.1. Bind Is Not Search

**LDAP Bind** establishes authentication context for a connection per server-supported mechanisms. After binding, the client performs searches within the **ACL scope permitted to that bound identity**.

Common cases:

- **Anonymous bind:** may be allowed by servers, yet should be restricted to public data and never assumed suitable for IAM.
- **Simple bind:** sends identity and password over the protocol; requires a protected channel to prevent credential leakage.
- **SASL bind:** uses server/client-supported mechanisms, potentially including Kerberos in suitable environments.

**Search does not verify a user's password.** A client bound via a service account can search a user entry without ever authenticating that user.

### 7.2. Protecting Connections

For organizational identity data:

- Use LDAP connections with **TLS verifying certificate, hostname, and trust chain**.
- Distinguish **LDAPS** from **StartTLS**; both create secure channels when configured properly.
- Never send simple bind passwords over unprotected channels.
- Never disable certificate checks to resolve connection errors.
- Manage TLS versions and cipher policies per current standards.
- Protect service account secrets in a secrets manager or equivalent.
- Restrict outbound network paths from IAM/IdP clients to required directory endpoints.

Example StartTLS connection via supporting client:

```bash
ldapsearch -LLL \
  -H ldap://directory.example.invalid:389 \
  -ZZ \
  -D "uid=iam-reader,ou=service-accounts,dc=example,dc=invalid" \
  -W \
  -b "ou=people,dc=example,dc=invalid" \
  -s base \
  "(objectClass=*)" dn
```

In OpenLDAP clients, `-ZZ` requires StartTLS to succeed rather than falling back to an unupgraded connection. This example still requires valid CA/certificate trust and hostname matching. Never put passwords in command-line arguments or terminal history.

### 7.3. Least Privilege for Query Accounts

An IAM directory-reading account should:

1. Hold **read/search** only on branches and attributes needed for its function.
2. Have zero write rights to groups/permissions if its role is read-only.
3. Have zero read access to password material or unneeded sensitive fields.
4. Have an owner, purpose, review deadline, and credential lifecycle.
5. Be separated between test and production environments.
6. Be monitored for query volume, bind failures, and anomalous searches.
7. Be revoked or handed over when the workload retires or ownership changes.

A directory-reading account **is a machine/service identity**; never use an engineer's personal password for long-lived connectors.

## 8. Directory Queries to Locate the Right Person and Account

### 8.1. Lookup by Stable ID

For example, if the directory maintains a governed `employeeNumber` attribute:

```bash
ldapsearch -LLL \
  -H ldaps://directory.example.invalid:636 \
  -D "uid=iam-reader,ou=service-accounts,dc=example,dc=invalid" -W \
  -b "ou=people,dc=example,dc=invalid" -s sub \
  "(&(objectClass=inetOrgPerson)(employeeNumber=E1045))" \
  dn uid employeeNumber mail
```

Expected outcome on sample data: **one** user linked to the IAM subject. If 0 results return, distinguish uncreated account, wrong mapping, or missing read permissions. If more than 1 returns, **raise a duplicate/ambiguous mapping finding** rather than picking one arbitrarily.

### 8.2. What Are the Limits of Lookup by Email?

Email is convenient for support, yet can change or be reused:

```text
(mail=lan01@example.invalid)
```

A match only tells you the directory currently has an entry with that email per ACL/schema. It **does not prove** the interacting caller owns the account, nor guarantee email immutability. In federation, bind accounts using **issuer + stable subject identifier + tenant** per the deployed SAML/OIDC model.

### 8.3. Verifying Account Status

"Active" status has no single universal LDAP attribute across all directories.

- An organization may define custom attributes like `employmentStatus` or `accountLifecycleState`; use only when schema and authority are defined.
- In AD DS, disabled status relates to bits in `userAccountControl`; inspect per AD semantics and supported interfaces rather than treating it as universal LDAP.
- `lockoutTime`, `accountExpires`, and other AD fields carry specific meanings and should not be collapsed into a naive "active" boolean.
- A user disabled in the directory has not necessarily lost **SSO sessions, API tokens, or local accounts** in target applications.

Thus, an IAM report should separate:

```text
authoritativeEmploymentState
directoryAccountState
idpAuthenticationState
applicationAccountState
applicationEffectiveAccess
sessionAndCredentialState
```

These states can diverge during synchronization; reconciliation must account for **effective timestamps and acceptable latency windows**.

## 9. Directory Queries for Groups and RBAC Permissions

### 9.1. How Are Groups Represented?

An LDAP directory may represent groups using `groupOfNames` with `member` containing member DNs:

```ldif
dn: cn=finance-readers,ou=groups,dc=example,dc=invalid
objectClass: top
objectClass: groupOfNames
cn: finance-readers
member: uid=lan01,ou=people,dc=example,dc=invalid
member: uid=minh02,ou=people,dc=example,dc=invalid
```

This example reflects one schema style; another system may use `groupOfUniqueNames`, `uniqueMember`, `memberUid`, AD groups, or custom models. Never assume every group has `member` or every user has a reverse `memberOf` attribute.

### 9.2. Listing Groups Containing a User

Under the `groupOfNames` schema:

```bash
ldapsearch -LLL \
  -H ldaps://directory.example.invalid:636 \
  -D "uid=iam-reader,ou=service-accounts,dc=example,dc=invalid" -W \
  -b "ou=groups,dc=example,dc=invalid" -s sub \
  "(&(objectClass=groupOfNames)(member=uid=lan01,ou=people,dc=example,dc=invalid))" \
  dn cn member
```

This query shows which groups contain **that DN directly** under the assumed representation. It does not automatically expand nested groups or discover all roles inside SaaS apps.

### 9.3. Nested Groups and Effective Membership

Suppose:

```text
lan01
  └── group: finance-analysts
        └── member of group: finance-report-readers
              └── application role: reports.read
```

Searching solely for groups where `member=<DN of lan01>` may return `finance-analysts` while **missing** `finance-report-readers` above it.

Options for checking nested groups include:

1. Recursive group graph traversal in the application, with cycle protection and depth limits.
2. Using directory-provided matching rules or effective-membership APIs if supported.
3. Reading effective permissions from the IdP/target application when that is the enforcement system.
4. Reconciling group mappings and direct roles outside the directory.

AD DS provides a **specialized matching rule** for querying nested DN relationships, such as OID `1.2.840.113556.1.4.1941` in appropriate contexts. **This is not a universal LDAP feature**; use it only when schema, attribute type, and server version support it.

### 9.4. Directory Group Differs from Application Permission

| Entity | Example | Who decides final access? |
|---|---|---|
| Directory group | `finance-readers` | Directory stores group relationships. |
| IdP claim | `groups=["finance-readers"]` | IdP emits attributes within config limits. |
| SaaS role | `report-viewer` | App maps claims/groups per policy. |
| Resource scope | `department=FINANCE` | Resource's authorization/ABAC engine. |
| Direct grant | `invoices.export` | App may store separately, absent from LDAP. |

**RBAC** can rely on groups, whereas **ABAC** relies on attributes and context. Thus, directory queries are usually **inputs** to authorization, not synonymous with effective-permission checks across all applications.

## 10. Querying Attribute Changes in the Mover Lifecycle

### 10.1. Department Transfer Example

Employee Mai transfers from Customer Support to Finance. HRIS confirms:

```json
{
  "eventId": "hr-mover-017",
  "subjectId": "person-1045",
  "oldDepartment": "SUPPORT",
  "newDepartment": "FINANCE",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "sourceVersion": 41
}
```

This is illustrative data. From this event, IAM can:

1. Update the department attribute in the directory per actual schema.
2. Remove Support groups that are no longer valid.
3. Assign Finance groups once policy/approvals align.
4. Sync to the IdP and apps via connectors or SCIM.
5. **Query/read back** the directory to verify values and memberships.
6. Query/read back apps to verify **effective permissions**, including direct roles and sessions where supported.

### 10.2. Three Key Query Questions After a Mover

**Question A — Did the new attribute update?**

If the organization defines a custom `departmentCode` attribute, find the entry by exact ID and read that attribute. Do not rely on `departmentCode` if the schema lacks it or the caller lacks read access.

**Question B — Was the old group removed?**

Query the Support group for the account's DN, or inspect membership in the enforcing system. A "member not found" result must be interpreted alongside ACLs, query limits, and group models.

**Question C — Does access remain effective?**

Test a policy-permitted check in a controlled environment, or read permissions in the application. Old SSO claims or LDAP groups may be cached; verify actual runtime behavior when sensitive data is involved.

### 10.3. Before-and-After Mover Matrix

| Observation | Before Mover | Target after Mover | How to verify |
|---|---|---|---|
| HR status | ACTIVE | ACTIVE | HRIS, authoritative source. |
| Department | SUPPORT | FINANCE | Directory query + source comparison. |
| Support group | Present | Absent, unless valid justification remains. | Group membership readback. |
| Finance group | Absent | Present per policy. | Group membership + approval. |
| Support app role | Present | Absent | Application readback/authorization. |
| Finance report role | Absent | Present with proper scope | Application readback/authorization. |
| SSO session with old claims | Possibly present | Refreshed/blocked per policy. | Session/token/authorization test. |

**Do not query only the department field and conclude Mover is finished.** Old rights may still persist via nested groups, direct grants, API tokens, or local accounts.

## 11. Directory Queries in Joiner and Leaver

### 11.1. Joiner — Verifying Proper Account Creation

When HRIS/identity sources confirm a new hire:

- Query by stable ID to verify whether the account has been created.
- Check container/OU, objectClass, account ID, and required attributes.
- Detect duplicate accounts or improperly reused accounts.
- Verify baseline groups/roles adhere to **least privilege**.
- Verify start date; pre-effective accounts must not open access against policy.
- Check IdP/SSO and target applications if permissions flow through separate channels.

A query returning one entry does not prove onboarding is done: the account may still lack business roles, MFA enrollment, or SCIM sync to applications.

### 11.2. Leaver — Detecting Residual Access

Suppose HRIS marks an employee as terminated. IAM must verify:

1. Does the directory account carry the policy-required state?
2. Does the person still hold privileged group memberships?
3. Are separate administrative accounts disabled or stripped of rights?
4. Does the IdP still issue new sessions/tokens to that person?
5. Do SaaS applications retain roles, tokens, or standalone local logins?
6. Have service accounts/workloads they managed been handed over to a new owner?
7. Is there readback evidence, and are unverifiable targets clearly flagged?

A directory query returning **account disabled** is an important signal, yet **does not prove every SP session or OAuth access token has expired**.

### 11.3. Querying Leaver in an Account Lifecycle Model

Suppose a system defines a custom `iamLifecycleState` attribute. Once schema and ACLs are defined, status can be read:

```text
(&(objectClass=inetOrgPerson)(iamLifecycleState=TERMINATED))
```

This filter is meaningful only if **that attribute truly exists and is maintained by an authoritative source**. It is not a mandatory LDAP attribute.

**In particular:** never construct a filter like `(!(active=true))` and treat all matches as Leavers if the schema does not clearly define `active`; a missing attribute and a `false` state are not necessarily equivalent.

## 12. Querying Machine Accounts and Service Accounts

A directory may hold **service accounts, computer accounts, or technical principals**. Not all share the same schema or reside in the same OU.

### 12.1. What Governance Data Does a Service Identity Need?

| Governance field | Meaning |
|---|---|
| Stable ID of service account | Identifies principal in directory/target. |
| Owner team | Currently accountable team. |
| Workload / purpose | Which app or integration uses the account. |
| Environment | Development, staging, or production. |
| Entitlements | Roles, groups, and system scopes. |
| Credential lifecycle | Credential type, review/rotation dates if observable. |
| Source status | Whether the workload is active or decommissioned. |
| Last review / exception | Evidence permissions remain valid and exceptions. |

Not every directory stores all of these attributes. Many fields live in a **service catalog, vault, or cloud IAM**; reports should **join by trusted keys** rather than stuffing fake data into LDAP.

### 12.2. Querying for Ownerless Accounts

If an organization defined `serviceOwner` in its schema, an investigative filter might be:

```text
(&(objectClass=organizationalRole)(!(serviceOwner=*)))
```

This is solely a **hypothetical schema example**: `organizationalRole` does not inherently include `serviceOwner`, and real service accounts may not use that class. Use your deployment's actual objectClass and fields.

Missing-owner results are **findings to investigate**, not automatic deletion commands. A service account may support a production pipeline; identify valid workloads before decommissioning.

### 12.3. When a Service Account Manager Leaves

When an engineer becomes a Leaver:

- Revoke the engineer's **personal** access across the directory, vaults, CI/CD, and cloud.
- Query service accounts/groups via ownership maps to identify linked dependencies.
- Transfer ownership per the service catalog.
- Evaluate rotating credentials the engineer could have accessed.
- Keep valid workloads running under managed principals.
- Delete service accounts only when the workload ends and an approved decision exists.

**Human identity lifecycles and workload lifecycles are connected, yet not identical.**

## 13. Pagination, Limits, and Querying Large Directories

An organization may hold hundreds of thousands of entries. Unbounded whole-directory queries can overload servers, truncate results, or corrupt reconciliation reports.

### 13.1. Server-Side and Client-Side Limits

Limits to know:

- **Size limit:** maximum entries the server allows returned in a single search.
- **Time limit:** maximum processing time for a query.
- **Administrative limits:** internal server limits on records, connections, or query cost.
- **Network timeout:** can leave the client with partial results.
- **ACL:** caller may only see part of the tree or a subset of attributes.
- **Referral:** search may return references to other data regions.
- **Paging:** splits large results across pages using an appropriate control.

**Receiving "1,000 records" does not prove the directory only has 1,000 accounts.** The server may enforce a size cap or the client may have read only the first page.

### 13.2. Simple Paged Results Control

LDAP provides a **Simple Paged Results** mechanism, commonly used to read large result sets page by page when supported by the server. Example with a supporting client flag:

```bash
ldapsearch -LLL \
  -H ldaps://directory.example.invalid:636 \
  -D "uid=iam-reader,ou=service-accounts,dc=example,dc=invalid" -W \
  -E pr=500/noprompt \
  -b "ou=people,dc=example,dc=invalid" -s sub \
  "(objectClass=inetOrgPerson)" dn uid
```

`-E pr=500/noprompt` illustrates requesting 500-entry pages in a version of `ldapsearch` supporting this control. **Flags and server support must be verified for the actual tool and version.**

Important points:

1. Pages may carry a server-issued **cookie/continuation state**; clients must pass it cleanly to fetch subsequent pages.
2. Never assume result ordering is stable unless supported by a sorting mechanism.
3. Entries edited/deleted/added mid-scan can cause **skew across pages** if the server lacks snapshot consistency.
4. If a query aborts mid-way, apply proper retry/checkpoint logic; never mark an interrupted scan "complete."
5. Check final status and limit errors rather than merely concatenating pages and counting.

### 13.3. Using Projection to Reduce Load

If reconciling UID, DN, and ID, do not request every attribute:

```text
Attributes: dn, uid, employeeNumber
```

Avoid pulling profile photos, sensitive attributes, or huge data blobs unnecessarily. **Data minimization** lowers server load, bandwidth, PII exposure, and log bloat.

### 13.4. Choosing Selective Base DNs and Filters

Querying an entire forest or broad suffix just to locate one account costs far more than querying under the right OU. Yet OUs can also **change on Mover**; never hardcode an old OU and falsely conclude an account disappeared.

Guidelines:

- Pick a base broad enough to cover target objects without being needlessly wide.
- Use indexed attributes when supported by product and policy.
- Limit leading wildcards and overly complex filters in real-time flows.
- Apply sensible limits, pagination, caching, and backoff.
- Monitor **query latency and server load**, especially when many apps query the directory simultaneously.

## 14. Time-Based Change Queries and Delta Synchronization

A reconciliation system may want to fetch **objects modified since the last run**, rather than reading the entire directory every time.

### 14.1. Why Can't You Rely Solely on `modifyTimestamp`?

Some directories maintain operational attributes like `modifyTimestamp`. Though useful, treating it as an "exact event stream" can fail because:

- Deployments may restrict reading it via ACLs or not support filtering as expected.
- Timestamps, resolution, clocks, and replication can diverge.
- **Deleted** objects no longer appear in ordinary searches.
- Interrupted reads can miss records if only the latest timestamp is saved.
- Membership or permission changes may occur on entries separate from the user entry.
- Paginating while writes happen may yield inconsistent snapshots.

**Using timestamps where suitable must be paired with deletion detection and reconciliation**, never replacing full reconciliation sweeps entirely.

### 14.2. Change Synchronization Mechanisms

System-dependent options include:

- Server-supported LDAP synchronization mechanisms/controls.
- **LDAP Content Synchronization** in deployments supporting the corresponding profile (not universal across all LDAP servers).
- **DirSync** in Active Directory contexts with its own capabilities, permissions, and limits.
- Product-specific change-tracking/notification mechanisms or APIs.
- Periodic full scans to catch drift missed by incremental feeds.

**Do not assume LDAP has one uniform delta query standard across all products.** Before choosing, verify server capabilities, required permissions, deletion/tombstone handling, cookies/checkpoints, replication, and latency.

### 14.3. Reliable Synchronization Pattern

```text
initialFullRead()
saveVerifiedSnapshotAndCheckpoint()

while serviceActive:
    changes = readIncrementalChanges(checkpoint)
    validateCompletenessAndOrdering(changes)
    applyChangesIdempotently(changes)
    persistCheckpointOnlyAfterSuccessfulProcessing()
    periodicallyRunFullReconciliation()
```

This is **conceptual pseudocode**. Never treat a sequence number or cookie from one server as a global value if it is tied to a specific partition/server. On sync errors, perform **catch-up reads or full resyncs** rather than silently marking data up-to-date.

## 15. Replication, Referrals, and Consistency

### 15.1. Two Directory Replicas Can Return Different Results

Many directories replicate data. An update on one node may not appear immediately on another replica. Example:

- 09:00: IAM updates Mai's groups.
- 09:01: IdP reads new data from replica A.
- 09:01: legacy app reads stale group from replica B.
- 09:03: both replicas converge via replication.

Comparing two sources at slightly different instants may report transient drift. Yet that **does not excuse high-risk Leaver permissions remaining active indefinitely**.

### 15.2. Freshness Metadata Must Be Reported

Every query run used for reconciliation should capture metadata:

```json
{
  "queryRunId": "dir-read-20261201-004",
  "targetDirectory": "corp-directory",
  "replica": "directory-read-02",
  "baseDn": "ou=people,dc=example,dc=invalid",
  "scope": "sub",
  "observedAt": "2026-12-01T09:02:00+07:00",
  "collectionComplete": true,
  "resultCount": 1
}
```

This example illustrates metadata only; omit secrets or full filters containing PII when unneeded.

### 15.3. Referrals and Out-of-Scope Data

When a server returns a referral or reference, clients must not automatically:

- Forward credentials to unapproved hosts.
- Open connections without verified TLS.
- Follow arbitrary returned URLs without domain/target restrictions.
- Treat data from another directory as authoritative without explicit configuration.

Define clear policies on **whether referrals are followed**, endpoint trust, authentication, and when results count as complete.

## 16. Directory Queries, Caching, and SSO Authorization

### 16.1. Directory Changes Do Not Update Tokens/Claims Immediately

An IdP may query the directory at login time and issue a SAML assertion or OIDC ID Token carrying attributes. If the directory changes afterward:

- Already-issued assertions or ID Tokens **do not mutate**.
- Applications may cache groups/roles inside sessions.
- Issued access tokens may stay valid until TTL expiration depending on validation method.
- APIs may not re-query the directory on every request.
- Removing a group in the directory does not necessarily remove directly assigned SaaS roles.

Therefore, **a directory query at 09:00 showing "group removed" does not prove an 08:45 session lost its permissions**.

### 16.2. Verification Levels to Separate

| Level | Evidence | What it does not prove |
|---|---|---|
| **Directory state** | DN/attributes/groups updated on LDAP readback. | App roles and active sessions changed. |
| **IdP state** | Accounts/claims for new logins reflect updated state. | Previously issued tokens are invalidated. |
| **Application state** | Internal accounts/roles align with policy. | All API tokens outside the app are blocked. |
| **Effective access** | Resource denies forbidden actions under valid test conditions. | Unobserved access paths are all clean. |
| **Reconciliation closure** | In-scope targets read back or exceptions logged. | Out-of-scope or unsupported targets are clean. |

When designing SSO, specify **claim lifetimes, refresh/re-evaluation rules, and revocation** to minimize residual access after JML changes.

## 17. Reconciliation: From Directory Queries to Actionable Findings

### 17.1. Comparing Desired vs. Actual State

**Desired state (D)** is calculated from authoritative sources, RBAC/ABAC policies, and valid approvals. **Actual state (A)** is the observed state from the directory, IdP, and target apps.

Conceptually:

```text
Missing entitlements = D - A
Unexpected entitlements = A - D
Matched entitlements = D ∩ A
```

You cannot mechanically subtract raw group name lists when effective access involves nested groups, direct roles, ABAC policies, and differing scopes. Normalize **shared permission semantics** and clearly mark missing data.

### 17.2. Three-State Reconciliation Outcomes

| Outcome | Meaning | Example |
|---|---|---|
| **MATCH** | Sufficient evidence to conclude the target matches desired state within check scope. | Finance group membership matches policy. |
| **MISMATCH** | Valid evidence shows state diverges from target. | Leaver still retains Admin group. |
| **UNKNOWN** | Insufficient evidence, e.g., ACL denial or incomplete query. | Client lacks permission to read sensitive groups. |

**`UNKNOWN` is not `MATCH`.** If a query account sees only part of the OUs, "not found" cannot confirm the account was deleted.

### 17.3. Sample Findings Table

| Subject | Directory observation | Desired | Finding | Action |
|---|---|---|---|---|
| Lan, Leaver | User disabled, yet admin group retains member. | No admin privileges. | `RESIDUAL_PRIVILEGE` | Remove access path, check APIs/sessions, read back. |
| Mai, Mover | New department, Support group still present. | Support access expired. | `MOVER_GROUP_DRIFT` | Remove group / reconcile app roles. |
| Huy, Joiner | Account missing within confirmed complete scope. | Account needed per effective date. | `MISSING_ACCOUNT` | Check connector and provisioning. |
| Reporting bot | Account exists, owner undefined. | Valid owner/workload. | `UNOWNED_SERVICE_ACCOUNT` | Verify owner before action. |
| Restricted-OU account | Unreadable due to ACL. | Inconclusive. | `QUERY_COVERAGE_GAP` | Adjust read source and proper permissions. |

These finding codes are **design examples**, not universal IAM standard codes.

### 17.4. Storing Query Evidence

An audit record may contain:

```json
{
  "eventType": "DIRECTORY_RECONCILIATION",
  "runId": "iam-rec-20261201-01",
  "subjectId": "person-1045",
  "targetDirectory": "corp-directory",
  "targetAccountId": "entry-uuid-illustrative",
  "attributeChecked": "groupMembership",
  "expected": "NO_SUPPORT_ROLE",
  "observed": "SUPPORT_GROUP_PRESENT",
  "observationTimestamp": "2026-12-01T09:06:00+07:00",
  "result": "MISMATCH",
  "ownerTeam": "iam-operations"
}
```

Never log bind passwords, tokens, or full sensitive payloads. If reports reference real filters/queries, enforce access controls and minimize PII in logs.

## 18. Directory Lookup APIs in Java Applications: Principles to Preserve

Java applications can query LDAP using supporting libraries, such as JNDI LDAP APIs or maintained third-party LDAP libraries. This lesson does not mandate a specific library; the focus is the **safe contract when querying**.

### 18.1. Purpose-Clear Interface Design

Pseudocode example:

```java
interface DirectoryReader {
    Optional<DirectoryAccount> findByStableId(StableAccountId id);
    List<DirectoryGroup> findDirectGroups(StableAccountId id);
    DirectoryReadResult readAccountState(StableAccountId id);
}
```

Notes:

- `StableAccountId` and `DirectoryAccount` are **illustrative types**, not standard library classes.
- Querying by stable ID is far safer than returning all entries from arbitrary search strings.
- Returned account data should be **attribute-restricted** per function.
- Contracts should distinguish **`NOT_FOUND`**, **`MULTIPLE_MATCHES`**, **`ACCESS_DENIED`**, **`TIMEOUT`**, and **`PARTIAL_RESULT`** rather than collapsing every failure into `Optional.empty()`.
- When evidence is missing due to ACL/timeout errors, never conclude "account deleted."

### 18.2. Pseudocode for a Safe Query

```text
findAccountByStableId(subjectId):
    requireAuthorizedCaller(subjectId)
    mapping = registry.resolveSubjectToDirectoryId(subjectId)
    requireUnambiguousMapping(mapping)

    baseDn = trustedConfig.peopleBaseDn
    attribute = trustedConfig.stableIdAttribute
    value = ldapFilterEscape(mapping.directoryId)
    filter = buildEqualityFilter(attribute, value)

    result = directory.search(
        baseDn = baseDn,
        scope = SUBTREE,
        filter = filter,
        attributes = allowedProjection,
        sizeLimit = 2,
        timeout = approvedTimeout
    )

    if result.collectionFailedOrPartial:
        return UNKNOWN_WITH_REASON

    if result.entryCount == 0:
        return NOT_FOUND_WITH_EVIDENCE

    if result.entryCount > 1:
        return AMBIGUOUS_MAPPING

    return FOUND(result.entry, observedAt, source)
```

Pseudocode is not production implementation. Good libraries accept **values separated from filter structure** or escape properly, and handle errors, timeouts, and retries explicitly.

### 18.3. Connection Pooling and Retries

For high-traffic IAM/IdPs:

- Use connection pooling if compatible with the library and authentication model.
- Never share connections bound under sensitive user identities across unrelated requests.
- Configure distinct connection, bind, and search timeouts.
- Retry with backoff on transient failures; avoid unbounded retries overloading the directory.
- Monitor TLS/certificate errors and never fall back to plaintext.
- Bound concurrent queries, pagination, and size limits.
- Separate transient failures from **account not found** or **ACL denied**.
- Monitor latency, replica partitioning, and cache health.

## 19. Common Directory Query Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Concatenating filters with unescaped input. | LDAP injection, locating wrong person. | Use filter builders and proper syntax escaping. |
| Using DN escaping for filters or vice versa. | Broken queries, security flaws. | Use context-specific encoders. |
| Using email/name as immutable ID. | Account confusion when emails change or reuse. | Stable IDs + issuer/tenant/source mappings. |
| Using admin accounts to read user lists. | Compromised credentials carry huge blast radius. | Read-only service account, least-privilege ACLs. |
| Simple bind without TLS. | Passwords/query results exposed. | Verified TLS, mandatory policy. |
| Disabling certificate checks to fix errors. | Accepts spoofed servers. | Fix CA/hostname/trust chain. |
| Querying all attributes for all users. | PII leakage, heavy load. | Projections and data minimization. |
| Unindexed filters across large trees. | Slow queries and directory overload. | Selective scopes/filters, measure query cost. |
| Reading only the first page. | Under-counts accounts, misses Leavers. | Pagination + `collectionComplete` checks. |
| Treating 0 results on ACL error as nonexistent. | False deprovisioning success reports. | Separate `UNKNOWN` from `NOT_FOUND`. |
| Checking only direct groups. | Misses nested groups and indirect access. | Compute effective membership per server support. |
| Equating LDAP groups with removed app roles. | Residual access via direct grants, tokens, or sessions. | Read back at enforcing systems. |
| Treating `modifyTimestamp` as an absolute delta feed. | Misses deletes/replication or failed scans. | Server change tracking plus full reconciliation. |
| Blindly following referrals to any host. | Credential or data leakage outside trust boundary. | Allowlists and referral policies. |
| Deleting service accounts when human owner leaves. | Breaks valid workloads. | Hand over owner and verify workload. |
| Updating directory alone as complete JML. | SaaS, IdP/sessions, and cloud rights remain wrong. | Desired-vs-actual, cross-system readback. |

## 20. Case Study Exercises

### Case A — Query Returns 0 Entries

IAM queries a departed employee's account and receives 0 results. The system marks "account deleted." Later, investigators discover the query account only had read permissions on `ou=people`, while the account sat in `ou=contractors`.

**Question:** Where did the initial conclusion go wrong?

**Hint:** Base DN and ACLs did not cover the object. Zero results only means **not seen within the queried scope**; verify coverage, mappings, server status, and reconcile before concluding.

### Case B — Mover Retains Access via Nested Groups

An employee is removed directly from `support-operators`, yet remains in a project group nested inside a Support-granting group.

**Question:** Why wasn't querying direct membership alone enough?

**Hint:** Nested groups and effective access must be inspected per actual schema/matching rules; also read application permissions to verify the action is no longer permitted.

### Case C — LDAP Injection via Search Filter

An app interpolates `username` directly from an HTTP request into an LDAP filter. A user sends syntax characters like parentheses and asterisks.

**Question:** At which layers must this be fixed?

**Hint:** Filter builders/escaping at the query layer, allowlisted attribute names and scopes, input validation, least-privilege read permissions, and auditing—not just blocking a few bad strings with regex.

### Case D — Delayed Mover Update

HRIS updates a department at 09:00. Replica A has the new data; replica B hasn't replicated yet. A report reads B at 09:01 and sees old data.

**Question:** What should the report record? Can drift be assumed resolved?

**Hint:** Record `observedAt`, replica, and freshness; separate convergence windows from active access, re-read per policy, and do not waive high-risk revocation SLAs.

### Case E — Service Account Flagged as Orphan

The directory holds `svc-payments-sync` without an employee email or `employeeNumber`. A script plans to delete it for "lacking an HRIS identity."

**Question:** Is that decision safe?

**Hint:** Service accounts have a distinct lifecycle source; verify workload, owner, purpose, permissions, and credentials before decommissioning rather than applying human-identity models to all principals.

### Case F — Disabled in Directory, Yet SaaS Access Continues

After a Leaver event, a directory query shows the user disabled. A SAML SaaS SP still accepts an existing session and valid API tokens.

**Question:** Why is querying the directory insufficient to declare offboarding complete?

**Hint:** Directory account state, IdP/SSO sessions, and effective permissions at SPs/APIs are distinct layers; revoke and read back authorization per system.

### Case G — Misleading Report from Missing Pagination

A nightly LDAP query job receives exactly 1,000 accounts and treats that as the entire directory. Actually the company has 75,000 accounts, and the server enforced a size limit.

**Question:** How do you detect and fix this issue?

**Hint:** Check result codes and collection completeness, pagination/controls, scopes, limits, and total counts via server-supported methods; record `UNKNOWN` when collection is incomplete.

## 21. Directory Query Control Checklist in IAM

1. Are **server/partition/tenant**, schema, and authoritative query scope identified?
2. Are DN, RDN, base DN, and the differences among `base`, `one`, and `sub` understood?
3. Do filters use **schema-valid attributes**, valid matching rules, and safely escaped values?
4. Are **different encoders used for LDAP filters vs. DNs**?
5. Are attribute names/base DNs drawn from trusted config/allowlists rather than arbitrary user input?
6. Do queries use a **low-privilege reader account**, avoiding admin credentials except under specific authority?
7. Do connections enforce verified TLS without sending simple bind passwords in plaintext?
8. Are result counts, timeouts, attributes, and concurrent queries bounded?
9. Do large queries use pagination/checkpoints and verify **collection complete** rather than reading only page one?
10. Are **`NOT_FOUND`**, **`ACCESS_DENIED`**, **`TIMEOUT`**, **`PARTIAL_RESULT`**, and **`AMBIGUOUS_MATCH`** distinguished?
11. Are stable linking IDs chosen rather than relying solely on mutable/reusable emails or usernames?
12. Are account status attributes verified against **authoritative schemas/sources** rather than assuming `active`?
13. Are multi-valued groups, nested groups, and indirect privilege grants accounted for?
14. Is it clear that a directory group does not prove an application role or effective access?
15. Are server replication, freshness, time windows, and referral policies understood?
16. Are delta sync implementations verified for delete/tombstone support, retries/checkpoints, and full reconciliation?
17. Does Joiner verify accounts are created accurately, without duplicates, with least-privilege access?
18. Does Mover verify updated attributes, removed old groups/rights, and sessions/caches?
19. Does Leaver verify account disabling and **all access paths across IdP/SPs/APIs**?
20. Do service accounts have separate owners/workloads and credential lifecycles, never deleted just because a human owner left?
21. Is query/evidence metadata **minimized for sensitive data**, excluding bind passwords or tokens?
22. Are metrics defined to catch stale attributes, orphaned accounts, residual privileges, and coverage gaps?
23. Is there escalation when the directory is unavailable or queries fail, avoiding false success conclusions?
24. Have LDAP injection, nested groups, pagination, stale replicas, and out-of-order JML events been tested?
25. Are readback results used to **close findings** only when target state genuinely meets requirements?

## Conclusion

**Directory query** is an essential capability for locating, reading, and reconciling identities, accounts, attributes, and group relationships in a **Directory Service**. With LDAP, queries must properly configure **base DN, scope, filter, projection, limits, and pagination**, while protecting **Bind/TLS, least-privilege read access, injection-safe escaping, and personal data**.

In the **Joiner–Mover–Leaver** model, querying the directory helps verify that accounts were created, groups/attributes updated, and old permissions removed per policy. Yet **LDAP Search does not replace SSO authentication, SCIM provisioning, or application-level authorization**. **IdP/SSO** issues claims or sessions from directory data, **SCIM** syncs target accounts, **RBAC/ABAC** determines access by role/attributes, and **reconciliation** compares desired state against actual rights. Only when each query result is interpreted with its exact **source, timestamp, scope, and completeness** does IAM gain trustworthy evidence to remediate drift and reduce **residual access**.
