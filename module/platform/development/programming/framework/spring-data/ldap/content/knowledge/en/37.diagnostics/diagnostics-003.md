# Duplicated Base in DN, Wrong RDN, or Improper Escaping

## 1. Objectives and Diagnostic Scenarios

In **Spring Data LDAP**, an entry is identified by a **distinguished name (DN)** rather than an auto-incrementing numeric key as in many relational tables. A DN represents the path in the LDAP tree; each **relative distinguished name (RDN)** component describes one level of that path. Spring LDAP classes such as `ContextSource`, `LdapTemplate`, Object-Directory Mapping (ODM), and `LdapRepository` reduce JNDI boilerplate, but they cannot guess an incorrectly constructed DN.

Three common error categories are:

1. **Duplicated base DN**: the connection configuration already sets `dc=example,dc=org`, yet application code passes that full base again, causing the system to search the wrong branch.
2. **Wrong RDN**: missing `uid=...`, reversed component order, using `cn` instead of `uid`, or specifying an incorrect `@DnAttribute` index.
3. **Improper escaping**: building DNs via string concatenation with values containing commas, plus signs, backslashes, or special whitespace; sometimes also confusing DN escaping with LDAP search filter escaping.

An error may surface as `NameNotFoundException`, `InvalidNameException`, `NameAlreadyBoundException`, a schema error, or simply return an empty list. Distinguish between **target location**, **DN syntax**, and **search criteria** before modifying code.

### Sample Data Used Throughout

```text
dc=example,dc=org                            (base DN)
└── ou=people                                (branch containing users)
    ├── uid=linh                             (user entry)
    ├── uid=an
    └── uid=nguyen.tran

Linh's full DN:
uid=linh,ou=people,dc=example,dc=org

DN relative to base dc=example,dc=org:
uid=linh,ou=people

RDN of Linh's entry itself:
uid=linh
```

The `uid=linh` entry can use the `objectClass` values `top`, `person`, `organizationalPerson`, and `inetOrgPerson`, along with attributes such as `uid`, `cn`, `sn`, and `mail`. RDNs and attributes must match the directory schema; operation success also depends on bind permissions, ACLs, and the entry actually existing.

## 2. Understanding DN Structure Before Fixing Errors

LDAP DNs follow a hierarchical syntax; when written as a string, the **most specific entry is on the left** and the root is on the right:

```text
uid=linh,ou=people,dc=example,dc=org
└──────┘ └───────┘ └────────────────┘
  RDN     closest      base/root
  entry   parent
```

| Term | Example | Meaning |
| --- | --- | --- |
| Full DN | `uid=linh,ou=people,dc=example,dc=org` | Entry name referenced from the directory root. |
| Connection base DN | `dc=example,dc=org` | Root used for relative operations in `ContextSource`. |
| Relative DN | `uid=linh,ou=people` | Remaining path once the connection base is configured. |
| Entry RDN | `uid=linh` | Identifying component closest to the entry. |
| Parent DN | `ou=people,dc=example,dc=org` | Immediate parent entry. |
| Search base | `ou=people` | Starting point for a search, usually relative to the `ContextSource` base. |
| LDAP filter | `(uid=linh)` | Search condition; **not a DN**. |

Never split a DN on commas using `split(",")`. A valid RDN value may contain an escaped comma, such as `cn=Doe\, Jane,ou=people,dc=example,dc=org`; naive string splitting breaks one RDN into two invalid parts.

### 2.1. RDN Indexing Order in JNDI

`javax.naming.ldap.LdapName` represents a DN as a `Name` indexed internally from the least specific component to the most specific component. Given:

```text
uid=linh,ou=people,dc=example,dc=org
```

`getRdn(0)` is `dc=org`, while `getRdn(name.size() - 1)` is `uid=linh`. Do not assume the leftmost RDN in the string corresponds to `getRdn(0)` in JNDI.

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName name = new LdapName(
    "uid=linh,ou=people,dc=example,dc=org"
);

Rdn rootMost = name.getRdn(0);                 // dc=org
Rdn leafMost = name.getRdn(name.size() - 1);  // uid=linh
System.out.println(leafMost.getType());       // uid
System.out.println(leafMost.getValue());      // linh
```

For DNs with multi-valued RDNs like `cn=Linh+uid=linh,...`, a single `Rdn` can contain **multiple attribute types/values**; an unescaped `+` must not be treated as part of the `cn` value.

## 3. Error 1: Duplicated Base DN

### 3.1. How the Error Occurs

Spring Boot configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Once `ContextSource` has `base=dc=example,dc=org`, DNs in standard `LdapTemplate` operations are interpreted **relative to this base**. Correct example:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

ldapTemplate.lookupContext(relativeDn);
```

This DN represents `uid=linh,ou=people`; combined with the `ContextSource` base, it points to the full entry `uid=linh,ou=people,dc=example,dc=org`.

The following code commonly fails:

```java
// WRONG if ldapTemplate uses a ContextSource with base=dc=example,dc=org:
ldapTemplate.lookupContext(
    "uid=linh,ou=people,dc=example,dc=org"
);
```

When the base is appended a second time, the server receives a request targeting the equivalent of:

```text
uid=linh,ou=people,dc=example,dc=org,dc=example,dc=org
                                     ^^^^^^^^^^^^^^^^^^
                                     duplicated base
```

Because no entry resides at that branch, the outcome is usually `NameNotFoundException` or an empty search, depending on the operation and provider behavior. **Do not fix this by creating a duplicate branch**; identify which layer appended the base.

### 3.2. Three Places That Commonly Append the Base Accidentally

| Config/Code Location | Problematic Example | Correct Usage When Connection Base Is `dc=example,dc=org` |
| --- | --- | --- |
| `spring.ldap.base` | Correctly `dc=example,dc=org`, but caller passes full DN. | Caller passes `uid=linh,ou=people`. |
| `@Entry(base = ...)` in ODM | `@Entry(base="ou=people,dc=example,dc=org")`. | `@Entry(base="ou=people")`. |
| `LdapQueryBuilder.base(...)` | `query().base("ou=people,dc=example,dc=org")`. | `query().base("ou=people")`. |
| `LdapNameBuilder` in service | `newInstance("dc=example,dc=org").add("ou","people")...` passed directly to `LdapTemplate`. | `newInstance("ou=people").add("uid", uid)`. |

Spring LDAP documentation includes examples building a **full DN** with `LdapNameBuilder.newInstance(BASE_DN)`. Those examples apply when the application **needs a full DN value** (such as the `member` attribute of a group), or when `ContextSource` has no base configured. Do not pass a full DN directly into `LdapTemplate` calls in an application that already configures a base DN.

### 3.3. When Is a Full DN Required?

Some LDAP attributes store **DNs as data**, such as `member` in `groupOfNames`. In that case, the attribute value must be a full DN per the schema/directory requirements:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

// Used for lookup operations (relative to ContextSource base):
Name lookupDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

// Used as the VALUE of the member attribute (full DN):
Name memberDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "linh")
    .build();
```

Clearly distinguish **a DN used as an operation target argument** from **a DN stored as an attribute value**. The right choice depends on the API method and the contract required by the server/attribute.

### 3.4. Converting a Full DN to a Relative DN with Validation

If you receive a full DN from another system, parse and verify the root before stripping the base:

```java
import javax.naming.InvalidNameException;
import javax.naming.Name;
import javax.naming.ldap.LdapName;

public final class LdapDnNormalizer {
    private LdapDnNormalizer() {}

    public static Name relativeTo(String fullDn, String baseDn)
            throws InvalidNameException {
        LdapName full = new LdapName(fullDn);
        LdapName base = new LdapName(baseDn);

        // LdapName indexes components starting from the root (right side of string).
        if (!full.startsWith(base)) {
            throw new IllegalArgumentException(
                "DN is outside the configured base");
        }
        return full.getSuffix(base.size());
    }
}
```

Example:

```text
fullDn = uid=linh,ou=people,dc=example,dc=org
baseDn = dc=example,dc=org
result = uid=linh,ou=people
```

This approach avoids stripping text via `fullDn.replace(baseDn, "")`, which can delete the wrong occurrence, leave dangling commas, or mishandle escaped characters. **Important:** reject DNs outside the allowed base; never extract an ambiguous suffix and send it to the directory.

## 4. Error 2: Wrong RDN Type or Order

### 4.1. An RDN Is an Identifying Component, Not an Arbitrary Label

Suppose the real entry has DN:

```text
uid=linh,ou=people,dc=example,dc=org
```

The following DNs may be **syntactically valid** yet point to a **different entry**:

| Constructed DN | Problem |
| --- | --- |
| `cn=Linh Nguyen,ou=people,dc=example,dc=org` | Uses `cn` as RDN while the existing entry is named by `uid`. |
| `ou=people,uid=linh,dc=example,dc=org` | Swaps parent and child order; different tree structure. |
| `uid=linh,ou=groups,dc=example,dc=org` | Right RDN but wrong branch. |
| `uid=linh,dc=example,dc=org` | Missing the containing OU. |
| `uid=LINH,ou=people,dc=example,dc=org` | May be treated as equivalent or distinct depending on attribute/server matching rules; do not assume. |

None of these can be fixed by "more escaping" because many DNs in the table are already syntactically valid. You must verify **the real entry DN, schema, and naming convention**.

### 4.2. Building RDNs with a Structured API

Spring LDAP's `LdapNameBuilder` prepends each new component to the **left side of the string representation**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "linh")
    .build();

// uid=linh,ou=people,dc=example,dc=org
System.out.println(dn);
```

If written in reverse order:

```java
// WRONG OU/UID order for this user example:
Name wrong = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("uid", "linh")
    .add("ou", "people")
    .build();
// Result: ou=people,uid=linh,dc=example,dc=org
```

Therefore, start from the root, add each OU from outer to inner, and add the entry RDN last. When calling `LdapTemplate` with a configured base, start from the relative OU and add the leaf RDN without repeating `dc=...`.

### 4.3. RDN Names Must Match the Schema and Data

A user entry with object classes `person` and `inetOrgPerson` may contain `uid`, `cn`, `sn`, and `mail`. However:

- `cn` is a display name and is **not automatically** the RDN; if an entry was created under `uid=...`, looking up `cn=...` will not point to the same entry.
- The attribute used in the RDN must be consistent with the entry, syntax, and schema; the server may return `namingViolation`, `constraintViolation`, or another error if the name is invalid.
- Do not update `uid` as a regular field if `uid` is part of the DN. Changing an RDN requires a **Modify DN / rename** operation, which can affect DNs referenced by groups or other systems.
- Do not blindly swap `cn` to `uid` when a lookup fails: verify the naming convention of the actual directory.

### 4.4. Wrong Index in ODM `@DnAttribute`

Spring LDAP ODM can use `@Entry` and `@DnAttribute` to compute the DN from entity fields:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public DirectoryPerson() {}
    // Getters/setters for fields should be added in a real project.
}
```

When `@Entry(base="ou=people")` and there is only one dynamic RDN component `uid=...`, `index=0` is the appropriate position in the DN computed from `@DnAttribute` fields.

For a deeper DN:

```text
uid=linh,ou=engineering,dc=example,dc=org
```

the `@DnAttribute(index=...)` ordering of **computed components** must go from root to leaf. Following the Spring LDAP ODM convention, `ou` is at `index=0` and `uid` is at `index=1`:

```java
@DnAttribute(value = "ou", index = 0)
private String department;

@DnAttribute(value = "uid", index = 1)
private String uid;
```

This is a **different illustration** from the `@Entry(base="ou=people")` entity above: for `department` to be a dynamic component, the entity's base must not already include `ou=engineering`. Do not put the same OU in `@Entry.base` and also compute it via `@DnAttribute`.

When debugging ODM, inspect `@Entry.base`, every `@DnAttribute`, field values at `save()` time, the DN in `@Id`, and the real entry structure. Only edit annotations once you have pinpointed the exact failing layer.

## 5. Error 3: Unescaped or Improperly Escaped DNs

### 5.1. DN Escaping Syntax per RFC 4514

An RDN value may contain characters with syntactic meaning in a DN string. For instance, display name `Doe, Jane` contains a comma, so the following DN string is **incorrect for a single `cn` RDN**:

```text
cn=Doe, Jane,ou=people,dc=example,dc=org
```

It may be parsed into invalid components. A valid DN string is:

```text
cn=Doe\, Jane,ou=people,dc=example,dc=org
```

Characters requiring attention in RDN values per RFC 4514:

| Input | Meaning/Condition | Illustrative Representation |
| --- | --- | --- |
| Comma `,` | Separates RDNs. | `cn=Doe\, Jane` |
| Plus sign `+` | Separates multiple attributes in a single RDN. | `cn=R\+D` |
| Backslash `\` | Escape character. | `cn=A\\B` |
| Double quote `"` | Character requiring escaping in values. | `cn=He said \"Hi\"` |
| Semicolon `;`, `<`, `>` | Syntactic characters requiring escaping. | `cn=A\;B` |
| **Leading** space in value | Must be escaped. | `cn=\ Linh` |
| **Trailing** space in value | Must be escaped. | `cn=Linh\ ` |
| **Leading** `#` in value | Must be escaped to avoid hexstring interpretation. | `cn=\#Admin` |
| NUL character | Must be safely hex-escaped. | `\00` |

Not every character in this table must be escaped in **every position**: for example, `#` in the middle of a value generally does not require escaping. An `=` inside a value may be escaped; using a DN builder library avoids having to memorize every detailed rule.

### 5.2. Distinguishing DN Escaping from Java String Escaping

In an **actual DN string**, a single backslash `\` before a comma represents a literal comma inside the value. However, in **Java source code**, `\` is also the Java string escape character, so you must write two backslashes:

```java
import javax.naming.ldap.LdapName;

// Java source contains two backslashes \\ to produce one \ in the DN string.
LdapName dn = new LdapName(
    "cn=Doe\\, Jane,ou=people,dc=example,dc=org"
);

System.out.println(dn.getRdn(dn.size() - 1).getValue());
// Doe, Jane
```

Putting `"cn=Doe\, Jane,..."` directly in a Java String will not compile because `\,` is not a valid Java escape sequence. Conversely, inserting backslashes into a **raw value** and then passing it to a DN escaping method risks **double escaping** and changing the actual value.

### 5.3. Using LdapNameBuilder Instead of String Concatenation

`LdapNameBuilder.add(String, Object)` accepts an **attribute name and a raw value**; the builder produces a valid RDN representation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String rawCn = "Doe, Jane";
Name safe = LdapNameBuilder.newInstance("ou=people")
    .add("cn", rawCn)
    .build();

System.out.println(safe);
// cn=Doe\, Jane,ou=people
```

Another example worth verifying:

```java
String rawUid = "a+b";
Name safeUid = LdapNameBuilder.newInstance("ou=people")
    .add("uid", rawUid)
    .build();

// RDN has one uid attribute with value "a+b",
// not an RDN with two attributes joined by +.
```

Do not turn `rawCn` into `"Doe\\, Jane"` **before** passing it to `add("cn", rawCn)`. The `value` argument must be the real unescaped value; the builder is responsible for encoding.

### 5.4. When to Use LdapName vs. Rdn.escapeValue?

If you receive a **valid, fully structured DN string** from a trusted source, use `new LdapName(dnText)` to parse and validate its syntax. If you have a **raw field value** such as a UID or user name, use `LdapNameBuilder.add("uid", value)` to build the proper component.

JNDI also offers `javax.naming.ldap.Rdn.escapeValue(Object value)` when you need to escape **a single RDN value**. However, **never** use it to escape an **entire DN**, because doing so escapes the RDN-separating commas and changes the meaning.

```java
import javax.naming.ldap.Rdn;

String safeValue = Rdn.escapeValue("Doe, Jane");
// Can be used to construct ONE RDN component; this example
// illustrates the semantics, while LdapNameBuilder is preferable.
System.out.println("cn=" + safeValue);
```

### 5.5. Avoiding Double Escaping

Comparison:

```text
Actual raw input value:      Doe, Jane
Valid DN string form:        cn=Doe\, Jane
Pre-escaped input value:     Doe\, Jane
If builder escapes again:    cn=Doe\\\, Jane  (different value)
```

Core rule: **raw data goes into builders**, while **encoded DN strings go into parsers**. Never alternate encoding/decoding with manual `replace()` calls.

## 6. Distinguishing DN Escaping from LDAP Filter Escaping

DNs follow **RFC 4514**, whereas search filters follow **RFC 4515**. These are two separate grammars.

| Scenario | API to Use | Example |
| --- | --- | --- |
| Build entry name for `lookup`/`bind` | `LdapNameBuilder` or `LdapName`. | `uid=linh,ou=people` |
| Search entries matching criteria | `LdapQueryBuilder` or parameterized filter. | `(uid=linh)` |
| Assign DN to group `member` attribute | Full DN matching the group schema. | `uid=linh,ou=people,dc=example,dc=org` |

Example input `a*b`:

- In a **DN**, `*` does not act as a search wildcard and can be represented as an ordinary RDN value.
- In an **LDAP filter**, an unescaped `*` acts as a wildcard; to match the literal value `a*b`, it must be encoded using filter escaping rules, e.g., `(uid=a\2ab)`.

Example with Spring LDAP:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

// DN used for lookup (raw value):
Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", userInput)
    .build();

// Filter used for search (raw value):
var ldapQuery = query()
    .base("ou=people")
    .where("uid").is(userInput);
```

`LdapQueryBuilder` handles filter parameter escaping. Never write:

```java
// Unsafe: *, (, ), \ in input can alter filter semantics.
String unsafeFilter = "(uid=" + userInput + ")";

// Also wrong: passing an entire DN or filter through the same
// hand-rolled replace("\\", "\\\\") helper.
```

In particular, Spring Data LDAP `@Query` annotations and dynamic query expressions must use the binding/escaping mechanisms supported by the framework. Never interpolate untrusted input into filter syntax, attribute names, or `search base`.

## 7. Symptom-Based Diagnostics

| Symptom | Common Causes | How to Verify |
| --- | --- | --- |
| `NameNotFoundException` when calling `lookup` on a known DN | Duplicated base, wrong OU, DN does not exist, or entry was renamed/moved. | Compare the call's relative DN with the full DN verified via `ldapsearch`. |
| `NameNotFoundException` during `search` | Search base actually does not exist. | Check `spring.ldap.base` and `LdapQueryBuilder.base(...)`. |
| `InvalidNameException` | Invalid DN syntax, escaping error, or malformed RDN structure. | Parse with `new LdapName(...)` or inspect `LdapNameBuilder`. |
| `NameAlreadyBoundException` on create | Target DN already exists. | Lookup exact DN; distinguish genuine duplicate from reading the wrong base. |
| `SchemaViolationException` / `InvalidAttributeValueException` | Missing RDN/attribute or incompatible `objectClass`/schema. | Compare `uid`, `cn`, `sn` against actual entry and schema. |
| `NoPermissionException` | Bind account lacks read/write rights on that branch. | Check ACLs; do not assume the DN is wrong. |
| Search returns `[]` while lookup fails | Filter mismatch, different search base, or lookup targets non-existent DN. | Cross-check using identical DN info and `ldapsearch`. |
| Changing UID causes entry to "disappear" | UID is part of the RDN and old DN is no longer valid. | Inspect rename/Modify DN operation and post-update DN. |
| Record has `cn` but lookup by `uid` fails | Entry uses `cn` as RDN or lacks expected branch in DN. | Search the real entry to read its server-side DN. |
| DN with comma in name causes error | Manual string concatenation missing escaping. | Use a builder and inspect `getRdn(...).getValue()`. |

Note the difference:

```text
lookup("uid=missing,ou=people")             -> may throw NameNotFoundException
search(base="ou=people", filter="(uid=x)")   -> may return an empty list
search(base="ou=missing", filter="(uid=x)")  -> may throw NameNotFoundException
```

By default, `LdapTemplate` treats a **non-existent search base** as an error. Configuring it to ignore `NameNotFoundException` during search can mask DN misconfigurations; do not enable that just to make result tables look clean.

## 8. Step-by-Step Verification from Server to Application

When a DN is wrong, the goal is to find **the real name stored on the server** and compare it with **the name the application is requesting**.

### Step 1 — Confirm the Entry Exists

On a test LDAP server or with a permitted read account, use `ldapsearch`:

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=service-reader,ou=system,dc=example,dc=org" -W \
  -b "dc=example,dc=org" \
  "(uid=linh)" dn uid cn sn objectClass
```

The first thing to read in the output is the `dn: ...` line returned by the directory. If no entry is returned, check filter, scope, ACLs, and seed data; do not jump to concluding that the code is duplicating the base.

To verify a specific known DN:

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=service-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn sn
```

This command uses a **full DN** because `ldapsearch -b` sets the search base directly on the LDAP server; it **differs** from `LdapTemplate.lookup`, which already applies the `ContextSource` base. Use `-W` to enter the password securely rather than putting it directly on the command line.

### Step 2 — Check the Effective Base Configuration

Distinguish configuration sources:

```yaml
# Correct configuration for the example:
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
```

Also check profiles/environment variables that might override `spring.ldap.base`, manually created `ContextSource` beans, or environments with **multiple directories** and separate `LdapTemplate` instances. If the connection uses an empty base or a different root, the DNs you pass must change accordingly.

### Step 3 — Write Down 3 DN Values

Before editing code, write down:

```text
1. ContextSource base:            dc=example,dc=org
2. DN passed to LdapTemplate:     uid=linh,ou=people
3. Expected full DN:              uid=linh,ou=people,dc=example,dc=org
```

If value (2) also contains `dc=example,dc=org`, you have found a duplicated-base candidate. If (2) says `cn=...` instead of `uid=...`, check the RDN. If (2) contains a comma inside a raw value, check escaping.

### Step 4 — Compare DNs with a Parser Instead of Raw Text

```java
import javax.naming.ldap.LdapName;

LdapName expected = new LdapName(
    "uid=linh,ou=people,dc=example,dc=org"
);
LdapName actual = new LdapName(
    actualFullDnFromTrustedDiagnostics
);

if (!expected.equals(actual)) {
    // Inspect parsed RDN structures.
    // Do not log PII or full DNs to public logs.
}
```

`LdapName.equals` compares according to the JNDI contract and naming rules, avoiding false mismatches caused by formatting differences in escaping. However, an LDAP server may apply specific matching rules or aliases; Java-side comparison **does not replace** a lookup against the real directory.

### Step 5 — Inspect Specific Spring LDAP and JNDI Exceptions

Spring LDAP translates checked `javax.naming.NamingException` errors from JNDI into runtime exceptions under `org.springframework.ldap`. Example:

```java
try {
    ldapTemplate.lookupContext(relativeDn);
} catch (org.springframework.ldap.NameNotFoundException ex) {
    // Check relative/base DN and whether the entry exists.
    throw ex;
} catch (org.springframework.ldap.InvalidNameException ex) {
    // Check syntax, RDN, and escaping.
    throw ex;
}
```

Do not mistakenly import `javax.naming.NameNotFoundException` when catching exceptions around `LdapTemplate`. Inspect `cause` to identify the underlying exception; for schema errors, check `objectClass` and required attributes. Do not turn a missing search base error into "user not found" when it is a configuration error.

### Step 6 — Re-Verify with the Smallest Possible Operation

After fixing:

1. Try looking up an **existing** DN, reading only a few non-sensitive attributes.
2. Try searching the exact OU with a safe filter and confirm results appear.
3. If write access is available, try `bind`/`save` on a **test** entry with a dedicated UID and check the resulting DN.
4. Only test `rename`/`delete` on a test directory, because DN changes can affect group memberships or downstream sync systems.

## 9. Safe Spring LDAP Service Example with Relative DNs

Assuming the connection base is already `dc=example,dc=org`:

```java
package com.example.identity;

import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String commonName(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        DirContextOperations entry = ldapTemplate.lookupContext(dn);
        return entry.getStringAttribute("cn");
    }
}
```

This code does not concatenate `"uid=" + uid`, so it handles special RDN characters according to data semantics. This method performs a **lookup by DN**; if the entry does not exist, it does not return an empty list and instead throws `NameNotFoundException`. For applications that need to find users by `sn` or `mail`, use `LdapQueryBuilder` or a derived repository query instead of guessing a DN.

### Equivalent Spring Data LDAP Repository

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

Here `DirectoryPerson` must be a valid ODM entity like the `@Entry` example in section 4. `findByUid` searches by the `uid` **attribute**, unlike `findById(Name dn)` which takes a DN. When investigating why `findByUid` returns empty, inspect `@Entry.base`, `objectClass`, and attribute mappings—not just the RDN.

## 10. Integration Tests: Catching Bad Bases and Escaping Errors

Unit tests for DN parsing catch bugs before connecting to a server; integration tests need a real test LDAP directory to verify mapping and lookup.

### 10.1. Java 17 Unit Test — Verifying DNs

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class LdapDnTest {

    @Test
    void buildsCorrectRelativeDn() throws Exception {
        Name built = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "linh")
            .build();

        assertEquals(new LdapName("uid=linh,ou=people"), built);
    }

    @Test
    void escapesCommaAsPartOfRdnValue() throws Exception {
        Name built = LdapNameBuilder.newInstance("ou=people")
            .add("cn", "Doe, Jane")
            .build();

        assertEquals(
            new LdapName("cn=Doe\\, Jane,ou=people"), built
        );
        assertEquals(
            "Doe, Jane",
            ((LdapName) built).getRdn(built.size() - 1).getValue()
        );
    }

    @Test
    void recognizesBaseAndExtractsRelativeDn() throws Exception {
        Name relative = LdapDnNormalizer.relativeTo(
            "uid=linh,ou=people,dc=example,dc=org",
            "dc=example,dc=org"
        );
        assertEquals(new LdapName("uid=linh,ou=people"), relative);
    }

    @Test
    void recognizesDuplicatedBaseAsDifferentName() throws Exception {
        LdapName expected = new LdapName(
            "uid=linh,ou=people,dc=example,dc=org"
        );
        LdapName duplicate = new LdapName(
            "uid=linh,ou=people,dc=example,dc=org,dc=example,dc=org"
        );
        assertTrue(!expected.equals(duplicate));
    }
}
```

This illustrates code for a project containing JUnit 5 and Spring LDAP. `LdapDnNormalizer` is the class from section 3.4. These tests **do not prove an entry exists on the LDAP server**, but they verify that builders, structure, and escaping work properly before sending requests.

### 10.2. Test Matrix on an LDAP Server

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| Valid relative DN lookup | `ContextSource.base=dc=example,dc=org`, `uid=linh` exists. | Reads `cn` via DN `uid=linh,ou=people`. |
| Passing full DN to a base-configured context | Intentionally append `dc=example,dc=org`. | Fails or hits wrong location; never accepted as valid relative DN. |
| Wrong RDN type | Lookup `cn=Linh Nguyen,ou=people` instead of `uid=linh,...`. | Does not resolve to entry `uid=linh`. |
| Wrong RDN order | Pass `ou=people,uid=linh`. | Does not access the same DN as the canonical entry. |
| Value containing comma | Create/test entry via builder from `"Doe, Jane"`. | Reads back literal `Doe, Jane` without splitting the RDN. |
| Value with `+` or `\` | Pass raw value to builder. | Does not treat `+` as an AVA separator; data is preserved accurately. |
| Filter containing `*` | Search using `LdapQueryBuilder`. | Asterisk is matched as a literal value, not silently treated as a wildcard. |
| Non-existent search base | Query under non-existent OU. | Surface base error rather than turning it into an empty list. |
| ODM `@Entry.base` duplicates base | Use misconfigured mapping in isolated test project. | Detects malformed DN, fixes mapping, and re-tests. |
| Account lacks permissions | Read-only bind user or no ACL on branch. | Distinguishes permission errors from DN syntax errors. |

Do not run create/delete/rename scenarios against a production directory. Use a test LDAP server with proper OUs, schema, and ACLs; verify actual DNs with `ldapsearch` after each operation.

## 11. Quick Diagnostic Checklist

Before changing code, answer in order:

- [ ] What are `spring.ldap.base` or `ContextSource.setBase` actually set to?
- [ ] Is the DN passed to `LdapTemplate` **relative** or **full**?
- [ ] Does `@Entry.base` duplicate the `ContextSource` root?
- [ ] Is `LdapQueryBuilder.base(...)` or the search base targeting the right OU?
- [ ] Does the real DN returned by `ldapsearch` use `uid`, `cn`, or another RDN type?
- [ ] Are `LdapNameBuilder.add(...)` calls in root → leaf order?
- [ ] If using ODM, are `@DnAttribute(index=...)` values aligned with dynamic components and is `@Id` of type `Name`?
- [ ] Are inputs passed **raw** into builders or already pre-escaped once?
- [ ] Are **DN** escaping and **filter** escaping being mixed up?
- [ ] Are "DN lookup missing" and "search with 0 results" being confused?
- [ ] Does the error originate from `org.springframework.ldap`, JNDI, or server schema/ACLs?
- [ ] Do you have an integration test proving actual DNs/attributes against a directory?

## 12. Practice Exercises

1. With base `dc=example,dc=org`, identify the relative DN and full DN to look up `uid=an` under `ou=people`. Write `LdapNameBuilder` snippets for both purposes.
2. A service passes `uid=an,ou=people,dc=example,dc=org` into `ldapTemplate.lookupContext(...)` while `ContextSource` already sets base `dc=example,dc=org`. Identify the cause and rewrite the call correctly.
3. Given DN `cn=Doe\, Jane,ou=people,dc=example,dc=org`, analyze the number of RDNs, the leaf RDN name/value, and why `split(",")` is wrong.
4. Compare `uid=a+b` as a **raw value** with the DN string `uid=a\+b,ou=people`. Why does `uid=a+b,ou=people` have a different meaning?
5. Describe the difference between `(uid=a*b)` and `(uid=a\2ab)` in an LDAP filter; use `LdapQueryBuilder` to match a literal `*` character in data.
6. Design an ODM entity for a DN of the form `uid=linh,ou=engineering,dc=example,dc=org` with `ou` and `uid` as dynamic components. Show the `@DnAttribute` index ordering and how to set `@Entry.base`.
7. Write an integration test reading the same entry via `LdapRepository.findByUid` and `LdapTemplate.lookupContext`. If one succeeds while the other fails, which parameters do you inspect first?
8. A system uses a group's `member` attribute to hold user DNs. Explain why the `member` attribute needs a full DN while `LdapTemplate.lookupContext` usually needs a relative DN.

## 13. References

- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, base LDAP path, and using relative DNs.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): building DNs with `LdapNameBuilder`, searching, lookups, and escaping.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@DnAttribute`, and DN calculation when creating/updating entities.
- [Spring LDAP API — LdapNameBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): adding RDNs, ordering, and value types.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookup`, `search`, and handling `NameNotFoundException`.
- [Java SE 17 — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html) and [Rdn](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html): DN/RDN representation and parsing/escaping APIs.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and escaping under the LDAP protocol.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP search filter escaping rules.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify DN operations, result codes, and LDAP naming.
