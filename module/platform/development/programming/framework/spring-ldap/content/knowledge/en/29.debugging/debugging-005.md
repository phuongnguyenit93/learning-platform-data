# Analyzing Schema Errors Using Object Classes and Server Logs

When a `bind`, `modifyAttributes`, or `rename` operation fails in **Spring LDAP**, a "schema violation" message is only the starting point. To find the root cause, developers must cross-check the **entry's object classes**, attribute definitions in the schema, the target DN, the **LDAP result code**, and corresponding entries in the **directory server logs**. Modifying Java code without knowing which rule the server rejected easily causes recurring errors or leads the application to send invalid data.

This lesson belongs to the **Debugging** chapter of the **SPRING_LDAP** module. Learners use `LdapTemplate`, `LdapClient`, or ODM to access a directory, applying knowledge of DNs, schemas, filters, `ContextSource`, TLS, access permissions, and testing. The focus is an **evidence-based** diagnostic workflow: reproduce the error → identify the rejected request → inspect the schema → correlate server logs → fix the true root cause → verify again.

> **Principle:** Never infer "missing object class" solely because the client sees an LDAP error. The same operation can fail due to a missing required attribute, a disallowed attribute, invalid syntax, access permissions, an invalid DN, or directory-specific rules. Result codes and logs distinguish those cases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the components of an LDAP schema: `objectClasses`, `attributeTypes`, `SUP` inheritance, `MUST`, `MAY`, structural/auxiliary/abstract kinds, and directory-specific rules.
2. Distinguish between **missing required attribute**, **disallowed attribute**, **invalid syntax**, **invalid object class modification**, and **ACL/DN errors**.
3. Read and correlate LDAP result codes such as `objectClassViolation (65)`, `invalidAttributeSyntax (21)`, `undefinedAttributeType (17)`, `constraintViolation (19)`, and `insufficientAccessRights (50)`.
4. Query actual entries, locate `subschemaSubentry`, inspect schema definitions, and trace inherited object classes.
5. Analyze server logs by timestamp, connection, operation ID, DN, command type, result code, and schema message.
6. Reproduce failures using Java and LDAP tools in a **test environment**, fix data or schema properly, and verify after the fix.
7. Maintain safety while debugging: TLS connections, least privilege, and never exposing bind passwords, secrets, or sensitive data in logs.

## 2. How Does Schema Determine a Valid Entry?

An LDAP schema describes the object types and attributes of a directory. An entry is identified by a **Distinguished Name (DN)**, for example:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
displayName: Lan Tran
mail: lan@example.org
```

This entry uses a standard, commonly seen object class chain:

```text
top (ABSTRACT)
  └── person (STRUCTURAL)
        └── organizationalPerson (STRUCTURAL)
              └── inetOrgPerson (STRUCTURAL)
```

When a class inherits from a parent class, the parent class's attribute requirements still apply. For instance, `person` requires `cn` and `sn`; since `inetOrgPerson` inherits from `person` via `organizationalPerson`, an `inetOrgPerson` entry must satisfy those requirements as well. Actual behavior also depends on how the server loads schemas, naming rules, DIT content rules, and local policies.

### Key Concepts to Read Accurately

| Component | Role When Debugging | Example |
|---|---|---|
| `objectClass` | Shows which object types the entry belongs to | `person`, `inetOrgPerson` |
| `SUP` | Parent class; carries inherited constraints | `inetOrgPerson SUP organizationalPerson` |
| `MUST` | Required attributes; includes parent classes | `person MUST ( sn $ cn )` |
| `MAY` | Allowed attributes, not required | `mail`, `displayName` in a typical `inetOrgPerson` schema |
| `STRUCTURAL` | Class describing the fundamental entry type | `person` and subclasses |
| `AUXILIARY` | Can extend attributes for a structural class if the directory permits | Depends on deployment schema |
| `ABSTRACT` | Class used as a base for inheritance | `top` |
| `attributeTypes` | Describes syntax, matching rules, cardinality, and attribute properties | `telephoneNumber`, `uid` |
| `SINGLE-VALUE` | Attribute accepts only one value per schema | Must check the exact definition |
| `subschemaSubentry` | DN of the entry publishing the applicable schema | Usually points to a subschema entry |

**Note:** `MAY` means an attribute is **allowed to appear**, not that any arbitrary string value is valid. Values must still comply with syntax, matching rules, size constraints, ACLs, and additional rules.

### Entry Evaluation Flow

```mermaid
flowchart TD
    A["Receive Add / Modify / ModifyDN"] --> B["Determine entry and effective objectClass"]
    B --> C["Read SUP parent classes"]
    C --> D["Aggregate MUST and MAY attributes"]
    D --> E{"All MUST attributes present?"}
    E -->|No| F["Check objectClassViolation"]
    E -->|Yes| G{"All attributes allowed?"}
    G -->|No| F
    G -->|Yes| H{"Syntax, cardinality, DIT, and naming valid?"}
    H -->|No| I["Check corresponding error code"]
    H -->|Yes| J{"ACL / policy permits?"}
    J -->|No| K["Check permissions and result code"]
    J -->|Yes| L["Server continues processing request"]
```

This diagram is a **diagnostic model**, not an assertion that servers always check conditions in this exact order. A server may detect an access permission failure before validating schema, or return different error codes depending on implementation behavior.

## 3. Common Schema Errors and How to Identify Them

### 3.1. Missing MUST Attribute

A `person` entry missing `sn`:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
# Missing sn
```

A server enforcing a standard schema may reject the Add operation with `objectClassViolation (65)` and a message similar to "required attribute sn missing". **Exact wording is not standardized across all servers**.

**How to fix:** supply `sn` with a valid value and verify against the actual schema. Do not arbitrarily strip object classes to bypass business requirements.

### 3.2. Attribute Not Allowed by Object Class

Suppose the application sends a custom attribute `teamCode`, but the server has not defined this attribute type yet. The server may return `undefinedAttributeType (17)`. If `teamCode` is already defined yet **does not appear in the effective MUST/MAY**, a server may return `objectClassViolation (65)`.

Two distinct situations:

- **Attribute type does not exist:** register a valid schema definition (if permitted), or use an existing standard/appropriate attribute.
- **Attribute type exists but object class does not allow it:** choose an appropriate class/auxiliary class or DIT content rule aligned with the directory design.

Do not try to work around this by sending the same data under another attribute name without checking the schema; LDAP supports names and OIDs, and aliasing follows specific rules.

### 3.3. Invalid Value Syntax

For example, an attribute type is declared with integer syntax, yet the client sends a string that cannot be parsed as a number. The server may return `invalidAttributeSyntax (21)`. For attributes restricting value counts or lengths, you may receive `constraintViolation (19)`, `objectClassViolation (65)`, or a product-specific code depending on rules and vendor.

**How to fix:** read the `attributeTypes` definition of that attribute, checking `SYNTAX`, `SINGLE-VALUE`, length constraints, and normalization rules. Do not look only at the Java data type: a value being a Java `String` does not mean it is valid according to LDAP syntax.

### 3.4. Invalid Object Class Modification

An entry typically has one coherent structural class chain. Attempting to combine two incompatible structural classes, such as turning an `inetOrgPerson` user into a `groupOfNames` at the same time via Modify, can be rejected by the schema. Changing the structural object class after an entry has been created may also be forbidden by the directory, potentially returning `objectClassModsProhibited (69)` or another error.

**How to fix:** determine the entry type to create upfront. If the actual requirement is adding a user to a group, **Modify the group entry** (for example, the `member` attribute) instead of adding `groupOfNames` to the user entry.

### 3.5. DN and Directory Tree Rules

Even when object classes and attributes are valid, an entry can still be rejected due to:

- Invalid DN syntax: `invalidDNSyntax (34)`.
- Parent DN does not exist: typically `noSuchObject (32)`.
- Invalid tree placement or naming rule: `namingViolation (64)` or another code.
- RDN does not match the server's naming requirements.
- DIT structure rules/content rules restricting entry types and attributes per branch.

Do not fix every Add error by adding object classes. Check the **full DN, parent DN, and structural rules**.

### 3.6. Server Permissions and Policies

If the application account lacks permission to Add under an OU or Modify an attribute, the server may return `insufficientAccessRights (50)`. Some directories intentionally reduce error detail to avoid disclosing schema or entry existence to low-privilege accounts. Depending on the product, the result may be `unwillingToPerform (53)` or a similar message.

**How to fix:** compare results with a test account having controlled permissions in a test environment; inspect ACLs, password policies, and permissions on parent/entry/attribute. Do not broaden service account privileges in production just to "make errors go away".

## 4. LDAP Result Code Reference for Schema Analysis

| Result Code | LDAP Name | Initial Investigation Direction |
|---:|---|---|
| **65** | `objectClassViolation` | Missing MUST, attribute disallowed by MAY/MUST, incompatible classes, other schema constraints |
| **21** | `invalidAttributeSyntax` | Value does not match syntax/matching rule of attribute type |
| **17** | `undefinedAttributeType` | Attribute not defined in schema or unrecognized name/OID |
| **19** | `constraintViolation` | Other schema/policy limits, cardinality, value, or server constraints |
| **69** | `objectClassModsProhibited` | Attempted to modify object class in a way the directory forbids |
| **64** | `namingViolation` | Invalid placement, name, or naming/DIT rules |
| **34** | `invalidDNSyntax` | DN cannot be parsed per syntax |
| **32** | `noSuchObject` | Target entry or parent not found at the queried endpoint |
| **50** | `insufficientAccessRights` | ACL does not permit the operation/attribute |
| **20** | `attributeOrValueExists` | Adding a value that already exists; common in ADD operations |
| **16** | `noSuchAttribute` | Operation targets an attribute/value that is not present |
| **53** | `unwillingToPerform` | Directory refuses due to policy or operational condition; check server logs |

**Do not treat this table as an absolute 1-to-1 mapping.** The same data can violate multiple rules; the server decides the error code during processing. Prioritize reading the **numeric code**, operation, DN, entry state, and corresponding server message. Spring LDAP exception messages do not necessarily contain all server-side log details.

## 5. Collecting Evidence from Spring LDAP

When an LDAP operation fails, record at a minimum:

1. **Operation:** `Add`, `Modify`, `Delete`, `ModifyDN`, or `Search`.
2. **Target:** the **relative** DN used in `LdapTemplate` and the `ContextSource` base DN, from which the full DN is derived.
3. **Endpoint:** the actual LDAP URL or backend server receiving the request, especially behind a load balancer, replica, or failover setup.
4. **Timestamp/correlation ID:** to locate the exact server log lines.
5. **Relevant schema:** object classes, attribute names, value counts, and presence of MUST attributes; no need to log secret values.
6. **Exception:** class name, cause chain where permitted, and LDAP result code extractable from the provider or logs.
7. **Before/after state:** re-read the entry using a standalone LDAP client if the request might have been applied.

### Exceptions in Java

With `LdapTemplate`, errors from JNDI are typically translated into **unchecked** exceptions in Spring LDAP's exception hierarchy; the exact exception type and how to extract the result code depend on the Spring LDAP version, JNDI provider, and server. For example, JNDI has `javax.naming.directory.SchemaViolationException`, but do not rely solely on the client exception name to conclude which exact rule the server rejected.

The illustration below avoids logging sensitive data. The logger and `operationId` are infrastructure that the application should provide:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryWriteService {

    private final LdapTemplate ldapTemplate;
    private static final org.slf4j.Logger log =
            org.slf4j.LoggerFactory.getLogger(DirectoryWriteService.class);

    public DirectoryWriteService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createUser(
            javax.naming.Name relativeDn,
            javax.naming.directory.Attributes attributes,
            String operationId) {

        try {
            ldapTemplate.bind(relativeDn, null, attributes);
        } catch (RuntimeException ex) {
            log.warn(
                "LDAP Add failed; operationId={}, exceptionType={}",
                operationId, ex.getClass().getName());

            // Let the error-handling layer decide response code and reconciliation.
            // Do not silently swallow the exception.
            throw ex;
        }
    }
}
```

For systems requiring detailed diagnostics, you can store the **result code, redacted DN, and server ID** in an access-controlled secure log channel. Do not write full `Attributes`, `userPassword` values, bind passwords, tokens, or stack traces containing sensitive input data into public logs.

### Spotting Mismatches Between Relative DN and Full DN

If `ContextSource` has base `dc=example,dc=org`:

```java
Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();
```

then `LdapTemplate` operates on the corresponding entry beneath that base. Do not concatenate the base twice into `uid=lan,ou=people,dc=example,dc=org,dc=example,dc=org`. When diagnosing `noSuchObject` or `namingViolation`, inspect the full DN the server actually receives, not just the DN fragment appearing in Java code.

## 6. Reading Entries and Schema from the Directory

### 6.1. Reading the Actual Entry's `objectClass`

For servers supporting standard LDAP and the `ldapsearch` CLI tool, you can query the entry by exact DN. Example using **LDAPS** and prompting for the password from the terminal:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=diagnostics,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" objectClass cn sn uid mail displayName
```

Check:

- Which values does `objectClass` actually have?
- Does the entry already have MUST attributes with properly formatted values?
- Does the failing attribute already exist or have a prior value?
- Are you targeting the right server and naming context?
- Does the read account have permission to see the attributes under investigation?

**Not seeing an attribute via Search does not necessarily prove it does not exist:** ACLs can hide certain attributes, and operational attributes usually do not appear automatically in the default attribute list.

### 6.2. Locating `subschemaSubentry`

The schema governing an entry can be advertised via the operational attribute `subschemaSubentry`. A common inspection step is reading the root DSE:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=diagnostics,ou=service-accounts,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  subschemaSubentry namingContexts supportedFeatures
```

Depending on deployment, you may need to read `subschemaSubentry` from a **specific entry**, as different parts of a directory can reference different schemas. Do not hardcode `cn=subschema` without reading the DN advertised by the server.

Once you know the subschema DN (illustrative example `cn=Subschema`), query the definitions:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=diagnostics,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=Subschema" -s base "(objectClass=*)" \
  objectClasses attributeTypes dITContentRules
```

The output can be long. In an environment with proper permissions and tools, filter definitions by the **name or OID** of the class/attribute being investigated. If the server does not publish schema this way, use the administrative tools and documentation for the exact product and version in use.

### 6.3. Reading an Object Class Definition

An illustrative schema definition snippet looks like:

```text
( 2.5.6.6 NAME 'person'
  SUP top STRUCTURAL
  MUST ( sn $ cn )
  MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

From this, `person` requires `sn`, `cn` and allows several optional attributes. When a subclass has `SUP person` through its inheritance chain, those MUST attributes remain mandatory.

For any error:

1. Find the definition of the **direct classes** declared.
2. Follow all `SUP` chains as needed.
3. Build the effective `MUST` and `MAY` sets.
4. Compare against the attributes of the entry being Added/Modified.
5. Inspect `attributeTypes` for syntax, `SINGLE-VALUE`, usage, and attribute traits.
6. Check DIT content/structure/naming rules or custom policies if standard schema looks valid yet the server still rejects the operation.

For standard user entries, `inetOrgPerson` typically inherits `organizationalPerson` and `person`. `uid` is commonly an allowed attribute in `inetOrgPerson`, but it does not replace the mandatory `cn`/`sn` from `person`.

## 7. Reading Server Logs and Correlating the Right Request

Client-side details tell you **the command failed**, whereas server-side logs usually help pinpoint **why the server rejected it**. How logs are enabled and their verbosity depend on the LDAP system:

| Directory System | Common Investigation Source | Notes |
|---|---|---|
| OpenLDAP `slapd` | Service logs/journald/syslog per `loglevel` config | Log level and format depend on deployment |
| 389 Directory Server | Directory instance access log, error log | Correlate connection/operation ID in access log with server errors |
| Active Directory Domain Services | Event Viewer, Directory Service logs, and appropriate AD diagnostic tools | Logs do not record every LDAP operation in detail by default; may require approved diagnostics mechanisms |
| Commercial / managed LDAP directory | Provider access logs, auditing, and observability systems | Field names, result codes, and detail levels vary |

Do not enable ultra-verbose logging in production without evaluating performance impact and data exposure risks. When increasing log levels to reproduce an issue, do so for a limited window, with proper authorization, and revert the configuration afterward.

### Illustrative Log (Not a Standard Template of Any Product)

```text
2026-11-27T10:00:12Z server=ldap-a conn=217 op=14
  ADD dn="uid=lan,ou=people,dc=example,dc=org"
2026-11-27T10:00:12Z server=ldap-a conn=217 op=14
  RESULT err=65 detail="required attribute sn missing"
```

In this **hypothetical** example:

- `server=ldap-a` identifies the handling endpoint.
- `conn=217` and `op=14` pair the request with its response on the server.
- `ADD` and the DN identify the target entry.
- `err=65` is an object class violation.
- `detail` hints at the violated rule: `sn` is required.

Actual log wording and structure may vary; some logs omit full details due to security policies or logging levels.

### Reliable Log Correlation Workflow

1. **Determine the failure timestamp** from the application request, including timezone; keep server clocks synchronized via standard operational mechanisms.
2. **Identify the actual server** handling the request, especially when `ContextSource` goes through a load balancer or multiple URLs.
3. Search by **connection ID, operation ID, DN, operation type**, or correlation ID if integrated in infrastructure.
4. Read the **response/result code** and server message, as well as server logs related to schema/ACLs in the same time window.
5. Compare against the **secret-redacted payload** sent by the application and the entry's state prior to the write.
6. Avoid using a log line belonging to a different request or server to diagnose the request under investigation.
7. Reproduce in a test environment once a root-cause hypothesis is found.

A single connection can handle multiple requests, and an operation ID may only be meaningful within the scope of one connection or server. Therefore, **correlate using server + connection + operation + timestamp**, never by operation ID alone.

## 8. Spring LDAP Failure Example: Missing `sn` When Adding `inetOrgPerson`

The following example intentionally creates a schema-invalid entry. To avoid writing bad data to a real directory, run it only in a **test environment** with pre-seeded OUs and appropriate test accounts.

### 8.1. Failing Version

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryUserService {

    private final LdapTemplate ldapTemplate;

    public DirectoryUserService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createUserWithoutSurname(String uid, String commonName) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");

        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", commonName);
        // Intentionally omit "sn" even though person requires it.

        ldapTemplate.bind(relativeDn, null, attrs);
    }
}
```

With a standard `person` schema, the expected failure is rejection due to missing `sn`. However, **actual error codes and messages must be observed from the target LDAP server**; some servers may enforce additional checks so the first error returned may differ from expectations.

### 8.2. Fixed Version

```java
public void createValidUser(String uid,
                            String commonName,
                            String surname) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    Attributes attrs = new BasicAttributes(true);
    BasicAttribute classes = new BasicAttribute("objectClass");
    classes.add("top");
    classes.add("person");
    classes.add("organizationalPerson");
    classes.add("inetOrgPerson");

    attrs.put(classes);
    attrs.put("uid", uid);
    attrs.put("cn", commonName);
    attrs.put("sn", surname); // Add the MUST attribute.

    ldapTemplate.bind(relativeDn, null, attrs);
}
```

The two illustrative methods differ in only one meaningful detail: **a required attribute value**. The fixed method does not guarantee every server will accept it: the parent DN must exist, object classes must be supported by the server, ACLs must allow Add, the RDN must be valid, data must not conflict, and additional constraints must hold.

### 8.3. When Profile Updates Still Report `objectClassViolation`

Suppose an existing entry is valid, yet this code is rejected:

```java
ModificationItem change = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("teamCode", "ENG"));
ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] { change });
```

Distinguish carefully:

- `teamCode` is **not defined in the schema** → may return `undefinedAttributeType (17)`.
- `teamCode` is defined, yet **not permitted by effective classes** → may return `objectClassViolation (65)`.
- `teamCode` has restricted syntax or is server-managed only → may return syntax, constraint, operation-not-permitted, or policy errors depending on product.

Arbitrarily swapping object classes to "unlock" an attribute can break the directory data model. Discuss with schema administrators and use classes/attributes suited to the business domain.

## 9. Debugging Schema with LDIF: Separating Java Bugs from Server Errors

If you suspect `LdapTemplate` is constructing `Attributes` incorrectly, you can reproduce with LDIF on a **test directory**. This separates client serialization issues from server-side schema rules.

### Illustrative LDIF Intentionally Missing a Required Attribute

```ldif
dn: uid=lan-test,ou=people,dc=example,dc=org
changetype: add
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan-test
cn: Lan Test
```

Run it through an LDIF-capable LDAP client in a test environment, for example:

```bash
ldapmodify -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=test-writer,ou=service-accounts,dc=example,dc=org" -W \
  -f missing-sn.ldif
```

If the server rejects it for missing `sn`, **create another valid LDIF** containing the attribute:

```ldif
sn: Test
```

Ensure the test UID/DN does not already exist before re-running, or proactively clean up entries created by the test. If the first file unexpectedly succeeds because the server has schema checking disabled, do not conclude "`sn` is optional on all LDAP servers". Verify that schema validation is enabled and the server is using the expected schema.

**Never put LDIF files containing real data or passwords into public logging systems.** Test examples should use synthetic values and narrow-privilege test accounts.

## 10. Distinguishing Client Errors, Server Schema, and ACLs

An error reported from `LdapTemplate` can originate from multiple layers:

```mermaid
flowchart TD
    A["Spring LDAP operation fails"] --> B{"Did the request reach the LDAP server?"}
    B -->|No| C["Check DNS, TCP, TLS, bind, timeout"]
    B -->|Yes| D["Read LDAP result code"]
    D --> E{"err=65,17,21,19,69?"}
    E -->|Yes| F["Inspect objectClasses, attributeTypes, MUST/MAY"]
    E -->|No| G{"err=50,32,34,64?"}
    G -->|Yes| H["Inspect ACL, DN, parent, and naming rules"]
    G -->|No| I["Look up other result codes + server logs"]
    F --> J["Correlate matching conn/op log"]
    H --> J
    I --> J
    J --> K["Fix root cause in test environment"]
    K --> L["Re-verify LDAP and business logic"]
```

### If No Request Appears in the Access Log

Do not rush to change object classes. The client may not have reached the server because:

- Wrong URL/port, DNS issue, or firewall block.
- TLS handshake failed due to truststore, hostname, or certificate mismatch.
- Client failed to bind before sending the write operation.
- `ContextSource` routed to a different server.
- Timeout/network interruption, or logging level does not record the operation.

Check connection/bind behavior with operations teams, then re-verify the **right endpoint**. Proper TLS validation is a security requirement; do not disable certificate checks just to get logs.

### If the Server Returns `insufficientAccessRights (50)`

Check ACLs along:

1. The actual bind identity used by `ContextSource`.
2. Permissions on the parent DN when Adding or Moving.
3. Permissions on the entry and attributes when Modifying.
4. Special rules for operational attributes, passwords, or group memberships.
5. Rule differences across servers if replication/failover is present.

An account with Search permission does not necessarily have Add/Modify permission. A test admin account succeeding only proves **permissions and policies matter**, not that the entry's schema is valid for the production principal.

## 11. Common Pitfalls with ODM and LdapClient

### 11.1. LDAP ODM Does Not Automatically Make Schema Valid

With Spring LDAP ODM, a Java class mapped to an entry may use annotations like `@Entry`, `@Id`, and `@Attribute`. However, a Java object **does not prove** the server allows every attribute the mapper sends.

For example, declaring a `teamCode` field in a Java class does not make that attribute exist in the LDAP server's `attributeTypes` or `MAY`. If it does not conform to schema, saving will still be rejected.

Check:

- Mapping between the entry's actual object classes and those required by the mapper.
- Whether required attributes from parent classes are sent by the mapper on Add.
- How null/empty values are represented by the mapper.
- Whether update operations replace/remove values affecting MUST attributes.
- Whether DNs constructed by the mapper have the right base, RDNs, and escaping.

### 11.2. LdapClient Must Still Comply with Server Schema

`LdapClient` provides a fluent API for LDAP operations; switching APIs from `LdapTemplate` to `LdapClient` does not alter schema rules. If the server returns `objectClassViolation`, analyze entry/object classes/result codes just as with JNDI or LDAP CLI tools.

### 11.3. Template Modifying Attributes with REPLACE or REMOVE

A `REPLACE_ATTRIBUTE` operation can accidentally replace all values of a required attribute with an empty set, or `REMOVE_ATTRIBUTE` can remove the last MUST attribute. In such cases, the server may immediately reject a Modify request even though the entry was valid beforehand.

When debugging Modify, record the **operation type on each `ModificationItem`**:

| Operation | Basic Semantics | Potential Errors |
|---|---|---|
| `ADD_ATTRIBUTE` | Add value/attribute | Duplicate value, disallowed attribute, syntax |
| `REPLACE_ATTRIBUTE` | Replace attribute's value set | Accidentally clearing MUST value, SINGLE-VALUE violation, syntax |
| `REMOVE_ATTRIBUTE` | Delete attribute or value | Deleting MUST attribute, non-existent value, ACL |

These constant names represent the JNDI API view; mapping to the corresponding LDAP Modify operation must be verified against actual client behavior.

## 12. Ordered Troubleshooting Checklist

When receiving a schema error in a running system, proceed in order:

1. **Isolate:** identify environment, server endpoint, timestamp, operation, and target DN.
2. **Stay safe:** use an authorized diagnostic account over TLS; redact personal values/secrets in logs.
3. **Capture error codes:** record the LDAP result code and permitted exception chain; do not record only a generic Java message.
4. **Correlate server logs:** find matching connection ID, operation ID, timestamp, and DN; inspect the concrete reason.
5. **Read entry state:** check `objectClass`, existing attributes, parent DN, and presence of values being Added/Removed.
6. **Read schema:** retrieve `subschemaSubentry`, `objectClasses`, `attributeTypes`, and trace `SUP`/`MUST`/`MAY`.
7. **Separate error layers:** schema, syntax, ACL, naming, TLS/bind, or server policy.
8. **Reproduce in test:** send a minimal request via Java or LDIF; do not test schema changes in production to diagnose.
9. **Fix in the right place:** input data, mapping, valid object classes, DN, ACL, or an approved schema extension.
10. **Verify again:** read the entry back after the operation, confirm required attributes, run business tests, and record reconciliation results.
11. **Prevent recurrence:** add input validation, schema test fixtures, and result-code log alerts.

### Quick Decision Table

| Observation | Priority Investigation Direction |
|---|---|
| Error 65 after Add user | `cn`/`sn`, parent classes, disallowed attributes |
| Error 65 after Modify | Was a MUST attribute deleted, current classes/attributes, content rules |
| Error 17 with custom field | Whether the attribute type is defined on the server |
| Error 21 when writing a value | Syntax and value normalization per attribute type |
| Error 69 when editing `objectClass` | Structural object class and Modify policies |
| Error 50 when Adding to an OU | Permissions on parent DN and bind identity |
| Error 32 on Add | Whether parent DN, base DN, and backend are right |
| Error 34/64 | DN syntax, RDN, naming/DIT rules |
| Request missing from logs | Right endpoint, TLS, bind, logging level, and network |
| Fails only on one LDAP node | Schema/ACL/version/replication or routing differences across nodes |

## 13. Integration Tests to Verify Diagnostics

Mocking an `LdapTemplate` to throw `SchemaViolationException` only tests how Java code handles that exception. It **does not prove** the server actually enforces schema or rejects according to the right rule. Use an LDAP server intended for integration testing with schema validation enabled and realistic entry fixtures.

### Recommended Test Cases

| Test Case | Setup | What to Verify |
|---|---|---|
| Valid entry | `inetOrgPerson` with `cn`, `sn`, and valid attribute syntax | Add succeeds, reading entry back matches |
| Missing MUST | Similar entry omitting `sn` | Server rejects; entry is not created |
| Unknown attribute | Add/Modify an undefined attribute | Server returns appropriate error, no partial write |
| Attribute outside MAY/MUST | Defined attribute disallowed by class | Server rejects per schema |
| Invalid syntax | Send value invalid for fixture's attribute type | Server rejects with right error category |
| Removing MUST | Remove `sn` from a valid `person` entry | Modify rejected, old `sn` remains |
| Invalid structural class | Attempt class change prohibited by server | Server rejects, entry stays in valid state |
| Insufficient rights | Bind with principal not allowed to Modify | Distinguish ACL error from schema error |
| Invalid DN | Send wrong base/RDN or missing parent | Distinguish naming/`noSuchObject` |
| Multiple changes in **one** ModifyRequest | One change valid, one violates schema | Entire request rejected, valid part not applied alone |

Tests should re-read entry state over an independent LDAP connection to verify. With in-memory test environments, **confirm schema validation is enabled**: some default test server configs skip schema checking, causing negative cases to falsely succeed.

### Illustrative JUnit Test Skeleton

```java
// Sketch: DirectoryUserService, directoryProbe, and LDAP test server
// must be configured for integration testing; not standalone code.
@Test
void missingSurnameIsRejectedByDirectorySchema() {
    String uid = "schema-test-001";

    assertThrows(
        RuntimeException.class,
        () -> directoryUserService.createUserWithoutSurname(
            uid, "Schema Test"));

    // Verify using an independent ContextSource/connection.
    assertFalse(directoryProbe.exists(
        "uid=" + uid + ",ou=people,dc=example,dc=org"));
}
```

`assertThrows(RuntimeException.class)` only illustrates failure behavior and is quite broad. In real projects, check the **returned LDAP server code** or the verified mapped exception type for your version, alongside log and state assertions. To keep tests independent of check ordering, fixtures should intentionally violate **a single constraint** per case.

### Testing Logs and Observability

- Generate an operation ID for each operation.
- Trigger a deliberate schema error on the test server.
- Locate log lines matching the request's DN/operation ID.
- Confirm error code, timestamp, and handling server.
- Audit logs to verify no passwords/credentials or sensitive values appear.
- Disable elevated log levels after testing and retain necessary findings without keeping personal data dumps.

## 14. Design Practices to Reduce Schema Errors

### 14.1. Validate Data Before Sending to LDAP

When preparing an `inetOrgPerson` entry:

- Ensure MUST attributes corresponding to the selected classes have valid values.
- Do not send custom attribute fields if the current schema does not support them yet.
- Distinguish single-valued from multi-valued attributes; avoid passing multiple values to a `SINGLE-VALUE` attribute.
- Check values against syntax, length, and local policies.
- Build DNs with a properly escaping DN API; do not concatenate raw input strings directly.

Application-layer validation helps return clear messages, but **does not replace server-side validation**, because schemas and ACLs can change or vary across endpoints.

### 14.2. Govern Schema Changes

Adding a custom attribute type or auxiliary object class is a change to **directory infrastructure**. Follow a process:

1. Define a non-conflicting name/OID and business meaning.
2. Review syntax, matching rules, MUST/MAY, and SUP relationships.
3. Deploy schema per vendor guidelines across relevant servers.
4. Test compatibility with existing apps, migrations, and replication.
5. Have a schema/migration rollback plan matching product capabilities; do not assume every schema change is easily reversible.

Do not alter a production entry's object classes just to dodge a Java exception. Choose the right schema from the data model and verify in test before deploying.

### 14.3. Consistency Across Multiple Servers

If a "schema violation" error happens only during failover, **server A and B may have differing schemas/versions/ACLs**, or requests may route into a different naming context. A data replication stream does not necessarily synchronize all schema or policy settings automatically depending on the product. Inspect logs on the server that actually processed the request and compare node capabilities/configurations.

A successful write on A does not prove B has received the same schema or replicated the entry yet. Never use a single Search on a replica as sole proof of an Add just executed on a writer.

## 15. Self-Check Questions

1. Why does `inetOrgPerson` still require `sn` even though its direct class definition may not repeat it in `MUST`?
2. What is the difference between "attribute type does not exist" and "attribute type exists but object class does not permit it"?
3. If receiving code 65 after `modifyAttributes`, which `ModificationItem` could potentially remove a MUST attribute?
4. Why cannot client-side responses replace server logs when needing the exact rejection reason?
5. If a log only shows `conn=10 op=3`, why is that insufficient to uniquely match a request in a multi-server cluster?
6. What does it indicate when an admin test account succeeds at Adding while the application bind account is rejected with code 50?
7. If an `inetOrgPerson` test missing `sn` still Adds successfully, what must be verified about the test server before updating schema documentation?
8. Why cannot `LdapClient` or ODM automatically resolve an `undefinedAttributeType` error when the server has not declared the field?
9. Before increasing logging verbosity in production, what risks regarding data, permissions, and performance must be evaluated?
10. After a failure, how can you verify that a Modify request containing multiple changes preserved atomicity at the entry level?

## 16. Hands-On Exercise: Finding Root Cause from Logs

Suppose an onboarding service using Spring LDAP sends an Add command:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
mail: an@example.org
```

The application receives an error wrapped as a runtime exception. On the test server, the logs show:

```text
server=ldap-test-1 conn=801 op=33 ADD
  dn="uid=an,ou=people,dc=example,dc=org"
server=ldap-test-1 conn=801 op=33 RESULT err=65
  detail="object class person requires attribute sn"
```

Carry out:

1. Identify the **error code**, involved object class, and missing MUST attribute.
2. Read the server's subschema to verify the `inetOrgPerson → organizationalPerson → person` chain.
3. Fix the LDIF by adding `sn: Nguyen`; re-run with a cleanly prepared test DN.
4. Try adding a custom attribute not yet in `attributeTypes`; observe the result code and compare with code 65.
5. Using `LdapTemplate`, write a Modify case on a valid entry with two `ModificationItem`s where one change violates schema; verify no partial changes occur.
6. Switch the bind principal to a read-only account, attempt Modify, and record the access-rights error code; explain why it must not be misdiagnosed as an object class error.
7. Correlate application and server logs by timestamp, connection/operation ID, and endpoint; report results **without** passwords, credentials, or unnecessary data.

Your report should include a table of **symptom → LDAP result code → schema/log evidence → root cause → change made → read-back result**, and only mark complete once tests confirm the entry is valid after the fix.

## 17. Takeaways

Analyzing schema errors in Spring LDAP must start from the **state and rules of the directory**, not just Java exception names. Inspect the entry's `objectClass`, follow `SUP` to determine effective `MUST/MAY`, verify `attributeTypes`/syntax, and correlate **LDAP result codes with the matching request's server logs**. Distinguish schema errors from DN, ACL, TLS, and directory policy errors before modifying code.

A bug is fixed properly when backed by **server evidence**, a minimal change matching the root cause, and a successful read-back verification test. Keep diagnostic steps in test environments whenever possible, protect sensitive data, and control any schema or logging changes on live systems.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, object classes, attribute types, schema, subschema, and information models.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add, Modify, Search, and LDAP result codes.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): attribute syntaxes and matching rules.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): `inetOrgPerson` and related attributes.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, LDAP client, ODM, and exception handling.
- Operational documentation for the **exact directory server version** in use (OpenLDAP, 389 Directory Server, Active Directory, or corresponding product): reading schema, ACLs, access/error logs, and supported logging levels.
