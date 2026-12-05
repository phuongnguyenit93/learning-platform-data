# When to Use `LdapTemplate` Instead of Repository in Spring LDAP

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Spring Data LDAP Repository**, **`LdapTemplate`**, and **`LdapClient`** by abstraction level and control over LDAP operations.
2. Choose Repository for simple queries and CRUD on **ODM entities**, while recognizing when a use case calls for `LdapTemplate`.
3. Write searches with `LdapQueryBuilder` specifying base DN, scope, filter, attribute list, count limit, and time limit.
4. Read entries without ODM entities using `AttributesMapper` / `ContextMapper`, and modify a single attribute using an LDAP modify operation.
5. Recognize when to use LDAP controls, handle large result sets, perform bind authentication, track errors, and test directory operations.
6. Place `LdapTemplate` behind a service or a custom repository to keep business APIs clear and safe.

> **Principle:** Prefer the highest level of abstraction **that still accurately expresses the required LDAP behavior**. Use Repository when the task is genuinely entity CRUD and concise queries. Choose `LdapTemplate` when you need control over how an operation is sent to the directory, which data is read or modified, or how the LDAP server executes the search. There is no need to discard Repository just because one query is specialized.

## 1. A Use Case Where Repository Starts to Feel Forced

Suppose an HR application uses LDAP, with `ContextSource` configured with base DN `dc=example,dc=org`. The directory has the following branches:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=nam
│   └── ou=external
│       └── uid=mai
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── uid=buildbot
```

A standard directory screen needs "find people whose `uid` is `lan`":

```java
public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
```

The `findByUid` method is readable and useful. Now suppose an audit screen must **scan only direct children of `ou=people`**, fetch **`uid`, `cn`, `mail`**, filter by **multiple optional criteria**, cap at **100 entries / 2 seconds**, and possibly inspect **each result's DN**. There is also an administrative action to **append one value to a group's multi-valued `member` attribute**.

Writing a series of `findByUidAndCnOrMail...` methods and loading full entities makes search semantics hard to control. `@Query` can handle **fixed filters, base, scope, and limits**, yet is still less suitable than a targeted operation when you need dynamic filters, partial attribute reads, custom mappers, or LDAP modify operations.

This is where `LdapTemplate` should be considered.

## 2. Three API Layers and Responsibility Boundaries

```mermaid
flowchart TD
  A["Controller / use case"] --> B["Directory service (business contract)"]
  B --> C["Spring Data LDAP Repository"]
  B --> D["LdapTemplate"]
  B --> E["LdapClient (if appropriate)"]
  C --> F["ODM + LdapOperations"]
  D --> F
  E --> G["LDAP operations"]
  F --> H["ContextSource"]
  G --> H
  H --> I["LDAP server: DN, schema, filter, ACL"]
```

| API | Best Fit | Control | What to Remember |
| --- | --- | --- | --- |
| **Spring Data LDAP Repository** | Familiar CRUD/queries over entities with `@Entry`, `@Id`, `@Attribute` | Derived queries, `@Query`, query methods accepting `LdapQuery` | ID is a DN (`javax.naming.Name`); `LdapRepository<T>` takes one type parameter; does **not** support JPA-style Repository paging/sorting |
| **`LdapTemplate`** | Bounded searches, custom mappers, lookups, per-attribute modifications, LDAP controls, lower-level ODM APIs | `LdapQuery`, `SearchControls`, `AttributesMapper`, `ContextMapper`, `DirContextProcessor`; CRUD by DN and ODM | Developer owns search design, resource limits, and result interpretation |
| **`LdapClient`** | Applications wanting a newer fluent API for search/bind/modify/unbind/authenticate, with streaming support | Clear method chaining, integrated mappers/search controls | Per Spring LDAP configuration docs, `LdapClient` currently **does not support ODM**; when ODM is needed, use `LdapTemplate` or Repository |
| **Raw JNDI** | Highly specialized capabilities beyond Spring LDAP APIs | Lowest-level control over protocol/JNDI | Manage context lifecycle, naming exceptions, and cleanup manually; use only when strictly required |

These APIs can **coexist within one application**. For instance, a Repository handles most operations on `DirectoryPerson`, while a service uses `LdapTemplate` to modify a single group attribute directly without loading and rewriting the entire entity.

### Do not confuse Repositories with JPA APIs

LDAP is a tree of entries, each with a **distinguished name (DN)** and schema-governed attributes. A `findBy...` method name translates into an **LDAP search filter**, not SQL. Search behavior also depends on:

- **Search base**: where to start, such as `ou=people` relative to the `ContextSource` base.
- **Scope**: `OBJECT`, `ONELEVEL`, or `SUBTREE`.
- **Filter**: LDAP conditions such as `(&(objectClass=inetOrgPerson)(uid=lan))`.
- **Controls/limits**: returning attributes, entry/time limits, and LDAP request controls.
- **ACLs and schema**: whether the bind account can see the entry; whether attributes are valid and have appropriate matching rules.

Therefore, calling `findByUid("lan")` does not mean "find the single unique record" if multiple OUs can share the same `uid`. A Spring Data LDAP entity's ID is its DN, not the `uid` value.

## 3. Clear Signals to Choose `LdapTemplate`

| Practical Need | How Far Repository Goes | Why `LdapTemplate` Makes Sense |
| --- | --- | --- |
| Query by a few fixed attributes | `findByUid`, `findBySnAndGivenName`, `@Query` usually suffice | **No need to switch** to Template yet |
| Search with fixed base/scope/limits | `@Query(base=..., searchScope=..., countLimit=..., timeLimit=...)` may suffice | Template needed only for extra requirements |
| Filters varying by user choice, multiple branches, or combined conditions | Requires many methods, or passing `LdapQuery` to Repository | Template + `LdapQueryBuilder`/`Filter` fits when precise control is required |
| Fetch only a few attributes without full entity | Repository maps the configured ODM entity model | `search` + `AttributesMapper` returns a compact DTO |
| Need DN alongside attributes without an ODM entity | Entity queries can weigh down the model | `ContextMapper` extracts both entry and DN from context |
| Add/remove/replace **one value** of a multi-valued attribute | `save` on an entity does not always express the exact modify type | `modifyAttributes` with `ADD_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, or `REPLACE_ATTRIBUTE` |
| Rename DN, create/delete entries by LDAP path | ODM CRUD handles standard cases | `rename`, `bind`, `unbind`, or ODM `create/update/delete` lets you pick the exact operation |
| Server-side paging, sort control, or specialized controls | Spring LDAP Repository does not support standard paging/sorting | `LdapTemplate.search(..., DirContextProcessor)` with connection control |
| Read special/operational attributes | ODM does not necessarily load attributes omitted from entity schema | `lookup`/`search` with explicit returning attributes |
| Control bind authentication | Not the responsibility of a CRUD Repository | `LdapTemplate.authenticate` or Spring Security LDAP integration |

A practical point: `LdapRepository<T>` **does** provide methods like `findAll(LdapQuery)` and `findOne(LdapQuery)`. If you only need dynamic filters while still wanting ODM results, you can stay with Repository. **Switch to Template only when its extra control genuinely adds value.**

## 4. Minimal Configuration and Basic Repository

The following examples assume the project declares version-compatible Spring LDAP and Spring Data LDAP dependencies, configures a `ContextSource` using LDAPS/StartTLS per infrastructure policy, and grants appropriate read permissions. With `ContextSource` base `dc=example,dc=org`, DNs like `ou=people` in code are **relative** DNs.

```java
package example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Configuration
public class DirectoryAccessConfig {
    @Bean
    LdapTemplate ldapTemplate(BaseLdapPathContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

In a real application, `ContextSource` may already be configured and `LdapTemplate` auto-configured by the framework; declare the bean above only when the project actually requires it. The example injects Spring LDAP's `BaseLdapPathContextSource` to accept a compatible bean without putting usernames/passwords into code. Enable repositories with `@EnableLdapRepositories` or environment-appropriate auto-configuration.

An ODM entity for standard operations:

```java
package example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
```

```java
package example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
```

Note: when combining ODM `@Entry(base=...)` with a query that specifies an explicit base, verify how your Spring Data LDAP version merges or applies mapping metadata. The `AttributesMapper` examples in the following sections **do not depend** on ODM mapping. Never infer from a Repository method name that every search is automatically constrained to an intended business branch.

## 5. Scenario 1: Fetch Only Selected Attributes, Returning DTOs Instead of ODM Entities

An autocomplete screen does not need full person objects, group memberships, or unrelated attributes. Use `LdapTemplate.search(LdapQuery, AttributesMapper<T>)` to return a compact DTO.

```java
package example.directory;

public record PersonSummary(String uid, String commonName, String mail) {}
```

```java
package example.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class PeopleLookupService {
    private final LdapTemplate ldap;

    public PeopleLookupService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<PersonSummary> findDirectPeopleByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .attributes("uid", "cn", "mail")
            .countLimit(25)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        AttributesMapper<PersonSummary> mapper = attributes ->
            new PersonSummary(
                attributes.get("uid").get().toString(),
                attributes.get("cn").get().toString(),
                attributes.get("mail") == null
                    ? null
                    : attributes.get("mail").get().toString()
            );

        return ldap.search(query, mapper);
    }
}
```

Key points:

1. `base("ou=people")` queries only under `ou=people,dc=example,dc=org` when `ContextSource` already has base `dc=example,dc=org`.
2. `ONELEVEL` fetches **direct child** entries; it does not descend into `ou=external`.
3. `attributes(...)` instructs the server to return only the three needed attributes. `objectClass` can still appear in the **filter** without being requested in the returning attributes.
4. `countLimit(25)` and `timeLimit(2000)` bound a single search; they do **not** turn the list into an ordered page.
5. `AttributesMapper` operates on `javax.naming.directory.Attributes`. It fits when results only need attribute data and **not the DN**; check whether optional attributes may be absent before calling `get()`.
6. `.is(uid)` builds an LDAP condition with an escaped value, far safer than concatenating `"(uid=" + uid + ")"`.

If `uid` is unique per directory policy in the searched branch, use `searchForObject`/`findOne` when you want an **exactly-one** contract; single-result lookup APIs may throw if zero or multiple entries match. For autocomplete screens, `List` is usually preferable.

### When do you need `ContextMapper`?

`AttributesMapper` receives only the attribute set; to obtain the **DN** or inspect additional entry metadata, use `ContextMapper`. Illustrative example:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextAdapter;

record PersonWithDn(String dn, String uid) {}

ContextMapper<PersonWithDn> mapper = ctx -> {
    DirContextAdapter entry = (DirContextAdapter) ctx;
    return new PersonWithDn(
        entry.getDn().toString(),
        entry.getStringAttribute("uid")
    );
};

// ldap.search(query, mapper): same LdapQuery as in the section above.
```

Interpret DNs retrieved from context according to how Spring LDAP returns them and the application's `ContextSource` base. When another system needs a full DN, verify and normalize it explicitly before crossing service boundaries.

## 6. Scenario 2: Flexible Filters with Multiple Optional Conditions

Suppose an admin form filters people by optional `uid` and `sn`. Creating methods like `findByUid`, `findBySn`, and `findByUidAndSn` causes a combinatorial explosion as more attributes are added. Use structured `Filter` objects to build the LDAP expression from whichever criteria are enabled.

```java
package example.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class FlexiblePeopleSearch {
    private final LdapTemplate ldap;

    public FlexiblePeopleSearch(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> findCommonNames(String uid, String surname) {
        if ((uid == null || uid.isBlank()) &&
            (surname == null || surname.isBlank())) {
            throw new IllegalArgumentException("Specify a search criterion");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        if (uid != null && !uid.isBlank()) {
            filter.and(new EqualsFilter("uid", uid));
        }
        if (surname != null && !surname.isBlank()) {
            filter.and(new EqualsFilter("sn", surname));
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .countLimit(100)
            .timeLimit(2000)
            .filter(filter);

        AttributesMapper<String> mapper = attrs ->
            attrs.get("cn").get().toString();
        return ldap.search(query, mapper);
    }
}
```

`AndFilter` and `EqualsFilter` construct LDAP filter components with structured syntax; values are properly encoded for filters. For example, `uid=lan` and `sn=Nguyen` produce the logical condition:

```text
(&(objectClass=inetOrgPerson)(uid=lan)(sn=Nguyen))
```

Do not combine `.filter(...)` and `.where(...)` on the same `LdapQueryBuilder`: the two filter-building mechanisms are mutually exclusive. When passing a pre-built string to `filter(String)`, the API does not automatically escape user input. For formatted strings, prefer `filter("(&(uid={0})(objectClass=person))", uid)` or structured `Filter` objects; never concatenate raw request strings.

If the form lets users pick a base DN, never accept an arbitrary `baseDn` directly from the client. Map business choices (such as `STAFF`/`CONTRACTOR`) to a fixed allowlist of bases and verify caller authorization. Escaping **filters** and controlling **base DNs** are two separate responsibilities.

## 7. Scenario 3: Modifying One Attribute Without Overwriting the Whole Entry

With `Repository.save(entity)` or ODM `LdapTemplate.update(entity)`, the developer expresses intent to **update an entity**. Yet the concrete LDAP operation needed is sometimes "replace the value of attribute `telephoneNumber`" or "add one DN to the existing `member` set". In those cases, express the exact LDAP modify operation.

### Replacing a single-valued attribute

```java
package example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PhoneNumberUpdate {
    private final LdapTemplate ldap;

    public PhoneNumberUpdate(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void replacePhone(Name approvedRelativeDn, String phone) {
        // DN has already been resolved and authorized at the business layer.
        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone)
        );
        ldap.modifyAttributes(
            approvedRelativeDn,
            new ModificationItem[] {change}
        );
    }
}
```

Here, `REPLACE_ATTRIBUTE` tells the server to replace all values of the attribute; on a multi-valued attribute, this can **wipe out existing values**. Do not use it to "add a member" when the goal is solely to append one value. For group memberships, consider `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` with `BasicAttribute("member", memberDn)` according to schema and ACLs.

### Example of manipulating a multi-valued group

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

void addGroupMember(Name approvedGroupDn, String approvedMemberDn) {
    ModificationItem addMember = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", approvedMemberDn)
    );
    ldap.modifyAttributes(approvedGroupDn, new ModificationItem[] {addMember});
}
```

This **illustrative method belongs inside a service holding an `ldap` field** like the example above. Before calling it, verify that the group DN and member DN are valid, the caller has group management rights, and the member DN points to a valid entry. Adding an already-present value can cause the LDAP server to return an error; removing a non-existent value must also be handled per business contract. Never treat LDAP modifications as idempotent upserts by default.

### When operating on an existing entry is needed

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;

void updateDescription(Name approvedRelativeDn, String description) {
    DirContextOperations ctx = ldap.lookupContext(approvedRelativeDn);
    ctx.setAttributeValue("description", description);
    ldap.modifyAttributes(ctx);
}
```

`lookupContext` returns `DirContextOperations`; Spring LDAP tracks which attributes changed and `modifyAttributes(ctx)` generates the modification items. This is handy when reading existing state first, though it carries a **read-modify-write** race risk if another process updates the same entry in between. If you only need to add or remove a specific value, direct `ModificationItem[]` expresses the intent more cleanly.

`LdapTemplate` also supports `bind`, `unbind`, `rename`, and the ODM APIs `create`, `update`, `delete`, and `findByDn`. Use `unbind` only when you truly intend to delete an entry; deletes and moves require checking schema, child entries, ACLs, and server behavior. LDAP does not provide multi-entry ACID transactions like a relational database by default.

## 8. Scenario 4: Using LDAP Search Controls and Handling Large Results

### Fine-tuning `SearchControls`

`LdapQueryBuilder` covers common parameters, yet `LdapTemplate` also provides overloads accepting `javax.naming.directory.SearchControls` directly. Example returning only `cn` when searching under `ou=people`:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"cn"});
controls.setCountLimit(100L);
controls.setTimeLimit(3000);

AttributesMapper<String> mapper = attrs ->
    attrs.get("cn").get().toString();

List<String> names = ldap.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    mapper
);
```

Check `SearchControls` defaults, search scope, and thresholds in each application's context. Count and time limits cap load; a server may enforce lower limits or throw errors when quotas are exceeded. `countLimit=100` **does not guarantee complete results**, and certainly does not mean "the first page of sorted data".

### Paged results and sorting via LDAP controls

Spring LDAP Repositories do not support `Pageable`/`Sort` like Spring Data JPA. An LDAP server may support:

- **Simple Paged Results** (RFC 2696): multiple search calls, one page per call, passing a server-issued **cookie**.
- **Server-side sort** (LDAP control): asks the server to sort results if supported, following server rules.

`LdapTemplate.search(..., DirContextProcessor)` allows attaching request controls and reading response controls. **Unlike `countLimit`**, a paged search is part of a multi-round-trip exchange with the server and requires maintaining the appropriate connection so the cookie remains valid.

Spring LDAP **4.1** documentation introduces `PagedResultsControlExchangeDirContextProcessor` (replacing the older `PagedResultsDirContextProcessor`, now deprecated in the current API) and recommends `SingleContextSource` or transaction/proxy-managed connections to preserve the same underlying connection across calls. Class names and lifecycles may differ in Spring LDAP 3.x projects; verify your **dependency version** before copying control examples.

```text
Client                      LDAP server
  | -- search + page size --> |
  | <-- page 1 + cookie ----- |
  | -- search + cookie -----> |
  | <-- page 2 + cookie ----- |
  | -- search + cookie -----> |
  | <-- last page; empty cookie |
```

**Never assume** a server supports every control. Inspect the Root DSE or server documentation and test against a real directory. For large datasets, enforce total entry/byte caps, timeouts, mid-sequence network error handling, and never log cookie values or sensitive data.

## 9. Scenario 5: LDAP Bind Authentication and Special Operations

In login flows, avoid calling `repository.findByUid(uid)` and comparing passwords or reading `userPassword` in application code. Standard LDAP authentication works via **bind** with the user's DN and password, which can be performed via `LdapTemplate.authenticate` or Spring Security LDAP.

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);

// With the current Spring LDAP API: authenticate via LDAP bind;
// outcome/error details are conveyed through the API's exception contract.
ldap.authenticate(query, password);
```

This snippet illustrates code inside a service holding `LdapTemplate ldap`. **Do not call it in ordinary directory searches**; use it only in a properly designed authentication flow. Require encrypted transport (LDAPS or StartTLS), certificate verification, zero password logging, rate limiting, duplicate-DN handling, and server account lockout policies. If the application already uses Spring Security LDAP, keep authentication logic in the security layer instead of building a parallel mechanism.

`LdapTemplate` is also useful when reading **operational attributes** not returned by default by LDAP servers, or when calling `lookup(Name, String[], AttributesMapper)` to request exact attribute names. If the task is simply a new fluent operation unrelated to ODM, `LdapClient` is also a reasonable option; per Spring LDAP docs, it and `LdapTemplate` can share the same `ContextSource`.

## 10. Designing a Service That Coordinates Repository and Template

A maintainable architecture separates:

- **Infrastructure repositories**: CRUD and simple derived queries on ODM entities.
- **Directory service**: business contract, scope/authorization checks, and choosing between Repository and Template.
- **LDAP infrastructure**: `ContextSource`, TLS, pooling, referrals, timeouts, and bind configuration.

```java
package example.directory;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class PeopleDirectory {
    private final PersonRepository repository;
    private final PeopleLookupService lookup;

    public PeopleDirectory(
        PersonRepository repository,
        PeopleLookupService lookup
    ) {
        this.repository = repository;
        this.lookup = lookup;
    }

    public List<DirectoryPerson> findMappedPeople(String uid) {
        return repository.findByUid(uid);
    }

    public List<PersonSummary> findDirectPeopleSummary(String uid) {
        return lookup.findDirectPeopleByUid(uid);
    }
}
```

At the web tier, inject only `PeopleDirectory`, rather than exposing the full `LdapRepository` or `LdapTemplate` to controllers. If a use case is restricted to employees under `ou=people`, the business interface must state the base/scope explicitly. In multi-tenant apps, map allowed tenants to server-side base DNs and enforce authorization before searching. You may hide how filters are built, yet **must never hide data boundaries**.

### Should you write a custom repository?

Yes, when the team wants a single repository-style access point while still using Template for a specialized operation. You can define a fragment interface, implement it with `LdapTemplate`, and have the Repository extend that fragment. However, for a handful of distinct operations, a **dedicated service** is often simpler and clearer. Do not force every method through `LdapTemplate` solely for uniformity.

## 11. Common Errors and Diagnostics

| Symptom | Potential Cause | How to Check |
| --- | --- | --- |
| `search` returns empty list | Wrong base DN, scope, filter, object class, or ACLs | Cross-check `ContextSource` base, relative DNs, and fixtures |
| `findByUid` returns multiple entries | Same attribute value exists across multiple OUs | Inspect each result's DN; narrow scope/base |
| `AttributesMapper` throws `NullPointerException` | Attribute absent or not returned | Check `attrs.get(...)`, schema, and `returningAttributes` |
| Group update drops existing members | Used `REPLACE_ATTRIBUTE` to add one value | Choose `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` per intent |
| `InvalidNameException` or DN not found | Malformed DN concatenation or escaping error | Use `Name`/`LdapName`, distinguish relative DNs, verify root |
| Size/time-limit error | Server capped results or query was too broad | Narrow base/scope, add indexes, constrain inputs, identify real limits |
| Next page fails | Server/control unsupported or cookie expired | Check supported controls, connection/cookie/timeout handling |
| `*`/parentheses in data skew filter | String concatenation of input into filter | Use `EqualsFilter`/`.is()` or escaped parameter binding |
| Authentication fails | Wrong bind DN, certificate, password, or account policy | Categorize errors, verify TLS and policies without logging credentials |

Spring LDAP translates many JNDI errors into Spring's consistent exception hierarchy; the application should still distinguish **not found**, **multiple results**, **insufficient rights**, **connection error**, **schema violation**, and **server limits**. Avoid catching every exception and returning an empty list, as that turns system failures into "no data".

## 12. Testing Before Deploying to Production

Illustrative fixture for a test directory:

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
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: ou=external,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: external

dn: uid=lan,ou=external,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan External
sn: External
```

Prepare any missing parent entries if required by the server. With `ContextSource` base `dc=example,dc=org` and a valid read account, verify:

1. `PeopleLookupService.findDirectPeopleByUid("lan")` returns only the entry in `ou=people`, not `ou=external`.
2. `FlexiblePeopleSearch.findCommonNames("lan", null)` with `SUBTREE` can return two names; never assume `uid` is unique across the whole tree.
3. Queries return only `uid/cn/mail` or `cn` per each example; mappers handle entries without `mail`.
4. `uid` inputs containing `*`, `(`, `)`, `\`, and non-ASCII characters do not alter filter structure.
5. Run searches broader than `countLimit` with many entries and inspect server-specific errors/partial results; never assume results are complete.
6. Test `ADD_ATTRIBUTE` on `member` of a **test group**, confirming prior members remain; also test adding duplicates to define error handling.
7. Test LDAPS/StartTLS, rejected binds, unreachable servers, and accounts lacking write rights; never ignore security errors.
8. If using paged results, test multiple pages against a server with the matching control, verifying cookie handling and same-connection affinity across calls.

For entry-modifying operations, use an isolated test LDAP server or restorable fixtures. Tests with a mocked `LdapTemplate` only prove Java calls the API as expected; **integration tests** are required to verify schema, matching rules, ACLs, controls, and real LDAP server behavior.

## 13. Practice Exercise: Choosing the Right API for Each Requirement

An HR management system needs to:

1. Find an entry by `uid` to display the full `DirectoryPerson` ODM entity.
2. Search autocomplete name hints under `ou=people`, returning only `uid`/`cn` and at most 20 results.
3. Filter by `uid`, `sn`, or both; the user may leave one field blank.
4. Add a user DN to a group's `member` attribute without deleting other DNs.
5. Sync 20,000 entries page by page using an LDAP server supporting Simple Paged Results.
6. Authenticate users via LDAP.

**Task:** choose among Repository, `LdapTemplate`, and `LdapClient` for each case, stating base/scope/filter and rationale.

| Requirement | Suggested Answer | Why |
| --- | --- | --- |
| 1 | Repository `findByUid` | ODM mapping and fixed query, provided search scope is clearly established |
| 2 | `LdapTemplate.search` + `AttributesMapper` | Compact DTO, explicit attribute list, and tight limits |
| 3 | `LdapTemplate` + `AndFilter`/`LdapQueryBuilder`; or `LdapRepository.findAll(LdapQuery)` if ODM is still wanted | Safe dynamic filter construction |
| 4 | `LdapTemplate.modifyAttributes` with `ADD_ATTRIBUTE` | Adds one value to a multi-valued attribute |
| 5 | `LdapTemplate` + LDAP controls + connection/cookie management | Repositories do not provide standard LDAP pagination |
| 6 | Spring Security LDAP or `LdapTemplate.authenticate` | Bind authentication is a directory operation, not a password query |

**Open question:** In requirement 3, do you actually need to switch to `LdapTemplate` if the result is still an ODM entity? **Not necessarily.** Building an `LdapQuery` and calling `LdapRepository.findAll(query)` preserves the repository abstraction. That highlights the difference between deciding based on **capabilities actually needed** versus deciding out of habit.

## References

- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `search`, `lookup`, `modifyAttributes` overloads, ODM APIs, and `authenticate`.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): base/scope/filter, returning attributes, count/time limits.
- [Spring LDAP — `LdapQueryBuilder` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `filter(Filter)`, `filter(format, params)`, `where`, and escaping.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): ODM requirements, DN IDs, paging/sorting limitations.
- [Spring Data LDAP — `@Query` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): fixed search base, scope, and count/time limits.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): LDAP paged search and keeping the same connection when using cookies.
- [Spring LDAP — `PagedResultsControlExchangeDirContextProcessor` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): paged results processor since Spring LDAP 4.1.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, `LdapTemplate`, and `LdapClient`, noting ODM support.
