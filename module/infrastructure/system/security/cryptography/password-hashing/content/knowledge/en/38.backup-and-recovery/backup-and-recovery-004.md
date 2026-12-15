# Restoring into non-production

A development team needs to restore a production database backup to reproduce a login bug. The backup contains `auth.password_credentials` with Argon2id verifiers, salts, work factors, MFA state, reset grants, refresh tokens, and real user account data. Simply restoring the database and opening staging to engineers turns non-production into **a replica containing full production authentication assets**. Anyone with staging read access can grab password verifiers for offline guessing; still-valid tokens can be replayed; and the staging app could send real reset emails or invoke live webhooks.

**Restoring into non-production** is the process of restoring backup data into development, test, QA, or staging with controls ensuring **production credentials and data are never leaked, reactivated, or misused**. Within the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module, this is an essential part of the password storage and verification lifecycle: password verifiers, salts, Argon2id/bcrypt/scrypt/PBKDF2 parameters, MFA, and session state must be handled properly post-restore. The goal is providing enough realistic data to test behavior while enforcing distinct boundaries for permissions, secrets, and network connections.

This lesson, **"Restoring into Non-Production"**, belongs to the **Backup and Recovery** chapter. It covers threat modeling, data classification, restore ordering, sanitization/pseudonymization, handling password hashes and tokens, environment isolation, secret replacement, disabling outbound integrations, post-restore verification, and incident response when production data leaks.

## 1. Why is restoring a production backup into staging high-risk?

A backup is a point-in-time snapshot. It typically retains data that the application modified or revoked afterward:

- Old password verifiers, including algorithm, salt, cost, and derived hash.
- Credential versions, forced-change flags, account status, and security events.
- TOTP seeds, recovery code verifiers, WebAuthn credential metadata, and factor bindings.
- Reset tokens/grants, invitation tokens, refresh tokens, session IDs, or their digests.
- API keys, integration secrets, webhook signing secrets, OAuth refresh tokens, and service credentials.
- Real emails, phone numbers, addresses, PII, and behavioral data.
- Audit trails, login history, IPs, devices, and metadata aiding reconnaissance.

**Password verifiers are not plaintext, yet they remain sensitive data.** Once an attacker holds verifiers and salts, they can guess passwords offline without passing through production rate limiters. Argon2id, scrypt, bcrypt, or PBKDF2 with unique salts and proper work factors increase guessing cost; they do not make verifiers harmless. Restoring backups into staging with broad developer access, browser/IDE extensions, or debug tooling widens the circle of people who can access hashes.

### Post-restore risk paths

| Risk path | Example | Consequence |
| --- | --- | --- |
| **Offline password cracking** | Developer reads credential table or SQL dump | Can test user passwords on private hardware |
| **Session/token replay** | Staging holds unexpired refresh tokens or sessions | Can access live systems if tokens remain valid |
| **MFA secret reuse** | Real TOTP seed restored and visible to QA | Generates valid codes for production accounts |
| **Real password reset emails** | Staging job emails reset links to real customers | Causes confusion, phishing-like messages, or takeover if flows misroute |
| **Real outbound API calls** | Staging calls production payment, SMS, IdP, or webhooks | Creates real transactions, sends real alerts, or alters live data |
| **Privilege reuse** | Production DB roles or cloud secrets copied | Staging can reach production resources |
| **Backup leakage** | Snapshots, dumps, or restore artifacts stored in shared folders | Multiplies copies of sensitive data |
| **Data re-identification** | Masking email while keeping real IDs, timestamps, IPs, and relationships | Real users can still be inferred |
| **Security controls disabled** | Staging clears forced-change/MFA flags for convenience | Test outcomes no longer reflect true security behavior |

**Technical restore success does not mean the environment is safe to open.** Grant access to non-production users only after completing isolation, sanitization, secret replacement, and validation.

## 2. Threat model and protection goals

Before running a restore, map who can reach the backup, target environment, and connected systems:

| Actor | Capability | Required control |
| --- | --- | --- |
| Developer/QA | Read DB, shell, logs, artifacts | Sanitized data, least privilege, access audits |
| CI/CD runner | Download backups, run migrations/seeds | Dedicated workload identity, ephemeral workspace, no long-lived artifacts |
| DBA/SRE | Restore, create roles, configure networking | Approvals, break-glass, independent audits |
| Extensions/debug tooling | Dump objects, emit telemetry | Disable or restrict extensions, redact and limit outbound traffic |
| Staging application | Call mail/SMS/payment/OAuth | Mock/sandbox endpoints, default-deny egress |
| Attacker acquiring backup | Guess passwords offline | Avoid production verifiers in non-prod unless strictly justified |
| Holder of production tokens | Replay sessions/refresh tokens | Never copy tokens; revoke/rotate in production if accidentally restored |

Minimum objectives:

1. **Confidentiality:** prevent non-production users from reading unneeded production data/credentials.
2. **Credential isolation:** staging passwords, MFA, resets, and sessions cannot authenticate against production.
3. **Environment isolation:** networks, IAM, secrets, databases, and external integrations never mix.
4. **Integrity:** sanitized data retains relationships needed for testing without introducing unintended accounts/privileges.
5. **Traceability:** know who requested, who approved, which backup was used, who restored, and which sanitization steps ran.
6. **Repeatability:** workflows can be re-executed and verified without relying on undocumented manual steps.
7. **Recoverability:** if restore/sanitization fails, the target remains locked and intermediate data is cleaned up safely.

## 3. Distinguishing non-production environment tiers

Not all non-production environments need the same level of data:

| Environment | Purpose | Appropriate data |
| --- | --- | --- |
| **Local development** | Coding and debugging | Synthetic data, fixtures; avoid production dumps |
| **CI/unit tests** | Repeatable logic verification | Deterministic synthetic data, non-real test passwords |
| **Integration tests** | Testing DB, KDF, queues, mocked MFA | Synthetic or tightly pseudonymized data |
| **QA/UAT** | Near-real workflow testing | Sanitized datasets, dedicated test accounts and secrets |
| **Staging/pre-production** | Config/deployment validation | Minimized data, isolated tokens/secrets; no default need for production verifiers |
| **Forensic/incident lab** | Special incident investigation | May require verbatim copies in a **restricted** environment, never routine staging |

**Never use the label "staging" to justify accessing production data.** If a team genuinely needs a verbatim copy for investigation, treat it as a restricted sensitive environment with dedicated permissions, networking, logging, retention, and approvals—not shared QA staging.

## 4. Field classification prior to restore

Inventory all tables, columns, object storage, and related services. For password hashing, distinguish:

| Data | Example | Default non-production handling |
| --- | --- | --- |
| **Plaintext password** | Present in corrupt dumps, import files, or fixtures | Never import; purge from artifacts and investigate source |
| **Password verifier** | Argon2id PHC, bcrypt hash, scrypt/PBKDF2 salt + derived key | Replace with test-account verifiers or synthetic credentials; keep only under approved investigative scope |
| **Salt** | Salt inside PHC or separate column | Non-secret, yet tied to verifier; no need to retain when replacing verifier |
| **Work factor metadata** | Argon2id `m,t,p`, bcrypt cost, scrypt `N,r,p`, PBKDF2 iterations | May retain policy/version to test migrations; no need to keep production hashes |
| **Pepper/key ID** | Key version in secret manager | Do not restore secret; use separate non-production key |
| **TOTP seed/recovery code** | MFA secrets and recovery verifiers | Delete/replace with test factors; never retain production seeds |
| **Password reset/invitation token** | Raw token or digest | Invalidate all production grants; issue fresh test tokens |
| **Session/refresh token** | Session digests, refresh token families | Revoke/clear, reset session state |
| **Account/profile PII** | Email, phone, address | Synthesize/tokenize/generalize per test purpose and re-identification risk |
| **Roles/permissions** | Admin, support, tenant owner | Map to non-production roles; never retain production admin grants |
| **Audit/log history** | IP, user agent, actor, request metadata | Minimize, pseudonymize, or strip unneeded fields |
| **Integration credentials** | SMTP, OAuth, payment, webhook | Never restore; replace with sandbox/mock secrets |

**Do not sanitize only the `users` table.** Credentials can live in other schemas, history tables, archive tables, queues, outboxes, JSON columns, cache dumps, or object storage. Inventories must map all relationships and replication paths.

## 5. Safe restore pipeline: isolate first, sanitize before opening

A reference sequence:

```mermaid
flowchart TD
    A[Request restore + approval] --> B[Select backup, verify source and checksum]
    B --> C[Provision isolated non-prod target]
    C --> D[Restore inside restricted network]
    D --> E[Disable application workers / outbound integrations]
    E --> F[Run schema inventory + sanitization]
    F --> G[Replace credentials, sessions, MFA and secrets]
    G --> H[Validate no production access or secrets]
    H --> I[Run functional/security smoke tests]
    I --> J{All checks pass?}
    J -->|No| K[Keep quarantined, investigate or destroy]
    J -->|Yes| L[Grant scoped non-prod access]
    L --> M[Audit, retention and cleanup]
```

**Ordering matters:**

1. Prepare an isolated target with separate networking/IAM **before** loading any data.
2. Restore while applications, schedulers, queue consumers, and outbound workers are **disabled or blocked**.
3. Run sanitization before granting developer/QA access or starting the app.
4. Replace/revoke tokens, sessions, MFA, secrets, and integration credentials.
5. Verify via queries and negative connectivity tests that staging cannot authenticate against production.
6. Open the service only after mandatory checks pass and an audit event is recorded.

If a restore job triggers startup hooks that send emails, emit events, fire webhooks, or drain queues the moment the DB comes online, it can hit production **before the sanitizer runs**. Disable workers via environment config and network policies—never rely on promises like "we'll sanitize right afterward."

## 6. Verifying backups and artifact supply chains

Before restoring, verify:

- The backup comes from an authorized source, matching the exact database/tenant/snapshot/time range.
- Checksums or signatures are verified per procedure, ensuring the artifact wasn't altered.
- Requesters and approvers are documented.
- The backup has clear data classification, retention, and download authorization.
- Download channels and temporary storage are protected and encrypted per policy.
- Artifacts do not reside in public directories, broad shared drives, or shared CI workspaces accessible to unrelated jobs.
- Temporary copies, dump files, WAL/PITR segments, and credential-bearing logs have cleanup plans.

**Checksums verify integrity against a known digest—they do not prove data is sanitized or that the backup source is authorized for non-prod use.** If an attacker controls both the backup and checksum, verification requires an independent trust chain.

### Never commit raw dumps to repositories

Never commit SQL dumps, PHC verifiers, TOTP seeds, reset tokens, or production PII into Git so "everyone can spin up staging." Repositories retain history, clones, forks, CI artifacts, and copies. For reproducible tests, store **sanitizer scripts and synthetic fixtures**, never real credential dumps.

## 7. Isolating the target environment before restore

Non-production requires dedicated boundaries:

| Component | Control |
| --- | --- |
| **Cloud account/project/subscription** | Split by environment; no shared default admin rights |
| **VPC/VNet/subnet** | No direct routing to production databases or internal admin endpoints |
| **IAM/workload identity** | Dedicated roles scoped solely to non-production resources |
| **Database principal** | Dedicated roles; never copy production connection strings |
| **Secret manager/KMS** | Separate namespaces/keys; never mount production secrets |
| **DNS/service discovery** | Non-production domains and endpoints to prevent hitting production |
| **Outbound network** | Deny by default; allow only approved sandbox/mock endpoints |
| **Mail/SMS/push** | Sink mailboxes, fake providers, or sandbox credentials |
| **Payment/identity/webhook** | Mock servers or sandbox tenants |
| **CI/CD** | Environment approvals, ephemeral credentials, no lingering backups |
| **Monitoring/logging** | Separate projects/tenants, redaction, never emit production credentials to telemetry |

### Egress deny-by-default

Changing `SMTP_HOST` inside `.env` is insufficient if code can make direct HTTP calls elsewhere. Enforce network egress policies at firewalls, security groups, service meshes, or proxies allowing only approved sandbox destinations. Even if the staging app is compromised, an attacker must have no route to production DBs, secret managers, payment gateways, or mail providers.

**Do not rely solely on an application flag like `ENV=staging`**: a misconfiguration or overridden environment variable can point the app back to production endpoints. Combine IAM, network, and secret boundaries so config errors fail closed.

## 8. Handling password verifiers after restore

This is specific to the password hashing module.

### Default approach: replace production verifiers with test credentials

In QA/dev/staging, real users generally don't need to sign in with real passwords. A solid workflow:

1. Identify all tables/columns holding password verifiers and verifier history.
2. Replace verifiers on test accounts with hashes generated inside **non-production** using the current Argon2id policy.
3. For accounts not needing login, disable password credentials or mark them non-loginable.
4. Delete/revoke old reset grants, invitation tokens, recovery codes, and sessions.
5. Use dedicated managed test passwords; never reuse production passwords or real secrets.
6. To test bcrypt/scrypt/PBKDF2 migrations, generate synthetic fixtures using official libraries and explicit costs—never copy real user verifiers.

**Do not create one shared verifier across all test accounts using a fixed salt.** Use the password hasher API to generate unique salts per verifier. Unit-test fixtures may be deterministic only when using synthetic passwords/hashes in environments without real accounts, clearly marked test-only.

### When might retaining production verifiers be required?

Only in highly specialized investigative or compatibility labs with specific goals unattainable via synthetic data. In such cases:

- Written approval, named owner, and explicit scope/expiration are mandatory.
- The environment must be a **restricted forensic lab**, not shared staging.
- Separate identities, networks, storage, audit sinks, and reader permissions.
- Encrypt and restrict backup/restore access; prohibit exporting raw verifiers.
- Prohibit password cracking or unauthorized password processing.
- Maintain a destruction plan for copies and secondary backups aligned with retention/incident holds.
- Assess password reuse risks and mandate password changes if verifiers suffer unauthorized access.

**Never retain real verifiers just because "we might need them for testing later."** Specify the exact test case requiring them and why synthetic data/metadata cannot suffice.

## 9. Generating safe test verifiers with Argon2id

Python example using `argon2-cffi`. The library generates a fresh salt per hash:

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


# LAB configuration: benchmark and review before using in production.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Synthetic password for non-production use only.
test_password = "NonProd-Only-Example-Password!"

test_verifier_a = hasher.hash(test_password)
test_verifier_b = hasher.hash(test_password)

# Unique random salts make the two verifiers different.
assert test_verifier_a != test_verifier_b
assert hasher.verify(test_verifier_a, test_password)
assert hasher.verify(test_verifier_b, test_password)

# Never print verifiers or passwords to CI logs.
```

**Never write `test_verifier_a` into audit logs**; non-production credential tables still need ACLs and retention. `memory_cost=65536` is illustrative, not a universal staging standard. Test environments may use lower costs for speed, provided they are clearly labeled and **never confused with production policy**. Performance/security tests require their own approved parameter set.

### Testing legacy algorithms

For migration testing, generate fixtures using the proper adapters:

- bcrypt: `bcrypt.gensalt()` and `bcrypt.hashpw()` with test passwords respecting implementation input limits.
- scrypt: unique CSPRNG salts and `N,r,p` metadata.
- PBKDF2: unique CSPRNG salts, PRF, iterations, and derived key length.
- Argon2id: self-describing PHC strings generated by the library.

Never forge hashes by altering prefixes or editing PHC parameters. Never assume any string shaped like `$argon2id$...` is a valid verifier.

## 10. Sanitization: replace credentials, don't just wipe password hashes

A safe restore handles the **entire authentication lifecycle**, not just password verifiers:

| Component | Action after restore |
| --- | --- |
| Password verifier | Replace with dedicated test verifiers or disable credentials |
| Credential version | Set new non-production versions per schema/policy |
| Password change timestamp | Record test-credential creation time; don't pretend users changed real passwords |
| Forced-change/compromise flags | Keep if testing those flows; resetting flags for fixtures requires explicit policy and test accounts |
| MFA bindings | Delete/replace production bindings; enroll fresh test authenticators |
| TOTP secrets | Replace with non-production-only test secrets |
| Recovery codes | Invalidate; generate fresh test sets if needed |
| Reset/invitation grants | Delete/revoke all restored grants |
| Sessions/refresh tokens | Revoke, delete, or change session namespaces |
| API/OAuth/webhook secrets | Replace with non-production secrets; revoke production secrets if exposure is possible |
| Service accounts/DB roles | Replace with least-privilege non-production principals |
| Audit trails | Retain test-relevant records after pseudonymization/minimization; purge old tokens/hashes |

**Do not wipe only `password_verifier` while leaving reset tokens and refresh tokens intact.** Anyone holding those tokens could still access production even with changed passwords. Conversely, wiping credentials while leaving production MFA seeds or API keys still leaves severe exposure.

### Sanitization order inside a quarantined environment

1. Block app/workers and egress.
2. Provision non-production accounts/service roles; rotate DB passwords/connection secrets.
3. Revoke or delete restored sessions, refresh tokens, and reset/invitation/recovery grants.
4. Replace password verifiers and MFA credentials for test accounts; disable unused accounts.
5. Replace integration secrets, webhook signing keys, OAuth client secrets, and API keys.
6. Pseudonymize PII, audit identifiers, emails/phones, and linked fields.
7. Advance auth epochs/session versions per policy and verify all old tokens fail.
8. Scan for leftover credentials/secrets; only then start the application.

If opaque tokens or JWTs are verified by production, **incrementing `auth_epoch` in a non-production DB does not notify production that tokens were copied**. Never copy tokens in the first place, and if production tokens may have leaked, revoke them in production per incident policy.

## 11. SQL illustration: sanitizing credentials within a transaction

Real schemas vary across applications, so this example illustrates **intent and ordering**, not a drop-in script for every database. Assume tables exist for passwords, MFA, sessions, and reset grants:

```sql
-- Run inside the quarantined non-production DB.
-- Before running, verify exact database/cluster and backup source.
-- Never use a production connection string.

BEGIN;

-- 1. Invalidate restored grants/resets/sessions.
UPDATE auth.password_reset_grants
SET consumed_at = CURRENT_TIMESTAMP,
    revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

UPDATE auth.refresh_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

UPDATE auth.login_sessions
SET revoked_at = CURRENT_TIMESTAMP
WHERE revoked_at IS NULL;

-- 2. Remove production MFA bindings.
-- Do not keep old TOTP secrets for QA "login convenience."
DELETE FROM auth.totp_credentials;
DELETE FROM auth.webauthn_credentials;
DELETE FROM auth.recovery_code_verifiers;

-- 3. Each test account receives its own verifier generated in non-production.
-- test_fixture_credentials are generated from synthetic password fixtures;
-- each hasher.hash() call produces a unique salt per account.
UPDATE auth.password_credentials AS pc
SET password_verifier = fixture.password_verifier,
    input_policy = fixture.input_policy,
    credential_version = pc.credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
FROM test_fixture_credentials AS fixture
WHERE pc.account_id = fixture.account_id;

-- 4. Disable password credentials for accounts not used for login.
UPDATE auth.accounts
SET password_login_disabled = TRUE
WHERE account_id NOT IN (
    SELECT account_id FROM test_fixture_accounts
);

-- Remove production verifiers from non-loginable accounts.
-- If schema requires keeping credential rows, replace using a designed
-- disabled/NULL pattern; never leave production PHCs behind just because an account is disabled.
DELETE FROM auth.password_credentials AS pc
WHERE NOT EXISTS (
    SELECT 1
    FROM test_fixture_accounts AS fixture
    WHERE fixture.account_id = pc.account_id
);

-- Enable password login solely for approved fixture accounts.
UPDATE auth.accounts
SET password_login_disabled = FALSE
WHERE account_id IN (
    SELECT account_id FROM test_fixture_accounts
);

-- 5. Reset session epochs so all fixtures start from a clean state.
UPDATE auth.account_security_state
SET auth_epoch = auth_epoch + 1,
    security_event_version = security_event_version + 1
WHERE account_id IN (
    SELECT account_id FROM auth.accounts
);

COMMIT;
```

**Mandatory checks before adapting this example into a real script:**

- Table/column names, foreign keys, update/delete ordering, and history retention rules must fit the actual schema.
- Do not assume `test_fixture_accounts` exists or can be inferred solely from email patterns; test accounts must be reliably managed.
- Every `fixture.password_verifier` must be a valid verifier generated by a password hashing library; **never share one PHC/salt across all accounts** and never accept client-supplied verifiers.
- Inactive accounts must retain zero production password verifiers in current tables; flipping a disabled flag while leaving old PHCs behind still leaves offline-crackable material.
- If schemas use foreign keys, partitions, or audit triggers, understand cascades and event side effects. You may disable workers, but never casually disable security triggers.
- Large transactions cause locks/bloat; batch carefully if needed while keeping the environment quarantined throughout.
- Never log SQL bind values containing PHCs. Configure/redact query and debug logs beforehand.
- If a transaction fails, do not open the app. Stay quarantined, fix the script, and re-run using an idempotent workflow.
- History/archive tables may also hold old verifiers/tokens; inventory and sanitize them too, not only current-state tables.

### Why not TRUNCATE every auth table?

`TRUNCATE` can break foreign keys, audit trails, identity mappings, and relational fixtures needed for tests. Some tables need records preserved for testing, while specific values must be replaced or disabled rather than wiped. Decide based on **data classification and test requirements**, then execute with row-count verification and auditing. Avoid blanket deletes just to "make sure it's clean."

## 12. Tokens, sessions, and reset grants: intentional invalidation

Some tokens stay valid after restore because their signatures/secrets still match:

| Token/state type | Risk on restore | Non-production handling |
| --- | --- | --- |
| Opaque session token | Real sessions stay alive in DB or session store | Revoke/clear; rotate signing/session secrets; don't copy tokens |
| JWT access token | Offline-verifiable under production signing keys until `exp` | Never restore signing keys; use distinct issuer/audience/keys; reject prod tokens |
| Refresh token | Redeemable for new access tokens | Revoke entire families; rotate client secrets |
| Password reset token | Can reset real account passwords | Mark consumed/revoked; rotate token HMAC/pepper if used |
| Invitation/enrollment token | Can activate real accounts | Revoke and issue fresh test invitations |
| Recovery code | Can bypass an auth factor | Wipe verifiers or generate fresh test codes |
| API key/service token | Can invoke production APIs | Never restore; revoke in prod if exposure is possible |
| Webhook signing secret | Staging can forge signatures trusted by production | Replace secrets and isolate endpoints |

**Deleting session rows in staging DB does not invalidate production tokens** if tokens are signed with production secrets and accepted by production resource servers. The safe path is **never bringing production signing/verification keys into staging**, enforcing distinct keys/issuers/audiences, and blocking staging from reaching production identity services. If production tokens were copied, execute revocation/rotation in production per token design.

### Testing JWT isolation

Post-restore checks should prove:

- Staging trusts only non-production issuers and keys.
- Production rejects staging issuers/keys.
- Staging and production audiences differ and are enforced by resource servers.
- Production private signing keys do not exist on filesystems, env vars, secret mounts, or non-production CI artifacts.
- JWKS/key caches never cross environment boundaries.
- Restored access/refresh tokens fail to establish sessions in either staging or production.

Do not swap `JWT_SECRET` in one config file while overlooking keys in secret managers, Kubernetes secrets, CI variables, backup tables, or other microservices.

## 13. MFA and authenticators after restore

MFA spans multiple data types:

- TOTP shared secrets must remain confidential.
- WebAuthn credential IDs and public key metadata identify authenticators; private keys reside on user authenticators, yet production bindings still shouldn't serve as staging login fixtures.
- Recovery codes are usually stored as verifiers/hashes and act as single-use credentials.
- `mfa_enabled`, `mfa_required`, `factor_set_version`, and trusted-device metadata govern authentication flows.

Defaults:

1. **Never keep production TOTP seeds** in staging.
2. Delete/revoke restored recovery codes and enrollment tokens.
3. Unbind production WebAuthn credentials from test accounts or replace with test credentials registered on non-production origins.
4. Use dedicated MFA sandbox/test authenticators.
5. For MFA migration testing, generate synthetic fixtures and test parsers/state transitions—never copy real seeds.
6. Verify forced-MFA and recovery policies aren't disabled unintentionally.

### TOTP seeds and test codes

Never commit TOTP seeds to shared `.env` files, source code, issue trackers, or audit logs. If unit tests need fixed vector seeds, use **test-only fixtures** unrelated to real accounts inside isolated test suites. Production seeds require proper secret management/encryption; backups holding them remain sensitive assets.

If staging sends TOTP codes via live channels or shares the production IdP, tests could inadvertently trigger real users' factors. Separate issuers, accounts, origins, redirect URIs, and endpoints for non-production.

## 14. Secrets and integrations: replace everything, not just DB passwords

Post-restore, apps pull secrets from many places outside the database:

| Source | Secrets/endpoints to replace |
| --- | --- |
| Environment variables | DB URLs, SMTP, OAuth, JWT signing, API keys |
| Secret manager | KMS key aliases, peppers, service credentials, webhook keys |
| Kubernetes/containers | Secret objects, service accounts, mounted files |
| CI/CD | Environment variables, deploy tokens, artifact credentials |
| Database tables | Integration secrets, OAuth refresh tokens, webhook signing secrets |
| Queues/outboxes | Pending messages capable of firing resets/emails/payments |
| Config repositories | Endpoints, DNS, issuers, redirect URIs, bucket names |
| Monitoring/telemetry | Export targets, error-reporting DSNs, log credentials |
| Backup/restore tooling | Cloud credentials and temporary download links |

**Never copy the production pepper into staging** just to verify real password hashes. To test pepper behavior, create a non-production key and generate new test verifiers under it. Peppers do not replace salts, and you cannot rotate peppers on old verifiers merely by editing metadata without the valid password or a reset flow.

### Disable outbound side effects

At a minimum, lock down:

- Email/SMS/push: sinks or sandboxes; zero deliveries to real users.
- Payment/billing: sandbox credentials with zero routing to production endpoints.
- Webhooks: URL allowlists; never replay production events.
- OAuth/SSO: dedicated client IDs/secrets, redirect URIs, issuers, and tenants.
- Identity proofing/KYC: mock or sandbox accounts.
- Analytics/telemetry: separate projects; zero PII/hash forwarding.
- Queue consumers/schedulers: disabled during restore, re-enabled only after sanitization and verification.

**Do not merely purge queues after starting the app.** Consumers can drain messages before the purge executes; block workers and networks before restoring.

## 15. PII sanitization and controlled pseudonymization

Credentials aren't the only data needing protection. Emails/phones/IDs help attackers attempt password reuse or phishing. Determine the minimum data needed to reproduce bugs:

| Technique | Purpose | Limitation |
| --- | --- | --- |
| **Synthetic data** | Generate fully fake accounts/tenants/orders | May not mirror production data distributions |
| **Tokenization** | Swap identifiers for consistent tokens to preserve joins | Mapping vault remains sensitive; isolate permissions |
| **Pseudonymization** | Replace emails/IDs with consistent fake values | Still re-identifiable via metadata/relationships |
| **Generalization** | Coarsen timestamps/ages/addresses/regions | May reduce test precision |
| **Suppression** | Drop unneeded columns/records | May break foreign keys or test coverage |
| **Masking** | Partially hide displayed values | Raw values remain in DB; inadequate against direct read access |

**UI masking is not data sanitization.** If a column still holds real emails and developers have SQL access, they read raw values. Replace or remove data at the storage layer based on risk, rather than merely rendering `p***@example.com`.

### Preserving data relationships without real identities

For example, replace emails with stable synthetic values:

```text
Production:
    account_id = 9182
    email = customer.real@example.com
    tenant_id = 51

Non-production:
    account_id = 9182 (or mapped test ID)
    email = user-0009182@example.test
    tenant_id = 51 (or synthetic tenant)
```

This is illustrative. Keeping real account IDs, timestamps, IPs, organizations, and linked histories can still identify real people. The `.test` domain is reserved for testing; never use domains that can route to real customer inboxes. For identifiers that must join across tables, use controlled mapping/tokenization and **never bring the mapping secret into staging**.

## 16. Post-restore access control

Never restore production DB roles, grants, or app permissions verbatim and open them broadly to test teams:

1. Create dedicated non-production database principals.
2. Revoke unnecessary superuser/owner rights and any production access paths.
3. Separate read/write roles; deny reporting/helpdesk roles read access to `password_verifier`.
4. Provision task-scoped QA/developer roles; restrict exports and backup downloads.
5. Never reuse production workload identities or service accounts inside staging pods.
6. Audit cloud, KMS, object storage, queue, cache, secret manager, and CI runner permissions.
7. Enable auditing for restore, sanitization, permission changes, and exports.

When testing login flows, only the non-production auth service needs to read test verifiers. QA can hit test endpoints without directly viewing PHCs or TOTP seeds. **Do not use DBA access to debug application login bugs** when redacted error codes and traces suffice.

## 17. Restore ordering for databases and dependent stores

Systems often store credentials in the primary DB, MFA in a separate schema, sessions in Redis, reset grants in another DB, audit files in object storage, and tokens in queues. Restoring sources independently can leave inconsistent state.

A phased plan:

| Order | Source | Action |
| --- | --- | --- |
| 1 | Schema/database | Restore into isolated target with app stopped |
| 2 | Credential tables | Inventory verifiers, versions, input policies, statuses |
| 3 | MFA/recovery | Revoke/replace factors and grants |
| 4 | Session/refresh store | Clear/revoke; switch key namespaces |
| 5 | Queue/outbox/scheduler | Do not replay production events; purge/transform per policy |
| 6 | Object storage | Separate buckets/prefixes and ACLs; sanitize files/exports |
| 7 | Audit/logs | Minimize/pseudonymize; retain integrity if needed for tests |
| 8 | Integrations/config | Replace secrets, issuers, endpoints, and credentials |
| 9 | Identity/roles | Provision least-privilege non-production accounts/roles |
| 10 | Validation | Cross-check zero remaining production access/tokens/secrets |

**Not every table needs restoring from the exact same timestamp.** Restoring the DB to T1 while Redis sits at T0 or current JWT signing keys differ from the backup creates inconsistencies. Define which data is authoritative and let **sanitization reset everything into a clean test state** rather than replaying live production credentials verbatim.

### Do not replay production outboxes

Outboxes may hold `PASSWORD_RESET`, `SEND_EMAIL`, `PAYMENT_CAPTURE`, or `WEBHOOK_DELIVER` events pending at backup time. Upon restore, staging workers could pick them up and fire them.

- Disable consumers before restoring.
- Delete or flag external side-effect events as non-dispatchable in non-production.
- Generate only fresh test events inside non-production namespaces.
- Never place tokens/passwords inside audit/outbox payloads.
- Inspect retry/dead-letter queues and scheduled jobs, not just the primary queue table.

## 18. Sample operational workflow: step-by-step runbook

### Before restore

- [ ] Define target environment, test goals, and minimal data scope.
- [ ] Confirm owner, requester, approver, and ticket.
- [ ] Select a backup with verified source/checksum/signature.
- [ ] Prepare non-production cloud project, VPC, IAM, DB, KMS, and secret manager.
- [ ] Enforce default-deny egress and sandbox endpoints.
- [ ] Disable application workers, schedulers, email/SMS, webhooks, payments, and queue consumers.
- [ ] Prepare versioned sanitizer, test data, and row-count checks.
- [ ] Identify credential, MFA, session, reset, audit, archive, CDC, and secondary backup tables.

### During restore

- [ ] Download backup via approved channel into encrypted temporary storage.
- [ ] Record audit metadata: backup ID, source, requester, approver, target, start time.
- [ ] Restore into non-production DB closed to developers.
- [ ] Verify DB principal and endpoint are non-production.
- [ ] Run schema inventory and sanitizer inside controlled transactions/batches.
- [ ] Replace test-account verifiers with hashes freshly generated in non-production.
- [ ] Revoke sessions, refresh, reset, invitation, and recovery grants.
- [ ] Replace MFA bindings and integration credentials.
- [ ] Pseudonymize PII, roles, and tenants per test scope.
- [ ] Clear/transform outboxes, queues, retries, and scheduled side effects.

### After restore

- [ ] Scan for leftover credentials/secrets using schema-aware checks and secret scanners.
- [ ] Confirm staging cannot reach production DB/IdP/KMS/mail/payment/webhooks.
- [ ] Verify production tokens fail in staging; staging tokens fail in production.
- [ ] Test synthetic account logins, wrong passwords, MFA, resets, and forced changes.
- [ ] Confirm password verifiers are readable only by the non-production auth service.
- [ ] Confirm audits/logs exclude plaintext, PHCs, peppers, TOTP seeds, or tokens.
- [ ] Run functional/security smoke tests and archive results.
- [ ] Approve scoped, time-bound QA/developer access.
- [ ] Delete temporary artifacts per retention unless under legal/incident hold.

## 19. Post-restore verification: positive and negative tests

Checking only "staging login works" is insufficient. Include both:

**Positive tests:**

- Test accounts sign in using test passwords and test verifiers.
- Test MFA works under non-production origins/issuers.
- Password changes/resets create new verifiers, unique salts, and correct credential versions.
- Lazy rehashing under non-production policy never overwrites concurrent password changes.
- Audits record expected event metadata without storing secrets.
- Tenant/role/fixture relationships needed for tests remain intact.

**Negative tests:**

- Zero restored production sessions/refresh/reset tokens are accepted.
- Zero production signing keys, peppers, TOTP seeds, or API keys exist in env vars, filesystems, or secret mounts.
- Staging cannot connect to production DBs, identity providers, mail, payment, SMS, or webhooks.
- Developers/reporting/helpdesk cannot read password verifiers unless holding dedicated auth roles.
- Queues do not replay production events.
- Zero raw production emails/phones/IPs/hashes remain in tables/exports slated for sanitization.
- Temporary backups/dumps are not left in broad-access locations.

### Sample SQL verification queries

Table and column names below are illustrative; adapt to your schema:

```sql
-- Count remaining password credentials grouped by policy.
SELECT input_policy, COUNT(*)
FROM auth.password_credentials
GROUP BY input_policy;

-- Do not output verifier values. Only count records lacking
-- the non-production test marker convention.
SELECT COUNT(*) AS unexpected_credentials
FROM auth.password_credentials pc
JOIN auth.accounts a USING (account_id)
WHERE a.environment_tag <> 'NONPROD_TEST';

-- Grants/sessions still active post-sanitization.
SELECT
  (SELECT COUNT(*) FROM auth.password_reset_grants
   WHERE revoked_at IS NULL AND consumed_at IS NULL) AS active_reset_grants,
  (SELECT COUNT(*) FROM auth.refresh_sessions
   WHERE revoked_at IS NULL) AS active_refresh_sessions;

-- Never SELECT PHCs, TOTP seeds, or tokens to terminals/logs.
```

**Never post query results containing emails, account IDs, or PHCs into broad chat/log channels.** Queries should return aggregate counts/metadata only. An `environment_tag` check is only meaningful if tags are reliably managed; it never replaces data inventories or PII checks.

### Secret scanning does not replace schema-aware validation

Secret scanners catch strings shaped like API keys or tokens, yet may miss Argon2id PHCs, encrypted TOTP seeds, opaque session digests, or insufficiently pseudonymized records. Combine:

- Schema/query inventories over auth columns and history tables.
- Scanners across filesystems, env vars, configs, dumps, logs, and CI artifacts.
- IAM/network checks proving zero routes to production.
- Test tokens/keys in isolated environments verifying issuer/audience separation.
- Reviewing pseudonymized samples with data owners/privacy reviewers when appropriate.

## 20. Investigative restores: when is verbatim data required?

Incident investigations occasionally require restoring a verbatim snapshot to inspect tampered verifiers, unauthorized reset grants, or modified account state. That is distinct from staging.

A forensic lab should enforce:

- Incident commander / data owner approval and defined investigation scope.
- Read-only snapshots or working copies with checksums and chain-of-custody.
- Dedicated accounts/roles, time-bound access, and audits on all reads/exports.
- Isolated network, zero production egress, and no running apps/workers.
- Need-to-know secret access; never automatically mount production peppers/keys into arbitrary tools.
- Separate, integrity-protected log sinks.
- Closure procedure: preserve evidence under legal hold, purge working copies and temp replicas once authorized.

**Never sanitize original evidence if doing so destroys forensic proof.** Work from verified copies while preserving originals under chain-of-custody; confine verbatim data to restricted labs, never shared QA/staging.

## 21. Discovering that production verifiers were restored or leaked

Response depends on what crossed the boundary:

1. **Quarantine the non-production environment** and block all access/downloads/exports.
2. Identify involved backups, snapshots, dumps, CI artifacts, local copies, and every human/service reader.
3. Check whether password verifiers, plaintext passwords, peppers, TOTP seeds, reset/refresh tokens, or signing keys were present.
4. If only verifiers leaked: evaluate algorithms/costs, password policies, account privileges, password reuse, and exposure scope; execute a risk-based plan.
5. If plaintext passwords or password-equivalent secrets leaked: treat as credential compromise, mandate secret changes per policy, and revoke related sessions/factors.
6. If TOTP seeds, reset tokens, refresh tokens, or signing keys leaked: revoke/rotate per each mechanism; replacing password verifiers alone is insufficient.
7. If peppers leaked alongside the database: execute key-compromise response per secret rotation/recovery plans, determining verification/migration paths.
8. Preserve audit/control-plane evidence and check backups/CDC/replicas and copy paths.
9. Notify security/data owners/privacy/legal per procedure; do not unilaterally judge legal notification duties without formal assessment.
10. Post-containment, rebuild non-production from a clean pipeline and verify with negative tests.

**Rehashing the same password does not remediate exposed plaintext.** If an attacker knows the password, raising Argon2id memory from 19 MiB to 64 MiB only makes a new verifier costlier to guess; it does not make the exposed password secret again. Users need new passwords alongside appropriate session/MFA/token actions.

## 22. Observability, auditing, and restore retention

Restores and sanitizations are privileged actions requiring auditing:

| Event | Metadata to record | Do not record |
| --- | --- | --- |
| Backup requested/approved | Request ID, actor, backup ref, purpose, approver | Credential data |
| Backup downloaded | Workload identity, source/target, bytes, timestamp | Signed URL tokens, secrets |
| Restore started/completed | Target environment, DB instance ref, backup ID, result | SQL dumps, PHCs |
| Sanitization run | Script/version, row counts, result metadata checksum | Raw before/after records |
| Credential replacement | Counts, algorithm/policy ID, status | Passwords, verifiers, salt+hash |
| Token/session revocation | Counts, token family/type, epoch/version | Raw tokens |
| Secret rotation | Secret identifier/version, actor, outcome | Secret values |
| Egress/network check | Policy version, allowed destinations, test result | Credentials |
| Access granted | Actor, role, scope, expiry, approver | Unnecessary PII |
| Temporary artifact deleted | Artifact reference, deletion outcome, timestamp | Artifact contents |

Restore logs must live outside the restored DB or ship to a sink with separate permissions. Anyone with rights to modify the staging DB must never have rights to delete audits proving who downloaded the backup or ran the sanitizer.

Retention must follow data policies and regulatory obligations. Dumps/working copies warrant short TTLs; forensic evidence may carry legal holds. **Never apply a single blanket TTL across all artifact types** and never delete evidence placed under preservation hold.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Isolating networks only after restore | App can hit production immediately on boot | Build boundaries before restoring |
| Changing only DB connection strings | Other secrets/endpoints still target production | Enforce IAM, egress, KMS, DNS, and secret boundaries |
| Wiping only password hashes | Production tokens/MFA/sessions remain | Sanitize the entire auth lifecycle |
| Keeping real verifiers for QA convenience | Expands hash readers, offline cracking risk | Use synthetic/test credentials |
| Copying production peppers to staging | Widens secret footprint and compromise impact | Use dedicated non-production keys |
| Masking emails only in UI | Raw PII stays in DB | Replace/suppress data at storage layer |
| Starting queue consumers immediately post-restore | Replays real resets/payments/webhooks | Disable workers pre-restore, transform outbox |
| Keeping production JWT signing keys | Production tokens accepted/forgeable in staging | Separate keys/issuers/audiences |
| Deleting DB sessions while keeping other refresh tokens | Tokens still mint new sessions | Revoke token families and associated secrets |
| Keeping production TOTP seeds | Real OTPs can be generated for live accounts | Replace factors with dedicated test secrets |
| Hashing all test accounts with one salt | Breaks salt uniqueness and reveals equal passwords | Let hasher generate unique salts |
| Editing PHC prefixes to craft fixtures | Invalid verifiers, misleading tests, login bugs | Generate fixtures via official APIs |
| Stripping forced-change/MFA for easy testing | Tests miss real security states | Dedicated fixture policies keeping coverage |
| Sharing DBA privileges with QA | Developers can read/export credentials | Least privilege and auditing |
| Scanning only the `users` table | Misses archives, history, queues, JSON, caches | Inventory full data lineage |
| Deleting outbox without stopping consumers | Events fire before deletion completes | Block workers/egress before restoring |
| Ignoring backups/CI artifacts | Dumps linger in permissive storage | Enforce cleanup and controlled retention |
| Assuming valid checksum means safe data | Intact artifact still holds real credentials | Integrity check + classification + sanitization |
| Rehashing a leaked password and closing the incident | Attacker still knows old secret | Change actual passwords, revoke sessions/tokens |
| Restoring forensic snapshots into shared staging | Evidence becomes broadly accessible | Restricted forensic lab |
| Skipping cleanup after failed restores | Dumps/WAL/temp artifacts linger | Clean up all copies and verify deletion |

## 24. Real-world scenarios

### Scenario A — Staging accepts production passwords

QA discovers they can log into staging using real customer passwords after a restore.

**Analysis:** production verifiers were retained and the staging app is verifying against them. Quarantine staging, replace verifiers with test accounts, revoke related sessions/grants/MFA, and audit who had DB read access. If verifiers were accessed, evaluate offline cracking exposure; do not merely tweak configs.

### Scenario B — Staging emails reset links to customers

After restore, a scheduler runs pending jobs and sends thousands of reset links.

**Analysis:** workers/outbound paths weren't blocked prior to restore. Stop jobs, identify issued tokens, revoke grants/sessions if needed, inspect mail provider logs, and rebuild with default-deny egress plus a sink mailbox.

### Scenario C — Production JWT accepted by staging

A developer uses a production access token to call staging APIs because both environments share signing secrets and issuers.

**Analysis:** token boundaries aren't isolated. Enforce separate issuers/audiences/keys, never restore private signing keys, verify resource servers and JWKS caches, and test both directions (staging <-> production).

### Scenario D — Production hashes copied into CI artifacts

A pipeline creates a dump for integration tests and uploads an unlimited-retention artifact downloadable by many contributors.

**Analysis:** CI artifacts became a verifier store. Revoke access and delete copies per incident/retention policy, investigate download logs, switch pipelines to synthetic data or pre-upload sanitization, and lock down artifact access.

### Scenario E — Password wiped, TOTP seed left behind

A script clears `password_verifier` yet leaves `totp_credentials` untouched.

**Analysis:** staging still holds production factors usable for testing/takeover if endpoints still connect to live IdPs. Replace/remove MFA bindings, recovery codes, and tokens; never sanitize passwords alone.

### Scenario F — Backup contains unredeemed reset grants

A snapshot predates reset token expiration. Staging restores and processes the grants.

**Analysis:** grants might validate if miswired to shared identities/secrets. Revoke all restored tokens/grants, issue fresh test tokens under non-production keys, and verify production tokens fail.

### Scenario G — Masked data remains re-identifiable

Emails are rewritten to `user-123@example.test`, while real account IDs, IPs, timestamps, tenants, and transaction histories remain verbatim.

**Analysis:** pseudonymization did not eliminate re-identification. Evaluate linked fields, minimize or replace tenant/account IDs unless required by tests, restrict access, and review with data owners.

### Scenario H — Forensic backup restored for QA

The incident team needs verbatim data to inspect a tampered verifier, so the file is copied into shared staging.

**Analysis:** mixes forensic evidence with a multi-user environment. Keep original evidence untouched in a restricted lab, create working copies under chain-of-custody, disable apps/outbound traffic, and grant time-bound investigative access only.

### Scenario I — Production pepper mounted from secret manager

The staging DB is sanitized, yet pods reference a shared secret name and read the production pepper.

**Analysis:** clean DB data isn't enough if secret boundaries overlap. Separate secret namespaces, workload identities, and KMS policies, verify effective permissions, and rotate the production pepper if exposure is evidenced.

### Scenario J — Queue replay triggers real payments

Staging workers consume pending outbox events from a backup and call the production payment gateway.

**Analysis:** disable consumers and egress before restoring, transform/drop external side-effect events, and use sandbox payment credentials exclusively. Check retry, dead-letter, and scheduled queues too.

### Scenario K — Test password rehashed with a fixed salt

A script generates a single PHC string for every test account to speed up seeding.

**Analysis:** fails to model unique salt lifecycles and produces identical verifiers. Use the password hasher to generate unique salts; if unit tests need deterministic fixtures, confine them to harnesses with zero real accounts and document their purpose.

### Scenario L — Failed restore rolled back, artifacts remain

A restore job fails and drops the target DB, yet dumps, WAL segments, temp files, and CI artifacts persist.

**Analysis:** cleanup must cover every copy and log. Track artifact inventories, deletion statuses, retention/legal holds, and download permissions; dropping a DB does not erase all extracted data.

## 25. Post-restore verification suite

The following checks use synthetic accounts and isolated environments:

```text
01. Backup source, checksum, and approval validated prior to restore.
02. Target DB, cloud project, VPC, and IAM are strictly non-production.
03. App workers, schedulers, and queue consumers disabled pre-restore.
04. Egress to production DB/IdP/mail/payment/webhooks blocked.
05. Zero production DB credentials in environment variables or secret mounts.
06. Production KMS, peppers, and signing keys unreachable from staging.
07. Zero production verifiers remaining in current credential tables per policy.
08. Zero production verifiers remaining in archive, history, JSON, or cache dumps.
09. Test accounts have fresh Argon2id verifiers with unique salts and verify cleanly.
10. Two test accounts sharing a password have distinct verifiers due to unique salts.
11. Unused accounts have password login disabled.
12. bcrypt/scrypt/PBKDF2 fixtures created via official APIs, without edited prefixes.
13. Test passwords never logged in app logs, traces, or CI artifacts.
14. Restored reset and invitation grants marked revoked/consumed.
15. Restored sessions and refresh tokens cannot establish new sessions.
16. Production JWTs rejected by staging issuer/audience/key policies.
17. Staging JWTs rejected by production.
18. Production TOTP seeds removed; test MFA uses dedicated secrets.
19. Production WebAuthn bindings cannot sign into staging test accounts.
20. Production recovery codes rejected in staging.
21. Forced-change and MFA-required flags preserved or reset per fixture policy.
22. Production admin roles/privileges not copied onto QA accounts.
23. DB reporting/helpdesk roles cannot read password verifiers.
24. Restore/sanitization audit captures actor, approval, backup ID, and outcome.
25. Audit events exclude passwords, PHCs, peppers, TOTP seeds, or tokens.
26. Production outbox events not replayed.
27. Retry, dead-letter, and scheduled events produce zero external side effects.
28. Email/SMS routed exclusively to sinks/sandboxes.
29. Payment/identity/webhooks point solely to sandbox/mock endpoints.
30. PII/email/phone/IP fields sanitized per data scope.
31. Pseudonymization mapping secrets excluded from staging.
32. Backups, dumps, WALs, and temp artifacts have ACLs and cleanup policies.
33. Failed restore jobs leave the target quarantined.
34. Re-running sanitizer creates no duplicate/corrupt accounts or credentials (idempotency).
35. Post-sanitization credential versions/auth epochs match test baseline.
36. Password reset test generates fresh salt and revokes old test sessions.
37. Lazy rehash test never overwrites concurrent password changes.
38. KDF costs/preflights fit non-production resource budgets.
39. CI artifacts contain zero raw dumps or production verifiers.
40. Negative network tests prove staging cannot reach production.
41. Developers/QA hold only approved roles and scopes.
42. Forensic evidence (if any) isolated, read-only/restricted, and fully audited.
43. Secret scanning and schema inventories find zero unapproved production credentials.
44. Non-production monitoring/audit sinks forward no sensitive data to production projects.
45. Sign-off and environment release authorization recorded.
```

## 26. Sanitizers must be repeatable and fail closed

Restore pipelines frequently hit timeouts, worker restarts, DB failovers, or secret-replacement errors. If a sanitizer is an unstateful one-shot script, operators cannot tell which steps finished, which broke mid-flight, or whether the app opened before cleaning completed.

Model restores as a state machine:

```text
REQUESTED
  -> APPROVED
  -> TARGET_ISOLATED
  -> RESTORED_QUARANTINED
  -> SANITIZING
  -> SANITIZED
  -> VALIDATING
  -> VALIDATED
  -> RELEASED

On any mandatory failure:
  -> QUARANTINED_FAILED
  -> INVESTIGATION / RETRY / DESTROY
```

**Only the `RELEASED` state permits developer/QA application access.** Never infer readiness just because the database is online or deployment health checks return HTTP 200.

### Idempotency principles

- Every restore carries a unique **restore run ID** and backup reference.
- Sanitizers track version, checksum/script revision, and step inventory.
- Each step logs state, row counts, and outcomes to the control-plane audit without logging raw records.
- Test-verifier replacement uses per-account fixture mappings; re-running the same run must not create duplicate accounts or alter out-of-scope credentials.
- Session/grant revocation must be repeatable without reactivating tokens.
- Secret rotations track versions and confirmation status without logging secret values.
- Outbox/queue transformations use event IDs/deduplication so production side effects never fire.
- If any step's outcome is uncertain, **stay quarantined and inspect state** rather than assuming success or failure.

### Restore orchestration pseudocode

```python
def run_nonprod_restore(run, services):
    # Pseudocode: all APIs represent separately implemented interfaces.
    # Never include backup bytes, passwords, or secrets in audit events.
    if not services.approvals.is_valid(run.approval_id, run.target):
        raise PermissionError("restore approval invalid")

    services.target.ensure_isolated(run.target)
    services.target.block_all_unapproved_egress(run.target)
    services.workers.disable_all(run.target)
    services.state.transition(run.id, "TARGET_ISOLATED")

    services.backup.verify_source_and_integrity(run.backup_ref)
    services.backup.restore_to_quarantined_target(
        run.backup_ref, run.target
    )
    services.state.transition(run.id, "RESTORED_QUARANTINED")

    # Sanitizer must be idempotent per run ID and scope.
    services.state.transition(run.id, "SANITIZING")
    services.sanitizer.apply_versioned_plan(
        run_id=run.id,
        target=run.target,
        plan_version=run.sanitizer_version,
    )
    services.state.transition(run.id, "SANITIZED")

    services.state.transition(run.id, "VALIDATING")
    report = services.validator.run_all_required_checks(run.target)
    if not report.all_required_checks_pass:
        services.state.transition(run.id, "QUARANTINED_FAILED")
        raise RuntimeError("non-production restore validation failed")

    services.state.transition(run.id, "VALIDATED")
    # Release only after approval/validation and audit acknowledgment.
    services.audit.require_release_event(run.id, run.target)
    services.access.grant_scoped_access(run.target, run.approved_roles)
    services.state.transition(run.id, "RELEASED")
```

This pseudocode is not an executable restore library. Production implementations require transactions, per-run locking, bounded retries, timeouts, audit sinks, service-specific authorization, and partial-failure handling. **Never allow arbitrary jobs to invoke `grant_scoped_access`**; release must be gated by independent approvals and validators.

### If sanitization fails mid-run

1. Keep the target network-isolated and workers disabled.
2. Record run ID, last completed step, error code, and aggregate record counts.
3. Never log exceptions or request bodies containing PHCs, PII, tokens, or secrets.
4. Check transaction status and whether any external side effects occurred.
5. If retryable, re-run idempotent steps; if uncertain, destroy the target and rebuild from the verified backup.
6. Keep access locked until every negative test passes.

**Idempotency does not mean "every SQL statement is safe to re-run."** Email dispatches, payments, or reset-token generation may not be idempotent without event IDs/dedup. Hence, the best safeguard is **never starting consumers or outbound paths until sanitization completes**.

## 27. Key takeaways

- **Restoring production backups into non-production is a sensitive data operation**, not just a DB command. Backups retain password verifiers, MFA, reset/session tokens, pepper references, PII, and pending side effects.
- **Isolate first, restore second, sanitize before opening.** Networks, IAM, secret managers, DB principals, workers, queues, and mail/payment/webhooks must be segregated before loading data.
- **Password verifiers remain sensitive despite not being plaintext.** Never keep production hashes in staging by default; use synthetic/test credentials with unique salts per verifier.
- **Cover the entire authentication lifecycle:** passwords, MFA, recovery, resets, sessions, refresh tokens, JWT signing, auth epochs, API keys, and service credentials.
- **Do not rely solely on UI masking or dropping one column.** Sanitization must span schemas, history, archives, JSON, Redis, queues, CDC, backups, logs, and artifacts.
- **Replace secrets and endpoints; keep production keys out of staging.** Default-deny egress and IAM/network boundaries catch misconfigurations.
- **Outboxes/queues can replay side effects.** Disable consumers before restoring, transform events, and re-enable only after verification.
- **Generate test verifiers via password hashing APIs**, never by editing prefixes/costs or fixing salts. Argon2id/scrypt/bcrypt/PBKDF2 fixtures require matching adapters and metadata.
- **Forensic restores are distinct from staging.** When verbatim copies are justified, enforce restricted labs, approvals, chain-of-custody, auditing, and dedicated retention.
- **If production verifiers or passwords/tokens leak, respond according to compromise type.** Rehashing an exposed password does not make it secret again; change passwords, revoke sessions, rotate factors/keys, and trace backups/CDC.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): verifier storage, salts, peppers, Argon2id/scrypt/bcrypt/PBKDF2, and work factors.
- [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html): access control, database hardening, connections, and backups.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycles, rotation, and permissions.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, invalidation, and token/cookie protection.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, single-use semantics, recovery, and session invalidation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding secret logging, log protection, and audit trails.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning, backup, recovery, and recovery testing.
- [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final): sanitization and handling media containing sensitive data.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifiers, authenticators, and authentication lifecycles.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id and memory/time/parallelism parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt and memory-hard parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salts, and iterations.
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): backup/restore approaches and database recovery considerations.
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical dumps and restore options.
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): archive recovery and operation ordering.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): Unicode normalization for maintaining consistent input policies in fixtures.
