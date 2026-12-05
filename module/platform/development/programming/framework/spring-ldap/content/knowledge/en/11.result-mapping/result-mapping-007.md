# Handling Missing and Multivalued Attributes When Mapping Spring LDAP Results

## 1. Why Can Mapping Still Fail Even When an Entry Is Found?

Suppose a **Spring LDAP** application finds an account in the LDAP directory but returns HTTP 500 when converting the result into a Java object:

```java
String email = attributes.get("mail").get().toString();
```

This snippet makes two unsafe assumptions. First, that the entry **has the `mail` attribute** and the bind account is permitted to see it. Second, that reading one value with `get()` is sufficient. For optional or **multivalued** attributes, these two assumptions easily lead to incomplete data or runtime errors.

In LDAP, an entry can have:

- Attributes **required by the schema** yet not returned to the client due to read permissions or returning-attribute selection.
- **Optional** attributes not yet populated, such as `mail` on some users.
- Attributes with **multiple values**, such as `telephoneNumber` or `description`.
- Server-managed operational attributes, such as `createTimestamp`, which often must be requested explicitly to be visible.
- Attributes with **binary** values; they cannot blindly be converted to strings via `toString()`.

This lesson belongs to the **Result Mapping** chapter in the **Spring LDAP** module. It focuses on reading `Attributes`, `Attribute`, and `NamingEnumeration` properly in `LdapTemplate`; choosing policies for missing values; converting multivalued attributes into collections; using `ContextMapper` when the DN is needed; and testing directory access over TLS with least privilege.

**After this lesson, you will be able to:** distinguish missing attributes from a search with zero entries; understand when `Attribute.getAll()` is needed instead of `get()`; implement a mapper tolerant of optional data without swallowing missing-required-data errors; and test value sets independently of return order.

## 2. Structure of an LDAP Search Result

With test data:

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
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
description: active
description: engineering
```

Another entry might have only:

```ldif
dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
```

Bob **lacks `mail` and `telephoneNumber`**, yet is still a valid entry under the standard `inetOrgPerson` schema. `cn` and `sn` are mandatory attributes inherited from `person`; that still does not guarantee every client can see them in every query.

Result flow:

```text
LDAP server
   |
   +-- Entry / DN
   |      +-- objectClass: multiple values
   |      +-- cn: one or more values depending on entry/schema
   |      +-- mail: may be absent
   |      +-- telephoneNumber: may have multiple values
   |
   v
LDAP Search result
   |
   +-- Attributes (set of returned Attribute objects)
   |      |
   |      +-- Attribute.getID()
   |      +-- Attribute.size()
   |      +-- Attribute.get()
   |      +-- Attribute.getAll()
   |
   v
AttributesMapper / ContextMapper
   |
   v
DTO / domain model / API response
```

### 2.1. `Attributes` Differs from `Attribute`

| JNDI Type | Represents | Common Methods |
| --- | --- | --- |
| `javax.naming.directory.Attributes` | Returned attribute set of a single entry | `get("mail")`, `getAll()` |
| `javax.naming.directory.Attribute` | One attribute type that may hold multiple values | `getID()`, `size()`, `get()`, `getAll()` |
| `javax.naming.NamingEnumeration` | Collection of elements iterated from JNDI | `hasMore()`, `next()`, `close()` |

When using `AttributesMapper<T>`, the mapper receives each entry's `Attributes`. When using `ContextMapper<T>` with `DirContextOperations`, the mapper can additionally retrieve the DN and use attribute access methods provided by the context object.

### 2.2. One Entry Does Not Mean One Value per Attribute

In LDAP, an attribute type name can have **zero or more values** in the data visible to the application. The schema may constrain certain attribute types as `SINGLE-VALUE`. However, a Java field of type `String` does not impose a single-value constraint on the LDAP server.

Even if the application expects `uid` to have exactly one value, that may be an **additional business rule** rather than a condition guaranteed by every LDAP schema. The mapper must decide how to handle zero or multiple values.

## 3. "Missing Attribute" Has Multiple Different Causes

Consider:

```java
Attribute mail = attributes.get("mail");
if (mail == null) {
    // mail attribute was not received in the result set.
}
```

Receiving `null` here proves only that **the returned `Attributes` object has no attribute ID `mail`**. It does *not* tell you with certainty why.

| Cause | Example | How to Investigate |
| --- | --- | --- |
| Entry genuinely lacks the optional attribute | Bob has no `mail` populated | Inspect the entry/data source using an authorized account |
| Query did not request the attribute | Query selected only `uid` and `cn` | Inspect `attributes(...)` and `SearchControls` |
| Account lacks read permission for the attribute | ACL hides `mail` | Cross-check with a test account holding valid permissions |
| Attribute is operational | `createTimestamp` may not return by default | Request it explicitly if supported by the server |
| Data lies outside base/scope | Entry is in a nested OU; query uses one-level | Fix base/scope; this is a *missing entry* issue, not just missing attribute |
| Entry does not match filter | `uid=bob` when searching `uid=alice` | Distinguish an empty search result from a missing attribute |

Therefore, when a mapper receives `mail == null`, **never assert "the user has no email"** if the query might not have requested the attribute or might be subject to ACLs. An honest API response reflects *what was observed*, without inferring unverified causes.

### 3.1. Three Application Policies for Missing Attributes

Each attribute needs a **data contract**:

1. **Optional:** `mail` is not required for the use case; map to `null`, `Optional.empty()` at the appropriate layer, or an empty collection when the DTO defines a list.
2. **Required for business processing:** if `uid` or `cn` is not returned, the mapper can **raise a data/authorization error** instead of fabricating a dummy value.
3. **Display-only:** a placeholder string like "Not provided" can be applied at the **UI layer**, but never write placeholders back to LDAP or treat them as real identity data.

**Avoid** mechanically returning `""` for every missing attribute. Doing so blurs "does not exist", "not allowed to view", and "omitted from returning attributes".

## 4. Common Mapping Bugs and Fixes

### 4.1. Calling `get()` on `null`

**Unsafe:**

```java
String mail = attributes.get("mail").get().toString();
```

If `get("mail")` returns `null`, the code can throw a `NullPointerException`. Furthermore, for an `Attribute` with zero values in a manually constructed JNDI object, calling `get()` is also unsafe to assume.

**Check before reading:**

```java
Attribute mail = attributes.get("mail");
String email = mail == null || mail.size() == 0
        ? null
        : String.valueOf(mail.get());
```

This snippet fits only if **the application accepts taking a single value**. If `mail` validly has multiple values and business logic needs all of them, use `getAll()`.

### 4.2. `get()` Does Not Return All Values

**Risks losing data:**

```java
String phone = String.valueOf(
        attributes.get("telephoneNumber").get()
);
```

If there are two phone numbers, this code retrieves **only one number**, not the complete list. LDAP does not guarantee business-meaningful ordering for multivalued attribute values; never treat the "first number" as primary unless schema or organizational rules explicitly define selection.

### 4.3. Do Not Assume Every Value Is a `String`

JNDI may return `String` values or binary data (such as `byte[]`), depending on the attribute type and provider. For binary attributes, `String.valueOf(byteArray)` produces useless output.

Determine the type from the **schema** and how the provider returns data. The mapper below is designed specifically for **text attributes**; if it encounters a non-string value, it fails explicitly instead of silently turning binary values into text.

## 5. Writing a Reusable Helper to Read All Text Values

A single helper lets mappers handle `null`, multiple values, and the `NamingEnumeration` lifecycle consistently.

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class LdapTextValues {
    private LdapTextValues() {
    }

    public static List<String> all(Attributes attributes, String name)
            throws NamingException {

        Attribute attribute = attributes.get(name);
        if (attribute == null || attribute.size() == 0) {
            return List.of();
        }

        List<String> values = new ArrayList<>();
        NamingEnumeration<?> enumeration = attribute.getAll();

        try {
            while (enumeration.hasMore()) {
                Object value = enumeration.next();

                if (!(value instanceof String)) {
                    throw new IllegalArgumentException(
                            "Expected text LDAP attribute: " + name
                    );
                }

                values.add((String) value);
            }
        } finally {
            enumeration.close();
        }

        return List.copyOf(values);
    }

    public static String oneOrNull(Attributes attributes, String name)
            throws NamingException {
        List<String> values = all(attributes, name);

        if (values.isEmpty()) {
            return null;
        }
        if (values.size() != 1) {
            throw new IllegalStateException(
                    "Expected at most one value for: " + name
            );
        }

        return values.get(0);
    }

    public static String exactlyOne(Attributes attributes, String name)
            throws NamingException {
        List<String> values = all(attributes, name);

        if (values.size() != 1) {
            throw new IllegalStateException(
                    "Expected exactly one value for: " + name
            );
        }

        return values.get(0);
    }
}
```

**Purpose of each method:**

- `all(...)` returns a **non-null list**. An attribute absent or empty in the read object is represented as `List.of()`.
- `oneOrNull(...)` fits optional attributes when **the business contract allows at most one value**.
- `exactlyOne(...)` fits **required values expected by the application to be single-valued**. If missing or more than one value is present, it throws a clear error.

**Single-value constraints in the helper are application policies**, not claims that those attribute types are always `SINGLE-VALUE` in the LDAP schema. If the schema permits multiple values, call `exactlyOne` only when business logic truly demands exactly one.

### 5.1. Why Close NamingEnumeration?

`Attribute.getAll()` returns a `NamingEnumeration<?>`. This is a JNDI API with a `close()` method; using `try/finally` releases resources even if a value has the wrong type or iteration throws an exception.

In `AttributesMapper`, you do **not** manually close the context managed by `LdapTemplate`; however, enumerations you open yourself inside helpers should be closed per the JNDI contract.

### 5.2. Does a Multivalued List Have an Order?

An LDAP multivalued attribute is in principle an **unordered set of values without business order**. The `List<String>` in the helper preserves the iteration order returned by the provider, which **does not mean the first element is primary** or that this order stays stable across queries.

When comparing contents of a multivalued attribute, compare **value sets**. If a UI API needs stable ordering, the application can sort a copy according to product rules while recognizing that this is **display order**, not server-defined order.

## 6. Mapping an Entry to a Full DTO with LdapTemplate

The example DTO uses `String` for UID (the application requires one value) and `List<String>` for attributes that may be multivalued or absent. A Java 17 example:

```java
import java.util.List;

public record DirectoryPerson(
        String uid,
        List<String> commonNames,
        List<String> emails,
        List<String> phoneNumbers) {
}
```

The repository uses `LdapQueryBuilder` to select the fields the mapper needs to read:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class DirectoryPersonRepository {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findPeople() {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<DirectoryPerson>) attributes -> {
                    String uid = LdapTextValues.exactlyOne(
                            attributes, "uid");

                    List<String> names = LdapTextValues.all(
                            attributes, "cn");

                    if (names.isEmpty()) {
                        throw new IllegalStateException(
                                "No visible cn for required name");
                    }

                    List<String> emails = LdapTextValues.all(
                            attributes, "mail");

                    List<String> phones = LdapTextValues.all(
                            attributes, "telephoneNumber");

                    return new DirectoryPerson(
                            uid, names, emails, phones);
                }
        );
    }
}
```

**Explanation of mapping decisions:**

1. `.attributes("uid", "cn", "mail", "telephoneNumber")` requests the exact attributes used by the mapper. If `mail` were omitted from this list, the mapper would see `null` even though the entry on the server has an email.
2. UID is verified to have exactly one value per **the example's contract**. In real LDAP deployments, define what constitutes a unique application identity before adopting this logic.
3. `cn` is required by the `person` schema, yet if it is not returned, the mapper does not invent a fallback name. It surfaces the error to check returning attributes/ACLs.
4. `mail` and `telephoneNumber` are lists; when unreturned, an empty list avoids NPEs, though it **does not prove no values exist on the server**.
5. `AttributesMapper` maps only one entry at a time and does not dictate how many entries match. `LdapTemplate.search` returns a `List<DirectoryPerson>`, and the search itself may return 0, 1, or many entries.

This example illustrates standard attributes and omits domain validation for phone formats, name lengths, emails, or authorization for displaying personal data. `LdapClient`/ODM layers face equivalent issues if the Java model disagrees with LDAP value cardinality.

## 7. Retrieving the DN Properly and Mapping with ContextMapper

Sometimes an application needs the **entry's DN** to call `lookup`, `modifyAttributes`, or distinguish two users sharing a UID in different OUs. The DN is an entry name, **not a user attribute like `cn` or `uid`**.

With Spring LDAP, `ContextMapper<T>` can access `DirContextOperations`, including both the entry's DN and `Attributes`:

```java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonLocator(String relativeDn, List<String> names) {}

class PersonLocatorRepository {
    private final LdapTemplate template;

    PersonLocatorRepository(LdapTemplate template) {
        this.template = template;
    }

    List<PersonLocator> findLocators(String uid) {
        LdapQuery q = query()
                .base("ou=people")
                .where("uid").is(uid);

        return template.search(q,
                (ContextMapper<PersonLocator>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;

                    return new PersonLocator(
                            entry.getDn().toString(),
                            LdapTextValues.all(
                                    entry.getAttributes(), "cn")
                    );
                });
    }
}
```

`entry.getDn()` returns the DN as provided by Spring LDAP in context. When using `LdapContextSource` with a base, distinguish the **entry's relative DN in context** from its **full DN on the server**; never append or strip the `dc=example,dc=org` suffix twice.

In this example, add `SearchScope.SUBTREE` when searching for a UID across nested child OUs; never rely on defaults when scope is an important business condition.

`AttributesMapper` fits when only attribute data is needed. `ContextMapper` fits when entry/context information such as DN is also needed. Neither mapper replaces schema, ACLs, or proper returning-attribute selection.

## 8. Multivalued Attributes and the Principle of Not Assigning Meaning to Order

A typical case is a user with:

```ldif
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
telephoneNumber: +84 28 5555 6666
```

**Business question:** which one is the "primary phone number"? LDAP **does not answer that automatically** just because `Attribute.get()` returns one of the numbers. If a primary number is needed, the system requires a dedicated schema/attribute, an explicitly defined and agreed-upon priority rule, or an authoritative source specifying preference.

### 8.1. Return a List or a Set?

| Java Model | When Suitable | Notes |
| --- | --- | --- |
| `String` | Business logic requires exactly one value | Must handle 0 or multiple values |
| Nullable `String` / `Optional<String>` | Optional attribute, at most one value per contract | Preserves "not received" state |
| `List<String>` | API must return all values | Do not treat list order as meaningful LDAP order |
| `Set<String>` | Membership semantics, Java-level deduplication | Must define business equality/case folding rules |

LDAP matching rules may normalize comparisons differently from `String.equals`; therefore do not use `HashSet` alone to conclude two LDAP values are always equivalent according to the server. Choosing `Set` is strictly a Java representation decision.

### 8.2. Comparing Results in Tests

**Avoid** asserting on the first or second element as if order were meaningful:

```java
// Error-prone if LDAP value order changes:
assertEquals("+84 28 1111 2222", phones.get(0));
```

**Prefer** comparing sets of values when you only care about the collection of numbers:

```java
import java.util.Set;

assertEquals(
        Set.of("+84 28 1111 2222", "+84 28 3333 4444"),
        Set.copyOf(phones)
);
```

This test example assumes `phones` and `assertEquals` are in scope. If business requirements specify a display order, sort a **copy** after mapping using an explicit rule and assert that order rather than relying on the provider.

## 9. Binary Attributes, Operational Attributes, and Attribute Names with Options

### 9.1. Binary Values Need a Different Mapper

Photo, certificate, or binary attributes may be returned by JNDI as `byte[]`. Never pass them to `LdapTextValues.all` or turn `byte[]` into a `String` with `toString()`. Understand the encoding, size limits, sensitivity characteristics, and how the provider is configured to return binary attributes.

Example of reading a binary value once schema/provider behavior is aligned:

```java
Attribute certificate = attributes.get("userCertificate;binary");

if (certificate != null && certificate.size() > 0) {
    Object value = certificate.get();

    if (value instanceof byte[] bytes) {
        // Process bytes per certificate format supported by the application.
        // Never log sensitive bytes.
    } else {
        throw new IllegalStateException(
                "Unexpected certificate representation");
    }
}
```

Returned attribute names may include **attribute options** (such as `;binary`), and exact behavior depends on the server/provider. Never assume a single ID works across all directories. With JNDI's `BasicAttributes(true)`, attribute names are looked up case-insensitively per the object's configuration; that does not make all options or encodings equivalent.

### 9.2. Operational Attributes Are Typically Not Returned by Default

Operational attributes such as `createTimestamp` or `modifyTimestamp` may need to be requested explicitly:

```java
LdapQuery q = query()
        .base("ou=people")
        .attributes("uid", "cn", "createTimestamp")
        .where("uid").is("alice");
```

Some LDAP servers support selectors like `*` (user attributes) and `+` (operational attributes) in Search attribute lists, though visibility permissions and implementations vary. Request only the exact fields needed; avoid pulling all attributes that may contain sensitive data unnecessarily.

## 10. Data Security, Escaping, and Query Limits

Handling missing/multivalued attributes in the mapper occurs **after** the server executes the query. A defensive mapper does not make an unsafe input query secure automatically.

### 10.1. Minimal ContextSource and Query Configuration

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryConfig {
    @Bean
    LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String dn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(dn);
        source.setPassword(password);
        return source;
    }

    @Bean
    LdapTemplate template(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

```yaml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

The read-only bind account should have access only to the required attributes. Use **LDAPS with certificate and hostname verification**, or StartTLS properly established before sending passwords. `ldap://` alone does not encrypt the connection. Never put passwords in source code or logs.

### 10.2. Dynamic Filters Must Use a Builder

**Avoid:**

```java
String filter = "(uid=" + clientInput + ")";
```

**Prefer:**

```java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail", "telephoneNumber")
        .where("uid").is(clientInput);
```

The builder handles escaping values inside LDAP filters, preventing wildcards and parentheses in input from altering query structure. When building DNs from dynamic data, use `LdapNameBuilder`; DN escaping differs from filter escaping.

For large subtree queries, choose a sufficiently narrow base, selective filters, an explicit returning-attributes list, time/count limits, and paging if supported by the server. Some results may be truncated by limits; in that case the mapper sees **only the entries returned**, and you must not conclude the entire directory was read.

### 10.3. Never Log Entire Attribute Objects

`Attributes` can hold personal data, authentication attributes, or certificates. Never log entire entries or all `Attribute` objects when an error occurs. Log the operation type, log-safe attribute names, LDAP error codes, correlation IDs, and technical details stripped of sensitive data.

## 11. Classifying Errors: A Missing Attribute Is Not Every LDAP Failure

| Scenario | Symptom | Interpretation and Handling |
| --- | --- | --- |
| Valid search matches no entries | Empty `List` | No entries returned; mapper never ran for any entry |
| Entry returned without `mail` | `attributes.get("mail") == null` | Attribute absent from returned set; check returning attributes, ACLs, and data |
| Attribute has multiple values | `size() > 1` | Use `getAll()` if all values are needed |
| Value has unexpected type | Not a `String` | Check schema/provider; use a binary mapper if appropriate |
| Mapper requires single value, server returns many | `IllegalStateException` from app policy | Reconcile model, schema, or business constraint |
| LDAP **32 / noSuchObject** | Base or DN missing/invisible | Verify base DN and permissions |
| LDAP **50 / insufficientAccessRights** | Bind identity lacks permission | Check ACLs; never escalate privileges blindly |
| LDAP **3, 4** | Time/size limit exceeded | Query may have returned incomplete results |
| TLS, bind, or connection error | Infrastructure exception | Never turn into "user not found" |

Spring LDAP translates many JNDI exceptions into the framework's exception hierarchy. Mappers can also throw exceptions from application data contracts. Clearly distinguish **server errors**, **query errors**, and **mapping errors** when propagating to services and APIs.

When a business-required attribute is missing, it is better to fail in a controlled way and add test coverage than to silently invent placeholder data that causes downstream operations to misbehave.

## 12. Unit Testing Missing and Multivalued Attributes

We can test the `LdapTextValues` helper without an LDAP server using JNDI's `BasicAttributes` and `BasicAttribute`.

### 12.1. Absent Attribute Returns Empty List

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class LdapTextValuesTest {

    @Test
    void missingOptionalAttributeIsEmpty() throws Exception {
        Attributes attrs = new BasicAttributes(true);

        assertTrue(LdapTextValues.all(attrs, "mail").isEmpty());
        assertNull(LdapTextValues.oneOrNull(attrs, "mail"));
    }
}
```

`BasicAttributes(true)` creates a case-insensitive attribute set per the JNDI API in tests. This is a Java unit test of helper behavior; it **does not prove** the LDAP server allows reading `mail` or that the schema returns expected data.

### 12.2. Reading the Full Set of Multivalued Values

```java
import java.util.Set;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LdapMultiValueTest {

    @Test
    void readsAllPhoneValuesWithoutDependingOnOrder()
            throws Exception {

        Attributes attrs = new BasicAttributes(true);
        Attribute phones = new BasicAttribute("telephoneNumber");
        phones.add("+84 28 1111 2222");
        phones.add("+84 28 3333 4444");
        attrs.put(phones);

        Set<String> actual = Set.copyOf(
                LdapTextValues.all(attrs, "telephoneNumber"));

        assertEquals(Set.of(
                "+84 28 1111 2222",
                "+84 28 3333 4444"
        ), actual);
    }
}
```

The test compares `Set`s because multivalued LDAP attributes guarantee no business ordering. For data that can contain duplicates or requires matching-rule comparison differing from Java equality, adapt the comparison strategy to the use case.

### 12.3. Testing the Required Single-Value Policy

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class LdapRequiredValueTest {

    @Test
    void rejectsMissingBusinessIdentifier() {
        Attributes attrs = new BasicAttributes(true);

        assertThrows(IllegalStateException.class,
                () -> LdapTextValues.exactlyOne(attrs, "uid"));
    }
}
```

This is an application policy: **a single UID is required**. If the real system permits multiple UIDs on the same entry, define the identity model before applying that helper.

## 13. Integration Testing Against a Real LDAP Server

Mapper unit tests cannot verify schemas, ACLs, operational-attribute read permissions, or how a JNDI provider transforms data. Add integration tests against a **dedicated test** LDAP server, never using real accounts or production data.

### 13.1. Using ldapsearch to Inspect Initial State

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" \
  uid cn sn mail telephoneNumber
```

The `-H`, `-D`, `-W`, `-b`, and `-s` flags specify LDAP URL, bind DN, interactive password prompt, base DN, and scope respectively. The trailing tokens list the returning attributes.

If the application uses `ContextSource` base `dc=example,dc=org`, then `query().base("ou=people")` corresponds to `ldapsearch -b "ou=people,dc=example,dc=org"`.

### 13.2. Test Matrix

| Case | Data / Condition | Expected Mapper Result |
| --- | --- | --- |
| Alice has email + two phone numbers | Multivalued `telephoneNumber` | Returns both numbers, order-independent |
| Bob has no mail | Optional `mail` absent | Empty email list, no NPE |
| Query forgot to select mail | Entry has mail, yet returning attrs omit mail | Mapper sees no mail; test catches query contract mismatch |
| Only `uid` and `cn` requested | Minimal returning attrs | Does not accidentally rely on other attributes |
| No read permission on `mail` | Restrictive ACL | Never infer "has no mail" from mapper output alone |
| Missing UID despite contract requirement | Attribute absent/not returned | Mapper reports data or visibility error |
| Multiple UIDs with single-value contract | Multiple values returned | Mapper reports contract conflict |
| Binary attribute | Provider returns `byte[]` | Not processed via text helper |
| UID inside nested OU | `SUBTREE` search scope | Locates and maps the exact entry |
| Low size/time limit | Query truncated | Do not treat read entries as complete set |
| Invalid TLS/credentials | Server rejects connection/bind | Infrastructure error, not empty list |

Accounts used for ACL testing must be provisioned with appropriate permissions by an administrator; never modify production ACLs to create test cases. Tests that create or modify entries should use dedicated DNs and clean up afterward to avoid collisions during parallel runs.

## 14. Step-by-Step Hands-On Exercise

**Context:** Build a directory lookup endpoint returning `uid`, names, and all phone numbers. Email is optional, and entries may reside across multiple child OUs.

1. Prepare three test entries: Alice with mail and two phone numbers; Bob without mail or phone numbers; Carol with one phone number in the child OU `ou=engineering`.
2. Configure `LdapContextSource` with certificate-verified LDAPS, a valid base DN, and a reader bind DN.
3. Write a query selecting `uid`, `cn`, `mail`, and `telephoneNumber` with `SearchScope.SUBTREE`.
4. Write a helper reading all values of an `Attribute` and closing `NamingEnumeration` in `finally`.
5. Use `AttributesMapper<DirectoryPerson>` to convert results into a DTO holding email/phone lists without assuming the first value is "primary".
6. Try removing `mail` from returning attributes. Observe that the mapper cannot tell whether mail is unpopulated or unrequested; add a test protecting the query configuration.
7. Construct a missing `uid` case in `BasicAttributes` to test the `exactlyOne` policy. There is no need to force a schema-invalid LDAP entry outside tests.
8. Add `ContextMapper` if the API needs to return the DN and verify relative vs. full DNs.
9. Compare phone numbers as value sets without relying on LDAP return order.
10. Test a restricted-read account, an unavailable server, and a limit-exceeded query to verify the app separates ACL/infrastructure failures from absent optional data.

### Self-Check Questions

1. Is `attributes.get("mail") == null` enough to conclude the entry on the server has no `mail`?
2. Why can calling `get()` once lose information on multivalued attributes?
3. When should you return an empty list vs. `null` vs. raising a data error?
4. Why must a text-reading helper not be used directly on `byte[]`?
5. How do `AttributesMapper` and `ContextMapper` differ?
6. Why should you not rely on the first element in `telephoneNumber` as the primary number?
7. Why may operational attributes like `createTimestamp` need special handling in returning attributes?
8. How does an empty search result list differ from an entry whose `mail` is empty or omitted?
9. Why does a mapper passing unit tests not mean LDAP server ACLs have been verified?
10. What measures are needed to avoid exposing sensitive data in results and logs?

## 15. Takeaways

In **Spring LDAP**, mapping an entry requires handling both **unreturned attributes** and **multivalued attributes**. `Attributes.get(name)` can return `null`; however, that alone does not prove the entry lacks the data, since query projection, ACLs, and attribute types also affect results. `Attribute.get()` retrieves only one value, while `getAll()` must be iterated and closed properly to read the full multivalued set. Define clear policies for optional vs. required values, never assume value ordering, and distinguish text from binary data. `AttributesMapper` fits attributes alone; `ContextMapper` is useful when the DN/context is also needed. Combining queries that request the exact attributes needed, verified TLS, least privilege, and both unit and integration tests keeps LDAP result mapping accurate, secure, and maintainable.
