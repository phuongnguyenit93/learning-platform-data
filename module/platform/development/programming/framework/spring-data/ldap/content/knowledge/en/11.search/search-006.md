# Limiting Result Count and Execution Time

A directory lookup feature using **Spring Data LDAP** often looks straightforward: accept a keyword, build an LDAP filter, call a repository or `LdapTemplate`, and return a list of users. However, if a user enters overly broad criteria, the directory holds hundreds of thousands of entries, or the connection is slow, a single Search can return too much data, consume server resources, and drag out HTTP response times.

LDAP supports limiting both **entry count** and **Search duration** directly in the request. Spring LDAP provides `LdapQueryBuilder.countLimit(...)`, `timeLimit(...)`, and `LdapTemplate` defaults. Yet these two limits are **not equivalent to pagination**, **do not control every type of timeout**, and can produce **incomplete results** that must be handled transparently.

This lesson belongs to the **Search** chapter of `SPRING_DATA_LDAP`. We will move from the `LDAP SearchRequest` model, DNs, scope, `objectClass`, and safe filters to Spring Boot configuration, Java examples, exception handling, directory testing, and API design that avoids presenting a truncated list as complete.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the LDAP protocol's `sizeLimit` from Spring LDAP/JNDI's `countLimit`, and understand the meaning of `0`.
2. Distinguish `SearchRequest.timeLimit` in LDAP (**seconds**) from `SearchControls.timeLimit` in Spring LDAP/JNDI (**milliseconds**).
3. Bound base, search scope, filter, returning attributes, count, and time in an `LdapQuery`.
4. Understand how `LdapTemplate` applies default limits when a query does not specify them.
5. Explain `sizeLimitExceeded (4)`, `timeLimitExceeded (3)`, and `adminLimitExceeded (11)`, as well as server-enforced limits.
6. Recognize the risk when `SizeLimitExceededException` is ignored: the client receives data **without knowing whether the list is complete**.
7. Separate Search limits from **TCP connect timeouts**, **socket/read timeouts**, and **HTTP request deadlines**.
8. Know when to switch from result caps to the **Simple Paged Results Control** instead of manually slicing a large list.
9. Design services/REST APIs and tests covering payload size, latency, partial results, ACLs, TLS, and filter injection.

## 2. Scenario: Directory Grows from a Few Users to Thousands of Entries

Suppose the directory has the following tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   ├── uid=mai
│   └── ... tens of thousands of employees
├── ou=contractors
│   └── ... contractors
└── ou=groups
    └── cn=engineering
~~~

A user entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
~~~

Suppose a client sends:

~~~http
GET /api/v1/people?sn=Nguyen&limit=50
~~~

The API wants to return at most 50 people with surname `Nguyen` inside the `ou=people` branch, without expanding into contractors or groups and without waiting indefinitely.

Without limits, a broad filter like `(objectClass=inetOrgPerson)` can make the LDAP server send huge numbers of entries. Specifying `countLimit(50)` caps the requested entry count; `timeLimit(2_000)` bounds Search duration at the Java API layer. Still, **a response with 50 people does not prove the entire directory has only 50 matching people**.

## 3. What Parameters Does an LDAP SearchRequest Have?

Per RFC 4511, a `SearchRequest` includes:

~~~text
SearchRequest
├── baseObject        DN where search begins
├── scope             base / one level / subtree
├── derefAliases      Alias dereferencing policy
├── sizeLimit         Maximum entries requested to be returned
├── timeLimit         Protocol search time limit (seconds)
├── typesOnly         Attribute names only or values as well
├── filter            Search condition
└── attributes        Attributes to be returned
~~~

Spring LDAP maps the main settings to `LdapQueryBuilder`.

| Component | Example | How does it reduce load? |
| --- | --- | --- |
| Base DN | `ou=people,dc=example,dc=org` | Avoids searching outside the directory branch. |
| Scope | `ONELEVEL` or `SUBTREE` | Avoids traversing unnecessary levels. |
| Filter | `(&(objectClass=inetOrgPerson)(sn=Nguyen))` | Restricts entries matching criteria. |
| Attribute selection | `uid,cn,sn,mail` | Avoids transferring all LDAP attributes. |
| Size/count limit | `50` | Sets a ceiling on entries returned for the request. |
| Search time limit | `2_000` ms in Spring LDAP | Limits Search processing/wait time at the Java API layer. |

**Search limits are one part of resource design**; they do not replace ACLs, API authorization, or filter escaping.

### Different scopes

| Scope | Coverage | Example |
| --- | --- | --- |
| `OBJECT` | Only the entry at the base DN. | Inspecting a specific entry. |
| `ONELEVEL` | Only direct children of the base. | Employees placed directly under `ou=people`. |
| `SUBTREE` | The base and all descendants. | Employees residing across multiple department OUs. |

If users are organized as `uid=lan,ou=engineering,ou=people,...`, a `ONELEVEL` query from `ou=people` **will not see** Lan; `SUBTREE` can. Do not switch to `SUBTREE` merely to "make an error go away" without evaluating data, ACLs, and how many entries will be scanned.

## 4. How Does LDAP SizeLimit Differ from Application countLimit?

### 4.1. The protocol sizeLimit field

RFC 4511 defines `SearchRequest.sizeLimit` as **the maximum number of entries the client requests the server to return**.

- `sizeLimit=50`: the client requests at most 50 entries.
- `sizeLimit=0`: **no client-requested size limit**.
- The server can still enforce **its own administrative limits**, stricter than the client's.
- The directory will not send matching entries that ACLs or search scope forbid.

**Do not interpret `0` as "force returning the entire directory."** It only removes the client-requested cap; the server can still reject or stop early when policy limits are reached.

### 4.2. countLimit in Spring LDAP

In Java:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(50)
        .where("objectClass").is("inetOrgPerson");
~~~

`countLimit(50)` requests at most 50 entries for the generated Search. A value of `0` places no application-level count limit at the query/template level, without disabling server limits.

**Not SQL `LIMIT/OFFSET`:** basic LDAP Search has no SQL offset. If a client sends the exact same filter with `countLimit(50)` a second time, it **does not automatically get the next 50 people**. Repeated calls may return the same set or a different set due to data changes or processing order.

### 4.3. countLimit and page size serve two different purposes

| Need | What to use? | What must not be assumed |
| --- | --- | --- |
| Prevent a single Search from returning too many entries | `countLimit` | Does not automatically create page 2. |
| Iterate through a large entry set page by page | Paged Results Control if supported by directory | Not a SQL offset. |
| Return a bounded list for UI | Limit + indicator "more results may exist" | No exact total count without computing/verifying it. |
| Sync all directory entries | Paging + checkpoints/reconciliation | No consistent snapshot from paging alone. |

## 5. Time Limits: Units Are Very Easy to Confuse

There are **two different units** to remember.

| Setting | Unit | Example |
| --- | --- | --- |
| `SearchRequest.timeLimit` in LDAPv3 (RFC 4511) | **Seconds** | `timeLimit=2` means 2 seconds. |
| JNDI `SearchControls.setTimeLimit(int)` | **Milliseconds** | `setTimeLimit(2_000)` means 2,000 ms. |
| `LdapQueryBuilder.timeLimit(int)` / `LdapTemplate.setDefaultTimeLimit(int)` | **Milliseconds** at Spring LDAP/JNDI layer | `timeLimit(2_000)` is 2 seconds. |
| `com.sun.jndi.ldap.connect.timeout` | Milliseconds per corresponding JNDI provider | `2000` is a 2-second connect timeout. |
| `com.sun.jndi.ldap.read.timeout` | Milliseconds per corresponding JNDI provider | `4000` is the provider read wait limit. |

**Do not write `.timeLimit(2)` intending to allow a 2-second Search:** in Spring LDAP/JNDI, `2` means 2 milliseconds. Nor should you pass `.timeLimit(2_000)` thinking it means "2,000 seconds."

### 5.1. Why is there a difference?

On the wire, LDAP `SearchRequest` stores `timeLimit` in **seconds**. Java JNDI uses `SearchControls` with a time field in **milliseconds**; Spring LDAP builds on top of that layer.

The provider translates between the two granularities. **Do not rely on a 1–100 ms limit to guarantee a system-wide deadline**, because protocol conversion, server scheduling, network delays, and timeout checks can vary. Instead of expecting "Search will definitely stop at exactly 100 ms," design layered timeouts and measure actual latency.

### 5.2. What does 0 mean?

- `timeLimit(0)`: sets no Search time limit at that configuration layer.
- The server may still have a `timelimit` or default policy.
- Socket/read timeouts and HTTP deadlines (if configured) can still abort the request.
- Do not leave `0` as "unlimited" for public Searches merely because the current dataset is small.

## 6. Configuring an LdapQuery with All Parameters

With Spring LDAP:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(50)
        .timeLimit(2_000) // milliseconds
        .attributes("uid", "cn", "sn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen");
~~~

Explanation:

1. `.base("ou=people")` is a base **relative to `spring.ldap.base=dc=example,dc=org`**.
2. `ONELEVEL` finds only people placed directly under that OU.
3. `countLimit(50)` caps the Search at 50 entries.
4. `timeLimit(2_000)` requests the Search not exceed that limit at the Java API layer.
5. `attributes(...)` retrieves only attributes used in the DTO, reducing payload size.
6. `.where(...).is(...)` builds the filter via Spring LDAP's API without concatenating raw input.
7. Base/scope/count/time/attributes options must be specified **before** starting filter criteria, following `LdapQueryBuilder` rules.

### Configuration order in the query builder

Write:

~~~java
LdapQuery valid = LdapQueryBuilder.query()
        .base("ou=people")
        .countLimit(25)
        .timeLimit(1_500)
        .where("uid").is(userInput);
~~~

Do not start with `.where("uid").is(...)` and then call `.countLimit(25)` on the same builder. The builder API restricts modifying non-filter parameters after filter construction begins.

## 7. Using SearchControls When an Explicit JNDI Interface Is Needed

Spring LDAP also allows passing `javax.naming.directory.SearchControls` into `LdapTemplate.search(...)` overloads.

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setCountLimit(50L);
controls.setTimeLimit(2_000); // milliseconds
controls.setReturningAttributes(
        new String[] {"uid", "cn", "sn", "mail"});
~~~

This style surfaces the JNDI fields clearly:

- `setCountLimit(long)` sets the entry count limit.
- `setTimeLimit(int)` sets the time limit **in ms**.
- `setReturningAttributes(...)` restricts the set of returned attributes.
- `setSearchScope(...)` restricts traversal depth.

You do not need to use `SearchControls` directly if `LdapQueryBuilder` already expresses everything required. **The two snippets above are two different ways to build a Search**, not two sets of limits to combine.

## 8. Configuring Default Limits on LdapTemplate

`LdapQueryBuilder` might omit count/time. In that case, `LdapTemplate` uses its configured defaults.

Per the Spring LDAP API documentation:

| LdapTemplate default | Unconfigured value | Meaning |
| --- | --- | --- |
| `defaultCountLimit` | `0` | No entry count limit set by the template. |
| `defaultTimeLimit` | `0` | No Search time limit set by the template. |
| `defaultSearchScope` | `SUBTREE` | Traverses the entire subtree by default. |
| `ignoreSizeLimitExceededException` | **`true`** | May ignore the exception when Search exceeds the size limit. |
| `ignorePartialResultException` | `false` | Does not ignore partial-result errors from referrals by default. |
| `ignoreNameNotFoundException` | `false` | Does not ignore nonexistent Search base errors by default. |

If an application runs public Searches without passing `countLimit` or `timeLimit`, defaults of `0/0` can make queries broader and slower than expected.

### 8.1. Java bean with default limits

~~~java
import javax.naming.directory.SearchControls;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration
public class BoundedLdapConfig {

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        LdapTemplate template = new LdapTemplate(contextSource);
        template.setDefaultCountLimit(100);
        template.setDefaultTimeLimit(3_000);
        template.setDefaultSearchScope(
                SearchControls.ONELEVEL_SCOPE);

        // For APIs that do not tolerate missing data, do not swallow error 4.
        template.setIgnoreSizeLimitExceededException(false);
        template.setIgnorePartialResultException(false);
        return template;
    }
}
~~~

The example assumes this bean is the **primary `LdapTemplate`** of the application. If Spring Boot also auto-configures an `LdapTemplate`, inspect the active beans and injection/repository wiring so another template with `0/0` limits is not inadvertently used.

Limits on `LdapTemplate` are **defaults**: an individual query with `countLimit(20)` or `timeLimit(1_000)` can override each value. Sensitive services should declare limits explicitly so policy does not depend on whichever bean happens to be injected.

### 8.2. Via Spring Boot configuration

In Spring Boot versions offering corresponding template properties, you can choose a policy that does not swallow limit exceptions:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
    template:
      ignore-size-limit-exceeded-exception: false
      ignore-partial-result-exception: false
      ignore-name-not-found-exception: false
~~~

The `ignore-*` entries control how `LdapTemplate` handles certain exceptions; **they do not set per-query `countLimit` and `timeLimit`**. Set count/time in `LdapQueryBuilder` or explicitly on `LdapTemplate`.

Depending on your Spring Boot version, verify property support and auto-configured beans. Do not let an unrecognized property create the false impression that "Search is already bounded."

## 9. Often Overlooked: SizeLimitExceededException Can Be Ignored

This part requires special caution.

`LdapTemplate.setIgnoreSizeLimitExceededException(true)` is the **default documented in Spring LDAP Javadoc**. If the directory/JNDI throws `SizeLimitExceededException` while this option is enabled, `LdapTemplate` can ignore the exception and return **the entries collected before hitting the limit**.

For a UI offering "quick preview of up to 50 people," returning a bounded subset may be acceptable **if the API contract clearly states it is not a complete list**. However, for an employee-sync API or a check asking "how many people match the condition?", ignoring the error can lead to wrong conclusions.

### Example of incomplete results

~~~text
Directory has 120 entries matching the filter.
Client sets countLimit = 50.
Directory/JNDI returns only 50 entries and reports the limit.
LdapTemplate ignoreSizeLimitExceededException = true.
Service receives a List with 50 entries.
~~~

**You must not conclude the directory has exactly 50 people.** Nor can business logic reliably infer "there is a next page" solely from list size: ordering and exception behavior depend on the server and provider.

### Three contract designs

| Purpose | Handling approach | Warning |
| --- | --- | --- |
| Quick lookup, "display at most N" | Can return up to N and label it as a bounded set. | Do not claim results are complete. |
| Data export/report requiring completeness | `ignoreSizeLimitExceededException=false`, or use paging. | On limit, report an error/incomplete status. |
| Syncing the entire directory | Paged Results Control or server-supported mechanism. | Track cookies, scope, time, retries, and concurrent changes. |

### 9.1. What if the list has exactly N items?

Suppose `countLimit=50` and Search actually returns 50 items with no exception. We still **have not proved** only 50 matching entries exist: the client may have stopped at the cap, and the directory may hold a 51st entry.

A response flag can be named `limitReached` or `mayBeTruncated`, but it must be documented accurately:

~~~json
{
  "limit": 50,
  "returned": 50,
  "mayBeTruncated": true
}
~~~

**`mayBeTruncated=true` does not guarantee more entries exist.** Nor should you set `complete=true` if `SizeLimitExceededException` or `PartialResultException` was ever ignored.

### 9.2. For workflows requiring complete data

For workflows identifying all employees to transfer groups or synchronize systems, **fail closed**:

- Do not ignore limit/time/referral exceptions outside policy.
- Do not commit a batch as "fully synced" when only a subset of entries was received.
- Do not infer total counts from `results.size()` of a bounded query.
- Use directory-supported pagination with checkpoints/reconciliation.

## 10. LDAP Result Codes When Limits Are Exceeded

LDAP defines distinct result codes:

| Code | Name | Common meaning |
| ---: | --- | --- |
| `0` | `success` | Search completed per applied conditions/semantics; may return 0 entries. |
| `3` | `timeLimitExceeded` | Server exceeded the Search time limit. |
| `4` | `sizeLimitExceeded` | Search exceeded the entry count limit; partial results may have been returned. |
| `11` | `adminLimitExceeded` | Server enforced another administrative limit. |
| `10` | `referral` | Another target exists to handle per policy. |
| `32` | `noSuchObject` | Base DN/target entry does not exist or could not be resolved. |
| `50` | `insufficientAccessRights` | Bind DN lacks Search/read permission for the data. |

**There is no rule that "hitting N records always returns code 4."** Depending on the server, query, client/server limits, and whether more matching entries remain, responses can vary. Tests should not assert a single code when conditions are not tightly controlled.

### ResultCode and Java exceptions

| Layer | Examples |
| --- | --- |
| LDAP server | `sizeLimitExceeded (4)`, `timeLimitExceeded (3)`. |
| JNDI | `javax.naming.SizeLimitExceededException`, `javax.naming.TimeLimitExceededException`. |
| Spring LDAP | `org.springframework.ldap.SizeLimitExceededException`, `org.springframework.ldap.TimeLimitExceededException`. |
| HTTP API | `SEARCH_LIMIT_EXCEEDED`, `DIRECTORY_SEARCH_TIMEOUT` errors per contract. |

Spring LDAP typically **translates JNDI checked exceptions into unchecked exceptions**. Do not parse error strings like `"LDAP error code 4"` or return raw `getMessage()` to clients.

When limited, the server may have sent several `SearchResultEntry` messages **before** the `SearchResultDone` error. The application must not treat a received list as "complete" without checking completion status.

## 11. A Search Can Time Out at Multiple Layers

Separate these clearly:

~~~mermaid
flowchart TD
    A["HTTP request arrives at API"] --> B["Application deadline / rate limit"]
    B --> C["LDAP connection: DNS/TCP/TLS/Bind"]
    C --> D["Connect timeout"]
    C --> E["Socket/Read timeout"]
    C --> F["LDAP SearchRequest"]
    F --> G["sizeLimit/countLimit"]
    F --> H["Search timeLimit"]
    F --> I["Server-side limits/ACL"]
    D --> J["Classify error by layer"]
    E --> J
    G --> J
    H --> J
    I --> J
    J --> K["HTTP response/incomplete warning"]
~~~

### 11.1. Search time limit does not cover TCP/TLS

`timeLimit(2_000)` bounds the Search duration at the LDAP/JNDI API level; it is not an absolute deadline covering:

- DNS lookup and TCP connection.
- TLS handshake or Bind.
- Network waits when the server sends no response.
- Application mapping/serialization steps.
- Multiple consecutive Searches within one HTTP request.

Therefore, **never claim the API is guaranteed to respond within 2 seconds** just because the Search time limit is 2,000 ms.

### 11.2. Timeouts in the JNDI provider

In environments using the JDK's standard JNDI LDAP provider, you can configure:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "2000"
      "[com.sun.jndi.ldap.read.timeout]": "4000"
~~~

The meaning of `com.sun.jndi.ldap.*` depends on the provider/JDK implementation, **not standard LDAP protocol properties**. Check property binding and actual `ContextSource` environment values in your Spring Boot/JDK version. If `spring.ldap` is already configured elsewhere, **merge the keys under a single YAML branch**; do not declare duplicate `spring:` or `ldap:` blocks side by side.

- `connect.timeout`: provider-level connection wait limit.
- `read.timeout`: provider-level socket response/read wait limit.
- `timeLimit(...)`: limit on the Search operation.
- HTTP/server deadline: overall business-flow limit enforced by application/infrastructure.

For applications querying multiple LDAP regions, the overall deadline should stay under the HTTP SLA, with each step's limit fitting inside the total budget. Measure with integration tests; do not mechanically sum timeouts and promise a hard max latency under all conditions.

### 11.3. Measuring actual execution time

You can measure at the service layer:

~~~java
long started = System.nanoTime();
try {
    return ldapTemplate.search(query, mapper);
} finally {
    long durationNanos = System.nanoTime() - started;
    // Record duration in metrics/observability;
    // do not log sensitive DNs or attributes.
}
~~~

This is **application-observed elapsed time**, including all work performed by the call. It does not replace `timeLimit` and does not cancel a stalled Search. With Micrometer/Spring Boot Actuator, you can name a metric `directory.search.duration` tagged by operation, outcome, and region, avoiding UIDs as tags due to cardinality and privacy risks.

## 12. Designing a Practically Bounded Lookup Service

A directory API allows searching only by surname, returns at most 50 entries, and does not let clients specify an unlimited timeLimit. The following service uses `LdapTemplate` and keeps base/scope/time/count choices on the server side.

`api/PersonSummary.java`:

~~~java
package com.example.directory.api;

public record PersonSummary(
        String uid,
        String fullName,
        String surname,
        String email
) {}
~~~

`api/BoundedPeopleResponse.java`:

~~~java
package com.example.directory.api;

import java.util.List;

public record BoundedPeopleResponse(
        List<PersonSummary> items,
        int requestedLimit,
        boolean mayBeTruncated
) {}
~~~

`service/PeopleSearchService.java`:

~~~java
package com.example.directory.service;

import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import com.example.directory.api.BoundedPeopleResponse;
import com.example.directory.api.PersonSummary;

@Service
public class PeopleSearchService {

    private static final int MAX_PAGE_SIZE = 50;
    private static final int SEARCH_TIME_MS = 2_000;

    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public BoundedPeopleResponse findBySurname(
            String surname, int requestedLimit) {

        if (surname == null || surname.isBlank()
                || surname.strip().length() > 100) {
            throw new IllegalArgumentException("Invalid surname");
        }
        if (requestedLimit < 1 || requestedLimit > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Invalid result limit");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(requestedLimit)
                .timeLimit(SEARCH_TIME_MS)
                .attributes("uid", "cn", "sn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname.strip());

        // Configure LdapTemplate NOT to swallow SizeLimitExceeded
        // if the use case needs to know that Search exceeded the limit.
        List<PersonSummary> found = ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                value(attrs, "uid"),
                                value(attrs, "cn"),
                                value(attrs, "sn"),
                                value(attrs, "mail"))
        );

        // Reaching the exact cap does NOT guarantee more results exist.
        // It only indicates completeness cannot yet be concluded.
        boolean mayBeTruncated =
                found.size() >= requestedLimit;

        return new BoundedPeopleResponse(
                List.copyOf(found),
                requestedLimit,
                mayBeTruncated
        );
    }

    private static String value(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : (String) attr.get();
    }
}
~~~

### Reading the example layer by layer

1. **Validated input:** `requestedLimit` is within `1..50`; `0` cannot be passed to bypass the limit.
2. **Fixed search base:** the client cannot pick arbitrary `dc` or `ou` branches.
3. **Explicit scope:** `ONELEVEL` prevents accidentally scanning child OUs.
4. **Safe filter builder:** `is(surname.strip())` escapes the value properly via the API, preventing LDAP filter injection.
5. **Per-request limits:** count/time do not depend on template defaults.
6. **Public attributes only:** does not request `userPassword` or unnecessary metadata.
7. **No false completeness claim:** `mayBeTruncated` turns `true` when the maximum number is returned, without claiming a next page exists.

**Important:** if the template is configured with `ignoreSizeLimitExceededException=false` and the directory throws the exception, the method above **does not return `BoundedPeopleResponse`** and lets the error propagate to the handler. That is intentional for APIs that refuse to silently truncate results. Do not catch the exception and return an empty list.

### Note: do not call this pagination

Even though the record represents a "bounded response," `countLimit` **creates no offset or cookie**. A client wanting "page 2" cannot simply raise `requestedLimit` to 100 or replay the same query. If the product needs multiple pages, use real paging as described in section 15.

## 13. Controller and Search Error Handling

`web/PeopleSearchController.java`:

~~~java
package com.example.directory.web;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.directory.api.BoundedPeopleResponse;
import com.example.directory.service.PeopleSearchService;

@RestController
@RequestMapping("/api/v1/people")
public class PeopleSearchController {

    private final PeopleSearchService service;

    public PeopleSearchController(PeopleSearchService service) {
        this.service = service;
    }

    @GetMapping
    public BoundedPeopleResponse findBySurname(
            @RequestParam String sn,
            @RequestParam(defaultValue = "25") int limit) {
        return service.findBySurname(sn, limit);
    }
}
~~~

Example:

~~~http
GET /api/v1/people?sn=Nguyen&limit=25
~~~

If the query finds only one matching person, sample response:

~~~json
{
  "items": [
    {
      "uid": "lan",
      "fullName": "Nguyen Thi Lan",
      "surname": "Nguyen",
      "email": "lan@example.org"
    }
  ],
  "requestedLimit": 25,
  "mayBeTruncated": false
}
~~~

Here only **one entry is returned**, so `mayBeTruncated=false` because `1 < 25`. If **all 25 entries** are returned, `mayBeTruncated` becomes `true` under this implementation.

### 13.1. Controlled error mapping

~~~java
package com.example.directory.web;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DirectorySearchErrorHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalidSearch() {
        return ResponseEntity.badRequest().body(
                new ApiError(
                        "INVALID_SEARCH",
                        "Search parameters are invalid"));
    }

    @ExceptionHandler(SizeLimitExceededException.class)
    public ResponseEntity<ApiError> tooBroad() {
        return ResponseEntity.status(
                HttpStatus.UNPROCESSABLE_ENTITY).body(
                new ApiError(
                        "SEARCH_LIMIT_EXCEEDED",
                        "Narrow the search criteria"));
    }

    @ExceptionHandler(TimeLimitExceededException.class)
    public ResponseEntity<ApiError> timedOut() {
        return ResponseEntity.status(
                HttpStatus.GATEWAY_TIMEOUT).body(
                new ApiError(
                        "DIRECTORY_SEARCH_TIMEOUT",
                        "Directory search timed out"));
    }
}
~~~

These are **suggested HTTP codes for the example's contract**; there is no rigid mapping from LDAP result codes to HTTP statuses. In a real project, also handle `PartialResultException`, server unavailable, TLS errors, refused connections, and authorization failures. Never return raw `exception.getMessage()`: LDAP diagnostics can leak DNs, hostnames, or infrastructure details.

### 13.2. Do not hide partial-result situations

| Scenario | Desired behavior |
| --- | --- |
| Query returns 7 entries, limit 25, no error | Safe to return 7 entries; within the executed Search scope, no limit was hit. |
| Query returns 25 entries, limit 25, no error | Return data with `mayBeTruncated=true`; unknown whether a 26th entry exists. |
| Server reports size limit exceeded | Do not silently claim completeness; return error or partial only if API explicitly defines it. |
| Server reports time limit exceeded | Do not turn into `[]`; return error/partial per policy. |
| Unfollowed referral | Do not mark cross-region results as complete. |
| ACL hides entries | Do not infer "does not exist" solely from empty results. |

## 14. Four Limits to Design Together

Setting count and time alone is not enough. An effective search design combines:

~~~mermaid
flowchart LR
    A["LDAP Directory"] --> B["Base + Scope"]
    B --> C["Selective filter"]
    C --> D["Attribute projection"]
    D --> E["Count + Search time limit"]
    E --> F["Network timeout + HTTP deadline"]
    F --> G["Result DTO + completeness status"]
~~~

### 14.1. Limiting the base DN

If the application only manages `ou=people`, Searches do not need to start at `dc=example,dc=org` when groups, service accounts, and other OUs also live there. Narrowing the base also helps enforce ACLs and data boundaries.

### 14.2. Limiting the scope

`ONELEVEL` fits when user entries sit directly under `ou=people`. `SUBTREE` fits hierarchies with child OUs, provided indexes and resource caps are verified.

### 14.3. Selective and indexed filters

- Use `(&(objectClass=inetOrgPerson)(uid=lan))` for specific user ID lookups.
- For surname searches, `(sn=Nguyen)` can yield many results; count/time limits are essential.
- Prefix/wildcard filters like `(cn=Ng*)` tend to match far more entries than equality; permit them only under explicit policy.
- LDAP indexes on `uid`, `cn`, `sn`, or frequently queried attributes can cut latency; indexing depends on directory capabilities and configuration.

Never pass a raw filter provided by an HTTP client directly just to "go faster." Use `LdapQueryBuilder.where(...).is(...)` or filter classes to escape values per RFC 4515.

### 14.4. Attribute projection

~~~java
.attributes("uid", "cn", "sn", "mail")
~~~

reduces payload size and avoids mapping unused attributes. However, it is **not a security control replacing ACLs**: the Bind account must still only be granted read access to approved attributes, and the service must map into a public DTO.

## 15. When Do You Need Simple Paged Results Control?

Suppose an admin tool is authorized to **browse 20,000 employees**. Setting `countLimit(50)` and calling the exact same query 400 times **is not paging**.

LDAP provides an optional **Simple Paged Results Control** (RFC 2696): the client requests a page size, and the server returns entries plus an **opaque cookie** to resume the query. The client sends that cookie in the next request until the server signals completion.

~~~mermaid
sequenceDiagram
    participant C as Spring LDAP client
    participant D as LDAP server
    C->>D: Search + paged control(size=50, cookie=empty)
    D-->>C: Page 1 + cookie A
    C->>D: Search + paged control(size=50, cookie A)
    D-->>C: Page 2 + cookie B
    C->>D: Search + paged control(size=50, cookie B)
    D-->>C: Final page + empty cookie
    Note over C: Total count is only complete after all pages succeed
~~~

### 15.1. Paging rules

- The directory must **support the corresponding control**; not all servers support it identically.
- The server-returned cookie is **opaque** control state: do not decode, modify, or treat it as a page number.
- Maintain **the same underlying LDAP connection** across the paging sequence when required by Spring LDAP's processor/provider; Spring LDAP docs explain using `SingleContextSource`.
- Every page must remain subject to resource caps, call limits, timeouts, and ACLs.
- If the directory changes between pages, standard paging **does not guarantee a consistent snapshot**.
- Do not store or write cookies to public logs; if exposed over HTTP, wrap/sign/bind them to the filter, caller, scope, and expiry per policy.
- On connection loss or cookie expiration, never mark the sync job complete; retry or restart according to a defined workflow.

Spring LDAP includes classes supporting paged search (such as `PagedResultsDirContextProcessor` or the corresponding API in your version's docs). **Class names, deprecation status, and processor signatures vary across versions**; check the documentation of your installed Spring LDAP release before copying paging snippets.

### 15.2. countLimit and paging can interact

Do not set a tiny overall `countLimit` and expect paging to deliver all pages. Servers may combine request limits, control limits, and administrative limits differently. Specifically test:

1. Page size `50` with the target Search scope/filter.
2. Server limits across the overall request/session.
3. Cookie handling after each page.
4. Size/time limit errors occurring on an intermediate page.
5. Total collected entries and potential duplicates when data changes mid-scan.

**Do not use `countLimit` as a substitute for `pageSize`.** The two parameters have different semantics.

## 16. Do Queries via Spring Data LDAP Repository Automatically Apply Limits?

A typical entity:

~~~java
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

    // Getters/setters in a real application.
}
~~~

Repository:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);
}
~~~

In this entity, the Java field `surname` maps to the LDAP attribute `sn`; derived query methods can rely on that mapping.

**Do not assume every repository method automatically enforces count/time limits, pagination, or HTTP timeouts.** Spring Data LDAP execution behavior and repository features vary by version. For endpoints requiring precise Search controls, use `LdapTemplate` explicitly as in section 12 or configure repository defaults and test the wiring.

Even if `LdapTemplate` defaults apply to repositories, verify that the repository actually uses **the intended template/`ContextSource`**, especially when the system connects to multiple LDAP servers or Bind accounts.

### When to use a repository and when to use LdapTemplate?

| Need | Suitable choice |
| --- | --- |
| Fetch one entity by known DN/identifier | Repository or `LdapTemplate.findByDn`. |
| Directory query needing explicit base/scope/count/time/attributes | `LdapQueryBuilder` with `LdapTemplate.search`. |
| Search fetching very large sets | Paged Results Control / dedicated workflow. |
| Entity-based entry CRUD | Repository/ODM, with proper schema and ACLs. |
| Low-level LDAP control, custom controls | `LdapTemplate`/JNDI with supported APIs. |

## 17. Separating Search Limits from UI/API Limits

An HTTP request from a client:

~~~http
GET /api/v1/people?sn=Nguyen&limit=1000000
~~~

must never be forwarded straight into `.countLimit(1_000_000)`.

Recommended policy:

- Enforce a server-side ceiling, e.g., **50 people/request** for interactive lookups.
- Return **400 Bad Request** if the client requests outside the allowed range, or apply explicit clamping in the contract.
- Limit length/quality of search terms and reject overly broad filters.
- Never allow clients to supply `baseDn`, `searchScope`, or unlimited timeouts.
- Enforce HTTP authentication/authorization, rate limiting, and anti-scraping protections.
- Use DTOs containing only public attributes; omit DNs, passwords, or unnecessary internal data.
- Attach a request ID to errors; never expose Bind DNs or server LDAP diagnostics.

### What if you want to show "how many people exist"?

`countLimit` is not a full-count query. If the UI needs an exact total, design a dedicated counting strategy considering cost, latency, and data-protection policies. Never treat `items.size()` after capping at 50 as an exact `totalCount`.

## 18. Testing Directly with ldapsearch

In a test directory, you can use the LDAP CLI to cross-check Spring LDAP behavior. Assume service account `cn=svc-reader,ou=service,dc=example,dc=org` has Search permission in `ou=people` and the server supports LDAPS.

### 18.1. Limiting entry count and time

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  -z 10 -l 3 \
  "(&(objectClass=inetOrgPerson)(sn=Nguyen))" \
  dn uid cn sn mail
~~~

In OpenLDAP `ldapsearch`:

- `-z 10`: requests a size limit of **10 entries**.
- `-l 3`: requests a time limit of **3 seconds**.
- `-s one`: only direct child entries of the base.
- `-W`: prompts for password securely instead of putting the password on the command line.

**Unit comparison:** `ldapsearch -l 3` is **3 seconds**, whereas Spring LDAP `.timeLimit(3_000)` is **3,000 milliseconds**. Both target nominally equivalent durations, though provider/server handling may differ.

### 18.2. Testing a limit smaller than the matching count

If the fixture has at least 20 people with surname `Nguyen`:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  -z 3 \
  "(&(objectClass=inetOrgPerson)(sn=Nguyen))" \
  dn uid cn
~~~

The output may print several entries followed by a size-limit status. **Not every server formats error lines identically**, so inspect both the exit status/diagnostic and the received entries.

### 18.3. Testing search scope

If `uid=mai,ou=engineering,ou=people,dc=example,dc=org` exists, compare:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=mai)" dn uid
~~~

with `-s sub`. ONELEVEL misses the entry in the grandchild OU, whereas SUBTREE can find it if ACLs and filter allow. Do not blame count/time limits when the real issue is the wrong search scope.

## 19. Integration Testing with a Large-Fixture Directory

To verify limits, use a test LDAP server with the `inetOrgPerson` schema and create a controlled dataset (e.g., 120 entries sharing `sn` under `ou=people`).

### 19.1. Test case matrix

| Test case | Expected behavior |
| --- | --- |
| 5 matching entries, `countLimit=50` | Returns all 5 if no error; does not hit cap. |
| 120 matching entries, `countLimit=50` | Receives no more than 50 entries; may throw exception depending on config. |
| Exactly 50 matching entries, `countLimit=50` | Does not claim no more results exist; sets truncation flag. |
| Server admin limit smaller than client limit | Receives server limit; do not raise client limit to bypass policy. |
| `timeLimit=2_000` | Verify value is passed in correct unit; outcome depends on server speed. |
| Search genuinely slower than server limit | If server reports timeout, do not return partial data as complete. |
| Nonexistent Search base | Distinguish `noSuchObject` from 0 matching entries. |
| ONELEVEL under `ou=people` | Does not see entries in grandchild OUs. |
| SUBTREE under `ou=people` | Sees entries in grandchild OUs per ACLs. |
| Client passes limit=0 or >50 | Service rejects before calling LDAP. |
| Client passes filter injection payload | Value is escaped or rejected by validation. |
| Reader account lacks permission for one attribute | Omits that attribute; does not escalate privileges. |
| Unhandled referral | Does not mark results as complete. |
| Server stopped before request | Connection error, not treated as an empty Search. |
| Invalid TLS certificate | Connection fails, never falls back to plaintext. |
| Read timeout shorter than server response time | Client/provider-level error, do not fabricate `LDAP 3`. |
| HTTP request exceeds deadline | Returns appropriate error/timeout and cleans up resources. |
| Multi-page Paged Results | Handles cookies properly, neither skips pages nor mistakes count limit for paging. |

### 19.2. Record limit test

A JUnit 5 example with Spring Boot Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

@SpringBootTest
class BoundedSearchIntegrationTest {

    @Autowired LdapTemplate ldapTemplate;

    @Test
    void neverReturnsMoreThanConfiguredCount() {
        // Fixture has at least 20 people with sn=Nguyen.
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .countLimit(3)
                .timeLimit(2_000)
                .where("sn").is("Nguyen");

        try {
            List<String> results = ldapTemplate.search(
                    query,
                    (AttributesMapper<String>) attrs ->
                            (String) attrs.get("cn").get()
            );
            assertTrue(results.size() <= 3);
        } catch (SizeLimitExceededException expectedWhenNotIgnored) {
            // Some configurations intentionally throw an error when hitting the limit.
            // This is NOT a complete Search result.
        }
    }
}
~~~

This test verifies **never returning more than the limit**, while allowing strict configurations that throw an exception. However, to ensure proper error handling, you must have **separate tests** for the exception/HTTP paths instead of catching the exception and passing every case.

Without enough entries, the test does not truly exercise the limit. Prepare a fixture larger than the cap and run with the actual reader Bind DN.

### 19.3. HTTP error routing tests

Write MockMvc/handler tests:

- Request `limit=0` → HTTP 400 without calling LDAP.
- Request `limit=5000` → HTTP 400 without calling LDAP.
- Mock `SizeLimitExceededException` → `SEARCH_LIMIT_EXCEEDED` error, **not** HTTP 200 with an empty list.
- Mock `TimeLimitExceededException` → `DIRECTORY_SEARCH_TIMEOUT` error, without leaking internal diagnostics.
- Exactly 50 entries → `mayBeTruncated=true`, without setting `totalCount=50`.
- When server is unavailable → directory error response, not "user not found."

### 19.4. Timeout testing should not rely on luck

Do not write a test asserting "server must emit `timeLimitExceeded` within 1 ms" and treat fast Searches as broken code. LDAP wire time limits are specified in seconds, and JNDI/provider and server enforcement can have coarser granularity.

To test timeout policies:

1. Unit test asserting `query.timeLimit() == 2_000`.
2. Integration tests measuring responses under sufficient data and load; do not demand millisecond-exact cutoffs.
3. Separate tests for `TimeLimitExceededException` at the service/handler layers.
4. Connect/read timeout tests using controlled simulated network conditions.
5. Never run fault injection against a directory with real users.

## 20. Common Mistakes and Misconceptions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `.timeLimit(2)` intending 2 seconds | API-layer limit is only 2 ms. | Use `.timeLimit(2_000)`. |
| `countLimit(0)` to "fetch everything safely" | No client limit; server still has limits. | Set an appropriate cap; use paging for large data. |
| Re-running the same query to get "next page" | May repeat the same entries. | Use Paged Results Control/cookies if supported by server. |
| Ignoring `SizeLimitExceededException` and reporting completion | May act on incomplete lists unknowingly. | Choose strict policy or return explicitly bounded results. |
| Using `results.size()` as total directory count | Miscounts when hitting cap or with remaining pages. | Design a dedicated count mechanism as required. |
| Setting `SearchScope.SUBTREE` at domain root for every API | Traverses too many OUs and entries. | Narrow base and scope. |
| Using only Search timeout | Connect/TLS/network stalls still hang. | Combine connect/read timeouts and API deadlines. |
| Blindly enabling ignore partial result | May silently miss entries across referrals. | Flag partial results or handle topology safely. |
| Allowing clients to send raw LDAP filters | Injection risk, overly broad queries. | `LdapQueryBuilder`, attribute allowlist, validation. |
| Demanding full results by raising limits indefinitely | Heavy server load, may breach admin policy. | Indexes, filters, paging, batching. |
| Catching all exceptions and returning `[]` | Hides outages and causes wrong business decisions. | Classify errors, fail closed when completeness is required. |
| Skipping attribute projection altogether | Large payloads, may expose unneeded attributes. | Select only fields used in DTOs and enforce ACLs. |
| Testing only on a 2-entry fixture | Cannot verify limits or timeouts. | Test with large datasets and controlled fault injection. |
| Treating 50 returned entries as the first 50 in stable order | LDAP Search does not guarantee ordering by default. | If order is required, use controlled server/client sorting and test it. |

## 21. Balancing Limits with Security and Operability

Data limits not only improve speed but also reduce **directory scraping and resource exhaustion**:

- Allow only authenticated, authorized clients to call Search endpoints.
- Apply rate limiting, quotas, and monitoring for repeated or broad wildcard queries.
- Bind with a **read-only** account whose ACL grants only approved attributes.
- Use **LDAPS** or **StartTLS completed before Simple Bind**, verifying CA and hostname.
- Never let clients pick arbitrary base DNs or referral destinations.
- Use query/filter builders to escape special characters per RFC 4515.
- Map only public fields to DTOs; never return `userPassword`, metadata, or sensitive DNs.
- Track timeout rates, `sizeLimitExceeded`, `adminLimitExceeded`, and cap hits; never log raw filters containing unredacted personal data.
- Base LDAP index tuning on before/after baselines; raising connection counts or timeouts indefinitely will not fix inefficient filters.

### Deployment checklist

| Requirement | Acceptance criterion |
| --- | --- |
| Count limit | Every public Search has a non-zero cap that clients cannot raise arbitrarily. |
| Search time | `timeLimit` is passed in **milliseconds** in Java. |
| Network timeout | Connect/read timeouts verified for the JDK/provider. |
| Application deadline | Overall HTTP request/workflow budget exists independently of LDAP Search. |
| Base/scope | Searches only the required branch and depth. |
| Filter | Valid criteria, safely escaped values, indexed where appropriate. |
| Projection | Requests only attributes genuinely needed. |
| ACLs | Service account can read only permitted data. |
| Exception policy | Does not swallow size/time/partial errors when contract requires complete data. |
| Completeness | Results hitting the cap are never claimed to be "all entries." |
| Paging | When reading multiple pages, cookies and connections are handled properly. |
| Observability | Count/latency/error metrics and request IDs exist without logging secrets. |
| Integration tests | Include datasets larger than the cap plus server/network/ACL scenarios. |

## 22. Hands-On Exercises

**Exercise 1 — Timeout units.** Write two Java snippets expressing a 3-second Search intent using `LdapQueryBuilder` and `SearchControls`. Explain why `ldapsearch -l 3` does not use the same numeric unit as `.timeLimit(3_000)`.

**Exercise 2 — Bounded results.** Create 120 `inetOrgPerson` entries with `sn=Nguyen` in a test directory. Run a Search with `countLimit(50)`. Observe the list and codes/exceptions per template configuration, and explain why you cannot set `total=50`.

**Exercise 3 — Ignore vs. strict.** Compare `setIgnoreSizeLimitExceededException(true)` and `false` on the same directory. List pros and cons of each mode for a quick-lookup UI vs. a data-sync job.

**Exercise 4 — Search scope.** Move an employee into `ou=engineering,ou=people`. Compare ONELEVEL and SUBTREE; determine the narrowest base/scope that meets requirements.

**Exercise 5 — Bounded API.** Build `GET /api/v1/people?sn=...&limit=...`, accepting `limit` from 1 to 50 only. When a client sends 0 or 5000, the API returns 400 before touching LDAP.

**Exercise 6 — Layered timeouts.** Configure Search `timeLimit=2_000`, connect timeout 2,000 ms, and read timeout 4,000 ms. Simulate an unresponsive server and distinguish LDAP-returned exceptions from client-detected socket errors.

**Exercise 7 — Paging.** Test Simple Paged Results Control with page size 25 on a directory of 120 people, reading cookies until completion and verifying zero omissions or duplicates in a static environment. Then modify data between two pages and discuss consistency.

**Exercise 8 — Security.** Build an equality filter on `sn` from HTTP input using `LdapQueryBuilder`, restrict Search to `ou=people`, and select four returning attributes. Prove the API never exposes `userPassword` even if requested by the client.

## 23. Self-Review Questions

1. Does `SearchRequest.sizeLimit=0` force the LDAP server to return unlimited entries?
2. Is Spring LDAP's `countLimit` equivalent to SQL `LIMIT/OFFSET`?
3. Why does `timeLimit(2000)` in Java differ from `SearchRequest.timeLimit=2000` on the wire?
4. What unit does `SearchControls.setTimeLimit` use?
5. Why does an API with a Search time limit still need connect and read timeouts?
6. How do `ONELEVEL` and `SUBTREE` differ when users reside in child OUs?
7. Why does a query returning 50 entries with `limit=50` not prove a next page exists?
8. Why can `LdapTemplate` return a truncated list when ignore-size-limit is enabled?
9. Does `sizeLimitExceeded (4)` always occur whenever the returned count equals the cap?
10. How does `timeLimitExceeded (3)` differ from a TLS/TCP timeout?
11. Does `adminLimitExceeded (11)` reflect a client policy or a server policy?
12. Why does choosing `attributes("uid","cn","mail")` not replace ACLs?
13. Why must `results.size()` of a bounded query never be treated as the exact total?
14. What does Simple Paged Results Control use cookies for?
15. Does paging guarantee a consistent snapshot if entries change between pages?
16. If a referral is encountered and the client does not follow it, can a topology-wide Search be considered complete?
17. Which fields should be recorded in metrics/logs without exposing personal data?
18. What should you test to ensure the API never hangs indefinitely when the server stops responding?

**Takeaway:** Search limits should be designed around **base + scope + filter + attributes + countLimit + timeLimit**, alongside **connect/read timeouts, HTTP deadlines, and incomplete-result policies**. In Spring LDAP/JNDI, `timeLimit` uses **milliseconds**, whereas LDAP `SearchRequest` uses **seconds**. **`countLimit` is not pagination**; when hitting a limit or encountering partial errors, never claim the entire directory has been read.

### References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest.sizeLimit`, `timeLimit` (seconds), `SearchResultDone`, and resultCodes.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): cookie-based LDAP paging.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder` and base/scope/count/time/attributes parameters.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `countLimit`, `timeLimit`, `attributes`, and safe filters.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): default count/time/scope and `ignoreSizeLimitExceededException`.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): template default limits.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): Simple Paged Results, cookies, and connection lifecycle.
- [Java SE — SearchControls API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): `setCountLimit` and `setTimeLimit` (milliseconds).
- [Oracle JNDI — Time Limit](https://docs.oracle.com/javase/tutorial/jndi/ops/timelimit.html): meaning of Search timeout in JNDI.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.ldap.base-environment` and `spring.ldap.template.ignore-*` properties.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM for hierarchical entities.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): escaping filter values when searching.
