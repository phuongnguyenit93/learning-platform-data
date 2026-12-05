# Temporary Renaming and TempEntryRenamingStrategy

In **Spring Data LDAP**, a Java application can use `LdapRepository` or `LdapTemplate` to search, read, and update entries inside an LDAP tree. When a workflow must perform **multiple consecutive changes**, we often want the ability to undo them if a later step fails. However, you cannot simply apply relational database `COMMIT`/`ROLLBACK` thinking to LDAP.

**Spring LDAP** provides a **client-side compensating transactions** mechanism. For operations such as `unbind` (delete entry) and `rebind` (replace entry), the library can **rename the original entry to a temporary DN** before deciding whether to permanently delete or restore it. The policy for generating temporary DNs is defined by the **`TempEntryRenamingStrategy`** interface.

This lesson belongs to the **Compensating Transactions** chapter, focusing on how temporary renaming works, the two built-in strategies, configuration with `ContextSourceTransactionManager`, schema/ACL constraints, and testing approaches. This topic directly relates to Spring Data LDAP, though the transaction support resides in **Spring LDAP Core**; **repositories do not automatically gain JDBC-style rollback** unless wired properly into this mechanism.

After this lesson, you will be able to:

1. Explain why undoing an LDAP `unbind` operation is harder than undoing a `rename`.
2. Describe the **record – prepare – commit/rollback** steps of a compensating transaction.
3. Understand the `TempEntryRenamingStrategy.getTemporaryName(Name)` interface and its scope for `unbind`/`rebind`.
4. Distinguish `DefaultTempEntryRenamingStrategy` from `DifferentSubtreeTempEntryRenamingStrategy`.
5. Configure `TransactionAwareContextSourceProxy`, `LdapTemplate`, and `ContextSourceTransactionManager` with the proper relationships.
6. Choose a staging location with appropriate ACLs and naming context; avoid collisions, subtree deletion errors, and leaking temporary entries into searches.
7. Test commit, rollback, network errors, concurrency, and handling leftover temporary entries.

## 1. What Is an LDAP Compensating Transaction?

Suppose an HR system needs to delete an account in LDAP and update a permissions group:

```text
1. Delete uid=lan,ou=people,dc=example,dc=org
2. Update cn=developers,ou=groups,dc=example,dc=org
3. Complete the request
```

If step 2 fails after step 1 has already deleted the real entry, the application cannot simply issue a `ROLLBACK` to the LDAP server and expect every state to revert. Each LDAP Add/Modify/Delete/Modify DN has its own semantics; the base LDAP protocol **does not provide an automatic ACID transaction across multiple requests** like JDBC.

Spring LDAP handles certain cases by **recording reverse operations** and attempting to execute them when the application transaction fails:

```text
Application side
  @Transactional("ldapTxManager")
             |
             v
  ContextSourceTransactionManager
             |
             v
  Record operations and undo data
             |
             +--> If success: commit pending steps
             |
             +--> If error: run compensating operations (rollback)
             v
  LDAP server (actual operations)
```

**Important:** this is a **client-side best-effort recovery mechanism**, not an isolated server-side transaction:

- The server and other clients can **observe intermediate changes**.
- During a long transaction, other clients can modify related entries and cause conflicts.
- If the connection drops right when rollback is needed, Spring LDAP **cannot guarantee** recovery.
- Crashes, timeouts, or revoked permissions can leave entries stuck at a temporary DN.
- `@Transactional` only takes effect if calls pass through the right transaction manager, proxy, and connection source.

**Exception worth knowing:** RFC 5805 describes an **Experimental LDAP Transaction extension**; it is not a feature you can assume every LDAP server supports by default, and the `ContextSourceTransactionManager` compensating mechanism discussed here **is not** an implementation of RFC 5805.

## 2. Why Does Deleting an Entry Require Temporary Renaming?

Consider the entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
```

If you call `ldapTemplate.unbind(dn)` normally, the server deletes the entry. To restore it later, the application would need **all original data**, yet it might not be permitted to read sensitive attributes, operational attributes, or server-managed attributes. Recreating the entry from a copy of a few readable attributes **does not guarantee** complete state restoration.

Spring LDAP chooses another path for `unbind` inside a compensating transaction:

```text
Original entry:
uid=lan,ou=people,dc=example,dc=org

    Transaction prepares deletion
               |
               v
Rename to temporary DN
uid=lan_temp,ou=people,dc=example,dc=org

        /                     \
       /                       \
  COMMIT                      ROLLBACK
     |                           |
     v                           v
Unbind temporary DN          Rename temporary DN
(permanently delete entry)   back to original DN
```

That is why **`TempEntryRenamingStrategy`** contains "renaming": instead of deleting and trying to rebuild all attributes, the library **keeps the original entry at a temporary DN** until it knows whether to delete it for real.

### 2.1. Three Moments to Distinguish

| Moment | State at Original DN | State at Temporary DN |
| --- | --- | --- |
| Before transaction | Old entry present | Does not exist |
| After `unbind` preparation step | Gone from original DN | Old entry resides here |
| After successful **commit** | Absent | Deleted |
| After successful **rollback** | Old entry restored | Gone |

As soon as the entry moves to the temporary DN, **lookups against the original DN will no longer find it**. This approximates the effect of "deleted," yet provides no isolation: a search on the branch containing the temporary DN can still read the entry, or referrals/references may behave differently.

### 2.2. Rebind Also Uses a Temporary DN

`rebind` **replaces an existing entry** with a new object/attributes. When executed inside a compensating transaction, the library can likewise **rename the old entry to a temporary location**, and only at commit create the new content at the original DN and remove the temporary entry.

If rollback occurs before commit, the original entry is renamed back. **Not** because `rebind` creates a full-attribute snapshot; temporary renaming itself is how the original entry is preserved.

## 3. Lifecycle of LDAP Operations Under the Transaction Manager

According to Spring LDAP documentation, each operation can involve **recording**, **preparation**, **commit**, and **rollback** phases. The table below summarizes conceptual behavior:

| LDAP Operation | Recording | Preparation / Execution Step | Commit | Rollback |
| --- | --- | --- | --- | --- |
| `bind` | Created DN | Bind new entry | No extra operation needed | Unbind newly created DN |
| `rename` | Source and target DNs | Rename immediately | No extra operation needed | Rename from target back to source |
| **`unbind`** | Source DN, compute temporary DN | **Rename entry to temporary DN** | **Unbind temporary entry** | **Rename temporary DN back to source** |
| **`rebind`** | Source DN, new attributes, temporary DN | **Rename old entry to temporary DN** | Replace entry at original DN, clean temporary entry | Restore old entry from temporary DN |
| `modifyAttributes` | DN and compensating modifications | Modify attributes | No extra operation needed | Apply reverse modifications |

Do not read this table as a promise of **absolute atomicity**. For example, committing `rebind` involves multiple operations; a failure partway through can leave state requiring manual intervention.

### 3.1. When Is TempEntryRenamingStrategy Called?

**Only certain operations need a temporary DN**, primarily `unbind` and `rebind`. It is not a renaming algorithm for every `ldapTemplate.rename(oldDn, newDn)` call; a direct rename rolls back via a **reverse rename**, without consulting the strategy for a temporary DN.

This is an important distinction when reading traces:

```text
Application calls unbind(uid=lan)
     |
     v
Transaction interceptor
     |
     +-- strategy.getTemporaryName(uid=lan)
     |
     +-- server receives Modify DN to temporary name
     |
     +-- commit later receives Delete for temporary name
```

A server audit log may show **Modify DN before Delete** even though application code only invoked a single `unbind`. This is not necessarily anomalous activity; it can be the deliberate behavior of the compensating transaction.

## 4. The TempEntryRenamingStrategy Interface

The interface belongs to package:

```java
org.springframework.ldap.transaction.compensating.TempEntryRenamingStrategy
```

Core contract:

```java
import javax.naming.Name;

public interface TempEntryRenamingStrategy {
    Name getTemporaryName(Name originalName);
}
```

The method takes an **original `Name`** and returns a **temporary `Name`**. When `ContextSource` has base `dc=example,dc=org`, names used in `LdapTemplate` and the strategy are generally interpreted **relative to the context base**.

**Conceptual example:**

```text
originalName = uid=lan,ou=people
temporaryName = uid=lan_temp,ou=people
```

The strategy **only computes the name**; `getTemporaryName(...)` itself does not call LDAP to rename anything and does not create temporary OUs. Executing rename/commit/rollback is handled by other transaction components.

### 4.1. Requirements a Good Strategy Must Satisfy

- **Valid DN:** the returned name must parse cleanly with valid RDN/parent components.
- **Valid destination:** the temporary DN's parent must exist within an LDAP region supporting Modify DN.
- **Access permissions:** the bind account must have permissions to rename to the temporary location, rename back, and delete on commit.
- **Collision avoidance:** the temporary DN must not collide with an existing entry or another active transaction.
- **No query scope leakage:** temporary entries must not show up in business searches when the entry is logically deleted/replaced.
- **Cleanability:** when the app crashes or the network drops, there must be a way to identify leftover temporary entries and reconcile them without deleting real data by mistake.

These requirements **are not automatically guaranteed** merely by implementing a Java method returning a `Name`.

## 5. DefaultTempEntryRenamingStrategy: Appending a Suffix to the RDN

Spring LDAP provides the class:

```java
org.springframework.ldap.transaction.compensating.support.DefaultTempEntryRenamingStrategy
```

This is the **default strategy** of `ContextSourceTransactionManager`. It appends the suffix **`_temp`** to the most specific component (leaf RDN) while preserving the parent.

```text
Before:
uid=lan,ou=people,dc=example,dc=org

Temporary:
uid=lan_temp,ou=people,dc=example,dc=org
```

### 5.1. Calling the Class Directly to Inspect the Temporary DN

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.transaction.compensating.support.DefaultTempEntryRenamingStrategy;

DefaultTempEntryRenamingStrategy strategy =
        new DefaultTempEntryRenamingStrategy();

Name original = new LdapName(
        "uid=lan,ou=people,dc=example,dc=org");
Name temporary = strategy.getTemporaryName(original);

System.out.println(temporary);
// uid=lan_temp,ou=people,dc=example,dc=org
```

This snippet **only computes the name**; it does not modify the directory.

### 5.2. Customizing the Suffix

```java
DefaultTempEntryRenamingStrategy strategy =
        new DefaultTempEntryRenamingStrategy();
strategy.setTempSuffix("_pending_delete");

Name temporary = strategy.getTemporaryName(
        new LdapName("uid=lan,ou=people"));

// uid=lan_pending_delete,ou=people
```

`setTempSuffix(String)` changes the fixed suffix. This is **not** a uniqueness guarantee; if `uid=lan_pending_delete,ou=people` already exists or two concurrent transactions process the same DN, the operation can be rejected or collide.

### 5.3. Why Does the Default Strategy Have Drawbacks?

**The temporary entry remains in the same subtree.** Suppose business code searches for users:

```text
Base  : ou=people,dc=example,dc=org
Scope : SUBTREE
Filter: (objectClass=inetOrgPerson)
```

While `uid=lan` is renamed to `uid=lan_temp`, the temporary entry still matches `(objectClass=inetOrgPerson)`. A search from another request—or even inside the same transaction—can **still see the user that business logic thought was deleted**.

Possible consequences:

- A user counter still counts the temporary entry.
- Another sync job picks up `uid=lan_temp` as a brand-new user.
- Code checking "no entries remain under this OU" gets the wrong answer.
- Temporary DN collisions on retry/crash cause subsequent runs to fail.
- ACLs or app authorization rules scoped by OU may treat the temporary entry like an active user.

**Do not simply add `(!(uid=*_temp))` to fix everything**: real names might contain that suffix, and that filter misses custom temporary suffixes or other RDN attribute types.

## 6. DifferentSubtreeTempEntryRenamingStrategy: Moving to a Separate Temporary Branch

Spring LDAP provides a second class:

```java
org.springframework.ldap.transaction.compensating.support.DifferentSubtreeTempEntryRenamingStrategy
```

Instead of leaving the temporary entry inside the same business OU, this strategy moves the entry into **an already-existing temporary subtree**:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=tx-staging
    └── (holds temporary entries during transactions)
```

When `uid=lan,ou=people` is `unbind`ed inside a transaction, the goal is moving it to:

```text
uid=lan<suffix>,ou=tx-staging,dc=example,dc=org
```

Per current Javadoc, the strategy can append a **sequential numeric suffix** to the RDN to reduce naming collisions—for example `uid=lan1,ou=tx-staging`. **Do not rely on the exact name `uid=lan1` in business code**: only rely on the API contract and verify the DN lies under the temporary subtree. Collision avoidance within one JVM process also does not guarantee **global uniqueness** across multiple instances or after restarts.

### 6.1. Instantiation

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.transaction.compensating.support.DifferentSubtreeTempEntryRenamingStrategy;

DifferentSubtreeTempEntryRenamingStrategy strategy =
        new DifferentSubtreeTempEntryRenamingStrategy("ou=tx-staging");

Name original = new LdapName("uid=lan,ou=people");
Name temporary = strategy.getTemporaryName(original);

System.out.println(temporary);
// Example might be uid=lan1,ou=tx-staging;
// exact suffix depends on the implementation's temporary naming logic.
```

**Note:** `"ou=tx-staging"` in code is a DN relative to `ContextSource`'s base `dc=example,dc=org`. If `ContextSource` is configured differently, compute the name relative to the **same naming context**. The strategy only computes renames; it **does not auto-create** the `tx-staging` OU.

### 6.2. Create the Temporary Parent Before Running Transactions

The test directory must already contain a suitable container, for example:

```ldif
dn: ou=tx-staging,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: tx-staging
description: Temporary staging area for compensating LDAP transactions
```

Create this OU through an authorized **directory administration** process (such as LDIF seeding in tests), never letting every HTTP request create containers or alter schema. The temporary container does not appear automatically when you declare the Java bean.

### 6.3. Why Moving to Another Subtree Helps

If all user-facing searches restrict their base to `base("ou=people")`, an entry sitting in `ou=tx-staging` **is no longer inside that search scope**. This aligns much better with the logical intent "the entry has been temporarily deleted."

However, if a search uses base `dc=example,dc=org` with `SUBTREE` scope, the temporary entry **can still appear**. Therefore, the architecture must combine:

- Appropriate search bases per use case.
- ACLs on `ou=tx-staging` to prevent business clients from reading staged data.
- Filter rules and access controls to avoid exposing uncommitted entries.
- Avoiding whole-DIT searches for authorization-sensitive operations.

### 6.4. Limitations of Moving to Another Subtree

Moving an entry between two parents can be rejected if:

1. Parent `ou=tx-staging` does not exist yet.
2. The new DN collides with another entry.
3. The bind account lacks permission to **rename/move** into the subtree, rename back to source, or delete at commit.
4. Source and destination live in **different naming contexts/DSAs** where the server does not support cross-branch Modify DN.
5. Schema, objectClass, or naming rules disallow the new location or RDN.
6. The entry has children, or the server enforces specific rules on Modify DN for subtrees.
7. References such as `member`, `manager`, or server-side referential integrity plugins trigger side effects when the DN changes.

**Do not assume a separate temporary subtree solves every limitation.** It improves search scoping and certain subtree deletion workflows, at the cost of managing the OU/ACL, verifying naming contexts, and reconciling data.

## 7. Comparing the Two Strategies

| Criterion | DefaultTempEntryRenamingStrategy | DifferentSubtreeTempEntryRenamingStrategy |
| --- | --- | --- |
| How temporary DN is formed | Appends suffix to leaf RDN; keeps parent | Moves entry to configured temporary subtree |
| Example | `uid=lan_temp,ou=people` | `uid=lan1,ou=tx-staging` (illustrative) |
| Requires separate temp OU | No | **Yes**, prior to use |
| Visible in original `ou=people` search | **Yes** if filter still matches | Usually **no** |
| Collision risk | Present, especially with fixed suffix | Reduced by numeric suffix, though not eliminated |
| Suitable for recursive subtree delete as described in Spring LDAP docs | May **fail** | Usually more suitable, but requires server testing |
| Depends on another parent's ACL | Primarily current parent | **Yes**, on destination subtree and when reverting |
| Cross-DSA / naming context risk | Lower when under same parent | Must be explicitly verified before use |
| Works when network drops during rollback | **Not guaranteed** | **Not guaranteed** |

**Summary:** if using `unbind/rebind` compensation for subtree operations, or if you do not want temporary entries appearing in routine queries, **DifferentSubtree** is usually the better choice. If using Default, you must accept and control temporary entries remaining in the same subtree as well as name collisions.

## 8. Why Can Tree Deletion Fail with the Default Strategy?

Suppose you need to delete an OU and all its child entries:

```text
ou=obsolete,dc=example,dc=org
├── uid=user01
└── uid=user02
```

For recursive subtree deletion, code usually deletes from **leaves upward** (*depth-first*), because many directories forbid deleting a non-leaf entry with a plain Delete request.

In compensating mode with **DefaultTempEntryRenamingStrategy**, when attempting to "delete" `uid=user01`, Spring LDAP temporarily renames it to `uid=user01_temp` **still under `ou=obsolete`**. Even though the app thinks it deleted the leaves, the parent OU still contains **temporary entries**:

```text
ou=obsolete,dc=example,dc=org
├── uid=user01_temp
└── uid=user02_temp
```

When it comes time to delete the parent OU, it **still has children** and easily fails with `notAllowedOnNonLeaf` or an equivalent error. Spring LDAP documentation specifically recommends **DifferentSubtreeTempEntryRenamingStrategy** for subtree deletion under this compensating transaction model.

If leaves are moved out of the tree to `ou=tx-staging`, the old OU can become empty before deletion. However:

- The server must permit moving each entry as planned.
- **Intermediate subtree nodes with children** must be handled properly, including deeper nested entries.
- If using recursive delete APIs, test the exact execution path rather than just drawing a diagram.
- If a crash occurs mid-way, both the source tree and temporary subtree may be left half-processed and need reconciliation.

Never deploy "recursive delete + temporary rename" on production data without verifying backup/restore, ACLs, transaction boundaries, and real server behavior.

## 9. Java Configuration for the Transaction Manager and Renaming Strategy

Spring LDAP uses three components with a **very specific** relationship:

1. **Target `LdapContextSource`:** establishes actual connections to the LDAP server.
2. **`TransactionAwareContextSourceProxy`:** wraps the target source so `DirContext` operations can record compensating operations.
3. **`ContextSourceTransactionManager`:** coordinates transactions and the strategy; receives the **target source**, **not the proxy**.

```text
                  @Transactional
                        |
                        v
             ContextSourceTransactionManager
                        |
                        | receives target ContextSource
                        v
                LdapContextSource

Application service
        |
        v
    LdapTemplate
        |
        v
TransactionAwareContextSourceProxy
        |
        | wraps
        v
  LdapContextSource (same object as above)
        |
        v
      LDAP server
```

If the template points **directly** at `LdapContextSource` without going through the transaction-aware proxy, operations will not be intercepted to record undo actions. If the transaction manager points at a **different source**, the transaction and template will not share the intended resource.

### 9.1. Spring Java Config Example

The example below uses Java configuration for Spring LDAP versions providing these transaction APIs, assuming compatible Spring transaction support:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.ldap.transaction.compensating.support.DifferentSubtreeTempEntryRenamingStrategy;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
public class LdapCompensationConfiguration {

    @Bean("targetContextSource")
    public LdapContextSource targetContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase("dc=example,dc=org");
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false);
        return source;
    }

    @Bean("transactionAwareContextSource")
    public ContextSource transactionAwareContextSource(
            @Qualifier("targetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    public LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("ldapTxManager")
    public ContextSourceTransactionManager ldapTxManager(
            @Qualifier("targetContextSource") ContextSource target) {

        ContextSourceTransactionManager manager =
                new ContextSourceTransactionManager(target);
        manager.setRenamingStrategy(
                new DifferentSubtreeTempEntryRenamingStrategy(
                        "ou=tx-staging"));
        return manager;
    }
}
```

Corresponding example configuration for a test environment:

```yaml
app:
  ldap:
    url: ldaps://directory.example.org:636
    bind-dn: uid=transaction-writer,ou=services,dc=example,dc=org
    bind-password: ${LDAP_TX_WRITER_PASSWORD}
```

**Conditions for using this sample code:**

- The `targetContextSource` bean is initialized by Spring so required lifecycle callbacks run. If instantiating `new LdapContextSource()` manually outside the container, finish configuration and call `afterPropertiesSet()` before use.
- `ou=tx-staging,dc=example,dc=org` **already exists** and lies in a server region allowing entry moves.
- The bind account has suitable permissions for rename, unbind in the temporary subtree, and reverse rename.
- LDAPS has valid certificates/truststore/hostname validation; never hardcode passwords or use trust-all TLS.
- `ldapTemplate` genuinely injects the **transaction-aware source**, rather than Spring Boot auto-creating another bean that services pick up by mistake.
- If multiple `PlatformTransactionManager` beans exist, methods must **specify `transactionManager = "ldapTxManager"`** to avoid picking a JDBC transaction manager by mistake.

**Never mix proxy and target arbitrarily within the same workflow.** Give beans clear names and write an integration test verifying operations travel through the transaction-aware path. When combining with Spring Data LDAP repositories, verify which `LdapTemplate` the repositories reference (for example, via `@EnableLdapRepositories(ldapTemplateRef = "ldapTemplate")` in manual configurations).

### 9.2. Swapping the Default Strategy When Needed

If a project only needs the suffix-appending strategy and accepts its limitations:

```java
import org.springframework.ldap.transaction.compensating.support.DefaultTempEntryRenamingStrategy;

DefaultTempEntryRenamingStrategy strategy =
        new DefaultTempEntryRenamingStrategy();
strategy.setTempSuffix("_pending");
manager.setRenamingStrategy(strategy);
```

This snippet assumes `manager` is the `ContextSourceTransactionManager` from the previous configuration; it is a **strategy-replacement snippet**, not a standalone bean.

## 10. Example Service: Unbind Followed by Error to Test Rollback

Suppose `uid=lan,ou=people,dc=example,dc=org` exists in a **test directory**. The following service method is called **from another Spring bean**, passing through the transaction proxy:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DirectoryRemovalService {

    private final LdapTemplate ldapTemplate;

    public DirectoryRemovalService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void removeUser(String uid, boolean failAfterStaging) {
        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        // Inside a transaction-aware context:
        // Spring LDAP temporarily renames the entry instead of deleting immediately.
        ldapTemplate.unbind(userDn);

        if (failAfterStaging) {
            // Only to illustrate failure and rollback in a test environment.
            throw new IllegalStateException("Simulated failure after unbind");
        }

        // Other LDAP operations in the same transaction could go here.
        // When the method succeeds, the transaction manager commits:
        // the entry at the temporary DN is deleted.
    }
}
```

### 10.1. When the Method Succeeds

```text
Call: removeUser("lan", false)

Before:    uid=lan,ou=people exists
In TX:     uid=lan moves to ou=tx-staging
Commit:    unbind temporary entry
After:     uid=lan no longer exists at original DN
           temporary entry no longer exists either
```

### 10.2. When the Method Throws RuntimeException

```text
Call: removeUser("lan", true)

Before:     uid=lan,ou=people exists
In TX:      uid=lan moves to ou=tx-staging
Exception:  IllegalStateException
Rollback:   rename temporary entry back to uid=lan,ou=people
After:      uid=lan returns if rollback succeeds
```

**Important condition:** this is the expectation in a **stable environment**. When connectivity drops, the server rejects the reverse rename, or another client reclaims the original DN, rollback can fail. Never log "rollback succeeded" merely because the Java method threw an exception.

### 10.3. Cases Where @Transactional Does Not Protect

| Scenario | Consequence |
| --- | --- |
| Calling `this.removeUser(...)` from a method in the same class | May bypass the Spring AOP proxy |
| Template does not use `TransactionAwareContextSourceProxy` | No interception to record compensating operations |
| `@Transactional` does not specify the right manager when multiple exist | Uses the wrong transaction manager |
| Error is caught and swallowed inside the service | Transaction may commit because the method returns normally |
| New thread runs LDAP operation without propagating transaction context | Executes outside the active transaction |
| Two independent LDAP directories in one method | No shared rollback/atomicity across two servers |
| Operation outside the list intercepted by Spring LDAP | Cannot be automatically compensated by the manager |
| Error occurs after commit already began cleaning the temporary DN | Restoration may be incomplete; reconciliation needed |

By default, Spring transactions roll back on **unchecked exceptions** (`RuntimeException`/`Error`); for checked exceptions, configure appropriate rollback rules. During testing, deliberately throw a `RuntimeException` to observe the boundary clearly.

## 11. "Temporary Renaming" Is Not "Business Renaming"

These two commands serve different purposes:

```java
ldapTemplate.rename(oldDn, newDn); // Business Modify DN.
ldapTemplate.unbind(oldDn);         // Business entry deletion.
```

Inside the transaction manager:

- `rename(oldDn, newDn)` is an **actual DN change operation**. On rollback, the manager can perform a reverse rename.
- `unbind(oldDn)` can be **temporarily implemented via rename**, because the original entry must be preserved until commit.
- `rebind(...)` can also need a temporary DN to keep the original entry.

An LDAP server audit trail showing Modify DN is not enough to conclude business code called `rename`. You must cross-check traces/requests, bean configuration, and before/after states.

### 11.1. Old RDN and Naming Attributes

LDAP Modify DN can affect the attribute values forming the RDN, depending on the `deleteoldrdn` flag and server behavior. For example, renaming `uid=lan` to `uid=lan_temp` may alter the set of `uid` values on the entry per protocol/server rules.

Therefore, "preserving the entry by changing its DN" **does not mean every attribute and reference is bit-for-bit immutable**. You must verify:

- Values of `uid`, `cn`, or naming attributes after a round-trip.
- Operational attributes like `modifyTimestamp` / `modifiersName`.
- Group membership `member` / `uniqueMember` or `manager` references.
- Server-side plugins that automatically rewrite references when a DN changes.

This is another reason you cannot **indiscriminately** use temporary suffix-renaming on entities acting as authorization keys or external identity bindings.

## 12. Common Issues When Using Temporary DNs

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NameNotFoundException` when moving to temporary subtree | Parent `ou=tx-staging` does not exist or base DN is wrong | Seed the OU properly before use; check relative DNs |
| `NameAlreadyBoundException` / `entryAlreadyExists (68)` | Temporary DN collision | Check collisions and strategy; never blindly delete existing DNs |
| `InsufficientAccessRightsException` / result code 50 | Missing move/rename/unbind/rollback permission | Configure least-privilege ACLs; avoid overly broad admin credentials |
| `NamingViolationException` / result code 64 | New name or location violates naming rules | Check schema/objectClass and RDN |
| `ObjectClassViolationException` / result code 65 | New attribute/RDN disallowed by schema | Check objectClass and naming attributes |
| `affectsMultipleDSAs (71)` | Move crosses supported DSA/naming context | Place staging subtree in the same supported naming context |
| Search still returns "deleted" user | Using Default; temporary entry remains in `ou=people` | Use a separate subtree or adjust search/ACLs |
| Parent OU deletion fails due to children | Default keeps temporary children in the tree | Use DifferentSubtree in tested workflows |
| Rollback fails to restore entry | Network loss, original DN occupied, ACL changed, or temp entry edited/deleted | Reconcile by DN/ID, alert, and run controlled recovery |
| Temp subtree accumulates many entries after crash | Transactions did not finish commit/rollback | Run an inventory/reconciliation job; never auto-delete without investigation |
| Two app instances collide on temp DN | Naming strategy not globally unique | Design identity/collision handling and run concurrency tests |
| Logs/traces leak user info | Logging full DNs, attrs, passwords, or raw data | Log source/operation/result code and correlation ID with redaction |
| Group data inconsistent after rename | Referential integrity plugin altered referencing DNs | Test rename/rollback paths with real groups |
| App marks deletion complete too early | Emitting events before commit deletes temp entry | Emit events based on verified state; use outbox/reconciliation if needed |

**LDAP result codes** are reference signals; Spring LDAP maps them to corresponding exceptions, and exact behavior/diagnostic text depends on the server. Never use a single error code alone to auto-delete temporary entries.

## 13. Why You Should Not Blindly Auto-Clean Temporary Entries

After a crash, you might see:

```text
ou=tx-staging,dc=example,dc=org
├── uid=lan17
├── uid=minh18
└── uid=mai19
```

There is no guarantee that:

- Every temporary entry is "garbage" after N minutes.
- Every entry has finished committing.
- Numeric-suffixed names were all generated by the same app version.
- Searching `uid=*17` tells you which transaction created the entry.

A safe reconciliation process should:

1. Identify the **logical source, DN, operation type, and timestamp** using authorized logs/traces/audits.
2. Inspect the entry at both the temporary DN **and** original DN, along with any immutable identifier provided by the server (such as `entryUUID` or `objectGUID`).
3. Check which transaction/request started, and whether a commit or rollback was confirmed.
4. Inspect group memberships, DN references, and side effects in other systems.
5. Pause or restrict competing writes during recovery.
6. Decide whether to **restore**, **finalize deletion**, or **quarantine for investigation** following an approved procedure.
7. Audit the recovery event and verify post-action state.

Never let a cron job run `ldapTemplate.unbind(...)` across the entire temporary subtree based solely on TTL without ownership verification rules. Faulty cleanup can **destroy the only remaining original copy** of an entry staged for rollback.

## 14. Consistency When Multiple Clients Operate Concurrently

Consider this scenario:

```text
T0: App A begins deleting uid=lan.
T1: App A renames uid=lan -> uid=lan_temp.
T2: App B sees original DN absent, creates a new uid=lan.
T3: App A encounters an error and wants to roll back.
T4: Rename uid=lan_temp -> uid=lan fails because target DN already exists.
```

This is an example of a **race condition** caused by the lack of transaction isolation. Even if both applications use `ContextSourceTransactionManager`, the LDAP server still does not know they are two transactions requiring mutual locking.

Risk mitigations:

- Identify entries by a stable key if supported by the directory; DNs can change.
- Use application/orchestrator-level locks **where appropriate**, noting that external locks also require crash and expiration handling.
- Use pre/post-operation state checks and LDAP assertion controls if supported by the server.
- Minimize transaction duration; avoid slow HTTP calls inside.
- Design conflict handling and manual remediation for uncompensable operations.

**Never treat a unique temporary name as an isolation mechanism.** It only reduces collisions in the staging storage area; it does not prevent a third party from editing the entry or recreating the old DN.

## 15. Permissions, Security, and Operating the Temporary Subtree

Because temporary entries can contain full user data—such as emails, photos, group info, certificates, or sensitive attributes—the temporary subtree must be treated like **production data**, not a "public trash bin."

| Risk | Mitigation |
| --- | --- |
| Anonymous users reading staging OU | Grant ACLs only to authorized service accounts/admins; disallow public searches |
| Service account has excessive privileges | Grant rename/move/unbind permissions strictly on source and target; audit usage |
| Staging OU outside managed domain | Place in the right naming context/DSA, never on another server |
| Forged TLS certificates | LDAPS/StartTLS with valid CA/truststore and hostname verification |
| Logs exposing sensitive DNs | Log managed correlation IDs, operation types, server aliases, and result codes |
| Automated reconciliation losing entries | Require decision/approval for indeterminate cases |
| Unintended group membership mutations | Test referential integrity plugins, referencing DNs, and ACLs |
| Abuse of delete/rename features | Enforce business authorization before calling `LdapTemplate.unbind` |

Never use an unrestricted LDAP admin credential simply because `DifferentSubtreeTempEntryRenamingStrategy` needs move permissions. Design the temporary OU and ACLs sensibly so compensation works without over-privileging.

## 16. Unit Testing the Strategies

Unit tests can verify the **temporary DN structure** without an LDAP server.

### 16.1. Default Strategy Appends Suffix

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.transaction.compensating.support.DefaultTempEntryRenamingStrategy;

DefaultTempEntryRenamingStrategy strategy =
        new DefaultTempEntryRenamingStrategy();

Name original = new LdapName("uid=lan,ou=people");
Name temporary = strategy.getTemporaryName(original);

if (!temporary.equals(new LdapName("uid=lan_temp,ou=people"))) {
    throw new AssertionError("Unexpected default temporary DN");
}

if (!original.equals(new LdapName("uid=lan,ou=people"))) {
    throw new AssertionError("Original DN was modified");
}
```

This test catches wrong suffixes and verifies the source parameter is not mutated. It **does not prove** the server permits renaming to that DN.

### 16.2. DifferentSubtree Strategy Moves Entry Out of Source OU

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.transaction.compensating.support.DifferentSubtreeTempEntryRenamingStrategy;

DifferentSubtreeTempEntryRenamingStrategy strategy =
        new DifferentSubtreeTempEntryRenamingStrategy("ou=tx-staging");

Name original = new LdapName("uid=lan,ou=people");
Name temporary = strategy.getTemporaryName(original);

Name parent = temporary.getPrefix(temporary.size() - 1);

if (!parent.equals(new LdapName("ou=tx-staging"))) {
    throw new AssertionError("Temporary DN is outside staging subtree");
}
if (temporary.equals(original)) {
    throw new AssertionError("Temporary DN must differ from source");
}
```

In JNDI `LdapName`, the rightmost RDN has index 0 and the leaf sits at `size() - 1`; therefore `getPrefix(size() - 1)` extracts the **parent DN**, not the leftmost string.

Tests **must not hardcode numeric suffixes** because the strategy may use a sequence; what must be verified is that the temporary name has the right parent and differs from the source name. If the app requires strong uniqueness across multiple instances, add concurrent integration tests.

## 17. Integration Testing Commit and Rollback on a Test Directory

To verify end-to-end behavior, you need a **test LDAP server** supporting Modify DN and relevant ACLs. A `getTemporaryName` unit test **is not enough**.

### 17.1. Preparing the DIT

```text
dc=example,dc=org
├── ou=people
│   └── uid=lan
├── ou=groups
│   └── cn=developers
└── ou=tx-staging
```

Seed dummy data with `ou=tx-staging` created **before starting transactions**. The test bind account must have permissions to read/rename/delete entries in the relevant branches.

### 17.2. Required Test Cases

| Case | Action | Final Verification |
| --- | --- | --- |
| Commit `unbind` | `removeUser("lan", false)` | Original DN is gone; no temporary entry for Lan remains |
| Rollback `unbind` | `removeUser("lan", true)` | Original DN restored; corresponding temporary entry is gone |
| Missing temporary parent | Delete staging OU **in test fixture**, not in transaction | Clear error raised; deletion not marked complete |
| Move ACL denied | Use a service principal lacking permission | Original entry not lost, or half-finished state is detected |
| Temporary DN collision | Seed colliding name per strategy | Collision signaled; other entry not overwritten |
| Connection loss mid-operation | Controlled server/network fault simulation | Indeterminate state reported; reconciliation required |
| Concurrent transactions | Two workers acting on one DN | Conflict detected; rollback not assumed guaranteed |
| Search with Default | Query under `ou=people` while entry is staged | Demonstrates risk of temp entry remaining in subtree |
| Search with DifferentSubtree | Query under `ou=people` while entry is staged | Temp entry stays outside business subtree |
| Recursive deletion | Multi-level tree | Verify right strategy; does not fail on leftover temp children |
| Rebind commit/rollback | Replace attributes inside transaction | Re-read entry/attributes and compare with prior data |
| DN references | Group with `member: uid=lan,...` | Verify plugin and membership after rename/rollback |

**Important:** you cannot observe the "currently staged" state simply by calling the transactional method and waiting for it to return; you must use a test hook or controlled thread coordination **before commit** in the test environment. Never insert long `Thread.sleep` calls into production transactions.

### 17.3. Checking Source and Staging DNs via Lookup

After the transaction completes, you can check both regions with `LdapTemplate.search`/`lookup`. However, DifferentSubtree may append numeric suffixes, so **never rely on looking up a guessed temporary DN**. Instead:

1. Diff the DIT on the test directory before and after.
2. If inspecting mid-transaction, capture the exact DN computed by the strategy inside the test itself.
3. Search the staging OU with narrow scope, tight bounds, and an appropriate test account.
4. Match the exact entry using readable non-sensitive attributes or IDs.
5. When testing rollback, re-read both naming values and DN references that server plugins may modify.

Do not run automatic staging OU cleanup at the end of a failed test before capturing enough diagnostic state; make sure fixture cleanup only ever runs against the test directory.

## 18. Practice Exercises

### Exercise 1. Predict the Temporary DN

Given:

```text
original = cn=Backend Team,ou=groups,dc=example,dc=org
strategy = DefaultTempEntryRenamingStrategy
suffix   = _temp
```

**Question:** What is the temporary DN, and does it still reside under `ou=groups`?

*Suggested answer:* `cn=Backend Team_temp,ou=groups,dc=example,dc=org`; **yes**, because only the leaf RDN changes.

### Exercise 2. Why Is Stripping the Suffix Insufficient?

Code searching `(objectClass=groupOfNames)` under `ou=groups` still sees a temporarily unbound group. Why is filtering `(!(cn=*_temp))` not a complete safeguard?

*Suggested answer:* Searches can see temporary entries; fixed suffixes might collide with real names and do not cover all strategies. Designing a separate temporary subtree with proper ACLs and search bases is usually clearer.

### Exercise 3. Choose a Strategy for Recursive Delete

An OU needs to be deleted along with its child entries inside a compensating transaction. Why can Default cause deleting the parent OU to fail?

*Suggested answer:* The "deleted" child entries still exist under the same OU with temporary names, so the parent OU is not empty. DifferentSubtree moves child entries out of the source tree, though Modify DN/ACL/server support must still be tested.

### Exercise 4. Distinguish Manager and Proxy

A transaction manager bean receives `TransactionAwareContextSourceProxy`, while `LdapTemplate` receives the raw `LdapContextSource` directly. What is wrong?

*Suggested answer:* The wiring roles are inverted. The manager must receive the **target ContextSource**; the template must receive the **transaction-aware proxy** wrapping that same target.

### Exercise 5. How Do Commit and Rollback Differ?

After `ldapTemplate.unbind(dn)` inside a transaction, when does the server actually receive the Delete command for the entry at the temporary DN?

*Suggested answer:* During the **commit phase**. In the preparation phase Spring LDAP uses Rename; rollback attempts to Rename back to the original DN.

### Exercise 6. Rollback After Network Loss

App A moves `uid=lan` to staging, then loses connectivity before rollback. Can it immediately return HTTP "undone"?

*Suggested answer:* No. It must treat the state as unknown, raise an alert, and reconcile against actual directory data.

### Exercise 7. Durable Identification

Why should you not rely solely on `uid=lan_temp` to identify an entry needing recovery?

*Suggested answer:* DNs can change, suffixes can collide, and another client might create a conflicting DN. You need transaction audit data paired with stable identifiers if supported by the server, plus content/ACL verification.

### Exercise 8. Permissions on the Staging Subtree

A service account has delete permission under `ou=people` but lacks move permission into `ou=tx-staging`. What can happen?

*Suggested answer:* The preparation rename step fails even though a normal delete would succeed. You must design least-privilege ACLs covering move, rollback, and commit without opening up the entire tree.

## 19. Key Takeaways

- **`TempEntryRenamingStrategy`** belongs to Spring LDAP and defines **`Name getTemporaryName(Name originalName)`**; it **only computes the temporary DN** and does not rename LDAP entries itself.
- Compensation for **`unbind`/`rebind`** uses **temporary renaming to preserve the original entry**, completing delete/replace only at commit; rollback attempts to rename back to the original DN.
- **`DefaultTempEntryRenamingStrategy`** appends a **`_temp`** suffix (customizable) to the leaf RDN, keeping the entry in the **same subtree**, which risks appearing in searches or blocking tree deletion.
- **`DifferentSubtreeTempEntryRenamingStrategy`** moves the entry to **another pre-existing subtree**, making it better suited to keep temporary entries out of business-branch searches. The strategy may add numeric suffixes but **does not promise absolute uniqueness**.
- Use **`ContextSourceTransactionManager(target)`** paired with **`TransactionAwareContextSourceProxy(target)`** for `LdapTemplate`; verify the right beans and `@Transactional(transactionManager = "ldapTxManager")`.
- This is a **client-side compensating transaction**, **not XA or a server-guaranteed multi-operation ACID transaction**. There is no isolation; network/concurrency/ACL failures can cause rollback to fail.
- When using a staging OU, ensure proper **naming context, schema, ACLs, TLS, monitoring, and reconciliation**. Never wipe the entire staging area as "trash" without verifying transaction state.
- Thoroughly test **commit, rollback, collisions, subtree deletion, permissions, network faults, concurrent writes, and DN references** against a test directory before deployment.

**Official references:**

- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): compensating transactions, operation lifecycle, and renaming strategies.
- [Spring LDAP Javadoc — TempEntryRenamingStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/TempEntryRenamingStrategy.html): `getTemporaryName(Name)` contract.
- [Spring LDAP Javadoc — DefaultTempEntryRenamingStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/support/DefaultTempEntryRenamingStrategy.html): `_temp` suffix and temporary-entry search caveats.
- [Spring LDAP Javadoc — DifferentSubtreeTempEntryRenamingStrategy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/support/DifferentSubtreeTempEntryRenamingStrategy.html): subtree staging, constructor, and sequence suffixes.
- [Spring LDAP Javadoc — ContextSourceTransactionManager](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): manager, setRenamingStrategy, and rollback/isolation limitations.
- [Spring LDAP Javadoc — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): DirContext interception.
- [Spring LDAP Javadoc — UnbindOperationExecutor](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/UnbindOperationExecutor.html): rename first, delete on commit.
- [Spring LDAP Javadoc — RebindOperationExecutor](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/RebindOperationExecutor.html): replacing entries via temporary staging.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Modify DN/Delete and result codes.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): RDNs, DNs, and escaping.
- [RFC 5805 — LDAP Transactions (Experimental)](https://www.rfc-editor.org/rfc/rfc5805): transaction extension, not equivalent to client-side compensation.
