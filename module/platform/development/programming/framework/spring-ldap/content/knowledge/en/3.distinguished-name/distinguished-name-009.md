# Validating DNs Before `bind`, `lookup`, or `delete`

In Spring LDAP, many operations take a **Distinguished Name (DN)** as input. An incorrect DN can cause the application to miss an entry, act on the wrong directory branch, or delete the wrong object. More dangerously, **a syntactically valid DN is not necessarily a DN the application is permitted to use**. Before calling `lookup`, `bind`, or `unbind`, the application should verify how the DN was built, the allowed access scope, the caller's permissions, and the actual state on the server.

This lesson belongs to the **DN and Name** section of the **Spring LDAP** module. You will use `LdapName` and `LdapNameBuilder` to handle DNs safely, understand how `ContextSource` applies the base DN, distinguish the two meanings of "bind", and design `LdapTemplate` operations with proper error control and testability.

## 1. What Is a DN and Why Validate It?

LDAP organizes data as a directory tree (**Directory Information Tree – DIT**). Every entry has a **Distinguished Name** locating it in the tree. Example:

~~~text
uid=linh,ou=people,dc=example,dc=org
│        │         │          └── Domain component
│        │         └───────────── Domain component
│        └─────────────────────── Organizational unit
└──────────────────────────────── Relative distinguished name (RDN)
~~~

In the string above:

- `uid=linh` is the **RDN** (*Relative Distinguished Name*) of the user entry.
- `ou=people` is the RDN of the branch containing the entry.
- `dc=example,dc=org` is the higher-level directory name suffix.
- The entire string `uid=linh,ou=people,dc=example,dc=org` is the **DN**, consisting of RDNs ordered from the entry to the root when written in standard text form.

A DN is not a URL, not a SQL primary key, and not merely an arbitrary string. It follows DN syntax rules (described in RFC 4514) and is interpreted by the LDAP server according to its schema and naming rules.

**Three distinct questions** must be answered:

| Question | Example | Validation level |
| --- | --- | --- |
| Can the DN be parsed? | `uid=linh,ou=people,dc=example,dc=org` | Syntax |
| Is the DN inside the region managed by the application? | Only operate under `ou=people,dc=example,dc=org` | Scope and structure |
| Is the operation valid and authorized? | Does the current caller have permission to delete Linh's entry? Does the entry exist? | Business policy, ACLs, and LDAP state |

Do not collapse all three questions into a single string check.

## 2. Common Risks When Passing DNs Directly into APIs

Suppose a backend exposes an endpoint to delete an employee:

~~~java
// Dangerous example: accepting an arbitrary DN from the request.
public void delete(String dnFromRequest)
        throws javax.naming.InvalidNameException {
    ldapTemplate.unbind(new LdapName(dnFromRequest));
}
~~~

The snippet above only lets syntax errors (`InvalidNameException`) escape. Even with a `try/catch`, the logic can still delete entries in unintended branches if the LDAP connection account has broad permissions.

For example, if the application is meant to delete only users under `ou=people`, a client might send:

~~~text
cn=admin,ou=service-accounts,dc=example,dc=org
~~~

This can be a **valid DN** yet **not an authorized deletion target**. Nor should you try to prevent it with:

~~~java
// Unsafe: easily fooled by RDN boundaries and representation variants.
if (dnFromRequest.contains("ou=people")) {
    ldapTemplate.unbind(new LdapName(dnFromRequest));
}
~~~

Checking `contains`, `endsWith`, or splitting names on commas cannot replace a DN parser: RDN values can contain escaped characters, a DN can contain multiple attributes in one RDN, and there can be differences in casing or encoding forms.

A safer design is to **have the application construct the DN itself from permitted components** (such as a validated `uid`), accept full external DNs only when genuinely necessary, and always enforce authorization separately from syntax checks.

## 3. Parsing DNs: Use `LdapName` Instead of Splitting Strings

Java provides `javax.naming.ldap.LdapName`, implementing `javax.naming.Name`. `LdapName` parses a DN into RDNs, allowing scope comparisons by **name component**.

~~~java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public final class DnParser {
    private DnParser() {}

    public static LdapName parse(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("DN must not be blank");
        }
        try {
            return new LdapName(value);
        } catch (InvalidNameException ex) {
            throw new IllegalArgumentException("Invalid DN syntax", ex);
        }
    }
}
~~~

Example:

~~~java
LdapName dn = DnParser.parse(
        "uid=linh,ou=people,dc=example,dc=org");
System.out.println(dn.size());            // 4
System.out.println(dn.getRdn(3).getType()); // uid
~~~

**Pay attention to JNDI index ordering:** `LdapName` stores components in root-to-leaf order. For the DN above, index `0` is `dc=org` and index `3` is `uid=linh`. When you need the entry's own RDN, use `getRdn(dn.size() - 1)`; do not assume it is `getRdn(0)`.

**Successful parsing only proves the string represents a DN.** The parser does not contact the LDAP server, does not check whether the entry exists, does not validate object classes, and does not grant access.

### 3.1. Characters That Must Be Handled Properly

DNs have their own escaping rules. For example, if `cn` has the value `Nguyen, Linh`, a valid DN must represent the comma inside the value:

~~~text
cn=Nguyen\, Linh,ou=people,dc=example,dc=org
~~~

With direct string concatenation:

~~~java
String unsafe = "cn=" + displayName + ",ou=people,dc=example,dc=org";
~~~

the comma in the name can be interpreted as an RDN boundary. Besides commas, characters such as plus signs, backslashes, double quotes, and special positions of spaces or `#` must also follow DN escaping rules.

**DN escaping rules differ from LDAP search filter escaping rules.** For instance, `*`, `(`, `)`, and NUL carry special meaning in filter syntax (RFC 4515). Therefore, never reuse a filter-escaping function in place of a DN builder, nor hand-escape with ad-hoc `replace` calls.

## 4. Building DNs Safely with `LdapNameBuilder`

Spring LDAP provides `org.springframework.ldap.support.LdapNameBuilder`. The builder takes each **RDN attribute name** and **value**, then constructs the DN with appropriate escaping.

~~~java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeDnFactory {
    private EmployeeDnFactory() {}

    // Relative DN when ContextSource.base = dc=example,dc=org
    public static LdapName fromUid(String uid) {
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("uid does not comply with policy");
        }

        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
~~~

With `uid=linh`, the result is `uid=linh,ou=people`. The sample pattern `[a-z0-9._-]{1,64}` is only an **identifier policy for this example application**, not an LDAP limitation. Applications supporting Unicode or other account formats must define their own rules. The builder handles DN representation; business validation decides which values are permitted.

**Prefer accepting a `uid` or business key from the API and building the DN yourself.** This prevents clients from choosing directory branches and reduces the risk of writing to the wrong entry or expanding operational scope.

## 5. Full DN and Relative DN with `ContextSource`

In Spring LDAP, `LdapContextSource` is typically configured with a **base DN**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    public LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
                "cn=app-reader,ou=service,dc=example,dc=org");
        // Password should come from a secret manager/secure config.
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

This snippet only illustrates the difference between the **base DN** and **DNs used in operations**; it is not a complete connection configuration because account secrets, TLS/truststore settings, and environment timeouts are omitted.

If the base is `dc=example,dc=org`:

| Purpose | DN |
| --- | --- |
| Full DN on the LDAP server | `uid=linh,ou=people,dc=example,dc=org` |
| DN passed to `LdapTemplate` operations under the configured base | `uid=linh,ou=people` |
| Branch DN used as a relative search base | `ou=people` |

`LdapTemplate` methods generally operate on **DNs relative to `ContextSource`'s base**. Passing a full DN where a relative DN is expected can duplicate the base or cause lookups to fail. Conversely, when binding to LDAP to authenticate with a principal DN, the system may require the **full DN**; check the contract of the specific API you are calling.

**Do not "strip" the base DN using `substring` or `replace`.** When conversion is needed, compare components with `LdapName`, identify the actual base, and use name-building utilities or `Name`-based methods accordingly.

## 6. Checking Whether a DN Belongs to an Authorized Branch

Suppose business rules allow operations only on **user entries directly under** `ou=people`. Two required conditions are:

1. The DN must lie under the specified base by **RDN components**, not just match at the end of a string.
2. The DN must have exactly one child RDN, and that RDN must use the `uid` attribute.

Example check with JNDI `LdapName`:

~~~java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeDnPolicy {
    private static final LdapName PEOPLE =
            LdapNameBuilder.newInstance("ou=people").build();

    private EmployeeDnPolicy() {}

    public static LdapName requireEmployeeDn(String input) {
        final LdapName candidate;
        try {
            candidate = new LdapName(input);
        } catch (InvalidNameException | NullPointerException ex) {
            throw new IllegalArgumentException("Invalid DN syntax", ex);
        }

        // JNDI Name.startsWith uses root-to-leaf component order.
        // Thus startsWith(PEOPLE) checks the textual suffix ou=people.
        if (!candidate.startsWith(PEOPLE)
                || candidate.size() != PEOPLE.size() + 1) {
            throw new IllegalArgumentException(
                    "DN must be a direct child entry under ou=people");
        }

        Rdn leaf = candidate.getRdn(candidate.size() - 1);
        if (leaf.size() != 1
                || !"uid".equalsIgnoreCase(leaf.getType())
                || leaf.getValue() == null
                || leaf.getValue().toString().isBlank()) {
            throw new IllegalArgumentException("Entry RDN must be uid");
        }

        return candidate;
    }
}
~~~

Here both `PEOPLE` and `candidate` are **relative DNs** against the same base `dc=example,dc=org`. Never pass a full DN into a function and compare it against a relative base without an explicit conversion step.

### 6.1. Why Component-Based Checks Are Better Than String Checks

| Input relative DN | Check result | Reason |
| --- | --- | --- |
| `uid=linh,ou=people` | In-scope | Direct child entry with `uid` RDN |
| `ou=people` | Rejected | This is the container branch itself, not a child entry |
| `uid=linh,ou=admins` | Rejected | Not under `ou=people` |
| `uid=linh,ou=teams,ou=people` | Rejected | Deeper than one level |
| `cn=linh,ou=people` | Rejected | Leaf RDN is not `uid` |
| `uid=linh,ou=people,dc=example,dc=org` | Rejected under relative-DN policy | Does not match the `ou=people` base shape |

A DN can pass this check and still point to a non-employee entry if data on the server does not match the expected schema. Therefore, at execution time you must still verify the **object, permissions, and state** on the server.

If the domain allows multi-level subtrees, write an explicit policy for subtree semantics. Do not remove the depth check just to "make it work" without considering whether administrative objects underneath could be deleted.

## 7. Validating DNs Before `lookup`

`LdapTemplate.lookup(Name)` retrieves an entry at a specific DN (unlike `search`, which evaluates a filter and search scope). A safe lookup flow consists of:

1. Accept an application identifier (preferably `uid`) and build or parse the DN according to policy.
2. Verify the DN lies within the permitted scope.
3. Call `lookup` using an LDAP account with the necessary read permissions.
4. Validate attributes and object classes needed by business logic; handle not-found and access errors separately.

Example:

~~~java
import java.util.Optional;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.NameNotFoundException;

public class EmployeeReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findDisplayName(String uid) {
        LdapName dn = EmployeeDnFactory.fromUid(uid);

        try {
            String name = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs -> {
                        var cn = attrs.get("cn");
                        return cn == null ? null : (String) cn.get();
                    });
            return Optional.ofNullable(name);
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        }
    }
}
~~~

This example uses Spring LDAP's `NameNotFoundException` for when the DN does not exist on the server. Failures such as lost connections, service-account authentication failures, permission errors, or schema errors **must not be swallowed** as a "not found" result. When data is sensitive, enforce service-layer authorization before returning information.

**Note on aliases and referrals:** if the DN is an alias or the server returns a referral, lookup behavior also depends on dereference/referral policy and server implementation. A parseable DN does not guarantee the client receives the target entry in place.

## 8. "Bind" Has Two Meanings to Distinguish

The word `bind` in LDAP/Spring LDAP can refer to **two different operations**:

| Context | Meaning | DN checks before the operation |
| --- | --- | --- |
| **LDAP bind / authentication bind** | Client sends identity and credentials for the server to verify | Valid principal DN / mapped to the right account, secure TLS channel, guard against empty credentials |
| **`LdapTemplate.bind(...)`** | Creates a **new entry** at the given DN | New DN is in the right branch, does not overwrite an existing object, attributes and object classes match schema, service account is authorized |

The two cases are not interchangeable. Calling `LdapTemplate.bind(dn, null, attributes)` is **not** a user password check.

### 8.1. Before Authentication Bind

An application may use Spring Security LDAP or Spring LDAP's authentication mechanisms. Regardless of the specific API:

- **Do not trust a client-supplied DN** to choose the login account or server; typically resolve the DN via a controlled user identifier or build it from defined naming rules.
- **Reject empty passwords** at the application layer to avoid LDAP configurations that treat a simple bind with an empty name/password as an anonymous/unauthenticated bind.
- Use **LDAPS or StartTLS** with server certificate and hostname verification; never transmit credentials over an unencrypted connection.
- Restrict query scope, handle duplicate identifiers, account lock states, and appropriate rate-limiting policies.
- Even after a successful bind, enforce **authorization** before allowing business operations.

Flow illustration (simplified algorithmically, not tied to a specific auth API):

~~~text
userId + password
  -> validate input / reject empty password
  -> resolve or build user DN from trusted source
  -> verify DN belongs to expected identity region
  -> ask LDAP server to authenticate (bind) over a valid TLS connection
  -> bind succeeded? -> establish authentication/session per framework
  -> enforce separate business authorization before requested action
~~~

A syntactically valid DN neither verifies a password nor grants permissions.

### 8.2. Before `LdapTemplate.bind(...)` to Create an Entry

To add an employee to the directory, the application must construct a schema-compliant DN and attributes:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;

public class EmployeeWriter {
    private final LdapTemplate ldapTemplate;

    public EmployeeWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String fullName, String surname) {
        LdapName dn = EmployeeDnFactory.fromUid(uid);

        // Enforce caller's business authorization in the calling layer.
        BasicAttributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", fullName);
        attrs.put("sn", surname);

        ldapTemplate.bind(dn, null, attrs);
    }
}
~~~

The example assumes `ou=people` already exists and the server schema supports `inetOrgPerson`. Real-world data also requires name validation, required attributes, length/type checks, entry creation permissions, unique UID rules, and conflict handling (entry already exists, `NameAlreadyBoundException`, or the corresponding Spring LDAP exception).

**Do not rely on a "lookup sees nothing, then bind" pattern as a uniqueness guarantee.** Two concurrent requests can both observe no entry; the server's add operation and uniqueness constraints are what decide. A pre-bind lookup can improve error messages, but it cannot replace concurrency control.

## 9. Extra Checks Before `delete` / `LdapTemplate.unbind`

In the Spring LDAP API, deleting an entry is typically performed via `LdapTemplate.unbind(Name)`. Because this is a high-impact operation, multiple layers of checks are needed:

~~~mermaid
flowchart TD
    A["Delete request by uid"] --> B["Authenticate caller"]
    B --> C{"Authorized to delete employee?"}
    C -- "No" --> STOP["Deny"]
    C -- "Yes" --> D["Build DN via LdapNameBuilder"]
    D --> E{"Right branch and depth?"}
    E -- "No" --> STOP
    E -- "Yes" --> F["Lookup entry state and business policy"]
    F --> G{"Eligible for deletion?"}
    G -- "No" --> STOP
    G -- "Yes" --> H["LdapTemplate.unbind(dn)"]
    H --> I["Handle result / errors, write audit"]
~~~

Example service with explicit checks:

~~~java
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;

public class EmployeeDeletionService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDeletionService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deleteEmployee(String uid, boolean callerMayDelete) {
        if (!callerMayDelete) {
            throw new SecurityException("Not authorized to delete employee");
        }

        LdapName dn = EmployeeDnFactory.fromUid(uid);

        // Read entry state and verify additional business conditions
        // (special accounts, active references, retention policy...).
        // Deletion requires actual delete permissions on the LDAP server.
        ldapTemplate.unbind(dn);
    }
}
~~~

The `callerMayDelete` parameter is only shorthand for illustration, **not a production authorization design**: in a real application, permissions must come from the security context or a trusted authorization mechanism; never accept a client-asserted boolean.

**Minimum checks before deletion:**

- Build the DN from a trusted `uid` rather than accepting an arbitrary DN.
- Ensure only entries in the managed branch and object type are deleted; never allow deleting the base DN, groups, OUs, service accounts, or system entries.
- Verify the actor is authorized by business rules and the LDAP service account has least-privilege ACLs.
- If needed, look up the entry to confirm `objectClass`, employee ID, account status, approval requirements, or retention policies; do not rely solely on the DN name.
- Handle not-found errors, permission errors, non-leaf entries with children (usually cannot be deleted in a single operation), and connection errors; log audits carefully and avoid logging passwords.

**Important limitation:** looking up before deleting has a **race window (time-of-check/time-of-use)**. Another process could rename, modify, or delete the entry in between. Therefore, application-side validation must pair with LDAP server ACLs, concurrency controls, and proper data governance policies; do not treat a preflight lookup as a transaction lock.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `InvalidNameException` during parse | Malformed DN syntax or unescaped special characters in values | Use `LdapNameBuilder` and pass individual RDN values |
| `NameNotFoundException` on lookup | Entry does not exist, wrong base DN, or lookup target does not resolve as expected | Check relative/full DN, `ContextSource` base, permissions, and aliases/referrals |
| `NameAlreadyBoundException` on create | DN already exists | Handle conflict in the business layer; do not blindly overwrite |
| `InvalidAttributeValueException` or schema violation | Missing required attribute, wrong object class, or invalid value | Check schema, `objectClass`, and input data |
| `InsufficientAccessRights` / permission error | LDAP server ACL rejects the operation | Minimize requested privileges, inspect bind identity and ACLs; do not switch to a superuser account indiscriminately |
| Root entry or wrong branch deleted | String-based DN checks or missing depth limit | Enforce RDN/base checks, roles, and ACLs |
| Unexpected login with an empty password | Uncontrolled simple bind / anonymous bind | Reject empty passwords before calling authentication |
| TLS / referral / timeout error | Different server/connection path or naming context | Verify TLS, allowed URLs, timeouts, error types, and referral policies |

The exception names in the table reflect common errors; exact exception classes depend on JNDI, Spring LDAP, library version, and operation context. Catch specific exceptions when branching behavior, and log/monitor unknown errors safely while returning appropriate messages.

## 11. Tests Worth Writing

**Scenario:** An application manages users inside `ou=people,dc=example,dc=org` and is authorized by policy to add, read, and delete `inetOrgPerson` entries.

| Case | Input / condition | Expected outcome |
| --- | --- | --- |
| Valid name | `uid=linh,ou=people` | Parses and passes scope check |
| Malformed DN syntax | Unparseable DN value | Rejected before contacting LDAP |
| Invalid branch | `uid=linh,ou=admins` | Rejected even though DN parses |
| Base DN itself | `ou=people` | Refused for deletion |
| Multi-level child | `uid=linh,ou=archive,ou=people` | Rejected if policy allows direct children only |
| Wrong RDN type | `cn=linh,ou=people` | Rejected under `uid`-only policy |
| Comma inside name value | `cn=Nguyen\, Linh` built via builder | Escaped properly; no extra RDN created |
| Lookup missing entry | Valid DN but entry does not exist | Returns clear not-found state |
| Bind creating duplicate entry | Two requests create the same DN | Server rejects one due to collision; no overwrite |
| Delete without permission | Caller or LDAP account lacks permission | No deletion; returns authorization error |
| LDAP service failure | Timeout or TLS failure | Reports infrastructure error, not "entry not found" |
| Valid DN but wrong object type | Target entry is a group instead of a user | Blocks operation per object policy |

You can unit-test DN parsing, construction, and RDN comparison in pure Java. However, **entry existence, schema, permissions, authentication binds, and actual deletion** must be integration-tested against a real/compatible LDAP server (such as a test container or test server with matching schema and ACLs). Mocking `LdapTemplate` does not prove server ACLs or naming policies.

When testing deletions, use only a test dataset, having each test create and clean up its own entries. Add tests verifying that the root DN, OUs, groups, and service accounts cannot be deleted through this service. When testing connections, verify TLS and certificates, restrict service account permissions, enforce timeouts, and never log credentials or sensitive content.

## 12. Self-Assessment

**Question 1.** `new LdapName(input)` succeeds. Can you immediately call `ldapTemplate.unbind`?

**Answer:** Not yet. Parsing only checks syntax. You must ensure the DN belongs to an allowed branch and entry type, the caller is authorized, business policy permits deletion, and the LDAP account has appropriate ACLs.

**Question 2.** `LdapContextSource` uses base `dc=example,dc=org`. Which DN is typically passed to `LdapTemplate.lookup` to retrieve employee `uid=linh`?

**Answer:** The relative DN `uid=linh,ou=people`. The full DN on the server is `uid=linh,ou=people,dc=example,dc=org`. Follow the specific contract of the API and configured base.

**Question 3.** Why shouldn't you use `dn.endsWith("ou=people")` to decide whether a DN lies inside an allowed branch?

**Answer:** DNs have dedicated RDN and escaping syntax; components cannot be reliably validated by string matching. Parse into `LdapName` and compare by component, along with a depth rule.

**Question 4.** Does `LdapTemplate.bind(dn, null, attributes)` verify a user's password?

**Answer:** No. That is an entry-creation operation. An authentication bind authenticates against the LDAP server and is normally handled by an appropriate authentication mechanism.

**Question 5.** When a lookup succeeds and deletion runs immediately afterward, is it guaranteed to delete the exact data just read?

**Answer:** Not with absolute certainty: data can change between the two operations. Server-side permissions, scope limits, and appropriate concurrency controls are required rather than relying solely on a pre-delete lookup.

In practice, **validating the DN is the first step to constrain the target**, while authorization checks, schema, entry state, TLS, and error handling complete a safe Spring LDAP operation.
