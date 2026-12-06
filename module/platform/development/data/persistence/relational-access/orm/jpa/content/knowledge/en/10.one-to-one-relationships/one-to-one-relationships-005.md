# Handling Optional Relationships and Unpersisted Related Entities

In a JPA data model, a **one-to-one** relationship does not necessarily mean both entities must always exist at the same time. An account can be created first, with an extended profile added only when the user fills in their details. A customer might not have a loyalty card yet; an employee might not yet be issued an access account; an order might not have a refund receipt yet.

These cases lead to two different design questions:

1. **Is the relationship allowed to be absent?** For example, `Account.profile == null` is a valid state when a user has not yet created a profile.
2. **If a related object exists in Java but has not been written as a row in the database, how will JPA save it?** For example, `Account.profile` references `new Profile(...)`, yet no one has called `persist(profile)`.

These two questions are easily conflated. In JPA, **`optional = true` governs whether an association can be `null`**, while **cascade persist or explicit persist operations govern the lifecycle of a related entity that does not yet exist in the database**. Choosing the right mapping, owning side, and SQL constraints helps the application maintain consistent data across both scenarios.

This lesson belongs to the **One-to-One Relationships** chapter under **Data Persistence, Relational Access, ORM, and JPA**, using Jakarta Persistence with the `jakarta.persistence` package.

## 1. Three States to Distinguish from the Outset

Suppose we have `CustomerAccount` and `AccountProfile`. Each account has at most one profile, and each profile is linked to at most one account.

There are three common yet technically distinct scenarios:

| Scenario | In Java | In the Database | Meaning |
| --- | --- | --- | --- |
| **No link yet** | `account.getProfile() == null` | FK `profile_id` is `NULL`, or no child row exists depending on schema | Valid if business rules allow an optional relationship |
| **New object exists but unsaved** | `account.getProfile() == new AccountProfile(...)` | No row exists for the new profile | The related entity is in the **new/transient** state; persistence must be handled |
| **Referenced ID exists but DB row is missing** | Reference/proxy or FK has a value | FK points to an ID lacking a matching row | **Broken link or unvalidated reference**, not equivalent to `null` |

A fourth case is also important: the profile already exists in the DB, yet the corresponding Java entity is **detached** because it was fetched from another persistence context. This is not a new object, and it is handled differently from a profile that was never saved.

Ask one question before choosing annotations: **"Is 'having no profile' a valid business state, or is it a data/lifecycle error?"**

## 2. What Does `@OneToOne(optional = true)` Mean?

The `@OneToOne` annotation belongs to the JPA/Jakarta Persistence standard. The `optional` attribute specifies whether the association can be `null`:

```java
@OneToOne(optional = true)
private AccountProfile profile;
```

`optional = true` is the default value of the `optional` attribute, so it can be written concisely:

```java
@OneToOne
private AccountProfile profile;
```

However, when "not having a profile yet" is an important part of the domain, writing `optional = true` explicitly makes the intent easier to read.

By contrast:

```java
@OneToOne(optional = false)
private AccountProfile profile;
```

means the mapping declares a **mandatory** relationship. It fits a model where the entity must not be in a state without a profile, provided the schema and lifecycle also enforce that rule.

### `optional` Is Not the Whole Data Rule

| Configuration | Meaning |
| --- | --- |
| `@OneToOne(optional = true)` | JPA association is declared nullable (`null` allowed) |
| `@OneToOne(optional = false)` | JPA association is declared mandatory |
| `@JoinColumn(nullable = true)` | Foreign key column metadata permits `NULL` |
| `@JoinColumn(nullable = false)` | Foreign key column metadata disallows `NULL` |
| `@JoinColumn(unique = true)` | Suggests a unique constraint on the foreign key column during schema generation |
| `FOREIGN KEY` in DB | Prevents a non-null FK value from pointing to a non-existent row, per constraint rules |
| `UNIQUE` in DB | Prevents multiple rows from using the same link key, per DB uniqueness rules |

Annotation metadata should stay consistent with the actual schema. An application using separate migrations may already have tables in place; in that case, changing annotations **does not guarantee** the DB automatically alters `NOT NULL` or creates unique constraints.

Key point: **`optional = true` does not create the target entity, does not enable cascade, and does not allow a foreign key to point to a non-existent record.**

## 3. Mapping an Optional One-to-One with a Nullable Foreign Key

An intuitive design is storing the foreign key in the account table:

```text
customer_accounts                       account_profiles
┌────┬──────────────┬────────────┐      ┌────┬───────────┐
│ id │ username     │ profile_id │      │ id │ full_name │
├────┼──────────────┼────────────┤      ├────┼───────────┤
│  1 │ an           │ NULL       │      │ 10 │ Nguyễn An │
│  2 │ binh         │ 10         │─────>│    │           │
└────┴──────────────┴────────────┘      └────┴───────────┘

Account #1 has no profile yet.
Account #2 is linked to Profile #10.
```

Example schema:

```sql
CREATE TABLE account_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE customer_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    profile_id BIGINT NULL,
    CONSTRAINT uq_accounts_profile UNIQUE (profile_id),
    CONSTRAINT fk_accounts_profile
        FOREIGN KEY (profile_id) REFERENCES account_profiles(id)
);
```

`GENERATED BY DEFAULT AS IDENTITY` syntax is an SQL example depending on RDBMS support; for other databases, use the corresponding key generation syntax or specific migrations.

In this structure:

- `profile_id = NULL` represents an account not yet linked to a profile.
- `FOREIGN KEY` ensures a non-null `profile_id` must point to a valid profile row.
- `UNIQUE(profile_id)` prevents two accounts from linking to the same profile in a one-to-one model.
- A profile does not necessarily have to belong to an account; the schema above allows profiles to exist independently.

Many RDBMSs allow multiple `NULL` values in a column with a unique constraint, yet **`NULL` rules with uniqueness and index creation vary across DBMSs**. When using SQL Server or specialized unique indexes/constraints, verify that the design still permits multiple accounts without profiles. A **filtered unique index** or another structure suitable for the target database may be needed.

### Entity Mapping on the Owning Side

**`AccountProfile.java`**

```java
import jakarta.persistence.*;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected AccountProfile() {}

    public AccountProfile(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("fullName");
        }
        this.fullName = fullName.trim();
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
```

**`CustomerAccount.java`**

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customer_accounts")
public class CustomerAccount {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String username;

    @OneToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(
        name = "profile_id",
        nullable = true,
        unique = true
    )
    private AccountProfile profile;

    protected CustomerAccount() {}

    public CustomerAccount(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username");
        }
        this.username = username.trim();
    }

    public Long getId() { return id; }
    public String getUsername() { return username; }
    public AccountProfile getProfile() { return profile; }

    public void setProfile(AccountProfile profile) {
        this.profile = profile;
    }
}
```

This is a **unidirectional relationship**: `CustomerAccount` has a `profile` field, while `AccountProfile` does not know which account is referencing it. `CustomerAccount.profile` is the **owning side** because it maps the `profile_id` column directly.

`FetchType.LAZY` specifies the loading strategy; it does not determine whether the relationship is optional. In one-to-one relationships, how lazy loading actually behaves depends on the provider, bytecode enhancement, proxies, and which side is mapped.

## 4. Creating the Account First, Profile Later: Valid `null` Relationship

A common business flow:

```text
Register account
       │
       ▼
CustomerAccount(username)
       │
       ├── profile = null
       └── persist(account)
                   │
                   ▼
        customer_accounts:
        (id=1, username="an", profile_id=NULL)

Later: user completes profile
       │
       ▼
Create AccountProfile
       │
       ├── persist(profile)
       ├── account.setProfile(profile)
       └── commit
                   │
                   ▼
        customer_accounts.profile_id = profile.id
```

Example creating an account without a profile yet:

```java
EntityManager em = ...;
em.getTransaction().begin();

CustomerAccount account = new CustomerAccount("an");
em.persist(account);

// profile == null is valid per the example mapping and schema.

em.getTransaction().commit();
```

The account is saved even without a profile because the relationship is declared optional and the foreign key allows `NULL`.

When adding the profile later, in another transaction:

```java
em.getTransaction().begin();

CustomerAccount account =
    em.find(CustomerAccount.class, accountId);

if (account == null) {
    throw new IllegalArgumentException("Account not found");
}

AccountProfile profile = new AccountProfile("Nguyễn An");
em.persist(profile);
account.setProfile(profile);

em.getTransaction().commit();
```

With the mapping above **not declaring cascade**, the code calls `em.persist(profile)` explicitly. Both the already managed account and the new profile become managed in the transaction; upon flush/commit, the provider saves the profile and updates the account's FK respecting relevant constraints.

**There is no need to create an empty placeholder profile record** just to satisfy JPA if the domain genuinely allows lacking a profile. Saving a "placeholder profile" can make it hard for the domain to distinguish a completed profile from one that was never created.

## 5. `null` Differs from an Unpersisted New Entity

Compare two lines:

```java
account.setProfile(null);                       // No link.
account.setProfile(new AccountProfile("An"));    // Link to a new object.
```

The two states are not equivalent.

In the second line, `AccountProfile` has a Java instance but no corresponding row in the database yet. It is commonly called a **new/transient** entity. An SQL foreign key must be able to reference the primary key of the profile row once that row is saved.

If the mapping has no cascade, the following snippet has wrong expectations:

```java
em.getTransaction().begin();

CustomerAccount account = new CustomerAccount("an");
account.setProfile(new AccountProfile("Nguyễn An"));

em.persist(account);
em.getTransaction().commit();
```

The application only asked to `persist(account)`. Without `CascadeType.PERSIST`, JPA is not instructed to automatically persist the new profile. Depending on the provider and flush timing, the application may receive an error regarding an **unsaved transient instance**, a `PersistenceException`, or a constraint violation, instead of having two rows saved as expected.

**`optional = true` only permits `null`; it does not allow a relationship to point to an unmanaged new object and save it automatically.**

### Approach A: Explicitly Persist Both Entities

```java
em.getTransaction().begin();

AccountProfile profile = new AccountProfile("Nguyễn An");
em.persist(profile);

CustomerAccount account = new CustomerAccount("an");
account.setProfile(profile);
em.persist(account);

em.getTransaction().commit();
```

The provider knows both entities must be saved. This approach fits when profile and account have independent lifecycles or the service needs explicit control over separate creation.

### Approach B: Cascade Persist When Lifecycle Matches

If the business considers a new profile part of creating the account, you can declare:

```java
@OneToOne(
    fetch = FetchType.LAZY,
    optional = true,
    cascade = CascadeType.PERSIST
)
@JoinColumn(name = "profile_id", nullable = true, unique = true)
private AccountProfile profile;
```

Then:

```java
em.getTransaction().begin();

CustomerAccount account = new CustomerAccount("an");
account.setProfile(new AccountProfile("Nguyễn An"));

em.persist(account);  // PERSIST is cascaded to profile.

em.getTransaction().commit();
```

When `persist(account)` is called, the persist operation propagates to profile via `CascadeType.PERSIST`. The provider coordinates key generation and issues the `INSERT` statements in the proper order so the foreign key is not violated in a valid mapping.

**Cascade is a rule for propagating entity operations**, distinct from database `ON DELETE CASCADE`. No new tables or columns are needed just to use cascade.

### Approach C: Use a Managed Entity If the Profile Already Exists in the DB

If profile ID 10 already exists, fetch the managed entity and assign it:

```java
AccountProfile profile = em.find(AccountProfile.class, 10L);

if (profile == null) {
    throw new IllegalArgumentException("Profile not found");
}

CustomerAccount account = em.find(CustomerAccount.class, accountId);
account.setProfile(profile);
```

When the profile **already exists**, do not call `persist(profile)` again. `persist` is for new entities; calling it on a detached entity or an entity already existing outside the persistence context can cause errors or unexpected behavior depending on state/cascade/provider.

## 6. Choose Cascade Based on Lifecycle, Not Convenience

`CascadeType.PERSIST` helps save a new entity when saving its owner, yet which cascade fits depends on the lifecycle.

| Cascade | Primary Meaning | When to Consider |
| --- | --- | --- |
| No cascade declared | Each entity is persisted/removed/merged intentionally | Entities have independent lifecycles |
| `CascadeType.PERSIST` | Propagates `persist` to related entity | Both entities are typically created together |
| `CascadeType.MERGE` | Propagates `merge` when syncing detached state | Clear use case for merging a detached graph |
| `CascadeType.REMOVE` | Propagates delete to related entity | Only when lifecycle ownership applies and entity isn't shared |
| `CascadeType.ALL` | Includes all standard cascade operations | Requires full analysis of PERSIST/MERGE/REMOVE/... |

In a model where profiles can be created separately, verified, or reused, using `CascadeType.ALL` just to avoid calling `em.persist(profile)` can backfire when deleting an account: the remove operation may propagate to the profile even if the business wanted to keep the profile.

One-to-one cardinality states that a profile links to at most one account at a given moment **by constraint**, but it does not by itself state whether the two entities share the same lifecycle. A profile might still need to be retained when an account closes or transferred to another account under separate rules.

Therefore, start with **no cascade** or cascade only the operations genuinely needed, and expand only when justified by business rules.

## 7. Assigning a New Profile to an Already Managed Account

You do not have to create a brand-new account to hit a transient association error. Consider:

```java
em.getTransaction().begin();

CustomerAccount account =
    em.find(CustomerAccount.class, existingAccountId);

AccountProfile profile = new AccountProfile("Nguyễn An");
account.setProfile(profile);

// No persist(profile), and mapping lacks PERSIST cascade.

em.getTransaction().commit();
```

Account is **managed**, so the provider tracks changes to `account.profile`. However, profile is **new/transient**. When synchronizing the relationship, the provider has no valid profile row to supply the FK. This can cause an error at `flush` or `commit`.

Fix:

```java
em.getTransaction().begin();

CustomerAccount account =
    em.find(CustomerAccount.class, existingAccountId);

AccountProfile profile = new AccountProfile("Nguyễn An");
em.persist(profile);
account.setProfile(profile);

em.getTransaction().commit();
```

If the mapping enables appropriate cascade and the corresponding lifecycle operation is executed, the provider may propagate the operation per cascade rules; nevertheless, a clear solution for entities with independent lifecycles is to **persist the new profile directly**. Do not assume dirty checking on account replaces persisting the related entity.

## 8. Related Entity Has an ID, Yet the Row Does Not Exist

Another mistake is instantiating an entity object and **manually assigning an ID** to pretend it already exists in the DB:

```java
AccountProfile profile = new AccountProfile(...);
// Attempting to assign id=999 when no account_profiles.id=999 row exists.
account.setProfile(profile);
```

An object having an ID value does not guarantee the row exists. New/detached/managed status is determined by the persistence lifecycle and real context; it cannot be classified safely from `id != null` alone.

Some code may use:

```java
AccountProfile profile =
    entityManager.getReference(AccountProfile.class, 999L);

account.setProfile(profile);
```

`getReference()` returns an entity reference by ID and can defer checking whether the row actually exists. If ID 999 is not in the DB:

- Accessing the reference's state may lead to `EntityNotFoundException` or an equivalent exception.
- When writing FK 999 with a valid DB foreign key, the SQL statement can fail due to a **referential integrity constraint violation**.
- `getReference()` is not a reliable existence check in place of `find()`.

For a user-supplied profile selection, if you need to return a "Profile does not exist" message, proactively verify the target entity in the business flow:

```java
AccountProfile profile = em.find(AccountProfile.class, requestedProfileId);
if (profile == null) {
    throw new IllegalArgumentException("Unknown profile id");
}
```

Even after `find()`, when multiple transactions run concurrently, the target row can still be deleted or modified without proper synchronization. **A database foreign key is the last line of defense** for referential integrity; application-level checks do not replace constraints.

## 9. Rejecting "Orphaned Links" in the Database

Clearly distinguish two SQL states:

```text
VALID FOR AN OPTIONAL RELATIONSHIP
customer_accounts.profile_id = NULL

INVALID WHEN A FOREIGN KEY EXISTS
customer_accounts.profile_id = 999
account_profiles has no row id = 999
```

`optional = true` only states that the first state can be valid. It **does not validate** the second state.

If foreign keys were disabled or legacy data already contains broken links, the provider can throw errors when loading the association. Some providers have extensions to ignore non-existent references, but doing so can hide corrupted data and tie code to a single implementation. The preferred path is usually fixing the data, restoring constraints, and identifying what caused orphaned references.

Example query to check for broken links:

```sql
SELECT a.id, a.profile_id
FROM customer_accounts a
LEFT JOIN account_profiles p ON p.id = a.profile_id
WHERE a.profile_id IS NOT NULL
  AND p.id IS NULL;
```

Ideally zero rows are returned. If any exist, handle them per business rules: recreate the right profile, clear the link, or quarantine data for investigation. Do not blindly reset all broken links to `NULL` if profiles carry critical business meaning.

## 10. Owning Side and Inverse Side in a Bidirectional Optional One-to-One

If the profile also needs to know its account, we can add the reverse direction:

```java
// In CustomerAccount — owning side:
@OneToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "profile_id", nullable = true, unique = true)
private AccountProfile profile;

// In AccountProfile — inverse side:
@OneToOne(mappedBy = "profile", fetch = FetchType.LAZY)
private CustomerAccount account;
```

`mappedBy = "profile"` references the **Java property name `CustomerAccount.profile`**, not the `profile_id` column name.

With this mapping:

- `CustomerAccount.profile` is the **owning side**, managing the `profile_id` column.
- `AccountProfile.account` is the **inverse side**, mirroring the same association.
- When changing the link, you must update the owning side so JPA knows the foreign key needs updating.
- The application should update both references so the object graph does not contradict itself.

### Helper Method to Synchronize the Relationship

One design approach is allowing link changes only through a method on the owning side. The example below adds methods to the two existing classes:

**In `CustomerAccount`:**

```java
public void setProfile(AccountProfile newProfile) {
    if (this.profile == newProfile) return;

    if (newProfile != null &&
        newProfile.getAccount() != null &&
        newProfile.getAccount() != this) {
        throw new IllegalStateException(
            "Profile is already linked to another account"
        );
    }

    AccountProfile oldProfile = this.profile;
    this.profile = newProfile; // Owning side holding FK.

    if (oldProfile != null) {
        oldProfile.setAccountInternal(null);
    }
    if (newProfile != null) {
        newProfile.setAccountInternal(this);
    }
}
```

**In `AccountProfile`:**

```java
public CustomerAccount getAccount() {
    return account;
}

void setAccountInternal(CustomerAccount account) {
    this.account = account;
}
```

This keeps both sides consistent when application code links or unlinks them. `setAccountInternal` is package-private; application code should not modify the inverse side on its own.

In practice, account for **detached entities, proxies, and objects representing the same row without sharing the same Java reference** when comparing with `==`; the example above assumes operations within a unified managed object graph. If handling a profile already linked in another persistence context, you must also verify actual database state and ownership transfer policies.

**Helpers do not replace database constraints.** Two distinct transactions can still concurrently see the profile as unlinked. Unique constraints, locks, and transactions decide the final outcome.

## 11. Unlinking Does Not Mean Deleting the Related Entity

When a profile is optional, "removing the profile from an account" can mean very different things.

### 11.1. Only Unlinking the Association

```java
account.setProfile(null);
```

With the FK mapped on `CustomerAccount`, the provider synchronizes `profile_id = NULL` when the account is managed and the transaction commits. **The `account_profiles` row still exists** unless remove cascade, orphan removal, or an explicit delete operation is present.

Conceptually equivalent SQL:

```sql
UPDATE customer_accounts
SET profile_id = NULL
WHERE id = ?;
```

This design fits if the profile must remain stored for auditing, link reassignment, or has an independent lifecycle.

### 11.2. Unlinking and Deleting the Old Profile

If the profile truly belongs to the account's lifecycle and is never reused, consider:

```java
@OneToOne(
    optional = true,
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
@JoinColumn(name = "profile_id", unique = true)
private AccountProfile profile;
```

`orphanRemoval = true` expresses the intent that a target entity removed from its private owning relationship should be deleted upon synchronization per JPA rules.

When calling:

```java
account.setProfile(null);
```

on a managed account with an existing profile, the provider may mark the old profile for deletion. Do not use `orphanRemoval` if the profile might be retained or transferred to another account. For an object needing reassignment, an "unlink then reattach" strategy on an orphaned entity may lack portable semantics and easily trigger unintended deletion.

### 11.3. Deleting the Account

If using only `CascadeType.PERSIST`, deleting the account **does not propagate `REMOVE`** to the profile. Decide whether the profile will be kept, deleted by the service, or configured with cascade/orphan removal per business rules.

Do not pick `CascadeType.ALL` just to "avoid calling persist": it also includes remove, merge, and other lifecycle operations. Only enable cascade when the lifecycle genuinely matches the data model.

## 12. Alternative Design: Placing the Foreign Key in the Profile Table

Not every optional relationship should put `profile_id` in the account table. Another design lets profile hold `account_id`:

```text
customer_accounts           account_profiles
┌────┬──────────┐           ┌────┬───────────┬────────────┐
│ id │ username │           │ id │ full_name │ account_id │
├────┼──────────┤           ├────┼───────────┼────────────┤
│  1 │ an       │◄──────────│ 10 │ Nguyễn An │ 1          │
│  2 │ binh     │           └────┴───────────┴────────────┘
└────┴──────────┘

Account #2 exists without a profile row yet.
Profile #10 belongs to Account #1.
```

Schema:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    CONSTRAINT fk_profiles_account
        FOREIGN KEY (account_id) REFERENCES customer_accounts(id)
);
```

In this design:

- An account is allowed to exist **without a profile row**.
- Every profile must reference an existing account due to `account_id NOT NULL` and the foreign key.
- `UNIQUE(account_id)` ensures each account has at most one profile.
- The database **does not need a `profile_id` column in account**; the absence of the relationship is represented by **the absence of a child row**.

Corresponding bidirectional mapping:

**In `CustomerAccount` (inverse side):**

```java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY, optional = true)
private AccountProfile profile;
```

**In `AccountProfile` (owning side):**

```java
@OneToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private CustomerAccount account;
```

Here the two `optional` values do not contradict each other:

- `CustomerAccount.profile` is optional because an account may not have a profile yet.
- `AccountProfile.account` is mandatory because a profile cannot exist without an account.

**Key takeaway:** "Optional one-to-one" must be evaluated **by business direction**. One side can be optional while the other side is mandatory.

### Difference When Adding a Profile Later

Because the foreign key sits on the profile, the new entity must reference a managed account or an account about to be persisted:

```java
em.getTransaction().begin();

CustomerAccount account =
    em.find(CustomerAccount.class, accountId);

if (account == null) throw new IllegalArgumentException("Account missing");

AccountProfile profile = new AccountProfile("Nguyễn An");
profile.setAccount(account); // Mapping the owning side on Profile.
em.persist(profile);

em.getTransaction().commit();
```

`setAccount()` should assign the owning side and synchronize the inverse side in a bidirectional mapping. Do not merely do `account.profile = profile` and expect foreign key `account_profiles.account_id` to be written when account is the inverse side.

## 13. One-to-One Using a Shared Primary Key: `@MapsId`

When a profile exists strictly as an extension of an account, a common design is a **shared primary key**: the profile table uses the account's key itself as both PK and FK.

Schema:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    CONSTRAINT fk_profiles_account
        FOREIGN KEY (id) REFERENCES customer_accounts(id)
);
```

Data:

```text
customer_accounts.id = 1    ← may not have a profile yet
account_profiles.id  = 1    ← once the profile is created

customer_accounts.id = 2    ← may have no row profile.id = 2
```

A profile cannot exist without a corresponding account due to the FK on the profile's own PK. Yet **an account can still exist without a profile yet**.

Mapping:

**`CustomerAccount.java` — inverse side:**

```java
@Entity
@Table(name = "customer_accounts")
public class CustomerAccount {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String username;

    @OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
    private AccountProfile profile;

    protected CustomerAccount() {}

    public CustomerAccount(String username) {
        this.username = username;
    }

    public Long getId() { return id; }
    public AccountProfile getProfile() { return profile; }

    void setProfileInternal(AccountProfile profile) {
        this.profile = profile;
    }
}
```

**`AccountProfile.java` — owning side:**

```java
@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @MapsId
    @OneToOne(optional = false, fetch = FetchType.LAZY)
    @JoinColumn(name = "id", nullable = false)
    private CustomerAccount account;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected AccountProfile() {}

    public AccountProfile(CustomerAccount account, String fullName) {
        if (account == null) {
            throw new IllegalArgumentException("account");
        }
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("fullName");
        }
        this.account = account;
        this.fullName = fullName.trim();
        account.setProfileInternal(this);
    }
}
```

`@MapsId` indicates that the profile's identity is derived from the `account` entity. Do not put `@GeneratedValue` on `AccountProfile.id` in this model: the profile shares its ID with the account.

### Flow for Creating a Profile After the Account Exists

```java
em.getTransaction().begin();

CustomerAccount account =
    em.find(CustomerAccount.class, accountId);

if (account == null) {
    throw new IllegalArgumentException("Account not found");
}
if (account.getProfile() != null) {
    throw new IllegalStateException("Account already has a profile");
}

AccountProfile profile = new AccountProfile(account, "Nguyễn An");
em.persist(profile);

em.getTransaction().commit();
```

Because `account` is already managed and exists in the DB, the new profile adopts the account's identity and is persisted explicitly. The provider coordinates the SQL `INSERT` for the profile table with the corresponding `id` value.

If both account and profile are created in the same transaction, ensure the account is persisted and its identity is managed properly beforehand/concurrently according to `@MapsId` and chosen cascade rules.

### Limitations of the Shared PK Design

With a shared PK, the profile's identity is tightly bound to the account. Moving a profile to another account is not as simple as updating a foreign key because the foreign key is also the **primary key**, and changing the primary key of a managed entity is not a standard operation supported by JPA. If the business requires profiles to have an independent identity or transfer ownership, consider another schema.

This shows that **where to place a foreign key is a decision about lifecycle and identity**, not merely about setting `optional = true`.

## 14. Comparing Three Schema Options for Optional Relationships

| Design | How Account Without Profile Is Represented | Can Unlinked Profiles Exist? | Where FK Is Owned | Fits When |
| --- | --- | --- | --- | --- |
| FK in `customer_accounts.profile_id` (nullable, unique) | `profile_id = NULL` | Yes, unless restricted by other rules | Account | Account references a profile with independent identity/lifecycle |
| FK in `account_profiles.account_id` (NOT NULL, unique) | No profile row for that account | No, if FK + NOT NULL are enforced | Profile | Profile is an extension that can be added later but cannot stand alone |
| Shared PK: `account_profiles.id` is both PK and FK | No profile row for that account | No | Profile with `@MapsId` | Profile depends tightly on the account's identity |

There is no single "best" schema for all systems. Choose based on business questions:

- Can a profile be created before an account?
- Can a profile be retained after an account is deleted?
- Does a profile need its own identity?
- Is transferring a profile between accounts required?
- Do you frequently query accounts without profiles?
- Do both entities share a lifecycle or only link temporarily?

### Absence of a Profile Row Does Not Mean Missing Data

If the model allows creating a profile later, having no profile row when an account is created is the **expected state**. Do not create fake placeholder rows or force data to fill out a one-to-one if the domain does not require it.

Conversely, if an account must have a profile from the start, express that in business rules and an appropriate schema rather than setting `optional = false` while still letting requests omit the profile.

## 15. Changing Optional to Mandatory Is a Migration

Suppose the initial version allowed accounts without a profile:

```java
@OneToOne(optional = true)
@JoinColumn(name = "profile_id", nullable = true, unique = true)
private AccountProfile profile;
```

Later, the business requires every account to have a profile:

```java
@OneToOne(optional = false)
@JoinColumn(name = "profile_id", nullable = false, unique = true)
private AccountProfile profile;
```

This is a data contract change, not just an annotation edit.

If the DB already contains:

| id | profile_id |
| ---: | ---: |
| 1 | NULL |
| 2 | 10 |
| 3 | NULL |

adding `NOT NULL` will fail or force handling rows missing a profile. You must determine:

1. **How should legacy accounts lacking profiles be handled?** Create real profiles, reject certain business flows, or maintain a transitional state?
2. **Can valid profile info be determined for legacy rows?** Do not fabricate fake data just to pass a constraint if it corrupts business meaning.
3. **Are older application instances still creating accounts without profiles?** If so, turning on `NOT NULL` immediately will cause write failures during rolling deployments.
4. **Which schema better reflects the new model?** You might have to flip the FK direction or introduce a dependent table.
5. **Which constraint enforces mandatory presence at the DB level?** A `NOT NULL` foreign key on the right table is simple for some schemas, whereas a shared PK with profile in the child table only enforces "profile has an account," **not automatically that every account has a profile**.

The last point is crucial: in a schema `account_profiles.id REFERENCES accounts.id`, an account row **without** a profile row does not violate the foreign key. If you must guarantee every account has a profile in the DB, design constraints/processes appropriate to the model and DBMS; you cannot rely solely on an FK from child to parent.

## 16. Differences Among `optional`, `nullable`, and `@NotNull`

Three concepts frequently appear together, yet are not synonymous:

```java
@OneToOne(optional = false)
@JoinColumn(nullable = false)
private AccountProfile profile;
```

`optional = false` belongs to the relationship mapping layer. `nullable = false` is join column metadata affecting schema generation and column nullability intent.

If using Jakarta Bean Validation:

```java
@jakarta.validation.constraints.NotNull
@OneToOne(optional = false)
@JoinColumn(nullable = false)
private AccountProfile profile;
```

`@NotNull` is a Bean Validation constraint that an integrated framework/provider can enforce at appropriate validation points. It does not replace foreign keys, and the annotation itself does not create a profile row.

A design principle:

- If the **relationship is optional**, avoid placing `@NotNull` or `nullable = false` that accidentally rejects a valid `null` state.
- If the **relationship is mandatory**, align business code, Bean Validation if used, JPA mapping, and SQL constraints together.
- For **existing schemas**, always verify actual constraints; annotation metadata does not prove migrations were run.

## 17. Loading Optional Relationships: `null`, Proxies, and Queries

One-to-one defaults to `EAGER` fetch type in traditional JPA. You can declare `LAZY` to ask the provider to defer loading:

```java
@OneToOne(fetch = FetchType.LAZY, optional = true)
private AccountProfile profile;
```

However, an optional one-to-one has a quirk: the provider may need to know **whether a target entity exists** before deciding whether to return `null` or a reference/proxy.

### When the FK Resides on the Owning Side

If `CustomerAccount.profile_id` is `NULL`, the provider can recognize immediately from the account row that the account has no profile. If the FK has a value, the provider can return a proxy or load the target entity per its strategy.

### When the Relationship Is on the Inverse Side

With:

```java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
```

on `CustomerAccount`, the database may have no column in the account row indicating whether a profile exists. The provider may have to query the profile table to check for a matching row; lazy loading on the inverse side can depend on bytecode enhancement and provider behavior.

Therefore:

- `LAZY` does not guarantee "zero extra queries" across all configurations.
- `optional = true` does not guarantee the provider always returns `null` without checking the DB.
- Accessing a lazy association after the persistence context closes can fail if not yet loaded.
- To know performance, inspect the actual SQL generated on the target provider/database.

### Querying Accounts Without a Profile

Once the association is mapped, JPQL can express the condition:

```java
List<CustomerAccount> incomplete = em.createQuery(
    "SELECT a FROM CustomerAccount a " +
    "WHERE a.profile IS NULL",
    CustomerAccount.class
).getResultList();
```

This is a query over JPA properties; the provider translates it into corresponding SQL based on the mapping. If the FK is on account, the condition can be as simple as `profile_id IS NULL`; if the FK is on the profile table, a join/exists or equivalent form may be needed.

Note that `a.profile IS NULL` means **no association**, distinct from an entity referencing a broken ID due to a missing DB foreign key.

### When Both Accounts With and Without Profiles Are Needed

If you write JPQL:

```java
SELECT a FROM CustomerAccount a JOIN FETCH a.profile
```

`JOIN FETCH` is an inner join, which can **exclude accounts without profiles** from results. For optional relationships, use:

```java
List<CustomerAccount> accounts = em.createQuery(
    "SELECT a FROM CustomerAccount a " +
    "LEFT JOIN FETCH a.profile",
    CustomerAccount.class
).getResultList();
```

`LEFT JOIN FETCH` preserves accounts without profiles while requesting to load profiles when present. For listing pages needing only username and a "has profile" flag, use an appropriate DTO projection/aggregate to avoid loading the full graph unnecessarily.

## 18. Transactions and Persistence Order When Linking New Entities

If the FK resides on account, a valid profile must exist before SQL writing `profile_id` referencing it executes. That does not force the application to call `flush()` manually between every `persist()`.

Example:

```java
em.getTransaction().begin();

AccountProfile profile = new AccountProfile("Nguyễn An");
CustomerAccount account = new CustomerAccount("an");

em.persist(profile);
account.setProfile(profile);
em.persist(account);

em.getTransaction().commit();
```

The provider is responsible for synchronizing managed entities per JPA rules and database constraints within the transaction. It may decide `INSERT`/`UPDATE` ordering, key generation, and batching depending on strategy. With IDENTITY, the provider may need to obtain profile's generated ID before account references that key.

Do not design applications on the assumption that "every `persist()` immediately fires exactly one `INSERT`." JPA distinguishes:

- `persist()`: moves a new entity into the managed state.
- `flush()`: synchronizes pending changes with the database.
- `commit()`: completes the transaction; if successful, data is confirmed.
- `rollback()`: discards transaction changes per DBMS semantics.

If a transaction fails due to a constraint, roll back and handle the error. A persistence context after a serious error should not continue to be used as though all state were still consistent.

## 19. Concurrent Linking and the One-to-One Limit

Suppose two accounts simultaneously attempt to link to a single profile:

```text
Transaction T1                     Transaction T2
account A.profile = P              account B.profile = P
               │                          │
               └── competing for Profile P ──┘
```

Even if both transactions previously checked "P is not linked," the state can change before commit. One-to-one cannot be guaranteed solely by:

```java
if (profile.getAccount() == null) {
    account.setProfile(profile);
}
```

When two transactions run concurrently, both can read the stale state. **An actual unique constraint in the database** is the final arbiter ensuring a profile is not referenced multiple times in the FK-on-account schema.

For cleaner error handling, combine:

- Business precondition checks before linking to return early messages.
- Database unique constraint/foreign key to guard against race conditions.
- `@Version` and optimistic locking on entities undergoing relevant modifications.
- Clear transaction boundaries, mapping constraint exceptions to appropriate business errors.
- Pessimistic locking in use cases designed to serialize operations.

**`@Version` on account does not prevent two different accounts from sharing the same profile.** A unique constraint remains necessary when that is an invariant of the relational table.

## 20. Profile Already Exists in the DB, Yet Is Detached

Suppose the profile was fetched from another `EntityManager`:

```java
AccountProfile detachedProfile = em1.find(AccountProfile.class, 10L);
em1.close();

// Later, another transaction:
CustomerAccount account = em2.find(CustomerAccount.class, accountId);
account.setProfile(detachedProfile);
```

`detachedProfile` may have a valid ID and a matching DB row, yet is not managed in `em2`. Handling depends on the intended operation:

- If you only need to link to an **existing** profile without updating the detached object's state, re-fetch a managed profile via `em2.find(AccountProfile.class, detachedProfile.getId())` or use a reference once existence is controlled.
- If you need to merge changes from the detached profile, `merge` has specific semantics and returns a **managed copy**; understand cascades and data conflicts.
- Do not call `persist(detachedProfile)` to "ensure existence" — that is not the right operation for a detached entity.

A simple, clear approach:

```java
AccountProfile managedProfile =
    em2.find(AccountProfile.class, detachedProfile.getId());

if (managedProfile == null) {
    throw new IllegalArgumentException("Profile no longer exists");
}

account.setProfile(managedProfile);
```

Distinguishing **a new entity with no row**, **an entity with a row that is detached**, and **an entity referencing a non-existent ID** helps choose `persist`, `merge`, `find`, and proper error handling.

## 21. Linking APIs: "Omitted", "Sent `null`", and "Sent ID" Have Three Meanings

At the REST/API layer, an account update request might contain:

```json
{ "username": "an" }
```

or:

```json
{ "profileId": null }
```

or:

```json
{ "profileId": 10 }
```

Define clearly:

| Request Shape | Possible Intended Meaning |
| --- | --- |
| No `profileId` field | Keep the current link unchanged |
| `"profileId": null` | Unlink if business rules allow |
| `"profileId": 10` | Link to existing profile with ID 10 |
| New profile object included | Create profile and link within a transaction per use case |

For PATCH endpoints, distinguishing **field absent** from **field present with null** is especially important. A DTO with only a `Long profileId` field cannot represent both states if the serializer maps both to `null`. A DTO/patch representation tracking whether the field was provided may be needed.

The API must also check:

- Is the caller authorized to link to that profile?
- Does the profile belong to the right user/organization?
- Is the profile already linked to another account?
- Is unlinking valid in the account's current state?
- When creating a new profile, can the service persist both it and the account in one transaction?

**JPA nullability does not replace business validation and authorization.** A relationship can be `optional = true` while still having business states where unlinking is temporarily disallowed.

## 22. Common Errors and How to Diagnose Them

### 22.1. `TransientPropertyValueException` or Unsaved Transient Instance Errors

Context: account points to an unpersisted `new AccountProfile(...)`, without matching cascade.

```java
CustomerAccount account = new CustomerAccount("an");
account.setProfile(new AccountProfile("Nguyễn An"));
em.persist(account); // Mapping has no cascade.
```

Exact messages depend on the provider; Hibernate reports transient property value errors, while other providers may wrap them in `PersistenceException` or hit constraints on flush.

**Resolution:** persist the profile separately or use `CascadeType.PERSIST` when lifecycle permits.

### 22.2. `NOT NULL` Violation

Context: code sets profile to `null` while the database requires `profile_id NOT NULL`.

```java
account.setProfile(null);
```

**Resolution:** revisit business rules and align `optional`/`nullable`/schema. If mandatory, disallow transitioning to `null`; if optional, schema migrations must reflect that.

### 22.3. `UNIQUE` Violation

Context: two accounts are linked to the same profile despite a one-to-one model.

**Resolution:** verify the unique constraint and fix the link transfer workflow. Do not drop the unique constraint just to allow multiple accounts to link: the model would effectively become many-to-one.

### 22.4. `FOREIGN KEY` Violation

Context: `profile_id` points to a non-existent ID.

**Resolution:** ensure the target is persisted before the FK is written, or use `find` to validate the profile exists; check for deleted data or race conditions.

### 22.5. `EntityNotFoundException` When Dereferencing a Proxy

Context: `getReference()` created a reference to a non-existent ID, or the DB contains a broken link.

**Resolution:** do not treat a proxy as proof of existence; verify with `find` when business logic requires it and protect with foreign keys.

### 22.6. Updating the Inverse Side Yet the DB Does Not Change

Context: the FK sits on profile, while account has:

```java
@OneToOne(mappedBy = "account")
private AccountProfile profile;
```

The application only sets `account.profile = newProfile` without updating `newProfile.account`.

**Resolution:** update the owning side along with the object graph using a helper; `mappedBy` does not own the FK.

### 22.7. `CascadeType.ALL` Deleting Data Unintentionally

Context: deleting an account cascades remove to a profile that needed to be retained or reused.

**Resolution:** choose specific cascades; separate unlinking from deleting the related entity.

### 22.8. `LAZY` One-to-One Still Emits Queries

Context: the inverse side needs to determine whether a profile exists.

**Resolution:** understand the schema/FK direction, inspect actual SQL, and choose a fetch plan per use case; do not treat `LAZY` as a guarantee of zero queries.

## 23. Case-Study Exercises

### Exercise 1: Account Has Not Created a Profile Yet

Entity:

```java
@OneToOne(optional = true)
@JoinColumn(name = "profile_id", nullable = true, unique = true)
private AccountProfile profile;
```

**Question:** Can `em.persist(account)` succeed with `profile = null`?

**Answer:** Yes, if other fields are valid and the actual schema allows `NULL` on the FK. This is a true optional relationship with no need for a placeholder profile record.

### Exercise 2: Account Points to a New Profile

```java
AccountProfile profile = new AccountProfile("An");
CustomerAccount account = new CustomerAccount("an");

account.setProfile(profile);
em.persist(account);
```

Mapping has no cascade.

**Question:** Why might the code fail on flush/commit?

**Answer:** Profile is just a transient object that was never asked to be persisted. `optional = true` does not persist it automatically. Either `em.persist(profile)` or persist cascade (when appropriate) is needed.

### Exercise 3: Account Has an FK to a Non-Existent ID

```text
customer_accounts:
id=1, profile_id=999

account_profiles:
no id=999
```

**Question:** Can we say this simply represents an account without a profile and is valid thanks to `optional = true`?

**Answer:** No. `profile_id = 999` is a populated link whose target does not exist. If a foreign key is enforced, the DB must reject this state. A valid optional state is a `NULL` FK or an absent child row, depending on schema.

### Exercise 4: Foreign Key in the Profile Table

Schema:

```text
account_profiles.account_id NOT NULL UNIQUE REFERENCES customer_accounts.id
```

A new account is created without a profile yet.

**Question:** Can the relationship be optional for the account?

**Answer:** Yes. The profile table simply has no row linked to that account. Yet whenever a profile exists, its `account_id` must point to a valid account. One side is optional, the other mandatory.

### Exercise 5: Shared Primary Key

`AccountProfile.id` is both PK and FK to `CustomerAccount.id` with `@MapsId`.

**Question:** Can the account be created first and the profile later? Can the profile be moved to another account merely by calling an ID setter?

**Answer:** Yes, the account can be created first and a profile row added later using the same ID. You should not move a profile by altering a managed entity's primary key; if owner transfers are required, design a different identity and schema.

### Exercise 6: Changing Optional to Mandatory

Many accounts currently have `profile_id = NULL`. The team changes `@OneToOne(optional = false)` without migrating the DB.

**Question:** Is every account guaranteed to have a profile now?

**Answer:** No. JPA metadata does not repair legacy data or enforce constraint migrations. Legacy accounts lacking profiles must be handled, along with creation flows, schema updates, and deployment ordering.

### Exercise 7: Query Drops Accounts Lacking a Profile

JPQL:

```java
SELECT a FROM CustomerAccount a JOIN FETCH a.profile
```

**Question:** Why might the listing page omit accounts without a profile?

**Answer:** Inner join excludes records without a linked object. Use `LEFT JOIN FETCH` when accounts lacking profiles must be preserved.

### Exercise 8: Two Transactions Assign the Same Profile Simultaneously

Both transactions verify the profile is unlinked, then each assigns the profile to a different account.

**Question:** Is Java validation sufficient to preserve the one-to-one relationship?

**Answer:** No. There must be an actual unique constraint in the DB, combined with transactions/locking and concurrency error handling.

## 24. Workflow for Designing Optional One-to-One Relationships

When modeling an association that may not exist yet, answer these questions:

1. **What does "absent" mean in the domain?** A `null` link, no child row, or a new object waiting to be saved?
2. **Which entity can exist independently?** If profile depends on account, an FK on profile or shared PK may fit.
3. **Where does the foreign key reside?** Identify the owning side and exact SQL column.
4. **Is the unlinked state permitted by the DB?** Choose `NULL` or absent dependent row, never a broken FK.
5. **How is one-to-one enforced in the DB?** Check `UNIQUE`, PK/FK, and the RDBMS's multiple-`NULL` rules.
6. **When creating a new related entity, who persists it?** Does the service call `persist` separately, or does the mapping intentionally enable `CascadeType.PERSIST`?
7. **When unlinking, should the target be deleted?** Choose among setting `null`, deleting the row, orphan removal, or transferring ownership per business rules.
8. **If bidirectional, who is the owner and who uses `mappedBy`?** Helpers must sync both in-memory references and the FK-owning side.
9. **Can concurrent transactions occur?** Set up constraints and appropriate optimistic/pessimistic locking handling.
10. **Do queries need both linked and unlinked entities?** Use `LEFT JOIN` to keep rows lacking targets; consider fetch plans and DTOs.
11. **What state is an entity with an ID in?** Avoid conflating transient, managed, detached, and proxies to non-existent IDs.
12. **If optionality changes later, how will migrations handle legacy data?** Ensure old/new app versions do not write constraint-violating data during rollout.

This workflow puts annotation choices in proper business context instead of tweaking `optional` or cascades in response to a single runtime error.

## Conclusion

In JPA one-to-one relationships, **an optional link** and **an unpersisted related entity** are two separate concerns. `@OneToOne(optional = true)` allows the association to hold `null`; `@JoinColumn(nullable = true)` and the matching schema define how that state is stored via the foreign key. Once `account.profile` points to a **new/transient entity**, saving a valid association requires persisting the target entity explicitly or using a persist cascade aligned with the business lifecycle.

An optional relationship never means the database is permitted to store a foreign key pointing to a non-existent row. Foreign keys and unique constraints guard integrity, while transactions and concurrency mechanisms handle simultaneous updates. When bidirectional, update the owning side and keep the object graph consistent; when using `@MapsId`, remember that the dependent entity's identity is tied to the parent entity.

Whenever encountering "profile does not exist yet," determine **whether it is a valid `null`, a new object needing `persist`, or an invalid reference to non-existent data**. From that distinction, choosing schemas, annotations, cascades, queries, and error handling becomes clear and safe.
