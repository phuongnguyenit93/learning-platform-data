# Searching Multi-Valued Attributes in LDAP and Spring Data LDAP

In an LDAP directory, an *attribute* can hold **multiple values**. For example, a person may have two `mail` addresses, or a `groupOfNames` group may contain multiple DNs in `member`. When writing queries in **Spring Data LDAP** via repositories or `LdapTemplate`, you must understand how the server evaluates LDAP filters against a **set of values** rather than imagining each attribute holds a single string.

The core principle: an equality filter `(member=<DN>)` typically matches when **at least one value** of `member` matches the queried DN. Two equality conditions combined with `AND` on the same attribute can be satisfied by **two different values**. Conversely, the returned result for a matching entry **does not automatically contain only the matched values**: you must distinguish entry selection from attribute retrieval.

This lesson sits within **Spring Data LDAP**, covering DNs, schemas, and `objectClass` through safe filter construction, ODM mapping, group/user lookups, membership updates, directory limits, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **single-valued** from **multi-valued** attributes, and explain why `SINGLE-VALUE` in the schema enforces that constraint.
- Explain the semantics of `=`, `AND`, `OR`, `NOT`, presence filters, and substring filters when an entry has multiple values for the same attribute.
- Write filters to find groups containing one or more member DNs, find people with any email address, and detect absent attributes.
- Know when `AND` on the same attribute satisfies **"contains both A and B"**, and when it **cannot** express "two conditions on the exact same value".
- Build safe filters with `LdapQueryBuilder`, distinguishing **DN escaping** from **LDAP filter escaping**.
- Read **all values** via `Attributes.get("...").getAll()` or collection mapping with Spring Data LDAP ODM.
- Add or remove **a single value** using `ModificationItem` instead of accidentally replacing the entire attribute.
- Build tests against a real directory, accounting for ACLs, matching rules, large value sets, consistency, and Active Directory specifics.

## 2. An LDAP Attribute Can Hold a Set of Values

Each entry has its own DN and multiple attributes. Each attribute type is defined by the **schema**, including its syntax, matching rules, and an optional `SINGLE-VALUE` constraint. If an attribute type is **not** constrained as single-valued, an entry can hold multiple values of that type (subject to server schema and ACL rules).

User example:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
mail: alice@work.example.org
```

This is **one entry**, **one attribute type `mail`**, with **two values**. In LDIF, each value is written on its own `mail:` line. LDAP does not define the first `mail` value as Alice's "primary email"; if business logic needs a primary address, define an explicit rule or dedicated attribute.

Group example:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
```

Here `member` has two values of **DN** syntax. Those DNs reference user entries—they are not child RDNs beneath the group. Group entries and user entries can reside in completely separate OUs.

### 2.1. Multi-Valued Attribute Does Not Mean Multiple Entries

| Component | Example | Meaning |
| --- | --- | --- |
| Entry | `uid=alice,ou=people,dc=example,dc=org` | One LDAP object identified by its DN. |
| Attribute type | `mail` | One attribute type defined by the schema. |
| Attribute values | `alice@example.org` and `alice@work.example.org` | Set of values belonging to the **same** attribute. |
| Attribute membership | `member=uid=alice,...` and `member=uid=bob,...` | Group has multiple direct member DNs. |
| LDAP search result | Entry `cn=backend,...` | One result **entry**, even if multiple `member` values satisfy the condition. |

An LDAP search generally returns **entries**, not each attribute value as a separate row. If a group contains both Alice and Bob, a filter matching both does not make that group appear twice in the results.

### 2.2. `MUST`, `MAY`, and `SINGLE-VALUE` Are Separate Concepts

- `MUST` in an `objectClass`: an attribute is **required to be present**.
- `MAY` in an `objectClass`: an attribute is **allowed**, though not required by that class alone.
- `SINGLE-VALUE` on an **attribute type**: the attribute cannot hold more than one value.

For example, `member` is `MUST` on `groupOfNames` in standard schemas, yet **still allows multiple members**. Conversely, a `MAY` attribute can still be restricted to one value if its attribute type specifies `SINGLE-VALUE`. Never infer cardinality from `MUST`/`MAY`.

## 3. Sample Data Used Throughout

Assume `ou=people` and `ou=groups` already exist under `dc=example,dc=org`, along with valid user entries under the `inetOrgPerson` schema.

Three users:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
mail: alice@work.example.org

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
mail: bob@example.org

dn: uid=charlie,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: charlie
cn: Charlie Le
sn: Le
```

Three groups:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org

dn: cn=design,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: design
member: uid=alice,ou=people,dc=example,dc=org

dn: cn=operations,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: operations
member: uid=bob,ou=people,dc=example,dc=org
```

This is an **illustrative** fixture used to explain outcomes. It is valid only if the server has the corresponding naming context, parent entries, schemas, and creation permissions. Never load test fixtures into a production directory.

```mermaid
flowchart LR
    BE["backend"] --> AL["Alice"]
    BE --> BO["Bob"]
    DE["design"] --> AL
    OP["operations"] --> BO
    AL --> M1["alice@example.org"]
    AL --> M2["alice@work.example.org"]
```

## 4. Equality Filter: One Matching Value Is Enough

An LDAP equality filter has the form:

```ldap
(member=uid=alice,ou=people,dc=example,dc=org)
```

For the multi-valued `member` attribute, this condition matches a group when **at least one `member` value** matches Alice's DN under the attribute type's **equality matching rule**.

On the fixture, this filter selects:

- `cn=backend,...` because backend contains Alice's DN.
- `cn=design,...` because design also contains Alice's DN.
- Excludes `cn=operations,...` because operations only contains Bob.

Similarly:

```ldap
(mail=alice@work.example.org)
```

This filter matches Alice's entry because **one** of her two `mail` values equals the queried address per `mail`'s matching rule.

### 4.1. No Need to Index the Attribute Name When Checking One Value

There is no special syntax such as `mail[0]`, `mail[1]`, or SQL `ANY(mail)` in basic LDAP filters. The equality matching rule evaluated across the attribute's values handles matching a specific value directly.

**The right mental model:** "Does the entry have at least one value of attribute A matching V?" rather than "does the first value of A equal V?".

### 4.2. DNs Are Compared According to the Server's Matching Rule

For `member` on `groupOfNames`, the attribute type uses DN syntax and matching rules. Do not compare DNs by writing:

```java
// Do not treat this as an exact definition of LDAP DN equality.
boolean same = value1.toLowerCase().equals(value2.toLowerCase());
```

DNs have escaping syntax, multi-valued RDNs, and normalization rules. In Java you can use `LdapName` to parse/compare DNs in many scenarios; however, the **server's matching rule** ultimately determines how filters match on the directory.

## 5. AND on the Same Attribute: May Match Two Different Values

Suppose you want to find groups containing **both Alice and Bob**:

```ldap
(&
  (objectClass=groupOfNames)
  (member=uid=alice,ou=people,dc=example,dc=org)
  (member=uid=bob,ou=people,dc=example,dc=org)
)
```

In a real LDAP filter sent over the wire, the expression can be on one line; line breaks above are purely for readability.

On the fixture:

- `backend` contains both DNs, so it **matches**.
- `design` contains only Alice, so it **does not match**.
- `operations` contains only Bob, so it **does not match**.

**Crucial point:** The two conditions `(member=AliceDN)` and `(member=BobDN)` are evaluated **independently over the attribute's value set**. They do not require a **single value** to simultaneously equal both AliceDN and BobDN.

### 5.1. Intuitive Formulation

If `Values(entry, member) = {AliceDN, BobDN}`:

```text
exists value in member such that value == AliceDN  -> true
exists value in member such that value == BobDN    -> true
AND of both conditions                             -> true
```

These two `AND` conditions solve **"the member set contains both A and B"**. They are **not** a constraint stating that "the same member string starts with A and ends with B".

### 5.2. A Trap: "The Same Value Satisfies Both Conditions"

Consider Alice's emails:

```ldif
mail: alice@example.org
mail: alice@work.example.org
```

If you write:

```ldap
(&(mail=alice*)(mail=*@work.example.org))
```

LDAP can evaluate `mail=alice*` as true via one value, and `mail=*@work.example.org` as true via a different value. This filter **does not create a binding across the same value** as a developer might generally expect.

If the requirement is "a single address starting with `alice` **and** ending with `@work.example.org`", design **one appropriate substring filter** when supported by the schema, such as:

```ldap
(mail=alice*@work.example.org)
```

This expression checks **a single `mail` value** having prefix `alice` and suffix `@work.example.org` in one substring assertion. Never combine two independent conditions and assume they bind to the same value.

## 6. OR, NOT, and Attribute Presence

### 6.1. OR: Finding Groups Containing Alice or Bob

```ldap
(|
  (member=uid=alice,ou=people,dc=example,dc=org)
  (member=uid=bob,ou=people,dc=example,dc=org)
)
```

On the fixture, all three groups `backend`, `design`, and `operations` match because each contains **at least one** of the two people.

**OR** is a logical union of filter conditions, not a directive for the server to emit each `member` value as a separate entry.

### 6.2. NOT: Excluding Groups Containing Alice

```ldap
(!(member=uid=alice,ou=people,dc=example,dc=org))
```

The negated condition excludes entries where the inner equality filter matches Alice. On the valid group fixture, `operations` matches because it does not contain Alice; `backend` and `design` do not match.

Keep in mind:

- `NOT` **negates the filter match outcome on the entry**; it does not mean "there exists a `member` value other than Alice". The `backend` group has Bob (different from Alice) **yet is still excluded** because it also contains Alice.
- When filtering on optional attributes, entries missing the attribute can also affect negation outcomes. Do not assume SQL's `NULL` model applies identically to LDAP; filters obey three-valued `TRUE/FALSE/Undefined` rules depending on evaluation and server/schema.
- If you need groups that both **have members** and **do not contain Alice**, combine presence with negation: `(&(member=*)(!(member=AliceDN)))`. On standard `groupOfNames`, `member` is `MUST`, so presence is already guaranteed by the schema.

### 6.3. Presence Filter: Has Any Value

```ldap
(mail=*)
```

This filter finds entries **where the `mail` attribute is present**, regardless of whether it has one or many values. On the three sample users:

- Alice has two `mail` values → matches.
- Bob has one `mail` value → matches.
- Charlie has no `mail` → does not match.

Negating presence:

```ldap
(!(mail=*))
```

Can be used to find people lacking `mail`, such as Charlie. Do **not** read it as "has an empty mail value". An absent field and an attribute holding an empty string are distinct cases; the server may forbid empty strings per syntax.

### 6.4. No Standard Value-Counting Operator in Basic Filters

`(mail=*)` does not mean "has exactly one email" or "has at least two emails". Basic LDAP filters **do not provide a general, portable operator to count attribute values**.

If business logic requires checking the exact number of values:

1. Read the attribute with appropriate permissions and ensure the list is not truncated.
2. Count the received values.
3. If updating under concurrency, use conditional writes or appropriate server mechanisms, because **read-then-count-then-write** is vulnerable to TOCTOU races.

Directory-specific extensions may offer other capabilities, but do not treat them as part of portable LDAP filter syntax.

## 7. Substring Filters on Multi-Valued Attributes

When an attribute type has a **substring matching rule**, a substring filter matches if **at least one value** fits the pattern. For example, finding people with a `mail` address ending in `@example.org`:

```ldap
(mail=*@example.org)
```

Fixture:

| Person | `mail` values | Filter `(mail=*@example.org)` |
| --- | --- | --- |
| Alice | `alice@example.org`, `alice@work.example.org` | Matches via first value. |
| Bob | `bob@example.org` | Matches. |
| Charlie | No `mail` | Does not match. |

Wildcards:

| Filter | Meaning |
| --- | --- |
| `(mail=alice*)` | An email starting with `alice`. |
| `(mail=*@example.org)` | An email ending with `@example.org`. |
| `(mail=*work*)` | An email containing `work` anywhere. |
| `(mail=alice*@work.example.org)` | An email satisfying both prefix and suffix in the **same value**. |

**Limitation:** whether the server allows substring filters depends on the attribute type definition and matching rule. `member` stores **DNs**; when searching for a specific member DN, prefer an **equality filter** `(member=DN)` rather than crafting `(member=*alice*)` like a plain-text search. DN syntax and substring compatibility can vary or be unsupported by the server.

### 7.1. Wildcard `*` Differs from Literal `*`

In RFC 4515 LDAP filters:

```text
(mail=*)          presence: has mail
(mail=a*)         substring: starts with a
(mail=a\2ab)      equality: value contains literal * character in the middle
```

A literal `*` is escaped as `\2a` in filters. Alongside `*`, `(`, `)`, `\`, and NUL must also be handled per assertion value syntax. Never concatenate untrusted input directly into filter strings, as it can alter the query's meaning.

## 8. Building Safe Filters with `LdapQueryBuilder`

When Spring LDAP code receives a DN from business logic, let the query builder **escape the filter value**. Example of a service finding groups containing Alice:

```java
package com.example.directory;

import java.util.List;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class GroupSearchService {
    private final LdapTemplate ldapTemplate;

    public GroupSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> groupsContaining(String fullMemberDn) {
        // Caller has already resolved a principal DN authorized for inspection.
        LdapQuery q = query()
                .base("ou=groups")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("cn")
                .where("objectClass").is("groupOfNames")
                .and("member").is(fullMemberDn);

        return ldapTemplate.search(
                q,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("cn").get()));
    }
}
```

With `spring.ldap.base=dc=example,dc=org`, `base("ou=groups")` is a relative DN. `fullMemberDn` is the **full DN stored in `member`**, such as `uid=alice,ou=people,dc=example,dc=org`. It must not be shortened to `uid=alice,ou=people` merely because the context has a base DN: **values stored in the `member` attribute are full reference DNs per the schema**.

Service layer invocation:

```java
List<String> groups = groupSearchService.groupsContaining(
        "uid=alice,ou=people,dc=example,dc=org");
// Fixture: backend and design (do not assume order).
```

### 8.1. Finding Groups Containing Both People

```java
public List<String> groupsContainingBoth(
        String firstMemberDn, String secondMemberDn) {
    LdapQuery q = query()
            .base("ou=groups")
            .searchScope(SearchScope.ONELEVEL)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(firstMemberDn)
            .and("member").is(secondMemberDn);

    return ldapTemplate.search(
            q,
            (AttributesMapper<String>) attrs ->
                    String.valueOf(attrs.get("cn").get()));
}
```

This is an **additional method inside `GroupSearchService`** from the previous example, not a separate class. On the fixture, it finds `backend` because that group holds **two separate `member` values** for Alice and Bob.

**Correctness note:** if both arguments are identical, `AND` of two equality filters is equivalent to one condition—it does **not** prove the attribute contains two duplicate values. Multi-valued LDAP attributes behave as **sets**, not lists allowing unbounded duplicate values.

### 8.2. OR and NOT Filters for Complex Conditions

Composite filters can be built using Spring LDAP's `AndFilter`, `OrFilter`, `NotFilter`, `EqualsFilter`, and `PresentFilter` classes (depending on version and API), instead of manually concatenating parentheses or interpolating input.

Conceptual example:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

OrFilter eitherMember = new OrFilter();
eitherMember.or(new EqualsFilter("member", firstMemberDn));
eitherMember.or(new EqualsFilter("member", secondMemberDn));

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "groupOfNames"));
filter.and(eitherMember);

String encodedFilter = filter.encode();
// (&(objectClass=groupOfNames)(|(member=<escapedDN1>)(member=<escapedDN2>)))
```

`firstMemberDn` and `secondMemberDn` are validated variables, not the literal `<escapedDN1>` comment placeholders. `EqualsFilter` encodes the **assertion value** in the LDAP filter context; the attribute names `member` and `objectClass` are fixed in trusted code.

If the application lets users choose searchable fields, use an **allowlist/enum of permitted attributes** rather than passing raw attribute names, parentheses, or entire filters from requests into builder APIs.

## 9. Distinguishing DN Escaping from LDAP Filter Escaping

Mixing these up is a common source of bugs and LDAP injection.

| Context | Example | Appropriate Tool |
| --- | --- | --- |
| **Building an entry DN** from RDNs | `cn=R&D Team,ou=groups,...` | `LdapNameBuilder`/`LdapName`; DN escaping per RFC 4514. |
| **DN value inside a filter** | `(member=cn=R&D Team,ou=groups,...)` | `LdapQueryBuilder.where("member").is(dn)` or `EqualsFilter`; filter escaping per RFC 4515. |
| **Substring condition** | `(mail=alice*@example.org)` | Input-validated substring API; wildcards controlled by **code**. |
| **Attribute name** | `member`, `mail` | Fixed names or allowlist; never raw client input. |

Never apply a single escape function for both DNs and filters. A string containing commas, plus signs, or `*` can require different escaping depending on where it appears.

**Example DN with special characters:**

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance()
        .add("dc", "org")
        .add("dc", "example")
        .add("ou", "groups")
        .add("cn", "R&D (Platform)")
        .build();
```

Note that `LdapNameBuilder.add(...)` ordering and component construction can vary in specific codebases; the essential rule is **never concatenate RDNs containing user input into a raw DN string**. When searching for entries whose `member` equals the constructed DN, pass `groupDn.toString()` as the **value of `EqualsFilter`**, never string-concatenated into the filter.

### 9.1. Do Not Search by DN Substring When Exact Membership Is Required

`(member=*alice*)` is not the right way to check Alice's permissions. A DN containing `alice` might reside in a different OU, RDN, or group; moreover, substring queries may not even be supported on DN-syntax attributes. Use equality on a **verified identity DN**, and resolve **nested groups** using a traversal algorithm or directory-specific capability if required by business logic.

## 10. Reading All Values of an Attribute with `LdapTemplate`

Once a group is found, the application may need the **list of all member DNs**. A typical mistake:

```java
// Reads only one value depending on the provider, NOT the full membership.
String firstMember = String.valueOf(attrs.get("member").get());
```

To read every returned value, call `Attribute.getAll()` and iterate the `NamingEnumeration`:

```java
package com.example.directory;

import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GroupMemberReader {
    private final LdapTemplate ldapTemplate;

    public GroupMemberReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Set<String> readMembers(String groupCn) {
        if (groupCn == null || groupCn.isBlank()) {
            throw new IllegalArgumentException("Group name must not be blank");
        }

        var dn = LdapNameBuilder.newInstance()
                .add("ou", "groups")
                .add("cn", groupCn)
                .build();

        return ldapTemplate.lookup(
                dn,
                new String[]{"member"},
                (AttributesMapper<Set<String>>) attrs ->
                        allStrings(attrs, "member"));
    }

    private static Set<String> allStrings(
            Attributes attributes, String name) throws NamingException {
        Attribute values = attributes.get(name);
        if (values == null) {
            return Set.of();
        }
        Set<String> result = new LinkedHashSet<>();
        NamingEnumeration<?> e = values.getAll();
        try {
            while (e.hasMore()) {
                result.add(String.valueOf(e.next()));
            }
        } finally {
            e.close();
        }
        return Set.copyOf(result);
    }
}
```

**Assumptions:** `spring.ldap.base=dc=example,dc=org` and `groupCn` is an authorized RDN name. `LdapNameBuilder` constructs the relative DN `cn=<name>,ou=groups`. If user requests can freely pick group names, the service must verify authorization before returning membership lists.

`Set.copyOf(...)` reinforces **not relying on order**; LDAP does not guarantee the order of multi-valued attributes. If the application wants alphabetical display, sort **at the presentation layer** using explicit rules rather than treating server return order as stable.

**Warning:** `getAll()` iterates over **every value returned by the server for that attribute**. It **does not prove** completeness when the server applies ACLs, range retrieval, or operational limits. For Active Directory and very large groups, see section 13.

### 10.1. Projection Differs from Filtering

Two operations:

```text
Search: (&(objectClass=groupOfNames)(member=AliceDN))
Return attributes: cn, member
```

The LDAP filter selects the **group entry** containing Alice. If the server returns `member`, it normally returns **all readable values of that attribute**, **not just AliceDN alone**. Thus if `backend` contains both Alice and Bob, the response can include both AliceDN and BobDN.

If an API needs only **group names**, request only `cn` as in `GroupSearchService`. Requesting `member` may expose information about other members and increase network payload. Do not conflate "filtering which entries match" with "filtering values inside a returned attribute".

## 11. Mapping Multi-Valued Attributes with Spring Data LDAP ODM

Spring Data LDAP lets you map an LDAP entry to a Java entity. Example:

```java
package com.example.directory;

import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<String> memberDns;

    protected DirectoryGroup() {
        // For ODM.
    }

    public Name getDn() { return dn; }
    public String getCommonName() { return commonName; }
    public Set<String> getMemberDns() { return memberDns; }
}
```

With an `LdapRepository<DirectoryGroup>`, entity read methods can retrieve the member collection depending on your Spring Data LDAP version's mapping support. However, understand that:

- `@Attribute(name="member")` only describes **mapping**; it does not count members, detect cycles, or resolve nested groups.
- Collections should model a **set of values**. LDAP guarantees neither order nor a "first member" concept.
- A DN inside `member` does not automatically guarantee the target entry exists unless referential integrity is configured on the server.
- `@Id` holds **the group's own DN**, distinct from the reference DNs **inside `member`**.
- When saving back the entire entity, be careful not to overwrite values added concurrently since reading; adding/removing a single member is usually safer than replacing the entire attribute.

### 11.1. Inspecting Multi-Valued Fields in an Entity

```java
DirectoryGroup group = /* result read from repository */;
Set<String> members = group.getMemberDns();

if (members != null) {
    for (String memberDn : members) {
        // Use LdapName if structured DN handling is needed.
        // Do not treat memberDn as a bare uid.
    }
}
```

With real mappings, tests should assert that both Alice and Bob are present regardless of return order; if structural DN comparison is needed, parse them into `LdapName` rather than relying solely on string casing.

## 12. Adding or Removing a Single Value: Do Not Replace the Whole Attribute

Searching and writing multi-valued attributes often go hand in hand. Suppose an administrator wants to add Charlie to the `backend` group. If the code reads all `member` values, mutates the `Set`, and calls `REPLACE_ATTRIBUTE` with the full list, another concurrent request adding a different member can be **overwritten and lost**.

To add **one** new DN:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name backendDn = LdapNameBuilder.newInstance()
        .add("ou", "groups")
        .add("cn", "backend")
        .build();

String charlieFullDn = "uid=charlie,ou=people,dc=example,dc=org";

ModificationItem addCharlie = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", charlieFullDn));

ldapTemplate.modifyAttributes(
        backendDn,
        new ModificationItem[]{addCharlie});
```

To remove **only Charlie's value**:

```java
ModificationItem removeCharlie = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", charlieFullDn));

ldapTemplate.modifyAttributes(
        backendDn,
        new ModificationItem[]{removeCharlie});
```

This snippet is **illustrative inside a service injected with `LdapTemplate`**. `backendDn` is **relative** to `spring.ldap.base=dc=example,dc=org`; `charlieFullDn` is the **full DN value** of the `member` attribute.

Things to watch out for:

| Scenario | Likely Server Response |
| --- | --- |
| Adding a `member` value that does not yet exist. | Succeeds if the DN/value obeys schema and the account has permission. |
| Adding a value already present per matching rule. | May report `attributeOrValueExists (20)`. |
| Removing a `member` value that does not exist. | May report `noSuchAttribute (16)`. |
| Removing the **last value** of `member` from `groupOfNames`. | May violate `MUST member` and be rejected (typically `objectClassViolation (65)`). |
| Replacing all `member` values from an old snapshot. | Risks lost updates when others modified the same entry concurrently. |

An LDAP `ModifyRequest` on a single entry is atomic at the protocol level, but **does not automatically solve all business concurrency** when multiple actors edit membership simultaneously. If you need "add/remove only if entry version matches", consider RFC 4528 Assertion Control or server-supported CAS mechanisms. Never treat a separate `lookup` followed by `modifyAttributes` as a transaction.

## 13. Server Capabilities, Limits, and Active Directory Specifics

### 13.1. Very Large Attributes and Return Limits

A group with thousands to tens of thousands of members can cause:

- LDAP responses containing huge `member` value lists, increasing memory and latency.
- ACLs restricting which members are readable.
- Providers enforcing limits on value count, response size, or **range retrieval**.

Microsoft Active Directory returns large multi-valued attributes in **ranges**, such as:

```text
member;range=0-1499
member;range=1500-*
```

This is an **Active Directory-specific mechanism**, not standard syntax across all LDAP directories. If a mapper simply calls `attrs.get("member")` when AD returns `member;range=0-1499`, it may miss data or see a missing field. Clients must be designed to recognize range retrieval, inspect returned attribute names, and fetch subsequent ranges per AD documentation when business logic requires **all members**.

Never conclude that a single `attrs.getAll()` call always returns every member of every large group; test against the real vendor server with equivalent accounts, ACLs, and scale.

### 13.2. Search Paging Is Not Value Paging

`Simple Paged Results Control` (RFC 2696) paginates **the entries of a search result**. It does **not** paginate thousands of `member` values inside **a single entry**. These are two distinct problems: server-side pagination across entries versus range retrieval/value limits within one entry.

### 13.3. `memberOf` and Nested Groups

`memberOf` may be a backlink or operational/computed attribute depending on provider or plugin. **Do not** assume every LDAP server maintains `memberOf` whenever a group has `member`. A filter `(memberOf=<groupDN>)` (if supported by the provider) typically checks direct membership under server semantics; do not assume it includes **nested groups**.

In **Active Directory Domain Services**, the `LDAP_MATCHING_RULE_IN_CHAIN` matching rule has OID:

```text
1.2.840.113556.1.4.1941
```

It can evaluate multi-level DN chains in appropriate scenarios, but is **not portable** to OpenLDAP or ApacheDS. Never concatenate client-supplied DNs into an extensible match filter; verify escaping, server version, scope, ACLs, and primary-group/replication behavior against business rules.

### 13.4. Indexes, Matching Rules, and Matching Cost

Equality on `member` can be indexed depending on directory configuration, though there is no universal guarantee that every attribute is indexed. On multi-valued attributes, an equality filter can be cheap with an appropriate index; substring matching over large datasets can be very expensive or unsupported. Benchmark queries against a realistic test directory and use narrow search bases, appropriate scopes, and minimal returned attributes.

## 14. Testing Against a Real Directory

Unit tests mocking `LdapTemplate` only confirm Java builds a query—they do not test how the server **actually** evaluates equality on multi-valued attributes, matching rules, or ACLs. Use integration tests with the fixture from section 3 on a **test directory**.

### 14.1. Scenarios to Cover

| Case | Filter or Operation | Expected Result on Fixture |
| --- | --- | --- |
| Single member | `(member=AliceDN)` | backend, design. |
| Two members AND | `(&(member=AliceDN)(member=BobDN))` | backend. |
| Either member OR | `(\|(member=AliceDN)(member=BobDN))` | backend, design, operations. |
| Without Alice | `(!(member=AliceDN))` across groups | operations. |
| Email alias match | `(mail=alice@work.example.org)` | Alice. |
| Mail present | `(mail=*)` | Alice and Bob. |
| Mail absent | `(!(mail=*))` | Charlie. |
| Email suffix | `(mail=*@example.org)` | Alice and Bob if substring matching rule applies. |
| Read group via `getAll()` | `lookup backend member` | Both Alice and Bob DNs; order-independent. |
| Add single member value | `ADD CharlieDN` | Backend gains Charlie without losing Alice/Bob. |
| Remove single member value | `REMOVE CharlieDN` | Only Charlie is removed; Alice/Bob remain. |

**Table note:** In the OR row, `\|` is escaped so Markdown does not split the table column; actual LDAP filter syntax uses `(|(...) (...))` with no backslash before `|`. Tests should compare **sets of DNs/uids/group names**, rather than assuming stable LDAP search result ordering.

### 14.2. Spring Boot + JUnit 5 Integration Test Skeleton

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class MultiValueFilterIT {
    @Autowired GroupSearchService groupSearch;
    @Autowired GroupMemberReader memberReader;

    private static final String ALICE =
            "uid=alice,ou=people,dc=example,dc=org";
    private static final String BOB =
            "uid=bob,ou=people,dc=example,dc=org";

    @Test
    void equalityMatchesAnyMemberValue() {
        assertEquals(Set.of("backend", "design"),
                Set.copyOf(groupSearch.groupsContaining(ALICE)));
    }

    @Test
    void andOnSameAttributeRequiresBothValues() {
        assertEquals(Set.of("backend"), Set.copyOf(
                groupSearch.groupsContainingBoth(ALICE, BOB)));
    }

    @Test
    void readsEveryMemberOfGroup() {
        assertEquals(Set.of(ALICE, BOB),
                memberReader.readMembers("backend"));
    }
}
```

These tests assume the test directory contains only the stated fixture, schemas are enabled, the account has read permissions, and `spring.ldap.base=dc=example,dc=org`. If the group list includes extra entries, isolate a dedicated naming context/OU or reset the directory before the suite.

### 14.3. Edge Values and Error Cases to Test

1. **Literal wildcard:** user enters `*`, `(`, `)`, `\`, or Unicode; ensure filter builders do not turn literals into operators.
2. **Equivalent DNs:** same DN with different formatting/escaping/casing; verify against server semantics and `LdapName`.
3. **Absent attribute:** Charlie lacks `mail`; distinguish from empty strings and Java `null`.
4. **Duplicate member:** adding an already-present DN; handle the matching-rule error instead of treating membership as a list with duplicates.
5. **Removing last member:** verify `groupOfNames` schema rejects missing `member` when applicable.
6. **Access control:** service account can read only permitted attributes. Never equate "filter matched entry" with "caller may view all `member` values".
7. **Large group:** test with enough members to trigger provider truncation or range retrieval.
8. **Concurrent writes:** one writer adds Alice while another adds Bob; avoid `REPLACE_ATTRIBUTE` from stale snapshots losing updates.

## 15. Common Pitfalls and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `(member=AliceDN)` returns a group with many members even though searching only for Alice. | Filter selects the **entry** if one value matches. | Expected semantics; adjust projection or display only permitted values. |
| `AND` of two equality filters returns `backend` even though `AliceDN ≠ BobDN`. | Each condition matches **a separate value**. | Understand entry-level AND; it does not require the same single value. |
| `(&(mail=a*)(mail=*org))` matches unexpectedly. | Two substrings can be satisfied by two different `mail` values. | Use one substring filter for one value when business rules require the same string. |
| `NOT member=AliceDN` still returns groups containing Bob. | NOT checks that Alice is **absent**, not "has a member other than Alice". | Distinguish negation from requiring at least one other value. |
| Only one DN is read from `member`. | Used `Attribute.get()` instead of `getAll()`. | Iterate all values, store in a set, and do not rely on order. |
| DN filter fails even though strings look identical. | Wrong escaping context or invalid DN/RDN. | Use `LdapNameBuilder` for DNs and `LdapQueryBuilder`/`EqualsFilter` for filters. |
| `member` receives `uid=alice` instead of full DN. | Confusing relative naming with DN-syntax attributes. | Use full DNs per schema and directory context. |
| `Replace member` drops concurrently added members. | Writing full value set from a stale snapshot. | Prefer single-value ADD/REMOVE; use CAS when strong preconditions are needed. |
| Cannot remove the last member. | `groupOfNames` requires `MUST member`. | Change the group model or schema-compliant workflow; never disable schema checks arbitrarily. |
| Search returns entry, but mapper sees only partial members on AD. | Range retrieval or provider limits/ACLs. | Handle `member;range=...` per provider and test with large groups. |
| Pagination does not solve oversized member attributes. | Paging splits entries, not values inside an entry. | Handle large values via provider mechanisms or redesign query architecture. |
| Cannot find Alice's ancestor groups. | Equality on `member` finds **direct** groups only. | Traverse transitive membership or use supported server-side features. |

## 16. Practice Exercises

**Exercise 1.** `backend.member` contains `AliceDN` and `BobDN`. How many `backend` entries does `(member=AliceDN)` return?

**Answer:** **One `backend` entry**, because the filter matches entries with at least one matching value—not two result rows for two members.

**Exercise 2.** Can `(&(member=AliceDN)(member=BobDN))` be used to find groups containing both Alice and Bob?

**Answer:** Yes. Two equality filters are evaluated independently on the same multi-valued attribute, so `backend` matches both via **two different values**.

**Exercise 3.** Alice has `mail: alice@example.org` and `mail: alice@work.example.org`. If you want a single email starting with `alice` and ending with `@work.example.org`, why might ANDing two substring filters fall short?

**Answer:** The two conditions can be satisfied by **two different values**. Use a single substring assertion on the same value, such as `(mail=alice*@work.example.org)`, if supported by the schema.

**Exercise 4.** `groupOfNames.member` is `MUST`. Can you remove all members in one Modify and keep the group valid?

**Answer:** Usually no. Having no `member` violates the schema. Choose a group model/schema suited to empty groups or adjust the workflow; never force the directory to disable schema checks.

**Exercise 5.** To read all members of `backend`, is `attrs.get("member").get()` sufficient?

**Answer:** No. `get()` returns only one value. Use `getAll()`, account for server limits/ACLs/range retrieval, and do not assume ordering.

**Exercise 6.** Why shouldn't you concatenate `"(member=" + userDn + ")"` to query?

**Answer:** `userDn` may contain special LDAP filter characters; concatenating raw input can produce malformed filters or injection. Use `LdapQueryBuilder.where("member").is(userDn)` or `EqualsFilter`, and validate identity/DN context before using it for authorization.

**Exercise 7.** Why doesn't `Simple Paged Results Control` solve a group entry having very many `member` values?

**Answer:** Paged Results paginates **entries in search results**, not values within one attribute of a single entry. For Active Directory, use range retrieval; for other directories, use provider-specific mechanisms.

**Exercise 8.** A group contains `cn=subgroup,ou=groups,...`, and that subgroup contains `AliceDN`. Does `(member=AliceDN)` automatically find the parent group?

**Answer:** No. Equality only inspects `member` values on the entry being filtered—i.e., **direct** membership. You need nested-group traversal or a supported server-side matching rule to find indirect membership.

## 17. Key Takeaways

- LDAP attributes can hold **multiple values** per schema; `MUST`/`MAY` do not determine single-valued vs. multi-valued.
- Equality on a multi-valued attribute matches if **at least one value matches**. An `AND` of two equality filters can be satisfied by **two different values**.
- `OR` combines conditions; `NOT` negates entry-level matching. Presence `(mail=*)` checks only whether the attribute exists; it **does not count values**.
- When **one value** must satisfy both prefix and suffix, use **one appropriate substring filter**, never assuming two `AND`ed filters bind to the same value.
- DNs have their own escaping rules; filters have their own escaping rules. Use `LdapNameBuilder` to construct DNs and `LdapQueryBuilder`/`EqualsFilter` to pass values safely.
- `LdapTemplate`/ODM can read multi-valued collections; use `Attribute.getAll()`, not just `get()`, and **do not rely on value order**.
- Matching an entry does not mean callers are allowed to see every attribute value. Constrain projections, read permissions, scope, and returned payload size.
- Adding/removing **one** value via Modify is usually preferable to replacing an entire collection from a stale snapshot; check schemas, concurrency, and server capabilities.
- LDAP paging paginates **entries**. For large groups on Active Directory, **range retrieval** may be needed to read all values.

## References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): filters, search, modify, and results.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and assertion value escaping.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): matching rules and value comparison.
- [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html): `groupOfNames`, `member`, and common directory attributes.
- [RFC 4524 — COSINE LDAP/X.500 Schema](https://www.rfc-editor.org/rfc/rfc4524.html): definition of the `mail` attribute commonly used for email.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, query/filter builders, and ODM.
- [Microsoft Learn — Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax): LDAP filters and extensions in Active Directory environments.
