# Runbook for LDAP Unavailable or Schema Mismatch Errors

When a **Spring LDAP** application loses the ability to look up accounts or write entries, two root-cause groups must be separated immediately: **LDAP unavailable** (the directory service or connection is unreachable/unhealthy) and **schema mismatch** (data or operations violate the directory's schema). They share similar symptoms at the API layer—failed logins, errors creating users, stalled sync jobs—yet differ sharply in remediation path, incident ownership, and whether retries are safe.

This lesson belongs to the **Operations** chapter of the **SPRING_LDAP** module. It serves as a runbook when systems access LDAP via `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM, covering TLS connections, binds, pooling, searches, entry operations, error handling, and recovery testing. Examples assume an illustrative directory with base DN `dc=example,dc=org`. Server names, OUs, alert thresholds, and commands are **illustrative samples**: in practice, always use organization-approved environments, permissions, and change procedures.

> **Runbook safety rule:** Prioritize read-only checks and sanitized data. Never brute-force passwords, never disable TLS or hostname verification, never edit schemas/ACLs ad hoc, never run test writes/deletes in production, and never auto-retry writes after a timeout before reconciling state.

## 1. Quick Triage Summary

| Initial Symptom | Primary Hypothesis | Initial Check | Mitigation Action |
| --- | --- | --- | --- |
| Timeout, connection refused, DNS failure, TCP reset | **Unavailable** due to DNS/network/server | Endpoint, DNS, TCP, node status, errors in other apps | Fail over to a configured/approved replica if appropriate; shed load and raise dependency incident |
| TLS handshake/certificate/hostname failure | **Unavailable** due to secure-channel setup | Truststore, certificate chain, hostname, clock, recent cert changes | Restore valid cert/trust config; **never disable TLS verification** |
| Bind fails with LDAP result code 49 | **Authentication/configuration** | Distinguish service bind vs. user login; secret rotation status | Investigate config and identity; avoid repeated retries that lock accounts |
| LDAP result code 50 on write | **ACL/permission** | Active LDAP identity, permissions on DN/attribute, ACL changes | Investigate permissions and provisioning policy; do not treat as network error |
| LDAP result code 65 on create/modify | **Schema mismatch** | `objectClass`, `MUST/MAY`, payload, and receiving server's schema | Pause failing write path; inspect mapper/profile or recent release |
| Result code 21, 19, or 17 | **Syntax/constraint/schema** | Type, length, multiplicity, attribute name, and schema extensions | Reproduce on test directory; fix data or profile |
| Some nodes work while others return code 65 | **Inconsistent schema/replicas**, or diverging write routes | Compare schemas/configs/versions across involved nodes | Avoid shifting traffic blindly; coordinate with directory team to restore consistency |
| Slow queries and exhausted connection pool | **Load, timeouts, or pooling config** | p95/p99 latency, pool wait, connection count, server limits | Restrict broad queries; throttle concurrency safely |

**An error returned by the directory does not automatically mean unavailable.** For example, `objectClassViolation` proves the server processed and rejected the operation under schema rules; raising timeouts or retrying the identical payload will not fix it.

## 2. Before Acting: Scope and Authorization

This runbook applies when:

- Searches/lookups fail even though requests pass input validation.
- The service account fails to bind or LDAP requests repeatedly time out.
- Entry create/modify/rename/delete fails after an application, schema, ACL, or directory change.
- Different replicas return different outcomes, or failures occur per region/node.
- Directory sync jobs fail, retry endlessly, or accumulate abnormal backlogs.

**Never apply data or environment edits directly in production** without authorization from the accountable owner. Operators executing this runbook should be able to:

1. Read access-controlled dashboards/logs for both the application and LDAP services.
2. Run organization-approved **read-only** checks using a restricted-privilege identity.
3. Engage application operations, LDAP/IAM, networking, security, or secret-management owners depending on cause.
4. Coordinate changes, rollbacks, or failovers through established incident processes.

Before starting, record the **timestamp**, affected environment/region, impacted flows (login, lookup, create/modify entry), app version, LDAP node group, and user impact scope. Never paste user DNs, emails, passwords, raw filters, or exception messages containing secrets into public tickets.

### 2.1. Setting Priority by Impact

| Illustrative Impact Level | Signal | Coordination |
| --- | --- | --- |
| Critical | Authentication/lookup broken for most users, or essential account create/modify halted | Declare formal incident; prioritize restoring a safe serving path |
| High | One region, one node, one write path, or one user cohort affected | Assign owner, throttle/control traffic, monitor blast radius |
| Medium | Only specific payloads or a new object class triggers schema violations | Isolate failing path and fix profile/migration |
| Low | Reproduced only in staging with zero production impact | Preserve evidence and resolve via tested change |

Actual severity levels and thresholds must come from your **organization's SLOs/operational runbooks**; never replace internal alerting policy with this table.

## 3. General Triage Workflow Over Time

```mermaid
flowchart TD
    A["API/LDAP failure alert"] --> B["Record blast radius and requestId"]
    B --> C{"Failure before or after LDAP I/O?"}
    C -- "Before I/O" --> D["Input/business validation: do not blame directory"]
    C -- "After I/O / unknown" --> E{"LDAP result code received?"}
    E -- "No, transport/timeout" --> F["Branch A: Unavailable, TLS, DNS, pool"]
    E -- "65/21/19/17" --> G["Branch B: Schema and attributes"]
    E -- "49/50" --> H["Branch C: Identity/ACL"]
    E -- "Other" --> I["Investigate operation, DN scope, server, and code"]
    F --> J["Approved mitigation + recovery verification"]
    G --> J
    H --> J
    I --> J
```

### 3.1. First Minutes: Classifying the Error Group

1. **Verify the signal:** is the failure spike real? Does it hit all endpoints or only `search`, `bind`, `modify`, or `rename`?
2. **Inspect exception nature:** timeout/communication, authentication, permission, schema violation, or client validation error?
3. **Isolate scope:** one pod/JVM, one region, one LDAP node, one tenant, or the entire fleet?
4. **Correlate recent changes:** app deploys, `ContextSource` config, secret/certificate rotations, LDAP upgrades, schema/ACL edits, network policy changes.
5. **Follow the matching branch below**; never assume every Spring LDAP exception is a retryable network error.

### 3.2. During Investigation: Preserve Evidence and Contain Impact

- Record app version, change/config ID, operation type, and correlation ID.
- Separate the **read path** from the **write path**, since only one may be broken.
- Check whether errors come from one specific replica or only after routing/failover.
- Throttle non-essential queries and prevent retry storms; prioritize capping active background jobs.
- If considering rollback, verify upfront whether the previous release is compatible with newly applied data and schemas.

Do not let investigation mutate the system unnecessarily. In particular, **never trigger repeated failed binds with user credentials**, as doing so can trigger account lockouts.

## 4. Branch A — LDAP Unavailable

"Unavailable" can manifest as TCP timeouts, `connect refused`, DNS failures, TLS handshake failures, LDAP result codes `unavailable` (52) or `busy` (51), or provider connection exceptions. These are not the same root cause; inspect layer by layer:

```text
Application
  └─ LdapTemplate / LdapClient / ODM
       └─ ContextSource + pool / referral handling
            └─ DNS → TCP → TLS / StartTLS → LDAP bind
                 └─ Search / modify / server processing
```

### 4.1. Layered Diagnostic Checklist

| Layer | Question | Signals and Investigation Path |
| --- | --- | --- |
| DNS/service discovery | Does the endpoint resolve to the active target address? | Unresolved host, stale IP, changed SRV/service discovery |
| TCP/network | Can pods/hosts reach the allowed LDAP port? | Refused, timeout, firewall/security group, egress policy |
| TLS | Is the cert valid, chain/truststore accurate, hostname matching? | Handshake failure, PKIX/path validation, hostname mismatch |
| Bind | Which identity is rejected: service or user? | Result 49, secret rotation, account lockout, password policy |
| ACL | Bind succeeds yet operation is denied? | Result 50, missing subtree/attribute rights |
| Pool/context lifecycle | Stale connections or exhausted pool? | Pool wait, stale socket, surging concurrent requests |
| Query and server | Overly broad search, hit limits, or overloaded node? | `timeLimitExceeded`, `sizeLimitExceeded`, LDAP busy/high CPU |
| Replica/routing | Only one backend failing? | Errors correlate with host, region, replica, failover timing |

If DNS/TCP/TLS is broken, do not hunt for `objectClass` bugs first. If bind + search succeed and only `modify` fails, inspect ACLs/schema instead of declaring the directory unavailable.

### 4.2. Non-Mutating LDAP Checks

In an **authorized** environment, use standard LDAP CLI tools to query the root DSE or a pre-defined read-only entry. Example with OpenLDAP `ldapsearch`:

```bash
# Root DSE, fetching only advertised metadata (not every server
# allows sufficient anonymous reads; do not treat access denied as lost connectivity).
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -b "" -s base "(objectClass=*)" namingContexts supportedLDAPVersion
```

With a read-only identity and an approved health-check entry:

```bash
# -W prompts for the password interactively.
# NEVER use -w <password> since it leaks via command history/process list.
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=read-probe,ou=svc,dc=example,dc=org" -W \
  -b "ou=health,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass
```

If the system uses **StartTLS** on the LDAP port:

```bash
ldapsearch -LLL -x -ZZ \
  -H "ldap://ldap-test.example.org:389" \
  -D "cn=read-probe,ou=svc,dc=example,dc=org" -W \
  -b "ou=health,dc=example,dc=org" \
  -s base "(objectClass=*)" dn
```

`-ZZ` requires StartTLS to succeed before continuing. Use only the connection mode, host, CA bundle, account, and DN valid for your environment; the `ou=health` fixture must **exist and be readable**. The root DSE may be ACL-restricted, so lacking permission to read the root DSE is **not enough** to conclude LDAP is unavailable.

To inspect an LDAPS endpoint's certificate when policy permits:

```bash
openssl s_client \
  -connect ldap-test.example.org:636 \
  -servername ldap-test.example.org \
  -verify_return_error < /dev/null
```

The TLS command verifies transport connectivity and certificates at the TLS layer; **it does not prove** bind, schema, ACLs, or LDAP searches work. Never paste raw output containing internal hostnames into public channels. Never add flags skipping certificate verification just to turn a probe "green."

### 4.3. When to Pivot to `ContextSource` Configuration

Inspect the settings supplied to the application:

- `ldap://` or `ldaps://` URL list and ordering; do they point to valid endpoints?
- Does `base` match the environment? Are relative DNs passed to `LdapTemplate` accidentally getting the base appended twice?
- Do the service account's bind DN/secret match the version distributed by the secret manager?
- Does the connection use LDAPS or StartTLS, which truststore is loaded, and is hostname verification enforced?
- Are connect timeout, read timeout, pool size, idle handling, and retry policies configured and monitored?
- Was a new node added during failover, and does it share matching schema/ACLs?

In common JNDI LDAP providers, `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` environment properties bound connect/read wait times (in milliseconds). **How they are supplied to `ContextSource` depends on your Spring LDAP and provider configuration**; verify against the running environment rather than assuming a single universal Spring Boot property across all versions.

Never blindly raise all timeouts when the problem is an exhausted pool or overloaded server: doing so holds connections/threads longer and worsens system slowdowns.

### 4.4. Pooling, TLS, and Stale Connections

A pool can hold expired connections or sockets severed by a firewall/load balancer. Typical symptoms are error bursts after long idle periods, failovers, or backend certificate swaps. Steps:

1. Correlate failure rates against borrowed connections, waiting threads, and pool limits.
2. Inspect validation/eviction policies and connection lifetimes.
3. Confirm context accounts carry the expected identity and StartTLS handling is pool-compatible.
4. When approved, recreate contexts or coordinate rolling restarts/partial failovers instead of disrupting the whole service.

Never assume JNDI native pooling and every StartTLS mode combine safely. Check guidance matching your Spring LDAP version, JNDI provider, and `ContextSource` type; avoid reusing a connection authenticated under the wrong identity.

## 5. Branch B — Schema Mismatch

Schema mismatch occurs when an application creates/updates an entry with attributes, object classes, syntax, or structure forbidden by the directory. Some errors are caught early by the app; others surface only at the server due to custom schemas, plugins, or node-to-node drift.

### 5.1. LDAP Result Codes to Distinguish

| LDAP Result Code | Number | Typical Cause | Priority Check |
| --- | ---: | --- | --- |
| `objectClassViolation` | 65 | Missing `MUST`, wrong class, disallowed attribute | Object class chain, `SUP`, `MUST/MAY`, DIT content rules |
| `invalidAttributeSyntax` | 21 | Value violates LDAP attribute syntax | DN type, numeric/string syntax, encoding, data format |
| `constraintViolation` | 19 | `SINGLE-VALUE` violation, disallowed value/size/policy | Attribute schema, uniqueness, server-specific constraints |
| `undefinedAttributeType` | 17 | Attribute type unknown to schema | Name/alias/OID, undeployed schema extension |
| `attributeOrValueExists` | 20 | Duplicate value per server matching rule | `ADD` operation, normalization, multi-value handling |
| `noSuchAttribute` | 16 | Deleting/modifying nonexistent attribute or value | Modification items, current entry state |
| `namingViolation` | 64 | Violates naming rules or DIT structure | DN/RDN, naming context, DIT structure rules |
| `insufficientAccessRights` | 50 | ACL forbids the operation | Service account, DN, operation, and attribute |
| `entryAlreadyExists` | 68 | Target DN already exists | State conflict; not by default schema mismatch |

Numeric codes **guide** diagnosis, though providers do not always map them to identical exception classes. Spring LDAP translates JNDI exceptions into runtime exceptions; when exact LDAP codes are needed, inspect structured error fields and root causes **when genuinely available**, rather than parsing `exception.getMessage()` as a stable contract.

### 5.2. Example: `inetOrgPerson` Entry Missing `sn`

An improperly prepared entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
# sn not assigned
```

`person` is a structural object class requiring `cn` and `sn`. `organizationalPerson` and `inetOrgPerson` inherit that requirement. An entry creation missing `sn` can be rejected by the server with `objectClassViolation`.

**Proper investigation:** check whether the DTO/mapper omitted `sn`, normalization turned it empty, or the object class profile changed. If the server schema was extended, verify newly enforced constraints in the target environment.

Never attempt a "quick fix" by dropping `person` from `inetOrgPerson`'s `objectClass` list or adding unrelated structural classes outside the inheritance chain. Make the entry **schema-compliant** and fix the application profile/validation.

### 5.3. Schema Mismatch After Deployment

Practical diagnostic tree:

```text
A group of requests starts returning 65 / 21 / 19 / 17
    |
    +-- Only after an application deploy?
    |     -> diff mapper/DTO/profile before and after
    |     -> check newly added attributes or changed value types
    |
    +-- Only after a directory schema change?
    |     -> compare approved schema against live running schema
    |     -> verify rollout ordering and backward compatibility
    |
    +-- Failing only on one node or region?
    |     -> compare schema/ACL/config and replica routing
    |
    +-- Failing only on ADD/REMOVE/REPLACE?
          -> inspect entry state after modify,
             multi-valued attributes, RDNs, and MUST attributes
```

Common sources of schema drift:

- Code starts writing a new attribute before the schema extension is deployed to the directory.
- Application drops `cn`/`sn` or emits an invalid `objectClass` set.
- An attribute expected to be multi-valued is defined as `SINGLE-VALUE` in schema.
- `member` requires a valid DN, while the mapper passes a bare UID or malformed DN string.
- LDIF imports or ODM mappings alter binary attribute encoding.
- Some replicas have not received a schema update, or staging/production endpoints have diverging schemas.
- The directory enforces custom DIT content/structure rules, plugins, or policies unknown to local validators.

**Schema `MAY` does not grant write permission.** An attribute permitted by schema can still be rejected by ACLs; never alter schema to solve a permission error.

### 5.4. Inspecting Schema Without Modifying the Server

When authorized, read schema metadata published by the server. Under LDAP, the operational attribute `subschemaSubentry` on an entry can reveal the DN of the active subschema; query that schema entry to inspect `objectClasses` and `attributeTypes`:

```bash
# Step 1: read the subschema DN applying to a sample entry (if ACLs allow).
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=read-probe,ou=svc,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry
```

After confirming the returned schema DN, query **that exact DN** using approved tools and privileges:

```bash
# Example subschema DN; NEVER assume every server uses cn=subschema.
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=read-probe,ou=svc,dc=example,dc=org" -W \
  -b "cn=subschema" -s base "(objectClass=*)" \
  objectClasses attributeTypes
```

`cn=subschema` is only an example; use the real advertised DN. Some servers restrict schema read access or expose schema via separate admin APIs. Never treat an ACL error reading schema as proof the schema does not exist. When tracing `MUST` attributes, include inherited classes via `SUP`; inspect `SINGLE-VALUE`, syntaxes, aliases/OIDs, and server-enforced constraints.

Never paste full schema dumps or internal DNs into public tickets. If snapshots are needed for comparison, store them in a protected operational repository with access control, retention limits, and change tracking.

## 6. Branch C — Credential, ACL, and Contextual Errors

Not every LDAP error falls into Branch A or B:

- **`invalidCredentials` (49):** for a service bind, check secret rotation, lockouts, and `ContextSource` config. For a user login, treat it as a user authentication failure rather than declaring the directory unavailable.
- **`insufficientAccessRights` (50):** bind succeeded, yet the operation lacked permission; compare the exact LDAP identity's ACLs against the specific operation rather than blindly returning HTTP `403` to end users.
- **`noSuchObject` (32):** may mean a nonexistent search base/parent DN, double-appended base DN, or deleted entry. A successful search returning 0 results **differs** from `noSuchObject`.
- **`entryAlreadyExists` (68):** creating an already-present DN, possibly from a post-timeout retry or a race between concurrent writers.
- **`timeLimitExceeded` (3) / `sizeLimitExceeded` (4):** limits on a search operation, not attribute multiplicity exceeding schema.

If a client reports "directory unavailable" yet logs show only `invalidCredentials`, do not enable more retries. Repeated bad binds can lock accounts; escalate immediately to IAM/secret-management procedures.

## 7. Mapping Spring LDAP Errors for Investigation

At the adapter boundary, preserve the **internal cause** while translating errors into a stable enum. Never let controllers serialize raw LDAP diagnostics into public JSON.

Example error-handling skeleton for a write operation using `LdapTemplate`:

```java
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NamingException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;

enum DirectoryFailureKind {
    UNAVAILABLE,
    SCHEMA_MISMATCH,
    AUTHENTICATION_FAILURE,
    PERMISSION_FAILURE,
    CONFLICT,
    OTHER
}

final class DirectoryOperationFailure extends RuntimeException {
    private final DirectoryFailureKind kind;

    DirectoryOperationFailure(
            DirectoryFailureKind kind, Throwable cause) {
        super(kind.name(), cause);
        this.kind = kind;
    }

    DirectoryFailureKind kind() {
        return kind;
    }
}

// Placed inside the adapter, with validated template, DN, and Attributes.
void createEntry(
        LdapTemplate template,
        javax.naming.Name relativeDn,
        javax.naming.directory.Attributes attributes) {
    try {
        template.bind(relativeDn, null, attributes);
    } catch (NameAlreadyBoundException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.CONFLICT, ex);
    } catch (SchemaViolationException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.SCHEMA_MISMATCH, ex);
    } catch (NoPermissionException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.PERMISSION_FAILURE, ex);
    } catch (AuthenticationException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.AUTHENTICATION_FAILURE, ex);
    } catch (CommunicationException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.UNAVAILABLE, ex);
    } catch (NamingException ex) {
        throw new DirectoryOperationFailure(
                DirectoryFailureKind.OTHER, ex);
    }
}
```

This example is an **initial classification skeleton**: in real systems, verify provider-wrapped exceptions, timeouts, TLS, constraint violations, invalid attribute syntax, and exact behavior in your Spring LDAP version. Not every connection error surfaces directly as `CommunicationException`, nor does every schema mismatch throw strictly `SchemaViolationException`.

When full root-cause info is available in secured log channels, LDAP server codes can aid investigation. Never rely on `message.contains("LDAP: error code 65")` as your sole condition; provider messages are not a stable API and can contain sensitive data.

### 7.1. Never Expose LDAP Details in Public APIs

| Internal Error Group | Typical Appropriate API Response | What Not to Expose |
| --- | --- | --- |
| Invalid input before I/O | `400`/`422` with controlled field errors | Sensitive input values, constructed DNs/filters |
| DN conflict on create | `409` if caller is authorized to know state | Full entry DN or OU structure |
| Schema mismatch from mapping/release | Usually `500` with a stable app error code | Full `objectClass` list, schema diagnostics |
| Service bind/ACL failure | Usually internal `500` operational error | Service bind DN, secrets, or ACL policies |
| Directory unavailable | `503` or architecture-appropriate upstream error | Host, port, TLS chain, replica names |
| Timeout after write operation | Indeterminate outcome notice with tracking ID | Claiming the write rolled back without evidence |

A user-login `invalidCredentials` error may map to `401` per login contract, which is **distinct** from a service-account bind failure inside a user-creation endpoint.

## 8. Targeted Mitigation by Cause—No Blind Retries

### 8.1. When LDAP Is Genuinely Unavailable

Actions depend on architecture and approved authority:

1. Trigger the appropriate alert/incident and notify the LDAP endpoint owner.
2. Throttle sync job concurrency, shed non-essential traffic, or engage a circuit breaker to curb request storms.
3. Validate configured replicas/failover targets; route traffic only to nodes possessing the **consistent schema, ACLs, and data** required by the active flow.
4. If a recent deploy broke secrets/certificates/configs, roll back or remediate via change control; never bypass TLS.
5. As connectivity returns, ramp traffic gradually while watching load and p95 latency instead of unleashing queued traffic all at once.

**Reads and writes differ:**

- Searches/lookups may use bounded retries (timeouts, exponential backoff, jitter) on transient errors when SLOs allow; results may still shift between two reads.
- For `bind`/create, `modify`, `delete`, `modifyDN`: after a timeout, the server **may have executed the operation** before the response was lost. Retrying the identical write can cause conflicts or duplicate effects.
- Business-level **idempotency and state reconciliation** are required before retrying writes; a single post-timeout lookup does not guarantee every side effect is consistent.

No blanket `"retry=true"` flag can replace per-operation impact analysis.

### 8.2. On Schema Mismatch

1. **Isolate the failing data and release:** only a new `objectClass`, only post-migration, or a specific update path?
2. **Halt the broken write path** or disable the new feature emitting incompatible payloads; keep safe read paths serving if healthy.
3. **Compare the app profile against server schema:** inherited `MUST` attributes, `MAY`, `SINGLE-VALUE`, syntax, naming rules, and ACLs.
4. **Reproduce in test LDAP** with representative schema/config before touching production.
5. Choose remediation:
   - Roll back the app if the release writes an attribute not yet permitted by schema and rollback is compatible with existing data.
   - Roll out the schema update through approved change control if it was intended, verifying all nodes/replicas and older app versions.
   - Fix DTOs/mappers/validation or source data if the payload itself is wrong.
6. Test representative write operations **in the test environment**, then deploy and verify via an authorized operation in production.

**Never patch production schema on the spot just because code 65 appeared**, never disable schema enforcement, never add unrelated structural object classes, and never let requests supply arbitrary `objectClass` values.

### 8.3. Rollback Conditions and Migration Caveats

Application rollback is not always safe: a schema migration may alter attribute definitions, plugins, existing entries, or write paths. Before rolling back, check:

- Can the older version read newly written data?
- Is the new schema backward-compatible?
- Which replicas have already applied the change?
- Are active jobs or queues carrying payloads in the new format?
- Must writes be frozen, data transformed, or migration completed in a specific order?

**Schema** rollback is typically riskier than app rollback and may be impossible once data has been written under the new schema. Always follow a recovery plan approved by the directory/IAM team instead of assuming `ldapmodify` can cleanly undo everything.

## 9. Tracking Recovery with Meaningful Signals

Metrics separate "socket opened" from "business flow working":

| Metric Group | Signal | Meaning |
| --- | --- | --- |
| Availability | Success rate of **read-only probe** with right identity and base | LDAP dependency actually serves basic operations |
| Latency | p50/p95/p99 by operation type | Detects load/pool stress before hard timeouts hit |
| Error classification | `unavailable`, `schema_mismatch`, `auth`, `permission`, `conflict` | Shows error mix shifting after mitigation |
| Connection/pool | Active, idle, wait time, eviction/stale connections | Diagnoses connection bottlenecks |
| LDAP nodes | Failure and latency per node/region **in internal observability** | Reveals replica/routing inconsistencies |
| Sync queues | Backlog, oldest item age, retry count, dead-letter | Measures lingering impact after connectivity returns |
| Business success | Valid user creation succeeds, newly written entry readable in approved test/flow | End-to-end verification beyond port pings |

Never put `uid`, email, DN, filter, or request IDs into high-cardinality **metric labels**. Sensitive details needed for deep diagnosis belong only in secured, sanitized logs.

### 9.1. Probes/Readiness Must Be Least-Privilege and Low-Load

A sound probe should:

- Use a dedicated read-only health-check identity if policy permits.
- Query a **fixed, real entry** in an authorized health/test branch with narrow scope.
- Run with bounded timeouts and sensible intervals rather than running broad subtree scans every second.
- Return internal states like `UP`, `DEGRADED`, `DOWN` without exposing LDAP URLs, DNs, or raw exceptions.
- Separate **JVM liveness** from **LDAP readiness**. Avoid restarting every pod continuously just because upstream LDAP is briefly impaired.

A green TCP health check proves only that the port accepts connections; it does not verify bind/search/ACLs or schema. A green read-only probe also **does not prove** write paths work or that schemas match new payloads.

### 9.2. Sanitized Incident Log Sample

```json
{
  "event": "ldap.operation.failed",
  "operation": "createPerson",
  "failureClass": "SCHEMA_MISMATCH",
  "appVersion": "release-42",
  "region": "zone-a",
  "requestId": "req-8c21",
  "ldapResultCode": 65
}
```

Include `ldapResultCode` only when extracted **reliably**. Original exceptions may stay in restricted log channels for investigation, provided you verify they exclude DNs, filters, hostnames, or personal attribute values. Never log credentials, passwords, private keys, `userPassword`, full `Attributes`, or sensitive binary payloads.

## 10. Recovery Verification Criteria

Do not close an incident merely because a single `ldapsearch` succeeded. A sign-off checklist should verify:

- [ ] DNS, TCP, and TLS to required LDAP endpoints comply with security configuration.
- [ ] Service bind with the intended identity succeeds; no new wave of `invalidCredentials`.
- [ ] Representative searches/lookups succeed with proper scope and permissions.
- [ ] Affected write operations produce valid outcomes on an **approved test path or canary**; never write dummy test data to arbitrary production trees.
- [ ] `UNAVAILABLE`/`SCHEMA_MISMATCH` exception rates remain within defined SLO thresholds over a representative observation window.
- [ ] No relevant schema/ACL differences remain across traffic-serving nodes.
- [ ] Backlogs/retry queues drain cleanly without post-recovery retry storms.
- [ ] Zero indeterminate write operations remain unreconciled.
- [ ] No temporary workaround weakens TLS, ACLs, or auditability.
- [ ] Both application and LDAP/IAM owners confirm the impact scope is resolved.

If only searches recover while creates/modifies still fail schema validation, the incident is **not fully resolved** for write workflows.

## 11. Rehearsing the Runbook in a Test Environment

Rehearse periodically on a test directory with representative schemas, TLS, and ACLs; never intentionally inject faults in production. Recommended matrix:

| Scenario | Safe Simulation in Test | What to Observe |
| --- | --- | --- |
| LDAP unreachable | Stop test container or block egress **in an isolated environment** | Classified as `UNAVAILABLE`, endpoint hidden, bounded retries |
| Wrong DNS/port | Point test `ContextSource` to a controlled dummy endpoint | Connect timeout and proper alert |
| Untrusted TLS chain | Use a test CA missing from the test truststore | Fails closed; never skips certificate verification |
| Wrong service credential | Use an invalidated test identity | Classified as auth failure; stops retries before lockout |
| ACL denies modify | Bind with a read-only test identity | Classified as permission failure, not invalid input |
| `inetOrgPerson` missing `sn` | Submit dummy entry in test LDAP | Server rejects schema; adapter maps error accurately |
| Unknown schema attribute | Use an undefined test attribute name | Recognizes `undefinedAttributeType` or matching response |
| `SINGLE-VALUE` violation | Send multiple values to a single-valued test attribute | Investigates constraint/schema; does not retry identically |
| Schema drift across nodes | Run two test nodes with intentionally differing schemas | Isolates per-node symptoms instead of blaming general networking |
| Timeout after create | Inject fault dropping response after server may have committed | Does not blindly retry write; reconciles state |
| Failover/reconnect | Restart test backend and inspect pool | Does not hold broken connections forever; recovers within SLO |

With Spring LDAP, unit tests can mock `LdapTemplate` to verify adapter error classification and confirm HTTP handlers redact sensitive info. **Integration tests** are required to verify real schemas, binds, TLS, ACLs, pooling, and server behavior.

## 12. Incident Report and Handoff Template

Use the minimal template below, populated solely with **metadata approved for internal channels**:

```text
INCIDENT: <incident ID>
Started at: <timestamp, timezone>
Environment / region: <prod / staging / region>
Impact: <login / search / create / modify; scope>
Status: <investigating / mitigated / resolved>
Owner: <application / LDAP-IAM / network / security>

Symptoms:
  - Error class: <UNAVAILABLE / SCHEMA_MISMATCH / AUTH / ACL / OTHER>
  - Operation: <bind / search / modify / rename / delete>
  - Error rate, latency, backlog: <sourced metrics>
  - Sanitized sample RequestId: <id>

Recent changes:
  - App version / config: <version>
  - LDAP schema / ACL / cert / endpoint: <change ticket>

Checks performed:
  - Read-only probe and TLS status: <result>
  - Schema/profile or replica diff: <result>
  - Signs of data inconsistency: <yes/no/unknown>

Mitigation / rollback:
  - Approved action: <description>
  - Approver and timestamp: <details>
  - Remaining risk: <description>

Recovery verification:
  - Error rate and latency: <pass/fail>
  - Authorized search/bind/canary: <pass/fail>
  - Backlog and indeterminate writes: <status>

Follow-up:
  - Root cause / corrective action: <owner + deadline>
  - Monitoring tests and docs to add: <description>
```

Never copy passwords, full DNs, schema dumps, raw filters, or raw provider error messages into public reports. When investigation requires those details, store them in access-controlled investigative channels with appropriate classification and retention limits.

## 13. Quick-Reference Checklist for On-Call Operators

- [ ] Distinguish **unavailable, schema mismatch, authentication, ACL, conflict, and input error** before deciding to retry.
- [ ] Scope failures by endpoint, operation, application, node, and change timestamp.
- [ ] Prioritize read-only probes with a restricted identity; protect TLS, hostnames, and secrets.
- [ ] For unavailable, diagnose in order: DNS → TCP → TLS → bind → pool → operation.
- [ ] For schema mismatch, inspect object classes, `SUP`, `MUST/MAY`, attribute syntax, and server nodes.
- [ ] Do not confuse service-bind `invalidCredentials` with end users mistyping passwords.
- [ ] Do not treat search `sizeLimitExceeded` as an attribute multiplicity schema limit.
- [ ] Never parse exception messages as a stable protocol or expose LDAP internals in APIs.
- [ ] Never raise timeouts or blindly retry writes when the server may have already executed them.
- [ ] Never alter production schema/ACLs, disable TLS, or force failover outside approved procedures.
- [ ] Ensure mitigations leave no incompatible write paths or schema-lagging replicas behind.
- [ ] Verify **both read and write paths** plus backlogs before declaring recovery.
- [ ] Complete incident records, owner handoff, root cause, and preventive actions; rehearse in test LDAP.

**Conclusion:** A useful Spring LDAP runbook does more than list exceptions. It must define how to **identify the exact root cause, test safely without adding risk, mitigate by failure class, and verify recovery from a business perspective**. For `LDAP unavailable`, focus on network, TLS, bind, pooling, and node health; for `schema mismatch`, focus on object class/attribute profiles, schema changes, and replica consistency. In both cases, protecting secrets, avoiding uncontrolled write retries, and coordinating with the right system owners are essential for safe operations.
