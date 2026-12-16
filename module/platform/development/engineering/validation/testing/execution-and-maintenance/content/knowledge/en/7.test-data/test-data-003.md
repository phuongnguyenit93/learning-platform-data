# Controlling Uniqueness of Keys, Emails, and Identifiers

Test data frequently contains values used to identify or look up a record, such as account keys, emails, customer codes, order codes, usernames, or transaction IDs. These values may need to be unique within a specific scope. If test data does not control uniqueness, tests can overwrite one another's data, fail intermittently, create duplicate records, or verify business rules inaccurately.

Uniqueness control should be designed from the product's data rules and then reflected in database constraints, validation, factories/fixtures, and test cases. The team must know **which values must be unique, within what scope they are unique, how they are normalized and compared, who generates them, and how collisions are handled**. The goal is test data that is reproducible, safe for parallel execution, and capable of proving the system rejects or handles duplicates properly.

## 1. Distinguishing Identifiers, Keys, and Unique Attributes

Data fields that look similar serve different roles:

- **Primary key:** the main key identifying a record in the data model, typically a sequence number, UUID, or system-generated value.
- **Business identifier:** a code with business meaning, such as a customer code, order code, invoice number, or contract code.
- **Natural key:** an attribute or combination of attributes inherent to an entity that can identify it, such as a passport number or registration code under business rules.
- **Alternate key:** another unique key besides the primary key, such as a username or customer code.
- **Unique attribute:** an attribute that must not repeat within a defined scope, such as a login email within a tenant.
- **Idempotency key:** a key identifying a request or repeated processing attempt to avoid executing the same operation multiple times. It is not necessarily the business record's ID.

Do not assume every ID must be globally unique or that email is always the primary key. A system may use a UUID as primary key, email as an alternate key, and order codes unique only within a store or tenant. Exact rules must come from the domain and be explicitly documented.

## 2. Defining Uniqueness Scope Before Creating Test Data

A value may be unique system-wide, per tenant, per organization, per entity type, or across a combination of fields. If scope is undefined, teams easily write tests with incorrect expectations.

| Scope | Meaning | Example |
| --- | --- | --- |
| System-wide (global) | No two records in the entire system may share the same value | Global transaction ID |
| Per tenant | Values may repeat across tenants, not within the same tenant | Login email per tenant |
| Per organization or parent account | Value is unique within a specific ownership boundary | Employee code within a company |
| Per entity type | The same value can exist across different record types | Code `001` in two different namespaces |
| Composite field combination | Only the combination of multiple fields must be unique | `(country_code, phone_number)` or `(tenant_id, external_ref)` |
| By status | Only active records must be unique | Username of non-deleted accounts |

For example, if an email only needs to be unique within a tenant, two tenants can both register `user@example.test`. If the rule is global uniqueness, the same data must be rejected. Tests must reflect this exact scope.

Before writing tests, answer:

1. Which field or combination of fields must be unique?
2. Is the scope global, tenant, parent, entity type, or status-based?
3. Is comparison sensitive to case, whitespace, diacritics, or Unicode?
4. Can values be reused after a record is deleted or deactivated?
5. Does the rule apply across APIs, imports, background jobs, and admin operations?
6. On collision, does the system return an error, return the existing record, or handle it via idempotency?

## 3. Normalizing Values Before Comparison

Uniqueness depends not only on the raw string submitted. The system may normalize data before storing or comparing it. Tests must verify that normalization rules are consistent across UI, API, services, and database.

### Email

For emails, clearly define case sensitivity and whitespace handling. Email domains are case-insensitive. The local-part before `@`, per email standards, can be case-sensitive, although many applications enforce case-insensitive login for the full address. Therefore, do not assume every system processes emails identically.

Cases to consider:

- Trimming leading/trailing whitespace if the product specifies trimming before saving.
- Normalizing the domain to lowercase.
- Determining whether the entire email is lowercased for comparison.
- Defining Unicode and IDN policies if the product accepts internationalized addresses.
- Not stripping `+tag` or dots in the local-part based on one provider's behavior. That is not a universal rule across email providers.

For example, if a product defines emails as case-insensitive and whitespace-trimmed, inputs `Alice@Example.test`, `alice@example.test`, and ` alice@example.test ` may map to the same normalized key. If the product has no such rule, tests must not impose that expectation.

### Usernames, Codes, and String Keys

For usernames or identifier codes, define:

- Is it case-sensitive?
- Is whitespace trimmed or rejected?
- Are hyphens, dots, Unicode characters, or special characters allowed?
- Is Unicode normalized to NFC/NFKC or another form?
- Are there length limits and allowed character sets?
- Are leading zeros significant, e.g., `00123` vs. `123`?

Normalization must be applied consistently. If the API trims strings while the database compares with a different collation, or if an import skips normalization, two flows can yield inconsistent results.

### Numeric Codes and External Identifiers

Do not cast a code to a number if leading zeros are meaningful. For example, `00042` may be a different code from `42`. For partner-supplied codes, preserve the format per contract and define composite uniqueness such as `(provider_id, external_id)`.

## 4. Enforcing Rules with Database Constraints

Application-layer validation produces user-friendly messages, yet it is insufficient to guarantee uniqueness under concurrent requests. Two requests can both check "does not exist yet" and then both insert a record. A database unique constraint or unique index serves as the final safeguard.

Examples of common rules:

```sql
-- System-wide unique email
CREATE UNIQUE INDEX uq_users_email_key
ON users (email_key);

-- External reference unique within tenant scope
CREATE UNIQUE INDEX uq_external_ref_tenant
ON external_records (tenant_id, external_ref);

-- Unique username among active accounts
CREATE UNIQUE INDEX uq_active_username
ON users (username_key)
WHERE deleted_at IS NULL;
```

These are illustrative SQL examples; partial index syntax and normalized key representations depend on the database engine. `email_key` or `username_key` represents a normalized value consistently maintained by the system. Inspect actual schema constraints rather than relying solely on model field names.

### Unique Constraints and Unique Indexes

Some database engines implement unique constraints using indexes; features like partial unique indexes may be declared directly as indexes. Regardless of implementation, the goal is for the database to reject two records violating the same uniqueness rule.

For composite keys, column order and membership must accurately reflect business scope. If `(tenant_id, email_key)` is unique, checking `email_key` alone enforces a stricter rule than intended; conversely, checking tenant without email fails to satisfy the requirement.

### NULL and Empty Values

Uniqueness behavior with `NULL` varies across database engines and may be configurable. Clarify whether a field is required, whether `NULL` may repeat, and whether empty strings count as valid values. If email is required, combine `NOT NULL` with an appropriate unique constraint; do not rely on a unique constraint alone to handle missing values.

## 5. Generating Unique and Reproducible Test Data

Test data must avoid collisions across runs, test cases, and parallel workers. Fixed values like `user@example.test` may work in an isolated database reset for every test, yet cause failures when multiple tests write to a shared database.

### Factories Instead of Hardcoded Shared Data

Generate data via factories or builders that accept a seed and execution scope. For example:

```text
create_test_user(
  run_id = "run-8421",
  worker_id = "worker-03",
  test_id = "AUTH-EMAIL-001"
)
```

The factory can generate an email such as `auth-email-001-run-8421-worker-03@example.test` and return the generated value for the test to use. The `.test` TLD is reserved for testing; never use real user addresses.

For identifiers, combine a suite prefix, run ID, worker ID, and a run-scoped sequence. When strictly deterministic data is needed for reproducibility, use a stable seed and controlled generation rules. However, when multiple workers run concurrently, identical seeds can still produce duplicates; add per-worker namespaces or sequences.

### Value Generation Strategies

| Strategy | When appropriate | Notes |
| --- | --- | --- |
| Fixed values | Tests run in an isolated database reset before each run | Readable, but unsafe when sharing data |
| Incrementing sequence | Single worker or database with centralized allocator | Requires managing resets and uniqueness in parallel runs |
| UUID/random identifier | Need to minimize collisions across many runs | Still requires unique constraints and saving generated values for traceability |
| Seeded deterministic generator | Need exact data reproduction from a seed | Needs run/worker namespacing to avoid cross-process collisions |
| Run-scoped namespace | Multiple tests or workers share a system | Must clean up by namespace and avoid reusing active namespaces |

Do not rely on timestamps alone if clock resolution is insufficient or multiple workers can generate values in the same interval. Likewise, do not use random generators as a substitute for database constraints. Generators create suitable test values; the database must still enforce invariants.

## 6. Isolating Data During Parallel Execution

Parallel execution increases collision risks when tests share emails, usernames, order codes, or accounts. Each test or worker needs an independent data scope.

Common isolation mechanisms:

- Dedicated database/schema per job or worker.
- Dedicated tenant or namespace per run.
- Prefixes containing run ID, worker ID, and test ID in values that must be unique.
- Transaction rollback if all operations and dependent systems support it.
- Freshly created fixtures per test cleaned up upon completion.
- Dedicated accounts per worker if tests mutate account state.

For example, two workers both creating `qa@example.test` in a shared integration database will contend. If each worker has its own tenant and email uniqueness is per-tenant, they can use the same email without violation. If email is globally unique, each worker needs its own distinct value.

Do not share a mutable fixture across multiple tests without locking or isolation. If Test A deletes a user while Test B verifies login, Test B's outcome may depend on execution order.

## 7. Designing Tests to Verify Uniqueness

A complete test suite should cover valid values, exact duplicates, post-normalization duplicates, and scopes where repetition is permitted.

### Testing New Values and Duplicates

For a globally unique email field, basic test cases include:

| Case | Data | Expected result |
| --- | --- | --- |
| New email | `alice@example.test` does not exist yet | Account created successfully |
| Exact duplicate | `alice@example.test` already exists | Rejected per business rules |
| Different casing | `Alice@Example.test` when email is case-insensitive | Rejected if normalization produces the same key |
| Whitespace present | ` alice@example.test ` | Trimmed then rejected, or rejected for invalid format per policy |
| Different tenant | Same email in another tenant | Allowed or rejected according to defined scope |
| Reuse after soft delete | Email belonging to account with `deleted_at` not `NULL` | Follows unique index rules and product policy |

Do not test case sensitivity or trimming if the product has not defined a policy. Establish the expected behavior in requirements first, then write corresponding tests.

### Testing Composite Keys

If an external code is unique only within a tenant, verify:

- Same tenant, same external ID: rejected.
- Different tenant, same external ID: allowed if rules permit.
- Same tenant, different external ID: allowed.
- Missing tenant or external ID: handled by required-field validation.

### Testing Multiple Write Paths

Uniqueness rules must be enforced across every creation or update path, not just the registration endpoint. Consider APIs, UI, CSV imports, admin tools, background jobs, event consumers, and migrations. If one path bypasses application validation, database constraints must still protect the invariant.

## 8. Testing Uniqueness Under Race Conditions

Two concurrent requests can pass an existence check before either writes data. This is a common race condition when an application follows a "query if exists, then insert" sequence.

Example scenario:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: SELECT email_key (not found)
    B->>DB: SELECT email_key (not found)
    A->>DB: INSERT user
    DB-->>A: INSERT succeeded
    B->>DB: INSERT user with same email_key
    DB-->>B: Unique constraint violation
```

Concurrency tests should dispatch two or more concurrent requests with the same normalized key, using a barrier or synchronization primitive to maximize the chance they hit the write path together. The expected outcome is that exactly one record is created while remaining requests receive a handled conflict error. Do not verify only request responses; query final database state as well.

A test can verify:

1. Create a fresh context and confirm the key does not exist.
2. Prepare two valid requests using that same key.
3. Synchronize to send both requests nearly simultaneously.
4. Collect responses, errors, and timings.
5. Query the database to confirm only one matching record exists.
6. Verify the failed request left no partial data behind.

Exact responses depend on the API: the system may return HTTP `409 Conflict`, a domain-specific error code, or another contract-defined response. Tests should assert the agreed contract rather than depending on internal database error strings.

## 9. Handling Unique Constraint Errors at the Application Layer

Databases typically raise a unique constraint violation error. The application must catch that error and map it to an understandable business outcome rather than returning a stack trace or internal schema details to users.

Checkpoints:

- Identify the exact constraint or key violated.
- Ensure the API returns status and error codes matching the contract.
- Verify error payloads do not leak SQL, internal table names, or another record's data.
- Ensure transactions roll back or handle errors cleanly without persisting partial data.
- Confirm side effects such as emails, emitted events, or audit records are not executed erroneously when the insert fails.
- Use retries only when appropriate; collisions on the same key usually require returning an error or applying idempotency rather than retrying indefinitely.

Even if an application performs a pre-check for early feedback, it must still handle database rejections at write time. Pre-checks improve UX; unique constraints guarantee correctness under concurrency.

## 10. Distinguishing Unique Keys from Idempotency Keys

These two key types are often confused:

| Key | Purpose | Example |
| --- | --- | --- |
| Unique business key | Prevents two business entities from sharing an identifier within scope | Account email, invoice code |
| Primary key | Identifies a specific record | User or order UUID |
| Idempotency key | Identifies retries of the same request | Key on a payment creation request |

A retried request carrying the same idempotency key may return the original request's result rather than creating a second transaction. That differs from rejecting a new account attempting to reuse an already taken email.

Idempotency tests must verify that the same key with the same payload follows policy; the same key with a different payload is handled per contract; and different keys can represent new requests. The uniqueness scope of idempotency keys must also be defined, such as per tenant, endpoint, or operation type.

## 11. Managing Collisions During Data Imports and Synchronization

Data imports introduce many records at once, so duplicate keys can appear within the file itself, against existing data, or after normalization.

Before importing, validate:

- Duplicates within the input file itself.
- Duplicates against existing data within the uniqueness scope.
- Duplicates after trimming, case normalization, or Unicode normalization.
- Composite key duplicates by tenant or parent.
- Missing required values or invalid values.

Import results should indicate which records were accepted, which were rejected, and why. If an import supports upsert mode, clearly define which fields match existing records and which fields may be updated. Do not turn every duplicate error into an upsert, as doing so can silently overwrite unintended records.

Tests should cover a file with a single duplicate row, multiple duplicate rows, post-normalization duplicates, and errors mid-batch. Verify transaction policy: whether the entire batch rolls back or only invalid rows are skipped. Reports should retain row numbers or external references for traceability.

## 12. Cleanup and Test Data Lifecycle

Cleanup is part of uniqueness control. If tests leave users, emails, or transaction codes behind in a shared database, subsequent runs can fail even with unchanged code.

Principles:

- Tag test data with run ID, worker ID, or namespace so exact records can be found and cleaned up.
- Use `try/finally`, teardown, or fixture lifecycles so cleanup runs whether tests pass or fail.
- Verify cleanup completion; if cleanup fails, log it with a distinct status.
- Do not delete records solely by an email or prefix that might collide with other data.
- For multi-table relational data, clean up in dependency order or use controlled cascades.
- For tests needing retained evidence, save IDs and artifacts before deleting data.
- Never reset a shared database while other tests or workers are using it.

If the product uses soft deletes, tests must verify key reuse policies after soft deletion. A conditional unique index may apply only to active records. If tests hard-delete records during teardown, they will miss bugs involving soft deletes.

## 13. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Using fixed emails in a shared database | Tests collide with data from other runs | Generate emails scoped by run/worker/test namespace |
| Checking duplicates only in application code | Race conditions still create duplicate records | Enforce unique constraints and run concurrency tests |
| Undefined uniqueness scope | Rejecting valid data or allowing invalid duplicates | Explicitly define global, tenant, parent, or composite scope |
| Inconsistent normalization | Same identifier stored in multiple forms | Standardize canonicalization and test all write paths |
| Soft delete with mismatched unique index | Keys cannot be reused or duplicates sneak in | Align partial/filtered unique rules with policy |
| Unrecorded randomness without seed/values | Hard to reproduce and investigate | Record seeds, generated IDs, and run context |
| Overly broad prefix cleanup | Deletes data belonging to other workers | Clean up strictly by run namespace and owner |
| Treating all DB errors as generic errors | Poor API usability and hard debugging | Map unique violations to domain error codes |

## 14. Unique Test Data Design and Operations Checklist

Before creating or running tests involving keys, emails, or identifiers, confirm:

- [ ] Required unique fields and their uniqueness scopes are identified.
- [ ] Trimming, case sensitivity, Unicode, and normalization rules are defined.
- [ ] Database unique constraints/indexes match business rules.
- [ ] Behavior for `NULL`, empty strings, soft deletes, and key reuse is explicit.
- [ ] Factories/fixtures generate isolated values per test, run, and worker when needed.
- [ ] Data is reproducible and generated seeds or IDs are stored.
- [ ] Tests cover new values, exact duplicates, post-normalization duplicates, and composite keys.
- [ ] Concurrency tests verify only one record is created under racing requests.
- [ ] APIs handle unique violations per contract without leaking side effects.
- [ ] Imports, background jobs, and other write paths enforce the same rules.
- [ ] Cleanup is namespaced, parallel-safe, and verified.
- [ ] Reports record test ID, run ID, generated identifiers, and required evidence.

Controlling uniqueness goes beyond generating distinct strings in fixtures. It translates product identification rules into enforceable constraints, consistent normalization, isolated test data, and concurrency-tested boundaries. When uniqueness scopes and data lifecycles are clearly defined, test suites experience fewer conflicts, parallelize cleanly, and prove that the system protects data integrity under both normal and concurrent conditions.
