# Impact of Aliases and Dereference Policies

In **Spring Data LDAP**, a Distinguished Name (DN) usually identifies an entry directly in the Directory Information Tree (DIT). However, LDAP also supports **alias entries**: entries that have their own names yet point to another entry via a DN stored in the `aliasedObjectName` attribute. Aliases help preserve legacy names after an organization moves or restructures directory branches.

When an application searches across aliases, it must decide **whether to dereference aliases, and at which phase**. That policy affects which entries are found, search scope, result counts, effective access permissions, and compatibility across LDAP servers.

Another concept easily confused with aliases is the **LDAP referral**. An alias points to a DN; a referral supplies one or more URLs for the client to continue querying another server or directory. Aliases are typically handled by the server during search; referrals are returned to the client so the client decides whether to follow, ignore, or handle them manually.

After this lesson, you will be able to:

- Identify alias entries and the `aliasedObjectName` attribute per RFC 4512.
- Distinguish alias dereferencing from referral handling.
- Explain the four policies `never`, `searching`, `finding`, and `always`.
- Configure alias dereferencing via the JNDI LDAP provider and Spring LDAP `ContextSource`.
- Understand why `SearchControls.setDerefLinkFlag(...)` does not control LDAP aliases.
- Evaluate effects on base DN, search scope, filters, duplicate results, and performance.
- Design ACLs, referral limits, and tests to avoid out-of-scope access.

## 1. What Is an Alias Entry in LDAP?

An alias is an entry with its own name that points to another object in the directory. Per RFC 4512, an alias entry:

- Belongs to the structural object class `alias`.
- Must contain the `aliasedObjectName` attribute holding the target DN.
- Is a leaf entry with no subordinate entries.
- Can point to a regular entry or another alias.
- Multiple aliases can point to the same target entry.

Suppose a directory has an employee branch:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    └── uid=mai
```

After renaming a branch or keeping an old name for applications, an administrator creates alias `cn=staff` pointing to `ou=people`:

```ldif
dn: cn=staff,dc=example,dc=org
objectClass: top
objectClass: alias
objectClass: extensibleObject
cn: staff
aliasedObjectName: ou=people,dc=example,dc=org
```

When a client searches via the alias and the dereference policy permits it, the server can process the search as if the alias name points to the `ou=people` branch.

### 1.1. Aliases preserve legacy names when the directory changes

Suppose applications previously used:

```text
ou=hardware,dc=example,dc=org
ou=software,dc=example,dc=org
```

Both groups were merged into:

```text
ou=engineering,dc=example,dc=org
```

The directory can keep the old names using aliases:

```text
ou=hardware  ──────┐
                   ├──> ou=engineering
ou=software  ──────┘
```

Legacy applications continue using familiar DNs while the directory is reorganized. An alias does not duplicate data; it provides another name that resolves to the target object.

### 1.2. An alias is not a copy of the entry

An alias entry does not hold all attributes of the target object. The `aliasedObjectName` attribute stores the referenced name. When dereferencing, the server performs name resolution per LDAP rules.

If dereferencing is disabled, the application may see the alias entry itself along with `objectClass: alias` and `aliasedObjectName` instead of the target entry's attributes. Exact results also depend on base, scope, filter, and server capabilities.

### 1.3. An alias can point to another alias

Example:

```text
cn=old-staff
    |
    v
cn=staff
    |
    v
ou=people
```

RFC 4511 allows recursive dereferencing when an alias points to another alias. The server **MUST detect alias loops** to prevent infinite resolution and denial-of-service risks.

Never construct alias cycles in production data. When importing or updating aliases, verify target DNs and detect cycles in data-administration workflows.

## 2. Where Does Alias Dereferencing Happen?

In the LDAP protocol, `SearchRequest` includes the `derefAliases` field. This field determines whether the server dereferences aliases during two phases:

1. When locating the object named by the base DN.
2. When searching subordinate entries within the search scope.

RFC 4511 defines four values:

| LDAP value | JNDI value | Meaning |
| --- | --- | --- |
| `neverDerefAliases (0)` | `never` | Do not dereference aliases at the base object or during search |
| `derefInSearching (1)` | `searching` | Dereference aliases encountered among entries searched beneath the base; do not dereference an alias used as the base |
| `derefFindingBaseObj (2)` | `finding` | Dereference an alias when locating the base object; do not dereference aliases encountered among subordinate entries |
| `derefAlways (3)` | `always` | Dereference both an alias at the base object and aliases encountered during search |

The names in the JNDI column are the string values used by the JDK LDAP provider via the environment property `java.naming.ldap.derefAliases`.

### 2.1. Distinguishing base lookup from subordinate search

Suppose:

```text
cn=staff,dc=example,dc=org
    alias -> ou=people,dc=example,dc=org

ou=people,dc=example,dc=org
    ├── uid=lan
    ├── uid=minh
    └── cn=old-employee
          alias -> uid=mai,ou=archive,dc=example,dc=org
```

The application searches with:

```text
base  = cn=staff,dc=example,dc=org
scope = SUBTREE
filter = (objectClass=inetOrgPerson)
```

General behavior by mode:

| Mode | Alias used as base `cn=staff` | Alias inside subtree `cn=old-employee` |
| --- | --- | --- |
| `never` | Keeps alias as is; does not follow to target | Not dereferenced |
| `searching` | Not dereferenced when locating base | Dereferenced if alias lies within search scope |
| `finding` | Dereferenced to locate base `ou=people` | Subordinate aliases not dereferenced |
| `always` | Dereferenced to locate base `ou=people` | Subordinate aliases dereferenced |

This table describes the policy at the LDAP `SearchRequest` level. Whether a specific entry appears in results also depends on filter, scope, permissions, schema, and how the server implements aliases.

### 2.2. `searching` can expand the search area

When an alias within the search scope is dereferenced, the alias target becomes an additional search starting point. With subtree scope, the server can continue searching the target's subtree; with single-level scope, the search applies to the target per RFC rules without automatically descending into all subordinates of the target.

Consequently, an alias can cause a search starting in one branch to reach data located in another branch. This behavior is useful during DIT reorganization, but must be accounted for when designing permissions and data boundaries.

### 2.3. Can the server return duplicate entries?

Multiple aliases can point to the same target. RFC 4511 states that servers **SHOULD eliminate duplicate entries** produced by alias dereferencing during a search. This is a protocol recommendation and must not replace testing against your actual directory product.

If the application requires uniqueness:

- Identify records by target DN or a business identifier.
- Test server behavior when multiple aliases point to one entry.
- Do not assume result count equals physical entry count in the subtree.
- Test results when aliases point across multiple branches.

## 3. Configuring Alias Dereferencing in JNDI

With the default JDK LDAP provider, alias policy is configured via the environment property:

```text
java.naming.ldap.derefAliases
```

Values:

| Value | Description |
| --- | --- |
| `always` | Dereference aliases when locating the base and when searching subordinates |
| `never` | Never dereference aliases |
| `finding` | Dereference only while resolving the name/base |
| `searching` | Dereference aliases after locating the base |

**Important note:** Oracle's JNDI LDAP provider documents that this property defaults to `always` when unset. That is the JDK provider default described in Oracle's documentation; do not generalize it as a mandatory default for every LDAP client or server.

### 3.1. Configuring via InitialDirContext

Direct JNDI example:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.InitialDirContext;

Hashtable<String, Object> environment = new Hashtable<>();
environment.put(
        Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
environment.put(
        Context.PROVIDER_URL,
        "ldaps://ldap.example.org:636");
environment.put(
        Context.SECURITY_AUTHENTICATION,
        "simple");
environment.put(
        Context.SECURITY_PRINCIPAL,
        "uid=app-reader,ou=services,dc=example,dc=org");
environment.put(
        Context.SECURITY_CREDENTIALS,
        passwordFromSecretStore);
environment.put(
        "java.naming.ldap.derefAliases",
        "never");

InitialDirContext context = new InitialDirContext(environment);
```

In this example:

- `never` instructs the JDK LDAP provider not to dereference aliases when reading.
- Alias entries are treated as entries bearing the alias name per server rules.
- The property is supplied when creating the initial context.

Never hardcode real passwords in source code or logs; this example uses a variable loaded from a secret store.

### 3.2. Configuring via Spring LDAP ContextSource

Spring LDAP allows passing JNDI environment properties via `AbstractContextSource.setBaseEnvironmentProperties(...)`:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryConfiguration {

    @Bean
    LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setBaseEnvironmentProperties(Map.of(
                "java.naming.ldap.derefAliases", "never"));
        source.setReferral("ignore");
        return source;
    }

}
```

The example uses `never` for more predictable directory reading when aliases are not part of the data contract. If business logic needs aliases, deliberately choose `finding`, `searching`, or `always` and test against the actual server.

`setReferral("ignore")` in the snippet above configures referral handling, **not** alias dereferencing. The two policies are independent; section 9 explains referrals.

### 3.3. The property takes effect when the Context is created

The JNDI LDAP provider reads `java.naming.ldap.derefAliases` when creating a context. Oracle notes that modifying the property via `Context.addToEnvironment(...)` or `removeFromEnvironment(...)` after context creation does not alter that context's behavior.

Therefore:

- Configure the property before creating the context.
- In Spring, configure it on `ContextSource` before the application uses contexts.
- If changing alias policy, create a new context to verify the updated behavior.
- Never mutate environment properties on a pooled shared context expecting per-request policy overrides.

### 3.4. Provider-dependent properties

`java.naming.ldap.derefAliases` is a property of the JDK/Sun LDAP provider. If the application uses another JNDI provider or LDAP SDK, consult that library's documentation. Do not assume every library uses the same property name or default value.

## 4. SearchControls.setDerefLinkFlag Does Not Control LDAP Aliases

A common mistake is calling:

```java
SearchControls controls = new SearchControls();
controls.setDerefLinkFlag(true);
```

and thinking LDAP alias dereferencing has been enabled.

That is **incorrect**. `SearchControls.setDerefLinkFlag(...)` is a link-dereference flag for the JNDI naming API; Oracle explicitly states this flag is **unrelated** to LDAP alias dereferencing.

The two mechanisms are distinct:

| Mechanism | Configuration | Effect |
| --- | --- | --- |
| LDAP alias dereferencing | `java.naming.ldap.derefAliases` | Controls LDAP's `SearchRequest.derefAliases` field |
| JNDI link dereferencing | `SearchControls.setDerefLinkFlag(...)` | Controls link handling in the JNDI search API |
| LDAP referral handling | `java.naming.referral` / `ContextSource.setReferral(...)` | Controls how the client handles referral URLs |

If an application only changes `SearchControls.setDerefLinkFlag(true)` without setting the alias policy, LDAP alias behavior remains governed by the environment/provider.

### 4.1. LdapTemplate search example

```java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.LdapTemplate;

public List<PersonSummary> findPeople(LdapTemplate ldapTemplate) {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setCountLimit(100);
    controls.setTimeLimit(1_000);
    controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"});

    return ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            personSummaryMapper());
}
```

In this example:

- `SearchControls` controls scope, count limit, time limit, and returning attributes.
- Alias dereferencing is configured on `ContextSource`/JNDI environment.
- `LdapTemplate.search(...)` uses the configured `ContextSource` to obtain a context for executing the search.

To inspect alias entries as standalone entries, configure `never` on `ContextSource` and query with matching filters/bases. Do not try using the link flag on `SearchControls` to alter alias policy.

## 5. Impact on Lookup, Search, and Write Operations

Oracle documents that `java.naming.ldap.derefAliases` affects JNDI directory read operations. Alias dereferencing applies only to searches; update operations such as add, modify, and delete do not dereference aliases.

| Operation | Impact of alias policy |
| --- | --- |
| Search | Yes; server processes per `derefAliases` in `SearchRequest` |
| Lookup/read | JDK LDAP provider applies alias policy to read operations |
| Add | Does not automatically translate alias DN to target DN |
| Modify | Does not automatically translate alias DN to target DN |
| Delete | Does not automatically translate alias DN to target DN |

This is especially important when using Spring Data LDAP repositories. Repository methods have no per-call alias policy parameter; read behavior depends on the `ContextSource`/provider backing the repository. Never assume a derived query method switches dereference mode on its own.

### 5.1. Reading via an alias and writing via an alias are different

Suppose:

```text
cn=staff,dc=example,dc=org
    alias -> ou=people,dc=example,dc=org
```

Searching via `cn=staff` with `always` can read entries in `ou=people`. However, if the application calls Modify using DN `cn=staff,...`, the provider does not automatically redirect the write to the target as if the alias were a normal write path.

When updating the target, use the target's verified real DN. When updating the alias entry itself, target the alias DN and adhere to alias schema and ACLs.

Never rely on "reading via an alias succeeded" to assume "writing via the alias will modify the target entry."

### 5.2. Aliases and ContextSource base DN

Spring LDAP typically configures a base DN on `ContextSource`. DNs passed to `LdapTemplate` are usually relative to that base.

Example:

```text
ContextSource base:
dc=example,dc=org

LdapTemplate search base:
cn=staff

Effective DN:
cn=staff,dc=example,dc=org
```

If `cn=staff` is an alias, the dereference policy affects how the server resolves the base object. With `never` or `searching`, an alias at the base is not dereferenced per RFC rules. A search may fail or return different results than with `finding`/`always`.

When encountering `NameNotFoundException` or empty results, check:

- Are the relative DN and base suffix joined correctly?
- Does the alias exist, and is its target DN valid?
- Does the alias policy allow dereferencing at the base-resolution phase?
- Does the service account have read permission on the target?
- Does the directory server support alias dereferencing?

## 6. Choosing a Dereference Policy for Business Needs

No single mode is optimal for every application. Choose based on whether the application accepts alias names as part of its directory contract.

| Policy | When appropriate | Limitations to know |
| --- | --- | --- |
| `never` | Want to read only exact-DN entries; need predictable behavior; aliases must not expand searches | Base aliases are not auto-resolved; legacy compatibility names do not resolve to targets |
| `searching` | Want aliases inside the subtree expanded, while the base must be a real entry | An alias used as the base is not resolved |
| `finding` | Want to accept an alias as the base DN without expanding aliases inside the subtree | Subordinate aliases are not resolved |
| `always` | Application actively uses aliases as alternate names at both base and subordinate levels | Can widen search scope and increase result complexity |

### 6.1. Recommendations for business applications

If the directory does not use aliases as a designed feature, choose an explicit policy and test it—typically `never`, so an unexpected alias cannot redirect a search into another branch.

If the organization uses aliases for legacy name compatibility:

- Choose `finding` if aliases are needed only at the base DN.
- Choose `searching` if aliases are needed only within the subordinate search scope.
- Choose `always` if both behaviors are required.

Never leave `always` enabled merely because it is the JDK provider default. Verify its impact on tenants, ACLs, scope, and returned data.

### 6.2. Policies do not replace ACLs

Alias dereferencing grants no new permissions. The server still enforces access permissions on the operation and target data per directory policy. Even so, aliases can cause the application to request data from a branch the developer did not anticipate.

Therefore:

- ACLs must restrict the service account on both alias entries and targets.
- Never allow untrusted users to create aliases pointing into sensitive subtrees.
- Never accept arbitrary client-supplied DNs and rely on aliases for data routing.
- Verify object/tenant permissions after resolving the target.

## 7. Risks to Search Scope, Results, and Performance

Alias dereferencing can make a search behave very differently from merely walking the initial DN tree.

### 7.1. Expanding outside the intended subtree

Suppose an API only permits searching employees in:

```text
ou=public,dc=example,dc=org
```

Yet an alias inside that branch points to:

```text
ou=executives,dc=example,dc=org
```

If policy permits dereferencing during search, the server can search inside the target as well. The application risks returning entries from an unintended branch if ACLs and filters allow.

For multi-tenant systems:

- Never treat a client-supplied base DN as a security boundary.
- Bind tenant identity and base DN on the server side.
- Never allow tenants to manage aliases pointing into other tenants.
- Test cross-subtree aliases using the actual service account.

### 7.2. Alias loops

Broken example:

```text
cn=alias-a -> cn=alias-b
cn=alias-b -> cn=alias-a
```

RFC 4511 requires servers to detect loops. Applications still need to:

- Prevent alias cycles in administrative tooling.
- Monitor dereference/loop errors from the server.
- Configure timeouts and resource limits on searches.
- Never infinitely retry deterministic data/schema errors.

### 7.3. Duplicate results and ordering

Multiple aliases can point to the same entry. Servers SHOULD suppress duplicate entries created by dereferencing during search, yet applications should verify actual server behavior. If a unique list is required, identify entries by a stable target key and apply explicit deduplication rules.

Alias dereferencing can also enlarge the result set, causing:

- Longer search execution times.
- Earlier count-limit hits.
- Results exceeding server limits.
- Less predictable pagination or data synchronization.

Set appropriate scope, filters, and count/time limits. Never use aliases to aggregate the entire DIT without evaluating cost.

### 7.4. Filters apply to the dereferenced object

When a server dereferences an alias during search, filters are evaluated while searching the target per LDAP rules. An alias entry and its target entry can have different attributes. Do not assume a filter matching the alias will also match the target.

If the application needs to list alias entries themselves, use `never` and a filter targeting alias object classes/attributes. If it needs target objects, use an appropriate policy and filters matching the target schema.

## 8. Aliases in Practice: Query and Testing Examples

### 8.1. Sample LDIF data

Target entries:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
```

Alias entry:

```ldif
dn: cn=staff,dc=example,dc=org
objectClass: top
objectClass: alias
objectClass: extensibleObject
cn: staff
aliasedObjectName: ou=people,dc=example,dc=org
```

This LDIF illustrates standard alias schema. Some directory products impose specific restrictions on creating or dereferencing aliases; verify support before relying on them in production.

### 8.2. Searching through an alias base

Suppose the search base is `cn=staff`:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});

List<PersonSummary> people = ldapTemplate.search(
        "cn=staff",
        "(objectClass=inetOrgPerson)",
        controls,
        personSummaryMapper());
```

Expected outcomes:

- `finding` or `always`: the server can resolve the alias base to `ou=people` and search.
- `never` or `searching`: the server does not dereference the alias base per policy; the outcome may be a base error or a different result set.

This behavior depends on the directory server. Verify via integration tests against your exact product, schema, and bind permissions.

### 8.3. Searching an alias located inside a subtree

Suppose the search base is `ou=directory,dc=example,dc=org` and an alias underneath points to `ou=archive,dc=example,dc=org`.

With subtree scope:

- `searching` and `always` can expand the search to the alias target.
- `never` and `finding` do not dereference subordinate aliases.

Never place aliases pointing to other branches if security requirements restrict searches to one fixed subtree.

### 8.4. Testing every policy instead of only the default

Integration tests should create separate contexts for each mode:

```java
Map<String, Object> environment = Map.of(
        "java.naming.ldap.derefAliases", "finding");

LdapContextSource source = new LdapContextSource();
source.setUrl(ldapUrl);
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(environment);
```

Create test cases covering:

1. An alias used as the base DN.
2. An alias located inside the subordinate scope.
3. An alias pointing to a target outside the subtree.
4. Two aliases pointing to the same target.
5. A multi-hop alias chain.
6. An alias cycle.
7. A nonexistent target or an account lacking read access to the target.

Do not use a test server that lacks alias support and conclude all LDAP servers behave identically. Verify feature support and behavior on the directory product being deployed.

## 9. Distinguishing Aliases from LDAP Referrals

Both aliases and referrals let one name lead to other data, but their mechanisms differ.

| Criterion | Alias | Referral |
| --- | --- | --- |
| Target reference | DN in `aliasedObjectName` | One or more URLs in the referral |
| Who processes it | LDAP server dereferences during search | Client receives referral and decides how to handle it |
| Can it point to another server? | Alias points to a DN; resolution occurs within the directory server handling the alias | Yes; URLs can point to a different host/port/server |
| Main control | `java.naming.ldap.derefAliases` | `java.naming.referral` or `ContextSource.setReferral(...)` |
| Modes | never/searching/finding/always | ignore/follow/throw |
| Primary risks | Expanding search scope, loops, duplicates | Following unexpected URLs, credential delegation, partial results |

### 9.1. What is a referral?

A referral provides information about another server or service that can continue processing an operation. During an LDAP search, a server can return `SearchResultReference` when the client must query additional servers to complete the search.

An example referral entry may contain a URL:

```ldif
dn: ou=partners,dc=example,dc=org
objectClass: top
objectClass: referral
objectClass: extensibleObject
ou: partners
ref: ldap://partner-directory.example.net/ou=partners,dc=partner,dc=net
```

This example only illustrates the referral concept; schema/DIT content rules and support for referral entries depend on the directory server.

Unlike an alias, a referral is sent back to the client. The client must decide whether to follow that URL and which credentials/TLS settings to use.

### 9.2. Referral policies in JNDI

JNDI uses the `java.naming.referral` property, also defined as the constant `Context.REFERRAL`:

| Value | Behavior |
| --- | --- |
| `ignore` | Do not follow referrals automatically; depending on server/provider, may encounter `PartialResultException` if results are incomplete |
| `follow` | LDAP provider follows referrals automatically |
| `throw` | Throws `ReferralException` for manual application handling |

The JDK LDAP provider defaults to `ignore` when unconfigured. Spring LDAP provides `AbstractContextSource.setReferral(String)` to choose a strategy.

Example:

```java
LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setReferral("follow");
```

Never enable `follow` solely to silence partial-result errors. Referrals can point to different hosts requiring different TLS trust, DNS, ports, credentials, and ACLs. Explicitly verify allowed endpoints and authentication rules before following referrals.

### 9.3. Referrals can expose credentials

When a client automatically follows referrals, evaluate:

- Is the referral URL within an approved hostname/domain allowlist?
- Are TLS and hostname verification enforced?
- Will the client send credentials to the referred server?
- Are those credentials authorized on the destination directory?
- Are referral hops capped to prevent loops?
- Could a referral point to an internal network address or untrusted endpoint?

Never follow arbitrary referral URLs from an untrusted directory. A referral can redirect connections to a host the application never intended to contact.

### 9.4. Spring LDAP and PartialResultException

The `LdapTemplate` documentation notes that some Active Directory servers do not handle referrals the way the JNDI provider expects; searches can raise `PartialResultException`.

Spring LDAP offers the property:

```java
ldapTemplate.setIgnorePartialResultException(true);
```

When enabled, `LdapTemplate` ignores `PartialResultException` so the search returns normally. **This can yield incomplete results and hide the signal that referrals or unread data remain.** Spring LDAP documentation also notes there is no simple way to be notified of each ignored `PartialResultException` beyond logs.

Enable this workaround only if business logic tolerates partial results and you understand exactly which referrals are skipped. Never enable it to give a search requiring complete data the appearance of success.

### 9.5. Referrals and aliases can occur together

A search can encounter an alias in one branch and a referral in another. In that situation:

- Alias policy controls server-side resolution of alias DNs.
- Referral policy controls whether the client follows server-returned URLs.
- Both can affect the final result set.
- An HTTP-layer success does not prove the search collected every branch.

Test each policy independently and log complete vs. partial result status.

## 10. Configuring Spring LDAP to Keep Aliases and Referrals Separate

A clear configuration sets both policies explicitly:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryContextConfiguration {

    @Bean
    LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        // Alias dereferencing controlled by the JDK LDAP provider.
        source.setBaseEnvironmentProperties(Map.of(
                "java.naming.ldap.derefAliases", "never"));

        // Referral handling controlled by JNDI/Spring ContextSource.
        source.setReferral("ignore");
        return source;
    }
}
```

This is an illustrative configuration for the JDK LDAP provider. If using another provider, verify its corresponding alias property. `never` and `ignore` are two independent choices:

- `never`: do not dereference LDAP aliases.
- `ignore`: do not automatically follow LDAP referrals.

If the application needs aliases for legacy name compatibility, replace `never` with the mode matching your base/search semantics. If the application needs to follow referrals, evaluate hostnames, TLS, and credentials before setting `follow`.

## 11. Security and Access Control with Aliases/Referrals

Aliases and referrals can push a search beyond what a developer initially envisioned. The following measures keep access boundaries clear:

1. **Enforce base DN on the server:** never accept arbitrary base DNs from clients.
2. **Least privilege:** service accounts read only required subtrees and attributes, including alias targets.
3. **Allowlist referral hosts:** follow only administrator-approved URLs.
4. **TLS:** verify certificates and hostnames for every referral endpoint.
5. **Cap alias chains/referral hops:** prevent loops or unbounded traversal.
6. **Bound searches:** apply appropriate scope, filters, and count/time limits.
7. **Check partial results:** never treat partial data as complete.
8. **Observability:** record policy, logical directory, operation, and status; never log credentials or sensitive raw DNs.

### 11.1. Aliases are not an authorization mechanism

Never use aliases as a substitute for access control. Allowing a user to look up entries in OU A does not mean an alias from OU A to OU B should automatically be permitted. Authorization must rely on principal, tenant, target object, and application policy.

### 11.2. Never let clients control alias policy

Avoid APIs like:

```text
GET /api/people?derefAliases=always
```

If clients can choose the policy, they can expand searches into alias targets the application never intended. Alias policy is a server-side configuration per directory and use case, not a free-form request parameter.

### 11.3. Never follow referrals to arbitrary URLs

Referrals are data returned by the directory. If a directory or referral entry is altered by an untrusted principal, the application can be redirected to unexpected endpoints. Enforce allowlists, TLS checks, and credential-forwarding controls before following referrals.

## 12. Testing Aliases and Referrals

Tests must verify **which entries are returned**, not merely that `ContextSource` initializes cleanly.

### 12.1. Alias dereference matrix

Prepare:

- A target entry.
- An alias pointing to the target used as the base.
- An alias inside the subordinate search scope.
- An alias pointing to another alias.
- Two aliases pointing to the same target.
- An alias cycle in an isolated test environment.

Run the same filter/scope under each policy:

| Test | Base alias | Subordinate alias | Outcome to observe |
| --- | --- | --- | --- |
| `never` | Not dereferenced | Not dereferenced | Alias entry is not replaced by target |
| `searching` | Not dereferenced | Dereferenced | Base alias is not auto-resolved |
| `finding` | Dereferenced | Not dereferenced | Base target is found |
| `always` | Dereferenced | Dereferenced | Aliases in both positions are resolved |

Exact results may vary by directory product and schema. Record LDAP result codes, JNDI exceptions, entry counts, and returned DNs.

### 12.2. Testing alias loops

Create an alias cycle in a test directory, never using production data. Verify the server detects the loop and returns an appropriate error instead of hanging indefinitely. Record timeouts/exceptions and ensure the application does not infinitely retry this data error.

### 12.3. Testing referrals separately

Create a test referral pointing to a second test server:

- `ignore`: verify the application does not auto-follow and understand partial-result behavior.
- `follow`: verify the client connects only to allowlisted endpoints with valid TLS and credentials.
- `throw`: if using JNDI directly, verify `ReferralException` handling; with `LdapTemplate`, note the abstraction does not provide a full manual referral workflow.

Do not substitute alias tests for referral tests; they are different mechanisms.

### 12.4. Testing PartialResultException

With a server returning continuation references:

- Verify whether the search covered all branches or only part of them.
- Test with `ignorePartialResultException=false` to detect errors.
- If set to `true`, verify business logic accepts partial result sets and emits proper telemetry.
- Never mark synchronization complete if referrals were skipped unhandled.

### 12.5. Testing permissions

Use a service account matching production:

- Permitted to read alias targets.
- Not permitted to read out-of-scope sensitive subtrees.
- Aliases pointing outside the subtree do not cause the API to leak data.
- Referrals to non-allowlisted hosts are rejected.
- Referral targets with invalid certificates are rejected.
- Credentials are never sent to unintended hosts.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Searching through base alias returns no data | Policy is `never` or `searching` | Check whether `finding`/`always` is needed |
| Subordinate search does not expand aliases | Policy is `never` or `finding` | Use `searching`/`always` if required by business logic |
| Enabled `SearchControls.setDerefLinkFlag(true)` yet aliases unchanged | Flag is unrelated to LDAP aliases | Use JNDI `java.naming.ldap.derefAliases` |
| JDK default dereferences too broadly | Property unset; JDK provider defaults to `always` | Set mode explicitly |
| Search returns extra entries from another branch | Alias target lies outside expected subtree | Check policy, target DN, ACLs, and base DN |
| Results contain duplicates | Multiple aliases point to target; server behavior varies | Test and deduplicate by target key if needed |
| Alias cycle causes error | Alias data forms a loop | Fix data, record error, never retry infinitely |
| Modifying via alias does not update target | Update operations do not dereference aliases | Use the target's real DN |
| Referral not followed | Policy is `ignore` or server/provider returns partial result | Check referral policy and `SearchResultReference` |
| Following referral hits TLS/auth error | Referral endpoint has different trust/credentials | Allowlist host, configure valid TLS and credentials |
| Active Directory search throws `PartialResultException` | Incompatible server/provider referral handling | Consider workaround only after assessing missing data |
| Enabling `ignorePartialResultException` makes search "succeed" | Partial-result signal was suppressed | Ensure business logic accepts incomplete results |
| Changed property yet context behaves as before | Environment was captured when context initialized | Create a new context and re-test |
| Alias behavior differs across environments | Different providers/servers or defaults | Configure explicitly and test each environment |

## 14. Self-Practice Exercises

**Question 1.** In which attribute does an alias entry store the target DN? What structural characteristics does the `alias` object class have?

*Hint:* `aliasedObjectName`; `alias` is a structural object class and an alias entry is a leaf with no subordinates.

**Question 2.** What is the difference between `searching` and `finding`?

*Hint:* `searching` dereferences aliases within the subordinate search scope; `finding` dereferences an alias when locating the base object.

**Question 3.** Which alias dereference mode does the JDK LDAP provider default to if the property is not configured?

*Hint:* Oracle's JNDI LDAP provider documents `always` as the default; do not generalize this default to every provider.

**Question 4.** Why does `SearchControls.setDerefLinkFlag(true)` not replace `java.naming.ldap.derefAliases=always`?

*Hint:* One flag controls JNDI link handling; the property controls the alias dereferencing field in LDAP `SearchRequest`.

**Question 5.** Should an alias inside a public OU be allowed to point into a payroll OU?

*Hint:* No, unless policy and authorization permit it. An alias can expand searches to targets outside the intended subtree.

**Question 6.** Are aliases automatically dereferenced when calling Modify/Delete?

*Hint:* No. Alias dereferencing applies to read/search operations per the JNDI provider; update operations do not redirect to the target.

**Question 7.** What is the most important difference between a referral and an alias?

*Hint:* An alias holds a DN and is dereferenced by the server; a referral holds URLs and the client decides whether to follow them.

**Question 8.** Why can setting `ignorePartialResultException=true` be dangerous for a sync job?

*Hint:* The job can mark itself complete even though some referrals/branches were never read, leaving synced data incomplete.

**Question 9.** If the alias policy changes after a `Context` has already been created, will changing the environment property take effect?

*Hint:* The Oracle JNDI provider reads the property at context creation time; a new context must be created for it to apply.

**Question 10.** What must be tested when enabling referral following?

*Hint:* Host allowlists, TLS/hostname verification, credential forwarding, referral hop limits, partial results, and permissions on the destination directory.

## 15. Takeaways

- An **alias entry** belongs to object class `alias` and stores the target DN in `aliasedObjectName`; aliases are leaf entries.
- LDAP `SearchRequest` defines four modes: `neverDerefAliases`, `derefInSearching`, `derefFindingBaseObj`, and `derefAlways`.
- For the JDK LDAP provider, the property is **`java.naming.ldap.derefAliases`**; string values are `never`, `searching`, `finding`, and `always`. Oracle documents the provider default as `always`.
- `searching` applies to aliases in the subordinate search scope; `finding` applies to an alias at the base object.
- `SearchControls.setDerefLinkFlag(...)` is **unrelated** to LDAP alias dereferencing.
- Alias policy affects reads/searches; add/modify/delete do not automatically dereference aliases to targets.
- Aliases can expand searches beyond the expected subtree, introduce duplicates, or form loops; servers MUST detect alias loops.
- **Aliases differ from referrals:** aliases point to DNs and are handled by the server; referrals hold URLs and the client decides whether to follow them.
- Referral policies use `ignore`/`follow`/`throw` via JNDI `Context.REFERRAL` or Spring `ContextSource.setReferral(...)`.
- Never enable referral following without verifying hostnames, TLS, credential delegation, allowlists, and hop limits.
- `ignorePartialResultException=true` can mask incomplete search results; use it only when business logic accepts partial results.
- Test against the actual directory product, provider, schema, service account, and deployment environment.

**Official references:**

- [RFC 4511 — LDAP: The Protocol, Section 4.5.1.3](https://www.rfc-editor.org/rfc/rfc4511): four `SearchRequest.derefAliases` values, base/subordinate semantics, and alias loop detection.
- [RFC 4512 — LDAP Directory Information Models, Section 2.6](https://www.rfc-editor.org/rfc/rfc4512): `alias` object class, `aliasedObjectName`, and alias entries as leaves.
- [Oracle JNDI Tutorial — Dereferencing Aliases](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/aliases.html): `java.naming.ldap.derefAliases` property, four modes, JDK provider default, and difference from the `SearchControls` link flag.
- [Oracle JNDI/LDAP Service Provider — Guidelines](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap-gl.html): alias property and referral environment.
- [Java API — SearchControls](https://docs.oracle.com/en/java/javase/24/docs/api/java.naming/javax/naming/directory/SearchControls.html): dereference link flag and search controls.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): `setBaseEnvironmentProperties` and `setReferral`.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `search`, `DirContextProcessor`, and `PartialResultException` handling.
- [Oracle JNDI Tutorial — Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): `ignore`/`follow`/`throw` and referral handling.
- [Oracle JNDI Tutorial — Referrals Overview](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/overview.html): comparing aliases and referrals; DN vs. URL.
- [RFC 3296 — Named Subordinate References in LDAP Directories](https://www.rfc-editor.org/rfc/rfc3296): ManageDsaIT and referral entries.
