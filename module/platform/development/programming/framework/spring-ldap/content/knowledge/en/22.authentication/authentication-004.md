# Password compare and how it differs from bind in Spring LDAP

When an application authenticates users via LDAP, two concepts that are easily confused are **password compare** and **LDAP bind** (establishing an authenticated identity for a connection session). Both can involve passwords, but they **do not share the same semantics**, do not always enforce the same server policies, and do not produce the same authentication state.

Suppose an employee logs in with `uid=lan`. The application must decide whether to accept the entered password. The standard approach is **user bind**: sending Lan's DN and password so the LDAP server authenticates directly. Another approach in some systems is using the **LDAP Compare** operation to check an attribute value, or reading the password hash and verifying it in the application. Those password-compare approaches are only viable when policy, schema, and the server support them; a comparison result should not be assumed to equal a successful LDAP login.

This lesson belongs to the **Authentication** chapter of **Spring LDAP** and focuses on choosing the right mechanism, calling the appropriate APIs, recognizing the limits of attribute comparison, protecting passwords, and safely testing the application.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between LDAP `Compare`, application-side password comparison, and `Bind`.
- Explain why `compareTrue` **does not create an LDAP session bound to the user's identity**.
- Describe how schema, matching rules, ACLs, and password storage affect the ability to compare `userPassword`.
- Use `LdapTemplate.compare(...)` for attribute comparisons and `LdapTemplate.authenticate(...)` for bind-based authentication.
- Choose the right option in Spring LDAP and understand where `BindAuthenticator` / `PasswordComparisonAuthenticator` fit in Spring Security LDAP.
- Distinguish mismatched comparisons, access permission errors, TLS errors, and infrastructure errors during testing.

## 1. Three Easily Confused Operations

### 1.1. LDAP Bind: Proving Identity

**Bind** is the LDAP protocol operation used to authenticate and establish an identity for a session on a connection. With **simple bind**, the client presents an identifying credential (usually a DN) and a password; the server decides whether to accept or reject them.

Example DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

When a user bind succeeds, subsequent LDAP operations on that same authenticated context are subject to access controls for that identity. When a bind fails, the application must not consider the user authenticated. The server may enforce password policies, account status, or login restrictions; exact rules vary by product and configuration.

**Bind does not automatically create an HTTP session or JWT for a web application.** Spring Security or the application's security layer must still perform the necessary session-issuance and authorization steps.

### 1.2. LDAP Compare: Asking the Server About an Attribute Value

LDAP provides the **Compare** operation described in RFC 4511. The client sends the server:

1. **The DN of the entry** to check.
2. **The attribute name** to compare.
3. **The assertion value**: the value to test against.

The server compares according to the attribute's rules and returns a dedicated result such as `compareTrue` or `compareFalse`. If permissions are missing, the entry is not found, or the comparison cannot be evaluated, the server returns an appropriate LDAP error.

For example, the service account wants to check whether Lan's `employeeType` equals `internal`:

~~~text
CompareRequest
  entry:     uid=lan,ou=people,dc=example,dc=org
  attribute: employeeType
  value:     internal
~~~

This is a check of **an entry's attribute**, not a login as Lan's account. If the service account is bound with DN `cn=svc-reader,...`, then after `compareTrue` that session **is still the service account's session**.

### 1.3. Application-Side Password Comparison

Another form of "password compare" is:

1. The application searches for the entry using a read-privileged account.
2. Reads the attribute storing the saved password value, typically a hash string.
3. Uses a matching verification algorithm to check the password supplied by the user.

For instance, the data may be stored as a salted one-way hash; to verify it, the application must use the **exact** algorithm, format, parameters, and storage policy. Arbitrarily comparing two plaintext strings or hashes is not equivalent to LDAP authentication. Many directory services **disallow reading** the password attribute; Active Directory likewise does not expose `unicodePwd` as a normal readable attribute for application-side authentication.

Reading and matching hashes in the application increases responsibility for protecting secrets, attribute access permissions, and staying compatible with directory password policies. You should not pick this approach merely because calling a string comparison function in Java looks easy.

## 2. Comparison Table: Bind, LDAP Compare, and Local Password Check

| Criterion | User bind | LDAP Compare | Application-side matching |
|---|---|---|---|
| Primary meaning | Authenticates identity on an LDAP connection | Checks an attribute value on an entry | Checks password data read by the application |
| Typical inputs | User DN and password | DN, attribute, assertion value | Stored hash value, entered password |
| Where the check runs | LDAP server | LDAP server | Application |
| LDAP session identity afterward | Becomes the user's identity if bind succeeds | Retains the identity of the connection sending Compare | Retains the identity of the connection used for search |
| Needs to read password value from LDAP? | No | Not necessarily; server receives assertion value | Yes, and requires read permission |
| Depends on password read/compare ACL? | Follows bind permissions and policies | May require `compare` permission and attribute config | Requires attribute read permission and compatible hashing |
| Compatible with hashed passwords? | Typically handled natively by the server for its storage format | Not guaranteed; depends on how server implements compare on password attributes | Only if application understands the hash format and algorithm |
| Can treat as "user is bound"? | Yes, if bind succeeds under the proper identity | No | No |
| Common usage | Login authentication | Checking attributes supported by ACL/schema | Some legacy systems or custom-designed mechanisms |

**Most important takeaway:** `compareTrue` does not mean LDAP has authenticated the session with the user's identity; it only says the server accepted the attribute comparison **under the identity already on the connection**.

## 3. How Does Password Compare Work in LDAP?

### 3.1. Normal Compare Evaluates Matching Rules

LDAP stores attributes according to a schema and uses **matching rules** to define how comparisons work. For example, comparing a name attribute may follow case-sensitive or case-insensitive rules; comparing a binary attribute may require an exact byte match.

In this example:

~~~text
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
employeeType: internal
~~~

A `Compare(employeeType, "internal")` request can return `compareTrue` if access rights and schema permit. This is an appropriate use of Compare to illustrate the protocol because it involves no secrets.

### 3.2. Comparing `userPassword` Is Not Equivalent to Bind by Default

Some systems store `userPassword` in a non-plaintext format, such as a hashed string with an algorithm prefix like `{SSHA}...`. Keep in mind:

- In principle, LDAP Compare requires **matching the attribute value**. If the server applies a byte/literal matching rule to the hashed value, sending a plaintext password in a Compare request **cannot automatically equal** the stored hash.
- Some servers or authentication mechanisms may implement special handling for password checks. Comparing against `userPassword` may be permitted, forbidden, or have product/configuration-dependent behavior. **You must verify the documentation and actual behavior of the directory in use.**
- ACLs may allow user bind while **disallowing** the service account from comparing or reading `userPassword`. This is a normal policy to limit secret exposure; do not escalate privileges just to make Compare work.
- The server may enforce account status, password expiration, or lockout policies on **bind** differently from an attribute compare. Thus, Compare returning true does not always prove the user is allowed to log in.
- In some directory systems (especially those with proprietary credential handling such as Active Directory), simple compare/password-read operations are not an appropriate authentication path.

When you need to authenticate users against passwords managed by LDAP, **user bind is the foundational, clearer, and more compatible choice**.

### 3.3. Why Should You Avoid Reading `userPassword` for Comparison?

Fetching passwords or hashes to the backend has consequences:

1. An overly privileged service account could expose credentials for many users.
2. Hashes might accidentally end up in logs, traces, caches, or error responses, enabling offline attacks.
3. The application must keep up with server changes in hashing algorithms, salts, work factors, and formats.
4. Checking only the hash can bypass account lockout, expiration, forced password change, and other server policies.
5. It fails in environments where the server forbids reading or disclosing password attributes.

Even if an application can read an LDAP hash, it must never return it to the browser or use `equals` between a plaintext string and a hash. If architecture mandates application-side hash verification, it requires dedicated design and review of security, storage, and operations; that is not the default of Spring LDAP bind authentication.

## 4. Execution Flows of Both Approaches

### 4.1. Search Then User Bind

When the user only enters a username (without knowing their DN), the application can search for the entry and then perform a user bind:

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Spring application
    participant Dir as LDAP server
    U->>App: Username and password over HTTPS
    App->>Dir: Bind with service account
    Dir-->>App: Service account authenticated
    App->>Dir: Search (uid=lan) in ou=people
    Dir-->>App: User DN
    App->>Dir: User bind with DN and password
    alt Bind succeeds
        Dir-->>App: Success
        App-->>U: Proceed with application policies and login
    else Bind rejected
        Dir-->>App: Invalid credentials or policy error
        App-->>U: Login failed
    end
~~~

The DN lookup and the bind can happen on **different contexts/connections**. The application must ensure the context authenticated with the user's password is managed and closed/returned safely without polluting the service account identity or other requests.

### 4.2. Service Bind Then Compare Password Attribute

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Spring application
    participant Dir as LDAP server
    U->>App: Username and password over HTTPS
    App->>Dir: Bind with service account
    Dir-->>App: Service account authenticated
    App->>Dir: Search user DN
    Dir-->>App: User DN
    App->>Dir: Compare DN + password attribute + assertion
    Dir-->>App: compareTrue / compareFalse / LDAP error
    Note over App,Dir: LDAP context still carries the service account identity
    App-->>U: Process according to configured policy
~~~

The second flow is only viable if the server actually permits and supports the desired password comparison mechanism. The application must not treat a successful Compare as proof that **bind** policies and user session state have been applied.

## 5. Spring LDAP: Distinguishing `compare(...)` and `authenticate(...)`

### 5.1. Illustrative Connection Configuration

To work with LDAP, Spring Boot can configure `ContextSource` via `spring.ldap` properties. Example:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=system,dc=example,dc=org
    password: ${LDAP_READER_PASSWORD}
~~~

In this example, the application declares the Spring LDAP dependency compatible with its Spring Boot version; `LdapTemplate` is configured to connect to LDAP. The credentials in configuration belong to the **service account**, used only for permitted lookup/comparison operations. The password must come from a secret manager or environment variables, never hard-coded in source code.

### 5.2. Using `LdapTemplate.compare(...)` to Check an Attribute

The following example shows Compare working properly on a **non-password** business attribute:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryAttributeService {
    private final LdapTemplate ldapTemplate;

    public DirectoryAttributeService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean isInternalEmployee() {
        // DN relative to spring.ldap.base (dc=example,dc=org).
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", "lan")
                .build();

        // Boolean result represents Compare on employeeType.
        return ldapTemplate.compare(
                relativeDn,
                "employeeType",
                "internal"
        );
    }
}
~~~

Here:

- `LdapNameBuilder` builds a syntactically valid DN; the example DN is relative to the configured base DN.
- `compare(...)` issues an attribute comparison request to the LDAP server on the active context. Lan's password is not involved in the call.
- `true` indicates the comparison condition matched, **not that Lan just logged in**.
- Other errors such as insufficient permissions, missing DN, or connection failure must be handled separately; do not turn every exception into `false` and call it "wrong password."

If you want to check account status via an attribute, you must know the exact schema and matching rule. Even `employeeType=internal` cannot replace a complete **authorization** system.

### 5.3. Using `LdapTemplate.authenticate(...)` for Password Authentication

To authenticate end users, Spring LDAP provides `authenticate(...)`, which executes a search-and-bind flow. Example:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLoginService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLoginService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean authenticate(String username, String password) {
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery userQuery = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        return ldapTemplate.authenticate(userQuery, password);
    }
}
~~~

**How to read this example:**

1. The application receives `username` and `password` over HTTPS and validates input; in particular, **reject empty passwords** to avoid accidentally accepting an anonymous/unauthenticated bind.
2. The query builder creates a safe equality filter; do not concatenate `username` directly into a filter string.
3. `base("ou=people")` restricts the search relative to `spring.ldap.base`; choose the right scope and ensure identifiers are **unique**.
4. `ldapTemplate.authenticate(...)` resolves the matching DN and uses the password for LDAP bind authentication. The boolean result reflects authentication, while service or TLS errors must be handled by the caller.
5. A `true` result does not automatically issue a session, JWT, or resource permissions; integrate with Spring Security or your application's authorization layer.

**Do not replace `authenticate(...)` with `compare(dn, "userPassword", password)` simply because the API signatures look similar.** Comparing `userPassword` only works in LDAP implementations that support and permit it, and it still lacks the connection/session semantics of bind.

### 5.4. Spring Security LDAP: Two Integration Paths

If the application uses Spring Security, two LDAP authenticator classes are commonly mentioned:

| Component | Idea | When to consider |
|---|---|---|
| `BindAuthenticator` | Resolves or derives the user's DN, then attempts a bind with the user's credentials | Suitable for standard LDAP account authentication |
| `PasswordComparisonAuthenticator` | Uses password comparison against directory-managed data/attributes | Only use when you know exact retrieval/compare rules, hashing algorithm, ACLs, and server limitations |

These are **Spring Security LDAP** components and should not be confused with Spring LDAP's `LdapTemplate`. Depending on the Spring Security version and configuration, the password comparison path may involve LDAP Compare and/or application-layer attribute matching. Consult the API and behavior for the **exact version in use**, rather than assuming every LDAP server allows reading/comparing passwords.

In standard cases, the bind approach aligns better with authentication policies enforced by the LDAP server and avoids granting the backend read access to password attributes.

## 6. Security and Authorization Differences

### 6.1. Whose Identity Is on the Connection?

Suppose the service account `cn=svc-reader,...` has search and Compare permissions. It sends `Compare(uid=lan, employeeType=internal)` and receives `compareTrue`.

**Valid conclusion:** The `employeeType` attribute of the matching entry matches the asserted value under the server's permissions and matching rules.

**Invalid conclusion:** "Lan's account bound successfully" or "all subsequent LDAP operations run under Lan's permissions."

When LDAP tasks must run **under the end user's privileges**, explicitly design a user-bound context and manage its lifecycle. Using a service account's context to run a comparison does not change that identity.

### 6.2. A Correct Password May Not Be Enough to Log In

A directory may enforce policies such as locked accounts, expired passwords, time-of-day login restrictions, or other authentication controls. Bind can pass through these rules, whereas an attribute comparison is not guaranteed to apply the same rule set.

Therefore, a plaintext or hash comparison might report a "match" while the application still has to reject the login session per LDAP or business policy. Never infer from `compareTrue` that all authentication policies have passed.

### 6.3. Authentication Is Not Authorization

Even when user bind succeeds, the application still must decide whether the user may view reports, modify data, or enter admin pages. You may need to query LDAP groups (for example `member`/`memberOf`, depending on schema), map roles, and enforce application policies.

In particular, comparing `employeeType=internal` or `accountStatus=active` is merely an **attribute condition**, not a substitute for an access-control model.

## 7. Common Errors and How to Handle Them

| Situation | Why does it happen? | Handling approach |
|---|---|---|
| User bind succeeds but Compare `userPassword` fails | Server does not support plaintext compare against hash, different ACL, or attribute policy | Use bind for authentication; do not relax ACLs just to force Compare to work |
| Compare returns `compareFalse` | Attribute does not match per server rules | Distinguish from insufficient permissions or connection errors |
| LDAP returns `insufficientAccessRights` | Account sending Compare lacks permission on entry/attribute | Check ACLs and design least privilege; do not switch to an admin account |
| `noSuchObject` | DN does not exist or lies outside permitted subtree | Check base DN, resolved DN, and entry lifecycle |
| Empty password but bind does not fail as expected | Some servers have anonymous/unauthenticated simple bind mode | Reject empty passwords in the application before calling LDAP |
| Correct password but login rejected | Locked/expired account or other server policy | Inspect error code and log technical details appropriately; keep external response neutral |
| User not found | Search filter, base, or scope mismatch | Check schema and search scope; do not leak account existence |
| Two entries match the same username | Ambiguous identity within search scope | Enforce uniqueness or reject safely; do not pick the first entry |
| SSL handshake error | Wrong truststore, hostname, certificate, or TLS config | Fix trust configuration; do not disable TLS verification |
| Timeout/connection refused | LDAP server or network unavailable | Handle as infrastructure error; do not log as "wrong password" |

When using application-layer APIs, LDAP exceptions may be translated into Spring's own exception hierarchy. Avoid a single `catch (Exception) { return false; }` block for all errors, as it hides infrastructure failures and makes operations troubleshooting harder.

## 8. Secure Implementation Rules

1. **Prefer user bind for logins.** It is the natural way for the server to verify user credentials under its configured authentication mechanism.
2. **Do not use password compare to bypass LDAP policies.** If the server forbids reading `userPassword` or running Compare on it, respect that design.
3. **Protect the transport:** use LDAPS or StartTLS and verify the LDAP server certificate **before transmitting passwords**. HTTPS between browser and app does not replace TLS between backend and LDAP.
4. **Store secrets in a secret manager or environment variables;** never hard-code them in real config files, logs, URLs, or command-line arguments that could be persisted.
5. **Restrict service account permissions.** Grant minimal search/compare rights for business attributes; avoid granting password read/compare privileges without explicit design and approval.
6. **Escape LDAP filters and DNs according to context.** Use `LdapQueryBuilder` to find DNs and `LdapNameBuilder` to construct DNs; never concatenate user input directly into filters or DNs.
7. **Verify uniqueness and search scope.** A username must identify exactly one entry within the valid scope; duplicate entries must be handled as ambiguous.
8. **Never store passwords or hashes in logs or caches.** When observability is needed, log event category, correlation ID, and sufficient technical status.
9. **Control brute force and authorization:** rate-limit authentication attempts, monitor login failures, and still check resource permissions after bind.
10. **Manage connections/contexts safely.** Never share a user-bound context across requests or mix it into the service connection pool; pooling configuration must respect identity and security policies.

## 9. Practice and Testing

### 9.1. Practice Scenario

Example environment:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=system
    └── cn=svc-reader
~~~

The `svc-reader` account has permission to search `uid` and compare a test attribute such as `employeeType`, but has no permission to read employee passwords. The LDAP connection uses TLS with certificate verification.

**Step 1 — Search.** Use `LdapQueryBuilder` to find `uid=lan` and verify the search scope returns the expected DN.

**Step 2 — Compare attribute.** Use `LdapTemplate.compare(...)` with `employeeType=internal`. Verify it returns `true` when matching and `false` when not matching. Confirm the context still uses the service account.

**Step 3 — User bind.** Call `LdapTemplate.authenticate(...)` with `uid=lan` and correct/incorrect passwords. Contrast the bind result with the attribute Compare step.

**Step 4 — Error cases.** Test an account lacking compare permission, a non-existent DN, an empty password, and a TLS error. Observe results and technical logs without recording credentials.

### 9.2. Expected Results Matrix

| Test | Expected Result |
|---|---|
| Compare `employeeType=internal` on matching entry | `true` if ACL/schema permits; connection identity stays unchanged |
| Compare `employeeType=external` on entry with `internal` | `false` if comparison is valid and values differ |
| Compare without permission | Permission-related LDAP error; not treated as "wrong password" |
| User bind with correct password | Succeeds per server policy |
| User bind with wrong password | Authentication fails |
| User bind with empty password | Rejected by application before sending |
| Search username containing `*` or parentheses | Filter preserves literal values without becoming a wildcard or altering conditions |
| Two DNs in search scope match username | Rejects ambiguous case without picking the first element |
| Disable `userPassword` read permission while allowing bind | Bind login continues to work normally |
| Server stores password hash without plaintext Compare support | Do not force comparison; authenticate via bind |
| Invalid TLS | Safely aborts connection without falling back to plaintext |
| Bind succeeds but lacks application privileges | Authentication succeeds, authorization denies feature |

### 9.3. Self-Check Questions

1. If `ldapTemplate.compare(dn, "employeeType", "internal")` returns `true`, does the connection's identity change to the user's DN?
2. Why is `compareTrue` on a password attribute not always equivalent to a successful user bind?
3. If `userPassword` is stored as a hash, why can't you simply send plaintext to LDAP Compare and expect a match?
4. When should you use `LdapTemplate.authenticate(...)` instead of `LdapTemplate.compare(...)`?
5. The service account is not allowed to read `userPassword`. Should you grant it read access so the app can compare passwords itself? Why or why not?
6. Why must empty passwords and LDAP connection errors be handled differently from wrong passwords?
7. After a user authenticates successfully via bind, which step decides whether the employee can access the admin page?

**Answer hints:** (1) No; Compare keeps the identity of the sending context. (2) Compare is an attribute check with its own ACLs and matching rules; it neither creates a user-bound session nor guarantees the same bind policies apply. (3) A hash does not equal plaintext unless the server has special support. (4) When you need LDAP to authenticate user credentials via bind. (5) No; restrict access to password data and prefer bind. (6) Anonymous binds and infrastructure failures have different meanings from invalid credentials. (7) Application / Spring Security authorization.

## Conclusion

In Spring LDAP, **password compare** can refer either to sending an LDAP Compare on an attribute or verifying password data inside the application; both fundamentally differ from **LDAP user bind**. `LdapTemplate.compare(...)` suits attribute checks supported by schema and ACLs, whereas `LdapTemplate.authenticate(...)` is the clear API for authenticating credentials via DN lookup and bind. When building an Authentication system, favor mechanisms officially supported by the LDAP server, secure transport with TLS, minimize read access to credential data, and keep authorization independent of bind results.
