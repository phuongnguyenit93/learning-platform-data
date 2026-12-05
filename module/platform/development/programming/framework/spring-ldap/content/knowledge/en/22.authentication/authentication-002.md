# User DN pattern and searching for DN before binding in Spring LDAP

When users log in to an LDAP-backed application, they usually enter a **username** and **password**, such as `lan` and a secret password. However, the LDAP server authenticates based on an appropriate **authentication identity**, which in many configurations is the **DN of the entry**, for example `uid=lan,ou=people,dc=example,dc=org`. The application's task is: **given a username, determine the right LDAP identity to attempt a bind**.

In Spring LDAP, there are two common strategies:

1. **User DN pattern**: construct the DN from the username using a known pattern, when all accounts reside in predictable locations.
2. **Search DN then bind**: use a connection with search privileges to look up the entry by an identifying attribute, retrieve the actual DN, and then attempt to bind using the user's own password.

Both strategies can use LDAP **simple bind over a secure TLS connection**, but they differ in assumptions about DIT structure, search permissions, number of requests, and handling accounts across multiple OUs. This lesson belongs to the **Authentication** chapter of the **Spring LDAP** module and focuses on strategy selection, `LdapTemplate`/`ContextSource` APIs, security controls, and testing.

After this lesson, you will be able to:

- Distinguish **username**, **DN**, **service bind**, and **user bind**.
- Choose User DN pattern when account locations are fixed, or search DN before binding when locations vary.
- Build DNs with `LdapNameBuilder` and LDAP filters with `LdapQueryBuilder` using context-appropriate escaping.
- Use `LdapTemplate.authenticate(...)` for common search-and-bind flows.
- Organize a custom **search → verify a single unique DN → bind** flow when uniqueness or business-state controls are required.
- Avoid critical pitfalls with **empty passwords**, LDAP filter injection, anonymous/unauthenticated binds, insecure TLS, and logging secrets.
- Distinguish account not found, wrong password, LDAP server error, locked account, and application authorization failure.

## 1. Username, DN, and bind are three different concepts

Suppose the directory contains the following entries:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=hanoi
│   │   └── uid=lan
│   └── ou=danang
│       └── uid=binh
└── ou=service
    └── uid=app-reader
```

Information entered by the user:

```text
username: lan
password: [secret]
```

Actual DN of the user:

```text
uid=lan,ou=hanoi,ou=people,dc=example,dc=org
```

Distinction:

| Concept | Example | Role |
| --- | --- | --- |
| Username | `lan` | Identifier provided by the user to the application |
| LDAP attribute used for search | `uid=lan` | Condition to locate the matching entry in the directory |
| User DN | `uid=lan,ou=hanoi,ou=people,dc=example,dc=org` | Specific LDAP identity of the entry used for bind attempt |
| Service bind DN | `uid=app-reader,ou=service,dc=example,dc=org` | Application identity used when lookup is needed before authentication |
| User password | Password entered by the user | Credential sent during authentication, not data for manual comparison |
| Authentication | LDAP server accepts or rejects the bind | Verifies the credential of an identity |
| Authorization | What the user is allowed to do after logging in | Decided by the application, groups, roles, ACLs, and appropriate policies |

**Not every LDAP directory uses `uid` as the RDN.** Some systems use `cn`, multiple OU levels, or a login identity mechanism other than DN—such as UPN in Active Directory. Therefore, the `username` value **cannot automatically be treated as a DN**.

### Authentication bind is not entry-creation bind

In LDAP, a *BindRequest* is the operation to authenticate a client. In Spring LDAP/JNDI, there are also `LdapTemplate.bind(...)`/`Context.bind(...)` used for **creating entries**. These are two different meanings of the word *bind*.

In this lesson, "binding with a password" means **opening/authenticating a context using a user's identity**, not calling `ldapTemplate.bind(entry)` to create an account.

## 2. Two Authentication Flows

### Flow A — Construct DN from a pattern

The application knows all users reside directly under `ou=people`:

```text
username = lan
       │
       ▼
DN pattern: uid={0},ou=people,dc=example,dc=org
       │
       ▼
Actual DN: uid=lan,ou=people,dc=example,dc=org
       │
       ▼
Attempt LDAP bind with DN and user password
       │
       ├─ server accepts → authentication succeeds
       └─ server rejects → authentication fails
```

Advantage: no prior search is needed and no read account is required just to determine the DN. Disadvantage: if an entry is moved into another OU, the old pattern will point to the wrong DN.

### Flow B — Search for DN first, then attempt bind

The application does not know which OU the account is in:

```text
username = lan
       │
       ▼
Service context searches under ou=people
filter: (uid=lan)
       │
       ▼
Find entry and retrieve actual DN
uid=lan,ou=hanoi,ou=people,dc=example,dc=org
       │
       ▼
Close/complete search context
       │
       ▼
Attempt user bind with found DN and user password
       │
       ├─ server accepts → authentication succeeds
       └─ server rejects → authentication fails
```

Key point: **A successful search does not mean authentication succeeded.** Finding `uid=lan` only proves that the entry can be located under the search connection's permissions; **the password is only verified when the server processes the bind**.

### Comparing the Two Strategies

| Criterion | User DN pattern | Search DN before bind |
| --- | --- | --- |
| Predictable DN from username? | Required | Not required |
| Typical LDAP operations | One authentication bind | Search then authentication bind |
| Read identity needed to find DN? | Not necessarily | Usually yes, unless server allows safe and permitted anonymous search |
| Users spread across multiple OUs? | Hard to maintain with a single pattern | Suitable when search base covers the relevant OUs |
| Entry moved/renamed? | Pattern may no longer match | Search can find new DN if filter attribute still matches |
| Risk of duplicate `uid` in scope | Pattern targets one specific DN | Requires rules to handle multiple entries |
| Dependency on search ACL/index | Lower | Yes |
| Diagnostics | Incorrect DN, bind rejected, TLS | Additional search errors, read permissions, referrals, size/time limits |
| When to choose | Fixed DIT, reliable naming rules | Flexible hierarchical DIT or username does not determine location |

**Neither strategy is universally better.** Choose based on the actual LDAP structure and policies, not just which one takes fewer lines of Java.

## 3. When Is User DN Pattern Appropriate?

A **DN pattern** is a formula for building a DN from a username. For example:

```text
uid={0},ou=people,dc=example,dc=org
```

Where `{0}` represents a format-validated or safely represented username.

If `username = "lan"`:

```text
uid=lan,ou=people,dc=example,dc=org
```

A pattern makes sense when:

- All entries in the target account group reside under the same fixed OU.
- The attribute used in the RDN (for example, `uid`) is the username value entered by the user.
- There is no mechanism moving entries across multiple OUs that changes their location.
- Login identities follow a uniform rule confirmed by the directory administrator.
- The application needs a direct bind flow rather than listing/searching users.

### Cases Where DN Pattern Easily Fails

Suppose the actual entry is:

```text
uid=lan,ou=hanoi,ou=people,dc=example,dc=org
```

But the application uses:

```text
uid={0},ou=people,dc=example,dc=org
```

Constructed result:

```text
uid=lan,ou=people,dc=example,dc=org
```

This is a **different DN**. Even Lan's correct password will not make the wrong DN succeed. Depending on the server and identity resolution mechanism, the bind will normally fail.

Similarly, if the RDN uses `cn=Lan Nguyen` and `uid=lan` is merely a data attribute, the pattern `uid={0},...` will not match the real DN.

## 4. Building a DN Pattern Safely with `LdapNameBuilder`

In Spring LDAP, use `LdapNameBuilder` instead of substituting `{0}` inside an uncontrolled DN string.

For example, assume `uid` is only allowed to contain letters, digits, dots, underscores, or hyphens, from 1 to 64 characters. This is **only an example application username policy**, not a mandatory rule of every LDAP server.

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

public final class UserDnFactory {
    private UserDnFactory() {
    }

    public static Name absoluteUserDn(String username) {
        if (username == null
                || !username.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid username according to application policy");
        }

        return LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", username)
                .build();
    }
}
```

Example:

```java
Name userDn = UserDnFactory.absoluteUserDn("lan");

// uid=lan,ou=people,dc=example,dc=org
System.out.println(userDn);
```

**Why use a builder?**

LDAP DNs have their own grammar: commas, plus signs, backslashes, equal signs, or spaces in special positions may need escaping. Concatenating `"uid=" + username + ",ou=people"` can produce an unintended DN if the data contains special characters. The builder constructs RDNs from attribute types and values in a structured way.

**Two points not to confuse:**

1. `LdapNameBuilder` protects **DN/RDN syntax**; it is not a business-rule validation mechanism for usernames. You need both input policy checks and safe DN construction.
2. DN escaping is **different from** LDAP filter escaping. Do not use `Rdn.escapeValue(...)` to manually build a filter such as `(uid=...)`.

### Relative DN vs. Absolute DN

If `LdapContextSource` configures a base of `dc=example,dc=org`, `LdapTemplate.search(...)` operations typically use a **relative DN**:

```text
ou=people
```

Meanwhile, a **bind identity** passed directly to `ContextSource.getContext(principal, credentials)` typically requires a **full** bind identity, for example:

```text
uid=lan,ou=people,dc=example,dc=org
```

Check the API contract of the method being used: the **DN used as a search base** and the **principal used for authentication** do not necessarily follow the same base rules. Do not append `dc=example,dc=org` twice.

## 5. Direct Bind Using `ContextSource.getContext(...)`

Spring LDAP provides the `ContextSource` interface to supply LDAP contexts. When authenticating directly against a known DN, you can request a context with the **user's principal and password**.

Illustrative example with a `ContextSource` properly configured for LDAPS/StartTLS:

```java
import javax.naming.Name;
import javax.naming.directory.DirContext;

import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class PatternBindAuthenticator {
    private final ContextSource contextSource;

    public PatternBindAuthenticator(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean authenticate(String username, String password) {
        if (password == null || password.isEmpty()) {
            return false;
        }

        Name principal = UserDnFactory.absoluteUserDn(username);

        DirContext userContext = null;
        try {
            // Open context with the user's identity/password.
            userContext = contextSource.getContext(
                    principal.toString(), password);

            // Server accepted the bind and context was created successfully.
            return true;
        } catch (AuthenticationException badCredentials) {
            // Public response does not distinguish wrong username vs. wrong password.
            return false;
        } finally {
            LdapUtils.closeContext(userContext);
        }
    }
}
```

**Why not call `ldapTemplate.bind(...)`?** Because `LdapTemplate.bind(...)` is for entry-creation operations, whereas `ContextSource.getContext(principal, credentials)` requests opening a context under the specified identity.

### Checking for Empty Passwords Is Mandatory

This is a critical LDAP pitfall. In some configurations, a request carrying a DN with an empty credential may be processed under LDAP's **unauthenticated authentication** mechanism, or trigger anonymous/bind behavior contrary to application expectations. If the code only checks "context opened" without blocking empty passwords, there is a risk of treating a **non-password-authenticated** case as a successful login.

Therefore, **reject `null` and empty password strings before calling bind**:

```java
if (password == null || password.isEmpty()) {
    return false;
}
```

Do not use `password.trim()` or `password.isBlank()` to transform the password before attempting a bind. Whitespace can be a valid character in a real password; a policy may reject a specific input, but **must never silently modify the password entered by the user**.

### Distinguishing Authentication Errors from Infrastructure Errors

`AuthenticationException` generally indicates an authentication failure from the LDAP provider/server. However, servers may enforce account lockout, expiration, or custom policies, requiring inspection of the LDAP result and server documentation for accurate classification.

**Do not catch every `Exception` and return `false`.** Disconnections, timeouts, DNS, TLS errors, or unavailable servers must be reported/logged as **authentication service errors**, not "wrong password." The application can show a generic message externally to avoid leaking information, while internal observability must distinguish the root cause.

### `DirContext` Must Be Closed

`DirContext` does not implement `AutoCloseable`, so try-with-resources cannot be used directly as with `InputStream`. `LdapUtils.closeContext(...)` in a `finally` block ensures the context is closed after the bind attempt, even when an error occurs.

In web applications, do not keep a context bound with a user's password for arbitrary reuse across requests or sessions. Context lifecycle, connection pooling, and permissions for executing LDAP operations must be designed separately.

## 6. Search DN First Then Bind: When Entry Locations Are Not Fixed

Suppose the application has three branches:

```text
ou=people,dc=example,dc=org
├── ou=hanoi
│   └── uid=lan
├── ou=danang
│   └── uid=binh
└── ou=saigon
    └── uid=chi
```

`uid=lan` has the full DN:

```text
uid=lan,ou=hanoi,ou=people,dc=example,dc=org
```

Instead of guessing the OU, the application can search for the entry by `(uid=lan)` under `ou=people` with a scope covering child levels, and then attempt to bind using the discovered DN.

The complete flow consists of:

1. **Validate username/password at the application layer**; in particular, reject empty passwords.
2. **Search using a context with read permission** (usually a least-privilege service account).
3. **Check result count**: zero entries, exactly one entry, or multiple entries.
4. **Verify DN**: belongs to the expected naming context and allowed branch.
5. **Open a context with the user's DN and entered password**, over a secure connection.
6. **Close the context and return the result**, without writing passwords or sensitive DNs to public logs.

### Why Use a Service Account to Search?

Before authentication, the application does not yet have a successfully bound user context. If the directory disallows anonymous search—a sound security configuration—the application needs a **service identity** granted permission **only to read the attributes and entries needed to resolve the DN**.

The service account must never be used to "authenticate on behalf of" the user. Search runs with the service account's permissions, while password verification must use **user bind** (or another server-supported authentication mechanism trusted by the system).

**Do not compare passwords directly against the `userPassword` attribute via LDAP search.** That attribute may store hashed values, lack read permissions, or follow custom policies. For simple bind, let the server handle authentication.

## 7. Using `LdapTemplate.authenticate(...)` for Common Search-and-Bind

Spring LDAP provides `authenticate` overloads on `LdapTemplate` to describe searching for an entry by LDAP filter and authenticating with the user's password.

Example using `LdapQueryBuilder`:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class SearchBindAuthenticator {
    private final LdapTemplate ldapTemplate;

    public SearchBindAuthenticator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean authenticate(String username, String password) {
        if (username == null || username.trim().isEmpty()) {
            return false;
        }
        if (password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("uid").is(username);

        return ldapTemplate.authenticate(query, password);
    }
}
```

Assuming `ContextSource` has base `dc=example,dc=org`, the query uses the relative base `ou=people`. `LdapQueryBuilder` expresses the `uid` condition with the input value escaped properly for **LDAP filter syntax**.

Conceptually, `LdapTemplate.authenticate(query, password)` runs the logic to locate a candidate and verify credentials with LDAP. Details of handling multiple entries, callbacks, and exception translation depend on the overload and Spring LDAP version, so **do not assume** this concise method automatically satisfies *fail closed on duplicate UID* or every application-specific account policy.

### Questions to Answer Before Using the Concise API

- Does the search base cover all permitted OUs accurately?
- Is `uid` managed uniquely within that scope?
- Is the filter selective and sufficiently indexed for use in the login flow?
- Is the service account allowed to search without having overly broad privileges?
- When the server rejects a bind due to account lockout, expiration, or missing privileges, how will the application handle it?
- Is there a requirement to check custom status attributes like `accountStatus`, LDAP groups, or MFA after authentication succeeds?
- Does the system need to distinguish **not found / duplicate identity / wrong password / infrastructure error** in internal logs?

If strict control over **candidate DN uniqueness** is needed, use an explicit search flow before binding as shown in the next section.

## 8. Implementing Search → Single Unique DN → Bind Yourself

The following example intentionally separates responsibilities:

- `LdapTemplate` uses the search context (service identity).
- `ContextSource.getContext(...)` uses the user principal and password.
- Search returns the entry's `Name`, without loading full profile attributes.
- Authenticates only when **exactly one** entry is found.
- Rejects empty passwords and does not treat network errors as wrong passwords.

### Illustrative Java Code

```java
import java.util.List;

import javax.naming.Name;
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.directory.DirContext;

import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapUtils;

public final class StrictSearchBindAuthenticator {
    private static final String LDAP_BASE_DN = "dc=example,dc=org";

    private final LdapTemplate ldapTemplate;
    private final ContextSource contextSource;

    public StrictSearchBindAuthenticator(
            LdapTemplate ldapTemplate,
            ContextSource contextSource) {
        this.ldapTemplate = ldapTemplate;
        this.contextSource = contextSource;
    }

    public boolean authenticate(String username, String password) {
        if (username == null || username.trim().isEmpty()
                || password == null || password.isEmpty()) {
            return false;
        }

        // 1. Find exact entry by uid using service context.
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("uid").is(username);

        List<Name> candidates = ldapTemplate.search(
                query,
                (ContextMapper<Name>) context ->
                        ((DirContextOperations) context).getDn());

        // 2. Do not arbitrarily pick the first entry.
        if (candidates.size() != 1) {
            return false;
        }

        // 3. Combine relative DN with ContextSource base exactly once.
        String absoluteDn = toAbsoluteDn(candidates.get(0));

        // 4. Attempt bind using actual identity and user password.
        DirContext userContext = null;
        try {
            userContext = contextSource.getContext(absoluteDn, password);
            return true;
        } catch (AuthenticationException invalidCredentials) {
            return false;
        } finally {
            LdapUtils.closeContext(userContext);
        }
    }

    private static String toAbsoluteDn(Name relativeDn) {
        try {
            Name fullDn = new LdapName(LDAP_BASE_DN);
            fullDn.addAll(relativeDn);
            return fullDn.toString();
        } catch (InvalidNameException ex) {
            throw new IllegalArgumentException(
                    "Invalid LDAP DN", ex);
        }
    }
}
```

Explanation:

1. `LdapTemplate.search(...)` performs a search with an escaped filter value under `ou=people`.
2. `ContextMapper` retrieves the DN of the found entry via `DirContextOperations.getDn()`. This example **assumes the returned DN is relative to the `ContextSource` base**; when using a different provider or mapping, confirm the DN representation and do not prepend/append the base twice.
3. `candidates.size() != 1` rejects both zero matching entries **and** multiple matching entries. This is a *fail closed* policy when `uid` is not guaranteed unique.
4. `new LdapName(LDAP_BASE_DN)` and `addAll(relativeDn)` combine two DNs structurally, avoiding string concatenation or breaking RDN escaping.
5. `getContext(absoluteDn, password)` is the actual step that authenticates using the user's credentials.
6. `AuthenticationException` is handled as an authentication failure; other service, network, or TLS errors continue propagating to the operational/classification layer.
7. `LdapUtils.closeContext(...)` ensures the user context is closed in all cases.

**Limitations of the example:** The code does not yet implement timeouts, search limits, referral handling, or concurrent DN changes. A search may return incomplete data due to ACLs or size/time limits, and an entry's name could change between search and bind. For production deployments, ensure search results are treated as complete, constrain scopes reasonably, monitor errors, and apply safe retry policies.

### Understanding Returned DNs Correctly

Within the same application, you may have:

```text
ContextSource base:
dc=example,dc=org

Relative DN from mapper:
uid=lan,ou=hanoi,ou=people

Absolute User DN used for bind:
uid=lan,ou=hanoi,ou=people,dc=example,dc=org
```

Depending on the overload or API, the provider may return the DN in a different format. **Do not use `String.contains(...)` or unconditionally append `"," + base`** to guess the DN. When applying to a real system, test the returned name against an entry with a known DN.

### Why Shouldn't You Pick One Candidate and Bind Immediately?

If searching for `uid=lan` across two OUs returns:

```text
uid=lan,ou=employees,dc=example,dc=org
uid=lan,ou=partners,dc=example,dc=org
```

picking `results.get(0)` could map the user to the wrong account, especially when branches have different policies. An LDAP search generally **does not guarantee business-meaningful ordering**.

If the organization allows duplicate usernames, you must design a qualified login name or another distinguishing criterion (realm, tenant, namespace), then locate the exact DN within the validated scope. Never rely on search ordering luck.

## 9. Search Scope, Filters, and Identity Uniqueness

### Search Base and Scope Must Reflect DIT Structure

`ou=people` may contain users directly or inside child OUs. In a region-based tree:

```text
ou=people
├── ou=hanoi
│   └── uid=lan
└── ou=danang
    └── uid=binh
```

If a search uses only **ONELEVEL_SCOPE** from `ou=people`, it will miss `uid=lan` located deeper than one level. With the LDAP query builder, the search scope must match the structure—typically `SUBTREE_SCOPE` when searching across nested OUs.

Conversely, searching from `dc=example,dc=org` may be too broad, scanning groups or service accounts as well. A narrower base helps reduce load and restricts the range of identities permitted to authenticate.

### Accurate and Indexed Filters

Example equality filter:

```text
(uid=lan)
```

Some systems also require an object class:

```text
(&(objectClass=inetOrgPerson)(uid=lan))
```

These conditions should be built using `LdapQueryBuilder` or a filter builder—never concatenate `uid` from user input into a filter string.

Dangerous example:

```java
// DO NOT use raw string concatenation to build an LDAP filter.
String unsafe = "(uid=" + username + ")";
```

Input containing `*`, parentheses, backslashes, or NUL bytes can be interpreted as filter syntax, broadening or altering the search condition.

### Search Does Not Guarantee Uniqueness Unless Schema Enforces It

LDAP **DNs** are unique within a naming context, but an attribute like `uid` is not always unique across the entire DIT. The application needs policies:

- Choose the right OU/realm for the account type.
- Enforce username uniqueness within the login scope.
- If multiple candidates exist, reject or ask for a more specific identifier.
- Never reveal in the public interface which branches contain a username.

**Do not equate** "finding one entry right now" with "schema guarantees uniqueness forever." Many organizations must enforce uniqueness through provisioning workflows or directory-server-specific plugins/features.

## 10. LDAP Errors and Authentication Behaviors to Distinguish

### Common Error Categories

| Situation | Possible Symptom | How the Application Should Handle It |
| --- | --- | --- |
| Username invalid per policy | Cannot construct valid DN/filter | Reject input, do not send useless LDAP requests |
| Entry not found | Search returns 0 results | Return authentication failure with generic public message |
| Multiple entries share username | Search returns multiple DNs | Reject or require explicit realm; do not pick first element |
| Wrong password | LDAP bind returns authentication error, usually result code 49 | Return failure, do not log password |
| Empty password | May trigger anonymous/unauthenticated bind depending on server | Reject before calling LDAP |
| Account locked/expired | Server may return specific code or diagnostic message | Classify internally per server docs, protect public info |
| Search lacks permissions | Entry not visible or server denies search | Check service account ACLs, do not grant excessive privileges |
| LDAP unreachable | Timeout, DNS, connection failure | Report infrastructure incident, do not treat as wrong password |
| Invalid TLS | Trust chain/hostname/handshake failure | Stop authentication, fix certificate/trust config |
| DN changed between search and bind | Bind with old DN fails | Check concurrent rename/move, bounded retry if permitted |
| Incomplete search results | Size/time limit, referral, ACL | Do not pick DN arbitrarily; verify completeness before bind |
| App authenticated but lacks permissions | Authentication succeeds, authorization fails | Check groups/roles/ACLs separately, do not call it wrong password |

An authentication **failure** does not always stem from the same root cause. The API layer can return a generic message like "Unable to log in with the provided credentials," while internal logs/metrics should classify by cause **without exposing sensitive data**.

### Avoid Creating a Username Enumeration Oracle

If the UI says:

```text
User lan not found
Password for binh is incorrect
Account chi has been locked
```

an attacker can probe which accounts exist or have special states. Consider uniform failure messages for unauthenticated users, combined with rate limiting, backoff, MFA, auditing, and probing detection.

**Never log** user passwords, connection URLs containing credentials, authorization headers, or entire LDAP entries. When troubleshooting is needed, log only the request correlation ID, normalized error category, and minimal approved metadata.

## 11. TLS Connections and Service Account Identity

**Simple bind sends credentials inside the LDAP protocol**, so it must be protected when traversing untrusted networks. Use **LDAPS** (`ldaps://...:636`) or **StartTLS** properly configured, verifying the CA, certificate chain, and hostname.

Basic LDAPS configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapAuthenticationConfig {
    @Bean
    public LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();

        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");

        // Account used solely to SEARCH before user bind.
        source.setUserDn(System.getenv("LDAP_READER_DN"));
        source.setPassword(System.getenv("LDAP_READER_PASSWORD"));

        // Trust store/certificate validation is configured
        // appropriately at runtime; never disable TLS verification.
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Explanation:

- The `LdapContextSource` bean manages connection settings, base DN, and the service account used for searching.
- `LdapTemplate` is used for search and some Spring LDAP authentication mechanisms.
- When using `getContext(userDn, userPassword)`, the goal is to **attempt a bind with the user's identity**, not reuse the service account's password.
- Service account passwords must not be hard-coded; use secrets/environment variables or an appropriate secret manager.
- This example **does not** show complete trust store setup; ensure server certificates are verified according to your operational environment.

### StartTLS Is Not Plain `ldap://`

`ldap://` on port 389 **does not encrypt traffic by itself**. StartTLS is a request to upgrade the LDAP session to TLS before exchanging credentials. Never send a simple bind containing a password before StartTLS has been established and verified.

If the organization uses StartTLS instead of LDAPS, configure the StartTLS strategy and context lifecycle properly for Spring LDAP/JNDI and the server. Do not assume toggling a generic flag or changing a URL is enough if the application does not verify the handshake.

### Pooling and User Bind

Connection pooling reduces connection overhead for certain workloads, but authentication involves **distinct identities and credentials**. Never reuse a context bound as User A for User B, never allow a mutable LDAP context to be shared concurrently across multiple requests, and understand the pooling/connection-reuse behavior configured in the framework.

An easy-to-manage model is separating the **service context used for search** from **short-lived user contexts used for bind**, closing the user context as soon as authentication finishes.

## 12. Plain Spring LDAP vs. Spring Security LDAP

This lesson mainly uses Spring LDAP's `ContextSource` and `LdapTemplate`. In applications needing comprehensive security integration, **Spring Security LDAP** provides dedicated components for building authentication flows:

- Authentication based on a **user DN pattern** can use a list of patterns, such as `uid={0},ou=people`, with paths interpreted relatively or absolutely according to Spring Security configuration.
- Authentication based on **user search** resolves the DN using a base and filter, then performs bind authentication.
- Successful authentication is only one part of the system; Spring Security also manages authentication tokens, authorities, session/security context, and authorization.

Do not mix Spring Security LDAP APIs with `LdapTemplate.authenticate(...)` as if they shared the same interface. `spring-security-ldap` and `spring-ldap-core` versions must also be compatible. When using Spring Security, adopt the official authenticator/user search mechanisms rather than re-implementing all details manually in a controller.

### DN Pattern Under a Configured Base

An example pattern:

```text
uid={0},ou=people
```

is typically interpreted **relative to the base DN configured in the respective framework's context source**. Another example:

```text
uid={0},ou=people,dc=example,dc=org
```

is a full DN. Only use the form matching the contract of the component being configured. Appending the base twice can cause the application to always fail, even when the password is correct.

### Systems Not Using DN as Bind Username

In some systems like Active Directory, applications can also authenticate using a `userPrincipalName`-style principal or a server-specific mechanism. In such cases, a `uid`-based DN pattern may not apply, and the resolver/user search mechanism must follow domain policies.

Do not assume every LDAP directory has `uid`, that every username equals the RDN, or that every server behaves identically for disabled/locked accounts.

## 13. Designing a Secure Authentication Service

A real-world service should not just return a boolean at every layer; internally it needs **error classification** for operations and auditing, while external responses remain restrained to avoid leaking information.

Example of a general flow:

```mermaid
flowchart TD
    A[Receive username/password] --> B{Valid input and non-empty password?}
    B -- No --> X[Reject safely]
    B -- Yes --> C{Does DIT have a reliable DN pattern?}
    C -- Yes --> D[Build DN with LdapNameBuilder]
    C -- No --> E[Service search with safe filter]
    E --> F{Exactly one matching DN?}
    F -- No --> X
    F -- Yes --> G[Use candidate DN]
    D --> G
    G --> H[User bind over TLS connection]
    H --> I{Server accepts bind?}
    I -- No --> J[Classify auth failure / infrastructure error]
    I -- Yes --> K[Resolve identity and application permissions]
    K --> L[Login succeeds per policy]
```

Recommended separation of responsibilities:

| Layer | Responsibility |
| --- | --- |
| Controller/API | Receive requests over HTTPS, rate-limit, return appropriate messages |
| Input policy | Validate username, block empty passwords, never silently alter password |
| DN resolver | Construct DN from pattern **or** locate DN via search |
| LDAP bind authenticator | Send credentials safely to LDAP server and close context |
| Authorization | Check groups, roles, account status, MFA, and application policy |
| Audit/observability | Classify internal errors, log minimal metadata, monitor incidents |
| LDAP server | Decide whether bind succeeds based on credentials and server policy |

**Successful authentication does not guarantee access permission.** A user may bind with a valid password yet not belong to the group authorized for the application. Group and role checks must sit in the authorization layer or security framework; never assume anyone who can bind has all privileges.

## 14. Test Scenarios and Edge Cases

Prepare a test LDAP server without using real accounts or passwords. Sample entries:

```ldif
dn: uid=lan,ou=hanoi,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen

dn: uid=binh,ou=danang,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
```

This is simplified illustrative data; password setup mechanisms, additional object classes, and credential testing must follow the schema, configuration, and policies of the **test server**. Never put real passwords into lessons or shared LDIF files.

### Test Matrix

| Test Case | DN Pattern | Search DN Then Bind |
| --- | --- | --- |
| User in expected fixed OU, correct password | Succeeds if pattern is accurate | Succeeds when exact entry is found |
| User in a different child OU than pattern | Usually fails | Can succeed if search scope covers it |
| Wrong password | Bind rejects | Search may find entry, but bind rejects |
| Empty string password | **Must reject before bind** | **Must reject before search/bind** |
| Non-existent username | Builds DN, then bind fails | Search finds no entry |
| Two entries share `uid` across two OUs | Pattern targets one DN | Strict resolver must reject ambiguity |
| Username contains special characters | Builder/policy must handle safely | Filter builder must escape properly |
| Service account lacks read permission | Does not affect direct DN build if no search | May miss entry or search gets denied |
| LDAP server unreachable | Infrastructure error | Search or bind error; must classify |
| Invalid TLS certificate | Must abort | Must abort |
| User renamed/moved | Pattern may fail | Search can locate new DN if filter data still matches |
| User binds successfully but lacks app access | Authentication may succeed | Authentication may succeed; authorization still denies |

### Exercise A — Build DN from Pattern

With a `ContextSource` base of `dc=example,dc=org`, create a function to build DNs for users directly under `ou=people`. Use `LdapNameBuilder` and verify:

```text
Input:  lan
Output: uid=lan,ou=people,dc=example,dc=org
```

Test usernames containing commas or equal signs. Decide whether the application will **reject per policy** or **accept and escape properly**, without letting input be interpreted as a different DN.

### Exercise B — Search-Before-Bind

Create two OUs `ou=hanoi` and `ou=danang` in the test directory. Place a user entry under `ou=hanoi`, then:

1. Use `LdapQueryBuilder` to search for `uid` under `ou=people` with subtree scope.
2. Inspect the relative DN and absolute DN of the result.
3. Attempt a bind using the prepared user's correct password.
4. Repeat with a wrong password; demonstrate that search success **does not** mean the password is correct.
5. Test with an empty password and verify that **no user bind is performed**.

### Exercise C — Uniqueness Check

Create two entries with the same `uid` under two different OUs (only if the test server's schema/policies allow it). Run a search with a base covering both. Require the system to:

- Avoid automatically picking the first result.
- Log an ambiguous-identity error internally.
- Return a public response that does not reveal OU structure.
- Consider adding realm/tenant to the login identifier or enforcing uniqueness.

### Exercise D — Incident Handling

Simulate an unreachable LDAP server or an untrusted TLS certificate. Observe that the application **must not** display "wrong password" as though the server checked the password, and must not bypass TLS verification just to make it work.

## 15. Self-Check Questions

**Question 1.** What is a User DN pattern, and why can't it be used for every DIT?

**Answer:** It is a formula for constructing a DN from a username based on a known location, such as `uid={0},ou=people`. It is unsuitable when accounts reside across multiple OUs or when RDNs do not follow the same rule.

**Question 2.** Why does finding an entry with filter `(uid=lan)` not prove Lan logged in successfully?

**Answer:** Searching only finds data under the search connection's privileges. Lan's password must be verified via a bind or another authentication mechanism accepted by the server and application.

**Question 3.** How do service bind and user bind differ?

**Answer:** Service bind typically uses an application identity to search for permitted DNs/attributes; user bind uses the user's identity and credentials to verify the password.

**Question 4.** Should you send an empty password to the LDAP server and treat successful context creation as successful authentication?

**Answer:** No. Some servers/providers support anonymous/unauthenticated binds with empty credentials. Empty passwords must be rejected before sending an authentication request.

**Question 5.** Why use `LdapNameBuilder` to construct a DN, but `LdapQueryBuilder` to search for a username?

**Answer:** DNs/RDNs and LDAP search filters have different escaping rules. The builder must match the syntactic context and input data.

**Question 6.** If a search returns two entries with the same `uid`, is it safe to pick the first entry and attempt to bind?

**Answer:** No. Search results have no guaranteed business ordering. Ambiguous identities should be rejected or require an additional qualifying factor to pinpoint a single account.

**Question 7.** Is `LdapTemplate.bind(entry)` a password authentication API?

**Answer:** No. In Spring LDAP, `bind(entry)` belongs to entry-creation operations. Authentication uses `LdapTemplate.authenticate(...)` or credential binding via `ContextSource`/appropriate security mechanisms.

**Question 8.** If a user binds successfully, are they automatically permitted to access every feature in the application?

**Answer:** No. Binding verifies credentials; access rights must be checked separately against groups, roles, and application policies.

**Question 9.** When the LDAP server is unreachable, should you return "wrong password" or handle it as an incident?

**Answer:** It must be classified as an infrastructure error rather than assuming an incorrect password. Public messages may stay generic, but internal metrics/logs must record the true cause without exposing sensitive information.

**Question 10.** If the DN returned from search already includes `dc=example,dc=org`, should you append that base DN again before binding?

**Answer:** No. You must know whether the API returns a relative or absolute DN and apply the base **exactly once**; doubling it produces an invalid DN.

## Key Takeaways

**Use a User DN pattern when the username uniquely determines the exact DN; use search-before-bind when the application must look up the entry's real location before checking credentials.** With Spring LDAP, you can build DNs via `LdapNameBuilder` and authenticate via `ContextSource.getContext(...)`, or use `LdapTemplate.authenticate(LdapQuery, password)` for common search-then-bind flows. When strict uniqueness is required, implement **search → confirm exactly one DN → user bind** yourself.

Whichever approach you choose, **reject empty passwords**, use context-appropriate filter/DN builders, protect connections with verified TLS, distinguish authentication errors from server failures, manage context lifecycles properly, and never log passwords. Finally, **authentication does not equal authorization**: users who bind successfully must still pass the application's access policies.
