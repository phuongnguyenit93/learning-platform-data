# LDAP Result Codes and Returned Error Information

When a Java application interacts with LDAP, every operation such as Bind, Search, Add, Modify, Delete, or Modify DN can **succeed, be rejected, or complete only partially**. To handle these correctly, you must distinguish **the LDAP result code sent by the server**, **accompanying diagnostic details**, and **exceptions raised by the Java library to the application layer**. These are related, yet they are not the same thing.

This lesson belongs to the **LDAP Operations** chapter of the `SPRING_DATA_LDAP` module. You will read the fields of `LDAPResult`, recognize common codes, map them to appropriate handling in Spring Data LDAP/`LdapTemplate`, and verify against a real directory. Examples tie together DNs, `objectClass`, schema, repositories, safe filters, CRUD, TLS, and integration testing.

> **Core principle:** LDAP codes indicate **how the server processed the operation**; HTTP codes indicate **what the API wants to communicate to the caller**; and LDAP diagnostic messages are **server-supplied data**, not a stable contract for clients to parse or display verbatim.

## 1. Expected Outcomes

After this lesson, you will be able to:

1. Read `resultCode`, `matchedDN`, `diagnosticMessage`, and `referral` of an LDAP result.
2. Explain the differences among **Search with no entries**, `noSuchObject (32)`, `invalidCredentials (49)`, `insufficientAccessRights (50)`, and `entryAlreadyExists (68)`.
3. Group error codes by scenario: authentication, DN/schema structure, attributes, query limits, server state, and referrals.
4. Distinguish special codes `compareFalse (5)`, `compareTrue (6)`, and `saslBindInProgress (14)` from normal operational errors.
5. Anticipate common JNDI/Spring LDAP exceptions when using `LdapTemplate` or repositories.
6. Choose safe HTTP responses: do not turn infrastructure errors into 404, do not leak Bind details, and do not report a limited Search as complete.
7. Design realistic tests to trigger key result codes without modifying production data.

## 2. Context: A Directory for Examples

Suppose the LDAP server contains the following data:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=engineering
└── ou=service
    └── cn=svc-reader
~~~

Illustrative user entry:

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
~~~

`inetOrgPerson` inherits from `person`, so `cn` and `sn` are mandatory attributes. The `cn=svc-reader,ou=service,dc=example,dc=org` account may have permission to read the `ou=people` branch without necessarily having Add/Modify/Delete permissions. This allows observing both schema-related codes and ACLs.

In this lesson, domains, passwords, and profiles are **mock values** only. Use an LDAP test server with TLS and dedicated ACL configurations; never deliberately trigger errors against real accounts or groups.

## 3. Where Does `LDAPResult` Sit in the Protocol?

According to RFC 4511, many LDAP responses carry an `LDAPResult` structure. In simplified form:

~~~text
LDAPResult
├── resultCode          ENUMERATED
├── matchedDN           LDAPDN
├── diagnosticMessage   LDAPString
└── referral            LDAP URLs (optional)
~~~

An `LDAPMessage` also has a `messageID` to correlate responses with requests; hence **`messageID` is not an error code**, whereas `resultCode` is the field classifying the outcome of the operation.

Responses that commonly carry `LDAPResult`:

| Request | Completion Response | Points to Note |
| --- | --- | --- |
| Bind | `BindResponse` | `invalidCredentials (49)` is common when authentication fails. |
| Search | `SearchResultDone` | Multiple `SearchResultEntry` and `SearchResultReference` messages may arrive **before** the completion message. |
| Modify | `ModifyResponse` | Attribute/schema/permission errors typically appear via `resultCode`. |
| Add | `AddResponse` | May return `entryAlreadyExists (68)` or `objectClassViolation (65)`. |
| Delete | `DelResponse` | May return `noSuchObject (32)` or `notAllowedOnNonLeaf (66)`. |
| Modify DN | `ModifyDNResponse` | Depends on RDN, parent, permissions, and server limits. |
| Compare | `CompareResponse` | `compareTrue (6)` and `compareFalse (5)` are valid Compare results. |
| Extended operation | `ExtendedResponse` | May contain `LDAPResult` and extended fields depending on the operation. |

**Important exception:** `UnbindRequest` used to close an LDAP session **has no standard confirmation response**. `AbandonRequest` also has no dedicated response. Therefore, do not wait for a `resultCode` after sending Unbind or Abandon.

### Timeline of an LDAP Search

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant Dir as LDAP server
    App->>Dir: SearchRequest(base, scope, filter)
    Dir-->>App: SearchResultEntry: uid=lan
    Dir-->>App: SearchResultEntry: uid=minh
    opt Another partition exists
        Dir-->>App: SearchResultReference
    end
    Dir-->>App: SearchResultDone: resultCode + LDAPResult
    Note over App: Search completion outcome is only known after SearchResultDone
~~~

When the server returns `sizeLimitExceeded (4)` or `timeLimitExceeded (3)`, the client may have already received **some entries beforehand**. That list must not be treated as complete just because data arrived.

## 4. Meaning of Each `LDAPResult` Field

| Field | Meaning | Safe Usage |
| --- | --- | --- |
| `resultCode` | Standardized code for the operation outcome. | Use to classify the situation; must also consider request type and context. |
| `matchedDN` | Closest matching DN in certain name-resolution error situations. | Helps diagnose base/DN; may be empty and may be restricted by server policy. |
| `diagnosticMessage` | Supplementary descriptive string provided by the server. | Use strictly for operations support; do not depend on exact wording or return verbatim via APIs. |
| `referral` | List of LDAP URLs pointing to another server/branch, if any. | Apply target policy, TLS, and identity before following; do not forward credentials automatically. |

### 4.1. `matchedDN` Is Not the "Faulty DN"

Suppose you Search under:

~~~text
ou=unknown,dc=example,dc=org
~~~

and only `dc=example,dc=org` exists. Some servers may return:

~~~text
resultCode: 32 (noSuchObject)
matchedDN: dc=example,dc=org
diagnosticMessage: <server description>
~~~

`matchedDN` indicates the closest existing/matching name portion the server can report, **not the entry name the client should create or delete**. You should not rely on it to automatically create missing OUs. Nor should you treat the returned value as proof that the caller has permission to read every entry in that branch.

### 4.2. `diagnosticMessage` Has No Standardized Vendor Format

The message may be in English or another language, and may include subcodes, schema names, attributes, DNs, authentication details, or directory-specific policies. For instance, Active Directory may place extra information inside the diagnostic string. This string can change across server upgrades.

Therefore:

- **Do not** string-match patterns like `contains("Invalid credentials")` to make authorization decisions.
- **Do not** depend on a vendor-specific subcode as part of a public HTTP API.
- **Do not** return the message verbatim in REST responses or write it into uncontrolled logs.
- Log only standardized error codes/classes, request IDs, and permitted metadata; keep detailed diagnostics within a secure operations boundary when truly needed.

### 4.3. `referral` Is Not Access Permission

A `resultCode=10` may carry alternative LDAP URLs. Suggested targets are **not automatically trusted** and may require separate identities/credentials. Search may also yield `SearchResultReference`, which is not necessarily a terminating `LDAPResult`. Referral handling must evaluate topology policies and result completeness.

## 5. Table of Common LDAP Result Codes

The codes below belong to the LDAPv3 `resultCode` set (RFC 4511) and are commonly seen in OpenLDAP or compatible directories. **Not every server supports every extension or produces identical diagnostic details**.

### 5.1. Success, Special Results, and Protocol Errors

| Code | Standard Name | Brief Meaning | Notes |
| ---: | --- | --- | --- |
| **0** | `success` | Operation completed per its semantics. | Search may return **0 entries**; success does not mean "person found". |
| **1** | `operationsError` | Server-side operational error. | Inspect server logs/limits; do not assume invalid input. |
| **2** | `protocolError` | Invalid protocol data/request. | Check client, version, controls, and connection. |
| **5** | `compareFalse` | Compare executed and evaluated to FALSE. | Does not mean a server error. |
| **6** | `compareTrue` | Compare executed and evaluated to TRUE. | Not equivalent to Search's `success (0)`. |
| **7** | `authMethodNotSupported` | Requested authentication mechanism is unsupported. | Choose a supported Bind mechanism. |
| **8** | `strongerAuthRequired` | Server requires a stronger authentication mechanism. | Never disable security to bypass this error. |
| **10** | `referral` | Request can be referred to another target. | Verify topology, TLS, and credentials before following. |
| **12** | `unavailableCriticalExtension` | Server does not support a required critical control/extension. | Check criticality and compatibility. |
| **13** | `confidentialityRequired` | Adequate transport security level is required. | Use LDAPS or verified StartTLS. |
| **14** | `saslBindInProgress` | An intermediate step of a multi-round SASL Bind. | Do not treat as final authentication success. |

**Interpreting Compare results:** `5` or `6` can be a **valid** outcome of `CompareRequest`. Do not write logic assuming "any code other than 0 is an application error" while ignoring the operation type.

### 5.2. Search Limits, Load, and Server State

| Code | Standard Name | Meaning | Handling |
| ---: | --- | --- | --- |
| **3** | `timeLimitExceeded` | Search exceeded the time limit. | Treat results as **potentially incomplete**; narrow scope/filter and tune timeouts reasonably. |
| **4** | `sizeLimitExceeded` | Search exceeded the result size limit. | Do not claim the list is complete; design limits or paging. |
| **11** | `adminLimitExceeded` | Exceeded another administrative limit. | Check directory policies, indexes, and query patterns. |
| **51** | `busy` | Server is currently busy. | Retry with bounded attempts/backoff if the operation is safe to retry. |
| **52** | `unavailable` | LDAP service is unavailable. | Consider HTTP 503, health checks, and circuit breakers. |
| **53** | `unwillingToPerform` | Server refuses the operation per policy/state. | Do not assume invalid credentials. |
| **54** | `loopDetect` | Server detected a loop during processing. | Inspect aliases/referrals/topology. |
| **80** | `other` | Other error not classified under the codes above. | Check safe diagnostics and server logs. |

**Distinguishing client vs. server limits:** `LdapQueryBuilder.countLimit(...)` requests a search limit, while the server may enforce a stricter limit. `sizeLimitExceeded` does not mean the server returned the exact number of entries the application wanted. LDAP does not guarantee stable ordering or automatic pagination by default.

### 5.3. Attributes, Schema, and Matching

| Code | Standard Name | Common Example |
| ---: | --- | --- |
| **16** | `noSuchAttribute` | Attempting to remove a non-existent attribute value. |
| **17** | `undefinedAttributeType` | An attribute in the request is unknown to the server's schema. |
| **18** | `inappropriateMatching` | Using an unsuitable matching rule for the attribute. |
| **19** | `constraintViolation` | Violating a value constraint or schema/policy rule. |
| **20** | `attributeOrValueExists` | Adding a value that already exists in the attribute. |
| **21** | `invalidAttributeSyntax` | Attribute value violates declared LDAP syntax. |
| **65** | `objectClassViolation` | Missing `cn` or `sn` when creating `inetOrgPerson`; attribute disallowed by class. |
| **69** | `objectClassModsProhibited` | Modifying `objectClass` is prohibited by the server. |

For example, `groupOfNames` requires `cn` and at least one `member`. A Modify removing the **last value** of `member` can be rejected by the server for violating the schema. Conversely, adding an already-present `member` value can be rejected with code `20`.

**Do not hardcode "code X always has only one cause."** Servers may emit different codes depending on operation type, ACLs, schema, and extensions. Always correlate operation type, entry state, and actual response.

### 5.4. Naming, Tree Structure, and Permissions

| Code | Standard Name | Situation |
| ---: | --- | --- |
| **32** | `noSuchObject` | Target DN or search base does not exist. |
| **33** | `aliasProblem` | Problem resolving an alias. |
| **34** | `invalidDNSyntax` | DN has invalid syntax. |
| **36** | `aliasDereferencingProblem` | Unable to dereference alias as requested. |
| **48** | `inappropriateAuthentication` | Authentication type is inappropriate for the operation/policy. |
| **49** | `invalidCredentials` | Authentication failed; does not inherently tell whether username or password was wrong. |
| **50** | `insufficientAccessRights` | Bind account lacks permission for the operation/attribute. |
| **64** | `namingViolation` | Placement/RDN/naming violates schema or server rules. |
| **66** | `notAllowedOnNonLeaf` | Deleting an entry that still has child entries, when disallowed by server. |
| **67** | `notAllowedOnRDN` | Attempting to modify/delete an RDN component attribute in a forbidden way. |
| **68** | `entryAlreadyExists` | Target DN for Add/Rename already exists. |
| **71** | `affectsMultipleDSAs` | Operation affects multiple directory system agents, e.g., an unsupported cross-server Move. |

A DN can be **syntactically valid** yet **non-existent** or **not writable**. Thus `invalidDNSyntax (34)`, `noSuchObject (32)`, and `insufficientAccessRights (50)` are three distinct categories of situations.

## 6. Easily Confused Scenario Pairs

### 6.1. Empty Search with `success (0)` vs. `noSuchObject (32)`

Suppose `ou=people,dc=example,dc=org` exists.

**Query A:** search for `uid=khongtontai` with a valid filter that matches no entries.

~~~text
Search base: ou=people,dc=example,dc=org
Filter:      (uid=khongtontai)
Response:    SearchResultDone, resultCode=success (0)
Entries:     []
~~~

**Query B:** search under a non-existent OU.

~~~text
Search base: ou=khongtontai,dc=example,dc=org
Filter:      (uid=lan)
Response:    SearchResultDone, resultCode=noSuchObject (32)
Entries:     Not a successful Search with 0 results
~~~

Implications for APIs:

- If Search succeeds with no matches, the API can return `200 []` (for a list endpoint).
- If a service requests a specific DN and that entry does not exist, the API can return `404`.
- If `noSuchObject` stems from a **misconfigured base OU**, that is an application/infrastructure error, **not "user not found"**. Never blindly map every 32 to 404.

### 6.2. `invalidCredentials (49)` vs. `insufficientAccessRights (50)`

- `49` relates to a failed **Bind/authentication**.
- `50` relates to an **operation sent within the current context** lacking sufficient permissions to execute.

Even if a service account's Bind succeeds, it may still be allowed only to Search and not to Modify. Conversely, when Bind fails with 49, never proceed with sensitive operations assuming "logged in".

In an end-user authentication flow, code 49 may return HTTP **401** with a generic message. However, if **the application's service account password** is wrong, returning 401 to the HTTP caller is misleading; that is a configuration/integration error that must be reported to operations without exposing secrets.

### 6.3. `attributeOrValueExists (20)` vs. `entryAlreadyExists (68)`

~~~text
ADD existing entry uid=lan,ou=people,...      -> typically 68
MODIFY adding existing mail=lan@example.org   -> may be 20
~~~

`entryAlreadyExists` concerns **the entry's DN**. `attributeOrValueExists` concerns **an attribute value** inside an entry.

### 6.4. Search Limits Do Not Mean "No More Data"

When a Search stops due to `3`, `4`, or `11`, the server may have already sent partial entries. If the application ignores the completion status, users may think the directory contains only the entries received so far.

In reporting or pagination, indicate incomplete results or return a controlled error. **Do not** use `sizeLimitExceeded` to claim "all N records fetched" without proper paging mechanisms and server verification.

## 7. Testing Result Codes with LDAP CLI Tools

You can verify these scenarios using `ldapsearch`, `ldapadd`, and `ldapmodify`. The examples target a test server at `ldaps://ldap.example.org:636` and prompt for passwords with `-W` to keep secrets off the command line.

### 7.1. Successful Search Returning an Entry

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn uid cn sn mail
~~~

Expected to see entry `uid=lan`. Depending on CLI options, the result code summary may not print when there is no error; that does not mean `SearchResultDone` was absent in the protocol.

### 7.2. Successful Search Returning No Entries

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=khongtontai)" dn uid
~~~

Expected `result: 0 Success` or equivalent output, with **no `SearchResultEntry`**.

### 7.3. Searching a Non-Existent Base

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=missing,dc=example,dc=org" -s sub \
  "(objectClass=*)" dn
~~~

In a test directory with ACLs permitting visibility of the difference, expect `No such object (32)`. Some servers may include `matchedDN` for the closest ancestor. **Note:** servers with specific ACLs can conceal entry existence; do not draw absolute conclusions from results of an under-privileged account.

### 7.4. Binding with Wrong Credentials

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W
~~~

To test the failure, enter an **intentionally wrong password** in the test environment without exposing real passwords. Expect an authentication error, typically `Invalid credentials (49)`. Account lockout policies may restrict failed attempts; never brute-force or repeat excessively against shared directories.

### 7.5. Triggering a Schema Error in a Test Directory

Try adding an `inetOrgPerson` missing `sn` via `ldapadd` using a **test write account**:

~~~ldif
dn: uid=broken,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: broken
cn: Broken Example
~~~

If schema and Add permissions are configured properly, the server typically rejects with `objectClassViolation (65)`. Do not test a malformed LDIF with a read-only account and conclude code 65 does not exist: the server may reject earlier with **`insufficientAccessRights (50)`**.

### 7.6. Duplicate Entry Scenario

After `uid=lan` exists, try adding **the same DN** again in the test directory. The result is typically `Already exists (68)`. Never use this command as a way to "update" an entry; updates must use Modify with clear attribute policies.

## 8. Reading Errors in Java: JNDI and Spring LDAP

The two library layers present errors differently.

### 8.1. Low-Level JNDI

JNDI uses checked exception classes under `javax.naming`, for example:

- `javax.naming.AuthenticationException`: authentication error, typically Bind-related.
- `javax.naming.NameNotFoundException`: object name could not be resolved.
- `javax.naming.NameAlreadyBoundException`: name is already bound to an object.
- `javax.naming.directory.SchemaViolationException`: schema violation.
- `javax.naming.CommunicationException`: communication error; an `LDAPResult` may not have arrived from the server.
- `javax.naming.PartialResultException` or `SizeLimitExceededException`: incomplete Search situations.

These exceptions **are not the raw numeric resultCodes themselves**. The JNDI LDAP provider translates protocol results into exception classes and messages according to its implementation; one exception type may also arise from multiple causes.

Example at the JNDI layer:

~~~java
try {
    // A JNDI DirContext call, e.g., ctx.lookup(dn)
} catch (javax.naming.AuthenticationException ex) {
    // Authentication/Bind failed; do not expose message to end users.
} catch (javax.naming.NameNotFoundException ex) {
    // DN was not found or could not be resolved.
} catch (javax.naming.NamingException ex) {
    // Inspect error class and root cause in safe internal logs.
}
~~~

On `javax.naming.NamingException`, methods such as `getExplanation()`, `getResolvedName()`, `getRemainingName()`, and `getRootCause()` can be useful for diagnostics. They must not be exposed by default in HTTP responses or broad logs because they may reveal directory structure, hostnames, or Bind details.

### 8.2. Spring LDAP Translates Errors into Unchecked Exceptions

`LdapTemplate` wraps JNDI and translates exceptions into the `org.springframework.ldap.*` hierarchy, for example:

~~~text
org.springframework.ldap.NamingException (unchecked)
├── org.springframework.ldap.AuthenticationException
├── org.springframework.ldap.NameNotFoundException
├── org.springframework.ldap.NameAlreadyBoundException
└── ... other LDAP exceptions
~~~

This is a **conceptual diagram**, not an exhaustive list of every class and inheritance relationship. Specific types depend on the Spring LDAP version.

One common point of confusion is **two nearly identically named classes**:

~~~java
javax.naming.NameNotFoundException        // JNDI, checked
org.springframework.ldap.NameNotFoundException // Spring LDAP, unchecked
~~~

When calling `LdapTemplate`, service-layer code typically handles **Spring LDAP** exception classes rather than catching JNDI classes by default. For extra provider diagnostics, you can safely inspect `getCause()` in observability systems.

### 8.3. Do Not Expect to Extract Raw `resultCode` from Every Spring Exception

The library classifies errors via exception classes and cause information; the raw numeric LDAP code **is not guaranteed to always be exposed through a uniform `LdapTemplate` API**. Avoid writing logic that parses fixed exception text with regexes like `"LDAP: error code 49"`—different providers and versions format messages differently.

When exact numeric codes are needed for investigation, use LDAP CLI tools, server-side logs, or a lower-level client offering explicit raw protocol responses. Never treat a library's error message string as a stable protocol API.

## 9. Service Example Distinguishing Empty Search vs. Missing Lookup DN

Assume Spring Boot is configured with `spring.ldap.base=dc=example,dc=org`, and `LdapTemplate` connects over LDAPS with a read-only account.

`DirectoryPersonView.java`:

~~~java
package com.example.directory.api;

public record DirectoryPersonView(
        String uid,
        String commonName,
        String email
) {}
~~~

`DirectoryLookupService.java`:

~~~java
package com.example.directory.service;

import java.util.List;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import com.example.directory.api.DirectoryPersonView;

@Service
public class DirectoryLookupService {

    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // SEARCH: no filter match yields an empty list, not 32.
    public List<DirectoryPersonView> searchByUid(String uid) {
        validateUid(uid);

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(20)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<DirectoryPersonView>)
                    DirectoryLookupService::mapEntry
        );
    }

    // LOOKUP: accesses a specific DN; a missing DN can raise
    // Spring LDAP's NameNotFoundException.
    public DirectoryPersonView getByDn(String uid) {
        validateUid(uid);
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                dn,
                new String[] { "uid", "cn", "mail" },
                (AttributesMapper<DirectoryPersonView>)
                    DirectoryLookupService::mapEntry
        );
    }

    private static DirectoryPersonView mapEntry(Attributes attrs)
            throws javax.naming.NamingException {
        return new DirectoryPersonView(
                value(attrs, "uid"),
                value(attrs, "cn"),
                value(attrs, "mail")
        );
    }

    private static String value(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : (String) attr.get();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

### Why Are There Two Methods?

| Method | Operation | When User Does Not Exist |
| --- | --- | --- |
| `searchByUid("khongtontai")` | Search under `ou=people` with filter `(uid=...)`. | Search can succeed with an empty list. |
| `getByDn("khongtontai")` | Lookup specific DN `uid=...,ou=people`. | Can throw `org.springframework.ldap.NameNotFoundException`. |

**Watch scope and ACLs:** Search can return empty because the filter did not match, because the Bind account cannot see the entry, or because the search base/scope configuration is wrong. For an API asserting that a user does not exist, analyze permissions and context instead of inferring solely from one empty search.

Filter operations in `LdapQueryBuilder` safely encode filter values, while `LdapNameBuilder` constructs DNs per RFC 4514; these two escaping mechanisms are distinct.

## 10. Deliberately Translating LDAP Errors into HTTP Responses

A REST API may map the same LDAP error to **different HTTP status codes depending on the use case**. There is no universal one-to-one mapping from LDAP `resultCode` to HTTP status.

### 10.1. Suggested Mapping Guidelines

| Application Scenario | Common LDAP/JNDI Outcome | Suggested HTTP | Notes |
| --- | --- | ---: | --- |
| List search finds no matching people | `Search success (0)`, 0 entries | 200 + `[]` | Not an error. |
| Accessing a specific person by DN that does not exist | `noSuchObject (32)` / NameNotFound | 404 | Only when base/config is confirmed valid. |
| Request creating an entry with a duplicate DN | `entryAlreadyExists (68)` | 409 | A race may exist between check and Add; handle at the server. |
| Client sends data violating business rules | `constraintViolation (19)` / schema | 400 or 422 | Do not leak raw schema details; also distinguish server-side mapping bugs. |
| End-user login fails | `invalidCredentials (49)` | 401 | Return a generic message, avoiding revealing whether username exists. |
| HTTP caller lacks permission for action | API-layer authorization | 403 | No need to attempt LDAP Modify. |
| Service account lacks LDAP permission | `insufficientAccessRights (50)` | 500 or 503 depending on policy | Integration/configuration error; do not default to caller 403. |
| Server busy/unavailable | `busy (51)` / `unavailable (52)` | 503 | Can retry per policy if the operation is idempotent. |
| LDAP timeout | `timeLimitExceeded (3)` / network timeout | 503 or 504 | Never return a partial Search list as complete. |
| Disallowed referral | `referral (10)` | 502/503 or explicit partial | Targets outside allowlist must not be followed automatically. |
| Unexpected protocol/mapping error | `protocolError (2)` / `other (80)` | 500/502 | Record internal audit info, return generic response. |

`HTTP 403` expresses **the caller is unauthorized**; `LDAP 50` expresses **the active LDAP Bind account lacks permissions**. In an API using a fixed service account, these are not always the same person/identity.

### 10.2. Example Handler at the Spring MVC Layer

`DirectoryErrorHandler.java`:

~~~java
package com.example.directory.web;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DirectoryErrorHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(NameNotFoundException.class)
    public ResponseEntity<ApiError> missingEntry() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(
                new ApiError(
                        "DIRECTORY_ENTRY_NOT_FOUND",
                        "Directory entry was not found"));
    }

    @ExceptionHandler(NameAlreadyBoundException.class)
    public ResponseEntity<ApiError> duplicateEntry() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(
                new ApiError(
                        "DIRECTORY_ENTRY_EXISTS",
                        "Directory entry already exists"));
    }

    @ExceptionHandler(org.springframework.ldap.NamingException.class)
    public ResponseEntity<ApiError> unexpectedDirectoryError() {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(
                new ApiError(
                        "DIRECTORY_ERROR",
                        "Directory operation could not be completed"));
    }
}
~~~

**Limitations of the example:** the handler above shows how to **avoid leaking `ex.getMessage()`** and distinguish specific naming errors. `NamingException` is a broad category; production implementations must classify configuration, schema, authorization, timeout, and network exceptions in detail rather than mechanically returning 503 for **every** error. Likewise, if a 404 arises from a wrong search base configuration, it should not be treated as a client data error.

Never use `@ExceptionHandler` to swallow errors without recording internal logs/metrics; public responses and operational telemetry are separate channels.

## 11. Handling Error Codes During CRUD

### 11.1. Create/Add

When creating an `inetOrgPerson` entry:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void addPerson(LdapTemplate template) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "mai")
            .build();

    Attributes attrs = new BasicAttributes(true);
    BasicAttribute classes = new BasicAttribute("objectClass");
    classes.add("top");
    classes.add("person");
    classes.add("organizationalPerson");
    classes.add("inetOrgPerson");
    attrs.put(classes);

    attrs.put("uid", "mai");
    attrs.put("cn", "Tran Thi Mai");
    attrs.put("sn", "Tran");

    template.bind(dn, null, attrs);
}
~~~

In `LdapTemplate`, `bind(dn, null, attrs)` is **Add entry** (distinct from an LDAP `BindRequest` used for authentication). Errors to account for: `entryAlreadyExists (68)`, `noSuchObject (32)` if the parent is missing, `objectClassViolation (65)` if attributes violate the schema, and `insufficientAccessRights (50)` if the account lacks creation rights.

### 11.2. Modify

A request replacing solely the `title` attribute:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem change = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("title", "Senior Developer")
);

ldapTemplate.modifyAttributes(
        dn, new ModificationItem[] { change });
~~~

When removing a single value from a multi-valued attribute, use `REMOVE_ATTRIBUTE` specifying **the value to remove**; do not replace the whole list just to drop one element. Possible codes: `noSuchAttribute (16)`, `attributeOrValueExists (20)`, `constraintViolation (19)`, `invalidAttributeSyntax (21)`, `objectClassViolation (65)`, or `insufficientAccessRights (50)`.

### 11.3. Delete and Modify DN

If deleting an OU that still has child users, the server may report `notAllowedOnNonLeaf (66)`. If Rename moves an entry to an already-existing DN, it may report `entryAlreadyExists (68)`; if changing a name part violates schema or permission rules, you may encounter `namingViolation (64)`, `notAllowedOnRDN (67)`, or `insufficientAccessRights (50)`.

**Note:** an LDAP operation accepted by the server does not create a multi-command transaction across an entire Java workflow. When operating across multiple entries, design idempotency, concurrency testing, and reconciliation. Spring LDAP's compensating transaction mechanism (if used) also **does not guarantee ACID or rollback in all network failure scenarios**.

## 12. When Errors Occur Before Receiving `LDAPResult`

Not every error thrown by Spring LDAP carries a `resultCode` from the server.

Examples:

- LDAP hostname resolution fails.
- TCP connection is refused or times out before any response arrives.
- TLS handshake fails due to an untrusted CA or hostname mismatch.
- Connection closes mid-request while sending.
- System runs out of resources or encounters a client/provider bug.

In these cases, the application may receive `CommunicationException`, SSL errors, timeouts, or other low-level exceptions. **Never fabricate** `LDAP 52` or `LDAP 49` from them when the server never actually sent such a code.

~~~mermaid
flowchart TD
    A["Send LDAP operation"] --> B{"Valid LDAPResult received?"}
    B -->|"No"| C["Transport/TLS/DNS/client error"]
    B -->|"Yes"| D["Read resultCode per operation type"]
    D --> E{"success / special outcome?"}
    E -->|"Yes"| F["Process data or Compare/SASL state"]
    E -->|"No"| G["Classify schema, auth, ACL, limit, server"]
    C --> H["Do not fabricate LDAP code; log connection error type"]
    G --> I["Handle safely, retry or fail"]
~~~

### Timeouts Have Multiple Layers

- **Connection timeout:** initial connection establishment time.
- **Read/socket timeout:** wait time for data on the connection.
- **LDAP server time limit:** search processing limit enforced by the server; may return resultCode `3`.
- **Application deadline:** maximum duration for an HTTP request/business flow.

These are not the same thing. If you only configure `LdapQueryBuilder.timeLimit(...)` without bounding connect/read timeouts, the API still risks hanging on certain network failures.

## 13. Safe Retries and Idempotency

A "retry on any error" policy is especially dangerous for LDAP write operations. If the connection drops **after the server succeeded in adding an entry but before the client received the response**, the second retry attempt may receive `entryAlreadyExists (68)`. That code **does not prove** the first request failed; it may be evidence that the entry was already created.

| Operation | When Is Retrying Relatively Safe? | Pitfalls to Avoid |
| --- | --- | --- |
| Search | Usually safe to retry on transient errors, with limits and timeouts. | Do not treat partial results as complete; data may change between searches. |
| Compare | Safe to retry if read-only with no surrounding side effects. | Outcome may change if the attribute is updated. |
| Add | Retry only under control with a request ID/idempotency check or after checking actual state. | Repeated Add may return code 68. |
| Modify | Depends on operation and condition; `REPLACE_ATTRIBUTE` setting the same value is closer to idempotent than `ADD_ATTRIBUTE`. | Repeated add may yield code 20; concurrent changes can overwrite other updates. |
| Delete | Depends on business semantics: "ensure absent" may treat 32 as already achieved. | Never assume every `noSuchObject` is success if the base DN is wrong. |
| Modify DN | Must check source/target names and references. | Blind retries may move or collide with another DN. |

For `busy (51)` or `unavailable (52)`, consider retrying with **bounded attempts**, exponential backoff, and jitter. Do not continuously retry on `invalidCredentials (49)`, `insufficientAccessRights (50)`, or schema violations (65): those usually indicate configuration/data issues that will not resolve after waiting.

## 14. Security Rules When Logging and Returning Error Information

LDAP error messages can contain sensitive data. When serving a REST API, enforce strict boundaries:

1. **Never expose Bind DN, passwords, internal addresses, or raw diagnostics** in public JSON.
2. Use a generic message for failed logins; avoid distinguishing "account does not exist" from "wrong password".
3. For `LDAP 49`, do not return directory subcodes that let callers infer account status.
4. For `LDAP 50`, audit ACLs for the service account itself; never grant admin privileges just to make an API work.
5. Connect over **LDAPS or StartTLS completed before Simple Bind**, verifying certificates and hostnames. If the server reports `strongerAuthRequired (8)` or `confidentialityRequired (13)`, fix the security configuration instead of downgrading.
6. Use `LdapQueryBuilder` or filter classes to encode **filter values**; use `LdapNameBuilder` to escape **DNs**. These follow two different escaping standards.
7. For `referral (10)`, follow only targets permitted by policy using dedicated credentials; never forward current secrets to arbitrary returned URLs.
8. Restrict logging: log request ID, operation, error code/class, timestamp, and data region; omit raw payloads, passwords, diagnostics, or unnecessary PII.

Example of a suitable public response:

~~~json
{
  "code": "DIRECTORY_UNAVAILABLE",
  "message": "Directory service is temporarily unavailable",
  "requestId": "req-test-1042"
}
~~~

`requestId` is an application-generated identifier for correlating with internal logs, **containing no DN/secret**. Operators can look up that ID to inspect the exception class and permitted details.

## 15. Practical Testing Matrix

Dedicate an LDAP test server with the `inetOrgPerson` schema, test read/write accounts, an `ou=people` fixture, and sample entries. Never induce errors on a directory serving real user logins.

| Scenario | How to Trigger | Expected Code/Behavior | What to Assert |
| --- | --- | --- | --- |
| Search finds Lan | Filter `(uid=lan)` under valid OU. | `success (0)`, entry returned. | Attributes mapped accurately. |
| Search matches nothing | Filter `(uid=khongtontai)` under valid OU. | `success (0)`, 0 entries. | Returns `[]`, does not throw 404. |
| Search under missing OU | Base `ou=missing,...`. | Typically `noSuchObject (32)`. | Not treated as a normal empty result. |
| Wrong Bind password | Enter wrong password for test account. | Typically `invalidCredentials (49)`. | No secret logged; no brute-forcing. |
| Read-only account attempts Add | `ldapadd` or `LdapTemplate.bind`. | Typically `insufficientAccessRights (50)`. | Do not elevate privileges to make test pass. |
| Create duplicate entry | Add the same already-existing DN. | `entryAlreadyExists (68)`. | API returns context-appropriate conflict. |
| Create `inetOrgPerson` missing `sn` | Schema-invalid LDIF. | Typically `objectClassViolation (65)`. | Catch schema error, do not retry. |
| Add undeclared attribute | Add/Modify with unknown attribute type. | `undefinedAttributeType (17)`. | Distinguish from malformed input. |
| Add existing value | Modify `ADD_ATTRIBUTE` with duplicate value. | `attributeOrValueExists (20)`. | Handle idempotency appropriately. |
| Remove non-existent value | Modify `REMOVE_ATTRIBUTE` with wrong value. | `noSuchAttribute (16)` or corresponding server response. | Do not replace entire multi-valued attribute. |
| Delete OU with child entries | Delete `ou=people` while users remain. | `notAllowedOnNonLeaf (66)`. | No unintended recursive deletion. |
| Search exceeds limits | Populate enough fixtures, constrain size/time. | `sizeLimitExceeded (4)` or `timeLimitExceeded (3)`. | Never claim results are complete. |
| Server stopped before request | Temporarily stop test directory. | Connection error; may lack `LDAPResult`. | Do not invent an LDAP code from a TCP error. |
| Wrong truststore | Use untrusted CA on test server. | TLS handshake failure, may lack `LDAPResult`. | Never fall back to plaintext. |
| Referral to another server | Configure test referral. | `referral (10)` or `SearchResultReference`. | Never forward secrets automatically. |
| Compare attribute | Compare matching/non-matching value. | `compareTrue (6)` or `compareFalse (5)`. | Do not treat 5/6 as infrastructure errors. |

### 15.1. Service-Layer Unit Tests

Use a mocked `LdapTemplate` to verify:

- When Search returns an empty list, the service preserves the "no match" state.
- `NameNotFoundException` on lookup maps to 404 **for the right use case**, not for every base error.
- `NameAlreadyBoundException` on create maps to 409.
- Unexpected LDAP exceptions translate to a generic response without `getMessage()`.
- No retries are triggered after authentication/schema/ACL failures.

Unit tests **do not prove** which codes an LDAP server will return, because mocks do not enforce schema, ACLs, or the protocol. Integration tests are also required.

### 15.2. Integration Testing Against a Directory

Use Docker/containers or a dedicated test LDAP server. Fixtures should create OUs/users/groups with valid attributes, one read-only account, and one restricted write account. For error cases, use the exact Bind DN, operation, and fixture state to avoid receiving **a different code from an earlier failure**.

For example, to verify `objectClassViolation (65)`, the test account must **have Add permission** in the OU. Using a read-only account may only yield `insufficientAccessRights (50)`; that is valid server behavior, yet fails to verify the schema error.

### 15.3. Consistency Checks When Encountering Limit Errors

When a Search encounters `sizeLimitExceeded` or `timeLimitExceeded`, the application must never:

- Automatically treat the received list as the entire directory.
- Store that list in cache labeled "fully synced".
- Return HTTP 200 without a partial flag if the product promises completeness.
- Increase limits indefinitely to "silence the error" without evaluating indexes and server resources.

If traversing large entry sets is needed, examine **Simple Paged Results Control** (if supported by the directory), scope/filter tightening, and proper sync mechanisms; never assume `sizeLimit` acts as pagination.

## 16. Operational Checklist for Diagnosing Errors

When receiving an LDAP error in Spring Data LDAP, proceed in order:

1. **Which operation failed?** Bind, Search, Add, Modify, Delete, or Modify DN?
2. **Is there an actual `LDAPResult`?** If it is only DNS/TLS/timeout, classify transport errors first.
3. **Is the outcome success, special result, or failure?** Remember `5/6` for Compare and `14` for SASL Bind.
4. **Are source/target DNs correct?** Verify `spring.ldap.base`, `@Entry(base)`, `@Id`, and search base/scope.
5. **Does the schema match?** `objectClass`, `cn`/`sn`, attribute types, matching rules, multi-valued fields.
6. **Which Bind identity is active?** Search rights differ from Modify rights; test ACLs with that exact account.
7. **Is there a referral or partial result?** Do not ignore alternate targets or incomplete data.
8. **Is retrying safe?** Verify operation idempotency and server state before retrying.
9. **Is error data sensitive?** Log only allowed fields and never return raw diagnostics.
10. **Is there a reproducible test?** For configuration bugs, add an integration test to prevent regressions.

~~~mermaid
flowchart TD
    A["Error calling LDAP"] --> B{"Server returned LDAPResult?"}
    B -->|"No"| C["Investigate DNS, TCP, TLS, timeout"]
    B -->|"Yes"| D{"Operation and resultCode?"}
    D -->|"success / compare / SASL step"| E["Handle per operation semantics"]
    D -->|"49 / 50"| F["Check Bind identity, ACLs"]
    D -->|"16–21 / 64–69"| G["Check schema, DN, attributes, entry state"]
    D -->|"3 / 4 / 11"| H["Mark partial, optimize Search"]
    D -->|"51 / 52"| I["Health check / bounded retry"]
    D -->|"10"| J["Referral / credential policy"]
    D -->|"Other"| K["Log safely and inspect server"]
    C --> L["Standardized HTTP response"]
    E --> L
    F --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
~~~

## 17. Self-Assessment Questions

1. How does `resultCode` differ from `messageID` in an `LDAPMessage`?
2. Why can `SearchResultDone` with code 0 still accompany an empty result list?
3. When does `noSuchObject (32)` reflect a misconfigured search base rather than "user does not exist"?
4. What does `matchedDN` mean, and why should it not be exposed directly in an HTTP error?
5. Can `diagnosticMessage` be reliably parsed with fixed strings to determine root cause?
6. Why should `compareFalse (5)` not be treated as an LDAP server error?
7. Does `saslBindInProgress (14)` mean authentication has already succeeded?
8. How does `invalidCredentials (49)` differ from `insufficientAccessRights (50)`?
9. Why does adding the same DN fail with `68`, whereas adding an already-present attribute value can fail with `20`?
10. When LDAP returns `sizeLimitExceeded (4)` after several `SearchResultEntry` items, is that result set complete?
11. Why might a TLS handshake failure have no `LDAPResult`?
12. In Spring LDAP, when should you catch `org.springframework.ldap.NameNotFoundException` instead of a JNDI checked exception?
13. Should every `LDAP 50` be mapped to HTTP 403? Why or why not?
14. If retrying an Add receives `entryAlreadyExists (68)`, can you conclude the prior attempt definitely failed?
15. Why must a referral not be treated as a trusted destination to forward passwords to?

**Remember:** `LDAPResult` provides **`resultCode`**, `matchedDN`, `diagnosticMessage`, and occasionally `referral`; handling always depends on **the operation type**. Distinguish empty Searches from non-existent DNs, authentication from authorization, and server errors from transport errors; in Java, Spring LDAP generally surfaces errors via exceptions rather than exposing raw numeric codes. HTTP APIs must maintain their own error contract, avoid leaking directory internals, and never disguise partial Search results as complete.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `LDAPResult` structure, `resultCode` values, and Bind/Search/Add/Modify/Delete/Compare responses.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, DN, `objectClass`, and schema.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Bind, authentication, and connection protection.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filters, especially escaping search values.
- [RFC 4516 — LDAP: Uniform Resource Locator](https://www.rfc-editor.org/rfc/rfc4516): URLs in referrals.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, error translation, and `ContextSource` configuration.
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): Search, Bind/Modify, and template operations.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM mapping.
- [Java SE – NamingException](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NamingException.html): JNDI exceptions, root cause, resolved/remaining name, and explanation.
