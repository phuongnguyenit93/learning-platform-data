# LDAP injection surface

LDAP (Lightweight Directory Access Protocol) is used to query and manage identity information in directory services such as users, groups, service accounts, and memberships. Applications often connect to directories for login, user lookup, group checks, role resolution, or identity synchronization. When an application builds an LDAP filter or Distinguished Name (DN) by concatenating input data directly, users can alter the query structure and cause the directory to evaluate a condition different from the original intent.

LDAP injection is an input-handling flaw in which untrusted data is interpreted as part of LDAP syntax. Depending on where the data is inserted, the flaw can broaden search scope, alter `AND`/`OR` logic, bypass verification conditions, access directory information, or affect bind and object update operations. It is part of the injection surface because the application passes data from an external trust boundary into a structured query language.

This lesson explains how to identify the LDAP injection surface, distinguish filter injection from DN injection, build queries safely, handle login and membership-check flows, restrict directory privileges, test with test data, and monitor anomalous activity. The focus is on keeping query structure fixed and handling input data according to the proper LDAP context.

## Learning objectives

After this lesson, you can:

- Explain LDAP injection and where applications can introduce the flaw.
- Distinguish LDAP filter syntax per RFC 4515 from DN strings per RFC 4514.
- Recognize risks when concatenating user data into filters, DNs, attributes, or search bases.
- Design filters using safe APIs or builders and escape assertion values in the proper context.
- Build LDAP authentication flows without placing passwords inside search filters.
- Restrict search base, scope, attributes, referrals, and bind account privileges.
- Test special characters and injection cases in approved environments.
- Log, monitor, and manage LDAP injection findings in an attack surface inventory.

## 1. LDAP in application architecture

LDAP is a client-server directory access protocol. A directory stores entries containing attributes and identifiers. Applications may use LDAP to look up users, groups, devices, organizations, or identity configurations.

An entry typically has a unique Distinguished Name (DN) in the directory tree. A DN consists of one or more Relative Distinguished Names (RDNs), for example:

~~~text
uid=an.nguyen,ou=people,dc=example,dc=com
~~~

An entry may contain attributes such as `uid`, `cn`, `mail`, `memberOf`, or `objectClass`. The application sends a search request with a base DN, scope, and filter to locate target entries.

A user lookup flow may include:

1. The user submits a username to the application.
2. The application normalizes the identifier according to policy.
3. The application constructs an LDAP search filter.
4. The directory returns matching entries within the search base and scope.
5. The application checks the result count and account status.
6. The application verifies the password using an appropriate bind operation or configured authentication mechanism.
7. The application maps groups and permissions per policy.
8. The application creates a session or token after successful authentication.

Points capable of introducing injection are not limited to usernames. Data from login forms, user searches, group filters, admin pages, sync APIs, and tenant configurations can all participate in constructing filters or DNs.

### 1.1. Components and trust boundaries

| Component | Role | Security questions |
|---|---|---|
| Browser/mobile/API client | Submits username, search term, or identifier | Which data is client-controlled? |
| Application service | Builds filters and orchestrates queries | Is it concatenating strings directly into LDAP syntax? |
| LDAP client library | Encodes and sends requests | Does it offer a context-aware builder API or encoder? |
| Directory server | Stores entries and executes searches/binds | Are search base, scope, and ACLs restricted? |
| Bind account | Application identity used to connect to the directory | Do privileges exceed read or authentication needs? |
| Group/role mapper | Maps memberships to application permissions | Are group source and scope verified? |
| Audit/SIEM | Records queries and outcomes | Do logs expose passwords or identity data? |

Data from clients must be treated as untrusted even after format validation. Data returned from the directory must also be handled safely before passing it to HTML, logs, other queries, or downstream systems.

## 2. LDAP filters and query structure

LDAP search filters have their own syntax. Expressions are enclosed in parentheses and can combine logical conditions.

Example filter locating an entry whose `objectClass` is `person` and `uid` equals `an.nguyen`:

~~~text
(&(objectClass=person)(uid=an.nguyen))
~~~

Common operators:

| Syntax | Meaning | Example |
|---|---|---|
| `&` | `AND`, all child conditions must be true | `(&(objectClass=person)(active=TRUE))` |
| `\|` | `OR`, at least one child condition is true | OR filter searching `uid` or `mail` |
| `!` | `NOT`, negates the child condition | `(!(disabled=TRUE))` |
| `=` | Equality or presence/substrings depending on value | `(uid=an)` |
| `~=` | Approximate match per matching rule | `(cn~=Nguyen)` |
| `>=` | Greater than or equal | `(employeeNumber>=100)` |
| `<=` | Less than or equal | `(employeeNumber<=500)` |
| `*` | Wildcard in assertion value; `attr=*` checks attribute presence | `(mail=*)` |
| `:=` | Extensible match | Depends on matching rule and schema |

Filter structures can contain multiple nested branches. If an application concatenates untrusted data into an assertion value position without escaping, special characters can close the current value or introduce new logical branches.

### 2.1. Filter injection

Suppose an application builds a filter by concatenating the username:

~~~text
(&(objectClass=person)(uid=INPUT))
~~~

If `INPUT` is replaced with a string containing LDAP syntax characters, the resulting filter can assume a different structure. Illustrative example in a test environment:

~~~text
*)(|(uid=*))
~~~

This input can close the current assertion and add an `OR` condition, causing the filter to return more entries than intended if the application does not escape in the proper context.

The consequence depends on the original filter, search base, directory ACLs, and how the application handles results. An altered filter does not automatically equate to unauthorized login; inspect the entire authentication flow, result counts, and password verification step.

### 2.2. Presence and wildcards

In LDAP filters, `*` acts as a wildcard. The filter `(uid=*)` is commonly used to match entries possessing a `uid` attribute. If input is unescaped, a user-supplied `*` can turn an exact match into a broad search.

A username lookup feature can inadvertently change from "find one exact username" to "find every entry with a `uid`." This can expose user lists or increase directory load.

## 3. Types of LDAP injection surfaces

LDAP injection appears wherever untrusted data enters query structures or directory identifiers.

| Location | Example input data | Risk |
|---|---|---|
| Login search filter | Username or email | Alters account lookup condition |
| User/group search | Search keyword | Expands results or accesses unintended data |
| Group membership filter | Group name or user DN | Alters membership check condition |
| DN construction | Username, OU, or tenant name | Alters RDN or entry location |
| Bind identity | Client-submitted DN | Application binds to a different identity than intended |
| Attribute selection | Attribute name from request | Queries fields outside permitted list |
| Search base/scope | Client-selected OU, DN, or scope | Expands accessed directory region |
| Admin directory tools | Dynamic filters in admin UI | Accesses or modifies out-of-scope entries |
| Sync/import jobs | Data from files or external systems | Constructs filters or DNs from untrusted data |

Not every position follows the same rules. Assertion values in filters, RDN value components in DNs, attribute names, and search bases each have their own syntax and policies.

## 4. Distinguishing LDAP filter escaping from DN escaping

This is the most critical point when implementing mitigations. LDAP filters and DNs are two distinct syntactic contexts. A string properly escaped for a filter is not automatically safe when used as a DN, and vice versa.

### 4.1. Escaping assertion values in LDAP filters

RFC 4515 specifies how to represent special octets in assertion values. At minimum, characters requiring escaping include:

| Input character | Escaped representation in filter |
|---|---|
| Asterisk `*` | `\2a` |
| Open parenthesis `(` | `\28` |
| Close parenthesis `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL byte | `\00` |

For example, if a user genuinely needs to search for a username containing `*`, the application must represent that asterisk as literal data rather than letting it act as a wildcard. Escaping must be performed by a trusted LDAP library or RFC 4515-compliant encoder.

Do not write a simplistic custom escape function replacing only a few characters without properly handling encoding, NUL bytes, and Unicode data. Also avoid double-escaping: double-escaping can cause the searched value to differ from what the user entered.

### 4.2. Escaping DN components

DNs per RFC 4514 have separate rules. When a value is placed inside an RDN, characters such as comma, plus sign, double quote, backslash, less-than, greater-than, semicolon, and equals sign may require escaping. Leading `#` and leading or trailing spaces must also be handled per DN rules; NUL is represented via hex escaping.

Example DN with an RDN containing a comma in its value:

~~~text
cn=Nguyen\, An,ou=people,dc=example,dc=com
~~~

Use an API to build DNs/RDNs from components instead of concatenating DN strings with input. Do not use a filter encoder to escape a DN.

### 4.3. Do not reuse one encoder across all contexts

| Destination for data | How to handle |
|---|---|
| LDAP filter assertion value | RFC 4515 filter escaping or filter builder |
| RDN component value in a DN | RFC 4514 DN/RDN escaping or DN builder |
| Attribute description | Schema allowlist; do not treat as an escapable value |
| Filter operator | Choose from controlled constants or enums |
| Search base | Trusted configuration or list of approved DNs |
| Downstream URL, HTML, or SQL | Use dedicated encoders for the target context |

Escaping protects only the specific data position. It does not make attribute names, operators, search bases, or the entire filter safe if structural components remain user-controlled.

## 5. Building safe LDAP filters

The core principle is to keep the filter structure fixed and insert untrusted data strictly at assertion value positions using an LDAP-syntax-aware API.

### 5.1. Avoid direct string concatenation

Example unsafe design:

~~~text
filter = "(&(objectClass=person)(uid=" + userInput + "))"
~~~

This allows user data to affect filter syntax. Checking only that input is non-empty or matches a username format is insufficient to block all special characters.

Safer design:

~~~text
filter = ldapFilterBuilder.and(
    ldapFilterBuilder.equal("objectClass", "person"),
    ldapFilterBuilder.equal("uid", userInput)
)
~~~

API names in the example are illustrative. Use the filter builder or encoder provided by your platform's LDAP library and verify how it handles assertion values.

### 5.2. Keep structure and operators fixed

The following components should be controlled by source code or trusted configuration:

- Searchable attributes.
- Comparison operators.
- `AND`/`OR`/`NOT` branches.
- Required object classes.
- Search base and search scope.
- Tenant or OU conditions.
- Result count limits.

If an application supports searching across multiple fields, map user choices to an allowed attribute list. Never concatenate field names directly from query parameters into filters.

### 5.3. Validate and normalize per business rules

Validation helps reject inputs incompatible with username, email, or employee ID formats. However, validation does not replace escaping. Valid names may legitimately contain characters requiring escaping in filters or DNs.

Normalize only according to clear business rules, such as normalizing email domains or case rules if applied by the directory. Do not arbitrarily strip special characters to "prevent injection," as doing so can alter identities, cause collisions, or match the wrong entry.

## 6. Protecting the LDAP authentication flow

A common mistake is placing both username and password inside an LDAP search filter. This design is unnecessary and increases the risk of injection as well as credential mishandling.

### 6.1. Recommended authentication flow

A common pattern:

1. Receive username over HTTPS.
2. Normalize username per identity policy.
3. Build a user lookup filter with context-escaped assertion values.
4. Restrict search base and scope to the permitted user subtree.
5. Execute the search using a read-only bind account.
6. Verify the result returns exactly one matching entry; handle zero or multiple results per policy.
7. Extract the DN from the directory-returned entry and verify it belongs to the expected search base.
8. Perform an authentication bind using the verified DN and user-supplied password.
9. If bind succeeds, check account status, groups, and policies.
10. Create a session or token per the application's authentication workflow.

Never place passwords in LDAP filters, query strings, logs, or metadata. Never use a client-submitted DN value to bind directly when the application can resolve the DN from the directory using a verified identifier.

### 6.2. Why require exactly one entry?

If a filter is broadened or directory data is non-unique, a search may return multiple entries. Applications must handle this explicitly rather than arbitrarily picking the first result. In a login flow, an identifier mapping to multiple accounts can result in authenticating the wrong user.

Set a small result limit—usually you only need to detect 0, 1, or more than 1 entry. Never let multiple entries lead to selecting an arbitrary account.

### 6.3. Do not use passwords as search criteria

Filters that search for an entry by `uid` and a password attribute are typically inappropriate designs. Directory passwords may be stored as hashes or via specialized mechanisms; applications should not read or compare password attributes themselves. Use a bind operation or directory-supported authentication mechanism to verify passwords.

## 7. Protecting DNs and bind identities

A DN identifies an entry in the directory tree. If an application builds a DN from input, separator characters can alter RDN structure or point to a different branch.

A risky example is concatenating a username into a DN template:

~~~text
userDn = "uid=" + userInput + ",ou=people,dc=example,dc=com"
~~~

If `userInput` contains syntactically significant DN characters without escaping, the resulting DN can differ from what was intended.

Measures:

- Use the LDAP library's DN/RDN builder.
- Escape values per RFC 4514 whenever building an RDN from input is genuinely needed.
- Keep OU, DC, and structural components in trusted configuration.
- Do not accept raw DNs from clients unless required by business logic and strictly controlled.
- If accepting DNs, parse and verify the DN resides inside the permitted subtree.
- Retrieve DNs from verified directory searches whenever possible.
- Do not use filter escaping for DNs.

Application bind accounts should also be segregated. Accounts used to search users should hold minimal read permissions; administrative or directory-update operations should use separate identities and approval workflows.

## 8. Attributes, search base, and search scope

Some injections originate not from assertion values, but from query structure exposed to client control.

### 8.1. Attribute allowlist

Attribute descriptions are part of filter syntax. Do not let users pass arbitrary attribute names such as `uid`, `mail`, `memberOf`, or privileged attributes. Map UI selections to server-side enums or allowlists.

If multi-attribute search is needed, construct fixed filter branches from an approved list. Never concatenate attribute names from requests.

### 8.2. Search base

The search base specifies the root point in the directory tree where searching begins. If a client can alter the base DN, they may cause the application to search an unintended OU or subtree.

Take base DNs from trusted per-tenant or per-application configurations. If business logic requires selecting an OU, map OU codes to registered DNs; do not accept free-form DNs.

### 8.3. Search scope

LDAP searches typically support scopes such as:

- Base: searches only the specified base entry.
- One-level: searches immediate child entries.
- Subtree: searches the entire subtree beneath the base.

Choose the narrowest scope that satisfies business needs. Subtree searches can return large amounts of data and impose heavier load. Do not let clients select scope unless there is an assessed requirement.

### 8.4. Attribute projection and result limits

Request only needed attributes. Avoid retrieving password-related attributes, secrets, or personal data not serving the purpose. Configure appropriate size limits, time limits, and paging controls; check for partial results or referrals rather than assuming a query completed fully.

## 9. LDAP bind account privileges

Even when filters are constructed safely, an overprivileged bind account magnifies the consequences of application flaws.

Principles:

- Use dedicated service accounts per application or workload where appropriate.
- Grant read access only to the necessary subtrees and attributes.
- Separate directory-reading identities from data-modifying identities.
- Never use domain administrator or directory superuser accounts for routine application queries.
- Protect bind account passwords in a secret manager.
- Use TLS to protect LDAP connections; verify server certificates.
- Rotate credentials and audit permission changes.
- Restrict network access to the directory from authorized workloads.

If an application must create, modify, or delete entries, use a dedicated write path with appropriate validation, authorization, auditing, and approvals. Do not grant write permissions merely because the application already has search permissions.

## 10. Referrals, aliases, and multiple directories

LDAP referrals can redirect a client to another server. If an application follows referrals automatically, queries may leave the original directory or host. This affects trust boundaries, transmitted credentials, and data scope.

Requirements:

- Determine whether referrals are permitted by architecture.
- Permit referrals only to trusted servers/namespaces.
- Do not forward credentials to hosts outside an allowlist.
- Verify TLS and certificates on target directories.
- Log followed or rejected referrals.
- Check library behavior when encountering referrals, aliases, and partial results.

With multiple tenants or LDAP forests, explicitly identify the issuer/directory corresponding to each tenant. Never let users choose LDAP hosts or referral targets via requests.

## 11. LDAP injection and directory update operations

LDAP injection is commonly discussed in the context of search filters, but applications can also construct DNs or update conditions from untrusted data. Write operations require stricter controls because they can alter identities and memberships.

Risk examples:

- Altering the target DN when an application concatenates strings from input.
- Updating memberships based on unbounded dynamic filters.
- Selecting attributes to modify from a request without an allowlist.
- Using a client-sent DN to delete or modify entries.
- Using a read-privileged bind account to execute writes through another code path carrying broad privileges.

Measures:

- Separate read and write APIs by purpose.
- Identify target entries using internal IDs or verified DNs.
- Allowlist updatable attributes and validate data types.
- Enforce object-level and tenant-level authorization prior to operations.
- Use least-privilege directory permissions for each action.
- Log before/after audit records per policy.
- Maintain rollback or recovery procedures for sensitive operations.

## 12. Impact of LDAP injection

Impact severity depends on filter structure, bind account privileges, directory ACLs, and how the application uses results.

| Impact | Common conditions | Consequence |
|---|---|---|
| Authentication bypass | Auth filter altered and app logic trusts search results | Logging in under wrong identity or bypassing checks |
| Account enumeration | Search filter broadened or errors disclose results | User list exposure |
| Directory data exposure | Broad search base, altered filter, and readable bind account | Attribute or group information leakage |
| Authorization bypass | Membership filter altered or flawed group check | Improper privilege assignment |
| Privilege escalation | Group/role results manipulated and trusted by app | Elevated privileges in the application |
| Denial of service | Overly broad filter or resource-intensive queries | Directory or application overload |
| Directory modification | Target DN or write target controlled and bind account has write rights | Entry modification or deletion |

Do not conclude that every LDAP injection leads to authentication bypass. Examine how the application handles 0/1/multiple results, binds, group mapping, and session creation. Directory data scope also depends on server-side ACLs.

## 13. Layered prevention

A sound design combines controls across the application, libraries, directory, and operations.

### 13.1. At the application layer

- Use RFC 4515-compliant filter builders or encoders.
- Use RFC 4514-compliant DN/RDN builders.
- Never concatenate input directly into filters or DNs.
- Keep attributes, operators, base DNs, and scopes in configuration/allowlists.
- Never place passwords in filters.
- Check result count and entry status.
- Enforce authorization before using directory data to grant access.
- Do not return raw LDAP errors to clients.

### 13.2. At the library and runtime layer

- Use maintained, up-to-date LDAP client libraries.
- Choose APIs that distinguish assertion values, filters, DNs, and attributes.
- Verify encoders match context and character encoding.
- Enable TLS certificate validation.
- Configure timeouts, size limits, and referral policies.
- Do not write custom LDAP parsers or encoders if libraries already provide suitable capabilities.

### 13.3. At the directory layer

- Enforce ACLs by subtree and attribute.
- Separate read and write service accounts.
- Restrict bind account privileges.
- Enable auditing for sensitive access and modifications.
- Restrict network connectivity to LDAP servers.
- Monitor broad or anomalous queries.
- Use TLS and appropriate authentication policies.

### 13.4. In the development process

- Perform code review for every location building filters/DNs.
- Add tests with special characters and structured inputs.
- Use controllable test directory data.
- Scan dependencies and update LDAP client libraries.
- Include LDAP endpoints and directory dependencies in the attack surface inventory.
- Re-review when schemas, OUs, tenant mappings, or Identity Providers change.

## 14. Error handling and avoiding information leakage

LDAP servers may return syntax errors, bind errors, referrals, timeouts, size limits, or insufficient-access errors. Do not pass raw error messages to clients, as they can disclose server details, DNs, schemas, base DNs, or configuration specifics.

Response design:

- For failed logins, use generic messages that do not distinguish existing from non-existing accounts.
- For searches, return results per the API contract without exposing internal filters.
- For system errors, use correlation IDs to support investigation.
- Record technical causes in access-controlled internal logs.
- Never log passwords, bind credentials, or sensitive data.
- Avoid putting raw filters containing personal data into default logs.

Do not catch LDAP errors and return an empty list if doing so causes the application to misinterpret a directory error as "user not found" or bypass a control step. Clearly distinguish authentication failures, query errors, timeouts, and infrastructure failures.

## 15. Scoped LDAP injection testing

Testing must use approved applications, directories, accounts, and synthetic entries. Do not test payloads against production directories or real user data without explicit scope approval. The goal is to verify input is always treated as data and cannot alter filter or DN structure.

### 15.1. Character sets to test

For filter assertion values, test special characters such as:

- Asterisk `*`.
- Open `(` and close `)` parentheses.
- Backslash `\`.
- NUL byte.
- Unicode strings and non-ASCII characters.
- Strings containing consecutive special characters.

For DNs/RDNs, test comma, plus sign, double quote, backslash, less-than, greater-than, semicolon, equals sign, leading `#`, and leading/trailing spaces.

### 15.2. Test scenarios

- Search for a username containing a literal asterisk and verify only an exact-matching entry is returned.
- Submit strings containing parentheses and `OR` syntax in a test username field; verify filter structure remains unchanged.
- Verify inputs with backslashes do not produce unintended escape sequences.
- Create a test entry with special characters in its RDN and verify the DN builder stores/looks it up properly.
- Test attribute names outside the allowlist and verify the request is rejected.
- Test disallowed search bases or scopes and verify the server ignores or rejects client choices.
- Verify login search handles 0, 1, and multiple entries according to policy.
- Verify passwords do not appear in filter logs or application logs.
- Verify read-only bind accounts cannot modify or delete entries.
- Verify timeouts and size limits prevent overly broad queries.

### 15.3. Pass criteria

- Filters are built from fixed structures and assertion values are properly escaped.
- Input cannot introduce `AND`/`OR`/`NOT` branches or alter operators.
- DNs are constructed via builders or escaped per RFC 4514.
- Attributes, base DNs, and scopes accept only permitted values.
- Multiple-entry results never lead to arbitrary account selection.
- Directory ACLs and bind accounts constrain returned data.
- Logs contain no passwords or credentials.
- Error conditions are handled safely and remain traceable.

Stop testing if queries reach out-of-scope directories, affect real entries, cause abnormal directory load, or produce unexpected data changes. Record request IDs, environment, outcomes, and notify points of contact per Rules of Engagement.

## 16. Example: looking up a user in the directory

An HR portal allows employees to sign in with a username. The application uses LDAP to locate the entry in the `people` OU and authenticates via bind.

Reference design:

| Step | Processing | Control |
|---|---|---|
| Receive username | Read from HTTPS request | Do not log passwords or credentials |
| Normalize | Apply published identifier rules | Do not strip characters arbitrarily |
| Build filter | Fixed `objectClass` and `uid` as assertion value | Use RFC 4515 encoder or filter builder |
| Search | Base DN from config, approved one-level/subtree scope | Size/time limits, read-only bind account |
| Check result | Require exactly one entry | Do not pick arbitrarily on multiple results |
| Verify DN | Read DN from directory entry and verify subtree | Do not use free-form client DNs |
| Bind | Use verified DN and user password | TLS, never place password in filter |
| Issue session | Create new session after auth and policy pass | Session rotation, audit, and MFA if required |

Intended filter logic:

~~~text
(&(objectClass=person)(uid=<escaped-username>))
~~~

The `<escaped-username>` portion is a value encoded per RFC 4515 by an appropriate library. Parentheses and outer conditions are controlled by the application; never pass an entire client-submitted filter to the directory.

If a test username contains wildcards or parentheses, the server must either search for the literal value per policy or reject the input via business validation. It must never alter filter structure.

## 17. Sample LDAP control record

The YAML below illustrates how to document an LDAP user lookup and authentication flow. Values must be replaced with configurations verified in the actual system.

~~~yaml
ldap_integration:
  id: employee-directory-login
  application:
    owner: identity_application_team
    environment: production
  directory:
    endpoint: ldaps://directory.example.internal
    tls_certificate_validation: required
    search_base: ou=people,dc=example,dc=com
    search_scope: one_level
    referrals: disabled
  query:
    filter_builder: approved_ldap_library
    filter_rfc: "4515"
    dn_builder: approved_ldap_library
    dn_rfc: "4514"
    user_attribute: uid
    attribute_allowlist:
      - uid
      - mail
      - cn
    client_controls:
      filter_structure: forbidden
      attribute_name: allowlist_only
      search_base: server_configured
      search_scope: server_configured
  authentication:
    lookup_by_username: true
    password_in_filter: false
    bind_using_verified_entry_dn: true
    require_single_search_result: true
  service_identity:
    account: app_directory_reader
    read_only: true
    allowed_subtree: ou=people,dc=example,dc=com
  limits:
    size_limit: policy_defined
    time_limit_seconds: policy_defined
    connection_timeout_seconds: policy_defined
  logging:
    log_password: false
    log_bind_secret: false
    log_raw_filter: false
    record_result_count: true
    record_correlation_id: true
  review:
    last_verified: "2026-11-28"
    test_suite: ldap-injection-regression
~~~

Endpoint names, base DNs, scopes, attributes, and limits in the example are illustrative. Verify directory schemas, authorization rules, LDAP libraries, and operational requirements before applying.

## 18. Monitoring and metrics

LDAP injection monitoring should combine application logs, directory audits, and gateway telemetry. Do not rely solely on matching suspicious character strings, as legitimate users may also have special characters in names or data.

| Metric | What to observe |
|---|---|
| LDAP search volume | Query volume by application, bind account, and time |
| Search result count | Number of returned entries and anomalous shifts |
| Broad search rate | Rate of queries returning far more entries than baseline |
| Invalid filter errors | Count of filter syntax errors or anomalous requests |
| Search latency | Query latency and changes in directory load |
| Out-of-scope base attempts | Requests searching outside permitted search bases |
| Attribute access anomalies | Queries for sensitive or non-allowlisted attributes |
| Bind failure rate | Authentication errors and unusual trends |
| Directory write events | Entry, group, or membership changes from service accounts |
| Bind account privilege drift | Changes in privileges held by application accounts |
| LDAP TLS compliance | Percentage of connections using TLS with certificate validation |
| Audit completeness | Percentage of critical queries with correlation IDs and outcomes |

Establish baselines by application, user group, and operational schedule. A scheduled sync job may legitimately generate high query volume; correlate job schedules and service identities before alerting.

## 19. Common mistakes

**Concatenating usernames directly into LDAP filters.** Special characters can alter query structure. Use a filter builder or RFC 4515 escaping.

**Using filter escaping for DNs.** Filters and DNs follow different rules. Use an RFC 4514 DN/RDN builder.

**Escaping an entire client-submitted filter.** Escaping an arbitrary filter string does not produce a safe query structure. The application must control the structure and accept values only in designated positions.

**Validating without escaping.** Format validation does not substitute for context-aware syntax handling.

**Letting clients choose attributes, operators, or search bases.** These structural components can broaden scope. Use allowlists and server-side configuration.

**Putting passwords into filters.** Passwords should never be queried via search filters. Use bind or directory-supported authentication mechanisms.

**Picking the first entry on multiple results.** Can authenticate the wrong account. Check uniqueness and fail closed on multiple results.

**Using admin-privileged bind accounts.** An injection flaw could expose or modify extensive data. Apply least privilege and separate read/write accounts.

**Following referrals without verification.** Credentials or queries may be routed to directories outside the trust boundary. Control referral targets and TLS.

**Returning raw LDAP errors to clients.** Messages can reveal DNs, schemas, servers, and configurations. Return generic responses and keep controlled internal logs.

**Testing only asterisks.** Parentheses, backslashes, NULs, Unicode, and DN separators must also be tested in the proper context.

**Not checking post-fix impact.** A safe filter can still return excessive data due to broad search bases or ACLs. Check results, permissions, and directory limits.

## 20. LDAP injection surface review process

A review cycle can follow this sequence:

1. List all applications, APIs, jobs, and admin tools connecting to LDAP.
2. Locate places constructing filters, DNs, bind identities, attributes, base DNs, and scopes.
3. Map dataflows from clients or import sources to the LDAP client library and directory server.
4. Classify each value by context: filter assertion, DN/RDN, attribute, or query structure.
5. Verify filter builders and DN builders comply with standards; eliminate direct string concatenation.
6. Verify login flows never place passwords in filters and require single-entry search results.
7. Review search bases, scopes, referrals, attribute projections, and query limits.
8. Inspect bind account permissions, TLS, secret storage, and directory ACLs.
9. Run tests with special characters, Unicode, multiple results, and directory errors in an approved environment.
10. Inspect logs, alerts, search volumes, and service account privilege changes.
11. Record findings, evidence, owners, priorities, and remediation deadlines.
12. Re-verify after fixes and update the attack surface inventory.

Each LDAP integration needs an owner, directory endpoint, base DN, scope, filter builder, DN builder, attribute allowlist, bind account, ACL rights, timeouts, referral policy, and test evidence. Maintaining this information alongside the inventory enables organizations to identify where untrusted data enters LDAP syntax and prioritize hardening the right boundaries.

## Conclusion

LDAP injection occurs when untrusted data alters the syntax of filters or DNs sent by an application to a directory. Prevention requires distinguishing RFC 4515 and RFC 4514 contexts, using trusted filter/DN builders, keeping attributes, operators, search bases, and scopes fixed, excluding passwords from filters, checking result counts, and restricting bind account privileges. Testing must cover special characters in both filters and DNs while verifying logs and directory ACLs. When every LDAP query construction point is inventoried and controlled, organizations reduce the risk of directory data leakage, authentication bypass, and improper authorization.
