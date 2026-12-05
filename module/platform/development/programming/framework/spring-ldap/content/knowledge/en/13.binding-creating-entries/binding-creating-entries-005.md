# Binding a Child Entry After Creating Containers in Spring LDAP

When an application creates an LDAP account at DN `uid=an,ou=engineering,ou=people,dc=example,dc=org`, preparing all attributes of the account is still not enough. The parent entry `ou=engineering,ou=people,dc=example,dc=org` must exist, and that parent entry itself needs a valid path up to the managed root. Therefore, when building a new directory tree, the proper order is **create containers first, then create child entries**.

This lesson belongs to the **Binding and Creating Entries** chapter of **SPRING_LDAP**. We will create an organizational branch using the `organizationalUnit` object class, then add an `inetOrgPerson` account with `LdapTemplate.bind(...)`; at the same time, we will analyze DN construction, schema constraints, differences between binding to create entries and binding to authenticate, error handling when adding each level, testing, and how to avoid leaving partially created directory trees. This knowledge builds directly on DNs, schemas, filters, `ContextSource`, and LDAP operations in Spring.

## 1. Containers and Child Entries in the LDAP Tree

In LDAP, a **container** is a term for an entry that can hold child entries in the *Directory Information Tree* (DIT) structure. It is not an operating system folder. Many systems use the `organizationalUnit` object class for branches with RDNs like `ou=...`; others may use `organization`, `domain`, `container`, or vendor-defined classes.

Suppose the server already has the root entry `dc=example,dc=org`. The application needs to add branch `ou=people`, inside it `ou=engineering`, and then create user An:

~~~text
dc=example,dc=org                      [existing root]
└── ou=people                          [level-1 container: create first]
    └── ou=engineering                 [level-2 container: create next]
        └── uid=an                     [child entry: create last]
~~~

Full DNs and parent–child relationships:

| Entry | Full DN | Parent DN |
|---|---|---|
| Root | `dc=example,dc=org` | Depends on existing directory structure |
| People container | `ou=people,dc=example,dc=org` | `dc=example,dc=org` |
| Engineering container | `ou=engineering,ou=people,dc=example,dc=org` | `ou=people,dc=example,dc=org` |
| User An | `uid=an,ou=engineering,ou=people,dc=example,dc=org` | `ou=engineering,ou=people,dc=example,dc=org` |

A DN represents a chain of RDNs from the current entry up to the root. **The new RDN is prepended to the left of the parent DN**: `uid=an` is An's relative name within `ou=engineering`.

Valid creation order:

~~~mermaid
flowchart TD
    A["dc=example,dc=org already exists"] --> B["Add ou=people"]
    B --> C["Add ou=engineering,ou=people"]
    C --> D["Add uid=an,ou=engineering,ou=people"]
    D --> E["Lookup or search to verify"]
    B -. "If failed" .-> X["Stop, classify error"]
    C -. "If failed" .-> X
    D -. "If failed" .-> X
~~~

Each **Add** step creates an independent LDAP entry. The server is not required to automatically create missing parent levels upon receiving a child-creation request.

## 2. What Does "bind" Mean Here?

The term **bind** easily causes confusion in LDAP and JNDI because it is used in two different contexts.

| Term/API | Meaning | When typically used |
|---|---|---|
| **LDAP Bind request** | Authenticating or establishing the identity of an LDAP connection | Verifying accounts, establishing permissions to run operations |
| **LDAP Add request** | Adding a new entry to the DIT | Creating containers, accounts, groups |
| **`LdapTemplate.bind(dn, null, attrs)`** | Spring LDAP API to create an entry with supplied attributes | Adding a container or child entry |
| **`DirContext.createSubcontext(dn, attrs)`** | JNDI API to create a subcontext/entry | Adding an entry via JNDI directly |
| **`ContextSource.getContext(principal, credentials)`** | Obtaining a context using authentication credentials | Operating under a specified identity |

In this lesson, **"binding a child entry" means placing a new entry into the tree via Spring LDAP's entry-creation method**, not logging in with that entry's password.

To create an entry, the application must already have a `ContextSource` configured to connect and authenticate using an account with permission to add entries at the target location. Adding an entry containing `uid` and `cn` does not mean that account has a password, is enabled for login, or has passed user authentication.

## 3. Prerequisites Before Creating a Child Entry

At least four groups of conditions must be checked:

1. **Parent DN exists**: the root entry and all intermediate containers must already exist in the DIT.
2. **Valid schema**: each entry has an appropriate `objectClass`, includes required attributes, and has a schema-compliant RDN and values.
3. **Write permission**: the account used by `ContextSource` has sufficient privileges to add entries under the corresponding parent; permissions can vary by branch.
4. **Target DN is unoccupied**: LDAP Add cannot overwrite an entry at the same DN; decide how to handle cases where the entry already exists.

For example, an `organizationalUnit` entry normally requires the `ou` attribute. For an `inetOrgPerson` account inheriting from `person`, `cn` and `sn` are required under the standard schema; when choosing RDN `uid=an`, the entry must also have a matching `uid: an` value. Other attributes such as `mail` may be optional.

**Creation order does not replace schema and ACL checks.** If the parent exists yet the child's object class is invalid, Add still fails; conversely, a valid schema without an existing parent cannot add the entry either.

### Illustrative LDIF

Suppose `dc=example,dc=org` already exists and the server supports the standard object classes:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
description: People accounts

dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering
description: Engineering team

dn: uid=an,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
givenName: Van An
mail: an@example.org
~~~

In an LDIF document, entries are separated by blank lines. On initial import, keep the exact parent-to-child order shown above. LDIF import tools and servers may have their own handling mechanisms, but **do not rely on them to reorder entries or auto-create parents**.

## 4. Preparing ContextSource and Understanding Base DN

The Spring LDAP example assumes the application is configured with:

~~~text
LDAP URL:           ldaps://ldap.example.org:636
ContextSource base: dc=example,dc=org
Bind account:       service account with add permission under ou=people
~~~

This is an **illustrative configuration**: actual URLs, truststores, bind credentials, and ACLs depend on the environment. With `ContextSource` having base `dc=example,dc=org`, names passed to `LdapTemplate` are normally **DNs relative to the base**:

| Target object to create | DN passed to LdapTemplate |
|---|---|
| `ou=people,dc=example,dc=org` | `ou=people` |
| `ou=engineering,ou=people,dc=example,dc=org` | `ou=engineering,ou=people` |
| `uid=an,ou=engineering,ou=people,dc=example,dc=org` | `uid=an,ou=engineering,ou=people` |

Do not append `dc=example,dc=org` again when `ContextSource` already sets the corresponding base. Accidentally passing a full DN to an API expecting a relative DN can cause lookups or operations to target the wrong path.

**Remember the distinction:** the URL selects the LDAP server; the base DN defines the portion of the DIT the API treats as its relative root; and the container or user DN identifies the location of the entry to add.

## 5. Creating the First-Level Container with LdapTemplate

With Spring LDAP, you can use the method:

~~~java
ldapTemplate.bind(relativeDn, null, attributes);
~~~

Here `relativeDn` is the DN of the entry to create, `attributes` holds the schema and values, and the second argument is `null` when using the `Attributes`-based creation form.

A method to create an `organizationalUnit` container can be written as follows:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class OrganizationalUnits {
    private final LdapTemplate ldapTemplate;

    public OrganizationalUnits(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPeopleContainer() {
        Name peopleDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .build();

        Attributes attrs = new BasicAttributes(true);

        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("organizationalUnit");
        attrs.put(classes);

        attrs.put("ou", "people");
        attrs.put("description", "People accounts");

        ldapTemplate.bind(peopleDn, null, attrs);
    }
}
~~~

Explanation of each part:

- `LdapNameBuilder` constructs the DN from RDNs; avoid manual DN string concatenation if values contain commas, plus signs, equals signs, or special characters.
- `new BasicAttributes(true)` builds an attribute set where **attribute names** are looked up case-insensitively inside the Java object; this does not govern the LDAP server's matching rules.
- `objectClass: top` and `objectClass: organizationalUnit` declare the entry type.
- `ou: people` satisfies the required attribute of `organizationalUnit` and matches RDN `ou=people`.
- `ldapTemplate.bind(...)` sends the entry-creation operation. For normal template calls, Spring LDAP acquires and releases the JNDI context, so the repository does not have to close `DirContext` manually.

Only when **the server returns success** should the next step create child containers. Do not treat successfully building a Java `Attributes` object as proof that LDAP stored the entry.

## 6. Creating Nested Containers and Binding the User Entry

After `ou=people` exists, we can add `ou=engineering,ou=people`, and only then add `uid=an`. A self-contained example for all three steps:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryProvisioner {
    private final LdapTemplate ldapTemplate;

    public DirectoryProvisioner(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createEngineeringTree() {
        // DN relative to ContextSource base = dc=example,dc=org.
        Name peopleDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .build();

        Name engineeringDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", "engineering")
                .build();

        Name personDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", "engineering")
                .add("uid", "an")
                .build();

        // 1) Create the parent container closest to base first.
        ldapTemplate.bind(
                peopleDn, null, organizationalUnit("people"));

        // 2) Create the child container under people.
        ldapTemplate.bind(
                engineeringDn, null, organizationalUnit("engineering"));

        // 3) Create the user entry under engineering.
        ldapTemplate.bind(
                personDn, null,
                person("an", "Nguyen Van An", "Nguyen", "an@example.org"));
    }

    private static Attributes organizationalUnit(String name) {
        Attributes attrs = new BasicAttributes(true);

        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("organizationalUnit");
        attrs.put(classes);

        attrs.put("ou", name);
        return attrs;
    }

    private static Attributes person(
            String uid, String cn, String sn, String mail) {

        Attributes attrs = new BasicAttributes(true);

        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);

        attrs.put("uid", uid);
        attrs.put("cn", cn);
        attrs.put("sn", sn);
        attrs.put("mail", mail);
        return attrs;
    }
}
~~~

**Running condition:** use this illustration only on a fresh tree where `ou=people` and `ou=engineering` do not exist yet. If run again after a successful creation, the first container-creation call will fail because the DN already exists. Do not expose this method directly on an endpoint that may be called repeatedly without adding an idempotency policy.

### Why Call `add("ou", "people")` Before `add("uid", "an")`?

In the snippet, builder calls proceed from **parent to child**. The resulting DN has the form:

~~~text
uid=an,ou=engineering,ou=people
~~~

This is how the library constructs the RDN chain in the right order. Do not reverse it manually via string concatenation. Especially when person or OU names contain commas or leading/trailing spaces, values must be treated as **RDN values**, not handwritten DN syntax fragments.

### When Adding Multiple People to the Same Container

A container only needs to be created **once**. Afterward, multiple child entries can be created:

~~~text
ou=engineering,ou=people,dc=example,dc=org
├── uid=an
├── uid=binh
└── uid=linh
~~~

Each account has a distinct DN because the `uid` RDN differs under the same parent. Do not repeat `bind` on an existing container every time a user is created. A repository method that creates users should assume the parent was prepared by provisioning, or check/create the parent per an explicit policy.

## 7. Relationship Between DN, RDN, and Attributes When Creating Children

At each level:

~~~text
RDN of the people container:       ou=people
RDN of the engineering container:  ou=engineering
RDN of An's user entry:            uid=an
~~~

The relative name identifies the entry under its corresponding parent. When building attributes, note:

| Entry | Primary object class | Key schema attributes | Attribute matching RDN |
|---|---|---|---|
| `ou=people` | `organizationalUnit` | `ou` | `ou: people` |
| `ou=engineering,ou=people` | `organizationalUnit` | `ou` | `ou: engineering` |
| `uid=an,ou=engineering,ou=people` | `inetOrgPerson` and superclasses | `cn`, `sn`; others depend on schema | `uid: an` |

Setting RDN `uid=an` does not make `uid` unique across the entire directory. `uid=an,ou=sales,ou=people,dc=example,dc=org` can coexist with `uid=an,ou=engineering,ou=people,dc=example,dc=org` because their full DNs differ. If business rules require system-wide unique UIDs, add corresponding validation policies and constraints; the LDAP schema does not enforce tree-wide uniqueness for every attribute by default.

Conversely, two entries with **the same parent and the same RDN** cannot coexist because their DNs would collide.

### Does a Container Need a Special objectClass to Hold Children?

In LDAP, the ability to hold children depends on the DIT model, schema, and DIT/ACL rules used by the server. Using `organizationalUnit` is the common model for OUs, but do not assume "having the `organizationalUnit` class" is sufficient for every LDAP server to allow creating any child entry type beneath it.

Some servers enforce **DIT structure rules**, naming contexts, and policies governing entry creation under specific parents. Therefore, when child creation fails even though the parent exists, check object class, schema, naming policy, and permissions on the parent.

## 8. Searching and Verifying After Creation

After each step, you can use lookup or search to verify state:

- After creating `ou=people`: look up that DN, checking `objectClass` and `ou`.
- After creating `ou=engineering`: look up the new DN, confirming its parent is `ou=people`.
- After creating the user: look up `uid=an,ou=engineering,ou=people`, checking `uid`, `cn`, and `sn`.
- If you need to list direct child accounts, search under base `ou=engineering,ou=people` with `ONELEVEL` scope and an appropriate filter.

Simple example to read back the common name from the user DN:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonVerification {
    private final LdapTemplate ldapTemplate;

    public PersonVerification(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCommonName(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", "engineering")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                relativeDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
~~~

The example assumes the caller has permission to read `cn`. If a newly created entry is not visible over a different connection, check search base, replication delay, or ACLs; **do not automatically conclude creation failed** just because a search returns empty.

Similarly, a successful lookup only proves an entry exists at that DN and is readable by the current account. When verifying retry handling, also compare object classes and identifying attributes or system IDs (if provided by the server) to ensure it is the right object.

## 9. Common Errors When Creating Children Before Parents

Consider calling:

~~~java
// ou=people and ou=engineering have not been created yet.
ldapTemplate.bind(
        personDn, null,
        person("an", "Nguyen Van An", "Nguyen", "an@example.org"));
~~~

The server normally rejects this because the parent DN does not exist; the LDAP result may be **`noSuchObject` (32)**. Spring LDAP translates server/JNDI errors into appropriate exceptions, whose exact class names depend on the version and mapping mechanism.

| LDAP result code | Name | What to check when creating containers/child entries |
|---|---|---|
| **0** | `success` | Entry accepted; proceed to next step |
| **32** | `noSuchObject` | Parent DN or a path level does not exist; sometimes ACLs hide data |
| **34** | `invalidDNSyntax` | Malformed DN/RDN syntax, e.g. unescaped special characters concatenated manually |
| **50** | `insufficientAccessRights` | Bind account lacks permission to add entries under parent |
| **53** | `unwillingToPerform` | Server refuses per policy or product restriction |
| **64** | `namingViolation` | Naming rule or entry placement mismatch |
| **65** | `objectClassViolation` | Missing MUST attribute, invalid object class, or disallowed attribute |
| **68** | `entryAlreadyExists` | Target DN already has an entry; Add cannot overwrite |
| **21** | `invalidAttributeSyntax` | Attribute value violates schema syntax |
| **19** | `constraintViolation` | Other constraint violation, e.g. value/uniqueness policy |

**Do not classify every entry-addition error as "container does not exist".** If the parent exists yet the caller lacks permissions, handling must differ from provisioning a missing parent. If the object class is wrong, retrying without fixing the data will just repeat the error.

### Ordered Diagnosis Steps

1. Review the actual **relative DN and base DN**.
2. Verify the **full parent DN** with a lookup matching current permissions.
3. Check the schema: object class, MUST, MAY, syntax, and RDN.
4. Check ACLs of the account used to create the entry.
5. Check whether the target DN already exists.
6. If an error occurred partway through multiple Add operations, check which levels were created before re-running.

For example, if the server reports `objectClassViolation` when creating an `inetOrgPerson` with `cn` but without `sn`, creating more parents will not fix that error.

## 10. Safe Re-Creation: Idempotency and Concurrency Handling

In practice, container creation may occur during environment initialization, when opening a new department, or via an automated job. The same command may be retried after a timeout or run concurrently across multiple application instances.

### Do Not Treat "Already Exists" as Unconditional Success

If `ou=people` already exists, verify that it is **the right container type, in the right scope, belonging to an organizational unit the application is permitted to use**, rather than ignoring all `entryAlreadyExists` errors.

Example of a dangerous situation:

- The application intends to create `ou=engineering,ou=people`.
- Another process created an entry at the same DN with an incompatible object class or purpose.
- The application catches "already exists" and proceeds to create users beneath that entry.

The result can violate data governance policies. In an idempotent workflow, treat an existing state as valid only when the entry **has the expected type and minimum required contents**.

### Why Checking Existence Before Add Can Still Fail

Two threads may both observe that the container does not exist yet and both call Add:

~~~text
Request A: lookup ou=people -> not found
Request B: lookup ou=people -> not found
Request A: add ou=people -> success
Request B: add ou=people -> entryAlreadyExists
~~~

This is a classic *race condition*. It cannot be solved merely by adding a lookup before Add. You must handle duplicate-creation errors, read back the existing entry to verify compatibility, and proceed only if its state matches expectations.

A repeatable provisioning workflow can be structured as:

~~~text
ensureContainer(dn, expectedClass, expectedOu):
    attempt to create entry at dn
    if succeeded:
        return CREATED

    if entryAlreadyExists:
        read existing entry and verify class + ou + ownership
        if valid: return REUSED
        if different from expected: report conflict and stop

    other errors:
        report error and stop

ensureContainer(ou=people)
ensureContainer(ou=engineering,ou=people)
createUser(uid=an,ou=engineering,ou=people)
~~~

This is **design pseudocode**. Exception names, lookup permissions, concurrent updates, and ownership checks depend on the application and LDAP server. For user entries, hitting a duplicate on Add normally requires reporting a business conflict; do not overwrite passwords or account attributes automatically.

## 11. Is a Sequence of Multiple Add Operations a Transaction?

**Not by default.** The three `ldapTemplate.bind(...)` calls in the example are three separate operations. If two containers are created successfully yet user creation fails, the result may look like:

~~~text
dc=example,dc=org
└── ou=people                   [created]
    └── ou=engineering          [created]
        └── (no uid=an yet)     [user creation failed]
~~~

Standard LDAP Add does not form a multi-operation transaction with full rollback. Therefore, define a policy for failures:

| Handling approach | When appropriate | What to watch out for |
|---|---|---|
| **Keep created containers** | Containers are long-lived infrastructure serving other accounts too | Record "user create failed" state, retry later |
| **Clean up newly created containers** | Containers only serve a temporary task | Delete only entries owned by this task, ensuring no new children exist |
| **Batch provisioning with reconciliation** | Creating multiple departments/users | Log created DNs, resume/retry in a controlled manner |
| **Server-specific transaction mechanism** | When supported by the product and genuinely required by business rules | Verify documentation and limits; not default LDAP behavior |

**Do not roll back by deleting an entire branch just because the final user-creation step failed.** The container may have already existed beforehand or another account may have just been added to it. Deleting the wrong parent can cause severe data loss. If cleaning up, touch only DNs actually created by this workflow, after verifying state and child relationships.

A clean design separates two responsibilities: **initializing the OU structure** (administrative) and **creating accounts inside prepared OUs** (business logic), each with its own permissions and auditing.

## 12. Comparing LdapTemplate and Direct JNDI When Creating Entries

Spring LDAP is built on JNDI. Creating entries via `LdapTemplate.bind(...)` is usually cleaner because the framework manages contexts and translates many JNDI exceptions. When low-level JNDI access is needed, you can use `DirContext.createSubcontext(...)`.

JNDI example creating container `ou=engineering` after `ou=people` exists:

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.ldap.support.LdapUtils;

public final class RawJndiContainerCreate {
    public static void createEngineering(ContextSource contextSource)
            throws NamingException {

        Name dn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", "engineering")
                .build();

        Attributes attrs = new BasicAttributes(true);

        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("organizationalUnit");
        attrs.put(classes);
        attrs.put("ou", "engineering");

        DirContext context = null;
        DirContext created = null;

        try {
            context = contextSource.getReadWriteContext();
            created = context.createSubcontext(dn, attrs);
        } finally {
            // If creation succeeds, JNDI may return a context for the new entry.
            LdapUtils.closeContext(created);
            LdapUtils.closeContext(context);
        }
    }
}
~~~

Responsibility differences:

- **`LdapTemplate.bind`**: Spring LDAP owns the call's context and manages resource lifecycles.
- **Direct JNDI**: code acquiring a context from `ContextSource` must close/return it; if the operation also returns a context for the newly created entry, release that too once no longer needed.
- Both paths follow server schema, ACLs, DNs, and rules; switching APIs cannot automatically resolve a nonexistent parent DN.

Never share a single `DirContext` across multiple threads or keep it in a singleton for long-term use. When pooling is enabled, closing the context normally returns the resource to the pool.

## 13. Security When Creating Containers and Child Entries

Granting an application permission to create LDAP branches requires clear boundaries:

- **Restrict creation locations**: never accept arbitrary DNs or parents from HTTP requests and allow creating beneath any branch. Use an allowlist of approved business OUs.
- **Restrict bind account permissions**: the service account should only receive the Add/Read permissions needed under the provisioning branch; avoid using a directory-wide admin account for routine operations.
- **Build DNs component by component**: use `LdapNameBuilder` or `LdapName` and validate UIDs/OUs per business policy; do not trust raw user-supplied DN strings or concatenate strings containing special characters.
- **Protect transport**: use LDAPS or StartTLS where appropriate, verifying certificates and hostnames; especially critical when creating accounts with sensitive data.
- **Manage credentials**: never hardcode bind passwords into code or shared LDIF files; store them in a secret manager and avoid logging them.
- **Minimize attributes**: send only attributes truly required by schema and business rules; do not assume every server allows `userPassword` or enforces the same password policy.
- **Audit logging**: record who requested the action, the created container/user DN, timestamp, and outcome; consider personal data inside DNs when storing logs.

A classic design flaw is letting an API accept directly:

~~~text
POST /directory/create
parentDn = "dc=example,dc=org"
childRdn = "ou=super-admins"
~~~

Even if the DN is properly escaped, business authorization must reject it if the caller is not permitted to create that branch. **Escaping prevents syntax errors/injection, but does not replace authorization.**

### User Authentication After Creation Is a Separate Workflow

A successful Add does not mean the account can bind to log in. That depends on password policies, lock/disabled flags, authentication rights, sync state, and LDAP server configuration. Do not assume having an `inetOrgPerson` entry means valid credentials exist.

In Spring LDAP applications, authentication typically uses dedicated APIs such as `LdapTemplate.authenticate(...)` or Spring Security's authentication workflow; this is a separate step from `LdapTemplate.bind(dn, null, attrs)`.

## 14. Testing from Containers to Child Entries

Test in an isolated LDAP environment with schema and ACLs similar to production. Key cases:

| Test case | Action | Expected result |
|---|---|---|
| **Create in order** | Add `ou=people` → `ou=engineering` → `uid=an` | All three entries exist at their corresponding DNs |
| **Child before parent** | Add `uid=an` when `ou=engineering` does not exist | Fails, typically with `noSuchObject` |
| **Re-run** | Attempt to create an already-existing container | Receives duplicate error or checks and reuses per policy |
| **Invalid container schema** | Missing `ou` or invalid `objectClass` | Server rejects |
| **Invalid user schema** | Missing `sn` from `person` class | Server rejects |
| **Invalid DN** | Manually concatenate DN with unescaped special characters | Syntax error or targets wrong entry |
| **Insufficient permissions** | Use read-only bind account to Add | Fails due to ACL |
| **Mid-sequence error** | Two containers created, user Add fails | Containers are not accidentally deleted |
| **Concurrent parent creation** | Two instances both create `ou=people` | One succeeds; the other handles duplicate cleanly |
| **Post-creation verification** | Look up parent and user by relative DN matching base | Reads back expected entries |

**Do not run create/delete tests against real data.** Use a dedicated test branch—for example `ou=test-provisioning,dc=example,dc=org`—and prepare test parents in line with environment policies.

### Practical Exercise: Creating an Operations Team

Given the existing root tree:

~~~text
dc=example,dc=org
└── ou=teams
~~~

Create container `ou=operations,ou=teams,dc=example,dc=org`, then user `uid=mai,ou=operations,ou=teams,dc=example,dc=org`.

Requirements:

1. Write the operation order and relative DNs if `ContextSource` has base `dc=example,dc=org`.
2. Choose minimum object classes and attributes to create the OU and the account.
3. Write `LdapTemplate.bind(...)` calls using a DN builder and Attributes.
4. Describe the error if `uid=mai` is added before creating `ou=operations`.
5. If re-run after succeeding, how should you handle the already-existing container?
6. How do you verify the entry was not mistakenly created under `ou=teams` or another OU?

**Solution hints:**

- Container DN: `ou=operations,ou=teams`; user DN: `uid=mai,ou=operations,ou=teams`. Create the container first, then the user.
- Container uses `top` + `organizationalUnit`, attribute `ou: operations`. User uses chain `top` + `person` + `organizationalPerson` + `inetOrgPerson`, with required `cn` and `sn`; `uid: mai` matches the RDN.
- Illustrative snippet (assuming `organizationalUnit(...)` and `person(...)` from section 6):

~~~java
Name operationsDn = LdapNameBuilder.newInstance()
        .add("ou", "teams")
        .add("ou", "operations")
        .build();

Name maiDn = LdapNameBuilder.newInstance()
        .add("ou", "teams")
        .add("ou", "operations")
        .add("uid", "mai")
        .build();

ldapTemplate.bind(
        operationsDn, null, organizationalUnit("operations"));

ldapTemplate.bind(
        maiDn, null, person("mai", "Tran Mai", "Tran", "mai@example.org"));
~~~

- If the parent does not exist yet, user Add may be rejected with `noSuchObject (32)`.
- When re-running, distinguish an existing valid container of the right type from a data conflict; do not ignore all errors.
- Look up the exact full/relative DN, check `objectClass`, `ou` or `uid`, and inspect the tree structure with the appropriate search scope.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Adding a child entry automatically creates intermediate OUs." | Standard LDAP Add requires parent DNs to exist already. |
| "`LdapTemplate.bind` uses a username/password to log in." | In entry-creation overloads, it adds an entry; LDAP Bind authentication is a separate concept. |
| "Having `uid` and `cn` is enough to create any account." | Valid object classes, MUST attributes like `sn`, and RDN/schema rules are also required. |
| "`organizationalUnit` is always allowed to contain any class." | DIT policies, naming rules, ACLs, and server configuration may impose restrictions. |
| "You can Add the container again on every user creation." | Duplicate DNs cause errors; create containers once or design an idempotent ensure step. |
| "Checking existence before Add makes duplicates impossible." | A race condition still exists between lookup and Add. |
| "If the third step fails, the two earlier containers roll back automatically." | Separate Add operations do not form a transaction by default. |
| "A properly escaped DN can be created under any branch." | Business authorization and LDAP ACLs must still be enforced. |

## References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add and LDAP Bind operations along with protocol error results.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DIT, DN, object classes, and schema.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `organizationalUnit`, `person`, and related attributes.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, entry creation operations.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `bind(...)` and `lookup(...)` overloads.
- [Java JNDI DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): `createSubcontext(...)` and directory operations via JNDI.

## Key Takeaways

To **bind a child entry after creating containers**, proceed from the existing root down through each parent level before creating the leaf entry: **parent first, child after**. Every entry needs an accurate DN, valid `objectClass`, and schema-compliant attributes; in Spring LDAP, you can use `LdapNameBuilder` together with `LdapTemplate.bind(relativeDn, null, attrs)`. Remember that "bind to create an entry" differs from "LDAP Bind for authentication", and handle duplicate DNs, permissions, race conditions, and mid-sequence Add failures properly. Verifying entries after each step and managing provisioning lifecycles cleanly helps applications organize directory data reliably, consistently, and securely.
