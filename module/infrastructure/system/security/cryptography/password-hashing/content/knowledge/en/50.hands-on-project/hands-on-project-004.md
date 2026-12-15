# Building the Registration Flow

In an account-based application, registration is the first point where a user hands a password to the system. The registration flow needs to create a valid account, verify control over the email address, and store a password verifier in a way that resists offline guessing. It must also handle already-registered emails, passwords failing policy, email delivery failures, and request abuse.

This hands-on exercise builds a registration flow using server-side password hashing. We use Argon2id for new verifiers, store metadata identifying the profile, use a single-use random email verification token, and design public responses that do not disclose whether an account already exists. The code and configurations are learning examples; before production use, benchmark on actual infrastructure, complete adapters, and test according to the application's architecture.

## Objectives and Deliverables

Upon completion, you will have:

- An endpoint accepting registration requests and validating input data.
- A function generating Argon2id password verifiers with a unique random salt.
- A schema storing accounts, verifiers, email verification status, and verification tokens.
- An email verification delivery workflow supporting retries without storing plaintext tokens in the database.
- An email verification endpoint using a single-use, time-limited token.
- Rate limiting and resource caps prior to executing the KDF.
- Consistent public messages for both new and already-registered emails.
- A test suite covering passwords, hashes, duplicate emails, concurrency, tokens, errors, and logs.

**Exercise scope:** build the registration flow for accounts using local email and password. Login, MFA, and password reset can be built in subsequent lessons; however, the schema and account status should support those flows later.

## Context and Requirements

Suppose you are building a task management application. Users create an account using an email and password. After registration, they receive an email verification link. The account is activated only when a valid token is consumed.

Functional requirements:

1. The user submits an email and a new password.
2. The server validates format, password policy, and request limits.
3. The server generates a password verifier using the current KDF profile.
4. The server saves the account in `pending_verification` status.
5. The server issues a random, time-limited, single-use email verification token.
6. The email is sent via a worker/outbox; delivery errors can be retried.
7. The user opens the link and confirms the request.
8. The server activates the account if the token is valid, unexpired, and unused.
9. Duplicate email registration requests receive the same public response as new registration requests.
10. Plaintext passwords, plaintext tokens, unnecessary password hashes, and secrets are never stored or logged.

Security requirements:

- Use HTTPS/TLS for all requests and verification links.
- Hash passwords on the server using a password KDF; do not encrypt passwords reversibly.
- Every verifier has its own random salt.
- Do not use plain SHA-256 as a password hash.
- Allow only approved algorithms and profiles.
- Limit request size, registration rate, and concurrent KDF operations.
- Use a database unique constraint to handle concurrent registrations.
- Do not disclose whether an email has an account via the response.
- Verification tokens must have high entropy, expire, be single-use, and be stored as digests.
- Do not grant full application permissions before email verification.

## Distinguishing Password Hashing from Encryption

A user password is a secret to be verified, not data to be decrypted later. Therefore, the server uses password hashing to create a one-way verifier. When a user logs in, the server runs the same KDF process on the submitted password and checks the result against the stored verifier.

| Mechanism | Can input be recovered? | Used for |
|---|---|---|
| Symmetric encryption | Yes, with the decryption key | Data that must be read back, such as document contents |
| Fast cryptographic hash like SHA-256 | No | Integrity, fingerprints, certain high-entropy random tokens |
| Password KDF like Argon2id | No | Storing and verifying passwords |
| Salt | Neither encryption nor secret | Making each password's verifier unique |
| Pepper | Additional secret for password hashing | Adding a protection layer if managed separately from the database |

Never store passwords with reversible encryption just because the application needs to verify logins. Never retain plaintext passwords after creating the verifier. If a secret is needed to call another service, that is a service credential and must be managed via a secret manager rather than substituting a password hash.

## Choosing the Algorithm and KDF Profile

In this exercise, choose Argon2id for new password verifiers. Argon2id combines time and memory costs, raising the cost of offline guessing. Parameters must be selected via benchmarking against production CPU, RAM, container quotas, and expected concurrency.

| Algorithm | Characteristics | When to consider |
|---|---|---|
| Argon2id | Memory-hard KDF with memory, time, and parallelism parameters | Suitable choice for new systems when library and environment support it |
| bcrypt | Long-standing KDF with exponential cost growth; many implementations have a 72-byte input limit | Legacy systems or compatibility-constrained environments |
| scrypt | Memory-hard KDF with N, r, p | Environments needing a memory-hard alternative |
| PBKDF2 | Iterated PRF with broad support | Compatibility environments or specific standard mandates |

Do not directly compare bcrypt's `cost=12` with Argon2id's `time_cost=3` or PBKDF2's `iterations=600000`. The parameters are not on the same scale. Each profile must have its own benchmark and approval decision.

### Sample Profile for the Lab Environment

Example using the `argon2-cffi` library in Python:

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, approximately 64 MiB per hash operation
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)
~~~

This is a starting lab profile, not mandatory numbers for every production system. Benchmark with realistic concurrency and container limits before approval. If each verification requires about 64 MiB, 50 concurrent operations can require roughly 3.2 GiB solely for KDF memory cost, excluding the application, runtime, and other services.

The library automatically generates a random salt when calling `hash()`. Do not create a static salt across all accounts, do not concatenate passwords and salts with ad-hoc rules, and do not write a custom KDF algorithm.

## Registration Flow Architecture

Components of the exercise:

- **Web/API:** receives requests, validates input, and returns responses.
- **Rate limiter:** throttles requests before running the KDF.
- **Password policy:** validates length, encoding, and common/compromised passwords.
- **Password hasher:** creates Argon2id verifiers.
- **Database:** stores accounts and token digests.
- **Outbox/worker:** sends verification emails after transaction commit.
- **Email provider:** delivers links to the user-supplied address.

Flow diagram:

~~~mermaid
flowchart TD
    A[Client submits email and password] --> B[TLS, body size limit, and rate limit]
    B --> C[Validate identifier and password policy]
    C --> D[Create Argon2id verifier with fresh salt]
    D --> E[Transaction: create pending account]
    E --> F{Unique constraint}
    F -->|New email| G[Store token digest and outbox event]
    F -->|Existing email| H[Leave existing account unchanged]
    G --> I[Commit transaction]
    H --> I
    I --> J[Return generic public response]
    G --> K[Worker sends verification email]
    K --> L[User opens verification page]
    L --> M[POST token to confirm]
    M --> N{Token valid, unexpired, unused?}
    N -->|Yes| O[Mark token used and activate account]
    N -->|No| P[Show invalid or expired link notice]
~~~

A generic response reduces account-existence leakage. Email delivery must have separate limits to prevent attackers from abusing the registration form as a mass-mailing tool.

## Data Design

The following schema illustrates PostgreSQL-compatible SQL. Adjust UUID, timestamp, and binary types for your target database.

~~~sql
CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    email_original TEXT NOT NULL,
    email_normalized TEXT NOT NULL,
    password_verifier TEXT NOT NULL,
    password_scheme TEXT NOT NULL,
    status TEXT NOT NULL,
    email_verified_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT accounts_status_check
        CHECK (status IN ('pending_verification', 'active', 'disabled')),
    CONSTRAINT accounts_scheme_check
        CHECK (password_scheme IN ('argon2id_v1'))
);

CREATE UNIQUE INDEX accounts_email_normalized_uq
    ON accounts (email_normalized);

CREATE TABLE email_verification_tokens (
    id UUID PRIMARY KEY,
    account_id UUID NOT NULL REFERENCES accounts(id),
    token_digest BYTEA NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE email_outbox (
    id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    payload_ciphertext BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    delivered_at TIMESTAMPTZ NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
~~~

Key points to note:

- `password_verifier` stores the Argon2id PHC string; never store plaintext passwords.
- `password_scheme` lets the application identify exactly which profile the verifier belongs to. Even if the PHC string identifies the algorithm, this field remains useful for policy and statistics.
- `email_normalized` is the key used for comparisons and enforcing uniqueness. Establish consistent canonicalization rules. Email domains are case-insensitive; local-part handling must follow product and provider policies rather than arbitrarily applying one provider's dot or `+tag` rules to all addresses.
- `email_original` preserves the address entered by the user for display or sending mail per policy.
- Only the token digest is stored; the plaintext token exists only long enough for the worker to send the email.
- `payload_ciphertext` is an outbox payload encrypted with a separately managed key, which may hold the token for the mail worker. Use authenticated encryption, restrict decryption permissions, and delete the payload after delivery or expiration. Never store plaintext tokens in the outbox.
- The database unique index serves as the final safeguard when two requests register the same email concurrently.

Do not include emails, passwords, verifiers, or tokens in metric names or logs. If account lookup in logs is required, use account IDs or pseudonymized identifiers per policy with controlled access.

## Password Policy

A practical policy may require:

- A minimum of 15 characters for single-factor accounts, or per approved authentication requirements.
- Allowing long passwords; set an upper bound large enough to protect resources and stay compatible with the library.
- Accepting spaces and valid Unicode.
- Avoid automatically trimming, changing case, or normalizing passwords unless a consistent policy applies across both creation and verification.
- Avoid mandating arbitrary composition rules like requiring uppercase, numbers, and special characters without an appropriate requirement.
- Rejecting common, easily guessed, or breached passwords.
- Supporting password managers, pasting, and autofill.

In Python, `len(password)` counts code points, whereas `len(password.encode("utf-8"))` counts bytes. Clearly define which unit the policy checks. Byte limits must also be validated before passing strings into the KDF so oversized requests do not exhaust memory.

Do not record submitted passwords in validation errors or telemetry. If checking compromised passwords via an external service, use privacy-preserving mechanisms like k-anonymity or an approved verification source; never send plaintext passwords to third-party APIs.

## Step 1: Install and Test the Password Hasher

Create a dedicated Python environment for the project and install required dependencies:

~~~bash
python -m venv .venv
# Activate the virtual environment for your shell.
python -m pip install argon2-cffi
~~~

Create the `passwords.py` module:

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise ValueError("Password must be text.")

    if len(password) < 15:
        raise ValueError("Password does not meet the minimum length.")

    try:
        encoded = password.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Password contains invalid Unicode.") from exc

    if len(encoded) > 1024:
        raise ValueError("Password exceeds the supported input size.")

    # Add an approved common/compromised-password check here.
    # Never log or transmit the password to an unapproved service.


def hash_password(password: str) -> str:
    validate_password(password)
    return password_hasher.hash(password)


def verify_password(password: str, verifier: str) -> bool:
    try:
        return password_hasher.verify(verifier, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Treat a malformed verifier or KDF failure as an internal
        # verification error at the service boundary, not as success.
        raise


def needs_rehash(verifier: str) -> bool:
    return password_hasher.check_needs_rehash(verifier)
~~~

Notes:

- `PasswordHasher.hash()` generates a fresh salt automatically.
- `verify()` checks a password against an existing verifier.
- `VerifyMismatchError` indicates the password does not match.
- `InvalidHashError` or KDF errors mean the system cannot verify the verifier; never treat them as successful logins.
- `needs_rehash()` is useful when a profile is upgraded. For new registrations, all verifiers must be generated using the current profile.
- In a real application, never return raw exception messages directly to the client.

The 15-character minimum policy and 1024-byte limit here are example lab settings. Agree on policies, test password managers, Unicode, and input limits prior to release.

### Quick Hasher Test

~~~python
from passwords import hash_password, verify_password

password = "correct horse battery staple 2026"
verifier = hash_password(password)

assert verifier.startswith("$argon2id$")
assert verify_password(password, verifier)
assert not verify_password("wrong password", verifier)

print("Hashing and verification checks passed.")
~~~

Do not print production verifiers or passwords to logs. In the lab, you may print synthetic verifiers to inspect PHC strings; never do this with real data.

## Step 2: Identifier Normalization

Identifiers require a single canonicalization rule used across registration, login, email change, and account recovery.

Conceptual example:

~~~python
def normalize_email(email: str) -> str:
    value = email.strip()

    # Validate the address with the application's chosen email parser.
    # Normalize the domain according to DNS/email rules.
    # Apply a documented local-part policy consistently.
    return canonicalize_email_for_this_product(value)
~~~

This is pseudocode because email canonicalization depends on the product and library. Do not automatically strip dots or `+tag` portions for all domains; that behavior is specific to certain providers. If the product chooses case-insensitive email comparison, document the policy explicitly and apply it consistently.

Do not trim or normalize passwords the same way emails are processed. A password is a secret string; altering input characters can prevent users from logging in with the exact string they chose.

## Step 3: Generating Email Verification Tokens

A verification token is not a user-chosen password. It must be generated randomly with a CSPRNG, have high entropy, be time-limited, and be single-use.

~~~python
import hashlib
import secrets


def create_verification_token() -> tuple[str, bytes]:
    raw_token = secrets.token_urlsafe(32)
    token_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    return raw_token, token_digest
~~~

SHA-256 is appropriate for storing digests of high-entropy random tokens. This differs from using SHA-256 to store user-chosen passwords: passwords have low entropy and require a slow password KDF; 256-bit random tokens do not share the same dictionary-guessing risk.

The database stores only `token_digest`. The plaintext token is placed in the email via an encrypted outbox payload with restricted access and a short lifespan. Never log URLs containing tokens, never send tokens to analytics, and never send them via support channels.

A verification link should:

- Use HTTPS.
- Expire, such as after 30 minutes or per policy.
- Be bound to the exact account and email verification purpose.
- Be single-use.
- Not grant login access merely because the GET link was opened.
- Not load third-party resources that might receive the URL containing the token.
- Use `Referrer-Policy: no-referrer` and configure proxy/access logs to strip or mask the token.
- Confirm the action via POST after the user opens the page.

Email scanners may automatically open links. Therefore, GET only displays a confirmation page; POST consumes the token and activates the account. A URL fragment can be used to avoid sending the token in the initial HTTP request, though the token must still be protected in browser history and handled safely by JavaScript.

## Step 4: Handling Registration Requests

The service flow can be represented by the following pseudocode:

~~~text
register(request):
    enforce_request_size_limit()
    enforce_registration_rate_limit(request.source)
    validate_request_shape(request)

    email = normalize_email(request.email)
    validate_password(request.password)
    check_password_blocklist(request.password)

    verifier = argon2id_hash(request.password)

    token = generate_random_verification_token()
    token_digest = SHA256(token)

    try:
        begin transaction

        account = insert account(
            email_original = request.email,
            email_normalized = email,
            password_verifier = verifier,
            password_scheme = "argon2id_v1",
            status = "pending_verification"
        )

        insert verification token(
            account_id = account.id,
            token_digest = token_digest,
            expires_at = now + token_ttl
        )

        insert encrypted email outbox event(
            account_id = account.id,
            encrypted_payload = encrypt_for_mail_worker(token)
        )

        commit transaction

    catch unique_email_conflict:
        rollback transaction
        discard verifier and token

    return generic_registration_response
~~~

Ordering matters:

1. Enforce body size limits and rate limits before running the KDF.
2. Validate format and policy before allocating KDF resources.
3. Generate the hash before the insert operation so both new-email and existing-email branches incur nearly equivalent KDF cost.
4. Use a database unique constraint to handle race conditions.
5. Save account, token digest, and outbox event within the same transaction.
6. If the email already exists, do not overwrite the existing account's password or status.
7. Return a generic response regardless of whether the insert succeeded or encountered a unique conflict.

Hashing before insert means duplicate email requests still consume one KDF operation. Rate limiting, risk-based challenges, and concurrency limits prevent attackers from abusing that cost. Do not run an existence check query and return early if the goal is to avoid timing-based enumeration.

Catch only the specific unique constraint error on `email_normalized`. Never catch all database errors and pretend the request succeeded; database, transaction, or payload encryption errors must be handled and alerted separately.

### Public Response

Example response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "code": "REGISTRATION_REQUEST_ACCEPTED",
  "message": "If this email address can be used for registration, we will send verification instructions.",
  "request_id": "req-8f2a4c"
}
~~~

The same status, structure, and message are used for both new and already-existing emails. Do not return `EMAIL_ALREADY_EXISTS`, `account_id`, verification status, or account status.

For malformed email formats or passwords failing policy, specific validation errors can be returned since the user needs to fix that input. However, validation responses must never reveal whether an identifier exists in the database.

## Step 5: Sending Email via Outbox

Never send email while the database transaction has not yet committed. If sent beforehand and the transaction rolls back, the user receives a link with no account. If committed first and sent directly but the email provider times out, the account may exist without an email ever being sent.

An outbox solves this problem:

1. The transaction creating the account simultaneously creates an outbox event.
2. A worker reads undelivered events.
3. The worker decrypts the payload using permissions granted in the secret manager/KMS.
4. The worker sends the email through the provider.
5. The worker marks the event as delivered and deletes the payload containing the plaintext token.
6. If the provider fails transiently, the worker retries with backoff and an attempt cap.
7. If the token expires before successful delivery, generate a new token via a rate-limited resend workflow.

Outbox payloads containing tokens must use authenticated encryption, with decryption restricted strictly to the mail-sending worker. Do not put tokens into retry logs or dead-letter queues in plaintext. Dead-letter queues require the same encryption, retention, and access-control policies.

Email content should be concise, clearly stating the verification request and official domain:

~~~text
Subject: Verify your email address

You recently requested to create an account.
Open the link below to verify your email address:

[Verification link]

This link is time-limited and single-use only.
If you did not make this request, please ignore this email.
~~~

Never send passwords or password hashes in email. Never use third-party URL shorteners for verification tokens.

## Step 6: Verifying Email and Activating the Account

When the user opens the email link:

- GET displays a confirmation page without marking the token as used.
- The client sends the token via a POST body after the user confirms.
- The server computes the SHA-256 digest of the received token.
- The database looks up an unused, unexpired token matching the proper purpose.
- The transaction marks the token as used and sets the account to `active`.
- If no matching record exists, display a generic invalid/expired link error.

Pseudocode:

~~~text
verify_email(raw_token):
    digest = SHA256(raw_token)

    begin transaction

    token_record = atomically_claim_token(
        digest = digest,
        used_at IS NULL,
        expires_at > now
    )

    if token_record does not exist:
        rollback
        return invalid_or_expired_link

    updated_rows = update account
       set status = "active",
           email_verified_at = now
     where id = token_record.account_id
       and status = "pending_verification"

    if updated_rows != 1:
        rollback
        return invalid_or_expired_link

    commit

    return email_verified
~~~

Ensure token claiming is atomic. You can use an `UPDATE` statement with `used_at IS NULL` and `expires_at > NOW()` followed by `RETURNING account_id` so only one request successfully consumes the token. If two verification requests arrive simultaneously, the second request must fail after the first request commits.

Do not activate an account if the token is already used, expired, for the wrong purpose, or if the account is disabled. If the account status is no longer eligible, handle per policy rather than overwriting the current status.

### Resend Verification

The resend endpoint needs to:

- Use a generic response without disclosing whether the account exists.
- Rate limit by source and by account on the server.
- Cap the number of emails within a time window.
- Invalidate old tokens or retain only one active token per policy.
- Generate a new time-limited token.
- Not modify the password verifier.
- Not send email if the account is already active, while keeping the public response generic.

Never allow a single request to generate unlimited emails or tokens. Resend attempts require audit events and aggregated metrics.

## Step 7: Protecting the Registration Endpoint from Abuse

Argon2id is intentionally resource-intensive. If the registration endpoint allows unlimited requests, an attacker can exhaust CPU or RAM simply by requesting many account creations.

Protection layers:

| Layer | Control | Purpose |
|---|---|---|
| Gateway | TLS, body size limit, request rate, connection limit | Block oversized requests or bursts before reaching the application |
| Application | Schema validation, email and password size | Filter invalid data prior to KDF |
| Rate limiter | By IP/network, pseudonymized identifier, and behavior | Reduce automation and email abuse |
| KDF worker | Cap concurrent hash operations | Protect RAM and CPU |
| Queue | Bound depth and wait time | Avoid unbounded backlog |
| Email provider | Quotas, suppression, retries, and bounce handling | Prevent spam and protect sender reputation |
| Abuse detection | Risk-based challenges, burst detection | Reduce automated signups |

Do not limit solely by IP, because bots can distribute across many sources. Nor should you hard-lock an email based on a fixed number of attempts if an attacker could exploit that behavior to block the legitimate owner from registering. Combine multiple signals and provide appropriate recovery mechanisms.

KDF concurrency limits must be grounded in benchmarks. If each hash requires around 64 MiB and the application allocates 1 GiB for KDF, you cannot allow 100 concurrent hashes. Leave headroom for the runtime, database pool, cache, and other requests. When the queue is full, return an appropriate temporary response rather than spawning unbounded tasks.

## Step 8: Protecting Data and Logs

Sensitive data in the flow:

| Data | Where stored | Allowed in logs? |
|---|---|---|
| Plaintext password | In memory only during request processing | No |
| Password verifier | Database, with access control and disk/backup encryption per policy | Do not log full value |
| Salt | Embedded in verifier/metadata | No need to log separately |
| Pepper (if any) | Secret manager/KMS/HSM, separate from database | No |
| Plaintext verification token | Memory and encrypted email payload, short-lived | No |
| Token digest | Database | Log only event/ID, do not log digest |
| Email | Database and email provider | Restricted; prefer pseudonymous reference |
| Request ID | Response and logs | Yes, provided it contains no personal data |

Never log the request body of the registration endpoint. Disable body capture in APM/tracing for this route. Never put passwords into exceptions, metric labels, URLs, crash reports, or analytics.

Use audit events with stable codes such as `registration_requested`, `registration_created`, `email_verification_sent`, `email_verification_failed`, `email_verified`, and `registration_rate_limited`. Log account IDs or pseudonymized references per policy; never log passwords, verifiers, or tokens.

## Step 9: Testing the Flow

A project is complete only when happy paths, error paths, and concurrent behaviors are all verified.

### Functional Test Matrix

| Test case | Data/scenario | Expectation |
|---|---|---|
| Valid registration | New email, password meets policy | Creates pending account, Argon2id verifier, and outbox event |
| Unique salt per hash | Create two accounts with the same password | Verifiers differ due to random salt |
| Policy-violating password | Too short or exceeds byte limit | Validation error, no account created |
| Unicode password | Contains Vietnamese diacritics and non-ASCII characters | Hashing and verification preserve exact string per policy |
| Invalid email | Malformed format | Appropriate validation error |
| Existing email | Resubmit same identifier | Existing account not overwritten, generic public response |
| Two concurrent requests | Same email submitted nearly simultaneously | Only one account created via unique constraint |
| Outbox retry | Transient email provider failure | Event retried safely, token not leaked in logs |
| Valid token | POST token before expiration | Token used once, account transitions to active |
| Expired token | POST after expiration | Account not activated |
| Used token | Second POST | Rejected |
| Two requests with same token | Concurrent verification | Only one request claims the token successfully |
| Wrong random token | Non-existent token | Invalid link response |
| Rate limit | Registration burst | Blocked before KDF per policy |
| KDF overload | Worker/queue hits cap | Safe rejection or retry, no OOM |
| DB failure | Transaction fails to commit | No email sent with an invalid link |
| Log audit | Submit request with synthetic password/token | No plaintext password, verifier, or token appears |

### Checking Response Consistency

Send two structurally valid requests:

- Request A uses an email not in the database.
- Request B uses an already-registered email.

Compare status codes, response schemas, messages, headers, and redirects. Public responses must be equivalent. If a consistent timing discrepancy exists, investigate whether it stems from lookup, KDF, transaction, or email enqueueing. Never rely on a single measurement to conclude timing safety; measure across multiple runs in a controlled test environment.

### Checking the Verifier

- New verifiers must be identified as Argon2id.
- Each account has its own salt.
- Correct passwords verify successfully.
- Wrong passwords fail verification.
- Plaintext passwords never appear in the database.
- Verifiers are not returned in API responses.
- No fallback branch generates SHA-256 when the KDF fails.
- Verifier parameters are parsed and bounded against an allowlist.

## Step 10: Acceptance Criteria

The project is considered complete when:

1. The registration form/API accepts and validates email and password per policy.
2. All new passwords are hashed server-side with an approved Argon2id profile.
3. A unique random salt is generated per verifier.
4. The database enforces a unique constraint on the canonicalized identifier.
5. New accounts remain in `pending` status until email verification.
6. Verification tokens are random, time-limited, single-use, and stored in the database only as digests.
7. Emails are sent via an outbox/worker with retries and payload protection.
8. Public responses do not disclose whether an email already exists.
9. Rate limiting and KDF concurrency limits engage before system overload.
10. No plaintext passwords, verifiers, or tokens appear in logs/telemetry.
11. Tests for duplicates, concurrent inserts, token expiry/replay, and failures all pass.
12. A README documents local execution, non-sensitive environment variables, schema migrations, and how to run tests.

## Extension Exercises

Once the basic flow works, implement the following extensions:

- Add `check_needs_rehash()` to identify verifiers requiring upgrades when profiles change.
- Add a pepper retrieved from a secret manager, storing only `pepper_id` in metadata and designing a rotation procedure.
- Add resend verification with rate limiting and old-token invalidation.
- Add a password blocklist and compromised-password check via an approved source.
- Add a dashboard tracking registration counts, email verification rates, KDF latency, queue depth, and rate-limit events.
- Add an integration test for two concurrent registration requests with the same email.
- Add risk-based challenges for registration bursts.
- Add a workflow to purge expired pending accounts per retention policy.

When adding pepper, remember that pepper is a secret and must be managed separately from the database. When changing pepper, old hashes cannot be converted simply by swapping the secret value; the original password is needed upon successful verification or a password reset is required.

## Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using SHA-256 directly for passwords | Very fast offline guessing | Use Argon2id/bcrypt/scrypt/PBKDF2 per benchmarked profile |
| Using the same salt for all accounts | Identical passwords produce identical verifiers | Generate a unique random salt per hash |
| Encrypting passwords for decryption at login | Enables plaintext recovery if the key leaks | Use a one-way password KDF |
| Hashing on the frontend and sending digest | Digest becomes a password-equivalent secret vulnerable to replay | Send password over TLS to server; hash on server |
| Blocking paste or password managers | Encourages weak passwords and frustrates users | Support paste/autofill |
| Returning `EMAIL_ALREADY_EXISTS` | Account enumeration | Use a generic public response |
| Checking email existence before KDF and returning early | Can create a timing signal | Design equivalent processing paths and rate limit |
| Missing unique constraint | Two concurrent requests create duplicates | Unique index and conflict handling |
| Sending email before committing account | Email may contain a token tied to no account | Use transactions and outbox |
| Storing plaintext tokens in database | Token database leak allows account verification | Store token digest, encrypt mail payload |
| GET link auto-activates account | Email scanners can consume tokens | GET shows confirmation page; POST confirms |
| Unbounded KDF concurrency | RAM/CPU exhaustion | Semaphores, worker pools, and bounded queues |
| Logging request bodies | Leaks passwords and tokens | Disable body capture on sensitive endpoints |

## Handover Checklist

- [ ] Password policy is defined with tests for Unicode/length.
- [ ] Argon2id profile has been benchmarked in a production-like environment.
- [ ] Hash function uses a unique random salt and stores PHC strings.
- [ ] No plaintext or reversibly encrypted passwords stored.
- [ ] Email canonicalization is consistent and documented.
- [ ] Unique constraint protects normalized emails.
- [ ] Transaction atomically creates account, token digest, and outbox event.
- [ ] Tokens are random, time-limited, single-use, and stored only as digests.
- [ ] GET links do not consume tokens; POST confirmation activates the account.
- [ ] Responses do not reveal whether an account exists.
- [ ] Rate limiting runs before KDF and email provider has quotas.
- [ ] KDF concurrency and queues are bounded.
- [ ] Logs/APM/analytics do not capture passwords, verifiers, or tokens.
- [ ] Tests exist for duplicates, race conditions, token replay/expiry, and provider failures.
- [ ] Pending accounts are not granted full permissions prior to email verification.
- [ ] README, schema migrations, and test instructions are handed over.

## Self-Check

**1. Why does a registration flow need a password KDF instead of password encryption?**

Because the application only needs to verify the password when the user returns, not recover the original password. A password KDF produces a one-way verifier and slows offline guessing if the database leaks.

**2. Why does each account need a unique salt?**

A unique salt causes identical passwords to produce different verifiers, preventing direct identification of accounts sharing passwords and reducing the effectiveness of precomputed lookup tables.

**3. Why is a unique constraint required even if the application checks email existence before inserting?**

Two requests can check simultaneously and both see that the email does not exist yet. A database unique constraint is the final safeguard ensuring only one account is created.

**4. Why should the registration response not state that the email already exists?**

That message allows requesters to harvest an account list. A generic response reduces account enumeration risk; email verification and resend flows require separate rate limits.

**5. Why can verification tokens be stored using SHA-256 whereas passwords should not?**

Tokens are randomly generated with high entropy, not human-chosen secrets vulnerable to dictionary guessing. Passwords have lower entropy and require a slow KDF like Argon2id.

**6. Why should a verification GET link not automatically activate an account?**

Email scanners may automatically open links for safety checks. GET should only render a confirmation page; POST following user action consumes the token.

**7. If Argon2id causes overload during peak hours, should parameters be lowered immediately?**

Profiles should not be changed during an incident without assessing security impact. First control rates, concurrency, and queues, review benchmarks, and then modify parameters through an approval process and controlled rollout.
