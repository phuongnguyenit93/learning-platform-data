# Controlling User-Supplied Attribute Names, Base, and Scope

An employee lookup API might accept parameters such as `field=uid`, `value=lan`, `base=ou=people`, and `scope=subtree`. These parameters look like ordinary search data, yet in reality they do not carry the same level of risk. The **value** `lan` is matched against an attribute; the **attribute name**, **search base DN**, and **search scope** determine *what the query checks, where it starts, and which entries it covers*. If users can freely choose the latter three without passing through application policy, a query can reach into service account branches, admin groups, or read large amounts of data beyond business needs.

In the **SPRING_DATA_LDAP** module, applications use Spring Data LDAP repositories or Spring LDAP `LdapTemplate` to query hierarchical LDAP entries, map `objectClass`/schema into Java objects, and perform CRUD operations when permitted. This **Data Security** lesson focuses on one principle: **accept only input data from the client; the query structure and access boundaries are decided by the server**. The query builder escapes filter values, whereas attribute names, base DNs, and scopes must be controlled separately.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish among `filter value`, `attribute name`, `search base`, `search scope`, and **returning attributes** in an LDAP search.
2. Explain why escaping filter values does not make an arbitrary attribute name or base DN safe.
3. Design an allowlist mapping client choices to application-defined LDAP attributes and branches.
4. Restrict `SearchScope.OBJECT`, `SearchScope.ONELEVEL`, and `SearchScope.SUBTREE` based on business logic and caller permissions.
5. Use `LdapQueryBuilder`, `LdapTemplate`, and DTOs to constrain both the query and returned data.
6. Apply authorization, LDAP ACLs, timeouts, count limits, and input testing to prevent cross-branch queries, attribute disclosure, and overload.

## 2. What Components Make Up an LDAP Query?

Sample directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=partners
│   └── uid=hoa
├── ou=groups
│   └── cn=directory-admins
└── ou=services
    └── cn=sync-reader
~~~

The application is configured with `spring.ldap.base=dc=example,dc=org`. A safe lookup request can be described as follows:

~~~text
Base DN:      ou=people                   (relative to dc=example,dc=org)
Scope:        ONELEVEL
Filter:       (&(objectClass=inetOrgPerson)(uid=lan))
Return attrs: uid, cn
Count limit:  50
Time limit:   2000 ms
~~~

| Component | Meaning | When freely controlled by the client |
| --- | --- | --- |
| **Filter value** | `lan` in the condition `uid=lan`. | Can alter the filter expression if concatenated without escaping. |
| **Search attribute name** | `uid`, `cn`, `mail`, `objectClass`… | Can switch to sensitive, unnecessary, or invalid attribute names. |
| **Search base DN** | Branch where search starts, e.g., `ou=people`. | Can widen to `dc=example,dc=org` or the `ou=services` branch. |
| **Search scope** | Base entry only, direct children, or entire subtree. | Can expand the query into scanning multiple OUs/large datasets. |
| **Returning attributes** | Fields the client asks the server to return. | Can expose extra personal data, group attributes, or metadata. |
| **Filter logic** | AND/OR combinations, wildcards, and conditions. | Can turn into an overly broad query beyond business intent. |

No single escaping operation protects all of the components above. Spring LDAP handles escaping **filter values** when using `LdapQueryBuilder.where(...).is(value)`; the application itself must define the allowed list of attribute names, bases, scopes, and operators users may choose from.

## 3. Threat Model

Suppose the application exposes an endpoint:

~~~http
GET /api/directory/search?field=uid&value=lan&base=ou=people&scope=onelevel
~~~

An insufficiently controlled design might write:

~~~java
// UNSAFE example: illustrates a design flaw, do not use in applications.
LdapQuery query = LdapQueryBuilder.query()
        .base(userSuppliedBase)
        .searchScope(userSuppliedScope)
        .where(userSuppliedField)
        .is(userSuppliedValue);
~~~

Even when `.is(userSuppliedValue)` escapes the value, the remaining three parameters still determine the query structure:

- The client changes `field` to a sensitive attribute or one the API is not allowed to search on.
- The client changes `base` from `ou=people` to the broader root `dc=example,dc=org` or the `ou=services` branch.
- The client requests `SUBTREE` instead of `ONELEVEL`, searching sub-branches previously outside the feature's scope.
- The client requests returning all attributes, including fields the HTTP caller should not see.

**LDAP ACLs remain an independent defense layer.** If the service account has properly restricted ACLs, the server can block reading certain entries/attributes. Still, ACLs are no excuse to let clients build arbitrary queries: the application must still protect business boundaries, system resources, and data that the service account *can read* but the HTTP caller *is not allowed to view*.

## 4. Distinguishing Filter Escaping, DN Escaping, and Allowlists

LDAP has distinct syntaxes:

| Data kind | Appropriate handling | What must not be assumed |
| --- | --- | --- |
| Value inside an LDAP search filter | `where("uid").is(input)` or a filter builder with RFC 4515 escaping. | Does not make a client-supplied **attribute name** permissible. |
| RDN value when building a DN | `LdapNameBuilder.add("uid", input)` or the `LdapName` API. | Does not allow the client to pick a DN branch or gain access rights. |
| Attribute name, e.g., `uid` | Look up from a server-defined **allowlist**. | A regex checking valid characters does not authorize using the attribute. |
| Base DN | Select from a server-configured set of DNs bound to policy. | A syntactically valid DN is not necessarily within the permitted search region. |
| Search scope | Select from a server-approved set of enum values/mappings. | `SUBTREE` is not appropriate just because it is a valid API constant. |
| Returned attributes | Fixed list per DTO and caller permissions. | `*` or "fetch all" is not a safe default choice. |

For example, an API allows searching `uid` and `cn`. If a user sends `field=userPassword`, that name may be valid LDAP attribute description syntax, yet **outside business requirements**. A regex like `[A-Za-z][A-Za-z0-9-]*` would still accept it. Therefore, a **business-level allowlist** must be applied before building `LdapQuery`.

Trying to fix everything by replacing special characters in an arbitrary string often misses edge cases in DNs, filters, or attribute options. It is better for the server to accept **application-level selection codes** (e.g., `username`, `displayName`) and map them to verified LDAP components itself.

## 5. Controlling Search Attribute Names

### 5.1. Use API-Level Field Codes Instead of Exposing the Full Schema

Instead of accepting arbitrary LDAP attribute names, the API only permits:

| Client-sent value | Fixed LDAP attribute | Meaning |
| --- | --- | --- |
| `username` | `uid` | Search by login username. |
| `displayName` | `cn` | Search by exact display name. |

Values such as `userPassword`, `memberOf`, `objectGUID`, `entryUUID`, or unknown names are rejected at this endpoint. Those attributes may be valid in the directory, but the directory lookup endpoint does not need to accept them as arbitrary criteria.

Java 17+ enum example:

~~~java
enum SearchField {
    USERNAME("uid"),
    DISPLAY_NAME("cn");

    private final String ldapAttribute;

    SearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    String ldapAttribute() {
        return ldapAttribute;
    }

    static SearchField fromClient(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing search field");
        }
        return switch (raw) {
            case "username" -> USERNAME;
            case "displayName" -> DISPLAY_NAME;
            default -> throw new IllegalArgumentException(
                    "Unsupported search field");
        };
    }
}
~~~

`SearchField.fromClient(...)` converts a **client string** into a trusted set of constants. Even if the client value contains special characters, it can never become an attribute name because only two exact options are accepted.

Do not treat this mapping as the sole authorization step: if an attribute is valid for admins yet sensitive for regular employees, check the corresponding **role/permission** before allowing its use.

### 5.2. Do Not Let Clients Choose Arbitrary Filter Operators

Operators must also be controlled. These two calls have different result scopes:

~~~text
(uid=lan)          // matches per the server's matching rule
(uid=*)            // every entry that has a uid attribute
~~~

When using `where("uid").is(value)`, a user-entered `*` is **an escaped literal value**, never automatically treated as a wildcard. If a feature genuinely needs prefix search, define an explicit `startsWith` API, validate prefix length, and limit result counts; never hand over the full filter expression for users to compose freely.

Arbitrary filter queries with nested AND/OR/NOT, wildcards, or substrings can cause information disclosure and heavy load, even without syntactic injection. They require a tightly constrained query language if the product must support them.

## 6. Controlling the Search Base DN

With `spring.ldap.base=dc=example,dc=org`, valid branches in the application might be:

~~~text
ou=people           -> ou=people,dc=example,dc=org
ou=partners         -> ou=partners,dc=example,dc=org
~~~

Instead of sending a raw DN, the client sends an **area code**:

~~~http
GET /api/directory/search?area=people
GET /api/directory/search?area=partners
~~~

Server-side mapping:

~~~java
enum SearchArea {
    PEOPLE("ou=people"),
    PARTNERS("ou=partners");

    private final String relativeBase;

    SearchArea(String relativeBase) {
        this.relativeBase = relativeBase;
    }

    String relativeBase() {
        return relativeBase;
    }

    static SearchArea fromClient(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing search area");
        }
        return switch (raw) {
            case "people" -> PEOPLE;
            case "partners" -> PARTNERS;
            default -> throw new IllegalArgumentException(
                    "Unsupported search area");
        };
    }
}
~~~

This ensures no code passes the `area` parameter or an arbitrary user DN string directly into `.base(...)`. Even a string like `dc=example,dc=org` is rejected unless the client sends one of the defined area codes.

### 6.1. "Valid Base" Still Does Not Mean "Authorized"

For instance, regular users may only search `people`; partner-operations staff may also search `partners`. The server must check the corresponding role/permission **after mapping the area code and before calling LDAP**. Otherwise, having the `PARTNERS` enum still lets any logged-in user open that area.

**Data-region authorization** must be enforced in the service alongside ownership/tenant rules when needed. If the area depends on the caller's tenant, derive the tenant from the principal or a trusted server-side mapping; never take an arbitrary `tenantId` and concatenate it into a DN to bypass authorization.

### 6.2. Why Parsing a Valid DN Is Still Not Enough

`LdapName`/`LdapNameBuilder` handle DN structure and escaping, but they do not know whether the organization permits searching `ou=services`. A DN can be completely valid syntactically while still outside functional scope. String checks like `startsWith("ou=people")` are also not reliable for verifying DN boundaries: display strings have their own escaping, RDN ordering, and matching rules.

If the application genuinely needs multiple dynamic bases, use a **controlled list of DNs from configuration** or tenant-bound policy, parse/compare via the DN API, and verify branch relationships on trusted data. Never use a client-supplied DN string as an authoritative source.

## 7. Controlling the Search Scope

LDAP search has three standard scopes:

| Scope | Coverage | Example if base is `ou=people` |
| --- | --- | --- |
| `OBJECT` | Only the entry at the base DN itself. | Only the `ou=people` entry, not `uid=lan` beneath it. |
| `ONELEVEL` | Only direct child entries of the base, excluding base. | `uid=lan`, `uid=minh` if directly under `ou=people`. |
| `SUBTREE` | Base and all descendant entries at any depth. | Also includes users in sub-OUs under `ou=people`. |

Example:

~~~text
ou=people
├── uid=lan                 <- ONELEVEL and SUBTREE
├── uid=minh                <- ONELEVEL and SUBTREE
└── ou=alumni               <- ONELEVEL and SUBTREE
    └── uid=an              <- SUBTREE only, not in ONELEVEL
~~~

`SUBTREE` can expand the result scope enormously. Do not let users freely pick `SUBTREE` over a broad base; if a feature needs deep search, restrict the base, filter, count/time limits, and check corresponding permissions.

In an employee lookup API, the server might permit only two depth codes:

~~~java
import org.springframework.ldap.query.SearchScope;

enum SearchDepth {
    DIRECT(SearchScope.ONELEVEL),
    NESTED(SearchScope.SUBTREE);

    private final SearchScope scope;

    SearchDepth(SearchScope scope) {
        this.scope = scope;
    }

    SearchScope scope() {
        return scope;
    }

    static SearchDepth fromClient(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing search depth");
        }
        return switch (raw) {
            case "direct" -> DIRECT;
            case "nested" -> NESTED;
            default -> throw new IllegalArgumentException(
                    "Unsupported search scope");
        };
    }
}
~~~

`OBJECT` remains useful when the application needs to inspect a specific DN, yet a multi-user lookup API does not support that scope code because it does not match the goal of finding entries under an OU. **A valid scope enum in the library is not automatically a valid API option.**

## 8. Spring Boot Example: Controlled Search Endpoint

### 8.1. Dependencies and Connection

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-web")
}
~~~

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Sample environment variables:

~~~dotenv
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=cn=directory-reader,ou=services,dc=example,dc=org
LDAP_BIND_PASSWORD=<environment-secret>
~~~

`LDAP_BIND_DN` is a service account and must be granted **read-only ACLs** in the directory covering only the required branches and attributes. In production, use explicitly configured LDAPS or StartTLS with server certificate verification. Never use an LDAP administrator account for everyday lookups.

### 8.2. Output DTO

The application returns only the attributes designed for the API:

~~~java
public record PersonSummary(
        String uid,
        String displayName) {
}
~~~

Do not return `DirContextOperations`, the full `Attributes`, or entities containing fields the client should not see. **The queried attribute list and the response DTO must be controlled independently** of the user's `field` selection.

### 8.3. Service Combining Safe Conditions

The `SearchField`, `SearchArea`, and `SearchDepth` enums defined above reside in the same package (or are declared as types fitting the project structure). Service:

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
public class SafeDirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public SafeDirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @PreAuthorize("hasAuthority('DIRECTORY_SEARCH')")
    public List<PersonSummary> search(
            String rawField, String value, String rawArea, String rawDepth) {
        SearchField field = SearchField.fromClient(rawField);
        SearchArea area = SearchArea.fromClient(rawArea);
        SearchDepth depth = SearchDepth.fromClient(rawDepth);

        if (value == null || value.isBlank() || value.length() > 128) {
            throw new IllegalArgumentException(
                    "Invalid search value");
        }

        Authentication caller =
                SecurityContextHolder.getContext().getAuthentication();

        if (area == SearchArea.PARTNERS &&
                !hasAuthority(caller, "DIRECTORY_PARTNERS_READ")) {
            throw new AccessDeniedException("Insufficient permission to view partners");
        }
        if (depth == SearchDepth.NESTED &&
                !hasAuthority(caller, "DIRECTORY_RECURSIVE_SEARCH")) {
            throw new AccessDeniedException("Insufficient permission for deep search");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base(area.relativeBase())
                .searchScope(depth.scope())
                .attributes("uid", "cn")
                .countLimit(50)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson")
                .and(field.ldapAttribute()).is(value);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                readString(attrs, "uid"),
                                readString(attrs, "cn")));
    }

    private static boolean hasAuthority(
            Authentication auth, String authority) {
        return auth != null && auth.isAuthenticated()
                && auth.getAuthorities().stream()
                    .anyMatch(a -> authority.equals(a.getAuthority()));
    }

    private static String readString(
            Attributes attrs, String name) throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

**Protections in this example:**

1. `fromClient(...)` accepts **exact** allowlisted field/area/depth codes only.
2. `@PreAuthorize` requires general search permission; the service additionally checks permissions for `partners` and deep search.
3. `.base(area.relativeBase())` uses an application-defined DN. Raw input is never placed directly into the DN.
4. `.searchScope(depth.scope())` uses a server-chosen enum restricted by permissions.
5. `.where(...).is(value)` escapes the user-supplied **value** per LDAP filter syntax.
6. `.attributes("uid", "cn")` requests only the two approved output fields; `countLimit` and `timeLimit` reduce the risk of overly broad queries.
7. `PersonSummary` contains only necessary information, without exposing other entry attributes.

`readString(...)` intentionally allows `null` if an attribute is omitted due to schema, ACL, or projection. Real applications must define required-data rules, control optional fields, and apply personal-data protection policies. The example uses `timeLimit(2000)` and `countLimit(50)` to illustrate limits, without guaranteeing every server always returns complete results or finishes within SLA.

### 8.4. Enabling Method Security

For `@PreAuthorize` to be processed when the service is called through a Spring proxy, enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

The application also needs to configure an appropriate **authentication** mechanism (LDAP bind authentication, OIDC, or another mechanism) to obtain an accurate `Authentication` and authorities; adding the Spring Security dependency **does not automatically create the authorities** `DIRECTORY_SEARCH`/`DIRECTORY_PARTNERS_READ`/`DIRECTORY_RECURSIVE_SEARCH`. Configure authorization for HTTP endpoints as well, avoiding leaving all APIs open by default.

`@PreAuthorize` applies only when invoked through a Spring-managed proxy; internal calls (*self-invocation*) can bypass the proxy. Place permission checks at service boundaries callable from multiple controllers or internal tasks, and test the real call paths.

### 8.5. Controller Accepting Selection Codes, Not Raw LDAP Queries

~~~java
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/directory")
public class DirectorySearchController {
    private final SafeDirectorySearchService service;

    public DirectorySearchController(SafeDirectorySearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    public List<PersonSummary> search(
            @RequestParam String field,
            @RequestParam String value,
            @RequestParam String area,
            @RequestParam String depth) {
        return service.search(field, value, area, depth);
    }
}
~~~

Valid request example:

~~~http
GET /api/directory/search?field=username&value=lan&area=people&depth=direct
~~~

A user with `DIRECTORY_SEARCH` but without deep-search or partner-read permissions can only search direct-level users under the designed policy. If you want the API to have default `area`/`depth`, define them on the server side; never default to the root `dc=example,dc=org` or `SUBTREE`.

This is an **example of service-level policy**. In production, you may use a centrally tested policy object or authorization manager rather than writing `if` statements in each service, though the trusted data sources must still be the principal and server configuration.

## 9. Repositories and `LdapTemplate`: Where Do Query Boundaries Lie?

Spring Data LDAP repositories are very useful when queries are statically defined by method names, for example:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

The `PersonEntry` entity is mapped using `@Entry(base = "ou=people", objectClasses = {...})`, with DN and attributes matching the schema. The `findByUid` method inherently constrains the **attribute name** chosen in the method: the client only provides the `uid` value. This is an advantage of repositories for predefined queries.

However, **repositories do not automatically handle HTTP authorization**. If an endpoint returns the entire entity with many attributes, callers may see fields they are not authorized to view. Repositories also do not prevent developers from adding other query paths targeting broader branches. Keep DTOs separate and enforce permission checks in the service.

With `LdapTemplate`, you control base, scope, and projection directly; thus the responsibility for governing those components is even clearer. **Do not consider `LdapTemplate` with a filter builder safe when the API lets clients choose the query structure.**

### When to Use a Different Base Configuration?

If the entire module is only allowed to operate under `ou=people,dc=example,dc=org`, you can set `spring.ldap.base` to that exact OU. Relative DNs must then be adjusted accordingly, and the API no longer needs to accept `area`. This is a useful configuration-level scope reduction, though server ACLs and application authorization must still be maintained. For applications that must access multiple OUs, keep a shared base and apply an allowlist as shown in the example.

## 10. Resource Limits and Avoiding Overly Broad Queries

Even a syntactically valid and authorized query can consume excessive resources. For example, `(cn=*)` at the root with `SUBTREE` can read a massive number of entries.

**Measures to combine:**

- **Narrow base:** search only in the OU the feature needs; do not default to the directory root.
- **Minimal scope:** use `ONELEVEL` when only direct child entries are needed; grant `SUBTREE` per specific permission and use case.
- **Specific filter:** combine `objectClass`/chosen attributes and restrict matching operators.
- **Result limits:** set count limits on the client/query and configure size limits on the directory server where appropriate.
- **Time limits:** query time limits, JNDI connect/read timeouts, and HTTP request deadlines. These operate at different layers.
- **Abuse prevention:** rate limiting, quotas, authentication, concurrency controls, and slow-query monitoring.
- **Controlled pagination:** when large lists are needed, use a server-compatible paging mechanism. Do not raise count limits indefinitely by default.

`countLimit(50)` is not "proof that only 50 entries exist"; it can **truncate results**. If a feature uses this list for reconciliation or entitlement provisioning, distinguish "complete" from "truncated" using server information and proper pagination.

Client-side time limits may not cover total DNS, TLS, reconnect, pagination, or response-mapping time; measure end-to-end time against real infrastructure.

## 11. Preventing Unauthorized Attribute Disclosure

Attribute names in filters are not the only risk. If an API allows a parameter like:

~~~http
GET /api/directory/search?attributes=*
~~~

or:

~~~java
// UNSAFE if the list is freely constructed by the client.
queryBuilder.attributes(userSuppliedAttributeNames);
~~~

then a service account with broad ACLs can read many attributes never meant for the HTTP caller. **The returned attribute set must be decided by the server** based on the DTO and permissions—for instance `uid`/`cn` for a directory listing and `mail` only when policy allows. LDAP has special syntax such as `*` for user attributes and `+` for operational attributes on supporting servers; never let clients pass them arbitrarily into projections.

A small response DTO does not replace limiting the projection either: if the query already fetched sensitive attributes and only stripped them afterward, the application still increases exposure risk via logs, debuggers, tracing, or mapper errors. **Restrict at the query level and keep filtering at output**.

If an endpoint supports multiple DTO views, use fixed server-defined output profiles, for example:

| Output code | Requested attributes | Required permission |
| --- | --- | --- |
| `publicDirectory` | `uid`, `cn` | `DIRECTORY_SEARCH`. |
| `contactDirectory` | `uid`, `cn`, `mail` | Additional contact-read permission. |

Do not let clients type new attribute names. When access to system metadata or LDAP groups is required, design a dedicated API with corresponding permission checks and auditing.

## 12. Safe Testing with a Test Directory

### 12.1. Preparing the Data Tree

Create test data with multiple branches:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=alumni
│       └── uid=an
├── ou=partners
│   └── uid=hoa
└── ou=services
    └── cn=sync-reader
~~~

The application uses a `directory-reader` account granted read permission on only a specific set of attributes, alongside test HTTP accounts:

- **User A:** has `DIRECTORY_SEARCH`.
- **User B:** also has `DIRECTORY_RECURSIVE_SEARCH`.
- **User C:** also has `DIRECTORY_PARTNERS_READ`.

It is critical to test both **HTTP permissions** and **LDAP ACLs** as two separate layers. Never treat a successful query by the bind account as proof that the API caller is authorized to view the data.

### 12.2. Test Matrix

| Scenario | Input | Expected outcome |
| --- | --- | --- |
| Valid field | `field=username`, `value=lan` | Builds filter with attribute `uid`, searches only the allowed branch. |
| Unsupported field | `field=userPassword` | Rejects input without calling LDAP. |
| Field with filter syntax chars | Unknown attribute string with parentheses or `*` | Rejected by allowlist; not interpreted as filter syntax. |
| Filter value with special chars | `value=*` or value containing `(`/`)` | Builder escapes as literal; filter logic not expanded. |
| Root base sent directly | `area=dc=example,dc=org` | Rejected: not in the area code list. |
| Sensitive area without permission | User A sends `area=partners` | Rejected at authorization before querying. |
| Forged scope | `depth=SUBTREE` or `depth=unlimited` | Rejected because it is not a server-supported code. |
| Deep search without permission | User A sends `depth=nested` | HTTP 403 per policy. |
| Deep search with permission | User B sends `depth=nested` in `people` | Can see entries under `ou=alumni` within that branch, if ACL permits. |
| Overlong or blank query | `value` over 128 chars or whitespace only | Rejected by validation. |
| Requesting sensitive attributes | Client attempts `returnAttrs=userPassword` | Ignored/enforced by server policy; raw projection never sent to LDAP. |
| Search capped at 50 results | Test data exceeds limit | Does not claim to be the entire directory; signals truncation if business logic requires. |
| LDAP timeout/ACL denial | Network/permission error from server | Reports proper system/permission error instead of turning into "user not found". |

### 12.3. Verifying Base, Scope, and Filter with `ldapsearch`

With the OpenLDAP client tool, a controlled query can be verified independently:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(uid=lan))" uid cn
~~~

`-W` prompts for the password. `-b` sets the base, and `-s one` selects direct child entries. Switching `-s one` to `-s sub` can include entries in child OUs; this illustrates why scope is a business decision rather than merely a performance parameter.

The command above uses test data with explicit DNs, accounts, and permissions. A successful `ldapsearch` proves the server allows the read for the **service account**, not that the API verified HTTP user permissions. The CLI tool's CA truststore and the JVM's may also differ, so TLS must be verified inside the Java application itself.

### 12.4. Unit Tests for the Allowlist

Because the mapping enums do not depend on an LDAP server, they can be unit-tested independently:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.SearchScope;

class DirectorySelectionTest {

    @Test
    void acceptsApprovedChoices() {
        assertEquals("uid",
                SearchField.fromClient("username").ldapAttribute());
        assertEquals("ou=people",
                SearchArea.fromClient("people").relativeBase());
        assertEquals(SearchScope.ONELEVEL,
                SearchDepth.fromClient("direct").scope());
    }

    @Test
    void rejectsUnapprovedAttributeBaseAndScope() {
        assertThrows(IllegalArgumentException.class,
                () -> SearchField.fromClient("userPassword"));
        assertThrows(IllegalArgumentException.class,
                () -> SearchArea.fromClient("ou=services"));
        assertThrows(IllegalArgumentException.class,
                () -> SearchDepth.fromClient("SUBTREE"));
    }
}
~~~

To verify the full boundary, add **integration tests** with a test directory, Spring Security, and real ACLs: confirm rejected cases never call LDAP, under-privileged users cannot read `partners`, and attribute/size/scope limits behave as designed. Enum unit tests do not replace real query and authorization testing.

## 13. Common Design Mistakes

| Practice | Problem | How to fix |
| --- | --- | --- |
| `where(request.field).is(request.value)` | Escapes value yet lets client choose the attribute. | Map `field` from a fixed allowlist. |
| `base(request.base)` | Client can choose a broader or sensitive branch. | Select base from verified policy/configuration. |
| Converting raw `scope` strings directly to enum and accepting all values. | Even if syntactically valid, `SUBTREE` may violate feature rules. | Allowlist scopes per endpoint and role. |
| Using regex to "verify a safe DN/attribute". | Valid syntax does not enforce authorization; can miss special DNs. | Server selects DNs/attributes from business configuration. |
| Limiting only the response DTO while still querying all attributes. | Sensitive attributes still flow through the application. | Use fixed `attributes(...)` and an approved DTO. |
| Relying solely on the service account's LDAP ACLs. | ACLs do not know individual HTTP callers' rights when sharing one bind DN. | Enforce service/API authorization plus least-privilege directory ACLs. |
| Allowing root + subtree + broad filters. | Can scan massive datasets, hurting performance and leaking data. | Narrow base, small scope, specific filter, count/time/rate limits. |
| Treating empty or truncated results as "does not exist". | May be caused by ACLs, timeouts, server limits, or scope. | Distinguish not-found, errors, and incomplete result sets. |
| Logging raw requests/filters/entries with sensitive data. | Exposes PII, internal DNs, or unauthorized data. | Minimize logged data, mask secrets, audit per policy. |

## 14. Case Study Exercise

An internal application has three data groups in LDAP:

~~~text
dc=company,dc=internal
├── ou=employees
│   ├── uid=mai
│   └── ou=former
│       └── uid=an
├── ou=vendors
│   └── uid=binh
└── ou=services
    └── cn=ldap-backup
~~~

The application's service account can read `uid`, `cn`, and `mail` in `employees` and `vendors`. HTTP users hold `EMPLOYEE_SEARCH`; procurement staff additionally hold `VENDOR_SEARCH`; approved admins additionally hold `RECURSIVE_SEARCH`. The API accepts `field`, `value`, `area`, and `depth`.

**Requirements:**

1. Propose field codes for searching by `uid`/`cn`, area codes for `employees`/`vendors`, and depth codes for `ONELEVEL`/`SUBTREE`.
2. Explain why `field` should not accept arbitrary attribute names or `area` accept raw DNs.
3. Write an `LdapQueryBuilder` for a user authorized to search direct employees by `uid=mai`, returning only `uid` and `cn`.
4. If a user sends `value=*`, explain why `.is(value)` must match the literal value rather than expanding to `(uid=*)`.
5. If a caller only holds `EMPLOYEE_SEARCH` and requests `area=vendors` and `depth=nested`, which checks must reject the request?
6. Why is `countLimit(50)` insufficient to conclude the directory has at most 50 users?
7. If `ldapsearch` sees `uid=binh` using the service account, may the API return `binh` to every HTTP caller?
8. Describe how to test a client attempting to search under `ou=services` and a user authorized only for direct search trying to view users in `ou=former`.

**Suggested answers:**

- The API allowlist can map `username→uid`, `displayName→cn`, `employees→ou=employees`, `vendors→ou=vendors`, `direct→ONELEVEL`, and `nested→SUBTREE`; selections are defined by the server.
- Syntactically valid attribute names and bases can still create sensitive queries; the filter builder only escapes filter values and does not authorize field names, bases, or scopes.
- The query uses `.base("ou=employees").searchScope(SearchScope.ONELEVEL).attributes("uid", "cn").where("objectClass").is("inetOrgPerson").and("uid").is("mai")`, under the shared base `dc=company,dc=internal`.
- A user-supplied `*` is escaped in `.is(...)`; supporting wildcards requires a separate, controlled use case and operator.
- The user needs `VENDOR_SEARCH` to search `vendors` and `RECURSIVE_SEARCH` for deep search; lacking either must reject the request before querying LDAP.
- A count limit caps returned entries; it is not a directory-wide count and can truncate results.
- Just because the service account can read an entry does not mean every caller may see it; HTTP authorization and LDAP ACLs must both be enforced.
- Tests verify that areas outside the allowlist are rejected, direct scope excludes entries in child OUs, and nested scope is only allowed with the proper authority.

## 15. Key Takeaways

**Attribute names, base DN, scope, and returning attributes are all query structures that must be controlled by the server.** Let clients choose from **allowlisted business codes**, map them server-side to attribute names/bases/scopes, and verify the principal's permissions before querying. Use `LdapQueryBuilder.where(...).is(value)` to escape filter values, `LdapNameBuilder` when a DN must truly be built from dynamic RDNs, and count/time/rate limits to prevent abuse.

Spring Data LDAP and `LdapTemplate` support entry access, repositories, and CRUD, but do not replace HTTP authorization or directory ACLs. A secure LDAP API requires **query-structure restrictions, application permission checks, least-privilege ACLs, TLS, minimal DTOs, and testing against a directory**.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [Spring LDAP — LDAP Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
