# Authenticate and Compare Attribute

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **LDAP bind authentication** from **comparing an entry attribute** using the LDAP server's matching rule.
- Explain the `LdapTemplate.authenticate(...)` flow: locate the user entry by filter, resolve its DN, and attempt a bind using the provided password.
- Properly use both `authenticate` overload families: legacy overloads returning `boolean` and the `LdapQuery` API with its different exception conventions.
- Understand the LDAP **Compare operation** (RFC 4511), `compareTrue`/`compareFalse` outcomes, and their relationship to `EQUALITY` matching rules.
- Recognize that `compare(...)` is provided by `SpringSecurityLdapTemplate` in Spring Security LDAP, **not** as a universal `compare` method on core `LdapTemplate`.
- Design login flows, membership checks, and safe error handling: TLS, bind accounts, filter escaping, search scope, empty passwords, ACLs, and integration testing.

This lesson belongs to the **LdapTemplate** chapter of the **SPRING_LDAP** module. It bridges accessing a directory via `ContextSource`, searching by DN/filter, authenticating via bind, and comparing attributes, helping you decide when to use `LdapTemplate`, `LdapClient`, Spring Data LDAP, or Spring Security LDAP.

## 1. Two Different Business Questions

Suppose the LDAP directory contains the following entries:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

The application has two requirements:

1. **A user logging in submits username `lan` and a password.** The application must verify whether the server accepts that user entry's credentials.
2. **User `lan` is already authenticated, and the application wants to know if their DN is in the `developers` group.** The application must check a value of the group's `member` attribute.

These two questions cannot be solved with the same Java string comparison:

| Purpose | Target Being Checked | Appropriate Approach |
| --- | --- | --- |
| Verify a user's password | Credentials of the user's DN | LDAP **bind** authentication |
| Check whether `member` contains a DN | Attribute value inside the group entry | LDAP **Compare** or server-evaluated equality test, depending on API |
| Locate a user's DN by username | `uid`, base, scope, and filter | LDAP search, e.g., via `LdapTemplate` |
| Retrieve all groups/roles of a user | Group entries, memberships, and authority mapping | Appropriate group search / authority mapper |
| Decide whether a user can call an admin API | Principal, authorities, and application policy | Spring Security authorization |

**Authentication answers "who is this?". Attribute comparison answers "does this value match a value on the entry?". Authorization answers "what is this person allowed to do?".**

## 2. Architecture: ContextSource, Resolving DN, Bind, and Compare

Spring LDAP typically uses `ContextSource` to manage directory access configuration. An `LdapTemplate` uses this context for convenient search/lookup and authentication operations.

~~~mermaid
flowchart TB
    App["Application receives username + password"]
    Search["LdapTemplate locates user by uid<br/>Search base + filter + scope"]
    Found{"Found exactly one DN?"}
    Bind["ContextSource.getContext(userDn, password)<br/>Create context using user identity"]
    Valid{"Server accepts bind?"}
    Good["Authentication succeeded"]
    Deny["Unauthenticated / safe error handling"]
    App --> Search --> Found
    Found -->|"Yes"| Bind --> Valid
    Found -->|"No / multiple entries"| Deny
    Valid -->|"Yes"| Good
    Valid -->|"No"| Deny
    Compare["Check membership/attributes post-auth<br/>using server rules"]
    Good --> Compare
~~~

Key points to remember:

- **Locating the DN** can use a service account with search permissions, whereas the **bind** step uses the logging-in user's DN and password.
- The **LDAP server** decides whether credentials are valid according to bind mechanisms and account policies.
- `LdapTemplate.authenticate` does not turn an LDAP entry into an HTTP session or automatically build full Spring Security `Authentication`/authorities.
- `compare`/equality checks only a single attribute assertion; success does not substitute for bind authentication.
- You never need to read a user's `userPassword` and run `String.equals(...)` yourself to implement authentication.

## 3. Configuring ContextSource Safely

Example of a Spring Boot application with an LDAP client:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # Supply spring.ldap.password via environment/secret manager.
~~~

In the example above:

- The server URL is the LDAP endpoint over TLS.
- `base` is `dc=example,dc=org`.
- `username` is the **service account's bind DN**, not the username of the person logging into the application.
- In many Spring LDAP methods, search base `ou=people` is a **relative DN** under `dc=example,dc=org`.
- The service account needs only permissions to search login entries and minimal read rights per ACL design.

An application can use `org.springframework.ldap:spring-ldap-core` to use `LdapTemplate`. In Spring Boot with the Spring Data LDAP starter, related LDAP libraries may be managed by the starter. If you need **Spring Security LDAP** APIs such as `SpringSecurityLdapTemplate` or authentication provider setup, include `spring-security-ldap` along with compatible Spring Security dependencies.

**Protecting the connection:** simple bind transmits credentials over LDAP; use LDAPS or StartTLS with verified certificate chains and hostnames per policy. Do not use plaintext LDAP to send passwords in production, and never disable certificate verification just to make an example run.

## 4. What Does LdapTemplate.authenticate Do?

In Spring LDAP core, `LdapTemplate.authenticate(...)` supports authentication by:

1. **Searching** for a user entry by base, scope, and filter.
2. Extracting the DN of the located entry.
3. Attempting to open a context with that DN and the input password, typically via `ContextSource.getContext(String principal, String credentials)`.
4. Evaluating success/failure or throwing an exception depending on the chosen **overload**.

In step 1, the filter uses the username to **locate** the entry. A filter match **does not** mean the password is valid; step 3 checks that.

### 4.1. Legacy Overload Returning boolean

An API style seen in many Spring LDAP codebases:

~~~java
boolean ok = ldapTemplate.authenticate(
    "ou=people",
    new EqualsFilter("uid", username).encode(),
    password
);
~~~

This is the `authenticate(String base, String filter, String password)` overload; it returns `true` if authentication succeeds and `false` if it fails under that overload's contract.

**Version note:** in current Spring LDAP APIs, legacy overloads accepting base/filter/password have been **marked deprecated**, and documentation guides migrating to overloads taking `LdapQuery`. They remain useful for reading or maintaining legacy code, yet should not be the default choice for new projects when your version supports the newer API. Beyond the boolean result, infrastructure errors or non-unique search results can still raise exceptions depending on the situation.

### 4.2. Modern API Using LdapQuery

Illustrative example with `LdapQueryBuilder`:

~~~java
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryCredentialVerifier {

    private final LdapTemplate ldapTemplate;

    public DirectoryCredentialVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void verify(String username, String password) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Invalid username");
        }
        if (password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Password must not be empty");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchControls.SUBTREE_SCOPE)
            .where("uid").is(username);

        // Success: returns normally.
        // Not found, multiple entries, invalid credentials, or LDAP error:
        // handle according to the Spring LDAP version's actual exception types.
        ldapTemplate.authenticate(query, password);
    }
}
~~~

Here:

- `LdapQueryBuilder.where("uid").is(username)` constructs an equality filter with value encoding, avoiding concatenating input into filter strings.
- `SUBTREE_SCOPE` finds users across nested child OUs under `ou=people`; if the directory is flat and only direct children are desired, `ONELEVEL_SCOPE` can be used accordingly.
- `authenticate(LdapQuery, String)` has a **`void`** return type, **not** boolean. The modern API uses **exceptions to signal failure**; callers must classify them and translate them into appropriate authentication responses.
- A user search filter for authentication must identify **exactly one entry**, rather than returning a set of approximate matches.

This example is a service verifying credentials at the LDAP level, **not** a complete Spring Security login system. In a web application secured by Spring Security, delegate turning bind outcomes into `Authentication` and managing authorization to Spring Security's LDAP authentication mechanism.

### 4.3. Do Not Confuse Exception Handling Between the Two Overloads

| API | Return Type | Behavior to Design For |
| --- | --- | --- |
| `authenticate(String base, String filter, String password)` | `boolean` | Inspect `true`/`false` per legacy API contract; still handle invalid input/infrastructure errors |
| `authenticate(Name base, String filter, String password)` | `boolean` | Similar; base name is of type `Name` |
| `authenticate(LdapQuery query, String password)` | `void` | Normal completion indicates success; failure throws exceptions |
| `authenticate(LdapQuery query, String password, mapper)` | `T` | Returns object from mapper executed on the authenticated context, or throws exception |

According to the Javadoc, `LdapQuery` overloads actively throw exceptions instead of using the legacy API's error callback. In production code, check the exact contract of the **Spring LDAP version** deployed; never write:

~~~java
boolean ok = ldapTemplate.authenticate(query, password);
// WRONG: the overload taking LdapQuery, String returns void.
~~~

### 4.4. Why Must Empty Passwords Be Handled Before Binding?

In some LDAP configurations, a simple bind with a username/principal and an empty password can be treated as an unauthenticated/anonymous bind depending on the server and provider. Therefore, **never pass an empty password into credential verification** when business rules require password-based login.

The check `password == null || password.isEmpty()` in the example is a minimal safeguard. If the system enforces length policies, account lockout, MFA, rate limiting, or password resets, enforce those at the appropriate layer; do not substitute `trim()` or alter the password before sending it to the server.

**Do not call `password.trim()` or lowercase passwords.** Passwords may legitimately contain spaces and mixed casing; altering the string before binding changes the credentials supplied by the user.

## 5. Choosing the Right Search Base, Filter, and Identity

Suppose a directory has two entries:

~~~text
uid=lan,ou=people,dc=example,dc=org
uid=minh,ou=engineering,ou=people,dc=example,dc=org
~~~

A search under `ou=people` with `ONELEVEL` scope will not see `uid=minh`. With `SUBTREE`, the server can find entries inside nested OUs. Results depend on both read ACLs and the filter.

### 5.1. The Filter Must Uniquely Identify One User

A filter such as:

~~~ldap
(cn=*Lan*)
~~~

is unsuitable for locating a login identity. Multiple people may share `cn` or have similar names. Use an organization-managed login attribute structured to identify exactly one entry, such as `uid` when the directory enforces corresponding uniqueness rules.

**Warning:** the `uid` attribute name **does not automatically guarantee directory-wide uniqueness** on every server. Enforce schema/index/uniqueness policies or verify single-match results, especially with multiple OUs or tenants.

### 5.2. Do Not Use Arbitrary DNs from Input

If the username comes from an HTTP request, never concatenate directly:

~~~java
String filter = "(uid=" + username + ")";
~~~

Characters like `*`, `(`, `)`, or backslashes can change the filter's structure and meaning. Use `EqualsFilter` or `LdapQueryBuilder`. When building DNs from components, use `LdapNameBuilder` or `Rdn` per DN escaping rules—**never** substitute filter escaping for DN escaping.

If the application already knows the user's full DN from a trusted source, it can bind appropriately via `ContextSource`/Spring Security without re-searching by an unstable display name. Still distinguish full DNs from DNs relative to `ContextSource.base`.

### 5.3. When Zero or More Than One Entry Is Found

Never automatically "pick the first entry" when a user search returns multiple entries. For authentication, **uniqueness is critical**; picking arbitrarily could authenticate against someone else's credentials or an unintended entry.

Similarly, never automatically report an invalid password when the search failed due to ACLs or a server timeout. End-user responses may remain generic to prevent account enumeration, yet operational logs and metrics must distinguish error categories.

## 6. What Is the LDAP Compare Operation?

RFC 4511 defines the **Compare operation** separately from Search and Bind. Conceptually, a Compare Request contains:

- **Entry DN** to compare against.
- **Attribute Value Assertion (AVA)** consisting of the attribute name and the value to test.
- The LDAP server checks the assertion against that entry's attribute, applying the **EQUALITY matching rule** defined in the schema.

Business example:

~~~text
Entry DN:
  cn=developers,ou=groups,dc=example,dc=org

Attribute:
  member

Assertion value:
  uid=lan,ou=people,dc=example,dc=org
~~~

The application wants to know whether the group's `member` attribute holds this DN value according to the server's matching rule. It **does not** request all `member` values only to compare strings in Java.

### 6.1. Compare Outcomes Are Not Always Simply true/false

Per RFC 4511, a Compare Response can return:

| Outcome | Meaning |
| --- | --- |
| `compareTrue` | Assertion value matches a value of the attribute (or related subtype) under the EQUALITY rule |
| `compareFalse` | Assertion does not match relevant values |
| Appropriate error code | Cannot evaluate comparison validly; server error or DN, schema, ACL, matching rule issue |

This means you cannot treat every error as `compareFalse`. For example, denied compare permission, a non-existent DN, or no applicable matching rule must be distinguished from a valid assertion that simply did not match.

### 6.2. Attribute Matching Rules Determine Comparison Behavior

For common attribute types:

| Attribute / Value Type | Related Matching Rule | Consequence |
| --- | --- | --- |
| `cn` of Directory String syntax | Typically uses `caseIgnoreMatch` in common schemas | `Lan` and `lan` may match |
| Custom case-sensitive attribute | May use `caseExactMatch` | Value casing can change the result |
| `member` containing DNs | Usually uses `distinguishedNameMatch` | Compares by DN/RDN structure and component rules |
| Binary attribute | Uses byte-comparison rule if defined by schema | Do not cast to `String` for comparison |
| Attribute lacking suitable EQUALITY rule | Depends on rule/schema/server | May fail to evaluate as the application expects |

**Attribute names** are case-insensitive per LDAP descriptor rules, whereas whether **values** are case-sensitive depends on the schema. Never lowercase DNs or usernames yourself before comparing in an attempt to "imitate the server".

### 6.3. Compare and Search Differ at the Protocol Level

~~~mermaid
flowchart LR
    A["Have DN + attribute + value"] --> B{"What do you want to do?"}
    B -->|"Test assertion on one entry"| C["LDAP CompareRequest<br/>returns compareTrue / compareFalse / error"]
    B -->|"Find entries matching filter"| D["LDAP SearchRequest<br/>base + scope + filter"]
    B -->|"Verify credentials"| E["LDAP BindRequest<br/>principal + password"]
~~~

You can search an entry with base-object scope and an equality filter to ask a compare-like question, yet a **SearchRequest is not a CompareRequest**. How ACLs are applied, what data is returned, and query cost can differ. If you strictly require the LDAP Compare opcode, use a client/provider supporting Compare and verify the wire path on your runtime version.

## 7. Comparing Attributes in the Spring Ecosystem

### 7.1. Core LdapTemplate Lacks a General compare API Found in Some LDAP Clients

In Spring LDAP core API documentation, `LdapTemplate` operations center on `search`, `lookup`, `bind`, `modifyAttributes`, `authenticate`, etc. **Do not write examples calling `ldapTemplate.compare(dn, attr, value)` as if it were a guaranteed core method.**

Spring Security LDAP provides `org.springframework.security.ldap.SpringSecurityLdapTemplate`, which exposes:

~~~java
boolean compare(
    String dn,
    String attributeName,
    Object value
);
~~~

Its Javadoc describes this method as comparing an attribute value on a directory entry. This is a **Spring Security LDAP** API, not proof that core `LdapTemplate` has a `compare` method with the same signature or that every provider sends a direct CompareRequest on the wire.

### 7.2. Example Checking Group Membership with SpringSecurityLdapTemplate

Assuming `ContextSource.base = dc=example,dc=org` and groups live under `ou=groups`:

~~~java
import org.springframework.ldap.core.ContextSource;
import org.springframework.security.ldap.SpringSecurityLdapTemplate;

public class DirectoryGroupChecker {
    private final SpringSecurityLdapTemplate securityLdapTemplate;

    public DirectoryGroupChecker(ContextSource contextSource) {
        this.securityLdapTemplate =
            new SpringSecurityLdapTemplate(contextSource);
    }

    public boolean isDirectMemberOfDevelopers() {
        String groupDn = "cn=developers,ou=groups";
        String userFullDn =
            "uid=lan,ou=people,dc=example,dc=org";

        return securityLdapTemplate.compare(
            groupDn,
            "member",
            userFullDn
        );
    }
}
~~~

Example assumptions:

- `groupDn` is resolved by the API relative to the base set on `ContextSource`; check the DN contract of your library version before deploying.
- `member` values are stored per the group's DN schema, and `userFullDn` is the full DN of the member being checked.
- The connection account is permitted to test group membership, and the server supports the appropriate rule.
- Returning `true` here confirms only **direct membership** under the example group structure; it **does not** automatically resolve nested groups, dynamic groups, or application roles/authorities.
- If you must guarantee the wire operation is an actual LDAP CompareRequest, inspect the implementation and provider; the method name `compare` alone is not sufficient proof.

Never accept an arbitrary `groupDn` or attribute name from external input and pass it straight in to probe sensitive attributes. Compare only entries and attributes designed and authorized for the business feature.

### 7.3. If You Only Have LdapTemplate: Base-Object Equality Search

When using **Spring LDAP core** without `SpringSecurityLdapTemplate`, you can issue a SearchRequest with **OBJECT** scope and an equality filter to check an assertion on a single entry:

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

public boolean hasDirectMember(
        LdapTemplate ldapTemplate,
        String userFullDn) {

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.OBJECT_SCOPE);
    controls.setReturningAttributes(new String[0]);

    String filter = new EqualsFilter(
        "member", userFullDn
    ).encode();

    List<Boolean> matches = ldapTemplate.search(
        "cn=developers,ou=groups",
        filter,
        controls,
        (AttributesMapper<Boolean>) attrs -> true
    );

    return !matches.isEmpty();
}
~~~

This check:

- Evaluates the equality filter **at the group entry**, because OBJECT scope excludes child entries.
- Does not ask the server to return `member` values to the client, using only match presence.
- Uses `EqualsFilter` to escape assertion data per filter syntax.
- Typically gives useful answers in directories with appropriate search ACLs and matching rules.

**Important limitation:** this is an **LDAP Search**, not an LDAP Compare. An empty result can also happen when ACLs hide the entry, the filter evaluates to Undefined, or the base/entry does not match; server errors and search-vs-compare permission differences must be accounted for separately. Do not use this technique to claim every directory behaves identically to CompareRequest.

### 7.4. Why Not Fetch the Attribute Yourself and Call String.equals?

Error-prone example:

~~~java
// Do not use as a general membership/identity check:
String member = (String) attrs.get("member").get();
boolean equal = member.equalsIgnoreCase(userDnString);
~~~

There are at least three problems:

1. `member` is usually **multivalued**; `get()` returns only one value.
2. DNs must be compared by RDN/AVA structure and matching rules; lowercasing the entire string does not replace `distinguishedNameMatch`.
3. **Read** permission on an attribute can differ from **compare** permission, and pulling the entire group membership list to the client may be unnecessary or disallowed.

To evaluate a single attribute assertion, let the server evaluate it; to build complex authorization policies, use Spring Security LDAP authority mapping as designed.

## 8. How Does Bind Authentication Differ from Comparing `userPassword`?

An unsafe approach is searching for the user and reading:

~~~text
userPassword: {SSHA}...
~~~

then trying to compare the input password against the stored string. This is unreliable because:

- Passwords may be hashed, salted, encrypted, or stored via custom mechanisms.
- ACLs typically forbid reading `userPassword`.
- A randomly salted hash cannot be compared literally with a plaintext password.
- Implementing password verification yourself increases exposure risk and breaks account-lockout policies.
- A directory may delegate authentication to an external backend invisible to the client.

**For standard login, use LDAP bind** or a supported Spring Security LDAP authentication provider. An LDAP Compare on `userPassword` may be permitted by certain directories/mechanisms under specific conditions, yet it is not the default authentication strategy, does not behave like bind across all systems, and may fail with randomly salted password hashes.

| Scenario | Bind | Attribute Compare |
| --- | --- | --- |
| Verify a user's password | Matches LDAP authentication mechanisms | Should not replace bind by default |
| Check group `member` | Not the purpose of bind | Suitable if schema/ACLs permit |
| Match `cn` against a display name | Not appropriate | Data comparison only, not authentication |
| Establish connection identity | Yes | No |
| Create HTTP SecurityContext and authorities | Requires Spring Security layer | Not automatic |

## 9. Spring Security LDAP: Authentication and Authorization

A Spring Security web application can integrate LDAP in several ways, commonly including:

- **Bind authentication:** locate the user's DN, bind with the user's password, and construct `Authentication` on success.
- **User DN patterns:** when the DN structure is known and reliable, construct appropriate patterns instead of searching by display name.
- **Group search / authority mapping:** resolve group memberships and map them to `GrantedAuthority` or endpoint security rules.

**Do not call `LdapTemplate.authenticate(...)` and assume the HTTP request is now marked logged-in by Spring Security.** A Java method returning `true` or completing without throwing is only the result of an LDAP operation; sessions, `SecurityContext`, MFA, policies, and audits still must be wired at the proper layer.

### Example Sound Design

~~~text
POST /login
  -> Spring Security AuthenticationManager
     -> LDAP bind authentication provider
        -> Locate user DN under ou=people
        -> Bind using user credentials
        -> Map groups/authorities
  -> Authorization protecting /admin/**

GET /profile
  -> Business service
     -> LdapTemplate.search(...) / lookup(...)
     -> Map uid/cn/mail to DTO

Check member
  -> LDAP group lookup/compare per schema and ACLs
  -> Map into application permission policies
~~~

Never casually mix user-bound contexts and service-bound contexts in a connection pool. When using pooling with StartTLS, verify context lifecycle and how identities are reused on your active provider.

## 10. Error Handling Without Leaking Identity Details

An authentication flow should separate **business errors** from **operational errors** internally.

| Case | Meaning | Suggested Handling |
| --- | --- | --- |
| No entry matches `uid` | User search found no identity | Return generic login error; log/emit appropriate metrics |
| Multiple entries match filter | Identity not uniquely resolved | Do not pick the first entry; investigate structure/uniqueness |
| Bind rejected | Credentials rejected by server | Do not expose exact account status externally |
| TLS handshake failed | Could not establish secure connection | Treat as infrastructure/certificate incident; never disable TLS checks |
| Timeout / connection lost | Outcome indeterminate | Do not treat definitively as wrong password |
| ACL blocks search/compare | Account lacks needed permissions | Check context identity, policies, and server logs |
| Compare false | Assertion did not match entry values | Do not automatically infer the user is unauthenticated |
| Missing attribute or unsuitable equality rule | Cannot evaluate comparison as expected | Inspect schema, attribute options, and data |
| Operation rate-limited | Server rejects or throttles request | Rate limiting, monitoring, sensible backoff |

In public APIs, a generic message like "Invalid credentials" helps mitigate account enumeration. At the operational layer, however, distinguish **invalid credentials** from **server unavailable** so outages are not hidden or turned into uncontrolled retry storms.

**Never log passwords, bind credentials, or the full JNDI environment.** When logging DNs, user identifiers, or group memberships, follow your system's personal data policies.

## 11. Common Programming Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Assigning `authenticate(query, password)` to `boolean` | The `LdapQuery` overload returns `void` | Rely on completion/exceptions, or use an appropriate overload |
| Assuming every `authenticate` overload returns boolean | Contracts differ across versions/overloads | Check Javadoc for the exact method |
| Calling `ldapTemplate.compare(...)` | Not a general method on core `LdapTemplate` | Use Spring Security LDAP compare or appropriate search |
| Searching `uid` alone and treating user as logged in | Search does not verify password | Attempt bind via authentication provider |
| Accepting empty passwords | May trigger unauthenticated bind in some setups | Reject empty input, test server behavior |
| Using filter `(cn=*name*)` to find login user | May match multiple non-unique entries | Use a login attribute and verify uniqueness |
| Concatenating input into `(uid=...)` | LDAP filter injection | `EqualsFilter` or `LdapQueryBuilder` |
| Lowercasing every password | Alters user credentials | Pass value verbatim, never log it |
| Comparing DNs with `String.equalsIgnoreCase` | Ignores escaping and schema rules | Server matching / LDAP DN semantics |
| Using `Attribute.get()` on multivalued `member` | Misses other members | Evaluate on server or iterate all values if truly needed |
| Granting admin rights directly from membership compare | Direct membership is not an entire authorization policy | Map authorities and enforce app policies |
| Reading `userPassword` and comparing manually | Breaks on hashing/ACLs and creates security risks | LDAP bind |
| Masking timeouts as "user does not exist" | Hides operational outages | Classify server and app errors |
| Disabling TLS because test env doesn't trust cert | Exposes passwords | Configure proper CA/truststore |
| Increasing pool size infinitely when logins are slow | Can overload LDAP server | Measure filters/indexes/connections and cap concurrency |

## 12. Integration Testing: Authentication and Attribute Comparison

Tests require a test LDAP server (such as embedded LDAP or an isolated staging directory) with schema and ACLs matching the target system. **Never use production passwords or accounts** in test fixtures.

### 12.1. Authentication Test Matrix

| Case | Condition | Expected |
| --- | --- | --- |
| A1 | Valid username, right password | Bind succeeds |
| A2 | Valid username, wrong password | Authentication fails |
| A3 | Empty username | Rejected before sending LDAP request |
| A4 | Empty password | Rejected before bind |
| A5 | Username containing `*` or `(` | Filter builder escapes literal; no search expansion |
| A6 | User resides in child OU | SUBTREE finds entry if ACLs allow |
| A7 | Two entries match login filter | Does not authenticate against an arbitrary entry |
| A8 | Service account cannot search OU | Reports appropriate permission/lookup error |
| A9 | Untrusted TLS certificate | Connection fails safely; no plaintext fallback |
| A10 | LDAP server disconnected | Fails cleanly, does not definitively report wrong password |

Testing **uniqueness** is especially vital with multiple tenants or OUs. Login namespaces may be partitioned by base DN or domain; user resolution rules must be explicit.

### 12.2. Compare Test Matrix

| Case | Entry/Attribute | What to Verify |
| --- | --- | --- |
| C1 | Group has `member: uid=lan,...` | Assertion with Lan's DN matches |
| C2 | Group does not contain that DN | Returns non-match |
| C3 | Group has multiple `member` values | Matches if one corresponding value matches |
| C4 | Different casing/escaping in DN | Follows server `distinguishedNameMatch` |
| C5 | Group entry does not exist | Distinguish error/not-found from compare false |
| C6 | Account lacks permission to compare/read `member` | Behavior reflects ACLs; do not assume false |
| C7 | Nested groups | Direct membership alone cannot prove nested membership |
| C8 | Attribute lacks suitable EQUALITY rule | Do not infer outcome from Java strings |
| C9 | Using base-object equality search instead of compare | Confirm opcode differences, ACL bounds, and output |
| C10 | Network/server error during compare | Report infrastructure error, not "not a group member" |

### 12.3. What Do Unit Tests vs. Integration Tests Prove?

- **Unit tests**: verify username/password validation, base/scope selection, filter encoding, and service exception mapping.
- **Directory integration tests**: verify actual binds, matching rules, ACLs, DNs, compare outcomes, password policy handling, and TLS.
- **Load tests**: measure latency, bind/search counts, timeouts, pooling, and server limits under representative concurrency.

A unit test checking only `filter.encode()` does not prove bind succeeds or the server accepts a comparison. Conversely, a test running with an admin account that can read every attribute does not prove your service account's ACLs are designed properly.

## 13. Design Scenario

**Requirement:** an internal system authenticates users by `uid` under `ou=people` (which contains child OUs), and then allows access to the release management page only if the user belongs to group `cn=release-managers,ou=groups`.

**Proposed Design:**

1. Locate the user by login attribute `uid`, SUBTREE search scope, and an escaped filter; do not use display `cn` to resolve identity.
2. Attempt **LDAP bind** to verify the password; never fetch `userPassword` into Java.
3. Upon authentication success, obtain/retain the user's trusted DN aligned with the proper context and base.
4. Check `member` membership via an appropriate group search/compare API. Know whether the server uses `member`, `uniqueMember`, `memberOf`, or another schema, and whether nested groups apply.
5. Map memberships to authorities and let **Spring Security** decide whether the user may invoke release endpoints.
6. Restrict the bind account, enforce TLS, never log credentials, and design appropriate error responses.
7. Test unauthorized users, direct members, members via nested groups (if supported), missing groups, restricted ACLs, and server disconnects.

### Self-Check Questions

1. Why does finding the `uid=lan` entry not prove the password is correct?
2. Does `authenticate(LdapQuery, String)` return `boolean` or `void`? How should failures be handled?
3. Why might `authenticate(String, String, String)` appear in older projects yet not be the default API for new code?
4. Which components does an LDAP CompareRequest require, and which kind of matching rule does it use?
5. Why is `(member=userDn)` with OBJECT scope an LDAP **Search** rather than an LDAP CompareRequest?
6. Which Spring class owns `compare(String dn, String attributeName, Object value)`?
7. Is `compare` on `member` returning true enough to confirm an HTTP user is logged in and has admin rights?
8. Why should you not manually compare hashed/salted `userPassword` against a plaintext password?
9. Why must empty passwords be blocked **before** invoking LDAP bind?
10. How does a non-matching comparison differ from an ACL-denied comparison?
11. If the LDAP server is unreachable, should the error be translated into "user does not exist"?
12. What factors should be measured when login request volume spikes rapidly?

**Suggested Answers:** (1) Search only locates the DN, while bind verifies credentials; (2) `void`, using exceptions; (3) base/filter/password overloads are deprecated in current APIs; (4) entry DN + AVA, EQUALITY rule; (5) because it is a SearchRequest using a filter; (6) `SpringSecurityLdapTemplate`; (7) no, authentication and authorization policies are still required; (8) breaks on hashing/ACLs and introduces risk; (9) prevents unintended unauthenticated/anonymous binds; (10) false means no match whereas a permission error means execution was denied; (11) no; (12) lookup/search, bind, TLS, indexes, pool, connection limits, and error rates.

## 14. Implementation Checklist

- [ ] Define the login attribute and guarantee uniqueness of search results.
- [ ] Select search base/scope reflecting the user's actual OUs.
- [ ] Use `EqualsFilter` or `LdapQueryBuilder`, never raw filter concatenation.
- [ ] Reject empty usernames/passwords; never trim or lowercase passwords.
- [ ] Understand the exact `authenticate` overload contract in your Spring LDAP version.
- [ ] Delegate password verification to LDAP bind instead of reading `userPassword` into Java.
- [ ] Use an appropriate compare/search API; distinguish LDAP CompareRequest from SearchRequest.
- [ ] Check the schema/matching rule of attributes being compared.
- [ ] Do not treat direct group membership as the entire authorization policy.
- [ ] Use LDAPS or StartTLS with verified certificates.
- [ ] Manage DNs, bases, and bind accounts; never mix identities in pooling.
- [ ] Classify bind errors, not-found, duplicate matches, ACLs, TLS, and timeouts.
- [ ] Unit test filters/validation and integration test bind + compare against a representative directory.
- [ ] Never place passwords, full JNDI environments, or sensitive data into logs.

## 15. Summary

**`LdapTemplate.authenticate` locates the exact user entry and attempts a bind with the password; it verifies credentials rather than matching a Java string.** Legacy overloads may return `boolean`, whereas the modern `authenticate(LdapQuery, String)` API returns `void` and uses exceptions to report failures.

**LDAP Compare** evaluates an attribute assertion at a DN using the server's **EQUALITY matching rule**. In the Spring ecosystem, `SpringSecurityLdapTemplate` provides a `compare` API; if using core `LdapTemplate` alone, an OBJECT-scope equality search can serve certain checks, though you must remember it is **not equivalent to a protocol-level CompareRequest** in every scenario.

Finally, authentication, membership checks, and authorization must maintain **clear boundaries**. Combine safe DNs/filters, schemas, ACLs, TLS, and Spring Security properly so "entry found" or "attribute matched" is never confused with "authenticated and authorized".

### Official References

- [Spring LDAP API — LdapTemplate (authenticate overloads)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP API — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Security LDAP API — SpringSecurityLdapTemplate.compare](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/SpringSecurityLdapTemplate.html)
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [RFC 4511 — LDAP: The Protocol (Bind, Search, Compare)](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4518 — LDAP: Internationalized String Preparation](https://www.rfc-editor.org/rfc/rfc4518)
