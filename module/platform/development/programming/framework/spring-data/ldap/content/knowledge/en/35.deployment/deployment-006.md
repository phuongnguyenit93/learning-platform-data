# Changing Schema or DN Structure While Multiple Application Versions Run Concurrently

> **Chapter:** Deployment  
> **Module:** `SPRING_DATA_LDAP` — accessing an LDAP directory via Spring Data LDAP, mapping hierarchical entries to Java entities, and using `LdapRepository`/`LdapTemplate` for queries and CRUD.

In systems deployed via **rolling updates**, canary, or blue–green deployments, multiple application versions can connect to the same LDAP directory simultaneously for a period of time. During that overlap, changing schema or moving entries to new DNs is no longer as simple as editing a Java annotation or changing a configuration value: an older version may still search the old branch, write attributes according to the old model, or expect a specific `objectClass`.

For example, an HR application stores employees directly under:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

The new version wants to organize employees into a dedicated OU:

~~~text
uid=lan,ou=employees,ou=people,dc=example,dc=org
~~~

If you immediately `rename` entries to the new DN, un-upgraded instances still using `userDnPatterns("uid={0},ou=people")` or `lookup("uid=lan,ou=people")` may fail to find the account. If you change the schema at the same time, old code can also fail when reading, updating, or writing back entries containing new attributes.

This lesson presents a controlled rollout approach: **compatible expansion → dual-format support → verified migration → switch read/write paths → retire the old model** (*expand–migrate–contract*). This is a design pattern, not a multi-entry transactional capability provided natively by LDAP.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **schema changes**, **DN/RDN changes**, **branch moves**, and **structural object class changes**.
2. Analyze compatibility between V1 and V2 versions running concurrently against one directory.
3. Design an **expand–migrate–contract** plan for new attributes and new DN structures.
4. Write an LDAP access layer supporting the transition phase without concatenating filters/DNs from unsafe strings.
5. Use `LdapTemplate.rename(...)` appropriately, recognizing risks to groups, ACLs, other applications, and replication.
6. Handle read fallbacks, write cutover, conflict checks, retries, and rollbacks.
7. Build a test matrix for multiple application versions running concurrently against a test directory.

## 2. Context: One Directory, Multiple Application Versions

Suppose the system has three kinds of consumers:

- **Application V1:** knows only employees under `ou=people` and reads `uid`, `cn`, `sn`, and `mail`.
- **Application V2:** supports the new business attribute `employeeNumber` and can look up both old and new DN structures.
- **Batch job:** queries or syncs groups using `member` and may still store old DNs in data and caches.

During a rolling deployment, instances can coexist:

~~~mermaid
flowchart TD
    LB["Load balancer / job scheduler"]
    LB --> A["Application V1<br/>knows only old DNs"]
    LB --> B["Application V2<br/>reads both structures"]
    A --> DIR["Shared LDAP directory"]
    B --> DIR
    JOB["Batch job / other service"] --> DIR
    DIR --> OLD["ou=people"]
    DIR --> NEW["ou=employees,ou=people"]
~~~

**Failure scenario:** a V2 instance moves `uid=lan` to `ou=employees` while V1 is still serving requests. V1 has no mechanism to look in the new location, so it returns `noSuchObject` or “not found,” even though the entry moved successfully.

**Subtler failure scenario:** V1 uses `repository.save(entity)` to write back an entire loaded entity. When V2 adds a new attribute, how V1 saves an entity unaware of that attribute can drop data, depending on library mappings and semantics. Never assume old entities automatically preserve unloaded fields.

The most important boundary: **sharing one directory does not mean every application version interprets the data the same way**.

## 3. Four Types of Changes Commonly Confused

| Change Type | Example | Primary Impact | Control Needed |
|---|---|---|---|
| **Add compatible attribute** | Using `employeeNumber` already allowed by schema | Old code must tolerate entries with the new field | Often deployable gradually if data is not dropped |
| **Add auxiliary object class** | Attaching a registered AUXILIARY class for extension fields | Clients reading/writing `objectClass`, schema/DIT content rules | Confirm class is permitted and old code preserves it |
| **Change DN location** | `uid=lan,ou=people` → `uid=lan,ou=employees,ou=people` | Lookups, search bases, group membership, DN caches, ACLs | High risk while V1 still uses old DNs |
| **Change structural class** | Switching model from `person` to another structural class | Schema rules and entry identity | Usually requires a dedicated migration; do not treat as an ordinary Modify |

**Specifically:** a standard LDAP entry has a **structural object class** fixed at creation time; you cannot arbitrarily change its structural class with a Modify command like editing `mail`. Many servers also expose `structuralObjectClass` as a server-managed operational attribute.

If changing the structural class chain is truly required, investigate server-supported migration approaches; you may need to create a new entry, transfer data/relationships, and swap in a controlled manner. **Changing a DN via `ModifyDN` does not transform the structural class into another class.**

## 4. Classifying Changes by Compatibility

Not every “additive” change is safe for older versions:

| Change | When Is It Backward-Compatible? | Cases Requiring Caution |
|---|---|---|
| Add an optional attribute already allowed by schema | V1 ignores unused attributes and does not strip them on write | V1 maps/serializes `objectClass` or performs incompatible whole-entry saves |
| Register a new attribute type | Only adds schema definition; V1 does not rely on that name | Wrong OID or altering an existing definition currently in use |
| Add an auxiliary class to entries | V1 can read and preserve the new `objectClass` | V1 asserts a hardcoded class list or overwrites `objectClass` |
| Start writing the new attribute | V1 reads cleanly, does not drop the value, and does not misinterpret it | V1 overwrites the entry and drops the new field |
| Make the new attribute mandatory on all entries | Every producer, consumer, and existing entry is compatible | V1 still creates entries missing the new MUST attribute |
| Move entries to a new OU | No V1 reads old DNs anymore, or a proven compatibility layer exists | V1 uses old `lookup`/DN patterns or groups reference old DNs |
| Remove old attributes/OU | Every consumer has stopped using them | Batch jobs or rollback candidates still depend on them |
| Change RDN `uid` | Identity updates, group refs, caches, and external IDs are coordinated | External systems store DN/username as an immutable key |

**Backward compatibility** does not only mean “V2 can read V1 data.” While both versions run concurrently, also verify:

- Can V1 **read data written by V2**?
- Can V1 **safely write to an entry extended by V2**?
- Can V2 **read old data**?
- Will V2 data still work if you **roll back** to V1?
- Do consumers outside the web service use old DNs, attributes, or group references?

## 5. The Expand–Migrate–Contract Strategy

A risk-reducing roadmap splits into three phases:

~~~mermaid
flowchart LR
    A["EXPAND<br/>compatible schema<br/>V2 knows old + new data"]
    B["MIGRATE<br/>verified moves<br/>batched / idempotent"]
    C["CONTRACT<br/>retire old paths<br/>after all consumers are ready"]
    A --> B --> C
~~~

### EXPAND Phase — Prepare Before Moving Data

- Register additional schema, using only attributes/classes compatible with old entries.
- Deploy new code that **reads both structures**, while keeping data in the old location as long as V1 needs it.
- If adding a new field, keep it **optional** or with an agreed default during transition; do not immediately require V1 to supply it.
- Write and run integration tests covering both V1 and V2; verify `save`/Modify does not drop the new attribute.
- Prepare the new OU, ACLs, indexes, search bases, group queries, and backfill plan.

### MIGRATE Phase — Move Data in a Controlled Way

- Move DNs only once consumers needing old DNs are upgraded/drained from traffic, or a proven compatibility strategy is live.
- Record migration markers in an orchestrator or a schema-permitted attribute so runs can resume after errors.
- Check preconditions for each entry before moving: source exists, target does not conflict, entry was not unexpectedly altered, and related references are identified.
- After moving, read back from the target DN and verify attributes, permissions, and group memberships.
- Execute in bounded batches, monitor errors, and halt if thresholds are exceeded.

### CONTRACT Phase — Retire Support for the Old Model

- Close old read/write paths only once every inventoried consumer supports the new DN and schema.
- Remove search fallbacks, legacy DN configs, and obsolete permissions on a schedule.
- Evaluate removing old attributes or legacy schema **separately**; dropping schema definitions is harder to roll back than config changes.
- Ensure no planned deployment rollback still expects data in the old model.

**Never combine all three phases into a single change** when two versions may run concurrently.

## 6. Schema Example: Expand Gradually, Never Flip MUST Abruptly

Suppose V1 uses `inetOrgPerson` entries:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
mail: lan@example.org
~~~

V2 wants to add `employeeNumber`. In the standard `inetOrgPerson` schema, `employeeNumber` is permitted (`MAY`), not mandatory by default. Data can be updated gradually:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
add: employeeNumber
employeeNumber: E-1024
~~~

The LDIF snippet above is a **Modify operation**, not a full entry. On a test directory, bind with an account allowed to edit `employeeNumber`, and check for duplicates or other uniqueness policies.

During the transition window:

| Version | Entry Missing `employeeNumber` | Entry With `employeeNumber` |
|---|---|---|
| V1 | Processes as before | Must read cleanly without dropping the new attribute |
| V2 | Accepts null/missing or uses explicit fallback | Uses the value if valid |

Do not make an optional attribute **required in V2 logic** before backfilling and finishing migration. If a V2 API requires `employeeNumber`, separate that requirement from V1 flows or assign valid values and handle unmigrated entries explicitly.

### Adding an Auxiliary Class

If you need attributes outside standard schemas, define organizational attribute types and an `AUXILIARY` object class, then apply them where the directory allows. Verify:

1. OIDs belong to your organization and the schema is deployed on **every node handling writes/searches**.
2. The auxiliary class is valid with the structural class per schema/DIT content rules.
3. All `MUST` attributes of the auxiliary class are satisfied.
4. V1 handles entries with the extra class, especially if V1 updates `objectClass`.
5. You do not inadvertently widen ACLs or grant unintended write access.

**Never edit an existing attribute definition in place assuming all clients remain compatible.** Changing the syntax or matching rule of an active attribute type can invalidate existing values or alter filter behavior. Declaring a new type/class with an explicit data migration plan is usually safer.

## 7. DN Issues: Name, Location, and References

A DN defines both the **name and location** of an entry in the Directory Information Tree (DIT). For example:

~~~text
Old: uid=lan,ou=people,dc=example,dc=org
New: uid=lan,ou=employees,ou=people,dc=example,dc=org
~~~

When changing location:

- `lookup(...)` on the old DN will not automatically find the moved entry.
- A search with base `ou=people` and `ONELEVEL` scope will not cover `ou=employees,ou=people`.
- A search with base `ou=people` and `SUBTREE` scope **can** cover child OUs, subject to filters, permissions, aliases/referrals, and configuration.
- Spring Data LDAP `@Entry(base = "...")` and Spring Security LDAP `userDnPatterns` may still point strictly to the old branch.
- DN-referencing attributes such as `member` in `groupOfNames` may still hold old DNs.
- Caches and external systems may key by DN and break even though the entry still exists.

**DNs should not be treated as immutable business identifiers.** If DNs may move, APIs should use a stable OU-independent identifier, such as an employee ID governed by a clear uniqueness policy. `employeeNumber` is not automatically enforced as globally unique by LDAP; the system must design or verify uniqueness constraints appropriately.

### Preparing the Target OU

Parent `ou=employees,ou=people,dc=example,dc=org` must already exist, be allowed to contain target entry types under DIT rules, and have proper ACLs. Never assume `LdapTemplate.rename(...)` creates missing parent OUs for you.

If the new OU resides in a different naming context, partition, or directory server, `ModifyDN` may not be supported across boundaries. In that case, evaluate a dedicated copy/provision + reference update + old-entry retirement workflow instead of assuming `rename(...)` works across every topology.

## 8. Compatibility Matrix During Rolling Deployment

With a strategy where V1 knows only old DNs and V2 supports old/new DNs:

| Phase | Is V1 Still Running? | Where Is Data Located? | Can V1 Read? | Can V2 Read? |
|---|---|---|---|---|
| Before rollout | Yes | Old OU | Yes | Not yet deployed |
| Deploy dual-reading V2 | Yes | Old OU | Yes | Yes |
| V2 fully rolled out, pre-move | No | Old OU | No V1 consumers left | Yes |
| Batched migration | No | Mix of old OU and new OU | N/A | Yes |
| Post-migration | No | New OU | N/A | Yes |
| Contract | No | New OU | Unsupported | Yes |

**Danger zone:** V1 is still running while an entry it needs has already moved to the new OU. Unless a proven compatibility mechanism is deployed, tested, and used by every V1 request, treat this state as **incompatible**.

Some organizations use dual-write to maintain two entries concurrently. That creates two DNs and risks data divergence, duplicate identities, update conflicts, and lacks standard cross-entry transactions. **Dual-write should not be the default choice** merely so V1 sees old DNs; if unavoidable, enforce clear ownership, reconciliation, and rollback.

## 9. How V2 Reads Both DN Structures

During the phase where V2 reads both old and new OUs, you can use a **compatibility adapter**. The simplified example below assumes UID does not change during the move and `spring.ldap.base=dc=example,dc=org`.

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonLocationReader {

    private final LdapTemplate ldapTemplate;

    public PersonLocationReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonInfo findByUid(String uid) {
        validateUid(uid);

        Name newDn = newDn(uid);
        try {
            return readEntry(newDn);
        } catch (NameNotFoundException notAtNewLocation) {
            // Fall back only when the DN does not exist at the new OU.
            // Connection, ACL, or schema errors must not be masked.
            return readEntry(oldDn(uid));
        }
    }

    private PersonInfo readEntry(Name dn) {
        return ldapTemplate.lookup(
                dn,
                (AttributesMapper<PersonInfo>) attrs ->
                        new PersonInfo(
                                requiredText(attrs, "uid"),
                                requiredText(attrs, "cn"),
                                requiredText(attrs, "sn")));
    }

    private static String requiredText(
            Attributes attrs, String attribute)
            throws NamingException {

        Attribute value = attrs.get(attribute);
        if (value == null || value.size() != 1) {
            throw new IllegalStateException(
                    "Missing or ambiguous LDAP attribute: " + attribute);
        }
        Object raw = value.get();
        if (!(raw instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Invalid LDAP string for: " + attribute);
        }
        return text;
    }

    private static Name oldDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static Name newDn(String uid) {
        return LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid uid");
        }
    }

    public record PersonInfo(String uid, String cn, String sn) {
    }
}
~~~

Analysis:

- `LdapNameBuilder` properly escapes RDN syntax; the code never accepts raw DNs from clients.
- `newDn(uid)` is tried first, then `oldDn(uid)` only on **NameNotFound**.
- Bind failures, timeouts, missing ACLs, or schema errors do not trigger fallback because that would hide real outages.
- Reading only fetches required attributes; if a field can be multi-valued, adjust the DTO/mapping contract accordingly.
- If both DNs exist with differing data, “prefer new” can mask a conflict. Always **check for duplicate identities during migration** rather than relying solely on this adapter.
- This snippet is a transition read example **without write methods**; never assume read fallback makes full CRUD compatible.

### Why Not Just Widen the Search Base?

If old code uses `ONELEVEL` under `ou=people`, adding a child OU does not include it automatically. Switching to `SUBTREE` can scan both branches, yet may also pull results from unrelated OUs and cause duplicate `uid` matches.

With `LdapQueryBuilder.query().base(...).searchScope(...)`, weigh tenant boundaries, ACLs, and uniqueness; sometimes two targeted base queries are easier to control than one overly broad `SUBTREE` search.

## 10. Switching Writes: Keep a Single Source of Truth

Dual-reading solves only half the problem. If both V1 and V2 write, define the **canonical write location** at each phase.

| Phase | Read Path | Safe Write Path in Example |
|---|---|---|
| EXPAND: V1 and V2 coexist | V1 reads old; V2 reads both | **Both write entries at old DN** |
| After V1 stops running | V2 reads both | Begin moving entries in a controlled manner |
| MIGRATE | V2 reads old/new | Write to the entry's actual location, coordinating/serializing to avoid racing moves |
| After completion | V2 reads new | Write only to new DN |
| CONTRACT | V2/V3 read new | Write only new; drop old fallback |

**Never use a “lookup at new DN; if missing, create at new DN” algorithm** while entries still live at old DNs. Without proper checks and locks/coordinators, two requests can create **two entries for the same person**, breaking business uniqueness.

### Dual-Write May Be Required, But Is Not Inherently Safe

If maintaining two entries at different DNs for V1/V2 is unavoidable:

1. Designate which copy is the **source of truth**.
2. Use a stable business ID to link both entries.
3. Define write ordering, retries, and reconciliation when the second write fails.
4. Prevent provisioning two independent login accounts unintentionally.
5. Check group memberships, ACLs, and DN references across both copies.
6. Define retirement criteria for the old copy and rollback rules.

LDAP Modify on **a single entry** is atomic at the operation level; **two entries do not participate in a standard LDAP transaction**. Dual-write therefore requires dedicated orchestration and monitoring.

## 11. Using `LdapTemplate.rename` for DN Moves

Once applications still relying on old DNs are upgraded or drained from traffic, you can move an entry within server-supported scope using `ModifyDN`. Spring LDAP exposes `LdapTemplate.rename(...)`.

Example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonMover {

    private final LdapTemplate ldapTemplate;

    public PersonMover(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveToEmployeesOu(String uid) {
        if (uid == null ||
                !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name oldDn = LdapNameBuilder
                .newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name newDn = LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

In this example, both DNs are **relative to** a `ContextSource` configured with base `dc=example,dc=org`. If the directory does not support reparenting moves under these conditions, design an alternative approach. Before executing, ensure the target OU exists, the new DN does not collide, the bind account has sufficient permissions, and the server permits the move/rename.

**Crucial correctness points:**

- `rename` renames or moves an entry; it **does not create parent OUs**, does not automatically update all DN references in `member`, and does not fix client search configs.
- Across different naming contexts or servers, LDAP `ModifyDN` has restrictions and may not work.
- The LDAP server may forbid rename due to ACLs, DIT structure rules, child entries, or directory constraints.
- In some environments, renaming an RDN also updates RDN attribute values per `deleteOldRDN`; test exact server semantics if changing the RDN itself rather than just moving parents.
- Never move an entry and assume V1 can still reach it via the old DN. **LDAP has no built-in default DN redirect across servers.**

### Should You Create an LDAP Alias at the Old DN?

LDAP defines an alias entry type and dereferencing behavior on servers that support it, but aliases must not be treated as a default compatibility fix. Applications may issue `lookup`, `search` with varying `derefAliases` settings, or Modify/Delete calls that do not behave like operations on direct entries. Object class constraints, ACLs, and alias loops also apply.

Only choose aliases after verifying the specific server, schema, all V1 operations, and affected clients. For simpler systems, **waiting for V1 to drain from traffic before moving** is much safer.

## 12. DN References in Groups, ACLs, and Downstream Systems

If a group stores user DNs:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

after moving Lan to the new OU, `member` may still point to the old DN. Some directories provide a **referential integrity** plugin that updates references on DN changes; confirm whether the plugin is enabled, its scope, and its propagation delay. Never assume every server updates `member` automatically.

### Swapping a Single `member` Value

When manual updates are required under policy and ACLs, you can use **a single LDAP Modify operation** containing two changes on the same group entry:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

Name groupDn = LdapNameBuilder
        .newInstance("ou=groups")
        .add("cn", "developers")
        .build();

String oldMemberDn = "uid=lan,ou=people,dc=example,dc=org";
String newMemberDn =
        "uid=lan,ou=employees,ou=people,dc=example,dc=org";

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", newMemberDn)),
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", oldMemberDn))
};

ldapTemplate.modifyAttributes(groupDn, changes);
~~~

This snippet is **illustrative**, placed inside a service that already has `ldapTemplate` and `LdapNameBuilder` imported. It assumes group `developers` exists, holds `oldMemberDn`, does not yet hold `newMemberDn`, and schema/ACLs permit the update.

**Never apply this pattern blindly:** if the new DN is already present or a plugin already replaced the old DN, Add or Remove may fail with `attributeOrValueExists (20)` or `noSuchAttribute (16)`. Write **idempotent** logic based on current state and server behavior, or rely on a supported referential integrity mechanism. A Modify on the group and a `rename` on the person **do not form a single cross-entry transaction**.

Beyond `member`, inventory `uniqueMember`, DNs in authorization data, subtree-based ACLs, custom reference attributes, LDAP auth searches, caches, LDAP group mappings, and downstream systems. **Group membership is not secondary metadata**: a stale DN can let a user log in while stripping their application permissions.

## 13. Spring Security LDAP When Changing Search Base or DN Patterns

An LDAP authentication configuration may use a DN pattern:

~~~java
factory.setUserDnPatterns("uid={0},ou=people");
~~~

If users move down into `ou=employees,ou=people`, this DN pattern breaks. During transition, evaluate using **user search** instead of a fixed DN pattern:

~~~java
factory.setUserSearchBase("ou=people");
factory.setUserSearchFilter(
        "(&(objectClass=inetOrgPerson)(uid={0}))");
~~~

However, inspect the **search scope** actually used by the user search mechanism, bind account permissions, and behavior across child OUs. If an OU holds multiple tenants or duplicate UIDs, widening the base can yield non-unique matches and risk authenticating the wrong user.

**Never assume a broader LDAP search is automatically safe.** V2 must define which users are eligible to log in and guarantee unique search matches within business scope. When replacing `userDnPatterns` with `userSearchFilter`, test valid logins, invalid logins, group roles, and duplicate UIDs across branches.

In Spring Data LDAP ODM, `@Entry(base = "...")` can also pin a branch. During migration, it is often cleaner to use `LdapTemplate` with explicit DNs inside a compatibility layer rather than forcing a single default entity repository to discover and update every location.

## 14. When Schema and DN Structure Change Simultaneously

Changing both schema and DNs in a single deployment multiplies the states to test. For example:

- V1: entries under `ou=people`, knows only `mail`.
- V2: knows `employeeNumber`, reads both OUs.
- V3: wants only the new OU and requires `employeeNumber`.

Separate the steps:

1. **Deploy schema additions** so existing V1 entries remain valid.
2. **Deploy compatible V2:** reads old/new, treats the new field as optional, and writes where V1 expects.
3. **Backfill attributes** on entries in the old OU or target location; monitor data and ACL errors.
4. **Decommission V1**, including web instances, jobs, long-running workers, scripts, and other consumers.
5. **Start batched DN migration** with dual-path V2 and a stable write policy.
6. **Verify every entry matches the new schema**, zero stale DN refs remain, and zero duplicates exist.
7. **Enforce the new requirement** in V3 once data is ready; remove fallbacks on a separate schedule.
8. **Contract old schema/permissions** only with a verified safety plan and evidence.

Never remove old fields, change `objectClass`, move DNs, and force every client onto a new API in the same release. When an error hits, root-cause analysis and rollback become extremely difficult.

## 15. Concurrency, Idempotency, and Consistency During Migration

A migration tool running alongside live application traffic can encounter:

- **Entry modified during move:** a PUT request updates an attribute at the old DN right before/after migration renames it; the request may fail with not-found or update stale state.
- **Two workers moving the same UID:** one succeeds while the other sees source missing / target already exists.
- **Failure after rename before group update:** entry is at the new DN while the group still points to the old DN.
- **Dropped server response:** the client does not know whether the rename completed.
- **Unsynced replica:** reading from a replica that has not yet received changes made on another node.
- **Stale cache:** the application still holds the old DN after the server moved the entry.

### Per-Entry Coordination

For each UID, design an explicit state machine:

~~~mermaid
flowchart TD
    A["PENDING: entry in old OU"] --> B["PRECHECKED: target and preconditions valid"]
    B --> C["RENAMED: entry in new OU"]
    C --> D["REFERENCES_UPDATED: groups/downstream ACLs handled"]
    D --> E["VERIFIED: read back and validated data"]
    E --> F["COMPLETED"]
    B --> X["FAILED: halt/investigate"]
    C --> X
    D --> X
    E --> X
~~~

State can live in a **migration ledger outside the directory** or in a schema-permitted attribute, depending on architecture. Every step needs a clear retry rule:

| Observed State | Action on Retry |
|---|---|
| Old DN exists, new DN missing | Safe to attempt rename after precheck |
| Old DN missing, new DN exists | Do not rename again; verify identity and resume reference updates |
| Both DNs exist | **Halt/investigate**; never auto-delete either entry |
| Neither DN exists | Halt; inspect errors, replication, and source records |
| Some groups already updated | Resume from state; avoid duplicate member adds/removes |
| Consistency cannot be proven | Escalate to manual handling or roll back per runbook |

Avoid relying solely on “read then write” to prevent races. If atomic lost-update protection is required, use appropriate server features (such as RFC 4528 LDAP Assertion Control) or a proven serialization/coordinator mechanism.

**No standard LDAP transaction spans groups, person entries, ACLs, and external systems together.** Migration plans must tolerate controlled intermediate states and include repair/compensation paths.

## 16. Replication, Caching, and Multiple LDAP Endpoints

Production setups often involve multiple LDAP servers/replicas or directory proxies. A successful `ModifyDN` response from one endpoint does not prove every other node has synced.

Areas to verify:

| Concern | Symptom | How to Verify |
|---|---|---|
| Replication lag | New DN not yet visible on a replica | Read from each relevant endpoint and measure lag |
| Referrals/naming contexts | Rename disallowed or queries return referrals | Check DIT/naming contexts and client settings |
| Pool holding stale contexts | Some instances still use pre-rollout connections/config | Recreate contexts/pools as needed and inspect each instance |
| Search result cache | Results still show old DNs | Invalidate caches; check TTLs and versions |
| Authorization cache | Groups/roles update slowly | Reauthenticate or follow permission refresh policy |
| Missing indexes | V2 queries run slower in the new OU | Check indexes, search base, scope, and latency |
| Per-OU ACL differences | Bind works, yet lookup/modify at new DN is denied | Test least-privilege account inside the new OU |

Verification sweeps and feature-flag flips must account for the directory's consistency model, not just a single immediate request. Where strong read-after-write is required, route reads to an authoritative node or wait per server-supported mechanisms.

## 17. Feature-Flag Rollout and Stop Conditions

One way to isolate risk is deploying **clearly scoped flags**:

| Example Flag | Initial State | When Enabled |
|---|---|---|
| `ldap.read-new-location` | Off | V2 tries reading the new OU, falling back to old |
| `ldap.write-new-location` | Off | Enabled only once migration/consumers permit |
| `ldap.require-employee-number` | Off | V2/V3 requires the new field post-backfill |
| `ldap.disable-old-location` | Off | Stops fallback only after all entries/consumers moved |

These are **custom application flag names**, not built-in Spring Boot properties. Manage flags uniformly via deployment config; never let individual pods drift into unintended states.

Rollout/migration stop conditions must be concrete:

- Unexpected spike in `noSuchObject` or `invalidDNSyntax` errors.
- Rising LDAP bind/search/modify timeouts or connection pool exhaustion.
- Any case where **both DNs exist** for the same business ID.
- Unintended changes to group membership or authorization.
- Schema validation or `objectClass` violations when old and new versions both write.
- Readback mismatch against source data or replication lag beyond threshold.
- An un-upgraded consumer still requesting old DNs.

**Never continue migrating simply because the overall success percentage is high.** Losing access for a small user group or dropping a critical attribute can justify halting the entire batch.

## 18. Deployment and Rollback Runbook

### Pre-Change Runbook

1. **Inventory consumers:** web apps, batch jobs, Spring Security LDAP, admin tools, external integrations, and services storing DNs/group memberships.
2. **Capture baseline:** list of DNs, objectClasses, required attributes, referencing groups, ACLs, search bases, entry counts, and a recovery-tested backup.
3. **Check schema across all servers:** schema version, attribute types, auxiliary classes, DIT rules, and replication.
4. **Prepare test directory:** multi-OU dataset, groups, edge-case entries, and production-like ACLs.
5. **Deploy V2 in compatibility mode:** verify V1 and V2 safely read/write during overlap.
6. **Set up migration ledger:** per-entry state, batch size, retries, audit logs, stop thresholds, and owner.
7. **Confirm rollback plans:** separate pre-move, mid-move, post-group-update, and post-contract cases.
8. **Start with small batches:** run canary checks, diff before/after data, and monitor latency and LDAP errors.

### Rollback Varies by Phase

| Phase | Viable Rollback Option | Limitations |
|---|---|---|
| Only compatible schema/optional field added | Can revert app while keeping extended schema | V1 must preserve data and not fail on new rules |
| V2 deployed but no DNs moved | Shift traffic back to V1 per plan | All data written by V2 must remain V1-compatible |
| Some entries already moved | May require **reverse `ModifyDN`** and reverting group/reference DNs | Not just binary rollback; must prevent conflicts and verify ACLs |
| V1 consumers stopped, pre-contract | Can keep dual-reading V2 and undo batches | V1 cannot natively read new DNs |
| Old attributes/OU or schema removed | May require restoring data/schema and redeploying | High risk; complex rollback needing a dedicated plan |

**Principle:** rolling back code does not roll back LDAP data. Once DNs and references have changed, an older app version may be unable to consume the new data even if deployment succeeds technically.

### Reverse Moves Must Be Controlled

Before moving a DN from new back to old:

- Confirm the old DN has not been claimed by another entry.
- Verify the entry at the new DN is indeed the moved entry using stable IDs and the migration ledger.
- Check for business updates made after the move; avoid overwriting newer data.
- Coordinate groups, ACLs, caches, and references back to the old DN.
- Read back the entry/groups after reverse move; never mark complete solely upon `rename(...)` returning.

In tricky incidents, **keeping dual-reading V2 up and pausing migration** is often safer than mass-reversing without complete state visibility.

## 19. Testing Multiple Application Versions Running Concurrently

Unit tests for V2 alone do not prove compatibility. Test both **V1 against new data** and **V2 against old data**, including write paths.

### Baseline Test Matrix

| Scenario | Setup | Expected Outcome |
|---|---|---|
| V1 reads old entry | Old DN only | Succeeds as before |
| V2 reads old entry | V2 with fallback | Succeeds |
| V2 reads new entry | New DN only | Succeeds |
| V1 hits moved entry | New DN, V1 old DN pattern | Fails as expected; proves moves must wait until V1 drains |
| V1 updates entry with new attribute | V2 already added `employeeNumber` | New attribute is not stripped or corrupted |
| V2 hits un-backfilled entry | Missing `employeeNumber` | Valid optional handling |
| V2 requires field post-backfill | Entry backfilled | Full field validation passes |
| Target DN already exists | Two entries/UID collision | Migration halts; no auto-delete |
| Rename succeeds | Source exists, target empty | Source gone; target holds expected data |
| Group reference | Group contains `member=old DN` | Updated/reconciled by plugin or migration tool |
| V1 login post-move | Old DN pattern | Expected failure observed; confirm zero live V1 traffic |
| Spring Security V2 login | User search finds new location | Authentication and group roles accurate |
| Differing OU ACLs | Account only permitted in old OU | New move/read fails rather than silently widening ACLs |
| Replica lag | Read two nodes after move | Behavior/lag recorded |
| Mid-run retry | Rename finished, group update incomplete | Resumes cleanly from migration ledger |
| Reverse move rollback | New → old on a test batch | References and data preserved |

### Integration Test for the Compatibility Reader

Example testing `PersonLocationReader` against an isolated test directory:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class PersonLocationReaderIntegrationTest {

    @Autowired
    private PersonLocationReader reader;

    @Test
    void readsPersonFromOldLocationDuringTransition() {
        // Fixture created uid=lan-test at ou=people
        // and has not created the same uid under ou=employees,ou=people.
        PersonLocationReader.PersonInfo info =
                reader.findByUid("lan-test");

        assertEquals("lan-test", info.uid());
    }

    @Test
    void readsPersonFromNewLocationAfterMove() {
        // Isolated fixture created uid=binh-test at
        // ou=employees,ou=people with no old DN remaining.
        PersonLocationReader.PersonInfo info =
                reader.findByUid("binh-test");

        assertEquals("binh-test", info.uid());
    }
}
~~~

This is a test skeleton assuming matching fixtures exist, the reader bean is registered, and the test profile points to the test LDAP. In Section 9, `PersonLocationReader` is a plain Java class; to `@Autowired` it in tests, register it as a Spring bean (e.g., via `@Bean` or `@Component`). Do not treat this test snippet as runnable standalone without bean configuration and fixture data.

**Full migration testing** must create parent OUs and entries, execute `LdapTemplate.rename(...)`, read from both DNs, check group memberships, verify ACLs, and clean up. Testing only `findByUid(...)` is not enough to prove move safety.

## 20. Monitoring and Diagnostics During Release

Useful signals after enabling new schema or DNs:

| Metric / Signal | Why Monitor It? |
|---|---|
| Entry counts in old/new OUs | Tracks progress and detects lost/duplicate entries |
| Pairs of old and new DNs sharing one identity | Detects dual-write or data duplication |
| Entries missing `employeeNumber` | Measures backfill completion |
| Fallbacks hitting the old OU | Shows remaining legacy-path dependency |
| LDAP `noSuchObject` | Wrong DN, missing parent, or impacted legacy consumers |
| `objectClassViolation` / `invalidAttributeSyntax` | Unsynced schema or mapping bugs |
| LDAP `insufficientAccessRights` | Missing ACLs on new OU, groups, or service account |
| Lookup/search/modify/rename latency | Spots performance regressions |
| Bind/auth and group-role errors | Detects users losing logins or roles |
| Replica lag/stale cache | Prevents misreading migration status |
| Share of traffic still on V1 | Gate for deciding when moves may begin |
| Migration failure/retry rate | Triggers alerts and batch halts at threshold |

Never log passwords, raw LDAP attributes containing personal data, or full DNs unnecessarily. Use audit-safe entry identifiers, correlation IDs, migration batch IDs, and sanitized error codes.

When reporting progress, distinguish **“schema registered”**, **“entries backfilled”**, **“DNs moved”**, **“group references updated”**, and **“all consumers switched”**. No single metric can replace all five checks.

## 21. Common Issues and Remedies

| Symptom | Possible Cause | Remediation |
|---|---|---|
| V1 returns 404 after V2 rollout | Entry moved while V1 still looks up old DN | Halt moves; inventory consumers; do not just restart V1 |
| V2 cannot find new entries | Wrong search base/scope, `@Entry(base)`, or ACL | Check effective DN, `ONELEVEL`/`SUBTREE`, and permissions |
| Two entries exist for one UID | Dual-write or creation in wrong branch | Stop writers; reconcile by stable ID; never delete arbitrarily |
| New field disappears after V1 save | Incompatible whole-entry update/projection | Switch to targeted Modify; test with new data |
| `objectClassViolation (65)` | Incompatible schema/class change or missing MUST | Check `SUP`, structural/auxiliary rules, schema rollout |
| `noSuchObject (32)` during rename | Source DN or target OU missing | Verify parent existence and migration state |
| `entryAlreadyExists (68)` | Target DN collision | Halt; investigate identity conflict |
| `insufficientAccessRights (50)` | Lacking move/write rights in new OU | Fix ACLs cleanly; never default to root bind |
| `notAllowedOnNonLeaf (66)` | Server forbids moving entries with children | Check move capabilities and DIT structure |
| Group no longer recognizes user | `member` still holds old DN | Check referential integrity and group migration |
| V2 logs in yet loses roles | Group search/authority mapping not updated | Test DN memberships and group read permissions |
| Directory replicas return differing data | Replication lag or config drift | Measure per endpoint; wait for verified sync |
| Rollback to V1 fails on data | Data already contracted/moved | Roll back data or keep compatibility layer active |

Depending on the directory server and API, the same issue may surface under different codes or exceptions. Never write `catch (Exception) { return oldValue; }` that hides ACL, schema, or connectivity failures.

## 22. Hands-On Exercise

**Scenario:** A Spring Data LDAP application stores users under `ou=people,dc=example,dc=org`. The new version wants to move users to `ou=employees,ou=people` and use `employeeNumber`. A V1 web instance and an old batch job may still run during rollout.

Perform the following on an isolated test directory:

1. Create `uid=lan` as an `inetOrgPerson` under the old OU; create group `developers` with `member` pointing to that DN.
2. Verify schema allows `employeeNumber` on `inetOrgPerson`; add the attribute via Modify without changing the structural class.
3. Build `PersonLocationReader` supporting both old and new DNs, falling back **only on NameNotFound**.
4. Test V1 and V2 concurrently reading/writing before moving any entries.
5. Intentionally move a test entry while V1 uses the old DN pattern; observe the failure to see why V1 must drain first.
6. Prepare the new OU, ACLs, and fixtures; move an entry with `LdapTemplate.rename(...)` after simulating V1 draining from traffic.
7. Read the entry back at the new DN, confirming the old DN is gone and `employeeNumber` is preserved.
8. Inspect group `member`: if no referential integrity plugin is active, update the DN value cleanly after checking current state.
9. Run a ledger-backed migration batch; interrupt after rename, rerun, and verify idempotency.
10. Test the case where both old and new DNs exist for the same UID; confirm migration **halts** rather than picking one arbitrarily.
11. Test Spring Security LDAP bind, group-role mapping, and bind-account ACLs in the new OU.
12. Draft a rollback plan after a partial move, covering reverse DN moves and group references.
13. Define a monitoring dashboard for old/new entry counts, LDAP errors, and fallback usage.
14. Propose criteria for disabling old reads, enforcing the new field, and removing legacy-branch permissions.

**Completion criteria:** learners distinguish schema expansion from DN migration, design a rollout testable under concurrent versions without losing data or permissions, and understand why rolling back the app alone does not roll back the directory.

## 23. Summary and References

**Changing schema or DNs in LDAP is a data change affecting multiple concurrent application versions.** Adding optional attributes is generally easier to roll out than moving DNs or changing structural classes, yet you must still verify old code preserves new data on writes.

A solid strategy is:

~~~text
EXPAND
  -> Server supports new schema; V2 reads old and new formats
  -> V1 keeps working safely on old entries
MIGRATE
  -> Drain V1 from traffic or rely on proven compatibility
  -> Move in batches + update references + read back
CONTRACT
  -> Verify every consumer has switched
  -> Retire fallbacks and legacy data dependencies on schedule
~~~

Always remember that `@Entry`, `LdapRepository`, and `LdapTemplate` are only Java access layers. The directory server still enforces schemas, ACLs, naming-context boundaries, and the LDAP protocol; `ModifyDN` does not automatically fix all group references or execute multi-entry transactions. During multi-version rollouts, **the cross-version contract and real data state** determine when it is safe to advance.

References:

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `@Entry`, `LdapRepository`, entity mapping, and repositories.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapContextSource`, search, modify, rename, and DN building.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): DN patterns/user search and group authorities when directory structure changes.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Modify, ModifyDN, and LDAP result codes.
- [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, structural classes, DIT, and naming contexts.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4515 — Search Filter Syntax](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
- [RFC 4528 — Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): atomic conditional assertions on operations when supported by client and server.
