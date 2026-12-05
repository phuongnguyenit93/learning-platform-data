# Building a Directory Search Feature from Schema to API

This lab belongs to the **Practice** chapter of `SPRING_DATA_LDAP`. You will build a complete employee directory search feature: designing the LDAP tree and schema, creating data with LDIF, mapping entries to Java with Spring Data LDAP, querying with `LdapTemplate`, and exposing a REST API for other applications to call.

The example uses Java 17+, Spring Boot with Spring Data LDAP, an LDAP directory supporting the `inetOrgPerson` schema, and TLS. You can use OpenLDAP or an equivalent test directory. The domain `example.org`, passwords, and person names are illustrative data.

## 1. Problem Statement, Requirements, and Completion Criteria

An internal team wants to look up directory contacts by a partial person name. Each result includes the user ID, full name, work email, and job title. API callers do not need to understand DNs or LDAP filters.

**Target API contract:**

~~~http
GET /api/v1/contacts?name=An&limit=10
Accept: application/json
~~~

Illustrative response:

~~~json
[
  {
    "uid": "an",
    "fullName": "Nguyen Van An",
    "email": "an@example.org",
    "jobTitle": "Backend Developer"
  }
]
~~~

Lab requirements:

1. Model employees with `inetOrgPerson`, ensuring `cn` and `sn` are present as required by the schema.
2. Search only within the `ou=people,dc=example,dc=org` branch without scanning the entire directory.
3. Search by substring of `cn`, omitting profile fields that must not be exposed externally.
4. Validate input data and cap results at a maximum of 50 per request.
5. Execute LDAP queries with safe filters; never concatenate filters from free-form input.
6. Use TLS and a read-only service account; supply secrets via environment variables.
7. Verify the end-to-end flow from LDIF to the returned JSON, including error cases.

The result is a clear data flow path:

~~~mermaid
flowchart LR
    A["GET /api/v1/contacts?name=An"] --> B["ContactsController"]
    B --> C["ContactSearchService"]
    C --> D["LdapTemplate + parameterized filter"]
    D --> E["LDAP directory: ou=people"]
    E --> D
    D --> F["ContactView: selected public data"]
    F --> B
    B --> G["HTTP 200 + JSON"]
~~~

## 2. Designing the Directory Tree and Schema Before Writing Java

An LDAP directory is a tree of entries (DIT), not a relational table. Each entry has a **DN** identifying its location and `objectClass` values describing its structure and attributes.

Directory tree for this lab:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=mai
└── ou=service
    └── cn=svc-reader
~~~

The full DN of employee An is:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

Here, `uid=an` is the entry's **RDN**, `uid` is an **attribute**, and the entire string is the **DN**. Do not conflate these three concepts: the same `uid` value can appear in entries at different DNs unless the server is configured with a uniqueness constraint for that attribute.

### Why choose inetOrgPerson?

`inetOrgPerson` is a structural object class with the following inheritance chain:

~~~text
top
└── person
    └── organizationalPerson
        └── inetOrgPerson
~~~

According to the standard schema, `person` requires `cn` and `sn`. `organizationalPerson` adds support for storing organizational details; `inetOrgPerson` enables attributes commonly used in HR/directory systems such as `uid`, `mail`, and `displayName`. `uid` and `mail` **do not become mandatory simply by choosing inetOrgPerson**; this lab requires `uid` as its own business convention.

| Attribute | Role | Constraint applied in this lab |
| --- | --- | --- |
| `objectClass` | Tells the server the entry's schema. | Contains the chain `top`, `person`, `organizationalPerson`, `inetOrgPerson`. |
| `uid` | User ID and entry RDN. | Required by business rules, non-empty, unique within the managed scope. |
| `cn` | Full name used for searching. | Required by `person`. |
| `sn` | User's surname. | Required by `person`. |
| `mail` | Work email. | Optional by schema; API allows `null` when absent. |
| `title` | Job title. | Optional by schema; API allows `null` when absent. |
| `userPassword` | Authentication-related data. | Never included in DTOs, logs, or directory JSON responses. |

**Access boundary:** the account `cn=svc-reader,ou=service,dc=example,dc=org` has permission to search the required attributes under `ou=people`; it does not need permission to modify users or read passwords. Specific permissions are enforced by the directory's ACLs.

## 3. Preparing Sample Data with LDIF

Assume the base entry `dc=example,dc=org` and the service account have already been created by an administrator. You can load the following entries into a test directory after verifying that the schema supports `inetOrgPerson`.

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
givenName: An
mail: an@example.org
title: Backend Developer

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Tran Thi Mai
sn: Tran
givenName: Mai
mail: mai@example.org
title: QA Engineer
~~~

Place the snippet above in a fixture file for your **lab environment** and import it using your environment's LDAP tool, such as `ldapadd`. Use an account with entry-creation privileges only for this setup step; the application serving the API will use the read-only account.

Read back the sample data (the command uses `-W` to prompt for the password interactively, avoiding storing the password in command history):

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(&(objectClass=inetOrgPerson)(uid=an))" \
  dn objectClass uid cn sn mail title
~~~

Expected result: exactly one entry `uid=an`; showing `cn: Nguyen Van An` and `sn: Nguyen`. If the tool reports a TLS certificate error or permission error, fix the configuration or ACLs before proceeding.

## 4. Initializing the Spring Boot Application

With a Maven/Gradle project managing compatible Spring Boot and dependency versions, add these starters:

- `spring-boot-starter-data-ldap`: provides Spring Data LDAP and Spring LDAP support.
- `spring-boot-starter-web`: builds the REST API.
- `spring-boot-starter-validation`: supports input validation constraints when extending the API.
- `spring-boot-starter-test`: provides unit and integration testing support.

These are **dependency names**, not a complete build configuration snippet. When using Spring Boot, let the project's BOM/plugin manage compatible versions instead of manually mixing different Spring LDAP versions.

`application.yml` configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The `LDAP_BIND_PASSWORD` environment variable supplies the service account password. Configure a truststore/certificate so the JVM verifies both the **LDAP server certificate and hostname**. Use `ldaps://` or StartTLS established **before Bind**; do not disable TLS verification just to make the lab run.

Depending on your environment, you can structure the packages as:

~~~text
com.example.directory
├── DirectoryApplication.java
├── model/DirectoryPerson.java
├── repository/DirectoryPersonRepository.java
├── api/ContactView.java
├── service/ContactSearchService.java
├── web/ContactsController.java
└── web/DirectoryErrorHandler.java
~~~

The Java snippets below are standalone illustrative files within the same Spring Boot project. Add package declarations/imports as shown and enable component scanning under the application's root package.

## 5. Mapping LDAP Entries to Java Objects

Spring Data LDAP uses ODM mapping to convert entries into Java objects. `@Entry` specifies the base and object classes; `@Id` stores the DN (type `javax.naming.Name`); `@Attribute` maps LDAP attribute values to Java fields.

`model/DirectoryPerson.java`:

~~~java
package com.example.directory.model;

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "title")
    private String jobTitle;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getJobTitle() { return jobTitle; }
    public void setJobTitle(String jobTitle) { this.jobTitle = jobTitle; }
}
~~~

In this example, `@Entry(base = "ou=people")` specifies a branch relative to the `dc=example,dc=org` base configured in `ContextSource`. The `dn` field is not an auto-increment ID like in a relational database; it is the entry's address in the LDAP tree.

Mapping `cn` and `mail` to a `String` means the application **assumes each field uses only a single value**. Some LDAP attributes allow multiple values; if your organization's data uses multi-valued attributes, design collections and test the mapping accordingly.

The repository provides queries by mapped attributes, convenient for exact lookups by `uid`:

`repository/DirectoryPersonRepository.java`:

~~~java
package com.example.directory.repository;

import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

`findByUid` performs an exact lookup by the `uid` attribute. The **name substring search** feature in the next steps will use `LdapTemplate` to control the base, search scope, filter, and result limit.

**Uniqueness note:** `Optional<DirectoryPerson>` is appropriate only when the application or directory guarantees `uid` uniqueness within the search scope; the `inetOrgPerson` schema does not enforce `uid` uniqueness on its own.

## 6. Choosing a DTO for API Responses

The API should not expose `DirectoryPerson` objects directly, because entities may later contain DNs, internal attributes, or information that should not be published.

`api/ContactView.java`:

~~~java
package com.example.directory.api;

public record ContactView(
    String uid,
    String fullName,
    String email,
    String jobTitle
) {}
~~~

The DTO is the contract between the application and the client. The four selected fields are sufficient for the directory feature; there are no DNs, ACLs, `objectClass` values, or password-related attributes. Authorization to view the directory must still be enforced at both the API and LDAP layers.

## 7. Writing the Search Service with LdapTemplate

The example supports partial name search with the following rules:

- `name` is 2–60 characters long, consisting only of Unicode letters, combining marks (such as Vietnamese diacritics), digits, spaces, and a few punctuation marks common in names.
- Keywords containing `*`, `(`, `)`, backslashes, or control characters are rejected; this is a **lab input rule** that can be adjusted to accommodate real user names.
- `limit` is between 1 and 50.
- Search only **direct child entries** of `ou=people` with `objectClass=inetOrgPerson` where `cn` contains the keyword.
- Build the filter using the Spring LDAP API rather than concatenating a raw filter from the request.

`service/ContactSearchService.java`:

~~~java
package com.example.directory.service;

import java.util.List;
import java.util.regex.Pattern;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import com.example.directory.api.ContactView;

@Service
public class ContactSearchService {

    private static final Pattern SAFE_NAME =
            Pattern.compile("[\\p{L}\\p{M}0-9 .'-]{2,60}");

    private final LdapTemplate ldapTemplate;

    public ContactSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<ContactView> searchByName(String name, int limit) {
        String term = name == null ? "" : name.strip();

        if (!SAFE_NAME.matcher(term).matches()) {
            throw new IllegalArgumentException(
                    "name must contain 2..60 valid characters");
        }
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and 50");
        }

        // Only the * added by the application is used for substring matching.
        // term contains no filter operators or control characters from the user.
        String pattern = "*" + term + "*";

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(limit)
                .timeLimit(3_000)
                .where("objectClass").is("inetOrgPerson")
                .and("cn").like(pattern);

        return ldapTemplate.search(
                query,
                (ContextMapper<ContactView>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;
                    return new ContactView(
                            entry.getStringAttribute("uid"),
                            entry.getStringAttribute("cn"),
                            entry.getStringAttribute("mail"),
                            entry.getStringAttribute("title")
                    );
                });
    }
}
~~~

### Why is this query safer than filter string concatenation?

The code validates the keyword **before** building the filter, excluding special LDAP filter characters from user-controlled input. `LdapQueryBuilder` applies structured query operations; the `*` wildcards are **supplied by the application itself** to express substring matching. As a result, there is no way for a user to inject an arbitrary full filter expression such as `(|(cn=*)(uid=*))`.

In real-world applications, valid names sometimes contain parentheses, asterisks, or other special characters. In that case, you need to implement **filter value escaping** per RFC 4515 while keeping application-defined wildcards separate; do not simply relax the regex and concatenate unescaped values into a filter.

Key search settings:

| Setting | Effect |
| --- | --- |
| `.base("ou=people")` | Restricts the search branch, relative to the connection's base DN. |
| `SearchScope.ONELEVEL` | Searches only direct child entries of `ou=people`; switch to `SUBTREE` if users are organized across nested sub-OUs. |
| `objectClass=inetOrgPerson` | Matches only entries of the expected person object class. |
| `cn` with `like("*An*")` | Searches for names containing `An` according to the directory's matching rule. |
| `countLimit(limit)` | Requests a cap on the number of entries returned by the search. |
| `timeLimit(3_000)` | Limits search execution time at the query level; appropriate connect/read timeouts must still be configured. |

LDAP servers may enforce their own result limits, time limits, and ACLs. Results bounded by `countLimit` **are not equivalent to stable pagination**; if you need to browse a large directory, design a proper LDAP pagination solution supported by your server (such as the simple paged results control) along with result ordering and stability guarantees.

In particular, a **substring search with a leading `*`** can be expensive on large datasets. In production, consider LDAP indexing, minimum keyword length, API rate limiting, and prefix search instead of full substring search.

## 8. Creating the REST Controller and Intentional Error Handling

`web/ContactsController.java`:

~~~java
package com.example.directory.web;

import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.directory.api.ContactView;
import com.example.directory.service.ContactSearchService;

@RestController
@RequestMapping("/api/v1/contacts")
public class ContactsController {

    private final ContactSearchService searchService;

    public ContactsController(ContactSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public List<ContactView> search(
            @RequestParam("name") String name,
            @RequestParam(name = "limit", defaultValue = "20") int limit) {

        return searchService.searchByName(name, limit);
    }
}
~~~

Spring MVC serializes `List<ContactView>` to JSON. When `name` is missing, the framework typically returns `400 Bad Request` due to the missing required parameter. When `limit` cannot be parsed as an integer, the framework also handles it as an input error.

For errors detected by the service itself, return explicit error codes instead of leaking internal messages to the client. `web/DirectoryErrorHandler.java`:

~~~java
package com.example.directory.web;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.ldap.NamingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DirectoryErrorHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> badQuery() {
        return ResponseEntity.badRequest()
                .body(new ApiError(
                        "INVALID_QUERY",
                        "Invalid directory search parameters"));
    }

    @ExceptionHandler(NamingException.class)
    public ResponseEntity<ApiError> ldapUnavailable() {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiError(
                        "DIRECTORY_UNAVAILABLE",
                        "Directory service is temporarily unavailable"));
    }
}
~~~

This is a **simple error convention for the lab**: production systems must distinguish access errors, timeouts, size-limit exceeded errors, invalid queries, configuration errors, and infrastructure failures in internal logs; never expose directory hosts, DNs, passwords, or stack traces to API consumers.

### Expected HTTP responses

| Request | Expected HTTP | Response |
| --- | --- | --- |
| `GET /api/v1/contacts?name=An&limit=10` | 200 | JSON array of matching employees, up to 10 items. |
| `GET /api/v1/contacts?name=ZZZZ` | 200 | `[]` when there are no matches. |
| `GET /api/v1/contacts?name=A` | 400 | Keyword shorter than the 2-character minimum. |
| `GET /api/v1/contacts?name=An&limit=1000` | 400 | `limit` exceeds 50. |
| `GET /api/v1/contacts?name=*` | 400 | Wildcard characters from the client are not accepted. |
| `GET /api/v1/contacts` | 400 | Missing `name` parameter. |
| Directory unreachable and throws `NamingException` | 503 | Generic error message without exposing connection details. |

If the API is exposed internally within an enterprise, place HTTP authentication and authorization in front of the controller—for example, Spring Security restricted to groups authorized to view the directory—combined with rate limiting and appropriate auditing. **Binding with an LDAP service account does not authenticate the HTTP caller.**

## 9. Testing End-to-End from Directory to API

First verify that the directory contains data using `ldapsearch`. Then start the application with the environment variable providing the password (do not pass passwords directly on the command line if the shell records command history).

Once Spring Boot is running on your development machine with the endpoint at `localhost:8080`, send:

~~~bash
curl --get "http://localhost:8080/api/v1/contacts" \
  --data-urlencode "name=An" \
  --data-urlencode "limit=10"
~~~

Expected result when the LDIF data is loaded:

~~~json
[
  {
    "uid": "an",
    "fullName": "Nguyen Van An",
    "email": "an@example.org",
    "jobTitle": "Backend Developer"
  }
]
~~~

Run another query with no matches:

~~~bash
curl --get "http://localhost:8080/api/v1/contacts" \
  --data-urlencode "name=KhongTonTai"
~~~

Expect `[]`. Try `name=*` or `limit=1000` to observe the `400` error. If Spring Security is enabled in your environment, include the corresponding HTTP authentication headers in the `curl` examples.

**Note:** HTTP URLs are only for testing the application on `localhost`. When deploying for real users, expose the API over HTTPS with authentication and authorization policies; the connection **from the API to LDAP** must still be encrypted separately.

## 10. Test Matrix and Acceptance Criteria

Use a dedicated LDAP directory with deterministic fixtures for integration testing so tests do not depend on real HR data.

| Case | How to test | Expected result |
| --- | --- | --- |
| Valid schema | Load LDIF with `cn`, `sn`, and the object class chain. | Directory accepts both sample entries. |
| Missing schema attributes | Try creating `inetOrgPerson` without `sn`. | Directory schema validation rejects the entry. |
| Matching search term | `name=An` | Returns employee An from `ou=people`. |
| Not found | `name=KhongTonTai` | HTTP 200, JSON `[]`. |
| Missing optional data | Remove `title` from the fixture. | User is still returned, with `jobTitle` as `null` (unless the serializer is configured to omit nulls). |
| Branch isolation | Add a matching entry outside `ou=people`. | Entry outside the branch does not appear. |
| Result limit | Load more than 50 matching entries and send `limit=50`. | Returns at most 50 entries; server-side limits or policies may also apply. |
| Unsafe input | `name=*`, `name=(cn=*)`, `name=An) (|...` | Rejected with `400`; never becomes a different filter. |
| Keyword too short | `name=A` | HTTP 400. |
| Directory disconnected | Stop the test directory or block the test connection. | API returns a controlled error without exposing sensitive details. |
| Service account lacks `mail` read permission | Apply an ACL to the test account. | Attribute is omitted or query is denied depending on the ACL; never escalates privileges. |
| TLS verification | Use an untrusted certificate in the test environment. | Connection is rejected; application never downgrades to plaintext. |
| Data changes | Update An's `title`, then query again. | Returns the new value from the directory, unless caching is explicitly enabled. |

Unit tests can mock the query layer to verify valid/invalid inputs and DTO mapping. Integration tests must communicate with a real schema-aware directory, because mocks cannot catch `objectClassViolation`, ACL issues, search limits, or matching-rule differences across servers.

To verify repository behavior, write an integration test that calls `findByUid("an")` and asserts `getCommonName()` equals `Nguyen Van An`. If the repository query fails while `ldapsearch` succeeds, check the base DN, scope, annotation mappings, and service account permissions.

## 11. Troubleshooting Common Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `objectClassViolation` when adding an entry | Missing `cn`/`sn` or attribute disallowed by the object classes. | Check the LDIF and the `inetOrgPerson` schema on the server. |
| `No Such Object` | `ou=people` has not been created or base DN is wrong. | Check the DIT and the `spring.ldap.base` / `@Entry(base)` / `LdapQuery.base` combination. |
| `Invalid credentials` on startup or query | Wrong service account DN or password, or rejected by auth policy. | Verify the account and TLS; never print passwords to logs. |
| Found with `ldapsearch` but API returns `[]` | Wrong scope, base, filter, case/matching rule, or read permissions. | Compare filter, base DN, `ONELEVEL`, and ACLs; retest with the exact same Bind identity. |
| Results include entries from outside the branch | Base or scope is too broad. | Restrict to `ou=people` and check environment configuration. |
| Empty email or job title | Attribute missing, differently named, multi-valued, or hidden by ACL. | Read the entry again using the same service account. |
| Timeout or slow queries | Expensive substring search, missing indexes, or very large directory. | Review indexes, search scope, timeouts, rate limits, and pagination. |
| Sensitive data leaked via API | Returning entities directly or serializing all `Attributes`. | Use a DTO with a fixed list of public fields. |

## 12. Extending the Lab Once Stable

After the basic endpoint works reliably, you can extend it in practical directions:

1. **Multi-criteria search:** support department `ou` or user ID `uid`; clearly define when to use AND/OR, validate each parameter, and preserve access boundaries.
2. **True LDAP pagination:** use the directory's paged results mechanism and handle the cookie across pages. Do not simulate LDAP pagination by fetching everything and applying `skip/limit` in Java.
3. **Sorting and performance:** investigate server-side sorting if supported by the server; benchmark indexes on name queries at realistic data sizes.
4. **API authorization:** allow lookups only for authenticated users or groups; grant the LDAP service account least-privilege read access.
5. **Handling DN changes:** if extending the API to create/update profiles, use proper DN/ODM APIs and the Modify DN operation for RDN changes. Never construct DNs from raw user input or let a search API mutate directory data.
6. **Operational observability:** measure latency, TLS/LDAP error rates, result counts, and rate limits without logging passwords, filter values containing sensitive data, or full profiles unnecessarily.

## 13. Self-Assessment Questions

1. Why does an `inetOrgPerson` entry still require `cn` and `sn`?
2. If an employee has `uid=an`, what components make up their DN? Why is `uid` not automatically unique across the entire directory?
3. Why should the API return `ContactView` instead of serializing `DirectoryPerson`?
4. How do `SearchScope.ONELEVEL` and `SearchScope.SUBTREE` differ when employees are placed in nested sub-OUs?
5. Why must a substring filter using `*` distinguish application-defined wildcards from characters entered by the user?
6. Why is `countLimit(50)` insufficient for implementing proper pagination over a large directory?
7. Can a bound LDAP service account be treated as proof that the REST API caller is authenticated?
8. If `ldapsearch` returns data but the API returns nothing, which hypotheses should you check first?

**Expected outcome:** You have a directory with a valid schema and LDIF data, a Java object mapped to entries, an `LdapTemplate` query controlling scope and filters, and a REST API returning directory contacts via a DTO. When moving from lab to production, preserve TLS, ACLs, HTTP security, search limits, and integration tests.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry model, DN, object classes, and schema.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): the `inetOrgPerson` object class.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): syntax and escaping for LDAP filters.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM mapping and repositories.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapQueryBuilder`, and LDAP context configuration.
