# Creating Groups and Updating Members via Selective Modification

In LDAP, a group is typically stored as an **entry** with a multi-valued attribute holding the DN of each member. An operation like "add Minh to the Engineering group" only needs to **add a single value to the `member` attribute**; "remove Lan from the group" only needs to **delete that single value**. If an application replaces the entire member list for these small changes, concurrent updates by others can be overwritten and unrelated attributes can be affected.

This lab belongs to the **Practice** chapter of `SPRING_DATA_LDAP`. You will create a `groupOfNames` group, use Spring Data LDAP and `LdapTemplate` to manage entries in the directory tree, perform **LDAP Modify with `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE`**, design a safe API, and test against a directory with real schemas and ACLs.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Distinguish **user** entries (`inetOrgPerson`) from **group** entries (`groupOfNames`), and understand `member`, DN, RDN, and `objectClass`.
- Create a valid group with `cn` and an initial member; avoid trying to create an empty `groupOfNames`.
- Add and remove **a specific member** via LDAP Modify without calling `REPLACE_ATTRIBUTE` on the entire list.
- Construct DNs using `LdapNameBuilder`; keep **full DNs** for `member` values even when `ContextSource` uses a relative base DN.
- Handle duplicate additions, nonexistent members, removing the last member, ACL permissions, and repeated idempotent requests.
- Encapsulate the logic in a Java service and API, then verify changes using LDIF and `ldapsearch`.
- Recognize the limitations of read-then-write under concurrent requests and the role of integration tests.

The environment assumes Java 17+, a Spring Boot version compatible with Spring Data LDAP, and an LDAP server supporting the `inetOrgPerson` and `groupOfNames` schemas. DNs and the `example.org` domain are illustrative data.

## 2. Problem Statement and LDAP Tree

An internal system has two users, `lan` and `minh`, under `ou=people`. An administrator wants to create the `engineering` group with Lan as the initial member, then add Minh, and finally remove Lan.

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    └── cn=engineering
~~~

Full DNs:

~~~text
uid=lan,ou=people,dc=example,dc=org
uid=minh,ou=people,dc=example,dc=org
cn=engineering,ou=groups,dc=example,dc=org
~~~

Here:

| Concept | In this lab | Role |
| --- | --- | --- |
| User DN | `uid=lan,ou=people,dc=example,dc=org` | Identifies a member entry. |
| Group DN | `cn=engineering,ou=groups,dc=example,dc=org` | Identifies the group entry to be modified. |
| Group RDN | `cn=engineering` | The group's name component directly under `ou=groups`. |
| Group `objectClass` | `groupOfNames` | Specifies the schema requiring `cn` and `member`. |
| `member` | Full DN of the user | Multi-valued attribute representing membership. |

Expected state after each step:

| Operation | Expected `member` values |
| --- | --- |
| Create group with Lan | `uid=lan,ou=people,dc=example,dc=org` |
| Add Minh | Lan's DN **and** Minh's DN |
| Remove Lan | Only Minh's DN remains |
| Repeat request to add Minh | No extra entry or duplicate value created |
| Attempt to remove Minh (last member) | Rejected per `groupOfNames` group rules |

## 3. Choosing the Right objectClass and Member Attribute

According to RFC 4519, `groupOfNames` is a **STRUCTURAL object class** inheriting from `top` with the following requirements:

~~~text
objectClass: top
objectClass: groupOfNames

MUST: cn, member
MAY:  description, owner, ou, o, seeAlso, businessCategory, ...
~~~

It requires **at least one `member` value**. LDAP servers generally reject a `groupOfNames` entry that has `cn` without any `member`, as that violates the schema. If the business genuinely requires empty groups, choose a supporting model/extension and verify the server schema; do not insert a dummy DN just to bypass the schema without an explicit policy.

Other group models:

| Object class | Member attribute | Key distinction |
| --- | --- | --- |
| `groupOfNames` | `member` | Each value is a DN; `cn` and `member` are required. |
| `groupOfUniqueNames` | `uniqueMember` | Separate schema supporting Name and Optional UID syntax; attribute names cannot be swapped arbitrarily. |
| `posixGroup` | `memberUid` (in many implementations) | Typically a login ID, **not a DN**; depends on the server's POSIX schema. |

In this lab, use **`groupOfNames` + `member`** throughout. `memberOf` on user entries is **not automatically guaranteed by standard LDAP**; it may be a computed attribute or overlay provided by specific directories. Read the group entry to determine membership unless you have verified your server's `memberOf` mechanism.

### Why store the full DN?

If `spring.ldap.base` is `dc=example,dc=org`, Spring can use a **relative DN** when targeting the group entry, such as `cn=engineering,ou=groups`. However, the value of the `member` attribute must be the **referenced object's full DN in the directory**, for example:

~~~ldif
member: uid=lan,ou=people,dc=example,dc=org
~~~

Storing only `member: uid=lan` usually fails to reference the intended user. Do not confuse the **DN used to locate an entry** (which can be relative to the context base) with the **value of the `member` attribute** (which requires the full DN).

## 4. Preparing the LDIF Fixture

Assume the naming context `dc=example,dc=org` already exists. Load a fixture containing the users and two OUs as follows:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Tran Van Minh
sn: Tran
mail: minh@example.org
~~~

**Do not create `cn=engineering` in this fixture**; the exercise creates the group through `LdapTemplate`. To reset the lab, delete only the test group or spin up a clean lab directory. Never run Create/Modify/Delete operations against real HR profiles.

The application needs a service account with privileges to read users, search groups, create groups, and modify `member` under `ou=groups`. Permissions are enforced by server ACLs; never assume an account with read access also has write access.

## 5. Configuring Spring Boot and LDAP Connection

Add `spring-boot-starter-data-ldap` and `spring-boot-starter-web`; add `spring-boot-starter-validation` if you want to use `@Valid`. Use Spring Boot's BOM dependency management to keep Spring Data LDAP and Spring LDAP aligned.

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-group-manager,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
~~~

- `spring.ldap.base` sets the root so `LdapTemplate` operations can use relative DNs.
- `spring.ldap.username` is the **service account** executing LDAP operations, not the HTTP caller's identity.
- Password comes from the `LDAP_BIND_PASSWORD` environment secret, never hardcoded in source.
- Use LDAPS or StartTLS **completed before Simple Bind**, verifying certificates and hostname. This example uses LDAPS.
- When deploying the API, authenticate and authorize HTTP callers separately, for example with Spring Security.

### Data Flow

~~~mermaid
flowchart LR
    A["REST Client: groupId, uid"] --> B["DTO + Validation"]
    B --> C["GroupMembershipService"]
    C --> D["Build DN with LdapNameBuilder"]
    D --> E["LdapTemplate.bind / modifyAttributes"]
    E --> F["LDAP: cn=engineering"]
    F --> G["Schema + ACL"]
    H["Verify with ldapsearch"] --> F
~~~

## 6. Designing the API and DTOs Around Business Intent

A simple REST interface:

| HTTP request | Meaning | Success response |
| --- | --- | --- |
| `POST /api/v1/groups` | Create a group with its initial member. | `201 Created` |
| `PUT /api/v1/groups/{groupId}/members/{uid}` | Ensure the user belongs to the group. | `204 No Content` |
| `DELETE /api/v1/groups/{groupId}/members/{uid}` | Ensure the user is no longer in the group. | `204 No Content`, except when removing the last member. |

Example group creation request:

~~~http
POST /api/v1/groups
Content-Type: application/json

{
  "groupId": "engineering",
  "firstMemberUid": "lan"
}
~~~

Clients may only send the group ID and user ID, **never raw DNs, `objectClass`, or the full `member` list**. The service is responsible for choosing the OU and converting UIDs to DNs.

`api/CreateGroupRequest.java`:

~~~java
package com.example.directory.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record CreateGroupRequest(
        @NotBlank
        @Pattern(regexp = "[a-z][a-z0-9-]{1,31}")
        String groupId,

        @NotBlank
        @Pattern(regexp = "[a-z][a-z0-9._-]{1,31}")
        String firstMemberUid
) {}
~~~

The regex is a **lab convention**, not a universal limit for all LDAP DNs. `@Valid` validates HTTP requests; the service still validates inputs because it may be invoked from schedulers, CLI commands, or tests that bypass the controller.

## 7. Building Relative and Full DNs

`LdapNameBuilder` constructs DNs structurally, avoiding string concatenation with untrusted values.

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

// Relative DN against base dc=example,dc=org:
Name groupRelativeDn = LdapNameBuilder
        .newInstance("ou=groups")
        .add("cn", "engineering")
        .build();

// Full DN used as member attribute value:
Name memberFullDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();
~~~

Result:

~~~text
groupRelativeDn = cn=engineering,ou=groups
memberFullDn    = uid=lan,ou=people,dc=example,dc=org
~~~

When running `ldapTemplate.bind(groupRelativeDn, ...)`, Spring LDAP resolves the entry relative to the configured base. By contrast, `memberFullDn.toString()` is an **attribute value** that must include all DN components.

**Filter escaping and DN escaping differ:** use `LdapNameBuilder` for DNs and `LdapQueryBuilder` for filters. Never concatenate `"cn=" + groupId + ",ou=groups"` or `"(uid=" + userInput + ")"` from HTTP requests.

## 8. Why ModificationItem Instead of Overwriting the List?

A group right after creation:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
~~~

When adding Minh, you only need:

~~~text
ADD_ATTRIBUTE member = uid=minh,ou=people,dc=example,dc=org
~~~

After adding, the entry contains both Lan and Minh.

When removing Lan, you only need:

~~~text
REMOVE_ATTRIBUTE member = uid=lan,ou=people,dc=example,dc=org
~~~

After removal, the entry still contains Minh.

### Comparing Three Update Approaches

| Approach | Effect on `member` | When appropriate? |
| --- | --- | --- |
| `ADD_ATTRIBUTE` with one DN | Adds **a single value** to the multi-valued attribute. | Adding one user to a group. |
| `REMOVE_ATTRIBUTE` with one DN | Removes **that exact value**. | Removing one user from a group. |
| `REPLACE_ATTRIBUTE` with full list | Replaces the entire set of values with a new list. | Only when business intent is to replace the whole group and concurrency is controlled. |

Never use `REPLACE_ATTRIBUTE` when you only want to add or remove a single member. Reading all `member` values, editing one element in Java, and overwriting the entire list risks **lost updates** from concurrent requests arriving in between.

Individual Modify operations are processed by the server as **a single LDAP Modify operation**, though multiple separate Search + Modify calls do not automatically form an isolated multi-step transaction.

## 9. Implementing GroupMembershipService with LdapTemplate

The service below covers the core steps: building DNs, checking the user entry, creating a group, reading `member`, and selectively adding/removing members. The code targets Spring Boot 3+ and Spring LDAP with `LdapTemplate` supporting `bind`, `lookup`, and `modifyAttributes`.

`service/GroupMembershipService.java`:

~~~java
package com.example.directory.service;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.ldap.AttributeInUseException;
import org.springframework.ldap.NoSuchAttributeException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GroupMembershipService {

    private static final Pattern GROUP_ID =
            Pattern.compile("[a-z][a-z0-9-]{1,31}");
    private static final Pattern USER_ID =
            Pattern.compile("[a-z][a-z0-9._-]{1,31}");

    private final LdapTemplate ldapTemplate;
    private final String baseDn;

    public GroupMembershipService(
            LdapTemplate ldapTemplate,
            @Value("${spring.ldap.base}") String baseDn) {
        this.ldapTemplate = ldapTemplate;
        this.baseDn = baseDn;
    }

    public void createGroup(String groupId, String firstMemberUid) {
        validateIds(groupId, firstMemberUid);
        requireUser(firstMemberUid);

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("groupOfNames");
        attrs.put(classes);
        attrs.put("cn", groupId);
        attrs.put("member", fullUserDn(firstMemberUid).toString());

        // Create entry: call LdapTemplate.bind (not the BindRequest
        // used to authenticate an LDAP connection).
        ldapTemplate.bind(relativeGroupDn(groupId), null, attrs);
    }

    public void addMember(String groupId, String uid) {
        validateIds(groupId, uid);
        requireUser(uid);

        Name groupDn = relativeGroupDn(groupId);
        Name memberDn = fullUserDn(uid);

        // PUT means "ensure present": if already a member, do not write.
        if (members(groupDn).contains(memberDn)) {
            return;
        }

        ModificationItem addOne = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", memberDn.toString()));

        try {
            ldapTemplate.modifyAttributes(
                    groupDn, new ModificationItem[] { addOne });
        } catch (AttributeInUseException duplicate) {
            // Handle race condition: another request just added the same DN.
            if (!members(groupDn).contains(memberDn)) {
                throw duplicate;
            }
        }
    }

    public void removeMember(String groupId, String uid) {
        validateIds(groupId, uid);

        Name groupDn = relativeGroupDn(groupId);
        Name memberDn = fullUserDn(uid);
        List<Name> current = members(groupDn);

        // Idempotent DELETE: if not a member, no change is needed.
        if (!current.contains(memberDn)) {
            return;
        }

        // groupOfNames must keep at least one member.
        if (current.size() == 1) {
            throw new LastMemberNotAllowed();
        }

        ModificationItem removeOne = new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("member", memberDn.toString()));

        try {
            ldapTemplate.modifyAttributes(
                    groupDn, new ModificationItem[] { removeOne });
        } catch (NoSuchAttributeException missing) {
            // Another request just removed the same DN: recheck current state.
            if (members(groupDn).contains(memberDn)) {
                throw missing;
            }
        }
    }

    // Use relative DN because ContextSource already has baseDn.
    private Name relativeGroupDn(String groupId) {
        return LdapNameBuilder.newInstance("ou=groups")
                .add("cn", groupId)
                .build();
    }

    private Name relativeUserDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    // member attribute values MUST contain the full DN.
    private Name fullUserDn(String uid) {
        return LdapNameBuilder.newInstance(baseDn)
                .add("ou", "people")
                .add("uid", uid)
                .build();
    }

    private void requireUser(String uid) {
        // DN-syntax member schema usually does not verify entry existence.
        ldapTemplate.lookup(
                relativeUserDn(uid),
                new String[] { "uid" },
                (AttributesMapper<String>) attrs -> {
                    Attribute attr = attrs.get("uid");
                    if (attr == null) {
                        throw new IllegalStateException(
                                "Cannot read uid of member entry");
                    }
                    return attr.get().toString();
                });
    }

    private List<Name> members(Name groupDn) {
        return ldapTemplate.lookup(
                groupDn,
                new String[] { "member" },
                (AttributesMapper<List<Name>>) attrs -> {
                    Attribute member = attrs.get("member");
                    if (member == null) {
                        // Do not treat ACL-hidden members as an empty group.
                        throw new IllegalStateException(
                                "Cannot read group members");
                    }

                    List<Name> names = new ArrayList<>();
                    NamingEnumeration<?> values = member.getAll();
                    try {
                        while (values.hasMore()) {
                            names.add(new LdapName(
                                    values.next().toString()));
                        }
                    } finally {
                        values.close();
                    }
                    return names;
                });
    }

    private static void validateIds(String groupId, String uid) {
        if (groupId == null || !GROUP_ID.matcher(groupId).matches()
                || uid == null || !USER_ID.matcher(uid).matches()) {
            throw new IllegalArgumentException(
                    "Invalid groupId or uid");
        }
    }

    public static class LastMemberNotAllowed
            extends RuntimeException {
    }
}
~~~

### Explaining the Design Decisions in Code

1. **Different DNs for group and user entries:** `relativeGroupDn` uses `ou=groups`; `relativeUserDn` uses `ou=people`. Both are relative to `spring.ldap.base`.
2. **`fullUserDn` is used for the `member` attribute:** the DN does not lose `dc=example,dc=org`.
3. **`requireUser` only confirms the entry is visible:** if missing, `LdapTemplate.lookup` throws the corresponding exception; the application can map it to 404. When ACLs hide `uid`, the code throws an error rather than claiming the user does not exist.
4. **Creation includes an initial member right away:** satisfies `MUST member` of `groupOfNames`.
5. **Add and Remove send a single `ModificationItem`:** does not replace the entire multi-valued attribute.
6. **`members(...)` uses `LdapName`:** compares DNs structurally rather than by raw strings that might differ in character formatting.
7. **Target-state idempotency:** repeating PUT or DELETE normally leaves the achieved state unchanged; if a duplicate write race occurs, handle the LDAP outcome explicitly.
8. **No automatic multi-step transaction:** checking user existence, reading members, and Modify are separate requests. Others may modify the directory between requests.

**Important limitation:** `members` requires a service account Bind DN permitted to read the `member` attribute. If ACLs hide some values, the "last member" check can be inaccurate; enforce group management using an account authorized to view the full group and **rely on the server schema** at the Modify step.

### Race Condition When Removing the Last Member

Suppose a group has two members A and B. Request 1 reads both values and prepares to remove A; request 2 also reads both values and prepares to remove B. Both `size > 1` checks pass at read time. However, once one request succeeds, the remaining request will be rejected by the server because removing the final `member` value violates the schema.

Therefore, **Java checks provide clear feedback, while the server schema is the final safeguard**. You cannot rely on a read-then-delete sequence as a concurrency lock. Catch/map `objectClassViolation` errors to an appropriate conflict status and test under concurrency.

## 10. Creating the Controller and HTTP Error Handling

`web/GroupController.java`:

~~~java
package com.example.directory.web;

import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.directory.api.CreateGroupRequest;
import com.example.directory.service.GroupMembershipService;

@RestController
@RequestMapping("/api/v1/groups")
public class GroupController {

    private final GroupMembershipService groups;

    public GroupController(GroupMembershipService groups) {
        this.groups = groups;
    }

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateGroupRequest request) {
        groups.createGroup(
                request.groupId(), request.firstMemberUid());
        URI location = URI.create(
                "/api/v1/groups/" + request.groupId());
        return ResponseEntity.created(location).build();
    }

    @PutMapping("/{groupId}/members/{uid}")
    public ResponseEntity<Void> add(
            @PathVariable String groupId,
            @PathVariable String uid) {
        groups.addMember(groupId, uid);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{groupId}/members/{uid}")
    public ResponseEntity<Void> remove(
            @PathVariable String groupId,
            @PathVariable String uid) {
        groups.removeMember(groupId, uid);
        return ResponseEntity.noContent().build();
    }
}
~~~

The controller accepts **business IDs**, never an arbitrary `memberDn`. Endpoints that mutate groups must sit behind HTTP authentication and authorization: for example, only administrators of a group may add or remove its members.

Note that `@Valid` applies only to the POST request record; the two path variables in PUT/DELETE are validated by regex in the service. Clients cannot directly target `ou=admins` or arbitrary subtrees.

### Suggested Error Mapping Conventions

| Outcome | HTTP | Handling |
| --- | --- | --- |
| Valid group creation | 201 | Includes `Location` header pointing to the newly created group. |
| PUT/DELETE completed or already in desired state | 204 | Empty body. |
| Invalid ID format | 400 | Reject before constructing a DN. |
| User or group does not exist | 404 | Map `NameNotFoundException` per use case. |
| Duplicate group DN on creation | 409 | Map `NameAlreadyBoundException`. |
| Removing the last member | 409 | Map `LastMemberNotAllowed` or the corresponding schema error. |
| LDAP permission error | 403 or appropriate domain code | Log internally without leaking sensitive DNs/ACLs. |
| Timeout or directory unreachable | 503 | Never falsely report a member as "not present". |

Your project's `@RestControllerAdvice` should map specific exceptions according to your API contract. Never return raw LDAP exceptions/messages containing service DNs, stack traces, or sensitive details to clients.

## 11. Verifying with ldapsearch and ldapmodify

You can inspect results independently of Java using LDAP CLI tools. These commands use **LDAPS**, requiring a valid certificate and trusted CA configuration depending on your environment.

Read the group:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-group-manager,ou=service,dc=example,dc=org" -W \
  -b "cn=engineering,ou=groups,dc=example,dc=org" -s base \
  "(objectClass=groupOfNames)" \
  dn objectClass cn member
~~~

After creating the group, only Lan's `member` value is present. After PUT adding Minh, **two `member` values** are present.

### Selective Modify LDIF: Adding One Member

An LDAP Modify change file:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=minh,ou=people,dc=example,dc=org
-
~~~

This is the protocol-level equivalent of `DirContext.ADD_ATTRIBUTE` for a specific value. With `ldapmodify`, apply this LDIF using an account with group-write permissions; apply it **only once** while the entry does not yet include Minh, or the server will report that the value already exists.

### Selective Modify LDIF: Removing One Member

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
changetype: modify
delete: member
member: uid=lan,ou=people,dc=example,dc=org
-
~~~

This is the equivalent of `DirContext.REMOVE_ATTRIBUTE` with **a single value**. **Do not delete the entire `member` attribute** of a `groupOfNames` group, because that attribute is mandatory. When only Lan remains, add another valid member before removing Lan, or switch the workflow to deleting the entire group if business rules allow.

### Command to Re-read After Changes

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-group-manager,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s one \
  "(&(objectClass=groupOfNames)(cn=engineering))" \
  dn cn member
~~~

Do not rely on the output ordering of `member` values: LDAP does not guarantee value ordering in multi-valued attributes by default. Compare **sets of DNs**, not positional string output.

## 12. Integration Testing Against a Real Directory

Unit tests and mocks can verify that code calls `modifyAttributes` with the right `ModificationItem`, but only a real or embedded LDAP server with the corresponding schema can verify `objectClassViolation`, DN matching rules, and ACLs.

A practical test plan:

1. Initialize a test directory with `dc=example,dc=org`, `ou=people`, `ou=groups`, and two users with deterministic DNs.
2. Configure `spring.ldap.base` and a service account with group write permissions in the test scope.
3. Call `createGroup("engineering","lan")`, read back the group, and verify there is exactly one member.
4. Call `addMember("engineering","minh")` and verify the group contains both Lan and Minh.
5. Call `addMember("engineering","minh")` again and verify there are no duplicate values or errors.
6. Call `removeMember("engineering","lan")` and verify only Minh remains.
7. Call `removeMember("engineering","lan")` again and verify the state is unchanged.
8. Call `removeMember("engineering","minh")` and expect rejection because the group would become empty.
9. Verify that other attributes (`cn`, `description`, `objectClass`) remain untouched by membership modifications.
10. Clean up the test group after the test; do not delete shared OUs or shared data.

### JUnit 5 Test Template

The example below focuses on verifying the create/add/remove flow and assumes each test uses an isolated directory or resettable fixture:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashSet;
import java.util.Set;

import javax.naming.directory.Attribute;
import javax.naming.NamingEnumeration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
class GroupMembershipIntegrationTest {

    @Autowired GroupMembershipService service;
    @Autowired LdapTemplate ldapTemplate;

    private Set<String> memberDns(String groupId) {
        return ldapTemplate.lookup(
                "cn=" + groupId + ",ou=groups",
                new String[] { "member" },
                (AttributesMapper<Set<String>>) attrs -> {
                    Set<String> result = new HashSet<>();
                    Attribute member = attrs.get("member");
                    NamingEnumeration<?> values = member.getAll();
                    try {
                        while (values.hasMore()) {
                            result.add(values.next().toString());
                        }
                    } finally {
                        values.close();
                    }
                    return result;
                });
    }

    @Test
    void selectivelyModifiesOnlyRequestedMembers() {
        service.createGroup("engineering", "lan");
        String lan = "uid=lan,ou=people,dc=example,dc=org";
        String minh = "uid=minh,ou=people,dc=example,dc=org";

        assertEquals(Set.of(lan), memberDns("engineering"));

        service.addMember("engineering", "minh");
        service.addMember("engineering", "minh");
        assertEquals(Set.of(lan, minh), memberDns("engineering"));

        service.removeMember("engineering", "lan");
        service.removeMember("engineering", "lan");
        assertEquals(Set.of(minh), memberDns("engineering"));

        assertThrows(
                GroupMembershipService.LastMemberNotAllowed.class,
                () -> service.removeMember("engineering", "minh"));

        assertEquals(Set.of(minh), memberDns("engineering"));
    }
}
~~~

In this test, `groupId` is a test-controlled constant; in production code, **never concatenate DNs from request input** like the simple helper in this test. Tests should create and delete fixtures in setup/teardown, or use distinct group names across runs to avoid `Already exists`.

### Extended Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Create group with valid member | Has `cn`, valid `objectClass` chain, and exactly one `member`. |
| Create group with nonexistent `firstMemberUid` | Clear API error; no dangling reference DN created. |
| Create group without `member` | Rejected by LDAP server due to `groupOfNames` schema. |
| Create group with an existing DN | No overwrite; returns conflict. |
| Add a member not yet in the group | Only one `member` value is added. |
| Add a member already in the group | Idempotent PUT; state unchanged. |
| Remove one member from a multi-member group | Only the targeted DN is removed. |
| Remove a user not in the group | Idempotent DELETE; state unchanged. |
| Remove the last member | Rejected; group retains at least one `member`. |
| Concurrent PUT/DELETE | No unintended lost updates; conflicts/schema exceptions and final state handled cleanly. |
| Account lacks MODIFY privilege | Denied by ACL; never escalates privileges. |
| LDAP disconnected | Never reports false success; inspect state before retrying. |
| User DN changed | Check whether `member` is updated by a referential-integrity overlay. |
| Mismatched Spring base DN | Fails with naming error or targets wrong branch; never rewrites into client-supplied DN. |
| Special characters in ID | Blocked by validation or properly escaped by DN builder API. |
| Other group attributes | Preserved intact after each individual Modify. |

## 13. Identity and DN Change Considerations

The `member` attribute stores a **DN**, not an immutable account identifier. If user `uid=lan` is moved to another OU or has their RDN renamed, the new DN will no longer match the DN stored in the group.

Some directories support **referential integrity** overlays/plugins to update referencing DNs on Rename/Move/Delete; many directories do not enable this by default. Therefore:

- Define a clear policy for renaming/moving user DNs.
- Check whether your LDAP server has an overlay/feature to keep `member` attributes updated.
- Before and after a Rename, verify that groups still point to existing DNs.
- If managed by the application, build a reconciliation process to update references and handle partial failures.

**Never assume** that once `requireUser(...)` passes, the DN is guaranteed to exist until Modify completes. A user may be deleted or renamed between two requests; standard LDAP does not lock across an entire Java workflow.

## 14. When to Use Repository or ODM

Spring Data LDAP repositories are convenient for querying and mapping groups to Java entities:

~~~java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = { "top", "groupOfNames" }
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<Name> members;

    // Getters/setters in a real implementation.
}
~~~

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {
}
~~~

Using `Set<Name>` represents `member` as a set of DNs rather than treating it as a single string. Spring LDAP ODM can map DNs, but **how updates write back the entire set** depends on the call path and mapping configuration. Test this on your exact library version and directory server.

For the requirement **"add/remove a single DN"**, `LdapTemplate.modifyAttributes(Name, ModificationItem[])` remains the direct way to express the intent to **modify only a single value**, rather than loading an entity with `members`, mutating the `Set`, and calling `repository.save(...)` without concurrency control.

You do not have to use repositories for every operation if `LdapTemplate` expresses the domain intent more accurately. You can use repositories for reads/lookups while the service performs selective updates via the template.

## 15. Security, ACLs, and Operations

Group management directly affects application access control. Keep security boundaries explicit:

- **HTTP authentication and authorization:** a successful LDAP service Bind only authenticates the **service account**, not the caller of the REST API. Only users authorized to manage a group may PUT/DELETE members.
- **LDAP-level authorization:** the service account should only be granted read access to the necessary user entries and modify access to `member` on delegated groups. Avoid granting directory-wide admin rights.
- **TLS:** use LDAPS/StartTLS properly and verify certificates/hostnames; never send Simple Bind passwords over plaintext.
- **Never accept raw DNs from clients:** the app chooses the base/OU and constructs DNs with the DN builder API, preventing clients from modifying an admin group by supplying an arbitrary DN in `groupId`.
- **Search limits:** if looking up users by `uid`, use `LdapQueryBuilder.where("uid").is(value)`, escape values per RFC 4515, and restrict base/scope.
- **Audit group changes:** log the application actor, request ID, group, UID, operation, and outcome; never log passwords, tokens, or unnecessary personal attributes.
- **Rate limiting and abuse prevention:** prevent a client from triggering uncontrolled bulk Modify operations.
- **Verify `member` read visibility:** the service must be able to read all members if using "last member" detection logic. If ACLs restrict visibility, fail closed and rely on the server schema as the final check.
- **Do not treat `@Transactional` as an ACID guarantee:** Spring LDAP compensating transactions (if configured) only attempt best-effort rollback and do not provide isolation or reliable distributed transactions.

### Distinguishing Three Types of "Delete"

| Operation | Behavior |
| --- | --- |
| `REMOVE_ATTRIBUTE` with a single `member` value | Removes exactly one user from the group. |
| `REMOVE_ATTRIBUTE` without specifying a value | Can delete **the entire `member` attribute**, violating the `groupOfNames` schema. |
| `LdapTemplate.unbind(groupDn)` | Deletes **the entire group entry**; perform only when allowed by business rules and ACLs. |

**Note on `bind`/`unbind` naming:** in the `LdapTemplate` API, these are **entry creation/deletion** operations; do not confuse them with protocol-level Bind/Unbind used to authenticate and close an LDAP connection.

## 16. Extension Exercises

**Exercise 1 — Create a second group.** Create `qa-team` with Minh as its initial member. Verify every DN in `member` is a full DN pointing to the right entry under `ou=people`.

**Exercise 2 — Handle HTTP 409.** Write a `@RestControllerAdvice` translating `LastMemberNotAllowed`, `NameAlreadyBoundException`, and schema errors into clear messages; ensure service account DNs are never leaked.

**Exercise 3 — Handle concurrent removals.** Create a group with two members; run two concurrent remove requests and record which request is rejected by the directory. Never accept an empty `groupOfNames` group after both requests finish.

**Exercise 4 — Compare update strategies.** Build one test version using `REPLACE_ATTRIBUTE` for the full list and another using `ADD_ATTRIBUTE`. Have two clients add two different users concurrently and analyze the lost-update risk.

**Exercise 5 — Find a user's groups.** Use `LdapQueryBuilder` to construct an exact filter `(member=<full DN>)` from the DN built from `uid`, limit the base to `ou=groups`, and verify results using a read-authorized service account.

**Exercise 6 — DN rename and referential integrity.** Rename a user in the test directory, re-read `member`, and compare against your server's actual overlay/configuration behavior. Propose a workflow to handle groups pointing to nonexistent DNs.

## 17. Self-Assessment Questions

1. Why must `groupOfNames` have a `member` right when created?
2. How does `groupOfNames` differ from `groupOfUniqueNames` in its member attribute name?
3. Why must `member` values be full DNs even when `LdapTemplate` can use relative DNs?
4. How do `ADD_ATTRIBUTE` and `REPLACE_ATTRIBUTE` differ when two requests add members concurrently?
5. What must be specified in `REMOVE_ATTRIBUTE` to remove only a single member?
6. When removing the last member, what does the `groupOfNames` schema enforce?
7. Why might `memberOf` not appear on a user entry even when they belong to a group?
8. Does reading the current list before calling Modify completely prevent race conditions?
9. Why does PUT for adding a member fit an idempotent design?
10. How can you verify that updating membership does not alter `cn`, `objectClass`, or `description`?
11. If the directory blocks Simple Bind without TLS, what must the application change?
12. When should you use a repository versus `LdapTemplate.modifyAttributes(...)`?

**Key takeaway:** choose `groupOfNames` when representing groups with a set of `member` DNs; create groups with `cn` and at least one `member`; update using **`ADD_ATTRIBUTE` or `REMOVE_ATTRIBUTE` for a specific DN**. Use a DN builder, enforce ACL/TLS boundaries, check for the last member, and test concurrency—because selective modification reduces overwrite risk without automatically providing isolated multi-step transactions.

### References

- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `groupOfNames`, `groupOfUniqueNames`, `member`, and `uniqueMember`.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search/Modify and LDAP operations.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DNs and DN escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `bind`, `lookup`, and `modifyAttributes`.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): creating and modifying entries with LDAP.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): base LDAP path and `ContextSource`.
- [Spring LDAP — ODM](https://docs.spring.io/spring-ldap/reference/odm.html): mapping group entries and DN values.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and Java object integration.
