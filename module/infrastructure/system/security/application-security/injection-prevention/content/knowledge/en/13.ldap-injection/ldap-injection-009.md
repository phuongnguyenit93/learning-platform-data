# LDAP Error Handling: Safely Handling Errors So Directories Never Become a Security Weakness

## 1. Why Is LDAP Error Handling Part of Injection Prevention?

**LDAP** (*Lightweight Directory Access Protocol*) is a protocol for querying and managing directory information, commonly used to look up accounts, authenticate identities, query groups, and synchronize user profiles. In real systems, applications may send `Bind`, `Search`, `Compare`, or `Modify` requests to an LDAP directory such as Active Directory or OpenLDAP. Returned information includes success results, protocol errors, access-control errors, data errors, connection errors, and resource limits.

**LDAP error handling** is designing how to detect, classify, respond to, log, and recover from those errors. In the *Injection Prevention* module, this topic matters because untrusted input can be interpolated into an **LDAP search filter** or **Distinguished Name (DN)**, causing the directory to process it as syntax. If the application also handles errors inconsistently, an attacker can:

- Use errors and response timing to infer accounts, DNs, groups, or directory structure.
- Trigger filter errors, timeouts, or resource-limit exhaustion and then exploit **privilege-opening fallbacks**.
- Cause the application to treat **incomplete** search results as sufficient grounds to grant access.
- Learn internal details from raw error messages, diagnostic messages, or logs containing sensitive data.
- Trigger infinite retries, directory overload, or authentication-bypass mechanisms during LDAP outages.

**Central principle:** LDAP errors must never shift trust boundaries. User input must always be treated as data; authentication/authorization decisions must require explicit proof of success; infrastructure errors must be reported by category without **becoming a backdoor to grant privileges**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish *not found*, *invalid credentials*, *permission denied*, *syntax error*, and *directory temporarily unavailable*.
2. Understand LDAP result codes and client library exceptions without collapsing everything into a single response.
3. Prevent **LDAP injection** using filter escaping/parameterization and context-right DN handling combined with safe error handling.
4. Design login and group checks under the **fail closed** principle, without leaking accounts or granting privileges from incomplete results.
5. Apply timeouts, result limits, bounded retries, referral policies, and system observability.
6. Write tests verifying external responses as well as side effects, authentication behavior, and authorization.

## 2. Different Error Classes in an LDAP Request

Do not lump every error into "user does not exist" or "wrong password." An LDAP query can fail at multiple layers:

| Error Class | Examples | Meaning and Safe Response |
| --- | --- | --- |
| **Input contract** | `uid` too long, wrong type, contains out-of-contract chars | Reject before calling LDAP; do not try fixing values just to make the query run |
| **Filter/DN construction** | Filter with unbalanced parentheses or bad escaping; invalid DN | Treat as a coding/config bug when safe APIs are used; never send raw filter contents to clients |
| **Authentication** | Bind with wrong password, account unable to bind | Authentication failure; return a generic login message to prevent user enumeration |
| **Authorization** | Search account lacks permission to view entries/attributes or modify | Do not grant access; fix service account permissions to match actual needs |
| **Lookup semantics** | Search returns 0 entries, multiple entries, missing required attributes | Classify per contract; multiple matches must never arbitrarily pick the first match |
| **Transport/TLS** | DNS, network timeout, TLS/certificate error, connection drop | Infrastructure dependency failure; never fall back to weaker authentication |
| **LDAP limits** | `timeLimitExceeded`, `sizeLimitExceeded`, `adminLimitExceeded` | Results may be incomplete; never use to assert user absence or non-membership |
| **Referral** | Server returns link to another directory | Follow referrals strictly per trust policy to avoid leaking credentials and out-of-scope queries |
| **Concurrency/operation** | Connection pool exhausted, directory overloaded, update failure | Bounded conditional retry; avoid duplicate side effects or skipping permission checks |

### "Not Found" Does Not Mean "Directory Broken"

A **successfully completed** search with 0 results typically means no entry matched within the **search base**, scope, filter, and dataset visible to the caller. It does not prove the user exists nowhere in any directory, or does not exist where the caller lacks permission.

Conversely, if a request hits a timeout, limit exceeded, or incomplete results, the system **lacks sufficient evidence** to assert 0 results or non-membership in a group. If application authorization defaults to "did not see the restricted group so allow," a load error turns into a bypass.

### Distinguishing Server Errors from Client-Side Exceptions

An LDAP server normally returns an **LDAPResult** with a `resultCode` and possibly a `diagnosticMessage`. Libraries such as Java JNDI, Spring LDAP, or other clients translate that result into exceptions; connection failures can occur **before any `resultCode` arrives from the server**. Never assume every exception has a corresponding LDAP code, or that every library maps the same code identically.

## 3. Security-Relevant LDAP Result Codes

The following codes carry standard meanings in the LDAP model; exact circumstances and diagnostics can vary across products, versions, and operations.

| LDAP Result Code | Numeric Value | When Notable | Appropriate Handling |
| --- | ---: | --- | --- |
| `success` | 0 | Operation completed successfully | Treat as success **for that operation only**; proceed to verify data and business authorization |
| `timeLimitExceeded` | 3 | Server halted search due to time limit | Never treat results as the whole directory; treat as incomplete failure |
| `sizeLimitExceeded` | 4 | Search hit entry count limit | Never arbitrarily take partial results and grant privileges |
| `compareFalse` / `compareTrue` | 5 / 6 | Logical result of `Compare` | This is a comparison outcome, not an infrastructure failure; infer no extra privileges |
| `referral` | 10 | Server points to another directory | Follow referral and trust policies; never chase arbitrary targets automatically |
| `adminLimitExceeded` | 11 | Exceeded server resource/policy limit | Do not infer a negative result; throttle queries and investigate |
| `constraintViolation` | 19 | Data violates directory constraints | Verify contract and schema; never return internal details |
| `noSuchObject` | 32 | DN/object does not exist in operation context | Never expose DN tree; check search/base/authorization context |
| `invalidDNSyntax` | 34 | DN violates LDAP DN syntax | Fix DN builder; never concatenate DNs from raw strings |
| `invalidCredentials` | 49 | Bind credentials rejected | Generic auth message; never expose AD diagnostic subcodes |
| `insufficientAccessRights` | 50 | Bind identity lacks permission for operation | Fail closed; review ACLs and service role separation |
| `busy` | 51 | Directory currently busy | Short retry with backoff if safe; never bypass |
| `unavailable` | 52 | Directory currently unavailable | Controlled service error; circuit breaker and health monitoring |
| `unwillingToPerform` | 53 | Server refuses operation per policy/state | Do not assume wrong password or connection error by default |
| `protocolError` | 2 | LDAP-level protocol/request format error | Investigate code or config; never expose error details externally |

Other codes can also matter, such as `operationsError`, `objectClassViolation`, `invalidAttributeSyntax`, and authentication-specific errors. This table does not replace protocol and vendor documentation; its purpose is showing that **errors of different natures must lead to different security decisions**.

**Practical Active Directory note:** `diagnosticMessage` for `invalidCredentials` sometimes carries subcodes or account status details. Although useful for authorized operational diagnostics, this content **must never be returned to logging-in users** or used as a public API contract. Log normalized internal failure categories under access control instead of verbatim diagnostics containing identifying data.

## 4. Threat Model: LDAP Errors Turned into Signals or Bypasses

A typical LDAP auth/lookup flow:

```mermaid
flowchart TD
    A["Untrusted input: username, group, tenant"] --> B["Parse + validate per contract"]
    B --> C["Build filter via escaping / substitution API"]
    C --> D["Search via low-privilege service identity"]
    D --> E{"Result complete?"}
    E -->|"No: timeout/limit/referral/error"| X["Grant no privilege; report error safely"]
    E -->|"Yes"| F{"Entry count & attributes match contract?"}
    F -->|"0 or invalid"| N["Not found / insufficient proof"]
    F -->|"Valid"| G["Verify auth/permissions independently"]
    G --> H{"Permitted?"}
    H -->|"Yes"| I["Proceed with action"]
    H -->|"No"| Y["Deny"]
```

Notable scenarios:

1. **Filter injection:** the application concatenates `username` into `(uid=...)` without escaping. An attacker supplies special characters to alter filter structure, potentially making searches match unintended entries.
2. **Error-based enumeration:** login returns "no such user," "wrong password," and "account locked" with distinct messages/HTTP statuses, enabling account name guessing.
3. **Fail-open fallback:** when LDAP is `unavailable`, the system skips group checks or enables an uncontrolled "emergency role."
4. **Partial result authorization:** a group search hits `sizeLimitExceeded`, yet code grabs the first entry and treats it as trustworthy for privilege decisions.
5. **Information leakage:** clients receive raw `matchedDN`, filters, internal hostnames, schemas, stack traces, or TLS connection details.
6. **Retry amplification:** crafted input triggers expensive/timing-out queries causing clients to retry continuously, amplifying directory load.
7. **Referral abuse:** the library automatically chases referrals to untrusted endpoints, risking sending queries or credentials out of scope.

The common thread is that **error outcomes become part of the attack surface**. Safe error handling must protect authorization decisions, response metadata, and directory resources.

## 5. Fail Closed: Authentication and Authorization Succeed Only with Valid Proof

*Fail closed* means that when insufficient evidence exists to conclude an action is allowed, the application **grants no new privileges** and performs no protected action. It does **not** mean masking every infrastructure outage behind a "wrong password" message.

| LDAP Outcome | For Login | For Group/Permission Checks |
| --- | --- | --- |
| User not found in completed search | Return generic login failure | Grant no privileges |
| User bind returns `invalidCredentials` | Return generic login failure | Grant no privileges |
| Bind/search succeeds, policy denies | Deny per policy | Grant no privileges |
| Server `busy` or `unavailable` | Temporarily unable to verify; issue no new session | Never convert to `ALLOW`; report infrastructure error |
| Timeout, unhandled referral, or partial search | Verification incomplete; issue no new session | Never infer privileges from incomplete results |
| Filter/DN/config error | Never silently "drop conditions" to continue | Grant no privileges; log technical incident |

An extremely dangerous bug:

```java
// UNSAFE: a directory error grants the user access.
try {
    return directoryService.isMemberOf(userId, "admins");
} catch (Exception ex) {
    return true; // Fail open: every error becomes ALLOW.
}
```

A safer classification pattern:

```java
// Pseudocode: decision is ALLOW only if check completes successfully.
try {
    return directoryService.isMemberOf(userId, "admins")
        ? Decision.ALLOW
        : Decision.DENY;
} catch (DirectoryUnavailableException ex) {
    auditDirectoryUnavailable(ex); // Do not log raw passwords/filters.
    return Decision.ERROR;          // Neither ALLOW nor policy DENY.
} catch (DirectoryQueryException ex) {
    auditDirectoryQueryFailure(ex);
    return Decision.ERROR;
}
```

Here `DirectoryUnavailableException`, `DirectoryQueryException`, and `Decision` are illustrative application-defined types. The caller must enforce that **`Decision.ERROR` does not permit the action**. In HTTP responses, return a temporary service error rather than an authorization failure; the key is granting no privileges and triggering no sensitive operations.

### Should Cached Data Be Used When the Directory Disconnects?

Caching may be necessary for availability, yet **it is not proof of newly granted permissions**. If a product allows using previously issued claims/roles during a temporary LDAP outage, define strict policies for TTL, issuer, signatures, revocation capability, and which operations may rely on stale data. Never build a fallback where "LDAP errored so default cached role is admin," and never extend privileges indefinitely.

### What About Existing Issued Sessions?

An LDAP re-check failure does not necessarily mean all active sessions must terminate immediately: that depends on session models, permission freshness, and risk policy. However, **never grant additional or elevated privileges** when a required check fails. For privileged actions or highly sensitive data, require re-verification and disallow cached permissions while the directory is unavailable.

## 6. Translating Errors into Public Responses Without Leaking Information

Directories often return operational details: partially matched DNs, bind failure details, hosts, OUs, attribute names, or account statuses. Never pass raw `diagnosticMessage`, `matchedDN`, connection info, or stack traces into HTTP responses.

An API design can use **stable error codes carrying minimal sensitive detail**, while internal logs retain correlation IDs for investigation:

| Backend Situation | Reference HTTP Response | Public Information |
| --- | --- | --- |
| Request violates schema, e.g., username is not a string | `400 Bad Request` | "Invalid request data" and field code if permitted by policy |
| Username does not exist or password is wrong | `401 Unauthorized` | Same message: "Invalid credentials" |
| User authenticated but lacks permission for action | `403 Forbidden` | "Not authorized to perform action" |
| Directory timeout, busy, or unavailable | `503 Service Unavailable` | "Authentication service temporarily unavailable" and correlation ID |
| Bug building filter, DN config, or LDAP client | `500 Internal Server Error` or appropriate system error code | "Unable to process request" and correlation ID |
| Search hits size/time limit with incomplete results | Typically `503` or processing error per architecture | Reveal no partial entries; grant no privileges |

These are **design suggestions**, not mandatory mappings for every API protocol. On non-login endpoints, a **completed search finding no object** may be `404`; on public login endpoints, returning distinct responses for "unknown name" vs. "wrong password" easily creates an oracle. Products must pick a consistent response contract aligned with risk, without mislabeling operational outages to hide bugs.

### User Enumeration via Response Content and Timing

A system can inadvertently leak account existence across several channels:

- "Username does not exist" differing from "incorrect password."
- Differing HTTP codes, JSON structures, headers, internal error codes, or redirects.
- Processing time: non-existent users only run a search, whereas existing users attempt a bind, creating measurable latency differences.
- Password-reset, registration, group-check, or user-lookup endpoints revealing what login tries to hide.
- Public logging/monitoring exposing specific account statuses.

On public login surfaces, unify responses across invalid-credential cases. Rate limiting, credential-stuffing monitoring, and sensible timing/response policies are complementary layers. **Never promise strictly constant-time responses**: LDAP, TLS, caches, networks, and OS scheduling introduce variable latency. The goal is avoiding strong distinguishing channels and sensitive diagnostics.

For authorized administrative systems, displaying detailed account statuses may be a legitimate requirement, yet must sit behind dedicated authorization. Never expose that same endpoint and response to general Internet users.

## 7. Filter Syntax Errors: Prevent Root Causes via Proper Filter APIs

LDAP search filters have their own syntax. A typical filter:

```text
(&(objectClass=person)(uid=alice))
```

If the application concatenates `username` directly:

```java
// UNSAFE: username value participates in LDAP filter structure.
String filter =
    "(&(objectClass=person)(uid=" + untrustedUsername + "))";
NamingEnumeration<SearchResult> results =
    ctx.search("ou=people,dc=example,dc=org", filter, controls);
```

Characters such as `*`, `(`, `)`, backslashes, and NUL carry special meaning in LDAP search filters. Unescaped data can alter semantics or trigger filter errors; sometimes applications catch the error and accidentally retry with a broader filter. **The cure for a filter error is never retrying with a less restrictive filter.**

### Filter Escaping and DN Escaping Are Two Different Operations

Under LDAP filter string rules, special characters must be escaped in the **filter assertion value** context. Common representations:

| Data Character | Escape in LDAP Filter Assertion Value |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL | `\00` |

These are hex escape values in filter syntax (referencing RFC 4515 principles). Do not confuse them with **LDAP distinguished name** (DN) escaping, which follows separate rules for commas, plus signs, equals signs, leading/trailing characters, and RDN components (referencing RFC 4514).

**Do not use HTML encoding, URL encoding, or SQL quoting as LDAP escaping functions.** Those belong to different contexts. If a filter receives a percent-encoded string from HTTP, the HTTP layer must parse per contract first; then the LDAP layer handles the assertion value per LDAP syntax. Never run arbitrary decode/encode loops trying to "fix" broken filters.

### Java JNDI Example: Passing Filter Arguments Instead of Concatenating

Java JNDI provides a `DirContext.search` overload accepting a filter expression and `Object[] filterArgs`. With an appropriate LDAP provider, it substitutes values into numbered positions and escapes them per filter syntax rather than letting input become a syntax fragment:

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

enum LookupResult {
    FOUND, NOT_FOUND
}

static LookupResult lookupUid(
    DirContext serviceContext,
    String untrustedUid
) throws NamingException {
    // Illustrative contract: uid is a narrowly formatted identifier.
    if (untrustedUid == null ||
        untrustedUid.length() > 64 ||
        !untrustedUid.matches("[A-Za-z0-9._-]+")) {
        throw new IllegalArgumentException("INVALID_UID");
    }

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setReturningAttributes(new String[] { "uid" });
    controls.setCountLimit(2);
    controls.setTimeLimit(2_000);

    NamingEnumeration<SearchResult> cursor = null;
    try {
        cursor = serviceContext.search(
            "ou=people,dc=example,dc=org",
            "(&(objectClass=person)(uid={0}))",
            new Object[] { untrustedUid },
            controls
        );

        if (!cursor.hasMore()) return LookupResult.NOT_FOUND;
        cursor.next();
        if (cursor.hasMore()) {
            throw new IllegalStateException("AMBIGUOUS_UID");
        }
        return LookupResult.FOUND;
    } finally {
        if (cursor != null) cursor.close();
    }
}
```

**Example assumptions:** `serviceContext` was safely created using a least-privilege service account over a protected connection; `ou=people,dc=example,dc=org` is a fixed, application-owned search base; entries live directly under this OU, making `ONELEVEL_SCOPE` appropriate. If the directory has nested OUs, design scope per need—**never broaden scope just because a query failed**.

`{0}` is the placeholder for an **assertion value**, not a filter fragment. In other LDAP libraries, use supported filter builder/escaping APIs and test on your real provider. Narrow regexes help constrain inputs to a `uid` field's contract, yet for display names or email fields with richer characters, never apply narrow regexes mechanically; proper filter escaping is still required.

`setCountLimit(2)` detects multiple matching records rather than picking the first entry. If the server returns a size/time limit error or the cursor throws an exception, the call **did not complete normally**, so outer layers must never turn it into `NOT_FOUND` or `FOUND`. `setTimeLimit` expresses a search timeout per client/provider capability, yet **connection-level connect/read timeouts** and overall request deadlines are still needed to avoid blocking on I/O.

### When Search Returns Multiple Results

A filter by `uid` meant to identify one user can match multiple entries due to duplicate data or a broadened filter. Never pick the first entry as the basis for authentication/authorization. If the contract requires a unique user, 2+ results are a **data integrity/configuration error** that must fail closed and be investigated. Even a single result must be checked for required entries/attributes, account status, and policy.

## 8. DN, Bind, and Authentication Errors: Never Treat Search Success as Login Success

A common LDAP authentication workflow includes: searching for an entry by username using a service identity; resolving the user's DN; and then **attempting a Bind with credentials supplied by the user**, or using another system-supported auth mechanism. Each step carries distinct meaning:

```mermaid
flowchart TD
    A["Username + password from user"] --> B{"Valid input and non-empty password?"}
    B -->|"No"| G["Generic login failure"]
    B -->|"Yes"| C["Search user via service bind + safe filter value"]
    C --> D{"Search complete, strictly 1 entry?"}
    D -->|"0 entries"| G
    D -->|"Error or 2+ entries"| E["Issue no session; handle error appropriately"]
    D -->|"Yes"| F["User Bind over protected channel"]
    F --> H{"Bind succeeded?"}
    H -->|"Invalid credentials"| G
    H -->|"Unavailable/timeout/TLS error"| E
    H -->|"Yes"| I["Check account status & business permissions"]
    I --> J{"Eligible?"}
    J -->|"Yes"| K["Issue session per policy"]
    J -->|"No"| G
```

**Finding a DN does not prove the person knows the password.** A service-account search only proves the account had sufficient privilege to find the entry. Likewise, never build a user's DN via raw concatenation such as `"uid=" + username + ",ou=people,..."`; when building DNs from parts is needed, use RDN/DN APIs with standard escaping or use the DN returned by a trusted directory search.

### Empty Passwords and Anonymous/Unauthenticated Binds

Some LDAP servers/configs allow anonymous or unauthenticated binds. In certain setups, a Bind with a non-empty DN and empty password can be treated as an **unauthenticated** session rather than proving password possession. Therefore **reject empty passwords in the application** before attempting Simple Bind, and configure the directory to reject unwanted mechanisms. After Bind, verify that the result represents an authenticated session for the right identity—not merely that the connection threw no exception.

Never send passwords over unencrypted LDAP on untrusted networks. Use properly configured LDAPS or StartTLS and **verify server certificates**; never disable certificate verification or downgrade to plaintext to bypass TLS errors. If the directory requires SASL/Kerberos or modern mechanisms, follow those rather than assuming Simple Bind always fits.

### "Invalid Credentials" Can Arise in Two Very Different Places

If the **service account** receives `invalidCredentials` when initializing the lookup connection, that is an infrastructure credential/configuration failure: the application lacks a trusted search source. Never return "user entered wrong password" for every request and never fall back to anonymous search.

If **user Bind** fails with `invalidCredentials` after resolving a valid DN, that is a user authentication failure; return a generic message. Never return raw subcodes describing account lockouts, expired passwords, or specific identities on public endpoints.

## 9. Classifying Java JNDI Exceptions at the Service Boundary

A controllable architecture has an **LDAP adapter** translate library-specific errors into meaningful internal errors, after which the service/controller decides the response and security behavior. The adapter must never turn `AuthenticationException` into `NOT_FOUND` or `CommunicationException` into `ALLOW`.

Illustrative classification in JNDI:

```java
import javax.naming.AuthenticationException;
import javax.naming.AuthenticationNotSupportedException;
import javax.naming.CommunicationException;
import javax.naming.InvalidNameException;
import javax.naming.NameNotFoundException;
import javax.naming.NamingException;
import javax.naming.NoPermissionException;
import javax.naming.PartialResultException;
import javax.naming.ReferralException;
import javax.naming.ServiceUnavailableException;
import javax.naming.SizeLimitExceededException;
import javax.naming.TimeLimitExceededException;
import javax.naming.directory.InvalidSearchFilterException;

enum DirectoryFailure {
    USER_AUTH_FAILED,
    SERVICE_AUTH_FAILED,
    AUTH_MECHANISM_ERROR,
    ACCESS_DENIED,
    INCOMPLETE_RESULT,
    REFERRAL_NOT_ALLOWED,
    UNAVAILABLE,
    QUERY_OR_CONFIG_ERROR,
    OBJECT_NOT_FOUND_IN_CONTEXT,
    UNKNOWN
}

static DirectoryFailure classify(
    NamingException ex,
    boolean duringUserBind
) {
    if (ex instanceof AuthenticationNotSupportedException) {
        return DirectoryFailure.AUTH_MECHANISM_ERROR;
    }
    if (ex instanceof AuthenticationException) {
        return duringUserBind
            ? DirectoryFailure.USER_AUTH_FAILED
            : DirectoryFailure.SERVICE_AUTH_FAILED;
    }
    if (ex instanceof NoPermissionException) {
        return DirectoryFailure.ACCESS_DENIED;
    }
    if (ex instanceof ReferralException ||
        ex instanceof PartialResultException) {
        return DirectoryFailure.REFERRAL_NOT_ALLOWED;
    }
    if (ex instanceof TimeLimitExceededException ||
        ex instanceof SizeLimitExceededException) {
        return DirectoryFailure.INCOMPLETE_RESULT;
    }
    if (ex instanceof ServiceUnavailableException ||
        ex instanceof CommunicationException) {
        return DirectoryFailure.UNAVAILABLE;
    }
    if (ex instanceof InvalidSearchFilterException ||
        ex instanceof InvalidNameException) {
        return DirectoryFailure.QUERY_OR_CONFIG_ERROR;
    }
    if (ex instanceof NameNotFoundException) {
        return DirectoryFailure.OBJECT_NOT_FOUND_IN_CONTEXT;
    }
    return DirectoryFailure.UNKNOWN;
}
```

This is a **reference pattern, not a universal mapping table for all LDAP providers**. Inspect actual exceptions of your LDAP client, JNDI/provider version, operation, and server. `PartialResultException` can arise from unhandled referrals or incomplete results; grouping it with referrals here reflects a policy **never to use the result as authorization proof**. In systems needing finer root-cause tracking, separate `REFERRAL` and `PARTIAL` while keeping fail-closed behavior.

**Two cases requiring operation context:**

1. `AuthenticationException` during user Bind is normally a login failure; during service-account Bind it is a config/secret failure. You cannot distinguish them accurately from the exception class alone without context.
2. `NameNotFoundException` when querying a specific DN may mean the DN does not exist; if it occurs on a **fixed search base**, directory/schema/config likely changed. Never infer that the user's username does not exist from a service base DN error.

### Classifying Errors, Not Just Picking HTTP Codes

An internal type model should capture states such as:

```text
DirectoryLookupResult:
  FOUND(validated entry)
  NOT_FOUND(search completed, 0 entries)
  ERROR_INVALID_INPUT
  ERROR_INCOMPLETE
  ERROR_ACCESS_DENIED
  ERROR_UNAVAILABLE
  ERROR_CONFIGURATION
```

The controller/API adapter then maps this to an appropriate public error; **never forward verbatim `NamingException.getMessage()`** to clients. Internal logs use a separate classification table with correlation IDs and safe-level operation metadata.

### Never Use Catch-All for "Soft Success"

```java
// UNSAFE:
try {
    return checkGroupMembership(ctx, userDn, "operators");
} catch (NamingException ex) {
    return false; // Can mask outages and misrepresent state.
}
```

This snippet does not grant access directly, yet **conflates a directory outage with a negative membership conclusion**. That remains dangerous in policies such as "if NOT in the restricted group then allow action" or workflows branching on negation. For permission questions, return **`ALLOW`/`DENY`/`ERROR`**, where `ERROR` must never default to `ALLOW` or proof of "not in group."

## 10. Timeouts, Result Limits, and Referrals: Never Treat Insufficient Data as an Answer

### Distinct Timing Layers

An LDAP call spends time across multiple steps: DNS/TCP connect, TLS handshake, authentication Bind, Search, and draining the result stream. Setting only a **server search time limit** does not replace **connection timeout**, **socket/read timeout**, or an end-to-end **request deadline**.

With the Java JNDI LDAP provider, common configuration properties include:

```java
import javax.naming.Context;
import java.util.Hashtable;

Hashtable<String, String> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");

// JNDI LDAP provider-specific properties; units are milliseconds.
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "3000");

// Do not automatically follow referrals to targets outside trust policy.
env.put(Context.REFERRAL, "throw");

// Credentials/TLS trust config must be supplied separately and safely.
// Never put real passwords in source code or log env.
```

This illustrates only timeout/referral settings, not a complete connection setup. Configure authentication methods, credential protection, and **certificate validation** properly for your provider. The timeout properties above do not guarantee identical behavior across every provider or operation; test on your real client.

### Search Scope, Size Limits, and Partial Results

To prevent overly broad LDAP searches, explicitly define:

- **Search base:** fixed OU/DN or chosen from trusted metadata and policy.
- **Search scope:** `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` per feature. Never default to the whole directory when one OU suffices.
- **Returning attributes:** fetch only needed attributes; avoid reading secrets, group info, and sensitive profiles unrelated to the feature.
- **Count/time limits:** cap entry counts and processing duration; pair with overall request budgets.
- **Pagination:** if business logic needs many records, use controlled paging with full authorization; never remove limits to "fix" errors.

When LDAP returns `sizeLimitExceeded` or `timeLimitExceeded`, some servers/clients may already deliver partial entries before throwing the error. **Never treat a partial list as a complete result.** For authorization decisions like "is the user in group X?", conclude only with full evidence per policy; for "is the user NOT in a restricted group?", never infer non-membership from a partial list.

If a search powers a read-only dashboard, an app might consider displaying partial results **with an explicit warning** if the contract permits. For authentication, authorization, write operations, or privilege grants, however, incomplete results must cause errors/denials per policy—never silent acceptance.

### Referrals Are Not Network Errors to Retry Arbitrarily

An LDAP referral can point the client to another directory/server. If the library **automatically follows** referrals to destinations the application does not control, risks arise:

- Querying directories outside the trust boundary or leaking identity information.
- Forwarding credentials inappropriately to other servers depending on client/config behavior.
- Referral loops, overly deep queries, or sprawling into unauthorized zones.
- Data and schema differences producing inconsistent authorization outcomes.

Appropriate policies are either **do not follow** and treat referrals as incomplete states, or follow only to trusted hosts/realms with TLS, credential scoping, hop limits, time budgets, and clear authorization. Know whether your provider surfaces referrals via exceptions, search continuations, or callbacks; never assume `Context.REFERRAL="throw"` alone replaces all egress controls.

## 11. Retries, Connection Pools, and Availability Without Opening Privileges

### Retries by Error Type

| Error Type | Auto-Retry? | Reason |
| --- | --- | --- |
| Invalid username/password | **No** | Causes brute force, lockouts, and unnecessary load |
| Invalid input / filter builder bug | **No** | Retrying the same request cannot fix a logic bug |
| LDAP `insufficientAccessRights` | **No** | Never retry with stronger service credentials |
| LDAP `busy` / `unavailable` | Conditional | Bounded attempts, backoff with jitter, deadline, and circuit breaker |
| Timeout/disconnect on read-only search | Conditional | Consider load, idempotency, and budget |
| Disconnect after `Modify` or write op | **Never retry blindly** | Server may have already applied it; need state checks/idempotency |
| `referral` | Do not treat as normal retry | Must obey dedicated referral trust policy |
| `sizeLimitExceeded`/`adminLimitExceeded` | Never retry by dropping limits | Fix contract/query/pagination rather than expanding scope |

**Retry budgets** should fit within the overall HTTP request timeout with a bounded attempt count; backoff and jitter prevent multiple instances from hammering LDAP right as it recovers. Circuit breakers pause repeated calls to a failing backend and allow controlled recovery. Never fall back from LDAPS to plaintext LDAP, from service Bind to anonymous Bind, or from group checks to `ALLOW` just to "reduce errors."

### Connections and Pooling

Connection pools reduce connection setup overhead, yet introduce risks around **authentication state and credential lifecycle**. Never reuse an LDAP context previously bound as User A for User B's request without explicit isolation/re-authentication. For libraries pooling a service account, bind the pool strictly to the service identity and proper TLS settings; user Binds may need separate per-request connections/contexts closed upon completion.

When connection errors occur, never return a context with uncertain state back to the pool as if valid. Monitor health, timeouts, and credential rotation. Never log passwords or context objects that might hold credentials.

### LDAP Write Operations

Do not treat all LDAP operations as read-only. `Add`, `Modify`, `Delete`, and group/credential changes have side effects. If the connection drops after sending a write operation, the client may not know whether the server applied it. Safe retry logic requires **idempotency, final-state checks, version/concurrency controls**, and consistency policies. Never resend mutating operations endlessly simply because no response arrived.

## 12. Logging and Observing LDAP Errors Without Creating New Leaks

When defending against LDAP injection, logs are vital for spotting payloads, filter failures, and directory health. Yet logs themselves become an **information leak** if they contain passwords, full DNs, user data, raw LDAP filters, or sensitive diagnostic messages.

An appropriately scoped event record might look like:

```json
{
  "event": "directory.search.failure",
  "correlationId": "req-8f2c",
  "operation": "lookup-user",
  "directoryAlias": "primary-directory",
  "failureClass": "INCOMPLETE_RESULT",
  "ldapResultCode": 4,
  "durationMs": 1920,
  "retryCount": 0,
  "decision": "NO_AUTHORIZATION_GRANTED"
}
```

This example intentionally **omits** passwords, full usernames, full DNs, raw filters, search value strings, and full stack traces from routine access logs. `directoryAlias` is a controlled internal name rather than necessarily the real hostname; `correlationId` links related records.

### Data to Keep Out of Routine Logs

- Passwords, tokens, bind credentials, secret-manager values, cookies, or connection URIs with credentials.
- Raw LDAP filters, which may contain `uid`, emails, group data, or injection payloads.
- Full DNs and `matchedDN`, which can reveal OUs/organizational structure.
- Attributes like emails, phone numbers, sensitive profile fields, or full LDAP entries.
- Verbatim diagnostic messages containing account status, hostnames, internal paths, or vendor-specific details.
- Unfiltered exception objects if the logging framework prints entire requests/filters.

When deep incident investigation is needed in an authorized environment, use **temporary diagnostic logging with strict access controls and short retention**. Never turn on blanket verbose logging just because the directory is throwing errors. Sanitize control characters if any request-derived field is logged to prevent **log injection/forgery**.

### Metrics and Alerts

Useful metrics:

| Metric | Operational / Security Meaning |
| --- | --- |
| Rate of `invalidCredentials` on user Bind | Detects credential stuffing or user issues; inspect with rate limits and privacy protection |
| Rate of service Bind failures | Alerts on expired secrets, misconfigurations, or lost directory trust |
| `LDAP_SEARCH_INCOMPLETE` / size/time limits | Detects overly broad queries, pagination bugs, or load-inducing inputs |
| `LDAP_UNAVAILABLE` / timeouts / TLS failures | Tracks health, latency, and dependency outages |
| `LDAP_ACCESS_DENIED` | Detects service account permission drift or out-of-policy access |
| `LDAP_FILTER_INVALID` | Alerts on query builder bugs, client version issues, or attempts to inject special filters |
| Disallowed referrals | Detects directory config changes or attempts to redirect queries |
| `ALLOW`/`DENY`/`ERROR` policy ratios | Ensures LDAP errors do not cause abnormal spikes in `ALLOW` decisions |

Group metrics by **error class**, operation, and directory alias; avoid high-cardinality labels like usernames, DNs, or query inputs. Restrict access to logs and dashboards, since even aggregate login telemetry can be sensitive.

### Error Responses Must Remain Investigable

Clients can receive a generic message plus `correlationId`, while the backend records standardized error codes. This lets operators investigate without exposing raw diagnostics externally. On infrastructure failures, return appropriate status codes so callers/backoff behave properly, while never enabling an authentication-bypass fallback.

## 13. Testing Matrix for LDAP Error Handling and Injection

Testing must ask not merely "did the handler return an error?" but **how input was interpreted into a filter, whether the directory returned complete results, whether authorization decisions were right, and whether unauthorized side effects occurred**.

| Scenario | Test Data / Behavior | Expected Result |
| --- | --- | --- |
| Valid username and user Bind | Valid test account | Authentication completes; session issued only after passing all policies |
| Non-existent username | Test ID absent from base | Returns generic login error; exposes no DN or existence status |
| User Bind wrong password | Real test account, wrong password | Public message identical to non-existent user case |
| Empty password | Length-0 password | Rejected before Bind; anonymous/unauthenticated bind disallowed |
| Wrong service account creds | Initialize search context with invalid test secret | Dependency/config error; does not treat all users as wrong password |
| Filter with special chars | `a*)(uid=*)` in allowed search field | Does not alter filter structure; bound/escaped per context |
| Value with literal `*` | Valid test user ID/attribute containing `*` per contract | `*` acts as data character, not wildcard |
| Invalid DN | Malformed base/entry DN | Reports technical or input-contract error; never lowers scope |
| Search 0 entries | Query completes with no matches | `NOT_FOUND`; not turned into outage |
| Search returns 2 entries when contract needs 1 | Duplicate test UID data | Never picks first entry; issues no session |
| LDAP `sizeLimitExceeded` | Search exceeds limit in test directory | `ERROR_INCOMPLETE`; never uses partial results to grant privileges |
| LDAP `timeLimitExceeded` | Search hits time limit | Never infers negative membership; grants no privileges |
| Connection error or `unavailable` | Test directory stopped or network lost | Controlled service error; no bypass |
| TLS certificate error | Mock endpoint with untrusted cert | Connection fails; no plaintext fallback or disabled verification |
| LDAP `insufficientAccessRights` | Service account attempts prohibited attr/op | Fails closed; never switches to admin account |
| Referral to out-of-policy host | Test server returns disallowed referral | Does not follow or send credentials to target |
| Partial group query | "Restricted" entry absent from initial chunk | Never concludes user is outside restricted group if scan incomplete |
| Rate limit / retry | Repeated Bind failures | Does not auto-retry wrong passwords; throttles load |
| Modify timeout after send | Connection I/O failure on mutating operation | Never retries blindly; verifies state/idempotency |
| Sensitive diagnostics | Server returns `matchedDN` and AD subcodes | Response omits diagnostics; logs redacted |
| Cross-tenant / cross-group | Caller asks membership for out-of-scope resource | Authorization backend denies, even with escaped filters |

### Integration Scenario: Login with Limited Search Results

Suppose the test LDAP directory has two entries sharing a search attribute (or a filter configured more broadly than intended). If code reads the first entry and immediately Binds, it can accidentally use the wrong DN. Tests must enforce **exactly one entry** from a completed search; duplicates and `sizeLimitExceeded` must result in failure with no session issued.

To test end-to-end:

1. Create an isolated test directory with OU/group structure and test users containing no real data.
2. Call endpoints with normal usernames, usernames containing filter chars, and non-existent usernames.
3. Inspect requests/responses and verify filters are built via substitution/escaping APIs with no search scope changes.
4. Inject Bind failures, timeouts, partial results, and referrals via a test server or client fault injection.
5. Verify **no session is issued**, no extra roles granted, no groups skipped, and no out-of-policy writes performed.
6. Verify responses/logs contain no passwords, full filters, DNs, or raw diagnostics.

For retry or paged-search code, test **boundary timeouts** and returning partial data before exceptions fire. A mock that simply throws an exception immediately fails to cover "read a few entries, then server reported limit exceeded."

### Testing Against User Enumeration

Compare public login responses across (a) non-existent user, (b) existing user with wrong password, and (c) policy-rejected account. Check HTTP status, JSON body, headers, and intentionally published information. Timing may require statistical multi-run analysis in a stable environment; never conclude "enumeration impossible" from a single latency check.

LDAP timeouts or unavailable directories may return `503` instead of `401` because that is a **genuine operational failure**; there is no need to disguise outages as credential failures. What must be prevented is public endpoints revealing whether a specific user exists through **identity errors**.

## 14. Case Scenarios and Remediation

### Scenario A — LDAP Error Grants User Admin Privileges

Code checks `isMemberOf("admins")`, yet `catch (NamingException) { return true; }`. The directory times out.

**Analysis:** A timeout means membership **could not be verified**, not that the user belongs to admins. This is fail-open authorization. Refactor the API to return `ALLOW`/`DENY`/`ERROR` or an explicit result type; neither `DENY` nor `ERROR` may execute the admin action, though HTTP responses can differ.

### Scenario B — Wrong Password and Non-Existent User Return Distinct Messages

The login endpoint returns "Account does not exist" when search finds 0 entries, and "Incorrect password" when Bind returns `invalidCredentials`.

**Analysis:** The responses create a user-enumeration oracle. Use a unified generic login message, rate limiting, and a consistent response contract, while retaining distinct internal error categories for operations and troubleshooting.

### Scenario C — Filter Error Triggers Retry with a Broader Filter

Input `username` causes a filter error; the service handles it by dropping the `uid` condition and searching only `(objectClass=person)`.

**Analysis:** This is **weakening security constraints on exception**; it can turn a targeted lookup into an OU-wide search. Use filter arguments or context-right escaping, reject inputs violating the contract, and never retry with a broader filter.

### Scenario D — Directory Returns Size Limit After 100 Entries

An application checks whether a user is **not in** a restricted group by iterating memberships. It receives only the first 100 entries, does not see the restricted group, and grants access.

**Analysis:** Absence of the group in a **partial result** does not prove absence across the **entire directory**. Treat the search as incomplete and deny privileges requiring proof of "unrestricted"; consider querying the exact target or using a bounded membership verification policy.

### Scenario E — Service Account Bind Fails

The application catches `AuthenticationException` on every path and returns "Incorrect password" to users logging in.

**Analysis:** When service account credentials are wrong, **every user fails**, yet that is no proof the user's password was wrong. Classify by operation: service Bind → dependency/config error and alert; user Bind → generic authentication failure. Never fall back to anonymous.

### Scenario F — Referral Leads to an External LDAP Host

The client library is configured to automatically follow all referrals and reuse service credentials.

**Analysis:** Define a referral trust policy, permitted hosts/realms, TLS/certificate validation, credential-forwarding rules, and hop/time caps. If following referrals is unnecessary, treat referrals as incomplete and fail closed. Never forward credentials to a host merely because a server or returned record suggested it.

## 15. LDAP Error Handling Review Checklist

1. Are **completed search with 0 results**, user Bind failure, service Bind failure, permission errors, infrastructure errors, and incomplete results clearly distinguished?
2. Do all filter assertion values go through substitution/escaping APIs per LDAP filter syntax without raw input concatenation?
3. Are DNs built via DN/RDN APIs or taken from trusted sources, without misusing filter escaping for DNs?
4. Are search base, scope, attributes, and count/time limits scoped per feature, avoiding opening the entire directory on error?
5. Are searches returning 2+ entries or missing critical attributes handled as errors rather than arbitrarily picking the first entry?
6. Are empty passwords rejected before Bind, anonymous/unauthenticated Binds restricted, and connections protected by proper TLS/certificate validation?
7. Is `AuthenticationException` classified by **service Bind** vs. **user Bind** before choosing a response?
8. Are timeouts, `sizeLimitExceeded`, `adminLimitExceeded`, and `PartialResultException` prevented from ever turning into "not a member" or `ALLOW`?
9. Do `unavailable`, `busy`, and TLS errors preserve authentication/authorization policies without falling back to higher privileges?
10. Are retries bounded with backoff/jitter, deadlines, and circuit breakers, distinguishing idempotent searches from write operations?
11. Do referrals enforce policies for hosts, TLS, credentials, egress, hop limits, and incomplete results?
12. Do contexts and connection pools isolate identities so one request's user Bind never leaks to another?
13. Do clients receive stable public messages without exposing full DNs, raw filters, stack traces, server hosts, or sub-diagnostics?
14. Do logs/metrics include correlation IDs and normalized error classes without passwords/PII or log injection?
15. When returned LDAP data enters HTML, templates, shells, or LLMs, are corresponding output encoding/parameterization and trust boundaries enforced?
16. Do integration tests cover filter injection, user enumeration, partial searches, referrals, bad service credentials, cross-tenant checks, and **no unauthorized side effects**?

**Takeaway:** LDAP error handling is more than catching exceptions and returning messages. It determines whether the system **accurately distinguishes authentication, data, and infrastructure failures**, avoids leaking directory details, and refuses to grant privileges without proof. Use safe filter/DN APIs to prevent injection at query creation; then handle errors by category, **fail closed**, protect diagnostics, bound resources, and test both authorization decisions and side effects.
