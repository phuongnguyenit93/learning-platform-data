# Translating Constraint Errors into Clear Business Outcomes

Databases use integrity constraints to prevent invalid data from being stored in the system. When an INSERT, UPDATE, or DELETE statement violates a constraint, the database rejects the operation and returns an error. At the application layer, this technical error must be translated into a business outcome that users or API callers can understand and handle.

For example:

- An email already used by another account can become **EMAIL_ALREADY_REGISTERED**.
- An already existing order code can become **ORDER_ALREADY_EXISTS** or an idempotent response returning the previously created order, depending on the API contract.
- A requested quantity exceeding remaining stock can become **INSUFFICIENT_STOCK**.
- A room booking overlapping an existing time slot can become **TIME_SLOT_UNAVAILABLE**.
- Deleting a customer still referenced by orders can become **CUSTOMER_HAS_ORDERS**.

Translation should be based on error type, constraint name, business operation, and transaction state. Never expose raw SQL messages directly to users, and never collapse every error into a generic "invalid data." An application must preserve enough information to respond accurately without leaking table names, schema structure, SQL statements, or unnecessary internal data.

## 1. Why Is an Error Translation Layer Needed?

A constraint is typically named and enforced in the database. It protects data even when concurrent requests run simultaneously, when a batch job writes data, or when another service skips application-level validation.

For example, an application checks an email before registration:

~~~sql
SELECT user_id
FROM users
WHERE email = 'alice@example.com';
~~~

If no result is found, the application proceeds. Yet two requests can check at the same time before either finishes inserting:

~~~text
Request A                         Request B
---------                         ---------
SELECT email                      SELECT email
Not found                         Not found
INSERT email                      INSERT email
COMMIT                            Waits or executes INSERT
                                  UNIQUE violation
~~~

Application checks provide early feedback in normal cases, yet cannot guarantee uniqueness under concurrent contention. The UNIQUE constraint in the database is the final safeguard.

Therefore, the application must handle both paths:

1. Pre-write validation for early, understandable feedback.
2. Catching database constraint errors to handle concurrency or alternative write paths properly.

The error translation layer usually sits at the persistence/service boundary or API exception handler. It converts database-specific details into stable business error codes.

~~~text
HTTP request / UI action
        |
        v
Application validation
        |
        +-- Invalid --> Business result / validation response
        |
        v
Application service
        |
        v
Database transaction
        |
        +-- Write succeeds --> Commit --> Success result
        |
        +-- Constraint error
                 |
                 v
        Persistence error translator
                 |
                 v
        Business error code
                 |
                 v
        API response / UI message
~~~

## 2. Which Constraints Typically Need Mapping?

Not every constraint maps to a user-facing message. Examine what the data rule means in business terms.

| Constraint type | Data example | Possible business outcome |
|---|---|---|
| UNIQUE | Duplicate email, username, or order code | EMAIL_ALREADY_REGISTERED, USERNAME_TAKEN, ORDER_ALREADY_EXISTS |
| PRIMARY KEY | ID already exists | RESOURCE_ALREADY_EXISTS or idempotent handling if same request |
| FOREIGN KEY | Order line references a non-existent order | ORDER_NOT_FOUND or INVALID_REFERENCE |
| FOREIGN KEY on delete | Customer still referenced by orders | CUSTOMER_HAS_ORDERS, RESOURCE_IN_USE |
| CHECK | Negative quantity, end date before start date | INVALID_QUANTITY, INVALID_DATE_RANGE |
| NOT NULL | Missing mandatory value | REQUIRED_FIELD_MISSING |
| EXCLUSION | Two room bookings overlap in time | TIME_SLOT_UNAVAILABLE |
| Status constraint | Value outside allowed status set, if protected by CHECK | INVALID_STATUS_TRANSITION or INVALID_STATUS |

Error codes should express business meaning, independent of physical constraint names. For instance, the database has a constraint named `uq_users_email`, while the API exposes code `EMAIL_ALREADY_REGISTERED`. If table or constraint names change in a migration, the API contract remains intact.

Some rules cannot be expressed with a single simple constraint. For example, "every class must have at least one active instructor" spans multiple rows or tables. That rule may require SERIALIZABLE, locking a coordinating row, triggers, or another data design. If the database returns a serialization failure, the application must not map it to a constraint violation simply because the end result relates to a business rule.

## 3. Naming Constraints Deliberately

Constraint names help the application or operators pinpoint exactly which rule failed. Default database-generated names can be unreadable or differ across environments. Use clear, stable naming conventions.

Example:

~~~sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    username VARCHAR(80) NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT uq_users_username UNIQUE (username)
);
~~~

Orders table:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_total_non_negative
        CHECK (total_amount >= 0),
    CONSTRAINT ck_orders_status
        CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'COMPLETED'))
);
~~~

A manageable convention:

- UNIQUE: `uq_<table>_<columns>`.
- FOREIGN KEY: `fk_<table>_<referenced_table>`.
- CHECK: `ck_<table>_<business_rule>`.
- EXCLUSION: `ex_<table>_<business_rule>`.
- PRIMARY KEY: `pk_<table>`, when explicit naming is needed.

Constraint names must not contain sensitive information or unnecessary implementation details. Avoid generic names like `constraint_1`, `uk_01`, or `check_value`, which are hard to map and hard to investigate.

Names should stay stable across migrations. If the application maps by constraint name, renaming must be managed as a compatible schema-and-code change.

## 4. Converting Technical Errors into Business Error Codes

APIs should return a stable, meaningful error code alongside brief, actionable information. Example:

~~~json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "This email is already in use.",
  "field": "email"
}
~~~

Another response for inventory:

~~~json
{
  "code": "INSUFFICIENT_STOCK",
  "message": "Insufficient remaining product stock.",
  "field": "quantity"
}
~~~

Error codes can be used by frontends to choose localized messages, focus the field requiring correction, or show next steps. Messages can be localized for the UI while the code stays stable for client logic.

An application error model might contain:

~~~text
BusinessError
    code: EMAIL_ALREADY_REGISTERED
    category: CONFLICT
    field: email
    messageKey: user.email.alreadyRegistered
    retryable: false
~~~

Not every API needs all of these fields. What matters is distinguishing:

- **Code:** stable error identifier for machine logic.
- **Message:** human-readable text for display.
- **Field/resource:** relevant business entity or field if applicable.
- **Retryability:** whether automatic retries should occur.
- **Correlation ID:** log lookup identifier for support, not database internals.

Never expose SQLSTATE, vendor error codes, table names, index names, SQL statements, or stack traces in public API responses. Those belong in access-controlled technical logs.

## 5. Classifying Errors Using SQLSTATE or Vendor Error Codes

Application-level exception names alone are often insufficient to identify errors. Drivers and frameworks may wrap database errors in generic exceptions. Extract the root error code and constraint name when provided by the driver.

Common SQLSTATE codes in PostgreSQL:

| SQLSTATE | Meaning | Mapping direction |
|---|---|---|
| 23502 | NOT NULL violation | REQUIRED_FIELD_MISSING or internal data error |
| 23503 | FOREIGN KEY violation | RESOURCE_NOT_FOUND or RESOURCE_IN_USE depending on operation |
| 23505 | UNIQUE violation | EMAIL_ALREADY_REGISTERED, USERNAME_TAKEN, RESOURCE_ALREADY_EXISTS |
| 23514 | CHECK violation | INVALID_VALUE or internal invariant bug |
| 23P01 | EXCLUSION violation | TIME_SLOT_UNAVAILABLE or RESOURCE_CONFLICT |
| 40001 | Serialization failure | Retry entire transaction; do not treat as constraint violation |
| 40P01 | Deadlock detected | Bounded retry and deadlock monitoring; do not return as input error |

SQLSTATE class 23 indicates an integrity constraint violation. Codes 40001 and 40P01 belong to a separate class of transaction/concurrency errors.

Other common codes:

| Database | Error code | Meaning |
|---|---:|---|
| MySQL/InnoDB | 1062 | Duplicate key |
| MySQL/InnoDB | 1451 | Cannot delete/update parent row due to referencing child rows |
| MySQL/InnoDB | 1452 | Cannot add/update child row due to invalid foreign key |
| SQL Server | 2601, 2627 | Duplicate key or unique constraint |
| SQL Server | 547 | CHECK or FOREIGN KEY violation |
| Oracle | ORA-00001 | Unique constraint violation |
| Oracle | ORA-02290 | Check constraint violation |
| Oracle | ORA-02291 | Parent key not found during foreign key check |
| Oracle | ORA-02292 | Parent key still referenced by child record |

Error codes are product-specific technical data. Verify exact driver, version, and exception chains in the real application. Do not infer solely from English message text, as messages can change across versions or locales.

## 6. Mapping by Constraint Name Instead of Parsing Messages

A UNIQUE error can happen on email, username, order code, or idempotency key. If you only check SQLSTATE 23505 and return `EMAIL_ALREADY_REGISTERED` for every case, the application will return the wrong error when a username or order code collides.

Therefore, combine error type with the specific constraint:

~~~text
SQLSTATE = 23505
    |
    +-- constraint = uq_users_email
    |       -> EMAIL_ALREADY_REGISTERED
    |
    +-- constraint = uq_users_username
    |       -> USERNAME_TAKEN
    |
    +-- constraint = uq_orders_external_reference
            -> ORDER_REFERENCE_ALREADY_USED
~~~

Similarly, a FOREIGN KEY violation can carry two different meanings:

- When INSERTing an order with a non-existent `customer_id`, it can mean `CUSTOMER_NOT_FOUND`.
- When DELETing a customer still referenced by orders, it can mean `CUSTOMER_HAS_ORDERS` or `RESOURCE_IN_USE`.

Knowing only SQLSTATE 23503 is insufficient to pick the business result. You need the operation being performed and which constraint was violated.

### 6.1. Do Not Classify by Searching Substrings in Error Messages

A brittle pattern is:

~~~java
if (exception.getMessage().contains("email")) {
    return EMAIL_ALREADY_REGISTERED;
}
~~~

This breaks easily because:

- Messages change across database or driver versions.
- Messages can be localized or formatted differently.
- Column names can appear in multiple unrelated error types.
- Message text may include user-supplied data values.
- Frameworks may wrap exceptions and alter outer message text.

Use SQLSTATE/vendor codes and structured metadata such as constraint names. If a driver does not reliably expose constraint names, you may need a database-specific adapter or statement/flow design that disambiguates clearly.

### 6.2. PostgreSQL Example

The PostgreSQL JDBC driver provides detailed error info via `PSQLException` and `ServerErrorMessage`. You can extract SQLSTATE and constraint name from the root exception:

~~~java
catch (PSQLException ex) {
    String sqlState = ex.getSQLState();
    ServerErrorMessage detail = ex.getServerErrorMessage();

    String constraintName =
        detail == null ? null : detail.getConstraint();

    // Use sqlState and constraintName to map.
}
~~~

Mapping example:

~~~java
BusinessError translatePostgresError(PSQLException ex) {
    String state = ex.getSQLState();
    ServerErrorMessage detail = ex.getServerErrorMessage();
    String constraint = detail == null ? null : detail.getConstraint();

    if ("23505".equals(state)) {
        return switch (constraint == null ? "" : constraint) {
            case "uq_users_email" ->
                BusinessError.emailAlreadyRegistered();
            case "uq_users_username" ->
                BusinessError.usernameTaken();
            case "uq_orders_external_reference" ->
                BusinessError.orderReferenceAlreadyUsed();
            default ->
                BusinessError.resourceConflict();
        };
    }

    if ("23503".equals(state)) {
        return switch (constraint == null ? "" : constraint) {
            case "fk_orders_customer" ->
                BusinessError.customerReferenceInvalid();
            default ->
                BusinessError.relatedResourceConflict();
        };
    }

    if ("23514".equals(state)) {
        return BusinessError.invalidBusinessValue();
    }

    return null;
}
~~~

This illustrates PostgreSQL JDBC. The application should maintain a list of constraints alongside schema migrations rather than scattering error-translation logic across individual controllers.

Not every database driver exposes constraint names the same way PostgreSQL does. For MySQL, SQL Server, or Oracle, inspect vendor-specific error codes and metadata per the corresponding driver.

## 7. Mapping by Business Operation and Relationship Direction

The same constraint type can signify different situations depending on the operation. Combine the constraint with the action being executed.

### 7.1. UNIQUE on Creation

During user registration, violating email UNIQUE normally means the email is already taken:

~~~text
POST /users
    |
    +-- INSERT users
    |
    +-- uq_users_email violation
             |
             v
      EMAIL_ALREADY_REGISTERED
~~~

The API can return `409 Conflict` if the request conflicts with an existing resource. If email is treated as invalid input per the API contract, some systems return `422`. What matters is consistency and clear API documentation.

### 7.2. UNIQUE on Update

When a user changes their email, the same constraint can lead to different cases:

- If the new email belongs to another user, return `EMAIL_ALREADY_REGISTERED`.
- If the email is unchanged and still belongs to the same user, a normal UPDATE does not violate UNIQUE.
- If concurrent requests change emails to the same address, one succeeds and the other receives a conflict.

If the system uses soft deletes, define whether a deleted user's email can be reused. A table-wide UNIQUE constraint on email continues holding soft-deleted rows' emails. If only active users must be unique, a partial/filtered unique index may be needed depending on the database. This rule must align across validation, schema, and business error messages.

### 7.3. FOREIGN KEY When Creating a Child Record

Example creating an order for a customer:

~~~sql
INSERT INTO orders (order_id, customer_id, status)
VALUES (1001, 9999, 'PENDING');
~~~

If `customer_id = 9999` does not exist, the database can return a FOREIGN KEY violation. The application can return `CUSTOMER_NOT_FOUND`.

However, if the customer was just deleted by another transaction, the error may reflect a race condition. The application can re-read to confirm the customer no longer exists and return the same business outcome. If business rules require the customer to remain present throughout the workflow, protect it with an appropriate transaction and lock.

### 7.4. FOREIGN KEY When Deleting a Parent Record

If a customer is still referenced by orders, DELETE customer can be rejected. This is not `CUSTOMER_NOT_FOUND`, but `RESOURCE_IN_USE` or `CUSTOMER_HAS_ORDERS`.

The application can:

- Reject the deletion and ask to resolve related orders first.
- Transition the customer to an inactive state instead of hard deletion.
- Use `ON DELETE CASCADE` if business rules genuinely require deleting child data together.
- Use `ON DELETE SET NULL` if the relationship allows clearing the reference.

Do not blindly convert every FOREIGN KEY violation into `NOT_FOUND`. Distinguish invalid input references from deleting a resource currently in use.

### 7.5. CHECK When Updating Status

Example CHECK constraint allowing only certain statuses:

~~~sql
CONSTRAINT ck_orders_status
CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'COMPLETED'))
~~~

If the application sends status `PAID` while the schema does not allow it yet, the database returns a CHECK violation. There are two possibilities:

- The user request is invalid per business rules.
- New code was deployed while the migration has not updated the constraint—a deployment bug or schema mismatch.

Do not default to returning `INVALID_STATUS` to users in every scenario. If a value is valid in business logic yet rejected by an outdated schema, that is an operational error requiring alerting and system-side resolution.

## 8. Handling Transaction State Properly After Constraint Violations

A constraint error can render the transaction unable to continue. Handling depends on the database and transaction manager.

### 8.1. PostgreSQL Marks the Transaction Failed

In PostgreSQL, after a statement fails inside a transaction, the transaction typically enters a failed/aborted state. Subsequent statements are rejected until the transaction is rolled back or rolled back to a savepoint created before the error.

Example:

~~~sql
BEGIN;

INSERT INTO users (user_id, email)
VALUES (1001, 'alice@example.com');

-- Suppose email already exists and INSERT causes unique_violation.

SELECT COUNT(*) FROM users;
-- Transaction is in failed state so this SELECT also fails.

ROLLBACK;
~~~

Never catch an exception and keep running SQL statements in the same transaction as if no error occurred.

If partial recovery is needed in PostgreSQL, use `SAVEPOINT`:

~~~sql
BEGIN;

SAVEPOINT before_optional_insert;

INSERT INTO optional_settings (user_id, setting_key, setting_value)
VALUES (1001, 'theme', 'dark');

-- If INSERT violates a constraint:
ROLLBACK TO SAVEPOINT before_optional_insert;

-- Transaction can continue from the savepoint.
UPDATE users
SET last_seen_at = CURRENT_TIMESTAMP
WHERE user_id = 1001;

COMMIT;
~~~

Savepoints are appropriate only when business rules allow skipping an optional step and continuing with the rest. Never use savepoints to mask an error that leaves business state invalid.

### 8.2. Frameworks May Mark Transactions Rollback-Only

In applications using a transaction manager, an exception can mark the transaction as rollback-only. Even if code catches the exception inside the method, commit can still fail or the framework can throw an unexpected-rollback error.

Anti-pattern example:

~~~java
@Transactional
public void registerUser(String email) {
    try {
        repository.save(new User(email));
        repository.flush();
    } catch (DataIntegrityViolationException ex) {
        // Wrong: swallows error and proceeds as if transaction is still valid.
    }

    auditRepository.save(new AuditRecord("REGISTER_ATTEMPT"));
}
~~~

Depending on the database and framework, the transaction may already be aborted or marked rollback-only. Continuing to use the persistence context can also produce unintended results.

A cleaner approach is letting the exception exit the transaction boundary and translating it into a business result in an outer layer:

~~~java
public RegistrationResult register(String email) {
    try {
        registrationTransaction.createUser(email);
        return RegistrationResult.created();
    } catch (EmailAlreadyRegisteredException ex) {
        return RegistrationResult.emailAlreadyRegistered();
    }
}
~~~

Here `registrationTransaction` is a bean or component with its own transaction boundary. The caller catches the exception after the transaction has rolled back or ended.

Another option is pre-checking for fast feedback while retaining the ability to catch UNIQUE violations, because concurrent requests can pass the pre-check simultaneously.

## 9. Constraints Can Be Checked at COMMIT

Not every constraint is checked immediately when INSERT or UPDATE executes. Some databases support deferred constraints, postponing validation until the end of the transaction.

PostgreSQL allows declaring certain constraints `DEFERRABLE`:

~~~sql
CREATE TABLE account_transfers (
    transfer_id BIGINT PRIMARY KEY,
    source_account_id BIGINT NOT NULL,
    destination_account_id BIGINT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_transfer_positive_amount
        CHECK (amount > 0)
);
~~~

The example above uses CHECK to illustrate value validation; in PostgreSQL, CHECK and NOT NULL cannot be declared DEFERRABLE. Deferrable constraint types include UNIQUE, PRIMARY KEY, FOREIGN KEY, and EXCLUSION when declared DEFERRABLE.

Example UNIQUE DEFERRABLE:

~~~sql
CREATE TABLE account_aliases (
    alias_id BIGINT PRIMARY KEY,
    alias_name TEXT NOT NULL,
    CONSTRAINT uq_account_alias_name
        UNIQUE (alias_name)
        DEFERRABLE INITIALLY DEFERRED
);
~~~

With a deferred constraint, two intermediate operations can temporarily create a duplicate state inside the transaction, provided the final state is valid at check time. If it still violates the constraint at transaction end, the error surfaces at COMMIT.

This affects where exceptions are caught:

- Catching right around `repository.save()` may miss the error if the provider has not flushed yet.
- Errors can surface at flush or when the transaction manager commits.
- Exception handlers must sit outside the transaction boundary to catch commit-time errors.
- Logging should capture transaction completion failures, not assume every constraint error happens at INSERT/UPDATE.

With JPA, calling `flush` forces the provider to issue SQL earlier, surfacing some errors before the method finishes. However, deferred constraints may still only be validated at commit.

## 10. Mapping in Java and Spring

Spring provides an exception translation layer for many persistence errors. For example, integrity errors may be wrapped as `DataIntegrityViolationException`. This is a useful abstraction so services do not depend directly on every database's JDBC exceptions.

However, `DataIntegrityViolationException` is a broad category. It can represent UNIQUE, FOREIGN KEY, CHECK, NOT NULL, or other integrity failures. To return specific outcomes, inspect the root exception and database metadata.

A design can be split into three layers:

~~~text
Repository / JDBC
    |
    +-- Database exception
            |
            v
Persistence error translator
    |
    +-- SQLSTATE / vendor code
    +-- Constraint name
            |
            v
Application service
    |
    +-- Business error code
            |
            v
REST exception handler
    |
    +-- HTTP status + response body
~~~

Example application error codes:

~~~java
public enum BusinessErrorCode {
    EMAIL_ALREADY_REGISTERED,
    USERNAME_TAKEN,
    CUSTOMER_NOT_FOUND,
    CUSTOMER_HAS_ORDERS,
    INSUFFICIENT_STOCK,
    TIME_SLOT_UNAVAILABLE,
    RESOURCE_CONFLICT,
    INVALID_BUSINESS_STATE
}
~~~

Exception class:

~~~java
public class BusinessException extends RuntimeException {
    private final BusinessErrorCode code;

    public BusinessException(BusinessErrorCode code) {
        super(code.name());
        this.code = code;
    }

    public BusinessErrorCode getCode() {
        return code;
    }
}
~~~

The translator can receive `DataIntegrityViolationException`, unwrap the root cause, and return the matching `BusinessException`. Extracting vendor codes and constraint names must match the actual driver; do not assume every exception shares the same structure.

~~~java
public BusinessException translate(DataIntegrityViolationException ex) {
    DatabaseErrorInfo info = databaseErrorInspector.inspect(ex);

    if (info.isUniqueViolation()
            && "uq_users_email".equals(info.constraintName())) {
        return new BusinessException(
            BusinessErrorCode.EMAIL_ALREADY_REGISTERED
        );
    }

    if (info.isForeignKeyViolation()
            && "fk_orders_customer".equals(info.constraintName())) {
        return new BusinessException(
            BusinessErrorCode.CUSTOMER_NOT_FOUND
        );
    }

    return new BusinessException(
        BusinessErrorCode.RESOURCE_CONFLICT
    );
}
~~~

`DatabaseErrorInspector` is an application-implemented adapter tailored to the driver, not a built-in standard Spring API. It is responsible for reading SQLSTATE, vendor codes, and constraint names from the exception chain.

### 10.1. Placing the Exception Handler at the HTTP Boundary

In Spring MVC, `@RestControllerAdvice` can translate business exceptions into responses:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<ApiError> handleBusinessException(
            BusinessException ex) {

        ApiError body = new ApiError(
            ex.getCode().name(),
            messageFor(ex.getCode())
        );

        return ResponseEntity
            .status(httpStatusFor(ex.getCode()))
            .body(body);
    }
}
~~~

`messageFor` and `httpStatusFor` belong to application logic. Example:

| Business code | Common HTTP status | Meaning |
|---|---:|---|
| EMAIL_ALREADY_REGISTERED | 409 | Resource conflicts with existing state |
| CUSTOMER_NOT_FOUND | 404 | Referenced resource does not exist |
| CUSTOMER_HAS_ORDERS | 409 | Cannot delete while business relationships remain |
| INSUFFICIENT_STOCK | 409 or 422 per API contract | Request cannot be fulfilled given current stock state |
| INVALID_QUANTITY | 400 or 422 | Invalid input value |
| RESOURCE_CONFLICT | 409 | Unclassified general conflict |

HTTP statuses must follow the API contract. There is no single mapping universally right for all products. What matters is consistent responses, stable error codes, and hiding internal details.

## 11. When to Pre-Check vs. Let the Database Catch Errors

Pre-write validation and database constraints serve complementary roles.

| Validation method | Purpose | Limitation |
|---|---|---|
| Request validation | Catch missing fields, bad formats, invalid values before hitting database | Cannot protect against concurrent contention |
| Pre-check SELECT | Give fast feedback, inspect existing resources | Race condition between SELECT and INSERT/UPDATE |
| Database constraint | Protect integrity at write time | Technical errors must be translated into business outcomes |
| Conditional UPDATE | Verify condition and modify in one atomic operation | Must disambiguate affected rows = 0 by context |
| Locking/isolation | Protect rules spanning multiple operations or rows | Can introduce waiting, deadlocks, or serialization failures |

Example with email:

~~~text
Request
  |
  v
Validate format
  |
  v
Optional SELECT email exists?
  |
  +-- Yes --> EMAIL_ALREADY_REGISTERED
  |
  +-- No
       |
       v
     INSERT
       |
       +-- Success --> Created
       |
       +-- UNIQUE violation --> EMAIL_ALREADY_REGISTERED
~~~

Pre-checking with SELECT provides quick responses when an email already exists. The UNIQUE constraint handles the case where another request registers the same email right after the check.

For inventory, instead of SELECT followed by an unconditional UPDATE, use a conditional UPDATE and inspect the row count:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :requested
WHERE product_id = :productId
  AND available_quantity >= :requested;
~~~

If affected rows equals 0, the application can re-read to distinguish a missing product from insufficient stock. If returning "unable to reserve this quantity" is sufficient, an extra query may not be needed.

## 12. Distinguishing Constraint Violations from Concurrency Errors

Concurrency errors can occur within the same business workflows, yet they must not all be mapped into constraint violations.

| Technical error | Meaning | Handling direction |
|---|---|---|
| UNIQUE violation | Value collides with an existing record | Return duplicate outcome or handle idempotently |
| CHECK violation | Value fails condition | Reject value or investigate invariant bug |
| FOREIGN KEY violation | Invalid reference or record currently referenced | Distinguish not-found from resource-in-use |
| Serialization failure | Schedule violates isolation guarantee | Retry entire transaction |
| Deadlock victim | Transaction chosen as victim in wait cycle | Bounded retry and investigate lock ordering |
| Lock timeout | Lock wait exceeded allowed duration | Identify blocker, consider retry or busy error |
| Optimistic locking conflict | Version changed since read | Re-read, merge, or return conflict |
| Connection/timeout error | Uncertain whether operation committed | Check outcome and use idempotency on retry |

For example, if the database returns SQLSTATE 40001, do not return `EMAIL_ALREADY_REGISTERED` merely because the transaction was running the registration flow. That is a serialization error; the transaction must be retried. After retrying, if the email truly exists already, the new attempt may hit a UNIQUE violation and return `EMAIL_ALREADY_REGISTERED`.

Similarly, a deadlock is not a user input error. Do not tell the user to change their email or fix the form when the database merely aborted the transaction due to lock contention.

## 13. Idempotency and Duplicate Requests

A duplicate key is sometimes a sign that a request was already processed previously. For instance, a client sends a POST to create an order, the server commits, and the response is lost. The client retries the same request and hits a UNIQUE violation on `external_request_id`.

If the API supports idempotency, the application should look up the stored result by idempotency key and return the outcome of the first execution instead of always returning a duplicate error.

~~~text
Initial request
    |
    +-- Idempotency-Key = req-abc
    |
    +-- Create order 1001
    |
    +-- COMMIT
    |
    +-- Response lost


Retried request with same key
    |
    +-- Idempotency-Key = req-abc
    |
    +-- Finds processed request
    |
    +-- Returns order 1001 result
~~~

Distinguish carefully:

- Same idempotency key and same request payload: typically return the saved result.
- Same key with different payload: reject because the key was misused.
- New key with an already-existing email or business key: likely a genuine business conflict.

Never catch every UNIQUE violation and return success. Return the prior result only after verifying the exact processed request and ensuring the response payload can be reconstructed per the idempotency contract.

## 14. Logging and Observability Without Exposing Internal Details

When a constraint is violated, the application needs enough detail to investigate and track rates. Yet public responses must not include database messages or sensitive data.

Internal logs can capture:

- Business operation and use case name.
- Mapped business error code.
- SQLSTATE or vendor error code.
- Constraint name if provided by the driver.
- Database product/version if needed for compatibility troubleshooting.
- Transaction attempt, isolation level, and correlation ID.
- Masked or tokenized resource IDs per data policy.

Structured log example:

~~~json
{
  "event": "database_constraint_rejected",
  "operation": "register_user",
  "businessCode": "EMAIL_ALREADY_REGISTERED",
  "sqlState": "23505",
  "constraint": "uq_users_email",
  "correlationId": "req-7f91",
  "transactionAttempt": 1
}
~~~

Do not log raw SQL parameters or full exception messages if they contain emails, account numbers, tokens, or personal data. Restrict log access and retention according to operational policies.

Client responses only need the designed fields:

~~~json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "This email is already in use.",
  "field": "email",
  "correlationId": "req-7f91"
}
~~~

The correlation ID lets support teams look up internal logs without sending database details to users.

Also track metrics by error category:

- UNIQUE violations by constraint.
- CHECK or FOREIGN KEY violations.
- Error rate relative to total requests.
- Serialization retries and exhausted retry counts.
- Unexpected constraint errors following deployments or migrations.

If a CHECK constraint suddenly fails in large numbers after a new release, code and schema may be out of sync. Never assume every constraint violation is a user error.

## 15. Testing Error Translation

Tests that merely mock a repository throwing a generic exception confirm the service returns a code, yet fail to prove the real database returns the SQLSTATE and constraint name expected by the translator.

Include appropriate test layers:

### 15.1. Unit Tests for the Translator

Use constructed exceptions or database error info to verify:

- SQLSTATE 23505 with `uq_users_email` maps to `EMAIL_ALREADY_REGISTERED`.
- SQLSTATE 23505 with `uq_users_username` maps to `USERNAME_TAKEN`.
- SQLSTATE 23503 for an INSERT FK classifies differently from a DELETE FK when the application distinguishes them.
- Unrecognized error codes map to a generic conflict or internal persistence error.
- Serialization failures are not mapped to constraint violations.

Unit tests protect mapping rules against accidental regressions.

### 15.2. Integration Tests with a Real Database or Compatible Container

Verify scenarios:

1. Creating a user with a new email succeeds.
2. Creating a user with an existing email causes the database to raise a unique violation and the API to return `EMAIL_ALREADY_REGISTERED`.
3. Creating an order for a non-existent customer returns `CUSTOMER_NOT_FOUND`.
4. Deleting a customer still referenced by orders returns `CUSTOMER_HAS_ORDERS` when the schema uses RESTRICT/NO ACTION.
5. Writing a negative quantity maps the CHECK violation properly.
6. Two concurrent requests registering the same email: only one creates the record, the other receives the duplicate outcome.
7. Deferred constraints that fail only at COMMIT are still translated properly by the exception handler.

Concurrency tests must use two separate connections/transactions and coordinate execution timing. Sequential tests cannot reproduce race conditions.

### 15.3. Testing Transaction Boundaries

Specifically verify where exceptions surface:

- Immediately when executing INSERT/UPDATE.
- During ORM flush.
- During transaction commit.
- When the transaction manager exits the method.

Tests should confirm errors are caught at the right layer and transactions roll back. Never inspect only the response body while ignoring database state after an error.

## 16. Design Rules to Avoid Mis-Mapping

A reliable error translation layer follows these principles:

1. Use structured database error codes rather than substring matching on messages.
2. Combine SQLSTATE/vendor codes with constraint names and operation type.
3. Name constraints clearly and manage names alongside migrations.
4. Expose stable business codes so the API never depends on constraint names or SQLSTATEs.
5. Expose only what clients need; keep database internals in internal logs.
6. Distinguish user errors, resource conflicts, concurrency errors, and operational failures.
7. Catch errors outside the transaction boundary when needed so transactions terminate cleanly.
8. Remember errors can surface at flush or COMMIT, not only at `repository.save()`.
9. Do not retry constraint violations with identical data.
10. Do not assume duplicate keys are always errors; check idempotency and request identity before deciding.
11. Test both concurrent contention and deferred constraints.
12. Monitor error rates to detect code/schema mismatches after deployments.

Some constraint errors are normal outcomes of contention, such as two users registering the same email simultaneously. Others point to bugs, such as the application repeatedly writing negative quantities despite validation. Policies must distinguish these cases for proper logging, metrics, and responses.

## Conclusion

Translating constraint errors into clear business outcomes is the responsibility of the application layer bridging the database and API. The database protects integrity with constraints; the application reads SQLSTATE or vendor error codes together with constraint names and the active operation to produce stable business codes like `EMAIL_ALREADY_REGISTERED`, `CUSTOMER_NOT_FOUND`, or `RESOURCE_IN_USE`.

Pre-write validation gives early feedback, yet constraints remain essential to handle concurrent contention. When errors occur, the application must let transactions roll back properly, catch errors at the right boundary, and avoid blindly retrying data that still breaks rules. Concurrency errors such as serialization failures, deadlocks, or lock timeouts require separate policies; they are not constraint errors merely because they happen inside the same use case.

A sound design keeps database internals in access-controlled logs, returns clear responses to clients, tests both COMMIT-time error paths and competing requests, and maintains a stable error contract even as schemas or database engines evolve.
