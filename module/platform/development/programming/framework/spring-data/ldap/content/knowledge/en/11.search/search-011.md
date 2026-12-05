# Checking Access Permissions When Results Are Missing Without Errors

In **SPRING_DATA_LDAP**, Java applications (Java examples here use Java 17+ syntax) access directories via Spring Data LDAP repositories, Spring LDAP ODM, and `LdapTemplate`. Entries are organized by DN (*Distinguished Name*), `objectClass`, and schema. When searching, applications typically expect a valid filter to return matching entries; yet sometimes LDAP returns **success with an empty list**, or returns an entry missing certain attributes, even though the data exists in the directory.

The cause can be a wrong filter/base DN, an inappropriate search scope, truly nonexistent data, or Bind-identity ACLs restricting what the client is permitted to see. Some directories actively conceal the existence of entries or attributes: they treat forbidden values as though they do not exist. When that happens, the application receives no exception to distinguish the cause.

For example, employee Lan's entry has a `mail` attribute, while the application account has permission to read only `uid` and `cn`. A search may still return the entry with its permitted attributes, omitting `mail`. On some directories, a filter `(mail=lan@example.org)` may also fail to find the entry because the `mail` value is treated as absent for the active identity.

This lesson helps you distinguish **no results** from **no permission to view results**, understand entry-level and attribute-level search/read rights, inspect LDAP result codes, diagnose with the actual Bind identity, and write safe ACL tests.

After this lesson, you will be able to:

- Explain why an LDAP Search can finish with result code `success` while returning zero entries.
- Distinguish permissions to see an entry, use an attribute in a filter, and read an attribute's value.
- Recognize Active Directory's attribute-hiding behavior and OpenLDAP's search/read permission model.
- Understand how `LdapTemplate.search()` and `searchForObject()` represent empty results.
- Verify base DN, scope, filter, requested attributes, paging, and Bind identity.
- Compare results between the identity under diagnosis and an approved diagnostic account.
- Test insufficient-permission scenarios without exposing other users' data.

## 1. LDAP Success Does Not Mean All Data Is Visible

An LDAP Search consists of a request and a sequence of responses. The server may send zero or more `SearchResultEntry` messages followed by a `SearchResultDone` carrying a result code. If no entry matches the request from the active Bind identity's perspective, the server can still finish the Search with `success (0)`.

```text
SearchRequest
  baseObject = ou=people,dc=example,dc=org
  scope      = wholeSubtree
  filter     = (&(objectClass=inetOrgPerson)(uid=lan))
  attributes = uid, cn, mail
       |
       v
LDAP server evaluates filter and ACLs
       |
       +-- SearchResultEntry (0 or more entries)
       |
       v
SearchResultDone: resultCode = success (0)
```

Result code `success` confirms the protocol operation completed cleanly as processed by the server. It does **not** prove:

- That the directory holds no other entries besides those returned.
- That the Bind identity has permission to list every entry in the subtree.
- That every requested attribute is permitted to be read.
- That the filter can evaluate every attribute the application supplied.
- That the server searched across every referenced directory/server.

RFC 4511 specifies that Search executes **subject to access controls and other restrictions**. A filter-matching entry is returned only with attributes permitted by access controls. The attribute list inside `SearchResultEntry` may even be empty if no attributes were requested or permitted to be returned. Therefore, clients must inspect both entry contents and Search completion status, rather than inferring permissions from a single result list.

### 1.1. Two different forms of missing data

| Client symptom | What may be happening |
|---|---|
| Search returns `success`, zero entries | No matching entry; wrong base/scope/filter; entry hidden by ACL; filter uses an invisible attribute |
| Search returns entry without `mail` | Attribute does not exist; not requested; hidden by ACL; omitted by mapper/projection |
| Search returns entry with empty attribute | Attribute has no value; value hidden by ACL; request asked for types only; server policy |
| Search throws permission error | Server explicitly denies operation, e.g., `insufficientAccessRights (50)` or provider-mapped security exception |
| Search returns partial result | Referral, time/size limit, or continuation error; client may be configured to ignore certain exceptions |

**No single symptom is enough to conclude an ACL issue.** Verify the request and identity first, then inspect permissions layer by layer.

### 1.2. LDAP filters can evaluate to Undefined

RFC 4511 requires servers to evaluate filters using three-valued logic: `TRUE`, `FALSE`, or `Undefined`.

- `TRUE`: entry matches the filter and can be included in results, subject to ACLs.
- `FALSE`: entry does not match and is skipped.
- `Undefined`: server cannot determine the comparison—for example, an unrecognized attribute type/matching rule or invalid assertion value; entry is skipped.

For certain errors in attribute descriptions, matching rules, or assertion syntax, the RFC states the server **does not return an LDAP error** and instead evaluates the filter to `Undefined`. That is one reason a bad or incompatible filter can produce empty results without throwing an exception.

Additionally, some servers apply ACLs while evaluating filters. Active Directory is a clear example: an unreadable attribute may be treated as if it does not exist, even when referenced in a filter. Do not generalize AD-specific behavior as an identical rule for every LDAP server.

## 2. Distinguishing Entry Permissions from Attribute Permissions

LDAP permissions are not a single `canReadDirectory` flag. A server can decide independently whether a Bind identity is allowed to:

- See an entry in the directory tree.
- Use an attribute in a filter condition.
- Read the returned attribute value.
- Compare a value against an attribute using LDAP Compare.
- Modify an attribute or rename/delete an entry.

Consequently, a user may be able to see an entry yet not read some of its attributes, or use an attribute in a filter without being allowed to retrieve its value.

### 2.1. OpenLDAP: search and read are two different permissions

OpenLDAP defines access levels in ACLs. The permissions important for this lesson:

| Access level | Meaning |
|---|---|
| `disclose` | Allowed to disclose entry presence in certain errors |
| `auth` | Allowed to use attribute values for Bind authentication |
| `compare` | Allowed for LDAP Compare |
| `search` | Allowed to use the attribute in search filters |
| `read` | Allowed to read the attribute value in results |
| `write` | Allowed to modify/rename within permission scope |
| `manage` | Higher administrative privilege |

Levels are cumulative in order: `read` includes lower privileges such as `search`, `compare`, `auth`, and `disclose`. However, `search` does not automatically grant `read`.

Illustrative ACL for attribute `mail`:

```text
olcAccess: to attrs=mail
  by self read
  by users search
  by * none
```

In this example, authenticated users can use `mail` in filters, yet cannot read `mail` values on other people's entries. The entry's owner (`self`) has read permission. This is only an illustrative rule; real ACLs also depend on rule ordering, targets, scopes, prior rules, and database configuration.

With OpenLDAP, when investigating an empty search, inspect all of:

- Search permission on the target entry/branch.
- `search` permission on attributes appearing in the filter.
- `read` permission on attributes requested to be returned.
- Whether `disclose` affects error responses.

### 2.2. Active Directory: hidden attributes may be treated as nonexistent

Active Directory performs access checks using security descriptors. Per the MS-ADTS specification:

- For an object to appear in a search, the requester normally needs `RIGHT_DS_LIST_CONTENTS` on the parent object.
- To read an attribute, the requester normally needs `RIGHT_DS_READ_PROPERTY` on the attribute or its containing property set on the object.
- Without read permission, attribute values may be treated as **nonexistent** in both returned attribute lists and LDAP filters.

Example:

```text
Entry:
  uid = lan
  cn  = Lan Nguyen
  mail = lan@example.org

Bind identity permissions:
  read uid, cn
  no READ_PROPERTY on mail

Search filter:
  (&(objectClass=inetOrgPerson)(mail=lan@example.org))

Observed result:
  success, 0 entries
```

Here the entry exists, yet the server treats `mail` as absent for the requester. Exact permissions can have exceptions due to special attributes, search flags, property sets, and AD settings; verify docs and ACLs for the exact attribute and object.

**Consequence:** testing `mail=*` or an equality filter on an email address is not a reliable way to check entry existence if the caller lacks read/search permission on that attribute.

### 2.3. Search permission does not equal read permission

| Situation | OpenLDAP (ACL model) | Active Directory (common access-check model) |
|---|---|---|
| Permission to see entry | Depends on entry/branch permissions | Typically requires `LIST_CONTENTS` on parent |
| Permission to use attribute in filter | `search` on the attribute | Typically tied to readability / search permission under AD access checks |
| Permission to return attribute value | `read` on the attribute | `READ_PROPERTY` on the attribute/property set |
| Lacking attribute read permission | May return entry while omitting attribute | Value is treated as nonexistent in both results and filters |
| Explicitly lacking operation permission | May return insufficient access or hide via ACL | May return error or hide depending on operation/security policy |

Always distinguish permissions by directory product. Never copy OpenLDAP ACLs onto AD or infer AD ACLs from OpenLDAP access level names.

## 3. Other Causes That Also Produce Empty Results

Before concluding it is an ACL issue, rule out request errors. An LDAP Search has many parts; if even one part diverges from actual data, results can be empty.

| Component | Questions to check |
|---|---|
| Base DN | Are spelling, escaping, and naming context right? |
| Search scope | Using BASE/ONELEVEL when the entry sits deeper? |
| Filter | Are attribute names, `objectClass`, matching rules, and assertion values right? |
| Requested attributes | Did the client actually request the attribute to read? |
| Bind identity | Which DN did `ContextSource` bind with—anonymous or service account? |
| Search controls | Are `typesOnly`, count limit, time limit, or paging/sort controls set? |
| Referral | Is an entry in another naming context/server being followed? |
| Directory replica | Which DC/replica does the query hit; has data replicated yet? |

### 3.1. Base DN and scope

Three common scopes:

- `BASE`: inspects only the entry at the base DN itself.
- `ONELEVEL`: inspects only direct child entries.
- `SUBTREE`: searches the base and the entire subtree beneath it.

Example entry:

```text
dc=example,dc=org
└── ou=people
    └── ou=engineering
        └── uid=lan
```

Searching base `ou=people,dc=example,dc=org` with `ONELEVEL` does not return `uid=lan` because the entry resides under `ou=engineering`. With the same filter, `SUBTREE` can find the entry if ACLs allow.

Do not blindly switch every search to `SUBTREE` to "fix" empty results. A broader scope can expose or read more entries than intended, raise server load, and alter business boundaries. Choose base/scope aligned with OU boundaries and granted permissions.

### 3.2. Filters and matching rules

Inspect every assertion in the filter. Example:

```text
(&(objectClass=inetOrgPerson)(uid=lan))
(&(objectClass=person)(uid=lan))
(&(objectClass=inetOrgPerson)(mail=lan@example.org))
```

These filters are not equivalent. An entry may carry `inetOrgPerson` yet lack an `objectClass` or attribute assumed by the application. String values are also governed by schema matching rules: `caseIgnoreMatch`, `caseExactMatch`, locale-based matching rules, or server-specific rules.

If a filter uses an attribute hidden by ACLs, the server may treat the assertion as false/undefined. Thus, testing a broader filter solely to check existence must be done using an appropriately privileged diagnostic identity, not by opening permissions for all requests.

### 3.3. Requested attributes and mappers

An LDAP Search returns only requested and permitted attributes. If `SearchControls` requests only `uid` and `cn`, having `mail` absent from `Attributes` is completely normal:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[]{"uid", "cn"});
```

When calling `LdapTemplate.search` with an attribute list, the `attrs` argument defines the projection. Passing `null` generally requests all attributes the server permits returning, though this remains subject to ACLs and server policies. Never pass `null` as an attempt to bypass permissions.

In the mapper:

```java
AttributesMapper<PersonSummary> mapper = attributes -> {
    Attribute uidAttribute = attributes.get("uid");
    Attribute mailAttribute = attributes.get("mail");

    String uid = uidAttribute == null
            ? null
            : (String) uidAttribute.get();

    String mail = mailAttribute == null
            ? null
            : (String) mailAttribute.get();

    return new PersonSummary(uid, mail);
};
```

If `mailAttribute == null`, the mapper knows only that the attribute was absent from the received payload. It cannot tell on its own whether:

- The entry genuinely lacks `mail`.
- The Search did not request `mail`.
- The server hid `mail` via ACLs.
- A mapper/projection at another layer omitted `mail`.

Do not turn all these cases into an empty string `""`; keep the missing state explicit so the business layer can decide.

### 3.4. Time limits, size limits, and paging

A large search may be bounded by client or server:

- `sizeLimit`: maximum entry limit.
- `timeLimit`: search duration limit.
- Paged results: must keep fetching pages until the cookie completes.
- Referral/continuation: may require continuing on another server.

LDAP defines specific result codes for `sizeLimitExceeded (4)` and `timeLimitExceeded (3)`. Some Spring LDAP configurations ignore certain limit or partial-result exceptions; when they do, the application risks receiving only a partial subset. Inspect `LdapTemplate` settings, logs, and response controls before declaring results complete.

## 4. How Does Spring LDAP Represent Missing Results?

### 4.1. Search returning an empty List

`LdapTemplate.search(query, mapper)` returns the list of entries received and mapped. If the server returns SearchDone success yet no entries are visible/matching, the result is normally an empty list:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonSummary(String uid, String cn, String mail) {}

class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findPeople(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<PersonSummary> mapper = attributes -> {
            String foundUid = attributes.get("uid") == null
                    ? null
                    : (String) attributes.get("uid").get();
            String cn = attributes.get("cn") == null
                    ? null
                    : (String) attributes.get("cn").get();
            String mail = attributes.get("mail") == null
                    || attributes.get("mail").size() == 0
                    ? null
                    : (String) attributes.get("mail").get();
            return new PersonSummary(foundUid, cn, mail);
        };

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

When the list is empty, you can conclude only that **no entries were returned for this request**. You must not conclude definitively that the user does not exist or that the caller lacks permission.

In the example, the mapper gets `mail == null` if the value is absent from the payload. It receives no metadata explaining whether the server hid the attribute or the attribute was never stored.

### 4.2. Searching for a single entry

`searchForObject()` and `searchForContext()` require exactly one result. Under current APIs, Spring LDAP throws `IncorrectResultSizeDataAccessException` if zero or more than one entry is found.

If the server hides an entry via ACLs, the application may still receive `IncorrectResultSizeDataAccessException` just as when no entry matches. This exception describes the result cardinality observed by the client—not proof of global nonexistence or an ACL decision.

Never catch `IncorrectResultSizeDataAccessException` and translate it into "access denied" without evidence. Nor should you catch it and automatically re-run the same query using an admin account.

### 4.3. NameNotFoundException can be interpreted as no results

The Javadoc for `LdapTemplate.search(SearchExecutor, ...)` notes that `NameNotFoundException` may be ignored and interpreted as no entries found. In current Spring LDAP, `ignoreNameNotFoundException` defaults to `false`; if the application sets it to `true`, a wrong or missing base DN can surface as an empty list. Older versions may have different defaults, so check your exact version and configuration.

During diagnosis, verify the base DN with an appropriate operation and an authorized inspection identity. If the application needs to distinguish a nonexistent base from empty results, review `ignoreNameNotFoundException` in your Spring LDAP version and test behavior after changing it. Do not toggle this setting blindly if the system relies on existing referral/AD handling.

### 4.4. When the server explicitly denies access

LDAP result code `insufficientAccessRights (50)` indicates the requester lacks sufficient permissions for the operation. The JNDI provider and Spring LDAP can map security failures to runtime exceptions in Spring LDAP's hierarchy, such as `NoPermissionException` or `NamingSecurityException`, depending on the root exception and provider.

However, not every ACL denial is surfaced as result code 50. A directory may:

- Hide entries or attributes and return Search success.
- Substitute another error code to avoid disclosing an entry's existence.
- Return `noSuchObject (32)` when refusing to confirm a target.
- Return `insufficientAccessRights (50)` when explicitly refusing the operation.

RFC 4511 notes that result codes may be substituted to prevent unauthorized disclosure—for example, returning `noSuchObject` instead of `insufficientAccessRights`. Diagnostic messages are likewise not a standard interface for applications to infer ACLs; wording varies across servers and versions.

### 4.5. Exception-ignoring flags can make results look more complete than they are

Current Spring LDAP exposes these flags:

| Property | Current default | Effect |
|---|---:|---|
| `ignoreNameNotFoundException` | false | When enabled, `NameNotFoundException` from a missing base is treated as no entries found |
| `ignorePartialResultException` | false | When enabled, `PartialResultException` is ignored; results behind referrals may be lost |
| `ignoreSizeLimitExceededException` | true | When enabled, `SizeLimitExceededException` is ignored; the list may contain only entries read before hitting the limit |

Especially with Active Directory, `PartialResultException` can appear because the server does not handle referrals automatically as expected by the client. Enabling `ignorePartialResultException` lets the query continue, yet also means referrals were skipped with no guarantee all naming contexts were searched.

Example Java configuration to surface errors clearly in a diagnostic environment:

```java
LdapTemplate diagnosticTemplate = new LdapTemplate(contextSource);
diagnosticTemplate.setIgnoreNameNotFoundException(false);
diagnosticTemplate.setIgnorePartialResultException(false);
diagnosticTemplate.setIgnoreSizeLimitExceededException(false);
```

This configuration is for **surfacing issues during diagnosis**. Before applying it to production, check its impact on AD referrals, paging, and count limits. If business logic intentionally uses a count limit to fetch top-N results, ignoring `SizeLimitExceededException` may be deliberate; in that case, the API must clearly indicate the result is bounded rather than complete.

## 5. Layer-by-Layer Diagnostic Workflow

The goal of diagnosis is to pinpoint where the request diverged without widening end-user privileges. Follow the order below to avoid mistaking a filter bug for an ACL restriction.

### Step 1: confirm the actual Bind identity

Record:

- The LDAP endpoint/host and port the application connects to.
- The Bind DN or authentication mechanism configured in `ContextSource`.
- Whether the application uses a service account, user Bind, SASL, or proxy authorization.
- Whether connection pooling can reuse a context previously bound as another identity.
- Default base DN and environment properties affecting the connection.

You can use `ldapwhoami` to verify a Bind with the corresponding credentials:

```bash
ldapwhoami -x -H ldaps://ldap.example.org:636 \
  -D "uid=lan,ou=people,dc=example,dc=org" -W
```

The command returns the Bind's authorization identity if the server supports the Who Am I extended operation. It confirms the credentials used in that test. However, running a standalone command does not prove an already-pooled connection in the application carries the same identity. For pooled connections or proxy authorization, inspect the identity of the actual connection/application path using server-supported mechanisms and real `ContextSource` configuration.

Never write passwords, bind tokens, or full `SecurityContext` objects to logs. Log only controlled principal types, such as `SERVICE_ACCOUNT` or a pseudonymized actor ID.

### Step 2: lock down the exact SearchRequest

Before comparing permissions, record the exact same parameter set:

| Parameter | Example |
|---|---|
| Endpoint | `ldaps://ldap.example.org:636` |
| Base DN | `ou=people,dc=example,dc=org` |
| Scope | `sub` |
| Filter | `(&(objectClass=inetOrgPerson)(uid=lan))` |
| Attributes | `uid cn mail` |
| Referral policy | follow/ignore/throw per current configuration |
| Limits | client/server size limit and time limit |
| Paging/sort | request controls and cookie state |

Never compare two results if one command uses `SUBTREE` and the other uses `ONELEVEL`, or one fetches all attributes while the other requests only `uid`. Those differences invalidate comparison.

### Step 3: run the exact same SearchRequest with the application's Bind identity

OpenLDAP command-line client example:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=lan,ou=people,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail
```

`-W` prompts for the password interactively, keeping passwords out of shell history and process lists. Use the exact same endpoint, base, scope, filter, and attribute projection as the application.

### Step 4: compare using an approved diagnostic account

If organizational policy permits, run the **exact same request** using a diagnostic account authorized to view the entries/attributes under investigation:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "cn=ldap-audit,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail
```

Diagnostic accounts are strictly for controlled operational procedures; never embed these credentials in the application and never use them as an automatic fallback when a user query returns empty.

Interpretation:

| Application identity | Diagnostic identity | Primary possibilities to check |
|---|---|---|
| Entry returned | Entry returned | Request likely valid; check attribute projection/ACLs per field |
| No entry | Entry returned | ACLs, Bind identity, search permissions, or filter attribute are top suspects |
| Entry returned, missing `mail` | Entry returned with `mail` | Attribute-level read permission is the primary suspect |
| No entry | No entry | Base/filter/scope, data, replica, referral, or neither identity has permission |
| Varies by server | Varies by server | Replication, Global Catalog, referrals, or naming contexts may differ |

Discrepancies are **directional evidence**, not an automatic conclusion. Ensure both commands hit the same server/replica with the identical request before blaming ACLs.

### Step 5: isolate entry, filter, and attribute checks

When you have a known, permitted test DN in a test environment, run isolated checks:

1. Search the entry by an identifier attribute the caller is permitted to use.
2. Return `uid`/`cn` first, then separately request the missing attribute.
3. Try using the suspect attribute in a filter, and compare with a filter using another attribute the caller is permitted to search.
4. If supported by the directory, run a Compare operation solely within approved ACL tests to check compare permissions; never turn Compare into a data-probing oracle.
5. Cross-check findings against server-side ACLs/effective access.

Example matrix:

| Search/filter | Returning attributes | What to isolate |
|---|---|---|
| `(uid=lan)` | `uid cn` | Is the entry visible? |
| `(uid=lan)` | `uid cn mail` | Is `mail` readable? |
| `(mail=lan@example.org)` | `uid` | Can `mail` be used in a filter? |
| `(objectClass=inetOrgPerson)` | `uid` | Are search scope and entry visibility right? |

Use only test DNs and synthetic data in test environments. In production, never issue bulk queries to probe sensitive attributes of other users.

## 6. Inspecting ACLs by Directory Product

### 6.1. OpenLDAP: using slapacl

OpenLDAP provides `slapacl` to evaluate server ACLs for a specific authentication DN and target entry. Example:

```bash
slapacl -F /etc/ldap/slapd.d \
  -D "uid=lan,ou=people,dc=example,dc=org" \
  -b "uid=target,ou=people,dc=example,dc=org" \
  "entry/search" "mail/search" "mail/read"
```

In this command:

- `-D` is the simulated authentication DN used to match `by` clauses in ACLs.
- `-b` is the DN of the target entry being checked.
- `entry/search` checks search permission on the `entry` pseudo-attribute.
- `mail/search` checks permission to use `mail` in filters.
- `mail/read` checks permission to read `mail` values.

The `-F` path must point to the config directory of the right OpenLDAP instance. `slapacl` must run on a host or environment with permission to read the directory configuration; it evaluates existing rules without modifying ACLs. If ACLs depend on peername, TLS, SASL SSF, proxy authorization, or data on other objects, supply or inspect those factors because a simple invocation may not model the live session completely.

Inspect `olcAccess` rule ordering: the first matching rule can decide the outcome. A `to attrs=mail` rule placed later has no effect if an earlier rule already matched more broadly. Also inspect ACLs on parent entries/branches, not just attribute rules.

### 6.2. Active Directory: checking parent and property permissions

In AD, inspect the Security Descriptor and effective permissions on both the parent object and target object:

- `List Contents` on the parent/naming context so the object can appear in searches.
- If the environment enables `List Object` mode via heuristic `fDoListObject`, also check `RIGHT_DS_LIST_OBJECT` on the object; AD does not enforce this permission by default.
- `Read Property` on the attribute or the property set containing it.
- Whether permissions inherit from the OU or inheritance is blocked.
- Whether the attribute belongs to special attributes or has search flags/`dSHeuristics` altering access checks.
- Which domain controller the application queries; Global Catalog queries can return a different attribute set than the domain LDAP endpoint.

Use organization-approved AD admin tools (such as Advanced Security Settings/Effective Access or security descriptor inspection tools) to evaluate the exact principal on the exact object. Never spot one ACE in a list and conclude the user has permission: account for deny ACEs, group memberships, inheritance, property sets, and actual security context.

### 6.3. Never modify ACLs just to make the symptom vanish

When a permission gap is found, identify the exact business operations required:

- Search/list entries?
- Which attributes are needed in filters?
- Which attributes are needed to read?
- Compare or modify?

Grant least-privilege permissions for the specific principal, target, and attributes. For example, if an application only filters by `mail` without displaying addresses, policy may allow `search` without `read` on that attribute in some OpenLDAP configurations. For AD, verify actual behavior and permissions under AD access checks.

Never grant broad `read` across an entire subtree when an application only needs a few attributes. Never grant `GenericAll`/admin rights to "fix" a search error.

## 7. Testing Permissions and Concealed Results

A default embedded LDAP server may not fully simulate OpenLDAP or Active Directory ACLs. For this topic, integration tests should target a test directory with ACLs matching the deployment environment.

### 7.1. Preparing test data

Create two users and a broader-permission audit account in a **dedicated test directory**:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    │   ├── objectClass: inetOrgPerson
    │   ├── uid: lan
    │   ├── cn: Lan Nguyen
    │   └── mail: lan@example.org
    └── uid=binh
        ├── objectClass: inetOrgPerson
        ├── uid: binh
        ├── cn: Binh Tran
        └── mail: binh@example.org
```

Configure distinct ACLs for `lan`, `binh`, and `ldap-audit`. For example:

- `lan` can see `uid` and `cn`; `mail` is unreadable.
- `binh` can read `uid`, `cn`, and `mail`.
- `ldap-audit` has approved diagnostic permissions on test entries.

On OpenLDAP, you can craft a test rule granting a user `search` on `mail` without `read`, proving filter evaluation and attribute retrieval are separate rights. On AD, create test ACLs omitting `READ_PROPERTY` on `mail` for one user; verify filter behavior per AD specification on your server version.

### 7.2. Integration test using two Bind identities

Conceptual test with two `LdapTemplate` instances configured with separate `ContextSource` beans for the user and diagnostic account:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

class DirectoryVisibilityIntegrationTest {

    private final LdapTemplate lanTemplate;
    private final LdapTemplate auditTemplate;

    DirectoryVisibilityIntegrationTest(
            LdapTemplate lanTemplate,
            LdapTemplate auditTemplate) {
        this.lanTemplate = lanTemplate;
        this.auditTemplate = auditTemplate;
    }

    @Test
    void comparesVisibleResultsForSameSearchRequest() {
        LdapQuery sameQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("lan");

        var lanResults = lanTemplate.search(
                sameQuery, attrs -> attrs.get("uid").get());
        var auditResults = auditTemplate.search(
                sameQuery, attrs -> attrs.get("uid").get());
        var lanMail = lanTemplate.search(
                sameQuery, attrs -> attrs.get("mail") == null
                        || attrs.get("mail").size() == 0
                        ? "<hidden-or-absent>"
                        : attrs.get("mail").get().toString());
        var auditMail = auditTemplate.search(
                sameQuery, attrs -> attrs.get("mail") == null
                        || attrs.get("mail").size() == 0
                        ? "<hidden-or-absent>"
                        : attrs.get("mail").get().toString());

        // These expectations hold only for the designed test ACLs:
        assertThat(auditResults).containsExactly("lan");
        assertThat(lanResults).containsExactly("lan");
        assertThat(lanMail).containsExactly("<hidden-or-absent>");
        assertThat(auditMail).containsExactly("lan@example.org");
    }
}
```

The example illustrates testing **entry visibility** when ACLs still let Lan see the entry. If a test models object-level hiding, update the `lanResults` assertion per the test directory's ACL policy, e.g., an empty list. Never reuse one generic assertion across every LDAP product: OpenLDAP ACLs and AD access checks can express the same restriction differently.

### 7.3. Testing attribute-level visibility

With an ACL allowing the user to see the entry but not read `mail`, verify:

1. Search by `uid=lan` returns the entry.
2. Mapper reads `uid` and `cn`.
3. `Attributes.get("mail")` is `null` or holds no values per server behavior.
4. Filtering on `mail` yields results consistent with server `search`/access-check rules.
5. The identical request via the diagnostic identity returns `mail` if test ACLs allow.

On OpenLDAP, if the user has `mail/search` without `mail/read`, the filter can match yet the value is withheld. On AD, if the user lacks read access on the attribute, the filter may behave as though the attribute does not exist. Tests must reflect the actual server running.

### 7.4. Recommended integration test matrix

| Test case | Expected result |
|---|---|
| Valid base/filter/scope, fully permitted user | Entry and required attributes returned |
| Truly no matching entry | Search succeeds with zero entries |
| Wrong base DN, `ignoreNameNotFoundException=false` | Missing-base error is preserved |
| Wrong base DN, NameNotFound ignored | Behavior explicitly tested; not confused with no-match |
| `ONELEVEL` scope when entry is in deeper subtree | Entry not found |
| Projection omits `mail` | Mapper receives no `mail` even when user ACL allows it |
| User lacks read permission on `mail` | Entry/attribute hidden per server ACLs |
| User lacks permission to filter on `mail` | Results filtering on `mail` reflect server policy |
| `sizeLimit` exceeded | Exception/partial-result behavior is surfaced |
| Unfollowed referral | Results marked incomplete or error preserved |
| Two Bind identities run identical request | Results differ accurately per designed ACLs |
| Pool/context uses wrong Bind identity | Test fails and clearly identifies actual identity |

### 7.5. Testing the mapper when an attribute is absent

Unit tests for mappers should verify that a missing attribute neither crashes code nor fabricates valid-looking placeholder data:

```java
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<PersonSummary> mapper = attrs -> {
    Attribute mailAttribute = attrs.get("mail");
    String mail = mailAttribute == null || mailAttribute.size() == 0
            ? null
            : (String) mailAttribute.get();
    return new PersonSummary(
            (String) attrs.get("uid").get(),
            (String) attrs.get("cn").get(),
            mail);
};
```

Asserting `mail == null` only confirms the mapper handles an incomplete payload. It does not determine whether the cause was an ACL or absent data; that distinction belongs in integration tests against a real directory and identity.

## 8. Service-Layer Design When Results May Be Hidden

### 8.1. Do not turn empty results into ACL conclusions

A service can represent its internal outcome neutrally:

```java
public sealed interface PersonLookupResult {
    record Found(PersonSummary person) implements PersonLookupResult {}
    record NoVisibleMatch() implements PersonLookupResult {}
}
```

`NoVisibleMatch` means the current request returned no entries. It neither asserts the entry does not exist anywhere in the directory nor asserts the user lacks permissions. When business workflows need to distinguish causes, use a separate diagnostic step under an approved identity/permission set; never infer it from an empty list.

### 8.2. Never automatically fall back to a higher-privilege account

Avoid this pattern:

```text
Search with user credentials
       |
       +-- Results found -> return
       |
       +-- Empty -> retry with admin/service account
                        |
                        v
                 Return data to the user
```

Such a fallback turns an ACL boundary into a privilege-escalation path. If a service account executes business queries, user authorization must be enforced explicitly at the application layer before reading data; the service account must hold least-privilege permissions and queries must be scoped by tenant/ownership. Never use admin results to silently backfill user results.

### 8.3. Be careful with caching

RFC 4511 requires implementations that cache LDAP data to ensure access controls remain enforced when cached information is served to multiple clients. A shared cache can leak data if results fetched under a broad identity are served to a restricted identity.

If caching search results:

- Cache keys must include required tenant and authorization context, not just filter/base.
- Never share sensitive entries/attributes across Bind identities with differing ACLs.
- Have an invalidation strategy when ACLs or group memberships change.
- Cache must never turn user A's `NoVisibleMatch` into data from an admin or user B query—or vice versa.
- Never cache a hidden attribute as a permanently empty value if subsequent queries may use a different identity/permission set.

### 8.4. Avoid creating an existence oracle

An API returning `403` when an entry exists yet the caller lacks permission, and `404` when the entry does not exist, can leak the existence of users or attributes. Response policy depends on business requirements, though returning a neutral response for both cases should be considered whenever existence itself must be protected.

Never expose DNs, `matchedDN`, diagnostic messages, or sensitive attribute names in public responses. Internal logs should record only what is necessary for investigation while complying with data-protection policies.

## 9. Common Anti-Patterns

| Anti-pattern | Why it is wrong | How to handle |
|---|---|---|
| Empty list means entry does not exist | Server may filter entries via ACLs | Interpret as no entries returned for the request |
| Null attribute means attribute is not stored | May have been omitted from projection or hidden | Check projection and permissions using a diagnostic identity |
| Every empty result is reported as access denied | May be a wrong filter/base/scope | Diagnose the request first; do not guess ACLs |
| Auto-retrying with admin when list is empty | Can bypass caller authorization | Enforce explicit authorization; never escalate on fallback |
| Using `mail=*` to probe hidden emails | Can create an existence oracle | Inspect ACLs on a test directory |
| Ignoring all exceptions to avoid errors | Can mask partial results/referrals/limits | Configure explicitly, log, and test completeness |
| Using `SUBTREE` for every query | Widens data exposure and server load | Choose base/scope per business boundary |
| Global cache keyed only by filter/base | Ignores ACL differences across principals | Partition cache by authorization context |
| Logging full DNs/attributes/diagnostics | Can leak directory structure and PII | Log actor IDs, request IDs, and high-level outcomes |

## 10. Self-Assessment Questions

1. Why can an LDAP Search return `success (0)` with zero entries?
2. What roles do `SearchResultEntry` and `SearchResultDone` play?
3. What evaluation values can an LDAP filter produce? When can a filter become `Undefined`?
4. How does OpenLDAP distinguish `search` from `read`?
5. In Active Directory, how do `List Contents` and `Read Property` affect searches?
6. Why can a hidden attribute in AD cause a filter referencing that attribute to return zero entries?
7. Why is `Attributes.get("mail") == null` insufficient proof that the attribute does not exist?
8. How does `LdapTemplate.search()` differ from `searchForObject()` in representing results?
9. How can `ignoreNameNotFoundException`, `ignorePartialResultException`, and `ignoreSizeLimitExceededException` affect result completeness?
10. Why should you compare the identical SearchRequest across the application Bind identity and a diagnostic identity?
11. Which permissions does `slapacl` help verify in OpenLDAP?
12. Why must you never retry with an admin account when a user query returns an empty list?
13. How must an LDAP cache preserve access controls across clients?
14. How do you design an API to avoid disclosing the existence of protected entries?

**Takeaway:** an LDAP result reflects the view of **Bind identity + SearchRequest + ACLs + directory server**, not a complete inventory of all stored data. A `success` search with zero entries or a missing attribute may be a true no-match, a malformed request, an omitted projection, or ACL-concealed data. Separate visibility of entries, using attributes in filters, and reading attribute values; verify base/scope/filter/identity; compare with an approved diagnostic account; inspect ACLs per directory product; and never use fallbacks or caches to bypass permissions.

### References

- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, filter logic, `SearchResultEntry`/`Done`, access controls, and result codes.
- Microsoft Learn — [MS-ADTS: Access Checks](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/8271b44d-a755-4872-a762-1ac57152099d): object visibility rights, `RIGHT_DS_LIST_CONTENTS`, `RIGHT_DS_READ_PROPERTY`, and how invisible attributes are treated as nonexistent.
- Microsoft Learn — [MS-ADTS: Access Rights](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/990fb975-ab31-4bc1-8b75-5da132cd4584): definitions of `RIGHT_DS_LIST_CONTENTS`, `RIGHT_DS_LIST_OBJECT`, and `RIGHT_DS_READ_PROPERTY`.
- OpenLDAP Administrator's Guide — [Access Control](https://www.openldap.org/doc/admin26/access-control.html): access levels `disclose`, `auth`, `compare`, `search`, `read`, `write`, `manage`.
- OpenLDAP man page — [slapacl(8)](https://man7.org/linux/man-pages/man8/slapacl.8.html): checking permissions by authentication DN, target DN, and attribute access.
- Spring LDAP API — [LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search, mappers, search controls, and exception-ignoring flags.
- Spring LDAP API — [LdapOperations](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapOperations.html): `search`, `searchForObject`, `searchForContext`, and cardinality exceptions.
- Spring LDAP API — [LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): base, search scope, attribute projection, count/time limits, and filter builder.
- Spring LDAP — [Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): default search scope, count/time limits, and `NameNotFound`/`PartialResult` handling configuration.
- Spring LDAP API — [NoPermissionException](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/NoPermissionException.html): runtime exception corresponding to JNDI `NoPermissionException`.
