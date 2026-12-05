# Synchronizing Data into Applications Using Stable Identifiers

> **Chapter:** Practice  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java; understanding DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and testing with a directory.

## Lab Objectives

In this lab, you will build a synchronization flow that imports an employee directory from LDAP into a table managed by a Spring Boot application. Upon completion, you will be able to:

1. Choose a **stable identifier** to link a person between LDAP and the application database.
2. Explain why DN, `uid`, and email are typically mutable locators/attributes rather than long-term linkage keys.
3. Read an employee snapshot using `LdapTemplate` and map LDAP entries to DTOs.
4. Validate input data and detect missing or duplicate stable IDs before writing.
5. Use PostgreSQL upsert to update projections without creating duplicate records when DN or email changes.
6. Deactivate absent records only after verifying a complete LDAP snapshot.
7. Keep database updates inside a local transaction and understand that LDAP + SQL have no automatic distributed transaction.
8. Test initial sync, repeated runs, renames/moves, email updates, missing IDs, duplicate IDs, read failures, and entry removals.

## 1. Problem Statement: Same Person, Mutable DN and Email

An internal application needs to display employee names and emails on approval screens. Authoritative profile records reside in LDAP; business data such as purchase requests and approval history reside in PostgreSQL.

Initially, an employee's entry might look like:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
employeeNumber: EMP-1001
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

Application tables must maintain the link to this employee even when IT changes their login name, email, or moves them to another OU.

Months later, the entry might change to:

```ldif
dn: uid=linh.nguyen,ou=engineering,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh.nguyen
employeeNumber: EMP-1001
cn: Linh Nguyen
sn: Nguyen
mail: linh.nguyen@example.org
```

This is still the same employee with ID `EMP-1001`. If the database used DN or email as the primary key, the application could create a second person record, breaking approval history or misattributing orders.

**Lab goal:** use `employeeNumber` as the stable subject ID under an assumed enterprise policy: issued by HR, unique within the source, immutable over the employee's lifecycle, and never recycled for another person.

> `employeeNumber` does not become immutable merely because it exists in the schema. The organization must guarantee ownership, uniqueness, non-recycling, and correction workflows. Without that commitment, choose another governed identifier.

## 2. Choosing the Right Stable ID

| Value | Can it change? | Use as long-term linkage key? | Notes |
| --- | --- | --- | --- |
| **DN** | Yes, on entry rename or move | No | Locates an entry in the DIT; acts as a locator |
| **`uid`** | Can change per login policy | Only under an explicit immutability contract | Usually a login username |
| **`mail`** | Can change and be recycled | No | Contact attribute; may be absent or reassigned |
| **`cn` / display name** | Can change | No | Not unique and not an identity key |
| **`employeeNumber`** | Depends on HR policy | Yes, if immutable and non-recycled | Suitable for this lab when governed by HR |
| **`entryUUID`** | Stable for the entry's lifetime on supporting servers | Good for directory entry identity | Operational attribute; migration/copy behavior varies by server |
| **`objectGUID`** | Stable in Active Directory | Good for AD object identity | AD-specific attribute in binary format |
| **OIDC `iss + sub`** | Per IdP contract | Good within issuer scope | Use issuer + subject pair; never assume `sub` is unique across issuers |

### 2.1. Stable Business Identity vs. Directory Object Identity

Two concepts should be separated:

- **Business subject ID:** identifies an employee in business processes, such as an HR-managed employee number. It survives OU moves, login changes, or directory migrations.
- **Directory object ID:** identifies a specific entry inside a directory server, such as `entryUUID` or `objectGUID`. It is tied to the directory product's object lifecycle.

If an application only tracks the same entry within a single directory, `entryUUID` or `objectGUID` may fit well. When linking employees across HR, LDAP, IdP, and applications, a governed business ID with an explicit stability contract is often easier to manage.

`entryUUID` is an operational attribute per RFC 4530 on supporting servers; clients usually must request it explicitly in searches. Do not assume every LDAP server provides the same attribute. Active Directory's `objectGUID` uses a binary representation; decode it per AD conventions rather than arbitrarily calling `byte[].toString()`.

### 2.2. Namespacing Identifiers

An ID can collide across two directories. Therefore, the lab's linkage key uses a pair:

```text
(source_system, source_subject_id)

("CORP_LDAP", "EMP-1001")
("PARTNER_LDAP", "EMP-1001")
```

These represent two distinct subjects because they come from two sources. With OIDC, the `issuer + sub` pair serves the same role.

**Never fall back to email or DN when the stable ID is missing.** If an entry lacks `employeeNumber`, synchronization must stop and report invalid data; falling back to email silently invents an ungoverned identity rule.

## 3. Lab Architecture

```mermaid
flowchart LR
    HR["HR / directory provisioning"] --> LDAP["LDAP directory"]
    LDAP -->|"LDAP Search snapshot"| READER["Spring LdapTemplate reader"]
    READER --> VALIDATE["Validate stable IDs + completeness"]
    VALIDATE -->|"complete snapshot"| SYNC["Sync service"]
    SYNC --> UPSERT["PostgreSQL upsert"]
    SYNC --> RECON["Deactivate missing projection rows"]
    UPSERT --> APPDB[("Application database")]
    RECON --> APPDB
    APP["Spring application"] --> APPDB
    APP -->|"Stable source key"| APPDB
```

Components:

- **LDAP directory:** authoritative source for the employee attributes synced by the lab.
- **Snapshot reader:** searches entries within a configured base DN and maps them to DTOs.
- **Validator:** checks required IDs, duplicate IDs, and minimum record counts.
- **Sync service:** creates a run ID and orchestrates upsert and reconciliation.
- **PostgreSQL projection:** read-optimized copy for application queries; does not own the authoritative identity.
- **Application:** links business records via `(source_system, source_subject_id)`.

The LDAP read executes **before** opening the PostgreSQL transaction. Only once a valid snapshot is obtained does the service open a database transaction to upsert and mark missing projections inactive. This avoids holding SQL transactions or connections open while waiting on LDAP.

**Transaction boundary:** a PostgreSQL transaction only ensures PostgreSQL changes commit or roll back together. It does not roll back LDAP, HR, IdP, or email services.

## 4. Environment Setup

The lab uses Java 17+, Spring Boot, Spring LDAP, and PostgreSQL. You need:

- A test LDAP server whose schema supports `inetOrgPerson` and the `employeeNumber` attribute.
- A test base DN: `dc=example,dc=org`.
- An `ou=people` branch containing the employees to synchronize.
- A dedicated PostgreSQL database for the lab.
- A bind account with read-only permissions for the required attributes in that OU.

Never test deletions or data modifications against a production directory. Use synthetic data, test endpoints, and least-privilege credentials.

### 4.1. Dependencies

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Use Spring Boot dependency management for compatible versions; do not upgrade Spring LDAP or the JDBC driver independently outside the BOM without inspecting the dependency tree.

### 4.2. Connection Configuration

Sample `application.yml`:

```yaml
spring:
  ldap:
    urls: "${LDAP_URL}"
    base: "${LDAP_BASE_DN}"
    username: "${LDAP_READ_BIND_DN}"
    password: "${LDAP_READ_BIND_PASSWORD}"

  datasource:
    url: "${APP_DB_URL}"
    username: "${APP_DB_USERNAME}"
    password: "${APP_DB_PASSWORD}"
    driver-class-name: org.postgresql.Driver

sync:
  directory:
    source-system: "CORP_LDAP"
    people-base: "ou=people"
    max-entries: 5000
    minimum-records: 1
```

Environment variables are illustrative. Use LDAPS or StartTLS per organizational policy, configuring truststore/CA and hostname verification. Never disable certificate checks as a "quick fix" for TLS errors. The bind account only needs read access to `employeeNumber`, `uid`, `cn`, and `mail`; do not grant modify/delete rights for a read-only sync job.

`people-base` is relative to `spring.ldap.base`. With base `dc=example,dc=org`, the effective search base is `ou=people,dc=example,dc=org`.

### 4.3. Loading Test Data with LDIF

Create two fixture entries in the test directory:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
employeeNumber: EMP-1001
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
employeeNumber: EMP-1002
cn: Mai Tran
sn: Tran
mail: mai@example.org
```

Ensure `ou=people` already exists. `employeeNumber` is defined in the `inetOrgPerson` schema, yet you should still verify that your test server enables the schema and grants ACL read access to that attribute.

## 5. Creating the Projection and Sync Run Tables

The projection table stores employee data read by the application. The sync run table records each synchronization execution.

```sql
CREATE TABLE directory_person_projection (
    source_system       VARCHAR(80)  NOT NULL,
    source_subject_id   VARCHAR(160) NOT NULL,
    uid                 VARCHAR(160) NOT NULL,
    relative_dn         TEXT         NOT NULL,
    display_name        VARCHAR(300) NOT NULL,
    email               VARCHAR(320),
    active              BOOLEAN      NOT NULL DEFAULT TRUE,
    last_seen_run_id    UUID         NOT NULL,
    first_seen_at       TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_synced_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deactivated_at      TIMESTAMPTZ,

    PRIMARY KEY (source_system, source_subject_id)
);

CREATE INDEX idx_directory_person_active
    ON directory_person_projection (source_system, active);

CREATE INDEX idx_directory_person_uid
    ON directory_person_projection (source_system, uid);

CREATE TABLE directory_sync_run (
    run_id              UUID         PRIMARY KEY,
    source_system       VARCHAR(80)  NOT NULL,
    status              VARCHAR(20)  NOT NULL,
    started_at          TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at        TIMESTAMPTZ,
    record_count        INTEGER,
    deactivated_count   INTEGER,
    error_code          VARCHAR(80),

    CONSTRAINT ck_directory_sync_run_status
        CHECK (status IN ('STARTED', 'COMPLETED', 'FAILED'))
);
```

### Why Not Place a Unique Constraint on Email or DN?

- Emails can change and are sometimes recycled.
- DNs change when entries are renamed or moved.
- `uid` can also change under login policies; an index speeds up lookups without making it the identity key.
- The primary key is the `(source_system, source_subject_id)` pair.

`relative_dn` only stores the relative DN locating the entry in the current directory. In this example, it is relative to `spring.ldap.base`; it serves as a locator for lookups and reconciliation, not as a foreign key for business tables.

If a source truly guarantees `uid` is unique and immutable, you may add an appropriate constraint once data and migration plans are validated. Never add a unique constraint merely because the current fixture has no duplicates.

## 6. Creating the DTO and Reading the LDAP Snapshot

Do not leak JNDI `Attributes` or `DirContextOperations` outside the adapter. Map entries to a Java DTO containing only the fields the application requires.

```java
package com.example.directory.sync;

public record DirectoryPerson(
    String sourceSubjectId,
    String uid,
    String relativeDn,
    String displayName,
    String email
) {}
```

Reader:

```java
package com.example.directory.sync;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

@Component
public class DirectorySnapshotReader {

    private final LdapOperations ldap;
    private final DirectorySyncProperties properties;

    public DirectorySnapshotReader(
            LdapOperations ldap,
            DirectorySyncProperties properties) {
        this.ldap = ldap;
        this.properties = properties;
    }

    public List<DirectoryPerson> readSnapshot() {
        return ldap.search(
            query()
                .base(properties.peopleBase())
                .searchScope(SearchScope.SUBTREE)
                .attributes(
                    "employeeNumber", "uid", "cn", "mail"
                )
                .countLimit(properties.maxEntries())
                .timeLimit(5000)
                .where("objectClass").is("inetOrgPerson"),
            (ContextMapper<DirectoryPerson>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new DirectoryPerson(
                    required(entry.getStringAttribute("employeeNumber"),
                        "employeeNumber"),
                    required(entry.getStringAttribute("uid"), "uid"),
                    entry.getDn().toString(),
                    required(entry.getStringAttribute("cn"), "cn"),
                    entry.getStringAttribute("mail")
                );
            }
        );
    }

    private static String required(String value, String attribute) {
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Directory entry is missing required attribute: "
                    + attribute);
        }
        // Preserve source casing; do not lowercase the ID automatically.
        return value.strip();
    }
}
```

`DirectorySyncProperties` is the application's typed configuration, for example using `@ConfigurationProperties(prefix = "sync.directory")`. You can define the record:

```java
package com.example.directory.sync;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "sync.directory")
public record DirectorySyncProperties(
    String sourceSystem,
    String peopleBase,
    int maxEntries,
    int minimumRecords
) {}
```

Enable configuration properties via `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties`.

### Key Points in the Reader

- `LdapOperations` is the abstraction; Spring Boot supplies `LdapTemplate` as the implementation.
- `base(properties.peopleBase())` restricts the search to the employee OU.
- Filter `objectClass=inetOrgPerson` selects the expected entry type.
- `attributes(...)` requests only the four needed attributes instead of loading the full directory entry.
- `employeeNumber`, `uid`, and `cn` are required in this lab; `mail` is optional.
- `entry.getDn()` captures the current locator. When an entry is moved or renamed, this value updates on the next sync.
- `countLimit` and `timeLimit` bound the lab search. If the dataset exceeds the cap or the server returns a partial/limit error, treat the snapshot as failed and never use it to deactivate existing records.

**Never enable `ignorePartialResultException` so the job proceeds as if it read complete data.** If the directory uses referrals, define the permitted naming contexts explicitly and ensure the snapshot covers the exact intended scope. When using paging, mark the snapshot complete only after all pages and cookies finish cleanly.

## 7. Validating the Snapshot Before Writing to the Database

Before upserting, verify:

1. Snapshot is non-empty per lab policy.
2. Record count is not below the configured minimum threshold.
3. Every entry has a valid stable ID, `uid`, DN, and display name.
4. Stable IDs are unique within the source.
5. No unhandled mapping errors, size/time limits, referrals, or partial results occurred.

Example validator:

```java
package com.example.directory.sync;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.stereotype.Component;

@Component
public class DirectorySnapshotValidator {

    private final DirectorySyncProperties properties;

    public DirectorySnapshotValidator(
            DirectorySyncProperties properties) {
        this.properties = properties;
    }

    public void validate(List<DirectoryPerson> people) {
        if (people.isEmpty()) {
            throw new IllegalStateException(
                "Empty directory snapshot; reconciliation refused");
        }

        if (people.size() < properties.minimumRecords()) {
            throw new IllegalStateException(
                "Snapshot is below the configured minimum record count");
        }

        Set<String> seen = new HashSet<>();

        for (DirectoryPerson person : people) {
            requireValue(person.sourceSubjectId(), "stable ID");
            requireValue(person.uid(), "uid");
            requireValue(person.relativeDn(), "DN");
            requireValue(person.displayName(), "display name");

            if (!seen.add(person.sourceSubjectId())) {
                throw new IllegalStateException(
                    "Duplicate stable ID in directory snapshot");
            }
        }
    }

    private static void requireValue(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing required field: " + field);
        }
    }
}
```

The validator aborts the entire run if any entry has a missing or duplicate stable ID. This is intentional: skipping a malformed entry and treating the rest as a complete snapshot could wrongly deactivate a valid employee.

### A Minimum Record Count Does Not Prove Completeness

`minimumRecords` is only a guard against suddenly reading 0 or far too few entries. It **does not prove** there were no partial results, replica lag, or ACL changes. You still need clean search/paging completion, the right endpoint, the right base/scope, and full read permissions.

If your organization has large workforce fluctuations, tune thresholds via monitored policy rather than hardcoding an invariant count from a lab example.

## 8. Writing Upserts by Stable Key

Simple JDBC repository using `JdbcTemplate`:

```java
package com.example.directory.sync;

import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class DirectoryProjectionRepository {

    private static final String UPSERT_SQL = """
        INSERT INTO directory_person_projection (
            source_system,
            source_subject_id,
            uid,
            relative_dn,
            display_name,
            email,
            active,
            last_seen_run_id,
            last_synced_at,
            deactivated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, TRUE, ?, CURRENT_TIMESTAMP, NULL)
        ON CONFLICT (source_system, source_subject_id)
        DO UPDATE SET
            uid = EXCLUDED.uid,
            relative_dn = EXCLUDED.relative_dn,
            display_name = EXCLUDED.display_name,
            email = EXCLUDED.email,
            active = TRUE,
            last_seen_run_id = EXCLUDED.last_seen_run_id,
            last_synced_at = CURRENT_TIMESTAMP,
            deactivated_at = NULL
        """;

    private final JdbcTemplate jdbc;

    public DirectoryProjectionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void upsert(
            String sourceSystem,
            List<DirectoryPerson> people,
            UUID runId) {

        jdbc.batchUpdate(
            UPSERT_SQL,
            people,
            200,
            (PreparedStatement ps, DirectoryPerson person)
                    -> bind(ps, sourceSystem, person, runId)
        );
    }

    private static void bind(
            PreparedStatement ps,
            String sourceSystem,
            DirectoryPerson person,
            UUID runId) throws SQLException {

        ps.setString(1, sourceSystem);
        ps.setString(2, person.sourceSubjectId());
        ps.setString(3, person.uid());
        ps.setString(4, person.relativeDn());
        ps.setString(5, person.displayName());
        ps.setString(6, person.email());
        ps.setObject(7, runId);
    }
}
```

The `ON CONFLICT` syntax is PostgreSQL-specific. For other databases, use the corresponding upsert/merge mechanism and verify isolation/locking semantics.

**Key point:** the conflict target is `(source_system, source_subject_id)`. When `uid`, `relative_dn`, or `email` changes, the database updates the same row because the stable key has not changed.

Never use `INSERT ... ON CONFLICT(email)` or `ON CONFLICT(dn)` as the identity link.

## 9. Deactivating Missing Records Only After a Complete Snapshot

If an employee is absent from a snapshot, they may have left the organization—but it could also mean:

- LDAP search hit a partial result;
- A referral was ignored;
- The bind account lost read permissions on an OU;
- The job hit a lagging read replica;
- The search hit a size or time limit;
- A page in a paged search failed;
- The base DN configuration changed;
- Network connectivity dropped mid-read.

Therefore, **absence in a single read is never enough on its own to conclude someone left the company**.

In this lab, we adopt a clear rule: `ou=people` is the complete snapshot of employees managed by the application. Only when the reader returns cleanly and the validator passes do we reconcile absent rows. In production, the source may also provide explicit employment or account-status attributes rather than inferring active status solely from presence in an OU.

### SQL to Deactivate Unseen Rows

```sql
UPDATE directory_person_projection
SET active = FALSE,
    deactivated_at = CURRENT_TIMESTAMP,
    last_synced_at = CURRENT_TIMESTAMP
WHERE source_system = ?
  AND active = TRUE
  AND last_seen_run_id <> ?;
```

This statement executes **only after the full snapshot has been upserted successfully** and within the same PostgreSQL transaction. Rows seen in the current run have `last_seen_run_id` equal to the current run ID, so they remain active.

Do not physically delete business records. `active=false` is a projection state; orders, approvals, and audit trails must be retained according to retention policies.

### Empty Snapshot Case

In this lab, empty snapshots are rejected. In real systems, an OU might legitimately become empty after a reorganization. That requires an explicitly approved workflow confirming the endpoint, base, scope, and expected count before deactivating all projections. Never let an empty snapshot trigger automatic mass deactivation.

## 10. Coordinating the Sync Run and PostgreSQL Transaction

Each sync execution gets its own UUID. The `directory_sync_run` table distinguishes running, completed, and failed runs.

Flow:

1. Record run as `STARTED`.
2. Read the LDAP snapshot outside any SQL transaction.
3. Validate snapshot and completeness.
4. Open the PostgreSQL transaction.
5. Upsert all entries with the run ID.
6. Deactivate projections not seen in this run.
7. Mark the run `COMPLETED` and save the record count.
8. Commit.
9. On error, roll back projection changes; update the run status to `FAILED` after rollback.

```mermaid
sequenceDiagram
    participant Job as Sync job
    participant LDAP as Directory
    participant DB as PostgreSQL
    Job->>DB: INSERT sync_run STARTED
    Job->>LDAP: Search complete snapshot
    LDAP-->>Job: DirectoryPerson list
    Job->>Job: Validate IDs, duplicates, completeness
    Job->>DB: BEGIN
    Job->>DB: Batch UPSERT with run_id
    Job->>DB: Deactivate rows not seen in run
    Job->>DB: Mark sync_run COMPLETED
    Job->>DB: COMMIT
    Note over Job,DB: On failure: rollback projection transaction, mark run FAILED
```

Service example:

```java
package com.example.directory.sync;

import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class DirectorySyncService {

    private final DirectorySnapshotReader reader;
    private final DirectorySnapshotValidator validator;
    private final DirectoryProjectionRepository projection;
    private final DirectorySyncProperties properties;
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactionTemplate;

    public DirectorySyncService(
            DirectorySnapshotReader reader,
            DirectorySnapshotValidator validator,
            DirectoryProjectionRepository projection,
            DirectorySyncProperties properties,
            JdbcTemplate jdbc,
            TransactionTemplate transactionTemplate) {
        this.reader = reader;
        this.validator = validator;
        this.projection = projection;
        this.properties = properties;
        this.jdbc = jdbc;
        this.transactionTemplate = transactionTemplate;
    }

    public SyncResult synchronize() {
        UUID runId = UUID.randomUUID();
        String source = properties.sourceSystem();

        jdbc.update("""
            INSERT INTO directory_sync_run
                (run_id, source_system, status)
            VALUES (?, ?, 'STARTED')
            """, runId, source);

        try {
            // Read LDAP before opening the SQL transaction.
            List<DirectoryPerson> snapshot = reader.readSnapshot();
            validator.validate(snapshot);

            transactionTemplate.executeWithoutResult(status -> {
                projection.upsert(source, snapshot, runId);

                int deactivated = jdbc.update("""
                    UPDATE directory_person_projection
                    SET active = FALSE,
                        deactivated_at = CURRENT_TIMESTAMP,
                        last_synced_at = CURRENT_TIMESTAMP
                    WHERE source_system = ?
                      AND active = TRUE
                      AND last_seen_run_id <> ?
                    """, source, runId);

                jdbc.update("""
                    UPDATE directory_sync_run
                    SET status = 'COMPLETED',
                        completed_at = CURRENT_TIMESTAMP,
                        record_count = ?,
                        deactivated_count = ?
                    WHERE run_id = ?
                    """, snapshot.size(), deactivated, runId);
            });

            return new SyncResult(runId, snapshot.size(), true);

        } catch (RuntimeException ex) {
            // TransactionTemplate has already rolled back before control enters catch.
            // Store only a generic error code; never record DNs/attributes/secrets.
            try {
                jdbc.update("""
                    UPDATE directory_sync_run
                    SET status = 'FAILED',
                        completed_at = CURRENT_TIMESTAMP,
                        error_code = 'DIRECTORY_SYNC_FAILED'
                    WHERE run_id = ?
                    """, runId);
            } catch (RuntimeException statusFailure) {
                ex.addSuppressed(statusFailure);
            }
            throw ex;
        }
    }

    public record SyncResult(
        UUID runId,
        int recordsSeen,
        boolean completed
    ) {}
}
```

`SOURCE` in early discussions is simplified for brevity; here `sourceSystem` is injected from configuration—never let HTTP callers choose the source system. You should also configure a lock preventing two sync runs for the same source from running concurrently (scheduler lock, database advisory lock, or job coordinator) so an older snapshot cannot overwrite a newer one.

### Why Not Annotate the Whole Method with `@Transactional` While Reading LDAP?

Avoid holding a SQL transaction open across LDAP/network calls. If LDAP takes 10 seconds, the PostgreSQL connection and transaction locks remain held for 10 seconds. Separating snapshot reading from the database transaction reduces database resource hold times.

`TransactionTemplate` in this example wraps only **upsert + deactivation + completion marking**. LDAP is not part of that transaction.

## 11. Running the Lab and Inspecting Results

Once the test LDAP server and PostgreSQL are configured:

1. Create the tables via SQL migration.
2. Import the two LDAP entries `EMP-1001` and `EMP-1002`.
3. Start the application with the proper environment variables.
4. Invoke the `synchronize()` job/service once.
5. Inspect the projection and sync run tables.

Example query:

```sql
SELECT
    source_system,
    source_subject_id,
    uid,
    relative_dn,
    display_name,
    email,
    active,
    last_seen_run_id
FROM directory_person_projection
ORDER BY source_subject_id;
```

Expected output:

| source_system | source_subject_id | uid | display_name | active |
| --- | --- | --- | --- | --- |
| CORP_LDAP | EMP-1001 | linh | Linh Nguyen | true |
| CORP_LDAP | EMP-1002 | mai | Mai Tran | true |

Check the run record:

```sql
SELECT run_id, source_system, status, record_count,
       deactivated_count, started_at, completed_at
FROM directory_sync_run
ORDER BY started_at DESC;
```

A successful run shows `status=COMPLETED`, `record_count=2`, and `deactivated_count=0`.

## 12. Key Test: Changing DN, uid, and Email

This step demonstrates the stable key in action.

Modify entry `EMP-1001` in the test LDAP server from:

```text
dn: uid=linh,ou=people,dc=example,dc=org
uid: linh
mail: linh@example.org
employeeNumber: EMP-1001
```

to:

```text
dn: uid=linh.nguyen,ou=people,dc=example,dc=org
uid: linh.nguyen
mail: linh.nguyen@example.org
employeeNumber: EMP-1001
```

When the RDN changes, use LDAP ModifyDN to rename the entry and ensure the old entry no longer exists; exact LDIF/CLI syntax depends on your test server. This example keeps the entry inside the `ou=people` subtree so snapshot searches continue to see it. Moving an entry outside the synced base/scope causes the job to treat it as absent and deactivate the projection per policy. Do not create a second entry with the same `employeeNumber` and mistake that for a rename.

Run the sync a second time. Expected results:

| Field | Before | After |
| --- | --- | --- |
| `source_subject_id` | EMP-1001 | **EMP-1001** |
| `uid` | linh | linh.nguyen |
| `relative_dn` | uid=linh,ou=people | uid=linh.nguyen,ou=people |
| `email` | linh@example.org | linh.nguyen@example.org |
| Row count for EMP-1001 | 1 | **1** |

Verification SQL:

```sql
SELECT COUNT(*)
FROM directory_person_projection
WHERE source_system = 'CORP_LDAP'
  AND source_subject_id = 'EMP-1001';
```

The count must be **1**. If it becomes 2, the application may be keying on DN/email or mis-mapping the stable ID.

This is also why old DNs should not be kept in the table as the linkage key. If rename history is needed, write to a separate audit/event table rather than turning locator history into primary identity.

## 13. Testing an Entry Disappearing from the Source

In the test directory, delete entry `EMP-1002` from the source OU or move it to a naming context outside the configured snapshot. Perform this only on lab data.

Run the sync a third time. Because the complete snapshot no longer includes `EMP-1002`, its projection flips to `active=false`:

| source_subject_id | active | Meaning |
| --- | --- | --- |
| EMP-1001 | true | Still present in snapshot |
| EMP-1002 | false | Absent from complete snapshot |

Verify:

```sql
SELECT source_subject_id, active, deactivated_at
FROM directory_person_projection
WHERE source_system = 'CORP_LDAP'
ORDER BY source_subject_id;
```

Do not physically delete the row. Order and approval tables still reference `source_system + source_subject_id`. If the application needs historical display names, keep a minimal snapshot per retention policy.

**In production, "entry no longer in OU" is only a source-policy signal.** If the directory keeps entries while disabling accounts via a status attribute, read that attribute and apply explicit mapping. Do not infer employment termination solely from entry presence or absence when HR/IdP is the authoritative source.

## 14. Failure Testing: Never Deactivate Erroneously

This is the most critical part of the lab. Prove that the following failure cases **never** trigger reconciliation.

### 14.1. Empty Snapshot

Simulate the reader returning an empty list. The validator must throw an exception. No upsert/deactivation transaction executes; existing projections retain their state.

### 14.2. Missing Stable ID

An entry has `uid` and `mail` but lacks `employeeNumber`. The reader/validator must fail the entire run. Never fall back to `mail`.

### 14.3. Duplicate Stable ID

Two entries share `employeeNumber=EMP-1001` within one source. The validator must fail before any DB transaction. Never pick the first entry and ignore the second.

### 14.4. Partial Search or Unhandled Referral

If a search hits a referral, restrictive ACL, time/size limit, or failed page, the snapshot must not be treated as complete. Never enable ignoring partial exceptions so the job continues and deactivates unread people.

### 14.5. Reading from a Lagging Replica

If a job queries a replica that has not received recent updates, the snapshot may miss entries or return stale state. Choose an endpoint with appropriate consistency semantics, monitor replication lag, and apply grace periods/reconciliation before deactivation.

### Outcome Matrix

| Scenario | Upsert executed? | Missing rows deactivated? | Run Outcome |
| --- | --- | --- | --- |
| Complete, valid snapshot | Yes | Yes, in the same transaction | COMPLETED |
| Unexpected empty snapshot | No | No | FAILED |
| Missing stable ID | No | No | FAILED |
| Duplicate stable ID | No | No | FAILED |
| Search timeout/size limit | No | No | FAILED |
| Unhandled referral/partial result | No | No | FAILED or dedicated partial state |
| PostgreSQL error mid-batch | Whole transaction rolled back | Rolled back | FAILED |
| LDAP disconnected before snapshot | No | No | FAILED |
| Replica lag exceeds threshold | No, or deferred for reconciliation | No | FAILED/DEFERRED per policy |

In the lab code, `SyncResult` only has boolean `completed`; production systems should record richer statuses such as `FAILED_SOURCE_READ`, `FAILED_VALIDATION`, `FAILED_DATABASE`, `PARTIAL`, and `DEFERRED_REPLICA_LAG`.

## 15. Integration Testing with Spring Boot

Mocks are helpful for testing validators and orchestration, yet they cannot prove LDAP schemas, base DNs, ACLs, DN mappings, or paging work. Use a dedicated test directory and a test PostgreSQL database.

Example test verifying stable ID preservation after locator attributes change:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class DirectorySyncIntegrationTest {

    @Autowired
    DirectorySyncService syncService;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void repeatedSyncUsesStableIdentity() {
        syncService.synchronize();

        Integer firstCount = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM directory_person_projection
            WHERE source_system = 'CORP_LDAP'
              AND source_subject_id = 'EMP-1001'
            """, Integer.class);

        syncService.synchronize();

        Integer secondCount = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM directory_person_projection
            WHERE source_system = 'CORP_LDAP'
              AND source_subject_id = 'EMP-1001'
            """, Integer.class);

        assertEquals(1, firstCount);
        assertEquals(1, secondCount);
    }
}
```

This test proves repeated sync runs do not create duplicate rows in the database. To test renames and email changes, update the LDAP entry in the test fixture between two sync calls and assert that the primary key stays the same while the locator and email update.

### Additional Tests to Write

| Test | Action | Expectation |
| --- | --- | --- |
| **T1 — Initial sync** | Load two fixtures and run sync | Creates two projection rows |
| **T2 — Idempotent rerun** | Re-run with the same snapshot | Creates no additional rows |
| **T3 — Rename RDN** | Change `uid` and DN while keeping `employeeNumber` | Same row is updated |
| **T4 — Move OU** | Move entry into a child OU inside the synced `ou=people` subtree | Stable key unchanged; locator updated |
| **T5 — Email change** | Change `mail` | Same row updated, no new person created |
| **T6 — Missing entry** | Delete one fixture, then read complete snapshot | Projection becomes inactive |
| **T7 — Empty snapshot** | Reader returns 0 entries | Run failed; no deactivation |
| **T8 — Missing stable ID** | Omit `employeeNumber` | Run fails before SQL transaction |
| **T9 — Duplicate ID** | Two entries share the same stable ID | Run fails; no upsert/deactivation |
| **T10 — LDAP timeout** | Stop server mid-search | Run fails; projections unchanged |
| **T11 — Partial/referral** | Incomplete search | No reconciliation |
| **T12 — SQL failure** | Inject error in batch upsert | Entire projection transaction rolls back |
| **T13 — Two sources** | Two sources share the same `employeeNumber` | Two separate rows keyed by `source_system` |
| **T14 — Rehire policy** | Rehire a former employee | Stable identity follows policy; never reuse ID if source forbids it |
| **T15 — Concurrent runs** | Two jobs for the same source run concurrently | Lock prevents stale snapshot from overwriting newer run |
| **T16 — Disabled account** | Entry remains present while account is disabled | Apply status attribute/policy rather than inferring from presence |

## 16. Scaling to Large Directories: Paging and Staging

This lab uses a small snapshot loaded into a `List` for clarity. With tens of thousands or millions of entries, do not hold the entire snapshot on the JVM heap by default.

### Paging

Use the LDAP Simple Paged Results Control (RFC 2696) if supported by the server. Each page fetches a batch of entries along with a continuation cookie. A paging sequence may require holding the same context/connection depending on server and provider; if the connection drops, the cookie may no longer be usable.

Critical rule: **until the last page is read, you do not have a complete snapshot**. If page 7 of 10 fails, never deactivate records absent from the first 6 pages. Multi-page LDAP searches also do not provide point-in-time snapshot isolation by default; if the directory changes during paging, rely on server change sequences/watermarks where supported, grace periods, or a subsequent reconciliation pass before revoking critical state.

### Staging Table

For large datasets, a more resilient design:

1. Create `sync_run` with status STARTED.
2. Read each LDAP page.
3. Validate stable IDs within each page and across the whole run (enforced via staging unique constraints).
4. Batch insert/update into a staging table tagged with `run_id`.
5. Once the cookie ends and every page succeeds, confirm snapshot completeness.
6. Inside a single DB transaction, merge staging into the projection table.
7. Deactivate projection rows absent from the current run's staging rows.
8. Mark the run COMPLETED and prune staging per retention rules.

Example staging key:

```sql
CREATE TABLE directory_person_stage (
    run_id             UUID         NOT NULL,
    source_system      VARCHAR(80)  NOT NULL,
    source_subject_id  VARCHAR(160) NOT NULL,
    uid                VARCHAR(160) NOT NULL,
    relative_dn        TEXT         NOT NULL,
    display_name       VARCHAR(300) NOT NULL,
    email              VARCHAR(320),
    PRIMARY KEY (run_id, source_system, source_subject_id)
);
```

The staging unique key catches duplicate stable IDs across the entire snapshot. If a duplicate insert occurs, the run must fail; never use `ON CONFLICT DO NOTHING` to hide duplicate source identities.

### Incremental Sync

Some directories provide dedicated change-tracking mechanisms such as Active Directory DirSync or OpenLDAP syncrepl/accesslog depending on architecture. There is no single uniform incremental change-feed API across all LDAP servers. Even when using incremental sync, schedule periodic full reconciliations to detect missed changes and drift.

## 17. Ownership, Security, and Personal Data

A projection is an **application-serving copy**, never an authoritative source of truth.

| Field | Example Authoritative Source | What the Application Should Do |
| --- | --- | --- |
| Stable employee ID | HR | Use as linkage key; never edit locally |
| Display name | HR/directory per governance | Update projection |
| Email | HR/IdP/directory per policy | Treat as a mutable attribute |
| DN | LDAP directory | Treat as current locator |
| Role/group membership | Directory/IdP or policy service | Map per authorization contract with freshness policy |
| Orders/approvals | Application database | Maintain per domain rules and retention |

Core principles:

- Sync only attributes the application genuinely needs.
- Never read or copy `userPassword`, tokens, secrets, or credentials.
- Restrict the bind account to read-only access on the required OU.
- Enforce TLS with certificate and hostname verification.
- Avoid logging full LDAP entries, emails, or DNs unnecessarily; use masked source keys where appropriate.
- Define retention and deletion/anonymization workflows for projections per data compliance requirements.
- When an employee leaves, deactivating the projection does not replace revoking sessions/tokens or updating authorization at the IdP.
- Never let an application mutate LDAP fields simply because it maintains a projection table; any write-back needs its own owner, API, and policy.

### Permissions and Stale Data

If LDAP is authoritative while the sync job runs hourly, the application may observe stale emails or statuses for up to one sync interval plus processing time. For authorization decisions, that lag may be unacceptable. Explicitly define:
- Which data may be cached or projected;
- Maximum acceptable staleness;
- When to query the authoritative endpoint directly;
- Invalidation or event mechanisms;
- Behavior when LDAP is unavailable.

Never rely indefinitely on a stale employee projection to grant sensitive privileges.

## 18. Lab Completion Checklist

- [ ] Test LDAP server has the OU and entries matching the `inetOrgPerson` schema.
- [ ] Stable ID follows an immutable, unique, non-recycled source contract.
- [ ] Database linkage key is `(source_system, source_subject_id)`.
- [ ] DN, `uid`, and `mail` are stored as updatable locators/attributes.
- [ ] Reader fetches only required attributes and uses a narrow base DN.
- [ ] Missing or duplicate stable IDs fail the snapshot; no fallback to email or DN.
- [ ] Snapshot completeness is verified: no partial results, no ignored referrals, complete paging, right endpoint.
- [ ] Upsert uses the stable key and runs inside a PostgreSQL transaction.
- [ ] Deactivation runs only after a complete snapshot and inside the same transaction as upsert.
- [ ] Empty or suspiciously small snapshots have guards and approval gates.
- [ ] Run history records STARTED/COMPLETED/FAILED and record counts.
- [ ] Renames, moves, and email changes do not create duplicate identities.
- [ ] Missing entries only deactivate projections per policy; business history is never deleted.
- [ ] Two sources sharing the same ID do not collide thanks to source namespacing.
- [ ] A lock prevents concurrent sync runs for the same source.
- [ ] Tests cover LDAP + PostgreSQL, failure modes, and partial/referral cases.
- [ ] Metrics track duration, counts, deactivated count, failure reasons, and staleness age.
- [ ] Credentials, PII, and TLS are managed according to policy.

## 19. Self-Assessment Questions

**Question 1.** Why should DN not be used as the primary key in an orders table?  
**Answer:** DNs change when entries are renamed or moved. Business history must link via a stable subject ID independent of current DIT location.

**Question 2.** An email changes from `linh@example.org` to `linh.nguyen@example.org`. Should the application insert a new row or update the existing row?  
**Answer:** Update the existing row because `(source_system, source_subject_id)` has not changed; email is only a contact attribute.

**Question 3.** Is `employeeNumber` guaranteed to be immutable in every directory?  
**Answer:** No. It is a valid stable ID only if HR/organization policy guarantees uniqueness, immutability, and non-recycling.

**Question 4.** Why namespace identifiers with `source_system`?  
**Answer:** Two directories or identity providers can issue the same ID string. Namespacing prevents cross-source collisions.

**Question 5.** A snapshot returns empty after the LDAP bind account loses read access to the OU. Should all projections be deactivated?  
**Answer:** No. That is an error or partial visibility, not proof that all employees disappeared. The run must fail without reconciliation.

**Question 6.** Page 7 of a paged search fails after 6 staging pages were written. May we merge and deactivate?  
**Answer:** No. The snapshot is incomplete; retain staging for investigation/cleanup without applying reconciliation.

**Question 7.** Can a PostgreSQL transaction roll back an LDAP search or LDAP Modify?  
**Answer:** No. They are separate resources. This lab only wraps PostgreSQL changes in a local transaction.

**Question 8.** Why not fall back to `mail` when `employeeNumber` is missing?  
**Answer:** Emails can change or be recycled. Falling back creates an unstable identity rule and risks merging two different people.

**Question 9.** If an employee leaves the company while their LDAP entry still exists, will the projection automatically know to become inactive?  
**Answer:** No, unless the source provides an explicit status attribute or policy. Entry presence does not necessarily equal active employment status.

**Question 10.** What is the risk if two sync runs for the same source execute concurrently?  
**Answer:** An older snapshot may write after a newer snapshot and erroneously deactivate records. Use a scheduler/database lock or per-source single-flight coordination.

## References

- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798.html)
- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html)
- [RFC 4511 — LDAP Protocol and Search](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
- [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html)
- [Microsoft — objectGUID attribute](https://learn.microsoft.com/en-us/windows/win32/adschema/a-objectguid)
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [Spring Framework — TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
