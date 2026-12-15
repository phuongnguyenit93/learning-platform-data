# LDAP injection

## 1. From lookup data to query conditions

LDAP injection occurs when untrusted data is inserted into an LDAP expression in a way that allows it to alter query meaning. The issue is not that LDAP accepts strings, but that the application fails to maintain the boundary between system-determined structure and user-supplied values.

An application may use LDAP to:

- Look up an account by username.
- Find groups or attributes for authorization.
- Search personnel in a directory.
- Resolve a distinguished name prior to an authentication step.
- Synchronize or administer entries per granted permissions.

A flaw at the filter construction site can cause queries to return more accounts than intended, select the wrong entry, or skew access decisions. This flaw class is described at [CWE-90](https://cwe.mitre.org/data/definitions/90.html).

In the security requirements specification module, the goal is turning that risk into implementable and verifiable requirements: who controls filter structure, which context values are encoded for, how far searches extend, and what results suffice for the next step.

This lesson uses a hypothetical multi-tenant HR portal. The Java application uses a read-only service account to locate a single user entry within an authoritatively determined tenant subtree. A successful lookup does not by itself mean the user is authenticated.

## 2. Understanding three concepts before writing requirements

### 2.1. Search filter

A filter describes the criteria for selecting entries. For example:

```text
(&(objectClass=inetOrgPerson)(uid=alice))
```

In this filter, attribute names, logical operators, and comparison operators are structure. The username value is input data.

Another filter:

```text
(uid=*)
```

checks for the presence of the uid attribute, rather than searching for a username containing an asterisk. Filter syntax and representation are specified in [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515.html).

When an endpoint has a “search by username” contract, a user-entered asterisk must be treated as data or rejected per contract; it must not silently turn that endpoint into a wildcard search.

### 2.2. Distinguished name and relative distinguished name

A distinguished name, commonly abbreviated DN, identifies an entry in the directory tree. For example:

```text
uid=alice,ou=people,dc=example,dc=test
```

A relative distinguished name, or RDN, is a component of a DN. DNs and search filters have different syntaxes. RFC 4514 defines string representations of DNs and does not define a single canonical string for comparing arbitrary DNs; see [RFC 4514](https://www.rfc-editor.org/rfc/rfc4514.html).

Consequently, do not use the same escape function for every LDAP-related string. Also do not verify “DN is under base” purely with a substring check or unparsed text suffix comparison.

### 2.3. Search base and search scope

Search base determines where the search starts; scope determines the region examined from that point. Neither parameter is part of the username value.

For example, the application might restrict a tenant to:

```text
ou=tenant-a,ou=people,dc=example,dc=test
```

If clients can freely change search base or scope, a properly escaped filter can still run against an unauthorized region.

Injection defense requirements must cover query-controlling parameters, not just a single username field in the UI.

## 3. A typical flaw and its root cause

Consider the Java counterexample:

```java
String filter =
        "(&(objectClass=inetOrgPerson)(uid=" + username + "))";
```

The application intends for username to be the value of the uid comparison. However, string concatenation does not convey that boundary to the parser. Certain characters in username can be interpreted as syntax.

Even without injecting an additional logical branch, the input `*` suffices to show altered semantics:

```text
Goal: compare uid against user-entered value.
Direct concatenation result when username is "*":
(&(objectClass=inetOrgPerson)(uid=*))
```

This is no longer a lookup for a specific username. If code proceeds to take the first entry and treat it as the signing-in user, the filter construction flaw combines with the result-handling flaw to amplify impact.

This example illustrates the data–syntax boundary in a learning environment. Building a complex exploit payload is unnecessary to identify a requirement violation.

The following approaches also fail to provide guarantees on their own:

- Using String.format instead of string `+`.
- Using MessageFormat without an LDAP encoding mechanism.
- Stripping a few characters deemed dangerous.
- URL-encoding or HTML-encoding the username.
- Calling escape in the UI while other endpoints bypass that UI.
- Assuming data stored in a database is always trustworthy when reused.

The point to control is where data enters the final LDAP context.

## 4. Distinguishing filter escaping and DN escaping

### 4.1. Assertion values in filters

RFC 4515 specifies representing special octets in filter values using a backslash and two hexadecimal digits. For the corresponding ASCII characters:

| Value to represent as data | Representation in filter string |
| --- | --- |
| Asterisk * | \2a |
| Left parenthesis ( | \28 |
| Right parenthesis ) | \29 |
| Backslash | \5c |
| NUL octet | \00 |

Distinguish the actual value from how it is written in a programming language. For instance, for Java code to contain a backslash, the Java string literal typically requires an extra escaping layer.

Filter encoding handles octets and Unicode per filter rules. Do not hand-roll a character replacement loop and claim it covers invalid UTF-8 data or all binary attribute types.

### 4.2. DN components

A comma inside a person's name plays a different role from a comma separating DN components. Similarly, the position of spaces or certain characters can affect how an RDN value is represented.

In Java, RDNs can be built using objects rather than concatenating values into strings:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName target = new LdapName(
        "ou=people,dc=example,dc=test"
);
target.add(new Rdn("cn", "Nguyen, An"));
```

This example constructs a name from a fixed base and an RDN value. The attribute name cn is selected by the system; the value containing a comma is passed as data.

The Rdn API and its value representation are described at [Java SE 17 Rdn](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html). Being able to build a name object does not prove the caller is authorized to act on that entry; schema and ACLs remain separate controls.

### 4.3. Mechanism selection rules

| Output context | Mechanism to choose | Do not substitute with |
| --- | --- | --- |
| Value inside a search filter | Value-binding API or proper filter encoder | DN escaping |
| Value of an RDN | Proper RDN/DN API | Filter escaping |
| Attribute names, operators | Constants or approved mappings | Escaping an arbitrary string |
| Search base | Authoritative config mapping | Client self-declared value |
| LDAP server URL | Managed configuration | User-selected URL |

OWASP emphasizes selecting the proper encoding for filters or DNs, combined with validation and least privilege; see [LDAP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LDAP_Injection_Prevention_Cheat_Sheet.html).

Do not aim to “escape the entire query.” Valid structure and data values must be handled by their respective mechanisms.

## 5. Specifying query structure and trust sources

In the example HR portal, a lookup request is partitioned as follows:

| Component | Deciding source | Requirement |
| --- | --- | --- |
| LDAP server and connection | Operational config | Never accepted from request |
| Lookup account | Managed secret | Read only required attributes |
| Tenant search base | Authorized mapping | Do not trust self-declared tenant without verification |
| Scope | Use-case configuration | Do not let client expand |
| objectClass and uid | Application-managed template | Do not allow altering attribute names or operators |
| Username | Untrusted input | Validate contract and bind as value |
| Returning attributes | Approved list | Do not return all attributes by default |
| Count/time limits | Resource policy | Never accept unbounded values from client |

If the product supports searching across multiple fields, the API may accept a key such as `username` or `email`. The server must map it to a known set of attribute names. Do not use raw client-sent field name strings to construct LDAP expressions.

Likewise, a “prefix search” feature must have its own template. System-added wildcards are kept separate from encoded values; do not enable arbitrary wildcards on identity-resolution endpoints.

Advanced search options, if genuinely needed, must be designed as a query language with dedicated permissions and limits. Do not implicitly allow users to submit raw LDAP filters via a generic field named query.

## 6. Java example: fixed template and value parameters

JNDI provides a search overload accepting a filter expression and an array of filter arguments. For string arguments, characters with special meaning in filters are handled during variable substitution; see [Java SE 17 DirContext.search](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html).

This is the API's LDAP-context parameter substitution mechanism, not an assertion that LDAP has the same server-side prepared statement model as an SQL DBMS.

The example below only resolves a DN. It does not verify passwords, create sessions, or grant permissions.

```java
import java.util.Objects;
import java.util.Optional;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.LdapName;

public final class TenantUserLookup {
    private static final String FILTER =
            "(&(objectClass=inetOrgPerson)(uid={0}))";

    private final DirContext directory;
    private final LdapName searchBase;

    public TenantUserLookup(
            DirContext directory,
            String configuredTenantBase
    ) throws NamingException {
        this.directory = Objects.requireNonNull(
                directory, "directory"
        );
        this.searchBase = new LdapName(
                Objects.requireNonNull(
                        configuredTenantBase, "configuredTenantBase"
                )
        );
    }

    public Optional<String> findUniqueUserDn(
            String username
    ) throws NamingException {
        if (username == null
                || username.isBlank()
                || username.codePointCount(0, username.length()) > 128
                || username.indexOf(0) >= 0) {
            throw new IllegalArgumentException(
                    "USERNAME_INVALID"
            );
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(2);
        controls.setTimeLimit(1000);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setReturningObjFlag(false);

        NamingEnumeration<SearchResult> results =
                directory.search(
                        searchBase,
                        FILTER,
                        new Object[] {username},
                        controls
                );

        try {
            if (!results.hasMore()) {
                return Optional.empty();
            }

            SearchResult selected = results.next();

            if (results.hasMore()) {
                throw new NamingException(
                        "AMBIGUOUS_USER_LOOKUP"
                );
            }

            return Optional.of(
                    selected.getNameInNamespace()
            );
        } finally {
            results.close();
        }
    }
}
```

### Mandatory assumptions of the example

- configuredTenantBase comes from configuration or an authorized tenant mapping, not directly from the request.
- DirContext is already connected to a permitted server over a protected channel; referrals and connection timeouts are configured separately.
- The ingestion layer has handled input encoding per contract; do not guess or substitute malformed data silently.
- The object is used for a known tenant/use case, without mutating bind state per user on a shared context.
- Sharing contexts across threads must adhere to the design and provider contract.
- Exceptions must not be converted into successful login or a broader fallback filter.

Limits of 128 code points and 1,000 ms are illustrative choices. The code does not trim or alter username; if the product has account-name normalization rules, those rules must be defined upfront and applied consistently with the directory.

### Why limit to two results?

The use case requires exactly one entry. Limiting to one result can mask the presence of multiple entries matching the condition. Fetching up to two allows detecting ambiguity without loading the entire directory list.

If the server or provider throws a limit error before confirming uniqueness, the exception must take the failure branch. Do not treat the first received result as sufficient to proceed with authentication.

SearchControls provides scope, result count, returned attributes, and time limit; see [Java SE 17 SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html). The search time limit does not automatically replace connection timeouts, network read timeouts, or end-to-end request deadlines.

### What the example does not prove

The illustrative code does not prove that a deployment's TLS, ACL, referral, or tenant mapping configuration is secure. Nor does it check whether a user controlling an entry can self-modify group attributes used for granting permissions.

Separating data from filters prevents one class of syntax alteration. Correctness of identities and permissions still requires independent invariants.

## 7. Avoiding under-escaping, double-escaping, and semantic shifts

### 7.1. Do not mix two mechanisms without a contract

If the API already handles filter values, you generally need to pass the original value into the value slot. Pre-escaping and then feeding that string into a mechanism that escapes again can make the directory search for a different value.

Rule of the example system:

```text
Input validated against contract
        ↓
Original business value
        ↓
API binds value in proper context
        ↓
Final filter
```

Do not store usernames in an “LDAP-escaped” form as a canonical representation used everywhere. A filter-specific representation should not be reused as a display name, part of a DN, or parameter in another context.

### 7.2. Validation does not replace encoding

If the organization mandates that usernames contain only a small character set, an allowlist is a useful control layer. However, requirements should not state “we have a regex so all LDAP operations may concatenate strings.”

A synchronization path, import, or lookup by display name may involve different character sets. The filter-building mechanism must still ensure data never becomes structure.

Conversely, proper encoding does not mean every value must be accepted. Usernames that are too long, empty, or contain NUL can be rejected by the API contract even if the encoder can represent them.

### 7.3. Equality follows the directory schema

A uid comparison is not necessarily byte-by-byte as the application imagines. Attribute matching rules affect how the directory evaluates values.

Thus, do not impose arbitrary case-folding or Unicode rules assuming the directory treats them as a single unique identity. Account creation, lookup, and uniqueness checks need a contract aligned with the actual schema.

## 8. Authentication flows must avoid picking the wrong entry

A flow with a search step prior to authentication must clearly distinguish:

```mermaid
flowchart TD
    A[Receive identifier per contract] --> B[Select authoritative tenant and base]
    B --> C[Search with fixed template and bound value]
    C --> D{Exactly one entry?}
    D -->|No| E[Reject or return controlled error]
    D -->|Yes| F[Execute approved authentication step]
    F --> G{Auth and policy pass?}
    G -->|No| E
    G -->|Yes| H[Create session and evaluate app permissions]
```

Invariants to record in requirements:

- Do not log a user in solely because search found an entry.
- Do not use `userPassword` inside an application-built filter to verify passwords.
- Do not pick the first entry when multiple results return.
- Do not drop the tenant condition to retry when the first attempt yields no results.
- Do not turn directory errors into anonymous or broader-privilege local fallbacks.
- Do not carry credentials to another server via unapproved URLs or referrals.

With simple binds, an empty password can trigger unauthenticated bind mechanisms rather than serving as proof of a valid password. Password authentication flows must handle empty inputs per contract and not confuse bind states; see [RFC 4513, Section 5.1](https://www.rfc-editor.org/rfc/rfc4513.html#section-5.1).

TLS protects the transport channel but does not make a concatenated filter safe. Likewise, injection defense does not replace protecting credentials over the connection.

## 9. Illustrative security requirements set

| ID | HR portal requirement | Owner | Required evidence |
| --- | --- | --- | --- |
| LI-01 | External data enters only value positions of approved templates | Application team | Sink list and construction method of each filter |
| LI-02 | Filters and DNs use context-appropriate representation mechanisms | Application team | Special-character cases at each sink |
| LI-03 | Attributes, operators, base, and scope are not arbitrarily taken from requests | Identity team | Mappings and permission checks on selections |
| LI-04 | Tenant is selected from an authoritative context | Identity and domain team | Lookups do not cross tenant boundaries |
| LI-05 | User-identification flow requires exactly one result | Authentication team | 0, 1, multiple results, and limit error cases |
| LI-06 | Lookup account has least-privilege ACLs, separated from admin write rights | Directory administrator | ACLs and actual readable data |
| LI-07 | Input, search, connection, and end-to-end request limits exist | Platform team | Configuration plus controlled timeout cases |
| LI-08 | Do not follow referrals or connection targets outside policy | Platform and network team | Observed connection targets and sent data |
| LI-09 | Errors do not return internal filters, sensitive DNs, or credentials | API and observability team | Responses, logs, tracing |
| LI-10 | Query or infrastructure errors do not widen privileges via fallback | Service owner | Error branches and access decisions |
| LI-11 | All equivalent entry paths apply the same query construction policy | Integration team | API, import, batch, and sync |
| LI-12 | Attributes used for authorization have controlled sources and edit rights | Authorization owner | Permission mappings and attribute ACLs |

Each requirement needs a use-case scope. A directory search endpoint may return multiple people per granted permissions; it must not be confused with an endpoint identifying a single account for authentication.

If an administrative tool genuinely permits advanced filters, it must be specified as a distinct privileged capability with corresponding scope and audit. Do not use that exception to legitimize raw filters on the login flow.

## 10. Example actionable requirement for implementation

```yaml
id: LI-01
title: Username does not alter LDAP filter structure
scope:
  useCase: DN lookup prior to authentication step
  entryPoints:
    - Login API
    - Approved equivalent lookup flows
trustedStructure:
  template: "(&(objectClass=inetOrgPerson)(uid={0}))"
  searchBase: Server-side tenant mapping
  scope: Subtree within authorized base
untrustedValue:
  name: username
  maximumCodePoints: 128
  emptyAllowed: false
  nulAllowed: false
requiredBehavior:
  - Bind username as a value via verified API
  - Do not concatenate username into filter expression
  - Do not accept attributes or operators from username
  - Do not drop conditions to retry when no results found
  - Do not create a session from search results alone
evidence:
  - Asterisk does not become a presence search
  - Parentheses and backslashes do not add filter branches
  - Results stay within the selected tenant
  - Errors do not transition flow to acceptance
owner: Authentication team
```

The YAML snippet is an illustrative specification in this lesson, not an executable configuration. It must be mapped to the actual LDAP APIs and provider.

Acceptance criteria are not merely “no more exceptions.” A filter with altered syntax can still run successfully yet return the wrong entry set. Both query semantics and application decisions must be verified.

## 11. Designing test data and verification criteria

Prepare an isolated test directory with at minimum:

- One valid account in tenant A.
- One account in tenant B to detect out-of-scope queries.
- Test entries with values containing special characters, if permitted by schema and contract.
- An ambiguous data scenario to test multi-result handling.
- A service account with ACLs matching the intended lookup role.

Do not use a production directory to test filters that could alter search scope or generate heavy load.

| ID | Scenario | Required outcome | Evidence |
| --- | --- | --- | --- |
| V-01 | Normal username, right tenant | Selects exact entry only | Filtered DN and decision for reporting |
| V-02 | Non-existent username | Selects no other entry | No session created; error per contract |
| V-03 | Username is an asterisk | Does not become presence search | Does not return full list |
| V-04 | Value with parentheses or backslash | Treated as data or rejected per contract | No extra filter conditions added |
| V-05 | Value with comma in RDN creation | Does not create unintended DN components | Name structure after parsing |
| V-06 | String resembling an escape sequence | Not double-escaped or decoded outside contract | Actual value matched |
| V-07 | Policy-valid Unicode username | Behavior consistent with schema | Expected entry and uniqueness |
| V-08 | Empty, NUL, or over-limit input | Rejected before query per contract | No unnecessary query executed |
| V-09 | Client tries selecting out-of-mapping base or attribute | Query does not expand | Actual base, scope, and template used |
| V-10 | Username exists in tenant B under context A | Does not select entry B | Tenant boundary evidence |
| V-11 | Multiple matching entries | Does not pick first entry to authenticate | Ambiguity error branch |
| V-12 | Timeout or size-limit exception | Does not use partial result to accept | Failure decision and cleanup |
| V-13 | Directory returns out-of-policy referral | Does not forward credentials to unapproved target | Observed connection destination |
| V-14 | Search finds entry but auth step fails | No session created | State transition trace |
| V-15 | Empty password in password auth flow | Not confused with successful auth | Pre-bind decision or checked state |
| V-16 | Input from previously stored sync data | Still goes through safe filter builder | LDAP sink in background path |

When an input is blocked early by an API allowlist, that case proves only that input validation works. To prove the encoder or bind API works correctly, verification is needed at the query construction layer using values permitted by that layer's contract.

Do not draw a universal conclusion from a single LDAP server if the product supports multiple providers or schemas. Differences in matching rules, Unicode, size limits, and referrals must be documented per supported scope.

The table above is a verification plan, not a claim that any specific deployment has executed and passed these cases.

## 12. Least privilege and blast-radius limitation

Injection defense is a structural control layer. If it is bypassed at an undiscovered sink, least privilege helps reduce impact, though it does not make the flaw vanish.

For the example HR portal:

- The search account has no permissions to modify entries or memberships.
- Reads only attributes needed for the use case.
- Do not use directory administrator accounts for routine lookups.
- Separate provisioning credentials from lookup credentials.
- Read rights over tenant subtrees and sensitive attributes are evaluated separately.
- Credentials are managed, rotated, and never stored in source code or error messages.

Search limits are not an authorization mechanism. A query returning at most two entries can still select the wrong tenant if the search base is too broad.

Similarly, do not return passwords or all attributes and rely on the controller to filter afterward as a substitute for minimization. Minimize data directly at the query request layer and verify actual permissions in the directory.

## 13. Logging, errors, and incident handling

Error messages for clients must distinguish enough for operations without exposing directory structure, internal filters, or credentials. On login flows, the degree of disclosure regarding whether an account exists must follow the product's anti-enumeration policy.

An illustrative audit event:

```json
{
  "event": "directory_lookup",
  "request_id": "ldap-example-031",
  "template_id": "tenant-user-by-uid",
  "outcome": "rejected",
  "reason": "ambiguous_result",
  "policy_version": "directory-policy-example-2"
}
```

Logging full filters containing personal data is unnecessary to know which template is failing. If investigation requires greater detail, appropriate storage, access controls, and retention must exist, without enabling mass credential logging.

When a string-concatenating sink is discovered:

1. Identify affected entry points and business decisions.
2. Temporarily restrict or block the function within necessary scope if imminent risk exists.
3. Replace filter or DN construction mechanisms according to context.
4. Re-verify base, scope, account privileges, and result handling.
5. Assess anomalous queries or accesses using authorized investigative data.
6. Rotate credentials when evidence or risk of exposure exists; do not treat rotation as a filter fix.
7. Add verification criteria for both APIs and background paths sharing that sink.

Do not turn every syntax error into an assertion that an attack occurred. Yet errors or suspicious input patterns must also not cause the application to broaden the query to “retry finding it for the user.”

## 14. Conclusions to avoid

| Inaccurate conclusion | Requirement needing clarification |
| --- | --- |
| “We have a regex so concatenation is fine” | Mechanism at the sink must still hold data–syntax boundary |
| “Escape LDAP once and use everywhere” | Filters and DNs are two distinct contexts |
| “Using the search API is automatically safe” | Overload and filter construction must be right |
| “Use placeholders then let clients pick attributes” | Structural components still need approved mappings |
| “Just take the first result to save load” | Can select the wrong identity when queries are ambiguous |
| “Search found a user means login succeeded” | Authentication step has not occurred |
| “LDAPS prevents injection” | Transport protection does not separate syntax from data |
| “Stored in the database means trusted” | Data can cause injection on later use |
| “Count limit ensures no privilege escalation” | Quantity limits are not tenant boundaries or ACLs |
| “No exception means it's safe” | Queries can succeed with altered meaning |

A sound anti-LDAP-injection specification defines authoritative templates, value slots, representation contexts, directory scope, and conditions for using results. When these factors are linked to concrete owners and evidence, requirements move from threat modeling to implementation without relying on the assumption that a string “looking like a username” is always benign data.
