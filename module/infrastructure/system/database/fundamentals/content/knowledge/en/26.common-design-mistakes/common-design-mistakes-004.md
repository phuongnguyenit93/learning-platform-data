# Using Display Names or Display Order Numbers as Unstable Identifiers

> **Chapter:** Common Design Mistakes  
> **Scope:** DATABASE_FUNDAMENTALS — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrent access, indexing, and principles for selecting, connecting, and operating data warehouses.

## 1. Why Display Names and Display Order Are Poor Identifiers

A course management system initially had only a few courses. The development team created tables with `course_name` and `display_order` fields, then used names or sequence numbers to link lessons:

| course_name | display_order | lesson_name |
|---|---:|---|
| Cơ sở dữ liệu | 1 | Tổng quan |
| SQL cơ bản | 2 | SELECT và WHERE |
| Thiết kế dữ liệu | 3 | Khóa chính |

The approach looks simple, yet as the product grows, many natural changes occur:

- The course "SQL cơ bản" is renamed to "Truy vấn SQL".
- A new course is inserted in second place; subsequent items are renumbered.
- Two courses in different programs share the name "Nhập môn".
- Content is translated into English, Japanese, or Vietnamese; display names vary by language.
- Administrators reorder lessons.
- A course is hidden and later reopened.
- Data is imported from another system where names or order numbers follow different conventions.

If `course_name` or `display_order` is used as a reference key, a presentation change can break relationships, APIs, bookmarks, reports, and historical data.

**Identity answers "which object is this?"; display name answers "what should this object be called?"; display order answers "where should this object be placed?"** These three questions have different lifecycles and change rules.

A good design assigns each entity a stable identifier, then stores names, labels, slugs, and ordering as attributes that can change as needed.

### Learning Objectives

After this lesson, you can:

1. Distinguish identity, business key, display name, slug, and display order.
2. Explain why names, emails, titles, sequence numbers, and list positions are usually not stable keys.
3. Choose a surrogate key, natural key, or composite key based on context.
4. Design primary keys, foreign keys, and unique constraints with the right scope.
5. Handle renames, translations, reordering, and structural changes without breaking references.
6. Design APIs, URLs, and events independent of presentation labels.
7. Migrate data from legacy systems that use names or order numbers as keys.
8. Detect and prevent reference bugs caused by unstable identifiers.

## 2. Distinguishing Identity from Descriptive Attributes

A record often contains multiple values that look like identifiers, yet they carry different meanings.

| Component | Purpose | Mutable? | Use as Primary Reference? |
|---|---|---|---|
| Internal ID | Identifies the record inside the system | Should not change during record lifecycle | Yes |
| Business key | Identifies according to business rules | Domain-dependent; may change or be reassigned | Possibly, if genuinely stable |
| External ID | Identifier from an external system | Per source contract | Possibly, within source scope |
| Display name | Human-readable display name | Yes | No |
| Slug | URL-friendly string | Can change | Should not be the sole identity |
| Display order | Presentation position in a list | Yes | No |
| Description | Descriptive text | Yes | No |
| Status | Lifecycle state | Yes | No |

For example, a course can be represented as:

~~~text
course_id       = 8f2d...          -- stable identity
course_code     = DB-FUND-01      -- business code
display_name    = Cơ sở dữ liệu   -- Vietnamese label
slug            = co-so-du-lieu   -- friendly path
display_order   = 3               -- current position
status          = PUBLISHED       -- current status
~~~

If the course is renamed, `course_id` remains unchanged. If reordered, `display_order` changes. If the slug changes, the old URL can be redirected. None of these changes creates a new course.

## 3. Display Names Change for Many Valid Reasons

Names are usually designed for humans to read, search, and understand. Therefore, they can change without changing the object's identity.

### 3.1. Fixing Errors and Improving Content

Initial names may contain typos, missing diacritics, inconsistencies, or fail to reflect content accurately. Fixing a name is a normal editorial action.

Examples:
- "He quan tri co so du lieu" to "Hệ quản trị cơ sở dữ liệu".
- "SQL Basic" to "SQL cơ bản".
- "Bài 1" to "Tổng quan về bảng và khóa".

If the name is the primary key, fixing a text typo forces updating every related foreign key and reference.

### 3.2. Multilingual Support

One entity can have multiple labels:

| course_id | locale | display_name |
|---|---|---|
| C-100 | vi | Cơ sở dữ liệu |
| C-100 | en | Database Fundamentals |
| C-100 | ja | データベース基礎 |

Localized names are translations of the same entity. You should not create three course identities just because there are three display names.

A common model:

~~~sql
CREATE TABLE courses (
    course_id UUID PRIMARY KEY,
    course_code TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE course_translations (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    locale TEXT NOT NULL,
    display_name TEXT NOT NULL,
    description TEXT,
    PRIMARY KEY (course_id, locale)
);
~~~

`course_id` identifies the course. The pair `(course_id, locale)` identifies a translation in a given language.

### 3.3. Names Can Collide

Two people can share the same name; two products can share a commercial name; two classes in different terms can share the same name. Names are not globally unique across a system.

If searching by name is needed, create an appropriate index. If ensuring name uniqueness within a scope is needed, define that scope and use a dedicated constraint. Do not turn a search requirement into identity.

### 3.4. Names May Contain Characters Unsuited for Keys

Names may include Vietnamese diacritics, punctuation, whitespace, emoji, combining Unicode characters, slashes, or characters with escaping rules. Using names as keys complicates URL encoding, comparison, normalization, and integration.

## 4. Display Order Numbers Are Not IDs

An order number typically represents relative position, not identity.

Example lesson list:

| lesson_id | title | display_order |
|---|---|---:|
| L-101 | Giới thiệu | 1 |
| L-102 | Bảng và cột | 2 |
| L-103 | Khóa chính | 3 |

If a lesson "Kiểu dữ liệu" is inserted at position two, subsequent lessons may be renumbered:

| lesson_id | title | new display_order |
|---|---|---:|
| L-101 | Giới thiệu | 1 |
| L-104 | Kiểu dữ liệu | 2 |
| L-102 | Bảng và cột | 3 |
| L-103 | Khóa chính | 4 |

`lesson_id` does not change; only `display_order` changes. Bookmarks, learning progress, quiz results, and references to lessons must rely on `lesson_id`.

### 4.1. Do Not Use Array Positions as Identifiers

An API might return:

~~~json
{
  "lessons": [
    {"title": "Giới thiệu"},
    {"title": "Bảng và cột"},
    {"title": "Khóa chính"}
  ]
}
~~~

If the client saves "lesson #2", once the list is reordered, the second position points to a different lesson. The API should return explicit IDs:

~~~json
{
  "lessons": [
    {"lessonId": "L-101", "title": "Giới thiệu", "displayOrder": 1},
    {"lessonId": "L-102", "title": "Bảng và cột", "displayOrder": 2},
    {"lessonId": "L-103", "title": "Khóa chính", "displayOrder": 3}
  ]
}
~~~

The client keeps `lessonId` for referencing; `displayOrder` is used only for presentation.

### 4.2. Order Numbers Can Be Reused

After deleting the item at position 2, the system might:
- Leave position 2 vacant.
- Renumber subsequent positions.
- Insert a new item at position 2.

In all three cases, the number 2 no longer identifies the same object. This clearly indicates it is a sorting attribute.

### 4.3. Distinguishing ID-Generating Sequences from Display Order

A `BIGINT GENERATED ... AS IDENTITY` column or sequence can provide stable surrogate keys. Even though values generally increase, they are neither business order nor display order:
- Gaps can occur due to rollbacks or ID allocation before a transaction fails.
- Concurrent transactions may receive IDs in a different order than commit time.
- Data imports may keep old IDs or assign new ones.
- IDs are not necessarily contiguous and should not be used to infer position.

Using a sequence to generate identity is valid. Using display order numbers directly or assuming contiguous auto-incrementing IDs represent position is a design mistake.

## 5. Primary Keys and Surrogate Keys

A surrogate key is a system-generated identifier carrying no direct business meaning. Examples include UUID, `BIGINT IDENTITY`, or an application-generated ID.

~~~sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    status TEXT NOT NULL
);
~~~

In this example:
- `course_id` identifies the record.
- `course_code` is the business code, unique within the current scope.
- `display_name` is an editable label.
- `display_order` is a changeable position.
- `status` is the lifecycle state.

### 5.1. Benefits

Surrogate keys are useful when:
- Names and business attributes can change.
- An entity has multiple names or multiple locales.
- Data sources have unstable business keys.
- Compact references from multiple tables are needed.
- Data needs to be ingested from multiple systems.
- You want to decouple internal identity from external coding rules.

### 5.2. Surrogate Keys Do Not Replace Unique Constraints

A unique `course_id` does not stop two courses from having the same `course_code` if business rules require unique codes. A separate constraint is required:

~~~sql
ALTER TABLE courses
ADD CONSTRAINT uq_courses_course_code UNIQUE (course_code);
~~~

Likewise, a surrogate key does not automatically prevent duplicate business entities. Identity and business uniqueness are two separate requirements.

### 5.3. `BIGINT` or `UUID`?

| Criterion | `BIGINT` identity | `UUID` |
|---|---|---|
| Size | Usually smaller | 16 bytes in binary form |
| ID generation | Usually requires database/sequence or allocator | Can be generated on client/service |
| Predictability | Easy to guess if sequential | Harder to guess depending on version/generation |
| Multi-source integration | May require ID partitioning | Convenient for independent generation |
| Index locality | Increasing values usually have good locality | Depends on UUID type and generation method |
| Display | Shorter | Longer |

There is no single default choice for every system. Choose based on distributed ID generation needs, integration capability, index size, security, and operational tooling. Whichever type you choose, never use an ID as a secret or an authorization mechanism.

## 6. Natural Keys and Business Keys

A natural key is an attribute or combination of attributes that already carries meaning in the domain and can identify an entity. Examples:
- ISBN code within publishing rules.
- Standardized country code.
- Organization tax ID per country and identifier type.
- Transaction code issued by a provider within an account/provider scope.

A natural key can work if it is stable, unique, non-reusable, and managed by a clear authority.

### 6.1. Do Not Assume Every Seemingly Unique Code Is Stable

Emails can change or be reassigned. Phone numbers can change owners. Usernames can be changed. Employee codes may be unique only within one company. Product SKUs may be reused after discontinuation.

Before choosing a natural key, ask:
1. Who issues the code?
2. Within what scope is the code unique?
3. Can it change?
4. Can it be reused after deletion or deactivation?
5. Does it depend on country, tenant, provider, or time?
6. If coding rules change, how does the system handle it?

### 6.2. Keeping Natural Keys as Alternate Keys

You can often use a surrogate primary key while retaining the natural key with a unique constraint. This decouples internal relationships from business codes while still enforcing business uniqueness.

~~~sql
CREATE TABLE customers (
    customer_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_customer_code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    UNIQUE (tenant_id, external_customer_code)
);
~~~

The customer code is unique only within a tenant, so the unique constraint includes `tenant_id`.

## 7. Composite Keys and Uniqueness Scope

A composite key consists of multiple columns. It fits when identity is meaningful only within a scope or as a combination.

Example course translation:

~~~sql
CREATE TABLE course_translations (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    locale TEXT NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (course_id, locale)
);
~~~

The pair `(course_id, locale)` identifies a translation. `locale` alone is not unique; `display_name` is also not unique.

Example junction table:

~~~sql
CREATE TABLE course_categories (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    category_id UUID NOT NULL REFERENCES categories(category_id),
    PRIMARY KEY (course_id, category_id)
);
~~~

### 7.1. Tenants and Namespaces

If a code is unique only within one tenant or one source system, the unique key must include the namespace:

~~~sql
UNIQUE (tenant_id, external_id)
~~~

or:

~~~sql
UNIQUE (source_system, external_id)
~~~

Omitting the namespace can cause two valid records to collide or merge unrelated entities by mistake.

### 7.2. Do Not Build Composite Keys from Mutable Attributes

A composite key like `(first_name, last_name, birth_date)` is usually unsafe for identifying people:
- Names can change.
- Birth dates can be mistyped.
- Two people can share the same values.
- Name normalization rules may differ.

Composite keys work well only when all components and the uniqueness scope are guaranteed by business rules.

## 8. Slugs and Friendly URLs

Slugs are typically generated from names to make URLs readable:

~~~text
/courses/co-so-du-lieu
/courses/sql-co-ban
~~~

Slugs are helpful for SEO and user experience, but are usually poor identities:
- Renaming can change the slug.
- Two names can produce the same slug.
- Vietnamese diacritics and Unicode require transliteration rules.
- A slug might be claimed by another entity after one entity is deleted.
- Old URLs may be saved in bookmarks, emails, or external links.

### 8.1. Put IDs in URLs or Resolve Slugs to IDs

One option:

~~~text
/courses/8f2d7c4a
~~~

Another option is to use slugs while resolving them to IDs:

~~~text
/courses/co-so-du-lieu
~~~

With the slug approach, store mappings and slug-change rules. When an old slug is requested, the system can redirect to the new slug or continue resolving to the same ID.

### 8.2. Store Slug History When URLs Must Persist

~~~sql
CREATE TABLE course_slugs (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    slug TEXT NOT NULL UNIQUE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, slug)
);
~~~

In production, add a constraint/index ensuring each course has only one current slug; the implementation depends on the DBMS. Old slugs can be kept for redirects so published links do not break.

## 9. Display Order Is an Attribute with Its Own Lifecycle

To order items in a list, use a dedicated column such as `display_order`, `position`, or `sort_rank`.

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    title TEXT NOT NULL,
    display_order INTEGER NOT NULL
);
~~~

Query:

~~~sql
SELECT lesson_id, title, display_order
FROM lessons
WHERE course_id = $1
ORDER BY display_order, lesson_id;
~~~

`lesson_id` is the identifier. `display_order` is the position. Adding `lesson_id` as a tie-breaker keeps ordering deterministic when two rows share the same `display_order`.

### 9.1. Does Position Need to Be Unique?

If each course requires only one lesson per position, you can use a unique constraint:

~~~sql
ALTER TABLE lessons
ADD CONSTRAINT uq_lesson_position
UNIQUE (course_id, display_order);
~~~

However, renumbering multiple positions can temporarily violate the unique constraint during updates. You must design transactions, deferred constraints if supported by the DBMS, or a safe reordering algorithm.

If duplicate positions are allowed, define a tie-breaker and do not rely on the database's implicit return order.

### 9.2. Concurrent Reordering

Two administrators might reorder a list simultaneously. Without control, the later operation can overwrite the earlier one.

Several approaches:
- Lock the list or parent row while reordering.
- Use optimistic versioning and reject updates based on stale versions.
- Submit the entire new ordering in a single transaction.
- Use rank/fractional positioning to reduce how many rows must be renumbered.

### 9.3. Fractional Ranking

Instead of numbering 1, 2, 3, you can use ranks such as 100, 200, 300 so a new item inserts between them at 150. Some systems use decimal numbers or rank strings.

This reduces bulk updates, yet still requires:
- Handling two items receiving the same rank.
- Rebalancing when gaps run out.
- Stable comparison and collation rules.
- Versioning/concurrency control.

Rank remains a sorting attribute, not an ID.

## 10. Foreign Keys Must Reference Stable Identities

Suppose there are lessons and learner progress tables. The proper design is:

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    display_order INTEGER NOT NULL
);

CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

Do not create relationships using `title` or `display_order`:

~~~text
learner_progress.lesson_title = "Khóa chính"
learner_progress.lesson_number = 3
~~~

If a lesson is renamed or reordered, progress still points to the existing `lesson_id` and is never mistakenly attached to another lesson.

### 10.1. `ON UPDATE CASCADE` Does Not Fix a Flawed Model

Some designs use names as primary keys and set `ON UPDATE CASCADE` so renames propagate to child tables. While technically functional, this has drawbacks:
- Every rename must update multiple indexes and foreign keys.
- Transactions can become large and cause locking.
- External systems still hold the old name.
- Historical events and logs become harder to interpret.
- Duplicate or concurrent name changes complicate handling.

`ON UPDATE CASCADE` is useful for certain genuinely mutable natural keys, but it does not turn a display name into a good identity.

## 11. Identifiers in APIs and Integration Contracts

APIs should separate IDs from labels.

Avoid designing endpoints like:

~~~text
GET /api/courses/Cơ sở dữ liệu
GET /api/lessons/3
~~~

if "Cơ sở dữ liệu" is a display name or `3` is a list position.

A more stable design:

~~~text
GET /api/courses/8f2d7c4a-...
GET /api/lessons/5b19c1d2-...
~~~

Payload:

~~~json
{
  "courseId": "8f2d7c4a-0000-4000-8000-000000000001",
  "courseCode": "DB-FUND-01",
  "displayName": "Cơ sở dữ liệu",
  "slug": "co-so-du-lieu",
  "displayOrder": 3
}
~~~

### 11.1. API IDs Are Long-Term Contracts

When clients store IDs in:
- Bookmarks.
- Local storage.
- Caches.
- Event consumers.
- Reports.
- Partner integrations.

changing an ID can affect many systems. Treat IDs as part of the API contract.

### 11.2. Do Not Use IDs to Grant Permissions

An ID only identifies an object. Knowing a `course_id` or `customer_id` does not mean a user is authorized to access it. APIs must check authorization by user, tenant, and policy.

Hard-to-guess IDs can reduce enumeration risk, yet never replace access control.

### 11.3. Keep Both IDs and Labels in Events

Events can include an ID for referencing along with a label snapshot for readable logs:

~~~json
{
  "eventType": "LessonCompleted",
  "lessonId": "5b19c1d2-0000-4000-8000-000000000002",
  "lessonTitleAtEventTime": "Khóa chính",
  "occurredAt": "2026-12-15T08:30:00Z"
}
~~~

Consumers use `lessonId` to link. `lessonTitleAtEventTime` is a snapshot for history/display, not a key.

## 12. Identifiers from External Systems

A system may receive data from a CRM, payment provider, LMS, or partner. Do not assume external IDs can be used directly as internal primary keys.

Store a mapping:

~~~sql
CREATE TABLE external_identifiers (
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    internal_id UUID NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, entity_type, external_id)
);
~~~

Benefits:
- Two sources can issue the same ID string without colliding.
- Providers can be switched without changing internal IDs.
- Multiple external IDs can be stored for the same entity if business rules allow.
- Incorrect mappings can be investigated and resynchronized.

Define policies for when external IDs are reused or changed. Never silently point an old external ID to a new entity.

## 13. Enums, Status Codes, and Their Ordering

A similar mistake is using status labels as identity or treating enum ordinal numbers as durable contracts.

Example statuses:
- `DRAFT`
- `PUBLISHED`
- `ARCHIVED`

Display names could be "Bản nháp", "Đã xuất bản", "Đã lưu trữ". Translations can change without changing status codes.

Do not store enum positions `0, 1, 2` and assume positions always retain the same meaning if enum ordering changes in code or new statuses are added.

### 13.1. Store Stable Codes, Not Translated Labels

~~~sql
CREATE TABLE course_statuses (
    status_code TEXT PRIMARY KEY,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE course_status_translations (
    status_code TEXT NOT NULL REFERENCES course_statuses(status_code),
    locale TEXT NOT NULL,
    display_label TEXT NOT NULL,
    PRIMARY KEY (status_code, locale)
);
~~~

If using native DBMS enums, understand how values are added/changed and schema compatibility implications. For long-lived APIs/events, stable status codes are usually easier to version than display labels.

## 14. Identifiers and Data History

When a name or position changes, history should show:
- Which object changed?
- What were the old and new names?
- Who changed it?
- When did it change?
- From what time did the change take effect?
- Was identity changed, or only an attribute?

Example history table:

~~~sql
CREATE TABLE course_name_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    old_name TEXT,
    new_name TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT NOT NULL
);
~~~

If the system needs full temporal history, audit logs or version tables can be used. The essential point is that all versions reference the same `course_id`.

### 14.1. Soft Deletes and Name Reuse

When an entity is archived, its name might be reused for a new entity. If references rely only on name, historical data may point mistakenly to the new entity.

Old IDs should remain unchanged with explicit lifecycle states. Never reuse the primary key of a deleted record.

### 14.2. Deleting and Recreating Is Not the Same Entity

If a course is deleted and recreated with the same name, it is usually a new entity with a new ID. Past progress, certificates, and history should not automatically transfer to the new entity just because the name matches.

If business rules intend to restore the exact old entity, restore the old record by ID or run an audited merge process.

## 15. Impact of Unstable Identifiers

Using names or order numbers as keys can cause many categories of failure:

| System Layer | Consequence |
|---|---|
| Database | Cascading `UPDATE`s, broken FKs, unique conflicts |
| API | Old URLs break, client caches reference wrong objects |
| Frontend | Changing array positions cause actions on the wrong item |
| Integration | External systems do not know the name changed |
| Analytics | History splits into separate groups under different names |
| Authorization | Permissions tied to name/slug can be wrongly inherited on reuse |
| Event processing | Consumers fail to recognize old events belong to the same entity |
| Migration | Must synchronize across many tables and systems |
| Audit | Hard to tell a rename apart from creating a new entity |

### 15.1. Split Groups in Analytics

If reports group by `display_name`, a renamed course may appear as two separate rows in historical reporting. Reporting by stable ID can either show one entity with multiple names over time or use the current name depending on reporting needs.

Decide whether the report wants:
- The current name across all history.
- The name at event time.
- The name by effective period.
- Stable code and display label separately.

No single display method fits all reports; identity must be stable so the choice remains possible.

## 16. Migrating from Legacy Designs Using Names or Order Numbers

If a system already uses names or order numbers as keys, do not swap them out in one step while multiple applications depend on them.

### Step 1: Inventory Every Usage of Legacy Keys

Locate:
- Primary keys and foreign keys.
- API routes and request payloads.
- Frontend state and local storage.
- Cache keys.
- Event schemas.
- Import/export files.
- Reports and data warehouses.
- Scheduled jobs.
- Bookmarked URLs and external links.

### Step 2: Create a Stable Identity

Add a new ID column and assign an ID to each existing entity:

~~~sql
ALTER TABLE courses
ADD COLUMN course_id UUID;
~~~

Generate IDs for existing rows using mechanisms suited to your DBMS/application. Then set `NOT NULL` and primary key after backfilling, checking for duplicates, and verifying mappings.

### Step 3: Create an Old-to-New Mapping Table

~~~sql
CREATE TABLE course_id_migration_map (
    legacy_course_name TEXT NOT NULL,
    legacy_display_order INTEGER,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    source_scope TEXT NOT NULL,
    PRIMARY KEY (legacy_course_name, source_scope)
);
~~~

If old names can collide within the same scope, include additional distinguishing attributes such as parent ID or legacy key. Do not auto-match by name alone if mappings are non-unique.

### Step 4: Backfill Foreign Keys in Child Tables

~~~sql
ALTER TABLE lessons
ADD COLUMN course_id UUID;
~~~

Use the verified mapping to update `lessons.course_id`. Check:
- Are any lessons unmapped?
- Do any lessons map to multiple courses?
- Are there orphaned FKs?
- Do before and after counts match?
- Were any legacy relationships mistakenly merged?

### Step 5: Add Constraints and Cut Over Reads

After verifying the data:
- Add FKs and `NOT NULL` where relationships are mandatory.
- Add unique constraints on true business keys.
- Switch applications to read and write using the new IDs.
- Maintain backward-compatible legacy API support during transition if needed.
- Monitor lookup errors and mismatches.

### Step 6: Retire Legacy Keys After All Consumers Migrate

Do not drop legacy mappings immediately if URLs, import files, or integrations still require lookups. Retain legacy aliases per retention policies and migration contracts.

### 16.1. Handle Dual-Writes Carefully

During transition, writing both old and new keys aids compatibility yet introduces divergence risk. If dual-writing is unavoidable:
- Designate one authoritative source.
- Write within the same transaction when in the same database.
- Run reconciliation to detect mismatches.
- Set a deadline to retire the legacy path.
- Never allow both keys to be edited independently.

## 17. Key and Constraint Design Rules

A clean schema can separate fields:

~~~sql
CREATE TABLE courses (
    course_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    course_code TEXT NOT NULL,
    slug TEXT NOT NULL,
    display_name TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    status_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_course_code_per_tenant
        UNIQUE (tenant_id, course_code),
    CONSTRAINT uq_course_slug_per_tenant
        UNIQUE (tenant_id, slug),
    CONSTRAINT ck_course_display_order
        CHECK (display_order >= 0)
);
~~~

This model separates:
- `course_id`: identity.
- `(tenant_id, course_code)`: business uniqueness.
- `(tenant_id, slug)`: current URL lookup uniqueness.
- `display_name`: display label.
- `display_order`: position.
- `status_code`: business status.

If slug history is needed, the unique constraint on the current table may need adjustment to allow old slugs to live in a separate alias table. Define uniqueness scope and slug reuse policy clearly.

### 17.1. Do Not Arbitrarily Add Unique Constraints on Display Names

Names can legitimately collide. If business rules require unique names within a parent, use a scoped constraint:

~~~sql
UNIQUE (parent_id, normalized_name)
~~~

However, you must define normalization, collation, Unicode rules, and rename handling. Do not enforce global uniqueness merely because current sample data happens to have no collisions.

### 17.2. Index for Queries, Not as a Substitute for Identity

You can index `display_name` for searching:

~~~sql
CREATE INDEX ix_courses_display_name
ON courses (display_name);
~~~

Indexes speed up queries but do not turn a name into a key. For case-insensitive or fuzzy searching, use appropriate expression indexes, collations, or a search engine.

## 18. Anti-Pattern Examples and Fixes

### 18.1. Using `title` as Primary Key

Avoid:

~~~sql
CREATE TABLE lessons (
    title TEXT PRIMARY KEY,
    content TEXT NOT NULL
);
~~~

Prefer:

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL
);
~~~

### 18.2. Using Position as Foreign Key

Avoid:

~~~sql
CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_number INTEGER NOT NULL,
    completed_at TIMESTAMPTZ
);
~~~

Reference lesson identity instead:

~~~sql
CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

### 18.3. Using Names as Cache Keys

Do not build cache keys purely from names, because renaming breaks cache invalidation or duplicate names cause collisions.

Use stable IDs, plus a version if cached data depends on state:

~~~text
course:8f2d7c4a:v17
~~~

### 18.4. Using Array Index in API Calls

Avoid:

~~~text
POST /api/courses/2/publish
~~~

if `2` is the third position in a list.

Prefer:

~~~text
POST /api/courses/8f2d7c4a-0000-4000-8000-000000000001/publish
~~~

### 18.5. Using Names as Keys in Import Files

A file can include a `course_name` column for humans, yet imports should carry `course_code` or an external ID within an explicit namespace. If only names exist, use a verified mapping and quarantine ambiguous cases.

## 19. Testing Identity Stability

A sound key design must withstand routine changes without altering relationships.

Necessary tests:
- Renaming a display name leaves foreign keys pointing correctly.
- Switching locales or adding translations does not create a new entity.
- Reordering a list keeps bookmarks and progress accurate.
- Changing a slug redirects or resolves old URLs per policy.
- Two entities sharing the same display name remain distinct.
- Two tenants sharing the same external code do not collide when uniqueness is scoped by tenant.
- Importing the same external record a second time does not create a duplicate entity.
- Deleting/restoring does not reuse old IDs for another entity.
- Old and new consumers both read events properly during migration.
- Migration from legacy keys creates no orphans or erroneous merges.

### 19.1. Useful Invariants

Invariants can be stated as:

1. `course_id` never changes after the entity is created.
2. All foreign keys reference `course_id`, never display name or order.
3. Renaming does not create a new entity.
4. Changing display order does not alter identity.
5. Each business key is unique only within its defined namespace.
6. Slugs may change, yet must resolve to the proper identity or redirect.
7. Never reuse an issued ID for a different entity.

These invariants can be protected by constraints, tests, and code reviews.

## 20. Common Mistakes

**"The current name is unique, so it can serve as a key."** Current data does not prove names will stay unique in the future. Names can change, collide, or be translated.

**"The name is already in the URL, so it cannot change."** URLs are contracts to manage, not reasons to turn names into identities. Use IDs or slug mappings and redirects.

**"Order numbers are unique within a list."** They are unique only at one instant and within one scope; insertions, deletions, or reordering change them.

**"Auto-incrementing IDs represent display order."** Sequences can have gaps, are allocated before commit, and do not reflect business ordering. Use a separate `display_order`.

**"UUIDs solve all identity problems."** UUIDs supply identity, yet you still need unique business keys, namespaces, authorization, and external source mappings.

**"Surrogate keys make business keys unnecessary."** No. Business uniqueness still needs constraints to prevent business duplicates.

**"`ON UPDATE CASCADE` makes using names as keys safe."** It propagates updates only within database constraints, not across URLs, caches, events, files, and external consumers.

**"A slug is an identity because it appears in the URL."** Slugs frequently change when titles or SEO rules change. You need stable identity plus slug history if URLs must persist.

**"Email can be used as `customer_id`."** Emails can change, be reassigned, or be shared. Use an internal ID and store email as an attribute/alternate key per policy.

**"Deleting a record and recreating it with the same name creates the same object."** Not necessarily. A new entity should get a new ID; old history must keep pointing to the old ID.

**"Two records with the same name can be merged."** No. Merging requires evidence that they are the same entity, not just one matching attribute.

**"Every table must use the exact same ID type."** Not required. Choose types by scope, integration needs, and system conventions; what matters is FK compatibility and clear semantics.

**"Hard-to-guess IDs replace permission checks."** No. Authorization must always be checked independently.

## 21. Process for Choosing an Entity Identifier

When designing a new table, follow this sequence:

1. Identify the business entity and lifecycle boundaries.
2. List existing candidate keys.
3. Check uniqueness, stability, mutability, reuse, and namespace for each candidate.
4. Choose an appropriate internal identity: `BIGINT`, `UUID`, or another ID type.
5. Keep natural/business keys as alternate keys if needed.
6. Define unique constraints scoped accurately to tenant/source/parent.
7. Separate display name, locale, slug, and display order into distinct attributes.
8. Use stable IDs in foreign keys, APIs, events, caches, and progress/references.
9. Define lifecycle behavior for rename, slug change, archive, delete, and restore.
10. Write a migration plan if legacy identifiers exist.
11. Test renames, reorders, duplicate labels, tenant collisions, and replays.
12. Document ID decisions and contracts for consumers.

### 21.1. Candidate Key Evaluation Questions

| Question | If the Answer Is "Yes" |
|---|---|
| Can the value change during normal business operations? | Should not be used as the sole identity |
| Can two entities share the same value? | Needs a namespace or a different candidate |
| Can the value be reused? | Needs a stable internal ID |
| Does the value depend on language/presentation? | Unsuitable as an identity |
| Does the value represent a position? | It is only a sorting attribute |
| Can the issuing source change? | Needs internal identity and mapping |
| Do clients persist the value long-term? | Needs a stable contract, versioning, and migration |

## 22. Practice Exercises

### Exercise 1. Renaming a Course

A course is renamed from "SQL cơ bản" to "Truy vấn SQL". A progress table references it by name. What is the risk and which field should the design use?

*Answer:* Renaming breaks lookups or splits progress into separate records. Progress must reference a stable `course_id`/`lesson_id`; name is a display attribute.

### Exercise 2. Inserting an Item Into a List

A list has 10 lessons, and progress stores `lesson_number`. When inserting a new lesson at position 3, what happens?

*Answer:* Subsequent positions shift; old progress may point to a different lesson. Use `lesson_id` as the reference and a separate `display_order`.

### Exercise 3. Duplicate Names

Two instructors share the name "Nguyễn Văn An". Can name be used as the primary key?

*Answer:* No. Use `instructor_id`; names can be indexed for searching alongside additional distinguishing details.

### Exercise 4. Multilingual Support

A course has both Vietnamese and English names. Should two course IDs be created?

*Answer:* No, if it is the same entity. Keep one `course_id` and a translation table with composite key `(course_id, locale)`.

### Exercise 5. Sequences and Display Order

An auto-incrementing ID jumps from 101 to 105. Is this a data bug?

*Answer:* No. Sequences can have gaps due to rollbacks or failed ID allocations. Never infer display order from IDs.

### Exercise 6. Business Keys

A customer code is unique only within a single tenant. Which constraint is appropriate?

*Answer:* `UNIQUE(tenant_id, customer_code)`, while using `customer_id` as the internal identity if needed.

### Exercise 7. Changing Email

A customer changes their email. The system needs to keep order history. Should the customer primary key change?

*Answer:* No. Customer ID stays constant; email is updated or tracked in an email history table as required.

### Exercise 8. Changing Slugs

An article changes its slug because the title was edited. How should old bookmarks behave?

*Answer:* Store slug aliases or redirect from the old slug to the new slug, both resolving to the same `post_id`.

### Exercise 9. Composite Keys

A translation is identified by course and locale. Which key is appropriate?

*Answer:* `PRIMARY KEY(course_id, locale)`, with an FK to `course`.

### Exercise 10. External IDs

Both CRM and LMS have `external_id` `12345`. How do you prevent collisions?

*Answer:* Namespace by `source_system` and `entity_type`; map to internal IDs.

### Exercise 11. Enum Statuses

Status code `1` currently means `PUBLISHED`. The team inserts a new status at the top of the enum list, shifting what code `1` means. What is the problem?

*Answer:* Relying on enum positions as durable contracts is unsafe. Use stable codes like `PUBLISHED` and separate display labels.

### Exercise 12. Two Administrators Reordering Concurrently

Two people modify `display_order` at the same time. What mechanism is needed?

*Answer:* Transactions/locking or optimistic versioning to detect conflicts; do not use `display_order` as identity.

### Exercise 13. `ON UPDATE CASCADE`

If `title` is the primary key with `ON UPDATE CASCADE`, what issues outside the database can renaming `title` cause?

*Answer:* API URLs, caches, events, exports, external consumers, and audits may still hold the old value. Cascades do not cover the whole system.

### Exercise 14. Delete and Recreate

A course is deleted and a new course is created with the same name. Should old progress attach to the new course?

*Answer:* Not automatically. A new entity gets a new ID; old history keeps pointing to the old ID unless there is an explicit merge/restore process.

### Exercise 15. Migrating Legacy Keys

The `lessons` table uses `(course_name, lesson_number)` as its key. What steps are needed before backfilling `lesson_id`?

*Answer:* Audit scopes and duplicates, build a unique mapping from legacy keys to new identities, and check for ambiguities and orphans before updating FKs.

### Exercise 16. Cache Keys

A cache uses the key `course:SQL cơ bản`. After renaming, what is the risk? What should be used instead?

*Answer:* Old caches may fail to invalidate or duplicate names may collide. Use `course_id`, adding a version if cached data depends on mutable state.

### Exercise 17. Name Unique Within Parent

A chapter disallows two lessons with the same title. Can you set a global unique constraint on `title`?

*Answer:* No. If business rules truly require it, the uniqueness scope should be `(chapter_id, normalized_title)` with explicit normalization rules.

### Exercise 18. Reused Order Numbers

Lesson #4 is deleted and another lesson is moved into position 4. Why shouldn't clients use `4` as a bookmark?

*Answer:* Position 4 now refers to a different lesson. Bookmarks need a stable `lesson_id` or a URL resolving to an ID.

### Exercise 19. UUIDs and Authorization

An endpoint uses hard-to-guess UUIDs. Can access control checks be skipped?

*Answer:* No. IDs are not permissions; the server must verify the user/tenant is authorized to act on the object.

### Exercise 20. Choosing Identity

An entity has a display name, a mutable business code, a URL slug, a list position, and an external ID from CRM. Propose how roles should be assigned.

*Suggested answer:* Internal UUID/`BIGINT` as primary identity; business code with scoped uniqueness if needed; slug with alias/history; display name as label; `display_order` for sorting only; external ID mapped by source namespace.

## 23. Checklist Before Releasing Schema/API

- [ ] Every entity has a stable internal identity.
- [ ] Display names are not used as foreign keys.
- [ ] Display order is not used as a bookmark or ID.
- [ ] ID-generating sequences are kept distinct from display order.
- [ ] Natural/business keys have clear uniqueness and stability rules.
- [ ] Composite keys have accurate namespace/parent scopes.
- [ ] Tenants and source systems are included in uniqueness scope when needed.
- [ ] Slugs have change, alias, and redirect policies.
- [ ] Translations use separate locales rather than creating new identities.
- [ ] Statuses use stable codes separated from display labels.
- [ ] Foreign keys reference identities.
- [ ] APIs/events/caches use stable IDs and do not treat IDs as authorization.
- [ ] Label snapshots are stored when event-time history must be preserved.
- [ ] Archive/delete/restore never reuse IDs for different entities.
- [ ] Legacy key migrations include mapping and ambiguity checks.
- [ ] Renames/reorders are tested without breaking relationships.
- [ ] Constraints and indexes reflect business rules without enforcing false uniqueness.
- [ ] Concurrency during reordering or key changes is controlled.
- [ ] Historical reports distinguish current names from event-time names.
- [ ] API documentation clearly specifies ID semantics and lifecycles.

## 24. Takeaways

- **Identity** answers which object; **display name** answers what to call it; **display order** answers where to place it.
- Names can change, collide, be translated, and contain Unicode; display names should not be used as primary or foreign keys.
- List order numbers are relative positions that can change or be reused; they are not identifiers.
- Sequence/identity columns generate stable surrogate keys even when monotonically increasing values have gaps; do not infer business order from IDs.
- Use **surrogate keys** for internal identity when business attributes can change; enforce business keys with unique constraints when required.
- Natural keys are suitable only when uniqueness, namespace, stability, and non-reuse are guaranteed.
- Composite keys must accurately reflect scopes such as tenant, source system, parent, and locale.
- Slugs are friendly addresses; maintain aliases/redirects if old URLs must continue working.
- Foreign keys, APIs, events, caches, progress, and bookmarks should reference stable IDs.
- `ON UPDATE CASCADE` does not solve references outside the database.
- Migrations require legacy key mapping, duplicate/orphan checks, backfills, consumer cutover, and removing old paths only after verification.
- IDs do not replace authorization; knowing an ID does not grant access permission.

Good identifier design ensures an entity keeps its identity across renames, translations, reorderings, and system integrations. When identity is separated from labels and positions, historical data, relationships, APIs, and reports continue functioning smoothly even as interfaces and business workflows evolve.
