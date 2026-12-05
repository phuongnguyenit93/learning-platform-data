# Replication, Multiple Naming Contexts, and Cross-Domain Search Limits

In a **Spring Data LDAP** application, querying users with `LdapRepository` or `LdapTemplate` usually starts from a **base DN** and a specific LDAP server. When a system has only one `ou=people,dc=example,dc=org` branch, this model is straightforward. In enterprise environments, however, identities may be split across multiple **naming contexts**, multiple LDAP servers, replicas, and multiple **Active Directory (AD)** domains. Calling a `SUBTREE` search then does not automatically mean every user across the entire organization has been searched.

This lesson in the **Referrals and Topology** chapter clarifies three often-confused concepts: **replication**, **naming contexts/partitions**, and **LDAP referrals**. You will learn what data a server actually holds, why queries may return referrals or partial results, when to choose **Global Catalog** in AD, how to design independent `ContextSource` beans in Spring LDAP, how to merge results safely, how to handle synchronization lag, and how to test against directories. The examples integrate knowledge of DNs, `objectClass`, schemas, ODM, repositories, LDAP filters, ACLs, and TLS from the **SPRING_DATA_LDAP** module.

> **Principle:** a **replica** is a copy of data; a **naming context** defines a slice of the directory namespace; a **referral** is a pointer elsewhere to continue an operation. All three can appear together, yet **none replaces the others**.

## 1. Scenario: One Application, Multiple Identity Domains

Suppose an enterprise has two domains within an AD forest:

```text
Forest: corp.example.org
│
├── Root domain: corp.example.org
│   Naming context: dc=corp,dc=example,dc=org
│   DC: dc-root-01.corp.example.org
│   └── ou=people
│       └── cn=An Nguyen
│
└── Child domain: apac.corp.example.org
    Naming context: dc=apac,dc=corp,dc=example,dc=org
    DC: dc-apac-01.apac.corp.example.org
    └── ou=people
        └── cn=Binh Tran
```

The application needs to display both users in one list. Syntactically, the child domain's DN ends with the root domain's suffix; however, **these are two separate domain naming contexts**, with no guarantee that a `SUBTREE` search on a root domain controller returns every entry from the child domain.

Suppose we execute a query:

```ldap
Base DN: dc=corp,dc=example,dc=org
Scope:   SUBTREE
Filter:  (objectClass=user)
```

On a **standard LDAP domain controller** in the root domain, the client may receive only results from the partition that DC can serve, plus referrals/continuation references for other partitions. The final outcome depends on topology, server, scope, permissions, and referral handling. **`SUBTREE` defines search depth within the data served by that server; it is not a cross-domain JOIN.**

This example uses **`CN=...` and `objectClass=user` per AD conventions**. With OpenLDAP and `inetOrgPerson`, the tree and query attributes may differ. Never mechanically apply one filter or DN pattern across every product.

## 2. Foundational Terms: DIT, DN, Naming Context, and Partition

LDAP stores entries in a **Directory Information Tree (DIT)**. Each entry has a **Distinguished Name (DN)** formed from Relative Distinguished Names (RDNs) along the path up to the naming root.

```text
dn: cn=An Nguyen,ou=people,dc=corp,dc=example,dc=org
    └── RDN     └─ OU ─┘└──── domain suffix ────┘
```

Distinguish these terms:

| Concept | Example | Meaning |
|---|---|---|
| **DN** | `cn=An Nguyen,ou=people,dc=corp,dc=example,dc=org` | Unique name locating an entry in the tree |
| **RDN** | `cn=An Nguyen` | Name component beneath the parent |
| **Naming context (NC)** | `dc=corp,dc=example,dc=org` | Portion of the namespace served by a directory server as a data partition |
| **Domain naming context** in AD | `dc=apac,dc=corp,dc=example,dc=org` | Partition corresponding to an AD domain |
| **Spring LDAP Context base** | `dc=corp,dc=example,dc=org` | DN prefix configured on the client so APIs can use relative DNs |
| **Search base** | `ou=people` | Starting location for a query relative to context base |
| **Search scope** | `OBJECT`, `ONELEVEL`, `SUBTREE` | Query only base entry, immediate children, or the full subtree |
| **LDAP endpoint** | `ldaps://dc-root-01.corp.example.org:636` | Server/port the client connects to |
| **Replica** | `dc-root-02` holding a copy of the root domain NC | Replicated copy of data |
| **Referral** | LDAP URL pointing to another server/NC | Pointer to where an operation can continue |

In operational docs, **partition**, **suffix**, and **naming context** often appear nearly synonymous, though exact equivalence varies by product. Do not equate **DNS zone**, **AD domain**, **LDAP naming context**, and **physical server**: one server can host multiple naming contexts, and one naming context can be replicated across multiple servers.

### Example of Multiple Naming Contexts on a Single Server

An AD domain controller typically holds at least:

- The **Domain NC** of the domain it belongs to.
- The forest's **Configuration NC**.
- The forest's **Schema NC**.
- Potentially **application directory partitions** or additional configured data slices.

Thus, a single server can list multiple values in RootDSE `namingContexts`. This **does not mean** the server holds complete copies, is writable for all of them, or can find every user across the forest.

## 3. Replication Copies Data; It Does Not Expand Base DNs

**LDAP replication** is the process of keeping copies of directory data close in state. For instance, the root domain has two domain controllers:

```text
                  Logical NC
         dc=corp,dc=example,dc=org
                      │
             replication topology
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
     dc-root-01               dc-root-02
     NC Replica               NC Replica
          ▲                       ▲
          └──── changes synchronized ────┘
```

In **AD DS**, replication among writable domain controllers is typically **multi-master** for writable objects and attributes, using its own conflict-resolution/metadata mechanisms. In **OpenLDAP**, topologies may use `syncrepl` with provider/consumer, multi-provider, or read-only replica models depending on configuration. **Never conclude every LDAP server accepts writes on every replica.**

Replication can produce scenarios like:

1. `dc-root-01` receives a `mail` update.
2. The application reads `dc-root-02` immediately afterward.
3. The second replica **has not received the change yet**, so the search returns the old value.
4. Once replication converges, both servers return the same state.

This is a **replication lag / read-after-write consistency** issue, distinct from LDAP referrals. Clients can receive **successful yet stale** results with no referral or exception.

| Situation | What replication solves | What replication does NOT solve by itself |
|---|---|---|
| DC/LDAP node A goes down | Another replica can be accessed when topology permits | Client still needs failover, DNS, TLS, and connection policies |
| Heavy read load | Read requests can be spread across suitable replicas | Does not fix broad filters, unindexed searches, or N+1 queries |
| Immediate read after write | Data eventually converges via replication | Does not guarantee instant visibility on another replica |
| Searching another domain | Some topologies have partial copies/dedicated services | Does not automatically join all naming contexts |
| Querying sensitive attributes | Replicas enforce their own ACLs/schemas | Does not bypass ACLs or caller permissions |

### Failover Is Not Federation

In a `ContextSource`, a list of URLs selects/fails over among **endpoints equivalent in data and policy**. It does not mean "ask both the root domain server and child domain server and combine the results".

If two URLs serve **two different naming contexts**, putting them in one failover list under the same context base causes wrong results or `noSuchObject`. To query both, design explicit **fan-out**, as shown later.

## 4. Referrals Are Redirection Pointers, Not Data Replicas

Under the LDAP protocol, a server can report that it **cannot or will not execute** an operation and point to another server/service via a **referral**. A referral can carry one or more LDAP URIs.

Illustrative example:

```text
Client ── Search under dc=corp,... ──> Root domain DC
                                         │
                                         ├─ Entries in local NC
                                         │
                                         └─ Reference:
                                            ldap://dc-apac-01.apac.corp.example.org/
                                            dc=apac,dc=corp,dc=example,dc=org
```

In the LDAP protocol, distinguish two related response forms:

| Response type | When it may appear | Meaning |
|---|---|---|
| **Referral result code** | Server cannot serve the operation as requested, e.g., target base is not held here | Client may try the referred LDAP URI |
| **SearchResultReference (continuation reference)** | Server found the search base but wants the client to continue querying a non-local region | Encountered another partition mid-search |
| **Completed search result** | Server returned entries and finished within the served scope | Does not prove every naming context in the organization was searched |

RFC 4511 describes both referrals and `SearchResultReference`. **Do not treat references as ordinary entries**, and do not assume every LDAP client can automatically follow referred URLs correctly in every topology.

### Referral URLs Can Carry More Than a Hostname

Per RFC 4516, an LDAP URL can specify **server, DN, attribute list, scope, and filter**. Example:

```text
ldap://ldap-b.example.org/dc=other,dc=example,dc=org??sub?(uid=u1001)
```

Every component of the URL affects the subsequent request. Never extract just the hostname and keep parameters blindly, nor allow an external server to widen the filter or base beyond the application's authorized business scope.

**A referral does not guarantee the target server accepts the same credentials** or exposes the same attributes. The endpoint may belong to a different organization/policy, lack compatible TLS, or be blocked by network/firewalls.

## 5. Discovering Actual Naming Contexts via RootDSE

**RootDSE** is a special LDAP server entry with an empty DN (`""`), used to publish capabilities and metadata of the connected server. In AD, several attributes help describe the topology.

Commonly queried attributes:

| RootDSE attribute | Common meaning |
|---|---|
| `namingContexts` | List of naming contexts advertised/held by **this server** |
| `supportedControl` | LDAP controls supported by the server |
| `supportedExtension` | Advertised extended operations |
| `defaultNamingContext` (AD) | Default domain NC of the queried DC |
| `rootDomainNamingContext` (AD) | NC of the forest root domain |
| `configurationNamingContext` (AD) | Forest Configuration NC |
| `schemaNamingContext` (AD) | Forest Schema NC |
| `dnsHostName` (AD) | Hostname of the currently connected DC |
| `isGlobalCatalogReady` (AD) | Server GC readiness status when attribute is present |

Test reading RootDSE in an authorized test environment over **LDAPS with certificate verification**:

```bash
ldapsearch -LLL -x \
  -H ldaps://dc-root-01.corp.example.org:636 \
  -D 'cn=svc-reader,ou=service-accounts,dc=corp,dc=example,dc=org' -W \
  -b '' -s base '(objectClass=*)' \
  namingContexts supportedControl supportedExtension \
  defaultNamingContext rootDomainNamingContext \
  configurationNamingContext schemaNamingContext dnsHostName
```

**When reading results:**

- RootDSE must be queried at the **empty base DN**, not `dc=corp,...`.
- `namingContexts` describes **only the queried endpoint**, not a complete list of every domain in the enterprise.
- Some attributes are AD-specific and may be **absent** on OpenLDAP.
- Seeing an NC in RootDSE does not mean you have read/write access to the entire NC.
- A domain controller and a global catalog endpoint on the same machine can differ in **scope and attribute completeness**.

**In Spring LDAP:** if `LdapContextSource` is configured with `base=dc=corp,dc=example,dc=org`, calling `ldapTemplate.lookup("")` normally reads **the entry at the context base**, not RootDSE. To inspect RootDSE, use a dedicated context with an empty base or a standalone LDAP tool.

## 6. Base DN and Scope: How Do They Bound a Query?

Suppose `LdapContextSource` has context base:

```text
dc=corp,dc=example,dc=org
```

And a Spring LDAP query uses:

```java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");
```

The effective search base is `ou=people,dc=corp,dc=example,dc=org`. DNs passed into Spring LDAP APIs are usually interpreted **relative to the configured base path**.

| Scope | Which entries are read? | Risk if misunderstood |
|---|---|---|
| `OBJECT` | Only the entry at the search base | Does not search children |
| `ONELEVEL` | Immediate children of the search base | Misses users nested in child OUs |
| `SUBTREE` | Base entry and descendants searchable by the server | Does not guarantee crossing naming contexts/referrals/ACLs |
| Searching domain root | Sees OUs/users in the local domain NC | Does not automatically include other domains |

**A `SUBTREE` query does not alter the data boundaries held by a server.** In an AD forest with multiple domain NCs, a child domain's NC **does not become local entries of the root domain** merely because its DN shares a suffix.

Do not widen scope from `ONELEVEL` to `SUBTREE` or switch the search base to the forest root just to "make sure we find it". Every scope change needs **authorization**, query budgets, referral-handling rules, and dedicated tests.

## 7. Referral Handling in JNDI and Spring LDAP

Spring LDAP uses **JNDI** at the connection layer. Java JNDI allows configuring `Context.REFERRAL` to `ignore`, `follow`, or `throw`; Spring LDAP exposes `LdapContextSource.setReferral(...)` accordingly.

| Mode | General behavior | Notes |
|---|---|---|
| `ignore` | Does not automatically follow referrals | May throw `PartialResultException` or return incomplete results depending on provider/server |
| `follow` | JNDI attempts to follow referrals automatically | Requires safe DNS, routing, TLS, credentials, and bounds; never enable carelessly |
| `throw` | Surfaces referrals as JNDI exceptions | Useful to detect non-local queries explicitly, but requires managing error handling |

In Spring LDAP, `AbstractContextSource` defaults to `ignore` per Javadoc. Do not infer that this default means "returns complete results with no errors by default".

### Explicit Mode Configuration Example

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setUserDn("cn=svc-reader,dc=example,dc=org");
source.setPassword(secret);
source.setReferral("throw");  // Do not enable auto-follow.
source.setPooled(false);
```

This snippet **illustrates setters**, not a complete Spring bean: if instantiating a source outside a Spring container, complete its lifecycle (`afterPropertiesSet()`) before calling LDAP. In Spring, declare the source as a `@Bean` for container lifecycle management.

### Why Is `ignorePartialResultException(true)` Dangerous When Misunderstood?

Spring LDAP provides these options:

```java
LdapTemplate template = new LdapTemplate(source);
template.setIgnorePartialResultException(false);
template.setIgnoreSizeLimitExceededException(false);
```

`setIgnorePartialResultException(true)` is a workaround for some AD environments that encounter `PartialResultException` when referrals are unhandled. However, it **does not search the referred domains**. Ignoring the exception can produce a list **containing only already-retrieved results**, which is especially dangerous for user authentication, identity sync, or authorization decisions.

Similarly, `setIgnoreSizeLimitExceededException(true)` can leave the application seeing only entries read before hitting the cap; if completeness is required, surface errors or resolve via valid paging/limits.

**Recommended policy:** for workflows requiring completeness, let referral/partial/size-limit errors **surface clearly** and pick another controlled query mechanism. Accept partial results only when the API **explicitly discloses** incomplete scope and never uses them for security decisions.

## 8. Security Risks of Automatic Referral Following

An untrusted referral can point to:

```text
ldap://unexpected.example.net/dc=other,dc=net
```

If `follow` is enabled carelessly:

- The client may connect to **an endpoint outside the allowlist** specified by another server.
- **Bind credentials** or query data risk being sent to an untrusted server, depending on JNDI/provider and auth mechanism.
- `ldap://` can open **unencrypted connections** without a mandatory StartTLS policy, exposing data in some setups.
- The referral target's DNS or certificate may differ from the initial endpoint.
- Referrals can create **loops or deep redirect chains**, increasing latency and load.
- Base/filter or search scope may expand beyond **approved boundaries**.
- Domains may have different ACLs, accounts, or trust boundaries.

RFC 4511 requires referral-following clients to avoid infinite loops. In identity applications, the practical defensive rule is **never auto-follow arbitrary referrals**.

If business logic must follow referrals, confirm the client stack supports full controls: endpoint allowlist, **per-source credential** selection, target server TLS verification, max hop limit, overall deadline, scope/filter bounds, path logging, and loop detection. Do not treat `LdapTemplate` as a fine-grained referral-orchestration engine; for complex topologies, **explicit connections to approved endpoints** are far easier to verify.

**Referrals are not cross-domain authentication mechanisms.** AD forest trusts and auth protocols have their own policies; never automatically forward a user's password/context to a hostname suggested by an LDAP referral.

## 9. Explicit Design: Two ContextSources for Two Domain NCs

A clear approach in Spring Boot is configuring **two `LdapContextSource` and two `LdapTemplate` beans**, each pair with separately managed endpoint, context base, and bind principal.

```text
                 DirectorySearchService
                           │
             ┌─────────────┴──────────────┐
             │                            │
        rootLdapTemplate             apacLdapTemplate
             │                            │
       rootContextSource            apacContextSource
             │                            │
      DC serving root NC           DC serving apac NC
             │                            │
    dc=corp,dc=example,dc=org      dc=apac,dc=corp,...
```

### Illustrative `application.yml` Configuration

```yaml
app:
  directory:
    root:
      url: ldaps://dc-root-01.corp.example.org:636
      base: dc=corp,dc=example,dc=org
      bind-dn: cn=svc-reader,ou=service-accounts,dc=corp,dc=example,dc=org
      password: ${LDAP_ROOT_READER_PASSWORD}
    apac:
      url: ldaps://dc-apac-01.apac.corp.example.org:636
      base: dc=apac,dc=corp,dc=example,dc=org
      bind-dn: cn=svc-reader,ou=service-accounts,dc=apac,dc=corp,dc=example,dc=org
      password: ${LDAP_APAC_READER_PASSWORD}
```

These URLs and DNs are **logical examples**. Real directories may store service accounts in different OUs, use different bind formats, or require SASL/Kerberos. Never create two service accounts without reviewing per-domain permissions and security.

### Two Independent ContextSources and LdapTemplates

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class MultiDomainLdapConfiguration {

    @Bean("rootContextSource")
    public LdapContextSource rootContextSource(
            @Value("${app.directory.root.url}") String url,
            @Value("${app.directory.root.base}") String base,
            @Value("${app.directory.root.bind-dn}") String dn,
            @Value("${app.directory.root.password}") String password) {
        return newSource(url, base, dn, password);
    }

    @Bean("apacContextSource")
    public LdapContextSource apacContextSource(
            @Value("${app.directory.apac.url}") String url,
            @Value("${app.directory.apac.base}") String base,
            @Value("${app.directory.apac.bind-dn}") String dn,
            @Value("${app.directory.apac.password}") String password) {
        return newSource(url, base, dn, password);
    }

    private static LdapContextSource newSource(
            String url, String base, String bindDn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setReferral("throw");
        source.setPooled(false);
        return source;
    }

    @Bean("rootLdapTemplate")
    public LdapTemplate rootLdapTemplate(
            @Qualifier("rootContextSource") ContextSource source) {
        return newTemplate(source);
    }

    @Bean("apacLdapTemplate")
    public LdapTemplate apacLdapTemplate(
            @Qualifier("apacContextSource") ContextSource source) {
        return newTemplate(source);
    }

    private static LdapTemplate newTemplate(ContextSource source) {
        LdapTemplate template = new LdapTemplate(source);
        template.setIgnorePartialResultException(false);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

**What this design guarantees:**

1. The two templates **do not share the same endpoint/base/principal**.
2. `setReferral("throw")` prevents accidental auto-following; referrals must be treated as deliberate topology events.
3. `setIgnorePartialResultException(false)` preserves missing-data signals instead of silently dropping unsearched slices.
4. `setIgnoreSizeLimitExceededException(false)` lets business logic detect truncated result sets.
5. `setPooled(false)` keeps boundaries clear for initial testing without masking errors in pooling layers; when enabling pooling, isolate pools per source, TLS, and credentials.

The Spring container manages `LdapContextSource` bean lifecycles. If creating a source outside a container, finish configuring it and call `afterPropertiesSet()` per contract. With multiple beans of the same type, **always use `@Qualifier`** to avoid mis-wiring or letting auto-configuration pick an unintended source. Verify your Spring Boot/Spring LDAP versions before copying configuration verbatim.

## 10. Fan-Out Search: Query Each Domain Then Merge

If an application genuinely needs to search **both domains**, define the distributed operation in the service layer. This is **different** from putting multiple URLs into a single context source.

Example: find users whose `uid` equals a value, returning the source name and full DN. Each query keeps its own base/scope and does not follow referrals automatically.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class MultiDomainPersonSearch {

    public record PersonHit(
            String sourceId,
            String uid,
            String commonName,
            String fullDn
    ) {}

    private final LdapTemplate rootTemplate;
    private final LdapTemplate apacTemplate;

    public MultiDomainPersonSearch(
            @Qualifier("rootLdapTemplate") LdapTemplate rootTemplate,
            @Qualifier("apacLdapTemplate") LdapTemplate apacTemplate) {
        this.rootTemplate = rootTemplate;
        this.apacTemplate = apacTemplate;
    }

    public List<PersonHit> findCandidates(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        List<PersonHit> hits = new ArrayList<>();
        // If one source fails, let the exception propagate.
        // DO NOT return as if both domains were completely searched.
        hits.addAll(inDomain(rootTemplate, "root", uid));
        hits.addAll(inDomain(apacTemplate, "apac", uid));
        return List.copyOf(hits);
    }

    private static List<PersonHit> inDomain(
            LdapTemplate ldap, String sourceId, String uid) {

        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .timeLimit(2500)
                .countLimit(51)
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        ContextMapper<PersonHit> mapper = ctx -> {
            DirContextOperations entry =
                    (DirContextOperations) ctx;
            return new PersonHit(
                    sourceId,
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getNameInNamespace());
        };

        List<PersonHit> found = ldap.search(request, mapper);
        if (found.size() >= 50) {
            throw new IllegalStateException(
                    "Too many matches; result may be incomplete");
        }
        return found;
    }
}
```

This code is a **multi-source design example**, not a complete production implementation. It assumes both domains share the `inetOrgPerson` schema, `uid`, and `people` OU; in real AD, adjust filters/attributes such as `objectClass=user`, `sAMAccountName`, or `userPrincipalName` per domain policy. `timeLimit` caps only individual searches; production services also need an **overall deadline**, quotas, rate limits, and retry policies.

### Key Rules When Merging Results

- **Never treat UID as globally unique across domains.** `uid=u1001` can exist in two sources. Use `(sourceId, stableObjectId)` or a defined identity key; DNs can change on rename/move.
- `getNameInNamespace()` in the mapper returns the name in the context's namespace; verify the exact DN form on your server/adapter. `getDn()` is usually the DN relative to context base.
- Never use `cn` as a key because display names can collide or change.
- If the root source returns a person and the apac source returns a person with the same `uid`, these are **two candidates**—never arbitrarily pick one for login.
- If one source times out or hits referrals/ACLs/size limits, **do not return a fake complete list**. Throw an error or return an explicit *partial* status for APIs that allow it.
- With parallel fan-out, enforce **concurrency caps, deadlines, cancellation, and connection budgets**. The sequential example above prioritizes clarity of flow.

**Note:** if two endpoints are merely **two replicas of the same naming context**, do not query both and sum entries as if they were distinct domains. Treat them as one **logical data source**, picking an appropriate replica or reconciling under consistency policies.

## 11. Searching a User for Login: Never Pick a Domain Arbitrarily

In LDAP authentication, mixing up naming contexts can lead to **authenticating the wrong identity**. For example, both domains might contain an account `sam`.

A safe implementation must:

1. Determine the tenant/domain from a **trusted source** such as normalized email/UPN, identity registration, or managed mapping; never assume short usernames are globally unique.
2. Search within the **authorized domain scope** using safe attributes and filters.
3. Require **exactly one DN**, never taking the first match from a fan-out list.
4. Bind with the **exact user's** DN and credentials over an appropriate TLS channel, or use an organization-approved cross-domain authentication scheme.
5. Separate LDAP bind authentication from reading groups/roles and application permissions.

**Never try a password sequentially across every domain and accept whichever domain binds first** unless explicitly mandated by a defined login policy. Doing so causes account lockouts, enumeration leaks, principal confusion, and auditing complexity.

When reading cross-domain group memberships, a group DN may reference objects in another NC. ODM `@Attribute(name="member")` only maps **DN string values**; it does not resolve cross-domain references like a SQL foreign key or JPA JOIN.

## 12. Does Active Directory Global Catalog Solve Forest-Wide Search?

**Global Catalog (GC)** is a search service within an AD forest. It can provide a **partial copy** of objects from domains across the forest, alongside fuller data for the domain its DC hosts per its role.

Common ports:

| AD Service | Port | Notes |
|---|---|---|
| LDAP on domain controller | TCP 389 | Can use StartTLS when configured |
| LDAP over TLS on domain controller | TCP 636 | LDAPS |
| Global Catalog | TCP 3268 | GC LDAP search; connection protection must be considered |
| Global Catalog over TLS | TCP 3269 | GC over TLS |

For **finding users across multiple domains in the same forest**, GC can be a better fit than chasing referrals manually. However:

- GC replicates only a **Partial Attribute Set** (*PAS*) for objects from other domains; attributes outside that set may be absent.
- A GC hit **does not mean** you can read all ACLs, group memberships, sensitive attributes, or provisioning attributes.
- GC is primarily for search/discovery. **Never treat a GC endpoint as the place to perform general LDAP writes.**
- GC data freshness depends on replication; results can lag.
- GC does not automatically span into **other forests** merely because a trust exists.
- Always check domain, `objectGUID`/`objectSid`, and identity rules so two distinct people are not merged.

Illustrative search over GC via TLS:

```bash
ldapsearch -LLL -x \
  -H ldaps://gc01.corp.example.org:3269 \
  -D 'cn=svc-gc-reader,ou=service-accounts,dc=corp,dc=example,dc=org' -W \
  -b 'dc=corp,dc=example,dc=org' -s sub \
  '(sAMAccountName=u1001)' \
  distinguishedName sAMAccountName cn
```

DNs, bind accounts, and permissions in examples must be **configured for your real AD**. Never assume AD permits SIMPLE binds or exposes every attribute under the same policy. For attributes absent from GC, identify the **target domain NC** and query an appropriate domain controller instead of concluding the attribute does not exist.

### GC + Direct Query Strategy

```text
Search people across the forest
          │
          ▼
  GC (location info)
          │
          ▼
  Identify domain/object identity
          │
          ├── Needs attributes in Partial Attribute Set
          │       └── Use GC result if sufficient and authorized
          │
          └── Needs domain-specific attributes/writes
                  └── Access the appropriate DC via
                      domain-specific ContextSource, TLS, and ACLs
```

GC is a **discovery aid**, not a license to bypass differing authentication, authorization, and policies across domains.

## 13. Consistency Under Replication and Fan-Out

A workflow may update an entry on a writable DC and then query another replica or GC only to see stale data.

```text
writeTemplate → writable DC A
                  │
                  ├─ Modify succeeds
                  │
                  └─ Replication (may lag)
                          │
                          ▼
                    Read replica B / GC
                          │
                          └─ May return stale value
```

This is **read-after-write inconsistency**. Mitigations depend on business needs:

| Need | Strategy |
|---|---|
| Displaying a rarely changing user list | Eventual consistency with reasonable indicators/caching may be acceptable |
| Verifying a freshly updated email | Read-after-write from the writable endpoint or a mechanism guaranteed to see the change |
| Just revoked admin privileges | Avoid relying on potentially lagging group caches/GC replicas; enforce tighter security policies |
| Syncing users across systems | Use proper change feeds/cookies, idempotency, and reconciliation |
| Failing over to another replica | Check replica state, topology, read/write policy, and lag |

**Do not solve this by "querying all replicas and picking the value that looks newest"** without understanding version metadata and conflict resolution. Timestamps across servers do not necessarily establish a reliable global ordering.

In Active Directory, `uSNChanged` is DC-specific metadata; never use one DC's USN as a forest-wide clock. On other servers, understand the corresponding replication generation, cookies, and retention behavior.

## 14. Multi-Domain Search Is Neither a Transaction Nor a Snapshot

When a service queries two domains sequentially:

```text
T0: Search root domain → 100 entries
T1: A user is moved/renamed or created/deleted
T2: Search APAC domain → 80 entries
T3: Service merges → 180 entries
```

The two results may not reflect the same **atomic point in time**. If a user moves between NCs during T0–T2, they could temporarily **appear twice or go missing** in the aggregation depending on replication and provisioning timing.

Therefore, define:

- **Logical source** and ownership of each entry/attribute.
- A stable identifier if provided by the server, such as AD's `objectGUID` or `entryUUID` on some LDAP servers.
- How to handle moves/renames and out-of-scope objects.
- Acceptable API latency/completeness bounds.
- When full reconciliation or server-supported sync mechanisms are required.

**LDAP Search is not a cross-domain JOIN, and fan-out does not create an ACID transaction across NCs.** If a product demands strictly consistent identity state for security decisions, design an appropriate data/authorization architecture rather than stitching together arbitrary search responses.

## 15. ACL, TLS, and Secret Scoping Across Multiple Domains

A DNS-valid endpoint does not mean the application is **permitted** to access entries/attributes inside it.

**Authorization principles:**

1. Each context source uses its **own bind account** or approved auth mechanism with least privilege on the right NC.
2. Queries use an **attribute allowlist** such as `uid`, `cn`, and `mail` as needed; never automatically sync passwords, ACLs, tokens, or sensitive groups.
3. API-level authorization still applies to the caller; a service account being able to read an entry **does not mean every web user may view that entry**.
4. Never forward bind credentials from domain A to referral URLs or domain B without an explicit security contract.
5. Protect secrets; never hardcode passwords in source code or logs.
6. Use LDAPS/StartTLS with **certificate and hostname verification on every endpoint**; switching hosts crosses a new trust boundary.
7. When ACLs change and a search no longer sees an entry, do not assume the entry was deleted.

In particular, **never enable `ignorePartialResultException(true)` and use the results to decide privilege revocations or grants**. Incomplete results can cause wrong authentication, erroneous sync deletions, or unintended access.

### Safe Queries Still Require Safe Base/Scope

`LdapQueryBuilder.where("uid").is(userInput)` and `EqualsFilter` escape **values** per LDAP filter syntax. They **do not automatically bound naming contexts**. Conversely, a narrow base cannot fix an unsafe string-concatenated filter.

Combine all of these:

- Fixed base/endpoint or mapping derived from an authenticated tenant/domain.
- Appropriate scope.
- Filter builders for user-supplied values.
- Attribute allowlists and size/time limits.
- ACL/TLS enforcement and completeness checks.

**DN escaping** must use `LdapNameBuilder`/`LdapName`; never substitute LDAP filter escaping for DN escaping.

## 16. Performance, Paging, and Budgets for Multi-Source Queries

A single-domain search costs roughly one logical LDAP operation; fanning out across N sources incurs **N or more searches**, before counting paging, referrals, or retries.

| Metric | Purpose |
|---|---|
| LDAP searches per source | Measure how much load fan-out adds |
| p50/p95/p99 latency per source | Spot slow domains or lagging replicas |
| Overall request deadline | Prevent one hung domain from stalling requests indefinitely |
| Pool active/idle/wait counts | Prevent concurrent fan-outs from exhausting connections |
| Page counts and continuation cookies | Verify all entries were read |
| Size/time limit errors | Detect potentially truncated responses |
| Referral/`PartialResultException` | Detect incomplete query scope |
| DNS/TLS/certificate errors | Spot trust/endpoint failures |
| Duplicate or collision counts | Spot identity mix-ups or redundant replica queries |
| Replication lag per source | Explain stale data |

**Per-source paging is not global paging.** If an app sends `pageSize=50` to two sources and merges results, that is not "the first page of 50 globally sorted results". Each source has its own cookie, sorting, and consistency; stable aggregated pagination requires a composite cursor design or a centralized index layer.

**Do not equate a referral hop with an LDAP page.** A referral redirects to another data location; paging splits one search result set via a control. Both add network round trips.

With parallel fan-out, set concurrency caps and overall timeouts. Never use unbounded auto-follow referrals as a "coverage booster" without measuring cost.

## 17. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Remediation |
|---|---|---|
| `SUBTREE` query misses child-domain users | Current DC only serves root domain NC | Inspect RootDSE; query the right child DC or GC |
| `PartialResultException` during AD search | JNDI/referrals not handled compatibly | Map topology and design explicit multi-source queries; do not merely suppress errors |
| Enabled `ignorePartialResultException(true)` and fewer users appear | Referrals skipped; data missing | Report incomplete status; query required NCs |
| `follow` fails with DNS error | Referral host unresolvable/unreachable | Check DNS/routing/endpoint allowlist |
| `follow` fails TLS or credentials | Target endpoint sits in another trust domain with incompatible config | Stop auto-following; configure separate connections |
| RootDSE omits `defaultNamingContext` | Server is not AD or does not publish that attribute | Rely on `namingContexts` and server documentation |
| `lookup("")` returns base entry | `ContextSource` has a non-empty base | Use a dedicated RootDSE context |
| GC omits a needed attribute | Attribute is outside Partial Attribute Set or ACLs | Read from domain DC after locating object |
| Reading replica shows old `mail` | Replication lag | Verify against writable DC or adjust consistency policy |
| Duplicate user after fan-out | Two sources share an NC/replica or short logins collide | Key by source + stable identity; verify ownership |
| Writing via GC fails | GC is not a suitable writable endpoint | Target writable DC/NC with proper ACLs |
| Search returns only 1,000 entries | Size limit/server policy/paging | Implement paging and completeness checks; never assume complete |
| Parent DN shares suffix yet search misses child domain | NC boundary, not just RDN structure | Check partitions/referrals/GC |
| Referral loop when crossing domains | Misconfigured routing/config or referral chaining | Enforce hop limit/visited set; use explicit targets |
| Cross-domain group memberships missing | Differing attributes/GC/ACL/primary/nested groups | Choose group lookup mechanism per domain and policy |
| Multi-URL failover drops users | URLs serve different NCs | Split `ContextSource` beans; never use failover for fan-out |

A critical mistake is **treating an empty list as "user does not exist"** when the query actually hit ACLs, referrals, or size/time limits. Distinguish **completed no-match** from **indeterminate due to incomplete search**.

## 18. Integration Testing Topology Against a Directory

Service unit tests can confirm two `LdapTemplate` beans were called, yet **cannot prove which NC an LDAP server holds or how referrals behave**. You need a test environment with multiple naming contexts/endpoints, or a real AD/OpenLDAP lab configured for the scenarios.

| Test case | Setup | Expected outcome |
|---|---|---|
| Root DC RootDSE | Query `namingContexts` | Confirms NCs advertised by server |
| Child DC RootDSE | Query `namingContexts` | Confirms separate domain NC |
| Search root NC only | Use root context source | Does not claim full child-domain coverage |
| Search child NC only | Use child context source | Returns child users per scope/ACLs |
| Two-domain fan-out | Two valid endpoints | Merges candidates accurately with source IDs |
| Same UID in two domains | Create two users sharing short login | Does not arbitrarily pick one as sole identity |
| Two replicas of same NC | Query both in test | Recognizes them as duplicate logical data source |
| Referral returned | Search crosses server boundary | Detects referral/partial; never drops silently |
| Referral to unknown host | Referral URL outside allowlist | Does not connect or send credentials |
| Referral loop | Lab topology configured with cycle | Bounds hops and fails cleanly |
| One domain down | Stop one endpoint | Completeness-required API returns error, not fake success |
| Lagging replica | Update `mail` on writer then read replica | Post-write verification obeys consistency policy |
| GC cross-domain search | GC ready | Locates objects within GC capabilities |
| Attribute outside GC PAS | Query non-replicated attribute | Does not interpret missing attribute as deleted |
| Size limit / paging | More entries than one page | Never marks truncated results as complete |
| Insufficient ACL | Bind account restricted on one NC | Does not escalate or skip domain silently |
| Bad TLS certificate | One host fails CA/hostname check | Fails closed; never falls back to cleartext |
| Special characters in DN | RDN contains commas/parentheses | DN/filter escaping works properly |
| Move/rename user | User changes OU or NC in test workflow | Identity mapping/cache updates per contract |
| Aggregated sort/page | Two sources return different orders | Does not assume per-source page equals global page |

### Cross-Checking with LDAP CLI Tools

**1. Read RootDSE on each endpoint.** Use `ldapsearch -b '' -s base` from section 5 to compare `namingContexts` and AD attributes if present.

**2. Search root NC independently:**

```bash
ldapsearch -LLL -x \
  -H ldaps://dc-root-01.corp.example.org:636 \
  -D 'cn=svc-reader,ou=service-accounts,dc=corp,dc=example,dc=org' -W \
  -b 'ou=people,dc=corp,dc=example,dc=org' -s sub \
  '(uid=u1001)' uid cn
```

**3. Search child NC independently:**

```bash
ldapsearch -LLL -x \
  -H ldaps://dc-apac-01.apac.corp.example.org:636 \
  -D 'cn=svc-reader,ou=service-accounts,dc=apac,dc=corp,dc=example,dc=org' -W \
  -b 'ou=people,dc=apac,dc=corp,dc=example,dc=org' -s sub \
  '(uid=u1001)' uid cn
```

Both commands are **templates for test directories using `uid`/`inetOrgPerson`**; AD typically requires adjusting filters. Never use privileged production accounts or test referrals against unauthorized hosts.

**4. Compare.** Confirm a root search and a child search yield distinct sets per configuration; the fan-out API must report exact sources. If an endpoint fails to return complete data, inspect errors rather than concluding no users exist.

## 19. Scenario Exercise

A Spring Boot application currently has a single `LdapContextSource`:

```text
url  = ldaps://dc-root-01.corp.example.org:636
base = dc=corp,dc=example,dc=org
referral = ignore
```

The company adds the domain `apac.corp.example.org`. Developers widen the search scope to `SUBTREE` to "find all employees", yet the API still misses some APAC users; occasionally Spring LDAP logs `PartialResultException`. One developer suggests enabling `setIgnorePartialResultException(true)` and adding the APAC URL to `setUrls(...)` as a failover endpoint.

**Questions:**

1. Why doesn't a `SUBTREE` search on the root DC guarantee reading the entire child domain?
2. Which RootDSEs should be inspected, and what does `namingContexts` reveal?
3. Would replication between two root DCs solve searching the child domain? Why or why not?
4. Distinguish `Referral result code` from `SearchResultReference`.
5. Why is ignoring `PartialResultException` not a solution for domain-wide search?
6. Why can putting URLs of two different NCs into a failover list produce wrong data?
7. When should you choose two separate `ContextSource`/`LdapTemplate` beans vs. GC?
8. If both root and APAC have `uid=u1001`, may the service pick the first hit to authenticate?
9. Why might GC find a user yet omit several attributes needed by business logic?
10. After updating an email on the root DC and reading another replica, why might stale data still appear?
11. What protections are needed when a referral points to a hostname outside the allowlist?
12. How should an API returning 50 users/page across two domains design pagination and ordering?
13. Propose at least six integration tests covering referrals, ACLs, TLS, GC, duplicate UIDs, and replication lag.

**Reference hints:** recognize that the root NC and APAC NC are distinct data partitions. Replication within one NC does not merge distinct NCs. Referrals are pointers that may require controlled endpoint switching; ignoring partial exceptions risks hiding missing data. GC helps cross-forest/cross-domain discovery but has a Partial Attribute Set. For completeness-critical workflows, define explicit sources/endpoints/scopes, fail closed if any portion fails, and use identity keys distinguishing source/domain.

## 20. Pre-Deployment Checklist

Final review:

- [ ] Distinguished **replication**, **naming context/partition**, and **referral**.
- [ ] Queried each endpoint's RootDSE; verified `namingContexts` and AD topology attributes.
- [ ] Mapped which **endpoint/base/principal** each `ContextSource` uses and which logical NC it serves.
- [ ] Never assumed **SUBTREE** searches across all domains or forests automatically.
- [ ] Never used failover URL lists to replace **multi-NC fan-out**.
- [ ] Chose referral mode `ignore/follow/throw` based on risk; never auto-following unknown hosts.
- [ ] Never equated `setIgnorePartialResultException(true)` with complete search results.
- [ ] Applied escaping, base/scope bounds, and attribute allowlists to LDAP filters; prevented LDAP injection.
- [ ] Verified LDAPS/StartTLS CAs and hostnames on every endpoint; prevented arbitrary credential forwarding.
- [ ] Defined policies for single-source errors, size/time limits, paging, and overall request deadlines.
- [ ] Tagged results with source IDs and stable identities; avoided relying solely on UID, CN, or mutable DNs as global keys.
- [ ] Understood when to use AD Global Catalog and the limits of its Partial Attribute Set.
- [ ] Established replication-lag/read-after-write policies for sensitive identity data.
- [ ] Separated authentication from authorization; verified cross-domain group memberships explicitly.
- [ ] Tested referrals, cross-domain searches, ACLs, TLS, GC, duplicate identities, failover, and replica lag.

### Standards and Official Documentation

- [RFC 4511 — LDAP: The Protocol (referrals and SearchResultReference)](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4516 — LDAP Uniform Resource Locator](https://www.rfc-editor.org/rfc/rfc4516).
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html).
- [Spring LDAP — AbstractContextSource Java API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html).
- [Spring LDAP — LdapTemplate Java API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
- [Microsoft Learn — RootDSE](https://learn.microsoft.com/en-us/windows/win32/adschema/rootdse).
- [Microsoft Learn — Attributes Included in Global Catalog](https://learn.microsoft.com/en-us/windows/win32/ad/attributes-included-in-the-global-catalog).

**Conclusion:** when a Spring Data LDAP application runs across multi-server/multi-domain infrastructure, a successful query does not necessarily cover all required data. You must understand **which naming contexts** a server holds, how data is **replicated**, **which endpoints** referrals point to, and which attributes **Global Catalog** provides. By aligning `ContextSource` beans with real data sources, handling partial/referral states deliberately, bounding DNs/scopes/ACLs, verifying TLS, and testing replication lag, a Java application can query identities across domains **within exact scope, explainably, and without compromising security**.
