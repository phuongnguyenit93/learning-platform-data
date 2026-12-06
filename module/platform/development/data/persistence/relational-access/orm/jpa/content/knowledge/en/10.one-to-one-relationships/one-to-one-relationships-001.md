# Mapping One-to-One Relationships with Unique Foreign Keys in JPA

## 1. What Is a One-to-One Relationship with a Unique Foreign Key?

In a relational data model, a **one-to-one** relationship expresses that a record on side A associates with **at most one** record on side B, and each record B also associates with **at most one** record A. A common implementation is placing a **foreign key (FK)** in one table and constraining that FK column to be **UNIQUE**.

For example, in an account system:

- The `accounts` table stores login accounts.
- The `account_settings` table stores account-specific settings.
- Each `AccountSettings` belongs to **exactly one** `Account`.
- Each `Account` can have **zero or one** `AccountSettings`.

It can be visualized as follows:

```text
accounts                                 account_settings
+---------------------+                  +----------------------------+
| id  (PRIMARY KEY)   |<-----------------| account_id (FOREIGN KEY)   |
| username            |       1       0..1| UNIQUE, NOT NULL          |
+---------------------+                  | id (PRIMARY KEY)           |
                                         | locale                     |
                                         | theme                      |
                                         +----------------------------+

account_settings.account_id:
  -> FOREIGN KEY references accounts.id
  -> UNIQUE prevents two settings rows from belonging to the same account
  -> NOT NULL requires every settings row to have an account
```

What makes it **one-to-one on the database side** is the combination of:

1. **FOREIGN KEY**: every `account_settings.account_id` points to a real account.
2. **UNIQUE**: no two settings rows point to the same account.
3. **NOT NULL** if you want every settings record to **mandatorily** belong to an account.

In addition, the `account_settings` table still has its **own primary key** `id`. This is an important distinguishing sign compared to the **shared primary key** one-to-one style, where the FK column is simultaneously the PK of the child table.

In **Jakarta Persistence (JPA)**, this relationship is primarily mapped using:

- `@OneToOne`: declares the Java property representing the one-to-one relationship.
- `@JoinColumn`: declares the FK column on the **owning side of the relationship**.
- `unique = true` on `@JoinColumn` or a UNIQUE constraint in DDL/migration: guarantees uniqueness at the database level.
- `mappedBy`: declares the **inverse side** if you want to navigate the relationship bidirectionally.

This article uses the `jakarta.persistence` API package. Older JPA projects may use `javax.persistence`; keep the API and provider compatible with each other.

## 2. Java Associations and SQL Constraints Must Go Together

### 2.1. A Java Property Alone Does Not Guarantee One-to-One Data

Suppose an entity has:

```java
@OneToOne
private Account account;
```

At the object level, the `account` property only holds **one `Account` reference**. However, one-to-one across the **entire table** also requires that no two different `AccountSettings` hold the same `account_id`.

If the database lacks a unique constraint and the provider/schema does not add one, the data can become:

```text
account_settings
+----+------------+---------+
| id | account_id | theme   |
+----+------------+---------+
| 11 | 1          | dark    |
| 12 | 1          | light   |
+----+------------+---------+

Both rows point to accounts.id = 1.
=> Violates the one-to-one semantics.
```

Therefore, the `@OneToOne` annotation expresses the **mapping model**, while the database UNIQUE constraint protects uniqueness even when multiple applications, SQL scripts, or concurrent transactions write data simultaneously.

### 2.2. A Unique FK Does Not Automatically Force the Parent to Have a Child

A child table with `account_id NOT NULL UNIQUE` guarantees:

- Every **settings** record must point to an **account**.
- Every **account** is pointed to by **at most one settings** record.

It **does not automatically guarantee** that every account must have a settings record. A new account can exist without a row in `account_settings`.

This is the difference between:

| Constraint | Meaning |
|---|---|
| `FOREIGN KEY` | The referenced ID must exist in the referenced table, unless the FK allows NULL. |
| `UNIQUE` on FK | No two records on the FK-holding side use the same non-null FK value. |
| `NOT NULL` on FK | Every row on the FK-holding side must be linked to a parent. |
| Logic creating account + settings in the same transaction | Helps the business flow always create both objects when the operation succeeds. |
| Every account must have settings at all times | Stronger constraint; a UNIQUE FK on the settings side alone is not enough for the database to enforce automatically. |

If the business requires every account to always have settings, the application typically creates both records in the same transaction, with appropriate initialization rules and handling for legacy data.

### 2.3. How Does One-to-One Differ from One-to-Many?

In a many-to-one relationship:

```java
@ManyToOne
@JoinColumn(name = "account_id")
private Account account;
```

Multiple rows on the FK-holding side are allowed to use the same `account_id`. To become a one-to-one relationship in the database, the FK needs a UNIQUE restriction. The `@OneToOne` annotation indicates that each entity on this side references only one entity on the other side under a one-to-one model; `UNIQUE` ensures the reverse side does not end up with multiple rows sharing the same FK.

You should not use `@ManyToOne` and rely solely on Java code "never creating duplicate records" if the domain truly requires a one-to-one relationship.

## 3. Database Design: Two Tables, Two Primary Keys, and One UNIQUE FK

An illustrative DDL:

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE account_settings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL,
    locale VARCHAR(10) NOT NULL,
    theme VARCHAR(20) NOT NULL,

    CONSTRAINT fk_account_settings_account
        FOREIGN KEY (account_id)
        REFERENCES accounts(id),

    CONSTRAINT uk_account_settings_account
        UNIQUE (account_id)
);
```

Specific `IDENTITY` syntax and SQL types vary by RDBMS; the DDL snippet illustrates the idea using a database that supports the corresponding syntax.

Example of valid data:

```text
accounts
+----+-------------+
| id | username    |
+----+-------------+
| 10 | phuong      |
| 20 | minh        |
| 30 | lan         |
+----+-------------+

account_settings
+----+------------+--------+-------+
| id | account_id | locale | theme |
+----+------------+--------+-------+
| 51 | 10         | vi-VN  | dark  |
| 52 | 20         | en-US  | light |
+----+------------+--------+-------+

Account 10 -> settings 51.
Account 20 -> settings 52.
Account 30 -> has no settings yet; data is still valid.
```

If you insert:

```sql
INSERT INTO account_settings (account_id, locale, theme)
VALUES (10, 'en-US', 'light');
```

the database will reject it because `account_id = 10` is already used by another settings row. How the DBMS reports the error, the order of constraint checks, and the message content may vary.

If you try to insert `account_id = 999` when there is no `accounts.id = 999`, the FOREIGN KEY will reject it. If you insert `account_id = NULL`, NOT NULL will reject it.

**Where to place the FK is a design decision.** If the FK resides in `account_settings`, then that table holds the relationship. It is possible to design it the other way around, having `accounts.settings_id` reference `account_settings.id` with UNIQUE on `settings_id`. The important thing is to choose one clear location for the FK and map the owning side properly in JPA.

## 4. Unidirectional Mapping: `@OneToOne` and `@JoinColumn(unique = true)`

Start with the simple case: `AccountSettings` knows its `Account`, but `Account` has no property pointing back to `AccountSettings`.

### 4.1. The `Account` Entity

```java
package com.example.account;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "username", nullable = false, unique = true, length = 80)
    private String username;

    protected Account() {
        // No-arg constructor for JPA.
    }

    public Account(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Username cannot be blank");
        }
        this.username = username;
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }
}
```

`Account` is a regular entity with a `Long id` key. In this unidirectional model, it **does not directly know** which settings record is referencing it.

### 4.2. The `AccountSettings` Entity Holding the Foreign Key

```java
package com.example.account;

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
import java.util.Objects;

@Entity
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        referencedColumnName = "id",
        nullable = false,
        unique = true,
        foreignKey = @ForeignKey(name = "fk_account_settings_account")
    )
    private Account account;

    @Column(name = "locale", length = 10, nullable = false)
    private String locale;

    @Column(name = "theme", length = 20, nullable = false)
    private String theme;

    protected AccountSettings() {
        // No-arg constructor for JPA.
    }

    public AccountSettings(Account account, String locale, String theme) {
        this.account = Objects.requireNonNull(account, "account");
        this.locale = Objects.requireNonNull(locale, "locale");
        this.theme = Objects.requireNonNull(theme, "theme");
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    public String getLocale() {
        return locale;
    }

    public void changeLocale(String locale) {
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("Invalid locale");
        }
        this.locale = locale;
    }
}
```

In this mapping, `AccountSettings.account` is the **owning side** because it contains `@JoinColumn`, which determines the `account_id` FK value.

Breakdown:

| Configuration | Meaning |
|---|---|
| `@OneToOne` | Maps a one-to-one relationship to the `Account` entity. |
| `fetch = FetchType.LAZY` | Suggests the provider defer loading `Account` until needed, if supported by the provider. |
| `optional = false` | The association must have a value according to the JPA model. |
| `@JoinColumn(name = "account_id")` | The FK column resides on the `AccountSettings` table. |
| `referencedColumnName = "id"` | The FK references column `id` in the `accounts` table. Can be omitted when using the default PK per JPA rules. |
| `nullable = false` | DDL generation metadata for a `NOT NULL` FK column. |
| `unique = true` | Requests a unique constraint on the FK when the provider generates the schema. |
| `@ForeignKey(name = ...)` | Names the FK constraint in generated DDL when schema generation supports it. |

**`@OneToOne` does not replace ensuring UNIQUE on a production database.** If the schema already exists and is managed by migrations, you must create the actual SQL constraint; annotations do not automatically migrate all existing schemas.

### 4.3. Persisting Data with a Unidirectional Relationship

Suppose a Java SE application already has an `EntityManagerFactory emf` for a `RESOURCE_LOCAL` persistence unit:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Account account = new Account("phuong");
    em.persist(account);

    AccountSettings settings = new AccountSettings(
        account,
        "vi-VN",
        "dark"
    );
    em.persist(settings);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

To save an `AccountSettings` with a non-null FK, the application needs to attach a valid `Account`. The example above persists the parent first and the child second within one transaction. The provider allocates an ID for the parent and uses that ID as the `account_id` value when writing the child, following the appropriate SQL order.

Because this mapping **does not declare cascade**, calling `em.persist(settings)` on its own does not mean a new parent will also be persisted. If you need to automatically persist the parent from the child, you must evaluate the business lifecycle before adding `cascade`.

With **JTA/container-managed transactions**, `EntityTransaction` is not used on a JTA entity manager. The service participates in a transaction coordinated by the container or framework.

## 5. Bidirectional Mapping: `mappedBy` and the Owning Side

A more common case is:

- `Account.getSettings()` returns the corresponding settings.
- `AccountSettings.getAccount()` returns the owning account.

This is **a single one-to-one relationship navigable in both directions**, not two independent relationships.

### 5.1. The FK-Holding Side Is the Owning Side

If the database has `account_settings.account_id`, the mapping on the settings side is:

```java
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;
```

The account side declares the **inverse side**:

```java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountSettings settings;
```

`mappedBy = "account"` means: the `settings` property of `Account` is mapped by the Java property **`account`** on `AccountSettings`. The value `"account"` is the **Java field/property name**, not the SQL column name `"account_id"`.

A clear diagram of ownership:

```text
Java:
Account.settings --------------------- AccountSettings.account
     inverse                                owning
  mappedBy="account"                       @JoinColumn("account_id")

SQL:
accounts.id <------------------------- account_settings.account_id
                                        FOREIGN KEY + UNIQUE
```

On the inverse side, do not place `@JoinColumn(name = "account_id")` as if that column belonged to the `accounts` table. If both sides declare separate owning relationships, the provider may interpret them as **two different FKs/relationships** and generate a schema that violates the design.

### 5.2. Bidirectional Entities with Synchronization Helpers

In the following complete example, `Account` can be created along with settings and cascade `PERSIST` to settings. The settings side still holds the FK column.

`Account.java`:

```java
package com.example.account;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "username", nullable = false, length = 80, unique = true)
    private String username;

    @OneToOne(
        mappedBy = "account",
        fetch = FetchType.LAZY,
        cascade = CascadeType.PERSIST
    )
    private AccountSettings settings;

    protected Account() {}

    public Account(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Invalid username");
        }
        this.username = username;
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }

    public AccountSettings getSettings() {
        return settings;
    }

    public void attachSettings(AccountSettings newSettings) {
        Objects.requireNonNull(newSettings, "newSettings");

        if (this.settings != null) {
            throw new IllegalStateException(
                "Account already has settings"
            );
        }

        // Update both the inverse side and the owning side.
        this.settings = newSettings;
        newSettings.attachAccount(this);
    }
}
```

`AccountSettings.java`:

```java
package com.example.account;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private Account account;

    @Column(name = "locale", length = 10, nullable = false)
    private String locale;

    @Column(name = "theme", length = 20, nullable = false)
    private String theme;

    protected AccountSettings() {}

    public AccountSettings(String locale, String theme) {
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("Invalid locale");
        }
        if (theme == null || theme.isBlank()) {
            throw new IllegalArgumentException("Invalid theme");
        }
        this.locale = locale;
        this.theme = theme;
    }

    // Package-private: only the service/aggregate manages the association.
    void attachAccount(Account account) {
        Objects.requireNonNull(account, "account");

        if (this.account != null && this.account != account) {
            throw new IllegalStateException(
                "Settings already belong to another account"
            );
        }

        this.account = account;
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    public String getLocale() {
        return locale;
    }

    public String getTheme() {
        return theme;
    }

    public void changeTheme(String theme) {
        if (theme == null || theme.isBlank()) {
            throw new IllegalArgumentException("Invalid theme");
        }
        this.theme = theme;
    }
}
```

In these two classes:

- `AccountSettings.account` remains the **owning side**, with `@JoinColumn(unique = true)`.
- `Account.settings` is only the **inverse side**, using `mappedBy = "account"`.
- `Account.attachSettings()` ensures both Java references stay consistent.
- `cascade = CascadeType.PERSIST` allows `em.persist(account)` to persist newly attached settings; this is a suitable choice when creating the aggregate. It **does not imply** automatically merging or removing settings in other operations.
- Do not use `@GeneratedValue` for `account_id`: it is only an FK to Account's ID; the separate primary key `AccountSettings.id` is what gets generated via IDENTITY.

The helper above is designed solely to **attach settings initially**. If the business allows transferring settings between accounts, deleting them, or replacing them, controlled methods must be added to handle the owning side, inverse side, and UNIQUE/NOT NULL constraints consistently.

### 5.3. Persisting the Parent and Cascading the Child

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Account account = new Account("minh");
    AccountSettings settings =
            new AccountSettings("vi-VN", "dark");

    account.attachSettings(settings);

    // CascadeType.PERSIST on Account.settings.
    em.persist(account);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

If the transaction commits successfully, the database contains the account and its corresponding settings. An illustrative SQL sequence a provider might generate:

```sql
INSERT INTO accounts (username) VALUES ('minh');

-- Suppose the database assigns accounts.id = 15.

INSERT INTO account_settings (account_id, locale, theme)
VALUES (15, 'vi-VN', 'dark');
```

Providers use bind parameters and may generate SQL differing in syntax, column order, and flush timing. The SQL snippet only helps visualize **that the FK is taken from Account.id**, not that the application must write SQL manually.

## 6. Distinguishing `optional`, `nullable`, and `unique`

These three attributes address three different concerns:

```java
@OneToOne(optional = false)
@JoinColumn(
    name = "account_id",
    nullable = false,
    unique = true
)
private Account account;
```

| Attribute | Belongs to API | Specifies |
|---|---|---|
| `optional = false` | `@OneToOne` | The association property must have a referenced object in the persistence model. |
| `nullable = false` | `@JoinColumn` | The FK column does not accept SQL NULL in generated DDL. |
| `unique = true` | `@JoinColumn` | The FK column has a UNIQUE constraint in generated DDL. |

Some notes:

- `optional = false` does not express **uniqueness** on its own; an actual UNIQUE constraint in the schema is still required.
- `unique = true` does not mean the FK must have a value; if you want the FK-holding side to require a parent, combine `nullable = false` and `optional = false` in the model.
- `nullable = false` on `account_settings.account_id` does not force the `accounts` table to have settings.
- These metadata attributes help the provider generate DDL and understand the mapping; **existing schemas** need corresponding migrations.
- `@NotNull` from Jakarta Bean Validation can add property validation, but it requires a Bean Validation provider/integration; that annotation does not replace database foreign key or unique constraints.

### 6.1. If the FK Allows NULL

A one-to-one relationship with a nullable FK is still valid in certain domains:

```sql
CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    parking_spot_id BIGINT UNIQUE NULL,
    FOREIGN KEY (parking_spot_id) REFERENCES parking_spots(id)
);
```

In this case, an employee might not yet be assigned a parking spot, while a parking spot cannot be simultaneously assigned to two employees due to the unique constraint.

**NULL and UNIQUE behave differently across RDBMSs.** Many DBMSs allow multiple rows with `NULL` in a UNIQUE column, because NULL is not considered equal to another value in the usual sense; some systems have different rules or index/constraint options. When using unique on a nullable FK, check the behavior of the target database.

For the problem where settings must have an account on the FK-holding side, the example uses `nullable = false` to avoid this discrepancy.

### 6.2. Table-Level Unique Constraint

Uniqueness can be declared explicitly via `@Table`:

```java
@Entity
@Table(
    name = "account_settings",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_account_settings_account",
        columnNames = "account_id"
    )
)
public class AccountSettings {
    // ...

    @OneToOne(optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;
}
```

`@JoinColumn(unique = true)` is a shorthand way to express uniqueness on the FK column. `@Table(uniqueConstraints = ...)` is useful when you need a **constraint name** or a composite constraint across multiple columns. For a single FK, usually only one of the two approaches is needed for DDL purposes; avoid inadvertently declaring multiple redundant unique constraints.

If the production schema is managed by Flyway, Liquibase, or SQL migrations, the UNIQUE constraint must actually exist in the database, regardless of which annotation form is used.

## 7. Finding and Querying by One-to-One Relationships

### 7.1. Querying by the FK-Holding Side

With a bidirectional model:

```java
AccountSettings settings = em.createQuery(
    """
    SELECT s
    FROM AccountSettings s
    WHERE s.account.id = :accountId
    """,
    AccountSettings.class
)
.setParameter("accountId", 15L)
.getResultStream()
.findFirst()
.orElse(null);
```

`s.account.id` is an **entity property** path expression in JPQL. The provider translates it into appropriate SQL, typically filtering by the `account_id` FK.

Because each account has at most one settings record, `getSingleResult()` can be used when existence is certain; however, it throws an exception if no result is found. The example uses `getResultStream().findFirst()` to return `null` if the account has no settings yet.

### 7.2. Querying from the Inverse Side

`Account` can access it directly:

```java
Account account = em.find(Account.class, 15L);

if (account != null) {
    AccountSettings settings = account.getSettings();
    if (settings != null) {
        System.out.println(settings.getTheme());
    }
}
```

When `getSettings()` triggers an extra query depends on the persistence context state, fetch type, and provider. Do not assume only one SQL statement ran simply because `Account` was loaded.

### 7.3. `LEFT JOIN FETCH` When Settings Are Optional

If you want to fetch an Account **along with its settings if present** in the same query:

```java
Account account = em.createQuery(
    """
    SELECT a
    FROM Account a
    LEFT JOIN FETCH a.settings
    WHERE a.id = :id
    """,
    Account.class
)
.setParameter("id", 15L)
.getResultStream()
.findFirst()
.orElse(null);
```

Use `LEFT JOIN FETCH` because an Account may **not have settings**. If you use `INNER JOIN FETCH`, accounts without settings may be excluded from the result.

For multiple accounts:

```java
List<Account> accounts = em.createQuery(
    """
    SELECT a
    FROM Account a
    LEFT JOIN FETCH a.settings
    ORDER BY a.id
    """,
    Account.class
).getResultList();
```

One-to-one does not cause row multiplication like a one-to-many relationship, provided the data satisfies UNIQUE. However, fetch strategy still affects SQL count, memory, and query plans. Choose fetching based on the needs of the screen/API rather than defaulting to always loading the entire object graph.

### 7.4. Criteria API

You can filter AccountSettings by Account ID using Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<AccountSettings> query =
        cb.createQuery(AccountSettings.class);

Root<AccountSettings> settings =
        query.from(AccountSettings.class);

query.select(settings).where(
    cb.equal(settings.get("account").get("id"), 15L)
);

List<AccountSettings> result =
        em.createQuery(query).getResultList();
```

In large projects, the JPA static metamodel or strongly typed Criteria helps reduce errors caused by mistyping string property names.

## 8. Fetch Strategy: `EAGER`, `LAZY`, and Performance Issues

By default in JPA, `@OneToOne` uses **`FetchType.EAGER`** if not specified. This expresses a requirement for the provider to make the relationship available when the entity is accessed appropriately.

```java
@OneToOne
private Account account; // Defaults to EAGER.
```

If you want to prefer deferred loading:

```java
@OneToOne(fetch = FetchType.LAZY)
private Account account;
```

**`LAZY` is a hint** to the provider; the ability to perform lazy loading can vary, especially on the inverse side of a one-to-one. Some providers need bytecode enhancement or special mechanisms to determine whether an inverse-side object has a relationship without issuing an extra query.

### 8.1. Why Does the Inverse Side Sometimes Issue Extra SQL?

Account holds the property:

```java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountSettings settings;
```

In the `accounts` table, **there is no `settings_id` FK**. To know whether an account has settings, the provider may need to look up the `account_settings` table by `account_id`. Thus, even when LAZY is declared, the provider may run an extra query in certain situations.

This is a property of the **"FK resides on the other side"** model, not a `mappedBy` declaration error. If the related object always needs to be displayed, use a `LEFT JOIN FETCH` query or an entity graph; if not needed, measure the actual provider behavior.

### 8.2. N+1 on One-to-One Relationships

Suppose you fetch 100 accounts and call `getSettings()` for each account:

```java
List<Account> accounts = em.createQuery(
    "SELECT a FROM Account a",
    Account.class
).getResultList();

for (Account account : accounts) {
    AccountSettings settings = account.getSettings();
    // May trigger an extra query to find settings.
}
```

If the provider must query settings separately for each account, the result can be **1 query to fetch accounts + many queries to fetch settings** (*N+1*). The fix depends on query needs and the provider: `JOIN FETCH`, entity graph, batch fetching, or DTO projection.

Do not treat `fetch = LAZY` as an automatic guarantee against N+1; it is only one part of a data access strategy.

### 8.3. Closing the EntityManager Early

If the entity manager/persistence context is already closed and the relationship has not been loaded, accessing a lazy relationship can fail depending on provider behavior. For APIs returning JSON/DTOs, fetch all needed data within the appropriate transaction or persistence context, then map it to a DTO. Do not rely on serialization accidentally triggering a burst of queries after the service method has finished.

## 9. Cascade: Propagating Operations Between Two Entities

`CascadeType` specifies whether JPA operations are propagated from one entity to another:

| Cascade | When It Takes Effect |
|---|---|
| `PERSIST` | `persist(parent)` propagates to the configured related entity. |
| `MERGE` | `merge(parent)` performs merge for the cascaded related entity. |
| `REMOVE` | `remove(parent)` propagates the delete operation to the related entity. |
| `REFRESH` | Refreshes related state. |
| `DETACH` | Detaches the related entity from the persistence context. |
| `ALL` | Includes all of the cascade types above. |

In the account and settings example, if **settings are lifecycle-dependent on the account**, you might consider:

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountSettings settings;
```

In this case:

- Persisting account can persist settings.
- Merging account can merge settings.
- Removing account can remove settings.
- If a managed settings instance is removed from the relationship and `orphanRemoval = true` is applied under JPA rules, the provider will handle deleting the dependent entity.

However, **this is a business choice**, not a mandatory requirement of a one-to-one relationship. If the related entity has an independent lifecycle, such as `Person` and `Passport`, `REMOVE` cascade can cause unintended data loss.

### 9.1. Cascade Does Not Mean DB `ON DELETE CASCADE`

`CascadeType.REMOVE` is a **JPA mechanism for propagating remove calls within the persistence context**, whereas `ON DELETE CASCADE` is a **foreign key rule in the database**. They operate at different layers.

```text
JPA CascadeType.REMOVE
  -> provider handles removal of related entity
  -> executes corresponding SQL within the transaction

SQL ON DELETE CASCADE
  -> database automatically handles child rows when parent row is deleted
     according to the configured constraint
```

Declaring `cascade = REMOVE` alone does not automatically create `ON DELETE CASCADE` in every schema. Conversely, database-level cascade deletes executed via SQL outside JPA do not automatically update the state of managed objects already in the persistence context.

### 9.2. `orphanRemoval` When Removing a Relationship

In a model where account owns settings, you can enable:

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountSettings settings;
```

When a settings instance is removed from the managed relationship, the provider can delete the settings via orphan removal upon synchronization. Write a helper that updates **both sides** of the relationship:

```java
public void removeSettings() {
    if (settings != null) {
        settings.detachFromAccount();
        settings = null;
    }
}
```

The code above is a **sketch**; `detachFromAccount()` must be implemented appropriately in `AccountSettings`, and detaching an existing entity with a `NOT NULL` FK would be invalid if the dependent entity is not actually deleted. When using `orphanRemoval`, let the provider handle the deletion within an appropriate transaction; do not use unlinking as if you wanted to keep settings without an account.

`orphanRemoval` is suitable when the child object has no independent meaning once detached from the parent. If you want to **transfer** settings to another account, orphan removal may not be the right choice.

### 9.3. Deleting an Account Without Remove Cascade

In the bidirectional model in Section 5, there is only `CascadeType.PERSIST`. If you delete an account while settings still reference it, the database may raise an FK violation. A service can handle this in a transaction:

```java
Account account = em.find(Account.class, accountId);

if (account != null) {
    AccountSettings settings = account.getSettings();

    if (settings != null) {
        em.remove(settings);
    }

    em.remove(account);
}
```

Operations must run inside a transaction; the provider manages SQL ordering according to dependencies. If the system has other relationships pointing to account, those must also be handled per their own rules.

## 10. Keeping Both Sides Consistent in Memory

In a **bidirectional one-to-one**, the object graph must be updated on both sides:

```java
Account account = new Account("lan");
AccountSettings settings =
        new AccountSettings("vi-VN", "light");

account.attachSettings(settings);
```

Then:

```java
account.getSettings() == settings; // true
settings.getAccount() == account;  // true
```

If you only assign the inverse side and forget the owning side:

```java
// Example of a broken helper:
this.settings = settings;
// settings.account is still null.
```

then the provider sees that the owning side `AccountSettings.account` has no value. Since the FK on the settings table is NOT NULL, writing can fail, even though `Account.settings` in memory holds a reference.

Conversely, if you only assign `settings.account = account` without updating `account.settings`, the FK may be written properly via the owning side, but the current object graph does not accurately reflect the bidirectional relationship until reloaded/refreshed.

**Practical rule:** create domain-layer helpers to manage the link and avoid independent public setters on both sides. Also keep the UNIQUE constraint in the database to protect against two transactions or clients creating settings for the same account concurrently.

## 11. Scenarios Requiring Concurrency Control

### 11.1. Two Transactions Creating Settings Simultaneously

Suppose account ID 10 has no settings yet:

```text
Transaction T1                     Transaction T2
---------------------------        ---------------------------
SELECT settings account_id=10      SELECT settings account_id=10
  -> none yet                         -> none yet

INSERT account_settings(...10)     INSERT account_settings(...10)

COMMIT                              COMMIT / UNIQUE error
```

Both transactions can see "none yet" depending on timing and isolation level. One-to-one cannot be guaranteed by application-level checks alone:

```java
if (findSettings(accountId) == null) {
    em.persist(newSettings);
}
```

The `UNIQUE(account_id)` constraint is the final line of defense. One transaction may fail on INSERT/COMMIT due to a unique violation. The service must handle the exception appropriately and decide whether to retry, return a business error, or reload the existing settings.

If concurrent update requirements are complex, consider optimistic locking with `@Version` or pessimistic locking as needed, but **do not replace the UNIQUE constraint** with application locking mechanisms.

### 11.2. Moving Settings from One Account to Another

If settings S currently belong to account A, moving them to B may violate domain rules or leave the object graph inconsistent. The unique constraint may also block it if B already has settings.

For entities with a parent-dependent lifecycle, **arbitrary owner transfers are usually disallowed**. If the business needs it, design an explicit operation that updates both sides and handles FK/unique collisions within a transaction.

### 11.3. Swapping Settings Between Two Accounts

When A has settings S1 and B has settings S2, updating S1 to B and S2 to A in the same transaction can hit the unique constraint during intermediate SQL steps, even though the final state looks valid. A transaction does not guarantee a SQL engine will defer UNIQUE checks until commit unless the database/constraint supports it.

The system should avoid owner-swapping operations unless truly necessary, or design a data transfer flow compatible with the database's constraints and capabilities.

## 12. One-to-One with Unique Foreign Key vs. Shared Primary Key

Both models express a one-to-one relationship, but their **schema and identity differ**.

### 12.1. Unique Foreign Key, Separate Primary Key

```text
accounts                   account_settings
id (PK)     <------------- account_id (FK, UNIQUE)
                           id (separate PK)
```

Mapping:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@OneToOne(optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;
```

Characteristics:

- `AccountSettings.id` is independent of `Account.id`.
- `account_id` is a UNIQUE FK; it is not the PK.
- Settings can retain a stable technical ID when business requirements change the relationship, provided link reassignment is designed and permitted.
- The database schema has two primary keys and one additional FK column.

### 12.2. Shared Primary Key with `@MapsId`

```text
accounts                   account_settings
id (PK)     <------------- account_id (PK, FK)
                           no other separate PK
```

Concise mapping:

```java
@Id
@Column(name = "account_id")
private Long id;

@MapsId
@OneToOne(optional = false)
@JoinColumn(name = "account_id", nullable = false)
private Account account;
```

In this model, `AccountSettings.id` equals `Account.id`. No separate `account_settings.id` column is needed. `@MapsId` expresses **derived identity**: the settings key comes from the account.

| Criterion | Unique FK + Separate PK | Shared Primary Key |
|---|---|---|
| PK of settings table | Separate `id` | `account_id` is simultaneously the PK |
| FK | `account_id UNIQUE` | `account_id` is both PK and FK |
| Typical JPA technique | `@OneToOne + @JoinColumn(unique=true)` | `@OneToOne + @MapsId` |
| Does settings identity depend on account ID? | No, even if the relationship is mandatory. | Yes. |
| Changing the related account | Possible at the schema level if the domain allows and UNIQUE remains valid. | Equivalent to changing the settings identity; generally inadvisable. |
| Number of technical key columns | Two separate keys on two tables, plus an FK. | Fewer redundant columns on the dependent table. |

When the topic is **"Mapping One-to-One Relationships with Unique Foreign Keys"**, the focus is the **separate PK + UNIQUE FK** model. `@MapsId` is an alternative solution for cases where the domain requires settings to adopt the account's identity as its own.

## 13. Unidirectional One-to-One with the FK on the Other Side

It is not always the auxiliary entity that holds the FK. For example, each employee has at most one parking spot and each spot is assigned to at most one employee:

```text
parking_spots              employees
+----------+               +---------------------------+
| id (PK)  |<--------------| parking_spot_id (FK,UNIQUE)|
| code     |               | id (PK)                   |
+----------+               | name                      |
                           +---------------------------+
```

If an employee is allowed to have no parking spot, `parking_spot_id` can be NULL.

Unidirectional entity:

```java
@Entity
@Table(name = "employees")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @OneToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(
        name = "parking_spot_id",
        nullable = true,
        unique = true
    )
    private ParkingSpot parkingSpot;

    protected Employee() {}

    public void assignParkingSpot(ParkingSpot parkingSpot) {
        this.parkingSpot = parkingSpot;
    }
}
```

The primary key `ParkingSpot.id` remains independent of `Employee.id`. UNIQUE on `employees.parking_spot_id` prevents a parking spot from being assigned to multiple employees.

From this example we can conclude: **the owning side in JPA is the side that holds the FK column per the mapping**, not necessarily the "parent" entity or the entity with the more prominent business role.

## 14. Choosing Between `@JoinColumn` and `@JoinTable`

A one-to-one relationship can also be mapped through a **join table**, though a UNIQUE FK model on one of the two tables is usually simpler if links do not need to be stored separately.

### 14.1. Direct FK in the Settings Table

```text
accounts
  id

account_settings
  id
  account_id  -- FK UNIQUE
```

Advantages:

- Fewer tables and fewer joins in many queries.
- Easy to read the constraint: one settings record belongs to exactly one account.
- Convenient if settings have a lifecycle dependent on the account.

### 14.2. Separate Join Table

```text
accounts
  id

account_settings
  id

account_settings_links
  account_id  -- FK, UNIQUE
  settings_id -- FK, UNIQUE
```

To guarantee one-to-one via a join table, you generally must constrain **both sides to be unique** (or use an equivalent primary key/unique constraint), otherwise one account could link to multiple settings or one settings record could link to multiple accounts.

The join table mechanism may fit some legacy schemas or cases where links are managed separately, but without such requirements, a direct UNIQUE FK is usually easier to implement with fewer moving parts.

## 15. Adding a Unique Constraint in Migrations and Handling Existing Data

A common change is converting a relationship from **many-to-one** to **one-to-one**. Suppose the `account_settings` table already has an `account_id` column that is not yet UNIQUE.

Do not change only the Java code:

```java
// Before:
@ManyToOne
@JoinColumn(name = "account_id")
private Account account;

// After:
@OneToOne
@JoinColumn(name = "account_id", unique = true)
private Account account;
```

If the production schema is not updated automatically by the provider, the database may still allow duplicate FKs. If you add UNIQUE to a table that already contains duplicates, the migration may fail.

### 15.1. Checking for Duplicate Data Before Adding UNIQUE

Example SQL:

```sql
SELECT account_id, COUNT(*) AS row_count
FROM account_settings
WHERE account_id IS NOT NULL
GROUP BY account_id
HAVING COUNT(*) > 1;
```

If results are returned, a business decision is required:

- Which settings row should be kept as the primary record?
- Should data from duplicate rows be merged?
- Do references to deleted rows need to be updated?
- Is history or auditing needed before deletion/merging?

After resolving duplicate data, add the constraint using syntax appropriate for the DBMS:

```sql
ALTER TABLE account_settings
ADD CONSTRAINT uk_account_settings_account
UNIQUE (account_id);
```

If a mandatory FK is needed, check for null rows and handle them before setting `NOT NULL`. In environments with multiple application instances, ensure running versions adhere to the new rule so duplicates are not written during migration.

### 15.2. Constraint Names Help Operations

Names like `uk_account_settings_account` and `fk_account_settings_account` help identify errors in logs:

```text
Constraint violation:
  uk_account_settings_account
```

Do not rely on specific exception message text to drive all business logic, because providers and databases may wrap errors differently; however, consistent constraint naming helps with operations, diagnostics, and writing migrations.

### 15.3. Do Not Use `drop-and-create` on Real Data

In exercises, `jakarta.persistence.schema-generation.database.action=drop-and-create` can help the provider create tables and constraints from annotations. On a production database, it can **delete data**.

Real applications should use a clear migration strategy (Flyway, Liquibase, or managed SQL scripts) to alter tables, inspect legacy data, and recover when necessary.

## 16. Common Pitfalls with UNIQUE FK One-to-One Relationships

| Symptom | Cause | Resolution |
|---|---|---|
| Two settings point to the same account | No actual UNIQUE constraint on `account_id`, or schema not migrated yet. | Create a UNIQUE constraint in the DB; clean up legacy duplicate data. |
| Each entity generates a different FK | Both sides use `@JoinColumn` without `mappedBy`. | Designate one owning side holding the FK and one inverse side using `mappedBy`. |
| `mappedBy = "account_id"` fails with an error | `mappedBy` requires the **Java property name**, not the SQL column. | Use `mappedBy = "account"` if the other side has field `account`. |
| FK is null even though `Account.settings` was set | Only the inverse side was updated, forgetting `AccountSettings.account`. | Use a helper updating both sides; the owning side must be set properly. |
| NOT NULL error on FK column | Child lacks a valid parent attached or relationship was not set before flush. | Attach the parent and persist in an appropriate transaction. |
| Using `optional = false` still allows two children for one parent | `optional` does not enforce uniqueness. | Keep the UNIQUE constraint; check concurrent transactions. |
| `@OneToOne(fetch = LAZY)` still issues extra queries | LAZY is only a hint and inverse one-to-one may need a query to check if child exists. | Measure provider behavior, use fetch join/entity graph when needed. |
| N+1 when iterating a list of accounts | Accessing settings for each account triggers separate queries. | Choose an appropriate fetch strategy for the specific query. |
| Deleting account causes FK violation | Settings still reference the account, lacking appropriate cascade/remove handling. | Delete the dependent first or design cascade/orphan removal matching lifecycle. |
| Deleting account deletes another important entity | `CascadeType.REMOVE` or `ALL` configured on a relationship with independent lifecycles. | Only use remove cascade when the child truly depends on the parent. |
| Changing a settings record's account causes unique collision | New account already has settings or swap hits UNIQUE. | Enforce invariants and update ordering within the transaction. |
| Added `@JoinColumn(unique=true)` only, but production DB lacks UNIQUE | Annotations do not replace migrations. | Put the constraint in DDL/migrations and verify the actual schema. |
| New settings exist but aren't persisted when persisting account | No PERSIST cascade from account to settings. | Persist settings separately or add cascade if it fits the aggregate. |
| Lazy access failure when serializing outside persistence context | Relationship not loaded before EntityManager closed. | Fetch needed data in the service and map to a DTO. |
| Confusing unique FK with shared PK | Child has its own `id` yet tries to use `@MapsId`. | Clearly choose either UNIQUE FK + separate PK or shared PK, and map consistently. |
| Optional data using nullable UNIQUE behaves differently across environments | UNIQUE rules for NULL vary across RDBMSs. | Check schema/dialect, consider specific constraints or indexes. |

### 16.1. Why Not Put Both `@OneToOne` and `@ManyToOne` on the Same Field?

Those are two different relationship cardinalities and should not be declared simultaneously to "increase certainty." Determine the model's cardinality, pick one appropriate annotation, and put the corresponding constraint in the database.

### 16.2. Why Isn't `unique=true` Enough to Guarantee Every Account Has Settings?

Unique only controls **non-duplication** among stored values. It does not require a row to exist in the settings table for every account. If the business rule mandates it, design appropriate creation/deletion flows and transactions, potentially with validation/application services.

### 16.3. Which Table Is Better for Placing the FK?

There is no absolute rule. Consider:

- Which object has a lifecycle dependent on the other?
- Which side requires a reference and can use `NOT NULL`?
- What is the common query direction from services/APIs?
- Does an existing schema exist or is legacy compatibility needed?
- Are cascade deletes, link reassignment, or table splitting desired?

With settings dependent on account, placing the FK on `account_settings` is usually natural. If a main entity can reference only one auxiliary object, while the auxiliary object has its own lifecycle and an optional link, the FK can go on the main table. The choice must be reflected consistently in `@JoinColumn` and `mappedBy`.

## 17. End-to-End Hands-On Exercise

### 17.1. Setting Up a Java SE Persistence Unit

Using the `Account` and `AccountSettings` entities from Section 5, a `src/main/resources/META-INF/persistence.xml` file for in-memory H2 could be:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="accountPU"
                      transaction-type="RESOURCE_LOCAL">

        <class>com.example.account.Account</class>
        <class>com.example.account.AccountSettings</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:accountdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

To run this, you need the **Jakarta Persistence API**, **a JPA provider** (such as a compatible Hibernate ORM or EclipseLink), and the **H2 JDBC driver**. The `drop-and-create` setting is for practice only; do not use it on data that needs to be kept.

### 17.2. Saving Account and Settings in One Transaction

```java
package com.example.account;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class OneToOneUniqueFkDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("accountPU");

        try {
            Long accountId = createAccountWithSettings(emf);
            showAccount(emf, accountId);
        } finally {
            emf.close();
        }
    }

    private static Long createAccountWithSettings(
            EntityManagerFactory emf
    ) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Account account = new Account("duy");
                AccountSettings settings =
                        new AccountSettings("vi-VN", "dark");

                // Helper maintains both sides.
                account.attachSettings(settings);

                // Cascade PERSIST to settings.
                em.persist(account);

                // With IDENTITY, the provider may have to INSERT to get the id.
                em.flush();
                Long id = account.getId();

                tx.commit();
                return id;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void showAccount(
            EntityManagerFactory emf,
            Long accountId
    ) {
        EntityManager em = emf.createEntityManager();

        try {
            Account account = em.createQuery(
                """
                SELECT a
                FROM Account a
                LEFT JOIN FETCH a.settings
                WHERE a.id = :id
                """,
                Account.class
            )
            .setParameter("id", accountId)
            .getSingleResult();

            System.out.println(account.getUsername());

            AccountSettings settings = account.getSettings();
            if (settings != null) {
                System.out.println(settings.getLocale());
                System.out.println(settings.getTheme());
                System.out.println(settings.getAccount().getId());
            }
        } finally {
            em.close();
        }
    }
}
```

This exercise uses a Java version supporting **text blocks** (`"""`), such as Java 17. When using an older Java version, replace the JPQL text block with a regular string.

Expected data outcome:

```text
accounts:
  (id=<ID>, username="duy")

account_settings:
  (id=<separate_ID>, account_id=<ID>,
   locale="vi-VN", theme="dark")
```

Here, `AccountSettings.id` is a **different** primary key generated separately by the database; `AccountSettings.account.id` and `account_settings.account_id` both point to `Account.id`. That is the **one-to-one via UNIQUE FK** model.

### 17.3. Verifying Model Properties

You can practice with the following scenarios:

1. Create two different accounts, each with one settings record: both are saved.
2. Create an account without calling `attachSettings`: the account is still saved if business rules allow it.
3. Attempt to save **two different settings referencing the same account**: the database must reject it via the UNIQUE constraint when SQL is actually executed.
4. Attempt to save settings with `account == null`: the `optional = false` model and `NOT NULL` forbid that data.
5. Load an account with `LEFT JOIN FETCH` when it has no settings yet: the account result can still be returned, with `getSettings()` being `null`.
6. Try deleting an account that still has settings with only `PERSIST` cascade: the database may block the delete due to FK; design dependent deletion or appropriate cascade.

These scenarios distinguish **schema constraints**, **JPA metadata**, **persistence context lifecycle**, and **business rules** — four related layers that do not substitute for one another.

## 18. Self-Check Questions

**1. Which column should have UNIQUE in the Account–AccountSettings example?**

`account_settings.account_id`, because it is the foreign key from settings to account. UNIQUE prevents two settings from referencing the same account.

**2. Why is `@OneToOne` on a Java field alone not the final guarantee?**

Because data can be written from multiple transactions, other applications, or direct SQL. A UNIQUE constraint in the database is the consistency layer across the entire table.

**3. Do `@JoinColumn(unique = true)` and `@OneToOne(optional = false)` mean the same thing?**

No. `unique = true` requires uniqueness of the FK value; `optional = false` states that the relationship must have a value according to the entity model.

**4. If `account_id NOT NULL UNIQUE` is present, must every account have settings?**

No. Every settings record must belong to an account, and every account has at most one settings record. An account can still exist without settings.

**5. In a bidirectional mapping, what does `mappedBy = "account"` point to?**

It points to the **Java property name `account` in `AccountSettings`**, which is the owning side with `@JoinColumn`. It does not point to the SQL column `account_id`.

**6. Why is a helper like `Account.attachSettings()` needed?**

The helper assigns both `Account.settings` and `AccountSettings.account`, keeping both sides of the object graph consistent. The owning side determines the FK written.

**7. Does `FetchType.LAZY` guarantee the provider will not query settings when loading Account?**

No. With `@OneToOne`, LAZY is a hint; the inverse side may need a query to determine whether a child exists. The result depends on the provider and enhancement configuration.

**8. Does `CascadeType.PERSIST` automatically delete settings when deleting an account?**

No. PERSIST applies only to the persist operation. Deletion needs to be designed separately via explicit remove, `CascadeType.REMOVE`, or an appropriate related mechanism.

**9. How does a UNIQUE FK differ from a shared primary key?**

With a UNIQUE FK, settings have their own PK `id` and the `account_id` column is a UNIQUE FK. With a shared primary key, `account_id` is both the FK and the PK of settings, typically mapped with `@MapsId`.

**10. What happens if two transactions both see an account without settings and both INSERT?**

Both can start the operation, but the UNIQUE constraint prevents two rows with the same `account_id` from coexisting when committing/completing the write. The application must handle uniqueness errors per business rules.

## 19. Key Takeaways

To map a **one-to-one relationship with a unique foreign key** in JPA, you must understand three layers together:

1. **Relational schema:** one table holds the FK to the other table and has **UNIQUE** on the FK; combine with `NOT NULL` when the link is mandatory on the FK-holding side.
2. **JPA mapping:** the owning side declares `@OneToOne + @JoinColumn(name = "...", unique = true)`; if bidirectional, the inverse side declares `@OneToOne(mappedBy = "owningPropertyName")`.
3. **Business lifecycle:** synchronize both Java references, choose appropriate cascades, scope transactions properly, control queries/fetching, and protect concurrent writes with database constraints.

Core pattern:

```java
// Owning side; this table holds the UNIQUE FK.
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;

// Inverse side, on the Account entity:
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountSettings settings;
```

**`@OneToOne` describes the object model's cardinality; UNIQUE on the FK enforces that cardinality in relational data.** When both mechanisms are combined properly, the application can read and write both entities consistently through JPA while letting the database maintain constraints across all transactions.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `@OneToOne`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/onetoone)
- [Jakarta Persistence API — `@JoinColumn`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/joincolumn)
- [Jakarta Persistence API — `@Table`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/table)
