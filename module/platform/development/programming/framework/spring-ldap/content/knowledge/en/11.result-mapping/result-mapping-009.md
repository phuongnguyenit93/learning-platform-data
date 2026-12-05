# Separating Directory Mapping from Business Rules

When building applications with **Spring LDAP**, search results are typically returned as `Attributes`, `DirContextAdapter`, or objects mapped via ODM. Directory data has its own characteristics: LDAP schema attribute names, multivalued fields, data types, DNs, potentially absent attributes, and read permission limits. Meanwhile, the application must answer **business** questions such as "is this person allowed to use the internal portal?", "which profile should be displayed?", or "who has approval authority?".

If a single `AttributesMapper` both reads `mail` and `departmentNumber` and decides whether the user is allowed access, the code mixes **LDAP integration rules** with **business rules**. The result is hard to test, hard to swap data sources, and prone to mistaking technical metadata for business criteria.

This lesson belongs to the **Result Mapping** chapter of the **SPRING_LDAP** module. We will establish the boundary between `LdapTemplate`/`LdapClient` and the business domain, from mapping entries into intermediate DTOs to services and policies testable without an LDAP server.

**After this lesson, you will be able to:**

- Distinguish **directory mapping**, **data contract validation**, and **business rules**.
- Design a mapper that solely converts `javax.naming.directory.Attributes` into a Java object without making business decisions.
- Handle single-valued, multivalued, absent, and wrongly typed attributes, DNs, and projection/ACL limits.
- Place the LDAP repository/adapter behind an interface so services do not depend on `LdapTemplate`.
- Write pure-Java policies and test the mapper, repository, service, and LDAP server independently.
- Recognize anti-patterns such as inferring employee status from `modifyTimestamp`, granting access from an OU name, or turning LDAP errors into "unauthorized".
- Ensure read paths use TLS, least privilege, and logging suited to directory data.

## 1. Two Different Questions: What Is the Data and What Should We Do with It?

Suppose LDAP contains:

```ldif
dn: uid=an,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
mail: an.work@example.net
employeeNumber: NV-1024
departmentNumber: ENG
```

**Questions for the mapping layer:**

- Which attributes are on the entry?
- What string value does `uid` have?
- How many `mail` values exist, and how are they placed into a `List<String>`?
- If `departmentNumber` is not returned, how does the Java object represent it?
- Which data must be treated as **invalid against the integration layer's contract**?

**Questions for the business layer:**

- Is the person with code `NV-1024` active according to the HR system?
- Has that person completed mandatory training?
- Are they allowed to use the internal portal or approve requests?
- Which email should the system display as the primary contact email?
- At the moment of decision, which data source is authoritative?

These two groups of questions **do not belong to the same responsibility**. Mapping may know that `departmentNumber` is the attribute representing a department code; the mapper **should not contain** the rule "the ENG department automatically gets system-wide access".

### 1.1. Recommended Boundary

```mermaid
flowchart TD
    A[(LDAP Server)] --> B[ContextSource / LdapTemplate]
    B --> C[Directory Adapter / Repository]
    C --> D[AttributesMapper or ContextMapper]
    D --> E[DirectoryPerson - Integration DTO]
    E --> F[Application Service]
    G[HR / Business Data Source] --> F
    F --> H[Business Policy]
    H --> I[API Response / Use Case]
```

The LDAP integration layer understands **directory syntax and data**; the application layer combines that data with other business sources to decide actions. If LDAP is later replaced by another directory API, the policy ideally needs no rewriting; only the adapter changes.

## 2. Three Responsibilities Commonly Mixed Together

| Responsibility | Example | Where Should It Live? |
| --- | --- | --- |
| Reading attribute names and values | Reading `uid`, `cn`, `mail` from `Attributes` | LDAP mapper |
| Converting representations | Multivalued `mail` → list of strings | LDAP mapper |
| Enforcing source contract | `uid` required by DTO yet absent | Mapper/adapter, data error |
| Building query, base, scope, attributes | Finding user by `uid` under `ou=People` | LDAP repository/adapter |
| Translating infrastructure errors | Connection failure, insufficient permissions, size/time limit | Adapter and error-handling layer |
| Deciding business state | Whether employee is active or terminated | Domain/application service, per authoritative source |
| Deciding feature authorization | Eligible to access the portal? | Business policy/authorization layer |
| Selecting display content | Preferred name and email for the UI | Application/presentation policy |
| Controlling LDAP read access | Bind account ACLs, TLS, attribute read rights | Server + security configuration |
| Testing enterprise rules | Terminated employee denied even though LDAP entry remains | Policy/service unit tests |

**Not every validation is a business rule.** Checking that `uid` is a non-blank string to identify a DTO is a **technical data contract**; checking that a user has signed a security agreement before opening the portal is a **business rule**.

### 2.1. Example of Code with Mixed Responsibilities

The following code deliberately illustrates an anti-pattern:

```java
// Bad practice: mapper both converts data and makes business decisions.
AttributesMapper<PortalUser> mapper = attrs -> {
    String uid = (String) attrs.get("uid").get();
    String department = (String) attrs.get("departmentNumber").get();

    // Rule "ENG has access" is embedded into the LDAP layer.
    boolean allowed = "ENG".equals(department);

    return new PortalUser(uid, allowed);
};
```

Problems:

1. The mapper becomes coupled to a rule that the business team may change.
2. `departmentNumber` may be hidden by ACLs or absent, causing a `NullPointerException`.
3. When a second condition arrives (active HR status, completed training), the mapper has to call external systems or accumulate extra logic.
4. If switching to another data source, the same rule has to be duplicated.
5. LDAP integration tests risk becoming the only place verifying the policy.

## 3. Designing an Intermediate Model: `DirectoryPerson`

Instead of mapping straight from LDAP to `PortalUser`, define an object describing **the readable directory data** without implying business permissions.

Java 17+ example:

```java
import java.util.List;

public record DirectoryPerson(
    String uid,
    String commonName,
    String employeeNumber,
    String departmentCode,
    List<String> emails
) {
    public DirectoryPerson {
        emails = List.copyOf(emails);
    }
}
```

Meaning:

| Field | Corresponding LDAP Attribute | DTO Guarantee |
| --- | --- | --- |
| `uid` | `uid` | Valid value per the adapter contract |
| `commonName` | `cn` | May be unreadable if permissions/entry omit it |
| `employeeNumber` | `employeeNumber` | Employee code from LDAP; does not prove HR status |
| `departmentCode` | `departmentNumber` | Department code, not an authorization flag |
| `emails` | `mail` | Possibly empty list; order implies no priority |

`List.copyOf` creates an unmodifiable copy via the record constructor. This prevents services from accidentally mutating data supplied by the mapper.

**Do not force every field to be `non-null` just to simplify code** if schemas, ACLs, or environment policies allow unreadable fields. Instead, declare the contract clearly: which fields are required, which may be missing, and where missing fields must be handled.

### 3.1. When to Use `Optional`?

`Optional<String>` works well on service-layer APIs when representing the presence/absence of **an entry**. Inside a multi-field data record, you can choose nullable values per contract or explicit value objects.

Never use `null` to conflate all three states: **no value**, **no read permission**, and **server failure**. When you must distinguish them, design a richer data type (`KnownValue`, `Unavailable`, `NotRequested`) or return metadata about data quality. An `AttributesMapper` seeing only the returned attribute set usually **cannot tell apart** an absent value from an ACL-hidden value on its own.

## 4. Writing an `AttributesMapper` That Only Maps

`AttributesMapper<T>` lives in `org.springframework.ldap.core`. Key method:

```java
T mapFromAttributes(javax.naming.directory.Attributes attrs)
    throws javax.naming.NamingException;
```

The mapper converts directory data into `DirectoryPerson`. It does not need to know "can this employee log in?".

### 4.1. Mapper for Single-Valued and Multi-Valued Attributes

Self-contained example:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

record DirectoryPerson(
    String uid,
    String commonName,
    String employeeNumber,
    String departmentCode,
    List<String> emails
) {
    DirectoryPerson {
        emails = List.copyOf(emails);
    }
}

final class DirectoryMappingException extends RuntimeException {
    DirectoryMappingException(String message) {
        super(message);
    }
}

final class DirectoryPersonMapper
        implements AttributesMapper<DirectoryPerson> {

    @Override
    public DirectoryPerson mapFromAttributes(Attributes attrs)
            throws NamingException {

        String uid = textValue(attrs, "uid");
        if (uid == null || uid.isBlank()) {
            throw new DirectoryMappingException(
                "Directory entry lacks a usable uid");
        }

        return new DirectoryPerson(
            uid,
            textValue(attrs, "cn"),
            textValue(attrs, "employeeNumber"),
            textValue(attrs, "departmentNumber"),
            textValues(attrs, "mail")
        );
    }

    private static String textValue(Attributes attrs, String id)
            throws NamingException {

        Attribute attribute = attrs.get(id);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new DirectoryMappingException(
                "Unexpected multiple values for " + id);
        }

        Object raw = attribute.get();
        if (!(raw instanceof String value)) {
            throw new DirectoryMappingException(
                "Unexpected LDAP syntax for " + id);
        }
        return value;
    }

    private static List<String> textValues(Attributes attrs, String id)
            throws NamingException {

        Attribute attribute = attrs.get(id);
        if (attribute == null) {
            return List.of();
        }

        List<String> values = new ArrayList<>();
        for (int i = 0; i < attribute.size(); i++) {
            Object raw = attribute.get(i);
            if (!(raw instanceof String value)) {
                throw new DirectoryMappingException(
                    "Unexpected LDAP syntax for " + id);
            }
            values.add(value);
        }
        return values;
    }
}
```

**Key point:** these methods handle only **data types and source contracts**. They do not judge which department is authorized, which email has display priority, or whether the employee meets business requirements.

### 4.2. Why Not Call `String.valueOf` on Every Value?

A JNDI `Attribute` can return non-`String` types, especially for binary syntaxes like photos or certificates. Converting every value via `String.valueOf(raw)` can turn a `byte[]` into a meaningless string.

The mapper above supports only attributes **deliberately chosen as string data**. If `jpegPhoto` or `userCertificate` is needed, build a separate adapter handling `byte[]` per contract without logging sensitive contents.

**The schema determines whether an attribute is single-valued or multivalued**. Never assume every `cn`, `mail`, or custom field behaves identically across all systems. In the example, `uid`, `employeeNumber`, `departmentNumber`, and `cn` are treated by the adapter as single-valued per the application contract; if the server supplies multiple values for such a field, the mapper throws an error so the integration team can inspect it rather than silently taking the first value.

### 4.3. Multivalued Data Has No Business Order

`mail` can hold multiple addresses without guaranteeing "the first email is the primary email". The mapper returns a list in the order encountered in the result, **making no guarantee about ordering semantics**.

If business logic needs a primary email, define a dedicated source/attribute expressing priority or a rule inside the service. Never call `get(0)` and treat it as a business rule.

The same applies to `member` and `memberOf`: reading multiple values is the mapper's job; deciding the semantics of direct/indirect group membership and access permissions belongs to the policy layer, grounded in schema and authoritative sources.

## 5. The LDAP Adapter Decides How to Query, Not Business Permissions

After the mapper, define an interface that application services can use **without knowing about `LdapTemplate` or `Attributes`**:

```java
import java.util.Optional;

public interface DirectoryPersonReader {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

Implementation using Spring LDAP:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class LdapDirectoryPersonReader
        implements DirectoryPersonReader {

    private final LdapTemplate ldapTemplate;
    private final DirectoryPersonMapper mapper =
        new DirectoryPersonMapper();

    public LdapDirectoryPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public Optional<DirectoryPerson> findByUid(String uid) {
        LdapQuery q = query()
            .base("ou=People")
            .searchScope(SearchScope.SUBTREE)
            .attributes(
                "uid", "cn", "employeeNumber",
                "departmentNumber", "mail"
            )
            .where("uid").is(uid);

        List<DirectoryPerson> rows =
            ldapTemplate.search(q, mapper);

        if (rows.isEmpty()) {
            return Optional.empty();
        }
        if (rows.size() != 1) {
            throw new DirectoryMappingException(
                "Non-unique uid in search results");
        }
        return Optional.of(rows.get(0));
    }
}
```

Assuming `ContextSource.base = dc=example,dc=org`, the base `ou=People` is a **relative DN**. `where("uid").is(uid)` uses the query builder to escape input values in the **LDAP filter**, avoiding string concatenation from requests.

Because `uid` may not be unique across a search region unless constrained by DIT/schema design, the repository explicitly handles multiple matching entries. Never take `rows.get(0)` and quietly assume it is the intended person.

The adapter knows how to **find and map entries**. It still does not decide whether an employee is active or authorized.

### 5.1. Query Projection Is Part of the Mapping Contract

In the example:

```java
.attributes("uid", "cn", "employeeNumber", "departmentNumber", "mail")
```

The mapper should read only the requested fields. If you add a `mobile` field to `DirectoryPersonMapper` yet forget to add `mobile` to the projection, the mapper may receive `null` even when real LDAP entries hold that field.

Keep query projections and mappers in sync with tests. Meanwhile, requesting fewer attributes reduces network traffic and limits exposure to sensitive information.

### 5.2. Empty Search Results Differ from LDAP Errors

Distinguish:

- Search succeeded, **no matching entries** → empty `List` → `Optional.empty()`.
- Search rejected, connection lost, filter error, or limit exceeded → Spring LDAP exception → **do not** convert to `Optional.empty()`.
- Entry exists yet lacks an attribute required by the adapter contract → `DirectoryMappingException`.
- Server/ACL denies reading an optional field → mapper sees the field missing; cannot confirm the exact cause from `Attributes` alone.

If every failure turns into "user not found", the business layer might accidentally disable accounts or treat an incomplete snapshot as reality.

## 6. Business Rules Live in Pure-Java Services and Policies

Suppose the **HR system** is the authority deciding whether an employee is active and has completed training. LDAP provides directory data only for contact details and lookup.

Business source model:

```java
public record EmploymentState(
    String employeeNumber,
    boolean active,
    boolean trainingComplete
) {}

public interface EmploymentStatusPort {
    EmploymentState loadByEmployeeNumber(String employeeNumber);
}
```

Independent policy:

```java
public final class PortalAccessPolicy {

    public boolean mayUsePortal(EmploymentState employment) {
        return employment.active()
            && employment.trainingComplete();
    }
}
```

And the service combining results from both sources:

```java
import java.util.Optional;

public record PortalProfile(
    String uid,
    String displayName,
    boolean eligibleForPortal
) {}

public final class PortalProfileService {

    private final DirectoryPersonReader directory;
    private final EmploymentStatusPort employment;
    private final PortalAccessPolicy policy;

    public PortalProfileService(
            DirectoryPersonReader directory,
            EmploymentStatusPort employment,
            PortalAccessPolicy policy) {
        this.directory = directory;
        this.employment = employment;
        this.policy = policy;
    }

    public Optional<PortalProfile> findProfile(String uid) {
        return directory.findByUid(uid).map(person -> {
            // Employee number is required for this use case:
            String employeeNumber = person.employeeNumber();
            if (employeeNumber == null) {
                throw new IllegalStateException(
                    "Employee identifier unavailable");
            }

            EmploymentState state =
                employment.loadByEmployeeNumber(employeeNumber);

            return new PortalProfile(
                person.uid(),
                person.commonName(),
                policy.mayUsePortal(state)
            );
        });
    }
}
```

In this example:

- **Directory adapter**: reads `uid`, `cn`, `employeeNumber`.
- **HR adapter** behind `EmploymentStatusPort`: supplies employment status.
- **Policy**: decides eligibility to use the portal.
- **Application service**: orchestrates the steps and returns the use-case DTO.

The rule `active && trainingComplete` is only **illustrative of a hypothetical policy**; each organization must enforce its approved conditions. Real logins may require additional authentication and authorization mechanisms; `eligibleForPortal` must never automatically be treated as proof the user is authenticated.

### 6.1. Why Is This Boundary Valuable?

When the organization updates the rule to "active employee, trained, and member of an approved group", you edit **the policy** and test the policy. `DirectoryPersonMapper` still only reads LDAP data.

When migrating from OpenLDAP to Active Directory or another directory, you adjust **the adapter** or schema mapping. The service and policy do not need to depend on attribute names such as `sAMAccountName`, `employeeNumber`, or `memberOf`, unless the use case itself defines a rule around a clearly modeled concept.

## 7. Do Not Let Business Rules Leak into the Mapper

Common misleading patterns:

| Mapper Does This | Problem | Move To |
| --- | --- | --- |
| `allowed = departmentNumber.equals("ENG")` | Business permissions tied to a department code | Authorization/business policy |
| `active = recent modifyTimestamp` | Entry update timestamp does not prove employment status | HR source and policy |
| `isManager = cn.startsWith("Manager")` | Inferring role from display name | Role/authority source |
| `primaryEmail = mail.get(0)` | Multivalued attributes have no business order | Dedicated email selection rule |
| `tenure = now - createTimestamp` | LDAP entry creation date is not hire date | Recruiting/HR data |
| `isDeleted = ldapSearch returned empty on timeout` | Infrastructure failure disguised as missing record | Error handling/reconciliation |
| `vip = user in ou=Executives` | DN location is not necessarily an authorization state | Explicit permission policy |
| `fullName = cn.toUpperCase()` purely for display | Presentation formatting embedded in mapping | Presentation layer/formatter |

A mapper can **normalize syntax defined by the contract** — for instance, converting a valid Generalized Time into a time object after properly parsing its syntax. However, never turn parsing into a conclusion like "accounts older than 90 days are locked" inside the mapper.

### 7.1. Server-Managed Attributes Do Not Replace Business Data

`createTimestamp`, `modifyTimestamp`, `creatorsName`, and `modifiersName` can help audit LDAP operations. They do not prove who approved an application action or when an employee started work.

If the application needs business auditing, collect audit events from the responsible application system or trusted audit logs rather than inferring them from a service account name in `modifiersName`.

### 7.2. A DN Is Not Always a Business Key

A DN can change when an entry is renamed or moved. If an application service stores the DN as an immutable employee ID, links break easily when an entry moves across OUs.

The LDAP server may offer `entryUUID` or another identifier, though stability across export/import, migrations, and replication must be verified. Business keys should be chosen by **inter-system contracts**, not the convenience of a DN string.

## 8. When to Use `ContextMapper` Instead of `AttributesMapper`?

`AttributesMapper` receives an entry's `Attributes`. It is simple when only selected attribute values are needed. However, if a use case needs the **entry's DN**, consider Spring LDAP's `ContextMapper` and `DirContextAdapter`.

Overview:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextAdapter;

ContextMapper<String> dnMapper = context -> {
    DirContextAdapter entry = (DirContextAdapter) context;
    return entry.getDn().toString();
};
```

You can use this mapper when calling `ldapTemplate.search(query, dnMapper)` with the matching overload.

**Know the type of DN received and the base context.** Depending on the API/context, the DN from the adapter may be relative to `ContextSource.base`; never treat `getDn().toString()` as a full DN suitable for forwarding to arbitrary external systems.

If using ODM with `@Entry`, `@Id`, `@Attribute`, or `@DnAttribute`, those annotations help map entries to objects. **ODM is still the mapping layer**; avoid placing policies like "has approval rights if `memberOf` contains X" inside ODM entity getters/setters when that rule must coordinate with other sources or varies by use case.

### 8.1. Distinguishing DN, RDN, and Name Attributes

An entry:

```text
uid=an,ou=People,dc=example,dc=org
```

has the entire string above as its DN, `uid=an` as its RDN, and usually `an` as its `uid` attribute value. A mapper should not assume `uid` is always the first segment from a manual `split(",")`: a DN can contain escaped commas inside an RDN.

Use `LdapNameBuilder`/JNDI `LdapName` or appropriate naming APIs to parse DNs. Never use naive string splitting on a DN that may contain special characters.

## 9. Missing Data, Infrastructure Failures, and Source Reliability

A mapper sees only the data returned by JNDI. It **does not know all reasons** why an attribute did not appear.

| Symptom | Possible Causes | Handling |
| --- | --- | --- |
| Missing `mail` | Entry omits it, projection didn't request it, or ACL hides it | Return empty list / unknown marker per contract; do not guess |
| Missing `uid` | Schema/mapping mismatch, read denied, or contract violation | Mapping error for use cases requiring `uid` |
| `mail` has multiple values | Schema-multivalued attribute | Iterate all values; do not treat first element as primary |
| `jpegPhoto` value is `byte[]` | Binary-syntax attribute | Dedicated binary mapper, never `String.valueOf` |
| Search returns empty | No matching entry when query succeeded | `Optional.empty()` per contract |
| `CommunicationException` | Network/server failure | Propagate infrastructure error; controlled retry if appropriate |
| `SizeLimitExceededException` | Search results may be incomplete | Do not treat received data as complete |
| `TimeLimitExceededException` | Hit time limit | Do not return empty data as a successful search |
| `PartialResultException` | Usually referral/JNDI-related | Evaluate referral policy; do not conflate with limit errors |

**Common security mistake:** when LDAP is temporarily unavailable, the application treats "user absent from LDAP" or "no groups" as business truth. **Fail-closed** decisions may be appropriate for access control, yet the system must preserve the fact that it is a **data-source outage**—never rewrite employee status to "terminated" or delete data based on an incomplete search.

### 9.1. Design Explicit States When Needed

If a critical system must distinguish "has no value", "not allowed to read", "not requested", and "unknown", extend the adapter contract to carry read status rather than inferring from `null`. Still, a simple `AttributesMapper` usually **lacks enough information** to determine all these states reliably; it may need query metadata, server policies, or checks at the orchestration layer.

Never invent fake states claiming the mapper "knows" an ACL hid an attribute when the LDAP protocol provides no such proof.

## 10. Testing the Mapper Without an LDAP Server

Because a mapper is a function transforming `Attributes` into a DTO, you can test it using JNDI's `BasicAttributes` and `BasicAttribute` implementations.

### 10.1. Testing Valid Data Mapping

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

class DirectoryPersonMapperTest {

    private final DirectoryPersonMapper mapper =
        new DirectoryPersonMapper();

    @Test
    void mapsSingleAndMultiValuedAttributes() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "an");
        attrs.put("cn", "An Nguyen");
        attrs.put("employeeNumber", "NV-1024");
        attrs.put("departmentNumber", "ENG");

        BasicAttribute mails = new BasicAttribute("mail");
        mails.add("an@example.org");
        mails.add("an.work@example.net");
        attrs.put(mails);

        DirectoryPerson person = mapper.mapFromAttributes(attrs);

        assertEquals("an", person.uid());
        assertEquals("An Nguyen", person.commonName());
        assertEquals("NV-1024", person.employeeNumber());
        assertEquals("ENG", person.departmentCode());
        assertEquals(
            Set.of("an@example.org", "an.work@example.net"),
            Set.copyOf(person.emails())
        );
    }

    @Test
    void missingMailBecomesEmptyList() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "binh");

        DirectoryPerson person = mapper.mapFromAttributes(attrs);

        assertTrue(person.emails().isEmpty());
        assertNull(person.commonName());
    }

    @Test
    void missingUidViolatesDirectoryContract() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("cn", "No UID");

        assertThrows(
            DirectoryMappingException.class,
            () -> mapper.mapFromAttributes(attrs)
        );
    }
}
```

These tests **do not test an LDAP server**. They test exact mapping rules: `uid` required per adapter contract, multivalued `mail`, and optional fields allowed to be absent. `Set.copyOf` compares emails without depending on multivalued order.

### 10.2. Testing Wrong Types or Wrong Cardinalities

You can also add:

- `uid` has two values → mapper must fail instead of silently picking the first.
- `uid` is `byte[]` → mapper reports syntax error rather than creating a string from the array's memory address.
- `mail` contains a non-`String` element → mapper fails.
- `employeeNumber` is absent → mapper leaves `null` per contract; service decides whether the use case requires it.
- Verify the email list cannot be mutated by external code.

Mapper tests need no HR data or policies. If every mapper test forces you to mock an HR service or system clock, that is a sign the mapper carries too much responsibility.

## 11. Testing Business Policies Independently of LDAP

The policy in section 6 depends solely on `EmploymentState`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PortalAccessPolicyTest {

    private final PortalAccessPolicy policy =
        new PortalAccessPolicy();

    @Test
    void activeAndTrainedPersonIsEligible() {
        var state = new EmploymentState(
            "NV-1024", true, true);

        assertTrue(policy.mayUsePortal(state));
    }

    @Test
    void inactivePersonIsNotEligible() {
        var state = new EmploymentState(
            "NV-1024", false, true);

        assertFalse(policy.mayUsePortal(state));
    }

    @Test
    void missingTrainingPreventsAccess() {
        var state = new EmploymentState(
            "NV-1024", true, false);

        assertFalse(policy.mayUsePortal(state));
    }
}
```

No `LdapTemplate`, `ContextSource`, TLS, or embedded LDAP server is needed to run these tests. That is the biggest payoff of layering: **business rules can be verified with clear inputs and outputs**.

### 11.1. Testing the Service with Fake Ports

You can create a fake `DirectoryPersonReader` returning a fixed `DirectoryPerson`, a fake `EmploymentStatusPort` returning `EmploymentState`, and call `PortalProfileService.findProfile`.

Cases to test:

1. Directory returns `Optional.empty()` → service does not call HR and does not fabricate a profile.
2. Directory returns a person with `employeeNumber`, HR returns `active=true`, `trainingComplete=true` → `eligibleForPortal=true`.
3. HR returns `active=false` → `eligibleForPortal=false`, even though the LDAP entry exists.
4. Person lacks `employeeNumber` → use case reports a contract/missing-identifier error instead of granting access.
5. Directory throws a connection error → service does not convert it into "not HR-eligible" as a data conclusion.

In this way, the repository can be swapped to another source without rewriting the policy test suite.

## 12. Integration Tests Verifying Mapping Against Real LDAP

Unit tests using `BasicAttributes` do not verify **schemas, search bases, scopes, ACLs, projections**, or what types the JNDI provider returns. Add integration tests against an LDAP test server configured close to production.

| Scenario | What to Verify |
| --- | --- |
| Query by `uid` | Finds only entries under `ou=People`, not mistakenly another OU |
| Projection omits `mail` | Mapper does not throw NPE and honors contract cleanly |
| Multivalued `mail` | Retrieves all permitted values without assuming order |
| `uid` missing or wrong syntax | Mapper reports contract violation |
| ACL hides certain attributes | App makes no false inferences from missing data |
| Search base does not exist | Distinguishes `NameNotFoundException` from no matching entries |
| Size/time limits | Does not treat incomplete results as a full list |
| DN change | Application keys do not silently depend on stale DN strings |
| Server with different schema | Mapping detects relevant schema/version differences |
| Invalid TLS/cert | Connection fails closed without skipping certificate verification |

If the environment runs multiple LDAP servers, also test replication and data freshness during failover. Differences between OpenLDAP, Active Directory, and embedded servers can affect attributes such as `memberOf`, `entryUUID`, or operational metadata.

**Never modify production data** just to test mapping. Use dedicated fixtures/directories with clear test permissions, users, and groups.

## 13. Do ODM and `LdapClient` Change This Principle?

No. API differences do not change responsibility boundaries.

**With `LdapClient`:** you can use fluent queries and map results into a Java object; that object should still serve as an **integration model** or LDAP-source DTO, not a home for authorization rules.

**With ODM:** a class annotated with `@Entry`, `@Id`, `@Attribute` helps map entries into objects. That class should mirror directory data; services/domain policies can consume it after converting to the required domain model. Avoid letting ORM/ODM entities drive all business logic directly, especially when LDAP sources differ in schema/ACLs from test environments.

**With `ContextMapper` and `DirContextAdapter`:** you gain DN context and convenient attribute-reading APIs; you must still distinguish "readable DN" from "DN as an immutable business key".

The integration layer should be replaceable without the policy knowing whether `AttributesMapper`, `ContextMapper`, or ODM was used.

## 14. Performance, Security, and Operability

Separating layers is not merely for clean code; it limits sensitive data exposure and helps pinpoint incident origins.

### 14.1. Data Minimization

- Request only the `.attributes(...)` the use case genuinely needs.
- Never read `userPassword`, secret keys, certificates, or sensitive attributes without valid reason and authorization.
- Never fetch all `member` values of a huge group just to check one specific DN when an appropriate filter exists.
- Set narrow bases/scopes, safely escaped filters, and appropriate count/time limits.
- When operational attributes like `modifyTimestamp` are required, request them explicitly and check ACLs; never assume they are always available.

### 14.2. Protecting Connections

Use LDAPS or StartTLS with certificate verification, protect credentials in a secret manager, and grant least privilege to service accounts. A mapper **does not replace** LDAP access control. If the application cannot read an attribute, never fix it by binding with overly broad admin privileges.

### 14.3. Logging at the Right Level

You may log: use case name, query ID or correlation ID, duration, exception category, and count of entries read. Never log batches of mapped objects containing emails, employee IDs, sensitive DNs, or unredacted personal filter values.

When mapping fails, a message like `"Directory entry lacks a usable uid"` is far more useful operationally than printing the entire attribute map. For deep diagnostics, use restricted environments and appropriate data-handling policies.

### 14.4. Do Not Mix Retries into the Mapper

Retrying `CommunicationException` belongs in the adapter/service with deadlines and backoff; the mapper is **a transformation function for a single entry**—it opens no connections, tries no fallback servers, and calls no external APIs.

For write operations, connection loss can occur after the server already executed the command; never retry blindly. The mapping boundary keeps these infrastructure concerns out of business policies.

## 15. Process for Refactoring an Overloaded Mapper

Suppose a project has a mapper returning `PortalUser` and checking every condition inside a lambda. You can refactor step by step:

1. **List LDAP inputs:** `uid`, `cn`, `employeeNumber`, `departmentNumber`, `mail`; distinguish user attributes, operational attributes, and multivalued attributes.
2. **Create `DirectoryPerson`:** describe directory data without concluding business status.
3. **Extract the mapper:** convert exact syntax, validate minimal contract, and handle missing values intentionally.
4. **Extract the repository:** query with clear base, scope, filter, and projection; return `Optional<DirectoryPerson>` or list per contract.
5. **Create service/policy:** move conditions such as active HR status, completed training, and approval roles into pure-Java classes or an authorization service.
6. **Add mapper unit tests:** multivalued data, missing attributes, wrong types, invalid contract.
7. **Add policy unit tests:** met/unmet conditions with zero LDAP server dependencies.
8. **Add integration tests:** verify real schema, ACLs, mapper, query, and errors.
9. **Verify error boundaries:** never turn timeouts into business states; never treat an incomplete snapshot as the whole directory.
10. **Track impact:** update DTOs/ports across callers; ensure API behavior is specified and tested.

**Quick sanity check:** if changing an HR regulation forces you to edit `AttributesMapper` code, the boundary between LDAP integration and business logic is probably not clear enough.

## 16. Scenario Exercises

Suppose LDAP holds user An:

```text
uid=an
cn=An Nguyen
employeeNumber=NV-1024
departmentNumber=ENG
mail=an@example.org
mail=an.work@example.net
```

The HR system indicates employee `NV-1024` is active but has not completed mandatory training.

**Exercise 1.** Should the mapper return `eligibleForPortal=true` simply because `departmentNumber=ENG`? Why or why not?

**Exercise 2.** The `mail` attribute has two values. Which mapping approach is more accurate: calling `get()` once or iterating all values? Can the first element be treated as the primary email?

**Exercise 3.** `AttributesMapper` does not see `employeeNumber` in the result. Can we conclude the LDAP entry lacks that attribute?

**Exercise 4.** A repository searching for `uid=an` finishes successfully with an empty list. What should it return? If a `CommunicationException` occurs instead, should it return the same result?

**Exercise 5.** The example policy requires the employee to be active **and** have completed training. Is An eligible yet? Which class makes the decision?

**Exercise 6.** A mapper returns `userPassword` and all `memberOf` values in a DTO to display a user list. Name two risks and how to fix them.

**Exercise 7.** The organization switches LDAP servers and the department-code attribute name changes. Which layer should be edited? Does the policy necessarily have to change?

**Exercise 8.** Should `createTimestamp` be used to calculate years of tenure, or `modifiersName` to identify who approved a leave request?

**Exercise 9.** An LDAP entry moves to a new OU so its DN changes. If a domain object uses the DN as an immutable identifier, what problems can arise?

**Exercise 10.** List at least two unit tests for the mapper and two unit tests for the business policy that require no LDAP server.

### Suggested Answers

1. **No.** The mapper only transfers the department code. Portal access must follow rules and authoritative data sources rather than being inferred directly from an OU/department code.
2. Iterate all `mail` values. Multivalued LDAP attributes guarantee no business ordering; primary email needs a dedicated rule.
3. **No.** It could be due to projection, ACLs, or actual data. A mapper usually cannot determine the cause from `Attributes` alone.
4. A successful search matching no entries can return `Optional.empty()`. `CommunicationException` is an infrastructure failure; do not turn it into "user not found".
5. **Not yet.** Training is incomplete, so `PortalAccessPolicy` returns `false`. The decision belongs in the policy, not the mapper.
6. Exposes sensitive data and transfers excessive unnecessary values. Narrow the projection, apply ACLs, and fetch only genuinely needed fields.
7. **The LDAP adapter/mapper** translates the new schema to the same `DirectoryPerson`. The policy need not change if the contract/domain concept remains unchanged.
8. **Avoid doing so**. Entry creation time is not hire date; the LDAP modifier account may be a service account rather than a business approver.
9. The old DN may fail lookups; caches, databases, and references become stale. Use a well-specified identifier key and a rename synchronization process.
10. Mapper: test multivalued `mail`; test missing `uid`. Policy: test active + training complete; test inactive or missing training. Both test groups are pure Java.

## 17. Key Takeaways

- **Directory mapping** answers "what values did LDAP return and how are they converted into Java types?".
- **Business policy** answers "given trustworthy data, what should the business decide?".
- Use **`AttributesMapper`/`ContextMapper`/ODM** to read LDAP data and an **intermediate DTO** to decouple the directory from business models; keep queries inside repositories/adapters.
- **Never embed access policies in a mapper**, and never treat `createTimestamp`, `modifyTimestamp`, DNs, or multivalued order as business proof.
- **Distinguish missing data from system errors**; narrow projections and ACLs can prevent attributes from appearing. Never convert all exceptions into empty results.
- **Test mapper, policy, and LDAP integration separately**. Mapper unit tests use `BasicAttributes`; policy tests require no LDAP server; integration tests verify real schemas, ACLs, and queries.
- Keep connections secure over TLS, use least privilege, and never log sensitive directory data.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapClient`, `AttributesMapper`, `ContextMapper`, and ODM.
- [Spring LDAP — AttributesMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html): `Attributes` mapping contract.
- [Spring LDAP — ContextMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html): mapping from context.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): accessing DNs and attributes in context.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): searching and handling results.
- [Java SE — Attributes](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attributes.html) and [Attribute](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attribute.html): single-valued and multivalued JNDI data.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): entry, attribute, and schema models.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): search, attribute selection, and result codes.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DNs and escaping.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filters and escaping.
