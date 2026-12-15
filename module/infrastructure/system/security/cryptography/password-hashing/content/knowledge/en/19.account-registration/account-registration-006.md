# Ensuring Transactions During Account Registration

> **Chapter:** Account Registration
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from conventional encryption; understanding Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Know how to design registration so that **account, credential, and verification state** are never persisted halfway; establish transaction boundaries relative to resource-intensive hashing and email dispatch; handle duplicate signups, concurrency errors, retries, and failures while still protecting passwords.

## 1. Why Does Account Registration Need Transactions?

Account registration is more than inserting a single row into a users table. In a password-hashing authentication system, a single request may need to:

1. Validate formatting and policies for the password, email, or identifier.
2. Generate a secure password hash using Argon2id or an approved algorithm.
3. Create the account record in a **pending verification** state.
4. Write the credential record linked to the account.
5. Create an email verification token and expiration timestamp (if applicable).
6. Record an event to send the verification email, write an audit entry, or integrate with another system.

If one write succeeds and another fails, the database can enter an **inconsistent state**: an account exists without a password hash; a token exists without an account; credentials exist without registration status; or duplicate emails appear between two concurrent requests.

A **database transaction** groups related changes so they **commit together or rollback together**. When tables reside in the same transactional database, the system can enforce the invariant: *a new account is considered created only when both the account record and all mandatory authentication records have been written successfully*.

However, a database transaction **cannot automatically span email, SMS, or external services**. Therefore, atomic data persistence must be separated from dispatching external notifications.

## 2. Invariants That Must Hold

Before writing code, define the **invariants**—conditions that must hold true after every commit.

| Invariant | Security / Operational Meaning | Enforcement Mechanism |
| --- | --- | --- |
| Each valid login identifier has at most one active account within the chosen identifier scope. | Prevents duplicate signups and ownership disputes. | UNIQUE constraint/index on the policy-normalized identifier key. |
| Password-based accounts have a valid credential record before becoming eligible to log in. | Prevents accounts existing with missing authentication paths. | Transaction, foreign key/UNIQUE, pending state, and activation rules. |
| Password hashes use an approved algorithm and unique salt. | Resists offline guessing against DB copies. | Argon2id library with benchmarked parameters; never custom `SHA-256(password)`. |
| Verification tokens are bound to the right account and expire. | Prevents using tokens belonging to other subjects or expired tokens. | Foreign keys, token digests, expiry, and single-use conditional updates. |
| Verification emails are scheduled only after registration data commits. | Prevents emails pointing to nonexistent accounts/tokens. | Transactional outbox or equivalent mechanism. |
| Retries of the same request do not create multiple accounts. | Survives lost HTTP responses, timeouts, and concurrent requests. | UNIQUE constraints, idempotency keys, and conflict reconciliation. |
| Pre-commit failures leave no partial records behind. | Preserves consistent state. | Transaction rollback. |

**Note:** A pending record may already store a password hash yet **cannot be used to log in** until email verification and account checks are completed. Activation and login eligibility rules must be enforced on the backend, not merely in the UI.

## 3. Where Should the Transaction Boundary Be Placed?

A flawed design opens a transaction at the start of the request, then calls Argon2id, sends email, and waits on external services **inside the transaction**. That holds database connections and locks far longer than necessary.

For password hashing, CPU and RAM cost are **intentional security properties**: Argon2id can use tens of MiB of RAM and substantial time per hash. You must preserve offline guessing resistance without extending database transactions just to wait on hashing.

A sound flow for many architectures:

~~~mermaid
flowchart TD
    A["Receive registration request over HTTPS"] --> B["Rate limit, input bounds, validate"]
    B --> C["Compute Argon2id hash with random salt"]
    C --> D["Generate random verification token + digest"]
    D --> E["BEGIN DB transaction"]
    E --> F["INSERT user in pending state"]
    F --> G["INSERT password credential"]
    G --> H["INSERT verification token"]
    H --> I["INSERT outbox event"]
    I --> J{"All constraints and writes succeed?"}
    J -- "No" --> K["ROLLBACK; handle error"]
    J -- "Yes" --> L["COMMIT"]
    L --> M["Return neutral response"]
    L --> N["Worker reads outbox and sends email after commit"]
~~~

**Execution principles:**

- **Before the transaction:** validate inputs, enforce rate limits, check compromised/weak passwords if policy requires, hash the password, and generate tokens with a CSPRNG. Do not keep a transaction open during resource-intensive password hashing.
- **Inside the transaction:** write only data that **must remain atomic** plus the outbox event; rely on constraints against races. Keep transactions short.
- **After commit:** worker sends email/SMS. If sending fails, retry per policy **without rolling back the committed account**.
- **On failure:** rollback if the transaction has not committed. If commit occurred but the HTTP response was lost, retries must recognize it was already processed rather than creating another account.

Some systems check whether data already exists before running Argon2id to save cost. Early checks can optimize performance, but **never replace a UNIQUE constraint** because two concurrent requests can both observe the account as absent. Moreover, diverging responses or code paths can introduce **account enumeration**.

## 4. Password Hashing and Registration Atomicity

The password hash should be generated **before opening the write transaction**, using a trusted library. Python example with `argon2-cffi`:

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; illustrative configuration
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

def create_registration_hash(password: str) -> str:
    # Each hash generates a fresh salt; PHC value embeds parameters and salt.
    return password_hasher.hash(password)
~~~

Time and memory settings must be **benchmarked** against traffic, concurrent load, and target infrastructure; do not copy illustrative parameters as a permanent security standard.

Store only the **encoded hash**—never store plaintext passwords in databases, audit logs, outboxes, telemetry, or error messages. Never symmetrically encrypt passwords to “decrypt them later”; password hashing is one-way, and login uses the **verify** API with the stored salt and cost.

| Mistake | Problem | Correct Practice |
| --- | --- | --- |
| Hash with SHA-256 and store. | Hash is far too fast against offline password guessing. | Use Argon2id or dedicated password hashing with salt/cost. |
| Use one global salt system-wide. | Two users sharing a password yield linkable outputs; undermines salt benefits. | Let the library generate a unique salt per hash. |
| Run Argon2id inside a long transaction waiting on email. | Extends connection/lock hold times and overload risk. | Hash before transaction, write atomically, send email after commit. |
| Return password or hash in response. | Exposes secrets or authentication verifiers. | Return only generic outcome and ID/flow allowed by policy. |
| Fall back to saving plaintext password on transaction error to “avoid losing signups.” | Creates a critical vulnerability. | Rollback and return a controlled error; never downgrade storage. |

A hash computed before a transaction that subsequently rolls back **leaves no partial record behind**: the hash exists only in request-scoped transient memory and is discarded. A duplicate email conflict may waste one hash computation; that trade-off is managed via rate limiting and concurrent hash caps.

## 5. Illustrative Schema: User, Credential, Verification Token, and Outbox

A PostgreSQL structure can organize tables and constraints as shown below. This is an **illustrative schema**; add retention policies, access controls, and indexing tailored to your specific application.

~~~sql
CREATE TABLE users (
    id UUID PRIMARY KEY,
    email_display TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (
        status IN ('pending_email', 'active', 'disabled')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE password_credentials (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    scheme TEXT NOT NULL CHECK (scheme IN ('argon2id')),
    encoded_hash TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE email_verification_tokens (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_digest BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ NULL
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    payload_ciphertext BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
);
~~~

Explanation:

- **email_key** is the unique key derived under the **product's identifier normalization policy**. Do not automatically assume all parts of an email address can be lowercased or dot-stripped identically across every provider. Normalization must remain consistent across registration, login, and email updates.
- **password_credentials** uses `user_id` as primary key to prevent multiple password credential records for one account. Every transition to `active` must verify that the required credential exists.
- **token_digest** can be the SHA-256 digest of a random token with **sufficient entropy** (e.g., 32 bytes from a CSPRNG). High-entropy random tokens differ from human passwords: SHA-256 is appropriate for looking up high-entropy tokens in this design, **never for password hashing**.
- **outbox_events** shares the database transaction with user/credential/token. Payloads containing verification links/tokens must be **encrypted using authenticated encryption (AEAD) with a key managed outside the DB**, or handled by an equivalent architecture that does not expose raw tokens. Avoid storing raw tokens in logs or plaintext outboxes, as that can create an account takeover path if the DB is read.
- UNIQUE, FOREIGN KEY, and CHECK enforce barriers **at the database**; application validation complements them but never replaces constraints.

**Security boundary limit:** Committed data still requires DB access controls, backup encryption, secret management, and access auditing. Transactions ensure only **write consistency**, and do not by themselves make password hashes harder to guess or email tokens more confidential.

## 6. Write Transaction: SQL and Python Pseudocode Examples

Assume the backend has finished registration policy checks and generated:

- valid random/UUID IDs for user, token ID, and event ID;
- `password_hash` via Argon2id, **never** a plaintext password;
- a random raw verification token from a CSPRNG, plus its SHA-256 digest;
- `encrypted_outbox_payload` encrypted securely via an external key service so the worker can decrypt and send email.

An illustrative transaction:

~~~sql
BEGIN;

INSERT INTO users (id, email_display, email_key, status)
VALUES (:user_id, :email_display, :email_key, 'pending_email');

INSERT INTO password_credentials (user_id, scheme, encoded_hash)
VALUES (:user_id, 'argon2id', :encoded_hash);

INSERT INTO email_verification_tokens
    (id, user_id, token_digest, expires_at)
VALUES
    (:token_id, :user_id, :token_digest, :expires_at);

INSERT INTO outbox_events
    (id, event_type, aggregate_id, payload_ciphertext)
VALUES
    (:event_id, 'registration_email_verification', :user_id,
     :encrypted_outbox_payload);

COMMIT;
~~~

If **any** INSERT fails, the program must **ROLLBACK** the entire transaction. With database drivers providing a transaction manager, use automatic commit/rollback context handling rather than attempting to keep using a failed transaction.

**Python pseudocode** showing operation order:

~~~python
def register_account(request, db, secret_service):
    enforce_rate_limit(request)
    email_key = canonicalize_email_per_product_policy(request.email)
    validate_registration_input(request)
    validate_password_policy(request.password)

    # DB transaction not open yet: Argon2id uses substantial CPU/RAM.
    encoded_hash = password_hasher.hash(request.password)

    raw_token = secure_random_token_256_bits()
    token_digest = sha256(raw_token)
    encrypted_payload = secret_service.encrypt_for_outbox(
        recipient=request.email, verification_token=raw_token
    )

    user_id, token_id, event_id = secure_new_ids()

    try:
        with db.transaction() as tx:
            tx.insert_user(user_id, request.email, email_key, "pending_email")
            tx.insert_password_credential(user_id, "argon2id", encoded_hash)
            tx.insert_verification_token(token_id, user_id, token_digest)
            tx.insert_outbox_event(event_id, user_id, encrypted_payload)
            # Commits here if all statements succeed.
    except UniqueConstraintViolation:
        return generic_registration_response()
    except TransientDatabaseError:
        # Do not retry unboundedly; handle per idempotency policy.
        raise RegistrationTemporarilyUnavailable()

    return generic_registration_response()
~~~

This is **illustrative pseudocode**, not a standalone runnable program. Names like `secure_random_token_256_bits`, `sha256`, `secret_service`, and `db.transaction` represent APIs to be backed by trusted libraries and infrastructure.

**Key point:** Payload encryption and hash computation happen **before the transaction**, yet the outbox event is **written only when the user write transaction succeeds**. No direct email dispatch occurs inside the transaction block.

### Why Not Send Email Inside the Transaction?

Suppose the code sends email first, and then credential INSERT fails and rolls back. The user receives a verification link for a nonexistent account/token. Or SMTP succeeds, the server times out, the app retries, and multiple emails go out.

Conversely, if it commits first and then calls SMTP directly, the process may crash in the **gap between commit and email send**: the account exists with no record that an email still needs sending. **Transactional outbox** closes this gap by persisting the **intent to send** inside the same transaction.

~~~text
BEGIN
  INSERT pending user
  INSERT password credential
  INSERT verification token
  INSERT outbox event
COMMIT

After COMMIT:
  Worker picks up outbox event -> sends email -> records status
~~~

**Outbox does not guarantee strictly once-only email delivery.** If the worker finishes sending but crashes before recording `delivered_at`, the next run may send again. Workers must operate under **at-least-once** semantics, using event IDs, provider-supported idempotency/deduplication, retry caps, and monitoring. Verification tokens must be designed for **single consumption**, so a duplicate email cannot grant double activation.

## 7. Preventing Duplicate Registrations and Race Conditions

Two requests can arrive simultaneously for the same email. If the backend merely runs:

~~~text
SELECT whether email already exists
If absent:
    INSERT user
~~~

then both requests can read **does not exist** and concurrently INSERT. **Pre-checking** helps only UX/performance; the final safeguard is the **UNIQUE constraint on `email_key`** and handling constraint errors.

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant DB as Database

    R1->>DB: SELECT email_key (not found)
    R2->>DB: SELECT email_key (not found)
    R1->>DB: INSERT email_key
    R2->>DB: INSERT email_key
    DB-->>R1: COMMIT succeeds
    DB-->>R2: UNIQUE violation / cannot commit
~~~

In practice, locks/indexes may cause the second request to **wait** on the first transaction and then fail with UNIQUE once the first commits. Exact behavior depends on the DB and isolation level; **never** rely on a particular interleaving of two threads.

Two layers are required:

1. **Database invariant:** `email_key` UNIQUE; user ID and verification token ID primary keys; foreign keys linking credentials/tokens.
2. **API behavior:** catch duplicate errors to return a neutral response without leaking account/email existence if anti-enumeration policy requires it. If an email is already registered, a generic notice may suggest logging in or resetting, without sending sensitive data to someone who does not own the email.

Never **delete an existing account** simply so a new registration with the same email succeeds, nor overwrite an existing account's password hash in the registration path. That creates an account takeover vulnerability.

## 8. Idempotency and Retries When HTTP Responses Are Lost

A tricky case: the database **committed successfully**, yet the connection between server and client drops before the client receives the response. The client retries the same request. If the backend treats the retry as a fresh signup, it might create a new token, send extra emails, or return confusing errors.

An **idempotency key** mechanism for registration requests ensures duplicate submissions return a consistent state:

- The client sends a unique random key for **one registration attempt**, never reusing it across different attempts.
- The server stores the key identifier **within an appropriate scope** (e.g., tenant/client plus key), along with a fingerprint/HMAC of non-sensitive fields and the committed status/outcome.
- Place a UNIQUE constraint on the idempotency key; write the idempotency record or completion status **in the same transaction** as the user, credential, and outbox.
- On retry, return the matching secret-free outcome if the exact request already completed; if the key collides with an incompatible payload, reject per policy.
- Enforce an appropriate TTL/retention. Never store the original password to compute fingerprints, compare retries, or reconstruct responses.

**There is no need to return raw verification tokens in the registration API.** Tokens are delivered via the designated verification channel; idempotency only needs to reflect request acceptance status. If issuing a new token on retry, enforce clear resend limits and token invalidation/precedence rules.

An idempotency key **does not replace** a UNIQUE `email_key`: two clients can submit requests with different keys for the same email. Likewise, a UNIQUE `email_key` does not automatically give idempotent semantics when the same request is retried.

## 9. Isolation Levels and Short Transactions

Isolation levels like READ COMMITTED, REPEATABLE READ, and SERIALIZABLE govern how transactions observe concurrent writes. However, **a SELECT followed by an INSERT inside a transaction does not automatically guarantee identifier uniqueness** under all isolation levels or all databases. Using a UNIQUE constraint is direct and verifiable.

| Issue | Appropriate Measure |
| --- | --- |
| Two requests creating the same `email_key` | UNIQUE index + unique violation handling. |
| Check existence then create user | Early check is fine, but insert must still rely on the constraint. |
| Deadlock, serialization error, or disconnect before commit | Rollback, bounded retry with idempotency; never send email before commit. |
| Long transaction due to password hashing | Hash/validate before BEGIN; keep transaction strictly for required DB writes. |
| Updating multiple tables in the same DB | Use a single transaction and integrity constraints. |
| External service dependencies | Outbox, retries, or sagas; never assume a DB transaction spans external services. |

**Retry warning:** If the DB driver reports a connection error during COMMIT, the application sometimes **cannot be sure whether commit succeeded**. Do not assume rollback occurred. Retries must use unique constraints/idempotency records to recover state rather than spawning duplicate accounts.

If an architecture spans multiple databases or an external identity provider, one DB's ACID transaction cannot span everything. Design **sagas/compensating actions** with explicit states and step-by-step failure handling. For example, if a billing or CRM profile has not yet been created, an account may sit in `onboarding_pending` for retry/reconciliation; never fake a cross-service transaction without supporting infrastructure.

## 10. Email Verification: Atomic and Single-Use Updates

After the outbox worker sends the message, the user opens the link carrying the token. The backend must verify that the token is **authentic**, unexpired, unused, and bound to the right user; only then should it transition the user status to active.

For example, a token with 32 bytes of entropy from a CSPRNG. Storing its SHA-256 digest avoids keeping raw tokens in the verification table. When receiving the token over HTTPS, the server computes the candidate digest and looks up the indexed record. Also protect URLs/logs, rate-limit attempts, set reasonable TTLs, and prevent reuse.

### Illustrative Verification Transaction

~~~sql
BEGIN;

-- Fetch and lock the valid token inside the transaction.
SELECT id, user_id
FROM email_verification_tokens
WHERE token_digest = :candidate_digest
  AND consumed_at IS NULL
  AND expires_at > now()
FOR UPDATE;

-- Only if SELECT returns the exact valid record:
UPDATE email_verification_tokens
SET consumed_at = now()
WHERE id = :token_id
  AND consumed_at IS NULL;

UPDATE users
SET status = 'active'
WHERE id = :user_id
  AND status = 'pending_email';

COMMIT;
~~~

The SQL above **illustrates only the core statements**. Code must verify that SELECT actually found a valid token and that the UPDATE row counts match expectations; otherwise rollback and reject. Conditional operations must be structured so at most one request consumes the token; row locking and transactions coordinate concurrent requests.

Never automatically activate an account from a mismatched or dubious token. Never activate a user lacking required credentials, or a user suspended for other reasons. All paths updating status to active must enforce these preconditions.

**Single-use** does not mean an email can only be sent once: the same message might be delivered twice, yet clicking the token twice must never perform sensitive state changes twice.

## 11. Error Handling, Rollback, and Operational Observability

Situations to distinguish:

| Incident | Expected Data State | Action |
| --- | --- | --- |
| Argon2id resource error before BEGIN | No DB changes. | Return controlled error, alert/shed load, never downgrade algorithm. |
| UNIQUE `email_key` violated on INSERT | Whole transaction rolls back. | Neutral registration response; never overwrite existing user. |
| Credential or verification token write error | User/credential/token/outbox all rollback. | Inspect internal error; bounded retry if appropriate. |
| Outbox write error | Registration transaction rolls back if outbox is mandatory. | Never commit user without verification dispatch intent. |
| Commit succeeds but client times out | Data exists or state uncertain to client. | Reconcile via idempotency/unique key; prevent duplicates. |
| Email provider error after commit | User stays pending; outbox remains for retry. | Retry/backoff, monitor, provide resend flow if token expires. |
| Worker sends email then crashes before marking delivered | Email may be re-sent. | At-least-once, dedup where supported, single-use token. |
| Token expires before user opens email | User stays pending. | Require generating a new token via rate-limited resend flow. |
| Two requests verify the same token | At most one valid consumption. | Atomic state update; treat subsequent attempt as already used. |

**Metrics to monitor:** registration commit success rate, UNIQUE errors, rollbacks, deadlock/serialization retries, Argon2id latency, RAM/CPU and concurrent hash count, outbox backlog, email send failures, event age, email verification conversion rate, expired tokens, and resend requests.

Log only appropriate **event IDs, error categories, status codes, and aggregate statistics**; never log passwords, encoded password hashes, raw verification tokens, token-bearing URLs, or encryption keys/peppers. Enforce strict permissions on credential, token, and outbox tables, because read exposure of those tables remains severe.

## 12. Checklist and Practical Scenario

A system is given these requirements: register with email and password; accounts become active only after email verification; store password hashes with Argon2id; SMTP can be slow or fail. Two people may click register simultaneously with the same email address.

**Design goals:**

1. All requests pass through HTTPS/TLS, rate limits, and validation; the app never silently trims/mutates passwords into different strings.
2. Argon2id hashes with a unique salt **before** opening a transaction; bound concurrent hash operations within the RAM budget.
3. A short DB transaction writes **pending user + credential + verification token digest + encrypted outbox payload**; UNIQUE `email_key` and foreign keys preserve integrity.
4. If any write fails, rollback everything; two requests for the same email cannot create two accounts.
5. Workers send email after commit with controlled retries; do not expect exactly-once delivery.
6. Email links use high-entropy, short-lived, single-use tokens; the backend verifies and activates transactionally without allowing pending login before criteria are met.
7. When clients retry after timeouts, idempotency and UNIQUE constraints prevent duplicates or misreported states.
8. On login, use Argon2id's **verify** API against the stored hash; when parameters are outdated, rehash only after verification rather than comparing hashes computed with new salts.
9. Maintain session protections, MFA when appropriate, non-enumerating messages, and secret-free logs.

### Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Valid data, all INSERTs succeed | User in `pending_email`; credential/token/outbox present after commit. |
| Credential INSERT fails | No orphaned user/token/outbox rows. |
| Outbox INSERT fails | Whole transaction rolls back per registration policy. |
| Two requests with same `email_key` | Only one transaction creates a user; the other is handled safely. |
| Commit succeeds but HTTP response lost | Retry creates no second user and does not infinitely send new tokens. |
| SMTP slow or temporarily down | Transaction is not held open; outbox retries after commit. |
| Worker sends then crashes | Possible duplicate email, but token remains single-use. |
| User clicks valid token | Token consumed atomically; eligible user transitions to active. |
| Token expired or already used | No unauthorized activation; valid resend channel available. |
| Pending account attempts login | Handled per policy; no active session granted from right password alone. |
| High concurrent hash requests | CPU/RAM budgets respected via concurrency limits/rate limits. |
| Wrong password after registration | Verification fails; no rehashing or credential change. |

**Key takeaway:** Registration transactions ensure **related database changes commit or rollback together**. Argon2id password hashing should execute before the transaction to avoid holding connections/locks long; email dispatch must occur **after commit** via a transactional outbox or equivalent reliable mechanism. Combining UNIQUE constraints, idempotency, single-use tokens, and load limits keeps registration consistent across race conditions, retries, and system faults.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106). Consult the official documentation for your database, password hashing library, and email provider during real implementations.
