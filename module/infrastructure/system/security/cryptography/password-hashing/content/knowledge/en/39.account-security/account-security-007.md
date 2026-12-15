# Service account: securing machine account identities and credentials

## 1. What is a service account?

A **service account** is an identity assigned to an application, background process, workload, agent, job, or infrastructure component so it can authenticate with another system and perform its designated tasks. Unlike human user accounts, service accounts are typically used **automatically, without a person typing a password on every run**.

Examples:

- A backend calling a payment service;
- A worker consuming messages from a queue and writing results to a database;
- A cron job generating reports and saving them to object storage;
- A Kubernetes workload calling internal APIs;
- A CI/CD runner deploying an application;
- A monitoring agent shipping metrics to a monitoring system.

The **“Service account”** lesson belongs to the **Account security** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module explains how to store and verify passwords securely against **offline guessing**, distinguish password hashing from general-purpose encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply salts, tune computational costs, upgrade hashes, and protect login flows.

In this context, service accounts are an important case of the **credential lifecycle**: the system must know which identity is connecting, which credential is used, how that credential is verified, who owns it, what permissions it holds, and when it must be revoked.

> **Principle:** Each workload has its own identity, least privilege, and credentials with an explicit lifecycle. Prefer workload identities/federation and short-lived credentials; when static secrets are unavoidable, generate high-entropy random secrets, store and distribute them through a secret manager, restrict scope, and rotate under control.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **human accounts**, **service accounts**, **service principals**, **workload identities**, and **API clients**.
2. Choose among workload identity/federation, OAuth client credentials, mTLS, API keys, and passwords based on the deployment environment.
3. Distinguish password KDFs meant for human passwords from storing **high-entropy random tokens**.
4. Generate and verify API keys securely; never store plaintext tokens and compare digests properly.
5. Design credential schemas, secret storage, access controls, and audits for service identities.
6. Manage provisioning, rotation, overlap, revocation, expiration, and decommissioning.
7. Protect credentials in CI/CD, containers, Kubernetes, logs, traces, and message queues.
8. Defend against credential stuffing, secret leakage, privilege escalation, replay, and lateral movement.
9. Build tests, monitoring, and incident runbooks when a service account is exposed.

## 2. Distinguishing human user accounts and service accounts

| Characteristic | Human account | Service account |
| --- | --- | --- |
| Principal | A person | An application, workload, job, or machine component |
| Sign-in method | Interactive user | Automated via protocol/API |
| Typical credentials | Password, passkey, MFA authenticator | Workload identity, certificate, OAuth client credential, API token, private key |
| Session duration | Per working session | Per job, workload, or machine policy |
| Lifecycle | Joiner/mover/leaver | Provision/deploy/rotate/revoke/decommission |
| Permissions | By human role | Strictly tasks and resources required |
| Recovery | Self-service/account recovery | Re-provision, rotate, or re-issue identity via owner |
| Monitoring | Logins, MFA, user behavior | Workload, issuer, audience, source, scope, and machine behavior |

Never create one shared user account named `admin` and embed its password into multiple services as a service account. When multiple workloads share one credential, logs cannot pinpoint which workload acted, revoking one breaks all, and a secret leak in one place expands across systems.

### 2.1. A service account is not a shared password

A service account needs:

- **Unique identity:** e.g., `orders-worker-prod`, never shared with `billing-api-prod`.
- **Clear owner:** responsible team, contact channel, application, and purpose.
- **Separated environments:** dev, staging, and production have distinct identities/credentials.
- **Specific permissions:** only required resources and operations.
- **Dedicated credentials:** never copy the same secret across environments or unrelated workloads.
- **Lifecycle:** creation date, expiration, last use, rotation/revocation state.

### 2.2. Service accounts, service principals, and workload identities

Platforms use different terminology:

- **Service account:** machine identity in an application, OS, cloud, or Kubernetes.
- **Service principal/client:** representation of an app within an identity/OAuth system.
- **Workload identity:** identity issued to a running workload, typically proven with platform-issued tokens/certificates.
- **Machine identity:** broad term for identities of machines, services, devices, or workloads.

The label matters less than the questions: **who issues the identity, who proves it, where can the credential be stolen, and which claims does the server rely on to authorize?**

## 3. Choosing an authentication method for workloads

Not every service account should have a password. Modern workloads have methods that avoid storing long-lived secrets in applications.

| Method | How it works | Fits when | What to control |
| --- | --- | --- | --- |
| **Workload identity/federation** | Platform issues short-lived identity/token based on runtime/workload | Cloud, Kubernetes, CI/CD supporting federation | Issuer, subject, audience, trust policy, TTL, and token audience |
| **OAuth 2.0 client credentials** | Client uses credentials to request scoped access tokens | Service-to-service APIs | Client authentication, scope, audience, expiry, and rotation |
| **mTLS** | Both sides verify certificates during TLS handshake | Internal infra, service mesh, systems needing mutual auth | Private keys, CA, certificate expiry, SAN/identity mapping |
| **API key/bearer token** | Client sends secret token in header | Simple integrations or APIs lacking federation | Entropy, storage, scope, expiry, TLS, rate limits, and revocation |
| **Service password** | Workload sends username/password to auth endpoint | Legacy systems or protocols requiring passwords | Random password, KDF if low entropy, secret manager, rotation |
| **Asymmetric client assertion** | Workload signs assertion with private key; server verifies public key | OAuth clients or systems supporting signed auth | Private key storage, algorithm allowlist, audience, expiry, key rotation |

### 3.1. Prefer short-lived credentials when the platform supports them

If a workload can obtain short-lived tokens from a cloud metadata service, Kubernetes projected service account tokens, SPIFFE/SPIRE, or CI/CD federation, consider these before creating a multi-year API key.

Benefits:

- Secrets do not linger in source code or configs;
- Tokens are short-lived, audience-restricted, and scoped;
- Credentials can be issued to the exact running workload identity;
- Revoking or updating trust policies limits blast radius;
- Operators do not manually copy secrets to many places.

**Short-lived tokens are not automatically safe.** If an attacker compromises the running workload, they can fetch tokens or call APIs with the workload's rights. Protect the runtime, bound TTL/scopes, check audiences, and monitor behavior.

### 3.2. When are static secrets still needed?

A third-party service may only support API keys; a legacy system may only accept passwords; an on-prem setup may lack federation. In those cases:

1. Generate secrets via CSPRNG with high entropy;
2. Bind each secret to one specific identity and scope;
3. Store secrets only in a secret manager or approved credential vault;
4. If the server verifies bearer tokens, store a verifier digest/HMAC instead of plaintext;
5. Maintain expirations, rotation, revocation, and owners;
6. Never write secrets to repos, images, logs, tickets, or docs.

## 4. How do service account passwords differ from API tokens?

Both secrets may look like strings, yet their threat models and storage differ.

### 4.1. Human-chosen passwords

Human-chosen passwords have **significantly lower entropy** than long random strings. If the DB is stolen, attackers can run dictionary attacks and mangling rules. Thus, a dedicated password KDF is required:

- Prefer **Argon2id** where supported by libraries and environments;
- **scrypt** is a suitable memory-hard option when approved;
- **bcrypt** works for legacy compatibility, noting the 72-byte input cap and library behavior;
- **PBKDF2** may be needed for specific compatibility/compliance requirements, with PRF and iterations per policy.

Each verifier has its own random salt, cost parameters stored alongside the record/encoded format, and benchmarks on real infrastructure.

### 4.2. Random API tokens or client secrets

API tokens should be generated from a **cryptographic random source** with high entropy—e.g., 32 random bytes. For properly generated 256-bit tokens, brute-forcing the token space is unlike attacking human passwords. Servers can typically store a **SHA-256 digest** or **HMAC-SHA-256** of the secret token instead of Argon2id/bcrypt.

Reasons:

- High-entropy random tokens do not need slow KDFs to compensate for human password habits;
- Every API request may validate the token; a memory-hard KDF on every API call wastes CPU/RAM and creates DoS risk;
- Digest/HMAC still allows matching tokens without storing plaintext on the server;
- HMAC adds protection if the DB is read while the HMAC key resides in a separate KMS/secret manager.

**Never apply this rule to human-chosen passwords.** If a secret can be guessed, is short, or is reused, treat it as a password and use a password KDF per policy.

### 4.3. Storage selection table

| Credential | Entropy source | Usually suitable verifier storage | Why |
| --- | --- | --- | --- |
| Human password | User-chosen | Argon2id/scrypt/bcrypt/PBKDF2 per policy | Needs offline guessing resistance |
| Legacy human-set service password | Often low/uncertain | Password KDF like human credentials | Must not assume randomness |
| Random 256-bit API key | CSPRNG | SHA-256 digest or HMAC-SHA-256 | High entropy; fast verification |
| Random OAuth client secret | CSPRNG from authorization server | Hash/HMAC verifier per server design | No need for plaintext if server only verifies |
| mTLS/signing private key | Asymmetric key pair | Do not store private keys like password hashes; keep in HSM/secret manager | Key is needed to sign/handshake, not compare |
| Short-lived workload token | Trusted issuer | Verify signature/issuer/audience/expiry per protocol | Token has claims and signature, not a password verifier |

## 5. Generating high-entropy API tokens

An API key should have a **public identifier/prefix** and a **random secret** portion:

```text
key-id.secret-value
```

Illustrative structure, not a real credential:

```text
svc_live_<public-prefix>.<high-entropy-secret>
```

- The prefix helps look up the right record without scanning the entire table;
- The secret is the bearer credential requiring protection;
- The prefix must never be treated as secret or authentication proof;
- Each key binds to one service principal, scope, environment, and expiration;
- Never embed emails/passwords or guessable data inside the secret.

### 5.1. Python example creating a token and digest

```python
import hashlib
import secrets


def issue_api_secret() -> tuple[str, bytes]:
    # 32 bytes from CSPRNG = 256 bits of entropy before encoding.
    secret = secrets.token_urlsafe(32)
    verifier = hashlib.sha256(secret.encode("ascii")).digest()
    return secret, verifier


secret_once, verifier_digest = issue_api_secret()

# Store verifier_digest in the credential store.
# Return secret_once to the provisioning flow exactly once.
# Never log or write the plaintext secret to the DB.
```

This illustrates **high-entropy random tokens**. It is not how to store human-chosen passwords. In real applications, tokens also need prefixes/key IDs, scopes, owners, expirations, statuses, and audits; secrets should only be displayed/transferred to a secret manager once over a secure channel.

### 5.2. Verifying tokens with digests

```python
import hashlib
import hmac


def verify_api_secret(candidate: str, stored_digest: bytes) -> bool:
    candidate_digest = hashlib.sha256(candidate.encode("ascii")).digest()
    return hmac.compare_digest(candidate_digest, stored_digest)
```

`hmac.compare_digest` compares digests in a way that reduces timing leaks compared to regular string equality. The system still needs handling for malformed input, length bounds, prefix lookups, rate limits, and safe error responses.

### 5.3. When to use HMAC instead of SHA-256?

If storing only SHA-256 of a random 256-bit token, an attacker with the DB still faces guessing a very high-entropy value. HMAC adds a secret key kept separate from the DB:

```python
import hashlib
import hmac


def token_verifier(secret: str, verifier_key: bytes) -> bytes:
    return hmac.new(
        verifier_key,
        secret.encode("ascii"),
        hashlib.sha256,
    ).digest()
```

The **verifier key** must live in KMS/HSM or a secret manager, never in the same DB backup. Records must store a **non-secret key version/ID** to know which key to verify with. Rotating the HMAC key must support old keys during overlap or force re-issuance; never destroy old keys before tokens depending on them are handled.

HMAC does not replace entropy. If tokens are short/weak, HMAC limits offline checking during a DB-only compromise, yet server or key compromise can still expose secrets. Generate sufficiently random tokens from the start.

## 6. When a service account must use a password

Some legacy systems use `username/password` for database, SMTP, LDAP, or internal API connections. When this cannot be replaced immediately, apply:

1. System-generated passwords via CSPRNG, long and never reused;
2. Distinct credentials per workload and environment;
3. Store in a secret manager—never hardcode in source code, container images, or committed config files;
4. If the server accepts passwords and stores verifiers, use an appropriate password KDF; if stored client-side only for connecting, manage the secret as a bearer credential encrypted at rest;
5. Disable interactive login/shell if unneeded;
6. Restrict DB/API permissions and network sources;
7. Rotate on schedule or upon compromise events;
8. Set a deadline to migrate to workload identity or short-lived credentials.

**Distinguish both sides:** Service clients usually need the original secret to send to the server, so they cannot hold only a hash when authenticating via a password protocol. Clients fetch the secret from a secret manager at runtime. Servers verifying passwords store KDF password verifiers. Never confuse **client-side secret encryption for reuse** with **server-side password hashing**.

### 6.1. Never use an employee's human password for workloads

Never tie a service account to an employee's or admin's password. When the employee leaves, changes their password, or gets locked out, workloads can break; conversely, secrets may outlive the employee's tenure. Create independent machine identities with team/service owners and separate credential lifecycles.

## 7. Data model for service principals and credentials

Separate the **workload identity** from its **credentials**. One service can hold two rotating API keys, multiple certificates, or multiple credential versions concurrently.

### 7.1. Illustrative relational model

```sql
CREATE TABLE service_principals (
    principal_id UUID PRIMARY KEY,
    principal_name TEXT NOT NULL UNIQUE,
    owner_team TEXT NOT NULL,
    environment TEXT NOT NULL,
    purpose TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE service_credentials (
    credential_id UUID PRIMARY KEY,
    principal_id UUID NOT NULL
        REFERENCES service_principals(principal_id),
    credential_type TEXT NOT NULL
        CHECK (credential_type IN (
            'api_token', 'client_secret', 'mtls_certificate',
            'public_key', 'workload_federation'
        )),
    public_prefix TEXT,
    verifier_digest BYTEA,
    verifier_key_id TEXT,
    public_key_fingerprint TEXT,
    issuer TEXT,
    subject TEXT,
    audience TEXT,
    scopes TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    not_before TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    credential_revision BIGINT NOT NULL DEFAULT 1
);
```

This is an illustrative schema; adapt to your actual DB and protocols. Enforce constraints checking required fields per `credential_type`: API tokens need prefixes and verifier digests; mTLS/public keys need fingerprints/key metadata; workload federation must bind issuer, subject, and audience. **Never store private keys or plaintext client secrets in this table.**

### 7.2. Metadata to manage

| Field/attribute | Purpose |
| --- | --- |
| `principal_id` | Stable machine identity |
| `owner_team` | Responsible team |
| `environment` | Isolate dev/staging/prod |
| `credential_id` | ID of each key/certificate/secret |
| `public_prefix` | Look up token without exposing secret portion |
| `verifier_digest` | Digest/HMAC of random token |
| `verifier_key_id` | HMAC key version if used |
| `scopes` | Granted permissions |
| `not_before/expires_at` | Validity window |
| `revoked_at` | Revocation timestamp |
| `last_used_at` | Detect unused credentials |
| `credential_revision` | CAS during rotate/revoke |

Never put plaintext tokens, passwords, private keys, or HMAC keys in audit metadata. `last_used_at` and metrics should avoid leaking unnecessary personal data.

### 7.3. One principal, multiple credentials with overlap

During rotation, a principal may temporarily hold:

- Credential A actively used by workloads;
- Credential B newly issued and rolling out;
- Credential A expiring once B is confirmed working.

This enables zero-downtime rotation, but overlap must be **short, deadline-bound, and audited**. Never leave dozens of old keys active indefinitely.

## 8. Storing and distributing secrets securely

### 8.1. Secret managers / Vault / KMS

Secret managers help:

- Authorize by workload identity;
- Issue secrets scoped by environment/purpose;
- Version and audit secret reads;
- Rotate/revoke secrets and limit human access;
- Inject secrets at runtime instead of baking into images;
- Separate secret-read permissions from deploy or log-read permissions.

Secret managers **do not automatically solve every risk**. If a workload is compromised, an attacker can call the API to read secrets using the workload's identity. Restrict identities, networks, TTLs, secret scopes, runtimes, and audits.

### 8.2. Avoid hardcoding and committing secrets

Never place API keys/passwords in:

- Source code, Git commits, pull requests, or issues;
- Dockerfiles, image layers, build arguments, or artifacts;
- Committed `.env` files or synced cloud drives;
- Helm values, Terraform state, or unprotected CI variables;
- Command-line arguments visible in process lists/logs;
- Shell histories, notebooks, debug outputs, or crash reports;
- URL query strings or HTTP headers logged verbatim.

If a secret is committed to Git, **deleting the file or amending the commit does not revoke the secret**. Immediately revoke/rotate the credential, then clean up history/caches/artifacts per incident policy.

### 8.3. Environment variables are not a secret manager

Environment variables can be convenient for injecting secrets into processes, yet secrets can leak via process inspection, crash dumps, debug endpoints, child-process inheritance, or deployment configs. If used:

- Restrict process and host read permissions;
- Disable debug/config dumps containing environment variables;
- Never pass secrets on command lines;
- Prefer mounted secret files or workload-identity SDK fetches where appropriate;
- Rotate and restart/reload workloads through controlled workflows.

### 8.4. Kubernetes

When running on Kubernetes:

- Use **projected service account tokens** with appropriate audiences and expirations where workload identity is supported;
- Disable service account token automounting for Pods that do not call the Kubernetes API;
- Never grant one Kubernetes service account `cluster-admin` across all namespaces;
- Scope RBAC by namespace/resource/verb;
- Protect Kubernetes Secrets with etcd encryption at rest and least-privilege RBAC;
- Never treat base64 in manifests as encryption;
- Avoid writing Secrets into Helm charts, Git, or Pod logs;
- Use CSI drivers/external secret integrations per policy while securing access to the underlying secret source;
- When a Pod/service account is compromised, revoke tokens, rotate related secrets, and check for lateral movement.

## 9. OAuth 2.0 client credentials and short-lived tokens

For service-to-service APIs, the OAuth 2.0 **client credentials grant** is a common choice for confidential clients. The workload authenticates to the authorization server using a client secret, private key, or supported method and receives a scoped, audience-bound, expiring access token.

### 9.1. General flow

```mermaid
sequenceDiagram
    participant W as Workload A
    participant AS as Authorization Server
    participant API as Resource API B
    W->>AS: Client authentication + token request
    AS->>AS: Verify client identity and policy
    AS-->>W: Short-lived access token (scope, audience, expiry)
    W->>API: HTTPS request + Bearer token
    API->>API: Verify issuer, signature, audience, expiry, scope
    API-->>W: Authorized response
```

### 9.2. Claims to verify

If the access token is a JWT, the resource server must check:

- Signature using a key from a trusted issuer;
- Exact `iss` (issuer);
- `aud` (audience) targeting this API;
- `exp` and `nbf` within allowed time bounds;
- `sub` or client identity mapped correctly;
- Scope/role sufficient for the operation;
- `kid` selects only keys within the trusted key set;
- Signature algorithm is in an allowlist; never trust arbitrary `alg` from the token.

If using opaque tokens, the resource server can introspect via the authorization server per protocol. Stolen bearer tokens can still be replayed within their lifetime; TLS, short TTLs, audience restrictions, and sender-constrained tokens (such as mTLS/DPoP when supported) reduce risk.

### 9.3. A client secret is not an access token

A **client secret** authenticates the client to the authorization server; an **access token** authorizes calling resource APIs. Never send client secrets as bearer tokens to every API. Issue tokens with minimal scopes/audiences and short lifetimes.

### 9.4. Workload federation

Instead of static client secrets, the authorization server can trust a configured identity provider/workload issuer. The workload presents claims such as issuer, subject, audience, namespace, service account, or job identity to exchange for an access token.

Trust policies must bind the **exact issuer + subject + audience**, not blindly trust every token issued by an issuer. Overly broad claims allow an unrelated workload in the same cluster/CI tenant to impersonate the allowed identity.

## 10. mTLS and certificates for service accounts

With mTLS, each workload holds its own certificate and private key. During the TLS handshake, the client proves possession of the private key matching the certificate; the server checks chain/issuer, validity, revocation, and maps SAN/identity to a service principal.

### 10.1. Certificate management rules

- Private keys are generated and kept in HSM/TPM/secret managers or protected runtimes per threat model;
- Never store plaintext private keys in DBs, repos, or container images;
- Certificates must have explicit SAN/identity mappings—never share one wildcard identity across all services;
- CA/trust bundles must be managed and updated safely;
- Certificates have finite lifetimes and automated renewal workflows;
- When a workload is revoked, update certificate/revocation state and trust mappings;
- Verify hostnames/identities; never disable TLS verification to “fix” connection errors.

### 10.2. Certificates are not password hashes

Private keys are used to sign and prove possession, so servers need public keys/certificates and signature/handshake verification. You cannot run Argon2id on a private key and still expect to sign with it. **Password KDFs, token digests, and asymmetric key management are three distinct credential mechanisms.**

## 11. Least privilege and permission scope

Service accounts run automatically and often continuously. Overly broad rights allow an attacker with one leaked credential to move laterally across many systems.

### 11.1. Scope permissions by task

Examples:

| Service principal | Task | Should have | Should not have |
| --- | --- | --- | --- |
| `orders-worker-prod` | Read order queue, write results | Consume specific queue, write to one schema | Manage users, read all DBs |
| `report-job-prod` | Generate reports | Read-only on allowed tables, write to report bucket | Modify source financial records |
| `billing-api-prod` | Call payment provider | Payment-scope secret/token, needed network egress | Cluster admin rights |
| `deploy-runner-staging` | Deploy staging | Deploy staging namespace | Read production secrets |
| `metrics-agent-prod` | Ship metrics | Write metrics endpoint | Read DB credentials |

### 11.2. Separate environments and tenants

A dev key must never call production APIs. A service account for tenant A must never read tenant B's data just because both tenants share an API. Bind:

- Environment (dev/staging/prod);
- Tenant/account/project;
- Audience/resource server;
- Scope/role and action;
- Network/cluster/workload identity;
- Expiry and risk policy.

### 11.3. Never use a service account's privileges as human privileges

If a developer needs production access, use a human identity, MFA, approval/JIT access, and audits. Never borrow a high-privilege service account because “the script already has a key.” Service accounts must never become hidden shared admin accounts for manual actions.

## 12. Provisioning and service identity lifecycle

### 12.1. Before creating an identity

Document:

1. Unique service principal name;
2. Owner/team and backup contact if the owner leaves the project;
3. Technical purpose and target resources;
4. Environment/tenant;
5. Auth method and issuer;
6. Scope/role, network policy, and audience;
7. Expiry/rotation policy;
8. Logging/auditing and incident procedures;
9. Decommissioning plan when the workload retires.

Never create a service account merely so an app can skip user management; identities must have a **purpose and owner**.

### 12.2. Issuing credentials

- Prefer federation or short-lived certificates/tokens;
- If using API keys, generate randomly via CSPRNG;
- Return the secret once via a secure workflow;
- Store the verifier server-side and the secret where only authorized workloads can read it;
- Set scope/expiry and credential ID;
- Test authentication + authorization immediately after issuance;
- Log audit metadata without secrets.

### 12.3. Decommissioning

When a service is deleted or replaced:

- Disable/revoke the principal and all credentials;
- Revoke certificates, tokens, API keys, and trust bindings;
- Remove IAM/RBAC roles, DB grants, queue permissions, and network rules;
- Clean up secret manager versions per retention;
- Hunt for old credentials in repos, CI variables, images, and backups;
- Check logs/audits for post-retirement activity;
- Record owner and decommissioning evidence.

Merely deleting the `service_principals` row from the DB without revoking secrets or external permissions is an **incomplete decommission**.

## 13. Zero-downtime rotation

Rotation replaces old credentials with new ones. For API keys or certificates, use a **short overlap**:

1. Issue credential B while A remains valid;
2. Provision B into the secret manager for the workload;
3. Deploy/reload the workload to use B;
4. Confirm live requests are authenticating with B;
5. Monitor errors and A/B traffic volume;
6. Revoke A once the approved overlap window ends;
7. Confirm A is rejected and no workload still depends on it;
8. Update inventory/owner/rotation records.

### 13.1. Rotation diagram

```mermaid
flowchart TD
    A["Credential A active"] --> B["Issue B and save in secret manager"]
    B --> C["Deploy workload using B"]
    C --> D{"B authenticating cleanly on live traffic?"}
    D -- "Not yet" --> E["Keep A within deadline overlap; fix rollout"]
    E --> C
    D -- "Yes" --> F["Verify zero valid requests left on A"]
    F --> G["Revoke A"]
    G --> H["Test A rejected, B works"]
    H --> I["Update inventory and audit"]
```

### 13.2. Overlap must be bounded

Keeping A and B active forever increases the number of stealable credentials. Define:

- Overlap start date and deadline;
- Approving owner;
- Count of A uses after deploying B;
- Handling for offline workloads / long-period cron jobs;
- Alerts if A is still used past deadline;
- Force-revoke workflow if A is compromised.

If A leaks, **never preserve normal rollout overlap**. Trigger incident response: revoke rapidly, issue B over a clean channel, verify the workload, and audit accessed privileges.

### 13.3. Rotating HMAC verifier keys

If API tokens use HMAC key K1 when rotating to K2:

- Records must track `verifier_key_id=K1`;
- Server can verify old tokens with K1 during the permitted window;
- New tokens are issued solely with K2;
- Clients receive new tokens and switch over;
- Revoke old tokens, then retire K1 when no verifiers need K1;
- If K1 is compromised, normal overlap may be unsafe; assess and force token re-issuance.

## 14. Revocation, expiry, and token caches

A revoked service account must lose authentication ability according to a **designed guarantee**, not merely updating a DB row that nodes ignore.

### 14.1. Expiry and revocation differ

- **Expiry:** credential naturally stops working after a set time.
- **Revocation:** credential is invalidated before expiry due to compromise, owner request, or policy.
- **Suspension:** principal paused; credential metadata may be kept for investigation.
- **Retirement:** identity permanently disallowed; credentials and grants must be revoked.

JWT access tokens can self-verify signatures and `exp` without hitting the DB per request. Therefore, immediate revocation generally requires denylists/introspection/epoch checks or short TTLs. If relying on JWT expiry, explicitly document the **remaining access window**.

### 14.2. Caches must not resurrect old credentials

If an API gateway caches authentication outcomes or service credential states:

- TTL must match risk tolerance;
- Implement invalidation/reconciliation on revocation;
- Never let stale events overwrite newer state;
- Check epoch/revision or authoritative state on sensitive operations;
- Alert if revoked credentials still produce successful requests.

Never claim “system-wide instant revocation” if some resource servers validate JWTs offline until expiration.

## 15. Service accounts and password authentication flows

If a system still uses passwords for service accounts, never abandon password hashing principles just because the principal is a machine.

### 15.1. Server-side password verification

A sound flow:

1. Service fetches password from secret manager using workload identity;
2. Sends over TLS to an audience-verified auth endpoint;
3. Server looks up credential record by service principal;
4. Server verifies using **stored KDF format/cost**;
5. Checks account status, scope, source policy, and credential expiry;
6. Issues token/connection context with appropriate TTL;
7. Records audit metadata.

If the password is a high-entropy random string, it can be designed as a machine secret/token with a matching verifier. If human-set or uncertain entropy, use Argon2id/scrypt/bcrypt/PBKDF2 per password policy. Never use raw SHA-256 for human passwords simply because it is a service account.

### 15.2. Disable interactive login when unneeded

Service accounts should not default to web console, shell, SSH, or remote desktop access. Depending on platform:

- Disable interactive login/shells;
- Do not provision human mailboxes or recovery emails unnecessarily;
- Block user-style self-service password resets;
- Restrict logon types, hosts, namespaces, or networks;
- Require workload identity/step-up approval for administrative actions;
- Maintain separate operational break-glass accounts; never reuse service credentials.

### 15.3. Avoid fake MFA and broad bypasses

Machines cannot type OTPs like humans, yet that does not justify dropping all secondary controls. Use **workload attestation, mTLS, signed client assertions, source policies, short-lived tokens, and least privilege**. If an endpoint has `skip_mfa=true` for service accounts, tightly bind specific identities/protocols; never let clients self-declare account type.

## 16. Protecting service accounts against attacks

### 16.1. Credential leakage

Common leak sources:

- Git history, package registries, and container images;
- CI/CD logs, build artifacts, and deployment variables;
- Shell history, process arguments, debug dumps;
- Kubernetes manifests, etcd snapshots, and Pod environments;
- APM/tracing/HTTP body/header logs;
- Tickets, chats, wikis, and shared files;
- Backups, exports, crash dumps, and local developer machines.

When a secret leaks, the first action is **revoking/rotating the credential**, not merely deleting the log line or commit. Next, identify the principal's permissions and potentially accessed resources.

### 16.2. Credential stuffing and replay

Never reuse API keys/passwords across services or environments. If one key leaks, attackers will try it across endpoints. Use distinct audiences/scopes, token TTLs, sender-constrained tokens where suitable, and detection for identical credentials appearing from anomalous sources/behaviors.

### 16.3. Brute force and rate limiting

- Rate limit token/password auth by principal, source, endpoint, and risk;
- Bound KDF concurrency if password KDFs are used;
- Monitor repeated invalid token prefixes;
- Avoid lockouts that easily let attackers DoS a workload;
- Use backoff/challenges or risk-based revocation policies;
- Error responses must not reveal secrets, prefix validity, or identity existence.

### 16.4. Privilege escalation and lateral movement

A worker only needs to consume a queue, yet if its credential can read the entire database, an attacker can pivot from one workload to the whole system. Enforce narrow scopes, network egress allowlists, resource policies, and per-workload service accounts.

## 17. Auditing and observability

Logs must answer **which service authenticated, using which credential, accessing which resource, and with what outcome**, without storing secrets.

### 17.1. Suggested audit events

| Event | Useful fields | Never record |
| --- | --- | --- |
| `service_credential.issued` | principal ID, credential ID, type, owner, expiry | Plaintext key/password |
| `service_credential.used` | principal ID, credential ID, resource, scope, outcome, timestamp | Bearer token |
| `service_credential.rotated` | old/new credential IDs, actor/workload, overlap deadline | Old/new secret |
| `service_credential.revoked` | credential ID, reason category, actor, timestamp | Secret material |
| `service_principal.suspended` | principal, owner, reason, approval ref | Password/token |
| `service_auth.failure` | bounded failure category, source/risk bucket | Candidate secret |
| `workload_identity.exchange` | issuer, subject, audience, policy decision | Raw assertion/token |

### 17.2. Metrics

- Active credentials by type/environment;
- Expired credentials still receiving requests;
- Old keys still used post-rotation;
- Token verification failures and rate-limit events;
- Workload token exchange failures by issuer/audience;
- Upcoming certificate expirations and renewal failures;
- Principals without owners or overdue for review;
- Credentials unused for long periods;
- Revocation propagation lag;
- API scope denials and baseline-exceeding behavior.

Never use raw `credential_id`/user identifiers as unbounded labels if doing so causes cardinality explosions or leaks information; use aggregates and permissioned audit stores.

### 17.3. Last-used does not prove a secret is safe

A credential with a recent `last_used_at` could still have been copied. Conversely, a key unused for 90 days could belong to a quarterly job. Use last-used as an inventory/review signal, not to blindly delete or infer compromise without understanding workload schedules.

## 18. Handling a compromised service account

When a secret is found in a commit, log, image, or backup:

1. **Identify affected principal/credential** by ID/prefix and inventory; never paste the leaked secret into tickets.
2. **Revoke/rotate** the credential per urgency; temporarily suspend the principal or block network paths if needed.
3. Provision a new credential via trusted channels, update the workload, and verify auth.
4. Revoke tokens/sessions minted from the old credential per system capabilities.
5. Audit access logs: resources, scopes, timestamps, IPs/workloads, API operations, and read/written data.
6. Check lateral movement: DBs, object storage, queues, KMS, clusters, CI/CD, and peer services.
7. Scrub the secret from repos/artifacts/logs/caches per process, without treating scrubbing as a replacement for rotation.
8. Update owners, audits, incident records, and preventive controls.

### 18.1. Distinguishing API key exposure from password verifier exposure

| Incident | Risk | Response |
| --- | --- | --- |
| Plaintext API token exposed | Immediately usable as bearer credential | Revoke/rotate, audit usage, check scope |
| SHA-256 digest of random 256-bit token exposed | Does not directly reveal token; brute force impractical if properly generated | Secure DB, verify entropy/source, rotate if key/token compromise suspected |
| Both HMAC verifier and HMAC key exposed | Allows checking/forging verifiers/tokens depending on scheme | Revoke keys/credentials, re-issue, evaluate all key-dependent records |
| Argon2id password verifier exposed | Enables offline password guessing | Assess cost/password reuse, reset by risk, protect backups/DB |
| Service private key exposed | Can sign or perform mTLS under that identity | Revoke certificate/key trust, generate new key, audit tokens/assertions |
| Active workload token exposed | Replay within audience/expiry | Revoke/introspect/denylist if available, shorten TTL, inspect workload |

## 19. Testing service account security

### 19.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Workload A uses B's credential | Rejected for identity/scope mismatch |
| Dev key calls production API | Rejected by environment/audience policy |
| Expired token | Rejected |
| Token with wrong issuer/audience | Rejected |
| JWT using non-allowlisted algorithm | Rejected |
| Valid API token secret | Authenticates cleanly, scoped strictly |
| Wrong API token secret | Mismatch; does not leak prefix/identity status |
| Non-existent token prefix | Neutral public error and rate limit |
| Revoked API token | Rejected within published guarantee window |
| Key A rotated to B | B works; A rejected post-overlap |
| HMAC key K1 retired too early | Readiness test detects old tokens no longer verify |
| Credential missing owner/expiry | Inventory/policy alert fires |
| Overly broad workload identity subject | Trust policy test rejects |
| Expired mTLS certificate | Handshake rejected, renewal alert fires |
| Service account attempts interactive login | Blocked unless explicitly permitted by policy |
| Secret appears in logs | Secret scanning/redaction test catches it |
| Secret in Git history | Incident flow requires revoke/rotate, not just file deletion |
| Disabled service account | No new tokens/permissions issued |
| Secret manager/KMS unavailable | Fail-safe, no plaintext or weak-credential fallback |
| Compromised workload | Can revoke identity/credential and bound blast radius |

### 19.2. Zero-downtime rotation testing

1. Create credential B in test environment;
2. Provision B in secret manager and deploy workload;
3. Run requests verifying B;
4. Revoke A;
5. Verify A is rejected while B keeps working;
6. Confirm caches/replicas do not keep accepting A;
7. Confirm audits contain no plaintext;
8. Test workload rollback and confirm A need not stay on indefinitely.

### 19.3. Password KDF testing if service passwords remain

- Valid/invalid passwords verified using stored algorithm and cost;
- Distinct salts produce distinct verifiers for the same password;
- Costs exceeding resource bounds are rejected prior to KDF;
- Rehashing happens only after MATCH and CAS;
- Password change/revocation advances credential epoch per policy;
- Fast SHA-256 never used for human passwords;
- Long bcrypt inputs follow exact stored legacy behavior;
- KDF outages/pepper unavailability fail safely without bypassing.

## 20. API token verification pseudocode example

Reference flow for **high-entropy random tokens**, not human passwords:

```text
PSEUDOCODE — service API authentication:

1. Parse token format:
       public_prefix.secret
   Reject malformed or oversized input.

2. Lookup credential by public_prefix:
       fetch principal, verifier_digest, verifier_key_id,
             status, scopes, expires_at, credential_revision

3. If no record:
       perform bounded dummy comparison if required by threat model
       return generic authentication failure

4. Check:
       principal.status == active
       credential.revoked_at is null
       not_before <= now < expires_at
       requested audience/environment matches policy

5. Compute candidate verifier:
       SHA-256(secret) OR HMAC(K[key_id], secret)
   Use the exact scheme/key version stored for this credential.

6. Constant-time compare candidate verifier and stored digest.

7. On MATCH:
       apply scope/resource policy
       record safe audit metadata
       allow only the requested operation

8. On MISMATCH:
       rate limit and return generic failure

Never:
       log the token
       accept client-selected algorithm/key_id
       fallback to a weaker verifier
       issue a broad session because token matched
```

**Note:** In real implementations, `verifier_key_id` must come from the trusted record after lookup; clients never choose keys. If using SHA-256 digests, enforce consistent input encoding/canonicalization. If using HMAC, old key versions must be managed per rotation. Authorization must verify scope/resource after authentication.

## 21. Common design mistakes

| Mistake | Why it is dangerous? | Right approach |
| --- | --- | --- |
| One service account for all workloads | Poor attribution, large blast radius | Distinct identity per workload/environment |
| Using an employee's admin password for jobs | Person-dependent, hard to rotate, overprivileged | Independent service principal |
| Embedding API keys in Git/Docker images | Secrets linger in history/layers/artifacts | Secret manager, rotate on leak |
| Storing plaintext API tokens in DB | DB read immediately leaks usable tokens | Store digest/HMAC of random tokens |
| Using SHA-256 for human-set passwords | Easy offline guessing | Argon2id/scrypt/bcrypt/PBKDF2 per policy |
| Running Argon2id on every random API request | Memory-hard KDF wastes resources and causes DoS | Digest/HMAC for high-entropy tokens |
| Using short, guessable API keys | Easier offline/online guessing | CSPRNG, high entropy, separate prefix |
| Treating prefix as secret | Lookup/telemetry mistaken for auth | Secret portion is the bearer credential |
| Sending client secrets as access tokens | Widens credential exposure | Exchange client creds for tightly scoped tokens |
| JWT verifies signature only, skips audience | Other services' tokens accepted cross-service | Verify `iss`/`aud`/`exp`/`nbf`/scope/algorithm allowlist |
| Never rotating certificates/keys | Stale credentials accumulate, larger blast radius | Lifecycles, expiry, automated renewal |
| Indefinite key overlap | Many credentials active simultaneously | Deadlines and verified revocation |
| Hardcoding fallback secret on KMS error | Downgrade and exposure | Fail-safe, handle outage properly |
| Allowing interactive login on service accounts | Enables using machine creds as human logins | Disable unless clearly required |
| Granting `cluster-admin` to every Pod | One compromised Pod controls the cluster | Least-privilege RBAC |
| Trusting all workload tokens from an issuer | Overly broad subject/audience | Trust policy binds issuer + subject + audience |
| Revoking DB row while cache still accepts | Stale nodes keep accepting credentials | Invalidation, TTL, introspection/epoch |
| Logging `Authorization` headers to debug | Bearer tokens leak in logs | Redact at source, safe audit fields |
| Only deleting secret from Git without rotating | Attackers still hold old secret copy | Revoke/rotate first, clean up second |
| Missing owner/last-used inventory | Orphaned credentials persist long-term | Owners, expiry, periodic reviews |

## 22. Practical scenarios with solutions

### Exercise 1 — One key for every service

**Prompt:** `backend`, `worker`, and `report-job` share the same production API key. `worker` is compromised. Can we rotate just `worker` without affecting the other two?

**Solution:** No. Shared credentials prevent workload isolation. Split identities/keys per workload with dedicated scopes, rotate the shared credential, and audit every place that received the secret.

### Exercise 2 — Does a random API key need Argon2id?

**Prompt:** An API key is generated from 32 CSPRNG bytes and checked on every request. The team plans to run Argon2id with high memory cost on every request. Reasonable?

**Solution:** Usually unnecessary. High-entropy tokens fit SHA-256 digests or HMAC-SHA-256 verifiers; Argon2id is built to raise guessing cost on low-entropy passwords and can cause KDF DoS under high API throughput. If tokens are not genuinely random/high-entropy, fix issuance instead.

### Exercise 3 — Human-set password for a service

**Prompt:** An operator sets a password manually for a service account and the DB stores `SHA-256(password)`. Is this secure?

**Solution:** No. That is still a low-entropy password. Use Argon2id or an approved KDF with unique salt and appropriate cost; better yet, migrate to workload identity or a managed random secret.

### Exercise 4 — Deleting a secret from Git

**Prompt:** An API key is committed to a private repo. A developer deletes the file and force-pushes to rewrite history. Sufficient?

**Solution:** No. The secret may already be cloned, cached, or captured in CI logs/artifacts. Revoke/rotate immediately, audit usage, then clean history/artifacts per incident process.

### Exercise 5 — Token prefix

**Prompt:** A server stores the prefix for lookup and uses the prefix as authentication proof. Risk?

**Solution:** Prefixes are non-secret and can leak via logs/URLs/metrics. Servers must verify the random secret portion via constant-time digest/HMAC comparison; prefixes are lookup identifiers only.

### Exercise 6 — Two-key rotation

**Prompt:** Credential A is replaced by B, yet a quarterly cron job still uses A. Can A be revoked after 24 hours?

**Solution:** Not without first inventorying workloads. Identify long-cadence jobs, provision B and test, use a deadline-bound overlap; if A is compromised, prioritize revocation and handle the job via incident procedures rather than keeping a leaked key alive.

### Exercise 7 — Another service's JWT

**Prompt:** API B checks that a JWT signature is valid but omits checking `aud`. Tokens issued for API A can call API B. Fix?

**Solution:** Verify issuer, audience, expiry, subject/client identity, scope, and allowlisted signing algorithm. A valid signature does not mean the token was issued for this API.

### Exercise 8 — Overly broad workload federation trust

**Prompt:** A trust policy trusts any token bearing the production cluster's issuer. An unrelated Pod can exchange its token for an access token. Root cause?

**Solution:** Checking only the issuer is insufficient. Bind subject/workload identity, audience, namespace/service account or equivalent claims, and attestation conditions.

### Exercise 9 — mTLS private key in DB

**Prompt:** For easy backups, a team stores plaintext mTLS private keys in `service_credentials`. Advisable?

**Solution:** No. Store public certificates/fingerprints/metadata; keep private keys in HSM/TPM/secret managers or protected runtimes. DB backups must not become private-key stores.

### Exercise 10 — Revocation with stale cache

**Prompt:** An API key is revoked in the DB, yet the gateway caches active status for 30 minutes and keeps accepting it. Was it revoked immediately?

**Solution:** No. Define revocation guarantees, shorten TTLs, push invalidations, enforce introspection/epoch checks for sensitive operations, and test stale cache handling.

### Exercise 11 — Base64 Kubernetes Secrets

**Prompt:** A team claims secrets in Kubernetes YAML are safe because values are Base64-encoded. Assessment?

**Solution:** False. Base64 is encoding, not encryption. Enable etcd encryption at rest, least-privilege RBAC, external secret managers, avoid committing manifests, and restrict Pod mounts.

### Exercise 12 — Secret manager outage

**Prompt:** A workload cannot reach the secret manager, so a developer embeds a backup key in the container image. Acceptable?

**Solution:** No. That creates a hard-to-revoke fallback and long-lived exposed secret. Design HA/DR for the secret manager, short-lived identities, fail-safe handling, and audited emergency issuance.

### Exercise 13 — Using a service account as admin

**Prompt:** A developer uses `deploy-runner-prod`'s key to run manual SQL because it holds DB admin rights. Risk?

**Solution:** A service account is acting as a human admin. Establish human JIT access with MFA/approvals/audits and trim the deploy runner down to deployment-only permissions.

### Exercise 14 — HMAC key rotation

**Prompt:** Token verifiers use HMAC K1. The team destroys K1 as soon as K2 is created while many tokens remain unrotated. Consequence?

**Solution:** The server can no longer verify older tokens. Store key IDs, maintain a deadline-bound K1/K2 overlap or force reissue/revoke; if K1 was compromised, apply incident response rather than keeping a leaked key for convenience.

### Exercise 15 — Ownerless service account

**Prompt:** A credential created 3 years ago shows recent `last_used_at` but has no team owner. Delete immediately?

**Solution:** Do not delete blindly, as it may power a critical workload. Put it into inventory review, trace source/workload/permissions, assign an owner or decommission with verification; if compromise is suspected, suspend/revoke via incident procedures.

## 23. Service account implementation checklist

- [ ] Every workload has its own principal, owner/team, purpose, and clear environment.
- [ ] No shared admin accounts or employee passwords used for jobs/services.
- [ ] Evaluated workload identity/federation, OAuth client credentials, or mTLS before static secrets.
- [ ] When using API keys/client secrets, secrets are CSPRNG-generated with high entropy.
- [ ] Distinguished human passwords requiring KDFs from random tokens stored as SHA-256/HMAC verifiers.
- [ ] Human-set service passwords stored with Argon2id/scrypt/bcrypt/PBKDF2 per policy—never fast SHA-256.
- [ ] Token verifiers use proper digest/HMAC schemes; HMAC keys stay outside DB with key IDs and a rotation plan.
- [ ] Prefixes used strictly for lookup; secrets never appear in DB/logs/traces/URLs.
- [ ] Private keys never stored plaintext in databases, source code, or images.
- [ ] Secret manager/KMS enforces workload identity, least privilege, audits, and DR.
- [ ] CI/CD, container images, Helm/Terraform, environments, and debug logs contain no hardcoded secrets.
- [ ] Kubernetes service account tokens/RBAC restricted; token automounting disabled when Pods do not need it.
- [ ] OAuth/JWT checks issuer, subject, audience, expiry, scope, and algorithm allowlist.
- [ ] mTLS certificates enforce identity mapping, renewal, expiry, and revocation.
- [ ] Scopes/resources/network access follow least privilege; tenants and environments isolated.
- [ ] Interactive login disabled unless the service account explicitly needs interactive access.
- [ ] Rotation uses short overlap, deadlines, traffic tracking, and revocation of old credentials.
- [ ] Revocation/expiry enforced across caches, gateways, resource servers, and token/session policies.
- [ ] Audits log principal/credential ID/outcome without storing tokens, passwords, or private keys.
- [ ] Alerts configured for expired credentials, old keys still in use, ownerless principals, and anomalous behavior.
- [ ] Incident runbooks exist for secret leaks, token replay, key compromise, and lateral movement.
- [ ] Tests cover cross-environment calls, wrong audiences, expired/revoked tokens, rotation, stale caches, KMS outages, and password KDFs.
- [ ] Periodic review/decommissioning removes grants and credentials across all dependent systems.

**Completion criteria:** You can design **service account security** for workloads without turning machine credentials into a shared password: distinct identities with clear owners, preferring workload identities/short-lived credentials, picking the right verification for human passwords vs. high-entropy tokens, storing secrets safely, applying least privilege, executing verifiable rotation/revocation, securing CI/CD/runtimes, and monitoring behavior. Whenever service passwords remain necessary, every password hashing principle from the module applies in full.

### References

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): generating, storing, distributing, rotating, and revoking secrets.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salts, and peppers.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): authentication, authorization, and API management risks.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication and access controls.
- [RFC 6749 — OAuth 2.0](https://www.rfc-editor.org/rfc/rfc6749): client credentials grant and authorization framework.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security best practices.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS for client authentication and sender-constrained tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims structure and lifetimes.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities, tokens, and service account permissions.
- [SPIFFE — Concepts](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identities and trust domains.
