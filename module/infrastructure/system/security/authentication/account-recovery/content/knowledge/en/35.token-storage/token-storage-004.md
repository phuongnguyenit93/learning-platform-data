# Token database access — Controlling access to the recovery token database

## 1. The token database is an authorization boundary

A recovery token table is not merely a place to store a few random strings. It typically determines which secrets remain usable, which account they belong to, and what action they can be exchanged for. Access to that table therefore relates directly to the authority to reset a password or continue a recovery path.

**Token database access** is controlling which principals may read, insert, modify, or delete token data; within what scope; through which interface; and under what business conditions.

Two groups of questions must be answered simultaneously:

- Who can obtain enough data to guess, copy, or use a token?
- Who can alter state so that an invalid, expired, already used, or wrong-purpose token becomes accepted?

Merely hashing tokens before storage does not solve the second group of questions. A design with strong verification values that grants arbitrary update privileges can still expose an account-takeover path.

OWASP recommends that application database accounts hold only the minimum required privileges and that administrative accounts not be used for routine operations. That principle applies here to recovery data. [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html)

The roles, structures, and pseudocode in this article are illustrative designs. They must be adapted to service boundaries and the capabilities of the database engine in use.

## 2. Classify data before assigning permissions

A token record can hold different categories of data:

| Category | Examples | Risk on unauthorized access |
| --- | --- | --- |
| Original secret | Token in email or recovery code | Can serve as direct proof if other conditions are met |
| Verification value | Digest or MAC of the secret | Can assist offline guessing; must not be accepted directly as a token |
| Identifiers and scope | Tenant, account, flow, purpose | Can be altered to change target or expand privileges |
| Usage state | ACTIVE, CONSUMED, REVOKED, REPLACED | Can be modified to permit reuse |
| Timestamps | Issued, expires, consumed times | Can be modified to extend authority |
| Versions | Record version, generation, security epoch | May relate to concurrency control or revocation |
| Operational data | Delivery job ID, reason code, correlation ID | Can leak account activity or aid investigation |
| Decryptable delivery data | Envelope holding token for retry sending | Anyone with the data and decryption rights can recover the original secret |

Not every component needs to see all of these categories. Support staff who need to know that a link has expired typically do not need to read verifiers, full email addresses, or delivery data.

Column names can also mislead. If a `token_hash` column is accepted verbatim by an API as a token, it already acts as another bearer secret. Read permission on that column then carries very different consequences from an internal-only verifier.

## 3. Reads and writes create different types of risk

### Reading data

If the original token has high entropy and the server stores only an appropriate one-way verifier, reading a record does not necessarily allow immediately deriving the token. However, that does not make `SELECT` access harmless.

A copy may contain easily guessable short codes, sensitive metadata, account information, or encrypted data that another component can decrypt. A query exporting the entire table also escalates an incident from a single token to the entire system.

### Writing data

Write privileges can allow:

- Reassigning a token to a different account or purpose.
- Changing expiration timestamps.
- Moving a consumed record back to active state.
- Swapping a flow's current-token pointer.
- Deleting revocation details or consumption records.
- Inserting a new record with a verification value chosen by the writer.

For example, in a design using only an unkeyed digest, an actor with arbitrary write access can pick a secret S and insert S's digest into a record targeting a victim. If the application trusts that entire record, the writer has effectively forged proof accepted by the application.

A keyed MAC protects some cases when the key lies outside the exposed data scope. Yet it does not automatically protect all metadata or state. Fields not cryptographically bound can still be altered; an old valid state can also be replayed in a design lacking rollback protection.

Therefore, never conclude “we use HMAC, so database write accounts can be granted broadly.” Both confidentiality and the integrity of authorization decisions must be protected.

## 4. Assign permissions by domain operation

An illustrative privilege matrix:

| Principal | Required domain privileges | Data that must not be accessed arbitrarily |
| --- | --- | --- |
| Issuance component | Create tokens for permitted flows, write bound verifiers and metadata | Tokens of other accounts; modifying consumption history |
| Verification and consumption component | Read the exact record to verify, finalize consumption, and create restricted authority | Scanning the whole table; changing account or purpose |
| Delivery worker | Read delivery jobs and required envelopes during permitted window | Table-wide verifiers; authorization state of other flows |
| Cleanup job | Delete data eligible under retention policy | Issuing new tokens; setting state back to ACTIVE |
| Support tool | Read sensitivity-reduced metadata; request permitted actions | Original tokens, verifiers, direct write access to arbitrary columns |
| Audit component | Write or read events within granted scope | Retroactively altering business history |
| Migration role | Change schemas and permissions per deployment process | Must not be used as a routine runtime identity |

This is a separation of **domain capabilities**, not a requirement that every row always becomes a separate microservice.

If every role shares a single database credential with full privileges, separation in Java class names creates no privilege isolation. If a single process holds every credential, compromising that process can bypass most of the separation as well.

Role separation only matters when enforced via connection identities, object permissions, service interfaces, or appropriate operational boundaries. Do not just name a class `TokenReadRepository` and connect with the database owner account.

## 5. Choose narrow data interfaces

Three approaches are commonly combined:

### Table and column privileges

Grant only required operations, tables, and columns. A component that needs to mark consumption does not inherently need to modify `account_id`, `purpose`, `verifier`, or `expires_at`.

However, update permission on a status column can still be too broad if a caller can flip any row from `CONSUMED` back to `ACTIVE`. Column privileges must be paired with row predicates and state transitions.

### Read views

A support view might return only:

~~~text
flow_id
token_id
purpose
state
issued_at
expires_at
delivery_status_group
~~~

If the caller still has direct `SELECT` on the base table, the view is no longer a boundary hiding sensitive columns. Permissions on joined tables must also be reviewed so intentionally hidden data cannot be inferred.

### Bounded functions or domain APIs

Instead of letting callers update arbitrarily, expose operations such as:

~~~text
issueTokenForAllowedFlow(...)
redeemCurrentToken(...)
revokeRecoveryFlow(...)
deleteEligibleExpiredRecords(...)
~~~

The interface must enforce scope and state transitions, not merely wrap an arbitrary `UPDATE` statement.

A function taking `token_id` and `verified=true` creates no boundary against a compromised application if the caller can self-declare the verification outcome. You must understand which component is trusted to verify the secret and based on what evidence.

If verification is moved into the database, passed-in secrets may appear in query logs or parameters. In that case, protecting the interface, execution privileges, and logging system is part of the design; stored procedures do not make secrets vanish automatically.

## 6. Queries must enforce tenant, flow, and purpose

A lookup query needs an explicit scope. Parameterized SQL example:

~~~sql
SELECT
    token_id,
    flow_id,
    account_id,
    purpose,
    verifier,
    verifier_key_version,
    state,
    expires_at,
    row_version
FROM recovery_token
WHERE tenant_id = :trusted_tenant_id
  AND selector = :submitted_selector;
~~~

This is an illustrative query only, not the entire token acceptance decision.

`:submitted_selector` is input data. It only locates the record; finding a selector does not prove the sender knows the secret portion.

`:trusted_tenant_id` must come from a server-validated context. Do not use a client-supplied tenant ID, or an unverified `Host` header, as an access boundary.

After locating the record, the server must still check:

- The submitted secret matches the verifier.
- The target account and flow match stored state.
- The token's purpose permits the requested action.
- The token is current, unexpired, unused, and unrevoked.
- Additional conditions such as context bindings and risk policies remain satisfied.

Parameterized queries separate data from SQL structure. They do not prove the caller has permission to access the record. A perfectly parameterized SQL query can still return the wrong tenant if the scope predicate is missing.

Do not use `SELECT *` out of habit when only a small set of fields is needed. That avoids exposing extra data when the schema evolves and reduces passing sensitive token objects through unnecessary layers.

## 7. RLS is a defense layer, not an absolute guarantee

Some database engines support row-level security, restricting which rows a role can read or modify.

For instance, PostgreSQL 18 documentation notes that superusers and roles with `BYPASSRLS` bypass RLS; normal table owners also bypass it unless the corresponding `FORCE` setting is applied. [PostgreSQL 18 — Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html)

Implications for token data:

- Do not judge RLS effectiveness merely by seeing that a policy exists.
- Know whether the actual connection identity is an owner, superuser, or member of a role that can escalate privileges.
- Do not let a runtime role modify policies itself or switch to a stronger role arbitrarily.
- Privileged operations must be reviewed outside normal query paths.

If a policy reads the tenant from a session variable that the same caller can arbitrarily overwrite, the policy may catch some programming bugs but cannot isolate an application capable of running arbitrary SQL.

With connection pools, tenant context or role state must not leak from a prior request to the next. Setting and clearing context must have transaction boundaries or appropriate management, including on error paths.

RLS also does not enforce single-use semantics, secret verification, or decide whether a password-reset token may bypass MFA. Those remain part of recovery logic.

## 8. Be cautious with owner-privileged functions

In PostgreSQL, `SECURITY DEFINER` runs a function with the privileges of the function's owner. If used to restrict runtime table permissions, the function itself becomes a privileged gateway that must be tightly designed.

PostgreSQL documentation requires attention to `search_path`, avoiding schemas writable by untrusted parties, and notes that new functions default to granting `EXECUTE` to `PUBLIC`. [PostgreSQL 18 — CREATE FUNCTION: Writing SECURITY DEFINER Functions Safely](https://www.postgresql.org/docs/18/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY)

A token design must examine at least:

- Who owns the function and what privileges does the owner hold?
- Which roles are granted execute access to the exact function signature?
- Does the function itself validate tenant, flow, state, and action?
- Is dynamic SQL constructed from untrusted data?
- Are object names resolved within trusted schemas?
- Can a caller alter the function definition or create objects causing name shadowing?
- Can the return value inadvertently leak verifiers or other accounts' data?

Do not use a high-privilege function to return an entire token row and call it “access through a narrow interface.” Restrictions must live in the behavior and returned data itself.

If only one specific operation is needed, the function owner does not need instance-wide administrative privileges either. The function's privilege scope should be just enough for the task.

## 9. Token consumption must be consistent with granting authority

A read showing `state=ACTIVE` does not guarantee the token remains valid when creating recovery authority.

Two nodes can read the same unused token simultaneously. If each node marks it “consumed” only after creating authority, both may have granted authority before detecting the race.

An illustrative sequence:

~~~text
redeemToken(serverScope, submittedToken, requestedAction):
    enforceTrafficLimits()
    parsed = parseStrictly(submittedToken)

    transaction:
        flow = lockAllowedRecoveryFlow(serverScope, parsed.selector)
        token = lockCurrentTokenOfFlow(flow)

        require tokenMatchesSubmittedLocator(token, parsed)
        require verifySecret(parsed.secret, token.verifier)
        require tokenBelongsToExpectedTenantAccountPurpose(token, flow)
        require token.state == ACTIVE
        require tokenIsCurrentGeneration(token, flow)
        require notExpiredAtTrustedDecisionTime(token, flow)
        require notRevokedAndPolicyStillAllows(flow, requestedAction)

        changed = consumeOnlyIfCurrentVersionMatches(token)
        require changed == 1

        grant = insertUniqueRestrictedGrantForApprovedAction(flow)
        saveAuditEventWithoutSecrets()
        commit()

    return grantThroughApprovedMechanism()
~~~

All replacement, revocation, and consumption operations that can race against one another must obey corresponding synchronization boundaries. Locking the flow alone is insufficient if policy requires uniqueness across an account and purpose.

Locks, conditional updates, version checks, or transactional mechanisms suited to the data store can be used. Correctness comes not from the technique's name, but from ensuring a single valid state produces only the permitted outcome.

If a conditional update affects 0 rows, do not proceed to create a grant. Do not follow up with a cache read to “reconfirm” that the token still looks `ACTIVE`.

If a password change executes directly when consuming the token, the protected change and consumption need an appropriate consistency boundary. If the token is only exchanged for a restricted grant G, using G also requires separate control.

A timeout after commit is an indeterminate outcome for the client. Do not assume the transaction rolled back and issue another grant. Idempotency or continuation tied to the exact context and operation is needed.

## 10. Do not use stale replicas or caches as the final decision source

Read replicas may not yet reflect a newly consumed or revoked token. Caches may still hold `ACTIVE` after the authoritative record transitioned to `REVOKED`.

Therefore, in this article's model:

- Aggregate data for support may use replicas under an appropriate policy.
- Final acceptance must rely on authoritative state and a consistent operation.
- A stale read result must not override a failed conditional update.
- Cache invalidation messages reduce stale data, but do not guarantee single-use semantics on their own.

In multi-region deployments, specify where consumption authority is finalized. Letting two regions independently grant authority from local copies and merge later may have already granted twice before conflict resolution.

If the system cannot check authoritative state, there is no basis to allow the token. Do not switch to a bypass path just because the primary database is failing.

Availability must be addressed through recovery architecture and proper continuation UX, not by dropping security checks when the data store is unavailable.

## 11. Credentials and connections are part of access control

Table privileges only matter if login credentials are protected.

An operational design must specify:

- Which identity each application or role uses.
- How credentials are issued, stored, rotated, and revoked.
- Which connections are allowed to reach the database.
- How the client verifies the server.
- How long connection pools retain credentials and privileged sessions.

Do not use migration credentials or admin accounts in runtime configuration just to avoid permission errors. Permission errors should be resolved by identifying the missing operation, not by granting full privileges to every component.

Development, staging, and production environments must be properly isolated. Never copy production credentials onto a personal machine to handle a support request.

For network connections, transport encryption must go hand-in-hand with server verification. Enabling TLS while accepting any certificate can still connect to an untrusted endpoint. OWASP covers both TLS and certificate verification for database connections in the [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html).

When revoking an identity or changing privileges, understand the impact on existing pooled connections. A credential change does not always mean all existing connections immediately stop working. Procedures must account for the actual behavior of the database engine and connection infrastructure.

## 12. Logs, backups, and support tools are also access paths

Token data can travel far beyond the primary table:

~~~text
Token table
    ├── Query and parameter logs
    ├── Application or APM traces
    ├── Read replicas
    ├── CDC or event streams
    ├── Backups and transaction logs
    ├── BI tools or CSV exports
    └── Customer support UIs
~~~

Each of these paths requires an access and retention decision. Verifiers or decryptable envelopes should not end up in analytics systems merely because a default sync tool replicates every column.

A parameterized query does not guarantee parameters are hidden from all logs. SQL logging policies, drivers, monitoring agents, and error paths can record sensitive data.

Auditing should focus on information sufficient to explain decisions:

| Consider logging | Avoid logging verbatim |
| --- | --- |
| Actor or service identity | Original token |
| Non-secret flow ID, token ID | Verifier |
| Operation type and purpose | MAC keys or database credentials |
| Version and state-transition outcome | Bearer cookies or grants |
| Correlation ID and timestamp | Full URLs containing tokens |
| Controlled internal reason code | Unnecessary identity-verification data |

Support staff should act through constrained interfaces that keep an audit trail. There should not be a button or SQL statement to “reset token to ACTIVE” to resolve every complaint.

Disk or backup encryption protects against certain storage-theft scenarios. It does not hide data from an account allowed to `SELECT` through the running server. Likewise, anyone authorized to decrypt backups may be able to read data that runtime roles cannot read.

## 13. Data cleanup and backup restores must not resurrect tokens

Cleanup jobs should have clear criteria: time window, deletable states, audit retention needs, and per-run volume limits. They do not need privileges to issue tokens or alter target accounts.

Truncating the table to “revoke all tokens” can destroy forensic evidence or disrupt in-flight flows. If broad revocation is needed, an operation and consistency boundary designed for that goal should exist.

Conversely, restoring an old backup can roll data back to before a token was consumed:

~~~text
10:00 — Backup records token T as ACTIVE
10:05 — T is legitimately consumed
10:20 — Database is restored to the 10:00 backup
~~~

If the system blindly trusts the restored record, T could be treated as unused. Valid hashes or MACs do not detect replay of a previously valid state on their own.

The recovery procedure needs its own security decisions, such as:

- Invalidating all recovery tokens prior to the restore point.
- Using a security version or revocation watermark managed so it is not rolled back alongside the data.
- Requiring affected flows to restart.
- Reconciling state against another authoritative source if the architecture supports it.

Do not simply increment an epoch value stored inside the same backup and assume it always resists rollback. Clearly identify which authoritative source does not roll back in the same incident and whether every verification path checks it.

Technical data recovery and restoring token usage authority are two related but distinct decisions. You may need to retain old records for investigation while rejecting all old recovery authority.

## 14. Outcomes to distinguish in operations

| Situation | Meaning and how to handle |
| --- | --- |
| Support tool reads expiration status | May be allowed via sensitivity-reduced data; no verifier needed |
| Runtime requires owner privileges to run a query | Review permission design; do not grant owner by default |
| Syntactically valid query missing tenant filter | Still carries risk of wrong access scope |
| Role has RLS yet also holds BYPASSRLS | Policy does not enforce expected restriction for that role |
| Privileged function accepts arbitrary ID and updates any token | Interface fails to enforce domain authorization |
| Read replica reports ACTIVE while authoritative update fails | Do not grant authority from stale data |
| Two nodes submit the same token simultaneously | Only the valid finalizing operation produces the policy outcome |
| Logs retain raw token in parameters | Logs have become a secret store requiring remediation |
| High-entropy digest token records are read | Does not mean immediate token derivation; still an access incident requiring assessment |
| Another party writes ACTIVE state back | Can break single-use lifecycle even if the verifier is unchanged |
| Restoring backup containing unused tokens | Requires invalidation or reconciliation decision to avoid resurrecting authority |
| Database unreachable | Do not skip verification to continue recovery |

In password, MFA, passkey, or authentication device recovery, data access controls must preserve the privilege level of each path. A token proving an email-receipt step does not automatically become authority to alter every security configuration just because the records sit in the same database.

Good access design specifies connection identities, minimal data, row scope, permitted state transitions, and the final decision source. Those boundaries must follow the data across transactions, replicas, logs, and restore procedures, because at every stage they can affect account recovery authority.