# LDAP Authentication Query: Securing Authentication Queries Against LDAP Injection

## Learning Objectives

After this lesson, learners will be able to:

1. Describe an **LDAP authentication query** and distinguish an account lookup query (*search*) from a **bind** operation used to verify passwords.
2. Explain LDAP injection when data from HTTP, mobile, webhooks, or configuration is concatenated into an **LDAP search filter** or **Distinguished Name (DN)**.
3. Build an authentication flow of **service bind → safe search → verify exactly one result → user bind** without putting passwords into filters.
4. Distinguish **LDAP search filter** escaping per RFC 4515 from **DN/RDN** escaping per RFC 4514; use context-specific APIs instead of manual string replacements.
5. Identify risks from **empty-password/unauthenticated binds**, ambiguous searches, aliases/referrals, unverified TLS, excessive service account privileges, and post-login authorization flaws.
6. Design checklists, tests, and error handling proving users cannot alter filter expressions or log in as another identity.

## 1. Where Does the LDAP Authentication Query Fit in the Login Flow?

**LDAP (Lightweight Directory Access Protocol)** is a directory access protocol commonly used to look up accounts, attributes, groups, and organizational identities. An entry is identified by a **Distinguished Name (DN)**, for example:

```text
uid=alice,ou=people,dc=example,dc=test
```

A service may receive `username` and `password`, use a service account to look up the user's DN, and then perform a **bind** with that DN and password to verify credentials.

```mermaid
flowchart TD
    A["Client sends username + password over TLS"] --> B["API parses, validates input, and rate-limits"]
    B --> C["Service binds to LDAP over secure connection"]
    C --> D["Search filter: uid equals encoded/bound username"]
    D --> E{"Found exactly one valid entry?"}
    E -- "No" --> X["Reject login"]
    E -- "Yes" --> F["Obtain DN from directory result"]
    F --> G["User bind with non-empty password"]
    G --> H{"Bind authenticated?"}
    H -- "No" --> X
    H -- "Yes" --> I["Check account policy + authorization"]
    I --> J["Issue session/token with appropriate scope"]
```

Key point: **LDAP search does not verify passwords by itself.** Finding an entry only indicates that an entry matches the filter. Password verification in this model happens during the **user bind** and identity system policies. Conversely, a successful bind does not automatically grant access to every feature of the application.

Some directories use different mechanisms, such as Active Directory, SASL/Kerberos, or an identity provider sitting in front of LDAP. While concrete architectures and configurations differ, the core principle remains **never turning user data into filter syntax or privileged identities**.

## 2. Vulnerability Arises When Concatenating `username` into an LDAP Filter

A valid LDAP search filter might look like this:

```text
(&(objectClass=person)(uid=alice))
```

Here `&` is the AND operator; `(objectClass=person)` and `(uid=alice)` are conditions. `uid` is the **attribute name in filter syntax**, while `alice` is the **value to match**.

If an application builds the filter via string concatenation:

```python
# UNSAFE: client-controlled username alters LDAP syntax.
username = request_json["username"]
ldap_filter = "(&(objectClass=person)(uid=" + username + "))"
directory.search(search_filter=ldap_filter)
```

then request data is injected into the control language. Illustrative payload:

```text
*)(|(uid=*))
```

The resulting filter can become:

```text
(&(objectClass=person)(uid=*)(|(uid=*)))
```

This expression no longer checks a specific `uid`: `uid=*` is a presence filter, and the OR branch likewise only requires the `uid` attribute to exist. Depending on the directory/schema, results may expand to many entries.

**Do not equate filter injection with automatic password bypass.** If the application still selects exactly one DN and requires a user bind with a valid password, altering the filter alone is insufficient to authenticate as someone else. However, the system becomes dangerous if:

- Merely having `search` find an entry logs the user in without verifying user bind.
- It grabs the first entry from the result list and assigns the wrong identity/role.
- It binds with an empty password and treats a successful connection as an authenticated user.
- It places group or account-status conditions in the filter and lets input break that logic.
- It returns overly broad directory data, causing information disclosure or search load.

The security flaw occurs at the **filter syntax / assertion value boundary**. Blocking only SQL keywords or single quotes is insufficient, because LDAP grammar uses different control characters.

## 3. Two Different Escaping Contexts: Filter and DN

LDAP has **at least two contexts** that must be handled separately:

| Context | Role | Characters to Watch | Appropriate Mechanism |
| --- | --- | --- | --- |
| **LDAP search filter** | Conditions like `(uid=value)` | `*`, `(`, `)`, backslash, and NUL | Filter builder / parameterized search; filter escaping per RFC 4515 |
| **DN/RDN** | Entry names like `uid=value,ou=people,...` | Commas, plus, double quotes, backslash, `<`, `>`, `;`, `=`, leading/trailing spaces, leading `#` | DN/RDN builder or escaping per RFC 4514 |

### LDAP Filter Escaping per RFC 4515

The following characters must be represented contextually when appearing as **literal values** inside a filter:

| Literal Value to Match | Escaped Representation in Filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash | `\5c` |
| NUL | `\00` |

For example, if a username is a literal asterisk, the proper filter must match the **`*` character**, rather than accidentally turning into a presence filter:

```text
Wrong if literal match is intended:
  (uid=*)

Correct for literal filter semantics:
  (uid=\2a)
```

RFC 4515 also specifies UTF-8 octet representation and handling invalid strings. Never hand-roll character-by-character replacement functions when the LDAP library already provides reliable **filter escaping**: backslashes, escaping order, Unicode, and NUL easily introduce bugs.

### DN Escaping per RFC 4514 Does Not Replace Filter Escaping

A string like `Smith, Jane` contains a comma that acts as an **RDN** delimiter if concatenated straight into a DN. Yet DN comma escaping does not protect `&`, `|`, or wildcards in a **filter**. Likewise, encoding for HTML, URLs, SQL, or JSON does not replace LDAP-specific encoding.

Practical rule: **search filters receive filter-encoded assertion values; DNs receive RFC 4514-escaped DN components; passwords pass directly to the bind API**, never placed into a developer-concatenated LDAP expression.

## 4. Safe Authentication Flow: Find the DN, Then Bind as the User

Suppose an application manages accounts under `ou=people,dc=example,dc=test`, keyed by username on the `uid` attribute. A standard flow includes:

1. Receive the request over HTTPS, bounding lengths and data types. Reject if `username` is an object, array, `null`, or out-of-contract string.
2. **Reject empty passwords before any bind**; avoid checks like `if password is not None`, which still allow empty strings.
3. Establish a directory connection with verified TLS certificates using standards-compliant LDAPS or StartTLS.
4. Use a **service account holding minimal attribute-search privileges**, never a directory admin.
5. Select an application-managed base DN and search scope; search via a filter whose `uid` value is properly encoded/bound, combined with object class conditions if needed.
6. Require **exactly one entry** per contract. If 0 or >1 entries are returned, never arbitrarily pick the first record.
7. Obtain the actual DN of the entry from the LDAP API; never construct it by concatenating unprocessed input into a DN.
8. On a separate bind connection (or strictly isolated connection), perform **user bind with the DN and user-supplied password**. Accept only when the proper authentication mechanism succeeds.
9. Verify account status/lockout, roles, or group membership per policy. Successful authentication **does not** imply authorization for every resource.
10. Issue a short-lived session/token with appropriate scope; record audit events without passwords or LDAP credentials.

Important note: do not perform user binds on a shared service connection and then reuse that connection for other requests. Changing the identity of a pooled connection without proper reset can cause privilege confusion and context leaks.

## 5. Python `ldap3` Example: Escaping Filters and Separating Binds

The educational example below uses `ldap3` and standard APIs. Production setups require proper certificate trust, timeouts, rate limiting, account policies, and error handling.

```python
import ssl
from ldap3 import (
    Server, Connection, Tls, SIMPLE, SUBTREE, NONE
)
from ldap3.utils.conv import escape_filter_chars

DIRECTORY_HOST = "directory.example.test"
BASE_DN = "ou=people,dc=example,dc=test"
SERVICE_DN = "uid=app-reader,ou=services,dc=example,dc=test"

def authenticate_with_ldap(username: str, password: str, service_password: str) -> bool:
    if not isinstance(username, str) or not (1 <= len(username) <= 128):
        return False
    if "\x00" in username:
        return False
    if not isinstance(password, str) or not password:
        # Some LDAP configurations allow unauthenticated binds if password is empty.
        return False

    tls = Tls(validate=ssl.CERT_REQUIRED)
    server = Server(
        DIRECTORY_HOST, port=636, use_ssl=True,
        tls=tls, get_info=NONE, connect_timeout=5
    )

    safe_uid = escape_filter_chars(username)
    search_filter = "(&(objectClass=person)(uid=" + safe_uid + "))"
    # Base DN, uid attribute, and logical filter structure are server-decided.

    with Connection(
        server, user=SERVICE_DN, password=service_password,
        authentication=SIMPLE, auto_bind=True
    ) as service:
        ok = service.search(
            search_base=BASE_DN,
            search_filter=search_filter,
            search_scope=SUBTREE,
            attributes=["uid"],
            size_limit=2,
            time_limit=5,
        )
        if not ok or len(service.entries) != 1:
            return False
        user_dn = service.entries[0].entry_dn

    user_connection = Connection(
        server, user=user_dn, password=password,
        authentication=SIMPLE, auto_bind=False
    )
    try:
        return bool(user_connection.bind())
    finally:
        user_connection.unbind()
```

Illustrated points:

- `escape_filter_chars` is a **filter escaping** API, not DN escaping.
- `search_filter` contains only fixed syntax and one encoded `uid` value.
- `size_limit=2` helps detect multiple results; it does not replace checking `len(...)=1`.
- `entry_dn` comes from directory results, not constructed from raw `username`.
- User bind uses the **verbatim password**—never placed in a filter and never filter-escaped.
- Service bind and user bind use separate connections.

This is a **basic-flow simulation example**, not a complete production function: exceptions must be handled to avoid distinguishing user existence, CA lists/hostname verification must be enforced in real infrastructure, connections/requests must be bounded, account statuses checked, referrals/aliases governed by policy, and directory incidents audited/monitored. Furthermore, returning `True` at the end only indicates the user bind authenticated; the application must still enforce **authorization**.

Never drop TLS or set `validate=ssl.CERT_NONE` just to make LDAP connections "work." Certificate chain, hostname, and TLS version validation must be verified against real configurations.

## 6. Java JNDI Example: Parameterized Filters Instead of Concatenation

Java JNDI provides a `DirContext.search` overload with **filter expression and filter arguments**. The LDAP provider handles `{0}`, `{1}` elements in the filter argument context rather than letting developers concatenate untrusted data into syntax.

```java
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.NamingEnumeration;

String username = validatedUsername;
String baseDn = "ou=people,dc=example,dc=test";
String filter = "(&(objectClass=person)(uid={0}))";

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(2);
controls.setTimeLimit(5000); // Milliseconds in JNDI.
controls.setReturningAttributes(new String[] {"uid"});

// serviceContext was bound using a service account over LDAPS/StartTLS
// with certificate validation and minimal search privileges.
NamingEnumeration<SearchResult> entries =
    serviceContext.search(
        baseDn, filter, new Object[] {username}, controls
    );

String userDn;
try {
    if (!entries.hasMore()) {
        throw new SecurityException("Invalid credentials");
    }
    SearchResult result = entries.next();
    if (entries.hasMore()) {
        throw new SecurityException("Ambiguous directory identity");
    }
    userDn = result.getNameInNamespace();
} finally {
    entries.close();
}
```

This snippet **illustrates only the search step**; the next step must still create a separate user bind with `userDn` and a **non-empty** password, closing the context after verification. `serviceContext` is a pre-configured `DirContext`, and `validatedUsername` comes from the parsing/runtime validation layer.

Methods across LDAP SDKs vary; when a library provides a **filter builder** or equality filter API, use that API whenever possible. Manually escaping when using JNDI filter arguments can cause **double escaping**, corrupting valid usernames. Explicitly determine which layer owns escaping.

## 7. Passwords Must Never Be Placed in Search Filters

A dangerous anti-pattern is looking up accounts via a filter containing both username and password:

```text
DO NOT DO THIS:
  (&(uid=<username>)(userPassword=<password>))
```

This approach causes multiple issues: password fields may be inaccessible or stored hashed, comparisons diverge from directory authentication policies, secrets easily leak into filters/logs, and string concatenation expands the injection surface.

The **directory bind** (or directory-supported authentication mechanism) is where passwords are verified per policy. Remember:

- Never log, put in URL queries, or retain plaintext passwords.
- Establish a secure connection and verify the server before transmitting passwords.
- Reject empty passwords **before** binding. In LDAP, an "unauthenticated bind" may accept a DN with an empty password while **not authenticating** that identity; clients must never treat a successful response as a logged-in user.
- Distinguish "invalid credentials" from TLS/network/LDAP-unavailable errors **in internal logs**, while keeping external responses uniform to prevent account enumeration.
- Never use **service bind** success as proof that a user authenticated. The service bind only authenticates the application account used to look up users.

If enterprise policy requires MFA, lockout, or federated authentication, the login flow must integrate those mechanisms; a successful LDAP bind alone does not prove all mandatory controls were satisfied.

## 8. Look Up Exactly One Entry and Protect Identity Uniqueness

For authentication queries, **uniqueness** of the result matters just as much as filter escaping.

```text
0 entries  → account not found per policy
1 entry    → may proceed to attempt user bind
2+ entries → ambiguous config/identity, must reject
```

Never call `entries[0]` and ignore remaining results. In real directories, multiple OUs or domains can hold duplicate `uid` values; filters may lack sufficient object-class or scope constraints. Picking "the first record" relies on unstable ordering and can cause principal confusion.

Controls:

1. Define a **login attribute** and fixed base DN per policy (e.g., `uid`, `userPrincipalName`, or a directory-managed attribute).
2. Enforce uniqueness within the accepted scope; fix schema/processes if the directory permits duplicate names.
3. Explicitly define rules for case sensitivity, Unicode normalization, whitespace, and aliases; never interpret usernames by one standard while letting LDAP apply another untested.
4. Never let clients choose search base, search scope, filter attributes, or arbitrary OR/NOT operations.
5. Limit result counts and durations; handle `sizeLimitExceeded`/referrals per safe policy. **Never** treat a size-limit-truncated result as unique proof.
6. Verify valid account status per organizational policy: disabled/locked/expired flags, group conditions, password policies, and MFA requirements where applicable.

Special scenario: directories with aliases or referrals to other systems. If an application follows referrals automatically without control, it may send credentials or queries to servers outside the trusted list. Explicitly define allowed providers, referral policies, TLS, and valid domains; test target-switching edge cases as well.

## 9. Search Filters for Groups and Business Conditions

In enterprise systems, applications may need to filter users with `objectClass=person`, active status, or membership in a specific organization. Never let clients decide this logic:

```text
Server-defined filter template:
  (&
     (objectClass=person)
     (uid={login})
     (accountStatus=active)
  )
```

`{login}` above is an **illustrative** placeholder, not standard LDAP syntax; implementations must use filter builders/JNDI args or RFC 4515 escaping.

Never concatenate `(&(uid=` + username + `)(memberOf=` + clientRole + `))`. Doing so allows `clientRole` to break the filter or self-declare privileged groups.

When checking group membership from the directory:

- Use only results from an authenticated directory and map **only trusted configured groups** to application roles.
- Decide whether to traverse nested groups/referrals; each carries different semantics and costs.
- Check permissions per **action and object**, not merely whether a user belongs to a generic "admin" group.
- Group membership can change after session creation: define appropriate validity windows, revocation, and revalidation.
- Avoid placing client-supplied group DNs into filters or comparing against unnormalized group names.

**Authentication** and **authorization** remain distinct: a user bind may succeed, yet that principal may lack permission to use admin features or access another tenant's data.

## 10. Direct DN Bind: Avoid Building DNs from Raw Usernames

Some directories allow authenticating directly with a templated DN (e.g., `uid=<login>,ou=people,...`). While that avoids a service search, it introduces a **DN construction sink**:

```python
# UNSAFE: commas or DN characters can alter structure.
user_dn = "uid=" + username + ",ou=people,dc=example,dc=test"
```

If you must construct a DN:

1. Use your library's **RDN/DN builder** or RFC 4514 escaping—never a filter escaping function.
2. Fix the `uid` attribute name, OU, and domain components from trusted configuration.
3. Guarantee a one-to-one `username ↔ DN` mapping per policy. If the directory moves entries across OUs or uses aliases, searching for the actual DN is generally safer.
4. Reject empty passwords, verify TLS, and authenticate via the proper bind mechanism.
5. Keep authentication separate from authorization; never grant roles merely because a DN looks like `ou=admins`.

A username containing `(` needs special handling in filters, whereas commas, spaces, and `+` carry major meaning in DNs. **Using the wrong escape function** is a frequent error when trying to reuse one "sanitizeLDAP" routine in both places.

## 11. TLS, LDAP Bind, Pooling, and Service Account Privileges

LDAP authentication queries touch passwords directly; protecting transport and connection lifecycles is mandatory.

| Control | Why It Matters | Implementation Guidance |
| --- | --- | --- |
| LDAPS or StartTLS | Prevents transmitting credentials and directory data over insecure channels | Verify CA, hostname, TLS version; never disable checks |
| Least-privilege service account | Limits readable data and blast radius if credentials leak | Allow reading only attributes needed to look up users |
| Separate user bind | Avoids corrupting the service connection pool | Create/close user connections scoped per request |
| Reject empty passwords | Prevents mistaking unauthenticated binds for login | Validate at API boundary and before every bind |
| Strictly one entry result | Prevents wrong identity assignment | Count limit, uniqueness check, fail closed |
| Timeouts and search limits | Blocks directory query abuse | Search time/size limits, connection timeouts, and rate limits |
| Referral/alias policy | Prevents sending credentials or queries to untrusted targets | Restrict target directories and TLS; evaluate referrals |
| Safe audit logging | Investigates brute force, enumeration, and misconfigurations | Log events/outcomes; never log passwords, tokens, or sensitive filters |

When using StartTLS, the connection must complete the TLS handshake and verify the server **before performing a simple bind with a password**. With LDAPS, use matching URL/port and trust configurations. Never silently fall back to cleartext LDAP on TLS failure.

LDAP connections carry **bind identity** state. If a connection searches under a service account, rebinds as a user, and returns to a pool, the next request can execute with an unintended identity. Pool design must explicitly define creation, reuse, reset, and closure. For sensitive user binds, dedicated connections generally yield a clearer security model.

## 12. Error Responses and Preventing Account Enumeration

An authentication system can accidentally leak account existence via differences:

```text
404 "Username does not exist"
401 "Incorrect password"
403 "Account locked"
```

Distinct messages plus processing time differences can help outsiders enumerate user lists. To reduce risk:

- Return **consistent** authentication failure responses for not-found and wrong-password cases, aligned with UX and security policies.
- Log internal reasons using event codes, never credentials or raw passwords.
- Apply rate limiting, appropriate lockouts, and anomalous login alerts while avoiding mass-lockout DoS against directory accounts.
- Distinguish directory connection or TLS failures in internal monitoring; never "fail open" when LDAP is unavailable.
- Configure timeouts and controlled retries; never turn a single request into hundreds of LDAP queries.

Identical latency across all cases cannot be guaranteed solely by unifying an error message. Therefore evaluate timing side channels and rate-limiting policies too, rather than merely hiding error strings.

## 13. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "LDAP isn't SQL so it has no injection" | Filters and DNs still have control syntax | Filter builders/arguments; context-right DN builders |
| "Blocking single quotes is enough" | LDAP uses `*`, `(`, `)`, backslash, NUL | RFC 4515 escaping or dedicated APIs |
| "Filter escaping works for DNs too" | Filters and DNs have different grammars | Distinguish RFC 4515 and RFC 4514 |
| "Finding the user via search means login succeeded" | Finding an entry does not verify passwords | User bind or directory auth mechanism |
| "Bind returning success always proves user identity" | Empty passwords can trigger unauthenticated binds | Reject empty passwords; verify auth mode |
| "The first result is always the right user" | Filters can match multiple entries | Require uniqueness; fail closed |
| "A valid user bind grants admin privileges" | Authentication differs from authorization | Check role/group/scope per policy |
| "`X-Role` and `X-Tenant-Id` headers are trusted metadata" | Clients can forge headers | Derive identity/privileges from verified sources |
| "LDAP over an internal network doesn't need TLS" | Credentials can still be sniffed/MITMed | LDAPS/StartTLS with certificate validation |
| "A high-privilege service account keeps things simple" | Increases impact of credential leaks or injection | Least privilege and auditing |
| "Frontend validation makes the LDAP filter safe" | Requests can be sent directly; validation doesn't separate syntax | Runtime validation + proper filter APIs |
| "Data fetched from LDAP is always safe to render" | Directory attributes can still hold untrusted input | Sink-specific output encoding, e.g., DOM text |

## 14. Test Suite for LDAP Authentication Queries

Testing should only run against an **authorized test directory** with at least two accounts and targeted scenarios. Use dummy accounts, test passwords, and non-sensitive data.

| Scenario | Data / Behavior | Expected Result |
| --- | --- | --- |
| Valid user | Valid username + valid password | Search finds exact single DN; user bind succeeds |
| Wrong password | Existing username + wrong password | Rejected; no session issued |
| Empty password | `password=""` | Rejected before calling bind |
| Non-existent user | Unknown username | Rejected; does not leak existence in message |
| Wrong username type | JSON object, array, null | Rejected at parser/runtime validation |
| Literal asterisk | `username="*"` | Does not become presence filter `(uid=*)` |
| Filter characters | `(`, `)`, backslash, NUL | Escaped/rejected per contract; structure unchanged |
| Filter injection | `*)(|(uid=*))` | Does not broaden conditions; cannot log in via search match |
| Comma in name | `Smith, Jane` | Does not alter DN if using direct DN bind |
| Unicode | Accented username / valid Unicode string | Behavior matches normalization/charset policy; no double escaping |
| Multiple entries with same uid | Two entries under base DN | Rejects ambiguity; never picks first entry |
| Overly broad search | Long value or heavy pattern | Scope, time, and result limits enforced |
| Referral | Entry points to another LDAP server | Never sends credentials to out-of-policy servers |
| Invalid TLS | Untrusted certificate / hostname mismatch | Never sends password; no cleartext fallback |
| Service account failure | Service bind fails | Never treated as user authenticated; handled as error |
| Insufficient group rights | User bind succeeds yet lacks group membership | Login/feature blocked per policy |
| Different tenant | Tenant A user tries accessing Tenant B | Never granted Tenant B scope |
| Session/pool | Login A then B on reused connection | Neither identity nor privileges leak from A to B |
| Brute force | Repeated failed requests | Rate limit / audit / alert triggers per policy |
| Logging | Request containing credentials | Passwords and secrets never appear in logs |

### How to Verify Filter Safety

Tests at the repository/search layer can assert:

```text
Server-decided filter logic:
  AND(objectClass=person, uid=assertionValue)

Input:
  username = "*)(|(uid=*))"

Expectation:
  uid value is encoded as literal; filter AST remains
  an AND with the exact two original conditions.
```

If using JNDI filter arguments, tests must confirm the API escapes values itself. If using `ldap3`'s `escape_filter_chars`, verify special characters are encoded exactly once. **Do not rely solely on logged strings**: combine integration tests with a sample directory to verify matched DN count, password bind, and final permissions.

Account enumeration and timing tests should run in an authorized environment with appropriate rate limiting to avoid impacting real accounts.

## 15. Case Study Exercise: LDAP-Integrated Login Endpoint

An application exposes `POST /login`, receiving:

```json
{
  "username": "*)(|(uid=*))",
  "password": ""
}
```

Current code (pseudocode) behaves as follows:

```python
username = body["username"]
password = body["password"]

ldap_filter = "(&(objectClass=person)(uid=" + username + "))"
users = ldap.search("ou=people,dc=example,dc=test", ldap_filter)

if users:
    user = users[0]
    if ldap.bind(user.dn, password):
        create_session(user.uid, role=user.role)
```

**Task:** identify the vulnerabilities, propose a remediation flow, and list at least five test cases.

**Suggested Solution:**

1. `username` is concatenated into the filter and can alter LDAP conditions. Use a filter builder / JNDI argument or RFC 4515 escaping when inserting into the assertion value position.
2. Empty `password` is not rejected; some directories allow unauthenticated binds. Validate non-empty password and proper types **before** binding.
3. Checking only `if users` and taking `users[0]` as identity is insufficient: bound the search, require **exactly one entry**, and fail closed on duplicates and search errors.
4. Service bind must run over verified TLS using an account with minimal search privileges. User bind must use a separate connection rather than mutating a shared pool's identity.
5. `user.role` must not be blindly trusted if group/role mapping is unverified. After authentication, enforce roles, group membership, tenant scope, and account policy.
6. Never let clients choose `base DN`, attribute names, or filter operators; all fixed conditions belong to server code.
7. Return a generic login error for invalid username/password, log by event code without leaking raw passwords, and enforce rate limits/alerts without failing open when the directory is unavailable.
8. Tests: empty password; literal `*`; filter-altering payload; username with `(`/`)`/backslash; two entries with duplicate `uid`; invalid TLS; valid user bind lacking group; and session/pool isolation between two principals.

Conceptual remediated flow:

```text
parse body -> validate username/password
    -> verified service bind over TLS
    -> search with filter value encoding
    -> require exactly one unique DN
    -> user bind with non-empty password on separate connection
    -> account/group/tenant authorization
    -> issue scoped session
```

**Never treat finding a DN as concluding a successful login.** Authentication completes only when the user bind is verified and relevant account policy requirements are met.

## Takeaway

**LDAP authentication queries must keep filter/DN syntax separate from client-supplied data.** For searches, use filter builders, argument binding, or RFC 4515 assertion-value escaping; for DNs, use RFC 4514 RDN/DN APIs. Look up accounts with a least-privilege service account and require a unique result, then execute a user bind with a **non-empty password** over verified TLS. Never place passwords inside filters, never arbitrarily pick the first entry, and never treat a successful user bind as granting permission to every feature. Combine API-boundary validation, group/tenant policies, connection management, secret-free logging, rate limiting, and testing to defend against both **LDAP injection** and **login privilege escalation**.
