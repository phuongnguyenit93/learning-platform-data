# Distinguishing Absent Attributes from Empty Values in LDAP Filters

An admin screen needs to list employees **who do not yet have an email** in LDAP. A developer writes the filter `(mail=)` out of habit from empty-string comparisons in Java or SQL. The query fails to return the expected results, even though the directory clearly has many entries without `mail` declared.

The issue lies in a fundamental distinction: an **absent LDAP attribute** and an **attribute with an empty-string value** are not the same state. In LDAP filter syntax, `(mail=*)` asks "does the entry have the `mail` attribute?", `(!(mail=*))` asks the opposite, while `(mail=)` is an *equality assertion* with a **0-character** value. Whether such a value can even be stored or matched depends on the syntax, matching rule, and LDAP server.

This lesson belongs to the **Filters** chapter of the `SPRING_DATA_LDAP` module: Java accesses the directory via Spring Data LDAP repositories and `LdapTemplate`, maps entries by DN, `objectClass`, and schema, performs CRUD, builds safe filters, establishes secure connections, and tests against a directory. The goal is to understand the distinction across three layers: **actual data in LDAP**, **the filter expression evaluated by the server**, and **`null`/`""`/whitespace strings in the Java application**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of `(mail=*)`, `(!(mail=*))`, `(mail=)`, and `(mail= )` without conflating them.
- Understand the difference between an **LDAP attribute not present on an entry**, a **zero-length value**, and a **whitespace-only value**.
- Know why the `Directory String` schema forbids zero-length strings, whereas other syntaxes may follow different rules.
- Use `LdapQueryBuilder.where("mail").isPresent()` and negated filters in `LdapTemplate.search(...)` to query accurately.
- Distinguish an attribute **not returned in SearchResult** from an attribute **not present on the server**.
- Inspect `javax.naming.directory.Attributes` and `Attribute` safely, avoiding `.get()` calls on `null` or empty collections.
- Design optional attribute deletion using LDAP Modify instead of treating writing `""` as a default deletion mechanism.
- Write unit and integration tests covering presence, absence, attribute projection, ACLs, and filter encoding.
- Prevent LDAP injection when search values originate from user requests.

## 2. Distinguish Three States Before Writing a Filter

Consider three hypothetical employee profiles:

```text
Entry Lan:
  uid: lan
  mail: lan@example.org

Entry Minh:
  uid: minh
  (no mail attribute)

Entry Hoa:
  uid: hoa
  mail: hoa@example.org
```

From the directory's perspective:

| State | Interpretation | Example |
|---|---|---|
| **Present** | The entry has the `mail` attribute with at least one stored value | `mail: lan@example.org` |
| **Absent** | The entry **does not have** the `mail` attribute | Minh's profile |
| **Empty value** | The attribute is stored with a zero-length string value, if permitted by schema/server | `mail:` in the LDIF sense of a 0-length value; **do not assume the server accepts it** |

Meanwhile, "whitespace-only" is a **non-empty value** at the character level:

```text
""
→ Java length: 0

"   "
→ Java length: 3

"lan@example.org"
→ Java length: 15
```

An attribute holding `"   "` is neither an absent attribute nor an empty value `""`. However, LDAP matching rules may normalize whitespace; **do not infer matching behavior solely from Java string length** without inspecting the schema.

### 2.1. LDAP Attributes Are Not SQL Columns

With SQL, learners may be accustomed to:

```sql
mail IS NULL
mail = ''
```

LDAP has no direct equivalent filter operator for `IS NULL`. An optional attribute can simply **not exist** on an entry, and **presence** is a dedicated construct in LDAP filters. Therefore:

- SQL `IS NULL` must not be mechanically translated into `(mail=)`.
- An empty string in an HTML/JSON form does not prove the server stores an attribute with an empty value.
- In LDAP, querying for "missing the `mail` attribute" generally requires `(!(mail=*))`.

## 3. LDAP Filters: Presence Differs from Equality

RFC 4515 specifies the string representation of LDAP search filters, while RFC 4511 defines filter types and how directories evaluate them.

| Filter | Filter Type | Meaning |
|---|---|---|
| `(mail=*)` | **Presence** | The `mail` attribute is present on the entry. |
| `(!(mail=*))` | **NOT presence** | The `mail` attribute is not present, per the directory's evaluation. |
| `(mail=)` | **Equality** | Matches `mail` against an **empty** assertion value, if valid and evaluable. |
| `(mail= )` | **Equality** | Assertion value contains **a single space character**. |
| `(mail=lan@example.org)` | **Equality** | Matches `mail` against a specific email. |
| `(mail=lan*)` | **Substring** | `mail` starts with `lan` per the corresponding matching rule. |
| `(mail=\2a)` | **Equality** | Searches for a value containing an escaped `*`, not presence. |

Specifically:

```text
(mail=*)    ≠   (mail=)    ≠   (!(mail=*))
```

**Why is this easily confused?** Both `*` and an empty string appear right next to `=`, but the `*` in `(mail=*)` is the **presence filter token**, not a Java string and not a requirement meaning "email with any non-empty content".

### 3.1. When `mail` Is Absent

If an entry lacks `mail`:

- `(mail=*)` normally evaluates to **FALSE**.
- `(!(mail=*))` normally evaluates to **TRUE**.
- `(mail=)` does not turn into "is missing"; it remains an equality match against a 0-length assertion value.

LDAP does not treat `null == ""`. To filter by absence, use a negated presence filter.

### 3.2. When `mail` Actually Holds an Empty Value

If a server genuinely allows storing `mail` with a 0-length value under its schema/matching rules:

- The attribute **is still present**, so `(mail=*)` is the filter form used to check existence.
- `(!(mail=*))` does not mean "empty value"; it checks for **absence of the attribute**.
- `(mail=)` can match only if the server accepts comparing an empty assertion value and the attribute's matching rule determines a match.

**Never promise that `(mail=)` will reliably find entries with empty values across every directory.** Support for empty values, filter evaluation, and error responses depend on the LDAP data type and server implementation.

### 3.3. A Negated Filter Does Not Prove "User Confirmed No Email"

The filter `(!(mail=*))` evaluates attribute state on entries the server inspects within the search base/scope, subject to ACLs and LDAP three-valued logic. It does **not** prove an employee in real life lacks an email address.

The entry might not have synced yet, the server might be reading a stale replica, the account might lack read permissions, or the application might be querying the wrong LDAP branch. A filter result is a fact **within the directory's evaluation scope**, not a global business truth.

## 4. Why Can `(mail=)` Be Syntactically Valid Yet Match Nothing?

RFC 4515 allows an *assertion value* of length 0 in the **string representation** of a filter. Therefore, `(mail=)` is not automatically a syntax error.

However, there are two distinct steps:

1. **Parse filter:** the syntax of `(mail=)` represents an empty equality assertion.
2. **Evaluate filter:** the server uses the attribute type, syntax, and equality matching rule to evaluate that assertion.

Just because filter syntax permits an empty assertion **does not mean every LDAP attribute can store or match empty values**.

### 4.1. Schema Dictates Which Values Are Valid

RFC 4517 distinguishes string data types. For example:

| LDAP Syntax | Zero-Length Rule in RFC 4517 | Notes |
|---|---|---|
| **Directory String** | **Forbids** 0-character strings | Values must contain one or more characters. |
| **IA5 String** | May have 0, 1, or more IA5 characters | Server acceptance and matching rules still depend on attribute/schema/policy. |
| Other syntaxes | Have their own rules | Do not apply Java `String` rules to all attributes. |

In the RFC 4519 schema, the `mail` attribute uses **IA5 String** with corresponding matching rules. That explains why you should neither declare "LDAP strictly forbids all empty values" nor "every LDAP server definitely stores empty mail". Active rules must be verified against the **specific schema and server**.

For `cn`, `sn`, or attributes using Directory String, empty values are invalid under standard syntax. An entry with `objectClass=person` also has mandatory attributes like `cn` and `sn`, which cannot be deleted arbitrarily.

### 4.2. Matching Rules Matter Too

Rules such as `caseIgnoreMatch`, `caseIgnoreIA5Match`, or server-specific rules govern how values are normalized and compared. They may handle case and whitespace differently from Java's `String.equals(...)`.

Therefore, four questions must be kept separate:

- Can the filter `(mail=)` be parsed?
- Can the `mail` attribute store a 0-length string?
- Does the equality matching rule accept an empty assertion value?
- Does the server's data actually contain a matching value?

An empty search result **does not answer all four questions by itself**.

## 5. LDAP Uses TRUE, FALSE, and Undefined Logic

RFC 4511 requires LDAP filters to be evaluated using **three-valued logic**:

```text
TRUE       → Entry may be returned, subject to ACLs and other conditions.
FALSE      → Entry does not match.
Undefined  → Entry is not considered a match.
```

Example with negation:

| Result of `(mail=*)` | Result of `(!(mail=*))` |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| Undefined | Undefined |

`Undefined` can occur when the server cannot determine an outcome due to schema, matching rule, or permission issues. Consequently, do not interpret `NOT` like two-valued Java Booleans and assume every entry failing presence will appear in the negated result.

### 5.1. Filter Results Are Evaluated on the Server

Given the filter:

```text
(&(objectClass=inetOrgPerson)(!(mail=*)))
```

the LDAP server searches the requested tree region for entries that:

1. Have the matching object class.
2. Satisfy the negated `mail` presence condition.
3. Are permitted to appear in results per server policies and ACLs.

There is no hidden mechanism where the client downloads all employees and runs `person.getMail() == null`. The filter is **evaluated by the directory** before `LdapTemplate` receives the result list.

## 6. LDAP Fixture to Verify Presence and Absence

Create an isolated test directory with three people:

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

dn: uid=hoa,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Hoa Le
sn: Le
mail: hoa@example.org
```

Notice **Minh's entry has no `mail` line**. Do not replace it with:

```ldif
mail:
```

and assume it is equivalent. In LDIF, a line with `:` and no value can represent 0-length data; the server may accept or reject it depending on schema. The goal of testing presence/absence is to create a **genuinely absent attribute**, so the surest way is to **omit the attribute from the entry completely**.

Expected results:

| UID | Mail on entry | `(mail=*)` | `(!(mail=*))` |
|---|---|---|---|
| `lan` | `lan@example.org` | Matches | Does not match |
| `minh` | No attribute | Does not match | Matches |
| `hoa` | `hoa@example.org` | Matches | Does not match |

This table assumes searches run on a test server with proper schema/ACLs and all entries inside the query scope. **`(mail=)` is intentionally excluded from this table as an absence check**.

## 7. Base DN and Search Scope Still Affect Results

Even with a valid filter, a search can miss entries if the tree scope excludes them.

Suppose Spring Boot is configured with:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

With `ContextSource` base `dc=example,dc=org`, search base `ou=people` points to:

```text
ou=people,dc=example,dc=org
```

If the application accidentally searches under `ou=groups`, it will not see Lan/Minh/Hoa even if the filter is exact. If it uses `ONELEVEL` scope only, the search will not descend into deeper child branches under `ou=people`. `SUBTREE` includes the base and all descendants.

Conceptual formula:

```text
Results =
  entry within base + scope
  AND filter evaluates to TRUE
  AND server/ACLs permit returning the entry
```

**Distinguish "lacks attribute" from "entry is outside the search scope".** An empty query does not prove the absence or existence of email across the whole directory.

## 8. Using `LdapQueryBuilder` to Find Present Attributes

Spring LDAP provides `LdapQueryBuilder` with the `isPresent()` method. Example finding people **who have the `mail` attribute**:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonFilterService {

    private final LdapTemplate ldapTemplate;

    public PersonFilterService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> peopleHavingMailAttribute() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .where("objectClass").is("inetOrgPerson")
            .and("mail").isPresent();

        return ldapTemplate.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }
}
```

In this code:

1. `base("ou=people")` selects the branch; with `spring.ldap.base` above, this is a relative DN.
2. `SUBTREE` searches the entire subtree.
3. `where("objectClass").is("inetOrgPerson")` selects only person entries matching the schema.
4. `and("mail").isPresent()` requires the `mail` attribute to be **present**.
5. `attributes("uid")` requests only `uid` since the mapper does not need to read `mail`.

The expected result from the fixture is `["lan", "hoa"]`, regardless of return order. These two entries are selected **by the server-side filter**, not by Java inspecting `mail` after fetching entries.

**Crucial point:** the mapper above will not see `attrs.get("mail")`, because the query itself requested **only `uid`**. Even though the server filtered by `mail`, the `mail` attribute does not have to be present in the returned client data.

## 9. Finding Entries Without an Attribute Using NOT Presence

To find employees **without a `mail` attribute**:

```text
(&(objectClass=inetOrgPerson)(!(mail=*)))
```

In `LdapQueryBuilder`, you can use a **static** filter containing no user input:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class MissingMailService {

    private final LdapTemplate ldapTemplate;

    public MissingMailService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> peopleWithoutMailAttribute() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .filter("(&(objectClass=inetOrgPerson)(!(mail=*)))");

        return ldapTemplate.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }
}
```

On the fixture, the result is `["minh"]`.

### 9.1. Do Not Mix Both Filter-Building Styles on the Same Builder

`LdapQueryBuilder` supports two ways to specify criteria:

- Structured conditions: `where(...).is(...)`, `and(...).isPresent()`.
- Explicit filter: `filter(String)` or `filter(String, Object...)`.

Do not mix `filter(...)` with `where(...)` on the same query builder after selecting one style; the API will reject the invalid configuration. For the static expression above, `filter("(&(objectClass=inetOrgPerson)(!(mail=*)))")` is appropriate.

You can also express negation using Spring LDAP's condition API, such as `where("mail").not().isPresent()` depending on version; verify the matching API and **test the resulting filter** rather than concatenating strings arbitrarily.

### 9.2. Checking a Different Attribute

Simply replace the **static** attribute name in the filter:

```text
(!(telephoneNumber=*))
(!(description=*))
(!(employeeNumber=*))
```

However, that attribute must be supported by the schema and the query must target the right entry scope. For mandatory attributes such as `cn`/`sn` on `person`, querying for missing attributes would be a data-quality or schema-integrity audit rather than a normal business case like optional `mail`.

## 10. Why Doesn't `(mail=)` Replace `isPresent()` or NOT Presence?

Suppose a user leaves the email input blank and the application builds a query:

```java
String input = "";
LdapQuery q = query()
    .base("ou=people")
    .where("mail").is(input);
```

`where("mail").is(input)` expresses **equality**. When `input=""`, it does not turn into `where("mail").not().isPresent()`.

If the application genuinely wants to "filter profiles with no declared email", it must **choose the presence/absence filter per business intent**, not treat an empty input string as an equality condition.

A search controller can distinguish:

| Request state | Possible intended design | Filter |
|---|---|---|
| No email criterion provided | Apply no email filter | Use only other conditions. |
| `mailStatus=PRESENT` | Find entries with an email attribute | `(mail=*)` |
| `mailStatus=ABSENT` | Find entries missing the email attribute | `(!(mail=*))` |
| `mail=lan@example.org` | Find a specific email | Equality with encoded value. |
| `mail=""` | Empty input with unclear intent | Validate/define the API explicitly; never auto-translate to absence. |

Never use `(mail=)` to mean "find null email" just because it resembles `mail = ''` in SQL. An empty equality expression may match nothing or hit matching issues depending on the directory.

## 11. Java `null`, Empty, and Blank Do Not Reflect LDAP State Directly

At the Java layer:

```java
String absentInObject = null;
String emptyText = "";
String spaces = "   ";

System.out.println(emptyText.isEmpty()); // true
System.out.println(spaces.isEmpty());    // false
System.out.println(spaces.isBlank());    // true
```

These checks describe **Java values**, not directly the entry stored in LDAP.

| Java check | What it tells you | What it does NOT prove |
|---|---|---|
| `value == null` | The Java field has no value. | The LDAP server actually lacks the attribute. |
| `value.isEmpty()` | String has 0 characters. | The LDAP attribute is absent. |
| `value.isBlank()` | String contains only whitespace characters. | LDAP matching rules treat the value as empty. |
| `attrs.get("mail") == null` | Attribute was not provided in returned `Attributes`. | The directory does not store `mail`. |
| `attribute.size() == 0` | The JNDI `Attribute` object currently has 0 values. | The server stored a valid empty attribute. |
| `list.isEmpty()` after search | No entries were returned for the query. | No people or no emails exist in the directory. |

### 11.1. Why Can `attrs.get("mail")` Be `null` Even When `mail` Exists?

There are at least three reasons:

1. **Projection:** the query only requested `uid` and `cn`, omitting `mail`.
2. **ACL:** the service account may not have read permission for the `mail` attribute.
3. **Genuine absence:** the entry does not have `mail` on the server.

Another case is stale data from a cache/mapper or a lagging replica. Therefore, `attrs.get("mail") == null` is insufficient to infer **actual absence**.

### 11.2. Do Not Confuse `SearchResult` with Filter Evaluation

An LDAP server can use `mail` to **evaluate the filter** and still omit the `mail` value from the response because the client did not request that attribute.

```text
Filter:             (mail=*)
Requested attrs:    uid, cn

Server may return:
  uid=lan
  cn=Lan Nguyen

Mapper:
  attrs.get("mail") == null
```

This is not a contradiction. **Filter criteria** and **returned attribute list** are two separate parts of an LDAP SearchRequest.

## 12. Reading JNDI `Attributes` Safely

Instead of calling `attrs.get("mail").get().toString()` immediately, check the object and value count. For multi-valued attributes, never assume only a single value exists.

Example of a mapper that preserves what was actually observed in the result:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

record MailObservation(
    String uid,
    boolean attributeReturned,
    List<String> values
) {
    public boolean hasReturnedValue() {
        return attributeReturned && !values.isEmpty();
    }
}

public class MailObservationMapper
        implements AttributesMapper<MailObservation> {

    @Override
    public MailObservation mapFromAttributes(Attributes attrs)
            throws NamingException {

        Attribute uidAttr = attrs.get("uid");
        String uid = uidAttr == null
            ? null
            : uidAttr.get().toString();

        Attribute mailAttr = attrs.get("mail");
        if (mailAttr == null) {
            return new MailObservation(uid, false, List.of());
        }

        List<String> values = new ArrayList<>();
        NamingEnumeration<?> it = mailAttr.getAll();
        try {
            while (it.hasMore()) {
                Object item = it.next();
                values.add(String.valueOf(item));
            }
        } finally {
            it.close();
        }

        return new MailObservation(
            uid, true, List.copyOf(values)
        );
    }
}
```

Key points:

- `attributeReturned=false` only means `mail` **did not appear in the JNDI result**, without concluding why.
- `values.isEmpty()` can occur for an in-memory empty `BasicAttribute` or edge-case data; **do not infer that the LDAP server stored a 0-character value** from it.
- `List<String>` in the example fits string email attributes. For binary attributes, handle `byte[]` properly rather than using `String.valueOf(...)` as a decoder.
- An empty string `""` differs from `List.of()`: a list can contain **one empty element** if the data source allows it.
- The mapper must also guard against cases where `uid` itself is missing, such as missing projection or ACLs.

### 12.1. Calling `LdapTemplate` with Explicit Attributes

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class MailInspectionService {

    private final LdapTemplate ldap;

    public MailInspectionService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<MailObservation> inspectPeople() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "mail")
            .where("objectClass").is("inetOrgPerson");

        return ldap.search(q, new MailObservationMapper());
    }
}
```

Even when the request specifies `attributes("uid", "mail")`, ACLs may hide one or both attributes. Treat **unreturned data** as "reason unknown" whenever business rules require proving server state.

## 13. ODM Entities: What Does `@Attribute mail` Being `null` Mean?

Spring Data LDAP repositories can map entries to Java entities:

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

    @Attribute(name = "mail")
    private String mail;

    // No-arg constructor and getters/setters omitted.
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

If a returned entity has `person.getMail() == null`, that does not conclusively prove the attribute is absent in the directory. Repository queries, attribute loading policies, ACLs, or mappers can affect the Java value.

**Implications for updates:**

- Never read an entity missing `mail` due to ACL/projection and save it back while assuming it genuinely "has no mail".
- Never call `getMail().isEmpty()` when `getMail()` can be `null`.
- Never treat Java `null` and `""` as two "LDAP modes" unless the service explicitly defines their contract.
- To verify **server-side absence**, use a presence/absence filter with appropriate base/ACLs and/or a DN lookup using an account authorized to inspect it.

### 13.1. Why Derived Repository Queries Need Verification

Spring Data LDAP supports property-based query methods, but do not infer from JPA/SQL conventions like `findByMailIsNull` that LDAP enforces identical semantics. When business logic requires accurate distinction between presence and absence, prefer **`LdapQueryBuilder` / `LdapTemplate`** or verified LDAP query annotations backed by real integration tests.

## 14. Deleting an Attribute Differs from Writing an Empty String

Suppose business logic requires **removing the email from Minh's or Lan's profile**. If `mail` is an **optional** attribute and the server permits deletion per ACLs/schema, send an appropriate LDAP Modify rather than saving an empty string and hoping the server interprets it as "absent".

Example removing the **entire `mail` attribute** from an entry:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public class PersonMailWriter {

    private final LdapTemplate ldap;

    public PersonMailWriter(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void removeMailAttribute(Name personRelativeDn) {
        ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("mail")
        );

        ldap.modifyAttributes(
            personRelativeDn,
            new ModificationItem[] { remove }
        );
    }
}
```

**Note LDAP Modify semantics:**

- `REMOVE_ATTRIBUTE` with `BasicAttribute("mail")` **and no specific value** deletes the **entire attribute**.
- `REMOVE_ATTRIBUTE` with `BasicAttribute("member", someDn)` removes **one specific value** from a multi-valued `member` attribute (when present), leaving other values intact.
- `REPLACE_ATTRIBUTE` with value `""` is a different operation: it requests setting an empty value, which the server may reject due to syntax/schema.
- If `mail` is already absent, a delete request may return LDAP result code `16 – noSuchAttribute`. An "ensure absent" API may handle that per policy, but never swallow all errors and treat them as success.
- If the attribute is mandatory per schema, deleting it will be rejected with `65 – objectClassViolation`.

### 14.1. Never Use `null` in a DTO as an Automatic Delete Trigger

A PATCH API has three cases to distinguish:

```json
{}
```

```json
{"mail": null}
```

```json
{"mail": ""}
```

These are **three distinct payloads**:

| Request | Possible API contract choice | LDAP operation if choice is confirmed |
|---|---|---|
| `mail` key omitted | Do not change email | Send no LDAP Modify for `mail`. |
| `mail` key is `null` | Request deleting the mail attribute | `REMOVE_ATTRIBUTE` with no value, when valid. |
| `mail` key is `""` | Reject as invalid email, or treat as delete **only if the API explicitly specifies it** | Never guess implicitly. |
| `mail` key has valid value | Set new email | `REPLACE_ATTRIBUTE` with validated value. |

Choosing what `null` means is an **API design decision**, not a universal JSON/PATCH rule. If you use a Java DTO containing only `String mail`, you lose the distinction between "key omitted" and "key set to null". Use an explicit state wrapper or field-presence check to preserve all three cases.

### 14.2. Example Request Handling with Jackson `JsonNode`

In a Spring Boot application using Jackson, a handler can separate semantics before calling repositories/`LdapTemplate`:

```java
import com.fasterxml.jackson.databind.JsonNode;

public class MailPatchInterpreter {

    public enum Action { NO_CHANGE, REMOVE, SET }

    public record Decision(Action action, String newMail) {}

    public Decision interpret(JsonNode body) {
        if (!body.has("mail")) {
            return new Decision(Action.NO_CHANGE, null);
        }

        JsonNode mailNode = body.get("mail");
        if (mailNode.isNull()) {
            return new Decision(Action.REMOVE, null);
        }

        if (!mailNode.isTextual()) {
            throw new IllegalArgumentException(
                "mail must be a string or null"
            );
        }

        String value = mailNode.asText();
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "mail must not be blank"
            );
        }

        // Production email validation should be stricter than this example.
        return new Decision(Action.SET, value);
    }
}
```

This is an **intent-classification** example, not a complete controller, and it does not replace email validation or authorization checks. The write layer chooses REMOVE/REPLACE based on `Decision` and only modifies verified DNs.

## 15. Comparing Client Observation with Server Conditions

Sometimes learners try to find "entries without mail" by loading all `PersonEntry` objects and filtering in Java:

```java
people.stream()
    .filter(p -> p.getMail() == null)
    .toList();
```

This can process **already-loaded Java data**, but is not equivalent to the LDAP filter `(!(mail=*))` because:

1. `getMail() == null` may stem from projection, ACLs, or mapping rather than server-side absence.
2. `people` may have been truncated by limits or may not cover the full search base.
3. LDAP queries evaluate filters using matching rules and access policies that differ from Java logic.
4. Loading everything and filtering client-side wastes bandwidth and memory on large directories.
5. Replicas and caches can cause Java to observe data from a different point in time than the write server.

When you want to find absent attributes in LDAP, use a **server-side filter** with explicit scope, permissions, and returned attributes.

## 16. Safe Searching: Never Build Filters by String Concatenation

A security bug often accompanying null/empty handling is concatenating search values directly:

```java
// UNSAFE if userInput comes from a request:
String unsafe = "(mail=" + userInput + ")";
```

When input contains `*`, `(`, `)`, backslashes, or NUL bytes, the filter string can change meaning or break syntax.

For example:

- Input `"*"` becomes `(mail=*)`: **presence**, not equality with the `*` character.
- Input `"lan*"` becomes `(mail=lan*)`: **substring**, not a literal value containing `*`.
- Empty input `""` becomes `(mail=)`: **empty equality**, not absence.

### 16.1. Using Query Builder to Pass Values

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery exactMail = query()
    .base("ou=people")
    .where("mail").is(userInput);
```

The builder encodes the value for an equality filter, protecting special characters per the API. It does **not** automatically turn empty input into an absent-attribute query. The application must still decide upfront whether empty input is permitted.

### 16.2. Filter Format with Parameter Binding

```java
LdapQuery q = query()
    .base("ou=people")
    .filter(
        "(&(objectClass=inetOrgPerson)(mail={0}))",
        userInput
    );
```

Parameters are encoded properly by Spring LDAP for LDAP filters. Never replace `{0}` with manual string concatenation.

Meanwhile, the absence filter:

```java
LdapQuery missing = query()
    .base("ou=people")
    .filter("(&(objectClass=inetOrgPerson)(!(mail=*)))");
```

is a **static filter** taking no user input, so it can be written explicitly. Use an allowlisted server-side enum/state when clients need to pick `PRESENT` or `ABSENT`, instead of letting clients send raw LDAP filters.

### 16.3. Distinguish Filter Escaping from DN Escaping

LDAP filter syntax (RFC 4515) differs from DN syntax (RFC 4514). If an API receives an employee ID for lookup, use `LdapNameBuilder` to construct DNs and the query builder to encode assertion values; a single escape function cannot substitute for both.

## 17. Diagnostic Table for Wrong Absent-Attribute Results

| Symptom | Likely Cause | Where to Investigate |
|---|---|---|
| `(mail=)` fails to find Minh | Minh **has no** `mail`; filter is empty equality | Use `(!(mail=*))` for absence. |
| `(mail=*)` returns Lan/Hoa but mapper sees `attrs.get("mail")==null` | Query only requested `uid`/`cn` | Add `mail` to attributes to return; check ACLs. |
| Query `(!(mail=*))` misses expected people | Wrong base, scope, extra conditions, or ACLs | Check search base, objectClass, filter, and permissions. |
| Writing `mail:` in LDIF is rejected | Schema or server forbids empty values | Use **genuine absence** for testing; do not force empty values. |
| Java `mail.isEmpty()` throws NullPointerException | Java field `mail=null` | Check `null` first; distinguish unreturned attribute from absence. |
| Java `mail.isBlank()` returns true for whitespace | String contains whitespace, not 0 characters | Validate business input and check LDAP matching rules. |
| Empty PATCH wipes email | DTO loses distinction between omitted key and null key | Use explicit patch state before sending LDAP Modify. |
| Deleting email returns `noSuchAttribute` | Attribute already absent or attempting to remove nonexistent value | Treat "already absent" as success only if the contract allows it. |
| Deleting email returns `objectClassViolation` | Attribute is mandatory per schema | Do not delete; align business rules/schema with permissions. |
| Cannot read email even though it exists | ACL hides attribute or client hits wrong node | Check bind identity, endpoint, and attribute selection. |
| Search is too slow | Broad base, deep scope, missing index, client-side filtering | Narrow base/scope, use server-side filters, inspect indexes. |

### 17.1. Error Signals That Must Not Be Conflated

- `NameNotFoundException` / LDAP `32`: **DN/base does not exist**, not absent mail.
- `NoSuchAttributeException` / LDAP `16`: Modify/attribute operation could not find the attribute/value in context.
- `SchemaViolationException` / LDAP `65`: operation violates schema.
- `NoPermissionException` / LDAP `50`: insufficient permissions.
- `CommunicationException` or TLS errors: request may never have been executed by the server.
- `AuthenticationException` / LDAP `49`: bind account credentials rejected.

A search returning zero results and a search throwing an exception are two different situations; never report "no email" when the system cannot reach LDAP.

## 18. Unit Testing: `null` and Zero-Length in JNDI

Mapper unit tests should cover **an attribute missing from `Attributes`** and **an attribute object with zero values**. The tests below use JUnit 5 and `BasicAttributes`; they do not prove the server can store empty values.

```java
import static org.assertj.core.api.Assertions.assertThat;

import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;

class MailObservationMapperTest {

    private final MailObservationMapper mapper =
        new MailObservationMapper();

    @Test
    void missingAttributeIsNotReturned() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "minh");

        MailObservation result =
            mapper.mapFromAttributes(attrs);

        assertThat(result.uid()).isEqualTo("minh");
        assertThat(result.attributeReturned()).isFalse();
        assertThat(result.values()).isEmpty();
    }

    @Test
    void emptyAttributeObjectIsDifferentFromMissingObject()
            throws Exception {

        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "test");
        attrs.put(new BasicAttribute("mail")); // No value.

        MailObservation result =
            mapper.mapFromAttributes(attrs);

        assertThat(result.attributeReturned()).isTrue();
        assertThat(result.values()).isEmpty();
    }

    @Test
    void emptyStringValueIsStillOneValueInJndiBuffer()
            throws Exception {

        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "test");
        attrs.put("mail", "");

        MailObservation result =
            mapper.mapFromAttributes(attrs);

        assertThat(result.attributeReturned()).isTrue();
        assertThat(result.values()).containsExactly("");
    }
}
```

**Meaning of the three tests:**

1. `attrs.get("mail") == null`: no attribute object exists in the returned data.
2. `new BasicAttribute("mail")`: the attribute object exists in Java, but holds **0 values**.
3. `attrs.put("mail", "")`: the attribute object holds **1 value of length 0**.

These are three **in-memory JNDI** data structures, not three states guaranteed to exist on an LDAP directory. To know what the server accepts, run integration tests against a real LDAP server and schema.

## 19. Integration Testing: Presence/Absence Searches on a Directory

### 19.1. Setup

Start an isolated LDAP server (embedded/container), load the fixture from section 6, and connect with a test account granted read access to entries and `mail` under `ou=people`. In Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

The `ldap-test` profile must point to the test directory. Never use a production directory to experiment with empty values or ACLs.

### 19.2. Integration Tests Separating Both Sets

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("ldap-test")
class MailPresenceIntegrationTest {

    @Autowired
    private LdapTemplate ldap;

    private List<String> uids(LdapQuery q) {
        return ldap.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }

    @Test
    void presentFilterFindsOnlyPeopleWithMail() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .where("objectClass").is("inetOrgPerson")
            .and("mail").isPresent();

        assertThat(uids(q))
            .containsExactlyInAnyOrder("lan", "hoa");
    }

    @Test
    void notPresentFilterFindsOnlyPeopleWithoutMail() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .filter("(&(objectClass=inetOrgPerson)(!(mail=*)))");

        assertThat(uids(q))
            .containsExactly("minh");
    }
}
```

Use `containsExactlyInAnyOrder` when order is not guaranteed. When a test expects a single result, `containsExactly` is appropriate. These results hold only when fixtures, schema, ACLs, base DN, and actual data are controlled.

### 19.3. Projection Test: `mail` Exists Yet Is Not Returned

Another essential test verifies **attribute projection**:

```java
@Test
void notRequestedAttributeDoesNotAppearInReturnedAttributes() {
    LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid") // Do not request mail.
        .where("uid").is("lan");

    List<Boolean> returnedMail = ldap.search(
        q,
        (AttributesMapper<Boolean>) attrs ->
            attrs.get("mail") != null
    );

    assertThat(returnedMail).containsExactly(false);
}
```

Here the filter selects Lan, the directory stores `mail`, yet the mapper **does not see `mail`** due to projection. This directly demonstrates that `attrs.get("mail") == null` is not equivalent to "attribute does not exist".

Place this test in the same integration class, reusing the `ldap` bean and `AttributesMapper` import.

### 19.4. Zero-Length Value Tests Must Be Isolated

If you want to test storing a real empty value:

1. Pick an attribute and syntax for which the target server **permits** 0-character values.
2. Create a separate test entry and try LDAP Add/Modify with a 0-length value.
3. If the server rejects it, record the result code/schema—**do not alter your presence/absence fixture to force it**.
4. If the server accepts it, search with `(attr=*)`, `(attr=)`, and read the value back to observe matching behavior.
5. Check ACLs and how the client/JNDI represents the result; do not assume all servers behave identically.

**Do not combine zero-length tests with basic absence tests**, since zero-length support depends on server and schema specifics. The Java unit tests in section 18 do not replace this step.

### 19.5. Testing with Restricted ACLs

Use a service account allowed to read `uid` but forbidden from reading `mail`, then run:

- A search not requesting `mail` and reading only `uid`.
- A search requesting both `uid` and `mail`.
- Presence and NOT presence filters.

Record the exact server outcomes; distinguish between **matched by filter**, **entry returned**, **attribute returned**, and **permission error**. Never assume every directory applies ACLs identically to presence filters.

## 20. Using `ldapsearch` for Independent Verification

When `ldapsearch` is available in your test environment, you can cross-check filters outside the Java application.

Example connecting over LDAPS to a hypothetical server:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-reader,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'ou=people,dc=example,dc=org' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(mail=*))' \
  dn uid mail
```

To find entries **without mail**:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-reader,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'ou=people,dc=example,dc=org' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(!(mail=*)))' \
  dn uid
```

The `-W` flag prompts for the password interactively so it does not end up in shell history. Hostnames, ports, and DNs are **illustrative**, not real systems.

Notes:

- The client must be configured to **trust the CA and verify the TLS server** properly; never disable certificate validation for convenience.
- If CLI and Spring return different results, compare **the exact same endpoint, bind identity, base/scope/filter, attribute selection, and data snapshot**.
- If LDAP uses replicas, querying two different nodes can return different results due to replication lag.
- Never use the CLI to bypass access controls; testers should only use authorized accounts.

## 21. Common Misconceptions

**"`(mail=)` means mail does not exist."** False. That is an equality assertion with a 0-length value; for absence, use `(!(mail=*))`.

**"`(mail=*)` only finds non-empty mail."** Inaccurate. It checks **presence**, not a Java `String.isEmpty()` rule. Whether an empty value can exist depends on the schema.

**"LDAP forbids all empty strings."** False as a blanket statement across all syntaxes. RFC 4517 forbids zero-length Directory Strings, but defines IA5 String differently.

**"`attrs.get("mail")==null` proves mail is absent."** False. The query might not have requested `mail`, or ACLs might hide it.

**"Reading an entity with `mail=null` means the user definitely has no email."** Insufficient. You must check the source, projection, ACLs, and directory state.

**"A `BasicAttribute` with no value proves LDAP stores empty attributes."** False. An in-memory JNDI object does not guarantee valid server storage state.

**"To delete email, set `""` and save."** Do not assume this. For optional attributes, use Modify to remove the attribute per business contract and schema.

**"A PATCH body omitting `mail` and one with `mail=null` are identical."** Not necessarily; if a DTO collapses the distinction, you risk unintended deletions.

**"A negated filter always returns all remaining entries."** Not unconditionally, due to LDAP `Undefined` logic, ACLs, base/scope, and result limits.

**"Having `*` in a filter is still safe."** Not with string-concatenated user input; use query builders or parameter encoding to prevent LDAP injection.

## 22. Practice Exercises

### Exercise 1 – Classify Filters

Using the three fixture entries Lan, Minh, and Hoa, predict the results of:

1. `(mail=*)`
2. `(!(mail=*))`
3. `(mail=)`
4. `(&(objectClass=inetOrgPerson)(!(mail=*)))`

Explain why item 3 has no fixed result without knowing the server's schema/matching rules and zero-length data.

### Exercise 2 – Distinguish `null`, Empty, and Blank

Given:

```java
String a = null;
String b = "";
String c = "  ";
```

List the valid results of `isEmpty()` and `isBlank()` with `null` guards. Then explain why these three states cannot be mapped directly to "LDAP attribute absent/present" without knowing how the mapper and query work.

### Exercise 3 – Write `LdapQueryBuilder` Queries

Write two queries under base `ou=people`, scope `SUBTREE`, for `inetOrgPerson`:

- People who have `telephoneNumber`.
- People who do not have `telephoneNumber`.

Avoid mixing `where(...)` with `filter(...)` on the same builder. Verify results on a fixture containing one person with a phone number and one without.

### Exercise 4 – Projection and ACLs

A query uses filter `(mail=*)` but `attributes("uid")`. After searching, the mapper sees `attrs.get("mail") == null`. Why should you not report "profile has no mail"? How can you verify whether ACLs and attribute selection are configured properly?

### Exercise 5 – Delete an Optional Attribute

Write a `ModificationItem` that deletes the **entire** `mail` attribute. Compare it with `REPLACE_ATTRIBUTE("mail", "")` and `REMOVE_ATTRIBUTE("member", someDn)`. Note the errors that can occur if the attribute is already absent or required by the schema.

### Exercise 6 – Secure the Filter

An API receives `email` from a user. If the input is `"*"`, `"a*"`, or an empty string, what happens with string concatenation `"(mail=" + email + ")"`? Rewrite it using `where("mail").is(email)` with input validation, and design a test confirming literal wildcards are encoded.

### Exercise 7 – Design Tri-State PATCH

A user profile PATCH API can receive the `mail` key omitted, set to `null`, or set to a valid string. Define an intent enum `NO_CHANGE`, `REMOVE`, `SET`. Write a request-to-LDAP mapper to prevent an omitted field from turning into a deletion.

### Exercise 8 – Evaluate Zero-Length on a Real Server

Pick a directory and an attribute with clear syntax rules. Test whether the server accepts a 0-character value, whether it returns it in `SearchResult`, and how `(attr=*)`/`(attr=)` behave. Document the directory version, schema, bind identity, ACLs, and results instead of extrapolating from JNDI unit tests.

## 23. Checklist Before Using Filters in Production

| Checklist Question | Correct Standard |
|---|---|
| Do you want "has attribute" or "value equals X"? | Use presence or equality accordingly. |
| Do you want "lacks attribute"? | Use `(!(attr=*))`, never `(attr=)`. |
| Do you need zero-length value support? | Verify syntax, matching rule, and server behavior. |
| Are whitespace strings confused with empty strings? | Define validation and normalization rules. |
| Are search base and scope sufficient? | Do not miss relevant OUs or naming contexts. |
| Does the filter combine the right objectClass? | Target only the intended business entry type. |
| Is user input properly encoded? | Use builders/parameter binding; never concatenate raw filters. |
| Is the attribute requested in return attributes? | Check `attributes(...)`/`SearchControls`. |
| Does the bind account have sufficient permissions? | ACLs allow searching/reading the necessary attributes. |
| Does the Java mapper handle `null` and zero values? | Never dereference a missing `Attribute`. |
| Does the PATCH API distinguish omitted/null/empty? | Never delete or write empty values accidentally. |
| Have tests run against a real directory? | Fixtures and test accounts verify presence/absence. |
| Have replicas/caches been accounted for? | Do not draw conclusions from stale data. |
| Are exceptions handled separately from empty results? | Never turn LDAP errors into "missing email". |

## 24. Conclusion and References

**Absent attributes** and **empty values** differ across LDAP, Java, and business APIs. `(mail=*)` is a **presence filter**, `(!(mail=*))` is a **negated presence filter**, and `(mail=)` is an **equality assertion with a 0-length value**, not an equivalent of `IS NULL`. Whether a zero-length value is valid or matchable depends on the schema, matching rule, and server.

In Spring Data LDAP, use `LdapQueryBuilder` and `LdapTemplate` to filter on the server while handling `Attributes` and ODM mappings carefully: a `null` field on the client can result from projection or ACLs rather than genuine absence. For deleting optional attributes, design explicit LDAP Modify operations instead of writing `""` out of habit. Running integration tests against an isolated directory is the surest way to validate behavior in your target environment.

Official references for cross-checking:

- [RFC 4515 – LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4511 – LDAP Protocol, filter three-valued logic](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4517 – LDAP Syntaxes: Directory String and IA5 String](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4519 – LDAP Schema for User Applications, mail attribute](https://www.rfc-editor.org/rfc/rfc4519)
- [Spring LDAP – Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP – LdapQueryBuilder API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/)
