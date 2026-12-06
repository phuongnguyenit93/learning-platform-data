# Updating or Replacing Related Objects on the Right Owning Side in JPA One-to-One Relationships

In Jakarta Persistence (JPA), a `@OneToOne` relationship connects two entities under the rule: **each record on one side associates with at most one record on the other side, and vice versa**. For example, an account has at most one user profile, and a profile belongs to exactly one account. In Java, both entities can hold references to each other; in a relational database, the link is typically stored using **a foreign key (FK) column with a uniqueness constraint**.

When updating or replacing a related object, the decisive question is: **which side owns the relationship (the owning side)?** In a bidirectional relationship, JPA uses the state on the owning side to synchronize the foreign key. Changing only the reference on the *inverse side* can make objects in memory look linked while the SQL data remains unchanged.

This lesson explains how to identify the owning side, update properties of a related object, transfer a link, replace one record with a new record, and handle common issues involving `UNIQUE`, `orphanRemoval`, `cascade`, `@MapsId`, transactions, and persistence contexts.

## 1. Distinguishing Java References from Database Links

Suppose an application has two entities:

- `UserAccount`: login account.
- `UserProfile`: extended profile information for an account.

In Java, we want to navigate in both directions:

~~~text
UserAccount                               UserProfile
------------------------                  ----------------------
id = 10                                   id = 501
email = "an@example.com"                  displayName = "An"
profile ----------------------┐     ┌---- account
                              │     │
                              └─────┘
~~~

In the database, a common design places the `account_id` FK in the `user_profiles` table:

~~~text
user_accounts                          user_profiles
--------------------------             ---------------------------------------
id (PK) | email                        id (PK) | account_id (FK, UNIQUE) | name
10      | an@example.com              501     | 10                      | An
20      | binh@example.com            502     | 20                      | Binh
~~~

Here:

1. `user_profiles.account_id` points to `user_accounts.id`.
2. `FOREIGN KEY` ensures a profile only points to an existing account.
3. `UNIQUE(account_id)` ensures one account is not referenced by two profiles simultaneously.
4. `NOT NULL(account_id)` ensures every profile has an account, if business rules require it.
5. Having the FK in the profile table makes **`UserProfile.account` the owning side of the relationship** in the corresponding JPA mapping.

Point 5 does not depend on whether account has a `setProfile()` method or which class hosts the editing screen. "Owning" is a term for **owning the link mapping**, not meaning that entity owns the entire business lifecycle of the other entity.

## 2. Identifying the Owning Side via `@JoinColumn` and `mappedBy`

In a bidirectional one-to-one relationship:

- The side using `@JoinColumn` to describe the FK is typically the **owning side**.
- The side using `@OneToOne(mappedBy = "...")` is the **inverse side**.
- The value of `mappedBy` is the **Java field or property name on the owning side**, not the SQL column name.

Example:

~~~java
// In UserProfile: owning side
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private UserAccount account;
~~~

~~~java
// In UserAccount: inverse side
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private UserProfile profile;
~~~

Diagram:

~~~text
                    mappedBy = "account"
UserAccount.profile --------------------------+
        (inverse side)                       |
                                             v
                                    UserProfile.account
                                        (owning side)
                                             |
                                    @JoinColumn("account_id")
                                             |
                                             v
                                 user_profiles.account_id
                                             |
                                    FOREIGN KEY + UNIQUE
                                             |
                                             v
                                    user_accounts.id
~~~

**A bidirectional Java relationship does not mean the database contains two foreign keys.** In the example above, two Java fields describe *one* link stored in *one* FK column.

If an entity merely declares `@OneToOne` without `mappedBy`, you cannot blindly assume it is the inverse side. Look at the entire mapping and how the provider is configured to store the link. Both sides independently declaring `@JoinColumn` can create two separate relationship mappings, contradicting the intent of one bidirectional relationship.

## 3. A Consistent JPA Model for Practice

The examples below use **field access**, since `@Id` and mapping annotations are placed on fields. The relationship is owned by `UserProfile`, and the profile table has its own surrogate PK. The Java snippets use the `jakarta.persistence` API.

### 3.1. `UserAccount` Entity on the Inverse Side

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true, length = 320)
    private String email;

    @OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
    private UserProfile profile;

    protected UserAccount() {
    }

    public UserAccount(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public UserProfile getProfile() {
        return profile;
    }

    // Maintains the Java reference on the inverse side.
    // Writing account_id must still be done through UserProfile.account.
    void synchronizeProfile(UserProfile profile) {
        this.profile = profile;
    }
}
~~~

`synchronizeProfile()` is package-private so business code in the same package can synchronize in-memory state. It **is not an FK update operation**. This method can live in another aggregate helper as long as the responsibility of updating the owning side is carried out consistently.

### 3.2. `UserProfile` Entity on the Owning Side

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.ForeignKey;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "user_profiles")
public class UserProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true,
        foreignKey = @ForeignKey(name = "fk_profile_account")
    )
    private UserAccount account;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Column(name = "biography", length = 1000)
    private String biography;

    @Version
    private long version;

    protected UserProfile() {
    }

    public UserProfile(String displayName, String biography) {
        this.displayName = displayName;
        this.biography = biography;
    }

    public Long getId() {
        return id;
    }

    public UserAccount getAccount() {
        return account;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getBiography() {
        return biography;
    }

    public void updateDetails(String newName, String newBiography) {
        this.displayName = newName;
        this.biography = newBiography;
    }

    void assignTo(UserAccount account) {
        this.account = account;
    }
}
~~~

`@Version` helps detect some concurrent updates to the same profile via optimistic locking. It **does not guarantee** that two concurrent transactions replacing an account's entire profile will be serialized; that case may require locking on account or another coordination mechanism.

### 3.3. Corresponding SQL Schema

Example DDL in PostgreSQL syntax:

~~~sql
CREATE TABLE user_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE user_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    biography VARCHAR(1000),
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_user_profiles_account UNIQUE (account_id),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES user_accounts(id)
);
~~~

`unique = true` in `@JoinColumn` is JPA metadata; the `UNIQUE(account_id)` constraint **must physically exist in the database** to prevent duplicate data from all write paths, including JDBC and tools outside the ORM. If the schema is created by migrations, the migrations themselves establish the physical constraint.

## 4. Classic Mistake: Updating Only the `mappedBy` Side

Suppose an account currently has no profile. The following code expresses the *intent* to attach a profile, yet only modifies the inverse side:

~~~java
UserAccount account = em.find(UserAccount.class, 10L);
UserProfile profile = new UserProfile("An", "Java programming");

account.synchronizeProfile(profile); // Changes only the inverse-side field.
em.persist(profile);                // profile.account was never set.
~~~

Because `UserProfile.account` has not been assigned:

- The owning side has no valid FK value to write.
- With `optional = false` and `account_id NOT NULL`, the provider/database may raise an error on flush.
- Even if those constraints were absent, editing `UserAccount.profile` alone is not the proper way to persist the link.

The correct link setup must assign the **owning side**:

~~~java
UserAccount account = em.find(UserAccount.class, 10L);
UserProfile profile = new UserProfile("An", "Java programming");

profile.assignTo(account);          // OWNING SIDE: determines account_id.
account.synchronizeProfile(profile); // INVERSE SIDE: syncs object graph.
em.persist(profile);
~~~

When the transaction commits, the provider can emit an INSERT into `user_profiles` with `account_id = 10`. Since `UserAccount` was retrieved via `find`, it is already a managed entity; the example does not need to re-persist account.

**Rule:** for the database to save the link properly, you must update the state of the owning side. So that Java code does not see contradictory views of the relationship within the same persistence context, update both references.

## 5. Updating Profile Data vs. Replacing the Profile Itself

The phrase "update profile" can refer to two very different requirements:

1. **Editing attributes of the same profile:** changing display name or biography; profile ID and FK remain unchanged.
2. **Replacing the profile record with another record:** deleting or detaching the old profile and attaching a new one; this can generate a new ID, alter lifecycles, and impact unique constraints.

If the business only requires changing name or biography, the first option is usually clearer and less costly:

~~~java
UserAccount account = em.find(UserAccount.class, accountId);
if (account == null) {
    throw new IllegalArgumentException("Account not found");
}

UserProfile profile = account.getProfile();
if (profile == null) {
    throw new IllegalStateException("Account has no profile yet");
}

profile.updateDetails("Nguyễn An", "Updated details");
// While profile remains managed, the provider tracks changes.
// Transaction commit will sync UPDATE per flush rules.
~~~

This operation **does not create a new `UserProfile` object, does not call `merge` on the managed entity, and does not touch `account_id`**. The database typically only needs to UPDATE data columns and version on the profile row, with no DELETE/INSERT needed.

### When Is Replacing the Entity Genuinely Needed?

Replacing with a new record can be a valid requirement when:

- The old profile belonged to a document version whose lifecycle must be closed.
- There is an explicit requirement to allocate a new code/ID.
- Old data must be deleted and a new object built under different lifecycle rules.
- The domain defines them as two distinct entities rather than the same edited profile.

If other tables still reference the old profile, deleting it may be blocked by foreign keys. In that case, consider updating in place, storing history, or migrating references before deleting. Do not use "replace entity" as the default way to update a few fields.

## 6. Creating a Profile Initially: Owning-Side Operations and Transactions

A service method running inside a transaction can be written as:

~~~java
public UserProfile createProfile(
        EntityManager em,
        long accountId,
        String displayName,
        String biography) {

    UserAccount account = em.find(UserAccount.class, accountId);
    if (account == null) {
        throw new IllegalArgumentException("Account not found");
    }
    if (account.getProfile() != null) {
        throw new IllegalStateException("Account already has a profile");
    }

    UserProfile profile = new UserProfile(displayName, biography);
    profile.assignTo(account);            // FK column on owning side.
    account.synchronizeProfile(profile);  // Sync inverse side.

    em.persist(profile);
    return profile;
}
~~~

In this case, `account.getProfile() == null` is a useful business check, **not an absolute duplicate-prevention measure**. Two concurrent requests can both observe an account without a profile. The database's `UNIQUE(account_id)` constraint protects uniqueness; the application must handle conflicts and roll back properly.

With `GenerationType.IDENTITY`, the provider may have to send the INSERT before commit to obtain the ID. Do not infer that `persist` always waits until commit to emit SQL; equally, do not treat `persist` succeeding as meaning the transaction is committed.

### A Minimal Java SE Transaction

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    createProfile(em, 10L, "An", "Java programming");
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

This example is for a `RESOURCE_LOCAL` transaction. In Spring or Jakarta EE, transactions are usually managed by the framework/container and the service is called within an appropriate transaction boundary.

## 7. Replacing an Old Profile with a New Record When the FK Is UNIQUE

Suppose account 10 currently points to profile 501:

~~~text
user_profiles
id=501, account_id=10, display_name="An"
~~~

We want to replace it with profile 700:

~~~text
user_profiles
id=700, account_id=10, display_name="Nguyễn An"
~~~

If we simply create a new profile and call `persist` while the old profile remains, the database encounters two rows with `account_id = 10`. The `UNIQUE(account_id)` constraint rejects that operation.

Even if code marks the old profile for removal and the new profile for insertion in the same transaction, **do not assume the provider always executes DELETE before INSERT**. Flush order depends on the provider and pending operations; INSERT may execute while the old row still exists and trigger a unique constraint error.

### Clear Pattern: Remove Old, Flush, Then Create New

With the mapping in Section 3 **not declaring automatic `orphanRemoval`**, a unit of work can be written as:

~~~java
public UserProfile replaceProfile(
        EntityManager em,
        long accountId,
        String newDisplayName,
        String newBiography) {

    UserAccount account = em.find(UserAccount.class, accountId);
    if (account == null) {
        throw new IllegalArgumentException("Account not found");
    }

    UserProfile oldProfile = account.getProfile();
    if (oldProfile != null) {
        em.remove(oldProfile);              // Old profile is managed.
        account.synchronizeProfile(null);   // Sync inverse side.
        em.flush();                         // Push DELETE to DB before INSERT.
    }

    UserProfile replacement =
            new UserProfile(newDisplayName, newBiography);
    replacement.assignTo(account);         // Owning side sets account_id.
    account.synchronizeProfile(replacement);
    em.persist(replacement);

    return replacement;
}
~~~

All operations above must execute within the **same transaction**. `flush()` ensures the provider synchronizes pending changes up to that point, including the scheduled DELETE; it **does not commit**. If the new INSERT fails, the transaction can roll back both deleting the old profile and creating the new one.

Conceptual sequence:

~~~text
Transaction begins
       |
       v
Find account, load oldProfile
       |
       v
em.remove(oldProfile)
account.profile = null (sync memory)
       |
       v
em.flush() --> DELETE old profile
       |
       v
replacement.account = account (OWNING SIDE)
account.profile = replacement (INVERSE SIDE)
       |
       v
em.persist(replacement) --> INSERT when provider needs
       |
       v
COMMIT --> transaction completes
~~~

**Preconditions for this pattern:**

- The old profile must be allowed to be deleted by business rules, with no other FKs blocking deletion.
- No other cascade or orphan removal mechanism causes duplicate deletes or unpredictable behavior during the same operation.
- The transaction spans both DELETE and INSERT; an error in between must trigger a rollback.
- Account may have been loaded with profile in the current context; here `synchronizeProfile()` keeps Java state consistent.
- Concurrent profile-replacement transactions must still handle lock/unique constraint conflicts or use appropriate coordination.

After commit, the new profile ID **differs** from the old profile ID. If APIs or other tables depend on the old ID, this may be an unsuitable change; consider in-place editing or versioning.

## 8. When the Owning Side Resides on `UserAccount`

Not every one-to-one relationship puts the FK in the profile table. The `user_accounts` table could hold `profile_id`:

~~~sql
CREATE TABLE user_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE user_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    profile_id BIGINT UNIQUE,
    CONSTRAINT fk_account_profile
        FOREIGN KEY (profile_id) REFERENCES user_profiles(id)
);
~~~

Corresponding mapping:

~~~java
// In UserAccount: OWNING SIDE because accounts table holds profile_id.
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "profile_id", unique = true)
private UserProfile profile;
~~~

~~~java
// In UserProfile: INVERSE SIDE.
@OneToOne(mappedBy = "profile")
private UserAccount account;
~~~

With this layout, calling `account.setProfile(newProfile)` or modifying the mapped field on `UserAccount` is what updates FK `user_accounts.profile_id`. Modifying `profile.account` alone on the `mappedBy` side will not write the FK.

### Changing the Link Differs from Deleting the Old Object

If account currently references profile 501 and switches to profile 700:

~~~text
Before:
user_accounts.id=10, profile_id=501

After:
user_accounts.id=10, profile_id=700
~~~

Here an UPDATE on `user_accounts` suffices to switch the link. **Profile record 501 is not automatically deleted** unless business rules or lifecycle configuration require it. If you want it deleted, establish a clear lifecycle ownership policy, orphanRemoval, or appropriate remove operation.

A unidirectional Java model might only have `UserAccount.profile`; there is no need to create `UserProfile.account` if business logic does not require reverse navigation. What matters remains where the FK is stored.

## 9. Does `cascade` Replace Updating the Owning Side?

**No.** Cascade only propagates certain entity management operations between related objects. It does not reverse relationship ownership.

Example:

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.PERSIST)
private UserProfile profile;
~~~

When calling `em.persist(account)` with a new profile attached to account, cascade can help persist the profile. Still, **`profile.account` must point to the right account** so the provider can save `account_id`, because `UserProfile` is the owning side.

| Mechanism | Purpose | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| `CascadeType.PERSIST` | Propagates persist | Does not assign FK if owning side is unset |
| `CascadeType.MERGE` | Propagates merge | Does not turn inverse side into owner |
| `CascadeType.REMOVE` | Propagates remove | Not equivalent to database delete policy |
| `CascadeType.ALL` | Combines standard cascades | Does not mean all links auto-sync bidirectionally |
| `orphanRemoval = true` | Deletes child when removed from lifecycle-owning relationship | Does not guarantee SQL order favorable to unique FK |

In particular, putting `CascadeType.ALL` on every relationship out of habit can cause deletions or updates to propagate farther than intended. Only enable cascades when the **business lifecycle** genuinely requires them.

## 10. `orphanRemoval` When Replacing in One-to-One

For a child tightly bound to the parent's lifecycle, you can declare:

~~~java
// In UserAccount
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true)
private UserProfile profile;
~~~

If the old profile is removed from the relationship, the provider may mark it for deletion per orphan removal semantics. However, remember:

1. **`orphanRemoval` is entity lifecycle management behavior.** It differs from database FK `ON DELETE CASCADE`.
2. **The FK owner remains `UserProfile.account`**, so code must keep both sides synchronized.
3. When replacing an old profile with a new profile sharing `account_id`, the provider may have to perform DELETE and INSERT; **unique constraints can fail if INSERT happens before DELETE**.
4. Orphan removal fits child objects owned by the parent's lifecycle, not profiles that are shared or exist independently.

Example of changing object state:

~~~java
UserProfile old = account.getProfile();
UserProfile next = new UserProfile("New Name", "New Bio");

// Merely illustrates intent to change in the object graph:
account.synchronizeProfile(next);
next.assignTo(account);
// old is removed from account's reference.
~~~

If the mapping has orphan removal, unlinking can lead to deleting `old` on flush. **Do not assume the snippet above is guaranteed portable across every database with `UNIQUE(account_id)`.** Understand provider SQL ordering, managed state, and existing constraints. If portability and explicit ordering matter, choose a delete/flush-then-insert strategy in the same transaction with a mapping designed for it, or update the old profile's content instead of creating a new row.

### Orphan Removal Does Not Automatically Mean "Move to a New Parent"

With a child managed as a lifecycle-owned component, detaching it from the old parent and attaching it to another parent is delicate. JPA specifies orphan removal semantics for entities detached from the relationship; **do not assume you can reattach a soon-to-be-deleted orphan to another parent and get identical behavior across providers**.

If the business requires *moving* a profile with its identity intact to another account, model ownership clearly and avoid automatic orphan removal if it conflicts with transfer intent.

## 11. Moving an Existing Profile to Another Account

Suppose profile 501 is linked to account 10, and the business then requires linking this profile to account 20 **without creating a new profile**.

With the FK mapped on `user_profiles.account_id`, the write operation is changing the owning side:

~~~java
UserProfile profile = em.find(UserProfile.class, 501L);
UserAccount destination = em.find(UserAccount.class, 20L);

if (profile == null || destination == null) {
    throw new IllegalArgumentException("Object not found");
}
if (destination.getProfile() != null) {
    throw new IllegalStateException("Destination account already has a profile");
}

UserAccount previousAccount = profile.getAccount();
if (previousAccount != null) {
    previousAccount.synchronizeProfile(null);
}

profile.assignTo(destination);              // Owning side changes account_id.
destination.synchronizeProfile(profile);    // Sync inverse side.
~~~

While profile remains managed in the transaction, the provider can execute a conceptual UPDATE:

~~~sql
UPDATE user_profiles
SET account_id = 20
WHERE id = 501;
~~~

Points to watch:

- `UNIQUE(account_id)` in the database prevents destination from having more than one profile, yet Java checks remain useful for clear messages.
- If two transactions perform this concurrently, locking or conflict detection is required; Java checks cannot stop race conditions.
- If the app disallows transferring profiles per business rules, reject the operation right in the domain service.
- If `account_id` is also the **primary key** of profile via `@MapsId`, switching accounts also alters profile's identifier, making it no longer a simple relationship UPDATE.

A bidirectional one-to-one must stay consistent in the object graph, because the inverse side may already be loaded in the persistence context. Without updating Java references, `previousAccount.getProfile()` might temporarily still return the moved profile until state is refreshed/cleared.

## 12. Shared Primary Key: `@MapsId` Changes Replacement

Another one-to-one design gives **profile the same primary key as account**. Here `user_profiles.account_id` is both PK and FK:

~~~sql
CREATE TABLE user_profiles (
    account_id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    biography VARCHAR(1000),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES user_accounts(id)
);
~~~

Illustrative mapping:

~~~java
@Entity
@Table(name = "user_profiles")
public class UserProfile {

    @Id
    private Long accountId;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private UserAccount account;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected UserProfile() {
    }
}
~~~

Here `UserProfile.account` remains the owning side since the field holds `@JoinColumn`, yet the profile's ID **is derived from the linked account's ID**. Saving requires account to have an appropriate identifier and profile to be assigned the right account.

### Consequences for Updating/Replacing

- **Editing profile attributes:** updating the same row by PK `account_id`, usually the natural choice.
- **Creating profile initially:** `profile.account = account` must be assigned before persist.
- **Moving profile to another account:** changes the primary key itself, violating the immutable-identity assumption of managed entities; do not implement as an ordinary setter.
- **Deleting then creating a new profile for the same account:** both the old row and the new row share PK `account_id`; handle deletion and the persistence context carefully, because two independent managed entities with the same JPA identity cannot coexist simultaneously in one context.

With a shared PK, instantiating a new Java object while keeping the same `account_id` **does not give the profile a different identity**. If the business goal is really updating the profile, modifying the existing managed entity in place usually causes far fewer surprises.

## 13. One-to-One Schema Variations and Replacement Implications

| Design | Profile PK | Link Column | JPA Owning Side | Replacement Caveats |
| --- | --- | --- | --- | --- |
| FK on profile, separate PK | `user_profiles.id` | `user_profiles.account_id UNIQUE` | `UserProfile.account` | Delete old row and clear UNIQUE conflict before inserting new |
| FK on account, separate PK | `user_profiles.id` | `user_accounts.profile_id UNIQUE` | `UserAccount.profile` | UPDATE FK; old profile remains unless explicitly deleted |
| Shared PK | `user_profiles.account_id` | Same column is both PK and FK | `UserProfile.account` with `@MapsId` | Cannot have two managed entities with same PK at once; in-place edit usually fits |
| Link via intermediate table | Separate PK on each side | Join table with FKs and UNIQUE constraints matching multiplicity | Side declaring `@JoinTable` | Update link row, mind uniqueness of both sides |

The table above shows: **`@OneToOne` does not by itself tell you which column needs an UPDATE**. Identify the storage structure first, then determine which field acts as the owning side.

## 14. One-to-One via `@JoinTable`

Sometimes legacy schemas do not put FKs directly on either table, using a link table instead:

~~~text
user_accounts            account_profile_links            user_profiles
id                       account_id | profile_id           id
10                       10         | 501                  501
20                       20         | 502                  502
~~~

JPA can use:

~~~java
@OneToOne(fetch = FetchType.LAZY)
@JoinTable(
    name = "account_profile_links",
    joinColumns = @JoinColumn(name = "account_id"),
    inverseJoinColumns = @JoinColumn(name = "profile_id")
)
private UserProfile profile;
~~~

Assuming this annotation sits in `UserAccount`, that entity is the owning side. The `account_id` and `profile_id` columns live in the **intermediate table**, not directly in the account or profile table.

For the schema to enforce one-to-one cardinality, you typically need:

~~~sql
CREATE TABLE account_profile_links (
    account_id BIGINT NOT NULL UNIQUE,
    profile_id BIGINT NOT NULL UNIQUE,
    FOREIGN KEY (account_id) REFERENCES user_accounts(id),
    FOREIGN KEY (profile_id) REFERENCES user_profiles(id)
);
~~~

If `UNIQUE(account_id)` is omitted, one account could have multiple link rows; if `UNIQUE(profile_id)` is omitted, one profile could attach to multiple accounts. Using `@JoinTable` does not exempt you from designing DB constraints.

When changing profile on the owning side, the provider updates the **link row** per the mapping; do not assume it always updates an FK on the account or profile table.

## 15. `optional`, `nullable`, `unique`, and Scope of Guarantees

Suppose the FK-owning mapping is on profile:

~~~java
@OneToOne(optional = false)
@JoinColumn(
    name = "account_id",
    nullable = false,
    unique = true)
private UserAccount account;
~~~

Meaning of each component:

| Declaration | Meaning at JPA/Schema Layer | Physical Requirement |
| --- | --- | --- |
| `optional = false` | Relationship on this entity is described as mandatory | Combine with appropriate checks and constraints |
| `nullable = false` | Column metadata disallows NULL during DDL generation | `account_id NOT NULL` in DB |
| `unique = true` | Column metadata must be unique during DDL generation | `UNIQUE(account_id)` in DB |
| `@ForeignKey(name = ...)` | Customizes FK metadata during DDL generation | Actual FOREIGN KEY constraint |

**Subtlety:** `UserProfile.account` being a mandatory relationship does not mean *every UserAccount must have a UserProfile*. The FK constraint on the profile table only guarantees **every profile belongs to an existing account**; it does not force every account to have a profile row. If the business requires every account to have a profile, there must be a simultaneous creation flow or appropriate supplementary model/constraints.

A one-to-one can be `0..1 ↔ 1`, `0..1 ↔ 0..1`, or follow other mandatory rules. Describe **cardinality from both sides** and verify what the schema actually guarantees.

## 16. UNIQUE Errors When Replacing Objects: Causes and Solutions

A classic error:

~~~text
Before transaction:
user_profiles(id=501, account_id=10)

During transaction:
remove(profile 501)
persist(profile 700, account_id=10)

Actual SQL if INSERT runs before DELETE:
INSERT (... account_id=10 ...)     --> UNIQUE violation
DELETE FROM user_profiles WHERE id=501
~~~

This is not necessarily a bug in `@OneToOne`. It is usually a consequence of a **valid UNIQUE constraint** and **SQL ordering mismatched with replacement intent**.

Solutions:

1. **Prefer in-place updates** if the object is conceptually the same profile: modify fields of the managed entity, preserving ID.
2. **Delete then flush before inserting** within the same transaction when truly replacing the row and unblocked by other FKs.
3. **Design the relationship to swap the FK instead of replacing rows** if ownership sits on account and the domain permits profiles to exist independently.
4. **Use versioning/history** if old profiles must be preserved rather than physically deleted.
5. **Define clear transaction boundaries and concurrency rules** to prevent two concurrent replacement operations.

Do not "fix" the error by dropping UNIQUE if the business still requires one-to-one. Dropping the constraint allows multiple profiles to belong to the same account even when JPA declares `@OneToOne`.

## 17. Transactions, `flush`, and Rollback During Replacement

The difference among the three operations:

- **`persist()`:** brings a new entity under management to be saved; SQL may execute immediately or upon flush depending on provider/ID generation strategy.
- **`flush()`:** synchronizes pending persistence context changes down to the database within the current transaction.
- **`commit()`:** ends the transaction and confirms committed changes per DBMS semantics.

A transaction-boundary-safe replacement flow:

~~~text
BEGIN
  -> LOAD account and old profile
  -> REMOVE old profile
  -> FLUSH delete
  -> PERSIST new profile with owning FK set
COMMIT
~~~

If the new INSERT fails, rollback restores the database to its pre-transaction state. **Flush does not turn data into a committed outcome.**

After a persistence error, do not try to keep using the same transaction or EntityManager as if no error occurred. In rollback scenarios, finish the transaction and process a new unit of work with an appropriate context.

### Avoiding SQL `UPDATE` Setting FK to `NULL` When the Schema Disallows It

With FK `user_profiles.account_id NOT NULL`, if code executes:

~~~java
oldProfile.assignTo(null);
em.flush();
~~~

the provider may attempt to UPDATE `account_id = NULL`, violating NOT NULL. This differs from **deleting** the old profile record. When the rule is replacing the row, use explicit delete or an appropriate lifecycle model; do not assume you can "detach" the old profile by setting a mandatory FK to null before proceeding.

In the replacement example in Section 7, the code calls `em.remove(oldProfile)` and updates the inverse reference without setting the old owning FK to null.

## 18. Two Concurrent Requests Updating or Replacing a Profile

Suppose both request A and request B read account 10 with no profile yet:

~~~text
Request A                     Request B
-----------                   -----------
account.profile == null       account.profile == null
create profile A              create profile B
account_id = 10               account_id = 10
INSERT                        INSERT
             UNIQUE(account_id)
       One operation must hit a conflict
~~~

This is a **race condition** that checking `if (account.getProfile() == null)` cannot solve. The database unique constraint is the last line of defense.

When **two requests concurrently replace** an existing profile, delete conflicts, version conflicts, or UNIQUE errors can occur depending on transaction ordering. One strategy is locking the account before replacing, provided all write paths participate in the same locking protocol:

~~~java
UserAccount account = em.find(
        UserAccount.class,
        accountId,
        LockModeType.PESSIMISTIC_WRITE);
~~~

The snippet above requires a transaction and importing `jakarta.persistence.LockModeType`. The provider typically requests an appropriate DB lock, such as via a `SELECT FOR UPDATE` variant; execution capability and deadlock risk depend on the DBMS.

Another option is optimistic locking with `@Version` on the **aggregate root** and an appropriate version increment mechanism, such as requesting `OPTIMISTIC_FORCE_INCREMENT` when multiple child-replacement operations must contend on the same parent. Placing `@Version` only on the old profile **does not protect** against two requests concurrently creating the initial profile.

After catching a locking or unique constraint error, the application should:

1. Roll back the failed transaction.
2. Distinguish expected business conflicts from infrastructure failures.
3. Return an appropriate business status or retry **in a new transaction** if the operation is idempotent/safe to retry.
4. Avoid infinite automatic retries or repeating side effects like sending emails outside the transaction.

## 19. Managed, Detached Entities, and `merge()` When Updating Relationships

JPA distinguishes **new**, **managed**, **detached**, and **removed** entities. When handling one-to-one relationships:

- An entity returned by `em.find(...)` is typically managed in that context.
- A freshly created `new UserProfile(...)` is new/transient and must be persisted to create a row.
- A detached entity may hold stale profile references or out-of-sync state; do not treat it as always reflecting the database.
- A removed entity is pending deletion in the context; do not reuse that instance as a new profile.

### `merge()` Is Not Automatic "Relationship Replacement"

Suppose an API constructs a detached graph:

~~~java
UserAccount detachedAccount = ...;
UserProfile detachedProfile = ...;
detachedAccount.synchronizeProfile(detachedProfile);
~~~

If `UserProfile.account` has not been set, calling `em.merge(detachedAccount)` does not turn the inverse side into the owning side. Furthermore, the return value of `merge` is a **returned managed instance**; do not assume the passed-in detached object itself becomes managed.

In profile-editing APIs, a more controllable pattern is usually:

1. Receive a DTO containing editable fields.
2. Open a transaction.
3. Fetch managed entities by ID and check access permissions.
4. Update the right properties or owning side per business rules.
5. Let JPA synchronize changes at flush/commit.

Merging an entire input object graph also risks overwriting uneditable fields, loading, or cascading unintended entities. That is a good reason to separate **APIs' incoming DTOs** from **managed entities**.

## 20. Fetch Type Does Not Determine Ownership

The default for `@OneToOne` in JPA is `FetchType.EAGER`; you can configure:

~~~java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private UserProfile profile;
~~~

`LAZY` pertains only to the data-loading plan; it does not grant the inverse side authority to write the FK. Some providers have limitations or require bytecode enhancement to lazy-load inverse-side one-to-one relationships. Thus, `account.getProfile()` may trigger queries and actual behavior depends on the provider.

When a service replaces a profile:

- Accessing `account.getProfile()` should happen inside a valid transaction/persistence context.
- Do not rely on a detached entity to know the account's latest profile.
- If profile needs to be loaded with account, use JPQL `LEFT JOIN FETCH` or an entity graph.
- Do not let fetch strategies obscure the requirement to update the owning side.

JPQL example:

~~~java
UserAccount account = em.createQuery(
        "SELECT a FROM UserAccount a "
      + "LEFT JOIN FETCH a.profile "
      + "WHERE a.id = :id",
        UserAccount.class)
    .setParameter("id", accountId)
    .getSingleResult();
~~~

Fetch queries only help load relationships; FK modifications are still governed by owning-side metadata.

## 21. Profile Replacement APIs and HTTP PUT/PATCH Semantics

In a REST API, a `PUT /accounts/10/profile` request may mean **replacing the entire representation content of the profile** while keeping the same resource identity. It does not force the database to DELETE the old row and INSERT a new row.

Example DTO:

~~~java
public record UpdateProfileRequest(
        String displayName,
        String biography) {
}
~~~

The service can load the managed profile and call:

~~~java
profile.updateDetails(
        request.displayName(),
        request.biography());
~~~

Conversely, a business requirement such as "close the old profile and create a new profile with a new ID" truly demands replacing the entity. **The word "replace" in an API protocol does not dictate the persistence strategy.** Determine the domain object's identity and lifecycle before changing mappings.

In multi-tenant APIs, verify that the account belongs to the tenant and the caller has permission to modify it. An unpredictable profile ID or unique FK does not replace authorization.

## 22. Switching from FK One-to-One to Shared PK or Vice Versa

Suppose a system currently uses:

~~~sql
user_profiles(
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE
)
~~~

Later the team wants to switch to:

~~~sql
user_profiles(
    account_id BIGINT PRIMARY KEY
)
~~~

This is an **identity model change**, not just adding `@MapsId` in Java code. You must:

1. Inspect existing rows, duplicate FKs, and foreign keys referencing `user_profiles.id`.
2. Determine whether other systems rely on the independent profile ID.
3. Design migrations for PKs, FKs on related tables, and historical data.
4. Align JPA mappings, APIs, and queries with the new schema.
5. Re-evaluate replacement semantics: with a shared PK, creating a new profile for the same account does not yield a different identity.

Similarly, moving the FK from `user_profiles.account_id` to `user_accounts.profile_id` **reverses the owning side**. Link data migration, constraint updates, and rewriting all update/replacement logic around the new owning side are required.

A "profile updated yet DB didn't change" bug after migration can stem from code still updating the inverse side from the old mapping.

## 23. Common Errors When Updating One-to-One Relationships

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Setting `account.profile = p` leaves FK unchanged | `UserAccount.profile` has `mappedBy` (inverse side) | Set `p.account = account` on owning side; sync both references |
| Inserting new profile fails with UNIQUE `account_id` | Old profile is still linked in the DB | Update old in place or delete/flush old before inserting |
| INSERT fails with NOT NULL `account_id` | New profile lacks owning reference | Set `profile.account` before persisting |
| Deleting old profile is blocked by another FK | Other tables still reference profile ID | Pick lifecycle policy, update links, or avoid deletion |
| Updating inverse field looks right in Java code | In-memory object graph differs from database | Never rely on getters as proof FK was written; update owner |
| Replacing a profile deletes unexpected objects | Overly broad cascade/remove config | Cascade only according to lifecycle ownership |
| Moving child to new parent deletes it | Orphan removal on lifecycle-owning relationship | Clarify move vs. delete; do not casually reattach orphans |
| `em.merge(detached)` fails to save expected link | Detached graph or inconsistent owning side | Load managed entity, update owner intentionally |
| Two requests create profiles concurrently | "Does not exist" check suffered a race | Unique constraint and concurrency strategy |
| `@MapsId` yet trying to change account on managed profile | Changing FK also alters primary key | Treat shared PK as dependent identity; do not alter ID directly |
| `@OneToOne(fetch=LAZY)` still runs unexpected SELECTs | Provider lazy limitations for inverse one-to-one | Check real SQL, consider fetch plan/enhancement |
| `@JoinColumn(unique=true)` yet DB allows duplicates | Physical schema lacks UNIQUE | Migrate constraint, inspect existing data |

## 24. Practical Workflow for Updating the Right Owning Side

For any `@OneToOne` relationship, verify in sequence:

1. **Where is the relationship stored?** FK in table A, table B, shared PK, or join table?
2. **Which mapping is the owning side?** Look for `@JoinColumn`/`@JoinTable`; the side with `mappedBy` is inverse.
3. **What is the requirement actually changing?** Content of the same entity, switching the link to another entity, or deleting the old entity to create a new one?
4. **Are the objects managed?** If detached, reload or merge with tight control.
5. **Update the owning side first.** This is where the provider reads the FK to write.
6. **Synchronize the inverse side in memory.** Keep both reference directions consistent so business code doesn't read stale state.
7. **Clarify lifecycle behavior.** Do `cascade`, `orphanRemoval`, or external FKs affect deletion/replacement?
8. **Check constraints.** Do UNIQUE, NOT NULL, and FKs allow intermediate states?
9. **Choose SQL order and transactions.** When replacing a row with UNIQUE, consider flushing the delete before inserting within the same transaction.
10. **Handle concurrency.** Unique constraints, optimistic/pessimistic locking, and clear conflict responses.

This workflow turns vague questions like "why didn't the setter save the relationship?" into concrete checks: **which side's setter was called, where the DB stores the FK, and what state the transaction is in**.

## 25. Applied Questions and Scenarios

### Scenario 1 — Only Updating Biography

Account 10 has profile 501. The user only edits `biography`. Do we need to delete 501 and create another profile?

**Hint:** No. That is updating an attribute of the same entity. Fetch the managed profile and edit its field inside a transaction, keeping ID and FK intact.

### Scenario 2 — Assigning Only the `mappedBy` Side

`UserAccount.profile` has `mappedBy = "account"`. The application attaches a new profile to account and persists profile, forgetting to set `profile.account`. Why does it fail?

**Hint:** The owning side holds no account to write the FK; a NOT NULL/FK error can occur. You must set `profile.account` and sync `account.profile`.

### Scenario 3 — Replacing Hits UNIQUE

Code calls `em.remove(old)` then `em.persist(next)` in the same transaction. The DB reports duplicate `account_id`. What is the likely cause?

**Hint:** The new INSERT may be running before the old DELETE. If the domain genuinely needs a new row and the schema allows deleting the old one, consider flushing DELETE before INSERT; or edit `old` in place if identity need not change.

### Scenario 4 — With `orphanRemoval = true`

A user wants to transfer a profile from account A to B while keeping its ID. The mapping on A has orphan removal. Should we just remove the profile from A and attach it to B?

**Hint:** Do not assume that operation is portable; orphanRemoval may delete the detached entity. Review lifecycle ownership and pick a model that explicitly supports transferring.

### Scenario 5 — Shared PK

`UserProfile.accountId` is both PK and FK via `@MapsId`. Can `profile.account` be changed from account 10 to account 20 like editing an ordinary column?

**Hint:** No. The FK value is part of the entity's identifier. Switching accounts amounts to changing the primary key, violating JPA's stable-identity assumption.

### Scenario 6 — FK in the Account Table

The schema has `user_accounts.profile_id UNIQUE`. `UserAccount.profile` has `@JoinColumn(name = "profile_id")`. Which object must be updated to attach profile 700?

**Hint:** Account is the owning side; modify `UserAccount.profile` and sync any reverse reference. Profile 501 will not be deleted automatically unless lifecycle rules require it.

### Scenario 7 — Two Requests Create Profiles Concurrently

Both requests see an account without a profile and persist a new profile. One request fails with UNIQUE. Should we drop UNIQUE to fix it?

**Hint:** No. UNIQUE is the rightful constraint for a one-to-one relationship. Handle the conflict and consider locking/transaction coordination.

### Scenario 8 — Inconsistent Data After Switching

`profile.account` was switched from A to B; the database UPDATE succeeded, yet in the same persistence context, `A.getProfile()` still returns the old profile. Why?

**Hint:** JPA does not guarantee all references on both sides of the object graph stay synchronized when only one field changes. The application should also update the inverse side in memory.

## Conclusion

**In a bidirectional one-to-one relationship, the owning side decides how JPA writes the link**, usually identified by `@JoinColumn` or `@JoinTable`; the side with `mappedBy` is merely the reverse view of the same relationship. To change the link, you must update the owning side while maintaining the inverse reference in memory so the entity graph remains consistent.

When replacing a related object, distinguish **updating the content of the same entity** from **deleting the old record and creating a new record**. The latter directly interacts with `UNIQUE` on the FK, SQL ordering, `orphanRemoval`, cascades, identity, and transactions. If the schema uses a shared PK via `@MapsId`, changing the relationship is also an identity change, so it should generally not be handled like an ordinary setter.

A reliable one-to-one operation keeps three things in sync: **the right owning side in JPA, the right FK/UNIQUE constraints in the database, and the right business lifecycle rules**.
