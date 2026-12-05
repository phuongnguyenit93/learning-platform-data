# Distinguishing No Entry Found from a Nonexistent Search Base in Spring Data LDAP

An employee lookup API calls `LdapTemplate.search(...)` and receives an empty list. It might simply be that **no employee matches the filter**, or the application might be searching under a **nonexistent search base DN**. These are two distinct situations in the LDAP protocol, and conflating them can turn a directory configuration error into a "user not found" message.

For example, in the `dc=example,dc=org` tree, the `ou=people` branch exists, though no employee `uid=unknown` exists yet. A search with base `ou=people` and filter `(uid=unknown)` usually **succeeds with 0 entries**. Conversely, a search starting at `ou=missing`, a DN absent from the directory, typically receives LDAP result code **32 – noSuchObject**. In Spring LDAP, that error is usually represented as `org.springframework.ldap.NameNotFoundException` unless the ignore option is enabled.

This lesson belongs to the **Search** chapter of the `SPRING_DATA_LDAP` module. In this module, Java accesses an LDAP directory via Spring Data LDAP repositories and maps hierarchical entries to Java objects; learners work with DNs, `objectClass`, schemas, `LdapTemplate`, CRUD, safe filters, connection security, and directory testing. This lesson focuses on distinguishing **an empty query result** from **an invalid search starting path**, from the protocol layer to Java code, HTTP APIs, and integration tests.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Explain the role of **search base DN**, **scope**, and **filter** in an LDAP `SearchRequest`.
- Distinguish `SearchResultDone(resultCode=success)` with an empty entry list from `noSuchObject (32)` when the base DN cannot be found.
- Understand what `matchedDN` is, when it can help locate a missing branch, and why you must not assume it is always populated.
- Explain why `OBJECT`, `ONELEVEL`, and `SUBTREE` can yield **0 entries** even when the search base **does exist**.
- Write queries using `LdapTemplate` and `LdapQueryBuilder`, choosing bases relative to `ContextSource.base` accurately.
- Know the difference between JNDI's `javax.naming.NameNotFoundException` and Spring LDAP's `org.springframework.ldap.NameNotFoundException`.
- Recognize the effect and risks of `LdapTemplate.setIgnoreNameNotFoundException(true)`.
- Avoid confusing ACL errors, referrals, timeouts, wrong DN names, or missing attributes with a normal search result.
- Design services/HTTP APIs that distinguish **resource not found**, **misconfigured LDAP region**, and **directory outage**.
- Verify conclusions with `ldapsearch`, LDIF fixtures, and integration tests against a real LDAP server.

## 2. Example Directory Tree

Suppose the LDAP directory has this structure:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=empty-team
└── ou=groups
    └── cn=developers
```

Here:

- `ou=people` **exists** and has two person entries.
- `ou=empty-team` **exists** but has no child entries.
- `ou=groups` **exists** but contains no people in this example.
- `ou=missing` **does not exist**.
- `uid=unknown` is **not** an existing entry under `ou=people`.

Sample LDIF data:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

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

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran

dn: ou=empty-team,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: empty-team

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
```

If the test LDAP server already created `dc=example,dc=org` automatically, do not reload the root entry. Group data is not strictly required for search exercises, but helps illustrate **when the base exists yet an entry-type filter matches nothing**.

### 2.1. Two different questions

**Question A:** "Inside the existing people branch, is there anyone with `uid=unknown`?"

```text
base   = ou=people,dc=example,dc=org
scope  = SUBTREE
filter = (uid=unknown)
```

**Question B:** "Find everyone belonging to the `ou=missing` branch?"

```text
base   = ou=missing,dc=example,dc=org
scope  = SUBTREE
filter = (objectClass=inetOrgPerson)
```

Question A is a **valid query with no matches**. Question B asks the server to start from **an object absent from the tree**, so it must not be treated identically to an existing yet empty region.

## 3. Structure of an LDAP SearchRequest

A search includes components such as:

| Component | Example | Role |
|---|---|---|
| `baseObject` | `ou=people,dc=example,dc=org` | Root entry where the search starts. |
| `scope` | `wholeSubtree` / `SUBTREE` | Determines whether to search the root entry and its subtree. |
| `filter` | `(&(objectClass=inetOrgPerson)(uid=lan))` | Matching condition for entries **within scope**. |
| `attributes` | `uid, cn, mail` | Attributes to return for matching entries. |
| `sizeLimit` | E.g., 100-entry limit | Quantity cap; does not itself mean empty data. |
| `timeLimit` | Server search processing limit | Prevents overly long searches; limit errors differ from "no match." |
| `typesOnly` | `false` | Controls whether attribute names only or values as well are returned. |

Per RFC 4511, the server processes the request based on **`baseObject`** and scope, evaluating the filter against entries within that scope.

```mermaid
flowchart TD
    A["SearchRequest: base, scope, filter"] --> B{"Server locates baseObject?"}
    B -->|No| C["SearchResultDone: noSuchObject (32)<br/>or referral / server-specific refusal"]
    B -->|Yes| D["Traverse entries per scope and ACL"]
    D --> E{"Any entry matches filter?"}
    E -->|Yes| F["0..n SearchResultEntry"]
    E -->|No| G["0 SearchResultEntry"]
    F --> H["SearchResultDone: success (0)<br/>if search completes successfully"]
    G --> H
```

**Core point:** the protocol response consists of **entry responses** and a **`SearchResultDone`** indicating completion status. **Zero entries returned is not equivalent to result code 32.**

### 3.1. No match, yet the search succeeds

When base `ou=people` exists and filter `(uid=unknown)` matches nobody:

```text
SearchRequest:
  baseObject: ou=people,dc=example,dc=org
  scope: wholeSubtree
  filter: (uid=unknown)

Search responses:
  0 x SearchResultEntry
  SearchResultDone:
    resultCode: success (0)
```

This is a **successful completion state**; there simply are no matching entries. `LdapTemplate.search(...)` normally returns an empty `List`.

### 3.2. Nonexistent base

When base `ou=missing` cannot be located:

```text
SearchRequest:
  baseObject: ou=missing,dc=example,dc=org
  scope: wholeSubtree
  filter: (uid=lan)

Search responses (typical case):
  0 x SearchResultEntry
  SearchResultDone:
    resultCode: noSuchObject (32)
    matchedDN: dc=example,dc=org   # may or may not be present
```

`matchedDN` in the example is **one possibility**, not guaranteed by every server. A server may withhold this information per ACLs; the actual value depends on naming contexts, the closest existing entry, and server response behavior.

## 4. Comparing Outcomes in One Table

| Scenario | Base exists? | Filter matches? | Typical LDAP response | Spring LDAP default |
|---|---|---|---|---|
| Search `uid=lan` under `ou=people` | Yes | Yes | `success (0)` + 1 entry | `List` containing Lan |
| Search `uid=unknown` under `ou=people` | Yes | No | `success (0)` + 0 entries | `List.isEmpty() == true` |
| Search `objectClass=inetOrgPerson` under `ou=empty-team` | Yes | No | `success (0)` + 0 entries | Empty `List` |
| Search under `ou=missing` | No | Cannot search at base | Typically `noSuchObject (32)` | Throws `NameNotFoundException` |
| Search `objectClass=inetOrgPerson` under `ou=groups` | Yes | No | `success (0)` + 0 entries | Empty `List` |
| Search valid base but account lacks permission | Physically may exist | Depends on ACL | Results may be hidden or error | Do not infer existence |
| Search redirected to another naming context | Depends on topology | Not yet evaluated | `referral (10)` or reference | Depends on JNDI/referral config |
| Search times out, hits size limit, connection error | Inconclusive | Inconclusive | Error or partial result | Exception or result needing inspection |

**Way to remember:** "no matching entry" is a **data outcome**; "search base not found" is a **problem with the root object, name, or search permissions**, usually surfaced as an LDAP error.

## 5. Search Scope Can Also Produce Empty Results Even When the Base Exists

The three scopes in LDAP:

```text
OBJECT
  -> Evaluates only the base entry itself.

ONELEVEL
  -> Evaluates direct child entries of the base.
     Does not include the base.

SUBTREE
  -> Evaluates the base and all entries beneath it.
```

Examples with base `ou=people`:

| Scope | Filter | Result on fixture |
|---|---|---|
| `OBJECT` | `(objectClass=organizationalUnit)` | The `ou=people` entry itself |
| `OBJECT` | `(uid=lan)` | 0 entries, **not a missing base** |
| `ONELEVEL` | `(objectClass=inetOrgPerson)` | Lan, Minh |
| `SUBTREE` | `(objectClass=inetOrgPerson)` | Lan, Minh |
| `ONELEVEL` under `ou=empty-team` | `(objectClass=*)` | 0 entries; base still exists |
| `SUBTREE` under `ou=empty-team` | `(objectClass=organizationalUnit)` | The `ou=empty-team` entry itself |
| `SUBTREE` under `ou=missing` | `(objectClass=*)` | Usually `noSuchObject (32)` error |

A common cause of an "empty search" is accidentally choosing `OBJECT` instead of `ONELEVEL`/`SUBTREE`: the server finds the base, but **the base is an `organizationalUnit`**, not the person entry being searched for.

Similarly, using `ONELEVEL` under `ou=people` can miss employees in `ou=engineering,ou=people` if the directory has nested OUs.

In Java, scope selection is an explicit part of `LdapQueryBuilder`:

```java
LdapQuery directChildren = query()
    .base("ou=people")
    .searchScope(SearchScope.ONELEVEL)
    .where("objectClass").is("inetOrgPerson");
```

Only **direct** child entries are evaluated; switching to `SearchScope.SUBTREE` covers deeper child OUs. Both still require that base `ou=people` exists and search permissions apply.

### 5.1. Search base and search filter are two separate layers

`base` together with `scope` defines the **tree region**. `filter` selects **entries matching conditions** inside that region.

```mermaid
flowchart LR
    A["Base + scope"] --> B["Candidate entries evaluated"]
    B --> C["Filter: uid / objectClass / mail"]
    C --> D["Matching entry set"]
    D --> E["ACL + limits + attributes"]
    E --> F["Result received by client"]
```

Do not use filter `(objectClass=*)` as proof that the base definitely exists if the request goes through referrals, special ACLs, or a client configured to ignore missing-base errors.

## 6. Full DNs vs. Relative DNs in Spring LDAP

In Spring LDAP, `ContextSource` usually configures a **base DN**. DNs passed to `LdapTemplate` are interpreted **relative to that root**.

Spring Boot example:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

With this configuration:

| Item | DN in Spring code | Actual DN in directory |
|---|---|---|
| Configured `ContextSource.base` | — | `dc=example,dc=org` |
| Search people | `ou=people` | `ou=people,dc=example,dc=org` |
| Search groups | `ou=groups` | `ou=groups,dc=example,dc=org` |
| Search wrong branch | `ou=missing` | `ou=missing,dc=example,dc=org` |
| Lookup Lan | `uid=lan,ou=people` | `uid=lan,ou=people,dc=example,dc=org` |

**Common mistake: duplicating the connection base.**

```java
// Wrong under ContextSource.base = dc=example,dc=org configuration
query().base("ou=people,dc=example,dc=org");
```

If the context source already treats bases as relative, the query may actually target:

```text
ou=people,dc=example,dc=org,dc=example,dc=org
```

This DN does not exist. The resulting `noSuchObject` error is then a consequence of **a DN frame-of-reference error**, not employees vanishing from the directory.

### 6.1. Spring Data LDAP @Entry(base) also needs the same frame of reference

Illustrative ODM entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    // No-arg constructor and accessors omitted.
}
```

`@Entry(base="ou=people")` defines the relative ODM branch, in this example a child of `dc=example,dc=org`. It does not create the `ou=people` OU on the server. If the OU does not yet exist, a repository cannot expect queries under that branch to return an empty list meaning "no employees yet" under all configurations.

Also do not confuse `@Id Name dn` with `uid`: `@Id` maps the entry's DN in the tree; `uid` is a business attribute.

## 7. LdapTemplate.search When No Entry Is Found

Write a service that looks up a person by UID:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryPeopleSearch {

    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> searchUids(String relativeBase, String uid) {
        validateUid(uid);

        LdapQuery q = query()
            .base(relativeBase)
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }

    private static void validateUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
```

Usage example:

```java
List<String> result = service.searchUids(
    "ou=people", "unknown"
);
System.out.println(result.isEmpty()); // true, when the base exists
```

When `ou=people` exists and the account has appropriate search permission, `search` returns `List.of()` in content (not necessarily that exact immutable object).

However:

```java
List<String> result = service.searchUids(
    "ou=missing", "lan"
);
// Under the current default configuration, this may throw
// org.springframework.ldap.NameNotFoundException.
```

**Never write a broad `catch` that returns an empty list for both cases.** Doing so hides base errors, causes the system to emit misleading messages, and makes misconfigurations after OU changes hard to detect.

### 7.1. Safe filters

`where("uid").is(uid)` passes the value into the filter via Spring LDAP's API; it avoids concatenating raw LDAP filters such as:

```java
// Unsafe when uid comes from an HTTP request:
String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
```

If input contains `*`, `(`, `)`, or special characters, a concatenated filter can alter its meaning (LDAP injection). Use `LdapQueryBuilder` for filters and `LdapNameBuilder` for DNs; these are two distinct escaping syntaxes (RFC 4515 and RFC 4514).

**Specific note:** in the example service, `relativeBase` is passed as a string. In production APIs, **never accept arbitrary base DNs directly from clients**; derive the base from a verified enum/tenant and an allowlist of permitted structures.

## 8. Two NameNotFoundException Types and Default Behavior

At the JNDI layer, LDAP `noSuchObject (32)` is typically translated to:

```java
javax.naming.NameNotFoundException
```

Spring LDAP provides a `NamingExceptionTranslator`/exception-translation mechanism so application code sees:

```java
org.springframework.ldap.NameNotFoundException
```

These are **two exception types at two different layers**:

| Call layer | Common class | Checked/runtime |
|---|---|---|
| Direct JNDI | `javax.naming.NameNotFoundException` | Checked, extends `NamingException` |
| Spring LDAP `LdapTemplate` | `org.springframework.ldap.NameNotFoundException` | Runtime, extends Spring LDAP hierarchy |
| Spring Data LDAP repository | Exception depends on method and conversion | Check API/method; do not assume all methods behave like `search` |

In most application code using `LdapTemplate`, catch the **Spring LDAP exception**, not the raw JNDI checked exception outside the template.

### 8.1. By default, LdapTemplate does NOT ignore a missing base

`LdapTemplate` has the method:

```java
public void setIgnoreNameNotFoundException(boolean ignore)
```

According to this method's documentation:

- The default value is **`false`**.
- `false`: a `NameNotFoundException` when the search base is not found is **translated and rethrown**.
- `true`: the template **ignores `NameNotFoundException` during searches** instead of propagating the error, logging a warning depending on the implementation.
- This is a **backward-compatibility** option for how some older versions ignored missing bases.

```java
// Illustrative configuration; the default is already false.
ldapTemplate.setIgnoreNameNotFoundException(false);
```

Some general descriptions of `search(...)` overloads in the Javadoc can be misleading because they mention ignoring `NameNotFoundException`. When confirming behavior for your version, prioritize **the contract of `setIgnoreNameNotFoundException`** and test against an actual missing search base. In current Spring LDAP versions checked, the default is `false`.

### 8.2. Why shouldn't you set true arbitrarily?

If you set:

```java
ldapTemplate.setIgnoreNameNotFoundException(true);
```

a search under `ou=missing` can return an **empty list**, indistinguishable from `ou=people` with a non-matching filter.

```mermaid
flowchart TD
    A["Search base ou=missing"] --> B["LDAP returns noSuchObject (32)"]
    B --> C{"ignoreNameNotFoundException?"}
    C -->|false: default| D["Throws Spring NameNotFoundException"]
    C -->|true| E["Swallows error, search returns empty"]
    F["Search base ou=people, filter misses"] --> G["LDAP success (0), 0 entries"]
    G --> H["search returns empty"]
```

Setting `true` **loses the distinguishing signal** when code inspects only the `List`. That is usually a poor choice for systems needing accurate directory configuration, authorization, or account-state checks.

Some workflows intentionally treat an optional nonexistent OU as "no data." If there is a clear business reason, handle that case **in the specific service** with a policy identifying valid bases, rather than enabling error suppression on a shared application-wide `LdapTemplate`.

### 8.3. Do not automatically treat error 32 as absolute physical proof

An LDAP server may **hide an entry's existence** based on access permissions, or alter error codes to avoid information disclosure. `noSuchObject` can therefore mean "unable to locate or not permitted to disclose this object" under the active bind identity.

Check **ACLs, bind identity, and directory endpoint** before concluding an entry was deleted.

## 9. DN Lookup vs. Filter Search: Different Not-Found Models

Two operations:

1. "Read the exact entry with DN `uid=lan,ou=people`."
2. "Find an employee with `uid=lan` in `ou=people`."

For the first operation, you can use `lookup`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public String lookupCn(
        LdapTemplate ldapTemplate, String uid) {

    Name relativeDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", uid)
        .build();

    return ldapTemplate.lookup(
        relativeDn,
        (AttributesMapper<String>) attrs ->
            attrs.get("cn").get().toString()
    );
}
```

`lookup` targets **one specific DN**. If this entry does not exist, `NameNotFoundException` is the typical outcome. This **differs** from a search whose base `ou=people` exists and whose filter `uid=unknown` does not match, returning an empty list.

| API | Search target | When target DN is missing | When filter does not match |
|---|---|---|---|
| `LdapTemplate.lookup(relativeDn, mapper)` | One specific DN entry | Typically `NameNotFoundException` | No filter |
| `LdapTemplate.search(query, mapper)` | Entries by base, scope, filter | If **base** is missing, typically `NameNotFoundException`; configurable to ignore | Empty `List` if search succeeds |
| `LdapRepository.findById(id)` | Entity by ID/DN | Spring Data method semantics to verify by version | Not an arbitrary filter search |
| `LdapRepository.findByUid(uid)` | Entity by property | Check base/repository mapping | May return empty collection per return type |

**Caution:** do not take Spring Data `findById`'s `Optional.empty()` semantics and project them onto every `LdapTemplate.search` call, nor infer from `lookup` that a non-matching filter throws an exception.

### 9.1. Why separate lookup from search?

When you have a **trusted DN**, `lookup` suits reading one specific entry. When you only have a `uid`, use a search over a clearly bounded region. `uid` is not implicitly unique directory-wide: the same `uid=lan` can exist in two different OUs.

When an API returns exactly **one person** from a filter, check result count and handle multiple matches explicitly instead of arbitrarily picking the first item.

## 10. Probing Search Base Existence Without Mixing Business Filters

In some scenarios, an application wants to check whether a **configured OU** still exists before accepting traffic. Perform a **base probe** separate from user searches.

One option is an `OBJECT` scope search at the exact base with an `objectClass` presence check:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class SearchBaseProbe {

    private final LdapTemplate ldap;

    public SearchBaseProbe(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public boolean isVisibleBase(String relativeBase) {
        LdapQuery q = query()
            .base(relativeBase)
            .searchScope(SearchScope.OBJECT)
            .attributes("objectClass")
            .where("objectClass").isPresent();

        List<Boolean> items = ldap.search(
            q,
            (AttributesMapper<Boolean>) attrs ->
                Boolean.TRUE
        );

        return !items.isEmpty();
    }
}
```

With the fixture and sufficient permissions:

```text
isVisibleBase("ou=people")     -> true
isVisibleBase("ou=empty-team") -> true
isVisibleBase("ou=missing")    -> NameNotFoundException (default)
```

**Interpret carefully:**

- `true` means the base was found under that specific filter and permission set.
- `false` does not always prove the base physically does not exist: it might miss the filter or be hidden by permissions.
- `NameNotFoundException` means the base could not be located in the client/server context and needs diagnosis.
- Probing adds an LDAP request, so do not run it before **every** search if it only adds latency and race windows; it is better suited for startup readiness, health checks, or deliberate configuration checks.

### 10.1. Do not use OBJECT scope with an employee filter to probe an OU

```java
// Wrong target: the people OU does not carry uid=lan.
query().base("ou=people")
    .searchScope(SearchScope.OBJECT)
    .where("uid").is("lan");
```

An empty result from that query **does not tell you** whether the OU exists. The filter is evaluated on **the OU entry itself**; with objectClass `organizationalUnit`, that entry is not person Lan.

## 11. Matched DN Aids Protocol-Level Diagnosis

An `LDAPResult` contains fields:

```text
resultCode
matchedDN
diagnosticMessage
referral (depends on result)
```

When encountering `noSuchObject (32)`, `matchedDN` may contain the name of **the closest entry the server located while resolving the target/base**, subject to RFC 4511 rules and access permissions.

Example:

```text
Requested base:
  ou=engineering,ou=people,dc=example,dc=org

Response:
  resultCode: noSuchObject (32)
  matchedDN: ou=people,dc=example,dc=org
```

This suggests `ou=people` likely exists, while `ou=engineering` does not exist or could not be resolved. However:

- `matchedDN` can be empty because the server avoids disclosing directory structure.
- The value can depend on alias dereferencing or naming contexts.
- `diagnosticMessage` is optional text and **must not be parsed with brittle string matching** to drive business logic.
- JNDI/Spring LDAP exceptions **do not guarantee** all protocol metadata remains intact with direct getters.

When diagnosing in a test environment, you can use `ldapsearch` or server access logs to inspect result codes and matched DNs. In production, log only DN and diagnostic info permitted by data policy.

## 12. ACLs and Referrals Complicate Diagnosis

### 12.1. Account lacking read/search permission

A service account might have permission to read `ou=people` yet lack search permission on a sensitive branch. The directory may:

- Return no matching entries.
- Omit certain attributes used for mapping.
- Return a permission error such as `insufficientAccessRights (50)`.
- Return `noSuchObject (32)` or a masked response to avoid revealing tree structure.

Therefore, **do not conclude every code 32 means the OU has not been created**. Check bind identity, ACLs, and how the directory implements *disclose/search/read* rights.

### 12.2. Referrals and multiple naming contexts

An LDAP directory may span multiple naming contexts or refer clients to other servers. When a search base belongs to a branch not hosted by the current server while the server knows where the data lives, the response may be:

- `referral (10)`, or
- `SearchResultReference` during the search, or
- `PartialResultException`/client referral error per JNDI settings, or
- `noSuchObject (32)` if the server cannot locate it and has no referral info.

This is not the same as a successful search returning 0 entries. When referrals occur, verify JNDI referral handling settings and credential security when following referrals; never enable automatic referral following unconditionally.

### 12.3. Replicas, caches, and OU changes

A newly created, renamed, or deleted OU may not yet have replicated across directory replicas. A request hitting node A succeeds, while node B does not see the new base yet and responds `noSuchObject`.

During a production incident, check:

1. The actual LDAP URL the client connects to.
2. Replica/leader topology and replication lag.
3. Base DNs and naming contexts served by each server.
4. When the OU was created, moved, or deleted.
5. ACLs for the same principal across nodes.

Do not assume "error code varies between requests" is a Spring LDAP bug in a multi-node topology.

## 13. Service Design: Never Mask Search Base Errors

A clean structure: the service owns the **configured search root**, while the HTTP caller sends only the UID.

```java
import java.util.List;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class EmployeeDirectoryService {

    private static final String PEOPLE_BASE = "ou=people";

    private final LdapTemplate ldap;

    public EmployeeDirectoryService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> searchUids(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery q = query()
            .base(PEOPLE_BASE)
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        try {
            return ldap.search(
                q,
                (AttributesMapper<String>) attrs ->
                    attrs.get("uid").get().toString()
            );
        } catch (NameNotFoundException ex) {
            // This is NOT "no employee found."
            // Do not leak internal DNs into the HTTP response.
            throw new DirectorySearchRootUnavailableException(
                "Configured directory search base is unavailable",
                ex
            );
        }
    }
}

class DirectorySearchRootUnavailableException
        extends RuntimeException {

    DirectorySearchRootUnavailableException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

The distinction:

- **Search succeeds with empty `List`:** no matching UID in the visible search region.
- **`NameNotFoundException`:** the root region could not be located for that server/principal, translated into a **configuration or dependency** error.
- **`CommunicationException`:** directory unreachable; a different error.
- **`AuthenticationException`:** bind credentials failed; never treat this as "requested user's UID does not exist."

`DirectorySearchRootUnavailableException` is an **application** exception, not a built-in Spring LDAP class.

### 13.1. Why not catch(Exception) and return emptyList?

```java
// Anti-pattern: hides LDAP, ACL, and configuration errors alike.
try {
    return ldap.search(query, mapper);
} catch (Exception e) {
    return List.of();
}
```

With this code, an OU migration or bind-account change makes searches return empty instead of surfacing the failure. Consequences can include:

- User APIs returning `404` across the board.
- Directory sync concluding every employee was deleted.
- Cleanup schedulers or authorization checks acting on "no user exists" making destructive decisions.
- Monitoring missing a broken LDAP dependency because HTTP keeps returning normal responses.

**Fail-safe design:** return "not found" only after a **successful** search. Other errors must be classified, logged, monitored, and mapped to appropriate statuses.

## 14. Mapping to HTTP: 404 Differs from 503 and 500

Suppose the API is `GET /api/people/{uid}`:

| Directory-layer result | Application meaning | Suggested HTTP |
|---|---|---|
| Search succeeds and returns one person | Found | `200 OK` |
| Search succeeds, no matching person | No matching resource | `404 Not Found` |
| Search yields multiple people for same UID | Violates app uniqueness invariant | Data error/`500` or domain conflict per contract |
| Configured base not found | Dependency/configuration unmet | `503` if dependency temporarily unavailable; `500` if deployment/config error |
| Lost LDAP connection | Directory unavailable | `503 Service Unavailable` |
| Bind account rejected | Internal credential failure | `500`/`503` and alert; never return `401` to caller |
| Caller not allowed to read person | Application authorization | `403` or masked response per policy |
| Malformed UID input | Invalid request | `400 Bad Request` |

There is no single HTTP rule for every LDAP error: mapping depends on business logic, recoverability, and deployment model. **What must never be done** is turning a base error into `404 user not found`.

### 14.1. Controller example using distinct outcomes

```java
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
class EmployeeController {

    private final EmployeeDirectoryService directory;

    EmployeeController(EmployeeDirectoryService directory) {
        this.directory = directory;
    }

    @GetMapping("/{uid}")
    ResponseEntity<String> find(@PathVariable String uid) {
        List<String> matches = directory.searchUids(uid);

        if (matches.isEmpty()) {
            return ResponseEntity.notFound().build();
        }

        if (matches.size() > 1) {
            throw new IllegalStateException(
                "Non-unique directory uid"
            );
        }

        return ResponseEntity.ok(matches.get(0));
    }
}
```

This controller returns `404` **only after the service search succeeds**. `DirectorySearchRootUnavailableException` propagates to the application's `@RestControllerAdvice`/error handler.

Explicit status mapping example:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.annotation.ResponseStatus;

@RestControllerAdvice
class DirectoryFailureAdvice {

    @ExceptionHandler(DirectorySearchRootUnavailableException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ProblemDetail missingSearchRoot(
            DirectorySearchRootUnavailableException ex) {

        return ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Directory search service is temporarily unavailable"
        );
    }

    @ExceptionHandler(org.springframework.ldap.CommunicationException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ProblemDetail ldapTransportFailure(Exception ex) {
        return ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Directory service cannot be reached"
        );
    }
}
```

In production, persistent configuration errors may fit `500` and failed readiness rather than repeated `503` responses. The key is **never claiming the user was deleted** and never exposing internal LDAP paths or credentials to HTTP clients.

## 15. Using ldapsearch to Inspect Protocol Results

A Java-independent diagnostic step is running `ldapsearch` in a **permitted environment** using the same server and bind identity as the application.

### 15.1. Valid search with no match

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-directory,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'ou=people,dc=example,dc=org' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(uid=unknown))' \
  uid cn
```

With the fixture, output normally shows **no entries**, with the trailing summary:

```text
# search result
result: 0 Success
# numEntries: 0
```

Exact output formatting varies by `ldapsearch` version, but **result code 0** and **no entries** are what to distinguish.

### 15.2. Nonexistent search base

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-directory,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'ou=missing,dc=example,dc=org' \
  -s sub \
  '(objectClass=*)' \
  dn
```

A typical result:

```text
# search result
result: 32 No such object
matchedDN: dc=example,dc=org
```

`matchedDN` may be absent or have a different value. `ldapsearch` normally exits with a non-zero status code when the LDAP result code indicates an error; do not look only at the `numEntries` line.

**Do not pass `-LLL` when you need to read the search result metadata lines shown by the tool.** Some options suppress comments/result metadata or alter output formatting; know your CLI version.

### 15.3. Matching environment details between CLI and Java

When `ldapsearch` finds results but the application does not, verify:

- **LDAP server URL**: host, port, SSL/TLS, replica, referral.
- **Bind identity**: do both use the exact same DN/account?
- **Base DN**: CLI takes a full DN; Spring queries usually take a DN relative to `ContextSource.base`.
- **Scope**: `-s base` / `one` / `sub` vs. `OBJECT` / `ONELEVEL` / `SUBTREE`.
- **Filter**: RFC 4515 input escaping, matching `objectClass` and UID.
- **ACLs**: which attributes are used for filtering and returning?
- **Directory state**: was an OU or entry recently renamed, moved, or deleted?
- **Client setting**: is `setIgnoreNameNotFoundException` enabled?

`-W` prompts for the password interactively; never pass passwords on the command line or leave them in shell history. LDAPS requires a proper CA/truststore and hostname verification; never disable TLS checks just to "make it work."

## 16. When to Use an OU as Search Base vs. Direct Lookup?

### 16.1. Finding a person by attribute under a known OU

For example `uid=lan` in the people branch:

```text
base   = ou=people
scope  = SUBTREE
filter = (&(objectClass=inetOrgPerson)(uid=lan))
```

This is an **attribute** query. If the base is valid and Lan is absent, the result is empty.

### 16.2. Reading an exact entry DN

Example:

```text
uid=lan,ou=people,dc=example,dc=org
```

This is a **specific entry name**. `lookup` suits fetching an entry by DN. If Lan does not exist, a `noSuchObject` error can reflect the **missing target DN** rather than meaning "the people OU was deleted." Always inspect which DN was queried before interpreting the result.

With `OBJECT` scope on **Lan's DN** and filter `(objectClass=inetOrgPerson)`, if Lan does not exist then **the search base itself does not exist**. Thus, error 32 is logically accurate for "entry looked up by DN is missing" under this query pattern.

**Lesson:** for the same absent employee, different choices of **`baseObject`** cause the protocol to return either `success + 0 matches` or `noSuchObject`:

| Way of querying nonexistent Lan | Base | Condition | Typical result |
|---|---|---|---|
| Search person by UID | Existing `ou=people` | `uid=lan` | Success, 0 entries |
| Search OBJECT directly at Lan's DN | Missing `uid=lan,ou=people` | `objectClass=*` | `noSuchObject` (32) |
| Lookup Lan's DN | Missing Lan DN | No search filter | `NameNotFoundException` |

This is why you should never assume "error 32 always means a missing OU" when the code actually passes **an entry DN as the base**.

## 17. Integration Testing: Separating No-Match from Missing Base

Mockito unit tests verify that service code handles `List.of()` differently from exceptions, but **cannot prove which LDAP result code a real directory returns**. To verify that, you need a real or embedded LDAP server loaded with the fixture from section 2.

### 17.1. Test prerequisites

- Spring Boot profile `ldap-test` points to a **test LDAP directory**, never production.
- Load an `ou=people` with Lan/Minh and an empty `ou=empty-team`.
- Do **not** create `ou=missing`.
- Test account has search/read permissions under the created branches.
- `LdapTemplate` does not have `ignoreNameNotFoundException=true`.
- Test server schema supports `inetOrgPerson`, `organizationalUnit`, and fixture attributes.

### 17.2. JUnit 5 integration test

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("ldap-test")
class SearchBaseSemanticsIT {

    @Autowired
    private LdapTemplate ldap;

    private List<String> searchUid(String base, String uid) {
        LdapQuery q = query()
            .base(base)
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldap.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }

    @Test
    void existingSearchBaseWithNoMatchReturnsEmptyList() {
        List<String> matches = searchUid(
            "ou=people", "does-not-exist"
        );

        assertThat(matches).isEmpty();
    }

    @Test
    void missingSearchBaseRaisesNameNotFoundByDefault() {
        assertThatThrownBy(() ->
            searchUid("ou=missing", "lan")
        ).isInstanceOf(NameNotFoundException.class);
    }

    @Test
    void existingEmptyOuIsNotAMissingBase() {
        List<String> matches = searchUid(
            "ou=empty-team", "lan"
        );

        assertThat(matches).isEmpty();
    }
}
```

All three tests use the exact same search logic, differing only in **base** or filter. Thus they cleanly demonstrate three states:

1. Branch has people, filter misses → empty.
2. Branch does not exist → exception.
3. Valid branch has no people yet → empty.

Case 2 relies on the test LDAP server genuinely returning `noSuchObject` and the template keeping default configuration. If masked by ACLs, affected by referrals, or behaving differently in a specific version, investigate the **actual LDAP result code** instead of deleting the test.

### 17.3. Testing OBJECT scope on an existing base

Add a test proving that an empty search **does not mean a missing base** even when the base holds data.

```java
@Test
void objectScopeWithWrongFilterReturnsEmpty() {
    LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.OBJECT)
        .where("uid").is("lan");

    List<Boolean> results = ldap.search(
        q,
        (AttributesMapper<Boolean>) attrs ->
            Boolean.TRUE
    );

    assertThat(results).isEmpty();
}
```

The `ou=people` entry exists, yet it is an `organizationalUnit` with no `uid=lan`; therefore the filter on the OU itself does not match.

### 17.4. Testing ignoreNameNotFoundException=true — deliberately

Do not mutate the shared `ldapTemplate` singleton for the entire suite, as that can affect other tests. Construct a dedicated template sharing **the same ContextSource**:

```java
@Test
void ignoringMissingBaseTurnsErrorIntoEmptyList() {
    LdapTemplate lenient = new LdapTemplate(
        ldap.getContextSource()
    );

    lenient.setIgnoreNameNotFoundException(true);

    LdapQuery q = query()
        .base("ou=missing")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");

    List<Boolean> result = lenient.search(
        q,
        (AttributesMapper<Boolean>) attrs ->
            Boolean.TRUE
    );

    assertThat(result).isEmpty();
}
```

**Meaning:** this does not prove the LDAP server accepted `ou=missing` as a real branch. It demonstrates that **the client actively suppressed the error**, making the application output look like a non-matching search.

If the test does not return empty as expected, check the result code and your Spring LDAP version's config rather than assuming all LDAP exceptions are ignored by this flag.

### 17.5. Do not let test transactions mask errors

There is no need to add `@Transactional` to read-only search tests, since reads require no compensating rollback. When tests modify OU structures, create and clean up data in a dedicated test directory; do not expect `@Transactional` rollback like JPA.

## 18. Unit Testing: Service Does Not Convert Base Errors into "User Not Found"

A unit test can mock `LdapTemplate` to verify the exception branch in the service. In the following example, the mock uses matchers distinguishing `LdapQuery` and `AttributesMapper`, then asserts that the error translates into the domain exception.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class EmployeeDirectoryServiceTest {

    @Test
    void searchBaseFailureIsNotConvertedToEmptyResult() {
        LdapTemplate ldap = mock(LdapTemplate.class);

        when(ldap.search(
            any(LdapQuery.class),
            org.mockito.ArgumentMatchers.<AttributesMapper<String>>any()
        )).thenThrow(new NameNotFoundException(
            "Test base cannot be resolved"
        ));

        EmployeeDirectoryService service =
            new EmployeeDirectoryService(ldap);

        assertThatThrownBy(() -> service.searchUids("lan"))
            .isInstanceOf(
                DirectorySearchRootUnavailableException.class
            )
            .hasCauseInstanceOf(NameNotFoundException.class);
    }
}
```

This test proves **the service does not swallow the exception**; it does not prove a real LDAP server returns code 32. That belongs in integration tests.

If Mockito runs into overload/generic issues in your project version, extract a stub via a search interface test double to avoid relying on generic matcher signatures; the lesson lies in **separating result branches**, not matcher tricks.

## 19. When Results Are Empty Yet Not Fully Successful

Not every search returning few or zero entries means "not found." Watch for these cases:

| Situation | Signal | How to interpret |
|---|---|---|
| `sizeLimitExceeded (4)` | Entry count cap | Do not conclude the whole region holds only the received entries. |
| `timeLimitExceeded (3)` | Search exceeded time limit | Do not conclude no entry exists; scanning may not have finished. |
| `PartialResultException` | Referral or client did not finish processing results | Results may miss entries from other branches. |
| `CommunicationException` | TCP/TLS/socket failure | No trustworthy complete search occurred. |
| `AuthenticationException` | Bind credentials rejected | Does not mean the target entry is absent. |
| `NoPermissionException` | ACL denied | Cannot conclude based on data hidden from view. |
| Search succeeds with wrong filter | No exception, 0 entries | Logic/filter bug mistaken for missing data. |
| Search under valid OU using `ONELEVEL` | Skips deeper entries | Missing results due to scope. |
| Search hitting lagging replica | New OU/entry invisible | Account for replication lag and which node was queried. |

Spring LDAP has dedicated flags to ignore certain errors such as partial results or size limits; **ignoring exceptions can obscure incomplete results**, so check configuration before treating a returned `List` as complete.

### 19.1. Non-matching query vs. broken filter are two separate cases

A valid filter that matches nothing:

```text
(&(objectClass=inetOrgPerson)(uid=not-here))
```

typically returns success + zero entries.

A malformed filter or mismatched attribute/schema may return errors such as `protocolError` or `filterError` depending on the server, or yield no match per matching rules. Therefore, never treat every `List.isEmpty()` as proof data was deleted right after editing filter structure.

## 20. Diagnostic Flow When a Search Suddenly Returns Empty

```mermaid
flowchart TD
    A["Search returns empty or throws NameNotFound"] --> B{"Exception thrown?"}
    B -->|Yes| C{"NameNotFound/noSuchObject?"}
    C -->|Yes| D["Check relative base DN,<br/>ContextSource.base, ACL, endpoint"]
    C -->|No| E["Check bind/TLS/referral/limits"]
    B -->|No| F["Check ignoreNameNotFoundException"]
    F --> G{"Is ignore=true enabled?"}
    G -->|Yes| H["May have swallowed base error"]
    G -->|No| I["Check scope/filter/objectClass"]
    I --> J["Probe base with OBJECT (if needed)"]
    H --> J
    D --> K["Compare with ldapsearch using same principal"]
    J --> K
    K --> L["Inspect replica/schema/ACL and logs"]
```

Suggested order:

1. **Identify the exact method** invoked: `lookup`, `search`, `findById`, or a repository-derived query?
2. **Determine the actual search base** sent to the server: `ContextSource.base` combined with the query's relative base.
3. **Check scope and filter**: `OBJECT`/`ONELEVEL`/`SUBTREE`, `objectClass`, `uid`, requested attributes.
4. **Check whether an exception occurred**: `NameNotFoundException`, `CommunicationException`, `PartialResultException`, or another error.
5. **Check `setIgnoreNameNotFoundException`**: was it enabled in a custom template or legacy configuration?
6. **Verify directory endpoint and bind identity**: dev/test/prod, TLS, replicated node, referral.
7. **Run `ldapsearch` with the same principal/base/scope/filter**; check `resultCode`/`matchedDN`.
8. **Only then conclude about data**: "0 matches in a successful search" vs. "cannot locate the base."
9. **Add regression tests**: both an existing base with no match and a missing base, preventing regressions.

### 20.1. You do not always need a separate probe

If the application already ran a successful non-matching search using a valid base, there is no need for an extra lookup/probe just to prove the OU exists. A completed search is normally sufficient under known ACLs and topology. Probing is useful for **diagnostics, health checks, or OU invariants**, whereas adding a network round-trip to every request increases load, latency, and race conditions.

## 21. Observability: Logs and Metrics

Useful log fields:

```text
operation=ldap.search
requestId=8c91a2
baseAlias=people
scope=SUBTREE
filterType=uid-equality
result=SUCCESS_EMPTY
entryCount=0
durationMs=23
```

When the base cannot be found:

```text
operation=ldap.search
requestId=8c91a3
baseAlias=people
result=BASE_NOT_FOUND_OR_HIDDEN
ldapCode=32
retryPolicy=REQUIRES_DIAGNOSIS
```

This is an illustrative log structure, not default log output from Spring LDAP. Distinguish metric labels:

- `ldap.search.success_with_entries`.
- `ldap.search.success_empty`.
- `ldap.search.base_unresolved`.
- `ldap.search.communication_failure`.
- `ldap.search.bind_failure`.
- `ldap.search.acl_or_disclosure_failure`.
- `ldap.search.partial_or_limited`.

Do not use raw `uid`/DN values or raw LDAP filters containing PII as high-cardinality metric labels. If you must log DNs for debugging, store them under strict controls, mask values, or log only a logical alias for the configured base.

**A spike in code 32 errors** after deployment may signal a wrong `ContextSource.base` or new OU, or changed replication/ACLs. Never let it disappear inside `404` counts.

## 22. Security and Query Safety

- **LDAPS or StartTLS**: verify certificate chains and hostnames; never send simple bind credentials over unencrypted connections.
- **Least privilege**: query accounts should read only required branches and attributes.
- **DN validation**: use `LdapNameBuilder`, never concatenate arbitrary DNs from input.
- **Filter escaping**: use `LdapQueryBuilder` or parameterized filters, never concatenate strings containing special characters.
- **Tenant isolation**: derive search bases from authenticated tenant metadata/allowlists, never accept caller-supplied DNs.
- **Do not leak LDAP structure**: never return `matchedDN` or raw exceptions containing internal DNs in HTTP errors.
- **Do not confuse missing with unauthorized**: unprivileged accounts may see hidden data; HTTP policy must avoid unintended existence disclosure.
- **Never auto-create OUs when search fails**: provisioning LDAP branches is an administrative action, not a default query fallback.
- **Bound queries**: controlled base/scope/filter, appropriate `sizeLimit`/`timeLimit`; handle limit errors separately.
- **Never retry error 32 infinitely**: if a DN/base is misconfigured, retrying repeatedly only adds load. For known replica lag, use bounded conditional retries.

All three authorization layers—**HTTP caller**, **LDAP bind identity**, and **directory ACLs**—must be understood separately.

## 23. Self-Practice Exercises

### Exercise 1 — Distinguishing two cases

Given the tree in section 2:

1. Search `uid=unknown` under `ou=people`.
2. Search `uid=lan` under `ou=missing`.
3. Search `objectClass=inetOrgPerson` under `ou=empty-team`.
4. Search `uid=lan` with `OBJECT` scope directly at `ou=people`.

Predict the entry list and `resultCode` in normal conditions. Explain why only case 2 indicates a nonexistent base.

### Exercise 2 — Fixing relative DN paths

`spring.ldap.base=dc=example,dc=org`. A developer writes:

```java
query().base("ou=people,dc=example,dc=org")
    .where("uid").is("lan");
```

What can go wrong? Rewrite the query correctly relative to `ContextSource`'s base and describe how to verify with `ldapsearch` using the full DN.

### Exercise 3 — Checking scope

Employee Lan resides at:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

Write a query to find Lan under `ou=people` with `SUBTREE`. Compare with `ONELEVEL`. Does the base vanish if `ONELEVEL` fails to find Lan?

### Exercise 4 — Distinguishing lookup from search

One service calls `lookup("uid=missing,ou=people")`, while another searches `(uid=missing)` under `ou=people`. Why can the exact same absent person raise an exception in the first service and return empty in the second?

### Exercise 5 — Detecting error-swallowing configuration

With an `LdapTemplate` where `setIgnoreNameNotFoundException(true)` was called, search under `ou=missing`. What data does the application receive? Why can this be risky during user synchronization or permission verification?

### Exercise 6 — Proper HTTP responses

Design an API to GET one person by UID for:

- Successful search, no match.
- LDAP returns `noSuchObject` for the search base.
- LDAP `CommunicationException`.
- UID input containing disallowed characters.

State how the HTTP responses should differ and explain why you must not catch all errors and return `404`.

### Exercise 7 — Inspecting matchedDN

An `ldapsearch` returns:

```text
result: 32 No such object
matchedDN: ou=people,dc=example,dc=org
```

When the requested base is `ou=engineering,ou=people,dc=example,dc=org`, explain what `matchedDN` suggests. Is the server guaranteed to confirm the closest existing entry and disclose it to every user?

### Exercise 8 — Regression integration tests

Write tests against a real LDAP fixture:

- Base people + non-matching filter → empty.
- Missing base → `NameNotFoundException` by default.
- Existing empty-team base → empty with person filter.
- Enable ignore on a dedicated template → missing base becomes empty.
- OBJECT scope on an OU with a person filter → empty even though the OU exists.

Never run write/delete/move OU tests against a production LDAP.

## 24. Troubleshooting Checklist for Search Incidents

| Question | What to verify |
|---|---|
| Calling `search` or `lookup`? | Different semantics when target DN is missing. |
| Reading the true resultCode? | `success (0)` differs from `noSuchObject (32)`. |
| What is `ContextSource.base`? | Avoid duplicating the base or targeting the wrong naming context. |
| Is the query base relative or full? | Consistent with Spring LDAP's frame of reference. |
| Is the scope appropriate? | OBJECT / ONELEVEL / SUBTREE. |
| Does the filter use right objectClass/attribute? | No-match differs from missing base. |
| Does LdapTemplate ignore name-not-found? | Default false; true can swallow errors. |
| Was the search bounded? | Size/time limits and partial results differ from true empty. |
| Are bind identity and ACLs right? | Server may hide existence. |
| Are directory URL and replica right? | Avoid querying the wrong node/naming context. |
| Any special referrals/aliases? | Must handle per LDAP server and client. |
| Is MatchedDN used properly? | Diagnostic aid only; may be withheld. |
| Is HTTP error mapping sound? | 404 for no match; separate status for system errors. |
| Do logs contain PII/secrets? | Never expose sensitive DNs/filters/credentials. |
| Are both branches integration-tested? | Protect semantics against configuration drift. |

## 25. Conclusion and References

**"No entry found"** in a valid search usually means **LDAP `SearchResultDone` is `success (0)`, with zero `SearchResultEntry` items matching the filter**. **"Search base does not exist"** typically produces **LDAP `noSuchObject (32)`**; by default Spring LDAP throws `org.springframework.ldap.NameNotFoundException` instead of returning an empty list.

In practice, the outcome also depends on **base/scope/filter selection, bind identity, ACLs, referrals, replicas, and `setIgnoreNameNotFoundException`**. In particular, if `LdapTemplate` is configured to ignore `NameNotFoundException`, base errors can be masked as empty results. Always classify results by **response code and search conditions**, not solely by `List` size.

When using Spring Data LDAP, keep relative DNs consistent with `ContextSource.base`, escape filters properly, separate attribute searches from DN lookups, and write **integration tests against a real directory** for both scenarios. This ensures your API cleanly separates `404` for absent data from configuration or directory outages.

Official references to consult:

- [RFC 4511 – LDAP Protocol: SearchRequest, SearchResultDone, noSuchObject, matchedDN](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 – LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4515 – LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [Spring LDAP – LdapTemplate API, setIgnoreNameNotFoundException](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP – ContextSource and LdapTemplate Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP – Advanced Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Oracle JNDI – LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html)
