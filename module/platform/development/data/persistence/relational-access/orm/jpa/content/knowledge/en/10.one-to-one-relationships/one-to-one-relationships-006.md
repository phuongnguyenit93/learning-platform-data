# Evaluating One-to-One Loading Behavior by Standard and Provider in JPA

In the **Jakarta Persistence API (JPA)**, a one-to-one relationship (`@OneToOne`) represents an entity associating with at most one other entity, and in the reverse direction also associating with at most one entity. Common examples include account–profile, user–preferences, order–invoice, or employee–access badge.

When writing mappings, a very practical question is: **When loading the main entity, does JPA immediately load the linked entity as well?** The answer depends on three factors:

1. **The JPA specification contract**, especially `FetchType.EAGER` and `FetchType.LAZY`.
2. **The relationship mapping structure**, such as the foreign-key owning side, the `mappedBy` side, nullable foreign key, or shared primary key.
3. **Persistence provider capabilities and configuration**, such as Hibernate or EclipseLink: proxies, bytecode enhancement, generated SQL, batching strategies, and caching.

This article explains how to distinguish these factors, accurately interpret loading behavior, measure SQL query counts, and proactively choose `JOIN FETCH`, entity graphs, or projections when query control is needed. Do not look at a `fetch = LAZY` annotation alone and conclude the application is guaranteed to save queries.

## 1. Illustrative Model: Account and AccountProfile

Suppose each account has **at most one** extended profile. An account may not have created a profile yet.

```text
                       account
                  +------------------+
                  | id (PK)          |
                  | username         |
                  +------------------+
                           ^
                           |
                           | account_profile.account_id
                           | (FK, UNIQUE)
                           |
                  +-----------------------+
                  | account_profile       |
                  +-----------------------+
                  | id (PK)               |
                  | account_id (FK, UQ)   |
                  | display_name          |
                  | biography             |
                  +-----------------------+
```

An illustrative SQL schema:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE account_profile (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    biography VARCHAR(5000),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES account(id)
);
```

This DDL is illustrative; auto-generated key syntax and specific SQL types depend on the database. The `UNIQUE` constraint on `account_id` ensures **no two profiles reference the same account**. `NOT NULL` on `account_profile` ensures every profile references an account. However, it **does not guarantee every account has a profile**; ensuring that requires appropriate business rules and/or database design.

In Java, the relationship can be navigated from both sides:

```text
Account
    profile -------------------------> AccountProfile
           <-------------------------
                         account

Account.profile  = inverse side
Profile.account  = owning side, holds account_id FK
```

Identifying the owning side matters because the provider may or may not already know the **ID of the linked object** at the time one side of the relationship is loaded. That exact difference frequently affects one-to-one lazy loading capability.

## 2. Bidirectional Mapping Using `@OneToOne`

### 2.1. Account Entity: Inverse Side

```java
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
@Table(name = "account")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 100)
    private String username;

    @OneToOne(
        mappedBy = "account",
        fetch = FetchType.LAZY
    )
    private AccountProfile profile;

    protected Account() {
    }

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

    public AccountProfile getProfile() {
        return profile;
    }

    public void attachProfile(AccountProfile newProfile) {
        if (newProfile == null) {
            throw new IllegalArgumentException("Profile cannot be null");
        }
        if (this.profile != null && this.profile != newProfile) {
            throw new IllegalStateException(
                "Account already has a profile"
            );
        }

        this.profile = newProfile;
        newProfile.attachTo(this);
    }
}
```

From the `Account` side:

- `@OneToOne` declares a one-to-one link.
- `mappedBy = "account"` points to the **Java property name `account`** in `AccountProfile`, not the `account_id` column name.
- `Account.profile` is the **inverse/non-owning** side.
- `fetch = FetchType.LAZY` **requests deferred loading**; in JPA this is a hint, not a performance guarantee.
- There is no `@JoinColumn` on `Account.profile` because the FK is managed by `AccountProfile.account`.

The `attachProfile` method is an example of synchronizing both sides when creating the link. In a real application, add replacement/unlinking methods if the business allows them, with clear rules regarding the old profile's lifecycle.

### 2.2. AccountProfile Entity: Owning Side

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "account_profile")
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

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Column(name = "biography", length = 5000)
    private String biography;

    protected AccountProfile() {
    }

    public AccountProfile(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Display name is blank");
        }
        this.displayName = displayName;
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

    void attachTo(Account account) {
        this.account = account;
    }
}
```

From the `AccountProfile` side:

- `@JoinColumn(name = "account_id")` identifies the FK column in the `account_profile` table.
- `@OneToOne` on `account` is the **owning side**, since this entity manages the FK.
- `optional = false` declares that every profile must have an account.
- `nullable = false` expresses the non-null constraint of the FK column in the schema.
- `unique = true` expresses uniqueness of the FK, helping ensure one-to-one cardinality.
- `fetch = LAZY` indicates the preference not to load the `Account` entity immediately when querying `AccountProfile`.

With field access as in the example, JPA manages the fields directly. Business code should still use intentional methods to synchronize both `Account.profile` and `AccountProfile.account`.

### 2.3. Reading the Reverse vs. Forward Relationship

Two operations that look symmetric:

```java
Account account =
    entityManager.find(Account.class, 42L);

AccountProfile profile =
    entityManager.find(AccountProfile.class, 100L);
```

Yet **the lazy loading behavior of `account.getProfile()` can differ from `profile.getAccount()`**, because the FK is stored on only one side.

We will analyze why after clarifying the JPA contract.

## 3. What Does the JPA Standard Specify for EAGER and LAZY?

### 3.1. `@OneToOne` Defaults to EAGER

In JPA, the `fetch` attribute of `@OneToOne` defaults to:

```java
@OneToOne(fetch = FetchType.EAGER)
private AccountProfile profile;
```

Writing:

```java
@OneToOne
private AccountProfile profile;
```

is equivalent to using **the default EAGER** fetch requirement for loading the relationship.

Therefore, if an entity has multiple one-to-one relationships annotated merely with `@OneToOne`, loading the main entity can pull in multiple linked entities even when business logic does not use them yet.

### 3.2. EAGER Is a Fetch Requirement, Not a JOIN Requirement

According to JPA semantics:

- **`FetchType.EAGER`:** the provider must load the related data eagerly per the mapping's fetch contract.
- **`FetchType.LAZY`:** the provider *is permitted* to defer fetching the data until needed, though not required to do so.

A common misconception:

> "`EAGER` means there is always exactly one SQL query using `JOIN`."

Incorrect. A provider can fulfill an EAGER requirement via:

```sql
-- Option A: one SQL JOIN query.
SELECT a.id, a.username,
       p.id AS profile_id, p.display_name
FROM account a
LEFT JOIN account_profile p
       ON p.account_id = a.id
WHERE a.id = ?;
```

Or:

```sql
-- Option B: multiple SQL queries.
SELECT a.id, a.username
FROM account a
WHERE a.id = ?;

SELECT p.id, p.account_id, p.display_name
FROM account_profile p
WHERE p.account_id = ?;
```

Both approaches can satisfy EAGER data requirements. Statement count and whether JOIN or secondary SELECT is used are **provider strategy details** and depend on the type of query executed.

### 3.3. LAZY Is Only a Hint

When writing:

```java
@OneToOne(fetch = FetchType.LAZY)
private AccountProfile profile;
```

the application tells JPA: "I want to load this relationship only when it is accessed, if the provider's mechanisms permit."

However, the standard **does not guarantee** that:

- Zero relationship-related SQL runs when loading the parent entity.
- No secondary SELECT runs to check whether the linked object exists.
- Calling `getProfile()` will always succeed after the persistence context closes.
- Every provider executes the same number of queries.
- One provider version implements LAZY identically to another version.

Consequently, **a LAZY annotation alone is not proof that a relationship is lazy-loaded**. You must observe actual SQL in your project's configuration.

### 3.4. Table of JPA Contract vs. What Must Be Verified

| Configuration | What the Standard Expresses | What Must Be Measured/Checked in the Provider |
|---|---|---|
| `@OneToOne` without `fetch` | Default EAGER | JOIN or separate SELECTs? |
| `@OneToOne(fetch = EAGER)` | Eager load requirement | How many statements, how many columns? |
| `@OneToOne(fetch = LAZY)` | Deferral hint | Does the provider honor LAZY? |
| EAGER on inverse side | Still EAGER per mapping | Are there existence-check SELECTs? |
| LAZY on owning side | Deferral hint from entity holding FK | Proxies/enhancement present, or loaded eagerly? |
| LAZY on inverse side | Deferral hint from entity without FK | Can the provider tell null/non-null without a SELECT? |
| `optional = false` | Association must exist per model | Does it optimize queries? Does DB guarantee existence? |
| `@MapsId` | Identity derived from association | Does provider leverage shared ID for lazy loading? |

The behaviors on the right **cannot be deduced merely by reading an annotation**.

## 4. Why Do the Owning Side and `mappedBy` Side Load Differently?

### 4.1. The Owning Side Has the Foreign Key in the Row Just Read

Consider:

```text
account_profile
+-----+------------+---------------+
| id  | account_id | display_name  |
+-----+------------+---------------+
| 100 | 42         | "An Nguyễn"  |
+-----+------------+---------------+
```

When the provider reads this row, it already knows:

```text
AccountProfile.id = 100
AccountProfile.account_id = 42
```

Therefore, if configuration and provider allow, it **can** create a deferred proxy/reference for `Account(id = 42)` without immediately querying the full `account` row.

A possible flow:

```text
find(AccountProfile, 100)
        |
        v
SELECT ... FROM account_profile WHERE id = 100
        |
        v
Profile managed, knows account_id = 42
        |
        v
profile.getAccount() -> reference to Account(42)
        |
        | When unloaded Account data is accessed
        v
SELECT ... FROM account WHERE id = 42
```

This is a relatively favorable execution path for **owning-side to-one lazy loading**. Even so, the provider may have to load eagerly due to lack of suitable proxies, enhancement settings, or other fetch rules.

### 4.2. The Inverse Side Has No FK in Its Row

When the provider reads:

```text
account
+----+-----------+
| id | username  |
+----+-----------+
| 42 | "an42"    |
+----+-----------+
```

from this row alone, it **does not know**:

- Does any `AccountProfile` reference `Account(42)`?
- If so, what is `AccountProfile.id`?

Because the FK sits in the `account_profile` table, the provider may have to run an SQL query to check:

```sql
SELECT p.id, p.account_id
FROM account_profile p
WHERE p.account_id = 42;
```

If a result is found, the provider can initialize an appropriate reference or load the profile. If not found, `Account.profile` must reflect `null` per optional association semantics.

This is the **existence check problem** of the inverse side.

A common scenario:

```text
find(Account, 42)
       |
       v
SELECT ... FROM account WHERE id = 42
       |
       v
Provider needs to know if profile exists?
       |
       +-----> SELECT ... FROM account_profile WHERE account_id = 42
       |
       v
Account.profile may be = null or reference the profile
```

Even before code calls `account.getProfile()`, the check SELECT may already have happened. This explains why **LAZY on the `mappedBy` side is often harder to optimize than on the FK owner side**, especially in a separate-ID unique FK structure.

### 4.3. Does `optional = false` Eliminate the Check Query?

For example:

```java
@OneToOne(
    mappedBy = "account",
    fetch = FetchType.LAZY,
    optional = false
)
private AccountProfile profile;
```

`optional = false` states that **the association is required to be present**. Some providers or configurations can exploit this information to skip part of null checking, use a proxy, or optimize fetch strategy.

However, distinguish carefully:

1. `optional = false` is **mapping/model contract metadata**.
2. In the schema with FK on `account_profile`, the FK and `NOT NULL` there only guarantee **every profile has an account**.
3. They **do not guarantee every account has a profile**.
4. If an `Account` without a profile exists in reality, declaring `optional = false` on the inverse side no longer reflects real data.
5. Providers may or may not leverage this declaration; there is no JPA guarantee of single-query execution or zero extra SELECTs.

Therefore, **do not flip `optional` to false solely to "make lazy faster" when the relationship is genuinely optional**. That trades domain accuracy for an unguaranteed optimization.

### 4.4. Can Proxies Fix This?

A proxy typically needs an identity to represent the linked entity. The owner side knows the FK and thus has a candidate ID for the target entity. The inverse side with a unique FK in the target table does not immediately know the profile's primary key, making proxy creation harder.

Providers may use:

- An existence-check query that also retrieves the ID.
- Bytecode enhancement to intercept access at the attribute level.
- Lazy interception on entities.
- Specialized strategies for shared primary keys.
- Combinations of caching, joins, or batch fetching.

These mechanisms depend on provider/version/configuration. Do not treat the presence of a proxy in one isolated test as proof for all one-to-one mappings.

## 5. Hibernate, EclipseLink, and Portability Limits

### 5.1. Hibernate: Proxies and Bytecode Enhancement

Hibernate can support lazy loading via **proxies** or **bytecode enhancement**. The two mechanisms play different roles:

- **Proxy:** a stand-in object for the linked entity that can be fully initialized when its data is accessed.
- **Bytecode enhancement:** the provider adds access tracking/interception by enhancing entity class bytecode, enabling certain forms of lazy attribute loading that traditional proxies struggle with.

With `@OneToOne`, especially on the inverse side, behavior depends heavily on:

- Hibernate version.
- How entities are instantiated or bytecode-enhanced.
- Relationship direction and whether IDs are shared.
- `optional`, FK nullability, and data integrity.
- Query-level fetch plans.
- Whether the target entity is already in the persistence context or cache.
- Whether a proxy can be generated for the target class.

Some Hibernate versions and setups historically required enhancement settings or specific annotations to achieve better lazy loading for inverse one-to-ones. Do not blindly copy a trick from another version without verifying against your project's current Hibernate version.

**Practical conclusion:** If using Hibernate, confirm bytecode enhancement settings and inspect SQL when loading **both the owner side and the inverse side**. Looking at `fetch = LAZY` alone is not enough.

### 5.2. EclipseLink: Weaving and Indirection

EclipseLink has **weaving** and **indirection** mechanisms to support deferred/lazy loading. How well one-to-one behaves can depend on:

- Whether weaving is enabled at build time or runtime.
- Classloading/container compatibility.
- Specific mappings and indirection options.
- Whether the association can be resolved when loading the main entity.

As with Hibernate, **do not assume every inverse side is lazy or every default emits the same SQL count**. Verify via SQL logging and the exact EclipseLink configuration in use.

### 5.3. Why Shouldn't Documentation Say "Hibernate Always..."?

For instance, claiming:

> "Hibernate will always load `@OneToOne(mappedBy = ...)` using a separate SELECT."

is overgeneralizing. Enhancement configuration, shared primary keys, Hibernate version, entity graphs, JOIN FETCH, caching, and persistence context state can change the outcome.

A more accurate statement is: **"For many inverse one-to-one mappings using a unique FK in the child table, the provider may have to check existence with a separate SELECT; to be sure, measure in your exact configuration."**

This exact distinction is central when **evaluating by standard and provider**.

## 6. Three Ways to Store One-to-One Relationships and Their Loading Impact

A one-to-one can be mapped across several relational structures. Using the same `@OneToOne` annotation yields different opportunities to defer loading.

### 6.1. Pattern A: Unique FK in the Auxiliary Table

Our running schema:

```text
account(id)
account_profile(id, account_id UNIQUE FK)
```

Advantages:

- Both entities have independent IDs.
- Account can be created first, profile later.
- Account is allowed to exist without a profile.

Points to evaluate:

- From profile to account, the FK is already inside the profile row.
- From account to profile, the provider must determine whether a profile exists and what its ID is.
- Inverse LAZY may trigger a check SELECT or eager loading.

### 6.2. Pattern B: Shared Primary Key with `@MapsId`

Profile can be designed so **its ID equals the account's ID**:

```text
account
+--------------------+
| id (PK)            |
+--------------------+
         ^
         |
         | same value
         |
account_profile
+--------------------+
| id (PK, FK)        |
+--------------------+
```

One mapping approach:

```java
@Entity
@Table(name = "account")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String username;

    @OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
    private AccountProfile profile;

    protected Account() {
    }
}
```

```java
@Entity
@Table(name = "account_profile")
public class AccountProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "id")
    private Account account;

    private String displayName;

    protected AccountProfile() {
    }
}
```

`@MapsId` declares that `AccountProfile`'s primary key comes from the `account` association. This structure typically fits profiles whose lifecycle is tightly bound to the account.

**Impact on LAZY:** When loading `Account(id = 42)`, the provider knows that if a matching profile exists, its ID is also 42. That can simplify creating a reference to the linked entity. However, **if profile is optional**, the provider still needs to handle the case where no profile row exists. Knowing a **potential ID** is not the same as knowing **the row definitely exists**.

Thus, shared primary key **can be more favorable for certain lazy strategies**, yet it is not a portable guarantee of zero extra SELECTs. Test both with and without a profile.

### 6.3. Pattern C: FK in the Account Table

Conversely, the FK can be placed in the account table:

```text
account(id, profile_id UNIQUE FK)
account_profile(id)
```

Example:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "profile_id", unique = true)
    private AccountProfile profile;

    protected Account() {
    }
}
```

Here `Account.profile` is the owning side. As soon as account is loaded, the provider can read `profile_id` from the same row to know the target ID or `null`. This favors proxies or avoiding extra queries when the profile does not exist.

However, flipping the FK direction is a **schema and business design decision**, not just a "speedup trick." On a database with existing data, changing FK direction requires migrations, data backfill, unique constraints, null handling, and updating all mappings.

### 6.4. Comparison Table of the Three Structures

| Structure | Does Account Immediately Know Target ID? | Lazy Loading Caveats |
|---|---|---|
| Unique FK on `account_profile.account_id`, independent profile ID | Usually **no** | Inverse side may need a SELECT to check existence/ID |
| Shared PK, `account_profile.id = account.id` | Knows **potential ID** | Still must handle case where profile does not exist |
| FK `account.profile_id` on Account | **Yes** if FK is non-null; knows null if FK is null | Easier to form proxy/skip query in some providers |
| One-to-one join table | Uncertain; must look up row in join table | May need join/SELECT depending on mapping |

This analyzes what information is available to the provider; **it is not a guarantee table of SQL statement counts**.

## 7. Reading SQL to Know How a Relationship Is Being Loaded

### 7.1. Single SQL Query Case

A query finding an account might emit:

```sql
SELECT
    a.id,
    a.username,
    p.id AS profile_id,
    p.account_id,
    p.display_name
FROM account a
LEFT JOIN account_profile p
    ON p.account_id = a.id
WHERE a.id = ?;
```

This query returns both account and profile in one result set. For an optional profile, `LEFT JOIN` keeps the account even when no profile exists.

This can happen when:

- The association is EAGER and the provider chooses a join.
- The query uses an explicit `LEFT JOIN FETCH`.
- An entity graph/fetch plan leads the provider to choose a join.
- The provider uses its own eager strategy.

### 7.2. Two SQL Queries Case

```sql
SELECT a.id, a.username
FROM account a
WHERE a.id = ?;

SELECT p.id, p.account_id, p.display_name
FROM account_profile p
WHERE p.account_id = ?;
```

The second statement could be:

- Completing an EAGER association.
- An existence check on the inverse side.
- Lazy loading when code accesses `getProfile()`.
- Another query executed by a fetch plan/provider.

**Merely seeing a second SELECT is not enough to conclude lazy loading worked or failed.** You need to know whether it ran **before or after the application accessed the association**, and what state the entity/persistence context is in.

### 7.3. Zero SELECTs for Profile Case

```sql
SELECT a.id, a.username
FROM account a
WHERE a.id = ?;
```

If the application never touches profile and no subsequent query runs, that indicates the provider may be deferring the needed load. To confirm:

1. Open a fresh persistence context.
2. Verify profile is not already in cache/context.
3. Access `getProfile()` and profile properties.
4. Observe when SQL appears.
5. Repeat with both an account that has a profile and an account without a profile.

With a reference/proxy, **calling the getter for the reference** sometimes emits no SQL; accessing an unloaded property of the target entity is what initializes the proxy. Design test access points clearly enough to distinguish these.

## 8. N+1 with One-to-One Relationships

### 8.1. N+1 Does Not Happen Only with Collections

Suppose we need to display 100 accounts:

```java
List<Account> accounts =
    entityManager.createQuery(
        "select a from Account a order by a.id",
        Account.class
    ).getResultList();

for (Account account : accounts) {
    System.out.println(account.getUsername());
}
```

With certain inverse one-to-one loading configurations, the provider may emit:

```text
1 SELECT fetching 100 Accounts
+ 100 SELECTs finding/loading AccountProfile by account_id
= roughly 101 SELECTs
```

Even when the loop **only reads username**, needing to check profile existence or fulfill EAGER fetching can trigger extra queries, depending on mapping/provider. If LAZY is genuinely honored and nobody accesses profile, the result can be just one query.

Do not treat 101 as a fixed rule. Caching, join fetching, batch loading, shared keys, enhancement, and different providers can alter the SQL count.

### 8.2. Why Does Query Count Matter?

A query that runs fast in development may perform poorly when facing:

- 1,000 accounts instead of 10.
- Network latency between application server and database.
- Many concurrent users.
- Profiles with LOB fields or additional relationships.
- Connection pool and transaction pressure.
- Query timeouts or database CPU load.

Hypothetical example, not a measured benchmark:

```text
Average network latency per round trip: 4 ms

1 SELECT + 100 extra SELECTs
≈ 101 round trips * 4 ms
≈ 404 ms just in network latency (excluding SQL execution)

1 SELECT with an appropriate JOIN
≈ 1 round trip * 4 ms
≈ 4 ms for round trip
```

This only illustrates the impact of round trips; joins can also consume CPU and I/O, produce wide result sets, or receive suboptimal plans from the optimizer in some cases. Therefore, **reducing SELECT count is often beneficial, yet actual runtime and data volume must still be measured**.

### 8.3. EAGER Does Not Protect Against N+1

When EAGER is satisfied using separate SELECTs after the root query, every entity can trigger an additional query for its linked object. Thus:

> **EAGER means data must be loaded, not a guarantee against N+1.**

To request a query fetch both entities in a specific way, a more explicit **query fetch plan** is generally needed.

## 9. Proactively Loading with JPQL JOIN FETCH

### 9.1. Loading Both Account and Profile When Truly Needed

For example, an account detail screen always displays the profile:

```java
List<Account> accounts = entityManager.createQuery(
    """
    select a
    from Account a
    left join fetch a.profile
    where a.id in :ids
    """,
    Account.class
)
.setParameter("ids", List.of(42L, 43L, 44L))
.getResultList();
```

`LEFT JOIN FETCH` instructs JPA to load the `a.profile` association along with the query result. It makes sense when some accounts might not have a profile yet.

Distinguish carefully:

- `LEFT JOIN FETCH`: preserves accounts without profiles.
- `JOIN FETCH` or `INNER JOIN FETCH`: keeps only accounts that have profiles matching the join condition.
- Plain `JOIN` without `FETCH`: allows joining to filter/select data, **without implicitly** requiring initialization of the association on returned entities.

Dangerous example when profile is optional:

```java
// Accounts without a profile will be excluded from results.
select a
from Account a
join fetch a.profile
```

If the business requirement is "list all accounts, including accounts without profiles," you must use `left join fetch` or another approach that preserves root rows.

### 9.2. Why Is JOIN FETCH Effective for One-to-One?

With a true one-to-one in the DB, each account links to at most one profile. A `LEFT JOIN` does not multiply account rows like a one-to-many collection fetch join does, making one-to-one fetch joins easier to control in terms of row count.

Still, note:

- The database must enforce uniqueness properly; bad data can produce unexpected results.
- Fetch-joining many different relationships widens columns, increasing data transferred.
- A query with many joins can yield an expensive execution plan.
- If only a few simple columns are needed, a **DTO projection** can outperform hydrating two entities.
- Do not make fetch join the default for every use case solely to avoid N+1.

### 9.3. Entity Queries and Returned Lists

An example of a paginated list query:

```java
List<Account> page = entityManager.createQuery(
    """
    select a
    from Account a
    left join fetch a.profile
    order by a.id
    """,
    Account.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

With one-to-one relationships, there is normally no massive row multiplication from collection fetching as in one-to-many. Nevertheless, consider other fetched associations and actual SQL; do not assume every `JOIN FETCH` query paginates efficiently. If a collection fetch join is added, the provider may need special pagination handling or emit warnings.

### 9.4. If Profile Is Not Needed, Do Not Fetch Profile

When a listing page only displays usernames:

```java
select a
from Account a
order by a.username
```

To optimize, ensure relationships are not loaded eagerly when unneeded. Consider lazy mappings, appropriate entity graphs, or **returning a DTO containing only needed columns**. Proactively fetching profile on every list query runs counter to reducing I/O when the screen does not use that data.

## 10. Entity Graphs: Specifying a Fetch Plan per Use Case

JPA provides **entity graphs** to express association loading needs without altering the global mapping.

### 10.1. Declaring a Named Graph

```java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedAttributeNode;
import jakarta.persistence.NamedEntityGraph;

@Entity
@NamedEntityGraph(
    name = "Account.withProfile",
    attributeNodes = @NamedAttributeNode("profile")
)
public class Account {
    // id, username, @OneToOne(mappedBy="account") profile...
}
```

In a query needing profile:

```java
var graph = entityManager
    .getEntityGraph("Account.withProfile");

List<Account> accounts = entityManager.createQuery(
    "select a from Account a where a.id in :ids",
    Account.class
)
.setParameter("ids", List.of(42L, 43L))
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

The graph expresses the request to load `profile` for this query. However, it **does not guarantee** the provider uses a single SQL query with `JOIN`. The provider chooses a loading mechanism compliant with the fetch graph and its internal strategies.

### 10.2. Distinguishing Fetch Graph and Load Graph

Two commonly used hints:

| Hint | General Semantics |
|---|---|
| `jakarta.persistence.fetchgraph` | Attributes in the graph are treated as requiring eager fetch; other attributes follow fetchgraph lazy semantics, with the caveat that the provider may fetch extra state |
| `jakarta.persistence.loadgraph` | Attributes in the graph are fetched eagerly; attributes not in the graph retain the mapping's fetch policy |

With `loadgraph`, a `@OneToOne` declared EAGER and omitted from the graph can still be loaded per the default mapping. With `fetchgraph`, the intent may be not to fetch off-graph associations immediately, yet **this must not be taken as a minimum-SQL guarantee across every provider**.

Use graphs when multiple use cases require different sets of associations, when separating fetch strategy from entity mappings, and when explicit query-level fetch plan changes are needed.

### 10.3. Fetch Graphs Do Not Fix Relationship Design Bugs

If the JPA mapping has the FK on the wrong side, lacks `mappedBy`, lacks a unique constraint, or has inconsistent bidirectional links, an entity graph cannot fix it. It only adjusts the **loading** strategy of an already mapped model.

## 11. DTO Projections When Only a Few Columns Are Needed

A report screen might only need:

- Account ID.
- Username.
- Display name from profile, if present.

There is no need to instantiate managed `Account` and `AccountProfile` entities just to return three fields.

### 11.1. Record DTO

```java
package com.example.api;

public record AccountSummary(
    Long id,
    String username,
    String displayName
) { }
```

### 11.2. Constructor Projection

```java
List<AccountSummary> summaries =
    entityManager.createQuery(
        """
        select new com.example.api.AccountSummary(
            a.id,
            a.username,
            p.displayName
        )
        from Account a
        left join a.profile p
        order by a.id
        """,
        AccountSummary.class
    ).getResultList();
```

`LEFT JOIN` preserves accounts without a profile; `displayName` can be `null` for those accounts.

Key differences:

- The query selects **only needed data**, without requiring hydration of entire entities.
- `AccountSummary` is a Java DTO, not managed as a JPA entity.
- Modifying DTO fields does not trigger dirty checking or SQL updates.
- The query avoids pulling large biographies or other associations when they are not selected.

This is often the clearest choice for listing APIs, reports, or views needing only a handful of columns.

**Distinguishing `JOIN` and `JOIN FETCH`:** Constructor projection uses `left join a.profile p` to reference profile fields; it **does not need** `fetch` because the returned result is a DTO, not an entity graph with initialized associations.

## 12. Properly Testing Data Loading in a Project

To evaluate `@OneToOne` under your provider, you need a test capable of distinguishing **SQL emitted when loading the entity** from **SQL emitted only when accessing the association**.

### 12.1. Prepare Two Data Scenarios

Create at minimum:

```text
Account #1: has an AccountProfile
Account #2: has no AccountProfile
```

In a separate-ID unique FK mapping, both scenarios are critical because the inverse side must handle both an existing link and `null`.

If the mapping declares `optional = false` on both sides, data must actually follow that rule; do not fabricate invalid data just to benchmark performance.

### 12.2. Place Observation Checkpoints

Conceptual test flow:

```java
Account account = entityManager.find(Account.class, accountId);

// Checkpoint A: inspect SQL statements executed up to here.

// If the provider supports proxy/attribute laziness:
AccountProfile profile = account.getProfile();

// Checkpoint B: inspect after obtaining the reference.
if (profile != null) {
    String displayName = profile.getDisplayName();
}

// Checkpoint C: inspect after reading profile data.
```

At each checkpoint, record the **count and type of SQL queries**. Distinguish:

- `getProfile()` returned a proxy without loading the row yet.
- `getProfile()` itself triggered a SELECT to verify existence.
- `getDisplayName()` triggered loading the profile's contents.
- The provider already loaded the profile during `find()`.
- No SQL ran because the entity was already in the first-level cache.

### 12.3. Create a Fresh Persistence Context to Avoid Masked Results

If `AccountProfile` or `Account` was previously loaded into the same persistence context, JPA can reuse the already managed entity. Then the measurement could show 0 extra queries not because fetching is optimized, but because the data was already cached.

In tests, use a fresh `EntityManager` per scenario or clear state appropriately. If second-level caching is enabled, control the cache so measurements reflect the intended target.

You do not always want caching disabled in production; the goal here is **measuring a known state**, rather than drawing conclusions from cache hits.

### 12.4. Do Not Measure After Transaction/Context Close When Observing Lazy Loading

If an entity is detached or the persistence context closes before a LAZY association is accessed, the provider may fail to load the data and throw an exception (such as provider-specific lazy initialization exceptions).

That does not prove the mapping is wrong. It proves **the data needing lazy loading no longer has an active persistence context**.

Measure access inside an active transaction/persistence context, and verify DTOs are constructed before returning from the API.

### 12.5. Inspect Provider Query Logs

With Hibernate, common techniques include:

- Enabling SQL logging, e.g., the `org.hibernate.SQL` category.
- Enabling bind parameter logging matching your Hibernate version.
- Enabling Hibernate statistics if counting prepared statements.
- Using `StatementInspector` or datasource-proxy/P6Spy if supported by the project.
- Tracing a specific request and its corresponding transaction.

Indicative Hibernate configuration example:

```properties
hibernate.generate_statistics=true
```

Counting statements via Hibernate API (not part of standard JPA):

```java
org.hibernate.SessionFactory sessionFactory =
    entityManagerFactory.unwrap(
        org.hibernate.SessionFactory.class
    );

var stats = sessionFactory.getStatistics();
long before = stats.getPrepareStatementCount();

// Perform the JPA operation being observed.

long after = stats.getPrepareStatementCount();
long preparedStatements = after - before;
```

This snippet depends on Hibernate. If the application handles multiple concurrent requests, global statistics can include SQL from other requests. For accurate testing, isolate the workload or observe SQL per transaction/request.

Do not equate **prepared statement count** with execution time, network round trips, or rows returned. Additional metrics are needed for a complete evaluation.

### 12.6. EclipseLink and Other Providers

With EclipseLink, use version-appropriate logging/query monitoring and statistics, paying attention to whether weaving is truly active. Do not use Hibernate-specific APIs to infer EclipseLink behavior.

A meaningful comparison record should note:

```text
Provider:
Provider version:
JPA/Jakarta Persistence version:
Database + driver:
Enhancement/weaving:
Mapping (owner/inverse/shared PK):
optional:
FetchType:
Query (find/JPQL/fetch join/entity graph):
Cache state:
SELECTs before access:
SELECTs after access:
Data with/without profile:
```

Without these details, two seemingly contradictory results can both be valid in two different environments.

## 13. Using `PersistenceUnitUtil.isLoaded` to Observe Load State

Jakarta Persistence offers an API to check loading state:

```java
var persistenceUtil =
    entityManager.getEntityManagerFactory()
                 .getPersistenceUnitUtil();

Account account = entityManager.find(Account.class, accountId);

boolean profileLoaded =
    persistenceUtil.isLoaded(account, "profile");
```

This API lets you ask the provider whether the `profile` attribute is considered loaded. It can be used to observe state before and after accessing the association.

Keep in mind:

- The result reflects load state from JPA/provider's perspective, not **SQL query count**.
- A proxied association may distinguish "having a reference" from "target state initialized," depending on provider.
- An entity may already be loaded via join, secondary select, or cache.
- Do not rely on `isLoaded` alone to judge performance.

Combine **load state + SQL logs + actual data access**.

## 14. When Are Batch Loading or Provider-Specific Tuning Needed?

For screens with hundreds of entities whose associations are loaded individually, some providers support **batch fetching** to group multiple association loads into fewer queries.

In Hibernate, mechanisms include:

- Provider-configured batch fetching.
- `@BatchSize`, a Hibernate-specific annotation.
- Default batch fetch size settings.
- Bytecode enhancement for lazy attributes.
- Fetch profiles or other Hibernate fetch plan utilities.

However:

1. Not all of these **belong to standard JPA**.
2. Not every one-to-one mapping, especially the inverse side, benefits equally from batching.
3. Overly large batch sizes can produce bulky `IN` queries or waste resources.
4. Providers can change implementation details across versions.
5. Batch fetching helps mitigate N+1, yet is not necessarily better than a use-case-appropriate projection or fetch join.

If the application primarily reads metadata lists, DTO projections usually solve the problem more cleanly than tuning lazy loading per association with provider-specific options.

## 15. Relationship Consistency and Its Effect on Loading

### 15.1. Owning Side and Inverse Side Affect Link Writes

In the example:

```java
// Owning side.
profile.attachTo(account);

// Inverse side.
account.attachProfile(profile);
```

If you only update `account.profile` and forget `profile.account`, JPA may not write the FK as intended, because `profile.account` manages the SQL link.

That is a **relationship update issue**, distinct from a **fetch plan issue**. Do not conflate the two causes when debugging.

### 15.2. Cascade Does Not Determine Fetch Type

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    fetch = FetchType.LAZY
)
private AccountProfile profile;
```

- `cascade = ALL` governs propagation of lifecycle operations like persist/merge/remove.
- `fetch = LAZY` expresses deferred loading preference.
- `mappedBy` marks the inverse side.

These three attributes are **independent in purpose**. Cascade ALL does not make the inverse side the owner, nor does it automatically turn LAZY into EAGER.

### 15.3. Orphan Removal Does Not Determine Fetch

```java
@OneToOne(
    mappedBy = "account",
    orphanRemoval = true
)
private AccountProfile profile;
```

`orphanRemoval` expresses the rule for deleting the child entity when detached from a lifecycle-owning relationship, per mapping and transaction. It **does not guarantee** the profile is loaded lazily or eagerly.

### 15.4. `optional` and Nullability Must Reflect Real Data

```java
@OneToOne(optional = false)
@JoinColumn(nullable = false)
private Account account;
```

On the owner `AccountProfile.account`, a non-nullable FK can be enforced by the schema. On the inverse `Account.profile`, however, there is no corresponding FK column in `account` to automatically enforce that every account has a profile. This affects both how the provider checks the association and how business invariants are designed.

## 16. Do Not Push Lazy Loading Problems to the API Serializer

An endpoint returning an entity directly:

```java
return entityManager.find(Account.class, id);
```

can cause issues:

- The serializer accesses `getProfile()` and unexpectedly triggers SQL.
- If the context is closed and the association is still lazy, a lazy initialization error can occur.
- Bidirectional `Account.profile.account` can cause infinite serialization loops.
- The API accidentally leaks internal profile fields.
- More data is loaded than the response contract requires.

**A use-case DTO** is usually much cleaner:

```java
public record AccountDetailResponse(
    Long id,
    String username,
    String displayName
) { }
```

The service queries entities with an appropriate fetch plan or uses a projection to build the DTO within the transaction. The API boundary then does not have to decide when lazy associations should load.

Some projects use "Open Session in View" or keep the persistence context open across the entire request to allow lazy loading in serializers. This can make requests succeed, yet **it does not automatically solve N+1 and lets queries run outside intended service boundaries**. Understand the trade-offs rather than treating it as a cure-all for lazy loading issues.

## 17. Comparing Strategies by Use Case

| Scenario | Approach to Consider | Reason |
|---|---|---|
| List page only needing ID and username | DTO projection selecting only needed columns | Avoids hydrating profiles unnecessarily |
| Detail page always needing profile | `LEFT JOIN FETCH` or entity graph loading profile | Clear read need; avoids unexpected extra queries |
| Account might lack a profile | `LEFT JOIN` when needing both account and profile | Prevents dropping accounts without profiles |
| Profile has FK to account, account read occasionally | `@OneToOne(fetch = LAZY)` on owner side, measure provider | Available FK can help defer, though not guaranteed |
| Inverse `mappedBy` Account frequently triggers extra SELECTs | Measure SQL; consider projection, fetch join, shared key, or enhancement config | Reduces queries via appropriate strategy |
| Relationship genuinely always exists | `optional = false` mapping reflecting real invariant | May aid optimization and accurately express domain |
| Using Hibernate and wanting inverse lazy | Check version + enhancement + SQL trace | Detailed behavior is provider-specific |
| Loading large batches of entities | Pagination; projection, one-to-one fetch join, or fitting batching | Avoids N+1 and unnecessary data loading |
| Data contains large LOB biography | Metadata projection, split table/LOB if needed | Reduces I/O and memory |
| Switching DB/provider | Re-measure in target environment | Join, cache, and lazy behaviors vary |

No single annotation optimizes all queries. The right choice depends on **how much data is needed, relationship structure, and actual workload**.

## 18. Common Misconceptions

### 18.1. "`@OneToOne(fetch = LAZY)` Always Guarantees No Extra SELECTs"

**False.** LAZY is a hint. The provider may still load eagerly, especially on the inverse side to determine whether the association exists.

### 18.2. "`@OneToOne` Defaults to LAZY Because There Is Only One Element"

**False.** `@OneToOne` defaults to `FetchType.EAGER` in JPA. `@ManyToOne` also typically defaults to EAGER; collections `@OneToMany` and `@ManyToMany` default to LAZY.

### 18.3. "EAGER Means One JOIN Query"

**False.** EAGER specifies that data must be loaded, while the provider may use a JOIN or separate SELECTs. Thus EAGER can still cause N+1.

### 18.4. "`mappedBy` Removes the Inverse Side's Need to Check Profile"

**False.** `mappedBy` only identifies the owning side of the relationship. With the FK in the opposite table, the inverse side may not know whether a profile exists and need to query.

### 18.5. "`optional = false` Automatically Creates Missing Linked Rows in DB"

**False.** `optional = false` is a mapping declaration. It does not create missing profiles and does not enforce that every account has a profile when the FK resides in the profile table.

### 18.6. "`@JoinColumn(unique = true)` Is Enough to Guarantee Lazy Loading"

**False.** The unique constraint protects one-to-one cardinality in the database; it does not create proxies, bytecode enhancement, or fetch plans.

### 18.7. "Owning Side and Inverse Side Always Have Identical Performance"

**False.** The owning side usually has the FK inside the row being read, whereas the inverse side may need to check existence and discover the linked ID. Actual impact must be measured.

### 18.8. "Shared Primary Key Definitely Eliminates All Extra SELECTs"

**False.** Shared keys tell the provider the potential ID, yet the question of whether the association row actually exists remains. Optimization depends on mapping and provider.

### 18.9. "Just Enabling Bytecode Enhancement Makes Every Mapping LAZY"

**False.** Enhancement unlocks deferral in certain cases, but does not force every mapping, query, or provider into identical behavior. Verify version, config, and SQL.

### 18.10. "`getProfile()` Emits No SQL, So Profile Is Already Loaded"

**False.** The getter may return an uninitialized proxy. Read an unloaded field of profile and inspect SQL alongside load state.

### 18.11. "`PersistenceUnitUtil.isLoaded` Is Sufficient to Measure Performance"

**False.** It is a JPA load-state inspection API, not an SQL profiler. Combine it with logs/tracing and cache/transaction details.

### 18.12. "Fetch Join Is Always Better Than Projection"

**False.** Fetch join hydrates entities and required state. If only three columns are needed, a projection reduces transferred data and entity management overhead. Choose per use case.

### 18.13. "Closing EntityManager Before Reading Lazy Profile Is Always Fine"

**Not guaranteed.** For uninitialized proxies/attributes, accessing them after the persistence context closes can fail depending on provider. Prepare needed data while still in an appropriate context.

### 18.14. "A Cache Hit Proves the Mapping Has No N+1"

**False.** First-level/second-level caches can mask queries. Measurements must state cache state; verify cold reads as well.

### 18.15. "Without a Profile, `JOIN FETCH` and `LEFT JOIN FETCH` Are Equivalent"

**False.** Inner join can drop accounts without a profile from results. Left join preserves those accounts.

## 19. Practical Evaluation Workflow

When encountering a slow one-to-one relationship, analyze in order:

1. **Clarify business rules:** must every account have a profile? Must profile always be read?
2. **Read the mapping:** where is `@OneToOne` placed? Which side has `@JoinColumn` and which has `mappedBy`?
3. **Read the schema:** which table holds the FK? Is there a unique constraint? Is the FK nullable? Is there a shared primary key?
4. **Check fetch policy:** default EAGER or explicit LAZY? Is there a query-level entity graph/JOIN FETCH?
5. **Document the provider:** name, version, dialect, enhancement/weaving, and cache.
6. **Inspect SQL for a single entity:** SELECT count before and after accessing the association; test both with and without target.
7. **Inspect SQL for a list:** does SELECT count grow linearly with the number of accounts?
8. **Determine data needs:** metadata only → projection; linked entities needed → explicit fetch plan.
9. **Re-measure after changes:** statement count, latency, rows/bytes returned, and memory.
10. **Record findings per environment:** avoid turning current provider behavior into a universal JPA rule.

An illustrative measurement table:

| Scenario | Has Profile? | Mapping | Expectation to Verify |
|---|---|---|---|
| Load Account, do not call getter | Yes | inverse LAZY | Is a profile SELECT issued immediately? |
| Load Account, do not call getter | No | inverse LAZY | Is a null-check SELECT issued? |
| Load AccountProfile, do not read Account | Yes | owner LAZY | Is the FK enough to defer loading? |
| Load Account and call profile.displayName | Yes | inverse LAZY | At which step does SQL appear? |
| Query 100 Accounts | Mixed | inverse EAGER | Does N+1 occur? |
| Query 100 Accounts with `LEFT JOIN FETCH` | Mixed | explicit fetch plan | How many SELECTs and rows? |
| Query 100 Accounts via DTO | Mixed | projection | Are only needed columns fetched? |

The goal is **making decisions from observation**, rather than assuming one guaranteed outcome for every provider.

## 20. Applied Exercises

### Exercise 1: Distinguishing Standard and Provider

```java
@OneToOne(fetch = FetchType.LAZY)
private AccountProfile profile;
```

**Question:** Can you conclude profile is definitely not loaded during `entityManager.find(Account.class, id)`?

**Hint:** No. `LAZY` is a hint. Inspect relationship direction, FK placement, provider, and actual SQL.

### Exercise 2: Reading FK Structure

Given:

```sql
account(id)
account_profile(id, account_id UNIQUE REFERENCES account(id))
```

`Account` has `@OneToOne(mappedBy = "account")`.

**Question:** Why can loading `Account` trigger an extra query even when profile is marked LAZY?

**Hint:** The `account` row does not contain `profile.id` or an FK to profile. The provider may need to check `account_profile` to learn whether the association exists and what the profile's ID is.

### Exercise 3: Reading SQL Logs

Given a hypothetical log:

```sql
SELECT a.id, a.username FROM account a WHERE a.id = 42;
SELECT p.id, p.account_id, p.display_name
FROM account_profile p WHERE p.account_id = 42;
```

**Question:** From the log alone, can you conclude lazy loading happened?

**Hint:** Not yet. You need to know whether the second SELECT occurred immediately during `find()`, when `getProfile()` was called, or when a profile getter was accessed. Also consider EAGER and caching.

### Exercise 4: Choosing a Fetch Join

Some accounts do not have profiles yet, while the API must return a list of **all** accounts along with display name if present.

**Question:** Choose `join fetch` or `left join fetch`?

**Hint:** `left join fetch` if entity + association is needed; or use `LEFT JOIN` in a DTO projection if only a few columns are needed. Inner `join fetch` may drop accounts lacking a profile.

### Exercise 5: Shared Primary Key

`AccountProfile.id` is both PK and FK to `Account.id` with `@MapsId`.

**Question:** Can you conclude inverse `Account.profile` is lazy across every provider?

**Hint:** No. Shared PK reveals the potential target ID, yet does not guarantee a profile row exists or that every provider defers the existence query.

### Exercise 6: N+1 Despite Not Reading Profile

An API listing 100 accounts returns only usernames, yet SQL logs show 101 SELECTs.

**Question:** What two `@OneToOne`-related causes should be investigated?

**Hint:** (1) Association is still EAGER and the provider uses secondary SELECTs; (2) inverse side is LAZY yet the provider checks each profile's existence. Verify against the mapping and actual trace.

### Exercise 7: Comparing Three Data-Fetching Approaches

A list page needs `id`, `username`, and `displayName`. Three options:

- `findAll` Accounts then call `getProfile()`.
- JPQL `LEFT JOIN FETCH` profile.
- JPQL constructor projection into `AccountSummary`.

**Question:** Which approach expresses intent most clearly if the client only needs three fields?

**Hint:** Projection returning a DTO with the exact data needed. Fetch join fits when the application genuinely needs managed entities and associations; the first option easily causes N+1 without a suitable fetch plan.

### Exercise 8: Reading `optional = false`

The `account_profile` table has FK `account_id NOT NULL UNIQUE`. A developer adds `optional = false` on `Account.profile` hoping JPA skips check queries.

**Question:** Is this declaration guaranteed to match business rules?

**Hint:** Not necessarily. The FK only ensures every profile has an account, not that every account has a profile. If accounts can lack profiles, declaring non-optional mismodels the domain.

### Exercise 9: Evaluating Measurements

A measurement shows zero SELECTs for profile when calling `find(Account.class, 42L)`, but earlier in the same `EntityManager` the test had already loaded that profile.

**Question:** Can you conclude the mapping is lazy-optimized?

**Hint:** No. The first-level cache may be masking the query. Use a fresh persistence context and note cache state when measuring.

### Exercise 10: Do Not Confuse Ownership with Fetch

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    fetch = FetchType.LAZY
)
private AccountProfile profile;
```

**Question:** Which attribute determines ownership, which determines loading preference, and what is cascade for?

**Hint:** `mappedBy` identifies the inverse side; `fetch` describes loading strategy; `cascade` propagates persistence operations. They have independent purposes.

## 21. Key Takeaways

- **`@OneToOne` defaults to EAGER** in JPA. EAGER is a data-loading requirement, not a guarantee of a single SQL JOIN.
- **`FetchType.LAZY` is a hint.** Providers may still load eagerly; do not infer lazy effectiveness from the annotation alone.
- **The FK-owning side** usually knows the target ID immediately upon reading its row; the inverse `mappedBy` side may need an extra SELECT to determine whether the target exists and what its ID is.
- **Unique FK, shared primary key, or flipped FK structures** affect lazy feasibility and provider SQL, yet do not alter the standard contract for LAZY.
- **Hibernate/EclipseLink have proxy, enhancement/weaving**, and provider-specific optimizations. Inspect the actual version and configuration.
- **EAGER can still cause N+1** if the provider uses secondary SELECTs for each entity.
- When both entity and association are needed, **`LEFT JOIN FETCH` or entity graphs** express per-use-case fetch plans; they do not inherently produce identical SQL across all providers.
- When only a few columns are needed, **DTO projections** usually bound fetched data better than loading the full entity graph.
- **Measure before concluding:** inspect SQL in a fresh persistence context, both with and without existing associations, tracking caching, statement counts, data transferred, and execution time.
- **Ownership, cascade, orphan removal, fetch, and transactions are distinct mechanisms.** Do not use one attribute to infer or substitute for the behavior of another.

Whenever encountering `@OneToOne(fetch = LAZY)`, start with two questions: **which side holds the foreign key, and what does the provider already know about the association when loading the entity?** Then inspect SQL logs in your actual configuration to confirm. This approach evaluates one-to-one relationships under both the **JPA contract** and **provider behavior**, while picking the right data-loading strategy for each operation.
