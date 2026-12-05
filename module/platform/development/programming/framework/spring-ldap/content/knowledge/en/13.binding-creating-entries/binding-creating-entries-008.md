# Validating Data Before Creating an Entry in Spring LDAP

## 1. From an API Request to a Safe LDAP Add

An identity management application may receive a user-creation request from an API, an HR system, or a sync job. For example:

~~~json
{
  "uid": "training-01",
  "commonName": "Training User",
  "surname": "User",
  "email": "training-01@example.org",
  "phoneNumbers": ["+84 28 1111 2222", "+84 28 3333 4444"]
}
~~~

With **Spring LDAP**, one implementation approach is converting the data into a **DirContextAdapter** object and calling **LdapTemplate.bind(context)**. However, if unvalidated data is sent immediately, the server may reject it due to duplicate DNs, nonexistent parents, missing required attributes, incompatible object classes, disallowed ACLs, or schema-violating values.

**Validating data before creating an entry** is the step of verifying the input contract, identifier/DN, creation location, attribute set, and business policies that can be checked client-side. It catches invalid requests early, avoids unnecessary LDAP round trips, and returns clear feedback. Yet **pre-validation does not replace the LDAP server**, which still makes the final decision on schema, permissions, DN collisions, and concurrency state.

This lesson belongs to the **Binding and Creating Entries** chapter of the **Spring LDAP** module, linking knowledge of DNs, schemas, filters, searching, and entry operations using **LdapTemplate**, **LdapClient**, or ODM with TLS, authentication, pooling, error handling, and safe directory access testing.

**Lesson objectives:** you will learn how to validate data to create valid LDAP entries, distinguish validation from server permissions, construct safe DNs, design DTOs/Bean Validation, understand the limits of uniqueness pre-checks, implement Add operations, test, and handle critical errors.

### Binding to Create an Entry vs. Binding to Authenticate Are Not the Same

In Spring LDAP/JNDI, `LdapTemplate.bind(context)` is used to **create an entry**, equivalent to LDAP **Add**. The word "Bind" in the LDAP protocol also refers to **authenticating** an identity on a connection. Do not confuse these two actions:

| Task | API/concept | Effect |
| --- | --- | --- |
| Create entry | `LdapTemplate.bind(context)` | Sends LDAP Add for a new DN |
| Password authentication | LDAP Bind, `authenticate(...)` | Verifies identity and credentials |
| Modify entry | `modifyAttributes(...)` | Sends LDAP Modify |
| Change RDN or move | `rename(oldDn, newDn)` | Sends LDAP Modify DN |
| Delete entry | `unbind(dn)` | Sends LDAP Delete |

An entry with a valid UID, common name, and surname **does not automatically mean the account is authorized to log in**. Credential provisioning and password policies belong to a separate workflow; never write plaintext passwords into an entry just to make Add succeed.

## 2. What Conditions Must a Valid Entry Satisfy?

Consider a test directory structure:

~~~text
dc=example,dc=org
|
+-- ou=people                  <-- Existing OU
|   +-- uid=alice
|   +-- ou=engineering
|       +-- uid=bob
|
+-- ou=groups
|   +-- cn=developers
|
+-- ou=system
    +-- cn=directory-reader
    +-- cn=directory-editor
~~~

Data planned to be created:

~~~ldif
dn: uid=training-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: training-01
cn: Training User
sn: User
mail: training-01@example.org
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
~~~

Before calling Add, answer these questions:

| Check group | Question | Example |
| --- | --- | --- |
| Input contract | Required fields present, non-blank, valid type/length? | `uid`, `cn`, `sn` |
| Identifier | Does UID comply with policy? Is RDN consistent? | `uid=training-01` |
| Location | Does the parent OU exist and sit inside an allowed region? | `ou=people` |
| Schema | Are `objectClass`, `MUST`, `MAY`, and syntax valid? | `inetOrgPerson` |
| Multi-valued fields | Are value counts/distribution valid? | Two `telephoneNumber`s |
| Business rules | Need subtree-wide unique UID or only non-duplicate DN? | Employee ID |
| Access permissions | Does the service account have Add permission in the OU? | `directory-editor` |
| Concurrency | Could another request create a duplicate first? | LDAP result code 68 |

Some checks can run upfront in Java. Others must be evaluated by the **LDAP server** at the moment of Add.

### 2.1. Validation Responsibility Matrix

| Condition | Checked in Java | Final check by server |
| --- | --- | --- |
| Non-blank fields or API limits | Yes | May not enforce the same policy |
| Internal UID regex | Yes | Naming constraints may differ |
| Syntactically valid DN | Yes, with `LdapNameBuilder` | Yes |
| Parent DN exists | Can lookup as helper | **Yes at Add time** |
| DN does not exist yet | Can pre-lookup | **Yes at Add time** |
| Object class and MUST/MAY attributes | Yes per schema knowledge | **Yes** |
| SINGLE-VALUE attributes, format | Can pre-validate | **Yes** |
| Subtree-wide unique UID | Can search as helper | Not by default; requires server policy |
| Add permission of bind identity | Can predict | **Server-side ACL decides** |
| No concurrent conflicting creation | Cannot guarantee via lookup | Server Add resolves DN conflicts |

**Key takeaway:** even if all pre-checks PASS, you must still handle exceptions from `LdapTemplate.bind`. Never treat a validator as proof that every subsequent write will succeed.

## 3. Validating DNs and RDNs Before Creation

New DN in the example:

~~~text
uid=training-01,ou=people,dc=example,dc=org
|-------------| |--------| |---------------|
      RDN       Parent OU     Namespace suffix
~~~

Suppose `LdapContextSource` is configured with:

~~~text
base = dc=example,dc=org
~~~

The relative DN passed to `LdapTemplate` is typically:

~~~text
uid=training-01,ou=people
~~~

Do not repeat `dc=example,dc=org` in the relative DN if the base is already set on ContextSource.

### 3.1. Avoid Concatenating DNs from Input Strings

**Unsafe approach:**

~~~java
String unsafeDn = "uid=" + inputUid + ",ou=people";
~~~

A UID containing commas, plus signs, equals signs, or special DN characters can alter how the string is parsed.

**Use a structured DN builder:**

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", inputUid)
        .build();
~~~

`LdapNameBuilder` handles DN structure and RDN escaping. It **does not** replace business validation: a UID may be properly escaped yet still be rejected by organizational naming rules.

### 3.2. UID Rules Are Organization-Specific Policies

A reasonable policy example in a training system:

~~~regex
^[a-z][a-z0-9._-]{2,31}$
~~~

This rule allows 3–32 ASCII character UIDs, starting with a lowercase letter followed by lowercase letters, digits, dots, underscores, or hyphens. This is an **application example**, not a mandatory standard across all LDAP directories. Some systems allow Unicode, some use `cn` as the RDN, or require different character sets.

Do not automatically `trim()` or lowercase values unless the workflow explicitly specifies it. If normalization is applied, perform it consistently **before** constructing the DN, checking uniqueness, and setting attributes.

### 3.3. RDN and Attributes Must Be Consistent

With DN `uid=training-01,...`, the entry needs a `uid` attribute matching the RDN and server naming rules. Do not use one external field to construct the DN while writing a different UID value.

Some servers reject entries if the RDN value is absent or conflicts with declared attributes. Using the same UID variable when building both the DN and the attribute prevents application-level inconsistencies.

### 3.4. Target OU Must Be a Trusted Value

If an endpoint is only permitted to add users under `ou=people`, hardcode it or select the OU from an **application-side allowlist**. Never let clients pass an arbitrary `baseDn` string to place entries into other branches. Proper DN escaping does not mean that target location is authorized by business rules.

## 4. Checking objectClass and MUST/MAY in the Schema

Under common LDAP schemas, `inetOrgPerson` inherits:

~~~text
top
  |
person
  |
organizationalPerson
  |
inetOrgPerson
~~~

`person` requires `cn` and `sn`. `inetOrgPerson` typically permits `uid`, `mail`, and `telephoneNumber`. A server may use extended schemas or extra policies, so the running schema is the final source of truth.

| Attribute | Example value | Notes |
| --- | --- | --- |
| `objectClass` | top, person, organizationalPerson, inetOrgPerson | Multi-valued attribute; defines entry structure |
| `cn` | Training User | Required via `person` |
| `sn` | User | Required via `person` |
| `uid` | training-01 | Used for RDN and identifier per policy |
| `mail` | training-01@example.org | Typically optional per schema |
| `telephoneNumber` | Two phone numbers | Can hold multiple values |
| `description` | training | Optional, can hold multiple values |

**MUST/MAY differs from API rules.** A `MAY` attribute in the schema can still be required by business logic—for example, a system only creating profiles when a corporate email is supplied. In that case, the service must validate email, without claiming `mail` is a schema `MUST` for every `inetOrgPerson`.

### 4.1. Do Not Let Users Choose objectClass Freely

**Configure from trusted code:**

~~~java
entry.setAttributeValues("objectClass", new String[] {
        "top", "person", "organizationalPerson", "inetOrgPerson"
});
~~~

**Do not allow:**

~~~java
entry.setAttributeValues(
        "objectClass",
        clientProvidedObjectClasses
);
~~~

Letting clients pick arbitrary classes can break schema compliance or expose attributes/permissions unintended by the product. If multiple entry types exist, map an approved enum/type to a vetted set of object classes.

### 4.2. Do Not Confuse Multi-Valued with Comma-Separated Strings

**Wrong if intending two LDAP values:**

~~~java
entry.setAttributeValue("telephoneNumber",
        "+84 28 1111 2222, +84 28 3333 4444");
~~~

This is **a single String value**. For attributes allowing multiple values, use:

~~~java
entry.setAttributeValues("telephoneNumber", new String[] {
        "+84 28 1111 2222",
        "+84 28 3333 4444"
});
~~~

Check that the list contains no nulls, blank elements, overly long strings, policy-disallowed duplicates, or more items than permitted by the API. Do not treat the order of values in a multi-valued LDAP attribute as a guaranteed priority order.

### 4.3. Binary and Server-Managed Attributes

Some attributes hold `byte[]` (photos/certificates) rather than text. Operational attributes like `entryUUID`, `createTimestamp`, and `modifyTimestamp` are typically server-managed and should not be written arbitrarily during Add. Verify data types, sizes, and permissions against the exact schema.

### 4.4. The LDAP Server Remains the Schema Authority

A Java validator can mirror parts of the schema to give clear errors, but the schema on the LDAP server can change or vary across environments. When cross-checking the schema, consult administrative docs or schema discovery mechanisms (such as `subschemaSubentry`) with appropriate permissions. Never modify a production schema just to let an invalid request pass.

## 5. Bean Validation for Input Data

Java 17 record example with Jakarta Bean Validation, well suited for modern Spring Boot applications:

~~~java
import java.util.List;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
        @NotBlank
        @Pattern(regexp = "^[a-z][a-z0-9._-]{2,31}$")
        String uid,

        @NotBlank
        @Size(max = 128)
        String commonName,

        @NotBlank
        @Size(max = 128)
        String surname,

        @Email
        @Size(max = 254)
        String email,

        @Size(max = 4)
        List<@NotBlank String> phoneNumbers
) {}
~~~

What these annotations mean:

- `@NotBlank`: required field, not null/empty/whitespace-only.
- `@Pattern`: UID complies with an **illustrative policy**, not representative of every LDAP server.
- `@Size`: limits length or element count per API contract.
- `@Email`: provides basic format checking, **does not prove the email exists or can receive mail**; null is permitted when email is optional.
- `List<@NotBlank String>`: phone elements cannot be blank, though this does not prove phone numbers match a country-specific format.

**Annotations do not execute automatically** when a record is instantiated. The application must have a Bean Validation provider and call `Validator.validate(...)`, or configure method validation / `@Valid` properly in Spring MVC. On older Spring versions, the package may be `javax.validation` instead of `jakarta.validation`.

### 5.1. Cross-Field Rules

Some requirements need custom domain validation:

- Email is required for employee accounts yet optional for intern accounts.
- Duplicate `phoneNumbers` are disallowed; if E.164 format is needed, use a dedicated format validator.
- UIDs may need to be excluded from a reserved-keywords list.
- Which extended attributes are written depends on the approved account type.
- Every operation must be **authorized** for the caller, not merely backed by a valid DTO.

Avoid cramming every rule into an unreadable regex; separate out a validator class with its own tests.

### 5.2. Email and Optional Data

If email is optional, pick a consistent policy: use `null` to represent omitted values, or deliberately normalize blank strings to `null`. Never write an empty email string into LDAP expecting the server to treat it as "attribute absent".

For user-supplied inputs, validate values before writing. `DirContextAdapter.setAttributeValue` is not a validator for emails, phone numbers, permissions, or schemas.

## 6. Creating the Entry After DTO Validation

Standard processing diagram:

~~~text
HTTP / HR source
   |
   v
Check caller authn/authz
   |
   v
Bean Validation + domain validation
   |
   v
Select OU from config/allowlist
   |
   v
LdapNameBuilder builds relative DN
   |
   v
DirContextAdapter receives objectClass and attributes
   |
   v
LdapTemplate.bind(entry) --> LDAP Add
   |                            |
   |                            +-- schema/MUST/MAY
   |                            +-- parent + DN uniqueness
   |                            +-- ACL/naming policy
   |
   +-- Success: readback if needed
   +-- Failure: classify error, do not overwrite
~~~

### 6.1. Configuring ContextSource with Spring

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

~~~yaml
# application.yml: test LDAP; secrets from environment
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

These `app.ldap.*` properties are **application-defined**. Spring Boot also offers `spring.ldap.*` properties when using auto-configuration. Pick one consistent configuration style to avoid creating two `ContextSource` beans where it is unclear which one repositories use.

### 6.2. Using Validator Directly Before LDAP Add

~~~java
import java.util.List;
import java.util.Set;

import javax.naming.Name;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonProvisioningService {

    private final LdapTemplate ldapTemplate;
    private final Validator validator;

    public PersonProvisioningService(
            LdapTemplate ldapTemplate, Validator validator) {
        this.ldapTemplate = ldapTemplate;
        this.validator = validator;
    }

    public Name create(CreatePersonRequest request) {
        if (request == null) {
            throw new IllegalArgumentException(
                    "CreatePersonRequest is required");
        }

        Set<ConstraintViolation<CreatePersonRequest>> violations =
                validator.validate(request);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        if (request.email() != null
                && request.email().isBlank()) {
            throw new IllegalArgumentException(
                    "email must be null or non-blank");
        }

        List<String> phones = request.phoneNumbers() == null
                ? List.of()
                : request.phoneNumbers();

        if (Set.copyOf(phones).size() != phones.size()) {
            throw new IllegalArgumentException(
                    "duplicate phone numbers");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", request.uid())
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person",
                "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", request.uid());
        entry.setAttributeValue("cn", request.commonName());
        entry.setAttributeValue("sn", request.surname());

        if (request.email() != null) {
            entry.setAttributeValue("mail", request.email());
        }
        if (!phones.isEmpty()) {
            entry.setAttributeValues(
                    "telephoneNumber",
                    phones.toArray(String[]::new));
        }

        ldapTemplate.bind(entry);
        return dn;
    }
}
~~~

This illustrative code uses modern Java and requires a Bean Validation provider, Spring LDAP, and a schema-compatible test directory. `Validator.validate` runs before building the entry or opening an LDAP connection. Null elements inside the phone list are caught by the record's `@NotBlank` annotation when the provider supports container element constraints.

`Set.copyOf(phones)` checks duplicates using Java equality, **which does not mean it matches every LDAP server matching rule**. If standardized phone formatting is needed, add a dedicated policy. Returning the DN from the service does not mean the entry was created only in memory; **`ldapTemplate.bind(entry)` is what sends the LDAP Add**.

The application must still verify **caller permissions** and upstream identity data outside the service. Constructing a record and invoking a validator does not by itself constitute an authentication/authorization policy.

## 7. Checking the Parent OU Properly

An LDAP Add at:

~~~text
uid=training-01,ou=people,dc=example,dc=org
~~~

requires the parent entry `ou=people,dc=example,dc=org` to exist. LDAP Add **does not automatically create the parent OU** when adding a user.

If the OU is statically provisioned, it is not always necessary to look up the parent before every single Add. Doing so adds round trips without guaranteeing the parent still exists at Add time. However, checking it once during startup configuration/health checks helps catch wrong base DNs.

Example checking whether the parent entry is visible via lookup:

~~~java
import org.springframework.ldap.core.AttributesMapper;

Boolean parentVisible = ldapTemplate.lookup(
        "ou=people",
        (AttributesMapper<Boolean>) attrs -> Boolean.TRUE
);
~~~

The example assumes `ContextSource.base = dc=example,dc=org`. **Not seeing the parent does not always prove it does not exist**, because ACLs, bad credentials, or connection errors can obscure it. The server still checks parent existence and Add permissions at creation time.

Never automatically add logic to create missing OUs inside a user-creation endpoint without explicit requirements and administrative approval. OU structure, naming contexts, and ACLs belong to directory administration.

## 8. Duplicate DN and Duplicate UID Are Not the Same Constraint

### 8.1. A DN Is an Entry's Unique Location

If the following already exists:

~~~text
uid=training-01,ou=people,dc=example,dc=org
~~~

then adding another entry at **that exact DN** normally fails with LDAP result code **68 — entryAlreadyExists**. This is the principle of DN uniqueness within the same directory namespace.

### 8.2. A UID Can Be Duplicated Across Two Different OUs

~~~text
uid=alex,ou=engineering,ou=people,dc=example,dc=org
uid=alex,ou=sales,ou=people,dc=example,dc=org
~~~

These two entries have distinct DNs. If the product requires `uid` to be unique **across an entire subtree**, you need an enforced uniqueness policy or a reliable centralized identifier allocator/coordinator. LDAP DN uniqueness by itself **does not guarantee UID uniqueness across OUs**.

### 8.3. Searching Before Add Is a Helper Pre-Check, Not a Lock

A business check can use the query builder:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery existingUidQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid")
        .where("uid").is(request.uid());

boolean uidSeen = !ldapTemplate.search(
        existingUidQuery,
        (org.springframework.ldap.core.AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("uid").get())
).isEmpty();
~~~

The builder escapes **LDAP filter values**, which differs from escaping **DNs/RDNs**. Yet search is still subject to ACLs, base/scope, and replication. If the account cannot see an OU, a "UID not found" result does not prove the UID does not exist.

### 8.4. Race Condition Between Two Requests

~~~text
Request A                         Request B
    |                                 |
    +-- Search: UID not found         +-- Search: UID not found
    |                                 |
    +-- Add new DN                    |
    |                                 +-- Add same DN
    v                                 v
 Succeeded                      Server reports duplicate DN
~~~

No `lookup` or `search` call before Add eliminates this race condition. The server decides the outcome as it processes each Add. Therefore **always handle duplicate errors**, even when all pre-checks PASS.

### 8.5. Do Not Automatically Fall Back from Failed Add to Modify

If Add returns a conflict, do not automatically switch to `modifyAttributes(...)` to overwrite the old entry. That entry may have been created by another user or request. A creation API should return a conflict or follow a **predefined idempotency policy** capable of verifying the exact owner and entry state.

Pre-validation helps deliver early error messages; it must never be used as an excuse to skip conflict handling from the LDAP server.

## 9. Security and Access Permissions Before Creation

### 9.1. A Valid Request Payload Does Not Mean the Caller Is Permitted to Add

A user-creation endpoint must verify the identity and **authorization of the caller** at the application layer. Valid JSON does not mean that caller is allowed to provision accounts.

The service bind account must also follow the principle of least privilege:

| Identity | Task | Permissions to restrict |
| --- | --- | --- |
| Reader | Search/lookup | No Add/Delete/schema modification |
| Directory editor/provisioner | Add entries in approved OUs | No directory-wide admin rights |
| Admin | Manage schema/ACL and directory structure | Never use as default API credential |

`ContextSource.getReadWriteContext()` **does not grant write permissions on its own**. The LDAP server relies on the bind identity and ACLs to allow or deny Add.

### 9.2. TLS and Secrets

- **LDAPS** uses TLS from the start; verify the certificate chain and hostname.
- With `ldap://` and **StartTLS**, actually upgrade to TLS **before** sending simple-bind passwords and sensitive data; an `ldap://` URL does not enable StartTLS automatically.
- Never disable certificate verification just to "make the test environment work".
- Source service passwords from a secret manager or protected environment variables; never hardcode or log them.
- DNs and attributes can contain personal data; log only permitted fields and minimize diagnostic details.

### 9.3. Attribute Allowlist When Building the Adapter

**Do not accept arbitrary attribute maps from clients:**

~~~java
// Risky if attribute name comes from uncontrolled input:
entry.setAttributeValue(clientAttributeName, clientValue);
~~~

A client could try writing sensitive attributes or ones disallowed by the schema. **Map each approved field explicitly** such as `uid`, `cn`, `sn`, `mail`, and `telephoneNumber` according to the DTO and business permissions.

Validating attribute names is more than escaping: **attribute names must belong to an allowlist**, and values must conform to expected formats/types/counts.


## 10. Classifying LDAP Errors: Validators Do Not Replace Server Responses

Even when the DTO and adapter are valid client-side, the server can still reject LDAP Add. Common codes include:

| LDAP result | Common name | Root cause to investigate |
| --- | --- | --- |
| **68** | `entryAlreadyExists` | DN already has an entry |
| **32** | `noSuchObject` | Parent/base DN does not exist or is invisible |
| **34** | `invalidDNSyntax` | DN has invalid syntax |
| **65** | `objectClassViolation` | Missing MUST attribute, wrong object class, or disallowed attribute |
| **17** | `undefinedAttributeType` | Attribute type not in schema |
| **21** | `invalidAttributeSyntax` | Value does not match attribute type syntax |
| **19** | `constraintViolation` | Violates SINGLE-VALUE or other constraint |
| **50** | `insufficientAccessRights` | Service account not permitted to create entry in OU |
| **53** | `unwillingToPerform` | Server refuses per policy |
| Connection/TLS/bind error | Provider-dependent | Misconfigured endpoint, truststore, credentials, or network |

Codes and diagnostics can vary across LDAP products and data-hiding policies. Spring LDAP translates many JNDI exceptions into the framework's exception hierarchy; applications should classify errors **by error semantics**, never relying solely on a single message string.

### 10.1. Bad Input, Conflicts, ACLs, and Infrastructure Errors

API response groups can be separated as follows:

- **Validation error:** UID, name, or phone violates the contract. Return the list of fields to fix; no need to send LDAP Add.
- **Conflict:** DN exists or business identifier rules are violated. Never overwrite an entry whose owner is unclear.
- **Schema/permission error:** inspect object class config, attributes, and bind identity; never self-escalate permissions.
- **TLS/bind/timeout error:** reflects connection/infrastructure failure; never report "user not found".

Mapping to HTTP 400, 409, 503, or other codes depends on API design. The key principle is **never collapsing everything into one generic validation error** and never exposing raw LDAP diagnostics containing sensitive DNs/attributes in public APIs.

### 10.2. A Lost Response Does Not Prove Add Failed

~~~text
Client                             LDAP server
   |                                   |
   +----------- Add(entry) ----------->|
   |                                   +-- May have been created successfully
   X <--------- Response --------------|
 Connection drops before client receives
~~~

If the connection drops after sending the request, the client **cannot know for sure** whether the server created the entry. Before retrying, **re-query the DN** using an authorized identity and verify contents, ownership policy, and any stored request identifier.

Blindly retrying can trigger duplicate errors; receiving code 68 on a retry does not prove the first attempt failed. Design an explicit idempotent workflow instead of guessing.

### 10.3. LDAP Add Does Not Create a Cross-System Transaction

Creating an LDAP entry, adding the user to a group, inserting a SQL record, and sending a welcome email are **multiple separate operations**. If step two fails, Spring LDAP does not automatically roll back step one or other side effects.

For a multi-step provisioning flow, explicitly design ordering, intermediate states, retries, compensation, and monitoring. Never treat pre-validation as a guarantee that all steps will succeed together.

## 11. Cross-Checking Validation with LDIF and ldapadd

One way to verify schema assumptions is using a **test LDAP directory**, preparing an LDIF file, and sending Add with LDAP tools.

### 11.1. Illustrative Valid Entry

~~~ldif
dn: uid=training-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: training-01
cn: Training User
sn: User
mail: training-01@example.org
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
~~~

Save as `training-01.ldif` and run **once** if Spring has not created the DN yet:

~~~bash
ldapadd -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -f training-01.ldif
~~~

`-H` points to the LDAPS endpoint, `-D` is the bind DN, `-W` prompts for the password interactively, and `-f` points to the LDIF file. Never leave passwords in shell history or commit secret files.

### 11.2. Illustrative Schema-Invalid Entry

If you omit the `sn` attribute required by `person`:

~~~ldif
dn: uid=bad-example,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bad-example
cn: Bad Example
~~~

a schema-enforcing LDAP server will reject the Add because a `MUST` attribute is missing. Use only dummy test DNs in a test environment; never trigger errors against real accounts.

Another case: the DN is `uid=training-01,...` yet the `uid` attribute is set to `different`; this is a naming-consistency violation that an application validator should block before sending.

### 11.3. Checking Results with ldapsearch

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=training-01,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" \
  dn objectClass uid cn sn mail telephoneNumber
~~~

This is a **base search** for the exact entry at the target DN. If using `ContextSource.base = dc=example,dc=org`, Java passes relative DN `uid=training-01,ou=people`, whereas `ldapsearch -b` takes the full DN. Do not mix up the two representations.

If `mail` is missing even though Add succeeded, inspect ACLs and returned attributes. Not seeing an attribute **does not automatically prove** it does not exist on the server.

## 12. Reading Back State with LdapTemplate

After calling `bind`, the service can look up the entry to verify specific attributes:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

String createdUid = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attrs -> {
            Attribute uid = attrs.get("uid");
            return uid == null ? null : String.valueOf(uid.get());
        }
);
~~~

Here `dn` is the relative DN used for Add; `ldapTemplate` is the configured bean. Once the UID attribute is read, compare it with the request and constructed DN.

For multi-valued attributes such as `telephoneNumber` or `objectClass`, read all values via `Attribute.getAll()`, close `NamingEnumeration` properly, and compare **value sets** rather than relying on order.

### 12.1. When Should You Read Back?

Readback is helpful when:

- Verifying values normalized, populated, or transformed by the server.
- Handling network failures where it is unclear whether the request was applied.
- Confirming the state of a provisioning batch or workflow.
- Testing schemas, ACLs, or multi-valued attributes.

However, a failed lookup may stem from restricted read permissions or infrastructure issues; do not assume Add failed and delete or resend another request without investigating the cause.

## 13. Unit Testing Input Validation Rules

Unit tests catch errors quickly without opening an LDAP connection. Focus on UID policies, required attributes, lengths, multi-valued lists, and DN construction.

### 13.1. Testing Jakarta Bean Validation

~~~java
import java.util.List;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CreatePersonRequestTest {

    private final Validator validator =
            Validation.buildDefaultValidatorFactory()
                    .getValidator();

    @Test
    void invalidUidAndMissingSurnameAreRejected() {
        CreatePersonRequest request = new CreatePersonRequest(
                "bad,uid",
                "Training User",
                "",
                "training@example.org",
                List.of("+84 28 1111 2222")
        );

        Set<ConstraintViolation<CreatePersonRequest>> violations =
                validator.validate(request);

        assertTrue(violations.stream().anyMatch(v ->
                v.getPropertyPath().toString().equals("uid")));

        assertTrue(violations.stream().anyMatch(v ->
                v.getPropertyPath().toString().equals("surname")));
    }
}
~~~

This is illustrative code for JUnit 5/Bean Validation with an appropriate provider, requiring **no** LDAP server. Also add tests for null values, overly long UIDs, invalid emails, oversized phone lists, and blank phone elements.

### 13.2. Testing That the Adapter Is Built Properly

~~~java
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class EntryConstructionTest {

    @Test
    void rdnAndAttributesAreConsistent() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-01")
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person",
                "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", "training-01");
        entry.setAttributeValue("cn", "Training User");
        entry.setAttributeValue("sn", "User");

        assertEquals("training-01",
                entry.getStringAttribute("uid"));
        assertEquals("Training User",
                entry.getStringAttribute("cn"));
        assertEquals(4,
                entry.getStringAttributes("objectClass").length);
    }
}
~~~

This test only inspects Java objects: it **cannot verify** that the LDAP server accepts the DN, schema, ACLs, or TLS. Separating client and server test cases makes quality reporting more accurate.

### 13.3. Proving Invalid Data Does Not Send Add

When testing the service, use a mocked `LdapTemplate` and validator or matching fixture to verify:

- With a policy-violating UID, the service rejects before calling `bind`.
- With blank commonName/surname, `bind` is never called either.
- With duplicate `phoneNumbers`, domain logic rejects before Add.
- With valid input, the adapter is populated from an attribute allowlist.

A mock only proves the expected Java interactions, not that the server will permit entry creation. That is the purpose of the integration tests that follow.

## 14. Integration Testing with a Test Directory

A test LDAP server with schema/ACLs matching the target environment is essential because the JNDI provider and server determine the actual rules.

### 14.1. Test Matrix

| Test case | Precondition | Outcome to observe |
| --- | --- | --- |
| Add valid user | Parent exists, new DN, editor has ACL | Creation succeeds, lookup matches |
| DTO missing `uid` | Null/blank | Validation rejects before LDAP |
| UID with comma violating policy | `bad,uid` | Java validator rejects |
| Missing `sn` in test LDIF | `person` needs `sn` | Server schema rejects |
| Duplicate DN | Entry already exists | LDAP code 68/conflict |
| Duplicate UID across two OUs | Different DNs | Blocked only if matching uniqueness policy exists |
| Parent OU does not exist | `ou=missing` | LDAP Add fails |
| Invalid ObjectClass | Missing class or disallowed class | Server rejects |
| Undefined attribute | Field name not in schema | Server rejects |
| SINGLE-VALUE attribute with two values | Schema violation | Server rejects |
| Reader attempts Add | Bind DN lacks write ACL | LDAP rejects; entry does not appear |
| Two concurrent Add requests | Same DN | Conflict handled; no overwrite |
| Invalid TLS certificate | Invalid truststore or hostname | Connection fails securely |
| Network loss after sending Add | Test simulates lost response | Must read back before retrying |
| Two `phoneNumbers` | Schema allows multi-valued | Both values read back, order-independent |

Exact error codes depend on the LDAP server. Tests should compare the **actual final state** of entries rather than just catching any arbitrary exception.

### 14.2. JUnit Integration Test Skeleton

Suppose the project has an `LdapTemplate` pointing to a **test** LDAP server, parent `ou=people` exists, and the fixture grants Add permissions:

~~~java
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CreateEntryIntegrationTest {
    private final LdapTemplate template;

    // Spring Test/fixture must supply this template.
    CreateEntryIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void createsAndReadsTrainingEntry() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-integration-01")
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person",
                "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", "training-integration-01");
        entry.setAttributeValue("cn", "Integration User");
        entry.setAttributeValue("sn", "User");

        template.bind(entry);

        String value = template.lookup(
                dn,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get())
        );

        assertEquals("training-integration-01", value);
    }
}
~~~

This is an **illustrative skeleton**: you need Spring Test/LDAP server configuration, template injection, test data creation, and cleanup. Use a dedicated test DN per case, avoid running two tests with the same DN concurrently, and **delete only entries created by the test itself** after confirming ownership. Never apply test deletion logic to a production directory.

## 15. Production Deployment and Monitoring Process

Before enabling entry creation, operations teams should finalize these decisions:

1. **DN structure:** which OUs are used, which attribute serves as RDN, and which UID normalization rules are allowed.
2. **Schema contract:** object classes, MUST/MAY, supported attribute set, multi-value limits, and data formats.
3. **Business contract:** required fields, input limits, uniqueness, ownership, and conflict behavior.
4. **Authorization:** caller identity and bind account having Add permissions on the exact branch.
5. **TLS/secrets:** trusted certificates, verified hostnames, and passwords from a secure source.
6. **Timeouts/pooling:** appropriate connect/read timeouts; pooling must never mix bind identities or TLS states.
7. **Errors and retries:** distinguish validation, schema, ACL, duplicate, infrastructure failure, and post-send uncertain state.
8. **Auditing:** correlation ID, operation type, result code, and DN scrubbed of sensitive data.
9. **Testing:** test directory, restricted ACLs, concurrency, timeouts, and cleanup.

A health check only needs a lightweight, appropriate LDAP read operation. **Never create a real entry on every health check**, as it pollutes the directory and wastes resources.

### 15.1. Pooling Does Not Replace Validation

Pooling can reduce connection setup overhead, but **does not validate schemas, UIDs, ACLs, or duplicates**. When using multiple bind identities or StartTLS, verify compatibility and how contexts are returned. With `LdapTemplate`, the framework manages context lifecycles for standard operations; when acquiring a `DirContext` directly, callers must close it properly.

### 15.2. Controlling Personal Data in Logs

Never log full request JSON if it contains personal data, credentials, or sensitive extended fields. For validation errors, return only safe field names and reasons to the caller. For LDAP errors, use error codes, operation types, and correlation IDs for investigation while limiting exposure of raw DNs and diagnostics.

## 16. Practical Exercise and Self-Assessment

**Scenario:** create account `training-01` under `ou=people`, schema `inetOrgPerson`, optional email, and up to three phone numbers.

### 16.1. Step-by-Step Practice

1. Prepare a test LDAP directory, an existing parent OU, and an editor identity permitted to Add only within this OU.
2. Configure `LdapContextSource` with certificate-verified LDAPS, base DN, and credentials from a secure source.
3. Write a DTO using Bean Validation for UID, commonName, surname, email, and phoneNumbers.
4. Identify which rules belong to the API contract and which are schema MUST/MAY requirements.
5. Use `LdapNameBuilder` to construct the relative DN; explain why you must not concatenate the DN directly from the UID.
6. Use `DirContextAdapter` to attach fixed object classes, UID, cn, sn, and validated optional attributes.
7. Call `LdapTemplate.bind(entry)` once; look up and compare values after creation.
8. Test blank UID, overly long UID, UID with comma, and two duplicate phone numbers; confirm no Add is sent for invalid data.
9. Try Adding the same DN a second time; verify conflict handling and that the existing entry is not overwritten.
10. Create two entries with the same UID in different OUs to evaluate uniqueness per policy.
11. Test missing `sn` in LDIF, nonexistent parent DN, and a read-only identity lacking permissions; classify each error.
12. Send two concurrent Add requests, confirming pre-checks do not replace server duplicate checking.
13. Simulate a lost response after sending Add in a test; read back state before retrying.
14. Clean up only data created by this exercise and verify logs contain no secrets.

### 16.2. Self-Check Questions

1. Why is passing Bean Validation still insufficient to guarantee LDAP Add will succeed?
2. How does `LdapTemplate.bind(context)` differ from an LDAP Bind authentication?
3. With ContextSource base `dc=example,dc=org`, which relative DN creates a user under `ou=people`?
4. Why cannot `LdapNameBuilder` replace UID validation?
5. Which attributes are `MUST` for `person` in the `inetOrgPerson` inheritance chain?
6. Why can `mail` be optional in the schema yet required by business logic?
7. Is a single string containing two comma-separated phone numbers equivalent to two LDAP attribute values?
8. Why shouldn't an application let clients choose `objectClass` or OU freely?
9. What is the difference between a duplicate DN and a duplicate UID across two OUs?
10. Why cannot searching before Add prevent race conditions?
11. When Add times out after sending, why must you read back the entry before retrying?
12. Why do adapter unit tests not prove server schemas/ACLs work properly?
13. If the parent OU does not exist, does Add create the OU automatically?
14. Why must you not automatically convert duplicate errors into a Modify that overwrites an existing entry?
15. How do TLS, bind identity, and logging affect the safety of creation operations?

## 17. Summary

**Validating data before creating an entry** in Spring LDAP is an end-to-end process spanning **caller authorization, DTO validation, safe DN/RDN construction, schema-valid objectClass/attributes, and sending LDAP Add via `LdapTemplate.bind(DirContextAdapter)`**. The client catches bad inputs early, yet the **LDAP server remains the final arbiter** of parent existence, duplicate DNs, schemas, ACLs, and concurrency state. Never treat uniqueness pre-checks as transactions, never let clients pick arbitrary OUs/objectClasses, never overwrite entries on conflict, and never retry blindly after a lost response. Combining least-privilege permissions, verified LDAPS/StartTLS, clear data policies, monitoring, and integration tests makes LDAP entry creation accurate, secure, and maintainable.
