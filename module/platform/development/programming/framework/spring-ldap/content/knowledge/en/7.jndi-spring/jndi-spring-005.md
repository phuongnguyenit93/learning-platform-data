# BaseLdapPathContextSource and Base Path Operations

When connecting to an LDAP directory with **Spring LDAP**, an application must know whether a DN passed to an API is a **full name** or **relative to the base path**. For instance, Linh's entry has DN `uid=linh,ou=people,dc=example,dc=org`. If `LdapContextSource` is already configured with base `dc=example,dc=org`, most operations via `LdapTemplate` use the name `uid=linh,ou=people`. Passing the full DN can cause duplicated base paths, empty results, or writes to the wrong location.

**`BaseLdapPathContextSource`** is a Spring LDAP interface that exposes the active base LDAP path to Java components. In the **JNDI and Spring** chapter of the **SPRING_LDAP** module, this lesson explains the relationship between `ContextSource`, `BaseLdapPathContextSource`, and `LdapTemplate`; demonstrates building and validating structured DNs; walks through searching, looking up, creating, modifying, and deleting entries relative to the base; and highlights key considerations for authentication, TLS, pooling, search limits, and error handling.

## 1. Understanding Base DN, Full DN, and Relative DN

An LDAP directory organizes data as a **Directory Information Tree (DIT)**. Every entry has a **Distinguished Name (DN)** composed of **Relative Distinguished Names (RDNs)**:

~~~text
uid=linh,ou=people,dc=example,dc=org
│        │         └───────────────── Domain components
│        └─────────────────────────── People branch
└──────────────────────────────────── Linh entry's RDN
~~~

If `dc=example,dc=org` is the application's base, we have:

| Concept | Value | Meaning |
| --- | --- | --- |
| Base DN | `dc=example,dc=org` | Naming root used by the context |
| Full DN | `uid=linh,ou=people,dc=example,dc=org` | Complete name in the LDAP tree |
| Base-relative DN | `uid=linh,ou=people` | Name typically passed to `LdapTemplate` |
| Search base | `ou=people` | Starting point for a search, relative to the context's base |
| Entry RDN | `uid=linh` | Component distinguishing the entry from siblings under the same parent |

**An RDN and a relative DN are not the same thing.** `uid=linh` is a single RDN, whereas `uid=linh,ou=people` consists of two RDNs yet is still a DN relative to `dc=example,dc=org`.

~~~mermaid
flowchart TD
    Root["dc=example,dc=org — base"] --> People["ou=people"]
    Root --> Groups["ou=groups"]
    People --> Linh["uid=linh"]
    People --> Mai["uid=mai"]
    Groups --> Editors["cn=editors"]
~~~

If `ContextSource` changes its base to `ou=people,dc=example,dc=org`, the relative name to look up Linh's entry becomes simply `uid=linh`. **Changing the base configuration only changes name resolution; it does not move entries on the server.**

## 2. Relationship Between JNDI and Spring LDAP

**JNDI** (*Java Naming and Directory Interface*) is Java's API for naming and directory services. Spring LDAP provides higher-level utilities on top of JNDI.

| Component | Responsibility |
| --- | --- |
| `javax.naming.directory.DirContext` | JNDI operations: `lookup`, `search`, `bind`, `modifyAttributes`, `unbind` |
| `org.springframework.ldap.core.ContextSource` | Creates/supplies LDAP contexts; configures connection acquisition |
| **`BaseLdapPathContextSource`** | Extends `ContextSource`, exposing base path information |
| `LdapContextSource` | Common implementation accepting URL, base DN, and bind identity |
| `LdapTemplate` | Provides LDAP operations, mappers/callbacks, context management, and JNDI exception translation |
| `LdapClient` | Fluent API in supported Spring LDAP versions |
| LDAP ODM | Maps entries and attributes to Java objects while still relying on LDAP DNs/base |

**`BaseLdapPathContextSource` is an interface**, not an LDAP server or a new search mechanism. Applications use it when they need to inspect the base name configured on `ContextSource`, especially to construct absolute DNs or verify that a full name falls within an allowed branch.

Two key methods:

- **`getBaseLdapName()`** returns the base as a structured LDAP name; ideal for building, appending, and validating RDNs.
- **`getBaseLdapPath()`** returns the base as a string; useful for displaying configuration or interfacing with text-based APIs.

Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

public final class DirectoryBaseInfo {
    private final BaseLdapPathContextSource source;

    public DirectoryBaseInfo(BaseLdapPathContextSource source) {
        this.source = source;
    }

    public Name baseName() {
        return source.getBaseLdapName();
    }

    public String baseAsText() {
        return source.getBaseLdapPath();
    }
}
~~~

When checking DN scope, **do not use `String.endsWith`, `contains`, or `split(",")`**. DNs have specific escaping rules, multi-valued RDNs, and component ordering; always use `Name`/`LdapName` for comparisons.

## 3. Configuring `LdapContextSource` and the Base Path

Example configuration bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    public LdapContextSource ldapContextSource(DirectorySettings settings) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(settings.url());
        source.setBase(settings.base());
        source.setUserDn(settings.bindDn());
        source.setPassword(settings.bindPassword());
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }

    // DirectorySettings must be populated from secure configuration in practice.
    public record DirectorySettings(
            String url, String base, String bindDn, String bindPassword) {}
}
~~~

Example externalized configuration values:

~~~text
url:     ldaps://directory.example.org:636
base:    dc=example,dc=org
bindDn:  cn=app-reader,ou=service,dc=example,dc=org
secret:  loaded from a secret manager or secure environment
~~~

**Distinguish clearly:**

1. **URL** specifies the LDAP endpoint.
2. **Base DN** specifies the context's naming root.
3. **Bind DN** specifies the account identity used to connect; it is not the base and does not automatically grant access to every entry under the base.

This pattern shows configuration data flow. How `DirectorySettings` is created/injected depends on the application's configuration platform; passwords must come from a secure store, never hardcoded. When using LDAPS or StartTLS, verify hostnames and certificates, set sensible timeouts, grant least-privilege account permissions, and configure pooling appropriately for the connection mode.

### 3.1. Consequences of Changing the Base

| Environment | Base DN | Relative DN for Linh's Same Entry |
| --- | --- | --- |
| A | `dc=example,dc=org` | `uid=linh,ou=people` |
| B | `ou=people,dc=example,dc=org` | `uid=linh` |
| C | `dc=another,dc=org` | Linh's entry at `dc=example,dc=org` is outside the base |

If a helper always prepends/appends `ou=people`, it works in A but **duplicates the OU** in B. Therefore, establish clear base conventions and test against each environment's real configuration. Changing the base **does not migrate data** from one branch to another.

## 4. How `LdapTemplate` Interprets Relative Names

Suppose:

~~~text
Source URL:        ldaps://directory.example.org:636
Source base:       dc=example,dc=org
Name passed to API:uid=linh,ou=people
Actual tree DN:    uid=linh,ou=people,dc=example,dc=org
~~~

`LdapTemplate` acquires a context from `ContextSource` and uses names relative to the context's base for standard operations. Logical model:

~~~text
Relative DN + ContextSource base -> Full DN
uid=linh,ou=people + dc=example,dc=org -> uid=linh,ou=people,dc=example,dc=org
~~~

This illustrates name resolution semantics, **not an instruction to concatenate DNs with Java string addition**.

Incorrect example under the configuration above:

~~~java
// Wrong: passes the base into lookup when a relative name is expected.
ldapTemplate.lookup("uid=linh,ou=people,dc=example,dc=org");
~~~

If the base gets applied a second time, the resulting name becomes:

~~~text
uid=linh,ou=people,dc=example,dc=org,dc=example,dc=org
~~~

Correct example:

~~~java
ldapTemplate.lookup("uid=linh,ou=people");
~~~

Some APIs outside `LdapTemplate` may require a **full DN**, such as certain authentication flows or APIs exchanging DNs with external systems. Do not assume one DN style applies universally across every library and operation. Check the naming contract of **the exact API being called**.

### 4.1. Search Base, Scope, and Filter Are Separate Decisions

If `ContextSource` has base `dc=example,dc=org`:

~~~text
Search base:   ou=people
Search scope:  ONELEVEL
Filter:        (&(objectClass=inetOrgPerson)(uid=linh))
Attributes:    cn, mail
~~~

- **Search base `ou=people`** is the starting position within the context.
- **`ONELEVEL`** examines only direct children of `ou=people`; `SUBTREE` traverses the entire subtree.
- **Filter** determines which entries match without altering the base.
- **Requested attributes** specify which data to return without controlling search location.

Never set an overly broad base just to locate a single user. Combining base, scope, filter, and result limits reduces server load and prevents reading data beyond business needs.

## 5. Building Relative and Absolute DNs with `LdapNameBuilder`

In most business APIs, accept an identifier such as `uid` and **construct the DN within the configured branch**. Do not let HTTP clients supply arbitrary full DNs for write/delete operations.

~~~java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeDnFactory {
    private final BaseLdapPathContextSource source;

    public EmployeeDnFactory(BaseLdapPathContextSource source) {
        this.source = source;
    }

    // Convention: source.base = dc=example,dc=org.
    public LdapName relativeDn(String uid) {
        validateUid(uid);
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    // Use when the target API genuinely requires a full DN.
    public LdapName absoluteDn(String uid) {
        validateUid(uid);
        return LdapNameBuilder
                .newInstance(source.getBaseLdapName())
                .add("ou", "people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

With base `dc=example,dc=org`:

~~~text
relativeDn("linh") = uid=linh,ou=people
absoluteDn("linh") = uid=linh,ou=people,dc=example,dc=org
~~~

The regex is an **illustrative application identifier policy**, not a mandatory LDAP constraint. If names may include Unicode or special characters, define appropriate validation. `LdapNameBuilder` constructs structured RDNs and escapes characters according to DN syntax; validation controls which values are business-acceptable.

**Do not mix DN escaping with filter escaping.** For example, `cn=Nguyen\, Linh,ou=people` follows DN rules, whereas `(cn=Nguyen, Linh)` is a filter with different syntax. When querying from input, use `LdapQueryBuilder` or a filter builder instead of string concatenation.


## 6. Search, Lookup, and Entry Operations with Base Path

### 6.1. Searching with a Relative Base

Example looking up employee emails by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findEmails(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> {
                    Attribute mail = attrs.get("mail");
                    return mail == null ? null : (String) mail.get();
                });
    }
}
~~~

With `source.base` set to `dc=example,dc=org`, `.base("ou=people")` selects a search root **relative to the configured base**. `ONELEVEL` scope checks only direct children of `ou=people`; if child OUs exist, evaluate whether `SUBTREE` is needed.

The `.where(...).is(uid)` API treats `uid` as a **filter value** and handles escaping; never concatenate user input into a raw LDAP filter string. In production applications, prefer DTOs over `null` elements in results, limit entry counts, enforce read permissions, and handle network/referral errors.

### 6.2. Lookup by Relative DN

When the DN is known, `lookup` fetches a specific entry:

~~~java
import java.util.Optional;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class EmployeeLookup {
    private final LdapTemplate ldapTemplate;
    private final EmployeeDnFactory names;

    public EmployeeLookup(LdapTemplate ldapTemplate,
                          EmployeeDnFactory names) {
        this.ldapTemplate = ldapTemplate;
        this.names = names;
    }

    public Optional<String> displayName(String uid) {
        try {
            String value = ldapTemplate.lookup(
                    names.relativeDn(uid),
                    (AttributesMapper<String>) attrs -> {
                        var cn = attrs.get("cn");
                        return cn == null ? null : (String) cn.get();
                    });
            return Optional.ofNullable(value);
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        }
    }
}
~~~

This example translates only **entry not found** into `Optional.empty()`. Insufficient permissions, TLS failures, timeouts, bind identity issues, or referrals **do not prove an entry does not exist** and must be handled separately.

### 6.3. `LdapTemplate.bind` Creates an Entry, Not an Authentication Bind

To add a new entry, `LdapTemplate.bind(...)` accepts a relative DN and a schema-compliant set of attributes:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.LdapTemplate;

public final class EmployeeCreator {
    private final LdapTemplate template;
    private final EmployeeDnFactory names;

    public EmployeeCreator(LdapTemplate template, EmployeeDnFactory names) {
        this.template = template;
        this.names = names;
    }

    public void create(String uid, String fullName, String surname) {
        BasicAttributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", fullName);
        attrs.put("sn", surname);

        // Assumes the caller has verified permissions and input values.
        template.bind(names.relativeDn(uid), null, attrs);
    }
}
~~~

This example assumes the parent entry `ou=people` already exists and the server schema supports `inetOrgPerson`. The service account must be permitted by ACLs to create entries in that branch. Before calling, the application should verify caller authorization, input validation, and naming policies. Concurrent requests creating the same DN can collide; **a lookup before bind does not eliminate race conditions**, so server errors must still be handled.

The word **bind** has two commonly confused meanings:

| Usage | Meaning |
| --- | --- |
| `LdapTemplate.bind(name, obj, attrs)` | Creates an entry at the specified DN |
| LDAP authentication bind | Sends identity and credentials for the server to authenticate a user |

Finding an entry via `lookup` also does not mean the user has been authenticated.

### 6.4. Modifications and Deletions Must Enforce Scope

`LdapTemplate.modifyAttributes(...)` and `LdapTemplate.unbind(...)` take names relative to `ContextSource`'s base. Before deleting, verify:

1. The caller is authenticated and authorized to delete employees.
2. The DN is built from `uid` per application rules; clients cannot pick administrative OUs.
3. The target belongs to the permitted branch, depth, and entry type.
4. The LDAP account follows least privilege and ACLs block out-of-scope actions.
5. Business constraints such as approvals, protected accounts, and referential integrity are checked.
6. Errors for missing entry, non-empty parent, permission denied, referrals, and timeouts are categorized properly.

Only after these checks should deletion proceed:

~~~java
// Execute only when authorization and deletion policies are satisfied.
ldapTemplate.unbind(names.relativeDn(uid));
~~~

**Base path is not an ACL.** Setting `source.base` to `dc=example,dc=org` does not stop an overly privileged service account from deleting entries in `ou=groups`. Enforcement must live in application policies and LDAP server permissions.

## 7. Safely Converting a Full DN to a Relative DN

Some integrated systems supply full DNs. To convert one into a relative DN, never strip the suffix using `substring` or `replace`:

~~~java
// Do not use this approach to validate DN boundaries.
String relative = fullDn.replace(",dc=example,dc=org", "");
~~~

DNs support escaping and multi-valued RDNs. Parse into an `LdapName`, compare against `getBaseLdapName()` by **RDN components**, and accept only branches managed by the application.

This example permits only users **directly under `ou=people`**, assuming the configured base is the domain suffix:

~~~java
import javax.naming.InvalidNameException;
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeNameConverter {
    private final BaseLdapPathContextSource source;

    public EmployeeNameConverter(BaseLdapPathContextSource source) {
        this.source = source;
    }

    public LdapName toRelativeEmployeeDn(String fullDnText) {
        final LdapName full;
        try {
            full = new LdapName(fullDnText);
        } catch (InvalidNameException | NullPointerException ex) {
            throw new IllegalArgumentException("Invalid DN syntax", ex);
        }

        Name base = source.getBaseLdapName();
        if (base.size() == 0
                || !full.startsWith(base)
                || full.size() != base.size() + 2) {
            throw new IllegalArgumentException("DN is outside allowed scope");
        }

        Name relative = full.getSuffix(base.size());
        Name people = LdapNameBuilder.newInstance("ou=people").build();
        if (!relative.startsWith(people)) {
            throw new IllegalArgumentException("DN does not belong to ou=people");
        }

        Rdn leaf = full.getRdn(full.size() - 1);
        if (leaf.size() != 1
                || !"uid".equalsIgnoreCase(leaf.getType())
                || leaf.getValue() == null
                || leaf.getValue().toString().isBlank()) {
            throw new IllegalArgumentException("Leaf RDN must be uid");
        }

        return LdapNameBuilder.newInstance(relative).build();
    }
}
~~~

**Why `full.startsWith(base)`?** In `javax.naming.ldap.LdapName`, `Name` components are ordered from **root to leaf**. For DN `uid=linh,ou=people,dc=example,dc=org`, index `0` is `dc=org`. Thus, the base portion at the **end of the text DN** sits at the **beginning of the JNDI component list**.

~~~text
Full:     uid=linh,ou=people,dc=example,dc=org
Base:     dc=example,dc=org
Relative: uid=linh,ou=people
~~~

| Full DN | Outcome |
| --- | --- |
| `uid=linh,ou=people,dc=example,dc=org` | Accepted; returns `uid=linh,ou=people` |
| `uid=linh,ou=admins,dc=example,dc=org` | Rejected due to wrong OU |
| `uid=linh,ou=archive,ou=people,dc=example,dc=org` | Rejected because it is too deep |
| `ou=people,dc=example,dc=org` | Rejected because it is the OU itself |
| `cn=linh,ou=people,dc=example,dc=org` | Rejected due to wrong leaf RDN type |
| `uid=linh,ou=people,dc=other,dc=org` | Rejected because it is outside the base |

The check above assumes **the source base is only the domain suffix**, not `ou=people` itself. It also rejects an empty base to prevent sensitive operations from losing naming boundaries. If your application has a multi-level employee tree or a deeper base, write and test the corresponding policy. **A syntactically valid DN within the branch does not guarantee the entry exists or can be deleted**; additional business checks and ACLs are required.

## 8. Direct JNDI and Base Path Boundaries

Spring LDAP typically uses JNDI underneath. When working directly with `DirContext`, release the context properly:

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;

public final class DirectJndiReader {
    private final ContextSource source;

    public DirectJndiReader(ContextSource source) {
        this.source = source;
    }

    public Attributes read(Name relativeDn) throws NamingException {
        DirContext ctx = source.getReadOnlyContext();
        try {
            return ctx.getAttributes(
                    relativeDn, new String[] {"cn", "mail"});
        } finally {
            ctx.close();
        }
    }
}
~~~

Here the context comes from a source configured with a base, so names passed to the context are interpreted relative to that root. If you create an `InitialDirContext` directly from a different provider URL/configuration, name resolution can behave differently. `LdapTemplate` is usually more convenient because it handles acquiring/closing contexts and translating JNDI errors.

**`getReadOnlyContext()` does not create an immutable read-only ACL on the server**; actual permissions still depend on the bind identity and ACLs. Similarly, `BaseLdapPathContextSource` provides the base for name management rather than replacing authorization.

## 9. Diagnostics, Security, and Testing

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Lookup finds no entry despite valid DN syntax | Full DN duplicated the base, or base is misconfigured | Inspect `getBaseLdapName()` and relative DN |
| Works in environment A, fails in B | Different base configuration; helper adds extra OU | Align base conventions across environments |
| DN containing commas parses wrongly | Manual string concatenation without DN escaping | Use `LdapNameBuilder` |
| Search returns out-of-scope entries | Search base or scope too broad | Check query base, scope, and filter |
| Wrong object deleted | Missing branch validation, overly broad privileges | Build name from uid, enforce ACLs and authorization |
| Search finds user but login fails | Lookup differs from authentication bind | Inspect the authentication bind flow separately |
| TLS/timeout/referral error | Endpoint, certificate, network, or different naming context | Distinguish infrastructure errors from "entry not found" |

With Spring LDAP, combine **LDAPS or StartTLS**, certificate and hostname verification, secret protection, connect/read timeouts, and search limits. Service accounts should have only required permissions; pooling must respect context identities and never mix connections across users. When handling referrals, never blindly forward credentials to untrusted endpoints. APIs like `LdapClient` or LDAP ODM may change how operations are written, but **they do not make base, ACL, or trust-boundary decisions on the application's behalf**.

### 9.1. Testing with Sample Data

Assume `dc=example,dc=org` already exists. Illustrative LDIF data:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
~~~

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| A | Base `dc=example,dc=org`, lookup `uid=linh,ou=people` | Finds the exact entry |
| B | Same base, search `ou=people` with `ONELEVEL` scope | Evaluates only direct child entries |
| C | Base changed to `ou=people,dc=example,dc=org` | Relative name for lookup is `uid=linh` |
| D | Converter receives DN under `ou=admins` | Rejected |
| E | Converter receives DN one level deeper | Rejected |
| F | Create duplicate DN | Server reports conflict, does not overwrite |
| G | Bind account lacks write permission | LDAP server rejects |
| H | TLS endpoint or connection error | Classified as infrastructure error, not missing entry |

You can unit-test `LdapName` construction and comparison without an LDAP server. However, schemas, ACLs, searches, authentication, TLS, and actual create/modify/delete operations must be integration-tested against a real compatible server. Never rely solely on mocks to conclude that permissions are properly restricted; run write/delete tests against isolated test data.

### 9.2. Scenario Exercise

**Scenario:** An HR application runs in two environments: A sets base to `dc=example,dc=org`, while B sets base to `ou=people,dc=example,dc=org`. An API receives `uid=linh` to look up, and also needs to send the full DN to another system.

**Solution approach:** A looks up `uid=linh,ou=people`, while B looks up `uid=linh`. When a full DN is needed, read the base from **the exact `BaseLdapPathContextSource`** and append the required RDNs using `LdapNameBuilder`. Do not hardcode the base, and never let clients supply arbitrary DNs for deletion. DN construction rules must adapt to each environment's actual base.

### 9.3. Self-Check Questions

**Question 1.** Does `BaseLdapPathContextSource` execute LDAP searches on its own?

**Answer:** No. This interface provides contexts and the base path. `LdapTemplate`, `LdapClient`, or JNDI performs the operations.

**Question 2.** Source has base `dc=example,dc=org`; entry has full DN `uid=linh,ou=people,dc=example,dc=org`. Which name is typically passed to `LdapTemplate.lookup`?

**Answer:** `uid=linh,ou=people`.

**Question 3.** Why is `getBaseLdapName()` preferred over `endsWith(getBaseLdapPath())` for branch checking?

**Answer:** `Name`/`LdapName` represents RDNs structurally; structural comparison avoids bugs with escaping and strings that merely contain base-like substrings.

**Question 4.** If the base changes from `dc=example,dc=org` to `ou=people,dc=example,dc=org`, must Linh's relative name change?

**Answer:** Yes. Once the base is `ou=people`, the relative name becomes `uid=linh`.

**Question 5.** Does the base path replace caller authorization checks and server ACLs?

**Answer:** No. The base defines the name-resolution root, while authorization and ACLs determine who can read, create, modify, or delete.

**Question 6.** Is `LdapTemplate.bind(...)` used to authenticate a user's password?

**Answer:** No. That method creates an entry; an authentication bind is a separate authentication mechanism.

**Key Takeaway:** `BaseLdapPathContextSource` exposes **the actual base DN of the connection source**. When calling `LdapTemplate`, pass DNs **relative to that exact base**; build DNs with `LdapNameBuilder`, validate by RDN components, and keep protections such as TLS, ACLs, authorization, and error handling intact.
