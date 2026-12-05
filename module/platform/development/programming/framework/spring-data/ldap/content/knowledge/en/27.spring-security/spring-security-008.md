# Handling Server-Enforced Locked, Disabled, or Expired Accounts

In a **Spring Security + Spring Data LDAP** application, a failed login does not always mean the user entered the wrong password. The directory server may reject a bind because the account is **locked**, **disabled**, **expired**, or its password is **expired/must be changed**. These are distinct states with different recovery paths and security implications.

The Java application must respect the LDAP server's policies, classify errors accurately enough for operations, yet never leak account states to unauthorized callers. This lesson belongs to the **Spring Security** chapter and focuses on **"Handling Server-Enforced Locked, Disabled, or Expired Accounts"**. The content sits within the **SPRING_DATA_LDAP** scope: resolving DNs, binding, reading schema-based attributes, using Spring Security LDAP, managing ACLs/TLS, error handling, and testing against a directory.

> **Principle:** The LDAP server is where account policies are enforced and binds are verified. The application may read status attributes to support administration or supplemental policies, but must never treat a cached attribute or stale search as final proof replacing the current bind outcome.

## 1. Distinguishing Account States

| State | Meaning | Typical consequence |
|---|---|---|
| **Locked** | Server temporarily or by policy blocks login, typically after repeated failed authentications | Bind is rejected until lockout expires or the account is unlocked |
| **Disabled** | Account turned off by an administrator or provisioning workflow | Login is disallowed, even with the correct password |
| **Account expired** | The account's validity period has ended | Bind is rejected or requires handling per server policy |
| **Password expired** | Password is no longer valid per age/policy | May be rejected or require a password change |
| **Password change required** | Server requires changing the password on the next login | A partial bind success should not be treated as a full login session |
| **Password incorrect** | Credentials do not match | Authentication rejected; may increment lockout counter |
| **Account not found** | No matching entry within search scope | No principal to bind in a search-then-bind flow |

Separate **account state** from **authentication result** and **authorization**:

- An account may be active yet the password is wrong.
- The password may be right yet the account is disabled or expired.
- A bind may succeed yet the user still lacks a role for a given feature.
- An account may become locked after a status search but before the next bind.

An API must not collapse "cannot bind" into a single state when the directory enforces richer policies.

## 2. Authentication Flow and State Checkpoints

```text
HTTP login request
(username, password)
       │
       ▼
Validate input
- valid username
- password not null/empty
       │
       ▼
Search user DN
(service account, fixed base + safe filter)
       │
       ▼
Exactly one DN?
       │
       ▼
Optional status pre-check
(server-specific attributes, if authorized)
       │
       ▼
Bind as the user
(user DN + supplied password, TLS)
       │
       ├── bind accepted
       │       │
       │       ▼
       │   account/application policy
       │   authorities, MFA, session
       │
       └── bind rejected
               │
               ▼
       classify trusted server result
       (locked / disabled / expired / bad credentials)
```

Principles:

1. **Search** uses a service account with minimal read permissions to locate the DN within a fixed base/scope.
2. Any pre-bind status check is merely a **pre-check** based on mutable data; it never replaces the bind.
3. **Bind** must use the user's DN and entered password over LDAPS/StartTLS with verified certificates.
4. The LDAP server enforces lockout, disable, account expiry, and password policy as configured.
5. After bind succeeds, the application still checks roles, MFA, sessions, and business policies.
6. When bind is rejected, classify details only from trusted server/version signals; otherwise treat it as a general authentication failure.

**Never read `userPassword` and compare hashes manually** to skip binding. Never use status read from a stale replica/cache to override the server's decision at authentication time.

## 3. No Single Standard LDAP Attribute Covers Every State

LDAP defines the protocol, schemas, and search; attributes for locked/disabled/expired depend on the **directory product, schema, and enabled policies**.

| Environment | Attributes you may encounter | Notes |
|---|---|---|
| Active Directory | `userAccountControl`, `accountExpires`, `lockoutTime`, `msDS-User-Account-Control-Computed` | Several AD-specific flags/attributes |
| OpenLDAP with ppolicy overlay | `pwdAccountLockedTime`, `pwdReset`, `pwdChangedTime`, `pwdPolicySubentry` | Depends on overlay, policy, and read permissions |
| Shadow-style schema | `shadowExpire`, `shadowInactive`, `shadowLastChange` | Depends on deployed schema/modules |
| Other commercial directories | Product-specific attributes and diagnostics | Consult release docs and test directly |

**Never assume the attributes above exist on every server.** An entry returning no `pwdAccountLockedTime` does not prove the account is active if the server does not use `ppolicy` or the service account lacks permission to read operational attributes.

## 4. Active Directory: Disabled, Locked, and Expired

Active Directory provides specific attributes useful in account administration.

### 4.1 Disabled via `userAccountControl`

`userAccountControl` is a bit field. Commonly relevant flags:

| Flag | Hex value | Meaning |
|---|---:|---|
| `ACCOUNTDISABLE` | `0x0002` | Account is disabled |
| `DONT_EXPIRE_PASSWORD` | `0x10000` | Password does not expire under this setting |

Example checking the disabled bit:

```java
public final class ActiveDirectoryFlags {

    private static final int ACCOUNTDISABLE = 0x0002;

    private ActiveDirectoryFlags() {}

    public static boolean isDisabled(int userAccountControl) {
        return (userAccountControl & ACCOUNTDISABLE) != 0;
    }
}
```

This only decodes the bit. It does not authenticate passwords and must not be the sole reason to skip binding. **Never confuse `ACCOUNTDISABLE` with lockout or account expiry.**

### 4.2 Locked via AD Lockout State

AD has the `lockoutTime` attribute and the computed attribute `msDS-User-Account-Control-Computed`. The `LOCKOUT` flag (bit `0x0010`) in the computed attribute can reflect current lockout state.

`lockoutTime` is a timestamp tied to a lockout event; seeing a non-zero value is not always enough to decide whether the account is still locked, because lockout duration and auto-unlock policy affect effective status. When evaluating current status, prefer the **server bind/policy result** or a server-supported, verified computed attribute.

### 4.3 Account Expiry via `accountExpires`

`accountExpires` uses Windows FILETIME values (100-nanosecond intervals since 1601 UTC) in AD. Special values typically meaning **no expiration date** are `0` or the maximum 64-bit integer. Do not interpret it as Unix epoch seconds.

Example converting FILETIME to Java `Instant`:

```java
import java.time.Instant;
import java.util.Optional;

public final class AdAccountExpiry {

    private static final long WINDOWS_EPOCH_OFFSET_SECONDS =
            11_644_473_600L;
    private static final long TICKS_PER_SECOND = 10_000_000L;

    private AdAccountExpiry() {}

    public static Optional<Instant> parseAccountExpires(String raw) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        long fileTime = Long.parseLong(raw);
        if (fileTime == 0 || fileTime == Long.MAX_VALUE) {
            return Optional.empty();
        }

        long seconds = fileTime / TICKS_PER_SECOND
                - WINDOWS_EPOCH_OFFSET_SECONDS;
        long remainingTicks = fileTime % TICKS_PER_SECOND;

        return Optional.of(Instant.ofEpochSecond(
                seconds, remainingTicks * 100L));
    }
}
```

When checking expiration, compare against a trusted UTC clock and handle malformed values as data errors. This snippet only converts timestamps; it does not cover clock skew, attribute read permissions, or all schema variants.

**There is no general `ACCOUNT_EXPIRED` flag inside `userAccountControl` replacing reading `accountExpires`.** Account expiry and password expiry are two separate policies.

## 5. OpenLDAP and the Password Policy Overlay

OpenLDAP can use the **ppolicy overlay** to enforce password and lockout policies. When enabled, common attributes include:

| Attribute | Purpose |
|---|---|
| `pwdAccountLockedTime` | Account lock information per password policy |
| `pwdReset` | Flag indicating password change is required |
| `pwdChangedTime` | Time of last password change |
| `pwdPolicySubentry` | Policy entry applied to the user |
| `pwdFailureTime` | History of failed authentication timestamps, per configuration |
| `pwdGraceUseTime` | Grace login usage info, if supported by policy |

These attributes may be **operational attributes** or subject to separate read ACLs. Clients may have to request attribute names explicitly in searches, and service accounts may not be allowed to read them. Values and semantics must be verified against the exact OpenLDAP release and overlay configuration.

Some ppolicy implementations use special markers for locked state; **never hard-code markers or expiry calculations across all LDAP servers**. Nor should you calculate password expiry from `pwdChangedTime` alone without knowing the effective policy, `pwdMaxAge`, grace period, and server rules.

### Password Policy Response Control

Some clients and servers support the **Password Policy response control** to report warnings or errors related to password policy, such as password expiring soon, password expired, account locked, or password change required. Verify whether the server enables the control, whether the client/provider exposes the response, which operations return it, and whether the application handles warnings/errors.

If the provider does not expose the control, never pretend that reading an arbitrary attribute replaces the policy response.

## 6. Server Diagnostics and Non-Uniform Error Codes

LDAP result code `invalidCredentials` (49) is commonly returned when credentials are rejected. Some servers include an extra **diagnostic message** distinguishing the cause. Diagnostic content and format are product-specific and can change across versions and configurations.

### Common Active Directory Diagnostic Examples

AD may return result code 49 accompanied by a diagnostic string containing a `data` code. Commonly observed values:

| AD diagnostic data | Common meaning |
|---|---|
| `52e` | Invalid credentials |
| `533` | Account disabled |
| `532` | Password expired |
| `701` | Account expired |
| `775` | Account locked |
| `773` | User must reset password |

These are **AD-specific diagnostic codes**, not portable LDAP result codes. Never assume OpenLDAP or other directories return the same strings.

Important caveats:

- Never send raw diagnostic messages back to browsers or mobile clients.
- Never log passwords, sensitive bind DNs, or raw filters when explaining errors.
- Never parse error strings with one generic regex applied across all servers.
- If classification is needed, write a **product/version-specific adapter**, test against real responses, and keep an `UNKNOWN` fallback.
- Proxies, load balancers, or providers can alter or hide diagnostic messages.
- Never automatically retry passwords on lockout/expired errors; retries can worsen lockouts or violate policy.

## 7. Integrating Spring Security LDAP

Spring Security LDAP typically uses these components:

- `BindAuthenticator`: finds the user DN via search configuration or DN pattern, then binds with user credentials.
- `LdapAuthenticationProvider`: coordinates the LDAP authenticator and authorities populator.
- `DefaultLdapAuthoritiesPopulator`: retrieves authorities from groups per configuration.
- `UserDetailsContextMapper`: maps context/attributes into `UserDetails` as needed.
- `AuthenticationException` and subclasses: represent authentication failures.

Search-based bind configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Configuration
public class LdapSecurityConfiguration {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter(
                "(&(objectClass=inetOrgPerson)(uid={0}))");

        return factory.createAuthenticationManager();
    }
}
```

The configuration above demonstrates user lookup and bind. It **does not prove** that all server-specific disabled/locked/expired states map automatically to granular exceptions. Exception behavior depends on the Spring Security/Spring LDAP version and how the directory returns errors.

### `UserDetails` Flags Do Not Automatically Read Every LDAP Policy

`UserDetails` exposes status flags such as:

- `isAccountNonExpired()`
- `isAccountNonLocked()`
- `isCredentialsNonExpired()`
- `isEnabled()`

This is a **Spring Security-layer status model**. The LDAP provider cannot infer every flag unless a mapper reads the corresponding attributes and the server provides that data. When custom mapping is needed, implement `UserDetailsContextMapper` or a separate account-policy component and **test how the provider uses the result**. Never default all flags to `true` and assume the server already enforces everything.

### Distinguishing Spring Security Exceptions

| Exception | Meaning |
|---|---|
| `LockedException` | Account is locked |
| `DisabledException` | Account is disabled |
| `AccountExpiredException` | Account is expired |
| `CredentialsExpiredException` | Credentials/password expired |
| `BadCredentialsException` | Invalid credentials or generic auth error |

Use these in application adapters/services **only after determining status from a trusted source**. Never turn every `AuthenticationException` into `LockedException`; nor assume `LdapAuthenticationProvider` always distinguishes every AD/OpenLDAP diagnostic code accurately.

## 8. Designing an Independent State Classifier

To keep vendor-specific logic out of controllers, define an internal model:

```java
public record DirectoryAccountState(
        boolean locked,
        boolean disabled,
        boolean accountExpired,
        boolean passwordExpired,
        boolean passwordChangeRequired
) {}
```

A policy checker can map verified state to Spring Security exceptions:

```java
import org.springframework.security.authentication.AccountExpiredException;
import org.springframework.security.authentication.CredentialsExpiredException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.LockedException;

public final class AccountStatusPolicy {

    public void check(DirectoryAccountState state) {
        // Priority order is determined by application policy.
        if (state.disabled()) {
            throw new DisabledException("Account unavailable");
        }
        if (state.locked()) {
            throw new LockedException("Account unavailable");
        }
        if (state.accountExpired()) {
            throw new AccountExpiredException("Account unavailable");
        }
        if (state.passwordExpired() || state.passwordChangeRequired()) {
            throw new CredentialsExpiredException("Credentials unavailable");
        }
    }
}
```

This pattern shows **how to represent state**, not a complete LDAP attribute mapper. The data source for `DirectoryAccountState` must be implemented per server and rely strictly on trusted attributes/responses.

### Where to Invoke the Policy Checker

1. **Pre-bind check:** read account status to fail fast or support admin/UX workflows. Data can be stale; it does not replace the bind.
2. **Post-bind or when handling bind outcomes:** apply supplemental policies required by the application. If the server rejects the bind, locked/disabled/expired can be classified only when an adapter understands the server's response/control.

In both cases, **the server remains the final authority for bind**. If an account is locked between pre-check and bind, the bind must fail. This is a normal race condition that must be handled safely.

## 9. Never Turn a Pre-Check into the Sole Decision Maker

An anti-pattern is:

```text
Search account attributes
       │
       ├── sees enabled=true
       │
       ▼
Create session immediately
```

This flow skips password verification and suffers from a race condition. Another variant reads active status from a replica and skips binding if the pre-check says the user is active. Both are wrong.

Proper workflow:

- Locate the single unique DN within the approved scope.
- If status attributes are readable, use them for **pre-checks** or admin diagnostics.
- Verify credentials via user bind over TLS; the server enforces current policies.
- Create a session only after both bind and application policies succeed.
- If the server reports detailed status, have a product/version-appropriate adapter classify it; otherwise return a generic failure.
- Never use a cached `enabled=true` to bypass bind failures or lockouts.

**A successful search does not mean the account is active. A successful bind does not automatically mean the user may access every feature.**

## 10. Reading Status Attributes via `LdapTemplate`

If the directory permits the service account to read status, you can explicitly query the required attributes. The example below illustrates **reading metadata** from a user entry; it does not authenticate passwords:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class AccountStateReader {

    public record RawAccountState(
            String userAccountControl,
            String accountExpires,
            String lockoutTime,
            String computedControl,
            String pwdAccountLockedTime,
            String pwdReset
    ) {}

    private final LdapTemplate ldapTemplate;

    public AccountStateReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public RawAccountState readByUid(String uid) {
        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(2)
                .timeLimit(2000)
                .attributes(
                        "userAccountControl",
                        "accountExpires",
                        "lockoutTime",
                        "msDS-User-Account-Control-Computed",
                        "pwdAccountLockedTime",
                        "pwdReset")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<RawAccountState> mapper = attrs ->
                new RawAccountState(
                        value(attrs, "userAccountControl"),
                        value(attrs, "accountExpires"),
                        value(attrs, "lockoutTime"),
                        value(attrs, "msDS-User-Account-Control-Computed"),
                        value(attrs, "pwdAccountLockedTime"),
                        value(attrs, "pwdReset"));

        List<RawAccountState> results =
                ldapTemplate.search(request, mapper);
        if (results.size() != 1) {
            throw new IllegalStateException(
                    "Account status is not uniquely resolved");
        }
        return results.get(0);
    }

    private static String value(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
                ? null
                : String.valueOf(attribute.get());
    }
}
```

**This example illustrates reading raw metadata, not a query to copy verbatim for every server.** In practice:

- On AD, the object class and login attribute may be `user`/`sAMAccountName` instead of `inetOrgPerson`/`uid`.
- On OpenLDAP, AD attributes will not exist; request ppolicy attributes only when the schema/overlay supports them.
- Operational attributes may require explicit listing and dedicated read permissions.
- `countLimit(2)` detects multiple results when all arrive; still handle size-limit/referral/partial-result errors rather than treating a truncated response as unique.
- If an attribute is absent from results, never treat it as `false`/active; distinguish **absent**, **not readable**, **not supported**, and **malformed**.

## 11. Mapping AD Status to the Application Model

An AD adapter can read `userAccountControl` and `msDS-User-Account-Control-Computed` to construct `DirectoryAccountState`. Flag-decoding snippet:

```java
public final class AdAccountStateMapper {

    private static final int ACCOUNTDISABLE = 0x0002;
    private static final int LOCKOUT = 0x0010;

    private AdAccountStateMapper() {}

    public static boolean disabled(int userAccountControl) {
        return (userAccountControl & ACCOUNTDISABLE) != 0;
    }

    public static boolean locked(int computedControl) {
        return (computedControl & LOCKOUT) != 0;
    }
}
```

Do not guess a `LOCKOUT` bit inside `userAccountControl` and treat it as current lockout status; use the proper AD attribute/contract. Account expiry requires converting `accountExpires` as FILETIME per section 4; password expiry is a separate policy requiring its own data and rules.

For OpenLDAP ppolicy, build a dedicated adapter reading `pwdAccountLockedTime`, `pwdReset`, and relevant policy metadata. **Never reuse `AdAccountStateMapper` for OpenLDAP.**

## 12. Mapping OpenLDAP ppolicy Status to the Application Model

With OpenLDAP, the adapter must know whether the ppolicy overlay is active and which policy applies. A status record might include:

```text
pwdPolicySubentry
pwdAccountLockedTime
pwdReset
pwdChangedTime
pwdFailureTime
```

Steps:

1. Verify the server has the ppolicy overlay enabled and which policy entry applies to the user.
2. Verify the service account is allowed to read the required operational attributes.
3. Parse values according to the exact version's syntax and semantics.
4. Distinguish ppolicy locks from accounts disabled via separate schemas/ACLs.
5. Determine password expiry/grace/password reset from the effective policy, not `pwdChangedTime` alone.
6. Test response controls or bind results when the policy rejects logins.

Without the ppolicy overlay, the application cannot infer all lock/password-expiry states from a single common attribute name. Use the server's native management mechanisms or add an explicitly designed policy.

## 13. Exception Handling: Internal Detail, Generic Public Messages

For logging-in users, a message such as:

```text
Invalid username or credentials.
```

is usually safer than revealing "account is locked", "user is disabled", or "password has expired". Detailed reasons belong only in protected audits/logs or authorized admin consoles. In particular, never let the API become an **enumeration** tool revealing whether users exist, are disabled, or are locked.

Internal classification model:

```java
public enum DirectoryAuthenticationFailure {
    BAD_CREDENTIALS,
    ACCOUNT_LOCKED,
    ACCOUNT_DISABLED,
    ACCOUNT_EXPIRED,
    PASSWORD_EXPIRED,
    PASSWORD_CHANGE_REQUIRED,
    USER_NOT_FOUND,
    AMBIGUOUS_USER,
    DIRECTORY_UNAVAILABLE,
    TLS_FAILURE,
    UNKNOWN
}
```

A server-specific adapter can map verified diagnostics onto this enum. The HTTP layer returns only a generic response, while internal audit events record the category, source server, correlation ID, and timestamp per logging policy.

**Never write raw diagnostics containing DNs or sensitive data into general logs.** Never put passwords into exception messages, tracing tags, or metric labels.

## 14. Recovery: Who May Unlock or Re-Enable Accounts?

Login flows must never alter account state arbitrarily. Recovery belongs to identity administration:

| State | Typical action | Who performs it |
|---|---|---|
| Locked | Wait for lockout duration or unlock per procedure | Directory admin / approved workflow |
| Disabled | Verify reason, then re-enable if eligible | Account owner/admin |
| Account expired | Extend or reprovision per HR lifecycle | HR/IAM/Directory admin |
| Password expired | Secure password-change workflow | User via approved channel or helpdesk |
| Must change password | Complete password change before granting full session | User via password-change flow |
| Directory unavailable | Restore service/replica/TLS | Directory infrastructure team |

Never build a public controller like `/unlock?uid=...`. If an admin unlock/enable feature exists, require a dedicated admin role, server-side authorization checks, auditing of actor/reason/time/outcome, workflow confirmation, and endpoint protection. Never reset passwords or clear lockouts simply because a user retried login multiple times.

**An account locked by brute force is a security signal**, not a UX bug for the app to auto-unlock.

## 15. Lockout Policy, Retries, and Rate Limiting

When wrong passwords arrive repeatedly, the server may increment a failure counter and lock the account. An application that retries automatically makes matters worse.

- Never retry a bind with the same wrong password.
- Never fan out credentials across multiple domains/DCs without an explicit policy.
- Apply rate limiting by IP, normalized username, and appropriate risk signals.
- Avoid revealing lockout thresholds or account states to attackers.
- Use backoff for infrastructure failures; separate network errors from invalid credentials.
- Never retry blindly after a bind timeout, because the server may have processed the attempt while the response was lost.
- Never fire parallel binds for the same username without measuring lockout impact.

A bind failure caused by a directory outage should not count as a wrong password at the application layer. Conversely, wrong credentials must not be retried continuously as if they were network glitches.

## 16. Replicas, Caches, and Account-State Race Conditions

In multi-DC/replica topologies, account state may not replicate instantaneously. For example:

1. Admin disables a user on DC A.
2. Application reads status from replica B before replication completes.
3. B still returns `enabled` from stale data.
4. Bind to DC A is rejected.

This shows that **status pre-checks can be stale**. Principles:

- Target the appropriate endpoint for authentication and let bind verify credentials and policies.
- Never use a cached active status to skip binding.
- When reading status, record the source DC, timestamp, and freshness.
- Do not equate `lockoutTime` on a replica with live status without understanding AD semantics.
- When failing over to another DC, test consistency and lockout behavior.
- Any "active" cache must have a short TTL and never authorize sensitive actions.
- When status cannot be determined due to timeout/ACL/partial results, return `UNKNOWN` or directory unavailable rather than assuming active.

**A race between search and bind is always possible.** The final bind must decide whether to accept or reject credentials at execution time.

## 17. Testing Account States with an Appropriate Directory

Mocking `LdapTemplate` only tests code flow; it does not prove AD/OpenLDAP enforces lockout/expiry as configured. Use a lab with **real policies** and resettable test users.

| Test case | How to set up in lab | Expected outcome |
|---|---|---|
| Active account | User enabled, not expired | Correct password binds successfully |
| Wrong password | Supply wrong credentials | Rejected; failure counter increments per policy |
| Locked account | Hit lockout threshold or admin lock | Bind rejected; classified by server adapter if present |
| Disabled account | Disable account via admin tool | Bind rejected; status reader observes flag if permitted |
| Account expired | Set expiry in the past | Server rejects per policy |
| Password expired | Set password age beyond policy | Bind/policy control reflects behavior |
| Must change password | Enable reset/change-required state | Do not grant full session until completed |
| Grace login | Configure ppolicy grace if available | Do not confuse grace warning with normal password |
| Attribute ACL denied | Service account cannot read status | Status is `UNKNOWN`; never inferred active |
| Missing ppolicy | Disable overlay in OpenLDAP lab | Adapter does not assume ppolicy attributes exist |
| AD diagnostic mapping | Capture AD lab responses per version | Map only verified codes |
| Replica lag | Disable/lock on DC A, read DC B | Stale pre-check does not bypass bind |
| Bind race | Lock user between search and bind | Bind fails; no session created |
| TLS failure | Wrong CA/hostname certificate | Fail closed; never send plaintext password |
| Referral/partial | Server returns partial results | Never treat missing attribute as false/active |
| No user / duplicate | Zero or two matching DNs | Never bind the wrong principal |
| Log hygiene | Run login success and failure | No passwords or raw sensitive diagnostics logged |
| Enumeration | Probe non-existent, locked, disabled users | Public responses remain neutral |

### Unit Test for the `ACCOUNTDISABLE` Bit

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ActiveDirectoryFlagsTest {

    @Test
    void detectsDisabledFlagWithoutTreatingOtherBitsAsDisabled() {
        assertTrue(ActiveDirectoryFlags.isDisabled(0x0002));
        assertTrue(ActiveDirectoryFlags.isDisabled(0x0202));
        assertFalse(ActiveDirectoryFlags.isDisabled(0x0200));
    }
}
```

This unit test verifies the bitmask. It **does not** prove an account is locked/expired or that the server will reject binds. Dedicated integration tests are required for each state.

## 18. Layer-by-Layer Troubleshooting

| Symptom | Possibilities | Investigation steps |
|---|---|---|
| No user can log in | Bind account/search base/TLS/server outage | Check search service, TLS, DNS, availability |
| Only one user cannot log in | Wrong password or account state | Check internal diagnostics and authorized admin tools |
| Admin unlocked account yet app still says locked | Replica/cache or different DC | Verify bind endpoint, replication, TTL |
| Status attributes never appear | Missing schema/overlay or ACL | Check server capabilities and read permissions |
| AD returns `data 775` | Likely lockout diagnostic | Only a verified AD adapter should classify it |
| Spring Security returns only `BadCredentials` | Provider collapses errors or diagnostic unexposed | Inspect cause chain/version; add custom classifier if needed |
| Password expired yet UI says wrong password | Policy control/diagnostic unmapped | Implement server-aligned password-change flow |
| User disabled yet bind still succeeds | Unexpected server/policy/bind route | Verify DC, account flags, and test policy |
| TLS error reported as wrong password | Overly broad exception catch | Separate transport/TLS errors from credential failures |
| Many accounts locked after deploy | Retries or service using wrong credentials | Halt retries, inspect secrets/rotation and request rate |

During widespread incidents, do not ask every user to reset passwords before ruling out infrastructure failures. An expired certificate or mis-rotated bind service password can break all logins.

## 19. Scenario Exercise

A Spring Boot application uses `LdapBindAuthenticationManagerFactory` to find users by `uid` under `ou=people`. Its LDAP service has two environments:

- **AD:** has `userAccountControl`, `accountExpires`, `lockoutTime`, and `msDS-User-Account-Control-Computed`.
- **OpenLDAP:** uses the ppolicy overlay with `pwdAccountLockedTime` and `pwdReset` when policy applies.

Several users report "wrong password", while administrators confirm some accounts are locked or have expired passwords.

Answer the following:

1. Why can't one common attribute detect locked/disabled/expired across both AD and OpenLDAP?
2. Distinguish account locked, disabled, account expired, and password expired.
3. What value does AD's `ACCOUNTDISABLE` bit have? Why can't it indicate lockout?
4. Why does `lockoutTime` differ from a server-computed current lockout state?
5. Which epoch does `accountExpires` use, and what two special values commonly mean never-expire?
6. Which attributes/controls can OpenLDAP ppolicy provide? Why must you verify the overlay and ACLs?
7. Why must bind execute after search and act as the final authority?
8. Does `UserDetails.isAccountNonLocked()` automatically read all AD/OpenLDAP attributes?
9. When is an adapter needed to map AD diagnostics `data 775`/`533`/`532`/`701`/`773`?
10. Why shouldn't clients be told an account exists but is locked?
11. A replica reports active while the authenticating DC returns locked; which source should the system trust?
12. What tests are needed to prove password expiry, lockout, disable, TLS, and log hygiene?

**Guidance:** the status model needs server-specific adapters. AD uses AD bits/attributes; OpenLDAP uses ppolicy when the overlay is active. Status pre-checks assist diagnostics and app policy only; real binds over TLS remain the credential-verification step. Public errors must stay neutral while internal logs store verified categories.

## 20. Implementation Checklist and Summary

Before releasing LDAP authentication:

- [ ] Distinguish **locked**, **disabled**, **account expired**, **password expired**, and **must change password**.
- [ ] Confirm directory product/version, schema, overlays, and account policies.
- [ ] Search DNs under a fixed base/scope with safe filters and require exactly one entry.
- [ ] Bind using the user's DN and entered password over verified LDAPS/StartTLS.
- [ ] Never read `userPassword` for manual comparison and never accept empty passwords.
- [ ] Treat status attributes as pre-checks/diagnostics; never use stale caches to skip binding.
- [ ] Build separate adapters for AD/OpenLDAP or other servers; never infer semantics from attribute names alone.
- [ ] If parsing diagnostic codes, scope them to product/version and test real responses.
- [ ] Do not assume Spring Security maps every server state to granular exceptions automatically.
- [ ] Throw `LockedException`, `DisabledException`, `AccountExpiredException`, or `CredentialsExpiredException` only from verified state.
- [ ] Keep public messages neutral; keep internal logs controlled without passwords or raw sensitive diagnostics.
- [ ] Establish authorized, audited unlock/enable/reset workflows.
- [ ] Enforce rate limiting, never retry failed credential binds, and prevent retries from causing lockouts.
- [ ] Test lockout, disable, expiry, password change, ACLs, replica lag, TLS, and concurrent binds.
- [ ] When status is unreadable or search/bind fails to complete, handle as `UNKNOWN`/directory unavailable rather than defaulting to active.

### Technical References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html).
- [Spring Security — Core Authentication and Account Status Exceptions](https://docs.spring.io/spring-security/reference/servlet/authentication/index.html).
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/).
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).
- [Microsoft Learn — User-Account-Control Attribute](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/useraccountcontrol-manipulate-account-properties).
- [Microsoft Learn — Account Lockout Policy](https://learn.microsoft.com/en-us/windows/security/threat-protection/security-policy-settings/account-lockout-policy).
- [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin26/overlays.html).

**Conclusion:** handling locked, disabled, or expired accounts in **Spring Security LDAP** requires relying on the policies and signals provided by the directory server. AD and OpenLDAP use different attribute models; Spring Security cannot infer every state without appropriate mappers and adapters. Let binds over TLS verify credentials, use status readers to assist policies and diagnostics, classify errors accurately per server/version, keep public responses neutral, and test real states in a lab.
