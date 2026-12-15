# Input format validation during password verification

## 1. Objective and scope

In a login system, **input format validation** is the step of confirming that data entering the password verification workflow has a **valid type, structure, encoding, and size** before executing resource-intensive or security-sensitive operations. This step **does not mean** checking whether the password is right or wrong, nor is its job to re-evaluate the strength of a password a user previously set.

The lesson **"Input format validation"** belongs to the **Password Verification** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module aims at storing and verifying passwords safely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salt usage, cost tuning, hash upgrades, and securing login flows. Format validation is a necessary safeguard so password KDFs are invoked with **valid data, the right algorithm, and within the allowed resource budget**.

After this lesson, you can:

- Distinguish **request structure validation**, **password representation validation**, **password hash record validation**, and **cryptographic verification**.
- Explain why you must not arbitrarily `trim`, truncate, change case, or inconsistently Unicode-normalize passwords.
- Validate data types, UTF-8, byte length, and request size limits before running a KDF.
- Detect corrupted Argon2id/bcrypt/scrypt/PBKDF2 records or records with oversized cost parameters.
- Distinguish format errors, credential errors, and resource errors, while avoiding leaking account existence.
- Implement a Python example validating inputs and verifying Argon2id against an allowed parameter set.

## 2. Two input sources requiring control

When a user submits a login request, at least **two groups of data** reach the verifier:

1. **User-submitted request data:** account identifier and password, usually inside an HTTPS body parsed from JSON or form data.
2. **Password hash record fetched from storage:** string or structure containing the algorithm, salt, work factor parameters, and derived output. Even when fetched from an internal database, a record can still be corrupted, malformed, or tampered with.

```mermaid
flowchart TD
    A["HTTPS login request"] --> B["Bound body, parse, and validate schema"]
    B --> C{"Valid data types, UTF-8, and sizes?"}
    C -- "No" --> X["Reject per request error policy"]
    C -- "Yes" --> D["Look up account by separately processed identifier"]
    D --> E["Read password hash record"]
    E --> F{"Algorithm, salt, cost, and format supported?"}
    F -- "No" --> Y["Reject safely, log internal error"]
    F -- "Yes" --> G["Verify with record's KDF, salt, and cost"]
    G --> H{"Password matches?"}
    H -- "No" --> I["Generic auth error, rate limit"]
    H -- "Yes" --> J["Account policy, MFA, session management"]
```

**Never blindly trust either source.** Requests can contain numbers, arrays, nested objects, or huge strings; records can contain gigantic work factors that exhaust RAM/CPU. Conversely, validation must never arbitrarily **alter the password** and turn a valid password into a different one.

| Validation group | Example questions | Right action |
| --- | --- | --- |
| **Request structure** | Does body have the right content type, valid JSON, and string `password` field? | Reject malformed requests; never coerce objects into strings. |
| **Size** | Does the body or password exceed allowed resource bounds? | Block before large allocations and before calling KDFs. |
| **Password representation** | Is the UTF-8 string valid and preserving exact bytes per original policy? | Encode consistently; never silently `trim`, lowercase, or truncate. |
| **Account identifier** | Does the username/email fit a supported form? | Apply identifier rules **separately**, never onto the password. |
| **Password hash record** | Do scheme, version, salt, tag, and cost match a supported legacy or current config? | Enforce bounds before running KDFs; reject corrupted records. |
| **Verification** | Does the candidate password yield a result matching the record? | Use `verify` API or safe digest comparison. |

## 3. Validating login request format

### 3.1. Limits at the system edge

Limits are most effective when applied **before** a request can consume significant resources:

- **HTTPS/TLS** for channels carrying credentials; never place passwords in URLs or query strings.
- **HTTP body size limits** at the gateway/web server and application; huge bodies must not be parsed or buffered completely into memory before checking.
- **Supported content types** such as `application/json` or `application/x-www-form-urlencoded`; define clear handling for charsets, duplicate fields, and malformed requests.
- **JSON depth, field count, and element count limits** per framework capabilities; never accept unbounded nested payloads on the login endpoint.
- **Allow only defined methods/paths.** The login endpoint does not need to accept arbitrary payloads.

Example valid body for an illustrative API:

```json
{
  "account": "member@example.test",
  "password": "  sample password 🔐  "
}
```

In this example, leading/trailing spaces are part of the **password value**. If the system's verification policy originally treats them as password characters, the backend must **preserve them unchanged**; never strip them just because the UI wants to "clean" input.

Example **wrong-type** body:

```json
{
  "account": "member@example.test",
  "password": {"value": "guess"}
}
```

The backend must not coerce objects into strings like `"[object Object]"`, `"{'value': 'guess'}"`, or blindly call `str(password)`. Likewise, `null`, `true`, numbers, or arrays are not string password values under the API contract.

### 3.2. Separate identifier rules from password rules

Account identifiers may have product-specific rules, such as case-insensitive email domain matching or username normalization per signup policy. **Never copy those rules onto the password field.**

| Data operation | Account identifier | Password |
| --- | --- | --- |
| Strip leading/trailing whitespace | May belong to identifier policy if clearly defined and consistent. | **Never automatically**: spaces can be password characters. |
| Convert uppercase to lowercase | May apply per account system. | **No**; passwords are case-sensitive. |
| Unicode normalization | If used, must match account creation/lookup. | Apply only when **original password policy** mandates it, identically at creation and verify. |
| Length limits | Needed against DoS and to match identifier DB schema. | Must block huge inputs without secretly altering existing passwords. |
| Logging raw value | Restricted per personal data classification. | **Never log** passwords under any circumstance. |

Never retry multiple ad-hoc mutations of a submitted password—such as testing `trim`, lowercase, and raw versions—to "improve login success rates." Doing so can inadvertently make **multiple distinct passwords equivalent**, expanding the accepted input space and complicating migration.

## 4. Password representation: characters, bytes, and Unicode

### 4.1. One character is not necessarily one byte

Passwords can contain Unicode. Length measured by **characters** or **code points** differs from **UTF-8 byte** length:

| Example | Code points in example | UTF-8 byte length | Meaning |
| --- | ---: | ---: | --- |
| `abc` | 3 | 3 bytes | ASCII characters typically occupy 1 byte. |
| `đ` | 1 | 2 bytes | Accented characters can occupy multiple bytes. |
| `🔐` | 1 | 4 bytes | Emojis typically occupy multiple UTF-8 bytes. |
| `é` (`e` + combining mark) | 2 | 3 bytes | May render identically to a precomposed character. |

On some platforms, string length functions count UTF-16 code units rather than code points. Therefore, know precisely **which unit** your libraries and frameworks constrain. A key example is that many bcrypt implementations process only the **first 72 input bytes**, not 72 Unicode "letters"; never apply silent truncation to fit a limit.

### 4.2. Should Unicode be normalized before verification?

Unicode allows distinct byte sequences to render nearly identically. For example:

```text
String 1: "é"         -> one precomposed code point
String 2: "e" + "◌́"  -> letter e followed by combining acute accent
```

If a system creates password hashes from **raw UTF-8 bytes**, these two strings can yield two different hashes. A product may adopt a well-researched Unicode normalization rule (such as NFC) per applicable standards and policies, yet it must apply **the exact same rule at creation, verification, and across all relevant clients/servers**.

**Never retroactively add normalization to a system holding legacy passwords** if hash creation historically did not normalize, or users may be locked out. Nor should you strip accents, drop invisible characters, or fold passwords to ASCII to "simplify handling." If representation rules must migrate, design verifier versioning and safe conversion after verifying accurately under the old rule.

### 4.3. Whitespace and control characters

- `"secret"`, `" secret"`, `"secret "`, and `"secret\n"` are distinct strings if password storage policy distinguishes those characters.
- Never unilaterally call `strip()`/`trim()`, `replace("\n", "")`, or remove non-printable characters on one side without following the exact rule defined at hash creation.
- If an application has a policy **rejecting** a class of control characters for operational reasons, define and test that policy at **password creation and verification**, without silently editing inputs.
- Never truncate a password to an empty string or default value if parsing encounters invalid bytes/strings; reject in a controlled way.

Support **pasting passwords** and password managers. Avoid arbitrary short length limits that block long passphrases or randomly generated passwords.

## 5. Length limits: protecting resources without breaking compatibility

Passwords should be sufficiently long and systems should support passphrases, yet there are still valid reasons to enforce a **generous upper bound** so a massive request cannot force the backend to allocate/encode huge payloads or execute KDF work beyond budget.

An illustrative policy:

- Limit HTTP body size at the gateway before parsing, tailored to the API.
- Preserve the `password` field verbatim, without `trim` or truncation.
- Cap **UTF-8 byte length** of the password at a published product threshold, e.g., **1,024 bytes** in the sample code below. This is **not** a mandatory limit or universal recommendation for all products.
- At **registration/password change**, enforce password creation rules (minimum length, breached-password checks) per current policy and guidance.
- At **login**, avoid suddenly enforcing new creation rules that render valid legacy passwords unverifiable; design a separate migration path.

**Byte limits must run before KDF**, while noting that the request parser may already consume resources if oversized bodies are not blocked upstream. In multi-algorithm systems, a long password valid under Argon2id may hit compatibility issues with some bcrypt versions; handle per defined policy and upgrade plans rather than silently truncating input.

## 6. Python example: validating payload without mutating the password

The snippet below simulates the request-receiving layer **after JSON parsing**; it does not replace HTTP body, content-type, TLS, or framework schema controls. Size thresholds are **educational examples**. Picking limits for real systems requires compatibility checks against stored passwords and client versions.

```python
class InputFormatError(ValueError):
    pass


MAX_ACCOUNT_BYTES = 320   # Illustrative value, not a standard email limit.
MAX_PASSWORD_BYTES = 1024  # Illustrative product limit, roomy enough for passphrases.


def validate_login_payload(payload: object) -> tuple[str, str]:
    if type(payload) is not dict:
        raise InputFormatError("Invalid request shape")

    # Two required fields; extra fields allowed/disallowed per API contract.
    account = payload.get("account")
    password = payload.get("password")

    if type(account) is not str or type(password) is not str:
        raise InputFormatError("Invalid field type")

    try:
        account_bytes = account.encode("utf-8", errors="strict")
        password_bytes = password.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise InputFormatError("Invalid text encoding") from None

    if not account_bytes or len(account_bytes) > MAX_ACCOUNT_BYTES:
        raise InputFormatError("Invalid account size")

    if len(password_bytes) > MAX_PASSWORD_BYTES:
        raise InputFormatError("Password exceeds size limit")

    # No strip(), lower(), automatic Unicode change, or password truncation.
    # Account lookup may process the identifier per its own policy.
    return account, password


value = {
    "account": "member@example.test",
    "password": "  accented and 🔐  ",
}
account, password = validate_login_payload(value)
assert password == value["password"]  # Preserves whitespace and Unicode
```

Key choices to note in the example:

- `type(password) is str` rejects booleans, numbers, lists, and nested objects; no automatic type coercion.
- `encode("utf-8", errors="strict")` catches strings unrepresentable in valid UTF-8 (such as lone surrogates in certain parser cases).
- `len(password_bytes)` measures **UTF-8 bytes**, not display units. The returned `password` remains **verbatim**.
- There is no **minimum length** check at login in this example. Blocking weak passwords belongs to creation/change and migration handling, not blindly rejecting all historical passwords.
- The code does not check email syntax or account canonicalization; those follow separate system-specific rules.

**Never return detailed messages from the example directly to users** if they could expose internal behavior. An endpoint may distinguish schema errors from invalid credentials at the HTTP layer per API design, yet responses revealing whether an account exists, is locked, or whether a password matched must be carefully controlled to prevent enumeration.

## 7. Validating password hash record format before KDF

Beyond user-submitted data, a crucial part of "input validation" is the **stored verification record**. Records can self-describe algorithm and cost, for instance:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

This is a structural template, **not a valid hash**; angle brackets denote placeholders. The verifier must validate the format and bound every value that could affect computation.

| Format | Fields that must be checked | Risk if unchecked |
| --- | --- | --- |
| **Argon2id PHC** | Variant name, `v`, `m,t,p`, salt, tag, and data lengths. | Huge `m` can trigger out-of-budget RAM allocation; high `t` causes long stalls. |
| **bcrypt MCF** | Variant prefix, valid cost, salt/hash encoding. | Excessive cost exhausts CPU; wrong prefix parsing breaks compatibility. |
| **scrypt record** | Scheme/schema, `N,r,p`, salt, `dklen`, digest. | Parameters can force CPU/RAM overload. |
| **PBKDF2-HMAC record** | PRF, iterations, salt, `dklen`, digest. | Huge iteration counts can exhaust CPU; confusing SHA-256 with SHA-512 causes wrong results. |

Do not assume a DB record is "always valid" just because the application created it: migrations, manual edits, data corruption, or DB tampering can all introduce invalid data.

### Mandatory rules at the record boundary

1. **Bound record length before parsing**, never ingesting multi-megabyte strings simply because a DB column is `TEXT`.
2. **Allowlist algorithms and versions** permitted for verification. Unrecognized records must **fail closed**, never falling back to MD5, SHA-1, or fast SHA-256.
3. **Bound cost parameters before running KDF**: permit only approved profiles or explicit ranges preserving historical configurations.
4. **Validate encoding and salt/hash sizes** per format and library; malformed Base64 must never silently decode into bytes.
5. **Verify using the old record's configuration**, not the configuration used to create new records. Valid legacy profiles must remain readable during migration.
6. **Classify errors internally**: malformed/over-cost records differ from password mismatches, even if the client receives a generic message.

If a validator permits only the newest profile, it can lock out accounts holding old hashes. Allowlists must therefore include **vetted legacy configurations**, paired with a rehash or password-reset plan for unsupported accounts.

## 8. Example: preflighting an Argon2id record before verification

For newer systems using Argon2id, the high-level `argon2-cffi` API handles salt and parameters from the PHC string. The code below demonstrates an **intentionally narrow validator**: accepting only Argon2id v=19, 16-byte salts, 32-byte tags, and two illustrative profiles.

```python
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

CURRENT = (65536, 3, 1)  # memory KiB, time, parallelism (demo)
ALLOWED_COSTS = {
    (32768, 2, 1),  # Illustrative legacy profile
    CURRENT,
}

# Specific PHC format for this demo app:
# 16-byte salt -> 22 unpadded Base64 chars
# 32-byte hash -> 43 unpadded Base64 chars
PHC_FORMAT = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT[0],
    time_cost=CURRENT[1],
    parallelism=CURRENT[2],
    salt_len=16,
    hash_len=32,
)


def valid_argon2id_record(stored_hash: object) -> bool:
    if type(stored_hash) is not str or len(stored_hash) > 256:
        return False
    match = PHC_FORMAT.fullmatch(stored_hash)
    if match is None:
        return False
    params = tuple(int(v) for v in match.group(1, 2, 3))
    return params in ALLOWED_COSTS


def verify_argon2id(password: str, stored_hash: str) -> bool:
    # Do not run KDF if the record does not match an allowed profile.
    if not valid_argon2id_record(stored_hash):
        return False
    try:
        # Salt and cost come from the old record; no new salt generated.
        return hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


demo_hash = hasher.hash("  sample-password  ")
assert valid_argon2id_record(demo_hash)
assert verify_argon2id("  sample-password  ", demo_hash)
assert not verify_argon2id("sample-password", demo_hash)
```

**Limitations of this example:**

- A regex is not a general-purpose PHC parser: differing parameter orders, salt/tag lengths, or other valid library versions could be rejected. In production, use a trusted parser, your application's actual valid profiles, and compatibility tests.
- Regex only screens syntax; the library's `verify` must still handle malformed encoded payloads. Infrastructure errors (out-of-RAM, native runtime faults) must be classified separately and **never treated by default as a wrong password**.
- `hasher.hash` is **only for creating new hashes** or rehashing after valid verification. Never call `hash(submitted_password)` and compare the new string to the old hash: a new salt produces a different string.
- The example omits rate limits, concurrent KDF limits, account lookup, non-existent account handling, and MFA. Those layers are mandatory in a real service.

## 9. Verification must not turn into a password "sanitization" step

A common mistake is format-validation code accidentally **mutating data before verification**:

```python
# WRONG if password creation preserved whitespace:
candidate = raw_password.strip().lower()

# RIGHT under representation-preserving policy:
candidate = raw_password
# Pass candidate to verifier after checking type/UTF-8/bounds.
```

For password hashes, **exact byte matching per the agreed policy** matters more than "cleaning" text. If an account was created with spaces in the password, lowercasing or stripping during verify locks the user out or may unintentionally accept another variant.

Never run an XSS/SQL-injection sanitizer over passwords in a way that **removes or alters characters inside the secret**. SQL injection prevention belongs to parameterized queries, and XSS belongs to output encoding in HTML/JS; neither requires altering passwords before KDF. Avoid placing passwords into HTML, logs, or concatenated SQL strings in the first place.

## 10. Boundaries between registration, password change, and login

Flows share certain checks yet serve different verification goals:

| Flow | Format validation | Password policy checks | Hash creation or reading |
| --- | --- | --- | --- |
| **Registration** | Types, encoding, resource limits. | Check length/common or breached passwords per current policy. | Generate fresh salt, hash with current KDF/cost. |
| **Login** | Types, encoding, resource limits while accepting valid historical passwords. | **Never retroactively apply creation rules** that prevent old passwords from verifying. | Read old record; verify with old salt/cost. |
| **Password change** | Validate both current password (if required) and new password. | New password meets current policy; never log old/new values. | Verify old, then create new hash with fresh salt. |
| **Password reset** | Validate form, recovery token, and new password. | New password meets current policy. | Create new hash with fresh salt after token/flow is verified. |
| **Rehash after valid login** | No need to re-transform input password. | Never silently change the user's password. | Create new hash with new cost and fresh salt; conditional write. |

### Migrating encoding rules or algorithms

If a system previously used another password representation, never abruptly swap the old verifier onto new rules. You need to:

1. Know the exact old rules used during hash creation, including encoding and normalization (if any).
2. Accept only legacy records/versions within an **approved support roadmap**.
3. Verify the password using the rules **matching the old record**.
4. After valid verification, generate a new hash using the current KDF and rules, with a **fresh salt**.
5. Update the record conditionally on the old version/hash to avoid overwriting concurrent password changes.

You cannot reconstruct a password hash of the **original password** from an old digest alone without knowing the password. Accounts that can no longer be verified must follow a secure password recovery/reset flow, never falling back to a weak hash.

## 11. Invalid input and login response safety

**A malformed request is not the same as a wrong password.** Still, responses must avoid revealing account status:

- **Malformed structure:** invalid JSON body, non-string password, or exceeds bounds. The API may return an appropriate request error (e.g., 400) per its public contract, independent of whether the account exists.
- **Password mismatch:** return a generic message, avoiding distinguishing "username does not exist" from "wrong password" in message text.
- **Unsupported or corrupted record:** fail safely and log internally for investigation; never reveal the algorithm or record contents to the client.
- **Insufficient resources to verify:** use concurrent KDF limits, backpressure/timeouts, and an appropriate response; never record every overload as a wrong password attempt.

This does not mean every branch must take **strictly identical wall-clock time**. The goal is reducing exploitable differences for account enumeration, especially between existing and non-existent accounts. If using a **dummy hash** for missing accounts to narrow timing signals, dummy KDF work must still fit inside CPU/RAM budgets and rate limits.

Even with a valid record format and matching password, the system must still enforce **account status, MFA, login risk, and session policies** before granting access.

### Load bounds for resource-intensive algorithms

Argon2id and scrypt can demand substantial memory per verify; PBKDF2-HMAC and bcrypt primarily increase computation. If a record contains huge costs or a bot floods wrong attempts, CPU/RAM can be exhausted:

```text
Body size limit
     -> schema/type/UTF-8/size validation
     -> account lookup
     -> record format/cost allowlist
     -> rate limit + concurrency budget
     -> KDF verify
     -> account policy + MFA
```

Real implementations may apply **rate limiting both before and after lookup** by design; do not read this diagram as implying rate limiting only right before KDF suffices. Rate limits curb **online** guessing, whereas per-record salts and appropriately costed password KDFs defend against **offline guessing** after hash exposure.

## 12. Common mistake table

| Mistake | Why is it dangerous or breaks verification? | Appropriate fix |
| --- | --- | --- |
| `password = str(payload["password"])` for all types | `null`, numbers, arrays, or objects turn into unintended pseudo-passwords. | Require exact string type; reject malformed data. |
| Calling `trim()`/`strip()` before verify | Strips valid whitespace, risking mismatch with hash creation. | Preserve representation per policy used at hash time. |
| Auto-lowercasing or stripping Unicode accents | Distinct passwords collapse into one value or legacy passwords fail to match. | Do not alter arbitrarily; version normalization rules if used. |
| Treating `len(str)` as always meaning byte count | Wrong for UTF-8, emojis, combining marks, and bcrypt limits. | Understand bytes/code points/UTF-16; measure the enforced unit. |
| Silently truncating passwords to fit a limit | Loses authentication data and can make multiple passwords equivalent. | Reject inputs exceeding limits or handle legacy compatibility explicitly. |
| Validating only in client-side JavaScript | Clients can be bypassed or APIs called directly. | Enforce validation server-side; client checks only aid UX. |
| Not bounding body size before parsing | Huge requests consume resources before field checks run. | Enforce limits at gateway/web server and framework. |
| Not validating stored hash parameters | Huge `m/t/p`, `N/r/p`, or iterations can trigger DoS. | Validate record and approved profiles before KDF. |
| Allowing only current cost during verification | Accounts with valid legacy hashes get locked out. | Support vetted legacy profiles and rehash on match. |
| Falling back to SHA-256 on unrecognized algorithms | Opens downgrade paths and breaks verification semantics. | Fail closed; never infer algorithm from digest length. |
| Re-hashing login password with a new salt and comparing strings | Two strings usually differ even when password is right. | Use `verify` with the stored hash/salt/cost. |
| Logging passwords or raw bodies on validation errors | Leaks secrets outside the hash store, widening attack surface. | Log error types/safe event IDs, never password fields. |

## 13. Practical scenarios

**Scenario A — User enters a password containing whitespace.** The account was created with `" secret "`; a new web build calls `trim()` before sending the request.

*Analysis:* The client sends `"secret"` instead of the real password. Even with a proper backend verifier, verification fails because the client mutated the input. Preserve the password value end-to-end from form to verifier; test login with leading/trailing spaces.

**Scenario B — API receives JSON with `password` as an array.** Middleware automatically casts every value to string to "prevent type errors."

*Analysis:* This creates an unsafe input contract inconsistent across environments. Reject non-string passwords; never serialize arrays into a new password string.

**Scenario C — Raising work factor locks out legacy users.** The verifier accepts only Argon2id `m=65536,t=3,p=1`, yet many accounts hold legacy profile `m=32768,t=2,p=1`.

*Analysis:* Approved legacy profiles must stay in the allowlist during transition. Verify using the old record's salt and parameters; when the password matches, create a new hash with current cost/fresh salt and conditionally update.

**Scenario D — DB record tampered to `m=999999999`.** The backend feeds the Argon2id string straight into the library without resource checks.

*Analysis:* This is a Denial-of-Service risk, not a "hard password" issue. Bound format, cost, concurrent KDF count, timeouts, and monitor record errors; never let stored data dictate unbounded resource allocation.

**Scenario E — A Unicode password breaks after migration.** The legacy app hashed raw UTF-8 bytes, while the new app applies NFC before every verify.

*Analysis:* Some Unicode strings look identical yet have different bytes. Never change rules over legacy records. Version representation policies, verify per each record's rule, and rehash after successful verification.

### Input format validation checklist

- [ ] Protect endpoint with TLS, bound body size before parsing, and enforce an explicit schema.
- [ ] Server requires `password` to be an exact string type; never coerce `null`, numbers, booleans, arrays, or objects.
- [ ] Validate valid UTF-8 encoding and enforce reasonable byte-length limits before KDF.
- [ ] Do not silently `trim`, lowercase, strip accents, normalize, or truncate passwords against hash-creation policy.
- [ ] Manage account identifier rules **separately** from password representation rules.
- [ ] Never apply **new** password creation policies to reject valid legacy passwords at login.
- [ ] Validate length, algorithm, version, salt, tag, and work factor of hash records before running KDF.
- [ ] Maintain supported legacy profiles; never fall back to weak algorithms on unknown records.
- [ ] Verify using **old salt/cost**; generate fresh salts only on new hash creation or rehash after a valid match.
- [ ] Separate data errors and resource errors in internal observability while limiting account leakage in responses.
- [ ] Never log passwords, raw bodies, peppers, or full hashes; use parameterized queries and DB access controls.
- [ ] Enforce rate limits, concurrent KDF limits, MFA, account status checks, and session management.
- [ ] Test empty strings (if legacy exists), spaces, emojis, combining Unicode, wrong JSON types, oversized payloads, and corrupted hashes.

## 14. Key takeaways

**Input format validation during password verification has two simultaneous goals:** rejecting malformed or over-budget data and **preserving the exact password value according to the rules used to create the hash**. Convenience transformations such as `trim`, lowercasing, or uncontrolled Unicode normalization can alter the secret or lock out legacy users.

Meanwhile, password hash records must be checked for algorithm, version, salt, and work factor limits **before running KDFs**. Once a record is valid, verify with the exact old parameters before considering rehashing with a new cost/salt. Format validation is only one layer of the system: unique salts, proper Argon2id/bcrypt/scrypt/PBKDF2 usage, rate limiting, MFA, and credential protection must all operate together.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication controls, error messages, and login protection.
- OWASP, [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — type separation, schemas, and input limits.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDFs, salts, parameters, costs, and hash upgrades.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verification, bounds, and authentication secret handling.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 parameters and versions.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify` and Argon2id hash structure.
