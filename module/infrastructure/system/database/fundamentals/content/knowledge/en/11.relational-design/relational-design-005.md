# Designing Junction Tables with Their Own Attributes and Lifecycles

> **Chapter:** Relational Design  
> **Module:** `DATABASE_FUNDAMENTALS` — fundamentals of database management systems, relational/non-relational models, table structures, keys and integrity constraints, SQL, transactions, concurrency, indexes, and data operations.  
> **Running Example:** A project management platform: users are invited to join projects, receive roles, can be suspended, leave projects, and be invited back. Examples use **PostgreSQL**; most modeling principles also apply to other relational DBMSs.

In the relational model, a many-to-many (N:M) relationship is usually translated into a **junction table** containing two foreign keys. This suffices when the sole goal is recording "A is associated with B." However, if *the relationship itself* has a role, quantity, start timestamp, status, access permissions, history, or state transition workflows, the junction table is no longer a mere join detail: it has become **a business entity with its own identity and lifecycle**.

For example:

- A `User` can participate in many `Project`s.
- A `Project` can have many `User`s.
- Each participation (`membership`) has a **role** `owner`, `editor`, or `viewer`; a **status** `invited`, `active`, `suspended`, `ended`, or `cancelled`; and timestamps for invitation, joining, and ending.
- A person can **leave a project and rejoin later**. The new participation must be distinguished from the ended one if accurate history must be kept.

The core topic is not "adding a few columns to a join table," but rather **defining the business unit being stored, its identifying key, its uniqueness scope, its valid states, and which transactions are allowed to change them**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **pure join table** from an **associative entity** with its own attributes and lifecycle.
2. Determine whether an attribute belongs to an endpoint entity or to **the relationship itself**.
3. Choose between a **composite key of two FKs** and a **surrogate key** for a junction table, accounting for re-creating links over time.
4. Design `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `NOT NULL`, and conditional unique indexes.
5. Model the cycle `invited → active → suspended → ended` alongside cancelled invitations and rejoining.
6. Distinguish **current state**, **historical events**, and **effective time intervals**.
7. Write `JOIN`, `EXISTS`, `NOT EXISTS`, and aggregation queries without double-counting old links.
8. Handle concurrent updates, idempotency, role changes, data deletion, and authorization.
9. Apply these principles to order lines, course enrollments, personnel assignments, and other N:M relationships.

## 2. From an N:M Relationship to an Associative Entity

Suppose we only need to know who currently belongs to which project. A small join table could be:

```sql
-- Theoretical example: assumes users and projects are already declared.
CREATE TABLE user_project_links (
    user_id BIGINT NOT NULL REFERENCES users(user_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    PRIMARY KEY (user_id, project_id)
);
```

The two foreign keys form two 1:N relationships:

- One user can have many link rows.
- One project can have many link rows.
- The composite key forbids **two rows with the same `(user_id, project_id)` pair**.

This pattern works fine if the only fact is **"the link currently exists or not,"** with no need to remember past participation, invitation timestamp, grantor, pending approval status, or role history.

Now try answering these questions:

1. Who invited Lan to the project and when?
2. Has Minh accepted the invitation yet or is he still pending?
3. Was Hoa temporarily suspended or did she leave the project?
4. Lan left the project last month and rejoined today — **is that the same participation or two participations?**
5. Which **specific participation** must a permission grant or audit event reference?

If these cannot be answered using a table with just two FKs, the relationship must be elevated into an **associative entity with its own semantics**.

### 2.1. Pure Join Table vs. Junction Table with Business Lifecycle

| Characteristic | Pure Join Table | Associative Entity with Lifecycle |
|---|---|---|
| Meaning | Connects two records | A participation, enrollment, assignment, purchase, etc. |
| Minimum columns | Two FKs | Two FKs, relationship attributes, status, timestamps |
| Identity | Usually the FK pair | May need its own ID for **each** participation instance |
| History | Deleting rows can lose old events | Can retain ended instances |
| Uniqueness constraint | FK pair never duplicates | May forbid only **two open links at the same time** |
| Write behavior | Add/remove link | Invite, accept, change role, suspend, leave, rejoin |
| Child data | Rarely needed | Logs, certificates, custom grants, comments, events |

**Do not elevate every join table into a "heavy entity" out of habit.** Only do so when the relationship genuinely has attributes, responsibilities, or a lifecycle the business needs to manage.

## 3. Who Do the Attributes Belong To?

Before drawing a schema, determine whether an attribute belongs to **User**, **Project**, or **the User's participation in the Project**.

| Attribute | Belongs To | Reason |
|---|---|---|
| `user_code`, `display_name` | `User` | A user can join many projects, yet their code/name does not change per project. |
| `project_code`, `title` | `Project` | A project has its own identifier and title independent of individual members. |
| `role` | `ProjectMembership` | The same person can be `owner` of project A and `viewer` of project B. |
| `membership_status` | `ProjectMembership` | One invitation may be pending while another participation has ended. |
| `invited_at` | `ProjectMembership` | Timestamp of **that specific invitation**. |
| `joined_at` | `ProjectMembership` | One person can rejoin multiple times at different timestamps. |
| `ended_at` | `ProjectMembership` | Ends only **this link instance**, without deleting the user or project. |
| `actor_user_id` of an event | `MembershipEvent` | Who performed **a status/role change**. |
| `reason` of a suspension | `MembershipEvent` or reason record | A single membership can have multiple suspension events. |

A helpful test:

> If you change only **the `(User, Project)` pair** while keeping User and Project types fixed, can this attribute vary?

If yes, the attribute likely belongs to **the relationship**. For instance, `editor` permission in project A is not a global permission of the user.

### 3.1. When an Attribute Belongs to an Event Rather Than Current State

A membership can be `suspended` twice for different reasons. Storing only a single `suspension_reason` column in the membership table makes the second suspension overwrite the first; history is lost.

When auditing is needed, distinguish:

- **Membership table:** **current** state and data needed for fast checks.
- **Membership events table:** every invitation, acceptance, suspension, resumption, role change, and departure, along with actor and timestamp.

A single `updated_at` column indicates the latest edit, **not a substitute** for change history.

## 4. Drawing the Model: Two Main Entities and One Associative Entity

```mermaid
erDiagram
    APP_USERS ||--o{ PROJECT_MEMBERSHIPS : "participates through"
    PROJECTS ||--o{ PROJECT_MEMBERSHIPS : "has memberships"
    PROJECT_MEMBERSHIPS ||--o{ MEMBERSHIP_EVENTS : "records changes"
    APP_USERS o|--o{ MEMBERSHIP_EVENTS : "acts on"

    APP_USERS {
        bigint user_id PK
        text user_code UK
        text display_name
    }

    PROJECTS {
        bigint project_id PK
        text project_code UK
        text title
    }

    PROJECT_MEMBERSHIPS {
        bigint membership_id PK
        bigint user_id FK
        bigint project_id FK
        text role
        text membership_status
        timestamptz invited_at
        timestamptz joined_at
        timestamptz ended_at
        bigint version
    }

    MEMBERSHIP_EVENTS {
        bigint event_id PK
        bigint membership_id FK
        bigint actor_user_id FK
        text event_type
        text event_key
        timestamptz occurred_at
    }
```

Conceptually `User ↔ Project` is **N:M**, yet when stored as tables:

- `User (1) → ProjectMembership (N)`.
- `Project (1) → ProjectMembership (N)`.
- `ProjectMembership (1) → MembershipEvent (N)`.

In this model, a `Membership` must have **exactly one User and exactly one Project** due to `NOT NULL` FKs. A User or Project can exist **without any membership yet**, and a membership may have no event rows yet when data is experimental or freshly imported. If the business requires every change to have an event, a transaction workflow must guarantee it; FKs alone do not force every membership to have at least one event.

**One membership is one "participation instance,"** not permanently identical to the User–Project pair. This is a critical decision when users can leave and rejoin.

## 5. Choosing an Identifying Key: Composite Key or Dedicated ID?

### 5.1. Composite Key Fits When Each Pair Has One Link for Life

If rules guarantee **at most one membership per User–Project across all history**, you can use:

```sql
-- Structural example, assuming both endpoint tables already exist:
CREATE TABLE memberships_one_lifetime (
    user_id BIGINT NOT NULL REFERENCES app_users(user_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    role TEXT NOT NULL,
    PRIMARY KEY (user_id, project_id)
);
```

The `(user_id, project_id)` pair identifies a membership cleanly without needing a third ID column.

Drawback: if **two independent participations** of the same pair must be stored, two rows will collide on the key. One workaround is adding `episode_no` or `started_at` to the key, but this gets awkward when timestamps are not yet known or when other tables reference memberships.

### 5.2. Surrogate Key for Multiple Links Over Time

A more flexible option:

```sql
membership_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
user_id BIGINT NOT NULL REFERENCES app_users(user_id),
project_id BIGINT NOT NULL REFERENCES projects(project_id)
```

Each **join/invitation instance** gets its own `membership_id`. Log, permission, or approval tables can use a stable foreign key pointing to that exact participation.

However, **adding `membership_id` alone does not prevent creating two active memberships for the same pair**. A dedicated business uniqueness constraint is required.

### 5.3. Two Kinds of Uniqueness Not to Confuse

| Key/Constraint | Question Resolved |
|---|---|
| `PRIMARY KEY(membership_id)` | Which **participation instance** is this? |
| `UNIQUE(user_id, project_id)` | Can the user–project pair **have only one row in the entire table**? |
| Partial unique index on the pair for open statuses | Can the user–project pair **not have two open participations simultaneously**? |
| `UNIQUE(membership_id, event_key)` on the event table | Was an event for this membership recorded twice under the same request ID? |

If you want to preserve both ended participations and new re-joinings, generally **do not** apply `UNIQUE(user_id, project_id)` across the whole table.

### 5.4. Natural Keys Must Be Stable

User codes and project codes carry business meaning, yet can change due to policy or external sources. FKs should generally reference stable IDs, using `UNIQUE` to protect business codes. Never use full names or project titles as relational keys.

## 6. Membership Lifecycle: Not Just "Present or Absent"

This lesson selects an illustrative lifecycle:

| `membership_status` | Meaning | `joined_at` | `ended_at` |
|---|---|---|---|
| `invited` | Invited, not yet accepted | `NULL` | `NULL` |
| `active` | Accepted, currently has access | Has value | `NULL` |
| `suspended` | Joined, but access temporarily suspended | Has value | `NULL` |
| `ended` | Participation ended after having joined | Has value | Has value |
| `cancelled` | Invitation cancelled before joining | `NULL` | Has value |

Here, `ended_at` on `cancelled` is interpreted as **the invitation closing time**, not the departure time of an active membership. If the problem needs to distinguish those two concepts more sharply, naming it `closed_at` or separating ending timestamps by type is cleaner.

### 6.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> invited: create invitation
    invited --> active: accept
    invited --> cancelled: cancel/expire invitation
    active --> suspended: suspend access
    suspended --> active: restore
    active --> ended: leave project
    suspended --> ended: terminate membership
    ended --> [*]
    cancelled --> [*]
```

**Not every organization shares the exact same lifecycle.** For example, someone added directly might start in `active`; an expired invitation might have a distinct `expired` status; a paused project might affect members collectively without altering each membership row. In real design, agree on states and transitions with business requirements.

### 6.2. Two Concepts: "Open" and "Active"

In this example:

- **Open membership:** `invited`, `active`, `suspended`. The system has not closed the participation/invitation yet; there should not be **two open memberships for the same user–project pair**.
- **Active membership:** **only** `active`, carrying permissions according to the current role.

Never equate "open" with "authorized," because `invited` has not accepted yet and `suspended` is temporarily blocked.

### 6.3. Rejoining

A person previously had membership `M10` with status `ended`. When invited back, the system creates a new membership `M23`:

```text
User U001 — Project P-OPS
M10: invited=2026-09-01; joined=2026-09-02; ended=2026-11-02
M23: invited=2026-12-05; joined=NULL; ended=NULL; status=invited
```

Then **two historical rows with the same `user_id` and `project_id` are valid**, provided only one row is **open**. `membership_id` distinguishes events, grants, and reports for each instance.

## 7. PostgreSQL: Complete Hands-On Schema

Run the statements below in an **empty learning database**. They cover the endpoint tables, junction table, event table, and important indexes. The earlier snippets were standalone illustrations; do not create those hypothetical tables before running this section.

### 7.1. Endpoint Tables

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
        CHECK (char_length(btrim(display_name)) > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL CHECK (char_length(btrim(title)) > 0),
    archived_at TIMESTAMPTZ
);
```

These are independent entities; users are not deleted just for leaving one project, and projects are not deleted just because they temporarily have no members.

### 7.2. Junction Table with Identity and Invariants

```sql
CREATE TABLE project_memberships (
    membership_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL
        REFERENCES app_users(user_id) ON DELETE RESTRICT,
    project_id BIGINT NOT NULL
        REFERENCES projects(project_id) ON DELETE RESTRICT,

    role TEXT NOT NULL
        CHECK (role IN ('owner', 'editor', 'viewer')),
    membership_status TEXT NOT NULL
        CHECK (membership_status IN (
            'invited', 'active', 'suspended', 'ended', 'cancelled'
        )),

    invited_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    joined_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,

    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT ck_membership_status_times CHECK (
        (
            membership_status = 'invited'
            AND joined_at IS NULL
            AND ended_at IS NULL
        )
        OR
        (
            membership_status IN ('active', 'suspended')
            AND joined_at IS NOT NULL
            AND joined_at >= invited_at
            AND ended_at IS NULL
        )
        OR
        (
            membership_status = 'ended'
            AND joined_at IS NOT NULL
            AND joined_at >= invited_at
            AND ended_at IS NOT NULL
            AND ended_at >= joined_at
        )
        OR
        (
            membership_status = 'cancelled'
            AND joined_at IS NULL
            AND ended_at IS NOT NULL
            AND ended_at >= invited_at
        )
    )
);
```

Role of each constraint:

- `PRIMARY KEY(membership_id)`: identifies **one specific** participation instance.
- `FOREIGN KEY(user_id)` and `FOREIGN KEY(project_id)`: prevent orphan memberships.
- `NOT NULL` and `CHECK`: reject out-of-domain statuses/roles, verify consistency between status and timestamps.
- `version`: supports **optimistic locking** when two actors edit the record concurrently; **does not auto-increment** if the application forgets to update it.
- `updated_at`: only defaults at creation; does not auto-update on every `UPDATE` without additional logic.

These constraints protect **the validity of a stored row**, but do not check every **transition edge**. For instance, they cannot tell whether `ended → active` is allowed if someone directly resets `ended_at` to `NULL`. Business workflows must enforce transitions and restrict direct table writes.

### 7.3. Forbidding Two Open Links for the Same Pair

```sql
CREATE UNIQUE INDEX uq_open_membership_per_user_project
ON project_memberships (user_id, project_id)
WHERE membership_status IN ('invited', 'active', 'suspended');
```

This is a PostgreSQL **partial unique index**:

- Two `active` rows with the same `(user_id, project_id)` are rejected.
- An `invited` row and a `suspended` row with the same pair are also rejected because **both are open**.
- Multiple past `ended` or `cancelled` rows are permitted for the same pair.
- After the old record transitions from `active` to `ended`, the system can create a **new invitation**, provided no other open row exists.

Because both FKs are `NOT NULL`, edge cases of `NULL` comparison in unique indexes are avoided. **Do not change this to a table-wide `UNIQUE(user_id, project_id)`** if past participations must be retained.

### 7.4. Membership Events Table

```sql
CREATE TABLE membership_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    membership_id BIGINT NOT NULL
        REFERENCES project_memberships(membership_id) ON DELETE RESTRICT,
    actor_user_id BIGINT
        REFERENCES app_users(user_id) ON DELETE RESTRICT,

    event_type TEXT NOT NULL
        CHECK (event_type IN (
            'invited', 'activated', 'suspended', 'resumed',
            'ended', 'cancelled', 'role_changed'
        )),

    from_status TEXT,
    to_status TEXT,
    from_role TEXT,
    to_role TEXT,

    event_key TEXT NOT NULL,
    reason TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_membership_event_request
        UNIQUE (membership_id, event_key)
);
```

The `membership_events` table is **illustrative**:

- One membership has many events; each event belongs to exactly one membership.
- `event_key` identifies an operation **within the membership's scope**, helping detect duplicate submissions **if the caller generates stable keys**.
- `actor_user_id` can be `NULL` for automated/system events; if multiple actor types must be distinguished, design an `actor_type` and appropriate source tracking.
- `from_status`/`to_status` and `from_role`/`to_role` record changes; `role_changed` may leave status unchanged.

**Warning:** `UNIQUE(membership_id, event_key)` only prevents two events with the same key on a single membership. It **does not guarantee an external request cannot create two distinct memberships**. If idempotency is needed from membership creation itself, you need a unique request key at the chosen scope—for example a command/invitation table holding `(project_id, external_request_id)` protected by `UNIQUE`.

### 7.5. Indexes Serving Common Queries

```sql
CREATE INDEX idx_membership_project_status
ON project_memberships (project_id, membership_status, membership_id);

CREATE INDEX idx_membership_user_history
ON project_memberships (user_id, project_id, invited_at DESC);

CREATE INDEX idx_membership_events_history
ON membership_events (membership_id, occurred_at, event_id);
```

Additional indexes do not replace FKs or status constraints. With real data loads, measure using `EXPLAIN (ANALYZE, BUFFERS)`; avoid creating excessive rarely-used indexes since indexes add update overhead.

## 8. Loading Sample Data to Observe the Lifecycle

### 8.1. Users and Projects

```sql
INSERT INTO app_users (user_code, display_name)
VALUES
    ('U001', 'Lan'),
    ('U002', 'Minh'),
    ('U003', 'Hoa');

INSERT INTO projects (project_code, title)
VALUES
    ('P-CRM', 'Quản lý khách hàng'),
    ('P-OPS', 'Vận hành nội bộ');
```

### 8.2. Participations in Various States

The statement does not rely on assuming `user_id = 1` or `project_id = 1`: business codes are used to look up database-generated IDs.

```sql
INSERT INTO project_memberships
    (user_id, project_id, role, membership_status,
     invited_at, joined_at, ended_at)
SELECT
    u.user_id,
    p.project_id,
    v.role,
    v.membership_status,
    v.invited_at::TIMESTAMPTZ,
    v.joined_at::TIMESTAMPTZ,
    v.ended_at::TIMESTAMPTZ
FROM (
    VALUES
        ('U001', 'P-CRM', 'owner',  'active',
         '2026-10-01 09:00:00+07', '2026-10-01 09:20:00+07', NULL),
        ('U002', 'P-CRM', 'editor', 'invited',
         '2026-12-10 11:00:00+07', NULL, NULL),
        ('U003', 'P-CRM', 'viewer', 'suspended',
         '2026-11-01 09:00:00+07', '2026-11-01 09:30:00+07', NULL),
        ('U001', 'P-OPS', 'editor', 'ended',
         '2026-09-01 09:00:00+07', '2026-09-02 09:00:00+07',
         '2026-11-02 16:00:00+07'),
        ('U001', 'P-OPS', 'editor', 'invited',
         '2026-12-05 10:00:00+07', NULL, NULL),
        ('U002', 'P-OPS', 'viewer', 'cancelled',
         '2026-11-10 10:00:00+07', NULL, '2026-11-11 10:00:00+07')
) AS v(
    user_code, project_code, role, membership_status,
    invited_at, joined_at, ended_at
)
JOIN app_users AS u ON u.user_code = v.user_code
JOIN projects AS p ON p.project_code = v.project_code;
```

Sample data table, expressed by codes:

| User | Project | Role | Status | Meaning |
|---|---|---|---|---|
| U001 – Lan | P-CRM | owner | active | Joined, currently authorized |
| U002 – Minh | P-CRM | editor | invited | Pending invitation acceptance |
| U003 – Hoa | P-CRM | viewer | suspended | Joined, access temporarily suspended |
| U001 – Lan | P-OPS | editor | ended | Past participation ended |
| U001 – Lan | P-OPS | editor | invited | Invited back for a new instance |
| U002 – Minh | P-OPS | viewer | cancelled | Old invitation cancelled |

**Observation:** Lan has **two rows for the same User–Project P-OPS pair**. That is valid because one row is `ended` and one is `invited`; the partial unique index forbids *two open rows*, not *rejoining history*.

The sample dataset stores **state snapshots**, without populating corresponding events in `membership_events`. In real systems, define a log synchronization policy or clearly mark events imported from legacy snapshots so an empty log table is not misread as "zero prior activity."

## 9. Querying Current State Without Mixing History

### 9.1. Listing Members Who Actually Have Access

```sql
SELECT
    p.project_code,
    u.user_code,
    u.display_name,
    pm.role,
    pm.joined_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE pm.membership_status = 'active'
ORDER BY p.project_code, u.user_code;
```

From the sample data, only **Lan – P-CRM** appears. Minh (`invited`) and Hoa (`suspended`) are **not** treated as having normal access.

### 9.2. Finding Pending Invitations

```sql
SELECT
    p.project_code,
    u.user_code,
    pm.membership_id,
    pm.invited_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE pm.membership_status = 'invited'
ORDER BY pm.invited_at, pm.membership_id;
```

Result includes **Minh – P-CRM** and **Lan – P-OPS**. An old `cancelled` invitation will no longer appear here.

### 9.3. Viewing All Participations of a Pair

```sql
SELECT
    pm.membership_id,
    pm.membership_status,
    pm.invited_at,
    pm.joined_at,
    pm.ended_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE u.user_code = 'U001'
  AND p.project_code = 'P-OPS'
ORDER BY pm.invited_at, pm.membership_id;
```

The query returns **two distinct memberships**: one ended instance and one open invitation. Using `SELECT DISTINCT user_id, project_id` would **lose information about how many times they participated**.

### 9.4. Aggregating by Status, Keeping Projects Without Members

```sql
SELECT
    p.project_code,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'active'
    ) AS active_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'invited'
    ) AS invited_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'suspended'
    ) AS suspended_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status IN ('ended', 'cancelled')
    ) AS closed_count
FROM projects AS p
LEFT JOIN project_memberships AS pm
    ON pm.project_id = p.project_id
GROUP BY p.project_id, p.project_code
ORDER BY p.project_code;
```

On sample data:

| Project | active_count | invited_count | suspended_count | closed_count |
|---|---:|---:|---:|---:|
| P-CRM | 1 | 1 | 1 | 0 |
| P-OPS | 0 | 1 | 0 | 2 |

Using `COUNT(pm.membership_id)` safely avoids counting **a dummy row with `NULL` right-side columns** produced by `LEFT JOIN` when a project has no memberships yet. `COUNT(*)` after `LEFT JOIN` would count that row.

## 10. State Transitions Must Be Controlled as Transactions

A table with its own lifecycle does not just hold `status`; the application must know **which paths are valid**, who can execute them, and when evidence must be saved.

For example, "Minh accepts the P-CRM invitation" requires:

1. Finding **the exact `membership_id` of the invitation**, rather than updating every row matching the pair.
2. Checking current status is `invited` and the acting user is authorized.
3. Updating `membership_status` to `active`, setting `joined_at`, and incrementing `version`.
4. Writing an `activated` event tied to that exact membership.
5. Treating the whole change as **one transaction**: if updating state and recording the event do not both succeed, roll back.

### 10.1. Parameterized SQL Pattern with Version Check

Below is a **statement for a PostgreSQL driver supporting parameters `$1`, `$2`, ...**; it is not a standalone `psql` script with unbound parameters.

```sql
BEGIN;

WITH changed AS (
    UPDATE project_memberships
    SET membership_status = 'active',
        joined_at = now(),
        version = version + 1,
        updated_at = now()
    WHERE membership_id = $1
      AND membership_status = 'invited'
      AND version = $2
    RETURNING membership_id
)
INSERT INTO membership_events
    (membership_id, actor_user_id, event_type,
     from_status, to_status, event_key, reason)
SELECT
    membership_id,
    $3::BIGINT,
    'activated',
    'invited',
    'active',
    $4::TEXT,
    'Member accepted invitation'
FROM changed;

-- Application must verify INSERT created exactly 1 event.
-- If 0: no invitation found at expected version => ROLLBACK.
-- If 1: can COMMIT when all other rules also PASS.

COMMIT;
```

At the application level:

- `$1` is `membership_id`; `$2` is the previously read version; `$3` is the actor; `$4` is the event request key.
- If the transaction hits a `UNIQUE` error, deadlock, or other error, **never** return success before knowing the commit succeeded.
- If `UPDATE` matches **0 rows**, do not treat acceptance as successful; the membership may have changed, expired, or have a stale version.
- If the event duplicates `(membership_id, event_key)`, the statement fails and the transaction rolls back. Do not automatically switch to `DO NOTHING` and assume the retry matches the original request.

The database guarantees **atomicity within the same transaction**. It does not decide by itself who may accept an invitation or which owner may change roles; authorization must be enforced in the business layer or a correspondingly designed database layer.

### 10.2. Prevent Arbitrary Backward Transitions

An `UPDATE` without status conditions could change `ended → active` while clearing `ended_at`; a single-row `CHECK` constraint would still pass if all resulting columns fit `active`.

If the business considers `ended` the end of a **participation instance**, the proper way is creating a **new membership** after ending, not "resurrecting" a historical row. Guard state transitions via services, stored procedures, or restricted write permissions.

### 10.3. Role Changes Belong to the Membership, Not the User

Lan can be `owner` in P-CRM and `editor` in P-OPS. When a role changes:

- Change `role` only on the open membership of the right project.
- Increment `version` and update `updated_at`.
- Record a `role_changed` event with `from_role` and `to_role` if auditing is needed.
- Do not change global User permissions when the business only changes a role within one Project.

A rule like **"a project must always have at least one active owner"** is not guaranteed by `CHECK(role IN (...))` because it spans **multiple rows**. Transactions/locks or advanced database logic are needed to handle two owners concurrently demoting each other or leaving.

## 11. Concurrent Writes and Uniqueness of Open Links

### 11.1. Why Pre-Checking in the Application Is Not Enough

Two administrators invite Minh to the same project concurrently:

```mermaid
sequenceDiagram
    participant A as Admin A
    participant B as Admin B
    participant DB as PostgreSQL

    A->>DB: SELECT open membership exists?
    DB-->>A: Not found
    B->>DB: SELECT open membership exists?
    DB-->>B: Not found
    A->>DB: INSERT membership invited
    DB-->>A: Success
    B->>DB: INSERT membership invited
    DB-->>B: Unique violation (23505)
```

Without `uq_open_membership_per_user_project`, both inserts can succeed; the system ends up with **two open invitations** for the same user and project.

**The partial unique index protects the invariant at the database**, even when two transactions both read "not found" before writing. The application must still handle `23505` per business rules: return the existing record, report a duplicate invitation, or ask the user to inspect current status.

### 11.2. Rejoining After Previous Participation Ended

Suppose Lan has an old `ended` membership. A new `invited` row can be added because the partial index ignores `ended` rows. Still, if another worker also creates a new invitation concurrently, only one **open** row for that pair is allowed.

**Do not `DELETE` the old membership just to permit creating a new one.** That destroys history and can leave referencing logs/grants orphaned. Use closed statuses and a unique index scoped to open statuses.

### 11.3. Optimistic Locking Does Not Replace a Unique Index

`WHERE membership_id = $1 AND version = $2` prevents two updates on **the same row** from silently overwriting each other. However, if two requests try to **insert two new rows**, there is no shared row yet for checking `version`. A unique index on the FK pair across open statuses solves **cross-row invariants**.

The two mechanisms address different problems and often work together.

### 11.4. Transitioning and Creating New in One Transaction

When "ending the current membership and immediately re-inviting" is needed, coordinate the steps in one transaction if the business action is atomic:

1. Locate the exact open membership.
2. Check permissions and closing rules; update status to `ended` (if joined) or `cancelled` (if only invited).
3. Insert the ending/cancellation event.
4. Insert the new `invited` membership and invitation event.
5. Commit if all succeed; rollback if any step violates constraints.

If events are published to external notification or search services, use a reliable mechanism like an **outbox** so an email is never sent for a rolled-back transaction.

## 12. History: Current Snapshot vs. Event Log

A membership table containing current `status`, `invited_at`, `joined_at`, and `ended_at` provides the **key milestones** of a participation. However, it cannot tell you:

- During this participation, how many times was access suspended?
- Who changed the role from `viewer` to `editor` and when?
- What reason justified restoring access?
- Which update attempts failed or were retried?

That is why an event table is valuable.

### 12.1. A State-Change Event

```sql
INSERT INTO membership_events
    (membership_id, actor_user_id, event_type,
     from_status, to_status, event_key, reason)
SELECT
    pm.membership_id,
    actor.user_id,
    'suspended',
    'active',
    'suspended',
    'suspend-U001-P-CRM-20261215',
    'Suspended per administrative request'
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
JOIN app_users AS actor ON actor.user_code = 'U003'
WHERE u.user_code = 'U001'
  AND p.project_code = 'P-CRM'
  AND pm.membership_status = 'active';
```

**The snippet above only illustrates the event record structure, not a complete state transition.** If run alone, it logs a `suspended` event while the membership stays `active`, making log and snapshot diverge. In a real system, updating the membership and inserting the event **must share a transaction**, and actor permissions must be verified (e.g., a suspended person must not grant themselves invalid privileges).

### 12.2. History Should Not Be Inferred from `updated_at`

`updated_at` is overwritten on every update. It is a **last-modified marker**, not an event list. If auditing is required, store **event_id**, **membership_id**, actor, timestamp, reason, before/after values, request ID, and optionally transaction ID per audit rules.

Depending on sensitivity, consider event log immutability, write/delete permissions, long-term retention, privacy, and reconciliation. An event table that the application can freely edit or delete is not automatically a tamper-proof audit log.

### 12.3. Current Status and Event History Need Reconciliation

Checks you can run:

- Membership is `active` without an `activated` event in the new system: possibly from snapshot import, or a logging bug.
- Event `ended` exists while membership is still `active`: risk of non-atomic transactions or bad import.
- Two events with the same `event_key`: inspect idempotency handling.
- `ended_at` earlier than `joined_at`: domain violation; blocked by `CHECK` in the schema.

Do not assume the event log was complete if the system did not enforce it from day one. When legacy data lacks history, document **the provenance and limitations of reconstructed data**.

## 13. Time Validity: Is Only One Open Membership Enough?

`uq_open_membership_per_user_project` prevents **two open rows**, yet **does not check whether historical intervals overlap**.

For instance, due to bad historical data import:

```text
M01: user=U001, project=P-CRM, joined=01/10, ended=20/10
M02: user=U001, project=P-CRM, joined=15/10, ended=31/10
```

Both have status `ended`, so they **fall outside the partial unique index**. However, if business rules state "a person can have only one effective participation period at any moment," those two intervals **conflict during Oct 15–20**.

### 13.1. Distinguishing Three Types of Temporal Rules

| Rule | Suitable Tool |
|---|---|
| At most one **open** membership | Partial unique index on open statuses |
| No two memberships with **overlapping effective intervals**, even in history | Interval checks in transactions or an exclusion constraint in PostgreSQL when the model fits |
| Fetching **the membership active at time T** | Half-open interval `[start, end)` queries and status logic |

PostgreSQL supports range types like `tstzrange` and `EXCLUDE USING gist` (typically requiring the `btree_gist` extension for equality on integer keys) to enforce non-overlapping intervals per key pair. However, this is an **additional design** requiring clear definitions of effective timestamps:

- Is an `invited` invitation considered an "effective membership"?
- Does `suspended` still occupy a participation period?
- Can two invitations overlap before acceptance?
- Is the end boundary inclusive or exclusive?

Do not attach an exclusion constraint onto `invited_at` and `ended_at` without answering those questions. You can add `valid_from`, `valid_to` with a **`[start, end)`** convention to avoid collisions at boundary timestamps between back-to-back periods.

### 13.2. When You Need "Role at Time T"

If a membership can change `role` multiple times, the current `role` column **does not tell you** the role at a past timestamp. To reconstruct historical permissions, you need a reliable event log or a `membership_role_periods` version table with non-overlapping effective intervals.

This is especially important for authorization, auditing, and billing based on days a member held a role.

## 14. Deletion, Retention, and History Accountability

Not every N:M link should have its junction row deleted when a user clicks "leave."

| Situation | Commonly Considered Behavior | Reason |
|---|---|---|
| Tags attached to an article, no history needed | `DELETE` join row | Link only represents current state |
| Active membership needing proof of participation | `UPDATE status='ended'` | Retains participation period and events |
| Unaccepted invitation that was revoked | `UPDATE status='cancelled'` | Distinguishes "never invited" from "invited then cancelled" |
| Order line in a finalized transaction | Do not arbitrarily physically delete | Preserves quantity, purchase price, and reconciliation history |
| Archived project | Restrict actions/access while keeping references | Do not automatically wipe all history |

In the illustrative schema, `ON DELETE RESTRICT` protects User and Project while memberships exist. That is a history-preserving choice; if regulations mandate deleting personal data, build a **dedicated workflow** combining anonymization, scoped deletion, mandatory retention, and controlled FK adjustments.

### 14.1. When Might `ON DELETE CASCADE` Be Reasonable?

For pure join tables without history, deleting an endpoint object may reasonably cascade to delete join rows. However, for memberships carrying audit events, `CASCADE` from Project to all memberships could wipe out history. Choose FK actions by **data lifecycle**, not habit.

### 14.2. Soft Delete Does Not Mean Business Termination

A `deleted_at` column marks a record hidden/deleted; `ended_at` marks **when the participation ended**. The two concepts can differ. Avoid overloading one column for both meanings if the system must distinguish them.

If using `status='ended'`, specify clearly who can still view those records, when permissions are revoked, and whether all edits after ending must be blocked.

## 15. Invariants and What Goes Beyond a Single Row

Constraints can be grouped into two layers:

**Row-level or key-level invariants:**

- `NOT NULL` for User/Project, role, status.
- `CHECK` for role domain and consistency between status and timestamps.
- `FOREIGN KEY` to prevent orphan links.
- Partial unique index for at most one open membership per pair.

**Cross-row or cross-process invariants:**

- A project always has at least one active owner.
- A User has no two overlapping historical membership intervals.
- Only an `owner` may change an `owner` role.
- If a project is archived, no new invitations may be created.
- Every state transition must have a corresponding log event.
- One API request must not create two invitations if retried after a network error.

A single-row PostgreSQL `CHECK` is unsuitable for arbitrarily inspecting other rows. Cross-row invariants require **transactions, locks, appropriate isolation levels, supporting indexes, triggers/procedures, or application architecture**. Design carefully so two concurrent transactions cannot both see "another owner still exists" and simultaneously remove the last owner.

### 15.1. Risk of Updating Status Without Updating Timestamps

Examples of invalid statements:

```sql
-- Invalid per CHECK: active requires joined_at.
UPDATE project_memberships
SET membership_status = 'active'
WHERE membership_status = 'invited';

-- Invalid per CHECK: ended requires ended_at.
UPDATE project_memberships
SET membership_status = 'ended'
WHERE membership_status = 'suspended';
```

These intentionally demonstrate errors; do not use them in environments with protected data. Status and timestamps must be updated **in sync and conditionally**.

### 15.2. Constraints Do Not Prove the Whole Story

An `active` row with a valid `joined_at` only proves **the current representation does not violate CHECK**. It does not prove:

- The user actually clicked accept.
- The invitation was sent to the right address.
- The `owner` role was granted by an authorized administrator.
- Data has synced to caches/authorization services.

Events, user authentication, authorization, logs, and recovery plans are needed. **A correct schema is necessary, not the entirety of business correctness.**

## 16. Indexes and Performance as the Junction Table Grows

A junction table can become the highest-write table: inviting, changing roles, querying member lists, checking permissions on every request, recording events.

Common read paths and indexes:

| Question | SQL Filter | Index That Can Help |
|---|---|---|
| Project member list | `project_id` + `membership_status` | `idx_membership_project_status` |
| Is a User active in a project? | `user_id` + `project_id` + `status='active'` | Partial unique index for open pairs |
| User's participation history | `user_id` + `project_id` + `invited_at` | `idx_membership_user_history` |
| State change log of a membership | `membership_id` + timestamp | `idx_membership_events_history` |
| Count active by project | `project_id`, status filter | Index on project/status or suitable aggregation plan |

PostgreSQL `PRIMARY KEY` and `UNIQUE` create constraint-supporting indexes; **child-side FOREIGN KEYs do not automatically create dedicated indexes**. Extra indexes add `INSERT`, `UPDATE`, and storage costs, so verify against real data and query plans.

### 16.1. Avoid Loading All History to Check Current Permissions

```sql
SELECT EXISTS (
    SELECT 1
    FROM project_memberships
    WHERE user_id = $1
      AND project_id = $2
      AND membership_status = 'active'
) AS can_access;
```

This checks **whether an active link exists** via parameterized SQL that is index-friendly; however, **specific permissions** still depend on `role` and project rules. Do not interpret `EXISTS(active)` as "allowed to perform any action."

### 16.2. Beware of `JOIN` Multiplying Numbers

Joining `projects → project_memberships → membership_events` causes each membership to repeat once per event.

For example, a project has 3 memberships, each with 4 events; `COUNT(pm.membership_id)` after joining events can return **12** instead of **3**. When counting members:

- Count from `project_memberships` before joining events.
- Or use `COUNT(DISTINCT pm.membership_id)` when appropriate.
- Or aggregate each child table into an intermediate set first, then join back to Project.

Do not treat `DISTINCT` as a universal fix for every report: if you want to count **participations** or **events**, choose the right unit of count.

## 17. When the Junction Table Needs Its Own Child Tables

Do not cram all membership-related data into dozens of columns on one table.

Suppose features expand:

- A membership has **multiple login sessions** per project.
- There are **multiple custom permission grants** beyond standard roles.
- There are **multiple suspensions** and notices.
- There are **multiple review/approval requests** with reviewers and reasons.

Then the model can expand:

```mermaid
flowchart TD
    U["User"] --> M["ProjectMembership<br/>identity + current state"]
    P["Project"] --> M
    M --> E["MembershipEvent<br/>0..N"]
    M --> G["MembershipGrant<br/>0..N"]
    M --> R["MembershipReview<br/>0..N"]
```

**Criteria for splitting out child tables:**

1. Can that information have **multiple records** for the same membership?
2. Does it have its own **lifecycle and write permissions**?
3. Do you need **historical auditability** and independent updates?
4. Does it depend on all attributes of the membership or only a subset?
5. Are there sensitive fields needing separate access restrictions and retention periods?

If yes, child tables with an FK to `membership_id` are better than columns `reason_1`, `reason_2` or stuffing event strings into `TEXT`.

### 17.1. A Junction Table Is Not the Place for Everything

Avoid copying `user.display_name` or `project.title` into membership as continuously synced copies unless history requires it. Current attributes belong to the endpoint entities and can be fetched via `JOIN`.

Conversely, if you need to store **the display name at certificate issuance** or **locked-in price on an order line**, a historical snapshot can make sense—name and manage its lifecycle clearly so it is never confused with the current value.

## 18. Applying to Other Domains

### 18.1. Student – Course – Enrollment

`Student ↔ Course` is N:M. If storing only whether currently enrolled, `PRIMARY KEY(student_id, course_id)` may suffice. However, when you need `enrolled_at`, `grade`, `payment_status`, `progress`, `withdrawn_at`, and re-enrollment across terms, **Enrollment** is an associative entity with its own lifecycle.

Key questions:

- Can a student enroll **multiple times in the same course** across different terms?
- If yes, does the key need `term_id` or `enrollment_id` and per-term `UNIQUE` rules?
- Does grade belong to Enrollment or to Student/Course?
- When withdrawing, must grade and payment history be retained?

### 18.2. Order – Product – Order Line

`Order ↔ Product` is N:M. `OrderItem` holds:

- `quantity` belonging to **this product's appearance in the order**.
- `unit_price_at_purchase` as the **locked-in price**, not re-read from Product's current price.
- `discount_amount`, `tax_amount`, `fulfilment_status`, or `returned_quantity` depending on the problem.

If individual line items have separate shipping, return, and exchange workflows, an order line may need an immutable **`order_item_id`** rather than just `(order_id, product_id)`, since the same product can appear on multiple lines under different conditions. Shipping/return events can live in child tables of `OrderItem`.

**Note:** overall order payment status or payment receipts do not naturally belong to each line item; delineate business scope before adding attributes.

### 18.3. Employee – Project – Work Assignment

`Employee ↔ Project` is N:M, yet `Assignment` has `allocation_percent`, `assigned_from`, `assigned_to`, `role`, `approved_by`. Two distinct assignments for the same person–project can be valid across non-overlapping periods.

Then a table-wide `UNIQUE(employee_id, project_id)` is too strict. Determine whether the rule is "at most one **currently effective** assignment" or "total allocation across all projects never exceeds 100%." Total allocation rules cannot be solved by `UNIQUE`; they require transactions and cross-row checks.

### 18.4. User – Permission Group

`User ↔ Group` can be a simple join table if it is only a current group list. If you must audit who granted access, when it expires, and why it was revoked, `GroupMembership` should have an ID, status, `granted_by`, `valid_until`, and dedicated events.

**General lesson:** two models can both look like N:M on an ERD, yet **how one link instance is identified, duplicate rules, and lifecycles** depend on business semantics.

## 19. Migrating from a Simple Join Table to a History-Aware Entity

Suppose a legacy system has `user_project_links(user_id, project_id)` with a composite primary key, without roles or status. We want to migrate to `project_memberships` with IDs, attributes, and history:

### 19.1. Migration Process

1. **Agree on rules:** are old links considered `active`? Are join dates, roles, or inviters known?
2. **Preserve provenance:** if true `joined_at` is unknown, do not fabricate it as the current timestamp; use a column/source clearly recording `legacy_imported_at` and an appropriate status model.
3. **Create the new schema:** membership table and proper constraints/uniques.
4. **Controlled backfill:** map each old pair to a new membership ID; do not duplicate or drop links.
5. **Migrate FKs from related tables:** if child tables previously referenced two FKs, consider adding `membership_id` and reconciling.
6. **Sync during transition:** if the app still writes to the old table, use a strategy preventing data drift during backfill.
7. **Switch read/write paths:** retest permissions, link counts, history, and error handling.
8. **Stop old write paths and monitor:** only drop old tables/columns according to plan after data and apps stabilize.

### 19.2. Do Not Fabricate Historical Data

If the old table only stored "Lan currently belongs to P-CRM," **you cannot deduce with certainty** what day Lan was invited, who invited her, or how many times she was suspended. Filling migration time into `joined_at` creates fake history.

Options:

- Store `source = 'legacy'` and `imported_at` separately.
- Allow unknown `joined_at` if the schema is intentionally adjusted to support legacy data validly.
- Preserve the source snapshot along with its data limitations.
- Do not synthesize fake `activated` events without evidence of real events.

**The learning schema in Section 7 intentionally requires `active` rows to have `joined_at`.** Therefore, to import legacy data lacking dates, **design a migration plan that satisfies the constraints or intentionally adjust the schema**, rather than bypassing `CHECK` with random dates.

## 20. Common Design Mistakes

| Mistake | Consequence | Proper Design |
|---|---|---|
| Treating a junction table as just two FKs despite roles, statuses, history | Cannot distinguish participations or trace changes | Model `Membership`/`Enrollment` as an associative entity |
| Putting `role` inside `app_users` | One person gets only one role across all projects | Put `role` in membership per project |
| Using `PRIMARY KEY(user_id, project_id)` when rejoining and history are needed | Cannot store two links for the same pair | Dedicated ID or key with an appropriate time/attempt dimension |
| Using `membership_id` but forgetting open-link uniqueness constraint | Can have two open invitations/active links for the same pair | Partial unique index or equivalent mechanism |
| Immediately deleting all `ended` rows | Loses audit and history data | Keep closed statuses per retention policy |
| Treating `suspended` as `ended` | Loses recoverable suspension information | Define an explicit state machine |
| Treating `invited` as `active` in authorization | People who haven't accepted yet gain access | Grant permissions only when status permits |
| Storing only `updated_at` and calling it auditing | Cannot tell past role/status changes | Event/version table with source details |
| Writing membership and event in two separate transactions | Snapshot and log can drift | Write atomically or via a reliable consistency mechanism |
| `SELECT` first then `INSERT` assuming no duplicates | Race condition on concurrent invitations | Database unique index + conflict handling |
| Using partial unique on open rows and thinking history cannot overlap | `ended` intervals can still overlap | Effective-interval constraints if needed |
| Deleting Project with uncontrolled `CASCADE` | Loses memberships and history | Appropriate delete/retention policy |
| Joining events table and counting memberships with `COUNT(*)` | Over-counts by event count | Count from memberships or pre-aggregate |
| Using `owner` role without protecting the last owner | Can leave a project with no administrator | Transactions + appropriate cross-row checks |

## 21. Practice Exercises with Answers

### Exercise 1 — Join Table or Associative Entity?

A blog system only needs to know which posts have which tags; no need for tag date, who tagged, or history. What should be chosen?

**Answer:** A pure join table `post_tags(post_id, tag_id)` with a composite key usually suffices. Not every N:M needs an event table or state machine.

### Exercise 2 — Where Does the Attribute Belong?

An employee holds role `reviewer` in project A and `developer` in project B. Does `role` belong in the employees table or the junction table?

**Answer:** It belongs in the associative record `EmployeeProjectAssignment`, because the role varies by **employee–project pair**.

### Exercise 3 — Why Is a Composite Key Insufficient?

Lan participated in project P-OPS from September to November and was invited back in December. Why can't `PRIMARY KEY(user_id, project_id)` store both periods?

**Answer:** Both rows share the same key pair, violating the composite primary key. You need a dedicated `membership_id` or a key incorporating an attempt/time dimension, plus a rule preventing duplicate open rows.

### Exercise 4 — Partial Unique Index

With a unique index on `(user_id, project_id)` where status is in `('invited','active','suspended')`, can a user–project pair have both `ended` and `invited`? Can it have two `invited` rows?

**Answer:** `ended` + `invited` **is allowed**; two `invited` rows **are not allowed**. The index constrains the set of **open** rows.

### Exercise 5 — Permission Check

A membership has role `owner` but status `suspended`. Should owner permissions be granted as if `active`?

**Answer:** No. Both **current status** and **role** must be checked. Under this lesson's rules, `suspended` grants no normal permissions even though `role` remains stored.

### Exercise 6 — Timestamps and Status

Is a record with `membership_status='active'` and `joined_at=NULL` valid under `ck_membership_status_times`?

**Answer:** No. Status `active` requires `joined_at IS NOT NULL`, `joined_at >= invited_at`, and `ended_at IS NULL`.

### Exercise 7 — Event Independent of Snapshot

A worker writes an `ended` event successfully, then fails when updating the membership from `active` to `ended`. What can happen to the system?

**Answer:** History says ended while snapshot stays active. Write both the membership change and the event **in the same transaction** so they commit or roll back together.

### Exercise 8 — Optimistic Locking

Two admins both read membership version 4, then submit updates with `WHERE version=4`. Why must affected row count be checked?

**Answer:** One update succeeds and increments version to 5; the other updates **0 rows**. It must report a conflict/re-read per business rules, rather than assuming success.

### Exercise 9 — Over-Counting Due to Join

A membership has 5 events. If you `JOIN membership_events` and then `COUNT(membership_id)`, how many times can this single membership be counted?

**Answer:** It can be counted **5 times** if the `JOIN` produces one result row per event. To count memberships, aggregate on the membership table or use `COUNT(DISTINCT membership_id)` when appropriate.

### Exercise 10 — Two Overlapping Historical Memberships

Two rows for the same user–project are both `ended`, yet their effective periods overlap by a week. Does the partial unique index on open statuses catch this?

**Answer:** No. Both `ended` rows lie outside that index. If historical overlap must be forbidden, add an effective-interval checking mechanism.

### Exercise 11 — Last Owner

A project has two active owners. Two concurrent transactions each plan to demote one owner after checking "another owner still exists." What is the risk?

**Answer:** Both see the condition pass, then both demote, leaving the project with zero owners. Locking/isolation levels and transactional logic or advanced constraints are needed to protect cross-row invariants.

### Exercise 12 — Migration Missing History

A legacy table only has `user_id, project_id`, with no join date. Should we set `joined_at=now()` and claim that is the date the user joined?

**Answer:** No. That is the migration timestamp, not an evidenced join timestamp. Preserve provenance/uncertainty and intentionally adjust the schema or import process.

### Exercise 13 — Order Line with Locked-In Price

A `Product` now sells for 320,000 VND, while an `OrderItem` from last month's order has price 300,000 VND. Which column should historical order value reporting use?

**Answer:** Use `OrderItem.unit_price_at_purchase`/locked-in price, not current `Product.current_price`. The sale price for that purchase belongs to **the Order–Product link**.

## 22. Junction Table Design Decision Checklist

For any N:M relationship, ask:

1. **What does one junction row represent?** A current link, a join instance, a purchase, or an assignment?
2. **Does the relationship have its own attributes?** Role, quantity, locked-in price, status, start/end dates?
3. **Does it have an independent lifecycle?** Invite, accept, suspend, leave, cancel, rejoin?
4. **Can the same pair of FKs appear multiple times over time?**
5. **Should the identifying key** be the FK pair, add an attempt/period dimension, or use a dedicated `membership_id`?
6. **Does the uniqueness rule** apply across all history or only to open records?
7. **Are `NULL` values and statuses** clearly defined and protected by `CHECK` and `NOT NULL`?
8. **Which state transitions** are valid, who may execute them, and must events be recorded in the same transaction?
9. **Are there duplicate-submission or concurrent-write requirements?** How are unique indexes, optimistic locking, idempotency, and error handling designed?
10. **Are there multivalued events/attributes** needing separate child tables?
11. **Are there cross-row requirements** like non-overlapping intervals or retaining the last owner?
12. **When deleting a User/Project**, are memberships and history kept or deleted per policy?
13. **Are current and historical queries** clearly separated; can `JOIN`s multiply counts?
14. **Do indexes** match lookups from both ends, status, and timestamps?
15. **Does legacy data** have sufficient evidence to populate the new status/timestamp columns?
16. **Are privacy and authorization** enforced on read/write paths for junction and event data?

## 23. Key Takeaways

**A junction table with its own attributes and lifecycle is a business entity**, not just a technical table joining two foreign keys. In the `ProjectMembership` example, users and projects are two independent entities; **the participation instance** carries role, status, timestamps, actor, and change history.

Good design must answer three distinguishing questions:

- **Identity:** "Which participation instance does one row represent?" — an independent `membership_id` may be needed to allow rejoining.
- **Uniqueness:** "How many links for the same pair can coexist at the same time?" — often requires a constraint scoped to open statuses, not simply a history-wide `UNIQUE(user_id, project_id)`.
- **Lifecycle:** "Which states can it transition through, via which transactions, and must history be retained?" — requires coordinating `CHECK`, FKs, unique indexes, transactions, optimistic locking, and event logs.

In **DATABASE_FUNDAMENTALS**, this is a key transition from **entity–relationship modeling** to **table design with real-world data integrity**. A solid junction-table decision makes SQL clearer, current and historical queries more accurate, concurrency safer, and extensions toward data warehouses, authorization, or non-relational architectures better grounded.
