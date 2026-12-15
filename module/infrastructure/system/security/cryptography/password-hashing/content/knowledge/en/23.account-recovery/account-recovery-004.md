# Identity proofing

Someone contacts support: "I lost my phone, can't access my registered email, and forgot my password. Please turn off MFA and give me login access." The system cannot simply trust answers to a few personal questions, yet it should not assume real people will never lose all authentication factors. **Identity proofing** evaluates and verifies identity claims in a controlled workflow; for **account recovery**, what must also be proved is **valid authority over the specific account being recovered**.

The **"Identity proofing"** lesson sits in the **Account recovery** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module aims at storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, cost tuning, hash upgrades, and securing login flows. This lesson focuses on **restoring identity and account control when standard authentication evidence is gone**, ensuring that password resets, email changes, or MFA recovery do not weaken the overall system.

## 1. Distinguishing identity proofing, authentication, and account recovery

These three activities are related but not synonymous:

| Activity | Primary question | Example |
| --- | --- | --- |
| **Identity proofing** | "Does the evidence support the claim of who this person is?" | Validating identity evidence and binding the presenter to that evidence |
| **Authentication** | "Does the logging-in subject control the authenticator bound to the account?" | Password + MFA, passkey, security key |
| **Account recovery** | "Is there sufficient basis to restore control over **this specific account**?" | Recovery codes, backup factors, ownership-verified recovery workflow |
| **Authenticator binding / replacement** | "Can a new authenticator be safely bound to the right account?" | Enrolling a new passkey after completing an approved recovery flow |

**An important distinction:** someone presenting a genuine ID document bearing the name "Nguyen Van A" is not automatically the owner of an account with a matching display name. An account may use a pseudonym, or a corporate email reassigned or owned by an organization, not directly matching a legal name on a document. Conversely, an anonymous forum account may have collected no legal identity at all to cross-check.

Therefore, **proving legal identity does not automatically prove account ownership**, and **controlling an email/phone number does not automatically prove legal identity**. Design must account for what evidence was collected at registration, how it was bound to the account, and how trustworthy that binding remains.

### Identity assurance and authentication assurance

In the NIST Digital Identity Guidelines framework:

- **IAL (Identity Assurance Level)** describes the assurance level associated with the identity-proofing process.
- **AAL (Authentication Assurance Level)** describes the assurance level of the user authentication mechanism.
- Assurance levels must be chosen according to context and risk, **not inferred from a single factor** such as "submitted an ID photo" or "has MFA."

A high-AAL system that lets support agents disable MFA using easily guessed security questions creates a **recovery path weaker than the login path**. Conversely, imposing complex document checks on every anonymous comment account may be disproportionate to purpose and privacy. No single proofing process is optimal for all services.

## 2. When is identity proofing actually needed?

**Not every "forgot password" request requires checking identity documents.** Many accounts can recover using a pre-registered method with sufficient trustworthiness for the operation's risk, such as recovery codes, backup authenticators, or appropriately protected recovery channels.

Additional identity proofing may be considered when:

1. The user **loses access to all factors** used for login and normal recovery channels.
2. The account holds sensitive privileges or assets: financial data, verified identities, administrative privileges, or authority to modify others' data.
3. There are signs of **account takeover**: recently changed email or phone number, unfamiliar sessions, repeated reset attempts, or recent requests to disable MFA.
4. The organization must **re-establish the identity–account link** per assessed business or regulatory requirements.
5. Support staff are asked to execute a high-risk operation without standard strong authentication available.

Never adopt proofing simply because implementing an "upload ID card" form seems easier than designing recovery codes. Document collection increases **costs, personal data exposure risk, and spoofing risk via photos/videos**; handling rigor must match risk.

### Recovery flow selection matrix

| Scenario | Usable evidence | Handling approach |
| --- | --- | --- |
| Forgot password, pre-registered recovery factor remains | Recovery code or adequately evaluated channel | Standard reset workflow with bounded, single-use token |
| Lost one MFA, second passkey/security key remains | Backup factor still under control | Authenticate at sufficient level, replace lost factor; check notifications |
| Lost email while still safely signed in | Sufficiently fresh session + step-up with another factor | Change email via contact-change protection workflow |
| Lost password, email, and MFA | No common ownership evidence remains | Escalate to enhanced recovery; proofing if a binding basis exists |
| Pseudonymous account storing no real identity | No legal identity evidence to match against | Rely on pre-prepared recovery methods; if insufficient, recovery may be impossible |
| Administrative or high-impact account | Dedicated admin channel, multiple independent proofs | Elevated workflow, multi-person approval, or in-person verification if appropriate |

In all cases, recovery flows must have **clear terminal states**: reissue authenticators when eligible, reject when evidence is insufficient, or route to a controlled support mechanism. Never allow a single agent to arbitrarily skip checks because a claim "sounds plausible."

## 3. Threat model: attackers targeting recovery

An attacker may not know the password yet still try to take over an account by going around the recovery flow:

| Attack technique | Exploited weakness | Questions to ask |
| --- | --- | --- |
| **Helpdesk social engineering** | Staff trust urgent stories or public names/addresses | Are there independent verification checklists and risk-tiered approvals? |
| **KBA (knowledge-based authentication)** | Birthdays, school names, addresses, pet names easy to find/leaked | Are security questions used as sole proof? |
| **Email compromise or SIM swap** | A recovery channel is controlled by the adversary | Are email/SMS used as the sole basis to swap both MFA and password? |
| **Fake documents, deepfakes, photo/video replay** | Remote proofing without proper provenance/liveness checks | Is evidence authenticated and bound to the presenter? |
| **Swapping recovery channel before reset** | Attacker changes email/phone and sends reset token there | Are channel freshness and recent change history checked? |
| **Leaked recovery token** | Links sitting in logs, referrers, forwarded emails, clipboard copies | Are tokens strong, single-use, and TTL-bound? |
| **Short recovery code brute force** | Unbounded online attempts | Are there source/account/challenge rate limits and proper token locking? |
| **Insider abuse** | Support roles allowed to directly modify credentials | Are separation of duties, two-person approvals, and audits enforced? |
| **Race/replay** | Same token redeemed twice concurrently | Are token consumption and credential updates atomic? |

**Core threat:** if the recovery path is weaker than the login mechanism, attackers will choose the recovery path. An account protected by high-memory Argon2id and a passkey can still be compromised if support re-binds MFA from an ID photo lacking reliable account binding.

## 4. What steps does identity proofing typically involve?

A description drawn from digital identity frameworks:

1. **Identity resolution:** identifying/matching attributes to distinguish the claimed identity within the business domain.
2. **Evidence validation:** checking the trustworthiness, validity, and authenticity of identity evidence.
3. **Identity verification:** determining whether the person participating in the workflow actually matches the validated evidence.
4. **Binding to the account:** beyond proofing, the system must verify **a recorded, trustworthy binding already exists between that identity and the target account**.
5. **Decision and authenticator recovery:** assessing risk and permitting authenticator re-binding or rejecting; never automatically grant a session simply because proofing finished.

```mermaid
flowchart TD
    A[Recovery request and case ID] --> B[Assess risk and account scope]
    B --> C[Check registered recovery methods]
    C --> D{Sufficiently trusted evidence?}
    D -->|Yes| E[Verify factor control]
    D -->|No| F[Enhanced proofing flow if basis exists]
    F --> G[Validate evidence and account binding]
    G --> H{Meets policy assurance?}
    H -->|No| I[Reject and offer appropriate support channel]
    H -->|Yes| J[Controlled recovery approval]
    E --> J
    J --> K[Reset password / bind new authenticator]
    K --> L[Revoke risky tokens and sessions, notify]
    L --> M[Audit and post-recovery monitoring]
```

The crucial step is **binding**. For instance, if a user completed proofing when opening a financial account and bound their verified ID to the account, recovery can reference that properly managed binding record. Conversely, an unverified email or self-chosen display name **cannot suddenly become strong identity evidence** when recovery is needed.

### Proofing does not always mean collecting documents

Depending on the product, evidence may be attestations from a trusted organization, previously verified account data, policy-checked identity evidence, or an in-person procedure. Each type carries its own reliability, spoofability, and risks.

**Document photos are not a default answer.** Attackers can gather leaked ID photos; images can also be edited or replayed. If an organization must check documents, it needs document validation methods, presenter checks, data protection, and anti-fraud efficacy evaluation—never treat a successful upload as proof of identity.

## 5. Evaluating the strength of each evidence type

| Evidence or signal | What can it prove? | What must not be inferred? |
| --- | --- | --- |
| **Pre-issued recovery code**, high-entropy and unused | Requester knows a backup secret bound to the account | Does not verify legal identity |
| **Backup passkey/security key** | Requester controls an authenticator still bound to the account | Does not automatically prove the name on an ID |
| **Email able to receive a link** | Control of a mailbox at time of receipt | Not always the long-term owner; mailbox may be compromised |
| **SMS/phone** | Control of the number or receiving device at that moment | Does not rule out SIM swap, number porting, or malware |
| **Previously signed-in device** | Historical signal to adjust risk score | Not sufficient alone to disable MFA, as devices/cookies can be stolen |
| **Validated identity document** | Supports an identity claim per proofing level | Does not inherently confirm that identity is bound to the account |
| **Billing/invoice data** | Helps locate records or verify transaction history | Not a strong secret; can be shared or leaked |
| **Security questions/KBA** | Can provide secondary context | Should not be used independently to grant access because easily found/guessed |
| **Support agent saying "voice sounds similar"** | Virtually subjective impression, easily spoofed | Not reliable technical verification |

A system may combine multiple signals for risk-based decisions, but **stacking multiple weak pieces of evidence from the same compromised source does not necessarily produce strong evidence**. For example, email and phone number both controlled via one compromised cloud account may not be independent.

### Questions to answer before trusting a source

- Was this source **bound to the account prior to the incident**?
- Could it be altered using only a routine login session?
- Could an attacker find/guess/compromise it from public or leaked data?
- Can change history be inspected to detect a recent recovery channel swap?
- If the source is wrong, would the system **auto-grant higher privilege** to whoever supplied it?

## 6. Do not turn proofing into an MFA bypass

An MFA-protected account might have a valid password submission yet miss the second factor. The recovery path must handle lost authenticators without **treating a correct password as enough to disable all MFA**.

Design must distinguish:

- **Replacing one authenticator:** user still holds a sufficiently strong backup factor.
- **Losing all authenticators:** requires an elevated workflow or proper proofing; do not automatically trust email/SMS when risk is high.
- **Changing a recovery channel:** a sensitive operation needing step-up and notifications to the old channel; never let a session hijacker swap channels and reset immediately.
- **High-privilege changes:** recovering admin accounts, staff accounts accessing customer data, or financial accounts requires stronger controls than a non-sensitive entertainment account.

```mermaid
flowchart TD
    A[Unable to complete MFA] --> B{Backup authenticator available?}
    B -->|Yes| C[Verify backup factor]
    C --> D[Bind new factor and revoke lost factor]
    B -->|No| E[Enhanced recovery case]
    E --> F[Check account binding, risk, and suitable proofing]
    F --> G{Authorized per policy?}
    G -->|No| H[Reject or controlled support]
    G -->|Yes| D
    D --> I[Notify old channel, monitor sessions, and audit]
```

**Never send a single SMS OTP as sole proof to delete MFA protecting a sensitive account** just because SMS is "easy to use." If policy permits such methods for lower risk tiers, document limits explicitly, mitigate SIM swap, and track incidents.

## 7. Recovery flow with appropriate assurance

A common flow when a user forgets their password while still holding a registered email:

1. User submits a reset request with the target identifier.
2. Server responds **sufficiently generically** so account existence is not revealed; enforces rate limits and email anti-spam.
3. If the account is eligible, server generates a **strong random recovery token**, bound to account, purpose, lifetime, and unused state.
4. The token is delivered via the appropriate recovery channel. When returned, the server checks the token and usage rights with a **replay-proof operation** and attempt controls.
5. User chooses a new password. Server **hashes the password with an appropriate Argon2id/scrypt/bcrypt/PBKDF2 algorithm before writing to the DB**, generating a fresh salt and storing the verifier with metadata.
6. Server marks the token used **atomically alongside the credential change**, handles old sessions/tokens per policy, and notifies previously verified channels.

This flow primarily proves **control of the bound recovery channel**, **not necessarily legal identity proofing**. For accounts needing high assurance, email reset alone may not suffice to replace stronger authenticators; apply dedicated policies.

### Do not treat short OTPs like long random tokens

| Recovery secret type | Characteristics | Mandatory defenses |
| --- | --- | --- |
| **Long random token** (e.g., 32 bytes of entropy) | Hard to guess offline if properly generated | TTL, single-use, no logging, account/purpose binding |
| **Short numeric code** (e.g., six digits) | Small guessing space | Strict rate limiting, finite attempt caps, short TTL, anti-replay |
| **Backup recovery code** | Usable offline or when MFA is lost, pre-issued | High entropy, secure storage, single-use per code, monitoring |
| **Email link** | Token can leak via email, browser history/logs | HTTPS, referrer/analytics restrictions, safe consumption mechanism |

**Hashing recovery tokens is not identical to password hashing.** Long random tokens have very high entropy, so storing a **digest or keyed HMAC** for lookup avoids needing a slow KDF like Argon2id. Conversely, human-chosen passwords have low entropy and require a dedicated password KDF. For short OTP codes, storing a digest/HMAC is not enough: online guessing attacks must be strictly bounded.

## 8. Python example: issuing and verifying single-use recovery tokens

This example illustrates a **long random password reset token**, not full identity proofing. It intentionally separates **token issuance**, **usage authorization check**, and **credential-change commit**. DB, transport, and transaction interfaces are application components to implement.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets


TOKEN_BYTES = 32
TOKEN_TTL = timedelta(minutes=15)  # Illustrative only; requires real policy.


def token_mac(token: str, secret_key: bytes) -> bytes:
    # secret_key must come from a secret manager, never hard-coded or logged.
    return hmac.new(
        secret_key, token.encode("ascii"), hashlib.sha256
    ).digest()


@dataclass(frozen=True)
class RecoveryIssue:
    # Raw token exists only at issuance/dispatch boundary, never logged.
    token: str
    expires_at: datetime


def issue_recovery_token(account_id, *, repo, server_key: bytes):
    now = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    digest = token_mac(token, server_key)
    expires_at = now + TOKEN_TTL

    # Repo stores only digest + account + purpose + expiry + status.
    # Rate limits, eligibility criteria, and policies must run prior to this.
    repo.create_challenge(
        account_id=account_id,
        purpose="password_reset",
        token_digest=digest,
        expires_at=expires_at,
        consumed=False,
    )
    return RecoveryIssue(token=token, expires_at=expires_at)


def use_recovery_token(
    token: str, new_password: str, *, repo, server_key, hasher
) -> bool:
    # Validate request size, password policy, and limiters before calling.
    if not isinstance(token, str) or len(token) > 256:
        return False
    try:
        digest = token_mac(token, server_key)
    except UnicodeEncodeError:
        return False

    # Repo layer must look up challenge by digest and guarantee:
    # purpose=password_reset, unexpired, unused, matching account;
    # new password verifier + consumed=true update in the SAME transaction.
    # Marking used in app memory only does NOT stop replay.
    challenge = repo.find_eligible_challenge_by_digest(
        digest, purpose="password_reset"
    )
    if challenge is None:
        return False

    new_verifier = hasher.hash(new_password)  # Argon2id + random salt.
    return repo.atomic_consume_and_replace_credential(
        challenge_id=challenge.id,
        account_id=challenge.account_id,
        token_digest=digest,
        now=datetime.now(timezone.utc),
        new_password_verifier=new_verifier,
    )
```

Missing components are intentional to preserve focus:

- `find_eligible_challenge_by_digest` and `atomic_consume_and_replace_credential` are **hypothetical APIs**, not built-in Python or ORM functions. The repo must re-verify expiry, purpose, status, and account eligibility **right inside the final transaction**, not only during an earlier lookup.
- HMAC over a long random token prevents someone who only steals a DB copy from directly presenting the digest as a valid token. The **HMAC key must reside outside the DB**, with managed lifecycle/rotation and excluded from logs.
- `secrets.token_urlsafe(32)` generates a token from 32 random input bytes; the encoded string will exceed 32 characters. Never use timestamps, emails, sequential numbers, or ordinary PRNGs as tokens.
- Recovery tokens must be **bound to purpose and account**; never allow an email verification token to change a password or a reset token to disable MFA.
- Sending tokens via email/links must guard against logs, behavioral analytics, referrers, caches, or copied URLs. Use HTTPS, `Referrer-Policy: no-referrer`, no third-party content on token pages; consider exchanging the URL token into a restricted transaction session and consuming on POST. Prevent email scanners from consuming the token ahead of the user.
- Constant-time comparisons can be applied when comparing digests in software. Querying the DB by a fixed digest key does not replace usage authorization checks and atomic consumption.
- **Never grant a login session solely on a valid link** if policy still demands MFA, step-up, or enrolling a new authenticator.

## 9. Atomic transactions and preventing multi-use tokens

A common bug occurs when requests A and B verify the token simultaneously:

```text
A: reads token unused -> valid
B: reads token unused -> valid
A: creates new password X and writes DB
B: creates new password Y and writes DB
Both A and B think recovery succeeded
```

The solution needs an **atomic decision point**: only one transaction may consume the challenge and update the password verifier, while competing transactions fail once the token is used or expired.

Transaction pseudocode:

```sql
-- Structural illustration, NOT a standalone production SQL statement.
BEGIN;

-- Lock the recovery challenge row to prevent concurrent consumption.
SELECT id, account_id, expires_at, consumed_at
FROM recovery_challenges
WHERE id = :challenge_id
  AND purpose = 'password_reset'
FOR UPDATE;

-- Within transaction: match digest, DB-time expiration,
-- unused status, account state, policy, and other bounds.
-- If ineligible -> ROLLBACK.

UPDATE password_credentials
SET password_verifier = :new_verifier,
    credential_version = credential_version + 1
WHERE user_id = :verified_account_id;

UPDATE recovery_challenges
SET consumed_at = CURRENT_TIMESTAMP
WHERE id = :challenge_id
  AND consumed_at IS NULL;

-- Commit ONLY when all expected UPDATEs succeed without conflict.
COMMIT;
```

**Never copy this SQL to run without checking affected row counts, account constraints, and transaction isolation.** Its purpose is to illustrate locking and consistent commit. Real implementations lock/select the challenge, verify conditions at commit time, update password and token, bump credential/session versions, record outbox/audit events, and check operation outcomes before confirming success.

If the DB commits but the network drops, the client may retry. Subsequent requests must see the token as **already used** and never trigger another unauthenticated password change; the API can guide the user to login or restart recovery rather than "retrying with the old token."

## 10. Manual support workflow when a user loses all factors

The helpdesk is a sensitive part of the authentication system: staff may be allowed to intake requests, yet **should not implicitly hold permission to directly change passwords, disable MFA, or swap emails based solely on verbal claims**.

A controlled workflow can include:

1. **Open a tracked case ID** and identify the requested action: password reset, email swap, MFA replacement, or full recovery.
2. **Assess account risk**: assets, admin rights, recent contact changes, requests from unusual regions/devices, and recovery history.
3. **Check registered recovery methods** the requester can still use, avoiding jumping straight to document collection.
4. When needed, **policy-governed proofing**: review verifiable evidence previously bound to the account; authenticate the presenter, avoiding easily found online info as sole proof.
5. **Role-appropriate approval**: high-risk accounts may need a second independent reviewer, preventing one agent from both verifying and approving.
6. **Execute changes inside an audited system**, never sending temporary passwords over chat/email or manually editing the DB.
7. **Revoke suspicious factors/sessions**, require appropriate authenticator re-enrollment, and notify via pre-established trusted channels.
8. **Close the case and review for fraud** if there are signs of repetition, multiple cases for one account, or requests from unusual origins.

### Support permissions should be tiered

| Role | Appropriate permissions | Should not be allowed |
| --- | --- | --- |
| Frontline agent | Intake, explain workflow, create case, guide to official channels | Read passwords, view raw tokens, disable MFA directly |
| Trained proofing specialist | Inspect evidence inside data-protected tools | Copy documents to personal devices, send photos over private chat |
| Escalated approver | Evaluate evidence-backed decisions with rationale | Arbitrarily skip all checks without oversight |
| Credential service | Consume valid approvals, issue tokens/resets/bind authenticators | Blindly trust client-sent assertions of account rights |
| Security/audit | Monitor changes and investigate fraud | View unnecessary raw secrets or retain permanently |

**An "admin override" lacking authorization checks, limits, history, and oversight is a security bypass.** For emergencies, override mechanisms must have dedicated workflows, proper approvals, expiration, and traceability.

## 11. Protecting personal data during proofing

Identity proofing can collect sensitive data: document photos, contact info, images/videos, matching data, and transaction history. These records **must not enter the password database, login logs, or ordinary analytics stores**.

Implementation principles:

- **Data minimization:** collect only data genuinely required for the assurance level/account type; never mandate documents for every user by default.
- **Purpose limitation:** proofing evidence is for authentication recovery and must not be automatically reused for advertising or unrelated purposes.
- **Clear retention limits:** storing the verification outcome differs from storing raw evidence; consider deleting raw data promptly when no longer needed and permissible under applicable constraints.
- **Least privilege and audit:** encrypt data at rest and in transit, restrict document-viewing roles, and log every staff access to evidence.
- **Vendor assessment:** when using external eKYC/identity verification services, review what data is sent, who stores it, where it moves, deletion/inspection rights, and anti-spoofing mechanisms.
- **Do not treat biometric data as a "new password":** biometrics are hard to change if leaked and require dedicated handling controls.
- **Fraud controls with error handling:** rejected evidence can stem from photo quality, accessibility, or technical glitches; provide an appeal/recovery path rather than assuming fraud by default.

Accounts not linked to legal identity or using pseudonyms must have appropriate recovery methods designed **from registration**, rather than demanding unmatchable documents after an incident happens.

## 12. Preventing account and evidence disclosure via recovery APIs

Reset requests typically start with an email or username. If the API returns "no such account" for email A yet "link sent" for email B, outsiders can **enumerate accounts**. If the API even says "email changed yesterday" or "MFA enabled," they gain fodder for social engineering.

Controls to combine:

| Control | Purpose |
| --- | --- |
| **Generic response** to reset requests | Does not publicly confirm account existence |
| **Rate limits per IP, attempted identifier, and globally** | Prevents email/SMS spam, token guessing, and enumeration |
| **Limit active living challenges** | Avoids unbounded concurrent reset tokens/paths |
| **Token TTL and single-use** | Limits replay and leaked token utility |
| **Referrer, log, analytics, cache controls** | Prevents recovery tokens from leaking outside intended channels |
| **Never auto-change email/phone on reset request** | Blocks recovery channel hijacking |
| **Alerts on sensitive changes** | Helps owners spot unexpected MFA/email/password modifications |
| **Bound concurrent KDF executions** | Prevents reset/password changes from exhausting CPU/RAM |

For actions like changing email/phone or disabling MFA, responses and processing times must also be checked so they do not create enumeration channels or remotely confirm partial account details.

### Never handle failures by degrading security

If the identity proofing service or secret manager suffers an outage, **never automatically fall back to verifying via name, birthday, or unverified HMAC tokens**. When account ownership cannot be verified per policy, halt credential changes, resolve the infrastructure outage, and give users appropriate support guidance.

## 13. After proofing succeeds, what happens to the password verifier?

**Identity proofing does not reveal the old password and cannot "decrypt" a password hash.** Once a user is approved for recovery, the system must let them **set a new password** or bind a new authenticator within a short-lived, narrowly scoped recovery session.

Procedure:

1. Verify the recovery decision belongs to the **exact account**, is unexpired, unused, and issued by a policy-authorized component.
2. Let the user enter a new password meeting policy: adequate length, not breached/common, no silent truncation, consistent encoding/Unicode handling.
3. Compute a new password verifier via a dedicated library, preferring **Argon2id** for new systems where appropriate; scrypt, bcrypt, or PBKDF2 may be used where required for compatibility/compliance with properly evaluated settings.
4. Generate a **fresh salt**, recording algorithm, cost, salt, and hash in a self-describing verifier or consistent metadata. Never use single-pass SHA-256 and never store plaintext passwords.
5. Update password and challenge state **inside a transaction**, increment credential/session version, and handle old recovery codes or potentially compromised factors per policy.
6. Invalidate or revoke untrusted sessions/refresh tokens; enroll new MFA/passkeys via a suitably protected flow.
7. Notify pre-verified channels, monitor post-recovery activity, and support dispute handling.

```mermaid
flowchart LR
    A[Proofing or recovery challenge passed] --> B[Approved for exact account and purpose]
    B --> C[User chooses new password]
    C --> D[Argon2id and fresh random salt]
    D --> E[New verifier]
    E --> F[Atomic update + consume challenge]
    F --> G[Revoke risky sessions/tokens]
    G --> H[Re-enroll MFA and notify]
```

If migrating from legacy bcrypt/PBKDF2/scrypt, recovery is an opportunity to create a verifier with the new algorithm **from the new password**, without needing to know or reuse the old password. Never alter old hash metadata to simulate a migration.

## 14. Design flaws and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating an ID photo as sufficient proof of account ownership | Namesakes or holders of leaked IDs can hijack accounts | Verify identity–account binding and presenter authenticity |
| Using security questions/KBA as sole authentication | Personal data is often guessable/searchable/leaked | Stronger independent proof; do not rely on KBA alone |
| Allowing email/SMS to disable all MFA unconditionally | Compromised email/SIM bypasses MFA | Risk- and assurance-aligned recovery |
| Changing to a new email and sending a reset link there immediately | Channel-takeover vector | Reauth/step-up for channel change; inspect change history |
| Support editing passwords directly in the DB | Lacks proofing, auditing, proper salt/algorithm | Role-scoped, approved, transactional recovery tools |
| Sending temporary passwords over email/chat | Plaintext passwords get copied and retained | Single-use tokens letting users set new passwords |
| Storing raw recovery tokens in DB or logs | Anyone reading data can replay them | Store only digests/HMAC, enforce TTL, never log raw tokens |
| Marking a token "used" in a separate UPDATE | Two concurrent requests can both redeem it | Atomic consume + credential update |
| Generating tokens from timestamps/emails | Predictable tokens | CSPRNG with sufficient entropy |
| Using only a short SMS code without attempt caps | Online brute force | Rate limiting and finite attempt caps |
| Issuing an admin session straight after proofing | Bypasses authenticator binding and step-up | Minimal recovery session; enroll appropriate MFA |
| Retaining proofing ID photos/videos indefinitely | Personal data and insider access risks | Minimization, retention policies, role limits, auditing |
| No recovery path for pseudonymous accounts | Unable to match documents when all factors are lost | Issue recovery codes/backup passkeys early; clear non-recovery policy |
| Bypassing proofing outages with "manual overrides" | System bypass vector | Audited exception workflow with independent approval |

## 15. Practical scenarios

### Scenario A — Pseudonymous account, lost email and MFA

A user claims a forum account is theirs and offers to send an ID card photo. However, the system never collected real identities and holds no trusted link between a legal name and the account.

**Analysis:** ID documents do not inherently prove account ownership. Look for pre-issued recovery codes/backup factors; if insufficient proof exists, recovery may have to be denied per policy. Future designs should issue recovery codes right at MFA enrollment.

### Scenario B — Verified-ID account, but ID photo leaked

A caller sends a document photo matching the name and birth date on file, demanding an immediate email swap and MFA removal.

**Analysis:** Photos can be stolen. Require validation, account-binding verification, presenter authentication, and channel-change risk assessment; never let a single photo bypass MFA.

### Scenario C — Lost SIM while email remains intact

A user still controls their email but lost the device receiving SMS OTPs. An attacker could exploit SIM swap to receive those same SMS messages.

**Analysis:** Evaluate the assurance of the bound email, recovery codes, or other backup factors. Never treat merely receiving SMS on the old number as sufficient when that very number is part of the incident.

### Scenario D — Support pressured by a "celebrity"

A caller claims their account is under attack and demands skipping all verification because they need access in minutes.

**Analysis:** Urgency does not prove identity. Support must open a case, check evidence per policy, obtain proper approvals, and never manually overwrite credentials.

### Scenario E — Reset token clicked twice

A reset link is opened in two tabs. Both submit different new passwords almost simultaneously.

**Analysis:** Only one transaction consumes the token and updates the verifier. The other tab sees an already-used or invalid token state; never allow last-writer-wins.

### Scenario F — Email changed right before reset request

A suspicious session changes the recovery email from A to B and seconds later initiates a password reset through B.

**Analysis:** The timing and assurance of the email change are risk signals. Require step-up, extra checks, or bounded restrictions on channel changes; notify the old channel when safe and appropriate.

### Scenario G — Admin account with no remaining login factors

An administrator loses both their security key and password manager, retaining only the ability to message a colleague.

**Analysis:** A colleague relationship is not automatic admin reset authority. Privileged accounts require dedicated recovery plans with multi-party approvals/independent evidence per policy, logging, and post-recovery privilege controls.

### Scenario H — Attacker obtains a copy of the password DB

An adversary steals hashes/salts for thousands of accounts and tests guesses offline. They also trigger bulk reset emails.

**Analysis:** Argon2id/scrypt/bcrypt/PBKDF2 make offline guessing costly; rate limiting blocks online reset spam/floods. The two layers **do not replace each other**, and recovery tokens must never sit in plaintext in the same DB.

### Scenario I — eKYC service temporarily down

The system needs extra identity checks, but the vendor suffers an outage. Support wants to skip that step for all accounts.

**Analysis:** Never fail open on high-risk operations. Use an approved fallback path if one exists; if assurance cannot be met, delay changes and communicate support procedures clearly.

## 16. Design and testing checklist

| Question | Completion criterion |
| --- | --- |
| Are proofing, authentication, and account recovery separated? | Workflows and permissions for each activity are defined independently |
| Is identity-to-account binding proved? | Account authority is never inferred solely from a name/document |
| Is assurance chosen by risk? | Regular and privileged accounts have distinct workflows where needed |
| Are recovery codes/backup factors available? | Reduces dependence on helpdesk, KBA, and SMS |
| Is using KBA as sole proof blocked? | Personal questions never suffice for reset authority alone |
| Is lost email + lost MFA handled? | Escalation flow can conclude sufficient or insufficient evidence |
| Are recent recovery channel changes checked? | Prevents swapping email and resetting immediately without step-up |
| Are recovery tokens protected? | CSPRNG, TTL, purpose, digest/HMAC, no logging, single-use |
| Are atomic transactions used for token consumption? | No replay or two resets succeeding on the same token |
| Are online guessing and reset requests limited? | Source/account/global rate limits, short OTP attempt caps |
| Is enumeration prevented? | Reset request responses do not advertise account existence |
| Are helpdesk permissions and audits enforced? | Staff cannot unilaterally turn off MFA without evidence |
| Are proofing data protected and retention-limited? | ID photos stay out of password DB/logs, with defined retention |
| Are new passwords hashed before storage? | New verifier with fresh random salt and current cost |
| Are sessions/tokens revoked and MFA managed post-recovery? | Never just change password and leave old sessions active |
| Are pseudonymous accounts handled? | Never require unmatchable documents by default |
| Is proofing failure handling defined? | Never fail open; policy-backed support/appeals exist |

### Suggested test suite

```text
01. Valid token, right account/purpose, unexpired -> eligible for reset
02. Expired token                                -> rejected
03. Already used token                           -> rejected
04. Two concurrent requests using one token      -> only one transaction commits
05. Email-verification token used for reset      -> rejected
06. Short OTP tried repeatedly                   -> rate limit and attempt cap apply
07. Nonexistent account in reset request         -> generic public response
08. Recovery email recently changed              -> step-up/risk policy triggers
09. ID evidence lacking account binding          -> recovery authority denied
10. Valid backup passkey/recovery code           -> authenticator replacement policy applies
11. Correct KBA answers but missing proof        -> does not auto-disable MFA
12. Privileged support request                   -> authorization checks and independent approval
13. Proofing/KMS service outage                  -> never skips checks to proceed
14. New password                                 -> new hash and salt before DB commit
15. Old sessions after recovery                  -> revoked per policy
16. Logs/analytics/referrer                      -> free of tokens, passwords, verifiers
17. Expired or unclear identity evidence         -> rejected or escalated appropriately
18. User loses all factors on pseudonymous acct  -> transparent policy-based recovery outcome
```

## 17. Key takeaways

- **Identity proofing, authentication, and account recovery differ.** Proving who someone is does not automatically prove authority over a specific account; binding evidence is required.
- **Recovery is part of the authentication attack surface.** If helpdesk, email resets, or MFA removal are weaker than login, attackers will bypass password hashing and MFA.
- **Never assume documents, KBA, email, or SMS suffice for every account.** Select methods based on risk, bound evidence, and required assurance levels.
- **Prepare recovery in advance:** backup passkeys/security keys, high-entropy recovery codes, verified contact channels, and transparent support processes.
- **Protect recovery tokens** with cryptographic randomness, lifetimes, single-use, account/purpose binding, online limits, and atomic transactions. High-entropy tokens differ from human-chosen passwords.
- **Proofing does not replace password hashing.** Post-recovery, new passwords must be hashed with an appropriate Argon2id/scrypt/bcrypt/PBKDF2 configuration, a fresh salt, and evaluated parameters; never store plaintext.
- **Minimize data and protect sessions after recovery:** limit ID photo/document collection, audit support privileges, revoke risky sessions/tokens, and re-establish MFA per policy.

### References

- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity resolution, evidence validation, identity verification, and identity proofing assurance levels.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator binding, recovery, authentication assurance levels, and account lifecycle.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, lifetimes, single-use, anti-enumeration, and rate limiting.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): handling lost MFA factors, backup/recovery codes, factor changes, and social engineering.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, protecting sensitive operations, and login risk management.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, salts, costs, and post-reset verifier upgrades.
