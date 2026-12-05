# Stable Identity Mapping Between LDAP and an Application Database

An HR-related Spring Boot application needs to read accounts from LDAP, while order history, approval tickets, and personal settings reside in its own database. Today an employee has DN `uid=lan,ou=people,dc=example,dc=org`; tomorrow the administration team changes their username or moves the entry to `ou=alumni`. If business tables directly reference the DN, email, or username, the system can lose its link to the right person, generate duplicate records, or—worse—assign permissions and data to a different account.

In the **Data Synchronization** chapter of the **SPRING_DATA_LDAP** module, this lesson explains how to design **stable identity mapping** between LDAP entries and records in an application database. Spring Data LDAP provides `LdapRepository` and `LdapTemplate` to read entries by DN, `objectClass`, schema, and filter; the synchronization layer is responsible for recognizing **the same entity across changes**, performing upserts, and handling lifecycle events without losing data relationships. This is a complementary concern to LDAP querying and CRUD, not merely attribute copying.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between the **application's internal key**, a **directory-provided stable identifier**, the **current DN**, and mutable attributes such as `uid`, `cn`, and `mail`.
2. Choose an identifier suitable for the directory type (for example `entryUUID` or `objectGUID`), understanding the limits of its stability and uniqueness scope.
3. Design a mapping table with a uniqueness constraint on **LDAP source + external identifier**, using the internal key for business relationships.
4. Read entries via Spring LDAP/Spring Data LDAP, normalize keys, and synchronize **idempotently**.
5. Distinguish rename/move, attribute updates, entry deletion and recreation, disabled accounts, and missing entries caused by query/ACL errors.
6. Design completeness checks, reconciliation mechanisms, error handling, and tests to avoid cross-linking two identities.

## 2. Why Shouldn't DN, Username, and Email Be Immutable Link Keys?

An LDAP directory organizes entries into a hierarchical tree. The DN (Distinguished Name) is the identifying path of an entry, for example:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=lan
└── ou=alumni
~~~

Initially:

~~~text
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Lan Nguyen
mail: lan@example.org
~~~

After a username change or entry move, the DN may become:

~~~text
dn: uid=lan.nguyen,ou=alumni,dc=example,dc=org
uid: lan.nguyen
cn: Lan Nguyen
mail: lan.nguyen@example.org
~~~

This can still be **the exact same entry** if the directory performed a rename/move operation and preserved the entry's intrinsic identifier.

| Value | Role | Can It Change? | Should It Be Used as an Immutable Cross-System Key? |
| --- | --- | --- | --- |
| **DN** | Locates the current entry in the LDAP tree. | Yes, when the RDN changes or the branch moves. | **No**; store as an updatable location attribute. |
| **`uid` / `sAMAccountName`** | Username or business code per schema. | Can change or be reused. | Only with strong governance guarantees; by default **no**. |
| **`mail` / `cn`** | Contact and display attributes. | Can change, be missing, or collide. | **No**. |
| **`entryUUID` / `objectGUID`** | Entry identifier supported by the server. | Usually preserved across rename/move of the same entry; may change after delete-and-recreate or migration. | **Preferred within the appropriate source scope**, after verifying support. |
| **`app_user.id`** | Primary key assigned by the application to the internal record. | Designed to be immutable within the application. | **Yes**; use for business foreign keys. |

**Common mistake:** creating a relationship `order.user_dn → LDAP DN` or using `mail` as the primary key of the `app_user` table. When a user changes their email, DN, or username, the relationship breaks. Reassigning an old email/username to someone else can also cause data and permissions to be misattributed.

The solution is to store **the association between a stable entry identifier from the LDAP source and an immutable internal identifier**, treating the DN and profile attributes as updatable data.

## 3. Stable Identifiers Across LDAP Implementations

LDAP is a protocol and does not mandate the same stable identifier attribute across all servers. You must inspect the directory and schema before writing a mapper.

### 3.1. `entryUUID` on RFC 4530-Compliant Servers

RFC 4530 describes the `entryUUID` *operational attribute* to uniquely identify an entry in directories supporting this standard. Illustrative LDIF example:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
entryUUID: 4a146e6a-89d1-4125-9bb3-fd29ed3d51b6
uid: lan
cn: Lan Nguyen
mail: lan@example.org
~~~

When an entry is renamed/moved within the same directory, `entryUUID` continues to identify that entry. If the entry is **deleted and recreated**, the new entry usually gets a different `entryUUID`, even with the same DN and `uid`. Those are **two distinct entry lifecycles** and must not be automatically attached to the same application account.

`entryUUID` is an **operational attribute**, so a default query requesting only user attributes may not return it. When using `ldapsearch`, `LdapTemplate`, or a repository, explicitly request this attribute if the server and ACLs permit it. Some directories do not support `entryUUID`; never fabricate a fallback value when the data is absent.

### 3.2. `objectGUID` in Microsoft Active Directory

Active Directory provides the `objectGUID` attribute to identify objects. It is a **binary** value, not an ordinary `uid` string. When reading via JNDI/Spring LDAP, convert the `byte[]` into a standard GUID representation using a converter matching Active Directory's format, which uses specific byte ordering rules for certain fields.

Do not use `new String(bytes)` or interpret the 16 bytes with generic UUID rules without handling AD's GUID format. When implementing, choose **one canonical format** for storing and comparing GUIDs, and test the conversion using a known GUID. `objectSID` identifies security principals with different semantics/lifecycle; do not substitute it for `objectGUID` without evaluating the requirements.

### 3.3. No Single Key Is Infinitely Stable in Every Scenario

- **Rename/move within the same directory:** prefer keeping the existing link if the entry identifier has not changed.
- **Delete and recreate:** the new entry ID usually differs. Do not auto-merge merely because DN, email, or username match.
- **Migration/reprovisioning to another directory:** server-assigned IDs may change. A **verified remapping workflow** based on the authoritative source is required; never auto-link by display name.
- **Multiple directories:** identical external ID strings must not be treated as the same identity if they originate from different sources.
- **Directory without a reliable stable ID:** identify an external key with explicit governance guarantees or a manual reconciliation mechanism. Document the risk explicitly in the design; never silently treat DN as a "stable ID."

Therefore, the mapping key should be the pair **`(provider_key, external_id)`**. `provider_key` identifies the **identity source**, such as a configured directory/forest/tenant; `external_id` is the `entryUUID` or GUID normalized per that source's rules. The definition and scope of `provider_key` must remain stable across the integration lifecycle.

## 4. Two-Identifier Architecture

The application should have an **internal ID** independent of the LDAP structure. Business tables reference this ID; a dedicated link table stores external identifiers.

~~~mermaid
flowchart LR
    LDAP["LDAP directory<br/>entryUUID / objectGUID<br/>DN, uid, mail"] --> Reader["Spring LDAP<br/>LdapTemplate / repository"]
    Reader --> Sync["Identity reconciliation<br/>normalize + upsert"]
    Sync --> Link["directory_identity_link<br/>provider_key + external_id"]
    Link --> User["app_user<br/>id: UUID"]
    Order["orders / audit / approvals"] --> User
~~~

A reference relational model:

~~~text
LDAP:
  provider_key = corp-ldap
  external_id  = 4a146e6a-89d1-4125-9bb3-fd29ed3d51b6
  current_dn   = uid=lan,ou=people,dc=example,dc=org
                 |
                 | stable link via (provider_key, external_id)
                 v
directory_identity_link:
  app_user_id  = b5611b6f-d301-495e-8a2a-897ab2a2f38d
                 |
                 v
app_user:
  id           = b5611b6f-d301-495e-8a2a-897ab2a2f38d
                 ^
                 |
orders.created_by_user_id, approvals.assignee_id, audit.actor_user_id
~~~

When the DN changes, only the DN field on the link or profile is updated, **without changing `app_user.id`**. If an application connects to multiple LDAPs/identity providers, the same `app_user` can link to multiple external accounts under an explicit linking policy; never auto-merge based solely on matching email addresses.

## 5. Designing the Mapping Table in the Database

Suppose the application already has `app_user(id UUID PRIMARY KEY, ...)`. PostgreSQL example:

~~~sql
CREATE TABLE directory_identity_link (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    app_user_id        UUID NOT NULL REFERENCES app_user(id),
    provider_key       VARCHAR(100) NOT NULL,
    external_id        VARCHAR(200) NOT NULL,
    relative_dn        TEXT,
    username_snapshot  VARCHAR(200),
    email_snapshot     VARCHAR(320),
    sync_status        VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    last_seen_run_id   UUID,
    last_seen_at       TIMESTAMPTZ,
    version            BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_directory_identity
        UNIQUE (provider_key, external_id),
    CONSTRAINT ck_directory_sync_status
        CHECK (sync_status IN ('ACTIVE', 'MISSING', 'DISABLED'))
);

CREATE INDEX idx_directory_identity_app_user
    ON directory_identity_link (app_user_id);
~~~

| Column | Meaning | Rules |
| --- | --- | --- |
| `app_user_id` | Internal key used by business logic. | Does not change when the LDAP entry changes DN/name. |
| `provider_key` | Configured identity source. | Must be governed stably to avoid directory ambiguity. |
| `external_id` | Normalized stable entry ID. | Non-empty; source + ID pair must be unique. |
| `relative_dn` | Current DN relative to the source's agreed base. | Snapshot only; updated on rename/move, never used as link key. |
| `username_snapshot`, `email_snapshot` | Attributes for business display/search. | Mutable; never solely determines identity matching. |
| `sync_status` | Link status observed from synchronization. | Does not directly equal the user's actual login eligibility. |
| `last_seen_run_id`, `last_seen_at` | Audit trail from the full sync reconciliation. | Marked only after successfully reading the entry. |
| `version` | Supports detecting concurrent updates if used. | Does not replace the checkpoint from the LDAP source. |

The `relative_dn` column above assumes Spring LDAP code uses a single known **context base** (e.g., `dc=example,dc=org`). `DirContextOperations.getDn()` typically returns the name relative to the `ContextSource` base. If the application needs the absolute DN, construct it from the context base using the appropriate DN API and ensure consistent storage semantics. Never mix relative and full DNs in the same column.

The `UNIQUE (provider_key, external_id)` constraint is a **mandatory safeguard against duplicate links when multiple sync workers run concurrently**. If business rules allow only one account per provider per `app_user`, you can add a `(provider_key, app_user_id)` unique constraint; do not add that constraint if multiple accounts from the same source may be linked.

Snapshot columns must be managed under personal data policies: store only strictly necessary fields and enforce appropriate access control, retention, and auditing.

## 6. Reading Stable IDs with Spring LDAP

A sync reader can use Spring LDAP's `LdapTemplate` (brought into a Spring Boot application via the Spring Data LDAP starter). Repositories using `@Entry` and `LdapRepository` are also suitable for fetching entities, but for **operational attributes** like `entryUUID`, `LdapTemplate` lets you explicitly request the attribute set and validate identifiers right at the boundary.

### 6.1. Dependencies and Connection

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
}
~~~

Illustrative `application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Environment values might look like:

~~~dotenv
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=cn=sync-reader,ou=services,dc=example,dc=org
LDAP_BIND_PASSWORD=<environment-secret>
~~~

The URL, base DN, bind account, and server ACLs must match the real directory. `ldaps://` uses TLS immediately on connect; `ldap://` does not automatically upgrade to StartTLS. Avoid using a directory administrator account for read-only synchronization. Manage passwords via a secret manager or environment secret configuration, never commit them to Git.

### 6.2. Defining the Input Record

Example for a directory supporting RFC 4530 `entryUUID`:

~~~java
public record DirectoryPerson(
        String externalId,
        String relativeDn,
        String uid,
        String commonName,
        String email) {
}
~~~

In this DTO, `externalId` is the canonical UUID, `relativeDn` is the DN relative to the context source, and the remaining fields are mutable snapshots. Handle `mail == null` since email is optional in many schemas.

### 6.3. Querying with Explicit `entryUUID` Request

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Example for a small test dataset.
    // Production sync requires paging/limits and a checkpoint mechanism.
    public List<DirectoryPerson> readPeople() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("entryUUID", "uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(query, this::mapPerson);
    }

    private DirectoryPerson mapPerson(Object source) {
        DirContextOperations entry = (DirContextOperations) source;
        String rawId = entry.getStringAttribute("entryUUID");
        if (rawId == null || rawId.isBlank()) {
            throw new IllegalStateException(
                    "LDAP entry does not have stable ID entryUUID");
        }

        // RFC 4530 represents UUID as a string; normalize and validate syntax.
        String externalId = UUID.fromString(rawId).toString();

        return new DirectoryPerson(
                externalId,
                entry.getDn().toString(),
                entry.getStringAttribute("uid"),
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail"));
    }
}
~~~

In this example, `spring.ldap.base=dc=example,dc=org` and `.base("ou=people")` search for people under `ou=people,dc=example,dc=org`. `entry.getDn()` is stored as the DN relative to the context source base; **do not** use this value as `externalId`.

Technical notes:

- `entryUUID` is not present on all servers. If missing due to server support, ACLs, or incorrect projection, **fail explicitly** so operators can fix the configuration. Never silently fall back to `uid`/DN, as that will create broken links later.
- `UUID.fromString(...)` works for string-encoded `entryUUID`. Do not reuse this verbatim for Active Directory's binary `objectGUID`; a specialized decoding adapter is required.
- `LdapTemplate.search(...)` returns a list of matching entries and does not automatically guarantee a consistent point-in-time snapshot if data changes during the scan.
- This code only illustrates reading a small dataset. Large directories require bounded batches, paging (if supported by the server), and controlled retry/checkpointing; never issue an unbounded search and hold all entries in RAM.
- Verify that the directory permits reading the identifier attribute under the bind account. Some operational attributes are returned only when explicitly requested.

### 6.4. Same LDAP Integration, Multiple Identity Adapters

In a system supporting both OpenLDAP and Active Directory, separate **provider-specific stable ID reading and normalization** from the shared sync algorithm. For example:

~~~java
public interface DirectoryIdentityAdapter {
    String providerKey();

    // Stable entry ID, converted to a canonical string per provider.
    String externalIdOf(Object directoryEntry);
}
~~~

The idea: the OpenLDAP adapter reads `entryUUID` as a string; the Active Directory adapter reads `objectGUID` as `byte[]` and converts it into the proper GUID format; the steps that persist `(provider_key, external_id)` and update snapshots reuse the exact same workflow.

The interface above illustrates the architectural boundary, not a complete implementation. In a real system, use a concrete type such as `DirContextOperations` in the adapter and write tests using pre-verified GUID/UUID test vectors.

## 7. Idempotent Upsert: Identify First, Update Second

**Idempotent** means syncing the same entry multiple times preserves **the same link** and does not create extra users or duplicate associations.

Workflow for each entry:

1. Read `provider_key` from source config and `external_id` retrieved/normalized by the adapter. If the external ID is missing or invalid, flag an error.
2. Look up `directory_identity_link` by **`(provider_key, external_id)`**.
3. If it **already exists**, preserve `app_user_id`, update the current DN and allowed snapshot fields, and mark it as seen in the current run.
4. If it **does not exist**, invoke an authorized provisioning/linking workflow to decide whether to create a new `app_user` or connect to a verified existing user. Then insert the link.
5. Execute inside a database transaction, handle race conditions with the unique constraint and retry per policy. Complete writes and record progress before considering the entry processed.

~~~mermaid
flowchart TD
    A["Read LDAP entry"] --> B["Extract provider_key + external_id"]
    B --> C{"Valid stable ID?"}
    C -- "No" --> D["Log error and stop processing entry"]
    C -- "Yes" --> E["Look up link by unique key pair"]
    E --> F{"Link exists?"}
    F -- "Yes" --> G["Keep app_user_id, update snapshot"]
    F -- "No" --> H["Provision or verified linking"]
    H --> I["Insert link and handle unique conflict"]
    G --> J["Record last_seen_run_id, commit"]
    I --> J
~~~

### 7.1. PostgreSQL Upsert Example

Once `:appUserId` has been determined for an entry (from an existing link or the provisioning workflow), you can use:

~~~sql
INSERT INTO directory_identity_link (
    app_user_id,
    provider_key,
    external_id,
    relative_dn,
    username_snapshot,
    email_snapshot,
    sync_status,
    last_seen_run_id,
    last_seen_at
)
VALUES (
    :appUserId,
    :providerKey,
    :externalId,
    :relativeDn,
    :uid,
    :email,
    'ACTIVE',
    :runId,
    CURRENT_TIMESTAMP
)
ON CONFLICT (provider_key, external_id)
DO UPDATE SET
    relative_dn       = EXCLUDED.relative_dn,
    username_snapshot = EXCLUDED.username_snapshot,
    email_snapshot    = EXCLUDED.email_snapshot,
    sync_status       = 'ACTIVE',
    last_seen_run_id  = EXCLUDED.last_seen_run_id,
    last_seen_at      = CURRENT_TIMESTAMP,
    version           = directory_identity_link.version + 1
RETURNING app_user_id;
~~~

Note: the `ON CONFLICT DO UPDATE` branch **does not update `app_user_id`**. If a duplicate sync job runs with a different `:appUserId`, the database retains the existing link for the same `(provider_key, external_id)`. Returning `RETURNING app_user_id` tells the service layer which ID is actually linked.

**This is not the entire user-creation flow:** Never blindly create an `app_user` and run the upsert every time a link isn't found. Two workers could simultaneously observe "not found" and create two `app_user` records. Under concurrency, wrap provisioning + link insertion in a transaction with a unique constraint, rollback, and **retry starting from the lookup step**; or use appropriate locking/queueing. A new user should only become active once the linking process succeeds.

### 7.2. Linking to an Existing Internal Account

This is the highest-risk spot for data leakage. Suppose a new entry has email `lan@example.org`, and the database already has an `app_user` with that email. **Do not automatically attach this entry to the old user solely because the email matches**, because emails can be reused, changed, or unverified by the directory.

More reliable mechanisms include: an employee ID guaranteed unique and immutable by an authoritative source system; a mapping created by the initial provisioning workflow; or a link confirmed by an administrator/owner through an audited workflow. Each organization must clearly define its linking policy and who is authorized to perform it.

When strong evidence is lacking, hold the record in a **pending reconciliation** state instead of auto-linking. A new external identifier **does not mean** it belongs to the same person as an internal user sharing a similar name or email.

## 8. Lifecycle Events and How to Handle Them

| Event in LDAP | Stable ID | DN / Display Attributes | Action on Internal Link |
| --- | --- | --- | --- |
| Change `cn`, email | Unchanged for the same entry. | Display values change. | Update snapshots per data-source policy; keep `app_user_id`. |
| Change `uid` or RDN | Unchanged if merely renaming the same entry. | `uid` and/or DN change. | Keep link, update DN/username. |
| Move from `ou=people` to `ou=alumni` | Can remain unchanged for the same entry. | DN changes; entry may leave the old search base. | Review search scope/lifecycle policy; do not immediately conclude deletion. |
| LDAP account disabled | May remain unchanged. | Status attribute changes per server schema. | Apply application access-lock policy; do not necessarily delete business records. |
| Delete entry | Entry no longer exists. | Entry can no longer be found. | Mark missing/pending confirmation; revoke login if policy requires, retain audit trail. |
| Create new entry reusing old username/DN | **Usually has a new stable ID**. | May match the old entry. | Treat as a new identity; do not reuse the old link based solely on username/DN. |
| Migrate data to a new directory | May change due to import/reprovisioning. | Paths, schema, or names may change. | Verified remapping workflow; keep audit logs to prevent misassignment. |

The **MISSING** status in the example table only means "the job did not observe the entry under the current scope/permissions/conditions." It **does not mean** "the account was deleted" and certainly does not mean the person resigned.

### 8.1. Illustrating Correct Rename vs. Incorrect Delete/Recreate

Suppose initially:

~~~text
provider_key = corp-ldap
external_id  = 4a146e6a-89d1-4125-9bb3-fd29ed3d51b6
DN           = uid=lan,ou=people,dc=example,dc=org
app_user_id  = b5611b6f-d301-495e-8a2a-897ab2a2f38d
~~~

**Case A — Rename:** The DN changes to `uid=lan.nguyen,ou=people,dc=example,dc=org` while `entryUUID` stays the same. The job finds the existing link via external ID, updates `relative_dn`, and preserves `app_user_id`. Order history still points to the right person.

**Case B — Delete and Recreate:** The server creates a new entry `uid=lan,...` with a different `entryUUID`. The job finds no link for the new external ID. It must run the verified provisioning/linking workflow and must never reuse the old `app_user_id` just because `uid` or `mail` matches. This prevents a new person from seeing the previous person's data.

## 9. Running Full Syncs and Detecting Disappeared Entries

Synchronization can use **periodic full scans**, **incremental changes**, or a combination. Full scans are straightforward to understand and useful for reconciliation, but require care when marking entries as missing.

### 9.1. Workflow of a Full Scan Run

1. Generate a unique `runId` and log job metadata, including `provider_key`, branch scope, filter, and start time.
2. Read entries in pages or within limits appropriate for the directory; extract the stable ID and required attributes.
3. Reconcile/upsert each entry successfully and set `last_seen_run_id = runId`.
4. Confirm **every page succeeded**, with no timeouts, certificate errors, ACL errors, size limit errors, or mid-run aborts.
5. Only after a **complete** scan, mark links within the scanned scope that did not appear in this run as **MISSING candidates**, then process them per grace period/re-verification policy.

Example SQL illustrating step 5:

~~~sql
-- Run only after verifying the full scan succeeded.
-- Must be scoped precisely to the provider and range actually covered by the job.
UPDATE directory_identity_link
SET sync_status = 'MISSING',
    version = version + 1
WHERE provider_key = :providerKey
  AND sync_status = 'ACTIVE'
  AND (last_seen_run_id IS NULL OR last_seen_run_id <> :runId);
~~~

**Limitation of this statement:** it is only valid if the job scanned **all identities belonging to that provider**. If the job only scanned one OU, filter, or sub-tenant, you must maintain a dedicated scope column/filter and add conditions so valid entries outside the scanned scope are not mis-marked.

Do not run step 5 if LDAP times out, paging misses pages, searches are rejected by ACLs, or users moved into an OU the job does not scan. Even a successful full scan can observe inconsistent points in time if the directory mutates between pages, so use an appropriate grace period, double-check, or change feed before disabling links.

### 9.2. Incremental Sync and Checkpointing

For large directories, evaluate change mechanisms supported by the **specific provider**: cookie/changelog-based change sync, DirSync in Active Directory environments, syncrepl in OpenLDAP environments, or an organization-provided sync API. Never assume every LDAP server supports the same kind of change feed.

The `modifyTimestamp` attribute can assist with checks or incremental queries, but **is not sufficient on its own to guarantee zero missed events**: time resolution, replication, clocks, read permissions, entry deletions, and update ordering vary by server. If using timestamps, you need overlap windows, deduplication, and periodic full reconciliation; a provider's checkpointed change mechanism is usually preferable.

Key rules for checkpoints:

- Save the confirmed checkpoint **only after** successfully writing the corresponding changes.
- Expect that a batch may be reprocessed after a crash; use unique keys and idempotent operations for safe replay.
- When events arrive out of order, compare source-provided version/sequence numbers or re-read current state; avoid overwriting a newer snapshot with a stale event.
- If a checkpoint is lost, do not assume all changes can be replayed; depending on the source, a full scan and reconciliation may be required.

### 9.3. Do Not Equate "Missing Entry" with "Permanent Deletion"

A search missing an entry can happen for many reasons:

- The user moved to an OU outside the search base.
- The bind account's ACLs were modified, hiding the entry.
- The `objectClass` or attribute filter changed due to a schema update.
- Replication has not yet propagated to the replica being queried.
- The job did not finish reading all pages, timed out, or hit a server limit.
- The entry was actually deleted.

Therefore, **hard deleting** `app_user` records and business data after an empty search result is a very risky design. Keep the link for auditing and potential reactivation; apply a verified login-disablement workflow if policy requires. For sensitive systems, prefer disabling accounts upon an authoritative signal rather than inferring from a single absence.

## 10. Syncing Groups and Membership Relationships

Not only users—LDAP groups also have DNs and can be renamed or moved. Groups may store membership as a list of DNs, for example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: developers
uniqueMember: uid=lan,ou=people,dc=example,dc=org
~~~

If group membership in the database is stored by **member DN**, renaming a user can leave behind stale or mismatched data. A more durable model is:

1. Read the group and member DNs according to the source schema.
2. Resolve those DNs to member entries and their corresponding **stable external IDs** when source/ACLs permit.
3. Map stable IDs to `app_user.id`; store group–user relationships using internal IDs.
4. When a member changes DN, business relationships stay attached to the same user; only the DN snapshot changes.

Membership can change, groups can be nested, and LDAP implementations may use `member`, `uniqueMember`, or other attributes. Do not force a single group schema onto every directory. More importantly, **an LDAP group does not automatically become an application permission**: the Spring Security layer and business policies must validate corresponding authorities/roles, refresh permissions appropriately, and prevent stale privileges from lingering too long.

## 11. Security in Identity Synchronization Design

Identity synchronization directly affects authorization and personal data, so both transport and linking rules must be protected.

| Risk | Mitigation |
| --- | --- |
| Exposure of service account password on LDAP connect. | Properly configured LDAPS or StartTLS; verify hostname/CA; store secrets in a secret management system. |
| Overly broad sync account permissions. | Dedicated account with minimal read ACLs; grant write access only to admin flows that truly require CRUD. |
| User input altering LDAP filters/DNs. | Use `LdapQueryBuilder` and `LdapNameBuilder`; escape filters and DNs using their respective rules. |
| Cross-linking two accounts via email/uid. | Prefer stable external IDs, verified linking workflows, and auditing. |
| Incomplete job causing mass "deletions." | Checkpointing, full-scan verification, MISSING status, grace periods, and recovery mechanisms. |
| Excessive access to PII-containing snapshots. | Minimize stored fields, encrypt per system policy, restrict access, and enforce proper retention. |
| Retries creating duplicate links or lost updates. | Unique constraints, transactions, idempotent upserts, and version control. |

In Spring Data LDAP, entry read permissions are determined by **the ACLs of the bound account**. An HTTP user authenticated by Spring Security does not mean `LdapTemplate`/repository calls automatically execute as that user's DN. The sync layer should use dedicated LDAP credentials, while permissions to view/edit internal accounts must be enforced at the service/API layer.

## 12. Testing Mapping and the Sync Process

### 12.1. Verifying Stable IDs Directly on a Test Directory

On a server supporting `entryUUID`, you can use `ldapsearch`:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=sync-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn entryUUID uid cn mail
~~~

`-W` prompts interactively for the password. If `entryUUID` does not appear, check server support, explicit attribute requests, schema/ACLs, and result parsing. Do not change code to fall back to `uid` before identifying the root cause.

On an authorized **test directory**, rename an entry and re-read its stable ID to confirm the same entry retains the corresponding ID. Then delete and create a new test entry with the same name to confirm the linking mechanism does not mistakenly reuse the old link. Never perform delete/rename tests on an organizational production directory without proper approval procedures.

### 12.2. Business Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Same `provider_key + external_id` synced 10 times. | Only one link, `app_user_id` preserved; snapshots updated properly. |
| Entry changes `uid`, `mail`, DN; external ID unchanged. | No new user created; snapshot/DN updated. |
| Two sources share the same external ID string. | Two distinct links because `provider_key` differs. |
| New entry reuses email/username of a deleted entry. | Does not automatically reuse the old `app_user_id`. |
| LDAP omits stable ID or returns invalid format. | Observable error raised; no fallback link created using DN. |
| Two workers concurrently insert the same external ID. | Unique constraint blocks duplicate; safe rollback/retry. |
| Full scan fails on the last page. | Unseen entries are not marked MISSING. |
| Narrowed search base or reduced ACL permissions. | Job raises an alert; no mass disablement based on missing results. |
| Entry removed and confirmed by authoritative source. | Apply disable/retention policy without arbitrarily deleting audit logs. |
| Older event arrives after a newer event. | Newer snapshot is not overwritten with stale data. |
| Directory changes schema/permission groups. | Mapping alert raised; verify membership resolution and authorization. |

In addition to unit tests for stable ID mappers (UUID format, binary GUID), run **integration tests against a test directory** and a real database to verify transactions, unique constraints, paging, retries, and rename behavior. Avoid tests that only compare DN strings; verify both immutable IDs and that business tables still reference the correct user.

### 12.3. Useful Operational Metrics

Monitor the number of entries read, new links created, snapshots updated, identities missing stable IDs, MISSING candidates, ACL/TLS errors, paging progress, and lag between LDAP modification time and database reflection. A sudden spike in MISSING entries or new links is a signal to investigate before running automated disablement actions.

Never log passwords, secrets, or full personal data. When traceability is needed, log job IDs, `provider_key`, processing outcomes, and protected IDs in accordance with your organization's logging rules.

## 13. Practical Exercise

An internal request-management system uses PostgreSQL for `app_user` and `service_ticket`, while syncing users from an LDAP directory that provides `entryUUID`. LDAP source data:

~~~text
provider_key:   headquarters-ldap
entryUUID:      7c4a5364-310d-4f8c-9442-d2b675e5a5d2
dn:             uid=mai,ou=staff,dc=company,dc=internal
uid:            mai
mail:           mai@company.internal
app_user.id:    617598c0-3a4c-4332-acf7-b09949ee47db
~~~

One month later, the entry is moved to `uid=mai.le,ou=managers,dc=company,dc=internal` and the email changes to `mai.le@company.internal`. Afterward, a test environment deletes the entry and creates a new entry with the old DN but a different `entryUUID`.

**Questions:**

1. Design the keys for the LDAP–database link table. Which columns act as stable identifiers, and which are snapshots?
2. When the entry changes DN and email while `entryUUID` remains unchanged, how should `app_user.id` and `service_ticket.assignee_id` be handled?
3. When deleting/recreating an entry using the old DN with a different `entryUUID`, may it automatically link to the old user? Why?
4. If the sync job only scans `ou=staff` and the user has moved to `ou=managers`, why must you not immediately hard-delete the user?
5. Two workers sync the same entry simultaneously. Which mechanisms prevent duplicate links and duplicate users?
6. If the actual directory is Active Directory, why can't you use `UUID.fromString(getStringAttribute("entryUUID"))` as-is?
7. Name at least three test cases required before using sync results to disable login access.

**Suggested Answers:**

- Use `(provider_key, external_id)` with a unique constraint; `app_user.id` is the immutable internal ID. DN, username, and email are snapshots.
- When rename/move leaves the stable external ID unchanged, keep `app_user.id` and business foreign keys intact, updating only the DN/attributes.
- A recreated entry with a new ID must go through verified provisioning/linking; never reuse the old user solely on matching DN/email.
- Overly narrow scan scope, ACLs, or paging errors can cause false "missing" entries. Mark MISSING candidates only after verifying the job covered the right scope and completed cleanly.
- Use transactions, unique constraints, idempotent upserts, and concurrent retry handling; never unconditionally create a new user before checking the link.
- Active Directory uses binary `objectGUID` with specific byte-order encoding; a dedicated reader/normalization adapter is required.
- Test mid-scan failures, rename/move out of OU, insufficient ACL permissions, replication lag, deleted/recreated entries, and out-of-order events.

## 14. Key Takeaways

**Never use DN, username, or email as an immutable key to join LDAP with business data.** Use a directory-supported stable entry identifier (such as `entryUUID` or `objectGUID`), scoped within an explicit **source namespace**, and map it to the application's **internal ID** via a table protected by a unique constraint.

The sync algorithm should identify the entry by its stable ID before updating snapshots, enforce a safe linking workflow for new IDs, guard transactions under concurrency, and conclude an entry has disappeared only after reliable reconciliation. Proper LDAPS/StartTLS connections, least-privilege read access, safe filters, accurate schemas, and testing against a real directory are foundational requirements so Spring Data LDAP can serve identity synchronization without corrupting history or access rights.

### References

- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Microsoft Active Directory Schema — objectGUID](https://learn.microsoft.com/en-us/windows/win32/adschema/a-objectguid)
