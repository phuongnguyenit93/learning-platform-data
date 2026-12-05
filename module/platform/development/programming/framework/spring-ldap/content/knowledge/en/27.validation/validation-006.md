# Validating Multi-Valued Attributes and Size Limits

In LDAP, an attribute does not necessarily hold only a single string. A group's `member` attribute can hold hundreds of Distinguished Names (DNs), `objectClass` typically carries multiple values, while other attributes are restricted to **one** value by schema. If an application using **Spring LDAP** fails to validate multiplicity, individual values, and data sizes before calling the server, create/update operations easily run into schema errors, duplicate data, or oversized requests.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module and focuses on **validating multi-valued attributes and size limits** when using `LdapTemplate`, `LdapClient`, or ODM. We will distinguish schema limits from business limits, safely prepare `Attributes` and `ModificationItem`, test blocking invalid inputs before I/O, and identify what the LDAP server must still enforce. Examples use Java 17+, a hypothetical directory with base DN `dc=example,dc=org`, and a `groupOfNames` group.

## 1. Understanding Multi-Valued Attributes

An LDAP entry has multiple attributes. Each attribute may carry one or more values depending on its schema definition and entry state.

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
member: uid=carol,ou=people,dc=example,dc=org
```

Here:

- `objectClass` has two values indicating the entry's type.
- `member` has three values, each of which is a DN.
- `cn` currently has one value. That alone does not prove `cn` is `SINGLE-VALUE` in the schema; the application may deliberately permit only one value.

With `groupOfNames` under standard schemas, `cn` and `member` are required attributes (`MUST`). A new group must contain at least one `member` value. If empty groups are needed, choose a corresponding model/schema or business workflow supported by the directory instead of skipping validation.

### 1.1. Multi-Valued Attributes Have Set Semantics

In LDAP, multiple values of the same attribute generally have **set semantics**, not ordered-array semantics. The example above does not mean Alice is always the "first" member. Do not rely on the order returned by the server, index `get(0)`, or insertion order into `BasicAttribute` to infer priority.

Whether **two values are considered duplicates** depends on the attribute's syntax and matching rule, as well as how the directory implements them. For `member`, two different string representations of a DN may be matched as equal by the server under DN matching rules, while Java string comparison might not agree. Nor should you blindly lowercase an entire DN as a universal normalization rule.

JNDI's `BasicAttribute` supports multiple values via `add(...)`. This class is handy for preparing data in Java; **it is not a full LDAP schema validator**.

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;

Attribute members = new BasicAttribute("member");
members.add("uid=alice,ou=people,dc=example,dc=org");
members.add("uid=bob,ou=people,dc=example,dc=org");

int numberOfValues = members.size(); // 2 values prepared in Java.
```

### 1.2. Distinguishing `SINGLE-VALUE`, `MUST`, and Application Policy

| Rule | Question Answered | Example |
| --- | --- | --- |
| `MUST` in object class | Is the entry required to have **this attribute**? | `groupOfNames` requires `member` |
| `MAY` in object class | Does the schema allow this attribute to appear? | `description` may be permitted |
| `SINGLE-VALUE` in attribute type | Is the attribute restricted to at most one value? | Certain identifier/status attributes |
| Business constraint | How many values min/max does the API allow? | Groups have 1 to 200 members per application rules |
| Infrastructure constraint | Does the server cap value counts or entry/request size? | Limits set by the LDAP product and deployment config |

**`MUST` does not imply `SINGLE-VALUE`.** A required attribute can still be multi-valued; an optional attribute can still be restricted to a single value. You must inspect both `objectClasses` and `attributeTypes` definitions when performing schema validation.

## 2. Size Limits to Validate

"Attribute size" can mean several things. Checking only `list.size()` or `String.length()` is insufficient.

| Limit | Measurement or Question | Sample Application Policy |
| --- | --- | --- |
| Number of values in an attribute | How many values does `member` contain? | 1–200 members per group |
| Size of **each value** | How many bytes does the prepared DN/string take? | Max 1,024 UTF-8 bytes per DN |
| Total size of all values | Combined size of all `member` entries | Max 64 KiB of DN data |
| Logical character count | Does the name exceed Unicode/code point limits? | `cn` max 64 ASCII characters in example |
| Entry/request size | Total attributes, DN, and protocol overhead | Per directory and API/gateway limits |
| Search result entry count | Does a query return too many entries? | Separate search size limit, **distinct** from value count in one attribute |

Numbers like 200, 1,024 bytes, and 64 KiB here are **illustrative application limits**, not universal LDAP standards or Spring LDAP defaults. Measure, compare against your actual directory, and tune to your requirements.

### 2.1. `String.length()` Does Not Measure UTF-8 Bytes

Java's `String.length()` counts **UTF-16 code units**. A character outside the BMP can occupy two code units, while its UTF-8 byte length differs. If a constraint is defined in bytes, measure bytes using an explicit charset.

```java
import java.nio.charset.StandardCharsets;

String value = "Đặng";

int utf16Units = value.length();
int unicodeCodePoints = value.codePointCount(0, value.length());
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
```

No single measurement fits every attribute:

- For fixed **ASCII-patterned IDs**, `String.length()` limits are straightforward because each valid character is one code unit.
- For **Unicode display fields**, clearly define "character" as code points or grapheme clusters, avoiding confusion between accented characters and byte length.
- For **application byte limits**, measure after producing the representation to be sent, while accounting for LDAP encoding and request overhead.
- For **LDAP schemas**, a syntax length constraint like `{n}` must be interpreted according to the syntax/schema type and how the server enforces it; do not assume every `{n}` uses the same byte or character unit.

### 2.2. Enforce Input Limits Before Parsing

Very long inputs can consume CPU and memory even if rejected later. For DN lists, check `null`, element count, and raw length **before** calling `new LdapName(...)`. After parsing, verify DN structure and allowed branches, then check limits on the prepared representation.

If an API receives JSON over HTTP, gateways and frameworks may impose their own request body limits; checks at the LDAP service layer remain necessary for other callers such as batch jobs or message consumers.

## 3. Validation Workflow for a `member` Value Set

Suppose a group creation API receives:

```json
{
  "cn": "developers",
  "memberDns": [
    "uid=alice,ou=people,dc=example,dc=org",
    "uid=bob,ou=people,dc=example,dc=org"
  ]
}
```

Sample application rules:

1. `cn` is 1–64 allowed ASCII characters; the application builds the group DN under `ou=groups`.
2. `memberDns` has **1 to 200** elements, with no `null` or blank strings.
3. Each DN is a syntactically valid full DN located **directly under** `ou=people,dc=example,dc=org` with a leaf RDN `uid=...`.
4. Each DN is at most **1,024 UTF-8 bytes** in its prepared representation.
5. Combined UTF-8 bytes across all DNs do not exceed **64 KiB**; no duplicate DNs under Java-side comparison.
6. The service assigns `objectClass: top` and `groupOfNames`; never accept arbitrary attribute names or object classes from the request.

Validating the DN list **does not verify** that members exist, have the expected user type, or that the caller has access to those members. Those may require separate business checks and remain subject to directory state.

### 3.1. Spring LDAP Example: Preparing Multiple Values Before `bind`

```java
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

import javax.naming.InvalidNameException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class GroupDirectoryService {
    private static final int MAX_MEMBERS = 200;
    private static final int MAX_RAW_DN_CHARS = 2_048;
    private static final int MAX_DN_UTF8_BYTES = 1_024;
    private static final long MAX_TOTAL_UTF8_BYTES = 64L * 1_024;

    private static final Pattern GROUP_CN =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private static final LdapName PEOPLE_BRANCH =
            parseTrustedDn("ou=people,dc=example,dc=org");

    private final LdapTemplate ldapTemplate;

    public GroupDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record NewGroup(String cn, List<String> memberDns) {}
    private record Prepared(LdapName relativeDn, Attributes attrs) {}

    public void create(NewGroup input) {
        Prepared group = prepare(input); // Validation only; no server call yet.
        ldapTemplate.bind(group.relativeDn(), null, group.attrs());
    }

    private static Prepared prepare(NewGroup input) {
        if (input == null
                || input.cn() == null
                || !GROUP_CN.matcher(input.cn()).matches()) {
            throw new IllegalArgumentException("Invalid group cn");
        }

        List<String> source = input.memberDns();
        if (source == null || source.isEmpty()
                || source.size() > MAX_MEMBERS) {
            throw new IllegalArgumentException(
                    "A group must have between 1 and 200 members");
        }

        Set<LdapName> uniqueMembers = new LinkedHashSet<>();
        long totalBytes = 0;
        for (String rawDn : source) {
            LdapName personDn = requireMemberDn(rawDn);
            if (!uniqueMembers.add(personDn)) {
                throw new IllegalArgumentException(
                        "Duplicate member DN in request");
            }

            int bytes = personDn.toString()
                    .getBytes(StandardCharsets.UTF_8).length;
            if (bytes > MAX_DN_UTF8_BYTES) {
                throw new IllegalArgumentException(
                        "A member DN exceeds 1024 UTF-8 bytes");
            }
            totalBytes += bytes;
            if (totalBytes > MAX_TOTAL_UTF8_BYTES) {
                throw new IllegalArgumentException(
                        "Total member size exceeds 64 KiB");
            }
        }

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("groupOfNames");
        attrs.put(classes);
        attrs.put("cn", input.cn());

        Attribute members = new BasicAttribute("member");
        for (LdapName name : uniqueMembers) {
            members.add(name.toString());
        }
        attrs.put(members);

        // LdapTemplate uses a relative DN when ContextSource has a base.
        LdapName groupDn = LdapNameBuilder.newInstance()
                .add("ou", "groups")
                .add("cn", input.cn())
                .build();
        return new Prepared(groupDn, attrs);
    }

    private static LdapName requireMemberDn(String raw) {
        if (raw == null || raw.isBlank()
                || raw.length() > MAX_RAW_DN_CHARS
                || !raw.equals(raw.strip())
                || raw.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                    "Member DN is empty, too long, or contains forbidden characters");
        }

        try {
            LdapName dn = new LdapName(raw);
            if (!dn.startsWith(PEOPLE_BRANCH)
                    || dn.size() != PEOPLE_BRANCH.size() + 1) {
                throw new IllegalArgumentException(
                        "Member must be directly under ou=people");
            }

            Rdn leaf = dn.getRdn(dn.size() - 1);
            if (leaf.size() != 1
                    || !leaf.getType().equalsIgnoreCase("uid")
                    || !(leaf.getValue() instanceof String uid)
                    || !UID.matcher(uid).matches()) {
                throw new IllegalArgumentException(
                        "Invalid member uid RDN");
            }
            return dn;
        } catch (InvalidNameException ex) {
            throw new IllegalArgumentException(
                    "Invalid member DN syntax", ex);
        }
    }

    private static LdapName parseTrustedDn(String value) {
        try {
            return new LdapName(value);
        } catch (InvalidNameException ex) {
            throw new IllegalStateException(
                    "Misconfigured LDAP branch", ex);
        }
    }
}
```

Service call example:

```java
service.create(new GroupDirectoryService.NewGroup(
        "developers",
        List.of(
                "uid=alice,ou=people,dc=example,dc=org",
                "uid=bob,ou=people,dc=example,dc=org"
        )
));
```

After validation, the prepared entry has:

```text
Relative DN: cn=developers,ou=groups
objectClass: top, groupOfNames
cn: developers
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
```

Key things to note about the example:

- All count/size limits are checked **before** `ldapTemplate.bind(...)`. On failure, the service sends no entry creation request.
- `LinkedHashSet<LdapName>` deduplicates only under Java/JNDI DN equality; it **does not claim** to catch every pair of values the LDAP server's matching rule considers equivalent. The directory may still reject normalized duplicates.
- The validated list is used solely to build `member`; no arbitrary `Map<String,Object>` is turned into LDAP attributes.
- `member` values are **full DNs** referencing users, whereas the group's DN passed to `LdapTemplate` is **relative to the `ContextSource` base**. Never confuse the two contexts.
- The total UTF-8 limit measures the **prepared values**, excluding ASN.1/LDAP encoding overhead, attribute names, the entry DN, or the entire request envelope. The server may still reject a request even if all three application limits pass.

## 4. Updating Multi-Valued Attributes: Add, Remove, or Replace All?

LDAP supports multiple attribute modification modes. In JNDI and Spring LDAP, these can be expressed using `ModificationItem`:

| Modification Mode | Meaning | Example with `member` | Risk to Control |
| --- | --- | --- | --- |
| `ADD_ATTRIBUTE` | Add one or more values | Add `uid=carol,...` to group | Existing value may error; may exceed member count limit |
| `REMOVE_ATTRIBUTE` | Remove attribute or specified values | Remove Bob's exact DN | Removing the **last value** of a `MUST` attribute can violate schema |
| `REPLACE_ATTRIBUTE` | Replace existing values with a new set | Replace member list | Can overwrite concurrent changes; new list must still be valid |

**Important warning:** Removing all `member` values from a `groupOfNames` entry usually violates its `MUST` constraint. If business requirements allow empty groups, design an appropriate model; do not assume sending an empty `member` will be accepted by the server.

### 4.1. Adding a Single Value with `ModificationItem`

After validating the member DN and business permissions, you can send an incremental change instead of reading and overwriting the entire list:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.support.LdapNameBuilder;

LdapName relativeGroupDn = LdapNameBuilder.newInstance()
        .add("ou", "groups")
        .add("cn", "developers")
        .build();

String checkedMemberDn =
        "uid=carol,ou=people,dc=example,dc=org";

ModificationItem addMember = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", checkedMemberDn)
);

ldapTemplate.modifyAttributes(
        relativeGroupDn, new ModificationItem[] { addMember });
```

This **illustrates the API call**: in a real system, `checkedMemberDn` must pass DN validation, byte limits, authorization checks, and group rules before calling `modifyAttributes`. Never let callers submit arbitrary `ModificationItem` objects.

To delete **one specific value**, `REMOVE_ATTRIBUTE` must include the exact value to delete; omitting the value can mean deleting the entire attribute. For `groupOfNames`, removing the last member is typically rejected by the server due to missing `member`.

### 4.2. Is the 200-Member Limit Guaranteed Under Concurrent Updates?

**No**, if the application merely runs "read current count → compare with 200 → send ADD". Two requests can concurrently observe 199 members, both pass validation, and both add a member, pushing the total past 200 unless the directory enforces that limit.

Options depending on requirements:

1. Enforce a constraint on the directory side if the LDAP product supports and configures such a limit.
2. Use conditional updates/version control mechanisms actually supported by the server, or serialize writes through a single trusted writer.
3. Design retry and conflict-handling strategies against fresh state rather than assuming a prior read creates a multi-operation LDAP transaction.

`ADD_ATTRIBUTE` generally avoids overwriting the whole list like `REPLACE_ATTRIBUTE` does, but **does not itself make the total member cap atomic**. Local checks cut down invalid requests; limits that must hold under contention must be enforced at a layer that controls write state.

## 5. LDAP Errors Related to Multi-Valued Attributes and Sizes

Exceeding local limits should be returned as input/business validation errors before I/O. Once sent to the server, errors depend on schema, ACLs, and actual constraints:

| Symptom | Possible Result | Interpretation |
| --- | --- | --- |
| Writing multiple values to a `SINGLE-VALUE` schema attribute | `constraintViolation` or server-specific schema error | Invalid multiplicity |
| Creating `groupOfNames` without `member` | `objectClassViolation` | `MUST` violation |
| Re-adding a value the server treats as already present | `attributeOrValueExists` | Duplicate under server matching rules |
| Removing a value that does not exist | `noSuchAttribute` or operation/server-dependent response | Requested change cannot be applied as specified |
| Value violates schema/plugin constraint | `constraintViolation` or another appropriate error | Inspect actual directory constraint |
| Lacking permission to modify `member` | `insufficientAccessRights` | ACL/LDAP identity error |
| Server request-size or resource limit exceeded | Admin/resource error, sometimes closing the connection depending on server | Do not automatically assume it is the same "member count" error |

Useful LDAP numeric codes to recognize: `constraintViolation=19`, `attributeOrValueExists=20`, `noSuchAttribute=16`, `objectClassViolation=65`, `insufficientAccessRights=50`. Do not mechanically map all of them to HTTP `400`: schema profile bugs, service account ACL errors, and infrastructure limits have different owners.

**Distinguish clearly from search size limits:** LDAP result code `sizeLimitExceeded=4` usually refers to **the maximum number of entries returned in a search result**, not "`member` attribute has too many values." Limits on `member` depend on schema, server policy, and how the API prepares data.

## 6. Testing Validation and Real Operations

### 6.1. Unit Test: Empty List or Invalid DN Must Stop Before I/O

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class GroupDirectoryServiceTest {
    @Test
    void emptyMembersNeverCallLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new GroupDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(
                        new GroupDirectoryService.NewGroup(
                                "developers", List.of())));

        verifyNoInteractions(template);
    }

    @Test
    void memberOutsideAllowedBranchNeverCallsLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new GroupDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(
                        new GroupDirectoryService.NewGroup(
                                "developers",
                                List.of("uid=alice,ou=admins,dc=example,dc=org"))));

        verifyNoInteractions(template);
    }
}
```

### 6.2. Unit Test: Valid Entry Has the Exact Expected `member` Count

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.List;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.LdapTemplate;

class GroupAttributesTest {
    @Test
    void createsGroupWithTwoMemberValues() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new GroupDirectoryService(template);
        service.create(new GroupDirectoryService.NewGroup(
                "developers",
                List.of(
                        "uid=alice,ou=people,dc=example,dc=org",
                        "uid=bob,ou=people,dc=example,dc=org"
                )));

        ArgumentCaptor<Name> dnCaptor =
                ArgumentCaptor.forClass(Name.class);
        ArgumentCaptor<Attributes> attrsCaptor =
                ArgumentCaptor.forClass(Attributes.class);

        verify(template).bind(
                dnCaptor.capture(), isNull(), attrsCaptor.capture());

        assertEquals("cn=developers,ou=groups",
                dnCaptor.getValue().toString());
        assertEquals(2, attrsCaptor.getValue().get("member").size());
    }
}
```

This test verifies the **prepared** value count. It does not validate the target server's LDAP schema, ACLs, or size limits; those require integration tests.

### 6.3. Recommended Test Case Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Group with two valid member DNs | `bind` receives `member` with two values |
| `memberDns=null` or empty list | Rejected before I/O |
| List exceeding 200 values | Rejected before I/O without parsing all DNs |
| Single DN exceeding 1,024 UTF-8 bytes | Rejected before I/O |
| Total member size exceeding 64 KiB | Rejected before I/O |
| DN with invalid syntax or outside `ou=people` | Rejected before I/O |
| Two DNs equal under `LdapName.equals` | Duplicate rejected on client |
| Two DNs treated as duplicate by server but not detected by client | LDAP server may reject; handle duplicate error |
| Writing 2 values to a `SINGLE-VALUE` attribute per test schema | LDAP server rejects, mapper reports proper error |
| Removing last member from `groupOfNames` | Server rejects if violating `MUST` |
| Two concurrent requests adding members near the 200 cap | Reveals non-atomic limit if only pre-checked; test chosen enforcement mechanism |
| Server accepts entry while API/gateway payload limits differ | Monitor and tune application thresholds |

## 7. Validating When Using `LdapClient` or ODM

The same policies apply regardless of which adapter performs I/O:

- **`LdapTemplate`**: build `Attributes` and `ModificationItem` after validation; avoid passing client-constructed structures directly.
- **`LdapClient`**: still must validate lists, individual values, and size limits before executing operations. The fluent API has no automatic knowledge of a "max 200 members" business rule.
- **ODM**: Java fields like `List<String>` or `Set<String>` can map to multi-valued attributes, but mapping alone does not resolve ordering, duplicates under LDAP matching rules, schema `SINGLE-VALUE` constraints, or multi-writer conflicts.

When reading entries via a mapper, do not assume `attribute.get()` suffices for every attribute. For multi-valued attributes, iterate over all values using the corresponding API and check types; likewise, never infer privileges or roles from value ordering. Some attributes may be absent due to ACLs even though the server stores the data.

For personal data or identifying information, avoid logging entire member lists. Log the operation name, entry type, value count, sanitized size, and correlation ID instead of full DNs or sensitive attributes.

## 8. Pre-LDAP Call Checklist

- [ ] Identified which attributes are **multi-valued** and which are `SINGLE-VALUE` in the real schema.
- [ ] Distinguished `MUST/MAY` from multiplicity constraints and business policies.
- [ ] Enforced min/max value counts and checked `null`, blank elements, and data types.
- [ ] Clearly defined limit units: code points, UTF-16 units, UTF-8 bytes, or explicit syntax/schema constraints.
- [ ] Validated **each value**, **combined values**, and request/entry limits at appropriate layers.
- [ ] For DNs, parsed with `LdapName`, verified subtree/RDN, and only then added to attributes.
- [ ] Detected duplicate values in the request while still handling server-side matching rules and duplicate errors.
- [ ] Avoided relying on LDAP value ordering to infer priority or business semantics.
- [ ] Chose `ADD`/`REMOVE`/`REPLACE` appropriately; checked **post-modify** entry state, especially when deleting `MUST` values.
- [ ] Never assumed pre-modify count checks enforce limits under concurrent writes.
- [ ] Distinguished attribute value count limits from **search size limits**.
- [ ] Tested pre-I/O input rejection and ran integration tests against a directory with matching schema/ACLs.

**Key takeaway:** Multi-valued validation must inspect **count, individual value structure, duplicates, and total size**, while the LDAP schema governs attribute types and enforced constraints. Preparing clean data before `LdapTemplate`/`LdapClient` catches mistakes early; the LDAP server remains responsible for matching rules, permissions, and entry state at write time.
