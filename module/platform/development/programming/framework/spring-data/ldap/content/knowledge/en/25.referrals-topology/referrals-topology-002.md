# Choosing ignore, follow, or throw for Referrals

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory service through a Spring Data LDAP repository or `LdapTemplate`, mapping entries identified by DN (*Distinguished Name*), `objectClass`, and schema into Java objects. In real-world systems, a single LDAP naming tree can span multiple **naming contexts**, domains, or servers. When a server receives a request for a data partition managed by another server, it may send a **referral** to tell the client where to contact next.

The referral-handling mode determines whether the application ignores the reference, queries the referred server itself, or hands handling off to application code. In JNDI/Spring LDAP, the three most important options are **`ignore`**, **`follow`**, and **`throw`**. Choosing the wrong mode can cause missing results, unexpected errors, increased latency, or connections to an endpoint outside the trust boundary.

After this lesson, you will be able to:

- Analyze the actual outcome of each mode when searching across multiple LDAP branches.
- Configure `Context.REFERRAL` in JNDI and `LdapContextSource.setReferral(...)` in Spring LDAP.
- Distinguish referral modes from `LdapTemplate.setIgnorePartialResultException(...)`.
- Choose policies for local reads, distributed searches, controlled operations, and connectivity/security testing.

## 1. When Does a Client Encounter a Referral?

Suppose an application wants to find users under `dc=example,dc=org`:

```text
                   Java / Spring LDAP Application
                               |
                               v
                LDAP A: ldap-a.example.org
                  base: dc=example,dc=org
                      /             \
                     /               \
           ou=employees          ou=partners
           managed by A          managed by LDAP B
                                    |
                                    v
                         ldap-b.example.org
                         ou=partners,dc=example,dc=org
```

If the client sends a `SUBTREE` search from `dc=example,dc=org`, LDAP A may return entries under `ou=employees` along with a reference pointing to LDAP B for the `ou=partners` branch. There are two related forms:

| LDAPv3 response form | Where does it appear? | Consequence |
|---|---|---|
| `SearchResultDone` with result code `referral (10)` | Final result of a redirected operation | The current operation must be handled at the indicated target |
| `SearchResultReference` | Interleaved in the `SearchRequest` result stream | Part of the search results must be continued in another partition |

Illustrative example when Server A returns local entries and a continuation reference:

```text
SearchRequest: base=dc=example,dc=org, scope=sub
  |
  +-- SearchResultEntry: uid=an,ou=employees,dc=example,dc=org
  +-- SearchResultEntry: uid=lan,ou=employees,dc=example,dc=org
  +-- SearchResultReference:
  |     ldap://ldap-b.example.org/ou=partners,dc=example,dc=org
  +-- SearchResultDone: success (0)
```

**`SearchResultReference` is not an LDAP entry.** `AttributesMapper` only receives the `Attributes` of entries already returned; it does not automatically receive or follow references. At the same time, `SearchResultDone: success` only indicates that the portion of the search on the responding server finished; it **does not guarantee** the client retrieved data from all referenced partitions.

Referrals typically contain an **LDAP URL**, which may include host, port, base DN, scope, attributes, and filter:

```text
ldap://ldap-b.example.org/ou=partners,dc=example,dc=org??sub?(objectClass=inetOrgPerson)
```

This URL is data from the directory. Following a referral can open new network connections, change the search scope, and require different access permissions.

## 2. The Three JNDI Modes: ignore, follow, throw

JNDI uses the environment property `Context.REFERRAL`, whose configuration key is `java.naming.referral`. For common JNDI LDAP providers, three values are defined:

| Value | How JNDI handles it | Commonly used when | Limits to remember |
|---|---|---|---|
| **`ignore`** | Does not follow referrals; default if unconfigured | Only interested in the local data partition or wanting to avoid opening connections to other servers | May hit `PartialResultException`; results may be incomplete |
| **`follow`** | Provider attempts to automatically query referred targets | Data is needed across multiple partitions and endpoints share a trust policy | Depends on DNS, network, TLS, auth, loops, and limits |
| **`throw`** | Provider throws `javax.naming.ReferralException` for JNDI code to handle | Wanting to inspect each referral or study topology at the JNDI layer | Requires exception-handling logic; `LdapTemplate` offers no equivalent manual flow |

**The default in JNDI and `AbstractContextSource` in Spring LDAP is `ignore`.** This is a technical default; business data requirements determine whether you should keep it.

### 2.1. ignore: Do Not Automatically Go to Referred Servers

Example:

```java
env.put(Context.REFERRAL, "ignore");
```

In Java's standard JNDI LDAPv3 provider, when `ignore` is set, the provider typically **attaches the ManageDsaIT control** (RFC 3296) to ask the server to treat referral entries as ordinary entries. If the server does not support or obey that control and still returns referrals, JNDI may throw `PartialResultException`. Thus, `ignore` **does not mean** every search call always returns a local list without throwing an exception.

Example:

```text
LDAP A returns 12 local entries + reference to LDAP B
JNDI: ignore
=> Does not automatically query B
=> May receive entries only from A, referral entries depending on server handling,
   or PartialResultException while iterating results
```

Choose `ignore` when endpoint A is defined as the **single data source** for that task, the application accepts not reading other naming contexts, or you want to keep network paths within a controlled boundary. Design the search base/scope to match the expected data partition to avoid accidentally sending requests across directory boundaries.

**Do not choose `ignore` just to "make the error go away."** If an API requires *all accounts* across multiple domains and you ignore referrals, reports and business logic can miss users.

### 2.2. follow: Automatically Follow Referrals

Example:

```java
env.put(Context.REFERRAL, "follow");
```

When receiving a referral, the JNDI provider attempts to continue the request at the specified LDAP URL. For **search continuation references**, the Oracle JNDI LDAP provider typically returns ordinary entries first and then processes continuation references; exactly how results and exceptions surface still depends on the provider/server.

```text
Application -> LDAP A
                  +-- Entry A1
                  +-- Entry A2
                  +-- Referral URL pointing to LDAP B
                                    |
                    JNDI follow ---+---> LDAP B
                                             +-- Entry B1
                                             +-- Entry B2
```

This mode can be appropriate when reading data across **a uniformly managed topology**, where referral targets are trusted and the application can connect to them using suitable TLS/authentication mechanisms.

However, `follow` **is not a completeness guarantee**. Following references can fail due to:

- Unresolvable DNS hostnames, blocked ports, or Server B being down.
- Invalid TLS certificates or incompatible security policies between A and B.
- Insufficient bind or read permissions on B; some environments require different credentials.
- Referral loops or exceeding too many hops.
- Processing time exceeding limits, or result counts exceeding server or client thresholds.
- Duplicate results when multiple partitions hold replicas or the same logical entries.

In the Sun/Oracle JNDI LDAP provider, the environment property `java.naming.ldap.referral.limit` can limit the number of referrals in a chain (the default is typically **10**; `0` means unlimited). This is a **provider-specific property**, not a universal guarantee across all LDAP implementations. This limit and connection/read timeouts should be tested in a real environment.

**Use `follow` only when an endpoint-control policy is in place.** JNDI's automatic referral following does not itself act as an allowlist. Never assume an arbitrary referral URL returned by a server is safe to send authentication credentials to.

### 2.3. throw: Let the JNDI Layer Decide to Follow or Skip

Example:

```java
env.put(Context.REFERRAL, "throw");
```

JNDI throws `javax.naming.ReferralException` when encountering a referral. Direct JNDI code can use `getReferralInfo()` to inspect referral details, `getReferralContext()` to obtain the referred context, or `skipReferral()` to skip one target and try the next if supported by the provider.

**`throw` does not automatically turn a referral into a business object.** The application must define the allowlist of endpoints, how to handle multiple URLs, loops, timeouts, and error aggregation.

Direct JNDI example, intentionally only **inspecting details** without automatically connecting to the referral:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.ReferralException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

public class ManualReferralInspection {

    public void inspect() throws NamingException {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, "ldaps://ldap-a.example.org:636");
        env.put(Context.REFERRAL, "throw");
        // Actual TLS/authentication settings are securely supplied by the application.

        DirContext context = new InitialDirContext(env);
        try {
            Attributes attrs = context.getAttributes(
                    "ou=partners,dc=example,dc=org");
            // Process data only when the server actually returns an entry.
        } catch (ReferralException ex) {
            Object referralInfo = ex.getReferralInfo();
            // Inspect and verify the referral target before allowing following.
            // Do not call getReferralContext() with an unverified endpoint.
            throw ex;
        } finally {
            context.close();
        }
    }
}
```

This snippet illustrates the mechanism in **plain JNDI**. For searches returning `NamingEnumeration<SearchResult>`, referrals/`PartialResultException` can also occur **while iterating the enumeration**, not only at the moment `search(...)` is called; the enumeration must be handled and closed properly.

Important point for Spring LDAP: `LdapTemplate` manages contexts, enumerations, and translates JNDI exceptions into Spring LDAP's exception hierarchy. The `LdapTemplate` documentation notes that there is no manual `ReferralException` handling path equivalent to the direct JNDI example through the template API. **Do not write code assuming** the following:

```java
// Wrong expectation: when calling LdapTemplate, do not assume you can catch
// javax.naming.ReferralException at the application layer to call getReferralContext().
// ldapTemplate.search(query, mapper);
```

If the business requirement is to inspect every referral URL against an allowlist, a better design may be routing to preconfigured `ContextSource` beans, or using controlled JNDI in a dedicated layer and passing results back to the service.

## 3. Configuring the Three Modes in Spring LDAP

In Spring LDAP, `LdapContextSource` extends `AbstractContextSource` and provides `setReferral(String)`. This method sets the policy corresponding to `Context.REFERRAL` when creating JNDI contexts.

Example explicit configuration via application properties:

**`LdapConnectionConfiguration.java`**

```java
package com.example.ldap;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConnectionConfiguration {

    @Bean
    LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password,
            @Value("${app.ldap.referral-mode:ignore}") String mode) {

        if (!Set.of("ignore", "follow", "throw").contains(mode)) {
            throw new IllegalArgumentException(
                    "referral-mode must be ignore, follow, or throw");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setReferral(mode);

        Map<String, Object> environment = new HashMap<>();
        environment.put("java.naming.ldap.referral.limit", "5");
        environment.put("com.sun.jndi.ldap.connect.timeout", "3000");
        environment.put("com.sun.jndi.ldap.read.timeout", "5000");
        source.setBaseEnvironmentProperties(environment);

        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Corresponding `application.yml` example:

```yaml
app:
  ldap:
    url: ldaps://ldap-a.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=reader,ou=service,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
    referral-mode: ignore  # can be changed to follow or throw
```

**Implementation notes:**

1. `app.ldap.referral-mode` is a **custom property defined by this example**, not a standard Spring Boot property. We validate its value before passing it to `setReferral`.
2. `LdapContextSource` and `LdapTemplate` lifecycles are managed by Spring; with a bean configuration like above, Spring invokes the required initialization method on the context source.
3. The keys `java.naming.ldap.referral.limit` and `com.sun.jndi.ldap.*.timeout` are JNDI LDAP provider-dependent options. They help control hops, connect timeouts, and read timeouts; they should not be treated as a universal standard LDAP API.
4. `setBase("dc=example,dc=org")` sets the DN anchor for operations using the template. When searching under `ou=employees`, pass the relative base `ou=employees`; do not manually append `dc=example,dc=org` again.
5. Bind credentials must be supplied via environment variables or a secret manager. LDAPS connections must validate the certificate chain and hostname; never disable TLS verification to make referrals "work".

With Spring Data LDAP repositories, the same `ContextSource`/`LdapTemplate` can be used by repository infrastructure. Therefore, referral mode usually lives in the **connection infrastructure**, not on individual `LdapRepository` interfaces or an `AttributesMapper`.

## 4. Special Case: PartialResultException and LdapTemplate

A common misconception is treating these two settings as having the same effect:

```java
source.setReferral("ignore");                // JNDI policy
ldapTemplate.setIgnorePartialResultException(true); // how the template handles the error
```

They are completely different:

| Setting | Applied layer | Primary effect | What it cannot do |
|---|---|---|---|
| `source.setReferral("ignore")` | `ContextSource` / JNDI | Instructs the provider not to follow referrals | Does not guarantee no exceptions or complete results |
| `source.setReferral("follow")` | `ContextSource` / JNDI | Provider attempts to follow referrals | Does not verify every endpoint is safe or that queries always succeed |
| `source.setReferral("throw")` | `ContextSource` / JNDI | Provider throws `ReferralException` | Does not create a convenient manual callback inside `LdapTemplate` |
| `ldapTemplate.setIgnorePartialResultException(true)` | `LdapTemplate` | Ignores `PartialResultException` during searches | Does not connect to referred servers and does not recover missing data |

In some **Active Directory** deployments, broad-scope searches can throw `PartialResultException` because of how the directory/provider handles referrals. Spring LDAP provides `setIgnorePartialResultException(true)` as a **compatibility measure** when the application accepts using only the partial results collected.

Example:

```java
@Bean
LdapTemplate ldapTemplate(LdapContextSource source) {
    LdapTemplate template = new LdapTemplate(source);
    template.setIgnorePartialResultException(true);
    return template;
}
```

If you use this configuration snippet, it **replaces** the `ldapTemplate` bean declared in the previous section rather than creating two beans with the same name. Enable it only when you understand the possibility of missing results and have integration tests confirming specific server behavior.

For example, a feature needing an employee list for autocomplete suggestions in an internal app may accept ignoring other partitions. Conversely, syncing access permissions or inventorying all accounts **should not report success** if part of the directory was not searched. In that case, detect and mark *partial* results or return an error while recording which partition failed.

## 5. Choosing a Mode by Business Goal

No single mode fits all systems. The decision should be based on **which data partitions must be read**, the trust level of referral targets, and how incomplete results should be handled.

| Scenario | Recommended option | Conditions or additional actions |
|---|---|---|
| Reading only `ou=employees` on Server A | `ignore` with a narrow search base | Confirm this scope does not require data on B |
| Multi-branch directory within one organization, B endpoints managed | `follow` | Verify DNS, TLS, permissions, timeouts, hop limit, and result completeness |
| Need to inspect and approve every URL returned by the server | `throw` at the JNDI layer, or explicit routing | Check allowlist and credential policy before connecting |
| Active Directory search for a feature accepting partial data | `ignore` or specific tested configuration; consider `ignorePartialResultException` | Disclose that results come only from the served partition, not the entire directory |
| Mandatory full user sync across multiple domains | Orchestrate multiple configured sources; `follow` only if trusted and verified | Track per-partition success status, handle duplicates and errors |
| Endpoint selection varies by policy/tenant | Orchestrate `ContextSource` per tenant | Avoid letting the client follow unverified external URLs |

A decision flow:

```text
Is data outside the current naming context needed?
  |
  +-- No -> Restrict base/scope, consider ignore.
  |
  +-- Yes
       |
       +-- Are all referral targets within the trusted domain and tested?
       |       |
       |       +-- Yes -> Consider follow + limits + completeness checks.
       |       |
       |       +-- No -> Route explicitly to permitted endpoints;
       |                 use throw in JNDI if referrals must be inspected.
       |
       +-- Did any branch fail?
               |
               +-- Yes -> Report error or mark result as partial.
               +-- No -> Reconcile searched scope before confirming completeness.
```

This is a decision tree for **data-reading goals**. When using LDAP to update entries—especially `rename`/`move`/CRUD across naming contexts—you must analyze ownership, schema, permissions, and server operation support; do not infer write behavior from read referral configuration.

## 6. Search Example and Where Policy Lives

Suppose `LdapContextSource.base` is `dc=example,dc=org` and the application needs users under `ou=employees`. `LdapTemplate` executes the search:

**`EmployeeDirectoryReader.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class EmployeeDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUidsBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("surname must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=employees")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid")
                .countLimit(200)
                .timeLimit(5000)
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname);

        AttributesMapper<String> mapper = attrs -> {
            Attribute uid = attrs.get("uid");
            if (uid == null || uid.size() == 0) {
                throw new InvalidAttributeValueException(
                        "LDAP entry is missing uid");
            }
            return (String) uid.get();
        };

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

To change the referral behavior of the call above, change `setReferral(...)` on the `LdapContextSource` injected into the template; **do not set the mode on `AttributesMapper`**, because the mapper only transforms attributes.

`base("ou=employees")` with `SUBTREE` scope limits the search area. `where(...).is(surname)` safely encodes the value into the filter, preventing LDAP filter injection. `countLimit(200)` and `timeLimit(5000)` bound resource usage and **are not signals proving all entries were collected**.

If the business needs to query `ou=partners` on B, consider a dedicated reader connecting to B with a known configuration instead of merely changing the filter and expecting every directory to follow referrals identically.

## 7. Testing the Three Modes with a Distributed Directory

Referrals cannot be verified using only `BasicAttributes` or a mocked `AttributesMapper`, because referrals and continuation references are **LDAP/JNDI protocol behaviors** occurring before DTO mapping. You need a test directory setup with at least A and B, or a server supporting referral branch configuration.

Example test dataset:

```text
Server A: dc=example,dc=org
  uid=an,ou=employees,dc=example,dc=org
  ou=partners -> LDAP URL of B

Server B: ou=partners,dc=example,dc=org
  uid=linh,ou=partners,dc=example,dc=org
```

Recommended test matrix:

| Case | Configuration | What to observe |
|---|---|---|
| No referral | Both base and filter stay within A | All three modes yield equivalent local results |
| A returns search continuation reference | `ignore` | No B entries from automatic following; note `PartialResultException` if raised by provider |
| A returns search continuation reference | `follow` | Entries from A/B collected if path is valid; verify counts and DNs |
| A returns search continuation reference | `throw` via direct JNDI | `ReferralException` may occur while iterating the enumeration, after local entries |
| A returns result code `referral (10)` | `throw` via direct JNDI | Catch `ReferralException` for the current operation |
| LDAP B unreachable | `follow` | DNS/connection/timeout errors surfaced clearly and data is not reported as complete |
| B TLS untrusted | `follow` | Connection rejected according to certificate policy |
| B points back to A | `follow` | Hop/timeout limits prevent infinite loops |
| Server does not handle ManageDsaIT as expected | `ignore` | Verify `PartialResultException` behavior and impact on results |
| Active Directory returns partial result | `ignorePartialResultException(true)` | Call can complete with partial data; verify no phantom B entries |

When logging/measuring, record **endpoint, base DN, scope, sanitized filter, mode, entry count per partition, completion status, duration, exception class, and hop count**. Never log bind passwords or sensitive attribute values.

### Distinguishing API Success from Complete Data

You can model the outcome of a use case requiring multiple sources:

```text
expectedSources = {A, B}
completedSources = {A}          -> PARTIAL
completedSources = {A, B}       -> COMPLETE
completedSources = {}           -> FAILED
```

A `List<PersonDto>` returned by a repository or `LdapTemplate` **does not carry** the list of naming contexts that succeeded. For tasks requiring complete data, the application must manage per-partition/source completion markers itself or rely on an explicit contract with a managed directory proxy. Never conclude `COMPLETE` merely because no exception was thrown.

## 8. Security When Allowing follow or Handling throw

A referral URL is a **network redirection point**. Therefore, evaluate these risks separately:

1. **Connection targets:** only allow domains/hosts/ports belonging to managed infrastructure; avoid arbitrarily connecting to endpoints specified by an external directory.
2. **Authentication credentials:** determine exactly which credentials the JNDI provider uses when opening referral contexts. Do not blindly pass high-privilege bind DNs across servers; enforce least privilege.
3. **TLS:** prefer properly configured LDAPS or StartTLS with certificate/hostname verification on both A and B. Never downgrade from a secure connection to cleartext LDAP just to follow a referral.
4. **System resilience:** enforce hop limits, connect/read timeouts, and search size/time limits; detect loops and endpoint failures.
5. **Data scope:** referrals can lead to naming contexts with different schemas or ACLs. Check read permissions and avoid merging duplicate entries assuming `uid` is globally unique.
6. **Monitoring:** distinguish `COMPLETE`, `PARTIAL`, and `FAILED` outcomes; never hide a Server B failure in authorization or identity-sync workflows.

`follow` is a technical provider routing mechanism, not a comprehensive allowlist policy. If there are multiple trust boundaries or every referral must be audited, **routing through a preconfigured endpoint list** is usually easier to control.

## 9. Diagnosing Common Errors

| Symptom | Possible explanation | Resolution |
|---|---|---|
| `ignore` still throws `PartialResultException` | Server still returns referrals/partial results; ManageDsaIT is not supported as expected | Inspect server and provider; decide whether partial data is acceptable |
| `follow` fails to read B | DNS, firewall, TLS, bind, ACL, or malformed referral URL | Check each step and log sanitized endpoints |
| `throw` does not surface `javax.naming.ReferralException` in service | Spring LDAP translated/handled the exception | Check Spring exceptions; use direct JNDI if manual handling is required |
| `ignorePartialResultException(true)` makes call "succeed" but entries are missing | Partial errors were ignored; references were not followed | Identify unsearched partitions; do not treat the list as complete |
| `SUBTREE` search is unusually slow | Many referrals, slow network, or loops | Limit base/scope/hops/timeouts; inspect topology |
| Duplicate entries after `follow` or multi-source merge | Multiple replicas or same entity across partitions | Define identification and deduplication rules |
| Referrals vary across environments | Different servers, schemas, DNS, ACLs, or naming contexts | Use a production-like test topology and document the data contract |

Do not swallow all `NamingException` or Spring LDAP exceptions with `catch (Exception) { return List.of(); }`. Doing so mixes connection errors, schema mismatches, permission denials, and referrals with the case where **no matching users exist**.

## 10. Self-Check Questions and Exercises

1. Why is `ignore` the JNDI default, yet it does not guarantee a query will never throw `PartialResultException`? What role does ManageDsaIT play?
2. Why can `follow` help complete a `SUBTREE` query, and what factors can still cause the process to fail?
3. At the JNDI layer, what data does `throw` provide for an application to decide how to handle a referral? Why shouldn't you expect an equivalent callback when calling `LdapTemplate.search(...)`?
4. How does `source.setReferral("ignore")` differ from `ldapTemplate.setIgnorePartialResultException(true)` in terms of layer and impact?
5. If an API must **synchronize all accounts across two domains**, which policy would you choose and how would you verify "completeness"?
6. What must be verified before JNDI opens a new connection to a URL returned by an LDAP server?

**Scenario exercise:** A system has LDAP A managing employees and LDAP B managing partners. The employee autocomplete page only needs data from A, whereas the account inventory job must collect both A and B. Choose `ignore`, `follow`, `throw`, or multi-source routing for each feature; specify the search base, TLS policy, access permissions, hop limits, and the rule for marking `PARTIAL` when B is down.

**Remember:** `ignore` keeps the search within the current partition but can return incomplete data or partial errors; `follow` lets JNDI automatically follow referrals with multiple connectivity and security dependencies; `throw` lets a JNDI caller explicitly handle `ReferralException`, whereas `LdapTemplate` has its own exception-wrapping mechanism. Choose the mode based on **result completeness requirements**, topology, and trust boundaries; test against a real directory before deploying.

### References

- Oracle JNDI Tutorial: [Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html) — `Context.REFERRAL`, the three modes, ManageDsaIT, and continuation references.
- Oracle JNDI Tutorial: [Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html) — `ReferralException` and JNDI handling flow.
- Oracle JNDI LDAP Provider: [Environment properties](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap-gl.html) — `java.naming.ldap.referral.limit` and provider characteristics.
- Spring LDAP API: [`AbstractContextSource.setReferral`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html), referral configuration in `LdapContextSource`.
- Spring LDAP API: [`LdapTemplate.setIgnorePartialResultException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html), search exceptions, and Active Directory notes.
- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 3296 — Named Subordinate References in LDAP](https://www.rfc-editor.org/rfc/rfc3296), protocol foundations and ManageDsaIT.
