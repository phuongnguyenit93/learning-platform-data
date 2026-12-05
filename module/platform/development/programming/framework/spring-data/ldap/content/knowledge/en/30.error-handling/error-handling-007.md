# ReferralException, PartialResultException, and Incomplete Results

In **SPRING_DATA_LDAP**, Java applications access LDAP directory services using Spring Data LDAP repositories, `LdapTemplate`, and entities mapped from entries with a DN (*Distinguished Name*), `objectClass`, schema, and attributes. When searching a small branch of a directory, an application normally receives entries and maps them to DTOs. However, in a directory spanning multiple domains, multiple naming contexts, or routing references to other LDAP servers, a query can also encounter a **referral** or a **continuation reference**.

The danger is not merely that an exception is thrown: **the application may see only part of the results and still assume the list is complete**. For a directory display, missing results are confusing; for account inventories, user syncs, group mapping for authorization, or data deletion decisions, treating "missing data" as "data does not exist" can cause severe bugs.

This lesson belongs to the **Error Handling** chapter and clearly explains the difference between `javax.naming.ReferralException`, `javax.naming.PartialResultException`, and the runtime exceptions translated by Spring LDAP; the meaning of the three modes `ignore`/`follow`/`throw`; how to configure `LdapContextSource` and `LdapTemplate`; trust boundaries when following referrals; and how to handle incomplete results without reporting false success.

Learning objectives:

- Understand referral responses and search continuation references in LDAPv3.
- Know why `ReferralException` can appear while **iterating** `NamingEnumeration`, not only when calling `search()`.
- Distinguish `PartialResultException` from an empty search and from size/time limit errors.
- Understand the effect **and risks** of `setIgnorePartialResultException(true)`.
- Design a **strict completeness** or **explicitly labeled best-effort** policy tailored to each business case.
- Verify endpoints, TLS, credentials, ACLs, DN scope, and referral hops across multiple directories.
- Write integration tests proving both complete and incomplete scenarios.

## 1. What Is a Referral and When Does It Appear?

LDAP organizes a directory as a tree of entries. A single server does not necessarily hold all data for every domain or naming context. If an operation reaches into a part of the tree managed by another server, the server can return an **LDAP URL** telling the client where to continue.

Example topology:

```text
                     Java Client
                          |
                          v
              LDAP server A (dc=example,dc=org)
                    /               \
                   v                 v
        ou=employees             ou=partners
        data on A                referral to server B
                                      |
                                      v
                        LDAP server B (dc=partner,dc=org)
```

An LDAP URL returned by the server may look like:

```text
ldap://ldap-partner.example.org:389/ou=people,dc=partner,dc=org
```

That URL is **a pointer to another directory**, not an ordinary user entry. It can carry a host, port, base DN, attributes, scope, or filter per LDAP URL syntax. The client must decide whether to follow it and with which identity.

In LDAPv3 there are two related but distinct situations:

| Type | Timing | Content |
|---|---|---|
| **Referral result** | Server cannot execute the operation at the requested location and returns result code `referral (10)` | LDAP result containing a list of referral URLs |
| **SearchResultReference** (*continuation reference*) | While iterating a **search** spanning multiple branches | Search results consist of normal entries **interleaved** with references to places to keep searching |

Example:

```text
Search dc=example,dc=org, scope=SUBTREE
   |
   +-- SearchResultEntry: uid=lan,ou=employees,...
   +-- SearchResultEntry: uid=binh,ou=employees,...
   +-- SearchResultReference: ldap://ldap-partner.../ou=people,...
   +-- SearchResultDone
```

**Seeing two entries does not mean you have read the whole directory.** If there is an unfollowed continuation reference, the list received from server A is complete only **within the scope server A processed**, not complete for the goal of "every user across every branch."

### 1.1. Referrals Differ from Aliases and DNs

- **DN:** an entry's name in the LDAP namespace, e.g., `uid=lan,ou=people,dc=example,dc=org`.
- **Alias:** an entry pointing to another entry in the same namespace under alias dereferencing semantics; alias configuration differs from referrals.
- **Referral:** a mechanism returning LDAP URLs, typically pointing to another server or naming context.
- **LDAP URL:** includes endpoint and search details, and **cannot** be directly replaced by `LdapName`.

Do not confuse `ContextSource.base` with a referral target. Setting a base DN in Spring LDAP specifies the tree portion relative to which the context runs; it **does not guarantee** the entire subtree is served on one physical server.

## 2. JNDI Handles Referrals via ignore, follow, or throw

The JNDI LDAP provider reads the `Context.REFERRAL` setting, corresponding to the environment key `java.naming.referral`:

```java
import javax.naming.Context;
import java.util.Hashtable;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.REFERRAL, "ignore"); // Or "follow", "throw".
```

Three modes:

| Mode | Meaning | Trade-off |
|---|---|---|
| `ignore` | Tells the provider not to follow referrals | Results may miss branches; some servers/providers still throw `PartialResultException` |
| `follow` | Provider tries to follow referrals automatically | May contact extra LDAP hosts, take extra time, hit ACL/TLS/DNS/credential issues; requires strict trust-boundary controls |
| `throw` | Throws JNDI `ReferralException` for the application to decide | Must manually manage contexts, referral URLs, hop limits, credentials, and resources |

Per JNDI documentation, the default is `ignore` if unconfigured. When set to `ignore` with LDAPv3, the provider may send the **Manage Referral / ManageDsaIT control** to the server to treat referral entries as ordinary entries. If the server still returns referrals or continuation references without honoring the control, the provider may throw `PartialResultException`. Therefore:

> `ignore` is not a promise that searches will always succeed or return complete data.

With `follow`, the provider can follow referrals after returning local search entries. With `throw`, a `ReferralException` associated with a continuation reference may occur **at the end of iteration**, after several normal entries. This behavior differs from a referral result that immediately redirects the operation.

### 2.1. Configuration in Spring LDAP

`LdapContextSource` extends `AbstractContextSource` and supports:

```java
LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setReferral("ignore"); // "follow" or "throw" when approved by design.
```

`source.setReferral("ignore")` affects the **provider/JNDI context**; it is not an on/off switch for all `LdapTemplate` exceptions. Downstream, `LdapTemplate` also has its own flag deciding whether to **ignore** a `PartialResultException` once raised.

Do not create a new `LdapContextSource` per request just to switch referral modes. Choose the policy by **business use case, directory, and permission boundary**, and configure explicit beans/qualifiers. If different modes are required, use dedicated contexts/templates instead of mutating shared bean properties while requests are in flight.

## 3. ReferralException: Request to Handle Redirection

In JNDI:

```text
javax.naming.ReferralException
    |
    +-- javax.naming.ldap.LdapReferralException (provider/JNDI)
```

`ReferralException` provides APIs to handle referrals:

- `getReferralInfo()`: retrieves reference details, typically an LDAP URL or provider-supplied structure.
- `getReferralContext()` or `getReferralContext(env)`: obtains a context to the referral target.
- `skipReferral()`: skips the current referral and checks if another referral remains.
- `retryReferral()`: retries the current referral after adjusting details.

These are **JNDI-layer** APIs. When using Spring `LdapTemplate`, checked JNDI `NamingException`s are usually converted into **runtime exceptions** in package `org.springframework.ldap`, such as `org.springframework.ldap.ReferralException` or `org.springframework.ldap.LdapReferralException`. The runtime wrapper does not share the same referral-context handling contract as the checked JNDI exception.

**Do not write `catch (javax.naming.ReferralException)` around `ldapTemplate.search(...)` expecting to catch every referral.** On standard Spring LDAP paths, check the Spring runtime exception type or root cause. To control the referral lifecycle via `getReferralContext()`, you generally need a direct JNDI path or a specialized provider integration.

### 3.1. ReferralException Can Occur Mid-Iteration

JNDI example that **intentionally avoids auto-following** to observe the exact failure point:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.PartialResultException;
import javax.naming.ReferralException;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class ReferralProbe {

    public static void main(String[] args) throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldaps://ldap.example.org:636");
        env.put(Context.REFERRAL, "throw");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
                "cn=reader,ou=service,dc=example,dc=org");
        env.put(Context.SECURITY_CREDENTIALS,
                System.getenv("LDAP_BIND_PASSWORD"));

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});

        DirContext context = new InitialDirContext(env);
        NamingEnumeration<SearchResult> results = null;

        try {
            results = context.search(
                    "dc=example,dc=org",
                    "(objectClass=inetOrgPerson)",
                    controls);

            // hasMore() OR next() may throw NamingException/referral.
            while (results.hasMore()) {
                SearchResult entry = results.next();
                System.out.println("local entry: " + entry.getName());
            }
        } catch (ReferralException ex) {
            // Seeing local entries does not mean the whole directory was read.
            // Do not blindly follow unverified URLs!
            throw new IllegalStateException(
                    "Referral must be handled under trust policy", ex);
        } catch (PartialResultException ex) {
            throw new IllegalStateException(
                    "JNDI returned only partial results", ex);
        } finally {
            if (results != null) {
                results.close();
            }
            context.close();
        }
    }
}
```

This example targets an **LDAP test directory**, assuming a valid server URL, CA/truststore, and password via environment variable. Do not enable debug logging that prints credentials. The code intentionally **stops** upon encountering a referral rather than following it; it is an error observer, **not a complete cross-directory search engine**.

Key takeaway: `try/catch` wraps both `context.search(...)` and the `while (results.hasMore())` loop. Catching errors only on `search` can miss a `ReferralException` arriving **after the initial entries**.

### 3.2. When You Must Follow Referrals Manually with JNDI

Safe design-level workflow:

1. Catch `ReferralException`, read referral information from the provider, and treat it as **untrusted data**.
2. Parse the LDAP URL and enforce an **allowlist of hosts/ports/protocols/naming contexts**; ensure TLS certificate and hostname verification are enabled.
3. Cap hop counts, target counts, search time, and result size, and handle cycles.
4. Pick **least-privilege credentials specific** to the target; never forward server A's bind password to server B by default.
5. Call `getReferralContext(env)` only after policy approves the target; re-run the operation with appropriate parameters.
6. Close contexts/enumerations properly and track success/failure per partition.
7. If any target cannot be read, return an **INCOMPLETE/FAILED** status rather than collapsing it into "user not found."

Oracle JNDI documents that parameterless `getReferralContext()` can inherit the environment from the prior context, **including security credentials**. With automatic `follow`, the provider may also reuse original credentials on referral targets depending on configuration. Therefore, **credential forwarding** is a real security concern, not merely a network quirk.

**Do not build manual logic using `ex.getReferralInfo().toString()` concatenated with arbitrary URLs.** Referral info structure is provider-defined; an LDAP URL must be parsed and validated properly. For sensitive workloads, explicitly configuring a list of permitted directories and querying each endpoint can be easier to audit than dynamic referral following.

## 4. PartialResultException: Were Complete Results Returned?

In JNDI:

```text
javax.naming.PartialResultException
```

This is a `NamingException` indicating that the provider **could not return all results that might exist**. With LDAP, it typically appears when referrals cannot be resolved—for example, when the server still returns continuation references despite `ignore` mode.

In Spring LDAP, the error is translated to runtime:

```text
org.springframework.ldap.PartialResultException
```

The two classes have **the same name in two different packages**. When catching it in a service layer using `LdapTemplate`, import the **Spring** type:

```java
import org.springframework.ldap.PartialResultException;
```

### 4.1. "Partial" Is Different from "Not Found"

Example query finding members of `cn=admins`:

```text
LDAP partition A:
  uid=lan,ou=employees,...
  uid=binh,ou=employees,...

LDAP partition B (referred to):
  uid=mai,ou=partners,...

If only partition A is read, results = [lan, binh].
If the goal is all of A + B, this result is INCOMPLETE.
```

Do not infer:

```text
uid=mai not seen in list
=> uid=mai does not exist
=> safe to delete account / grant access / revoke data
```

Instead:

```text
uid=mai not seen in scanned sources
+ unresolved referral present
=> NOT ENOUGH INFORMATION to conclude uid=mai does not exist.
```

For an API whose contract is "find users strictly within the internal OU", if the internal OU is **authoritative** and external referrals need not be followed, the application may treat that scope as complete **for that defined contract**. However, for an API claiming "find everyone across the entire forest", that same list cannot be treated as a global result.

### 4.2. PartialResultException Does Not Tell You How Much Is Missing

Do not assume the error means "50% of data was returned" or "only one entry is missing." The exception carries no reliable percentage. Data may have been delivered to callbacks or the enumeration **before the error surfaced**, with no guarantee it covers all partitions.

Other exceptions can also lead to missing results, such as size/time limits, ACLs, referral loops, server downtime, or expired paged-results cookies. **Do not rely solely on the absence of `PartialResultException` to prove result completeness.**

## 5. LdapTemplate.setIgnorePartialResultException(true): Effects and Risks

Spring LDAP provides:

```java
LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
ldapTemplate.setIgnorePartialResultException(true);
```

Per Spring LDAP Javadoc, the default flag is **`false`**. When set to `true`, `LdapTemplate` ignores JNDI `PartialResultException` during searches—a workaround historically used for Active Directory topologies with tricky referral behavior.

**What this flag does NOT do:**

- Does not automatically follow referrals to other targets.
- Does not fetch entries from unreachable partitions.
- Does not fix DNS, TLS, ACL, or wrong bind credential errors.
- Does not guarantee the returned `List<T>` contains **all** expected results.
- Does not expose a `partial=true` flag to callers when an exception was ignored.

When ignored, the template may return **whatever entries were collected up to the error**, or no matching entries from the portion scanned. Callers must not treat that as a complete directory listing.

### 5.1. Two Configurations, Two Different Contracts

**Strict configuration (recommended default for workflows requiring completeness):**

```java
LdapTemplate strictTemplate = new LdapTemplate(contextSource);
strictTemplate.setIgnorePartialResultException(false);
strictTemplate.setIgnoreSizeLimitExceededException(false);
strictTemplate.setIgnoreNameNotFoundException(false);
```

**Configuration for an intentional best-effort screen:**

```java
LdapTemplate bestEffortTemplate = new LdapTemplate(contextSource);
bestEffortTemplate.setIgnorePartialResultException(true);

// Do not call this template from inventory/authorization flows requiring full data.
```

If `ignorePartialResultException=true` is enabled, **callers cannot tell from the return value whether a given call was partial**. Therefore, the API must have a fixed contract like "local region listing / does not guarantee full forest", and should never emit `complete=true` per invocation unless provable.

Do not change an application-wide `LdapTemplate` bean to `ignore=true` just to silence exceptions on one UI screen; doing so silently changes the semantics of other features such as directory sync or group authorization checks.

### 5.2. Default Warning Regarding SizeLimitExceededException

`LdapTemplate` also has:

```java
ldapTemplate.setIgnoreSizeLimitExceededException(false);
```

Current Spring LDAP Javadoc states that **`ignoreSizeLimitExceededException` defaults to `true`** (because some searches deliberately set a count limit). Consequently, **a search that does not throw `PartialResultException` is not enough to guarantee completeness**: results may have been truncated under the default policy without the author noticing.

If business logic needs **every entry in scope**, verify `SearchControls.countLimit`, server-side administrative size limits, time limits, paging policies, and how infrastructure reports limit errors. Setting `ignoreSizeLimitExceededException=false` prevents silently swallowing size-limit errors when the server/provider raises an exception, though it does not replace pagination or snapshot consistency.

**Example:** `.countLimit(100)` deliberately caps results at 100. Even with no exception thrown, it only means "at most 100 entries", **not** "the directory only has 100 entries."

## 6. Choosing a Policy per Business Use Case

Recommended distinctions:

| Business Case | Required Completeness Level | Sensible Strategy |
|---|---|---|
| Name autocomplete inside an internal OU | Best effort acceptable | Clear base limit, return at most N suggestions, never infer forest-wide uniqueness |
| Directory page within one authoritative domain | Complete **within that domain** | Query domain directly, check ACLs/limits, do not promise whole forest |
| Account listing for audit | Complete within audit scope | Strict; if a partition fails, report incomplete/failed |
| Sync all accounts across multiple domains | Complete or explicitly checkpointed | Fan out to trusted sources, record completion per source, reconcile |
| Checking "user X does not exist in organization" | Complete data across all relevant sources | Never conclude `false` from a partial search |
| Computing group membership for authorization | High security requirement | Use authoritative source, fail closed if group lookup is incomplete; clear nested/primary group rules |
| Deleting target records absent from LDAP | Extremely sensitive to false negatives | Do not delete if any relevant source did not complete |

The key is **defining completeness by contract**:

```text
complete = all sources responsible for the defined scope
           were queried/checked successfully
           with verified filter/scope/ACLs/limits.
```

Not every API needs to search **every entry on every LDAP server**. However, you must know clearly **which source is authoritative** for each request and never label results "complete" when referrals or partitions remain unresolved.

## 7. Spring LDAP Configuration: Strict Defaults

Example with Spring Boot + Java 17 using a dedicated `LdapContextSource` for an internal directory, an LDAPS endpoint, a read-only account, and an `LdapTemplate` configured to surface errors.

**`DirectoryConfiguration.java`**

```java
package com.example.ldap;

import java.util.Map;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean("internalContextSource")
    LdapContextSource internalContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setReferral("ignore");
        source.setPooled(false); // Avoid unintentionally mixing native JNDI pooling.
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "3000",
                "com.sun.jndi.ldap.read.timeout", "5000"));
        return source;
    }

    @Bean("strictLdapTemplate")
    LdapTemplate strictLdapTemplate(
            @Qualifier("internalContextSource")
            LdapContextSource source) {

        LdapTemplate template = new LdapTemplate(source);
        template.setIgnorePartialResultException(false);
        template.setIgnoreSizeLimitExceededException(false);
        template.setIgnoreNameNotFoundException(false);
        return template;
    }
}
```

**`application.yml` — illustrates secret references only**

```yaml
app:
  ldap:
    url: ldaps://ldap.internal.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=directory-reader,ou=service,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

**Understand what the configuration means:** `source.setReferral("ignore")` means the service's scope **does not actively follow referrals**. Combining it with `setIgnorePartialResultException(false)` allows surfacing an error when the provider receives a referral it cannot handle. Still, `ignore` together with ManageDsaIT does not make every referral throw an exception in all scenarios; a normal return **only supports conclusions for a verified authoritative source**.

Do not use a single `source.setReferral("follow")` setting to turn the whole system into "safe cross-domain search" before checking TLS, credential forwarding, hop limits, ACLs, and DN uniqueness.

### 7.1. If You Have Two Policies, Use Two Beans

To avoid side effects from mutating flags at runtime:

```java
@Bean("suggestionLdapTemplate")
LdapTemplate suggestionLdapTemplate(
        @Qualifier("internalContextSource")
        LdapContextSource source) {
    LdapTemplate template = new LdapTemplate(source);
    template.setIgnorePartialResultException(true);
    return template;
}
```

This snippet is an **additional method inside the configuration class** above. Creating two templates does not create two LDAP endpoints; both share one `ContextSource` and therefore share the same `Context.REFERRAL` policy. To use `follow`/`throw` for a specific use case, define a **separate** explicitly configured context source.

`suggestionLdapTemplate` is only appropriate for **best-effort** APIs that clearly do not need data from referrals. **Never** use it for organization-wide user counts, authorization decisions, or deleting records based on entry absence.

## 8. Service Classifies Errors Instead of Returning an Empty List

A common mistake:

```java
// DO NOT do this:
try {
    return ldapTemplate.search(query, mapper);
} catch (Exception ex) {
    return List.of(); // Turns an LDAP outage/referral into "no users".
}
```

A better design translates connection-layer exceptions into **business-meaningful errors**, distinguishing:

- No matching entries found **after a complete query against an authoritative source**.
- Incomplete read due to referrals, limits, or timeouts.
- Misconfigured bind/ACL/schema.
- Transient LDAP server disconnect, eligible for controlled retry.

### 8.1. Domain Exception Signaling Incompleteness

**`DirectoryIncompleteException.java`**

```java
package com.example.ldap;

public class DirectoryIncompleteException extends RuntimeException {
    public DirectoryIncompleteException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

**`DirectorySearchService.java`**

```java
package com.example.ldap;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.ReferralException;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(
            @Qualifier("strictLdapTemplate") LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUidsWithinAuthoritativeOu(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("surname must not be blank");
        }

        LdapQuery search = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname);

        AttributesMapper<String> mapper = attrs ->
                (String) attrs.get("uid").get();

        try {
            return ldapTemplate.search(search, mapper);
        } catch (PartialResultException | ReferralException ex) {
            throw new DirectoryIncompleteException(
                    "LDAP query did not cover the full scope", ex);
        } catch (SizeLimitExceededException | TimeLimitExceededException ex) {
            throw new DirectoryIncompleteException(
                    "LDAP query hit a limit before completing", ex);
        }
    }
}
```

In the code above:

1. `PartialResultException` and `ReferralException` are **runtime exceptions in `org.springframework.ldap`**, distinct from JNDI's `javax.naming.*` classes.
2. `.where("sn").is(surname)` builds a properly escaped filter from input data, preventing LDAP filter injection from string concatenation.
3. The service never returns an empty list on error; callers know **not to use the result to conclude a user is absent**.
4. Other errors such as `CommunicationException`, `AuthenticationException`, or `NoPermissionException` are **not turned into "not found"**; the API/global error handler classifies them separately.
5. The method still means **"within the authoritative OU"** only. A successful query does not automatically ensure forest-wide completeness if search policy does not cover other partitions.

The example assumes entries have a single-valued `uid` visible to the bind account. When `uid` is missing or hidden by ACLs, the mapper may throw an error and should be handled as a data/permission error rather than silently returning `null` and assuming the entry does not exist.

### 8.2. Do Not Turn Incomplete Results into 404

For an HTTP API:

```text
GET /api/people?sn=Nguyen
    |
    +-- LDAP search complete, list=[] -> 200 [] (no matches in scope)
    |
    +-- Unresolved LDAP partial/referral -> meaningful error, e.g., 503
    |
    +-- Insufficient LDAP ACLs -> system/permission error, do not fake 404
    |
    +-- Invalid query due to input -> 400 per API validation
```

`503 Service Unavailable` can be suitable when the directory dependency cannot supply the required data at that time. `502 Bad Gateway` may also fit a gateway depending on architecture; this is an **API convention**, not an LDAP result code. If clients are permitted to consume partial data, design an explicit response contract with fields like `complete=false`, `coveredSources`, and `failedSources`, rather than returning HTTP 200 with a bare list.

Example best-effort JSON contract:

```json
{
  "complete": false,
  "scope": "employee-directory",
  "coveredSources": ["domain-a"],
  "failedSources": ["domain-b"],
  "items": [
    {"uid": "lan", "displayName": "Lan Nguyen"}
  ]
}
```

**Do not use that response as the sole input for account audits or deletions** when `complete=false`. The chosen fields are an illustrative application-defined contract, not a default response from `LdapTemplate`.

## 9. Not Every Missing Result Throws PartialResultException

A completeness checklist must consider multiple causes:

| Scenario | Common Error / Symptom | What to Understand |
|---|---|---|
| JNDI mode `ignore` still hits continuation reference | `javax.naming.PartialResultException`; Spring translates to runtime counterpart | Part of results was not traversed |
| Mode `throw` hits referral | `javax.naming.ReferralException` (JNDI) | Must handle referral or declare incomplete |
| Mode `follow` with unreachable referral target | Communication/authentication/naming error may occur | Do not infer empty; identify which partition failed |
| Server enforces size limit | `SizeLimitExceededException` or provider-truncated results | Not guaranteed to have all entries |
| Server time limit | `TimeLimitExceededException` or request timeout | Do not treat received portion as complete |
| Client sets `countLimit(100)` | At most 100 entries, possibly no exception | Query contract is bounded; do not conclude only 100 exist |
| Paged-results cookie expired | Control/cookie error or connection no longer in same session | Batch incomplete despite reading several pages |
| ACL hides entry/attribute | Search may return no entry or omit attributes | "Not visible" differs from "does not exist" |
| Base DN does not exist | `NameNotFoundException` if not ignored | Search misconfigured or branch moved |
| Referral loop / hop limit | Provider error or referral limit exceeded | Do not retry infinitely |
| Entry DN changed mid-scan | Entry may be skipped or duplicated depending on server/paging | No global snapshot by default |

In particular, `LdapTemplate`'s default `ignoreSizeLimitExceededException=true` can silently truncate workflows unexpectedly. When a full inventory is required, **explicitly configure policies for every limit** and test against a real server.

**An API with fewer results is not necessarily a broken API**: if the contract only asks for up to 20 suggestions from a fixed branch, a list of 20 is a valid response **for a suggestion API**. The problem is treating that list as a full copy of the directory.

## 10. Active Directory, Multiple Domains, and Global Catalog

In Active Directory (AD), a forest can contain multiple domains/naming contexts. A subtree search through one domain controller can encounter referrals to other domains. Spring LDAP specifically documents cases where automatic AD referral following does not behave as expected, resulting in `PartialResultException`.

**Do not use the `ignorePartialResultException(true)` workaround as the primary design for tasks requiring the whole forest.** Better approaches include:

- **Search the exact authoritative domain/naming context** when business logic only needs that domain.
- **Search via Global Catalog** (commonly LDAP port 3268 or LDAPS port 3269) if AD infrastructure and attribute requirements fit. GC holds a **partial attribute set** and has AD-specific group/permission behavior; do not assume every attribute of every entry is present.
- **Declare trusted domain endpoints explicitly**, query each domain with approved credentials/ACLs, and aggregate results alongside per-source completion state.
- For syncs that must not miss changes, use **change tracking / incremental sync mechanisms** supported by AD/the backend plus reconciliation, not a single full-tree search alone.
- For nested groups, primary groups, or AD-specific group memberships, verify matching rules, `memberOf`/`tokenGroups`, and ACL limits before using them for authorization.

A full DN may **not be unique across two independent directories** in the way a multi-tenant application expects. When aggregating multiple sources, attach a **directory/source ID** and, where available, a backend-stable entry ID to each result; do not merge entries solely by `uid`.

### 10.1. When Is follow Appropriate?

`source.setReferral("follow")` can be appropriate when:

- Referral targets **all reside within a trusted network/endpoint set**.
- TLS/hostname validation and credential-forwarding policies have been reviewed.
- Referral depth, retries, timeouts, multi-source results, and ACLs are controlled.
- Tests prove results are genuinely complete within the business scope.

Do not enable `follow` for arbitrary search input using a high-privilege bind account. Referral URLs come from the server and could point to unexpected endpoints. Choosing `follow` does not replace network allowlists, TLS, and monitoring.

## 11. Fan-Out Design: Avoiding Dynamic Referral Dependencies

When aggregating across multiple **known** directories, an auditable approach is configuring an explicit list of sources:

```text
                         DirectoryAggregationService
                          /           |             \
                         v            v              v
                Source A            Source B          Source C
                domain-a            domain-b          partner-x
                LDAPS               LDAPS             LDAPS
                  |                   |                 |
                COMPLETE            FAILED           COMPLETE
                  \                   |                 /
                   +------------------+----------------+
                                      |
                                      v
                Overall result: INCOMPLETE (do not report SUCCESS)
```

Instead of one `LdapTemplate` opaque-following arbitrary URLs, each source has:

1. A fixed LDAP endpoint/naming context and source ID.
2. Least-privilege bind identity/credentials and its own TLS policy.
3. Verified search base, filter, returning attributes, and limits.
4. Per-source status: `COMPLETE`, `INCOMPLETE`, or `FAILED`.
5. Deduplication policy based on source/entry identity, not just `uid`.
6. Per-source timeouts, retries, circuit breakers, and observability.

Example Java model illustrating **the data contract only**, not a complete LDAP aggregator:

```java
public enum SourceStatus {
    COMPLETE,
    INCOMPLETE,
    FAILED
}

public record SourceBatch<T>(
        String sourceId,
        SourceStatus status,
        java.util.List<T> entries
) {}

public record AggregationReport<T>(
        boolean complete,
        java.util.List<SourceBatch<T>> sources
) {}
```

A report has `complete=true` only when **every required source** is complete under business policy; never drop a timed-out source from the list and report that all remaining sources succeeded.

**Be careful with side effects:** if you iterate an LDAP stream and write entries one by one into a target database, a `PartialResultException` at the end of the enumeration leaves some entries already written. Use staging, batch status, checkpoints, idempotency, and commit/reconciliation mechanisms; do not just catch an exception at the end and assume the destination system is untouched.

## 12. Partial Results and the Risk of Wrong Authorization Decisions

A sensitive example: an application checks whether a user belongs to `cn=app_editors` by searching LDAP groups. If the source holding the group is referred to another domain:

```text
LDAP A: finds user Lan
LDAP B: holds group app_editors, but is unreachable

Wrong:
  findGroups(Lan) -> []
  "no data" = "not a member of the group"

Right:
  group lookup incomplete
  -> do not make an affirmative permission conclusion
  -> fail closed + report system error
```

**Fail closed** in authorization generally means not granting unverified permissions. Yet you should also distinguish:

- Do not grant special privileges because an unverified source looks empty.
- Do not automatically **permanently delete** memberships or destination profiles just because an LDAP search returned empty.
- Do not use "missing due to partial" to conclude an account does not exist.
- Do not label every LDAP outage "wrong password." An unavailable authentication server is different from `invalidCredentials`.

For authentication, session/authority cache updates, or permission revocation, define TTLs, replication lag tolerances, and policies for reading authoritative sources. Even a complete LDAP search on a replica does not automatically include the very latest changes from the writable server.

## 13. Layer-by-Layer Exception Handling

Distinguish errors sharing names between JNDI and Spring LDAP:

| Scenario | JNDI Checked Exception | Spring LDAP Runtime Counterpart |
|---|---|---|
| Referral requiring handling | `javax.naming.ReferralException` | `org.springframework.ldap.ReferralException` (possibly `LdapReferralException`) |
| Incomplete results | `javax.naming.PartialResultException` | `org.springframework.ldap.PartialResultException` |
| Size limit exceeded | `javax.naming.SizeLimitExceededException` | `org.springframework.ldap.SizeLimitExceededException` |
| Time limit exceeded | `javax.naming.TimeLimitExceededException` | `org.springframework.ldap.TimeLimitExceededException` |
| Missing search base/entry | `javax.naming.NameNotFoundException` | `org.springframework.ldap.NameNotFoundException` |
| ACL denial | `javax.naming.NoPermissionException` | `org.springframework.ldap.NoPermissionException` |
| Communication error | `javax.naming.CommunicationException` | `org.springframework.ldap.CommunicationException` |

Spring classes are runtime wrappers produced by exception translation. In Spring Data LDAP repositories, errors may pass through additional proxies/abstractions or be wrapped in `DataAccessException` depending on the call path; when writing specific catch blocks, verify the actual runtime types and **root causes** for your Spring LDAP version.

### 13.1. Do Not Classify by Exception Message

Avoid:

```java
// Wrong: messages vary across providers, locales, and versions.
if (ex.getMessage().contains("PartialResultException")) {
    return List.of();
}
```

Classify by **type + cause + operation context**, then map to explicit application error codes such as:

```text
DIRECTORY_REFERRAL_UNRESOLVED
DIRECTORY_INCOMPLETE
DIRECTORY_SIZE_LIMIT
DIRECTORY_TIME_LIMIT
DIRECTORY_PERMISSION_DENIED
DIRECTORY_UNAVAILABLE
DIRECTORY_ENTRY_NOT_FOUND
```

These are **suggested application codes**, not LDAP result codes. Use stable error codes for HTTP responses, audits, and metrics, without exposing DNs, credentials, or unvetted referral URLs to end users.

### 13.2. Retries Must Reflect the Nature of the Error

| Error | Retry? | Notes |
|---|---|---|
| Transient communication timeout | Maybe, with backoff/jitter and cap | Read queries can retry; avoid storms when directory is down |
| Referral encountered with unapproved target | **Do not retry blindly** | Fix topology/allowlist/credentials configuration |
| `PartialResultException` under `ignore` mode | Cannot be fixed by infinite retries | Adjust scope/referral policy or data source |
| Size limit | Do not retry the identical query | Narrow scope, projection, paginate, or raise quota deliberately |
| Time limit from expensive filter | Optimize filter/index/scope first | Continuous retries can overload the server |
| ACL denied | Do not retry with same identity | Fix permissions/configuration |
| Non-existent search base | Do not retry blindly | Check DN, naming context, renames, tenant |
| Group lookup for authorization | Bounded retry only if transient | Never grant permissions without verification |

For an LDAP **write** operation such as Add/Modify/Delete, a network failure after sending the request can happen **after the server has already committed**. Do not apply read-search retry policies to writes without idempotency, revision guards, or outcome verification.

## 14. Observing Incomplete Results

Safe operations are impossible if every exception is swallowed and only an empty list remains.

Metrics/logs to collect:

- Total LDAP searches by `sourceId`, `operation`, and `resultStatus`.
- `referral_encountered`, `referral_follow_failed`, `partial_result_ignored` if instrumentation actually observes them.
- `ldap_search_duration` p50/p95/p99 and entries returned per page.
- `size_limit_exceeded`, `time_limit_exceeded`, `communication_error`, `authentication_error`.
- Count of required, succeeded, and incomplete partitions in aggregation jobs.
- Count of audit/sync jobs in `COMPLETE`, `INCOMPLETE`, and `FAILED` states.

When `setIgnorePartialResultException(true)` is set, Spring LDAP may only log at debug level that the error was ignored. **Do not assume a `partial_result_ignored` counter exists by default**; if you need accurate metrics, add instrumentation at the appropriate layer or use strict mode so exceptions are observable.

Structured log example:

```text
event=directory_search
source_id=domain-a
scope=employees
outcome=INCOMPLETE
reason=REFERRAL_UNRESOLVED
entry_count_so_far=25
request_id=abc123
```

This is an application-defined log template. Never put full user DNs, LDAP bind passwords, raw LDAP filters containing personal input, or referral credentials into unprotected metrics, tags, or logs. Referral URLs can reveal topology and require similar protection.

**Note on counts:** `entry_count_so_far` is only the count observed before the error. It cannot be used as `total_users`. Even a completed batch when the directory is changing continuously is not automatically an **absolutely consistent snapshot**.

## 15. Integration Testing Referrals and Partial Results

A unit test mocking `LdapTemplate` to throw `PartialResultException` tests exception mapping, but **does not prove** how the LDAP provider behaves when referrals are interleaved with search results. You need a **test directory** or test fixture where you explicitly configure referrals/continuation references.

### 15.1. Test Topology

```text
LDAP-A (ldaps://ldap-a.test:636)
  base: dc=example,dc=org
  ou=employees
    uid=lan
    uid=binh
  referral/continuation -> LDAP-B

LDAP-B (ldaps://ldap-b.test:636)
  base: dc=partner,dc=org
  ou=people
    uid=mai
```

Test servers must support creating referral entries or configuring continuation references properly. Do not assume an embedded LDAP server automatically creates referrals just because you add an entry with a `ref` attribute; configure the backend's schema and behavior properly.

Tests per mode:

| Scenario | What to Verify |
|---|---|
| `ignore`, server supports ManageDsaIT | Results may come only from partition A; do not claim B was covered |
| `ignore`, provider still receives referral | `PartialResultException` may occur |
| `throw` | JNDI `ReferralException` appears at invocation or during enumeration |
| `follow`, B online and trusted | Results include only permitted sources; credentials are not sent to hosts outside allowlist |
| `follow`, B down or TLS error | Query reports error/incomplete; does not return an empty list as success |
| `ignorePartialResultException=false` | Spring surfaces the appropriate exception; service translates it to a business error |
| `ignorePartialResultException=true` | Spring may return local results; caller must not hardcode `complete=true` |
| `ignoreSizeLimitExceededException=false` | Size-limit errors, if raised, are not swallowed |
| Count limit 2 with 3+ entries | Never claim the entire directory has only 2 users |
| Referral loop A → B → A | Hop/time limits apply and report an error instead of hanging |
| Wrong ACL on B | Do not treat users in B as non-existent |
| Same DN in two directories | Do not deduplicate mistakenly when source IDs differ |

### 15.2. Testing a Strict Service

**JUnit 5 + Mockito** example (illustrating exception logic; requires `spring-boot-starter-test` or equivalent JUnit/Mockito dependencies):

```java
package com.example.ldap;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DirectorySearchServiceTest {

    @Test
    void partialResultsMustNotLookLikeEmptyList() {
        LdapTemplate template = mock(LdapTemplate.class);

        when(template.search(
                any(LdapQuery.class),
                org.mockito.ArgumentMatchers.<AttributesMapper<String>>any()))
                .thenThrow(new PartialResultException(
                        new javax.naming.PartialResultException(
                                "unresolved referral")));

        DirectorySearchService service = new DirectorySearchService(template);

        assertThrows(DirectoryIncompleteException.class,
                () -> service.findUidsWithinAuthoritativeOu("Nguyen"));
    }
}
```

This test verifies that the service **does not turn the exception into an empty list**. Confirm the runtime wrapper's constructor signature and Mockito overload against your project's actual dependencies; if your Mockito version does not resolve the generic matcher, replace it with a simple test double. It **does not replace** multi-server integration tests with JNDI referrals.

### 15.3. Testing Data Loss After a Callback Has Side Effects

Test design:

1. Directory A returns two entries, followed by a continuation reference to B.
2. Callback processes each entry and writes to a separate staging store.
3. B disconnects or rejects via ACLs.
4. Search reports an incomplete error.
5. Assert the staging batch has status `INCOMPLETE` and is **not published/committed as a complete snapshot**.
6. Once B recovers, re-run or reconcile by stable identity without duplicating already-processed records.

This case demonstrates that a method throwing an exception **does not mean all side effects were rolled back**. An LDAP search and a target database normally do not share an ACID transaction.

## 16. Self-Assessment Questions

1. How does a referral result differ from a `SearchResultReference` during an LDAP search?
2. Why can `ReferralException` appear when `NamingEnumeration.hasMore()` is called, even though `search()` succeeded?
3. Does `Context.REFERRAL="ignore"` always guarantee no `PartialResultException` will be thrown? Why or why not?
4. How do `follow` and `throw` differ in who controls referral handling?
5. Why should the provider not automatically forward service bind credentials to an unapproved referral URL?
6. How does `javax.naming.PartialResultException` differ from `org.springframework.ldap.PartialResultException`?
7. What is the effect of `LdapTemplate.setIgnorePartialResultException(true)`? Does it make results more complete?
8. Why does `ignoreSizeLimitExceededException` also affect the ability to detect missing data?
9. If a user-lookup API returns an empty list after an unresolved referral, can you conclude the user does not exist?
10. When is autocomplete allowed to be best-effort while inventory or authorization must fail closed?
11. What are the conditions for a query to be considered complete within the application's **authoritative scope**?
12. Why does Active Directory's Global Catalog not automatically guarantee that all attributes and all membership types were retrieved completely?
13. When a job has already written entries from LDAP A before failing on LDAP B, why are staging and reconciliation required?
14. What integration test design proves the provider actually returned a continuation reference and the service did not report false success?

**Key takeaway:** A referral is a pointer to another LDAP source; `ReferralException` appears when JNDI is configured for the application to handle referrals itself, whereas `PartialResultException` reports that **complete results could not be gathered** under the provider's mechanism. `LdapTemplate.setIgnorePartialResultException(true)` only **ignores the error**—it neither follows referrals nor guarantees completeness. To make critical decisions from LDAP data, identify authoritative sources, enforce TLS/credential/referral endpoint controls, never swallow size/time limits, classify errors clearly, and report **COMPLETE** only when every required source has been verified.

### References

- IETF [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchResultEntry`, `SearchResultReference`, referral result, and SearchResultDone.
- IETF [RFC 4516 — LDAP URL Format](https://www.rfc-editor.org/rfc/rfc4516): LDAP URL syntax used in referrals.
- IETF [RFC 3296 — Named Subordinate References in LDAP Directories](https://www.rfc-editor.org/rfc/rfc3296): Manage Referral / ManageDsaIT control.
- Oracle JNDI Tutorial — [Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): the three `ignore`/`follow`/`throw` modes, continuation references, and `PartialResultException`.
- Oracle JNDI Tutorial — [Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html): handling `ReferralException`, `getReferralContext`, enumeration loops, and credential forwarding.
- Spring LDAP API — [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `setIgnorePartialResultException`, `setIgnoreSizeLimitExceededException`, and search error handling.
- Spring LDAP API — [`AbstractContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setReferral` and `setBaseEnvironmentProperties`.
- Spring LDAP Reference — [Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): configuring referrals and ignoring PartialResultException.
- Spring LDAP API — [`PartialResultException`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/PartialResultException.html), [`ReferralException`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/ReferralException.html): Spring runtime exceptions.
- Oracle Java SE — [`javax.naming.ReferralException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ReferralException.html), [`javax.naming.PartialResultException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/PartialResultException.html).
