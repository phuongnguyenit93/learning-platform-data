# Risks of Propagating REMOVE Across Many-to-Many Relationships

In Hibernate/JPA, a **many-to-many** (`@ManyToMany`) relationship typically represents many entities referencing many other entities. For example, a `User` has many `Role`s and a `Role` is assigned to many `User`s; a `Post` has many `Tag`s and a `Tag` can appear on many posts; a `Student` enrolls in many `Course`s and each course has many students.

Entities at both ends usually have **independent lifecycles**. When a user is deleted, shared roles must still exist. When a post is deleted, tags still used by other posts must still exist. Therefore, propagating `CascadeType.REMOVE` across a many-to-many relationship can have serious consequences: deleting one entity propagates to shared target entities, leading to unintended data deletion or foreign key constraint errors.

Key distinctions to make:

- **Deleting a link**: deleting a row in the join table so two entities are no longer associated.
- **Deleting an entity**: deleting the entity's own row in the target table.
- **Cascade REMOVE**: ORM propagation of a remove operation from a source entity to related entities per mapping.
- **Database ON DELETE CASCADE**: a database rule when a referenced row is deleted; in many-to-many relationships, it is commonly used to clean up join table rows.

This lesson focuses on the risks of cascading REMOVE across `@ManyToMany`, how to design safe mappings, managing both sides of the relationship, replacing with an association entity when needed, and distinguishing ORM cascade from database cascade.

## 1. How Are Many-to-Many Relationships Stored?

A many-to-many relationship is normally represented by a **join table** containing foreign keys to the two entity tables.

Example `User` and `Role`:

~~~mermaid
erDiagram
    USERS ||--o{ USER_ROLES : has
    ROLES ||--o{ USER_ROLES : assigned
    USERS {
        bigint id PK
        varchar username
    }
    ROLES {
        bigint id PK
        varchar name
    }
    USER_ROLES {
        bigint user_id FK
        bigint role_id FK
    }
~~~

Illustrative schema:

~~~sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE roles (
    id BIGINT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, role_id),
    CONSTRAINT fk_user_roles_user
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_user_roles_role
        FOREIGN KEY (role_id) REFERENCES roles(id)
);
~~~

A `user_roles` row only represents the link between a user and a role. It is not a copy of User or Role.

Example:

| user_id | role_id |
| ---: | ---: |
| 10 | 1 |
| 10 | 2 |
| 11 | 1 |

User 10 has Roles 1 and 2. User 11 also has Role 1. If User 10 is deleted, the system usually only needs to delete the two link rows with `user_id = 10`; Role 1 is still used by User 11 and Role 2 may still be referenced by other users or other parts of the system.

**The join table is where the relationship lives; it does not make the entities at either end owners of each other's lifecycle.**

## 2. Safe `@ManyToMany` Mapping

A common bidirectional mapping:

~~~java
import jakarta.persistence.*;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "users")
public class User {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String username;

    @ManyToMany
    @JoinTable(
        name = "user_roles",
        joinColumns = @JoinColumn(name = "user_id"),
        inverseJoinColumns = @JoinColumn(name = "role_id")
    )
    private Set<Role> roles = new HashSet<>();

    protected User() {}

    public User(String username) {
        this.username = username;
    }

    public void addRole(Role role) {
        if (roles.add(role)) {
            role.addUserInternal(this);
        }
    }

    public void removeRole(Role role) {
        if (roles.remove(role)) {
            role.removeUserInternal(this);
        }
    }

    public Set<Role> getRoles() {
        return Set.copyOf(roles);
    }
}
~~~

On the Role side:

~~~java
import jakarta.persistence.*;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "roles")
public class Role {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String name;

    @ManyToMany(mappedBy = "roles")
    private Set<User> users = new HashSet<>();

    protected Role() {}

    public Role(String name) {
        this.name = name;
    }

    void addUserInternal(User user) {
        users.add(user);
    }

    void removeUserInternal(User user) {
        users.remove(user);
    }

    public Set<User> getUsers() {
        return Set.copyOf(users);
    }
}
~~~

In this example:

- `User.roles` is the **owning side** of the association because it declares `@JoinTable`.
- `Role.users` is the inverse side with `mappedBy = "roles"`.
- The `mappedBy` value is the Java property name on the owning side, not the SQL column name.
- There is no `CascadeType.REMOVE` on either side.
- Adding or removing links is performed via helper methods to keep both Java collections consistent.

If only one direction is needed, omit the reverse collection `Role.users` and use a single `@ManyToMany`. Do not create a bidirectional relationship just because the database has two foreign keys.

### 2.1. Do not declare CascadeType.ALL by default

The following mapping is very risky:

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Role> roles = new HashSet<>();
~~~

`CascadeType.ALL` includes `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. Thus `ALL` does not merely mean "save the links." It also propagates remove operations to related entities.

With Roles shared across multiple Users, deleting one User can lead to attempting to delete Roles as well. For shared entities like Role, Tag, Category, or Course, you should usually not cascade the entire lifecycle from one entity to another.

### 2.2. Cascade is not required to save the join table

Once both entities already exist:

~~~java
User user = em.find(User.class, userId);
Role role = em.find(Role.class, roleId);

user.addRole(role);

em.flush();
~~~

Hibernate can insert the link row into `user_roles` per the mapping. Neither PERSIST nor REMOVE cascade to Role is needed just to create the association row.

If User or Role is new, decide clearly which entity is created by the use case. For shared target entities, usually create/save them in a separate operation before linking.

## 3. Where Is Cascade REMOVE Dangerous?

`CascadeType.REMOVE` states that when the source entity is removed, the remove operation propagates to target entities of the association per the mapping. This mechanism makes sense for relationships where the child entity **genuinely depends on the parent's lifecycle**, such as an `Order` owning `OrderLine`s that only have meaning within that order.

With many-to-many relationships, however, entities at both ends can usually be shared. Deleting one end does not mean deleting the other end.

Unsafe example:

~~~java
@Entity
public class User {

    @Id
    private Long id;

    @ManyToMany(cascade = CascadeType.REMOVE)
    private Set<Role> roles = new HashSet<>();
}
~~~

Suppose:

~~~text
User A ───── Role ADMIN
User B ───── Role ADMIN
User C ───── Role VIEWER
~~~

If User A is deleted and REMOVE cascades to Role ADMIN, the provider may attempt to delete Role ADMIN even though User B still references that role. Consequences can include:

- Deleting a shared role, stripping User B's permissions.
- Triggering a foreign key error because User B's join table row still references Role ADMIN.
- Causing cascading deletions beyond what the original use case intended.
- Leaving domain data inconsistent even if the transaction ultimately rolls back due to constraints.

Exact SQL results and failure timing depend on provider, mapping, action ordering, and database. Yet **the design set the wrong lifecycle direction**: User does not own the lifecycle of a shared Role.

### 3.1. Risk of REMOVE cascade on both sides

If both `User.roles` and `Role.users` cascade REMOVE, the graph can drive deletions across many related Users and Roles:

~~~text
Remove User A
    ↓
Remove Role ADMIN
    ↓
Remove Users related to ADMIN
    ↓
Remove Roles related to those Users
    ↓
...
~~~

Providers may track identity to avoid infinite loops, yet that does not make the business semantics safe. Deletion can spread widely, accidentally deleting many shared entities or hitting constraints.

**Do not configure bidirectional REMOVE to "ensure the relationship is cleaned up."** Cleaning up the join table is a different job from deleting entities at either end.

### 3.2. JPA portability: REMOVE on ManyToMany is not a portable mapping

Per Jakarta Persistence rules, the `REMOVE` cascade option should only be applied to `@OneToOne` and `@OneToMany` associations. Portable applications **must not rely on REMOVE cascade on other relationship types**, including `@ManyToMany` and `@ManyToOne`.

A specific provider might accept the mapping and execute per its own extension/behavior, yet the code is then non-portable across JPA providers and can cause severe data loss.

Therefore, even if a test setup runs on a particular Hibernate version, still do not use `CascadeType.REMOVE` or `CascadeType.ALL` on `@ManyToMany`.

## 4. Deleting a Link Differs from Deleting an Entity

This is the most critical distinction when working with many-to-many.

### 4.1. Removing a Role from a User

~~~java
User user = em.find(User.class, userId);
Role role = em.find(Role.class, roleId);

user.removeRole(role);

em.flush();
~~~

If `User.roles` is the owning side, Hibernate can delete the corresponding association row:

~~~sql
DELETE FROM user_roles
WHERE user_id = ? AND role_id = ?;
~~~

The row in `roles` remains. User still exists. Only the link between the two entities is removed.

### 4.2. Deleting a User

~~~java
User user = em.find(User.class, userId);
em.remove(user);
~~~

With a standard many-to-many mapping without REMOVE cascade, the provider handles related association rows so User can be deleted without deleting Role. Conceptually, the SQL may resemble:

~~~sql
DELETE FROM user_roles
WHERE user_id = ?;

DELETE FROM users
WHERE id = ?;
~~~

Role rows still exist. Exact SQL ordering and form are determined by the provider/database; foreign keys and database cascades may also participate.

### 4.3. Deleting a Role

If you truly want to delete a Role from the system, that is a separate use case:

~~~java
Role role = em.find(Role.class, roleId);
// Identify and clean up associations to the role per design.
em.remove(role);
~~~

Ensure join table rows no longer reference the Role, or have designed FK/database rules to clean them up. Also verify whether the Role is still used by users, policies, or other components.

**Do not turn deleting a User into a reason to delete a Role.** Deciding to delete a shared entity must belong to its own business use case.

## 5. Owning Side and mappedBy Do Not Determine Cascade Ownership

In the mapping:

~~~java
@ManyToMany
@JoinTable(name = "user_roles")
private Set<Role> roles;
~~~

`User.roles` is the owning side of the **association mapping**. That means Hibernate relies on this side to write links to the join table.

It does not mean:

- User owns Role's lifecycle.
- Role must be deleted when User is deleted.
- REMOVE cascade is allowed or safe.
- The Role table depends on the User table.

Similarly, `mappedBy` on Role only marks the inverse side of the association. It does not mean Role is "unmanaged" or cannot be deleted independently.

Three concepts must be separated:

| Concept | Question |
| --- | --- |
| JPA owning side | Which side controls writing the association/join table? |
| Cascade | Which entity operations propagate across the association? |
| Domain lifecycle ownership | Which entity decides creation, modification, and deletion of another entity in business rules? |

An owning side can manage the join table without any REMOVE cascade.

### 5.1. Modify both Java collections

With a bidirectional relationship, helper methods should synchronize both sides:

~~~java
public void addRole(Role role) {
    if (roles.add(role)) {
        role.addUserInternal(this);
    }
}

public void removeRole(Role role) {
    if (roles.remove(role)) {
        role.removeUserInternal(this);
    }
}
~~~

If you only modify the inverse collection `Role.users` without modifying the owning side `User.roles`, changes may not be written to the join table as intended. If you only modify the owning side, association SQL may be right while the in-memory object graph remains inconsistent.

Helper methods reduce mistakes; do not expose mutable collections for arbitrary external modification.

## 6. Safe Example: Deleting User While Keeping Role

An illustrative service:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UserService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void deleteUser(Long userId) {
        User user = em.find(User.class, userId);

        if (user == null) {
            return;
        }

        em.remove(user);
    }
}
~~~

The User–Role mapping has no REMOVE cascade. When removing User, the provider manages required association rows per the mapping. Roles still exist and can be used by other Users.

In some complex schemas or mappings, deleting an entity may require more explicit association handling, especially with custom join tables, multiple relationships, or database constraints. The key is **not cascading remove to shared Roles**.

### 6.1. Checking results in the database

After the transaction commits:

~~~sql
SELECT * FROM users WHERE id = 10;

SELECT * FROM roles WHERE id = 1;

SELECT * FROM user_roles WHERE user_id = 10;
~~~

Expected result in the delete User 10 use case:

- User 10 is gone.
- Association rows with user_id 10 are gone.
- Role 1 remains unless a separate use case deleted Role.
- Other Users' associations to Role 1 remain.

These checks describe the business outcome; exact SQL emitted by Hibernate may vary.

## 7. Database ON DELETE CASCADE Is Not the Same as CascadeType.REMOVE

Both mechanisms contain the word "cascade," yet operate at two different layers.

| Mechanism | Layer | Meaning |
| --- | --- | --- |
| `CascadeType.REMOVE` | JPA/Hibernate ORM | When removing source entity, provider propagates remove to target entity |
| `ON DELETE CASCADE` | Database FK | When referenced row is deleted, database automatically deletes child rows referencing that FK |
| Deleting association row | Join table mapping/SQL | Deletes link between two entities while keeping entities at both ends |

### 7.1. ON DELETE CASCADE usually only cleans up join rows

Join table FKs can be declared as:

~~~sql
ALTER TABLE user_roles
ADD CONSTRAINT fk_user_roles_user
FOREIGN KEY (user_id)
REFERENCES users(id)
ON DELETE CASCADE;
~~~

When a `users` row is deleted, the database can automatically delete `user_roles` rows referencing that user.

This **does not delete `roles` rows**. Cascade direction is from the referenced `users` row to child `user_roles` rows holding the FK; Role is not a child of User in that FK structure.

Similarly, FK `user_roles.role_id REFERENCES roles(id) ON DELETE CASCADE` can clean up association rows when deleting a Role, without deleting Users.

### 7.2. Do not confuse with ORM cascade to target entities

Using `CascadeType.REMOVE` from User to Role tells Hibernate to delete the Role entity. Using FK ON DELETE CASCADE on `user_roles.user_id` tells the database only to clean up join table rows dependent on User.

**The deleted objects are completely different.** For shared many-to-many relationships, the goal is usually deleting association rows, not entities at the other end.

### 7.3. Hibernate @OnDelete

Hibernate has annotation extensions like `@OnDelete(action = OnDeleteAction.CASCADE)` in certain mappings to request/express database-level cascade via foreign keys. It is not synonymous with `CascadeType.REMOVE` and does not turn the target entity into an ORM-cascaded dependent child.

Check actual DDL, migrations, and the database in use. When the database cleans up rows automatically, the persistence context/cache may need appropriate handling if the application had loaded those association rows or related entities.

## 8. Why Does ManyToMany Usually Not Use orphanRemoval?

`orphanRemoval = true` is designed for `@OneToOne` or `@OneToMany` relationships where child entities depend on the parent's lifecycle. `@ManyToMany` has no analogous portable orphan removal semantics.

Example:

~~~java
@ManyToMany(orphanRemoval = true) // Not a valid/portable JPA mapping.
private Set<Tag> tags;
~~~

When a Post removes a Tag, the Tag may still be used by many other Posts. Removing the link does not prove the Tag has become an "orphan" needing deletion.

The right operation is normally deleting the association row:

~~~java
post.removeTag(tag);
~~~

The Tag entity remains.

If you want to delete Tags no longer used by any Post, that is a **separate data cleanup process**: verify no references remain anywhere, handle concurrency, and delete intentionally. Do not use orphanRemoval or REMOVE cascade on many-to-many assuming that happens automatically.

## 9. When Should ManyToMany Be Converted into an Association Entity?

A simple `@ManyToMany` fits when the relationship is purely a bare link. However, many relationships have their own attributes and lifecycles:

- When was a User assigned a Role, and by whom?
- Student enrolls in Course with status ENROLLED, DROPPED, or COMPLETED.
- Which user tagged a Post and when?
- User holds a Role in a specific organization, with expiration or scope.

When the association carries its own data, model an **association entity** instead of a join table hidden behind `@ManyToMany`.

### 9.1. UserRole as a separate entity

~~~java
@Entity
@Table(
    name = "user_roles",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_user_role",
        columnNames = {"user_id", "role_id"}
    )
)
public class UserRole {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "role_id", nullable = false)
    private Role role;

    @Column(name = "assigned_at", nullable = false)
    private Instant assignedAt;

    protected UserRole() {}

    public UserRole(User user, Role role, Instant assignedAt) {
        this.user = user;
        this.role = role;
        this.assignedAt = assignedAt;
    }
}
~~~

User holds a collection of the association entity:

~~~java
@Entity
public class User {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "user",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<UserRole> memberships = new ArrayList<>();

    public void assign(Role role) {
        UserRole membership = new UserRole(
            this, role, Instant.now()
        );
        memberships.add(membership);
    }

    public void unassign(UserRole membership) {
        memberships.remove(membership);
    }
}
~~~

Role may only need a reverse read collection:

~~~java
@Entity
public class Role {

    @Id
    private Long id;

    @OneToMany(mappedBy = "role")
    private List<UserRole> memberships = new ArrayList<>();
}
~~~

In this illustrative design:

- User owns the lifecycle of UserRole membership rows.
- REMOVE/ALL cascade from User to UserRole is a OneToMany relationship with meaningful dependency.
- UserRole references Role via ManyToOne.
- Deleting User can delete membership rows, without cascading remove to Role.
- Deleting Role requires a workflow to handle memberships referencing it, or appropriately designed FK/database cleanup.

This is an example of **deleting an association entity** instead of deleting the referenced entity.

### 9.2. Why is an association entity easier to control?

It allows storing `assignedAt`, `assignedBy`, `status`, `expiresAt`; applying a separate `@Version` if membership needs concurrency; auditing link assignments/removals; using REMOVE cascade from the aggregate managing memberships to the memberships themselves; and keeping Role an independent entity.

An association entity is not always necessary. If the relationship is just two FKs with no extra attributes, plain `@ManyToMany` can still fit.

## 10. Another Example: Post and Tag

The Post–Tag mapping carries the same risk:

~~~java
@Entity
public class Post {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "post_tags",
        joinColumns = @JoinColumn(name = "post_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();
}
~~~

~~~java
@Entity
public class Tag {

    @Id
    private Long id;

    @ManyToMany(mappedBy = "tags")
    private Set<Post> posts = new HashSet<>();
}
~~~

A `java` tag can be attached to thousands of Posts. Deleting a Post should only delete the `post_tags` rows with the corresponding `post_id`; the `java` Tag remains in use by other Posts.

If Post declares:

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Tag> tags;
~~~

then REMOVE inside ALL can propagate to Tag and attempt to delete the shared entity. This configuration should not be used.

## 11. Student and Course Example

A Student can enroll in many Courses, and a Course has many Students:

~~~java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();
}
~~~

~~~java
@Entity
public class Course {

    @Id
    private Long id;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();
}
~~~

Deleting a Student does not mean deleting a Course. Deleting a Course also does not mean deleting a Student. Only the enrollment associations need to be removed.

In practice, enrollment relationships usually have their own attributes like enrollment date, grade, status, and term. In that case, use an `Enrollment` entity with `@ManyToOne Student` and `@ManyToOne Course`, instead of plain many-to-many.

## 12. Which Cascades Can Be Considered on ManyToMany?

There is no one-size-fits-all cascade list for every association. With shared target entities, **do not unintentionally cascade operations that alter the target entity's lifecycle**.

| Cascade | Consideration |
| --- | --- |
| `PERSIST` | Only if the use case genuinely creates target entities together with the source; usually unnecessary for existing Role/Tag |
| `MERGE` | Can propagate detached state to shared entities; use caution |
| `REMOVE` | Should not be used on ManyToMany; non-portable in JPA and risks deleting shared entities |
| `REFRESH` | Can unexpectedly re-read target entities and cost extra queries; only use with reason |
| `DETACH` | Can propagate detach; consider persistence context scope |
| `ALL` | Includes REMOVE, so avoid on shared ManyToMany |

A minimal mapping declaring no cascade is usually easiest to control:

~~~java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles = new HashSet<>();
~~~

Then the service loads existing User and Role, adds/removes links via helper methods, and commits the transaction.

## 13. Intentionally Deleting a Shared Entity

Suppose Role `LEGACY_VIEWER` must be deleted from the system. This is a different operation from deleting a User.

A workflow might include:

1. Check administrative permissions to perform the operation.
2. Identify existing associations to the Role.
3. Delete or migrate associations per business rules.
4. Verify the Role is no longer referenced by other data.
5. Delete the Role inside an appropriate transaction.
6. Handle caches or materialized data if present.
7. Record audit/events as required.

If the bidirectional mapping is loaded in the persistence context, both sides can be unlinked using helpers:

~~~java
for (User user : new ArrayList<>(role.getUsers())) {
    user.removeRole(role);
}

em.remove(role);
~~~

This is illustrative pseudocode; ensure `Role.users` is loaded, the owning side is modified, collections are not unsafely modified concurrently, and the transaction scope is sufficient. With very large numbers of links, per-entity operations can consume excessive memory/queries; consider bulk deleting join rows or database FK cascades while handling persistence context/caches.

**Do not cascade REMOVE from Role to User just to clear all links.** Removing links and deleting Role are two separate actions.

## 14. Deleting Join Table Rows with Bulk SQL: Persistence Context Considerations

Native SQL can clean up association rows:

~~~java
int removed = em.createNativeQuery("""
    DELETE FROM user_roles
    WHERE user_id = :userId
    """)
    .setParameter("userId", userId)
    .executeUpdate();
~~~

This statement only deletes join table rows. It does not delete Role or User. However, if the persistence context holds User/Role with already-loaded `roles`/`users` collections, the in-RAM object graph can become stale after bulk SQL.

A workflow may need:

~~~java
em.flush();

em.createNativeQuery("""
    DELETE FROM user_roles
    WHERE user_id = :userId
    """)
    .setParameter("userId", userId)
    .executeUpdate();

em.clear();
~~~

`flush()` synchronizes pending changes before native DML; `clear()` detaches all managed entities so subsequent reads reload fresh state. This affects the entire persistence context, so use only when appropriate. You can choose to refresh a specific entity or end the transaction/context depending on needs.

Bulk SQL bypasses some entity lifecycle callbacks/cascades and must be managed as a separate command.

## 15. Common Mistakes

| Configuration or action | Risk | Resolution |
| --- | --- | --- |
| `@ManyToMany(cascade = REMOVE)` | Deletes shared target entities | Remove REMOVE; only delete association rows |
| `@ManyToMany(cascade = ALL)` | ALL includes REMOVE and can propagate deletions | Choose minimal cascade or no cascade |
| REMOVE cascade on both sides | Deletion spreads across the graph | Keep both entities' lifecycles independent |
| Delete User yet want to keep Role | Remove cascade can delete Role or cause FK error | Do not cascade REMOVE; clean up join rows |
| Remove Role from collection and Role disappears | Confusing link deletion with entity deletion | Update association only |
| Put orphanRemoval on ManyToMany | Inappropriate/non-portable in JPA | Use an association entity if link lifecycle is needed |
| Modify only inverse collection | Join table may not update | Modify owning side and sync both Java sides |
| Use ON DELETE CASCADE thinking it deletes target entity | Confusing FK cascade direction | Understand FK only cleans up referencing rows |
| Delete Role while Users still reference it | FK constraint or inconsistent permission data | Intentionally remove associations first |
| Bulk delete join table when collections are loaded | Persistence context holds stale collections | Flush/clear/refresh per scope |
| Use ManyToMany for stateful relationships | Hard to store assignment date, audit, status | Model an association entity |

## 16. Many-to-Many Relationship Design Checklist

Before configuring `@ManyToMany`, ask:

1. **Do both entities have independent lifecycles?** If yes, do not cascade REMOVE between them.
2. **Can a target entity be shared?** If yes, do not let deleting one source delete the shared entity.
3. **Does the use case need to delete an entity or just unlink?** Keep the two operations separate.
4. **Where is the owning side?** Identify `@JoinTable` and `mappedBy` accurately.
5. **Is a bidirectional relationship needed?** Only add the inverse collection if use cases genuinely need it.
6. **Is cascade needed?** Select individual cascade types; avoid ALL out of habit.
7. **Are there attributes on the link?** If yes, consider an association entity.
8. **How are database FKs configured?** Inspect constraints and ON DELETE CASCADE on the join table.
9. **Will bulk SQL make the persistence context stale?** Plan clear/refresh.
10. **Are there tests deleting shared entities?** Verify target entities still exist and links are cleaned up properly.

## 17. Practice Exercises

### Exercise 1 — User and Role

A User has Role ADMIN; another User also has Role ADMIN. If the first User is deleted, which data should be deleted in a schema with a join table? Why must Role ADMIN remain?

### Exercise 2 — Cascade ALL

A developer declares:

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Tag> tags;
~~~

List the cascade operations included in ALL and explain why REMOVE is dangerous when a Tag is shared by many Posts.

### Exercise 3 — Owning side

`User.roles` has `@JoinTable`, `Role.users` has `mappedBy = "roles"`. When removing a Role from a User, which side must be updated for the association to be persisted? Why should helper methods synchronize both collections?

### Exercise 4 — Database cascade

FK `user_roles.user_id` references `users.id` with `ON DELETE CASCADE`. When deleting a User, which rows will the database delete? Will it delete Role? Explain the FK cascade direction.

### Exercise 5 — Orphan removal

A Post removes Tag `java` from its collection. Should the Tag be deleted because it is no longer used by this Post? Why is orphanRemoval not an appropriate solution for ManyToMany?

### Exercise 6 — Association entity

A Student enrolls in a Course with attributes `enrolledAt`, `status`, and `grade`. Design an `Enrollment` entity with two `@ManyToOne` associations and explain why REMOVE can cascade from Student to Enrollment without cascading to Course.

### Exercise 7 — Deleting an administrative Role

The system wants to delete an unused Role. Outline the process to verify and clean up join rows before deleting the Role, and mention the persistence context if bulk SQL is used.

### Exercise 8 — Evaluating portability

A Hibernate mapping accepts `@ManyToMany(cascade = REMOVE)` in development. Why should an application still not rely on that mapping when portability under Jakarta Persistence is required?

### Answer Hints

- **Exercise 1:** Delete User and association rows with matching `user_id`; Role ADMIN and other Users' links remain.
- **Exercise 2:** ALL includes PERSIST, MERGE, REMOVE, REFRESH, DETACH; REMOVE can delete shared Tags.
- **Exercise 3:** Update owning side `User.roles`; helper methods synchronize `Role.users` to keep the object graph consistent.
- **Exercise 4:** Deletes `user_roles` rows referencing User; does not delete Role because that FK does not point to Role.
- **Exercise 5:** Only delete the link; Tag has an independent lifecycle and may be used by other Posts. Cleaning up unused Tags requires a separate process.
- **Exercise 6:** Student has OneToMany Enrollment with appropriate cascade/orphan removal; Enrollment ManyToOne Course does not cascade REMOVE.
- **Exercise 7:** Verify permissions, check references, clean up association rows, handle cache/context, then delete Role.
- **Exercise 8:** JPA only considers REMOVE cascade portable for OneToOne/OneToMany; behavior on ManyToMany is non-portable and can vary by provider.

---

**Remember:** In `@ManyToMany`, both entities are usually shared and have independent lifecycles. **Deleting a link should only delete the join table row; it does not mean deleting the entity at the other end.** Avoid `CascadeType.REMOVE` and `CascadeType.ALL` on ManyToMany: besides the risk of deleting shared data, REMOVE on this association type is not a portable mapping under Jakarta Persistence. When a relationship has its own lifecycle/attributes, model the join row as an association entity to control cascades clearly.
