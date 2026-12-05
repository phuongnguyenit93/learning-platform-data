# Choosing Operations Aligned with the Business Contract

## Lesson Objectives

When using **SPRING_LDAP**, a common design mistake is picking an API based on a familiar method name rather than asking **what the business logic must guarantee**. For example: "finding a person by `uid`" differs from "reading the exact entry at a DN", "verifying a password" differs from "checking whether an entry exists", and "updating an email" differs from "changing a DN".

**`LdapTemplate`** provides operations such as `search`, `lookup`, `authenticate`, `bind`, `modifyAttributes`, `rename`, and `unbind`. This lesson belongs to the **LdapTemplate** chapter and guides you in choosing operations by **business contract**: inputs, expected outcomes, side effects, required permissions, error scenarios, and retryability.

After this lesson, you will be able to:

1. Choose `lookup` or `search` depending on whether the DN is already known or only criteria are known.
2. Distinguish `authenticate` for verifying credentials from `search` for looking up users.
3. Choose `bind` to **add an entry**, `modifyAttributes` to **edit attributes**, `rename` to **change a DN**, and `unbind` to **delete an entry**.
4. Design service outcomes for not-found, multiple matches, schema violations, insufficient permissions, or uncertain write-operation state.
5. Apply DN builders, filter builders, `ContextSource`, TLS, and testing so operations uphold their contract.

## 1. The Business Contract Matters More Than the API Name

A business contract must clearly define:

| Contract Component | Question to Answer |
| --- | --- |
| **Target and identifier** | Is the entry identified by DN or by an attribute such as `uid`? |
| **Inputs** | Search string, DN, password, entry data, or attribute modifications? |
| **Preconditions** | Must the parent entry exist? Must the target entry exist or not yet exist? |
| **Side effect** | Read-only, authenticate, create, update, rename, or delete? |
| **Permissions** | Which LDAP identity is authorized to perform it? What is the caller's application permission? |
| **Result** | List, single entry, authentication boolean, or write success status? |
| **Failures** | How are non-existence, duplicates, insufficient permissions, schema violations, or connection drops represented? |
| **Retries** | Could repeating the operation cause side effects or errors because it already succeeded earlier? |

**Example:** an HTTP API `GET /people/lan` may need to find a user by `uid` if DIT placement varies by department. In that case, `lookup("uid=lan,ou=People")` is unreliable; `search` with filter `(uid=lan)` within an authorized scope makes more sense.

Conversely, with a specific DN already obtained from a query result, `lookup` is the direct way to read that exact entry without building another search filter.

## 2. LdapTemplate Operation Selection Map

| Business Contract | Usually Appropriate Operation | Control Points |
| --- | --- | --- |
| Read an entry when **DN is already known** | `lookup(name, mapper)` | DN relative to `ContextSource`, whether the entry exists |
| Find entries by criteria | `search(query, mapper)` | Base/scope, filter, result count, attribute projection |
| Check whether a user **knows a password** | `authenticate(query, password)` or suitable auth mechanism | Empty passwords, search/bind permissions, error info, account policy |
| Add a new entry | `bind(dn, null, attributes)` | DN does not yet exist, parent entry exists, schema, add permissions |
| Edit an entry's attributes | `modifyAttributes(dn, changes)` | Edit only intended attributes, no unintended overwrites |
| Change RDN or move branch | `rename(oldDn, newDn)` | Source/target DN, permissions, DN references in other entries |
| Delete an entry | `unbind(dn)` | Delete only authorized entries, handle child entries and references |
| List names under a branch | `list` or `search` depending on need | Listing names vs. returning filtered attribute sets |

Some APIs support additional overloads, context mappers, and fluent `LdapClient`. This table focuses on **semantics** without claiming a single identical signature across every Spring LDAP version.

```mermaid
flowchart TD
    A["Directory need"] --> B{"Does it modify an entry?"}
    B -->|No| C{"Need credential verification?"}
    C -->|Yes| D["authenticate / authentication service"]
    C -->|No| E{"Exact DN already known?"}
    E -->|Yes| F["lookup"]
    E -->|No| G["search with query/filter"]
    B -->|Yes| H{"What kind of change?"}
    H -->|Add entry| I["bind entry"]
    H -->|Modify attributes| J["modifyAttributes"]
    H -->|Change RDN/branch| K["rename"]
    H -->|Delete entry| L["unbind"]
```

**Note:** `bind` when calling an entry-creation API and **LDAP Bind** for connection authentication have two different meanings. Never choose `ldapTemplate.bind(...)` to verify a password.

## 3. Sample Data and Configuration Used in This Lesson

Suppose the test directory has:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   ├── uid=mai
│   └── ou=Contractors
│       └── uid=nam
└── ou=Groups
    └── cn=Developers
```

A sample entry:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The `ou=Contractors` branch in the example shows **you cannot deduce a DN solely from a UID** when users can reside in multiple OUs. Creation, modification, and deletion below apply only to **test entries**, never to a directory serving real users.

In Spring Boot with Spring LDAP dependencies and matching configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

`spring.ldap.base` sets the `ContextSource` base. DNs passed to many `LdapTemplate` operations are typically **relative** to this base:

```text
Passed DN:          uid=lan,ou=People
ContextSource base: dc=example,dc=org
Effective DN:       uid=lan,ou=People,dc=example,dc=org
```

Do not append the `dc=example,dc=org` suffix again when the context already applies a base. All subsequent `Name` examples are constructed **relative to the base**. The `LDAPS URL`, bind DN, and DIT branches are illustrative; running them requires a valid server, schema, ACLs, and truststore.

### Constructing DNs Safely with a Builder

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

final class DirectoryNames {
    private DirectoryNames() {}

    static Name person(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }
        return LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();
    }
}
```

`LdapNameBuilder` accepts **raw RDN values**, encoding special characters properly per DN syntax. Never concatenate `"uid=" + uid` when a UID may contain commas, plus signs, or backslashes.

## 4. Choosing lookup When the Contract Already Knows the DN

The contract **"read information at DN X"** fits `lookup`. There is no need for a broad search just to read a single entry whose DN is already known accurately.

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;

record PersonPreview(String displayName, String email) {}

class PersonLookupService {
    private final LdapTemplate ldap;

    PersonLookupService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    PersonPreview byDn(Name dn) {
        return ldap.lookup(dn, (Attributes attrs) ->
                new PersonPreview(
                        (String) attrs.get("cn").get(),
                        attrs.get("mail") == null ? null
                                : (String) attrs.get("mail").get()
                ));
    }
}
```

This is a short example for a known schema and fixture. In production code, verify that `cn` exists/is readable and check for multivalued or binary values rather than assuming `attrs.get("cn").get()` is always valid.

When `lookup` does not find the DN, the operation can raise a name-not-found error (depending on the overload and how Spring LDAP translates JNDI exceptions). The service must decide whether to translate that scenario into **not found** or an optional result per contract, without masking network, TLS, or permission errors.

### When Should You Not Lookup from UID?

If you only have `uid="nam"` while the entry resides under `ou=Contractors,ou=People`, manually constructing `uid=nam,ou=People` will target the wrong name. Use `search` by attribute to **discover the real DN**, then use that DN for operations requiring an exact name.

## 5. Choosing search When Only Criteria Are Known

Contracts such as **"find the person with this UID"**, **"list people in department A"**, or **"find groups containing member B"** are search problems: the result can be 0, 1, or multiple entries.

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

record PersonRow(String uid, String fullName, String email) {}

class PersonSearchService {
    private final LdapTemplate ldap;

    PersonSearchService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    List<PersonRow> findByUid(String uid) {
        LdapQuery q = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldap.search(q, (Attributes attrs) ->
                new PersonRow(
                        firstString(attrs, "uid"),
                        firstString(attrs, "cn"),
                        firstString(attrs, "mail")
                ));
    }

    static String firstString(Attributes attrs, String key)
            throws NamingException {
        Attribute value = attrs.get(key);
        if (value == null || value.size() == 0) {
            return null;
        }
        Object first = value.get();
        return first instanceof String ? (String) first : null;
    }
}
```

`LdapQueryBuilder` creates structured filters so an input like `uid="lan*"` is treated as a **value to compare**, not automatically converted into a wildcard. `attributes(...)` specifies the returned projection; attributes referenced in the filter are not automatically included in results.

### Return Contract When Searching for a Single Account

If the business contract requires **at most one person** by UID, the service must explicitly define:

| Matching Entry Count | Example Handling |
| --- | --- |
| **0** | Return `Optional.empty()` or appropriate business not-found |
| **1** | Return the mapped entry |
| **More than 1** | Report conflict/non-uniqueness rather than arbitrarily picking the first item |
| **Search failed** | Report a directory error explicitly; do not return a fake empty result |

Example:

```java
import java.util.List;
import java.util.Optional;

Optional<PersonRow> findUniqueByUid(PersonSearchService service, String uid) {
    List<PersonRow> rows = service.findByUid(uid);
    if (rows.isEmpty()) {
        return Optional.empty();
    }
    if (rows.size() != 1) {
        throw new IllegalStateException("UID is not unique in search scope");
    }
    return Optional.of(rows.get(0));
}
```

There is no universal LDAP constraint guaranteeing that entries across different OUs must have unique `uid` values. If the application requires uniqueness, design a namespace/schema/index or explicit enforcement strategy.

### When You Need the Entry's DN, Not Just Attributes

`AttributesMapper` receives the returned attributes. **The DN is not a universal attribute named `dn`**. When you need to retain the real name for editing, deleting, or renaming, use `ContextMapper` and `DirContextOperations` per the Spring LDAP API:

```java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

List<Name> dns = ldap.search(
        query().base("ou=People").where("uid").is("nam"),
        (ContextMapper<Name>) ctx ->
                ((DirContextOperations) ctx).getDn()
);
```

When using the returned `Name`, stay consistent about relative DNs versus `ContextSource` and how APIs apply the base. Do not concatenate strings to produce a full name without confirming the returned name's semantics.

## 6. Choosing authenticate When the Business Contract Requires Credential Verification

A login feature has the contract **"the user proves right to use an identity with valid credentials"**. Searching for an account and seeing that it exists **does not satisfy** this contract.

In LDAP models using username/password, `LdapTemplate` offers an `authenticate` API that locates the matching DN and verifies credentials per library and directory server behavior.

Example in a dedicated authentication service:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class DirectoryAuthenticationService {
    private final LdapTemplate ldap;

    DirectoryAuthenticationService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    boolean verify(String username, String password) {
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery query = query()
                .base("ou=People")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        return ldap.authenticate(query, password);
    }
}
```

**Key point:** Binding with a user DN **and an empty password** may be treated by some servers as an *unauthenticated simple bind*, succeeding at the protocol level yet leaving the connection anonymous. Login flows must **reject empty passwords before binding**, and never interpret a search result as successful authentication.

In real deployments, align with directory policies: whether the service account can search for user DNs; whether accounts can be locked or expired; whether MFA/SSO is required; and what messages may be shown to end users. `authenticate` does not replace all enterprise authentication requirements by itself.

| Scenario | Response |
| --- | --- |
| Valid username/password per policy | Authentication succeeds; proceed to resolve application permissions |
| Empty password | Reject before LDAP Bind |
| Invalid credentials | Authentication fails; avoid revealing whether the username exists |
| User DN not found | Fail per login policy; do not auto-create accounts |
| Directory server unreachable | Infrastructure/auth availability error; do not pretend "wrong password" |
| Search yields multiple DNs for same username | Never arbitrarily pick one DN to authenticate |

**Separate authentication from authorization:** A successful bind only verifies credentials under the chosen mechanism. Whether the user may edit emails, browse groups, or call admin APIs must be decided by application policies and appropriate LDAP permissions.

## 7. Choosing bind to Create a New Entry

When the business contract is **"create a user that does not yet exist under the specified branch"**, the matching `LdapTemplate` operation is **`bind` to add an entry**.

Do not confuse this with LDAP Bind in authentication flows: here `bind(dn, null, attributes)` asks the server to create an entry.

Example for a test environment only, assuming `ou=People` already exists and the directory supports the object classes:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.LdapTemplate;

class PersonCreateService {
    private final LdapTemplate writerLdap;

    PersonCreateService(LdapTemplate writerLdap) {
        this.writerLdap = writerLdap;
    }

    void createTestPerson(String uid, String cn, String sn) {
        Name dn = DirectoryNames.person(uid);

        BasicAttributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", cn);
        attrs.put("sn", sn);

        writerLdap.bind(dn, null, attrs);
    }
}
```

**Preconditions and guaranteed outcomes:**

- Parent DN exists and lies inside a branch permitted for adding entries.
- New DN does not yet exist; if it already exists, handle **duplicate entry** instead of overwriting.
- Attributes satisfy the schema: appropriate `objectClass` values, `cn`, `sn`, and any server-required attributes.
- The write bind identity has add permissions; read-only accounts must not be used here.
- After success, you can `lookup` the entry on the test server to verify state.

**Idempotency note:** Calling `bind` twice on the same DN is not automatically "create if absent". The second call may be rejected because the entry already exists; never use a `catch all` that treats every second-call error as success.

Regarding uniqueness and concurrency, checking "does not exist" in Java before calling bind **does not eliminate race conditions**: another client can add the same DN between the two steps. Handle duplicate-creation errors returned by the server.

## 8. Choosing modifyAttributes to Edit Attributes

The contract **"change only entry X's email, preserving all other attributes"** should use `modifyAttributes`, not deleting and recreating the entry.

Example replacing `mail`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

class PersonUpdateService {
    private final LdapTemplate writerLdap;

    PersonUpdateService(LdapTemplate writerLdap) {
        this.writerLdap = writerLdap;
    }

    void replaceMail(Name dn, String newMail) {
        if (newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException("mail is required");
        }
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newMail)
            )
        };
        writerLdap.modifyAttributes(dn, changes);
    }
}
```

JNDI modification types:

| Operation | Meaning | When to Use |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Adds an attribute or value to a multivalued attribute per server constraints | Adding a `member` value to a group |
| `DirContext.REPLACE_ATTRIBUTE` | Replaces the attribute's value set with a new set | Changing email when contract wants to replace all values |
| `DirContext.REMOVE_ATTRIBUTE` | Removes the attribute or specified value | Removing a secondary email or a member value per server rules |

**Never use REPLACE to "add one value"** when an attribute is multivalued and business rules require keeping existing values. For example, in a group with 50 members: replacing `member` with a single DN removes the other 49 members if the server accepts that replacement.

With LDAP Modify, a single request carrying multiple modifications on **the same entry** executes with protocol-defined atomic Modify semantics. However, that **does not mean** separate updates across multiple related entries (such as updating a user and updating a group) automatically form a distributed transaction.

### Update Contracts and Lost Updates

Suppose two applications read the old email concurrently, and each replaces it with a different value. The later writer can overwrite the earlier writer's change.

If the contract requires **updating only when the entry has not changed**, investigate concurrency mechanisms supported by the directory, such as assertion controls or product-specific versioning/check attributes. Never assume `modifyAttributes` provides optimistic locking like JPA.

## 9. Choosing rename to Change RDN or Move Branch

Contracts like **"change the identifier in the RDN"** or **"move an entry from one OU to another"** are **DN** changes, not merely editing an attribute.

Example renaming `uid=trainee01` to `uid=trainee02`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee01")
        .build();

Name newDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee02")
        .build();

writerLdap.rename(oldDn, newDn);
```

When moving to another branch, the new DN must specify the valid target parent and be permitted by the directory server. Never equate **renaming an entry** with **changing the display attribute `cn`**: if `cn` is not in the RDN, changing `cn` is usually `modifyAttributes`, not `rename`.

**Critical risk:** A group with `member=uid=trainee01,ou=People,...` may still reference the old DN after a rename. Do not assume every server automatically updates `member`, `uniqueMember`, or other referencing attributes. If the contract requires preserving memberships, verify and update links in a manner supported by the target directory.

When the server/ACLs restrict moving entries across branches or the new RDN conflicts, the application must handle the error instead of blindly attempting delete-and-recreate.

## 10. Choosing unbind to Delete an Entry

The contract **"delete the specific entry at DN X"** corresponds to `LdapTemplate.unbind`:

```java
import javax.naming.Name;

Name testDn = DirectoryNames.person("trainee02");
writerLdap.unbind(testDn);
```

The name `unbind` can mislead learners into thinking "LDAP logout", yet in this entry-management API it means **deleting the entry at the supplied name**. Never call this operation to end a user's login session. Run this example only in a test environment where deletion is permitted.

Questions before deleting:

- Was the DN accurately identified, or merely guessed from a username?
- Does the entry have children? Some directory servers disallow deleting non-empty entries via a simple delete.
- Do groups, ACLs, or other systems still reference this DN?
- Do we need soft-delete, account disabling, or audit retention instead of physical deletion?
- Does the executing identity have delete permissions on **that exact branch**?
- If the connection drops right after sending the request, does the application know for sure whether the operation executed?

**Physical deletion** may not be the best operation for the contract "stop allowing a user to log in". Depending on the product, **disabling an account** via a status attribute or identity policy preserves history and references better. Never assume the exact same disable attribute is supported across all LDAP servers.

## 11. Designing Per-Operation Error Handling Contracts

If the service layer catches all exceptions and returns `false` or `List.of()`, callers cannot distinguish business failure from an LDAP outage. Define explicit outcomes:

| Operation | Success | Specific Business Case | Technical Errors to Keep Separate |
| --- | --- | --- | --- |
| `lookup` | Returns exact entry | DN does not exist | TLS, timeout, read permissions, mapping error |
| `search` | Returns entry list | 0 matches; multiple matches when uniqueness required | Bad filter/base, size limit exceeded, connection error |
| `authenticate` | Credentials verified | Wrong credentials, username missing | Directory unavailable, TLS, search/bind blocked |
| `bind` add entry | New entry created | Entry already exists | Schema/ACL violation, connection drop |
| `modifyAttributes` | Attributes modified | Entry missing, state disallows edit | Schema, write permissions, timeout |
| `rename` | DN changed | Source DN missing, target DN conflict | Permissions, server constraints, network |
| `unbind` | Entry deleted | Entry missing, cannot delete non-leaf | ACLs, network error, uncertain state |

This is an **application-layer contract**, not an exact exception list across every `LdapTemplate` version. Spring LDAP has a runtime exception hierarchy translating many JNDI `NamingException` types; exact class names and mappings can vary by directory vendor and library version.

### An Empty Read Result Differs from Inability to Read

```java
// DO NOT DO THIS: hides all directory errors as "no results".
try {
    return personSearchService.findByUid(uid);
} catch (Exception ignored) {
    return List.of();
}
```

If the account lacks permissions, the server is disconnected, or the TLS certificate is untrusted, the service must report **inability to retrieve data** rather than "user does not exist".

For login interfaces, also avoid returning messages that help attackers enumerate identities ("UID exists but password is wrong"). Standardize end-user messages while internal logs retain **safe error categories**, timestamps, and correlation IDs for incident response.

## 12. Idempotency, Retries, and Uncertain State

A serious contract must answer: **if the application sends an operation and receives no response, what will the next attempt do?**

### 12.1. Reads and Searches

`lookup` and `search` are generally read operations; on transient network failures, the application may perform **bounded retries** with timeouts and load-control policies. Even so, retries do not guarantee identical results if directory data changed or replication lag exists.

### 12.2. Create, Modify, Rename, Delete

For write commands, **losing a response does not prove the server did not execute the operation**.

```mermaid
sequenceDiagram
    participant App as Spring App
    participant LDAP as LDAP Server
    App->>LDAP: bind / modify / rename / unbind
    LDAP->>LDAP: May have applied the change
    LDAP--xApp: Connection drops before response
    Note over App: Final state unknown
    App->>LDAP: Re-read state when possible
    LDAP-->>App: Current state
    Note over App: Decide retry / reconcile / report error
```

| Operation | Risk of Blind Retries |
| --- | --- |
| `bind` | First attempt succeeded → second attempt may fail with entry already exists |
| `modifyAttributes` | `ADD_ATTRIBUTE` may duplicate/violate constraints; `REPLACE_ATTRIBUTE` may overwrite newer updates |
| `rename` | First attempt moved DN → old DN gone, new DN already exists |
| `unbind` | First attempt deleted entry → second attempt sees not found; cannot blindly treat every error as success |

If the contract targets a final state such as "email must equal X", re-read state with an authorized account, compare data, and guard against concurrency before deciding to retry. Never turn every "entry already exists" error into success when that entry could belong to someone else.

### 12.3. Multiple Operations Do Not Form a General Transaction

For example, the workflow "move employee to another OU and update all groups referencing the DN" involves a **rename on the user entry** and **modify on group entries**. Spring LDAP does not automatically guarantee that the entire sequence behaves like an atomic relational database transaction.

Design according to the target directory's capabilities: inspect which transaction/control mechanisms the server supports, their limits, compensating actions, reconciliation, and partial-update detection. Never promise "roll back everything" without verifying actual server support.

## 13. Authorization and Security Must Be Bound to Each Operation

**"Permitted to view the directory" does not mean "permitted to modify the directory".** Operations on `LdapTemplate` typically use an LDAP context provided by `ContextSource`. The context's bind identity determines what the LDAP server permits, while application permissions determine which callers may invoke which features.

A privilege-separation model:

```text
DirectoryQueryService
    -> readerLdapTemplate
    -> readOnly ContextSource, bound as svc-reader
    -> only search/lookup permitted branches

DirectoryAdministrationService
    -> writerLdapTemplate
    -> ContextSource with restricted write identity
    -> bind entry/modifyAttributes/rename/unbind when authorized

AuthenticationService
    -> dedicated credential verification mechanism
    -> never uses search results as authentication
```

This is an illustrative architecture; three separate `ContextSource` beans are not mandatory in every application. What matters is **never granting broad write permissions to all features merely because one business flow needs CRUD**.

Before every operation:

1. **Identify the caller and application permissions**; an administrative LDAP account must never replace API authorization checks.
2. **Restrict DN/base/scope**: read/edit/delete only within branches authorized by business rules.
3. **Construct DNs and filters contextually**: `LdapNameBuilder` for DNs, `LdapQueryBuilder` or Filter builders for LDAP filters.
4. **Select needed attributes**: avoid fetching entire profiles just to display name and email.
5. **Use TLS**: LDAPS or StartTLS with certificate and hostname validation; never send simple-bind credentials over an unprotected connection.
6. **Set timeouts and limits**: `SearchControls`, connect/read timeouts, entry limits, and appropriate paging.
7. **Consider pooling carefully**: ensure contexts bound with one identity are never accidentally reused for another, especially with StartTLS or per-user authentication.
8. **Never log secrets or unnecessary data**: favor operation type, error category, duration, and correlation ID.

### Queries and Filters Require Different Escaping from DNs

Example of dangerous code:

```java
// Never pass raw input directly into filter or DN syntax.
String filter = "(uid=" + requestedUid + ")";
String dn = "uid=" + requestedUid + ",ou=People";
```

Both strings can break when `requestedUid` contains delimiters or special characters. Write:

```java
var request = query()
        .base("ou=People")
        .where("uid").is(requestedUid);

Name dn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", requestedUid)
        .build();
```

**Builders produce valid syntax; they do not grant permissions.** Even a valid DN or filter must still pass business-scope validation and LDAP server ACLs.

## 14. Contract-Driven Test Matrix

For testing, use a dedicated directory server for learning, LDIF fixtures, and least-privilege LDAP identities. Never run create, edit, or delete tests against data serving real users.

| Test ID | Operation | Input / Scenario | Result to Verify |
| --- | --- | --- | --- |
| **OP-01** | `lookup` | Lan's DN exists | Reads exact entry and required attributes |
| **OP-02** | `lookup` | Non-existent DN | Handles not-found; does not turn all errors into not-found |
| **OP-03** | `search` | `uid=lan` in People | Returns Lan |
| **OP-04** | `search` | `uid=nam` in Contractors branch | Found with `SUBTREE`; check `ONELEVEL` |
| **OP-05** | `search` | Non-existent UID | Valid empty list |
| **OP-06** | `search` | Two entries share the same UID in different branches | Uniqueness contract detects multiple results |
| **OP-07** | `search` | UID contains `*`, commas, or parentheses | Produces neither expanded filters nor malformed DNs |
| **OP-08** | `authenticate` | Valid/wrong password; empty password | Valid succeeds; wrong/empty rejected |
| **OP-09** | `bind` | New test entry matching schema | Created and readable afterward |
| **OP-10** | `bind` | Duplicate DN add | Conflict error, no overwrite |
| **OP-11** | `modifyAttributes` | Replace only `mail` | Other attributes remain intact |
| **OP-12** | `modifyAttributes` | Group with multiple `member` values | Adding a value does not accidentally drop old members |
| **OP-13** | `rename` | Change test entry UID | Old DN gone; new DN exists; inspect references |
| **OP-14** | `unbind` | Delete exact test entry | Entry removed without affecting other entries |
| **OP-15** | Any write | Using read-only service account | Server rejects per ACL |
| **OP-16** | Read or write | Untrusted TLS certificate | Connection fails without downgrade |
| **OP-17** | Write | Connection drops after sending request | No blind retry; reconcile final state |
| **OP-18** | Multi-entry search | Size/time limits or paging | Does not silently treat truncated results as complete |

### Unit Test: Uniqueness Contract

A reusable helper to test result-count interpretation separately without a server:

```java
import java.util.List;
import java.util.Optional;

final class UniqueResult {
    private UniqueResult() {}

    static <T> Optional<T> oneOrNone(List<T> items) {
        if (items.isEmpty()) {
            return Optional.empty();
        }
        if (items.size() != 1) {
            throw new IllegalStateException("Expected at most one entry");
        }
        return Optional.of(items.get(0));
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class UniqueResultTest {
    @Test
    void distinguishesZeroOneAndMany() {
        assertTrue(UniqueResult.oneOrNone(List.of()).isEmpty());
        assertEquals("lan",
                UniqueResult.oneOrNone(List.of("lan")).orElseThrow());
        assertThrows(IllegalStateException.class,
                () -> UniqueResult.oneOrNone(List.of("lan", "lan2")));
    }
}
```

This unit test verifies how the service interprets a list; it **does not prove the LDAP search sent the right filter, scope, and projection**. Integration tests with a server are needed to check schemas, matching rules, ACLs, TLS, and write operations.

### Controlled Empirical Testing

On the test directory, execute sequentially:

1. Search for a user with a known UID; record the DN and returned attribute set.
2. Look up by that DN and compare the data against the search result.
3. Create `uid=trainee01` in the test OU using a write-authorized account.
4. Modify `mail` and verify other attributes are unchanged.
5. Rename to `uid=trainee02`, then read with both the old and new DNs.
6. Unbind the test entry and confirm it is gone.
7. Re-run using a read-only account: all write commands must be rejected.
8. Test broken connections, invalid certificates, and requests receiving no response; note the difference between infrastructure errors and not-found.

Each step must record **inputs, expected result, actual result, before/after data**, and how to restore the fixture. Never record passwords or sensitive details in screenshots or report logs.

## 15. Comprehensive Exercise: Building a Directory Service with Clear Contracts

**Context:** An HR application using Spring LDAP needs to look up profiles, authenticate users, and manage test entries. The LDAP server has base `dc=example,dc=org`, and users sit across multiple branches under `ou=People`.

**Requirements:**

1. Create `findByUid(String uid)` using `search` with a filter builder, returning a list or `Optional` per contract.
2. Create `getByDn(Name dn)` using `lookup`, with an explicit not-found rule.
3. Create `verifyPassword(String uid, String password)` using an appropriate authentication API and reject empty passwords.
4. Create `createTestPerson` using `bind`, verifying the entry after writing in the test environment.
5. Create `replaceMail` using `modifyAttributes`, preserving unintended-to-change data.
6. Create `renameTestPerson` and `deleteTestPerson` for test entries, handling references and server constraints.
7. Separate read-only and write permissions per LDAP policies and application authorization.
8. Configure TLS, timeouts, and search limits; explain when paging/pooling can be used.
9. Write tests for 0/1/many results, non-existent DN, invalid schema, entry creation conflict, insufficient permissions, and lost response after write.

**Acceptance Criteria:** Looking at each method, a reviewer must be able to state the **business goal**, **LDAP operation**, **side effects**, **preconditions**, **permissions**, **success path**, **error path**, and **retry policy**. Solutions such as "every exception returns false" or "no results means wrong password" are unacceptable.

### Self-Check Questions

**1.** You know the exact DN of an entry and need to read its attributes: `lookup` or `search`?

**Answer:** `lookup` is usually right because the exact name is already known. Use `search` when evaluating criteria across multiple entries or when the DN is unknown.

**2.** Does a `search` returning Lan's entry prove the caller knows Lan's password?

**Answer:** No. Search only looks up data under the context's permissions. Credential verification is a different contract.

**3.** Is `LdapTemplate.bind(dn, null, attrs)` used to authenticate users or add entries?

**Answer:** Adding an entry at the specified DN. LDAP Bind for connection authentication is a protocol operation in a different context.

**4.** If you only want to change an email address, should you call `rename`?

**Answer:** No, unless email is part of the DN being changed. Use `modifyAttributes` and replace only that attribute.

**5.** Is `REPLACE_ATTRIBUTE` with `member` holding one DN safe for adding a new member?

**Answer:** No. REPLACE replaces the entire attribute value set; use the appropriate operation to add a value without dropping existing members.

**6.** If `rename` succeeds, are all `member` values in groups guaranteed to update automatically?

**Answer:** There is no universal guarantee. Check your directory server's referential integrity support and test it.

**7.** If an `unbind` command times out after sending, can you retry immediately?

**Answer:** Do not retry blindly. Determine the current state and distinguish "already deleted" from other errors before deciding.

**8.** Why test with a read-only account if the code already avoids calling write methods in read services?

**Answer:** Because server-side ACLs are the final security boundary. A service/bean wiring mistake, alternate code path, or unchecked request must still be blocked from altering data.

## Summary

Choosing an **`LdapTemplate`** operation begins with the **business contract**, not with how short the API call looks:

- **`lookup`**: DN is known; read that exact entry.
- **`search`**: criteria are known; search within a scope.
- **`authenticate`**: verify credentials, not merely entry existence.
- **`bind`**: create a new entry.
- **`modifyAttributes`**: change attribute values.
- **`rename`**: change an entry's RDN/path.
- **`unbind`**: delete an entry.

Every operation must enforce rules on **DN, schema, filter, outcome, errors, concurrency, idempotency, ACLs, and TLS**. `ContextSource` and Spring LDAP reduce infrastructure boilerplate; they do not replace business design or testing against a real directory server. `LdapClient` or LDAP ODM may offer a more convenient API for the same operations, yet **LDAP semantics and constraints remain unchanged**.

### References

- **Spring LDAP Reference Documentation** — `LdapTemplate`, `LdapClient`, ODM, `ContextSource`, querying, and exception handling.
- **Spring LDAP API Documentation** — `org.springframework.ldap.core.LdapTemplate`, overloads of `lookup`, `search`, `authenticate`, `bind`, `modifyAttributes`, `rename`, and `unbind` for your active version.
- **Java SE JNDI API** — `javax.naming.Name`, `javax.naming.directory.Attributes`, `DirContext`, and `ModificationItem`.
- **RFC 4511** — Lightweight Directory Access Protocol (LDAP): The Protocol (Bind, Search, Add, Modify, Modify DN, Delete, and result codes).
- **RFC 4512** — LDAP: Directory Information Models (schema, entry, attribute).
- **RFC 4513** — LDAP: Authentication Methods and Security Mechanisms.
- **RFC 4514** — String Representation of Distinguished Names.
- **RFC 4515** — String Representation of Search Filters.
