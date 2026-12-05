# Filtering on Multi-Valued Attributes

In LDAP, an entry's **attribute** can hold **multiple values**. For example, a group has multiple member DNs in its `member` attribute; an entry typically has multiple `objectClass` values; and a person can have multiple `mail` addresses if allowed by the schema. When writing LDAP filters, these values are matched differently from comparing a single-valued column in a relational database.

This lesson belongs to the **LDAP Filters** chapter in the **SPRING_LDAP** module. It forms the foundation for searching entries with `LdapTemplate`, `LdapClient`, or ODM, while helping you select the right search base, scope, filter, and safe result-handling strategy.

**Learning objectives:**

- Explain how a filter evaluates **multi-valued attributes**.
- Write filters to find groups with one or more members, entries with multiple `objectClass` values, and users with multiple `mail` values.
- Understand the exact semantics of `&`, `|`, and `!` when the same attribute appears in multiple conditions.
- Distinguish **equality**, **presence**, **substring**, **ordering**, and **approximate matching**, as well as constraints imposed by the LDAP schema.
- Build safe filters with Spring LDAP; distinguish filter escaping from DN escaping.
- Test scenarios involving missing attributes, unreadable attributes, or multiple values where only a subset satisfies the condition.

## 1. What is a multi-valued attribute?

Under the LDAP data model, an entry holds a set of attributes. Each attribute has **one or more values** when present, unless constrained to a single value in the schema via `SINGLE-VALUE`. Attributes with no values are normally considered **absent**, rather than existing as an empty array.

Example of a `groupOfNames` group entry:

```ldif
dn: cn=Engineering,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Engineering
member: uid=an,ou=People,dc=example,dc=org
member: uid=binh,ou=People,dc=example,dc=org
member: uid=chi,ou=People,dc=example,dc=org
```

The `member` attribute in the example has **three values**. Each value is a DN pointing to a user entry. `member` values represent membership relationships; the location of the group entry in the DIT does not alter the location of the user entries.

A user entry can also have multiple `objectClass` values:

```ldif
dn: uid=an,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
mail: an.work@example.net
```

In this example, `objectClass` holds four values. The `mail` attribute has two values assuming the schema/server permits it; not every attribute can arbitrarily hold multiple values.

### 1.1. How do multi-valued attributes differ from single-valued attributes?

| Criterion | Single-valued attribute | Multi-valued attribute |
| --- | --- | --- |
| Maximum values per schema | One, when `SINGLE-VALUE` is set | Multiple possible, unless prohibited by schema |
| Common examples | `createTimestamp` | `member`, `objectClass` |
| Equality filter | Matches the current value | Matches **at least one value** |
| Reading results | Can read a single value | Must iterate **all values** when required by business logic |
| Value ordering | Not an issue | Never rely on the returned order of values |

LDAP does not treat values of a multi-valued attribute as an ordered list with business meaning. Do not assume "the first element is the primary email" or "the first member is the group owner", unless the system uses an explicit separate convention.

### 1.2. The schema defines types and matching rules

Each attribute type in an LDAP schema can declare:

- `SINGLE-VALUE`: restricts to at most one value.
- `SYNTAX`: the data type of the values.
- `EQUALITY`: the equality matching rule, such as case-sensitive or case-insensitive.
- `SUBSTR`: the substring matching rule, if defined.
- `ORDERING`: the ordering rule, if defined.

Therefore, filters do not merely compare text using Java operators; the LDAP server executes the **attribute type's matching rule**. For instance, `member` typically uses **Distinguished Name** matching and does not necessarily support substrings; `mail` usually has a string matching rule and may support substrings. Always check your server's schema before relying on a particular match type.

## 2. Key rule: "at least one value matches"

For the equality filter:

```text
(member=uid=an,ou=People,dc=example,dc=org)
```

LDAP checks whether **at least one `member` value** matches the DN `uid=an,ou=People,dc=example,dc=org`. Even if a group has hundreds of members, matching just **one** member makes the condition true.

Suppose we have these groups:

| Group | `member` values |
| --- | --- |
| Engineering | `uid=an,...`, `uid=binh,...`, `uid=chi,...` |
| Support | `uid=binh,...` |
| Product | `uid=chi,...`, `uid=lan,...` |

With the filter `(member=uid=an,ou=People,dc=example,dc=org)`, only **Engineering** matches in the sample data.

We can express this as:

\[
\operatorname{match}(e, (a=v)) \iff \exists x \in values(e,a):\; x \text{ matches } v
\]

Here `e` is the entry, `a` is the attribute type, and "matches" follows the LDAP schema's **matching rule**. This is the core intuition for equality matching on multi-valued attributes.

**Not all values have to satisfy the condition.** The filter also **does not return only the matching `member` value**: an LDAP search selects and returns **entries**. When the client requests `member`, the server may return all values of that attribute that the bind account is permitted to read, not just the value that matched the filter.

### 2.1. Equality with `objectClass`

Because `objectClass` is typically multi-valued, the filter:

```text
(objectClass=inetOrgPerson)
```

matches a user entry that has one `objectClass` value equal to `inetOrgPerson`. It does not need to be the sole value.

Similarly:

```text
(&(objectClass=person)(objectClass=inetOrgPerson))
```

can match the **same entry** because `person` and `inetOrgPerson` are **two distinct values** of `objectClass` on that entry.

Do not interpret `AND` here as requiring "a single `objectClass` element that is simultaneously `person` and `inetOrgPerson`". `AND` combines conditions **at the entry level**.

## 3. `AND`, `OR`, and `NOT` on multi-valued attributes

LDAP filter logical operators apply to the match result of the **entire entry**:

| Operator | Syntax | Meaning |
| --- | --- | --- |
| AND | `(&(A)(B))` | Both condition A and condition B match on the entry |
| OR | `(\|(A)(B))` | At least one of the two conditions matches on the entry |
| NOT | `(!(A))` | Negates the result of condition A on the entry |

In the table, `\|` is escaped purely for Markdown rendering; actual filter syntax uses the plain `|` character.

### 3.1. A group containing **both An and Binh**: `AND`

```text
(&(member=uid=an,ou=People,dc=example,dc=org)
  (member=uid=binh,ou=People,dc=example,dc=org))
```

Here, the first condition requires **at least one** `member` value matching An, and the second condition requires **at least one** `member` value matching Binh. The two matching values can be **different**.

Result on sample data: **Engineering** matches because the group contains both DNs.

This is the right way to express: "Find groups of which both An and Binh are members".

### 3.2. A group containing **An or Binh**: `OR`

```text
(|(member=uid=an,ou=People,dc=example,dc=org)
  (member=uid=binh,ou=People,dc=example,dc=org))
```

Result on sample data: **Engineering** and **Support** match.

`OR` does not require both to match, yet an entry containing both An and Binh is still returned **once** under LDAP search result-set semantics, rather than producing duplicate records for each `member` value.

### 3.3. Groups **not containing An**: `NOT`

```text
(!(member=uid=an,ou=People,dc=example,dc=org))
```

This condition matches entries where `(member=uid=an,...)` **does not match**. In the sample group data, those are **Support** and **Product**.

Common misconception:

- `(!(member=An))` means **no `member` value matches An**.
- It does **not** mean **there exists a `member` value different from An**.

The **Engineering** group has Binh and Chi, yet it also has An. Thus that group **does not match** the NOT filter, even though several of its `member` values differ from An's DN.

### 3.4. What if the attribute does not exist?

Suppose an entry has no `mail`:

- `(mail=an@example.org)` does not match the entry.
- `(mail=*)` does not match the entry.
- `(!(mail=an@example.org))` normally **matches the entry**, because the entry has no `mail` value matching An.

If business logic wants "entries that have an email, but **do not** have `an@example.org`", combine **presence** and **NOT**:

```text
(&(mail=*)(!(mail=an@example.org)))
```

That condition requires the entry to have at least one `mail` value and no `mail` value matching the excluded address. It excludes entries missing `mail`.

**Note:** an LDAP filter can evaluate to **Undefined** in certain cases under protocol/matching rules; never assume every case of missing attributes, access controls, or missing matching rules behaves as simple two-valued Boolean logic. The illustrations above assume the attribute type is understood by the server and equality matching is supported.

## 4. Presence filter: checking whether an attribute has values

The filter:

```text
(member=*)
```

is a **presence filter**. It requires the entry to have the `member` attribute without requiring any specific value. A standalone `*` in the value position has the special meaning **"this attribute is present"**.

Example finding all `groupOfNames` groups that have `member`:

```text
(&(objectClass=groupOfNames)(member=*))
```

Under the standard `groupOfNames` schema, `member` is a mandatory attribute. Hence `member=*` is usually redundant for valid `groupOfNames` entries, though it clearly illustrates presence. For other group types or custom schemas, presence can be useful.

**There is no standard LDAP filter to require an attribute to "have at least two values" using `(member=*)` alone.** Presence distinguishes **present** from **absent**; it cannot directly express `COUNT(member) >= 2`. If you need to check member count, fetch the data within authorized permissions and count in the application layer, or use documented server-specific capabilities if available.

## 5. Substring, ordering, and approximate matching on multi-valued attributes

The "at least one matching value" rule also explains other match types. However, the **attribute's matching rules and syntax** determine which filter types are actually valid and meaningful.

### 5.1. Substring: any value matches the pattern

Suppose an entry has:

```ldif
mail: an@example.org
mail: an.work@example.net
```

The filter:

```text
(mail=*@example.net)
```

matches the entry if **one** `mail` value ends with `@example.net` per the schema's substring rule. `an.work@example.net` satisfies it, so the entry is returned.

Example combining two substring conditions:

```text
(&(mail=*@example.org)(mail=*@example.net))
```

The sample entry can match because **two different mail values** satisfy the two conditions. This filter **does not require the same email address** to end with both `@example.org` and `@example.net`.

Conversely, if a single email address must satisfy **two constraints on the same value**, you cannot enforce that merely by `AND`-ing two independent substring filters on the same attribute. Redesign the condition into a single suitable pattern, or retrieve the values and evaluate them per element in the application layer.

**Do not apply substring filters arbitrarily to DNs.** For `member` holding DNs, the schema typically defines DN equality matching and **no** substring matching rule. A filter like `(member=*uid=an*)` is not a reliable way to find members. Build the **full DN** and use equality:

```text
(member=uid=an,ou=People,dc=example,dc=org)
```

### 5.2. Ordering: `>=` and `<=`

The LDAP operators `>=` and `<=` use the **ordering matching rule** if the attribute type supports one. On a multi-valued attribute, the condition usually holds when **at least one value** satisfies the ordering comparison.

This is **not equivalent** to aggregate comparisons such as "minimum value", "maximum value", or "all values exceed the threshold". For instance, if a custom attribute `score` has two values `20` and `90` with a numeric ordering rule, "`score >= 80`" can match the entry because of `90`, even though `20` is also present.

LDAP filters do not infer that `score` is numeric simply because its values look like numbers; schema and matching rules govern comparison behavior. Many attributes have no ordering rule, so `>=` or `<=` cannot be relied upon for them.

### 5.3. Approximate: `~=`

The filter:

```text
(cn~=An Nguyen)
```

is an **approximate match**. Approximate matching behavior depends on the server/schema; you cannot assume identical results across systems. On a multi-valued attribute, if approximate matching is supported, having one value match per the server's rule is sufficient.

For tasks that need to identify an **exact group member** or **exact employee ID**, prefer equality matching and stable identifiers rather than approximate matching.

## 6. Common LDAP use cases

### 6.1. `member`: list of group member DNs

Many directories use `groupOfNames`:

```ldif
dn: cn=Engineering,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Engineering
member: uid=an,ou=People,dc=example,dc=org
member: uid=binh,ou=People,dc=example,dc=org
```

To find groups containing An:

```text
(&(objectClass=groupOfNames)
  (member=uid=an,ou=People,dc=example,dc=org))
```

The filter requires an entry to be of type `groupOfNames` and have at least one `member` matching An's DN. Specifying `objectClass` narrows results to the intended entry type.

Some directories use `groupOfUniqueNames` with `uniqueMember` or other conventions. Do not assume every system uses `member`, and do not swap `uniqueMember` for `member` unless allowed by the actual schema.

### 6.2. `objectClass`: one entry with multiple classes

The filter:

```text
(&(objectClass=person)(objectClass=inetOrgPerson))
```

can match an `inetOrgPerson` entry because entries normally carry the classes in their object class hierarchy. Having multiple `objectClass` values is standard and **does not represent multiple entries**.

### 6.3. `mail`: multiple contact addresses

The filter:

```text
(mail=an.work@example.net)
```

finds entries with an email value matching that address under the equality rule. If you need to know **which address matched**, never assume the first `mail` value in the returned result is the matched address. When the full `mail` attribute is returned, the client may receive multiple values and must inspect them according to business rules.

### 6.4. `memberOf` is not always available

Some servers expose a `memberOf` attribute on user entries to indicate which groups a person belongs to, sometimes via an overlay or computed attribute.

Example on servers **that support it**:

```text
(memberOf=cn=Engineering,ou=Groups,dc=example,dc=org)
```

However, `memberOf` is not a feature present and behaving uniformly across all LDAP servers. It may be an operational attribute, omitted from default returned attributes, not maintained as expected, or restricted by ACLs.

When `memberOf` support is unverified, a more reliable way to query membership is searching **group entries** by `member` or the official membership attribute of your schema.

### 6.5. Nested groups do not mean recursive queries

Suppose `Engineering` has a `member` value referencing the DN of **another group**. The equality filter:

```text
(member=uid=an,ou=People,dc=example,dc=org)
```

checks only the **member values stored or presented by the server for that attribute**. Standard LDAP filters do not automatically traverse multiple levels of nested groups to resolve indirect membership.

To resolve transitive membership, you need a group traversal algorithm in the application layer or a server-specific feature/matching rule (if supported). Never assume an equality filter evaluates recursive relationships.

## 7. Testing filters with `ldapsearch`

Suppose the server has the Engineering and Support groups from the examples above. The following commands use **LDAPS** to encrypt connections; hostnames and DNs are illustrative only.

### 7.1. Finding groups containing a user

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "ou=Groups,dc=example,dc=org" -s sub \
  "(&(objectClass=groupOfNames)(member=uid=an,ou=People,dc=example,dc=org))" \
  cn member
```

This command searches under the Groups branch, traverses the subtree (`-s sub`), filters for groups containing An, and requests the `cn` and `member` attributes. `ldapsearch` also prints **each matching entry's DN**. If membership details are sensitive, request only `cn` when that suffices.

### 7.2. Finding groups containing both users

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "ou=Groups,dc=example,dc=org" -s sub \
  "(&(objectClass=groupOfNames)(member=uid=an,ou=People,dc=example,dc=org)(member=uid=binh,ou=People,dc=example,dc=org))" \
  cn
```

If Engineering contains both An and Binh, that group matches. There is no requirement for "one `member` value to equal both DNs".

### 7.3. Finding groups not containing An

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "ou=Groups,dc=example,dc=org" -s sub \
  "(&(objectClass=groupOfNames)(!(member=uid=an,ou=People,dc=example,dc=org)))" \
  cn
```

The filter includes `objectClass=groupOfNames` to avoid accidentally returning entries of other types (that lack `member`).

### 7.4. Safe authentication setup

The commands above use `-x` without a bind DN, so they attempt anonymous queries. When the server requires authentication, add:

```bash
-D "cn=reader,ou=ServiceAccounts,dc=example,dc=org" -W
```

`-W` prompts for the password interactively, avoiding exposing credentials in shell history. You still need to verify TLS certificates and grant least-privilege read access to the bind account.

**When no results are returned, do not immediately assume the filter is wrong.** Check base DN, search scope, member DN formatting, actual stored `member` values, matching rules, ACLs, and server limits. Search filters evaluate against directory data under the session's permissions, not an unrestricted snapshot.

## 8. Building multi-valued filters with Spring LDAP

In Spring LDAP, `LdapTemplate` and `LdapClient` execute queries configured with base, scope, filter, and returning attributes. `LdapQueryBuilder` helps build filters safely, especially when conditions include user-supplied data.

Suppose `ContextSource` is configured as:

```java
contextSource.setBase("dc=example,dc=org");
```

Thus, a query with `base("ou=Groups")` searches under `ou=Groups,dc=example,dc=org`. Do not append `dc=example,dc=org` again to a relative base when Spring already configures the base.

### 8.1. Finding groups containing a user

Java example using `LdapTemplate` and `LdapQueryBuilder`:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class GroupDirectory {
    private final LdapTemplate ldapTemplate;

    public GroupDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private Name fullPersonDn(String uid) {
        return LdapNameBuilder.newInstance()
            .add("dc", "org")
            .add("dc", "example")
            .add("ou", "People")
            .add("uid", uid)
            .build();
    }

    public List<String> findGroupsContainingUser(String uid) {
        String memberDn = fullPersonDn(uid).toString();

        LdapQuery groupQuery = query()
            .base("ou=Groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(memberDn);

        return ldapTemplate.search(
            groupQuery,
            (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
        );
    }

    public List<String> findGroupsContainingBoth(
            String firstUid, String secondUid) {
        String firstDn = fullPersonDn(firstUid).toString();
        String secondDn = fullPersonDn(secondUid).toString();

        LdapQuery groupQuery = query()
            .base("ou=Groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(firstDn)
            .and("member").is(secondDn);

        return ldapTemplate.search(
            groupQuery,
            (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
        );
    }
}
```

Explanation:

1. `fullPersonDn(uid)` builds the user's **full DN**, because `member` values in group schemas are typically member entry DNs. This is the value matched inside the filter; distinguish it from the **relative search base** `ou=Groups`.
2. `.where("objectClass").is("groupOfNames")` selects only group entries of the expected class.
3. `.and("member").is(memberDn)` requires one value in the **`member` set** to match the user's DN.
4. Calling `.and("member").is(...)` twice requires the group to contain **both DNs**.
5. `.attributes("cn")` limits returned data; avoid loading the entire member list when only group names are needed.

`LdapQueryBuilder` constructs and escapes the filter for LDAP filter context. Similarly, `LdapNameBuilder` constructs DNs according to LDAP naming syntax. **These are two separate steps:** one creates a valid DN string, and the other safely places that DN string into a **filter assertion value**.

### 8.2. Reading all values of a multi-valued attribute

A group search filter returns **entries**, so when the application needs to display every member of a group, it must iterate through all `member` values. Do not call `attrs.get("member").get()` and assume it is the entire list.

For example, add this method to the `GroupDirectory` class from Section 8.1 to reuse the `ldapTemplate` field. The method uses `lookup` by relative DN:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapNameBuilder;

public List<String> listDirectMemberDns(String groupName) {
    Name groupDn = LdapNameBuilder.newInstance()
        .add("ou", "Groups")
        .add("cn", groupName)
        .build();

    return ldapTemplate.lookup(
        groupDn,
        (AttributesMapper<List<String>>) attrs -> {
            Attribute member = attrs.get("member");
            List<String> values = new ArrayList<>();
            if (member == null) {
                return values; // Attribute may not be readable due to permissions.
            }
            for (int i = 0; i < member.size(); i++) {
                values.add(String.valueOf(member.get(i)));
            }
            return values;
        }
    );
}
```

Here `groupDn` is relative to the configured `ContextSource.base`. `lookup` fetches the entry by DN, and `Attribute.size()` / `Attribute.get(i)` extract every value.

**Limitations:** missing `member` in the result is not enough to prove the group has no members; ACLs or how the server presents operational/restricted attributes can hide data. LDAP results also do not guarantee any business ordering of `member` values. When displaying them, sort DNs in the application using explicit criteria.

### 8.3. Searching by two email addresses

On a server whose schema allows multi-valued `mail` and supports equality matching:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .where("mail").is("an@example.org")
    .and("mail").is("an.work@example.net");
```

The generated filter means: **the entry has both addresses in its `mail` value set**. These are **two potentially different values**, not a single address satisfying two equality comparisons at once.

If the requirement is "has either of the two addresses", use an **OR** combination (or the OR-grouping builder API supported by your Spring LDAP version). When querying via `LdapClient`, preserve the same boolean semantics in the filter.

## 9. Escaping: filter values differ from DN values

A critical mistake is concatenating user input directly into an LDAP filter string:

```java
// Avoid: user data can alter filter syntax.
String filter = "(mail=" + userInput + ")";
```

According to **RFC 4515**, LDAP filters have specific characters that must be escaped in assertion values:

| Data character | Escape in filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

For example, if you want to search **exactly** for an address containing `*` such as `a*b@example.org` (if the schema allows storing it), the filter string must be:

```text
(mail=a\2ab@example.org)
```

Whereas `(mail=a*b@example.org)` is a **substring filter**, because the unescaped `*` acts as a wildcard.

**Do not confuse with DN escaping (RFC 4514):** a comma inside an RDN value needs `\,` in a DN, yet does not need such escaping inside a filter assertion value. Conversely, `*` is special in filters, yet is not among the mandatory escaped characters in DNs.

### 9.1. When a `member` value is a DN containing special characters

Suppose a user has a DN with a comma inside `cn`:

```text
Full DN per RFC 4514:
cn=Doe\, Jane,ou=People,dc=example,dc=org
```

When this DN is placed as an **LDAP filter value**, the `\` belonging to the DN representation must itself be escaped under **RFC 4515**:

```text
Filter string:
(member=cn=Doe\5c, Jane,ou=People,dc=example,dc=org)
```

Two-layer explanation:

1. `Doe\, Jane` is the DN string representation for a `cn` containing a comma.
2. `\5c` in the filter string represents the literal `\` character of that DN string, so the LDAP server receives the proper assertion value.

The cleanest approach is letting **`LdapNameBuilder` build the DN** and **`LdapQueryBuilder` insert the DN into the filter**:

```java
Name personDn = LdapNameBuilder.newInstance()
    .add("dc", "org")
    .add("dc", "example")
    .add("ou", "People")
    .add("cn", "Doe, Jane")
    .build();

LdapQuery q = query()
    .base("ou=Groups")
    .where("member").is(personDn.toString());
```

Do not manually replace commas and then pass an **already escaped value** through builders repeatedly, to avoid double escaping.

### 9.2. Attribute values are not where search intent is expressed

If `userInput` contains `*`, clearly choose your intent:

- To **match a value literally containing `*`**: use `.where("mail").is(userInput)` so the builder escapes the data character.
- To **search by a substring pattern**: use an API expressing the intended substring/pattern or controlled filter syntax; never let input data decide which characters act as wildcards.

For queries filtering group members, use exact DNs with equality. Never use `(member=*an*)` as a way to find a user named An when the DN schema has no substring matching rule.

## 10. Misconceptions to avoid

| Misconception | What to understand |
| --- | --- |
| "If a group has ten `member` values, ten results will be returned." | Filters select **entries**; one matching group is one returned entry. |
| "`(member=An)` requires all members to equal An." | Only **at least one value** needs to match An. |
| "`(&(member=An)(member=Binh))` is impossible because one value cannot be both An and Binh." | The two conditions can match **two different values** of the same attribute. |
| "`(!(member=An))` matches any group that has a member other than An." | The filter requires **no value** to match An. |
| "`(mail=*)` means mail has multiple values." | Presence only checks whether the attribute exists; it **does not count** values. |
| "`(member=*an*)` finds member DNs containing An." | DN attributes usually lack a substring matching rule; use equality on full DNs. |
| "LDAP returns `member` in the exact insertion order." | Ordering of multi-valued attribute values must never be assumed. |
| "`memberOf` is always an available LDAP field." | Depends on the server, schema, overlays, and ACLs. |
| "A valid filter guarantees returning all matching data." | Search base, scope, size/time limits, ACLs, and actual data all affect results. |
| "Once a DN is escaped, it can be embedded directly into a filter." | DN escaping and filter escaping are **two different syntaxes**. |

## 11. Practice

Suppose the directory has these groups (each value is a full DN under `ou=People,dc=example,dc=org`):

| Group | Members |
| --- | --- |
| Engineering | An, Binh, Chi |
| Support | Binh |
| Product | Chi, Lan |
| Operations | Lan |

Each group is a `groupOfNames` entry under `ou=Groups,dc=example,dc=org`. Assume all query accounts have permission to read the relevant attributes.

**Exercise 1.** Which groups match the filter:

```text
(member=uid=binh,ou=People,dc=example,dc=org)
```

**Exercise 2.** Which groups match the filter:

```text
(&(member=uid=an,ou=People,dc=example,dc=org)
  (member=uid=chi,ou=People,dc=example,dc=org))
```

**Exercise 3.** Which groups match the filter:

```text
(|(member=uid=an,ou=People,dc=example,dc=org)
  (member=uid=lan,ou=People,dc=example,dc=org))
```

**Exercise 4.** Which groups match the filter:

```text
(!(member=uid=binh,ou=People,dc=example,dc=org))
```

**Exercise 5.** A user entry has two `mail` values: `an@example.org` and `an.work@example.net`. Does the entry match `(&(mail=*@example.org)(mail=*@example.net))`? Does a single address have to satisfy both conditions?

**Exercise 6.** An entry has **no** `mail`. Does it match `(!(mail=an@example.org))` under a server with normal support for the `mail` attribute? How do you select only entries **that have an email, excluding An's address**?

**Exercise 7.** Given `ContextSource.base = dc=example,dc=org`. To find groups containing the user with `uid = "an"`, what search base should be set and how should the Spring LDAP filter be constructed without manual string concatenation?

### Suggested answers

1. **Engineering** and **Support**: each group has a `member` value matching Binh.
2. **Engineering**: contains both An and Chi; each condition matches a corresponding value.
3. **Engineering**, **Product**, and **Operations**.
4. **Product** and **Operations**: the two groups that do not contain Binh.
5. **Yes**, because one `mail` matches `@example.org` and another matches `@example.net`; a single string does not need to satisfy both conditions.
6. **Yes** under normal equality semantics; you can use `(&(mail=*)(!(mail=an@example.org)))` to require `mail` presence while excluding An's address.
7. Use relative search base `ou=Groups`. Use `LdapNameBuilder` to construct the DN `uid=an,ou=People,dc=example,dc=org`, then `query().base("ou=Groups").where("objectClass").is("groupOfNames").and("member").is(personDn.toString())` so the builder escapes the filter value.

## 12. Key takeaways

**Filters on multi-valued attributes evaluate conditions at the entry level and generally require only one value to satisfy each match.** Multiple conditions inside `AND` can be satisfied by **different values** of the same attribute; `NOT` negates the entire "a matching value exists" condition, while presence `(attr=*)` does not indicate how many values exist.

When using Spring LDAP, understand the schemas of `member`, `mail`, and `objectClass`; choose an appropriate base and scope; use `LdapNameBuilder` for DNs and `LdapQueryBuilder` for filters; and verify results under real access permissions. If you need to count, sort, or enforce multiple constraints **on the same single value**, consider handling that in the application layer rather than inferring it from independent filters.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): `SearchRequest` model and filter evaluation, including Undefined states.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): entries, multi-valued attributes, schemas, and matching rules.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and escaping.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN syntax and escaping for RDN values.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapClient`, query builders, `ContextSource`, and searching.
