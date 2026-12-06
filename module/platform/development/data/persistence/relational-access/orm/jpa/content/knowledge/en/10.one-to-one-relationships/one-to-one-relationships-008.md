# Choosing Between One-to-One, Embedded Objects, or Merging into the Same Entity

When designing a data model with JPA/Hibernate, two closely related groups of attributes do not necessarily require two entities and a `@OneToOne` relationship. Sometimes they simply form **a value belonging to another entity**, well suited to `@Embeddable` and `@Embedded`. In even simpler cases, the attributes should sit directly inside the same entity without introducing a separate Java type.

Three common options:

1. **Two entities linked one-to-one via `@OneToOne`:** two objects with separate identities in the persistence model, typically two tables and a unique foreign key constraint.
2. **One entity containing an `@Embedded` value object:** a single entity whose attributes are grouped into a meaningful Java type, usually stored in **the same row of the owner table**.
3. **Merging attributes into the same entity:** still one entity, with fields declared directly without creating a sub-class.

To choose correctly, start from **identity, lifecycle, business invariants, access patterns, database constraints, and likelihood of model evolution**, rather than merely noting that the diagram shows one object A per object B.

## 1. Example Problem: Account, Profile, and Address

Suppose we are building a customer account management application that needs to store:

- `Account`: ID, email, account status.
- `AccountProfile`: display name, biography, avatar; may be created after the customer registers.
- `Address`: street, city, postal code, country; an account can have billing and shipping addresses.
- `marketingOptIn`: choice to receive promotional info, always part of the account's state.

The three pieces of supplementary information have different characteristics:

| Information | Business Question | Initial Choice |
|---|---|---|
| Personal profile | Can profile be created/deleted/managed independently, with separate read/write policies? | Consider `AccountProfile` entity linked via `@OneToOne` |
| Address | Does it need an independent ID, or is it just a multi-field value attached to the account? | `@Embeddable Address` and `@Embedded` |
| Marketing choice | Just a simple flag needing no separate semantic object? | Direct field in `Account` |

These choices are **not mutually exclusive**: the same `Account` can have two embedded `Address` values, a direct `marketingOptIn` flag, and a one-to-one relationship to `AccountProfile`.

### 1.1. A "One-to-One" Business Relationship Is Not Enough to Pick @OneToOne

An account having **one email preference** does not mean that preference must be a separate entity. An account having **one billing address** is also not enough reason to create an `addresses` table with an independent primary key. Without separate identity, lifecycle, or management needs, creating a child entity can just add extra tables, joins, and synchronization code.

Conversely, a profile might need to be loaded separately, exist optionally, or have its own access permissions or lifecycle. In that case, an entity linked one-to-one brings real benefits.

## 2. Quick Comparison of the Three Options

| Criterion | `@OneToOne` Between Two Entities | `@Embedded` Value Object | Direct Fields in One Entity |
|---|---|---|---|
| Number of JPA entities | Two | One | One |
| Does child entity have its own `@Id`? | Yes, or uses shared primary key | No | No child entity |
| Common storage | Two tables with unique FK or shared PK | Same owner table | Same owner table |
| Independent persistence identity? | Yes for both entities | No | No |
| Can be queried directly as an entity? | Yes | Cannot stand alone as a JPQL root entity | Queried via owner |
| Lifecycle | Can be managed independently or cascaded by policy | Lives with owner | Lives with owner |
| Can attach separate entity relationships? | Yes | Some mappings exist for embeddables with caveats; not an independent entity | Properties on owner |
| Reusable structure across places? | Yes, though each instance carries its own identity | Very suitable for reusing value types | Usually requires duplicating fields |
| Join needed to fetch data? | Usually yes if across two tables | No separate join since same row | No |
| When it fits | Two objects with separate identity/lifecycle or management policies | Group of attributes forming a meaningful value | A few simple attributes of the entity itself |

Distinguish the **Java model** from the **relational model**. `@Embedded` and merged fields can produce the exact same physical schema. `@OneToOne` usually uses two tables, yet the essence of the annotation is a relationship between **two entities**, not a promise that a second table is always mandatory in every mapping style.

## 3. The Key Question: Does This Object Have Its Own Identity?

In JPA, an entity's identity is defined by its entity type and identifier value per `@Id` or `@EmbeddedId`. Two entities can be managed separately inside the persistence context.

Suppose:

~~~java
Account account = entityManager.find(Account.class, 10L);
AccountProfile profile = entityManager.find(AccountProfile.class, 20L);
~~~

`AccountProfile` has its own entity identity, typically corresponding to a row in the profiles table. Even if each account has at most one profile, these are still two entities.

Meanwhile:

~~~java
Account account = entityManager.find(Account.class, 10L);
Address billing = account.getBillingAddress();
~~~

If `Address` is `@Embeddable`, `billing` **has no independent entity identity**. There is no standard call like `entityManager.find(Address.class, ...)` because `Address` is not an entity. Its existence is interpreted within the context of its owner entity.

### 3.1. Testing with Domain Language

Try these questions:

- Can "Account A's profile" be a separate administrative record, created later, deleted, or audited independently?
- Is "Account A's billing address" **a value belonging to A** rather than an object needing its own ID?
- Is "user opted into marketing" merely a state of the account?
- Does the object appear in APIs or business logic as a resource with its own ID?
- Can the entire object be replaced by a new value without preserving the history/identity of the old version?

If the answers are mostly "this is just a value of the owner," `@Embedded` or merged fields are usually simpler. **Having many attributes does not by itself create a need for entity identity**; an address with six fields can still be a value object.

## 4. First Option: `@OneToOne` with Two Entities

Suppose `AccountProfile` is created after registration and can be edited/deleted separately. The database model consists of two tables:

~~~text
accounts
+----+--------------------+--------+
| id | email              | status |
+----+--------------------+--------+
| 10 | a@example.com      | ACTIVE |
| 11 | b@example.com      | ACTIVE |
+----+--------------------+--------+

account_profiles
+----+------------+--------------+-----------------+
| id | account_id | display_name | bio             |
+----+------------+--------------+-----------------+
| 20 | 10         | An           | Java developer  |
+----+------------+--------------+-----------------+

accounts.id = 11 does not have a profile yet.
account_profiles.account_id references accounts.id and is UNIQUE.
~~~

Key constraints:

- Each profile belongs to **exactly one account**: `account_id NOT NULL` and foreign key.
- Each account has **at most one profile**: unique constraint on `account_id`.
- An account may **not have a profile yet**: the `accounts` table does not necessarily have a matching row in `account_profiles`.

Note: *one-to-one* is often **one-to-zero-or-one** from the account side if profile is optional. A unique foreign key cannot by itself guarantee every row in the parent table has a child record.

### 4.1. Schema with a Unique Foreign Key

PostgreSQL example:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE account_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    bio VARCHAR(500),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id),
    CONSTRAINT uq_profile_account UNIQUE (account_id)
);
~~~

`account_profiles.id` is the profile's primary key; `account_profiles.account_id` is a **unique** foreign key. Without `UNIQUE(account_id)`, the database could accept multiple profiles referencing the same account; that is a many-to-one relationship at the data level even if Java declares `@OneToOne`.

### 4.2. Bidirectional JPA Mapping

Illustrative code in package `com.example.identity`:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "accounts")
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(nullable = false)
    private String status;

    @OneToOne(
        mappedBy = "account",
        fetch = FetchType.LAZY,
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountProfile profile;

    protected Account() {}

    public Account(String email) {
        this.email = email;
        this.status = "ACTIVE";
    }

    public AccountProfile createProfile(
        String displayName,
        String bio
    ) {
        if (profile != null) {
            throw new IllegalStateException("Already has a profile");
        }

        AccountProfile created =
            new AccountProfile(this, displayName, bio);

        this.profile = created;
        return created;
    }

    public AccountProfile getProfile() {
        return profile;
    }

    public Long getId() {
        return id;
    }
}
~~~

Profile entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(
    name = "account_profiles",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_profile_account",
        columnNames = "account_id"
    )
)
public class AccountProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true
    )
    private Account account;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @Column(length = 500)
    private String bio;

    protected AccountProfile() {}

    AccountProfile(
        Account account,
        String displayName,
        String bio
    ) {
        this.account = account;
        this.displayName = displayName;
        this.bio = bio;
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Mapping decisions:

1. **Owning side** is `AccountProfile.account`, because this property carries `@JoinColumn(name = "account_id")` and manages the foreign key.
2. **Inverse side** is `Account.profile` with `mappedBy = "account"`; do not declare another `@JoinColumn` on this side.
3. `optional = false` on `AccountProfile.account` indicates a profile must have an account; `nullable = false` corresponds to the column constraint.
4. `unique = true` and the schema's `UNIQUE(account_id)` constraint enforce "at most one profile" in the DB.
5. `cascade = ALL` together with `orphanRemoval = true` expresses the policy for a profile dependent on the account lifecycle in **this example**. Do not automatically apply the same cascades to every one-to-one relationship.
6. `fetch = LAZY` is a fetch strategy request/hint; especially on the inverse side of a one-to-one, actual lazy behavior depends on provider and bytecode enhancement.

### 4.3. Maintaining Both Sides of the Relationship

In a bidirectional relationship, the Java object graph must stay consistent:

~~~java
Account account = new Account("a@example.com");
account.createProfile("An", "Java developer");

entityManager.persist(account);
~~~

`createProfile(...)` sets both `AccountProfile.account` and `Account.profile`. Thanks to PERSIST cascade from account, `persist(account)` brings along the profile. Without cascade, the application must persist profile in the proper order/transaction and relationship.

**The database updates the foreign key based on the owning side.** If you only set `account.profile = someProfile` on the `mappedBy` side while `someProfile.account` is wrong, persistence results may not match expectations.

When supporting profile replacement or deletion, build unified business methods keeping both sides synchronized. `orphanRemoval = true` allows deleting the child entity when detached from its owning relationship, yet consider how the provider handles object replacement, flush order, unique constraints, and whether the profile truly belongs to the owner's lifecycle. Do not use it with shared objects or ones requiring independent history retention.

### 4.4. When Should You Not Cascade REMOVE?

If profiles are retained for audit, or the linked entity has an independent lifecycle, deleting an account should not necessarily delete the profile immediately. Anonymization rules, soft deletes, archiving, or separate handling are needed instead.

Similarly, if the one-to-one relationship is `Employee → Office`, deleting an employee **must not delete the office** because the office does not belong to the employee's lifecycle ownership. `@OneToOne` does not implicitly mean "auto-delete the object on the other side."

## 5. `@OneToOne` Variant: Shared Primary Key with `@MapsId`

When the child entity exists solely to extend the parent entity and needs no separate ID sequence, a **shared primary key** can be used: the profile's primary key is also the foreign key pointing to the account.

~~~text
accounts
  id = 10 (PRIMARY KEY)

account_profiles
  account_id = 10 (PRIMARY KEY + FOREIGN KEY -> accounts.id)
~~~

Example schema:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    account_id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    bio VARCHAR(500),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
~~~

Profile entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    @Column(name = "account_id")
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(length = 500)
    private String bio;

    protected AccountProfile() {}

    public AccountProfile(
        Account account,
        String displayName,
        String bio
    ) {
        this.account = account;
        this.displayName = displayName;
        this.bio = bio;
    }

    public Long getId() {
        return id;
    }
}
~~~

With `@MapsId`, the provider maps the profile's ID value from the referenced `Account`'s key. **Do not add a separate `@GeneratedValue` for the profile's ID** in this shared PK style.

The Account side can keep:

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true,
    fetch = FetchType.LAZY
)
private AccountProfile profile;
~~~

The shared PK approach helps when:

- The profile has no independently generated ID;
- the relationship is at most one profile per account;
- you want a single column serving as both PK and FK without adding both `id` and `account_id UNIQUE`;
- profile lifecycle is tightly coupled to the account.

Still, shared PK **remains two entities and two tables**. Sharing an ID does not turn profile into an `@Embeddable`. Nor does it force every `Account` to have a profile: an account can still lack a matching child row if schema and business rules allow.

### 5.1. Choosing Unique FK vs. Shared PK?

| Factor | Separate PK + Unique FK | Shared PK with `@MapsId` |
|---|---|---|
| Child table PK | Separate `id` | `account_id` is both PK and FK |
| FK to parent table | `account_id UNIQUE NOT NULL` | `account_id PRIMARY KEY REFERENCES ...` |
| Child's ID | Independent of parent ID | Same value as parent ID |
| Fits when | Child needs clear separate ID and referencing capability | Child is an identity extension of parent |
| Complexity | Easy to grasp when system already has separate PKs | Requires understanding `@MapsId` and ID-assignment lifecycle |
| Table count/join need | Still two tables | Still two tables |

If the schema already has a separate PK on profile, do not rush to switch to a shared PK just because it looks tidier: switching can affect foreign keys in other tables and externally referenced data.

## 6. Second Option: `@Embeddable` and `@Embedded`

A **value object** is typically defined by its content rather than a separate identity. For example, an address consists of street, city, postal code, and country. An address on an account is not necessarily an independent entity needing its own repository or ID.

Declaration:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    @Column(nullable = false, length = 200)
    private String street;

    @Column(nullable = false, length = 120)
    private String city;

    @Column(name = "postal_code", length = 30)
    private String postalCode;

    @Column(name = "country_code", nullable = false, length = 2)
    private String countryCode;

    protected Address() {}

    public Address(
        String street,
        String city,
        String postalCode,
        String countryCode
    ) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
        this.countryCode = countryCode;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public String getCountryCode() {
        return countryCode;
    }
}
~~~

`@Embeddable` marks a class used as an embedded component/value. It **has no `@Entity` and no `@Id`**. The class can have a `protected` no-arg constructor for provider instantiation alongside a business constructor for code usage.

In `Account`:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "billing_street", length = 200)
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city", length = 120)
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "billing_postal_code", length = 30)
    ),
    @AttributeOverride(
        name = "countryCode",
        column = @Column(name = "billing_country_code", length = 2)
    )
})
private Address billingAddress;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "shipping_street", length = 200)
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "shipping_city", length = 120)
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "shipping_postal_code", length = 30)
    ),
    @AttributeOverride(
        name = "countryCode",
        column = @Column(name = "shipping_country_code", length = 2)
    )
})
private Address shippingAddress;
~~~

The snippet above represents additional fields on the `Account` entity, not an independent new class.

**Why is `@AttributeOverride` needed?** Because the same `Address` type is used twice. If the provider defaulted to the same `street` and `city` column names for both, a collision or ambiguous mapping would occur. Overrides allow mapping the same Java structure to distinct column groups.

### 6.1. Schema When Using Embedded

The fields of both `Address` instances reside **inside the single `accounts` table**:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,

    billing_street VARCHAR(200),
    billing_city VARCHAR(120),
    billing_postal_code VARCHAR(30),
    billing_country_code VARCHAR(2),

    shipping_street VARCHAR(200),
    shipping_city VARCHAR(120),
    shipping_postal_code VARCHAR(30),
    shipping_country_code VARCHAR(2)
);
~~~

The schema above allows optional addresses, so all those columns are nullable. If one address should be mandatory, design appropriate constraints and validation; do not leave default `nullable = false` in `Address` and expect the same class to be both mandatory and optional when reused multiple times. You can use `@AttributeOverride` appropriately, Bean Validation, and explicit database constraints per field group.

In some providers, a component whose columns are all null may be hydrated as `null` instead of an empty `Address` instance. Do not rely on "all-null" hydration behavior if business rules must distinguish an empty address from no address.

### 6.2. Why Is Embedded Not `@OneToOne`?

With an embedded `Address`:

- There is no separate `addresses` table just from using `@Embedded`.
- There is no primary key or foreign key pointing to an address as an entity.
- You cannot call `entityManager.find(Address.class, id)`.
- There is no independent `persist/remove` lifecycle for Address.
- When the owner is loaded, address columns are part of the owner's row, with no join to a component table.
- Editing an address modifies the state of **Account**, synchronized by the provider when the transaction flushes.

Update example:

~~~java
Account account = em.find(Account.class, accountId);

// Business method assigns a new Address value on Account.
account.changeShippingAddress(
    new Address("12 Nguyen Hue", "Ho Chi Minh City", "700000", "VN")
);
~~~

The example assumes `Account` has a `changeShippingAddress(Address)` method replacing the embedded property value. This is an easy-to-control approach: the value object is replaced wholesale when the address changes, without generating new IDs or saving an independent component.

### 6.3. Querying Fields Inside an Embeddable

JPQL can navigate along the property path:

~~~java
List<Account> accounts = em.createQuery(
        """
        SELECT a FROM Account a
        WHERE a.billingAddress.city = :city
        """,
        Account.class
    )
    .setParameter("city", "Ho Chi Minh City")
    .getResultList();
~~~

At the SQL level, the provider can query the `billing_city` column of the `accounts` table directly. `Address` does not become a JPQL root entity queried with `FROM Address a`.

### 6.4. Value Objects Should Have Value Semantics

An `Address` usually derives its meaning from its content: two addresses with the same street, city, postal code, and country can be considered equal by business rules. In Java, `equals()` and `hashCode()` can be defined based on stable fields when designing value objects.

Do not apply entity ID-based equality to Address, because Address **has no ID**. For a JPA embeddable, if writing an immutable class at the business layer, ensure the provider still has a valid way to instantiate/read fields per your supported version. Do not provide only a parameterized constructor while omitting the instantiation requirements needed by the provider.

### 6.5. `@EmbeddedId` Also Uses Embeddable, Yet Serves a Different Purpose

JPA also provides `@EmbeddedId` to map **composite primary keys**:

~~~java
@Embeddable
public class EnrollmentId implements Serializable {
    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {}

    // equals, hashCode on both components and accessors...
}

@Entity
public class Enrollment {
    @EmbeddedId
    private EnrollmentId id;
}
~~~

`EnrollmentId` is syntactically an embeddable, yet is used as the **ID of the Enrollment entity**. This differs from `@Embedded Address`, which is normally used to group regular value attributes.

Do not confuse `@Embedded` for value objects with `@MapsId` for sharing keys between two entities in a one-to-one relationship.

## 7. Third Option: Merging Attributes into the Same Entity

Not every group of fields needs an `@Embeddable` class. If attributes are small, read and edited with the entity, and form no independent value concept, declaring them directly is easier to understand.

Example inside `Account`:

~~~java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    @Column(name = "marketing_opt_in", nullable = false)
    private boolean marketingOptIn;

    @Column(name = "preferred_language", length = 10)
    private String preferredLanguage;

    protected Account() {}

    public Account(String email) {
        this.email = email;
        this.marketingOptIn = false;
        this.preferredLanguage = "vi";
    }

    public void changeMarketingConsent(boolean consent) {
        this.marketingOptIn = consent;
    }

    public void changePreferredLanguage(String language) {
        this.preferredLanguage = language;
    }
}
~~~

In the schema:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    preferred_language VARCHAR(10)
);
~~~

The two fields `marketingOptIn` and `preferredLanguage` are account data needing no separate identity, SQL relationship, or value object unless business logic needs to bundle them.

### 7.1. So When to Merge vs. When to Use `@Embedded`?

Both can use the exact same schema, yet impact Java structure differently:

| Case | Direct Fields | `@Embedded` |
|---|---|---|
| A single `marketingOptIn` flag | Concise and clear | Potentially over-engineered |
| Two simple fields not forming a domain concept | Reasonable | Unnecessary yet |
| An address with four to six components | Entity gets cluttered with related fields | Gives a meaningful `Address` type |
| Two billing/shipping addresses with identical structure | Must duplicate fields and methods | Reuse one `Address` and override column names |
| Needs validation/methods like `address.isValidForShipping()` | Logic easily scattered across owner | Can encapsulate logic inside the value object |
| Needs replacing the whole group as one value | Multiple setters invite partial states | Can swap embedded object in one operation |
| Used across multiple entities | Easy to duplicate | Embeddable is reusable |

The deciding factor is not the absolute number of fields, but **whether the group of attributes together forms a domain concept worth naming and protecting invariants for**.

For example, `Money(amount, currency)` makes sense as a value object because an amount is only meaningful alongside its currency. Meanwhile, two audit fields `lastEditedBy` and `lastEditedAt` can remain direct fields if project scope is small and needs no separate abstraction.

## 8. Comparing the Three Options on the Same Use Case

Suppose the requirement is: "Each account can store one contact address consisting of street and city."

### Option A: Separate Entity `@OneToOne`

~~~text
accounts                  contact_addresses
+----+------------+        +----+------------+--------+------+
| id | email      |        | id | account_id | street | city |
+----+------------+        +----+------------+--------+------+
| 10 | a@ex.com   | <----- | 70 | 10         | ...    | ...  |
+----+------------+        +----+------------+--------+------+
                               account_id UNIQUE NOT NULL
~~~

Java code:

~~~java
@Entity
class ContactAddress {
    @Id
    @GeneratedValue
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", unique = true, nullable = false)
    private Account account;

    private String street;
    private String city;
}
~~~

Fits if the address is a **resource with its own ID**, modified/verified independently or serving multiple workflows. However, you must manage two entities, unique constraints, cascades, transactions, and joins.

### Option B: Value Object `@Embedded`

~~~text
accounts
+----+------------+----------------+--------------+
| id | email      | contact_street | contact_city |
+----+------------+----------------+--------------+
| 10 | a@ex.com   | ...            | ...          |
+----+------------+----------------+--------------+
~~~

Java code:

~~~java
@Embeddable
class ContactAddress {
    private String street;
    private String city;

    protected ContactAddress() {}
}

@Entity
class Account {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "contact_street")
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "contact_city")
        )
    })
    private ContactAddress contactAddress;
}
~~~

Fits when the address is **a value belonging to the account**. No separate address table; changing the address changes Account's state.

### Option C: Direct Fields

~~~java
@Entity
class Account {
    @Id
    private Long id;

    @Column(name = "contact_street")
    private String contactStreet;

    @Column(name = "contact_city")
    private String contactCity;
}
~~~

Can produce the **exact same table structure** as B. Fits when there are just a few fields and no extra Java abstraction is wanted. If multiple addresses, complex validation, or reuse across entities arise later, it can be refactored into an embeddable.

### 8.1. What Actually Changes?

- Moving from **C to B** is mainly a Java model refactoring if column names/types stay unchanged: group fields into `@Embeddable` and configure `@AttributeOverride`; the database does not necessarily have to change.
- Moving from **B/C to A** is a schema and lifecycle change: split columns into a new table, create FK/unique, migrate data, and change access patterns.
- Moving from **A to B/C** requires merging child table data into the parent table, handling accounts without child records, verifying uniqueness, and adjusting queries.

## 9. Is One-to-One Truly One-to-One?

In a relational database, a child row having an FK to a parent row **does not automatically create a 1:1 relationship**. Without a unique FK:

~~~sql
CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES accounts(id)
);
~~~

Two profiles can still share `account_id = 10`. To enforce at most one profile:

~~~sql
ALTER TABLE account_profiles
ADD CONSTRAINT uq_profile_account UNIQUE (account_id);
~~~

With a shared PK:

~~~sql
CREATE TABLE account_profiles (
    account_id BIGINT PRIMARY KEY REFERENCES accounts(id)
);
~~~

The `account_id` column is simultaneously the PK and therefore implicitly unique.

### 9.1. `optional=false` and `nullable=false` Differ

- `@OneToOne(optional = false)` states the association must have a value at the JPA/provider model level.
- `@JoinColumn(nullable = false)` describes non-nullability of the join column in mapping/DDL.
- `NOT NULL` in the database is the actual physical constraint.
- `UNIQUE` in the database ensures one account does not have two profiles.

Even with all of the above placed on `AccountProfile.account`, **no simple constraint forces every Account to have a Profile**. To enforce "every Account must have exactly one Profile," design simultaneous creation rules, validation, or appropriate constraint mechanisms.

### 9.2. A Business One-to-One May Become One-to-Many

For example, "an account has exactly one shipping address" today, yet six months later multiple saved addresses are needed. If the address was an entity with its own identity from the start, transitioning to `@OneToMany` can be smoother at the model level. If it was embedded, data must be migrated to an `addresses` table and a new relationship created.

There is no one-size-fits-all default: weigh **realistic likelihood of multiple values emerging** against current overhead. Do not create separate tables/entities for every attribute solely on hypothetical future extensibility.

## 10. Impact on Fetching and Query Performance

### 10.1. `@OneToOne` Can Cause Joins or Extra Queries

If the profile sits in a separate table, fetching account alongside profile usually requires a join or a follow-up query.

Example JPQL proactively fetching profile:

~~~java
Account account = em.createQuery(
        """
        SELECT a
        FROM Account a
        LEFT JOIN FETCH a.profile
        WHERE a.id = :id
        """,
        Account.class
    )
    .setParameter("id", accountId)
    .getSingleResult();
~~~

This is a specific query tailored for a screen needing the profile. For a screen needing only email, loading all profile details is unnecessary.

However, **`fetch = FetchType.LAZY` on `@OneToOne` is not a guarantee SQL will always be deferred**. Especially on the `mappedBy` side, the provider may need to check whether a child record exists, or require bytecode enhancement to defer effectively depending on configuration. With Hibernate, inspect actual SQL rather than inferring from annotations.

### 10.2. Embedded and Direct Fields Share the Same Row

An embedded `Address` and direct fields share a trait: the data sits on the `accounts` row. Thus, loading the owner may pull those columns in the corresponding SELECT even if the caller never uses them.

If a table has many large, rarely used columns, a separate entity/table can help split data and optimize queries. Still, that is not reason enough to assume one-to-one is **always faster**: splitting tables introduces different joins, query plans, indexes, and write costs. Measure your actual workload.

### 10.3. Projections/DTOs to Control Data Volume

For a screen showing only email and display name, use a projection:

~~~java
public record AccountSummary(Long id, String email, String displayName) {}

List<AccountSummary> rows = em.createQuery(
        """
        SELECT new com.example.dto.AccountSummary(
            a.id,
            a.email,
            p.displayName
        )
        FROM Account a
        LEFT JOIN a.profile p
        """,
        AccountSummary.class
    )
    .getResultList();
~~~

The example assumes `AccountSummary` is declared in package `com.example.dto`. Projections fetch the exact fields needed for display instead of loading the entire entity graph. Depending on provider and mapping, SQL paths can vary; inspect SQL and execution plans anyway.

### 10.4. `@Basic(fetch = LAZY)` Does Not Turn Merged Fields into an Independent Table

Some developers try to defer a large field in the same table using:

~~~java
@Basic(fetch = FetchType.LAZY)
private String biography;
~~~

This is generally a hint to the provider, may require bytecode enhancement, and is not guaranteed to always avoid loading the column. It does not create independent lifecycle or identity like two `@OneToOne` entities. If large, rarely accessed data is the main problem, evaluate table and query design rather than just swapping annotations.

## 11. Transactions, Dirty Checking, and Concurrency

### 11.1. With Direct Fields or `@Embedded`

When `Account` is managed, editing a direct field or replacing an embedded `Address` alters the state of **Account**. The provider uses dirty checking to flush corresponding columns to the owner table inside the transaction.

~~~java
@Transactional
public void changeShippingAddress(
    Long accountId,
    Address newAddress
) {
    Account account = repository.findById(accountId)
        .orElseThrow();

    account.changeShippingAddress(newAddress);
    // Changes Account state; no need to persist a separate Address.
}
~~~

The example uses Spring's `@Transactional` and assumes the entity has a business method. `@Embedded` needs no `CascadeType.PERSIST` from Account to Address because Address is not an entity.

If `Account` has `@Version`, changes to embedded attributes normally participate in the same owner's optimistic locking mechanism.

### 11.2. With `@OneToOne`

`Account` and `AccountProfile` are **two separate entities**. Modifying profile triggers dirty checking on the managed `AccountProfile`; the profile table can be updated independently of the account table. If versioned:

~~~java
@Entity
class AccountProfile {
    @Id
    private Long id;

    @Version
    private long version;

    private String displayName;
}
~~~

Version on profile detects concurrent update conflicts on **profile**, yet does not automatically ensure changes across Account and Profile share a single domain version. If a business operation needs an invariant spanning both entities, organize transactions/locking accordingly; do not assume `@OneToOne` makes all updates share an optimistic lock automatically.

Both tables can still be written within **the same database transaction** through one EntityManager when configured properly. Splitting entities does not imply splitting transactions or microservices.

## 12. Deletion, Replacement, and Lifecycle Management

An embedded value is replaced:

~~~java
account.changeBillingAddress(
    new Address("1 Le Loi", "Ho Chi Minh City", "700000", "VN")
);
~~~

There is no old Address entity needing `remove()`. Columns on Account are updated within the transaction.

With one-to-one, decide clearly:

| Business Relationship | Lifecycle Configuration to Consider |
|---|---|
| Profile cannot exist if Account is deleted | Possibly cascade PERSIST/REMOVE and orphanRemoval per actual rules |
| Profile must retain history after account deactivation | Do not auto-delete; consider soft delete, archiving, and data policies |
| Reference to an independent object like an office room | Do not cascade REMOVE to the independent object |
| Profile can be replaced by another entity | Define replacement semantics, unique keys, orphanRemoval, and flush order |
| Account may lack a Profile | Design optionality and appropriate LEFT JOIN queries |

**Do not use `CascadeType.ALL` unconditionally as a default for every `@OneToOne`.** Cascade is a lifecycle choice that must rest on business ownership rather than multiplicity alone.

## 13. Impact on Schema Migrations

### 13.1. From Merged Fields to `@Embedded`

If two fields `billingCity` and `billingStreet` are stored in `billing_city` and `billing_street`, you can extract `Address` and override the column names to match the existing columns.

~~~text
Before:
Account.billingStreet -> accounts.billing_street
Account.billingCity   -> accounts.billing_city

After:
Account.billingAddress.street -> accounts.billing_street
Account.billingAddress.city   -> accounts.billing_city
~~~

In this case the schema can stay unchanged. However, you must update accessor code, JPQL/Spring Data repository property paths, DTO serialization, and validation accordingly.

### 13.2. From `@Embedded` to `@OneToOne`

If an address must become a separate entity, common steps are:

1. Design the child table with PK/FK and UNIQUE matching the new relationship.
2. Add the table along with indexes, constraints, and nullability rules.
3. Backfill data from columns on the Account table into the child table.
4. Identify Accounts lacking an address and how missing child records are represented.
5. Update mappings, repositories, transactions, queries, and read/write APIs.
6. During transition, if two application versions run concurrently, define read/write strategies to avoid losing data.
7. Drop old columns only after verifying the new data flow and completing controlled migration.

Do not simply add `@OneToOne` and expect Hibernate to migrate data between two tables. Schema auto-update does not replace data migration.

### 13.3. From `@OneToOne` to Merging into the Same Entity

You must move columns from the Profile table into the Account table, resolving missing Profile rows or inconsistent data. If other tables hold FKs referencing `AccountProfile.id`, handle those links before dropping the child table.

If profile ever had a public ID, removing the separate entity can break API contracts or logs/audits. This is an **identity model change**, not merely renaming Java fields.

### 13.4. Do Not Let `@OneToOne` Substitute for Database Constraints

Even when mappings have `@JoinColumn(unique = true)`, production environments may disable Hibernate DDL generation and manage schemas via Flyway/Liquibase. In that case, migrations themselves must actually create the needed UNIQUE/FK/NOT NULL constraints.

## 14. Nulls, Optionality, and Incomplete Data

An address might be wholly absent or only missing some fields. The model needs to distinguish the two cases.

With `@Embedded`:

~~~java
@Embedded
private Address billingAddress; // Can be null if business rules allow.
~~~

If all address columns in the DB are NULL, some providers may return `null` instead of an Address object with null fields. Thus, if the application needs to distinguish "address not entered yet" from "address created yet incomplete," design an explicit state rather than relying on whether the provider instantiates an empty embedded object.

With `@OneToOne`:

~~~java
@OneToOne(mappedBy = "account")
private AccountProfile profile;
~~~

No row in `account_profiles` means no Profile yet. This expresses an optional state cleanly at the data-structure level, at the cost of managing extra tables/relationships.

With merged fields:

~~~java
private String billingStreet;
private String billingCity;
~~~

Both being null can signify no address, yet if only one field is null, business validation is needed to prevent half-populated states. Encapsulating into `Address` helps enforce this invariant at the Java layer, though the schema should still carry appropriate constraints.

## 15. One-to-One Relationships and Data Security

Splitting `account_profiles` out from `accounts` can help when groups of data have different access or operational requirements. For example, sensitive data might require read authorization at the database/table, schema, or service level.

However, **splitting tables does not automatically create a security boundary**. If the same application user still has read access to both tables, if APIs return too many fields, or if logs record sensitive content, data can still leak.

Similarly, merging into one entity does not mean every API must return every field. Use DTOs/projections, authorization, and appropriate logging policies. Security decisions must be designed explicitly, not inferred from `@OneToOne` or `@Embedded`.

## 16. Practical Decision Checklist

Before adding a `@OneToOne`, answer these questions:

1. **Does the child object have an independent identity?** Does it need its own ID, history, repository, API resource, or separate lifecycle?
2. **Can it exist if the owner disappears?** If so, do not default to REMOVE cascade/orphanRemoval.
3. **Is the info read/written alongside the owner almost every time?** If so, a separate table can introduce unnecessary joins.
4. **Does the group of attributes form a meaningful domain value?** If so, consider `@Embeddable`.
5. **Can the value be reused in multiple places?** One `Address` can serve billing and shipping within the same entity.
6. **Is it just one or two simple attributes?** Merge directly into the entity.
7. **Must one-to-one be enforced in the database?** If using two tables, there must be an actual UNIQUE FK or shared PK.
8. **Can the object be absent?** Design 0..1, nullability, and appropriate queries.
9. **Could multiplicity change to 1..n in the near future?** Weigh migration cost against real data.
10. **What fields do common queries need?** Evaluate JOIN FETCH, projections, indexing, N+1, and real lazy one-to-one behavior.
11. **Is independent versioning/transaction control needed?** A separate entity can have its own `@Version`, though cross-entity invariants still need transactions.
12. **What are the existing schema and migration costs?** Never alter identity, constraints, APIs, or deployed relationships without accounting for historical data.

### 16.1. Simple Decision Tree

~~~text
Supplementary information for Account
          |
          v
Separate identity/lifecycle/management rules?
     |                        |
    Yes                       No
     |                        |
     v                        v
  @OneToOne             Forms a meaningful value
  + DB UNIQUE FK         object, reusable, or
  or shared PK           protects invariants?
                           |             |
                          Yes            No
                           |             |
                           v             v
                       @Embedded       Direct fields
                       @Embeddable     in Account
~~~

The tree above is a starting guide. Real-world performance, existing schemas, production constraints, security, and evolving business needs may lead to a different final choice.

## 17. Self-Practice Scenarios

### Scenario A: Birth Date and Display Name

Each `Customer` has `birthDate` and `displayName`. They have no separate ID or lifecycle and are usually updated with customer. Which option should be chosen?

**Hint:** Direct fields inside Customer usually suffice. Do not create `@OneToOne CustomerDetails` unless other business or architectural requirements exist.

### Scenario B: Two Types of Addresses

An `Account` has `billingAddress` and `shippingAddress`, each consisting of street, city, postalCode, and countryCode. Both values share structure and validation, needing no ID.

**Hint:** Use `@Embeddable Address` twice with `@Embedded` and `@AttributeOverride`. The schema gets two groups of columns; no standalone Address table is needed.

### Scenario C: Supplementary Profile Created Later

An `Account` is created at registration, while `Profile` is created only when completing details. Each Account has at most one Profile, and Profile is managed separately.

**Hint:** `@OneToOne` with a Profile table having a unique FK or shared PK; distinguish 0..1 vs. 1..1. If profile is truly dependent, `@MapsId` can be considered.

### Scenario D: Employee Access Card

Each employee is assigned an access card; the card has its own physical identifier, issue date, and revocation lifecycle; each card belongs to at most one employee at a time.

**Hint:** There are strong grounds for a separate `AccessCard` entity with a one-to-one relationship, because the card has its own identity and workflow. Do not unconditionally cascade REMOVE to the card if card history/revocation must be recorded.

### Scenario E: User with Multiple Phone Numbers

The system initially stored one `phoneNumber`, then later required multiple numbers, each individually verifiable and selectable as default.

**Hint:** The new requirement is no longer one-to-one. Consider a one-to-many `PhoneNumber` entity, or `@ElementCollection` if truly just a set of values without separate identities. Do not cram multi-number data into a comma-separated string field.

### Scenario F: Existing Profile Table with Shared PK

Two tables exist: `users(id PK)` and `user_profiles(user_id PK FK -> users.id)`. Which JPA annotations should be chosen?

**Hint:** `@OneToOne` paired with `@MapsId` on the UserProfile entity; do not add a separate IDENTITY generator on the child.

## 18. Key Takeaways When Choosing

- **`@OneToOne` is for relationships between two entities**, each having its own identity at the JPA layer. Use a UNIQUE FK or shared PK to enforce "at most one" in the database.
- **`@Embeddable` and `@Embedded` are for attribute groups with value semantics**, having no entity ID; columns typically reside in the owner's table.
- **Merging directly into the entity** fits small attributes with little standalone logic that do not need an independent value object.
- **One-to-one multiplicity alone is not enough to pick annotations.** Consider identity, lifecycle, optionality, transactions, query patterns, and schema.
- `mappedBy` describes the inverse side; the side with `@JoinColumn` holds the foreign key column.
- `cascade` and `orphanRemoval` express lifecycle ownership, **not a mandatory feature of every `@OneToOne`**.
- Shared PK with `@MapsId` still involves two entities; it is distinct from `@Embedded`.
- `fetch = LAZY` on one-to-one relationships has provider-dependent limitations; inspect actual SQL.
- Switching among the three options can alter identity, table counts, APIs, and historical data; perform controlled migrations whenever schemas change.

In JPA design, **entity identity manages real-world entities, value objects express values, and direct fields express simple state of the entity itself**. Choosing the right model keeps data aligned with the domain, avoids needless joins and cascades, and leaves room to evolve when lifecycles or relationships genuinely change.
