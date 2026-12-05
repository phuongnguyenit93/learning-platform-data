# Insufficient Permissions and Server Refusal to Perform Operation

In the **Error Handling** chapter of **SPRING_DATA_LDAP**, not every failed LDAP request is caused by a wrong password, an incorrect DN, or a disconnected directory. An application account may **Bind successfully**, locate an employee entry, yet **not be permitted to modify** the `mail` attribute. In another situation, an account has valid write permissions, yet the server **refuses to rename/move an entry** because of an administrative rule. Two important errors to distinguish are:

- **LDAP result code 50 — `insufficientAccessRights`:** the client does not have sufficient access rights to complete the operation under directory policy.
- **LDAP result code 53 — `unwillingToPerform`:** the server refuses to perform the operation due to a condition or policy; **you cannot conclude with certainty from code 53 alone that the cause is a missing ACL**.

In Spring Data LDAP, developers use `LdapRepository` to find/save entries mapped via `@Entry`, `@Id`, and `@Attribute`; with Spring LDAP, `LdapTemplate` supports Search, Add, Modify, Delete, and Modify DN. No matter how simple the Java API looks, **the LDAP server is the final authority checking permissions, schema, DN boundaries, and operational rules**.

**Goal:** explain the difference between errors 50 and 53, distinguish them from easily confused codes, identify the Bind identity and required permissions per operation, safely translate exceptions into business errors, avoid dangerous retries, and observe and test against a real directory.

## 1. From Application Request to LDAP Server Decision

Suppose there is an employee entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The application needs to perform two use cases:

1. **Lookup:** find the employee by `uid=lan` and display `cn` and `mail`.
2. **Update:** change `mail` or move the entry to `ou=active`.

Both use cases may target the same LDAP endpoint yet require **different access permissions**:

```mermaid
sequenceDiagram
    autonumber
    participant API as Application Service
    participant AD as LDAP Adapter
    participant DIR as LDAP Server
    API->>AD: findByUid("lan")
    AD->>DIR: Bind service-reader + Search
    DIR-->>AD: success (0), return visible entry
    AD-->>API: PersonSummary
    API->>AD: changeMail("lan", ...)
    AD->>DIR: Bind service-reader + Modify
    DIR-->>AD: insufficientAccessRights (50)
    AD-->>API: Directory update error, not user-does-not-exist
```

The example shows two calls to illustrate permissions; in an application using connection/context pooling, Bind may happen when creating the context rather than before **each** LDAP operation. A successful Search does **not** mean the service Bind DN has permission to Modify.

LDAP access control is typically evaluated based on the **authenticated identity** (Bind identity), the **target DN and attributes**, the **operation type**, and **server policy**. Those conditions do not appear in the return value of a Java entity.

## 2. Understanding Code 50: insufficientAccessRights

LDAP result code **50** has the standard name `insufficientAccessRights`. The server received and evaluated a request and determined that the client's access rights are **insufficient to perform the operation**. Depending on the server, policy, and permission scope, this can occur during:

| Operation | Situation Leading to Code 50 | What to Cross-Check |
| --- | --- | --- |
| **Search** | Not permitted to read the entry/attribute or execute a specific search type | Bind DN, ACL at base DN, attributes, filter, scope |
| **Add** | Not permitted to create an entry under the target parent DN | Permissions on parent OU, objectClass, account performing Add |
| **Modify** | Allowed to read the entry, but not to modify `mail`, `memberUid`, or sensitive attributes | Write permission per **attribute**, entry DN, and modification type |
| **Delete** | Not permitted to delete the entry or delete from a policy-managed branch | Delete permission, parent permission, and subtree restrictions |
| **Modify DN** | Not permitted to rename entry, change RDN, or move to another OU | Permissions on old DN, old parent DN, target DN, and server conditions |
| **Read group membership** | Cannot see `member`/`memberUid` or not permitted to query the group | Read ACL on group attributes, account used for lookup |

**There is no universal ACL matrix that applies to every server.** OpenLDAP, Active Directory, and other directories differ in permission names, inheritance models, and parent/child checks. For example, "permitted to modify `mail`" does not mean "permitted to modify `userPassword` or `memberUid`"; "permitted to create users" also does not mean "permitted to delete users."

### 2.1. A Successful Bind Can Still Lack Permissions

The most easily confused case:

```text
LDAP endpoint:      ldaps://directory.example.org:636
Bind principal:     uid=directory-reader,ou=services,dc=example,dc=org
Search uid=lan:     success, results returned
Modify Lan's mail:  LDAP result code 50
```

The server authenticated `directory-reader`, but that account only has read access. **Do not fix this by switching to a directory-wide admin account** just to make all errors disappear. The right fix is to identify which task must be permitted, choose an appropriate service account, and grant **least-privilege permissions** on the needed OU/attributes through change control.

### 2.2. An Entry May Be Invisible Even If It Exists

Some servers **hide the existence of an entry** when the account lacks permissions. Thus, a Search returning no results or `noSuchObject (32)` does not conclusively prove the entry does not exist anywhere in the directory.

If an account searching for `uid=lan` sees no results, distinguish:

1. **Wrong DN/base/scope/filter** so no entry matches.
2. **Entry exists, but ACLs hide** the whole entry or attributes used in the filter.
3. **Query did not complete** due to referral/size/time limits.
4. **Server explicitly returned code 50** for the forbidden operation.

Actual behavior depends on the server. Do not design the application around the assumption that every permission shortage returns code 50.

## 3. Understanding Code 53: unwillingToPerform

LDAP result code **53**, `unwillingToPerform`, indicates that the server **refuses to perform the operation due to policy or current operational conditions**, even though the request may be syntactically valid.

Some examples that *may* lead to code 53, depending on the directory:

- Policy prevents a certain modification against **system entries** or protected resources.
- The server is configured as **read-only**, or the write must go through a designated writable node/path.
- A rename/move, Modify, or Delete operation is restricted by directory rules.
- The server requires a specific administrative condition or operational state before allowing changes.
- Password, authentication, channel-protection, or server-specific policies reject the request; another server might return a **more specific code** for the same situation.

**Code 53 does not pinpoint a single cause.** Nor does it automatically mean "server is down", "missing ACL", or "input violates schema". You must cross-check the operation type, DN, directory policy, server logs/audits, and **safely handled diagnostic messages**, rather than guessing from Java exception names.

### 3.1. Example: Modify DN Refused by Server

Suppose a move is requested:

```text
Old DN: uid=lan,ou=people,dc=example,dc=org
New DN: uid=lan,ou=active,dc=example,dc=org
```

A server may forbid moving across administrative boundaries or reject the operation on a specific entry type and return code 53. Another server might return 50, 32, 64, or another code depending on the cause. **Do not hardcode logic like "Modify DN => 53 means missing permissions"**.

If a Modify DN request times out after being sent, the situation differs again: the client may **receive no LDAP code at all**, even though the server finished the rename. Before retrying, you must re-read both the old and new DNs or check a stable identifier of the entry.

### 3.2. 53 Differs from busy and unavailable

| Code | Name | Core Meaning |
| ---: | --- | --- |
| **51** | `busy` | Server reports it is currently busy processing |
| **52** | `unavailable` | Server reports the service is currently unavailable |
| **53** | `unwillingToPerform` | Server refuses due to a condition/policy, not necessarily overload |

Error `53` usually calls for **investigating the root cause** rather than retrying repeatedly. Retrying a policy-rejected request hundreds of times adds load without improving the outcome.

## 4. Comparison Table of Common LDAP Codes

In practice, many failures present the same symptom: "cannot update user." Correctly classifying the code determines the next troubleshooting step:

| Code | Standard Name | Common Symptom | Diagnostic Question |
| ---: | --- | --- | --- |
| **0** | `success` | Server completed the operation | Did it include all needed data? |
| **8** | `strongerAuthRequired` | Stronger authentication level required | Does the authentication mechanism need to change? |
| **13** | `confidentialityRequired` | Connection confidentiality protection required | Is TLS/StartTLS established and verified? |
| **16** | `noSuchAttribute` | Modify targets a non-existent value/attribute | Which value is being deleted, and has data already changed? |
| **19** | `constraintViolation` | Value violates a constraint | Which policy/schema/value limit applies? |
| **21** | `invalidAttributeSyntax` | Value violates attribute syntax | Are types like `uidNumber`, DN, or timestamps valid? |
| **32** | `noSuchObject` | Target/base DN does not exist or is hidden | Are base DN, OU, ACLs, and directory tree correct? |
| **34** | `invalidDNSyntax` | Malformed DN syntax | Was a DN concatenated manually from input? |
| **49** | `invalidCredentials` | Bind failed | Credentials, Bind DN, account state, or auth policy? |
| **50** | `insufficientAccessRights` | Insufficient permissions for an operation | Who bound? Which specific permission is missing? |
| **51** | `busy` | Server is busy | Load, concurrency limits, retry/backoff? |
| **52** | `unavailable` | LDAP service reported unavailable | Node, backend, failover, health? |
| **53** | `unwillingToPerform` | Server refuses based on condition/policy | Which operation, server state, and rule apply? |
| **64** | `namingViolation` | RDN/DN violates naming rules | Is that RDN type permitted in the target OU? |
| **65** | `objectClassViolation` | Entry does not match `objectClass`/schema | Are `cn`, `sn`, `objectClass`, or MUST attributes missing? |
| **66** | `notAllowedOnNonLeaf` | Cannot delete entry that still has children | Is the entry a leaf or a subtree? |
| **67** | `notAllowedOnRDN` | Incorrectly changing an attribute used in the RDN | Was Modify used instead of Modify DN? |
| **68** | `entryAlreadyExists` | Target DN is already taken | Adding/renaming to an already existing DN? |
| **80** | `other` | Unspecified server error | Inspect restricted server audit/logs |

**Specifically:** `49` is an authentication error (typically at **Bind**), whereas `50` is an authorization error after an identity has been established. A service can use a valid Bind account yet still lack permission to Modify. At the same time, do not conclude every `53` is an authorization error: the server may be enforcing other constraints.

### 4.1. LDAP Codes and Client-Side Errors Are Not the Same Thing

An LDAP result code exists only when **the server sends a response containing a code**. Failures such as DNS failure, connection refused, socket read timeout, or TLS handshake failure can occur **before any LDAP result code is received**.

```text
operation=modify
ldap_result_code=50
error_family=authorization
// Server actually returned 50

operation=modify
ldap_result_code=unavailable
error_family=transport_timeout
// Client did not receive a confirmed LDAP response
```

Do not "guess" code 52 for every timeout, or guess 53 for every unexplained exception. If the Spring LDAP exception does not supply a reliable numeric code, record `ldap_result_code=unknown` and classify based on the exception type or verified audit source.

## 5. Which Permissions Does Each LDAP Operation Require?

**Permissions must be evaluated per operation**, not merely as "allowed to access LDAP or not."

### 5.1. Search and Lookup

To return an entry via Search, the Bind account may need read permission on attributes used in the filter and/or attributes returned, depending on the server's ACLs. Exact rules depend on the directory: some servers distinguish **search**, **compare**, and **read** permissions, or scope them by OU.

Example:

```text
Base:   ou=people,dc=example,dc=org
Scope:  subtree
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
Attrs:  uid,cn,mail
```

If a user exists but `mail` is omitted from results, it may be because the attribute has no value, the projection omits `mail`, or ACLs hide that attribute. Do not flag "LDAP error 50" if Search succeeded with a restricted attribute set.

### 5.2. Add Entry

Creating `uid=lan,ou=people,dc=example,dc=org` may require permission to create children under `ou=people`, while the entry must satisfy `objectClass` and schema rules. If Add fails:

- **50:** check permissions of the bound account on the parent branch and target entry.
- **65:** check `objectClass`/required attributes.
- **68:** DN already exists.
- **64:** entry name is invalid under naming rules.

Do not "add every possible objectClass" as a workaround to bypass the schema. Design the entry with the right class before granting write permissions.

### 5.3. Modify an Attribute

An account may be permitted to edit `mail` while forbidden from editing `uid`, `memberUid`, `userPassword`, or `objectClass`. LDAP ACLs often control access by attribute, entry/OU, or identity group.

In particular, changing a value participating in the RDN (such as `uid=lan`) with a regular Modify may return `notAllowedOnRDN (67)`. **Renaming an entry requires a Modify DN operation**; that is not something solved by granting write ACLs on `uid`.

### 5.4. Delete and Modify DN

Deleting an entry that still has child entries can fail with code `66`, even if the account has certain Delete rights. Moving entries across OUs may require permissions at both source and destination, subject to the server's naming context rules. Distinguish:

```text
50 -> likely lacking permission for the operation
53 -> server refused due to policy/state
64 -> inappropriate naming rule
66 -> cannot delete non-leaf
68 -> target DN already exists
```

Do not switch to a **copy entry then delete original** approach when Modify DN fails without a clear design for ACLs, operational attributes, group references, and failure recovery.

## 6. Identifying Which Bind Identity Executes the Operation

In a Spring Data LDAP application, the identity sending Search/Modify is usually the account configured on `ContextSource`. For example:

```yaml
# application.yml: illustrates a secure connection over LDAPS
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Each property has a distinct role:

| Property | Role |
| --- | --- |
| `spring.ldap.urls` | LDAP endpoint; does not determine ACLs |
| `spring.ldap.base` | Shared base DN of `ContextSource` |
| `spring.ldap.username` | **Bind principal** used by the application's connection when configured this way |
| `spring.ldap.password` | Secret of the Bind principal; never log or hardcode in source |

If `@Entry(base = "ou=people")` or query `.base("ou=people")` uses a relative DN, the server actually sees paths under `ou=people,dc=example,dc=org`. Do not duplicate the `dc=example,dc=org` suffix in APIs that already prepend the base.

**Spring Security LDAP may use a different Bind identity.** A login flow can Bind with the end user's credentials to authenticate them, while the application's `LdapTemplate` uses a service account to read/write the directory. When debugging error 50, locate **the account actually executing the rejected request**, not just the web user's login identity.

### 6.1. Verifying Identity with ldapwhoami

Using the OpenLDAP client in a test environment with a trusted CA certificate:

```bash
ldapwhoami -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W
```

Using `-W` to enter the password interactively is safer than passing the password as a command-line argument. It verifies the Bind/Who Am I operation and the identity recognized by the server when supported; **it does not prove the account has Modify permission**.

If Bind fails, resolve authentication/TLS issues before hunting for Modify ACLs. Do not grant broad write permissions simply because you could not inspect the identity details.

### 6.2. Application Permissions Differ from LDAP Server Permissions

An HTTP API may require the `HR_EDITOR` role before allowing `mail` updates. Yet:

```text
Application authorization: Is the HR user allowed to invoke the use case?
LDAP authorization:        Is the service account allowed to edit this entry's mail?
```

**Both must pass.** LDAP code 50 does not prove the HTTP user lacks a role; HR may already be authorized while the service account lacks ACLs due to deployment/configuration. If the API returns HTTP 403 to the user just because LDAP denied the service account, it misleads users into thinking they need to request personal permissions.

## 7. Spring LDAP Exception Translation and Business Domain Errors

Spring LDAP translates JNDI exceptions from LDAP operations into Spring LDAP's exception hierarchy. For example, JNDI has `javax.naming.NoPermissionException`, while Spring LDAP has `org.springframework.ldap.NoPermissionException`. However, **there is no guarantee every server/JNDI provider always maps code 50 or 53 to a single specific exception class**. Results depend on the request, response type, provider, and exception translation mechanism.

**Design rule:** use exception types for controlled classification, but only record an **integer LDAP result code when backed by an actual response source**. Do not parse `getMessage()` into a "canonical code" and rely on it as the sole basis for business logic.

### 7.1. LdapTemplate Attribute Modification Example with Explicit Error Handling

Suppose a use case has already verified that the caller has business permission to edit email, the username is validated, and the actual DN model is `uid=...,ou=people`. The adapter can perform:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeMailWriter {
    private final LdapTemplate ldapTemplate;

    public EmployeeMailWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceMail(String validatedUid, String validatedMail) {
        Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", validatedUid)
            .build();

        ModificationItem replace = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", validatedMail)
        );

        try {
            ldapTemplate.modifyAttributes(
                relativeDn, new ModificationItem[]{replace});
        } catch (NoPermissionException ex) {
            // Do not expose DN, credentials, or raw diagnostics to the HTTP API.
            throw new DirectoryWriteRejectedException(
                "Directory denied the requested update", ex);
        } catch (org.springframework.ldap.NamingException ex) {
            throw new DirectoryOperationFailedException(
                "Directory update failed", ex);
        }
    }
}

class DirectoryWriteRejectedException extends RuntimeException {
    DirectoryWriteRejectedException(String message, Throwable cause) {
        super(message, cause);
    }
}

class DirectoryOperationFailedException extends RuntimeException {
    DirectoryOperationFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Important points:

1. `LdapNameBuilder` constructs DNs according to DN escaping rules rather than raw string concatenation from input.
2. `replaceMail` is an **attribute Modify**, distinct from changing the entry's DN/RDN.
3. Parameter names `validatedUid` and `validatedMail` alone do not guarantee validation: the service layer must still enforce real validation/authorization, OU boundaries, and schema checks; for entries that can move, **look up the current DN** from the directory instead of guessing from username.
4. `NoPermissionException` enables a clear insufficient-permissions branch **when** Spring LDAP actually throws that exception type.
5. Other LDAP errors must remain directory-dependency errors rather than being turned into `Collections.emptyList()` or `false` to pretend everything succeeded.
6. The code does not hardcode number `50` onto any exception. To collect metrics by code, you need a verified LDAP response/audit source.

**Version note:** exception class names and translation behavior can vary by execution path and Spring LDAP/JNDI version. This illustrates an adapter boundary; do not treat a single exception class as definitive proof of a numeric result code across all providers.

### 7.2. Repositories Can Also Encounter Permission Errors

A repository for an employee entity:

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "mail")
    private String mail;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getMail() { return mail; }
}

interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

`findByUid(...)` may be permitted by the server while `save(...)` or `delete(...)` is rejected. `LdapRepository` does not replace LDAP ACLs; `@Entry` only describes objectClass/base DN mapping, **not an authorization grant**.

When you need selective Modify, rename/move, or precise control over multi-valued attributes, an adapter using `LdapTemplate` makes the intended operation clearer than mutating the whole entity and calling `save`. Both remain subject to server policy.

## 8. Mapping LDAP Errors to APIs: Avoiding Misleading 403s

HTTP status codes reflect the **API contract**, not a direct copy of LDAP result codes:

| Scenario | API-Layer Handling | Notes |
| --- | --- | --- |
| Caller lacks business role `HR_EDITOR` | **HTTP 403** per application policy | This is the application's own authorization |
| Service account bind has wrong password (`49`) | Dependency/configuration error with internal monitoring | Do not tell the HTTP user "wrong password" when service credentials failed |
| Service account Modify denied by LDAP (`50`) | Dependency/permission configuration error, e.g., HTTP 500/502 per contract | Do not default to HTTP 403 for a caller already authorized by the app |
| Server refuses per policy (`53`) | Handle by classified cause; return stable error | Could be data policy, unsupported operation, or server state |
| User inputs invalid DN (`34`) | May return HTTP 400 **if** caused by user-editable input | Do not return raw DN/server messages to the client |
| Entry does not exist (`32`) | May return HTTP 404 when genuinely not found | ACLs may hide entries; do not leak existence beyond permissions |
| Directory overloaded/unavailable (`51`/`52`) | HTTP 503 or appropriate dependency status | Retry-After may be used where policy defines it |
| Invalid schema (`19`/`65`) | Depends on source: invalid input or bug/contract mismatch? | Do not turn every schema error into 400 without checking cause |

An API may use HTTP 409 for DN conflict `68` if that matches the business contract. Do not expose LDAP error codes, DNs, Bind users, or verbatim diagnostic messages in public responses; if application error codes are needed, use stable codes such as `DIRECTORY_WRITE_DENIED` and `DIRECTORY_POLICY_REJECTED`.

### 8.1. Do Not Infer User Roles from LDAP Errors

A caller holding `HR_EDITOR` while the service account lacks ACLs does not mean you should grant extra roles to the caller. Conversely, a service account with LDAP write access does **not** allow arbitrary HTTP users to call data-modification APIs. Enforce authorization **before** calling LDAP, and keep LDAP ACLs as an independent defense boundary.

## 9. Do Not Blindly Retry 50 and 53 Errors

Retries only help when the cause is likely **transient**. For permission/policy errors:

| Error | Recommended Retry Policy | Reason |
| --- | --- | --- |
| `50 insufficientAccessRights` | **Do not auto-retry the same request/credentials** | Permissions do not fix themselves in a few milliseconds |
| `53 unwillingToPerform` | **Do not blindly retry**; investigate server conditions first | May be a static policy rather than overload |
| `49 invalidCredentials` | Do not retry repeatedly with the same password | Can trigger account lockout and increase security risk |
| `65 objectClassViolation` | Do not retry the identical payload | Must fix schema/entry model |
| `68 entryAlreadyExists` | Check conflict/idempotency | Repeated Add/rename can be wrong for business logic |
| `51 busy` / `52 unavailable` | Finite retry with backoff/jitter may apply | Only when the operation is safe, within deadline, and server can recover |
| Connect/read timeout | Distinguish before vs. after request transmission | Modify/Delete/Modify DN may have **succeeded** despite lost response |

If a write operation fails with a connection error after the request was sent, reconcile the entry at old/new DNs, attributes, or stable identifiers before retrying. When a **response 50/53 has been received**, the server indicates that particular request was not accepted per the returned result; however, operations that already succeeded **earlier** in a multi-step workflow do not roll back automatically.

### 9.1. Grant Permissions Only Through Administrative Change Control

Once you confirm the service account lacks permissions:

1. Identify the **required use case** and the exact operation/attributes/OU.
2. Check business policy: whether that operation **is allowed**.
3. Request directory administrators to grant **least-privilege** rights to the **exact service principal** and managed branch.
4. Test with a test account/entry following approval procedures.
5. Audit the ACL change, re-measure errors, and confirm no unintended read/write access was opened.

Never switch to a global admin account, disable ACLs, turn off TLS, or use anonymous Bind to "get past error 50/53." Those shortcuts neither solve the root cause nor contain blast radius if the application is compromised.

## 10. Practical Diagnostics with an LDAP Client

Diagnostic order should progress from **identity**, **operation target**, and **server conditions** to **responses and logs**:

```mermaid
flowchart TD
    A["LDAP operation failed"] --> B{"Actual LDAP result code present?"}
    B -->|No| C["Check DNS/TCP/TLS/timeout/connection"]
    B -->|Yes| D{"Which code?"}
    D -->|50| E["Bind principal, ACL on entry/attribute/parent"]
    D -->|53| F["Server policy, mode, logs/audit, specific operation"]
    D -->|49| G["Credentials/Bind, auth policy"]
    D -->|19/32/65/68| H["DN, schema, data, conflict"]
    D -->|51/52| I["Server busy/unavailable; bounded retry if safe"]
    E --> J["Verify exact account and approved scope"]
    F --> J
    G --> J
    H --> J
    I --> J
    C --> J
```

### 10.1. Testing Search with the Application's Account

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn uid cn mail
```

Compare the Bind account, base DN, scope, and filter against the actual `ContextSource` configuration. A command succeeding as an **admin DN** does not prove the service account has the same permissions. If Search omits `mail`, check projections, stored data, and attribute-level ACLs.

### 10.2. Using LDIF to Test Modify in an Authorized Environment

Sample LDIF change record to update an email:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: lan.new@example.org
```

In a **test directory** or approved environment, save that LDIF snippet to `update-mail.ldif` and run:

```bash
ldapmodify -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-writer,ou=services,dc=example,dc=org" -W \
  -f update-mail.ldif
```

This command **actually performs a write operation**: do not run it against real data without authorization and a rollback plan. The example is meant to compare outcomes when binding as a **read-only account** versus an **approved writer account** on the same entry/attribute to verify ACLs. Note that write permissions in one OU do not imply write permissions in another OU.

### 10.3. Diagnostic Messages Are Not a Stable API

The server may include an additional `diagnosticMessage` or vendor-specific subcode. This is useful when correlating server audits/logs, but:

- Do not assume every directory formats messages identically.
- Messages can contain DNs, account names, internal policies, or sensitive data.
- Do not parse them as the sole decision logic in the application without a verified contract.
- Write them only to a **secured log channel with restricted access**, after redaction and for a clear investigative purpose.

When the LDAP server does not reveal the detailed reason for `53` to the client, coordinate with administrators to inspect server audits/logs rather than guessing or broadening permissions until the request succeeds.

## 11. Semantically Accurate Logging, Metrics, and Tracing

For `search`, `add`, `modify`, `modify_dn`, and `delete` operations, the application should record:

| Field | Example | Rule |
| --- | --- | --- |
| `operation` | `modify` | Bounded value chosen by code; never from arbitrary user input |
| `resource_kind` | `person` | Describes entry kind, not the full DN |
| `endpoint_id` | `directory-primary` | Configured endpoint alias |
| `outcome` | `error` | `success`/`error`/`partial` per contract |
| `ldap_result_code` | `50` or `unknown` | Record numeric code only when **truly known from response/audit** |
| `error_family` | `authorization` or `server_policy` | Application-level classification group |
| `duration_ms` | `37` | Duration across defined measurement boundaries |
| `trace_id` | `c35f...` | Used in logs/tracing, not as a metric label |

Example event when the server actually returns 53:

```json
{
  "service": "employee-api",
  "operation": "modify_dn",
  "resource_kind": "person",
  "endpoint_id": "directory-primary",
  "outcome": "error",
  "ldap_result_code": "53",
  "error_family": "server_policy",
  "duration_ms": 37,
  "message": "Directory refused requested operation"
}
```

This event **does not claim** the client lacked permissions, does not claim the directory is unavailable, and contains no raw DN or Bind details. If the Spring layer only observes a generic exception without a response code, the log must use `unknown` rather than assuming 53.

### 11.1. Alerts Must Separate Permission Errors from Availability Errors

| Signal | Possible Interpretation | Next Step |
| --- | --- | --- |
| `modify/50` rate spikes after a release | Service account/ACL does not match new feature | Check identity, scope, permission changes |
| `modify_dn/53` increases after directory config change | Rename/move policy or server mode changed | Check server logs, naming/topology rules |
| `bind/49` increases | Secret rotation / account policy | Check secret and authentication |
| `search/32` increases | Base DN or OU changed | Verify naming context and ACLs |
| `search/3`/`4` increases | Hit time/size limits | Optimize Search/filter/indexes/paging |
| `51`/`52` increase across multiple operations | Possible overload or outage | Check capacity, failover, backoff |

Do not put `uid`, DNs, full LDAP filters, email addresses, passwords, or raw diagnostics into metric tags, as doing so leaks data and causes high cardinality. When detailed write auditing is required, store sensitive records in a dedicated system with appropriate access controls and retention.

## 12. Testing Permissions and Policies Against a Real Directory

Maintain a test LDAP environment with:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan        (inetOrgPerson, mail)
│   └── uid=nam        (inetOrgPerson, mail)
├── ou=active
└── ou=services
    ├── uid=directory-reader
    └── uid=directory-writer
```

Configure ACLs in the test directory so that `directory-reader` can Search/read selected attributes but not Modify, while `directory-writer` can only edit `mail` within the designated OU. Do not use an LDAP admin account to stand in for a production service account.

| Test Case | Operation | What to Verify |
| --- | --- | --- |
| Valid reader bind | Log in as service reader | Bind succeeds; does not imply write permission |
| Reader searches person | Search `uid=lan` | Data returned per ACLs; note which attributes are visible |
| Reader modifies mail | Replace Lan's `mail` | Server rejects per test policy; 50 **if server actually returns 50** |
| Writer modifies allowed mail | Change Lan's `mail` | Succeeds; read back data and check audit |
| Writer modifies disallowed attribute | Change `userPassword`/forbidden test attribute | Fails; do not broaden permissions to make the test pass |
| Writer modifies outside allowed OU | Attempt entry in another OU | Server rejects; proves ACL scope |
| Server policy refuses Modify DN | Enable matching test policy or use restricted entry | Observe `53` **if** server returns it; do not assume all servers return 53 |
| Bind with wrong password | Invalid test credentials | Handled as `49`/auth failure, not "missing write permission" |
| Add violates schema | Missing required attribute | Distinguish `65` from `50` |
| Duplicate target DN | Add or rename to an existing DN | Distinguish `68` from `53` |
| No read access to attribute | Reader sees `uid`/`cn` only, not `mail` | Do not assume entry is missing or that 50 is always returned |
| Transport/TLS error | Block endpoint or use untrusted test CA | Do not assign code 50/53 when no LDAP response arrived |
| API caller lacks business permission | User lacks email-edit role | 403 from app **before** LDAP Modify |
| API caller authorized, service lacks ACL | HR_EDITOR calls via service reader | Appropriate dependency error; do not mislead with "user lacks role" |
| Retry behavior on refusal | Attempt to repeat Modify after 50/53 | No infinite retries, no multiple writes generated |

**Unit tests** can verify that the adapter maps `NoPermissionException` to a business domain exception, that the service does not swallow exceptions, and that the API does not leak internal details. However, unit tests mocking `LdapTemplate` do not prove the server actually returns LDAP code 50 or 53. That requires **integration tests with real ACLs/policies** and a reliable response or audit source.

### 12.1. Do Not Replace Error Outcomes with "Not Found"

An anti-pattern:

```java
try {
    repository.deleteById(dn);
    return true;
} catch (RuntimeException ex) {
    return false; // Wrong: could be 50, 53, network timeout, schema...
}
```

Not every `deleteById` failure means the entry was already deleted or does not exist. Returning a blanket `false` can trick a sync job into thinking cleanup finished. When an operation affects accounts or groups, preserve classified error states, safe logging, and reconciliation mechanisms when outcomes are uncertain.

## 13. Practical Incident Troubleshooting Workflow

When you see `insufficientAccessRights` or `unwillingToPerform`, proceed in order:

1. **Identify the actual operation:** Search, Add, Modify, Delete, or Modify DN; one use case may invoke multiple LDAP operations.
2. **Verify the response:** did the server actually return code `50`/`53`, or did the client only receive an exception without a code?
3. **Identify the Bind principal:** which service account is `ContextSource` using? Does it differ from the end user logging in via Spring Security LDAP?
4. **Verify DN and scope:** relative base, suffix, source/target OUs, whether the entry exists, and whether the account is allowed to see it.
5. **Verify schema and policy:** `objectClass`, required attributes, per-field write permissions, naming rules, read-only mode, and server policies.
6. **Check TLS/connectivity:** do not mistake certificate errors, timeouts, or DNS issues for missing ACLs.
7. **Reproduce safely:** use a test account with equivalent privileges over LDAPS/StartTLS; do not test as admin and assume the same root cause.
8. **Inspect server audits/logs:** only where authorized, redact sensitive info, and match request ID/timestamp/operation.
9. **Apply minimal fix:** adjust code/ACL/configuration within scope; do not grant broad permissions or disable controls.
10. **Re-test and monitor:** test both permitted and denied paths; do not blindly retry or swallow errors in the adapter.

### 13.1. Three Combined Scenarios

**Scenario A — Can look up Lan, cannot update email:** `repository.findByUid` returns an entry; `LdapTemplate.modifyAttributes` fails with 50. Check the active Bind account, ACLs on `mail`, the `ou=people` branch, and business permissions before updating. Do not try to fix it by changing `@Entry` or search filters, because those do not grant permissions.

**Scenario B — Cannot move user to another OU:** `modify_dn` returns 53. Check OU move policies, server mode, naming context boundaries, source/target permissions, and server logs. Distinguish 53 from 50, 64, and 68; do not manually copy–delete entries.

**Scenario C — Everything breaks after changing Bind account password:** Bind returns 49 or a corresponding authentication error, so there is no basis to say Search/Modify was blocked by ACLs. Check the secret source, account lock state, and connection creation; avoid repeatedly sending the wrong password.

## 14. Self-Check Questions

1. **What does LDAP result code 50 mean?** The server reports that current access rights are insufficient for the requested operation.
2. **Does LDAP result code 53 always mean insufficient permissions?** No. The server refuses the operation due to a condition/policy; investigate the specific cause.
3. **Why can Bind succeed while Modify fails?** Authentication and permission to modify an entry/attribute are two separate checks.
4. **How do 49 and 50 differ?** 49 typically indicates invalid authentication credentials at Bind; 50 indicates insufficient permissions for an operation.
5. **Does ability to read `cn` guarantee ability to read `mail`?** No. ACLs can differ per attribute.
6. **Does a Spring Data LDAP repository grant LDAP permissions via `@Entry`?** No. Annotations only describe entity/schema/base mapping.
7. **Should you retry repeatedly when the server returns 53?** Do not blindly retry; investigate the policy and operation state.
8. **Why is HTTP 403 not the default mapping for LDAP 50?** Because 50 may be a service-account permission failure even when the HTTP caller is already authorized by the application.
9. **Why not parse `exception.getMessage()` to extract the result code?** Messages vary by server/provider, can contain sensitive data, and are not a stable code API.
10. **If Modify DN times out after sending the request, is the entry guaranteed not to have moved?** No. You must re-read state before retrying.
11. **What is the right fix when a service account lacks ACLs?** Verify the use case, request least-privilege permissions on the OU/attributes through proper change control, and avoid using a shared admin account.
12. **Do unit tests mocking the repository prove the LDAP server returns 50/53?** No. Integration tests with real ACLs/policies and a reliable response source are required.

**Key takeaway:** **Code 50 (`insufficientAccessRights`)** reflects insufficient permissions to perform an operation; **code 53 (`unwillingToPerform`)** indicates server refusal without **automatically identifying the cause**. When working with Spring Data LDAP and `LdapTemplate`, verify the Bind identity, DN/base/scope, ACLs, schema, and directory policies; preserve classified exceptions, never assign error codes arbitrarily, and avoid blind retries or over-broad permissions. Only after identifying the exact operation, error source, and permission scope can the application respond safely and fix the true cause.
