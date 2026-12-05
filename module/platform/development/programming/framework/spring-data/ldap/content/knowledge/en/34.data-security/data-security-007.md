# Limiting Sensitive Attributes Read or Returned by APIs

In **Spring Data LDAP**, an entry can contain far more attributes than a screen or API actually needs. An employee profile may store `uid`, `cn`, `mail`, `telephoneNumber`, `jpegPhoto`, group memberships, certificates, and admin-only attributes. If every query loads the entire entry and returns the entity directly as JSON, the application risks **over-reading, over-transmitting, and exposing data**.

Attribute restriction must be enforced across three coordinated layers:

1. **LDAP query projection:** ask the directory to return only the attributes required by the use case.
2. **Directory access control:** restrict which attributes/entries the service account may read on the LDAP server.
3. **API response allowlist:** map data into a DTO containing only fields approved for disclosure, never serializing LDAP entities directly.

```text
HTTP request
    |
    v
Authorization by caller and target object
    |
    v
LDAP query: request only uid, cn, mail
    |
    v
LDAP ACL: return only attributes the service account may read
    |
    v
AttributesMapper -> allowlisted DTO
    |
    v
API response: only approved fields
```

These three layers solve different problems. **Selecting attributes in the query alone does not replace ACLs**; **ACLs do not replace API authorization**; and **a DTO does not reduce data fetched from LDAP if the query still fetches everything**.

After this lesson, you will be able to:

- Select only required attributes using `LdapQueryBuilder.attributes(...)` or `SearchControls.setReturningAttributes(...)`.
- Distinguish the list of returned attributes from attributes used in filters.
- Use `AttributesMapper`/DTOs so only approved fields enter API responses.
- Configure least-privilege read rights for LDAP service accounts and understand attribute-level ACLs.
- Avoid returning passwords, binary data, internal group memberships, or operational attributes without an approved requirement.
- Understand the limits of `@Attribute(readonly = true)`, `@Transient`, and repository entities.
- Test cases including missing attributes, ACL-hidden attributes, multi-valued fields, and ensuring sensitive data never appears in responses/logs.

## 1. Not All LDAP Data Is Meant for APIs

Example employee entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
givenName: Thi Lan
mail: lan@example.org
mail: lan.work@example.org
telephoneNumber: +84 28 5555 0101
description: Internal platform engineer
manager: uid=manager01,ou=people,dc=example,dc=org
memberOf: cn=payroll-admins,ou=groups,dc=example,dc=org
jpegPhoto:: /9j/4AAQSkZJRgABAQ...
```

This is illustrative data. Actual schemas and attributes depend on the directory product; `memberOf` exists in some directories (notably Active Directory) but is not a mandatory attribute on every LDAP server.

A directory page may only need `uid`, `cn`, and `mail`. The remaining fields can be sensitive or irrelevant:

| Attribute | Common purpose | Risk if returned unchecked |
| --- | --- | --- |
| `uid` | Login identifier | Exposes internal account IDs |
| `cn`, `givenName`, `sn` | Name display | Personal data |
| `mail` | Contact | Email disclosure, aids spam/phishing |
| `telephoneNumber` | Internal contact | Exposes personal/work phone numbers |
| `manager` | Reporting hierarchy | Reveals organizational structure |
| `memberOf`, `member`, `uniqueMember` | Group membership | Exposes privileged groups and authorization structure |
| `jpegPhoto`, `thumbnailPhoto` | Photo | Personal data, large payload |
| `userCertificate` | Certificate | Identity/infrastructure details |
| `userPassword` | Authentication credential in some schemas | Never return as profile data |
| `modifyTimestamp`, `createTimestamp` | Operational metadata | Can leak timestamps and internal activity |

**There is no single sensitive-attribute list applicable to every organization.** Classify attributes by intended purpose, data protection regulations, schema, and internal policy. The safe default is allowing only necessary, approved fields.

### 1.1. A DN Is Not an Ordinary Attribute

An entry's DN is its hierarchical name, for example:

```text
uid=lan,ou=people,dc=example,dc=org
```

The DN is not an attribute named `dn` that every LDAP search can request like `cn` or `mail`. When the DN is needed, obtain the name metadata from JNDI/Spring LDAP, such as `DirContextOperations.getNameInNamespace()` or ODM's `@Id Name dn` mapping. Do not construct a response DN field via string concatenation when the parsed entry name is available.

DNs can reveal OUs, tenants, departments, or user identifiers. Return full DNs only if the API genuinely needs them; typically DTOs should use approved public identifiers instead of full DNs.

## 2. Three Defense Layers Have Different Responsibilities

| Layer | Question to answer | Mechanism |
| --- | --- | --- |
| Query projection | Which attributes does this query need to read? | `LdapQueryBuilder.attributes(...)`, `SearchControls.returningAttributes` |
| LDAP ACL | Is the connecting principal allowed to read this attribute? | Directory access control, service account least privilege |
| API DTO | Which fields may the endpoint caller receive? | Allowlisted DTO/response model and authorization |

Example:

- The service account has permission to read `mail` but cannot read `userPassword`.
- The directory card requests `uid`, `cn`, and `mail`.
- The API returns `PersonSummary(uid, displayName, emails)`.
- A detail endpoint may additionally return `telephoneNumber` for an authorized caller group.

If you only have a DTO while the query still reads everything, sensitive data has already entered the heap, mapper, debuggers, or traces before being stripped from the response. If you only have query projection while the API serializes the full entity, other fields may later be added without anyone noticing. If you only have ACLs while the service account holds read rights over the entire DIT, the application can still accidentally return excessive data.

**Design allowlists end to end** instead of using blocklists like "fetch everything and drop a few sensitive fields."

## 3. Selecting Attributes with `LdapQueryBuilder`

Spring LDAP provides `LdapQueryBuilder.attributes(...)` to declare which attributes should be returned in search results.

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan");
```

Assuming `ContextSource` has base `dc=example,dc=org`:

- `base("ou=people")` scopes the search relative to the base.
- `searchScope(SearchScope.ONELEVEL)` searches only direct child entries.
- `attributes("uid", "cn", "mail")` requests only three attributes in the result.
- `objectClass` and `uid` are filter criteria selecting entries.

**The attribute list and the filter are two independent parts.** `objectClass` used in the filter does not have to be returned; if the mapper does not need it, do not add it to the projection. Conversely, attributes requested to be returned do not themselves constrain which entries match.

### 3.1. Projection per Use Case

Directory card screen:

```java
LdapQuery directoryCardQuery = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson");
```

Higher-privilege internal contact screen:

```java
LdapQuery internalContactQuery = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail", "telephoneNumber")
        .where("objectClass").is("inetOrgPerson");
```

Two use cases have **different allowlists**. Do not build one shared query fetching every attribute and let individual controllers strip fields.

### 3.2. Never Accept Arbitrary Attribute Lists from Clients

Avoid APIs like:

```text
GET /api/people/lan?attributes=uid,cn,userPassword,memberOf
```

If clients decide which attributes to read/return, an input-control flaw turns a profile endpoint into a directory data-dumping tool. Even when permissions are checked, clients should not be able to specify arbitrary attribute names.

Instead, define fixed server-side projections:

```java
public enum PersonView {
    DIRECTORY_CARD,
    INTERNAL_CONTACT
}
```

The service accepts an authorization-checked view and maps it to **a specific allowlist query**. If a new use case needs another attribute, update the code, review permissions, and test the response.

## 4. Selecting Attributes with JNDI `SearchControls`

When controlling searches at the JNDI level, you can use `SearchControls.setReturningAttributes(...)`:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(
        new String[] {"uid", "cn", "mail"});
controls.setCountLimit(100);
controls.setTimeLimit(2_000);
```

`returningAttributes` specifies which attributes are requested back. `countLimit` is the entry count, while JNDI's `timeLimit` is in **milliseconds**. These limits help constrain data/load, not replace ACLs.

In JNDI, `null` for returning attributes usually means requesting all attributes per provider defaults. Therefore, never pass `null` when your goal is a narrow projection. LDAP defines the special selector `1.1` to request no attributes when used as the sole selector; verify provider-specific behavior before using it.

### 4.1. Special Selectors

| Selector | Common meaning | Notes |
| --- | --- | --- |
| `*` | User attributes | Can return a large set of fields; do not use for default directory APIs |
| `+` | Operational attributes | Can be sensitive; request only when needed |
| `1.1` | Request no attributes (when used as sole selector) | Useful when only checking entry existence, provider-dependent |
| `uid`, `cn`, `mail` | Specific attributes | Clear choice, easy to review |

Do not confuse `*` in a filter with `*` in an attribute list. In the filter `(cn=Lan*)`, the asterisk denotes substring/prefix matching; in an attribute list, `*` selects user attributes. Same character, two different syntaxes.

### 4.2. Projection Does Not Restrict Server-Side Filter Evaluation

```java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=groups")
        .attributes("cn")
        .where("member").is(fullUserDn);
```

The server still evaluates `member` to locate groups even though the client only requested `cn`. That is normal behavior. However, if an endpoint lets callers freely filter on `memberOf` or `userPassword`, presence/absence of results can indirectly leak sensitive data. Therefore, **allowlist both filter fields and returned attributes**, not just the projection.

## 5. Mapping to DTOs with `AttributesMapper`

A DTO for a directory card screen:

```java
import java.util.List;

public record PersonSummary(
        String uid,
        String displayName,
        List<String> emails) {
}
```

The DTO has only three approved fields. Use `AttributesMapper<PersonSummary>`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class PersonSummaryMapper
        implements AttributesMapper<PersonSummary> {

    @Override
    public PersonSummary mapFromAttributes(Attributes attrs)
            throws NamingException {
        String uid = readSingleString(attrs, "uid");
        String cn = readSingleString(attrs, "cn");
        List<String> mail = readStringValues(attrs, "mail");
        return new PersonSummary(uid, cn, mail);
    }

    private static String readSingleString(
            Attributes attrs, String name) throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        if (!(value instanceof String text)) {
            throw new IllegalStateException(
                    "Expected text attribute: " + name);
        }
        return text;
    }

    private static List<String> readStringValues(
            Attributes attrs, String name) throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null) {
            return List.of();
        }
        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attribute.getAll();
        try {
            while (values.hasMore()) {
                Object value = values.next();
                if (!(value instanceof String text)) {
                    throw new IllegalStateException(
                            "Expected text attribute: " + name);
                }
                result.add(text);
            }
        } finally {
            values.close();
        }
        return List.copyOf(result);
    }
}
```

The mapper reads only `uid`, `cn`, and `mail`. Even if the directory returns `jpegPhoto`, `memberOf`, or another unprojected attribute, they have no place in the DTO and never leave the API.

**Note on multi-valued data:** `mail` can hold multiple values. Do not call `attribute.get()` and assume the first element is the primary email. The example iterates over all values and returns a list. If business logic requires a single primary email, establish an explicit data rule.

### 5.1. Combining Query Projection and Mapper

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PersonDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findDirectoryCards(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);
        return ldapTemplate.search(query, new PersonSummaryMapper());
    }
}
```

`.is(uid)` uses the filter builder and escapes values rather than concatenating strings from input. The query also restricts base/scope and attribute selection. In a real application, check caller permissions before querying and handle empty results per the API contract.

### 5.2. Looking Up an Entry by Known DN

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

public PersonSummary readOne(
        LdapTemplate ldapTemplate, Name relativeDn) {
    return ldapTemplate.lookup(
            relativeDn,
            new String[] {"uid", "cn", "mail"},
            new PersonSummaryMapper());
}
```

This reads a single entry by a DN relative to the `ContextSource` base. The DN must come from a verified source or be constructed via `LdapNameBuilder`; never concatenate DNs arbitrarily from input. Access to the entry and attributes is still governed by ACLs and application policy.

## 6. Do Not Serialize LDAP Entities Directly to JSON

An ODM entity can contain many fields:

```java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    })
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "mail")
    private Set<String> emails;

    @Attribute(name = "telephoneNumber")
    private String telephoneNumber;

    @Attribute(name = "memberOf")
    private Set<Name> groups;

    @Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
    private byte[] photo;

    @Attribute(name = "userCertificate", type = Attribute.Type.BINARY)
    private byte[] certificate;
}
```

This is an illustrative entity; mapping `memberOf` or `userCertificate` also depends on schema/provider and permissions. If a controller returns the entity directly, Jackson can serialize every public getter exposed by the entity, including fields never meant for the API.

Do not do this:

```java
// RISK: API response exposes every field/getter on the LDAP entity.
return ResponseEntity.ok(personRepository.findById(dn).orElseThrow());
```

Instead, map to a DTO:

```java
public record DirectoryCardResponse(
        String uid,
        String displayName,
        List<String> emails) {
}

DirectoryCardResponse toResponse(PersonSummary summary) {
    return new DirectoryCardResponse(
            summary.uid(),
            summary.displayName(),
            summary.emails());
}
```

The response DTO is the API's **public contract**. Adding a field to an LDAP entity will not automatically expose new data via the API. When a use case needs additional fields, create a dedicated DTO/endpoint or projection with its own allowlist and verify authorization.

### 6.1. Avoid Field-Name Blacklists

A weak approach is serializing an entity and stripping `userPassword` and `jpegPhoto` with a generic filter. When the schema later adds `employeeNumber` or `memberOf`, new data can leak because the blacklist was not updated.

Allowlist DTOs have clear advantages:

- Only declared fields appear.
- Code reviews clearly show the response contract.
- Unit tests can confirm unexpected fields do not exist.
- Adding new LDAP attributes does not accidentally expand the API.

### 6.2. Do Not Use Arbitrary Maps as Responses

Avoid dumping all `Attributes` into a `Map<String, Object>` and returning it as JSON. That produces overly broad responses and easily exposes newly added schema fields. If a flexible response is needed, still define attribute allowlists server-side and check permissions per view; never accept arbitrary attribute names from the client.

## 7. LDAP ACLs: Restricting Reads Directly at the Directory

Query projection reduces data sent to the application, yet **the LDAP server is where actual access control is enforced**. The application's bind account should hold least-privilege permissions:

```text
Application service account
   ├── READ uid, cn, mail under ou=people
   ├── READ telephoneNumber only in approved use cases
   ├── NO READ userPassword
   ├── NO READ private credential attributes
   └── NO WRITE person entries if the service only performs lookups
```

Directories may support ACLs by entry, subtree, attribute, or value depending on the product. Configuration differs across OpenLDAP, Active Directory, 389 Directory Server, and other LDAP servers; **there is no single ACL file common to all servers**.

### 7.1. Read-Only Service Account

```yaml
app:
  ldap:
    url: ldaps://directory.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=directory-card-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_CARD_READER_PASSWORD}
```

The `directory-card-reader` account is granted read rights by the administrator solely on attributes serving directory cards. The password comes from a secret store/environment, never committed to YAML or source code.

If another service needs to edit profiles, consider **a separate account with write rights limited to the exact branch/attributes** rather than elevating a shared reader account. Separating credentials limits blast radius if one endpoint is exploited.

### 7.2. Attribute-Level ACLs and Behavior When Denied

When an account lacks read permission on an attribute, the directory may **omit that attribute** from results instead of failing the entire search. For example:

```text
Actual entry:
uid=lan
cn=Nguyen Thi Lan
mail=lan@example.org
telephoneNumber=+84...

Service account can only read uid and cn:
Result visible to the client:
uid=lan
cn=Nguyen Thi Lan
```

Therefore:

- A missing attribute may mean **not present**, **withheld by ACL**, or **not requested in the projection**.
- `null` does not prove the user has no phone number.
- Never return detailed errors like "user has memberOf=payroll-admins but you lack permission to read it" to unauthorized callers.
- Coordinate ACL checks with directory administrators and test using the **actual production-equivalent bind account**, not only an admin account.

### 7.3. Read Permission Differs from Write Permission

An account may be able to read `mail` without being allowed to modify `mail`; it may read `cn` without viewing `userCertificate`. Never assume a "read entry" ACL implies all attributes are accessible.

| Attribute | Service needs | Minimum permission |
| --- | --- | --- |
| `uid` | Locate user | Read in permitted branch |
| `cn` | Display name | Read |
| `mail` | Directory | Read if policy permits |
| `telephoneNumber` | Certain internal screens | Read restricted by use case/role |
| `memberOf` | Authorization/group lookup | Read for dedicated services; never expose freely |
| `userPassword` | Authentication | Normally grant no read permission; use LDAP bind |
| `jpegPhoto` | Photo endpoint | Separate read if permitted, with size limits |

### 7.4. LDAP Passwords Are Not Profile Fields

**Never read or return `userPassword` through a directory API.** In many directories, passwords are stored as hashes or handled specially; read access to this attribute can allow offline password guessing if hashes leak.

To authenticate users, use a proper bind mechanism such as Spring Security LDAP/LDAP bind instead of fetching passwords to compare in Java. In Active Directory, `unicodePwd` is a special attribute with its own read/write and protection rules; never treat it as an ordinary text field.

## 8. Authorization by Caller and by Entry

Even when the LDAP service account is restricted, the API must still check **who may read which profile**. Permission to view a company-wide directory differs from viewing one's own profile or internal phone numbers.

Example with Spring Security method security:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    @PreAuthorize("@directoryAccess.canReadPerson(authentication, #uid)")
    public PersonSummary findPerson(String uid) {
        // Execute the uid/cn/mail allowlist query after authorization.
        return readSummaryFromLdap(uid);
    }
}
```

This snippet assumes the app enables method security, e.g., `@EnableMethodSecurity`, and the `directoryAccess` bean implements proper permission checks. Never rely solely on a generic `hasRole("USER")` check that lets everyone read every DN.

### 8.1. Preventing IDOR/BOLA

An endpoint:

```text
GET /api/people/{uid}
```

can be exploited if callers simply change `uid` from themselves to someone else. Verify:

- Is the caller allowed to read the **target object**?
- Are they allowed to see full emails/phones or only public fields?
- Does the DN belong to a tenant/OU the principal may access?
- Is the UID unique within the intended naming context?
- Do empty results leak a difference between "does not exist" and "unauthorized"?

For multi-tenant LDAP, never let clients submit a `base DN` or pick directories freely. Sources and branches must be derived from the authenticated tenant, server-side allowlists, and access policies.

### 8.2. Separating Views by Permission

| View | Caller | Returned attributes |
| --- | --- | --- |
| `DirectoryCard` | Users permitted to search the directory | `uid`, `cn`, `mail` |
| `InternalContact` | Staff permitted to view internal contacts | `uid`, `cn`, `mail`, `telephoneNumber` |
| `AdminProfile` | Approved HR admins | Specific approved attribute set |
| `AuthenticationData` | Dedicated authentication component | Never return passwords/hashes to profile APIs |

Never create a default `FULL` view. If an admin view exists, enumerate each attribute and its purpose; never use the `*` selector just because a caller holds an admin role.

## 9. Repositories and ODM: Not an API Security Mechanism

An ODM entity might declare:

```java
@Attribute(name = "telephoneNumber")
private String telephoneNumber;

@Attribute(name = "userCertificate", type = Attribute.Type.BINARY)
private byte[] certificate;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

These annotations handle **mapping**:

- `@Attribute(name=...)` binds a field to an LDAP attribute.
- `type=BINARY` selects binary representation in ODM.
- `readonly=true` indicates ODM skips persisting that field when writing the entity.
- `@Transient` excludes an application field from mapping.

**None of these annotations is an ACL or authorization rule.** If the entity has read `telephoneNumber`, a controller can still return that field even when the caller lacks permission.

### 9.1. Repositories Typically Return Mapped Entities

```java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
```

Repositories are convenient for entity CRUD. However, when an API needs only a few attributes, do not assume a derived query method automatically creates a minimal projection matching the API's security contract. ODM entities may map many fields; verify exact behavior in your version.

For endpoints needing explicit projections, **using `LdapTemplate.search(query, AttributesMapper)` or `lookup(dn, returningAttributes, mapper)`** is easier to control. If you still use a repository, map the result to an allowlisted DTO before returning the response.

### 9.2. Do Not Update an Entity Read with a Narrow Projection

A DTO containing only `uid` and `cn` lacks the entry's remaining attributes. If you convert that projection into a partial entity and call `ldapTemplate.update(entity)` or `repository.save(entity)`, depending on mapping and update semantics, you may accidentally delete or overwrite attributes absent from the object.

**Never round-trip a read-only projection into an entity to perform updates.** For writes, load/control the required state or use targeted `modifyAttributes` operations (ADD/REMOVE/REPLACE) on the exact attributes. Separating read DTOs from write command models prevents wiping unprojected data.

### 9.3. `readonly` Does Not Mean "Unreadable"

`@Attribute(readonly = true)` normally means **mapped on read but not persisted on ODM write**. It does not hide the field from getters or JSON. If a field is sensitive, exclude it from the DTO or avoid reading it with that service account/use case.

Similarly, `@Transient` only skips ODM mapping; it does not stop a manual JNDI query from fetching the same attribute.

## 10. Binary Attributes and Large Payloads

Attributes such as `jpegPhoto`, `thumbnailPhoto`, or `userCertificate;binary` can hold large or sensitive data. If a directory page only needs names, do not request those bytes.

### 10.1. Do Not Load Binary Data Unless Needed

Directory query:

```java
.attributes("uid", "cn", "mail")
```

Dedicated photo query (after authorization):

```java
.attributes("jpegPhoto")
```

Never use `attributes("*")` or `attributes(null)` across endpoints. When serving photos, verify authorization, maximum size, real format, and response content type. Base64 only encodes bytes as text—it is not a security control.

### 10.2. Certificates and Credentials

X.509 certificates may be stored in binary attributes. A dedicated certificate management API may need to return bytes to authorized principals, whereas ordinary directory APIs should not expose a `certificate` field.

Never return:

- `userPassword` or password hashes.
- Private keys/secret keys if stored in the directory/schema.
- Binary credentials or tokens simply because a mapper can read them.

### 10.3. Quotas and Abuse Prevention

Even narrow projections still require:

- Appropriate `countLimit` and `timeLimit`.
- Per-blob size caps at the directory/API.
- Rate limits on search and photo endpoints.
- Selective search bases/scopes and parameterized filters.
- Caches with proper TTLs and invalidation if sensitive data is cached.
- Never building metric labels from arbitrary DNs, emails, or UIDs.

## 11. Operational Attributes and the `+` Selector

LDAP includes operational attributes such as `createTimestamp`, `modifyTimestamp`, `creatorsName`, and `modifiersName`. They are not always returned when searches request only user attributes.

The `+` selector can request operational attributes on supporting directories/providers:

```text
attributes: uid, cn, mail
       -> selected user attributes

attributes: +
       -> operational attributes

attributes: *, +
       -> user and operational attributes
```

Do not add `+` to general queries "just to get everything." Operational metadata can reveal service account identities, update timestamps, or administrative details. If an audit API needs `modifyTimestamp`, request that specific field alone (if supported by the server) and return it only to authorized principals.

## 12. Filters Can Also Leak Data

Restricting returned attributes does not prevent an application from using sensitive attributes in filters:

```java
// Returns only uid/cn, yet filters on memberOf.
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn")
        .where("memberOf").is(
            "cn=payroll-admins,ou=groups,dc=example,dc=org");
```

Callers might not see `memberOf`, yet if the API allows changing the filter or observing who appears, they can infer who belongs to the payroll group. This is a **search-result side channel**.

Therefore:

- Allowlist attributes permitted in filters.
- Never expose raw LDAP filters to clients.
- Never let clients pick arbitrary base DNs or scopes.
- Authorize by result and target object, not only by endpoint.
- Limit error messages and response differences if they reveal sensitive state.

Always use builders or RFC 4515 filter escaping; never concatenate input straight into filters. Filter escaping does not replace authorization.

## 13. Caching, Logging, Tracing, and Errors

### 13.1. Caches Also Store Sensitive Data

If you cache a full `PersonEntry`, even when the API returns a narrow DTO, the heap/cache still holds sensitive fields. Cache **per-view DTOs** when appropriate, or partition cached datasets by permission/tenant. Cache keys must include all necessary context so data is never mixed across tenants or principals.

Specify:

- TTL based on sensitivity and freshness needs.
- Invalidation when an employee changes department, email, or permissions.
- How logout/permission revocation is handled.
- Cache store access controls and encryption at rest where needed.
- Never serving a shared cache entry across two roles expecting different fields.

### 13.2. Logs and Traces Must Not Copy Raw LDAP Entries

Never log:

- Full `Attributes.toString()` or entity `toString()`.
- Raw filters containing emails, UIDs, DNs, or memberships.
- `userPassword`, hashes, certificates, photos, or Base64 blobs.
- Full JSON responses if they contain PII or sensitive fields.

Log controlled fields instead:

| Log field | Example |
| --- | --- |
| Operation | `ldap.search.person-summary` |
| Directory alias | `staff-directory` |
| Projection name | `directory-card` |
| Result | `success/not-found/denied/timeout` |
| Attribute count | `3` |
| Duration | `25 ms` |
| Correlation ID | System-managed ID |

Do not use UID/DN/email as metric labels due to high cardinality and personal-data concerns. Tracing tags should only describe operation type, logical directory, and high-level status.

### 13.3. Distinguishing Non-Existence from Unreadable

An LDAP server may hide attributes via ACLs without failing the whole search. APIs should not return overly detailed messages distinguishing these cases to unprivileged callers.

Internally, services need enough telemetry for administrators to know:

- The search completed, yet the entry lacked the attribute.
- The attribute may be hidden by ACLs.
- The query projection did not request that attribute.
- A schema or converter issue occurred.

Never infer "has no phone number" solely because `telephoneNumber == null`; consult the contract and read permissions.

## 14. API Example with DTO Allowlist and Authorization

Service example:

```java
import java.util.Optional;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DirectoryCardService {
    private final PersonDirectoryReader reader;

    public DirectoryCardService(PersonDirectoryReader reader) {
        this.reader = reader;
    }

    @PreAuthorize("@directoryAccess.canReadPerson(authentication, #uid)")
    public Optional<PersonSummary> getCard(String uid) {
        return reader.findDirectoryCards(uid).stream().findFirst();
    }
}
```

In this example, `PersonDirectoryReader` performs the narrow projection from Section 5.1; `directoryAccess` checks permissions on the **specific target object**. If `uid` is not unique under the base, the service must handle multiple matches per explicit rules rather than arbitrarily picking the first element.

Controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DirectoryCardController {
    private final DirectoryCardService service;

    public DirectoryCardController(DirectoryCardService service) {
        this.service = service;
    }

    @GetMapping("/api/directory/people/{uid}")
    public ResponseEntity<PersonSummary> getCard(
            @PathVariable String uid) {
        return ResponseEntity.of(service.getCard(uid));
    }
}
```

The response contains only `uid`, `displayName`, and `emails`; fields like `telephoneNumber`, `memberOf`, `jpegPhoto`, or `userPassword` cannot appear when the DTO lacks them.

**Note:** Controllers/services require method security configured in the application (e.g., `@EnableMethodSecurity`). Never treat annotations in sample code as proof that system-wide authorization is active.

## 15. Testing Attribute Security

Tests must verify **queries**, **LDAP permissions**, and **API responses**. A mapper unit test alone does not prove production ACLs are correct.

### 15.1. Unit Testing That the DTO Has No Sensitive Fields

```java
import java.util.List;

PersonSummary summary = new PersonSummary(
        "lan",
        "Nguyen Thi Lan",
        List.of("lan@example.org"));

if (!"lan".equals(summary.uid())) {
    throw new AssertionError("Unexpected UID");
}
if (summary.getClass().getRecordComponents().length != 3) {
    throw new AssertionError("Directory card has unexpected fields");
}
```

This test confirms the DTO has three record components. In a real project, test JSON serialization as well to ensure only the three public fields appear.

### 15.2. Testing Projections Against a Test LDAP Server

Seed an entry with both permitted and sensitive attributes:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 5555 0101
description: Internal note for test only
```

With the query `attributes("uid", "cn", "mail")`:

1. The mapper receives the needed attributes.
2. The response DTO contains exactly the approved fields.
3. `telephoneNumber` and `description` do not appear in JSON.
4. The query does not request `jpegPhoto`, `memberOf`, or `userCertificate`.
5. The filter uses a literal UID; input with `*`, parentheses, and backslashes does not create a new filter.

To verify which attributes are actually requested over the wire, use a test LDAP server/protocol instrumentation or a wrapper recording `SearchControls`; never assert only the DTO, since a DTO could strip fields after fetching the entire entry.

### 15.3. Testing ACLs with the Real Service Account

Create two principals in the test directory:

- `directory-card-reader`: allowed to read `uid`, `cn`, and `mail`.
- `directory-admin-test`: privileged to manage test data.

Verify:

| Test | Expectation |
| --- | --- |
| Reader searches `uid`, `cn`, `mail` | Succeeds |
| Reader requests ACL-forbidden `telephoneNumber` | Attribute omitted or access denied depending on server |
| Reader requests `userPassword` | Unreadable / absent |
| Test admin reads permitted test attributes | Result matches ACL |
| Directory API runs as reader | Returns only allowlisted DTO |
| Unauthorized detail API call | Rejected even if the service account can read LDAP |

**Run integration tests with a production-equivalent principal** (matching least privilege); never test with an admin account and assume the service account is equally safe.

### 15.4. Testing API Responses

For the endpoint:

```text
GET /api/directory/people/lan
```

Assert:

- Status code and data when the caller is authorized.
- Unauthorized callers receive 403 or the policy-defined response; no raw DN/filter disclosed.
- JSON contains `uid`, `displayName`, and `emails`.
- JSON **does not contain** `userPassword`, `telephoneNumber`, `memberOf`, `jpegPhoto`, `certificate`, or `description` if the view forbids them.
- No cross-tenant/cross-directory data leaks when UIDs collide.
- Logs/traces contain no passwords, raw LDAP entries, raw filters, or disallowed emails.
- When an attribute is hidden by ACLs, the API does not infer or disclose detailed reasons to the caller.

### 15.5. Regression Testing When Entities Expand

When a developer adds a new field to `PersonEntry`, response tests must still produce only the allowlisted DTO. This is a vital regression test: **adding an attribute to an LDAP entity must not alter the API contract**.

## 16. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| API returns `telephoneNumber` even though UI doesn't need it | Serializing ODM entity directly | Use an allowlist DTO |
| Search fetches many attributes yet response has only three fields | Filtering only in controller | Add `.attributes("uid", "cn", "mail")` |
| Missing attribute assumed non-existent | ACL or projection withheld it | Distinguish absent / not requested / unreadable by context |
| Query allows arbitrary `memberOf` filters | Can infer sensitive memberships | Allowlist filters and enforce authorization |
| Endpoint accepts `attributes=...` from client | Client controls projection | Choose view server-side |
| `userPassword` appears in logs | Logging full entity/`Attributes` | Redact; never log raw objects |
| `jpegPhoto` spikes heap usage | Loading binary data in list queries | Narrow projection, dedicated photo endpoint, size limits |
| Operational metadata returned | Using `+` selector or fetching all | Request only approved operational attributes |
| `@Attribute(readonly=true)` assumed to hide field | Confusing mapping with authorization | Use DTOs/ACLs; never serialize entities |
| `@Transient` assumed to block access | Only skips ODM mapping | Control all queries and ACLs |
| Repository returns entity with many fields | Entity-wide ODM mapping | Use `LdapTemplate` projections for API use cases |
| Projection DTO passed into update | Missing attributes overwritten/deleted | Separate read DTOs and write commands; use targeted modify |
| `null` treated as "no data exists" | ACLs may hide attributes | Avoid over-inferring; test with the real principal |
| Reader account can read everything | Overly broad ACLs | Create least-privilege service accounts |
| UID collision across tenants | Unpinned search base/source | Select directory/base from authenticated tenant |
| Metric cardinality explosion | Using DN/UID/email as labels | Use bounded tags like operation, source, result |

## 17. Pre-Launch Endpoint Design Checklist

Before publishing an LDAP read API, answer:

1. **Purpose:** Which exact attributes does the use case require?
2. **Source:** Which directory, base DN, and tenant may be queried?
3. **Filters:** Which attributes serve as search criteria? Could they leak memberships or sensitive state?
4. **ACLs:** Is the service account permitted to read only the required fields?
5. **Authorization:** Which target objects and data fields may each caller view?
6. **Projection:** Does the query specify an attribute allowlist?
7. **DTO:** Does the response contain only approved fields without serializing entities directly?
8. **Binary:** Are photos/certificates needed, isolated in dedicated endpoints, and size-limited?
9. **Operational:** Could `+` or all attributes be requested accidentally?
10. **Null/ACL:** How are absent or ACL-hidden attributes handled?
11. **Logging/cache:** Could sensitive data enter logs, traces, metrics, or caches?
12. **Testing:** Do integration tests use the right service account and verify JSON output?

## 18. Self-Study Exercises

**Question 1.** A directory page needs only `uid`, `cn`, and `mail`. Why use `.attributes("uid", "cn", "mail")` instead of fetching the full entity and dropping fields before returning the API response?

*Hint:* Projection reduces requested/transferred data; DTOs keep extra fields out of responses. Stripping after fetching leaves the heap, traces, and mappers exposed.

**Question 2.** A query uses `memberOf` in its filter without requesting `memberOf` back. Can callers still infer group membership?

*Hint:* Yes, from whether the entry appears or disappears in results. Allowlist filters and enforce authorization, not just returned attributes.

**Question 3.** The directory account lacks read permission for `telephoneNumber`, so the mapper receives `null`. Can you conclude the user has no phone number?

*Hint:* No. The attribute may be hidden by ACLs or omitted from the query. Distinguish states according to contract and principal.

**Question 4.** Does `@Attribute(readonly = true)` stop Jackson from serializing a field?

*Hint:* No. It is an ODM mapping option; use allowlisted response DTOs.

**Question 5.** Why should you not return `PersonEntry` directly from a repository?

*Hint:* Entities may contain internal LDAP fields, binary blobs, and attributes added later. DTOs keep the API contract stable.

**Question 6.** When should you request the `+` selector?

*Hint:* Only when a use case specifically requires operational attributes and the caller is authorized; never as a default for directories.

**Question 7.** Should clients be allowed to send `attributes=uid,cn,userPassword` to choose their own response?

*Hint:* No. The server picks projections by approved view/role; clients must not specify arbitrary attributes.

**Question 8.** A service account can read the whole directory. Is a DTO alone enough to protect data?

*Hint:* No. Query projection, least-privilege ACLs, and DTOs must work together. A single code bug could expose anything the account can read.

**Question 9.** Should a projection DTO with only `uid` and `cn` be converted back into an entity and passed to `repository.save(...)`?

*Hint:* No. Missing fields may be treated as empty/deleted depending on update semantics. Use command models and targeted modifications.

**Question 10.** Why is testing mappers with an admin account insufficient?

*Hint:* Admins can read every attribute; test with the exact service account/ACLs the application uses in production.

## 19. Key Takeaways

- **Read only what you need:** use `LdapQueryBuilder.attributes(...)` or `SearchControls.setReturningAttributes(...)`.
- **Filters and returned attributes are separate:** omitting `memberOf` from results can still leak membership through filter behavior.
- **LDAP-side ACLs are the true data barrier:** service accounts should read only attributes and subtrees required for their function.
- **Use allowlist DTOs in APIs:** never serialize ODM entities, `Attributes`, or `DirContextOperations` directly.
- **`userPassword` is not profile data:** authenticate via proper binds; never read or return passwords/hashes.
- **`@Attribute(readonly=true)` does not hide fields**, and `@Transient` is not an ACL; both only govern ODM mapping.
- **Projections are not full entities for updates:** avoid round-tripping narrow DTOs into entity updates.
- **Binary and operational attributes need dedicated use cases:** avoid `*`/`+` or loading photos/certificates in directory searches.
- **Test with production-equivalent principals:** verify projections, ACLs, authorization, JSON, logs, traces, and caches.

**Official References:**

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): base, scope, attributes, count/time limits, and filters.
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): fluent query builder and attribute selection.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search/lookup with returning attributes and mappers.
- [Spring LDAP API — AttributesMapper](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html): mapping JNDI attributes to DTOs.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@Transient`, and entity mapping.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, query methods, and abstraction limits.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): authorization on service methods.
- [Oracle JNDI — Search Operations](https://docs.oracle.com/javase/tutorial/jndi/ops/search.html): `SearchControls`, scopes, and returning attributes.
- [Java API — SearchControls](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): `setReturningAttributes`, count limits, and time limits.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest` and requested attribute lists.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attribute types, operational attributes, and schemas.
- [RFC 4515 — LDAP Search Filter Representation](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
