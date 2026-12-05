# Finding Users with LdapQueryBuilder and Mapping Domain Objects in Spring LDAP

In an HR management application, a user enters the account name `lan` to look up information in LDAP. The backend should neither return a raw LDAP object containing every attribute nor concatenate `uid` directly into a search filter string. Instead, the application should build a **structured query**, read only the required attributes, and map the result to a **domain object** that the rest of the system can use.

This integrated practice lab uses **Spring LDAP** to cover the end-to-end flow:

1. Configure a `ContextSource` connecting to LDAP over TLS.
2. Find a user entry using `LdapQueryBuilder` with a safe filter.
3. Use `ContextMapper` and `DirContextOperations` to convert the LDAP entry into a Java domain object.
4. Check for empty results, a single entry, or multiple entries sharing the same identifier.
5. Write integration tests against a test directory and expose controlled data to the service layer.

The examples assume LDAP uses `inetOrgPerson` and the `uid` login attribute. For Active Directory or a custom schema, adjust the attributes and search rules accordingly. This exercise focuses on **directory lookup and mapping**; do not treat a search as password authentication.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

- Distinguish an **LDAP entry**, a **Distinguished Name (DN)**, and an application **domain object**.
- Build safe equality filters using `LdapQueryBuilder.query().where(...).is(...)`.
- Choose the search base, search scope, and list of attributes to read.
- Map data through `ContextMapper`, handle optional attributes, and retrieve the entry's DN.
- Separate the LDAP repository, domain model, and service by responsibility.
- Detect non-existent or non-unique usernames without arbitrarily picking the first entry.
- Organize tests for connectivity, schema, Unicode, filter injection, and missing permissions.

## 2. Problem Statement and Sample LDAP Data

Suppose an application has an "Employee Lookup" feature with the following requirements:

- Input is `uid`, such as `lan` or `minh`.
- Output includes the identifier, full name, email (if present), and DN for backend reference.
- Search only under `ou=people,dc=example,dc=org`.
- Do not return `userPassword` or sensitive attributes.
- If not found, return an empty result; if multiple entries share the same `uid` in the valid scope, **report an ambiguous identifier error**.
- Browser-supplied input must not alter filter syntax or the search base.

### 2.1. Example Tree Structure

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=ngoc
└── ou=system
    └── cn=svc-directory-reader
~~~

LDAP Data Interchange Format (LDIF) illustrating the main data:

~~~ldif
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
cn: Lan Tran
sn: Tran
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Le
sn: Le
~~~

In the sample data, Minh has no `mail` attribute. `inetOrgPerson` inherits the appropriate object classes and commonly uses `cn`/`sn`; real servers may enforce additional schemas and constraints. Create entries under a test OU with an authorized account; do not import test data into a production directory.

### 2.2. Desired Domain Object

An LDAP entry is a collection of attributes that may contain multi-valued attributes, metadata, schema details, and data irrelevant to the business use case. Our application only needs an **immutable Java value**:

~~~java
// DirectoryUser.java — Java 17+
public record DirectoryUser(
        String relativeDn,
        String uid,
        String fullName,
        String email
) {}
~~~

| Domain Field | Source from LDAP | Rule |
|---|---|---|
| `relativeDn` | Entry DN metadata (`DirContextOperations.getDn()`) | Kept for backend reference; do not expose directly on a public API |
| `uid` | `uid` attribute | Required for this exercise |
| `fullName` | `cn` attribute | Required for this exercise |
| `email` | `mail` attribute | May be `null` if the entry has no `mail` |

The name `relativeDn` is chosen deliberately: Spring LDAP's `getDn()` reflects the DN in the search context and is normally **relative to the `ContextSource` base**. Do not assume it is always a full DN like `uid=lan,ou=people,dc=example,dc=org`. If a feature needs an absolute DN to bind or pass to another system, convert it using a DN API aligned with the actual base configuration and test the result; never concatenate DN strings manually.

The domain object is neither an LDAP entry that can be automatically written back nor a JPA entity. It is a **read-only directory model** for use by application layers.

## 3. Preparing Spring Boot and the Connection

### 3.1. Required Dependencies

Maven example for a Spring Boot project on Java 17+:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

When using Spring Boot, the LDAP starter provides dependencies and auto-configuration for `LdapContextSource`/`LdapTemplate`. If you do not use auto-configuration, the application must declare `ContextSource` and `LdapTemplate` beans manually.

### 3.2. Example `application.yml`

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.lab.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Example environment variables provided to the service:

~~~text
LDAP_URL=ldaps://ldap.lab.example.org:636
LDAP_BIND_DN=cn=svc-directory-reader,ou=system,dc=example,dc=org
LDAP_BIND_PASSWORD=(secret fetched from secret manager)
~~~

Meaning:

1. `spring.ldap.urls` points to the LDAPS endpoint. Java requires a **trusted truststore** and verifies the server's certificate chain and hostname.
2. `spring.ldap.base` is the root DN used by `ContextSource`. In this example, `base("ou=people")` in a query resolves under `dc=example,dc=org`.
3. `spring.ldap.username/password` are the credentials of the **lookup service account**, not the password of the employee being searched.
4. Per ACLs, the service account only needs permission to search/read `uid`, `cn`, `mail`, and DN metadata under `ou=people`; it does not need permission to read `userPassword` or modify/delete entries.

Never hard-code credentials in source code or commit real accounts. With LDAP + StartTLS, configure the connection upgrade strategy **before binding**; an `ldap://` URL does not guarantee encryption by itself.

## 4. Building Safe Queries with `LdapQueryBuilder`

An LDAP search has four key parts:

| Component | Configuration in Lab | Purpose |
|---|---|---|
| Search base | `ou=people` | Restrict search to the people branch |
| Search scope | `SUBTREE` | Include entries in child OUs such as contractors |
| Filter | `(&(objectClass=inetOrgPerson)(uid=lan))` | Match a user with the required object class and uid |
| Requested attributes | `uid`, `cn`, `mail` | Avoid fetching unnecessary entry attributes |

In Spring LDAP:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(username);
~~~

Here:

- `base` and `searchScope` are decided by the backend, never accepted arbitrarily from a request.
- `where(...).is(...)` produces an **equality filter**; `username` is treated as a value, not as a fragment of filter syntax.
- `attributes(...)` limits returned data. Attributes referenced in the filter must still be permitted for evaluation by the LDAP server's ACL policy.
- `SearchScope.SUBTREE` fits the example with child OUs. If users only live directly under `ou=people`, `ONELEVEL` can narrow the scope.

### 4.1. Why Not Concatenate Filter Strings?

The following snippet is **unsafe** when `username` comes from a client:

~~~java
// DO NOT DO THIS: username is untrusted input.
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + username + "))";
~~~

If `username` is `*`, the filter becomes `(&(objectClass=inetOrgPerson)(uid=*))`, and `uid=*` means **attribute presence**, which may return many users. By contrast, with `.is(username)`, the value `*` is treated as literal data under LDAP filter escaping rules (RFC 4515), rather than becoming an input-driven wildcard.

| Input | Dangerous Concatenation | Expected Behavior with Equality Builder |
|---|---|---|
| `lan` | `(uid=lan)` | Searches for matching `uid` |
| `*` | `(uid=*)` — presence check | Searches for literal `*` if present, not all users |
| `lan*` | `(uid=lan*)` — substring | Searches for literal `lan*`, not a prefix match |
| `lan)(uid=*` | Can alter/break filter syntax | Special characters are treated as data and escaped |

Do not swap `.is(...)` for `.like(...)` when the feature needs to look up **one specific identifier**. Wildcard search may make sense for an autocomplete screen, but it must be a dedicated feature with bounded scope and result limits.

## 5. Mapping an LDAP Entry to `DirectoryUser`

When you only need simple attribute values, `AttributesMapper` is a concise choice. However, if you want to read both **DN metadata** and attributes in the same search, `ContextMapper` with `DirContextOperations` is usually more convenient.

### 5.1. Complete Repository Example

~~~java
// DirectoryUserRepository.java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

@Repository
public class DirectoryUserRepository {

    private final LdapTemplate ldapTemplate;

    public DirectoryUserRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private static final ContextMapper<DirectoryUser> USER_MAPPER =
            context -> {
                DirContextOperations entry =
                        (DirContextOperations) context;

                String uid = entry.getStringAttribute("uid");
                String cn = entry.getStringAttribute("cn");
                String mail = entry.getStringAttribute("mail");

                if (uid == null || cn == null) {
                    throw new IllegalStateException(
                        "LDAP entry missing required uid or cn");
                }

                return new DirectoryUser(
                        entry.getDn().toString(),
                        uid,
                        cn,
                        mail
                );
            };

    public List<DirectoryUser> searchByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query, USER_MAPPER);
    }
}
~~~

**Line-by-line breakdown:**

1. `DirectoryUserRepository` is responsible only for querying LDAP and mapping results; it does not authenticate passwords or grant roles.
2. `ContextMapper<DirectoryUser>` receives the context for each entry in the search result. With Spring LDAP's mapping, that object is accessible via `DirContextOperations`.
3. `getStringAttribute("uid")`, `getStringAttribute("cn")`, and `getStringAttribute("mail")` read string values from LDAP. If the schema uses multi-valued attributes, use the appropriate accessor instead of assuming a single string.
4. `uid` and `cn` are required in this exercise's domain; if missing, throw a data error rather than constructing an invalid object.
5. `mail` is optional, so `null` is preserved. Do not fabricate a dummy email or default to `""` when the source lacks one.
6. `entry.getDn()` retrieves the entry's DN information. `relativeDn` is kept for backend use; do not expose the full directory layout in public APIs.
7. `LdapTemplate.search(query, USER_MAPPER)` executes the query and maps **each entry** to a `DirectoryUser`. The result is a `List<DirectoryUser>`, which may be empty or contain multiple elements.

Example logical result when searching for `uid=lan`:

~~~text
DirectoryUser(
  relativeDn = "uid=lan,ou=people",
  uid        = "lan",
  fullName   = "Lan Tran",
  email      = "lan@example.org"
)
~~~

The DN above only illustrates relative representation under the current base configuration; the actual value should be verified in an integration test against your configured `ContextSource` and LDAP server.

### 5.2. When to Use `AttributesMapper`

If you only need a few attributes and **do not need the DN**, `AttributesMapper` is a good fit:

~~~java
import org.springframework.ldap.core.AttributesMapper;

List<String> names = ldapTemplate.search(
        LdapQueryBuilder.query()
            .base("ou=people")
            .where("uid").is("lan"),
        (AttributesMapper<String>) attrs ->
            attrs.get("cn").get().toString()
);
~~~

This is a short snippet; in a real application, handle missing attributes, restrict returned attributes, and handle exceptions when schema/ACLs do not match. For a domain model that also includes the DN, `ContextMapper` above is clearer.

### 5.3. Domain Objects vs. LDAP ODM

Spring LDAP also provides **Object-Directory Mapping (ODM)**, allowing you to declare entities with annotations (such as `@Entry`, `@Id`, `@Attribute`) and work with entries as objects. ODM is useful when an application needs full CRUD across many entries under a stable schema.

In this exercise, `ContextMapper` is chosen because it:

- Focuses on **reading a user** with a small projection.
- Enforces required vs. optional values explicitly.
- Keeps the domain object decoupled from LDAP save or update mechanisms.
- Makes it easy to trace where fields are mapped and test each field individually.

Do not treat `DirectoryUser` as an entity for arbitrary save/update calls; if you need to write to LDAP, design dedicated write operations accounting for DN, schema, ACLs, and change verification.

## 6. Service Layer: Guaranteeing a Single Result

LDAP can return **0, 1, or many entries**. In a single-identifier lookup, `results.get(0)` is unsafe: if two different branches contain the same `uid`, picking the first element depends on server return order.

Example service:

~~~java
// DirectoryUserService.java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class DirectoryUserService {
    private final DirectoryUserRepository repository;

    public DirectoryUserService(DirectoryUserRepository repository) {
        this.repository = repository;
    }

    public Optional<DirectoryUser> findOneByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            return Optional.empty();
        }

        List<DirectoryUser> matches = repository.searchByUid(uid);

        if (matches.size() > 1) {
            throw new IllegalStateException(
                "Ambiguous uid within configured LDAP search base");
        }

        return matches.stream().findFirst();
    }
}
~~~

In this exercise:

| LDAP Result | Service Result | Meaning |
|---|---|---|
| No entry | `Optional.empty()` | No matching identifier found |
| Exactly one entry | Populated `Optional<DirectoryUser>` | Returns the domain object |
| Multiple entries | Throws ambiguous-data error | Refuses to pick an arbitrary entry |
| `null`, blank, or over-length username | `Optional.empty()` per illustrative policy | Avoids sending an invalid query |
| LDAP timeout / missing ACL / TLS error | LDAP exception propagated | Does not pretend the user merely does not exist |
| Entry missing `uid` or `cn` | LDAP data error | Requires checking schema and test data |

The 128-character limit here is an **illustrative application rule**, not a default LDAP limit. If your product needs to distinguish "invalid input" from "not found", replace `Optional.empty()` with an appropriate result type or exception at the API boundary.

**Important:** many schemas use case-insensitive matching rules for `uid`, and `uid` is not guaranteed to be unique across the entire directory. You must clearly define the search base and uniqueness policy for the feature. If searches span multiple OUs or domains, identifier rules must be designed upfront.

### 6.1. Should You Use `countLimit`?

In a single-user lookup, you may consider a **server-side size limit** to protect the system from overly broad queries. However:

- If limited to 1 entry, you may **fail to detect duplicate identifiers**.
- With a small limit, the server may throw a size-limit error or return incomplete results depending on server/client behavior.
- For authentication or identity resolution, the data source should enforce uniqueness; a result limit is only an extra guardrail.

Therefore, the example keeps all results within a controlled search base to demonstrate all three cases clearly, while production systems should add query limits, timeouts, an index on `uid`, and appropriate operational policies.

## 7. Exposing Results via a REST API

An application might want to expose a lookup endpoint. **Never return the domain object containing the DN or internal attributes directly**; instead, map it to a public DTO and enforce authorization before reading:

~~~java
// DirectoryUserView.java
public record DirectoryUserView(
        String uid,
        String fullName,
        String email
) {}
~~~

~~~java
// DirectoryUserController.java — assumes method security is enabled.
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/directory")
public class DirectoryUserController {
    private final DirectoryUserService service;

    public DirectoryUserController(DirectoryUserService service) {
        this.service = service;
    }

    @GetMapping("/users/{uid}")
    @PreAuthorize("hasAuthority('DIRECTORY_READ')")
    public ResponseEntity<DirectoryUserView> find(@PathVariable String uid) {
        return service.findOneByUid(uid)
                .map(user -> ResponseEntity.ok(new DirectoryUserView(
                        user.uid(), user.fullName(), user.email())))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

The HTTP layer is **only an extension** to illustrate using the domain object. Running it requires Spring Web, Spring Security, and enabling method security (e.g., `@EnableMethodSecurity`) alongside authentication that supplies the `DIRECTORY_READ` authority from a trusted source. Do not assume the annotation works without enabling the configuration. For employee data, define who may look up which fields; you may need to restrict results by department or owner rather than checking a single coarse role.

The API should distinguish not-found errors (if policy permits) from LDAP connection failures and duplicate-data errors, avoiding turning every exception into HTTP 404. On login endpoints, neutral responses are often required to avoid leaking account existence.

## 8. Integration Testing Against a Real LDAP Server in a Test Environment

Unit tests for `DirectoryUserService` can mock the repository to verify the 0/1/many branches. However, to prove that **query, DN, ACL, matching rule, and mapping actually work**, you need integration tests against a test directory with matching schema and data.

### 8.1. JUnit 5 End-to-End Flow Test

Assume profile `ldap-it` uses LDAPS and the LDIF data above. The test only runs when the operator sets the environment variable `RUN_LDAP_IT=true`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-it")
@EnabledIfEnvironmentVariable(
        named = "RUN_LDAP_IT", matches = "true"
)
class DirectoryUserIntegrationTest {

    @Autowired
    private DirectoryUserService service;

    @Test
    void findsOneUserAndMapsAttributes() {
        DirectoryUser user =
                service.findOneByUid("lan").orElseThrow();

        assertThat(user.uid()).isEqualTo("lan");
        assertThat(user.fullName()).isEqualTo("Lan Tran");
        assertThat(user.email()).isEqualTo("lan@example.org");
        assertThat(user.relativeDn()).contains("uid=lan");
    }

    @Test
    void handlesMissingOptionalEmail() {
        DirectoryUser user =
                service.findOneByUid("minh").orElseThrow();

        assertThat(user.uid()).isEqualTo("minh");
        assertThat(user.email()).isNull();
    }

    @Test
    void doesNotTreatStarAsSearchWildcard() {
        assertThat(service.findOneByUid("*")).isEmpty();
    }

    @Test
    void rejectsBlankUsernameBeforeSearching() {
        assertThat(service.findOneByUid(" ")).isEmpty();
        assertThat(service.findOneByUid(null)).isEmpty();
    }
}
~~~

The `doesNotTreatStarAsSearchWildcard` test assumes the test directory **does not contain** an entry with literal `uid=*`. The point to verify is that the filter builder does not turn `*` data into a wildcard `uid=*` condition. In another environment, an escaped equality filter could match an entry whose literal UID is an asterisk if schema and data allow it.

On a real directory, DN ordering and representation, matching rules, or attribute read permissions may differ. Check the schema/ACLs before changing assertions so you do not mask configuration errors.

### 8.2. Testing Advanced Cases

| Scenario | Test LDAP Setup | What to Assert |
|---|---|---|
| User does not exist | Search `uid=unknown` | `Optional.empty()` |
| One valid user | Entry `uid=lan` with `cn` and `mail` | Domain object has exact expected fields |
| Missing `mail` | Entry `uid=minh` without mail | `email == null`, user is not dropped |
| UID contains `*` or parentheses | Send special input, no filter concatenation | Query does not broaden or cause parser errors |
| Two users with same `uid` in two child OUs | Create two distinct DNs within `SUBTREE` scope | Service detects multiple entries and rejects |
| User outside `ou=people` | Create entry in another OU | Excluded from results |
| Using `ONELEVEL` instead of `SUBTREE` | Place user in a child OU | User in child OU is not found |
| Account cannot read `mail` | ACL grants read only on `uid` and `cn` | Domain does not leak mail; missing attr handled cleanly |
| Service bind with wrong credentials | Change secret in test environment | LDAP connection/auth error; not turned into "not found" |
| Invalid LDAPS certificate | Controlled test TLS endpoint | Connection rejected; verification not disabled |
| Query timeout | Test server/proxy inducing timeout | Infrastructure error recorded separately |

**How to set up duplicate UIDs:** LDAP forbids two entries from having the same DN, but you can have `uid=lan` in `ou=employees` and in `ou=contractors`. If both sit under the `SUBTREE` scope the application searches, they create a case of **multiple DNs with the same `uid` value**, even though each entry's DN is distinct.

### 8.3. Unit Tests vs. Integration Tests

- **Repository/service unit tests:** verify input validation, non-unique data handling, and mapping logic using stubs/fixtures; fast, no LDAP network needed.
- **Spring LDAP integration tests:** verify `ContextSource`, TLS, base DN, filter, schema, ACLs, and real results.
- **HTTP authorization tests:** verify users with/without the required authority can/cannot access the API, independent of the backend's LDAP service account having search permission.

A test with a mocked `LdapTemplate` does not prove that the LDAP server has the expected data, which matching rule evaluates the filter, or whether the TLS certificate is valid.

## 9. Intentional Error Handling

A user lookup can fail for many distinct reasons:

| Symptom | Possible Meaning | Recommended Handling |
|---|---|---|
| Search returns empty list | No matching entry in visible scope/ACLs | Return empty per API contract |
| Multiple entries with same `uid` | Ambiguous identity data | Refuse to pick arbitrarily; fix uniqueness policy |
| Missing `cn` or `uid` attribute | Data does not satisfy domain schema | Log data error, do not fabricate dummy object |
| Missing `mail` | Optional attribute absent | Keep `null` or use `Optional` by design |
| `invalidCredentials` on service account | Cannot search properly | Check service account/secret |
| `insufficientAccessRights` | Lacks search/read attribute permission | Review ACLs under least privilege |
| Base DN does not exist | Searching wrong data branch | Check `spring.ldap.base` and OU |
| TLS connection error | Untrusted CA/hostname/cert | Fix TLS; never fall back to plaintext |
| Timeout / server unavailable | Directory or network issue | Bounded retry per policy, log correlation ID |

Do not use:

~~~java
// DO NOT: disguise infrastructure errors as "user not found".
try {
    return repository.searchByUid(uid);
} catch (Exception ignored) {
    return java.util.List.of();
}
~~~

Instead, keep **not found**, **invalid data**, **ambiguous identity**, and **LDAP unavailable** distinct. At the API boundary or in background jobs, map these situations to appropriate responses or recovery paths. Never log credentials, password hashes, or full entries when debugging.

## 10. Security and Performance in Production

### 10.1. LDAP Permissions vs. Application Permissions

The service account should only have permission to search/read defined attributes under `ou=people`. When the backend uses a service account to read LDAP, the server enforces the **service account's ACLs**, not the permissions of the HTTP user requesting the lookup.

Therefore, if an API returns employee details, Spring Security or the business layer must still verify who is allowed to view that data. **A successful LDAP search does not mean the HTTP user is authorized to view the entry.**

### 10.2. Do Not Confuse Lookup with Authentication

`DirectoryUserService.findOneByUid("lan")` only proves the application found the entry. It **does not prove the caller knows Lan's password**. For login, use a proper user-bind flow or Spring Security LDAP; reject empty passwords and derive principals/authorities separately from the authentication result.

### 10.3. Data and Performance Controls

- Use equality filters and ensure the directory indexes `uid` at scale.
- Narrow search base, scope, and returned attributes; avoid scanning the entire tree just to look up one user.
- Configure size limits, time limits, and timeouts matching service requirements; handle truncated/limited results explicitly.
- Avoid querying on every request if caching makes sense, but ensure caches have a TTL/refresh and invalidation policy aligned with data freshness needs.
- If looking up by email, do not assume `mail` is unique; define explicitly how multiple matching entries are handled.
- Avoid logging full filters containing sensitive data or raw LDAP results unnecessarily.
- Use LDAPS/StartTLS with CA and hostname verification; verify that pooling never mixes user-bind identities with service-bind identities.
- For multi-valued attributes (groups, phone numbers), use collection types and appropriate mappers instead of silently taking the first value.

## 11. Extension Exercises

1. **Email lookup:** Add `searchByMail(String mail)` using `where("mail").is(mail)`. Test when two entries share the same email and define how to handle it.
2. **Scope comparison:** Create two cases (`ONELEVEL` and `SUBTREE`) to observe the difference when a user sits in a child OU.
3. **Add department:** Add an optional `department` field to the domain object and read only that attribute; test when the attribute is absent.
4. **Duplicate testing:** Create two different DNs with the same `uid` and verify the service does not pick the first user.
5. **REST protection:** Write an integration test proving a user without `DIRECTORY_READ` is denied even though the LDAP service account has search permission.
6. **ODM comparison:** Implement the same feature using Spring LDAP ODM annotations, and compare complexity for read-only vs. CRUD scenarios.

### Self-Check Questions

1. Why should you use `LdapQueryBuilder` instead of concatenating `username` directly into a filter?
2. What problem does `.attributes("uid","cn","mail")` solve?
3. Why is `ContextMapper` more convenient than `AttributesMapper` when you need the DN?
4. If `mail` is missing while `uid` and `cn` are valid, how should the domain object be constructed?
5. If `SUBTREE` returns two DNs with the same `uid`, why shouldn't you call `results.get(0)`?
6. In what context does `getDn()` return a DN, and why shouldn't you assume it is always an absolute DN?
7. If a lookup returns Lan's entry, has Lan successfully logged in?
8. Why must a backend with LDAP read permissions still check authorization before returning user information to an HTTP client?

**Hints:** (1) The builder escapes literal values and keeps the filter structured. (2) Limits the data read. (3) Context mapper has access to both DN metadata and attributes. (4) Leave `email=null` or represent it as optional per contract. (5) Ambiguous identifier; server return order is not a policy. (6) Usually relative to the context base; verify before using outside that context. (7) No, searching does not check a password. (8) The LDAP server only sees the permissions of the bind identity executing the search; application authorization is a separate layer.

## References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, query builder, mapping, and ODM.
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): building queries with the builder.
- [Spring LDAP API — DirContextOperations](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html): accessing DN and attributes from context.
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and character escaping.

## Conclusion

A user lookup workflow in **Spring LDAP** should flow from `LdapQueryBuilder` with a safe equality filter, through `LdapTemplate.search(...)`, and then use `ContextMapper`/`DirContextOperations` to map entries into an **immutable domain object**. Separating the repository from the service gives clear control over required fields, optional attributes, and duplicate identifiers. In production, preserve the right search base/scope, restrict returned attributes, protect connections with TLS, grant least privilege to the service account, and **never confuse directory lookup with user authentication or authorization**.
