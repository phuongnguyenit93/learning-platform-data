# Administrative Bind DN with Search Permissions in Spring LDAP

To authenticate users with LDAP, an application often has to **find the user's exact entry** before attempting a bind with the password they entered. To locate the entry, the application must open an LDAP connection using an identity with **search** permission on the corresponding directory subtree. This identity is commonly called a **bind DN**, **search account**, **service account**, or in some documentation an **admin bind DN**.

For example, an employee logs in with `uid=lan`, but their actual DN is `uid=lan,ou=people,dc=example,dc=org`. The Spring LDAP application can use a technical account `cn=svc-ldap-reader,ou=system,dc=example,dc=org` to look up the DN, and then perform a separate **user bind** using Lan's DN and the password Lan entered.

The word "administrative" in the phrase *administrative bind DN* **does not necessarily mean a directory-wide administrator account**. A dedicated account with **minimal search permissions** is a far better choice for production applications. This lesson belongs to the **Authentication** chapter of **SPRING_LDAP** and covers distinguishing bind identities, configuring `ContextSource` / `LdapTemplate`, granting search permissions, securing connections, and handling common cases.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **bind DN** and **bind password** when an LDAP client connects to a server.
2. Distinguish **service/admin bind** used for searching from **user bind** used to authenticate end users.
3. Understand how search permissions depend on ACLs, search base, scope, filter, and schema.
4. Configure Spring Boot/Spring LDAP so a service account performs searches via `LdapTemplate`.
5. Design a *search-then-bind* flow without granting unnecessary administrative privileges or mistaking search results for a successful login.
6. Verify connections, permissions, TLS, and common errors using command-line tools and tests.

## 1. What is a Bind DN?

In LDAP, a **Distinguished Name (DN)** identifies an entry by its location in the directory tree. Some illustrative DNs:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=system
    └── cn=svc-ldap-reader
~~~

When written in full:

~~~text
uid=lan,ou=people,dc=example,dc=org
cn=svc-ldap-reader,ou=system,dc=example,dc=org
~~~

**Bind** is the operation that establishes an authenticated identity on an LDAP connection. With **simple bind**, the client sends an identifier (usually a DN, or a login name accepted by the server) and a password. Once accepted by the server, LDAP operations on that connection/context are governed by the bound identity.

Three concepts to keep separate:

| Concept | Meaning | Example |
|---|---|---|
| **Bind DN** | Identity the LDAP client uses when authenticating the connection | `cn=svc-ldap-reader,ou=system,dc=example,dc=org` |
| **Bind password** | Password for the identity above; not the end user's password | Secret of `svc-ldap-reader` |
| **Base DN** | Starting point for searching or operating in the directory; **not a login identity** | `dc=example,dc=org` |

An account whose DN contains `cn=admin` does not automatically possess administrative rights; **actual permissions are determined by the server and ACL configuration**. Conversely, an ordinary-looking account name can still hold overly broad rights if ACLs are misconfigured.

## 2. Why Does the Application Need a Bind DN with Search Permissions?

The application typically receives only a `username` or email when a user logs in, whereas LDAP operations need the entry's actual DN.

Example:

~~~text
Username entered by user:    lan
Search filter:               (&(objectClass=inetOrgPerson)(uid=lan))
Search base:                 ou=people,dc=example,dc=org
Found DN:                    uid=lan,ou=people,dc=example,dc=org
~~~

To execute a search, the LDAP server needs to know **who is asking** and what that identity is allowed to see. In many enterprise systems, anonymous search is disabled or restricted; the backend must bind with a technical account permitted to look up the necessary entries and attributes.

**Finding the DN** only answers the question "which entry is this?" It **does not answer** "does the person logging in know the right password?" That second question is resolved only when the application verifies credentials, typically via **user bind**.

### 2.1. Common Identity Types

| Bind Identity | What is it used for? | Recommended Permissions |
|---|---|---|
| **Anonymous bind** | Searching without an account, if the server permits | Only suitable for intentionally public data; usually insufficient for enterprise account lookups |
| **Search/service bind** | Finding DNs and attributes needed for the login flow | Minimal read/search rights on permitted OUs and attributes |
| **Administrator bind** | Managing schema, entries, ACLs, or privileged operations | Reserved strictly for authorized operations tasks; avoid putting these credentials in login apps |
| **User bind** | Authenticating the end user with their own password | Permissions per the user's identity and LDAP policy |

In test environments, you may see configurations using `cn=admin,dc=example,dc=org` for convenience. However, production deployments should create a **dedicated search account**, such as `cn=svc-ldap-reader,ou=system,dc=example,dc=org`, with tightly scoped permissions.

### 2.2. Search Permission Does Not Equal Admin Permission

An account can:

- Be permitted to search entries under `ou=people` and read a few attributes such as `uid`, `cn`, and `mail`.
- Be denied access to read password attributes and other sensitive information.
- Have no rights to create, modify, delete, or rename entries.
- Have no rights to modify ACLs, schemas, or LDAP server settings.
- Have no rights to search outside approved OUs.

This is the **least privilege** model: the backend can only perform what is genuinely required to serve the authentication flow.

## 3. Search with Service Bind and Authentication with User Bind

Suppose the backend needs to let employees enter `uid` and a password.

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Spring LDAP Backend
    participant LDAP as LDAP server
    U->>App: Send uid=lan and password over HTTPS
    App->>LDAP: TLS connection, bind with service DN
    LDAP-->>App: Service bind succeeded
    App->>LDAP: Search uid=lan in ou=people
    LDAP-->>App: Matching user DN
    App->>LDAP: Separate user bind with Lan's DN and password
    alt User bind valid
        LDAP-->>App: Bind succeeded
        App->>App: Check policies and authorization
        App-->>U: Log in via application session mechanism
    else User bind rejected
        LDAP-->>App: Authentication failed
        App-->>U: Login failed message
    end
~~~

Analysis:

1. **Backend → LDAP:** establish a trusted connection to the server using LDAPS or StartTLS.
2. **Service bind:** authenticate with the technical account that has search rights.
3. **LDAP search:** locate the user entry using a safely escaped filter. The filter structure is controlled on the backend; user input is placed only in the **value** position.
4. **Identity check:** ensure the username maps to exactly one user per directory policy, avoiding duplicate `uid` conflicts across multiple OUs.
5. **User bind:** attempt authentication using the **user's password**, not the service account's password.
6. **Authorization and session:** after a successful bind, the application must still enforce account conditions, groups/roles, sessions, or tokens per its policies.

**The two binds serve different purposes.** A successful service bind only proves the backend is allowed to look up entries; a successful user bind is what proves LDAP accepted the logging-in user's credentials. Search results also do not automatically create an HTTP session or JWT.

### 3.1. Case Outcome Table

| Service Bind Result | Search Result | User Bind Result | Conclusion |
|---|---|---|---|
| Succeeded | Exactly one entry | Succeeded | User authenticated by LDAP; proceed to check app permissions |
| Succeeded | Exactly one entry | Failed | User not authenticated |
| Succeeded | No entry | Not executed | Cannot identify an identity to authenticate |
| Succeeded | Multiple entries with same name | Do not pick arbitrarily | Ambiguous identity; reject and fix naming rules |
| Failed | Cannot search | Not executed | Service account connection/configuration/credential error |
| Succeeded | Search permission error | Not executed | Check ACLs and search scope; do not assume wrong user password |

## 4. Configuring Bind DN in Spring Boot and Spring LDAP

In Spring LDAP, **`ContextSource`** is responsible for creating LDAP connection contexts, while **`LdapTemplate`** provides methods for operating on the directory. When configuring Spring Boot via `spring.ldap`, the application can declare technical account details for search operations.

### 4.1. `application.yml` Configuration

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Example environment variable values:

~~~text
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BIND_DN=cn=svc-ldap-reader,ou=system,dc=example,dc=org
LDAP_BIND_PASSWORD=<secret issued and stored securely>
~~~

Meaning:

| Property | Function | Notes |
|---|---|---|
| `spring.ldap.urls` | URL of one or more LDAP endpoints | Example uses LDAPS; server certificate verification is required |
| `spring.ldap.base` | Common base DN for the LDAP context | `dc=example,dc=org` is not the service account's DN |
| `spring.ldap.username` | Identity used for default `ContextSource` connections/operations | Usually the service account's full DN or a server-accepted bind name |
| `spring.ldap.password` | Credential matching the account above | Store in environment variables or a secret manager; never commit to repository |

This example assumes the application has Spring LDAP installed and appropriate auto-configuration to inject `LdapTemplate`. Property names apply to Spring Boot with Spring LDAP support; if creating `ContextSource` manually, configure equivalents via the API of your version.

Do not confuse `spring.ldap.username` with the end user's username submitted from a login form. This static configuration is the **backend's identity for searching**, while user credentials are passed separately during the authentication step.

> **Security note:** Never put real passwords into documentation, shared examples, repositories, or logs. When rotating the service account secret, update the backend and secret manager in sync per your rotation procedure to prevent system-wide bind failures.

### 4.2. Spring LDAP Example Searching with a Technical Account

This code uses `LdapTemplate` and `LdapQueryBuilder` to look up accounts by `uid`. The entries and schema below are illustrative only.

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class LdapUserLookupService {

    private final LdapTemplate ldapTemplate;

    public LdapUserLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUsernames(String username) {
        if (username == null || username.isBlank()
                || username.length() > 128) {
            return List.of();
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        attrs.get("uid").get().toString()
        );
    }
}
~~~

**Explanation:**

1. Because `spring.ldap.base=dc=example,dc=org`, `base("ou=people")` searches only under `ou=people,dc=example,dc=org`.
2. `searchScope(SearchScope.SUBTREE)` includes the base entry and child OUs. If users only reside directly under one OU, consider a narrower scope.
3. `attributes("uid")` reduces returned data. Attributes used in the filter still require search permission under server ACLs.
4. `where(...).is(username)` keeps `username` as a **literal value escaped according to LDAP filter syntax**. Never concatenate `username` into `"(uid=" + username + ")"`.
5. In this illustrative configuration, `ldapTemplate.search(...)` uses contexts created by `ContextSource` with the service account credentials. Search permissions are enforced by the LDAP server; Spring LDAP cannot bypass ACLs.
6. `List<String>` is only a list of matching `uid`s, **not a logged-in state**. A real authentication flow requires a unique-identity policy and a subsequent user bind step.

Entries lacking `uid`, using a different schema, or placed in another OU require matching queries. Do not broaden the search scope to the entire directory just "to make it find results."

### 4.3. Continuing with `LdapTemplate.authenticate(...)`

After properly designing the search base, schema, and service account privileges, you can use the search + bind authentication API:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class LdapLoginService {
    private final LdapTemplate ldapTemplate;

    public LdapLoginService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean authenticate(String username, String password) {
        if (username == null || username.isBlank()
                || username.length() > 128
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

In `authenticate(...)`, `LdapTemplate` uses the query to locate a candidate identity and then verifies credentials via user bind. The application **neither replaces `spring.ldap.password` with the end user's password**, nor uses the service password to declare the user logged in.

This is a minimal service example without Spring Security integration, rate limiting, session management, account policies, or duplicate-identity guards. For production applications, those controls must be enforced in the authentication/authorization design and directory data layer.

## 5. Designing ACLs So the Bind DN Has Search-Only Permissions

**ACLs (Access Control Lists)** or equivalent access rules determine which entries/attributes the service account can see. ACL syntax differs across **OpenLDAP**, **Active Directory**, and other LDAP servers; therefore, no single ACL snippet applies verbatim across every environment.

Suppose an organization wants the backend to find users by `uid` while strictly forbidding directory modifications:

| Resource / Operation | Desired Permission for `svc-ldap-reader` | Reason |
|---|---|---|
| Search under `ou=people,dc=example,dc=org` | Allowed, scoped strictly to login subtree | Identify user entry |
| Search/evaluate `uid`, `objectClass` | Allowed per server ACL | Needed for filter matching |
| Read `uid` or a few required fields | Limited read access | Obtain identifier for processing |
| Read `userPassword` or password hashes | Denied | Unnecessary for search + bind flow |
| Read other sensitive attributes | Denied, unless explicitly approved | Reduce data exposure surface |
| Add/modify/delete/rename entries | Denied | Authentication is not account management |
| Modify ACLs/schema/LDAP config | Denied | Prevent privilege escalation |
| Search OUs outside scope | Denied or only upon explicit need | Prevent accessing unrelated data |

Some servers distinguish **discover/traverse**, **search**, **compare**, **read**, and DN/attribute visibility rights. Hence, searches can fail even when the account binds successfully. Inspect the specific **entry, attribute, parent-branch, and anonymous ACL policies** on the system in use.

### 5.1. An Account Binds Successfully but Cannot Find Users

Suppose you bind with `svc-ldap-reader` and the server returns success. Then searching `(&(objectClass=inetOrgPerson)(uid=lan))` returns zero results. Possible causes include:

- Lan's entry is not under the chosen base DN or scope.
- The server denies access to view entries/attributes needed by the filter.
- The filter uses an attribute that does not exist or mismatches the schema.
- `uid` is not the login identifier used on this server.
- No matching entry actually exists in the data.

Because some servers intentionally **hide entries lacking access permissions**, "no results" alone cannot reliably distinguish "entry does not exist" from "not permitted to see it." Diagnose via ACL configuration and authorized test accounts rather than granting admin privileges to the backend.

### 5.2. Should You Use a Full-Privilege Admin Bind DN?

An admin account may be useful when standing up a test environment or performing authorized maintenance, but using it for daily login flows carries risks:

1. If credentials leak, an attacker can perform actions far beyond looking up users.
2. A programming bug could modify/delete entries or expose sensitive attributes.
3. Sharing admin credentials across systems complicates auditing and rotation.
4. It is hard to prove compliance with the principle of least privilege.

**Recommended practice:** create a dedicated technical account per application or group of applications with identical access scopes; grant minimal search/read rights, store secrets in a secret vault, and schedule credential rotation.

## 6. Verifying Bind DN and Search with Command-Line Tools

Before debugging Spring code, you can verify LDAP connectivity and ACLs using OpenLDAP tools on a host with server access. The commands below are for **authorized test environments**.

### 6.1. Verify Service Bind

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-ldap-reader,ou=system,dc=example,dc=org" \
  -W
~~~

Where:

- `-x` uses simple authentication.
- `-H` specifies the LDAP URL, here LDAPS.
- `-D` is the bind DN of the service account.
- `-W` prompts for the password interactively, keeping the password out of shell history.

If successful, `ldapwhoami` typically returns the authenticated identity, for example:

~~~text
dn:cn=svc-ldap-reader,ou=system,dc=example,dc=org
~~~

This result only verifies **service bind**; it does not confirm the account has search permissions.

### 6.2. Test Search Under the Permitted Subtree

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-ldap-reader,ou=system,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn
~~~

Expected output in the example:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Lan Tran
~~~

If `ldapwhoami` succeeds but `ldapsearch` fails to return the entry, review base DN, scope, filter, and ACLs. When comparing against the Spring app, use the exact same service DN, base DN, filter, and connection environment; configuration differences can produce different results.

These shell commands illustrate a fixed filter for a test account. **Do not copy raw user-input concatenation into filter strings in application code.** For request data, use an escaping query builder or filter builder.

### 6.3. Verify Least-Privilege Boundaries

Operators should verify that the service account:

- Finds only approved entries inside `ou=people`.
- Cannot read password attributes or restricted attributes.
- Cannot run `add`, `modify`, or `delete` on user entries.
- Cannot query unrelated subtrees without a business justification.

Write/modification permission tests must run in a **test directory** with restorable data—never run destructive tests against production.

## 7. Secure Connections, Secrets, and Pooling

The service account's bind password is a centralized high-value secret. If leaked, an attacker can exploit all search and other privileges granted by its ACLs. Therefore, apply these measures together:

### 7.1. Protecting Data in Transit

| Link | Appropriate Mechanism | Goal |
|---|---|---|
| Browser → Spring Backend | HTTPS | Protect user's username/password |
| Spring Backend → LDAP | LDAPS or LDAP + StartTLS | Protect service password, user password, and directory data |

LDAPS typically uses `ldaps://...:636`; StartTLS typically upgrades a connection from `ldap://...:389` before sending credentials. Never send simple bind passwords over an unencrypted connection. The application must **verify the certificate chain and hostname** against a trusted truststore; never disable certificate validation to work around configuration issues.

When using StartTLS, `ContextSource` configuration must perform the security upgrade before binding. Exact API details depend on the Spring LDAP/JNDI version. If pooling is enabled, verify compatibility with StartTLS and how connection identities are managed.

### 7.2. Storing and Rotating Credentials

- Place the service account password in a secret manager or managed environment variable.
- Never write passwords into source code, logs, traces, error messages, or URL parameters.
- Separate accounts and privileges across development, staging, and production.
- Establish a rotation workflow so the app and server share updated credentials seamlessly during changes.
- Monitor abnormal service bind history, failed logins, and out-of-scope queries.

### 7.3. Do Not Mix Identities Across Connections

In a search + bind flow, connections/contexts used for the service account and end users must follow clean lifecycles. Never let a user-bound context be **reused as the service account context**, or vice versa. Enabling JNDI/Spring LDAP pooling requires configuring identity awareness and context handling; never assume every pool is safe for every bind pattern.

## 8. Error Handling and Diagnostics

It is crucial to distinguish service account failures from end-user credential errors.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `invalidCredentials (49)` on service bind | Wrong service DN/password, expired/locked account, or server rule | Verify secret, account state, and directory configuration |
| Service bind succeeds, search returns 0 entries | Wrong base/scope/filter, ACL hides entry, or entry absent | Check search scope/schema/ACL using test data |
| `insufficientAccessRights (50)` on search | Missing permission on entry/attribute/search subtree | Adjust minimal ACLs per business requirements |
| `noSuchObject (32)` | Base DN or queried DN does not exist | Check tree structure and base DN |
| Search returns multiple entries | Non-unique `uid` or overly broad scope | Enforce uniqueness policy; avoid picking the first entry |
| Timeout or LDAP unresponsive | Network, DNS, overloaded server, or timeout config | Monitor infrastructure and tune query limits |
| TLS handshake failed | Wrong certificate, truststore, hostname, or protocol | Fix TLS; never downgrade to plaintext |
| Service search succeeds but user bind fails | Wrong user password or LDAP policy rejection | Return generic login failure; log technical details safely |
| Empty user password | Some implementations permit unauthenticated/anonymous simple bind | Reject empty passwords **before sending bind** |

Common LDAP result codes like `32`, `49`, and `50` help guide diagnostics, but are not guaranteed to uniquely pinpoint the cause on every server. Some servers provide additional diagnostic messages; internal logs may record sufficient error codes/types, but must never record passwords or sensitive data.

To prevent **username enumeration**, the login API should return a neutral response whether the username does not exist or the password is wrong. However, monitor infrastructure errors on service bind/search separately from user authentication failures, so a widespread LDAP outage is not masked behind a generic `false` result.

## 9. Practice Scenario

Assume the test LDAP directory has:

~~~text
Service DN:
  cn=svc-ldap-reader,ou=system,dc=example,dc=org

Allowed search base:
  ou=people,dc=example,dc=org

User DN:
  uid=lan,ou=people,dc=example,dc=org
~~~

The `svc-ldap-reader` account has permission to search `uid`, `cn`, and `objectClass` under `ou=people`, with no rights to read passwords or modify entries.

**Step 1 — Connection:** configure LDAPS, truststore, service DN, and secret in Spring Boot.

**Step 2 — Service bind:** run `ldapwhoami` to confirm the technical account can authenticate against the LDAP server.

**Step 3 — Search:** run `ldapsearch` with the same DN, `(uid=lan)` filter, and search base as the application; verify it returns the exact entry.

**Step 4 — Spring LDAP:** call `LdapUserLookupService.findUsernames("lan")`; confirm search uses the service account's `ContextSource`. Test a username containing `*` to verify it does not turn into a wildcard.

**Step 5 — User bind:** call `LdapLoginService.authenticate(...)` with right and wrong passwords. Check the return values and confirm the service account credential configuration remains untouched.

**Step 6 — Least privilege:** confirm the service account cannot read/modify out-of-bounds entries, and test timeouts and TLS failures in a controlled test environment.

### 9.1. Test Matrix

| Case | Expected Result |
|---|---|
| Valid service DN and password | Technical account bind succeeds |
| Wrong service password | Service bind fails; no search executed |
| Service bind succeeds but lacks `uid` search permission | Search fails to return needed data; permission error or invisible entry per server behavior |
| Base DN excludes user | No entry found, even though user exists elsewhere |
| Filter with `uid=lan` and valid permissions | Finds exact entry per matching rule/schema |
| User's username is `*` | Filter builder treats `*` as literal data, does not expand to `(uid=*)` |
| Multiple entries share username in search scope | Ambiguous identity detected; does not automatically pick a DN |
| Correct user password | User bind accepted by LDAP per server policy |
| Wrong or empty user password | Rejected; empty password blocked by app before bind |
| Service bind succeeds but user bind fails | **Login does not succeed** |
| User bind succeeds but user lacks role | Authorization denies protected feature |
| Service account tries to read `userPassword` or modify entry | Denied by ACL under least-privilege model |
| Invalid LDAP certificate | TLS connection fails safely |

### 9.2. Self-Check Questions

1. Why doesn't a successful service bind prove the end user logged in validly?
2. How does `spring.ldap.base` differ from `spring.ldap.username`?
3. Does an account with DN `cn=admin,...` automatically hold all LDAP privileges? What determines permissions?
4. Why should production use a least-privilege search account instead of a directory-wide administrator account?
5. If service bind succeeds but search returns no entries, which components should you inspect?
6. When the backend performs a user bind, should it overwrite `spring.ldap.password` with the end user's password?
7. Why must both the service account password and the end user's password be protected by TLS on the backend → LDAP leg?

**Hints:** (1) Service bind only authenticates the backend; user bind verifies user credentials. (2) `base` is the search root, `username` is the bind identity. (3) No; server ACLs/policies determine permissions. (4) Reduces blast radius if the secret or app code is compromised. (5) Base DN, scope, filter, schema, ACLs, and actual data. (6) No; the two identities have separate lifecycles. (7) Both are credentials that must never travel in plaintext or risk eavesdropping.

## Conclusion

**A bind DN with search permissions** is the Spring LDAP backend identity used to look up account entries in the directory. It may be called an "admin bind" in documentation, but real applications should use a **dedicated service account with only the necessary search/read permissions**. Using `ContextSource` and `LdapTemplate`, the application performs a service bind to resolve the exact DN and then a user bind to verify the password. A secure design must restrict ACLs, base DN, scope, and attributes, protect credentials with TLS, manage connections with proper identity separation, and distinguish service search errors from user login failures.
