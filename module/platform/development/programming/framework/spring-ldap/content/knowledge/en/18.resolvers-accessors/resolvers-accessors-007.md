# Restricting Read or Write Access of an Accessor

## Lesson Objectives

In a **SPRING_LDAP** application, data from LDAP is typically read through `LdapTemplate`/`LdapClient` and then mapped into Java objects for expressions, mappers, forms, or APIs to consume. An **accessor** can decide which parts of an object are allowed to be **read** and which parts are allowed to be **written**. If permissions are too broad, an expression or binding step could expose internal information or modify fields outside the contract. Conversely, if everything is blocked, the application can no longer perform valid updates.

This lesson belongs to the **Resolvers and Accessors** chapter and focuses on **restricting read/write access of an accessor** in a Spring application working with an LDAP directory. It connects the following components:

- `PropertyAccessor` in **Spring Expression Language (SpEL)**: the `canRead()`, `read()`, `canWrite()`, and `write()` methods govern property access **within an evaluation context**.
- `SimpleEvaluationContext`: a context choice for application-trusted expressions, offering read-only or read/write property support and custom accessors.
- `DirContextOperations`/`DirContextAdapter`: methods that read/modify attributes **inside an LDAP context object**.
- `AttributesMapper`, `ContextMapper`, and LDAP ODM: how LDAP data is mapped into Java objects; ODM's `@Attribute(readonly=true)` specifies that a mapped field must not be persisted back.
- **LDAP ACLs**, application authorization, and connections via `ContextSource`: the **actual security boundary** for operations against the directory server.

**Scope to remember:** `PropertyAccessor` belongs to **Spring Framework Expression**, not an interface in `org.springframework.ldap`. “Resolver/accessor” in this lesson refers to the layer supporting data and expression access around Spring LDAP; **no default LDAP ACL is ever created simply by registering a custom accessor**. What an accessor can return and what LDAP permissions exist on the server must be protected **independently**.

After this lesson, learners will be able to:

1. Distinguish **reading a Java property**, **reading an LDAP attribute**, **writing to a Java object**, and **writing to LDAP via Modify**.
2. Implement a `PropertyAccessor` that reads only allowlisted properties and disallows writes.
3. Design an accessor that permits writing only specific fields into an **update draft**, without writing directly to LDAP.
4. Choose `SimpleEvaluationContext` and understand SpEL's safety limits, especially regarding user-supplied expressions.
5. Distinguish `@Attribute(readonly=true)` in ODM from `canWrite()==false` and from LDAP server **ACLs**.
6. Connect rules across HTTP authorization, projection, mappers, accessors, LDAP schemas/ACLs, TLS, and error handling.
7. Write unit tests and integration tests verifying both allowed and rejected behaviors.

## 1. One LDAP Profile, Multiple Kinds of “Permissions”

Suppose a test directory contains the entry:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 5555 0101
description: Engineering department employee
```

The application has two hypothetical roles:

- **Employee** may only view the name and work email of people within their granted scope.
- **Profile Manager** may additionally view phone numbers and update `description` on specific entries assigned to them.

Those requirements involve at least **four defense layers**:

| Layer | Question to Answer | Example |
| --- | --- | --- |
| HTTP/Application authorization | Which **entries** and **fields** is the caller allowed to view/edit? | A manager may only edit descriptions of employees in their unit |
| LDAP bind identity and server ACLs | Which **DNs/attributes** can the connection account read/write? | `svc-reader` only reads `cn,mail` |
| Query/projection and mapper | Which attributes are actually requested and placed into Java objects? | Search only requests `uid,cn,mail` |
| Java property accessor | Which **Java properties** may an expression read/write? | Can read `displayName`, but cannot access raw LDAP objects |

**One layer allowing access does not imply other layers allow it.** If `canRead("email")==true`, that only means the custom accessor supports reading a property on the target object; it does **not prove** the caller is allowed to read email in LDAP. Likewise, if server ACLs allow a service account to edit email, that does **not allow** every user to call an email-editing API.

```mermaid
flowchart TD
    A["HTTP caller"] --> B["Application AuthN + AuthZ"]
    B --> C["Directory query with base/scope/filter/attributes"]
    C --> D["ContextSource + LDAP identity + TLS"]
    D --> E["LDAP server checks ACLs and schema"]
    E --> F["Mapper -> field-restricted DTO"]
    F --> G["EvaluationContext + PropertyAccessor"]
    G --> H["Read/write only allowed DTO/draft properties"]
    H --> I["Write service re-verifies policy"]
    I --> J["LdapTemplate.modifyAttributes or LdapClient modify"]
    J --> E
```

## 2. What Is Spring Expression's PropertyAccessor?

The `org.springframework.expression.PropertyAccessor` interface enables SpEL to resolve **property** access on objects. Core contract:

| Method | Answers | Meaning |
| --- | --- | --- |
| `getSpecificTargetClasses()` | Which target types does the accessor prioritize? | Can restrict to objects of a specific class |
| `canRead(context, target, name)` | Is reading this property supported? | Should return `false` for fields outside the allowlist |
| `read(context, target, name)` | Reads a valid value | Returns `TypedValue` or throws `AccessException` |
| `canWrite(context, target, name)` | Is writing this property supported? | `false` when read-only or when the field is not editable |
| `write(context, target, name, newValue)` | Applies an allowed write | Modifies only the **target Java object** if designed to do so |

Some Spring Framework versions inherit `getSpecificTargetClasses()` from `TargetedAccessor`, yet it remains part of the accessor contract. SpEL can consult multiple accessors/resolvers in priority order. If one accessor returns `false` while the evaluation context still registers **another accessor with broader read/write capabilities**, access may still succeed via that other accessor.

Therefore, **writing a restrictive accessor is not enough**: you must control **every accessor/resolver** present in the `EvaluationContext`.

### 2.1. Accessors Do Not Automatically Check LDAP ACLs

`canRead()` and `canWrite()` are methods that **your application implements**. By default they do not call the LDAP server, check `ContextSource`, or generate LDAP Modify requests. An accessor might simply return:

```java
@Override
public boolean canWrite(
        EvaluationContext context, Object target, String name) {
    return false;
}
```

That blocks **the write path through this accessor**, yet other Java code can still call setters, other repositories can still run `ldapTemplate.modifyAttributes()`, and the LDAP server still enforces its own ACLs. Never treat a “read-only” accessor as “guaranteeing this account only has read-only LDAP permissions.”

### 2.2. Getters Are Not Necessarily Harmless

A zero-argument method returning a value can be recognized by an expression engine as a getter/property accessor. However, getter-like syntax **does not guarantee freedom from side effects**. For example, a method named like a read operation might perform network calls or mutate state.

For that reason, create DTOs containing only permitted data and **never pass** `DirContextOperations`, repositories, files, connections, command-executing services, or entities with dangerous methods as the SpEL root object. Even a **read-only** context does not prove that every reachable getter is safe.

## 3. Designing a Small DTO Before Applying an Accessor

Instead of letting SpEL inspect the entire `DirContextAdapter` of an entry, the repository layer can create only:

```java
// Java 17+: immutable view for the directory screen.
public record DirectoryPersonCard(
        String uid,
        String displayName,
        String email
) {}
```

The repository can construct the DTO using `AttributesMapper` or `ContextMapper`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import java.util.List;

public List<DirectoryPersonCard> findCards(LdapTemplate ldapTemplate) {
    LdapQuery request = query()
            .base("ou=People")
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson");

    return ldapTemplate.search(request, attrs ->
            new DirectoryPersonCard(
                    (String) attrs.get("uid").get(),
                    (String) attrs.get("cn").get(),
                    attrs.get("mail") == null
                            ? null : (String) attrs.get("mail").get()));
}
```

This is an **illustrative** mapping assuming `uid` and `cn` are actually returned and typed as `String`. In a real system, validate nulls/schema/ACLs and do not treat a missing field as proof an entry does not exist. For data where users are not permitted to view `mail`, the policy layer should produce a different DTO or avoid requesting `mail` from LDAP in the first place.

**Important:** A narrow DTO limits the **Java surface**, but the DTO alone **does not reduce data transferred from the server** if the query still requests every attribute. Restrict fields **directly in the LDAP search projection**, then control DTO output in the service.

## 4. Read-Only Accessor with a Property Allowlist

Suppose a **developer-configured** expression is only permitted to read `uid` and `displayName` on `DirectoryPersonCard`. Email, even though present on the DTO, must not be accessible through **this expression path**.

### 4.1. Implementing PropertyAccessor

```java
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.PropertyAccessor;
import org.springframework.expression.TypedValue;

public final class PublicPersonPropertyAccessor
        implements PropertyAccessor {

    @Override
    public Class<?>[] getSpecificTargetClasses() {
        return new Class<?>[] {DirectoryPersonCard.class};
    }

    @Override
    public boolean canRead(
            EvaluationContext context, Object target, String name) {
        if (!(target instanceof DirectoryPersonCard)) {
            return false;
        }
        return "uid".equals(name) || "displayName".equals(name);
    }

    @Override
    public TypedValue read(
            EvaluationContext context, Object target, String name)
            throws AccessException {
        if (!canRead(context, target, name)) {
            throw new AccessException("Property is not readable");
        }
        DirectoryPersonCard person = (DirectoryPersonCard) target;
        Object value = switch (name) {
            case "uid" -> person.uid();
            case "displayName" -> person.displayName();
            default -> throw new AccessException("Property is not readable");
        };
        return new TypedValue(value);
    }

    @Override
    public boolean canWrite(
            EvaluationContext context, Object target, String name) {
        return false;
    }

    @Override
    public void write(
            EvaluationContext context, Object target, String name,
            Object newValue) throws AccessException {
        throw new AccessException("Read-only property accessor");
    }
}
```

Here:

1. `getSpecificTargetClasses()` restricts the target types handled by the accessor.
2. `canRead()` checks **both target type and property name**. Never return `true` for arbitrary names and attempt to read dynamically.
3. `read()` **re-validates** the contract. Do not assume every caller has already called `canRead()`.
4. `canWrite()` is always `false`; `write()` explicitly rejects writes without modifying the Java object.
5. Methods hold no LDAP context, perform no searches, store no mutable state, and log no sensitive values.

**Not an LDAP security rule:** If the application uses another broader accessor on the same object, or directly calls `person.email()`, the value can still be read outside this restricted path. Accessor limits must go hand-in-hand with DTO design, evaluation context setup, and authorization.

### 4.2. Registering on the Right Evaluation Context

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

DirectoryPersonCard card = new DirectoryPersonCard(
        "lan", "Lan Nguyen", "lan@example.org");

// Register only the accessor that explicitly restricts fields.
SimpleEvaluationContext eval =
        SimpleEvaluationContext.forPropertyAccessors(
                new PublicPersonPropertyAccessor()).build();

ExpressionParser parser = new SpelExpressionParser();

// Expression is a developer-controlled constant, NOT taken from HTTP.
String shownName = parser.parseExpression("displayName")
        .getValue(eval, card, String.class);
```

The result `shownName` is `"Lan Nguyen"`. The `email` property is not exposed by this custom accessor, and the constructed context intentionally omits any broader fallback accessor.

If a developer swaps `SimpleEvaluationContext` for `StandardEvaluationContext` or adds a general-purpose `ReflectivePropertyAccessor`, other properties become accessible again. Therefore, inspect **the entire context configuration**, not just a single accessor class in isolation.

### 4.3. A Read-Only Context Does Not Make Untrusted Expressions Safe

Spring Framework recommends **never evaluating untrusted SpEL expressions**. `SimpleEvaluationContext` restricts part of the grammar; it is **not a complete security sandbox**. Even a “read” accessor can invoke side-effecting methods if an object exposed to the expression contains getter-shaped methods that perform actions.

**Never do this:**

```java
// Unsafe: raw expression supplied by a user/HTTP.
String rawExpression = request.getParameter("expression");
Object result = new SpelExpressionParser()
        .parseExpression(rawExpression)
        .getValue(standardEvaluationContext, rootObject);
```

A better design is accepting an **allowlisted field name** such as `"displayName"` and using an explicit getter/mapper, **without treating that field name as a free-form expression**. For developer-authored SpEL, inspect the expression source, root object, property/method accessors, type conversions, bean resolvers, variables, and traversal into nested child objects.

### 4.4. When a Custom Accessor Is Unnecessary

If you only need standard binding onto **application-controlled DTOs/JavaBeans**, Spring provides:

```java
SimpleEvaluationContext readOnly =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

SimpleEvaluationContext readWrite =
        SimpleEvaluationContext.forReadWriteDataBinding().build();
```

`forReadOnlyDataBinding()` restricts **writing properties via this context**; `forReadWriteDataBinding()` allows reads/writes according to the target's data-binding capabilities. If you must **hide specific fields**, do not assume the built-in read-only mode blocks fields you do not want exposed: use a **narrow DTO**, a proper custom accessor, or an explicit binding/allowlist mechanism.

For untrusted objects, even `forReadOnlyDataBinding()` does not guarantee getters are side-effect-free. Avoid exposing services, connections, `DirContextOperations`, or aggregates with dangerous methods into an evaluation context.

## 5. Restricting Writes: Edit Only a Draft, Never Write Directly to LDAP

Our hypothetical business rule allows profile managers to edit only `description`. To model this policy, use a **draft object** receiving validated fields; do not grant arbitrary access to `DirContextAdapter` or `LdapTemplate`.

```java
public final class ProfileDraft {
    private String description;

    public ProfileDraft(String description) {
        this.description = description;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

An accessor with a single-field **read/write allowlist**:

```java
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.PropertyAccessor;
import org.springframework.expression.TypedValue;

public final class DescriptionDraftAccessor
        implements PropertyAccessor {

    @Override
    public Class<?>[] getSpecificTargetClasses() {
        return new Class<?>[] {ProfileDraft.class};
    }

    @Override
    public boolean canRead(EvaluationContext c, Object target, String name) {
        return target instanceof ProfileDraft
                && "description".equals(name);
    }

    @Override
    public TypedValue read(
            EvaluationContext c, Object target, String name)
            throws AccessException {
        if (!canRead(c, target, name)) {
            throw new AccessException("Not readable");
        }
        return new TypedValue(
                ((ProfileDraft) target).getDescription());
    }

    @Override
    public boolean canWrite(
            EvaluationContext c, Object target, String name) {
        return target instanceof ProfileDraft
                && "description".equals(name);
    }

    @Override
    public void write(
            EvaluationContext c, Object target, String name,
            Object newValue) throws AccessException {
        if (!canWrite(c, target, name)) {
            throw new AccessException("Not writable");
        }
        if (!(newValue instanceof String value)
                || value.isBlank() || value.length() > 256) {
            throw new AccessException("Invalid description value");
        }
        ((ProfileDraft) target).setDescription(value);
    }
}
```

Usage example (expression remains developer-controlled):

```java
var ctx = SimpleEvaluationContext.forPropertyAccessors(
        new DescriptionDraftAccessor()).build();
var parser = new SpelExpressionParser();

ProfileDraft draft = new ProfileDraft("Old description");
parser.parseExpression("description")
        .setValue(ctx, draft, "New description");

// Only draft.description changed in Java.
// No LDAP Modify yet, no proof of entry-modification permission.
```

**Why use a draft?** The accessor only governs operations **in application memory**. When actually persisting changes, the service must:

- Authenticate the actor and **verify entry/field write permissions** per business rules.
- Resolve the DN from a trusted identifier and validate the permitted base/OU.
- Validate `description` schema constraints, length, and business rules.
- Send the exact `ModificationItem` to LDAP via `LdapTemplate`/`LdapClient`, letting **LDAP server ACLs** enforce the final check.
- Inspect the result, handle timeouts, and reconcile if uncertain whether the server applied the write.

**Do not return** `canWrite()==true` merely because a Java object has a setter. That condition says nothing about whether the caller is permitted to modify the profile. Even with a restricted accessor, the service must check authorization **at write time**; permissions may have changed between draft creation and commit.

## 6. The LDAP Write Path Has Its Own Permissions

Once a valid draft exists, a dedicated service performs the update. `DirContextAdapter` provides LDAP accessors such as `getStringAttribute()`, `setAttributeValue()`, and `getModificationItems()`, yet these are **not an LDAP ACL checker** either.

Example of updating `description` (using application abstractions):

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

interface PersonDnResolver {
    // Must return the exact relative DN of an entry within the allowed scope.
    Name resolveByStablePersonId(String personId);
}

interface PersonFieldPolicy {
    void requireCanWrite(
            String authenticatedActorId, String personId, String field);
}

final class DescriptionUpdateService {
    private final LdapTemplate ldap;
    private final PersonDnResolver resolver;
    private final PersonFieldPolicy policy;

    DescriptionUpdateService(
            LdapTemplate ldap, PersonDnResolver resolver,
            PersonFieldPolicy policy) {
        this.ldap = ldap;
        this.resolver = resolver;
        this.policy = policy;
    }

    void updateDescription(
            String actorId, String personId, ProfileDraft draft) {
        if (draft == null
                || draft.getDescription() == null
                || draft.getDescription().isBlank()
                || draft.getDescription().length() > 256) {
            throw new IllegalArgumentException("Invalid description");
        }

        policy.requireCanWrite(actorId, personId, "description");
        Name dn = resolver.resolveByStablePersonId(personId);

        // LDAP lookup then modify only the allowed attribute.
        DirContextOperations ctx = ldap.lookupContext(dn);
        ctx.setAttributeValue(
                "description", draft.getDescription());
        ldap.modifyAttributes(ctx);
    }
}
```

`actorId` must come from the **authenticated security context** at the controller/filter layer; never trust a self-asserted actor value in JSON. `resolveByStablePersonId()` must verify **a single unique entry** in the correct branch/tenant. This example deliberately avoids assembling a DN from user input.

Execution flow:

```mermaid
sequenceDiagram
    participant Caller as HTTP Caller
    participant Policy as Application Policy
    participant S as DescriptionUpdateService
    participant LDAP as LDAP Server
    Caller->>S: PATCH description
    S->>Policy: requireCanWrite(actor, person, field)
    Policy-->>S: Allowed
    S->>LDAP: Lookup DN with service account
    LDAP-->>S: Entry attributes
    S->>S: ctx.setAttributeValue("description", value)
    S->>LDAP: modifyAttributes(ctx)
    LDAP-->>S: Success or ACL/schema/error
    S-->>Caller: Response matching the outcome
```

**Do not use `bind()` or `rebind()` to edit a single field.** `bind` in `LdapTemplate` is typically an entry-creation operation, not LDAP authentication; `rebind` replaces a binding/entry and can affect attributes not re-declared. For partial updates, `lookupContext()` followed by `modifyAttributes()` is the typical pattern when the adapter holds the needed snapshot.

### 6.1. Four Easily Confused Types of “Read-Only”

| Mechanism | What It Actually Restricts | What It Does **Not** Guarantee |
| --- | --- | --- |
| `PropertyAccessor.canWrite()==false` | No writes through **this accessor** | Other Java code cannot modify the object/LDAP |
| `SimpleEvaluationContext.forReadOnlyDataBinding()` | No assignment binding through this context | No side-effecting getters; no exposure of other fields |
| LDAP ODM `@Attribute(readonly=true)` | Field is read into the entity but not persisted back **via that ODM mapping path** | The server rejects every LDAP client modifying that attribute |
| LDAP server **read-only ACL** for service identity | Server rejects ungranted write operations | HTTP callers automatically have permission to read every entry/attribute |

**Remember:** Only **LDAP server ACLs** enforce permissions on LDAP operations across every path to the server, within directory policy. Application authorization must still check the **specific caller**, and accessors/mappings must minimize the data and methods exposed to those callers.

### 6.2. Read-Only at the LDAP Object-Directory Mapping Layer

In Spring LDAP ODM, the `org.springframework.ldap.odm.annotations.Attribute` annotation has a `readonly` parameter. Javadoc notes that this field can be read when mapping an entity but is not persisted back, which is especially useful for server-managed attributes.

**Structural** example:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "modifyTimestamp", readonly = true)
    private String modifiedAt;

    // Getters/setters defined by the application per model.
}
```

**Exact meaning:** `readonly=true` is an ODM **mapping/persistence setting**, not an LDAP server ACL. If the LDAP account actually has permission, a direct `LdapTemplate.modifyAttributes()` call can still edit an attribute not marked NO-USER-MODIFICATION by the server. Conversely, server-managed operational attributes can be rejected by the server **even if the client did not enable `readonly` in ODM**.

Do not assume `modifyTimestamp` is always returned by the server in every search: operational attributes usually require explicit request and appropriate read permissions. Mapping/converting timestamps also depends on syntax, server, and version configuration.

### 6.3. Attribute Exists, Yet Account Lacks Read Permission

For instance, `mail` exists on the server but is hidden by an ACL from `svc-reader`. `DirContextOperations.getStringAttribute("mail")` may return `null` as though no data existed. An accessor on a DTO with `email=null` **cannot verify the reason**.

Distinguish among:

- **Not requested** in `LdapQueryBuilder.attributes(...)`.
- **Absent from the entry** per schema/data.
- **Withheld due to permissions** or server policy.
- **Wrong data type** during mapping, such as a binary attribute.

For a required API field, return an appropriate mapping/data error; never fabricate dummy values or escalate LDAP permissions just to “manage to read it.”

### 6.4. Operational Attributes and DirContextAdapter Snapshots

The Spring LDAP FAQ notes that operational attributes are generally not returned by default, so `DirContextAdapter` may be unaware they exist; `removeAttributeValue()` when no value is visible may emit no modification.

If an authorized task requires reading/modifying a special attribute, use a `lookup()` with an appropriate returning attributes list or explicit `ModificationItem[]` per contract, and **still respect schema, ACLs, and server policies**. Never abuse explicit paths to bypass controls.

## 7. Distinguishing Read Limits and Write Limits at the HTTP Boundary

An application might expose two APIs:

```http
GET /api/people/{personId}
PATCH /api/people/{personId}/description
```

Their contracts differ:

| Attribute | Directory Read API | Description Update API |
| --- | --- | --- |
| `uid` | Readable to display identifier | **Must not be modified** |
| `cn` | Readable to display name | **Must not be modified** via this endpoint |
| `mail` | Readable if actor has permission | **Must not be modified** via this endpoint |
| `description` | Readable per permissions | Editable if actor has permission on the entry |
| `userPassword` | Excluded from DTO/public data | Must not be sent or written via endpoint |
| Operational attributes | Not sent to callers by default | Must not be modified arbitrarily |

**Important for PATCH:** “field omitted” typically means **leave that field unchanged**, not “delete the attribute.” A POJO having only `String mail=null` cannot distinguish **absent**, **request deletion**, and **set null** without a clear JSON/binding design.

Never copy all fields from a potentially partial DTO into `DirContextAdapter`, as doing so may generate unintended attribute deletions or changes. Update only attributes **on the allowlist and explicitly requested by the caller**.

### 7.1. A Local Write Is Not an LDAP Modify

```text
SpEL write to ProfileDraft.description
   ≠ DirContextAdapter.setAttributeValue("description", value)
   ≠ LdapTemplate.modifyAttributes(context)
   ≠ LDAP server confirmed the change
```

These four steps may happen sequentially, yet each has a **different meaning**. `setAttributeValue()` only writes to the adapter; `modifyAttributes()` must be called to send an LDAP Modify, and the server still validates ACLs/schema. After a timeout, do not assume the server did not apply the change, because the response may have been lost.

### 7.2. Configuring Reader/Writer with Least Privilege

A design can separate two `ContextSource` beans or two `LdapTemplate` beans with distinct credentials:

```text
Read service:
  ContextSource -> svc-directory-reader
  ACL -> allowed to read permitted directory branches/attributes
  No Modify permissions

Update service:
  ContextSource -> svc-profile-editor
  ACL -> only allowed to Modify description within permitted branch
  No permission to edit groups or administrative branches
```

Using two beans does **not automatically create** ACLs. Administrators must configure permissions on the directory server; the application must enforce actor/tenant authorization and use the right connection identity for the context. Never use a broad administrative account for every query merely for convenience.

## 8. Resolvers, EvaluationContext, and Unintended Paths

In SpEL, `PropertyAccessor` only handles **property access**. An evaluation context can also contain:

| Component | Effect | What to Control |
| --- | --- | --- |
| `PropertyAccessor` | Reads/writes properties | Target class, property allowlist, fallback possibilities |
| `MethodResolver` | Resolves method calls | Prevent expressions from invoking dangerous operations |
| `BeanResolver` | Looks up beans by name | Never expose beans capable of LDAP Modify or secret access |
| Type locator / constructor resolver | Accesses types or instantiates objects in full SpEL | Keep inaccessible to untrusted data |
| Variables/functions | Extra values/methods placed in context | Never directly supply services or credentials |
| Type converter | Converts data types during expression evaluation | Avoid converters with side effects or arbitrary execution |

**Limiting one accessor does not limit all of SpEL's capabilities.** If an expression can fetch an object from a readable property and traverse into nested child objects, those objects' properties and methods also become part of the attack surface.

### 8.1. Do Not Register a Broad Accessor Just to Fix a Mapping Error

Suppose an accessor only reads `displayName`, and a developer hits an error reading `email`. The wrong “quick fix” is swapping in a general-purpose `ReflectivePropertyAccessor` or `StandardEvaluationContext` without reviewing policy.

If `email` genuinely needs to be readable, update the **data contract, application permissions, LDAP projection, and allowlist**, along with tests. If it is not permitted, the read failure should be treated as correct system behavior.

### 8.2. Do Not Share One Expression Across Different Privilege Levels

Spring Framework notes that a parsed `Expression` can **cache** the selected accessor/resolver for performance. Therefore, never evaluate **the exact same `Expression` instance** first in a high-privilege context and then reuse it in a more restricted context expecting the latter's limits to always hold.

A safe policy:

- **Developer-controlled** expressions categorized by purpose and trust level.
- Parse/cache separately per **equivalent privilege profile/evaluation context**.
- Never share the same parsed instance across different security profiles.
- If using an expression engine as part of an external feature, conduct dedicated reviews/tests for reachability and side effects.
- Even simpler: for field names chosen by an HTTP caller, use a **Java switch/allowlist** instead of parsing dynamic expressions.

Do not assume this caching issue is solved merely by resetting the root object. Having previously evaluated an expression in a higher-privilege context can affect cached access paths.

### 8.3. PropertyAccessor Is Not a Per-Record Business Authorization Check

A `PropertyAccessor` can read fields on `DirectoryPersonCard` for any target of that class. It **does not know** whether the current caller is permitted to read record A but forbidden from reading record B. Perform authorization before loading/exposing DTOs or inside a tightly controlled service; if policy depends on the caller, never store per-request mutable state inside a singleton accessor.

Bad example:

```java
// AVOID: shared bean storing the current actor in a mutable field.
class UnsafeSharedAccessor {
    private String currentActorId;

    void beginRequest(String actorId) {
        currentActorId = actorId;
    }
}
```

Two concurrent requests can mix up actors. Instead, pass authenticated context through services/contexts with proper lifecycles, or build DTOs after access checks have already been applied. A safe accessor should be as **stateless** as possible.

## 9. Unit Tests for Restricted Read and Write Paths

Unit tests can run entirely inside the JVM without an LDAP server. The classes in these examples assume proper packages/imports and Java 17+.

### 9.1. Testing the Read-Only Accessor

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class PublicPersonPropertyAccessorTest {
    private final SpelExpressionParser parser =
            new SpelExpressionParser();
    private final SimpleEvaluationContext context =
            SimpleEvaluationContext.forPropertyAccessors(
                    new PublicPersonPropertyAccessor()).build();

    @Test
    void readsOnlyAllowlistedProperties() {
        var person = new DirectoryPersonCard(
                "lan", "Lan Nguyen", "lan@example.org");

        String value = parser.parseExpression("displayName")
                .getValue(context, person, String.class);

        assertEquals("Lan Nguyen", value);

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("email")
                        .getValue(context, person));
    }

    @Test
    void doesNotAllowWritingProperties() {
        var person = new DirectoryPersonCard(
                "lan", "Lan Nguyen", "lan@example.org");

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("displayName")
                        .setValue(context, person, "New name"));
    }

    @Test
    void rejectsUnsupportedTargetOrField() throws Exception {
        var accessor = new PublicPersonPropertyAccessor();
        var person = new DirectoryPersonCard("lan", "Lan", null);

        assertFalse(accessor.canRead(context, person, "email"));
        assertFalse(accessor.canRead(context, "not-a-person", "uid"));
        assertFalse(accessor.canWrite(context, person, "displayName"));
    }
}
```

This tests **the path through the custom accessor and configured evaluation context**. It does not prove another controller cannot accidentally serialize `person.email()` directly into JSON. Add authorization and API-response tests for those boundaries.

### 9.2. Testing Writes Restricted to the Draft

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class DescriptionDraftAccessorTest {
    private final SpelExpressionParser parser =
            new SpelExpressionParser();
    private final SimpleEvaluationContext context =
            SimpleEvaluationContext.forPropertyAccessors(
                    new DescriptionDraftAccessor()).build();

    @Test
    void writesAllowedFieldLocally() {
        ProfileDraft draft = new ProfileDraft("Old description");

        parser.parseExpression("description")
                .setValue(context, draft, "New description");

        assertEquals("New description", draft.getDescription());
    }

    @Test
    void rejectsUnknownFieldAndInvalidValue() {
        ProfileDraft draft = new ProfileDraft("Old description");

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("email")
                        .setValue(context, draft, "hidden@example.org"));
        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("description")
                        .setValue(context, draft, " "));
        assertEquals("Old description", draft.getDescription());
    }
}
```

These tests verify the **accessor's field rules and type/value validation**. There is no LDAP server and no `modifyAttributes()` call. Hence, they **cannot test** LDAP ACLs, schema, TLS, write outcomes, or real entry state.

### 9.3. Testing That the Service Never Calls LDAP When the Actor Lacks Permission

With JUnit 5/Mockito, test the service layer:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class DescriptionUpdateServiceTest {
    @Test
    void deniedActorMustNotReachLdap() {
        LdapTemplate ldap = mock(LdapTemplate.class);
        PersonDnResolver resolver = mock(PersonDnResolver.class);
        PersonFieldPolicy policy = (actor, id, field) -> {
            throw new SecurityException("Not allowed");
        };

        DescriptionUpdateService service =
                new DescriptionUpdateService(ldap, resolver, policy);

        assertThrows(SecurityException.class,
                () -> service.updateDescription(
                        "actor-1", "person-742",
                        new ProfileDraft("New description")));

        verifyNoInteractions(ldap, resolver);
    }
}
```

With an approved test, the service must never touch LDAP when the policy denies the call. However, this test only stubs `PersonFieldPolicy`; also test **the real policy** across roles/tenants/ownership and test server ACLs independently.

### 9.4. Are “Rejection” Tests Important?

Yes. A test suite containing only `canRead()==true` or successful updates does not verify restrictions:

| Required Check | Why |
| --- | --- |
| Non-allowlisted fields are blocked | Prevents accidental reading/writing of `email`, `userPassword`, etc. |
| Wrong target types are blocked | Prevents the accessor from applying to other objects |
| Context has no broad fallback accessor | Prevents bypass via reflective accessors |
| Read-only object rejects assignment | Distinguishes `getValue` from `setValue` |
| Untrusted expressions are not parsed | Prevents turning an API into a SpEL execution gateway |
| HTTP caller without role cannot modify | Local accessors do not replace authorization |
| Read-only service account cannot Modify | Proves server-side ACLs |

## 10. Integration Tests on the LDAP Server and HTTP API

Prepare a test directory with fixture `uid=lan,ou=People,dc=example,dc=org`, a read-only `svc-reader` account, and `svc-profile-editor` permitted only to modify `description` in the test branch. Use TLS with a valid truststore and certificate, and never modify production data.

| Case | Scenario | Outcome to Verify |
| --- | --- | --- |
| **ACC-01** | Read `uid`, `cn` via reader account | DTO contains only permitted fields |
| **ACC-02** | Reader account lacks permission to read `mail` | Email not leaked; mapper handles missing value per contract |
| **ACC-03** | Query requests only `uid,cn` | Server does not send `mail` in standard projection |
| **ACC-04** | Developer expression reads only `displayName` | `getValue` returns the right name |
| **ACC-05** | Attempt to read `email` via restricted accessor | Rejected |
| **ACC-06** | Attempt to write `uid` via accessor | Rejected |
| **ACC-07** | Write `description` to `ProfileDraft` | Only draft changes; LDAP is unchanged |
| **ACC-08** | Unauthorized caller sends PATCH | Policy layer rejects before LDAP |
| **ACC-09** | Authorized caller and permitted LDAP writer | Only `description` is modified on the server |
| **ACC-10** | Reader account used to send Modify | LDAP server rejects per ACL |
| **ACC-11** | Writer tries to edit `cn` while ACL allows only `description` | Server rejects |
| **ACC-12** | PATCH payload omits `mail` field | `mail` remains unchanged |
| **ACC-13** | LDAP server returns schema error | Not turned into “not found” |
| **ACC-14** | LDAP connection timeout after Modify | Do not claim write definitely failed; reconcile |
| **ACC-15** | Untrusted LDAPS certificate | Connection fails; no downgrade |
| **ACC-16** | Broad reflective accessor added to config | Review/test catches read path bypassing allowlist |
| **ACC-17** | Two concurrent HTTP requests | No actor/request context mix-up between threads |
| **ACC-18** | ODM `@Attribute(readonly=true)` | Mapping does not persist that field via ODM; test ACLs separately |
| **ACC-19** | Operational attribute missing from snapshot | Do not assume field does not exist or is unreadable |
| **ACC-20** | Request has filter input containing `*` | Filter builder represents literal value safely without arbitrary expansion |

Cases requiring ACL/schema changes should run against a **configurable test LDAP server**. Never broaden production account permissions just to make tests “pass easily.”

### 10.1. Cross-Checking Attributes on the Server

Inspect before and after a valid update:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  uid cn mail description
```

`-W` prompts for the password rather than passing secrets on the command line. Compare **the exact DN, same server/replica, and same read conditions**; if an LDAP ACL hides `mail`, an omitted attribute does not prove the email was deleted. Use an administrator-authorized reconciliation mechanism when verifying fields that standard accounts cannot read.

### 10.2. Timeouts, Pooling, and Uncertain State

Spring LDAP handles directory access through `ContextSource`, while the application must configure and monitor appropriate connect/read timeouts and pooling compatible with TLS and bind identities. Never hold an LDAP context inside a singleton `PropertyAccessor` or pass connections across requests.

If a Modify was sent and the response was lost, the server **may have applied it**. Re-read the entry through an authorized workflow and check consistency before retrying. A successful accessor write to `ProfileDraft` provides zero evidence of LDAP persistence.

## 11. Common Mistakes

| Misconception / Wrong Practice | Problem | How to Fix |
| --- | --- | --- |
| `canWrite()==false` means the LDAP account is read-only | Accessor only blocks one Java path; does not alter LDAP ACLs | Verify server permissions with the real service identity |
| `canRead()==true` proves the actor may view the entry | Custom accessor does not inherently know tenant/ownership | Authorize before loading/returning DTOs |
| Returning `false` in one accessor is enough | Context may still have other permissive accessors/resolvers | Lock down the entire evaluation context |
| Using `StandardEvaluationContext` for SpEL from HTTP | Exposes wide method/type/bean access surface | Never parse untrusted expressions |
| Thinking `SimpleEvaluationContext` is an absolute sandbox | Getters can have side effects; nested objects can be risky | Use trusted expressions only, narrow DTOs, review all reachable methods |
| Sharing one `Expression` cache between admin and user contexts | Cached accessors/resolvers can violate privilege boundaries | Parse/cache separately per security profile |
| Using `DirContextAdapter` as API SpEL root | Leaks LDAP structure and unnecessary methods | Map to a DTO/JavaBean containing only approved fields |
| Treating `@Attribute(readonly=true)` as an LDAP ACL rule | Annotation only controls ODM mapping | Enforce server ACLs + application authorization |
| Assuming `getStringAttribute("mail")==null` means no mail | Could be projection/ACL/schema | Check query and permissions; do not guess |
| Assuming `setAttributeValue()` saved to LDAP | Only modifies adapter state | Call `LdapTemplate.modifyAttributes()` and verify outcome |
| Form omits field, yet setter writes `null` | May unintentionally delete the field | Distinguish absent/set/clear; write only allowed fields |
| Calling `rebind()` to edit description | Can replace the entry and affect other attributes | Write individual attributes via Modify |
| Custom accessor stores actorId in a singleton field | Risks mixing permissions across concurrent requests | Keep stateless; use properly scoped contexts |
| Reading every LDAP attribute and trimming at serializer | Network/server already transferred unnecessary data | Restrict `attributes(...)` and LDAP ACLs |
| Converting LDAP errors into `List.of()` | Makes “read error” look like “no entries” | Classify empty results, ACLs, schema, and network errors |
| An accessor calls LDAP search on every property read | Creates network side effects, N+1 queries, hard-to-control timeouts | Mapper fetches data up front; accessor reads pure DTOs |

## 12. Capstone Exercise: Read/Write Access Control on Profile Fields

**Context:** A Spring LDAP application manages an employee directory in `ou=People,dc=example,dc=org`. There are three roles:

| Role | Can Read | Can Edit via API |
| --- | --- | --- |
| `viewer` | `uid`, `cn` of authorized entries | Nothing |
| `profile-editor` | Additionally `description` of managed entries | Only `description` |
| `directory-admin` | Per approved administrative privileges | Via dedicated endpoint/workflow with auditing |

### Task 1: Separate Two Data Types

Create `DirectoryPersonCard(uid, displayName, email)` for display and `ProfileDraft(description)` for the update endpoint. Explain why `DirContextOperations`/LDAP contexts must not be passed directly to controllers or evaluated by SpEL on beans with Modify privileges.

Design two different search projections by role:

```text
Viewer:
  base: ou=People
  filter: per permitted scope/conditions
  returning attributes: uid, cn

Profile editor:
  base: ou=People
  filter: per permitted scope/conditions
  returning attributes: uid, cn, description
```

Any dynamic values placed into filters must use `LdapQueryBuilder`/filter builders; dynamic DNs must use `LdapNameBuilder`.

### Task 2: Implement a Restricted Accessor

Write `PublicPersonPropertyAccessor` returning `true` from `canRead` for `uid` and `displayName`, and `false` from `canWrite` for all fields. For developer-configured expressions, register the accessor in `SimpleEvaluationContext`.

Demonstrate:

1. Reading `displayName` succeeds.
2. Reading `email` through the restricted context is rejected.
3. Writing `displayName` is rejected.
4. A target object other than `DirectoryPersonCard` is not handled by the accessor.

### Task 3: Allow Editing Only One Field

Write `DescriptionDraftAccessor` allowing reading/writing **only** `description` on `ProfileDraft`. Test writing a valid value as well as blank/over-length values. Note: after the accessor writes to the draft, LDAP has not yet changed.

Create `DescriptionUpdateService` with `PersonFieldPolicy`/`PersonDnResolver`, calling `lookupContext()` and `modifyAttributes()` after verifying permissions. Never allow clients to pick arbitrary LDAP attribute names or DNs.

### Task 4: Test Two-Layer Security

Prepare two LDAP identities:

- **Reader** without Modify permission.
- **Editor** permitted only to Modify `description` in the test fixture.

Verify against the server:

1. Reader cannot Modify even if Java has writable setters/accessors.
2. Editor can modify only the granted field/branch.
3. An HTTP user lacking the role is rejected before opening a write connection.
4. If LDAP schema/ACL rejects the write, never mask the error as “saved.”
5. Fields omitted from PATCH remain unchanged.
6. LDAPS with an invalid certificate fails; never transmit credentials over unencrypted connections.

### Task 5: Extend ODM and Data Controls

Test an ODM entity with `@Attribute(readonly=true)` for an operational attribute, then distinguish:

- The field is mapped from LDAP into Java when returned by the server and permitted for reading.
- ODM does not persist the field back per the declared mapping.
- Other Java code or other LDAP clients remain independently governed by **server ACLs/schema**.

Ensure no operational attributes, passwords, tokens, or sensitive objects enter public DTOs. Use read-back to verify outcomes without escalating server privileges to pass tests.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| **Right layer** | Accessor only operates on Java objects, never confused with LDAP ACLs |
| **Proper read control** | Fields outside the allowlist cannot be read via the chosen evaluation context |
| **Proper write control** | Draft only modifies `description`; other fields are rejected |
| **No bypass** | No generic accessor/resolver reopens blocked properties |
| **No untrusted SpEL** | Raw expressions supplied by HTTP users are never parsed |
| **Business policy** | Actor/tenant/personId/field verified prior to update |
| **LDAP ACL** | Server rejects write attempts by unprivileged accounts |
| **Projection** | Unnecessary attributes are not requested in SearchRequest |
| **Data integrity** | Real Modify succeeds, read-back matches, or clear error is reported |
| **Testing** | SpEL unit tests and permission/schema/TLS integration tests |

## 13. Knowledge Self-Check

**1. Does `PropertyAccessor.canWrite()==false` automatically make the LDAP account read-only?**

No. It only rejects property writes through that accessor. LDAP read/write rights are governed by the connection identity and server ACLs.

**2. If `canRead("email")==false`, is email completely safe?**

Not yet. The context may hold another accessor, Java code may call the getter directly, or a serializer may include email in responses. Proper DTOs, contexts, and authorization are required.

**3. Why prefer `SimpleEvaluationContext` over `StandardEvaluationContext` for restricted expressions?**

`SimpleEvaluationContext` offers a narrower SpEL feature set and explicit read-only/read-write data-binding options. However, it is **not an absolute sandbox**; never evaluate untrusted expressions.

**4. Does a read-only accessor guarantee that no getter causes side effects?**

No. A method's value-returning signature does not prove it performs no actions. You must review the root object and every reachable object.

**5. Why separate `ProfileDraft` from `DirContextOperations`?**

So the draft holds only the fields intended for update, avoids exposing LDAP manipulation methods, and avoids confusing local writes with server writes.

**6. Does `@Attribute(readonly=true)` mean the server rejects every Modify on that attribute?**

No. It controls mapping/persistence through LDAP ODM. The server still uses schema and ACLs to govern LDAP operations.

**7. Does `DirContextOperations.setAttributeValue()` save to LDAP?**

No. The adapter only records the intended change in memory. You must call `modifyAttributes()` and inspect/reconcile the outcome.

**8. Why is a single allowlist accessor not enough?**

Because other accessors/resolvers in the evaluation context could still access blocked properties if configured. You must control the entire context.

**9. Why not reuse the same parsed SpEL Expression between admin and viewer contexts?**

Spring can cache accessors/resolvers for parsed expressions; sharing one instance across contexts with different privilege levels can break access-control assumptions. Parse/cache separately per security profile.

**10. A query requests only `uid,cn`, and the mapper sees `null` for `mail`. Does that prove the server stores no mail?**

No. The client did not request `mail`; it could also be hidden by an ACL or genuinely missing. Never infer from a single `null`.

**11. Why not let HTTP callers pass arbitrary attribute names to an update command?**

Because callers could target sensitive or administrative attributes outside business scope. Enforce a field allowlist, permission checks, and schema validation before sending an LDAP Modify.

**12. Does a passing SpEL unit test prove real LDAP permissions?**

No. Unit tests only verify Java/context logic. You need integration tests with properly scoped LDAP accounts, schemas, TLS, ACLs, and API authorization.

## Summary

**Restricting read or write access of an accessor** controls which Java properties an expression or binding path may use. In Spring SpEL, `PropertyAccessor.canRead()`/`canWrite()` paired with `read()`/`write()` establishes a clear allowlist mechanism. `SimpleEvaluationContext` supports read-only, read/write, or custom accessor choices, yet does not make evaluating untrusted expressions safe like a sandbox.

In **SPRING_LDAP**, distinguish this boundary from **LDAP ACLs** and the persistence behavior of `DirContextAdapter`/ODM. A Java accessor can read or edit objects in memory; to read/write the real directory, an application also needs a properly authenticated `ContextSource`, query projections, application authorization, schema compliance, TLS, and appropriate `LdapTemplate`/`LdapClient` operations. Use narrow DTOs, dedicated update services, and test **rejection paths** as well as success paths.

### References

- **Spring Framework — Evaluation / EvaluationContext and Security Considerations (SpEL)**: https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html.
- **Spring Framework Javadoc — PropertyAccessor**: https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/expression/PropertyAccessor.html.
- **Spring LDAP Reference — Basic Usage (LdapClient, AttributesMapper)**: https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html.
- **Spring LDAP Reference — Simplifying Attribute Access and Manipulation with DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **Spring LDAP Reference — Object-Directory Mapping (ODM)**: https://docs.spring.io/spring-ldap/reference/odm.html.
- **Spring LDAP Javadoc — ODM Attribute annotation and readonly**: https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/odm/annotations/Attribute.html.
- **Spring LDAP Reference — Operational Attributes FAQ**: https://docs.spring.io/spring-ldap/reference/faq.html.
- **Spring LDAP Reference — Advanced LDAP Queries**: https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html.
- **RFC 4511 — LDAP: The Protocol**: https://www.rfc-editor.org/rfc/rfc4511.
- **RFC 4512 — LDAP: Directory Information Models (schema, attribute types)**: https://www.rfc-editor.org/rfc/rfc4512.
- **RFC 4514 / RFC 4515 — DNs and Search Filters**: https://www.rfc-editor.org/rfc/rfc4514 and https://www.rfc-editor.org/rfc/rfc4515.
