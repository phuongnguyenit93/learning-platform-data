# Converting DNs and Attributes in One Clear Layer

## 1. Context and Goal

In an application using **Spring LDAP**, directory data is organized by **Distinguished Name (DN)**, **Relative Distinguished Name (RDN)**, **objectClass**, and **attributes**. For example, an employee entry might live at the DN:

~~~text
uid=lan,ou=people,dc=example,dc=org

objectClass: inetOrgPerson
uid: lan
cn: Nguyễn Lan
sn: Nguyễn
mail: lan@example.org
entryUUID: 7cf6b3cd-7d9e-4ae7-a938-8ed53b0b10d3
~~~

Meanwhile, the application needs concepts such as **DirectoryPerson**, **DirectorySubject**, display name, and email. Classes executing business logic should not have to know **ou=people**, the **cn** attribute name, how to read **javax.naming.directory.Attributes**, or how to build an LDAP filter.

A common design mistake is performing partial conversions in many places: a REST controller concatenates DNs, a service reads **uid**, an ODM mapper handles **cn**, and a separate sync job processes **mail**. When the schema or OU location changes, these mapping rules easily drift out of sync. The solution is to **centralize DN and attribute conversion in a single class (or a small group of cohesive classes) in the LDAP adapter layer**.

This topic belongs to the **Application Design** chapter. The scope is Spring LDAP: you may use **LdapTemplate**, **LdapClient**, or ODM to access the directory; connect via **ContextSource**; and apply TLS, error handling, pooling, and safe testing. Those technologies serve directory reads/writes; the business model should still speak the language of the application.

## 2. Where Does the Conversion Boundary Sit?

~~~mermaid
flowchart LR
    UC["Use case / Domain service"]
    PORT["DirectoryPersonPort\nApplication Java types"]
    ADAPTER["SpringLdapPersonAdapter"]
    MAPPER["LdapPersonMapper\nDN + attributes → Java model"]
    TPL["LdapTemplate / LdapClient"]
    CS["ContextSource + TLS"]
    DIRECTORY[("LDAP directory")]

    UC --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> MAPPER
    ADAPTER --> TPL
    TPL --> CS --> DIRECTORY
~~~

Three responsibilities to distinguish:

| Layer | Responsibility | Data Types It Should See |
| --- | --- | --- |
| Domain / application | Enforce rules and orchestrate use cases | **DirectoryPerson**, **DirectorySubject**, **Optional**, application exceptions |
| LDAP adapter | Build queries, search entries, invoke updates/deletes, control search scope, classify LDAP errors | **LdapTemplate**, **LdapQuery**, **Name**, **ModificationItem** |
| LDAP mapper | Convert **DN + attributes** to internal models; validate required fields; convert multi-valued/binary types | **DirContextOperations**, **Attributes**, application-layer DTOs |

A good design lets you replace **uid** with **sAMAccountName** or switch from OpenLDAP to Active Directory with most changes confined to the adapter/mapper. The application contract should return **DirectorySubject**, not **DirContextOperations**, and must not force use cases to manipulate **Name** directly.

**Note:** centralizing mapping does not mean creating one "super mapper" that reads every schema and every entry type. You can have separate **LdapPersonMapper**, **LdapGroupMapper**, and **LdapOrganizationUnitMapper** classes, each sharing consistent conventions for relative names, nulls, errors, and testing.

## 3. DN, RDN, Search Base, and Base DN

A **DN** identifies an entry's position in the Directory Information Tree (DIT). A DN consists of RDNs from the entry up to the root. For the example:

~~~text
Full DN:       uid=lan,ou=people,dc=example,dc=org
Entry RDN:     uid=lan
Search base:   ou=people
Context base:  dc=example,dc=org
~~~

If **ContextSource** is already configured with **base=dc=example,dc=org**, DNs used in many **LdapTemplate** operations are **relative to the context base**:

~~~text
uid=lan,ou=people
~~~

Do not automatically append **dc=example,dc=org** a second time to a DN that is already context-relative. Similarly, **LdapQueryBuilder.query().base("ou=people")** specifies a search branch relative to the configured base. Actual entry locations, search bases, and returned relative DNs must be verified by integration tests, especially when the application uses multiple **ContextSource** beans.

An application may have multiple directory sources or use an empty context base. Therefore, define clearly at the adapter boundary:

- Which base scope do DNs passed to **LdapTemplate** methods belong to?
- Are DNs received from search results relative names or full DNs?
- When creating entries, how is the new RDN attached to the OU?
- When changing OUs or renaming entries, how are old DN references updated?

**Do not split a DN by commas** to extract an RDN or OU. RDN values can contain escaped commas, equals signs, spaces, and even multi-valued RDNs. Use **javax.naming.Name**, **javax.naming.ldap.LdapName**, **javax.naming.ldap.Rdn**, or **LdapNameBuilder**.

Example of safely building a relative name:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan,project"; // Example with a comma in the value.
Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();

// The uid RDN is properly escaped without creating an unintended LDAP branch.
~~~

When calling **entry.getDn()** on **DirContextOperations**, keep the **Name** object inside the adapter during processing rather than rebuilding the DN from **uid**. An entry might be renamed, moved across OUs, or use an RDN attribute different from the login attribute.

### Is a DN an Immutable Business Identifier?

You should not assume so. Moving OUs and renaming entries change the DN. For data requiring long-term links, prefer a stable identifier provided by the directory, such as **entryUUID** in many OpenLDAP systems or **objectGUID** in Active Directory. Attach a **directory source ID** as well to prevent collisions across sources. Deletions/re-creations or directory migrations can still alter identifiers, so a reconciliation policy is required.

## 4. Attributes Are Not Always Single Strings

The LDAP schema defines an attribute's name, syntax, value cardinality, matching rules, required constraints, and access permissions. In Java, values can surface through **DirContextOperations**, **Attributes/Attribute**, and diverse data types.

| LDAP Data Type | Example | Mapping Rule |
| --- | --- | --- |
| Single string | **uid**, **cn**, **mail** per the chosen schema | Normalize whitespace per business rules; validate required attributes |
| Multi-valued | **member**, **uniqueMember**, sometimes **memberOf** | Read as a collection; do not rely on LDAP return order |
| DN inside an attribute | **member: uid=lan,ou=people,...** | Parse into **LdapName** when structural inspection is needed; never split on commas |
| Binary | **objectGUID**, certificates, photos | Retrieve **byte[]** and encode explicitly; never cast arbitrarily to String |
| Operational attribute | **entryUUID**, **modifyTimestamp** | May need explicit inclusion in the requested attribute list and read permissions |
| Missing attribute | **mail** has no value yet | Distinguish optional absence from invalid data |
| Server-specific attribute names | **uid** vs. **sAMAccountName** | Centralize selection/mapping rules in the adapter |

Do not assume every attribute is single-valued, or that **memberOf** is automatically present on all LDAP servers. Some schemas store group membership on group entries rather than user entries; nested groups require additional queries and explicit policies.

A mapper must be consistent across three cases: **attribute has a value**, **attribute is absent**, and **attribute is present with the wrong type or schema violation**. Do not collapse all of them into an empty string, as that hides data problems.

## 5. Defining the Contract on the Application Side

The illustrative example uses Java 17 and Spring LDAP. Each **public** declaration goes into a separate Java file matching its package.

**DirectorySubject** is a reference key decoupled from the DN:

~~~java
// domain/DirectorySubject.java
package com.example.identity.domain;

import java.util.Objects;

public record DirectorySubject(String sourceId, String objectId) {
    public DirectorySubject {
        Objects.requireNonNull(sourceId);
        Objects.requireNonNull(objectId);
        if (sourceId.isBlank() || objectId.isBlank()) {
            throw new IllegalArgumentException("DirectorySubject is invalid");
        }
    }
}
~~~

**DirectoryPerson** represents the data the application needs:

~~~java
// domain/DirectoryPerson.java
package com.example.identity.domain;

public record DirectoryPerson(
        DirectorySubject subject,
        String login,
        String displayName,
        String email
) {}
~~~

The **port** declares operations without exposing DNs to the application layer:

~~~java
// application/DirectoryPersonPort.java
package com.example.identity.application;

import com.example.identity.domain.DirectoryPerson;
import java.util.Optional;

public interface DirectoryPersonPort {
    Optional<DirectoryPerson> findByLogin(String login);
    void replaceEmail(String login, String email);
}
~~~

The example uses **login** for user-driven lookups, but after locating the entry, the adapter retains the **returned DN** to modify that exact entry. A stricter write API can accept **DirectorySubject** instead of login to reduce the risk of a login being changed or reused between steps.

## 6. A Mapper Dedicated to Converting DNs and Attributes

Assume the directory is OpenLDAP with the **inetOrgPerson** schema, search base **ou=people**, and operational attribute **entryUUID**. We create an infrastructure-internal type **LocatedPerson** that retains **Name** to operate on the entry without exposing it through the port.

~~~java
// infrastructure/ldap/LocatedPerson.java
package com.example.identity.infrastructure.ldap;

import com.example.identity.domain.DirectoryPerson;
import javax.naming.Name;

record LocatedPerson(Name relativeDn, DirectoryPerson person) {}
~~~

The mapper reads attributes, detects missing required fields, and constructs **DirectoryPerson**:

~~~java
// infrastructure/ldap/LdapPersonMapper.java
package com.example.identity.infrastructure.ldap;

import com.example.identity.domain.DirectoryPerson;
import com.example.identity.domain.DirectorySubject;
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.stereotype.Component;

@Component
public final class LdapPersonMapper implements ContextMapper<LocatedPerson> {
    private static final String SOURCE_ID = "corp-openldap";

    @Override
    public LocatedPerson mapFromContext(Object context) {
        DirContextOperations entry = (DirContextOperations) context;

        String uid = required(entry, "uid");
        String entryUuid = required(entry, "entryUUID");
        String displayName = optional(entry, "cn");
        String email = optional(entry, "mail");

        DirectoryPerson person = new DirectoryPerson(
                new DirectorySubject(SOURCE_ID, entryUuid),
                uid, displayName, email);

        Name dn = (Name) entry.getDn().clone();
        return new LocatedPerson(dn, person);
    }

    private static String required(
            DirContextOperations entry, String attributeName) {
        String value = entry.getStringAttribute(attributeName);
        if (value == null || value.isBlank()) {
            throw new InvalidDirectoryEntryException(
                    "Missing required attribute: " + attributeName);
        }
        return value;
    }

    private static String optional(
            DirContextOperations entry, String attributeName) {
        String value = entry.getStringAttribute(attributeName);
        return value == null || value.isBlank() ? null : value;
    }
}
~~~

~~~java
// infrastructure/ldap/InvalidDirectoryEntryException.java
package com.example.identity.infrastructure.ldap;

public final class InvalidDirectoryEntryException
        extends RuntimeException {
    public InvalidDirectoryEntryException(String message) {
        super(message);
    }
}
~~~

Key properties of the mapper:

1. **LDAP names are centralized in one place:** **uid**, **cn**, **mail**, and **entryUUID** are interpreted according to the schema solely inside the adapter and mapper.
2. **Required fields are validated:** never return a user with a blank subject ID just because the directory returned a response missing an attribute.
3. **Optional fields have explicit representation:** for example, returning **null** for an absent displayName/email; you can use a value object or **Optional** at a higher mapping layer if project conventions require it.
4. **Domain identity does not depend on DN:** **Name** stays inside package-private **LocatedPerson**, while **DirectoryPerson** carries only the durable reference key.
5. **No assumptions about ordering or data types:** this string mapper suits single-valued attributes; multi-valued or binary attributes need dedicated mappers.

In production, **SOURCE_ID** should come from configuration identifying **a specific directory**, rather than being hard-coded. When an application reads from multiple directories, each adapter receives its ID from configuration and uses it as the key namespace.

## 7. The Adapter Builds Queries; the Mapper Converts Results

The Spring LDAP adapter receives **LdapTemplate** from the **ContextSource** configuration, uses **LdapQueryBuilder** for lookups, and delegates conversion to **LdapPersonMapper**:

~~~java
// infrastructure/ldap/SpringLdapPersonAdapter.java
package com.example.identity.infrastructure.ldap;

import com.example.identity.application.DirectoryPersonPort;
import com.example.identity.domain.DirectoryPerson;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class SpringLdapPersonAdapter implements DirectoryPersonPort {
    private final LdapTemplate ldap;
    private final LdapPersonMapper mapper;

    public SpringLdapPersonAdapter(
            LdapTemplate ldap, LdapPersonMapper mapper) {
        this.ldap = ldap;
        this.mapper = mapper;
    }

    @Override
    public Optional<DirectoryPerson> findByLogin(String login) {
        return findEntry(login).map(LocatedPerson::person);
    }

    @Override
    public void replaceEmail(String login, String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        // Permission checks for editing email belong to the use case; this layer only writes to LDAP.
        LocatedPerson located = findEntry(login)
                .orElseThrow(() -> new NoSuchElementException(
                        "Account to update not found"));

        ModificationItem[] changes = {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("mail", email))
        };
        ldap.modifyAttributes(located.relativeDn(), changes);
    }

    private Optional<LocatedPerson> findEntry(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("Login must not be blank");
        }
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail", "entryUUID")
                .where("uid").is(login);

        List<LocatedPerson> matches = ldap.search(query, mapper);
        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "Multiple LDAP entries matched the same login");
        }
        return matches.stream().findFirst();
    }
}
~~~

**Data flow** at the boundary:

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant Adapter as SpringLdapPersonAdapter
    participant LDAP as LDAP directory
    participant Mapper as LdapPersonMapper
    App->>Adapter: findByLogin("lan")
    Adapter->>LDAP: search base=ou=people, (uid=lan)
    LDAP-->>Adapter: entry DN + attributes
    Adapter->>Mapper: mapFromContext(entry)
    Mapper-->>Adapter: LocatedPerson
    Adapter-->>App: Optional<DirectoryPerson>
~~~

**Important:** **replaceEmail** performs search-read-write across separate operations, so the entry could be renamed/moved or modified between steps. LDAP may return an entry-not-found error during the write step. For updates that must guard against overwrites, use conditional/locking mechanisms supported by the directory or appropriate version checks rather than assuming a transaction spans two LDAP requests. When writing by stable identity, consider re-looking up the current DN by subject ID or handling conflicts/races and retries in a controlled manner.

The sample code focuses on mapping. In a real implementation, classify Spring LDAP exceptions, limit search result counts, set timeouts, and validate against the server schema; never swallow connection failures into **Optional.empty()**.

## 8. Distinguishing DN Escaping from Filter Escaping

The two types of input look similar but have **different grammars and escaping rules**:

| Context | Example | Appropriate API |
| --- | --- | --- |
| Building a DN/RDN | A uid containing a comma, equals sign, or space | **LdapNameBuilder**, **LdapName**, **Rdn** |
| Building a search condition | A uid value containing asterisks, parentheses, or backslashes | **LdapQueryBuilder.where(...).is(value)** |
| Writing an attribute | Setting the **mail** value on an entry | **ModificationItem**, **DirContextOperations** |
| Parsing a DN from a group attribute | **member=uid=lan,...** | **new LdapName(value)** with syntax error handling |

**Do not do this:**

~~~java
// Unsafe: user input is concatenated directly into the filter.
String filter = "(uid=" + login + ")";

// Architecturally wrong: the domain layer has to guess the DN structure.
String dn = "uid=" + login + ",ou=people,dc=example,dc=org";
~~~

**Do this instead:**

~~~java
// Query builder escapes the search value according to LDAP filter syntax.
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(login);

// Name builder escapes the RDN value according to LDAP DN syntax.
javax.naming.Name relativeDn = org.springframework.ldap.support
        .LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", login)
        .build();
~~~

Attribute names like **uid** and **mail**, search bases, and operation types should be predetermined by application configuration; never let clients pass arbitrary attribute names or raw filters. Escaping protects syntax, but it **does not replace** search-scope limits, permission checks, rate limits, or LDAP server ACLs.

When comparing DNs, use **Name/LdapName** instead of comparing unnormalized strings. Comparison results must still respect matching rules and specific schema/server requirements; syntactic DN comparison in Java alone does not guarantee two entries represent the same immutable principal.

## 9. Handling Multi-Valued and Binary Attributes at the Same Boundary

A mapper for LDAP groups or multi-valued attributes must return a clear structure, usually a **Set** when order has no meaning.

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.ldap.core.DirContextOperations;

static Set<String> groupDns(DirContextOperations entry) {
    // "memberOf" is only available on servers/schemas that support this attribute.
    String[] values = entry.getStringAttributes("memberOf");
    if (values == null) {
        return Set.of();
    }
    return Arrays.stream(values)
            .collect(Collectors.toUnmodifiableSet());
}
~~~

When you need to inspect the structure of each member DN, parse each string with **LdapName** and classify syntax errors. Never use **split(",")**. If the application needs to map groups to roles, place group→role rules in an **application policy** or dedicated authorization layer; the mapper only converts and validates directory data.

For **objectGUID** in Active Directory, the attribute is typically binary. Do not call **String.valueOf(byte[])** or assume bytes can be converted directly into a UUID using standard byte order. One way to store an opaque key without interpreting byte semantics is **URL-safe Base64**, paired with the source ID:

~~~java
import java.util.Base64;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static String opaqueBinaryId(Attributes attributes, String name)
        throws NamingException {
    Attribute attribute = attributes.get(name);
    if (attribute == null || attribute.size() != 1
            || !(attribute.get() instanceof byte[] bytes)) {
        throw new IllegalArgumentException(
                "Invalid binary attribute: " + name);
    }
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
}
~~~

A system that wants to display **objectGUID** in standard GUID format needs Active Directory's byte-order interpretation rules; that is a different mapping from opaque encoding. Regardless of the approach, the **storage format must stay stable over time** and be tested with real binary samples. When reading photos or certificates, consider payload sizes and request those attributes only in queries that genuinely need them.

## 10. Converting on Write: Replace, Add, and Remove Semantics

Translating from the application model to LDAP is not just renaming fields. The **schema** and update operation type must be explicit:

| Application Need | Common LDAP Operation | Notes |
| --- | --- | --- |
| Set a new email | **REPLACE_ATTRIBUTE mail** | Valid email per business rules; check ACL/schema |
| Add a member to a group | **ADD_ATTRIBUTE member** | Member syntax may be a DN, governed by group schema |
| Remove a specific member | **REMOVE_ATTRIBUTE member** | Do not wipe out all other members |
| Clear an optional value | Remove attribute/value with the right operation | Do not treat **null**, empty string, and deletion as identical |
| Rename or move OU | **rename** / modDN on the entry | DN changes; check permissions and related references |

A write mapper can take an application command and produce a **ModificationItem** array—for example, **EmailChangeMapper** handling only the **email→mail** rule—while the adapter executes the operation and handles errors.

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

static ModificationItem[] emailChanges(String newEmail) {
    if (newEmail == null || newEmail.isBlank()) {
        throw new IllegalArgumentException("Email must not be blank");
    }
    return new ModificationItem[] {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newEmail))
    };
}
~~~

If you use **DirContextOperations** and **ldapTemplate.modifyAttributes(context)**, Spring LDAP can compute changes on the context; understand how attributes are set/removed and verify the diff. If you use **ODM**, object mapping annotations and repositories must also reside in infrastructure; verify behavior with multi-valued attributes, operational attributes, and DN lifecycle. Do not let renaming a domain field automatically trigger a DN rename unless the business requirement calls for it.

For groups whose **member** values are DNs, supply the exact DN form and scope required by the directory (often the full DN as the attribute value) even though the DN passed to **LdapTemplate** when targeting an entry may be a relative name. These are two different roles for a DN; do not reuse an ambiguously scoped DN string for both.

## 11. Translating LDAP Errors into Meaningful Application Errors

Mapping must not hide corrupt data or outages:

| LDAP Outcome | Meaning at Application Port | Handling Direction |
| --- | --- | --- |
| Valid query with no matching entry | **Optional.empty()** | Use case decides 404 or creation workflow |
| Multiple entries for a login expected to be unique | Uniqueness/data integrity error | Report an error; never pick the first entry arbitrarily |
| Missing **entryUUID** when that ID is required | Schema/permission/data error | Check read permissions and mapping |
| Timeout, interrupted connection | Directory unavailable | Bounded retry/backoff; return an appropriate temporary error |
| Bind failure, insufficient write permissions | Infrastructure authentication/authorization error | Check principal/ACL; never disguise as "entry not found" |
| Entry DN renamed/deleted before write | Conflict/not found at write time | Re-read when appropriate or report a conflict |
| Binary attribute has unexpected type | Data mapping error | Never use an indeterminate value as an identity |

The application can define neutral exceptions such as **DirectoryUnavailableException**, **DirectoryDataException**, and **DirectoryPermissionException**, and convert **org.springframework.ldap** exceptions in the adapter. Never catch every **RuntimeException** and return **Optional.empty()**; programming bugs, schema mismatches, and network failures must remain observable.

When logging, avoid writing full DNs, filters containing sensitive data, passwords, or binary payloads into standard logs. Log error codes, operation types, the directory source ID, and a correlation ID as needed. Mapping errors can occur because ACLs block reading an attribute even though the entry exists; therefore, do not jump to the conclusion that the account was deleted.

## 12. Configuring ContextSource, TLS, and Pooling

A mapper must never open connections on its own. The infrastructure layer configures **ContextSource** and creates the corresponding **LdapTemplate/LdapClient**. Spring Boot example:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    # username/password come from the runtime environment's secret configuration
~~~

- **Base DN** is determined by configuration; the mapper uses **Name** or internal models, while the adapter is responsible for choosing relative search bases.
- Use properly configured **LDAPS** or **StartTLS**, a valid truststore, and certificate/hostname verification; never disable certificate checks just to test in production.
- Set connect/read timeouts, size limits, and query scopes; handle paged results or server limits when querying large lists.
- **Pooling** must be compatible with TLS/StartTLS and bind state. Never accidentally reuse a connection authenticated as another principal; evaluate pool mechanics and lifecycle for your specific library and server.
- Keep credentials outside source code and grant the service account least privilege. Never request/read **userPassword** to construct a domain model.

Enabling TLS, pooling, or switching from **LdapTemplate** to **LdapClient** should not force the domain to change its data types. When the directory uses a different schema, update the adapter/mapper and the integration tests at that boundary.

## 13. Testing the Conversion Layer Directly

### Mapper Unit Tests

Because the mapper is a separate class, you can build a **DirContextAdapter** with mock **Attributes** to test attribute-reading rules without an LDAP server:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;
import static org.junit.jupiter.api.Assertions.*;

// Place these lines inside a @Test method in the infrastructure package.
Attributes attrs = new BasicAttributes(true);
attrs.put("uid", "lan");
attrs.put("cn", "Nguyễn Lan");
attrs.put("entryUUID", "7cf6b3cd-7d9e-4ae7-a938-8ed53b0b10d3");
Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people").add("uid", "lan").build();
DirContextAdapter context = new DirContextAdapter(attrs, relativeDn);

LocatedPerson located = new LdapPersonMapper()
        .mapFromContext(context);

assertEquals("lan", located.person().login());
assertEquals("Nguyễn Lan", located.person().displayName());
assertEquals("corp-openldap",
        located.person().subject().sourceId());
assertEquals(relativeDn, located.relativeDn());
~~~

Also test **missing uid**, **missing entryUUID**, **absent mail**, **blank cn**, entries with Unicode values, DN values containing commas, and invalid binary attributes. Verify that the mapper returns **null/exceptions** strictly according to contract rather than only testing the happy path.

### Integration Tests with an LDAP Server

Unit tests are not enough to verify relative DNs and real schemas. Run a suitable **LDAP test server** (such as an OpenLDAP container or an embedded server supporting the required attributes) and load sample data. Verify:

1. **base DN** + **search base** does not produce duplicated DNs, and **lookup/modify** targets the exact entry.
2. Filters with special characters in **uid** are escaped and do not match other accounts.
3. **entryUUID** is returned when the query explicitly requests the attribute; distinguish missing read permissions from nonexistent entries.
4. An entry renamed or moved across OUs between lookup and modification yields a deterministic error/retry outcome.
5. **REPLACE_ATTRIBUTE** updates only **mail**; other entries and other attributes remain untouched.
6. Multi-valued **member** attributes are handled properly; attribute ordering is never used as a business key.
7. TLS failures, invalid credentials, timeouts, and LDAP server downtime are properly classified.
8. If using Active Directory, separately test binary **objectGUID** mapping, **sAMAccountName**, **memberOf**, and AD ACLs.

You can add an architectural check: the **domain** and **application** packages must not import **org.springframework.ldap**, **javax.naming**, or **DirContextOperations**. This catches mapping leaks back into classes that have no protocol responsibilities.

## 14. Design Mistakes and How to Avoid Them

| Common Mistake | Impact | Fix |
| --- | --- | --- |
| Every service writes **getStringAttribute("cn")** on its own | Mapping rules easily diverge | Centralize in **LdapPersonMapper** |
| Controller accepts and concatenates DNs from input | Escaping bugs, schema leakage | Port accepts business identifiers; adapter builds queries |
| Passing **DirContextOperations** into the domain | Locks domain to Spring LDAP | Convert to an independent Java model |
| Using DN as a user's durable key | Renames/OU moves break references | Use stable subject ID + directory source |
| Confusing filter escaping with DN escaping | Broken queries or injection | **LdapQueryBuilder** and **LdapNameBuilder** |
| Using **getStringAttribute** for binary attributes | Corrupted identity values | Map byte[] and use a stable storage format |
| Assuming **memberOf** always exists | Breaks across schemas/servers | Design group readers around the actual schema |
| Using search base everywhere as a full DN | Duplicated bases, wrong entry lookups | Define relative-name conventions clearly in the adapter |
| Treating missing attributes as "user not found" | Hides ACL, schema, or data errors | Separate mapping errors from empty results |
| Treating LDAP edits as transactional with JPA | Inconsistent state if one side fails | Orchestrate and handle consistency at the application layer |

## 15. Practice Exercise

A company is migrating from OpenLDAP to Active Directory. OpenLDAP uses **uid**, **cn**, **mail**, and **entryUUID**; AD uses **sAMAccountName**, **displayName**, **mail**, and **objectGUID**. The application API still requires **findByLogin(login)** returning **DirectoryPerson**, and users can move across organizational units.

Design:

1. A stable **DirectoryPersonPort** containing no Spring LDAP APIs or DNs.
2. Two separate mappers for OpenLDAP and AD, both returning **DirectorySubject** with a source ID, properly handling **entryUUID** and **objectGUID**.
3. A way to construct filters from login and determine canonical relative DNs without string concatenation from input.
4. Mapping rules for missing **mail**, missing required ID, multi-valued groups, and DNs containing commas.
5. A unit/integration test suite proving that renaming or moving OUs does not alter the business identifier and that updates affect only the intended entry.

Before moving to production, finalize the **data type contract**, **directory source**, **base/search base**, **actual schema**, **attribute read permissions**, **error policy**, **TLS protection level**, and **directory access tests**.

**Conclusion:** DNs and attributes are directory implementation details, whereas the application and domain work with identities and business rules. A clearly scoped mapper class sitting alongside the Spring LDAP adapter keeps conversion logic independently testable and reduces risk when schemas, DNs, LDAP servers, or directory access APIs change.
