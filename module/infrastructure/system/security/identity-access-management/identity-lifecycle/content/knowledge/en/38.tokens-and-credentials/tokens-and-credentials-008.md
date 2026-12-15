# Credential Exposure: Detecting and Remediating Leaked Tokens and Credentials in the IAM Identity Lifecycle

## 1. What Is Credential Exposure?

**Credential exposure** occurs when **information used to authenticate or exercise access privileges** is placed in a location, transmission channel, recipient, or scope where it **is not permitted to appear**. That information may be a password, access token, refresh token, API key, personal access token (PAT), session cookie, private key, client secret, SSH private key, signing key, or workload secret.

For example, an application `billing-worker` logs the raw `Authorization: Bearer ...` value while calling an API. Logs flow to an observability platform readable by multiple teams. Even before anyone is seen using the token, this is already a **credential exposure event** requiring triage and remediation. If the token is subsequently used from an unauthorized principal or environment, the event may have escalated into **credential misuse/compromise**.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, credential exposure must be managed end-to-end across **Joiner–Mover–Leaver (JML)**: from identity creation, entitlement provisioning, and credential issuance; through role changes, scope reduction, rotation, and reviews; to invalidating credentials, sessions, and privileges when users, guests, or workloads lose eligibility. Involved components include **IdP, SSO, SCIM, RBAC/ABAC/PBAC, service accounts, PAM, token issuance, auditing, and reconciliation**.

After this lesson, readers will be able to accurately classify leaked credentials, assess blast radius, design leak-detection monitoring, respond according to risk, rotate or revoke safely, verify residual access, and capture audit evidence.

> **Principle:** If a secret may have been read by an unauthorized party, **do not treat deleting it from a file/log as sufficient**. Treat potential reuse as an active risk until the credential is invalidated across the right scope or technical evidence proves the risk is eliminated.

## 2. Distinguishing Exposure, Leakage, Compromise, and Misuse

These terms describe **different levels of evidence and conclusions**.

| Term | Meaning | Example | Do Not Overclaim |
| --- | --- | --- | --- |
| **Exposure** | Credential appears in an unauthorized location | API key with broad read rights in CI logs | Does not prove the key was used |
| **Leakage/disclosure** | Secret escaped its intended protective boundary | Token sent in external chat | Unknown whether recipient exploited it |
| **Suspected compromise** | Indications another party may control the credential | Private key in public repository | Prioritize containment even without usage logs |
| **Confirmed compromise** | Credible proof secret/credential was stolen or illicitly controlled | Independent access evidence or invalid credential usage | Do not assume full visibility into all actions |
| **Credential misuse** | Credential used outside purpose or authorized scope | API key invokes unapproved change | May be owner misconfiguration rather than external attacker |
| **Account compromise** | Account/identity manipulated by another party | Hijacked session calls APIs as subject | One leaked token does not mean every linked account fell |
| **Privilege escalation** | Effective rights grew against policy | Service key grants admin role | Inspect both direct roles and delegation paths |
| **Residual access** | Access persists after blocking/revocation decision | Old JWT still accepted by API until `exp` | Ticket marked `Resolved` does not prove access ended |

**Severity depends on more than proof of active exploitation.** If a token-signing private key spanning multiple systems or an admin cloud credential lands in a public repository, urgent action may be needed due to **potential impact**, even without confirmed exploitation logs.

Conversely, a token-like string that is an **unissued illustrative placeholder** may be a false positive. Triage must check **issuer, secret inventory, active status, scope, and exposure source**, not regex scanners alone.

## 3. Which Credentials Can Be Exposed?

| Type | What Is It Used For? | Impact If Exposed | How Invalidation Works Depends On |
| --- | --- | --- | --- |
| **Password** | User/account authentication | Unauthorized login, credential reuse | Resetting and blocking sessions/tokens where needed |
| **Session cookie/opaque session ID** | Carries application bearer session | Hijacking active sessions | Revoking server-side session; cookie expiry alone lags |
| **OAuth access token** | Calling resource servers with audience/scope | API calls within validity window | Revocation/introspection, denylist, or TTL/runtime policy |
| **OAuth refresh token** | Obtaining new access tokens | Prolongs unauthorized access | Revoking grant/token family per AS capabilities |
| **OIDC ID token** | Carries auth assertion to RP/client | Info disclosure/replay in flawed handlers | Protecting transactions, nonce, client validation; never treat as API token |
| **API key/PAT** | Authenticating apps/automation or user accounts | Access to repos, CI, SaaS, APIs | Revoking key/PAT at issuer; updating integrations |
| **Client secret** | Authenticating OAuth confidential clients | Impersonating client absent extra bindings | Rotating client secret, checking grants and tokens |
| **TLS/SSH private key** | Proving key ownership / machine or user identity | Impersonation within trust scope | Rekeying, replacing certs/authorized keys, revoking |
| **Cloud access key/temporary credential** | Calling cloud APIs as granted principal | Reading data, deploying, IAM mutations | Disabling/revoking, session/policy controls per provider |
| **Signing key/JWK private key** | Signing JWTs, assertions, artifacts, credentials | Minting forged tokens/artifacts in trust domain | Key rollover, removing from verifier trust, reviewing issued tokens |
| **Encryption secret/KMS credential** | Unlocking data or calling decrypt APIs | Data confidentiality loss if paired with access | Rotating/revoking keys, policies, assessing exposed data |
| **Database credential** | Connecting to DB by account/role | Reading/altering data, cross-tenant breach | Rotating/disabling user, killing connections, revoking grants |

**Not all token artifacts are equally secret.** For example, **public keys, public certificates, and key IDs (`kid`)** are typically public data or metadata. **Private keys, client secrets, bearer tokens, and session IDs** require high confidentiality. A public certificate in source code **does not automatically mean private key exposure**.

## 4. Protection Goals: Confidentiality, Integrity, and Availability

Credential exposure undermines **confidentiality** first, yet impacts go further:

- **Confidentiality:** attackers can read reports, HR records, tokens, or customer data.
- **Integrity:** principals with write access can alter roles, transactions, source code, or financial records.
- **Availability:** delete/disable rights can disrupt services, lock accounts, or destroy infrastructure.
- **Authenticity:** leaked private keys allow impersonating workloads, signing assertions, or forging artifacts.
- **Accountability:** shared API keys obscure who actually executed an action.
- **Trust boundaries:** tenant A's credential may reach tenant B if scopes or policies are broken.

**Blast radius** depends simultaneously on **principal**, **roles/permissions**, **resource scope**, **tenant**, **lifetime**, **ability to mint other tokens**, **delegation/impersonation**, **revocation capability**, and **exposure location**.

A read-only metrics token lasting 5 minutes and a JWT signing key trusted across many apps carry vastly different risks. Assess by **effective privileges**, not filename or token length.

## 5. Common Credential Exposure Vectors

| Vector | Example | Preventive Controls |
| --- | --- | --- |
| **Git repositories** | Client secret hardcoded in source or history | Pre-commit/CI secret scanning, Vault, code reviews |
| **CI/CD logs** | Script enables debug mode and prints bearer token | Masking, minimal job scopes, artifact restrictions |
| **Container images** | Secret remains in an older image layer | Never bake secrets in builds, build-time secret mounts, image scanning |
| **Kubernetes manifests/Secrets** | Base64 `data` committed or logged | RBAC, encryption-at-rest, secret managers, admission policies |
| **IaC state/plans** | Secrets appear in state files or outputs | Encrypt state, restrict access, avoid plaintext outputs |
| **Application logs/APM** | Logging `Authorization`, cookies, or query secrets | Structured redaction, header denylists, safe sampling |
| **Error reporting/crash dumps** | Memory dumps containing tokens/sessions | Restrict collection, scrub, and enforce retention |
| **Browser code/storage** | Tokens in JS bundles or `localStorage` read via XSS | BFF, CSP/output encoding, token minimization |
| **URL/query parameters** | `?api_key=...` in URLs or redirects | Use headers/proper channels, never pass bearers in URLs |
| **Chat/email/tickets** | Pasting private keys for troubleshooting | Approved secret-sharing workflows, redaction |
| **Backups/exports** | DB/log backups holding active credentials | Encryption, access controls, retention, scanning |
| **Endpoints/dev workstations** | Tokens in shell history, config files, or clipboards | Endpoint controls, secure storage, short-lived credentials |
| **Reverse proxies** | Debug dumps recording `Set-Cookie`, mTLS identity, or headers | Minimal log configs, narrow log read rights |
| **Cloud metadata/instance identity** | Untrusted workload fetches instance credentials | Workload isolation, metadata protections, least privilege |

**Do not assume a “private repository” or “internal log” keeps secrets safe.** If readers/automation outnumber principals authorized to use the credential, recording secrets there constitutes policy exposure.

### Hidden Leaks in Build Artifacts

A secret removed from current source can linger in **Git history, build caches, container layers, source maps, or release archives**. Address **the credential and all distribution paths**, not just the latest branch commit.

## 6. Trust Boundaries and Spread When a Secret Leaks

Tokens/secrets often traverse secret managers → runtimes → APIs → logs/telemetry. Every hop needs controls.

```mermaid
flowchart LR
    V["Vault / Secret manager"] --> W["Workload / Application"]
    I["IdP / Authorization Server"] --> W
    W -->|"Credential or token"| P["API gateway / PEP"]
    P --> R["Protected resource"]
    W -. "Accidental debug output" .-> L["CI / Logs / APM"]
    L -. "Broad read access" .-> X["Unauthorized reader"]
    X -. "Reuse of bearer secret" .-> P
    S["IAM / IGA / JML + policy"] --> I
    S --> P
    A["Detection / Incident response"] --> L
    A --> I
    A --> P
```

**Where it leaked** and **where it can be used** are distinct questions. A token printed in EU logs might carry an audience for a payment API in the VN tenant; data residency, tenant isolation, and log-read permissions all matter.

### Bearer Credentials vs. Proof-of-Possession

- **Bearer tokens** are generally accepted based on possessing the token string. If leaked, anyone can try using them within their scope and lifetime.
- **Sender-constrained or proof-of-possession tokens** (e.g., mTLS-bound access tokens or DPoP in compliant deployments) additionally require proof of key possession. Leaking only the token string **is not sufficient by default** for bearer-style reuse.
- However, if the **proof-of-possession key also leaks**, or the resource server fails to enforce binding, risk stays severe.

**Never assume a “signed JWT” is sender-constrained.** Signing ensures integrity/issuer authenticity, not protection against bearer replay.

## 7. Inventorying and Classifying Credentials Before Incidents

Response speed depends on **knowing who owns a credential, what it grants, and how to turn it off** before an incident hits.

A secret/credential inventory should store **metadata, never plaintext**:

| Field | Purpose |
| --- | --- |
| `credentialRecordId` | Governance ID, not secret value |
| `credentialType` | `ACCESS_TOKEN`, `API_KEY`, `CLIENT_SECRET`, `PRIVATE_KEY`… |
| `issuerSystem` / `issuerTenant` | Issuing system and authoritative source |
| `ownerIdentityId` / `serviceId` | Human or workload owner |
| `accountId` / `principalId` | Target account receiving rights |
| `keyId` / `tokenId` / `jti` if present | Correlation and revocation per contract, never raw bearer |
| `issuedAt` / `expiresAt` | Credential validity window |
| `scope` / `audience` / `resourceIds` | Intended privileges and resources |
| `grantSource` / `roleVersion` | Entitlement provenance and policy changes |
| `storageRef` | Vault/secret manager reference, never secret contents |
| `lastRotatedAt` / `revocationCapability` | Remediation capabilities on leak |
| `environment` / `riskTier` | Dev/prod and triage priority |
| `lifecycleGeneration` | Prevents reusing stale accounts on Rehire/rejoin |

**Never duplicate secrets into a “secret inventory” just for lookup convenience.** Inventory needs **where the credential is protected and how to invalidate it**. Where issuers lack key-fingerprint APIs, store issuer-provided key IDs or safe references instead of keeping leaky partial tokens.

## 8. Risk-Based Severity Triage

Credential exposure events must be triaged **by impact and likelihood of abuse**, not merely scanner alert counts.

| Factor | Lower Risk | Higher Risk |
| --- | --- | --- |
| **Credential validity** | Proven invalidated before exposure | Still active, unknown expiry |
| **Privilege scope** | Read-only test data | IAM admin, secrets, financial payments, or prod deploy |
| **Resource exposure** | Isolated sandbox | Production/customer data, multi-tenant |
| **Audience** | Token scoped to one protected API | Credential usable across many systems |
| **Lifetime** | Very short without refresh | Long-lived API/private key or refresh token |
| **Exposure channel** | Tightly restricted log, read access removed | Public repo, public artifact, unauthorized third party |
| **Evidence of misuse** | Clean signals across reliable audit sources | Unusual API calls, privilege changes, data exports |
| **Revocation capacity** | Revoke endpoint and runtime checks exist | Long-lived self-contained tokens, broad signing keys, offline devices |
| **Identity role** | Test workload without real data | Break-glass, production CI/CD, admin/account owners |
| **Credential pairing** | Sender-constrained token, PoP key secure | Both token and corresponding private key leaked |

Teams may define **SEV1/SEV2/SEV3** tiers internally, yet **no fixed severity table fits every organization**. Tie tiers to **containment SLAs, owners/on-call, escalation paths, and required evidence**.

**No audit log showing attacker usage does not mean zero risk**: systems may lack logging, logs may have aged out, or the credential was used on an unmonitored endpoint.

## 9. Detecting Exposure Without Leaking Secrets Further

Detection sources may include:

- **Secret scanning** across commits, pull requests, Git history, artifacts, and container images within authorized scope.
- **DLP/redaction validation** in log ingestion, APM, traces, support portals, and ticket attachments.
- **Issuer/provider alerts**: new API keys spotted in unexpected locations or anomalous usage.
- **IAM anomaly detection**: principals invoking unusual actions/tenants, altering roles/trusts, minting tokens outside business hours.
- **Credential inventory drift**: unowned keys, overdue rotations, broad grants, non-compliant secrets.
- **Recipient security reports**: partner reporting receipt of a stray private key/token.
- **Endpoint posture**: lost user devices or discovery of insecure local credential storage.
- **JML reconciliation**: Leaver/Retired service with credentials still valid.

**Never verify a leaked token by calling production APIs arbitrarily.** Use **issuer metadata/introspection or secret inventory** within authorized scope, avoiding side effects and keeping secrets out of extra tools/logs.

### False Positives and False Negatives

A token-like string might be an **inactive test fixture**; conversely, custom tokens lacking known prefixes may slip past scanners. Combine **patterns, entropy, context, and issuer checks** properly. **Never paste suspected secrets into group tickets to discuss**; use redacted references and secure investigation channels.

## 10. Capturing Initial Evidence: Minimal Yet Traceable

When exposure is detected, document **what happened** without multiplying credential copies.

An evidence record should log:

1. `incidentId`, `detectionId`, source timestamp, and detection timestamp.
2. Detection channel: Git commit, CI job, log stream, support ticket, artifact, email…
3. **Safe locator**: repo/commit ID, log event ID, object/version, without the raw secret.
4. Credential type, issuer, **key ID/token reference if available**, owner, and target principal.
5. Start/window of exposure and how many users/automations had read access.
6. Active status, `expiresAt`, and revocation capability.
7. Effective privileges, audience, tenant, resource scope, and role/SoD risks.
8. Containment/revocation/rotation actions and authorized executors.
9. Anomalous usage signals, logging gaps, and cross-check sources.
10. Final state, readback/runtime proof, residual risk, owner/SLA.

**Use redacted identifiers** such as `keyId=key-742` or `fingerprintRef=hash-ref-17`. Even secret hashes require care: for low-entropy passwords/secrets, unsalted hashes aid offline guessing. Never make raw password hashes public identifiers.

### Chain of Custody

When formal forensics may be needed, preserve **evidence source, collector, timestamp, tool/version, and artifact integrity**. Store sensitive raw artifacts—only if strictly required—inside an **isolated investigative vault with strict access and retention**, never ordinary chat/tickets.

## 11. Response Playbook from Detection to Verification

```mermaid
flowchart TD
    D["Exposure detected"] --> T["Triage: credential type, validity, blast radius"]
    T --> I["Resolve issuer, principal, tenant, owner"]
    I --> C{"Credential could still be usable?"}
    C -->|Yes or Unknown| R["Contain: revoke/disable/deny; protect evidence"]
    C -->|Proven no| E["Document false positive or expired status"]
    R --> K["Issue replacement via trusted channel"]
    K --> U["Update dependencies and rotate safely"]
    U --> L["Invalidate old keys/tokens/sessions/trust"]
    L --> V["Readback and runtime negative tests"]
    V --> Q{"Any effective access remains?"}
    Q -->|Yes or Unknown| P["PARTIAL/UNKNOWN, escalation, compensating controls"]
    P --> R
    Q -->|No within verified scope| A["Audit, RCA, preventive controls and close"]
    E --> A
```

Steps are **not strictly sequential**. For high-impact admin credentials or signing keys, **containment must occur as soon as the target is identified**; never wait for a complete investigation before revoking.

### Key Gates

- **Triage** must confirm the credential belongs to the exact issuer/principal before blocking to avoid breaking unrelated services.
- **Containment** prioritizes stopping unauthorized use while noting production dependencies for safe replacement/isolation.
- **Rotation** issues new credentials and migrates consumers; **revocation** blocks old ones. These are distinct steps.
- **Verification** must check both **issuer state** and **resource API/PEP**; never trust ticket statuses alone.
- **Recovery** eliminates root causes so controllers/CI do not re-expose or re-provision old credentials.

## 12. Immediate Containment: Options by Credential Type

| Leaked Credential | Typical Containment | Additional Checks Needed |
| --- | --- | --- |
| API key/PAT | Revoke/disable exact key ID at issuer | Which consumers use it, sibling keys of owner, usage audit |
| Session cookie | Revoke server-side session/bump session generation | RP, IdP, PAM sessions, and standalone tokens |
| Refresh token | Revoke token/grant/family per server capabilities | Minted access tokens, replay, client scope |
| JWT access token | Revoke/introspection/denylist if supported, policy deny, or TTL | Which resource servers still accept it |
| OAuth client secret | Rotate secret, update client deployments | Existing access/refresh tokens and grants may survive |
| User password | Reset password, block risky logins, revoke sessions where needed | MFA recovery, password reuse, account changes |
| TLS/mTLS private key | Generate new keypair, swap cert, revoke/deny old key | CA trust, clients using old cert, linked tokens/roles |
| Signing key | Stop using old key, controlled verifier rollover | Signed tokens/assertions, trust scope, key IDs |
| Cloud key | Disable/rotate key/principal per provider | Temporary sessions, resource policies, privilege escalation |
| Database credential | Rotate, restrict network, terminate sessions | Connection pools, replicas, shared-account apps |

**Do not default to “disabling the entire account” for every API key leak** if revoking the individual key preserves healthy services. Yet for suspected account takeover or privileged credentials, **account-level containment** may be warranted by severity.

**Execute via authorized channels**—never feed leaked bearer secrets into debug APIs manually just to check them.

## 13. How Rotation, Revocation, Expiration, and Account Disabling Differ

| Action | Effect | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Rotate credential** | Creates/activates a new credential | Old credential is invalidated unless revoked/retired |
| **Revoke token/key** | Issuer or verifier rejects specific credential | All downstream access from that credential stops immediately |
| **Expire** | Credential ends per time policy | Stops abuse before the deadline |
| **Disable account** | Blocks account per platform capabilities | All RP sessions, JWTs, and direct grants close instantly |
| **Revoke session** | Invalidates app/PAM session | Refresh tokens or sessions on other systems are revoked |
| **Remove role/grant** | Withdraws principal entitlements | Credentials are rejected across all systems |
| **Rotate signing key** | Signs with new key | Tokens signed by old key are immediately rejected |
| **Remove trust binding** | Stops principal/workload getting new credentials via trust | Issued temporary credentials lose validity immediately |

### Production Rotation Sequence

Revoking the sole secret of a live payment service abruptly can cause outages. For triaged risks lacking active emergency exploitation, workflows may **stage new secret → deploy/verify consumers → revoke old secret → negative test**.

**When unauthorized use is imminent, reverse the order:** revoke/block immediately and recover via controlled replacements. Risk severity governs the trade-off between safety and uptime.

## 14. Exposed OAuth Access Tokens: Audience, Scope, and TTL

An **OAuth access token** tells resource servers an authorization grant was approved. For **self-contained JWTs**, resource servers check signature, issuer, audience, expiry, and claims **without calling back to the issuer per request**.

To triage a leaked access token, determine:

- `iss`: which authorization server issued it?
- `aud`: which resource server is it intended for?
- `exp` / `nbf` / `iat`: validity window?
- `sub`, `client_id`, tenant, or principal reference if present: which actor?
- Scopes/roles/permissions: which actions are permitted?
- Does the token have a `jti`/reference for revocation or correlation?
- Bearer or **sender-constrained** with mTLS/DPoP?
- Do resource servers check revocation state, entitlement version, or signature-to-`exp` only?
- Are sibling tokens tied to the same grant/client/session?

**A JWT with 45 minutes left on `exp` is not invalidated by deleting it from logs.** If resource servers lack instant revocation, apply **deny policies, token generation/session versions, shorter TTLs, or principal/resource blocks** per system while logging the residual access window.

### Never Confuse ID Tokens with Access Tokens

**OIDC ID tokens** are issued for clients/RPs to verify OIDC authentication events. They **are not valid bearer credentials for calling arbitrary APIs**. If an app accepts ID tokens as access tokens without checking audience/purpose, fix that design defect alongside handling the exposure.

## 15. Refresh Tokens, OAuth Grants, and Token Families

**Refresh tokens** are particularly sensitive because they obtain **new access tokens** without user re-login, subject to issuer constraints. With **refresh token rotation**, each valid use yields a new refresh token and invalidates the prior one per policy.

When a refresh token leaks:

1. Identify **issuer, client, grant/session, and subject** from trusted metadata.
2. Revoke the refresh token, grant, or **token family** per capability; never just delete from client storage.
3. Identify access tokens already minted from that grant and whether they stay valid.
4. Inspect issuance audits for **reuse** signals or anomalies.
5. Block further refreshes or enforce reauthentication/step-up where policy dictates.
6. Check if OAuth client secrets, redirects/callbacks, or devices were also affected.
7. Reconcile resource APIs, tenants, and actual roles.
8. Record limitations if the authorization server cannot revoke per token/grant.

**Never assume every OAuth deployment enforces refresh-token rotation or reuse detection.** Check issuer capabilities and client types; some M2M Client Credentials implementations never issue refresh tokens.

### When Refresh Tokens Live in Browser Apps

If an SPA stores refresh tokens inside JavaScript's reach, XSS enables abuse. Prefer a **BFF keeping tokens server-side** or an alternative client model with suitable rotation/sender constraints. Never treat `localStorage` as a “secret vault” merely because it isn't shown in UI.

## 16. Exposed Session Cookies and Session Hijacking

**Session cookies** typically act as RP bearer secrets. Anyone holding the cookie can hijack an active session **without knowing the password**, unless extra bindings, risk checks, and revocations apply.

| Step | Safe Action |
| --- | --- |
| Identify session | Use server-side `sessionRecordId`/lookup key; never paste raw cookies |
| Identify actor | Trusted identity ID, tenant, app, device metadata |
| Containment | Revoke specific session or all sessions by risk tier |
| Cookie cleanup | Issue expired `Set-Cookie` matching name/path/domain on client where possible |
| Related grants | Check IdP sessions, refresh tokens, delegated API access |
| Runtime test | Replay test in sandbox or verify server session lookup Denies |
| Investigation | Audit actions since exposure timestamp; inspect resource scope |
| Prevention | `Secure`, `HttpOnly`, `SameSite`, CSRF/XSS controls, redaction |

**Clearing browser cookies alone never invalidates copied tokens.** The server must revoke; signed stateless cookies require short lifetimes, denylists/session versions, or equivalent defenses.

### XSS and CSRF

- `HttpOnly` reduces direct JavaScript cookie reads, **yet same-origin XSS can still dispatch authenticated requests**.
- `SameSite` mitigates certain CSRF vectors, **yet does not replace CSRF tokens/Origin checks**.
- Never put session IDs in URLs, logs, or telemetry; those values can be copied and replayed.

## 17. Exposed Passwords vs. Exposed Password Hashes: Two Distinct Problems

**Plaintext passwords** and **password hashes** carry different risk profiles:

- **Plaintext password leaked:** can be used directly to attempt logins on that app and anywhere the user **reused the password**.
- **Password hash database leaked:** attackers may attempt offline cracking depending on algorithm, salt, cost factor, and password strength. Hashes **are not plaintext copies**, yet remain sensitive assets needing protection and potential emergency action.
- **Password reset token leaked:** may allow password resets within scope, duration, and token mechanics; revoke tokens and inspect account changes.

### Response Steps to Consider

1. Classify **the exposed data type** and affected account population.
2. Secure forensic data, close the leak path, and inspect logs/access.
3. For high-risk plaintext/password reuse: reset credentials and revoke sessions where appropriate.
4. For hash exposure: evaluate **Argon2id/scrypt/bcrypt/PBKDF2** configuration and password hygiene; trigger user notifications and resets per incident/policy decisions.
5. Inspect MFA, recovery methods, trusted devices, sessions/refresh tokens, and account changes.
6. Curb credential stuffing via rate limits, login anomaly detection, password reuse policies, and MFA.
7. Never log new passwords or reset tokens during support interactions.

**Never ask users to email or chat their current password to “verify” an incident.** Use authenticated password reset/recovery flows and store metadata-only evidence.

## 18. API Keys, PATs, and SaaS Integration Secrets

**API keys** and **Personal Access Tokens (PATs)** are often long-lived and used in CI scripts, cron jobs, IDEs, or vendor integrations. High risks emerge when:

- Keys hold broader privileges than the automation requires.
- Keys belong to **individual users** and survive Mover/Leaver.
- One key is shared across many services, obscuring ownership and scope.
- Keys sit in pipeline variables readable by untrusted jobs.
- Tokens land in logs, request URLs, artifacts, or support tickets.
- Keys lack expiry, rotation schedules, or inventory.

### Handling Workflow

- Identify **issuer, key ID, subject, permissions, and usage locations**.
- Block/revoke old keys per severity; create **narrowly scoped** replacements if needed.
- Migrate consumers to secret manager/references; never embed in source.
- Audit all jobs/repos using shared keys and standardize ownership.
- Read back issuer to confirm old key disabled; test safely in scope.
- Evaluate **migrating to managed identity or workload federation** to eliminate static secrets.

**Never swap the key in a CI variable and call it done** if the old PAT stays active in the SaaS app. The issuing system must confirm revocation of the old credential.

## 19. Private Keys, Certificates, SSH, and Signing Keys

Leaked private keys can have deeper impact than short-lived bearer tokens because they allow **proving identity ownership or forging signatures** across a trust domain.

| Key Type | Exposure Consequences | Primary Remediation |
| --- | --- | --- |
| **TLS server private key** | Endpoint impersonation under matching trust | Rekey, issue new cert, deploy to endpoints, revoke old cert per policy |
| **mTLS client private key** | Service impersonation calling APIs | Rekey, block old identity/cert at peers, review linked roles/tokens |
| **SSH private key** | Host/repo access while public key trusted | Remove authorized/deploy keys, create new key, inspect host sessions |
| **JWT signing key** | Forging tokens accepted by trusting verifiers | Controlled removal of old trust, key rollover, audit issued tokens |
| **Code-signing key** | Signing malicious artifacts | Revoke/roll key, check provenance and published artifacts |
| **CA private key** | Minting fraudulent certificates across trust domain | Severe PKI incident; CA replacement/trust rollover and broad investigation |

### Renewal Does Not Replace Rekeying

A new certificate **reusing a leaked private key** fails to eliminate impersonation. On suspected compromise, generate a **new keypair**, issue a fresh cert, deploy to endpoints, and revoke/update old trust per PKI policy.

### Distinguishing Public Certificates

A `server.crt` file may hold only the **public certificate**; `server.key` typically holds the private key needing protection. Do not immediately declare “TLS private key leaked” simply because a public certificate appears in a repo. Inspect **format and contents with safe internal tooling** without spreading keys.

## 20. OAuth Client Secrets and Confidential Clients

An **OAuth confidential client** can authenticate to an Authorization Server (AS) via client secret, `private_key_jwt`, or mTLS. When a **client secret leaks**, attackers can **impersonate the client** in flows where the secret suffices, though impact depends on grant types, redirect URIs, client policies, and other proofs.

Check:

- `clientId`, tenant/issuer, permitted grants, token endpoint.
- Does it use **client credentials** to fetch application-role access tokens?
- Is the secret shared between dev/prod or multiple apps?
- Does the AS support multiple concurrent secrets for rollover?
- Are existing access/refresh tokens affected by secret rotation?
- Which APIs/resource servers trust tokens issued for this client?
- Can you migrate from static secrets to `private_key_jwt`/mTLS/workload identity?

**Rotating a client secret does not automatically invalidate already-issued access or refresh tokens.** If token compromise is suspected, handle grants/tokens/sessions at the AS and resource servers, not just client auth credentials.

## 21. Cloud Temporary Credentials and Workload Federation

**Cloud IAM** and workload federation cut down static secrets, yet risks remain via temporary credentials or **overly permissive trust policies**.

### Three Distinct Entities

1. **Source workload identity:** e.g., CI job, Kubernetes service account, VM workload.
2. **Federation/trust binding:** who may use which issuer, subject, audience, and conditions to assume the target principal.
3. **Target role/permission policy:** which actions/resources the principal can access once holding a token.

A validly signed OIDC assertion with the wrong `aud` or an out-of-allowlist `sub` **must be rejected**. Never configure a wildcard across every repository/branch/namespace just for fast federation setup.

### When Temporary Credentials Leak

- Identify role session, `expiresAt`, issuer, source workload, audience, and target.
- Block risky actions via deny policies/resource controls where urgent and possible.
- If the trust source was compromised, **narrow or disable trust** to stop further minting.
- Inspect the issuing job/pod/process, artifacts, and logs for secret remnants.
- Reconcile role assignments, resource policies, and effective access.
- Monitor until all related tokens/sessions expire or are blocked by policy.

**Deleting trust does not always invalidate already-issued temporary credentials.** Assess provider capabilities for session revocation, deny policies, or role/session generation bumps; state limitations honestly instead of promising “instant revoke.”

## 22. Secret Managers, KMS, and Secret Lifecycle Governance

**Secret managers/Vaults** govern storage, issuance, and rotation, yet **cannot stop a workload from printing secrets to logs**.

Principles:

| Capability | What Should Exist | Mistakes to Avoid |
| --- | --- | --- |
| **Central storage** | Encryption, auditing, access policies | Copying secrets into unmanaged configs/files |
| **Scoped retrieval** | Workload identities read only needed secrets | `readAllSecrets` for every service |
| **Dynamic credentials** | Short-lived/leased DB creds where supported | Treating leases as permanent rights |
| **Rotation** | Updates issuer/target and consumers | Changing Vault value while DB still accepts old password |
| **Versioning** | Policy-bound overlap for current/previous versions | Keeping previous versions active indefinitely |
| **Revocation** | Closes leases/credentials at source | Deleting only the Vault reference |
| **Audits and alerts** | Tracks who read which secret from which workload | Logging raw secret values |
| **Break-glass** | Emergency workflow with SoD, expiry, post-review | Shared admin accounts with zero attribution |

### Secret References Are Not Secrets

Values like `vault://billing/invoice-api/db` are **references**, though they can disclose internal architecture and merit access controls. Log references in IaC or logs only if your threat model allows; never equate references with plaintext passwords.

### Secret Zeroization and Copies

Deleting a Secret in one store **does not wipe copies** in Pod memory, logs, backups, container layers, or built artifacts. Scope **distribution channels likely holding old copies** and apply appropriate retention/revocation.

## 23. CI/CD, Source Control, and Git History

Credential exposure in pipelines is especially common because **CI holds deployment rights, registry read access, and cloud API permissions**.

### Pre-Release Controls

- **Never hardcode** client secrets, deploy keys, PATs, or cloud access keys.
- Run secret scanning at pre-commit and CI, with false-positive workflows.
- Restrict **which jobs/workflows** access secrets; untrusted PRs/forks must never receive production secrets.
- Use **OIDC workload federation** or managed identities where possible, binding issuer/subject/audience/environment.
- Never enable `set -x`/debug logging on commands capable of printing secrets.
- Never dump env vars, HTTP headers, or full configs into build logs.
- Scan Docker layers, source maps, cached artifacts, and state files.
- Require dedicated code reviews on changes to IAM trust/permissions or secret scopes.

### Once a Secret Is Committed

**Typical priority order:** assess risk → **revoke/rotate credential at issuer** → fix source/config → inspect repo history/artifacts → verify old credential fails → add guardrails.

Removing the secret line in a fresh commit **does not purge copies in history, forks, clones, caches, or artifacts**. Rewriting Git history per policy is a **hygiene step to shrink repository persistence**, not a substitute for revocation; coordinate carefully since it rewrites commit hashes and collaborator workflows.

### Never Paste Secrets into Issues to Get Help

An issue saying “here is the leaked key, please delete it” **creates another copy**. Use incident IDs, safe locators, and private security channels; put only redacted details in general tickets.

## 24. Logging, Tracing, Error Reporting, and Sensitive Data

Logs are an overlooked leak channel because observability tools routinely capture **headers, request bodies, query strings, and exceptions**.

| Telemetry Source | Data to Redact | Control Strategy |
| --- | --- | --- |
| HTTP access logs | `Authorization`, cookies, token query params | Header denylists, safe URL logging |
| Error traces | Full request/response payloads | Field allowlists, pre-export redaction |
| APM spans | OAuth tokens, DB URIs with passwords | Attribute sanitization and sampling |
| CI command output | Env vars, secret CLI flags | Secret-safe command patterns, masking |
| Support dashboards | Session IDs and reset links | Access controls, temporary redacted views |
| Crash dumps | Process memory holding keys/tokens | Limit generation, tight permissions, retention |
| Audit logs | Secret values mixed into event metadata | Log IDs/key references, never raw bearers |
| Proxy/gateway debug | Headers and mTLS client material | Time-bounded debug, protected logs, auto-purge per policy |

**Redaction should occur before telemetry enters ingestion pipelines**; masking in UI dashboards leaves raw values exposed in underlying archives.

### Safe Event Example

```json
{
  "eventType": "CREDENTIAL_EXPOSURE_DETECTED",
  "incidentId": "inc-2026-117",
  "credentialRecordId": "cred-742",
  "credentialType": "OAUTH_ACCESS_TOKEN",
  "issuerRef": "idp-prod-01",
  "ownerRef": "svc-billing-worker",
  "locationRef": "ci-job-48012/log-line-ref-55",
  "detectedAt": "2026-11-23T02:25:00Z",
  "tokenValueStored": false,
  "initialStatus": "TRIAGE"
}
```

IDs and timestamps above are **illustrative**; no real bearer token appears in the payload. For formal investigations, store source references and integrity evidence in a separate store rather than exposing raw logs to every reviewer.

## 25. IdP/SSO, SCIM, and RBAC/ABAC in Exposure Handling

**IdPs** issue or manage auth sessions/credentials; **SSO** connects users to apps; **SCIM** typically syncs Users/Groups; **RBAC/ABAC** constrains allowed actions. Exposures impact each layer differently.

| Component | Can Help With | Does Not Automatically Guarantee |
| --- | --- | --- |
| **IdP** | Revoking login sessions, resetting authenticators, blocking accounts | SP/RP apps closing all local sessions |
| **OIDC/OAuth AS** | Revoking grants/tokens, rotating client secrets, token policies | Self-contained RS JWTs failing if signature-only checked |
| **SSO RP/SP** | Revoking local sessions/cookies, app access | IdP sessions and other SaaS sessions also revoked |
| **SCIM** | Disabling Users, removing Group memberships via provider | A universal endpoint revoking all OAuth tokens |
| **RBAC** | Removing principal roles/entitlements | Credentials marked revoked at issuer |
| **ABAC/PBAC** | Denying by tenant, resource, status, risk | PEPs evaluating new policies if caches stay stale |
| **PAM/PIM** | Terminating privileged sessions, removing eligibility/activations | Direct cloud/admin grants outside PAM disappearing |
| **IGA/Access review** | Computing desired access, verifying provenance, auditing | Reviewer decision meaning remediation finished |

**Key takeaway:** after revoking credentials, roles may remain; after revoking roles, tokens may remain usable if APIs fail to re-evaluate privileges. Incident response must address **both authentication material and authorization state**.

### SCIM Example

If a Leaver is disabled via SCIM, that blocks user access per provider policy. Yet **there is no universal SCIM API to “revoke all access tokens everywhere.”** Build dedicated logout/session/token revocation integrations and reconcile app/direct grants.

## 26. Credential Exposure in Joiner

During **Joiner**, new credentials may be created prior to start dates or workload launch.

Risks:

- Time-bounded invitation/reset links sent to the wrong person.
- Initial passwords saved inside internal tickets/emails.
- Client secrets issued pre-release and shared across multiple teams.
- Bootstrap admin accounts left active post-onboarding.
- Identity-proofing documents sent to locations lacking proper retention.
- Email-based SSO JIT mapping attaching the wrong person.
- CI jobs receiving production credentials before role-owner approval.

**Mitigation:** isolate invitation/activation transactions from full sessions, enforce tight expiry and minimal scope on credentials, proof identities against authoritative sources, and block usage prior to `effectiveAt`. If onboarding is canceled, **revoke invitations, accounts, secrets, pending grants, and any issued tokens/sessions** per policy.

**A Joiner authenticating cleanly does not grant admin roles**; rights must derive from IGA/role catalogs and SoD.

## 27. Credential Exposure During Mover and Leaver

**Mover** and **Leaver** often uncover long-lived credentials lacking clear owners or sitting outside central governance.

### Mover

When switching roles, principals may retain:
- Personal PATs used for old repos or CI jobs.
- SSH/deploy keys or API keys from prior projects.
- Directly granted cloud/DB roles.
- Refresh tokens/sessions from previous apps.
- Credentials stored in the old team's shared password manager.

**Changing an HR manager or removing an IdP group doesn't catch everything.** Inventory credentials, confirm current entitlements, revoke unneeded grants, rotate shared credentials on ownership change, and enforce SoD.

### Leaver

Once HRIS confirms Leaver:
1. Disable/block new logins at IdP and local systems per policy.
2. Revoke sessions, refresh tokens, PATs, SSH keys, and API keys **tied to that person**.
3. Remove RBAC/ABAC entitlements, SCIM groups, direct grants, and PAM eligibility/active sessions.
4. Transfer owners of surviving valid workloads; review secrets that person managed.
5. Reconcile API/target states, verify residual tokens/credentials, and track SLAs.
6. Block **late provisioning** from stale events/queues re-granting access.
7. On Rehire, apply new lifecycle generations and role policies; **never restore historical credentials/tokens**.

**Human owner Leaver differs from Service Retired.** Do not delete a production service account just because its creator left; ensure the service gets a new owner, safe credential custody, and zero lingering personal access from the departed user.

## 28. Guest, Contractor, Partner, and Cross-Tenant Exposure

A B2B guest may authenticate via Organization A's **home IdP** while accessing Organization B's resources. Exposure can happen on either side.

For instance, a contractor's token for B's API gets pasted into A's support ticket. Resource-owning Organization B must:
- Identify token issuer, audience, and scope within B's tenant/resources.
- Revoke local guest tokens/sessions or block access at resource servers where feasible.
- Check B's internal sponsor/contract and privilege end dates.
- Coordinate notifications via approved channels, **never re-sending raw tokens**.
- Reconcile privileges at B even if home account A stays active.
- Check anomalous events per applicable security/privacy regulations.

**Never assume the home IdP can revoke all RP tokens or local app sessions in the resource organization.** Both parties must understand responsibility boundaries and coordination paths.

## 29. Service Accounts and Machine Identity Credential Exposure

For **non-human identities (NHIs)**, credential exposure frequently involves automation, containers, CI/CD, secret managers, and federation.

| Issue | Impact | Approach |
| --- | --- | --- |
| Service account shared across apps | Cannot isolate leak to one workload | Separate principals, roles, owners |
| Long-lived API key in container image | Secret replicated across deployments | Revoke and migrate to secret manager/federation |
| Unauthorized reads of Kubernetes Secrets | DB/API credentials exposed | RBAC, encryption, secret access audits, rotate at source |
| mTLS private key in debug dump | Workload impersonation risk | Rekey, cert renewal/revocation, peer trust checks |
| Overly broad CI federation trust | Unapproved jobs can mint credentials | Tighten issuer/subject/audience conditions |
| Workload owner resigns | Unclear credential custody | Transfer owner, review rotation and roles |
| Service retired | Controller keeps minting tokens | Remove trust/registration, roles, scheduled jobs |
| Secret inside metrics labels | Credential exposed via observability | Redact at source, restrict telemetry |

A workload with **ultra-short-lived tokens** stays high risk if an attacker **can continuously mint new tokens** by controlling the source issuer/trust. Waiting for token expiration will not fix the root cause; remediate **issuance paths and assume-role permissions**.

## 30. PAM, Break-Glass, and Privileged Credential Exposure

If exposed credentials involve **admin accounts, production deploys, vault roots, CI signing, or break-glass**, evaluate impact in terms of **privileges and escalation paths**, unlike ordinary read-only tokens.

Questions to answer:

1. Which direct permissions does the credential hold, including resource-policy grants?
2. Can it create users/service principals, assign roles, or alter policies?
3. Can it read secrets to obtain stronger credentials?
4. Can it disable logs, alerts, backups, or SoD controls?
5. Are **eligible** and **active** privileged roles/sessions currently open?
6. Can the credential mint/assume another temporary admin role?
7. Does it bypass PAM via direct grants?
8. Were break-glass accounts properly custody-controlled/shared?
9. Can Security on-call **terminate sessions and block resource actions** within SLA?
10. How must suspicious changes prior to containment be reviewed?

### Break-Glass Needs Recovery Viability

Do not destroy recovery capability by deleting every break-glass credential **without a valid replacement**. On suspected leaks, rotate credentials/trusts securely, restrict access holders, test recovery per playbook, and audit every action.

**Never let a user-entered “emergency” reason code self-grant admin rights.** Privileged containment/recovery actions require authorized actors and independent audit trails.

## 31. Residual Access: Why Revoking May Still Leave Paths Open

In distributed systems, **“revoked” at the issuer** does not guarantee **“all requests rejected” at applications**.

```text
T0  Exposure detected
T1  Incident response decides revoke
T2  IdP/issuer marks credential or grant revoked
T3  RP/target removes sessions, role bindings or cached access
T4  API/PEP no longer permits action with compromised credential
T5  Reconciliation verifies relevant paths and records limitations
```

The **T2 → T4** gap can exist because:
- Self-contained JWT remains unexpired and resource server lacks introspection.
- Independent refresh/access tokens or RP sessions remain unrevoked.
- Role or entitlement caches haven't invalidated.
- Temporary cloud role sessions remain active.
- Revoked mTLS certificates aren't checked via CRL/OCSP/deny lists by peers.
- Resource policies/direct grants keep access open despite group removal.
- Multi-region/replicas exhibit eventual consistency.
- Old WebSocket/DB connections remain open.

### Conclusions Must Match Verified Scope

**`REVOKED_AT_ISSUER`**, **`TOKEN_EXPIRED`**, **`ROLE_REMOVED`**, **`SESSION_TERMINATED`**, and **`RUNTIME_DENIED`** are distinct pieces of evidence. Never substitute a single `closed=true` flag for all of them.

If a target lacks readback/runtime testing capabilities, record **`UNKNOWN/PARTIAL`**, an owner, a deadline, and risk-based compensating controls. Never assert “all access blocked” after probing just one API endpoint.

## 32. State Machine for Handling a Credential Exposure

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGING: Resolve token type and owner
    TRIAGING --> FALSE_POSITIVE: Proven non-secret/inactive fixture
    TRIAGING --> CONTAINMENT_REQUIRED: Valid or uncertain exposure
    CONTAINMENT_REQUIRED --> CONTAINED: Revoke/deny/disable
    CONTAINMENT_REQUIRED --> PARTIAL: Issuer unavailable / critical dependency
    CONTAINED --> ROTATING: Replace and distribute safely
    ROTATING --> VERIFYING: New credential ready, old retired
    PARTIAL --> CONTAINMENT_REQUIRED: Escalation/remediation
    VERIFYING --> VERIFIED: Negative tests + scope checks pass
    VERIFYING --> PARTIAL: Residual access or evidence gap
    VERIFIED --> CLOSED: RCA and prevention complete
    FALSE_POSITIVE --> CLOSED: Classification and evidence complete
    CLOSED --> [*]
```

This is an **illustrative workflow model**. `CONTAINED` only confirms actions executed per criteria, **not `VERIFIED`** if old tokens can still be accepted by APIs.

Separate these state fields:

| Field | Example | What Must Be Explained |
| --- | --- | --- |
| `exposureState` | `CONFIRMED_EXPOSURE` | Which boundaries did the secret cross? |
| `issuerState` | `REVOKED` | Does the issuer reject old/new credentials? |
| `rotationState` | `NEW_ACTIVE` | Which consumers migrated to the new credential? |
| `authorizationState` | `PARTIAL` | Do any resource paths/roles still Permit? |
| `investigationState` | `NO_MISUSE_OBSERVED` | Do audit gaps prevent certainty? |
| `incidentState` | `VERIFYING` | Which steps remain open? |

**`NO_MISUSE_OBSERVED` does not mean `NO_MISUSE_OCCURRED`.** The first describes what defined log sources showed; the second makes a broader claim often lacking proof.

## 33. Pseudocode: Triage and Remediation of Exposure

The pseudocode below illustrates **separating investigation, containment, and verification**, not APIs of a specific product.

```text
handleCredentialExposure(detectionEvent):
    require trustedDetectionSource(detectionEvent)
    incident = incidentLedger.createOrGetByCorrelation(detectionEvent.id)

    metadata = secretRegistry.resolveBySafeReference(
        detectionEvent.credentialReference
    )
    if metadata == UNKNOWN:
        incident.mark("IDENTITY_UNRESOLVED")
        escalateToSecurityTriage(incident)
        return BLOCKED_NEEDS_IDENTIFICATION

    require metadata.issuerId and metadata.ownerId
    scope = policyEngine.assessBlastRadius(
        type=metadata.credentialType,
        principal=metadata.principalId,
        tenant=metadata.tenantId,
        effectiveRoles=entitlementGraph.read(metadata.principalId),
        trustBindings=trustRegistry.read(metadata.principalId),
        expiresAt=metadata.expiresAt
    )

    incident.recordSanitizedEvidence(metadata, detectionEvent, scope)
    if verifiedFalsePositiveOrProvenInvalidBeforeExposure(metadata):
        return closeWithEvidence(incident, "FALSE_POSITIVE_OR_NO_LIVE_SECRET")

    incident.mark("CONTAINMENT_REQUIRED")
    securityPolicy.authorizeContainmentActor(incident, scope)

    containment = issuerAdapter.revokeOrBlockByReference(
        metadata.issuerId,
        metadata.credentialRecordId,
        scope
    )
    incident.recordOperationIdAndOutcome(containment)

    if containment.isIncompleteOrUnknown():
        applyApprovedCompensatingControls(scope)
        escalateOwnerWithDeadline(incident)
        incident.mark("PARTIAL")

    replacement = credentialManager.issueScopedReplacement(
        metadata.ownerId, metadata.principalId,
        currentPolicyFor(metadata.principalId)
    )
    dependencyManager.deployReplacementSafely(replacement)
    dependencyManager.verifyConsumers(replacement)

    observed = issuerAndTargetObservers.readCurrentState(
        principal=metadata.principalId,
        includeSessions=true,
        includeRoleBindings=true,
        includeTrustPaths=true
    )
    runtime = authorizedVerifier.runSafeNegativeTests(
        metadata.principalId, scope
    )

    if observed.oldCredentialInvalid() and
       runtime.noUnauthorizedAccessInVerifiedScope():
        incident.mark("VERIFIED")
        require rootCauseAndPreventiveActionsRecorded(incident)
        return closeWithAudit(incident)

    incident.mark("PARTIAL_OR_EVIDENCE_GAP")
    return escalateOwnerWithDeadline(incident)
```

**Note:** the pseudocode assumes adapters support matching actions, yet in practice **issuers, secret managers, and target resources may not support atomic revocation**. If an exposed credential holds very high privileges, **contain before finishing every inventory step** per incident policy. And if detection lacks a reliable reference, investigate safely—**never auto-revoke an account based on similar names**.

### Idempotency

One alert may fire repeatedly across CI, Git scans, and log scans. Incident correlation/operation IDs prevent **multiple conflicting rotations**. However, if the same credential leaks in a **new channel**, update **blast radius, exposure timing, and audience** rather than silently suppressing duplicates.

## 34. Auditing, Timelines, and Effectiveness Evidence

A strong incident report links **credential → principal → permissions → exposure location → response actions → actual resource state**.

| Group | Data to Retain |
| --- | --- |
| Detection | Incident/detection IDs, `firstSeen`/`lastSeen`, detector, source locator |
| Credential | Type, issuer, key ID/reference, version, expiry, zero plaintext |
| Identity | Identity/service ID, tenant, owner, lifecycle generation |
| Exposure | Repo/log/artifact, public/private scope, duration, read-access population |
| Authorization | Roles, direct grants, resource scope, ABAC conditions, privilege paths |
| Containment | Actor, reason, issuer operation ID, block/revoke timestamps |
| Rotation | How new secret was issued, where consumers migrated |
| Sessions | Affected access/refresh tokens, RP/IdP/PAM sessions |
| Target observed | Role/policy readbacks, credential state, runtime Permit/Deny |
| Investigation | Audit log window, observations, limitations |
| Remediation | Root cause, owner, deadline, preventive controls |
| Integrity/privacy | Artifact references, access logs, retention, hashes where applicable |

### Illustrative Timeline

```text
09:10  CI job accidentally logs OAuth access token
09:13  Scanner detects token-like value and raises incident
09:15  Security confirms issuer, principal, audience and validity
09:16  Containment: token/grant revoked or resource deny applied
09:18  Workload receives replacement token by secure mechanism
09:20  CI logging config fixed; historical log access restricted
09:22  Resource API negative verification within authorized scope
09:25  Audit review starts for possible use since 09:10
10:00  Incident status: VERIFIED or PARTIAL with remaining risks
```

Timestamps are **hypothetical**, not mandatory SLAs. If an ultra-short-lived token expired by 09:16, that cuts replay risk, yet you must still inspect **sibling tokens in the grant**, refresh tokens, issuing credentials, and actions already executed.

**Never paste raw tokens into incident reports as “proof.”** Retain originals strictly inside authorized forensic stores when necessary; operational/learning views must remain redacted.

## 35. Metrics, Alerting, and Post-Incident Controls

| KPI | Question |
| --- | --- |
| **Time to detect (TTD)** | How long from secret appearing to alert firing? |
| **Time to contain (TTC)** | How long until issuer/PEP stops accepting the credential? |
| **Effective revocation latency** | How long until target runtime Denies? |
| **Live exposed credentials** | How many credentials were still active upon detection? |
| **Privileged exposure count** | How many leaks involved cloud/PAM/signing keys/admin? |
| **Unowned credential count** | How many keys/secrets lack known owners? |
| **Stale PAT/API key backlog** | Long-lived keys without rotation/usage evidence? |
| **Hardcoded secret recurrence** | Which repos/builds repeatedly leak secrets? |
| **Secret masking coverage** | Do logs/traces/artifacts mask required fields per policy? |
| **Residual access backlog** | Are `PARTIAL/UNKNOWN` cases left unresolved? |
| **Credential migration progress** | Workloads moved off static secrets to federation/managed identity? |
| **Leaver credential residuals** | Departed staff keeping invalid PATs/sessions/SSH keys? |
| **Incident closure evidence coverage** | Share of cases with issuer status + target readback + audit? |

Do not optimize purely on **alert volume**: noisy scanners with high false positives degrade triage. Track **detection precision, time-to-containment, and actual residual access** by risk tier.

### Alerts Must Reach the Right Owner

If the service owner left or the app catalog is stale, emailing old addresses stalls containment. Credential inventories need **backup owners, on-call groups, and escalation paths**. For admin/signing keys, notify Security/PKI/PAM on-call per incident policy.

## 36. Credential Exposure Safety Test Matrix

Use only **test credentials with zero production access**, synthetic resources, and sandbox issuers during exercises. Never test leaked tokens against APIs outside authorized scope.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| CE-01 | Test token appears in CI log | Scanner detects and opens incident without logging raw value |
| CE-02 | Fake token-like string with no issuer | Classified false positive with evidence; no mistaken revocation |
| CE-03 | Token already expired prior to exposure | Scope/expiry recorded; sibling grants checked |
| CE-04 | Active access token exposed | Revoked/denied or blocked within SLA per target capability |
| CE-05 | Unexpired JWT without introspection | Residual window detected/mitigated |
| CE-06 | Refresh token exposed | Family/grant revoked per capability and issuance audited |
| CE-07 | Sender-constrained token exposed without PoP key | Risk triage distinguishes bearer vs. PoP |
| CE-08 | Wrong-audience access token sent to another API | API rejects |
| CE-09 | ID token used instead of access token | Resource server rejects |
| CE-10 | Session cookie exposed | Server-side session revoked; copied cookie unusable |
| CE-11 | Browser clears cookie yet backend fails to revoke | Test catches residual session |
| CE-12 | Leaver user retains active RP session | JML revocation/PEP Deny within SLA |
| CE-13 | Mover removes role yet JWT claim stays stale | Runtime enforcement blocks old privilege |
| CE-14 | Rehire shares email with new lifecycle generation | Old credentials/sessions do not revive |
| CE-15 | User plaintext password in ticket | Reset/revoked, leak path cleaned, audited |
| CE-16 | Password hash dump exposed | Triaged distinctly from plaintext; hash config and user response evaluated |
| CE-17 | OAuth client secret leaked | Rotated at AS and surviving tokens/grants checked |
| CE-18 | Personal PAT in CI job | Revoked and migrated to dedicated service identity |
| CE-19 | Key removed from Git HEAD yet stays in history | Detector flags; revocation verified |
| CE-20 | Secret in older image layer | Image scan catches and revokes/cleans artifacts |
| CE-21 | Token in URL query/trace | Redacted + URL bearer transport eliminated |
| CE-22 | Masked in UI yet raw logs keep secret | Log storage audit flags FAIL |
| CE-23 | Service API key shared across two environments | Inventory flags coupling and requires separation |
| CE-24 | Cloud key leaked while temporary sessions remain | Residual access checked/denied appropriately |
| CE-25 | Overly broad wildcard federation trust | Policy lint/blocks minting outside intended workloads |
| CE-26 | TLS private key exposed | Rekeyed/cert replaced/revoked; key never reused |
| CE-27 | CA/signing key suspected leaked | Trust-wide incident escalated and key rolled over |
| CE-28 | Retired service controller still mints tokens | Blocked by trust/registration policy |
| CE-29 | Secret manager rotated yet old DB password remains | Target test reports PARTIAL |
| CE-30 | SCIM disables User yet RP tokens survive | Never report VERIFIED while runtime Permits |
| CE-31 | PAM role revoked yet privileged session active | Session terminated or residual access recorded |
| CE-32 | Guest home IdP active yet tenant B contract ended | B's resources block access |
| CE-33 | Incident alert fires repeatedly | Idempotent correlation, no conflicting rotations |
| CE-34 | Credential references share display name across tenants | Does not revoke wrong principal |
| CE-35 | Target API times out during revocation | Readback executed; do not assume pass or fail |
| CE-36 | Old key re-introduced by GitOps config | Reconciliation detects/re-blocks |
| CE-37 | System lacks token revocation API | Evaluates TTL, deny policies, residual SLA |
| CE-38 | Audit shows no misuse yet logging is sparse | Notes observation limits rather than claiming none occurred |
| CE-39 | Raw secret appears in audit evidence | DLP/redaction test FAILS |
| CE-40 | Revoked yet another resource policy still Permits | Effective access not VERIFIED |
| CE-41 | Service key holds permission to assume admin | Blast-radius model spots privilege chaining |
| CE-42 | Owner Leaver while production workload needed | Ownership transferred; credentials handled safely without blind deletion |

**Test outcomes:** `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, and `BLOCKED_ENVIRONMENT`. A test verifying only that a scanner caught a secret does not prove **the credential was invalidated at issuer and target**. Test **detection**, **containment**, **credential replacement**, **authorization/runtime denial**, and **auditing** separately.

## 37. End-to-End Walkthrough: OAuth Token Leaked in CI/CD Logs

A company runs the `invoice-sync` service on Kubernetes. The service uses OAuth access tokens to push invoice results to an internal reporting API. The token carries audience `reporting-api`, role `report:write` in tenant VN, and a short TTL; a CI pipeline uses a dedicated client credential to obtain tokens during integration tests.

### Phase A — Detection

At 09:10, a CI debug step prints full HTTP request headers, including `Authorization: Bearer ...`. Logs go to an observability store readable by unrelated teams. A secret scanner flags the structured token string; Security receives a **detection event** with pipeline run ID and log locator, **without sending the raw token in the alert**.

### Phase B — Triage

From issuer metadata/secret registry and CI context, Security ties the token to `svc-invoice-sync`, audience `reporting-api`, tenant VN, with future `exp`. The incident is flagged **potentially valid credential exposure**; there is not yet enough evidence to say an attacker used the token.

Investigators enumerate people/automations able to read the logs since 09:10. They do not assume “internal means safe” because log readers outnumber principals permitted to use the token.

### Phase C — Containment

The Authorization Server supports grant/token-reference revocation and the resource API can check fresh status. Security revokes the token/grant per policy and temporarily constrains `report:write` if needed. Pipeline/CI credentials are reviewed and rotated if signs suggest they also leaked or issuance paths could be abused.

**Do not merely delete the log line.** Copies in archives, job artifacts, or telemetry may linger; the old token must stop working across control scope.

### Phase D — Recovery

The Billing team fixes HTTP logging to strip `Authorization` pre-trace, runs a secret-safe pipeline, and issues fresh credentials/tokens via governed channels. Where migrating to workload federation with a narrow job subject is feasible, they plan replacing static client secrets. CI resumes testing without granting admin rights just to “unblock errors.”

### Phase E — Verification

Using an authorized test identity and sandbox/issuer test endpoints, the system confirms:
- Old tokens/grants are rejected per contract.
- New credentials/tokens Permit only `report:write` for the exact tenant.
- Identical requests in another tenant get Denied.
- Related RP/IdP/PAM sessions or direct grants are checked as needed.
- New logs/artifacts contain zero raw bearer tokens.
- Anomalous requests post-09:10 are reconciled across available audit sources.

If the token were a self-contained JWT unrevocable immediately at one resource server, the incident stays `PARTIAL` until TTL/deny mitigations satisfy the SLA. Where runtime visibility is absent for certain APIs, report an **evidence gap** rather than marking system-wide `VERIFIED`.

### Phase F — Subsequent JML

When `invoice-sync` changes owners or duties, the service registry/IGA computes `toKeep`/`toGrant`/`toRevoke` and reviews client credentials. Upon workload retirement, block new token issuance, drop trusts/roles, and verify residual access. If the engineer who built the pipeline leaves (Leaver), **do not blindly delete the production workload**, yet transfer ownership and revoke any personal PATs/credentials still in use.

**Lesson learned:** handling credential exposure is a **linked chain of controls across token, issuer, principal, entitlement, leak location, and runtime privileges**, not a quick log edit.

## 38. Common Mistakes

**1. “Deleting the secret from the repo fixed it.”** The old credential may stay active and sit in history, clones, and artifacts.

**2. “No logs show attacker usage, so no need to revoke.”** Visibility is often incomplete; evaluate and act on risk.

**3. “The JWT is validly signed, so it can't be abused.”** A stolen bearer JWT can be replayed until invalidated.

**4. “Rotating an API key automatically invalidates the old key.”** Verify issuer semantics and revoke the old one explicitly.

**5. “Changing the OAuth client secret invalidates all access tokens.”** Existing tokens/grants follow independent lifecycles.

**6. “Disabling the IdP user kills all RP sessions and API keys.”** App-specific revocation integrations and readbacks are required.

**7. “Removing a SCIM Group removes all direct grants.”** Local roles and direct/resource grants may survive.

**8. “A public certificate being visible means the private key leaked.”** Distinguish public certificates from private keys.

**9. “A new certificate using the old key fixes key compromise.”** Rekey and handle old trust/revocation.

**10. “Redacting in the dashboard removed it from raw logs.”** Check upstream storage and backups.

**11. “Read-only API keys are always low risk.”** Reading secrets, financial records, or entire tenants remains severe.

**12. “Short-lived tokens eliminate risks from broad trust policies.”** Attackers can continuously mint new tokens.

**13. “User Leaver means shutting down every service they created.”** Transfer ownership and clean personal credentials separately from service retirement.

**14. “HTTP 200 from a revoke API proves every resource Denies.”** Caches, token TTLs, and sibling grants may stay active.

**15. “Having scanners makes coding hygiene and log policies unnecessary.”** Guardrails require secure coding, CI, runtime, secret managers, and incident playbooks.

**16. “Pasting the raw secret into the ticket speeds up triage.”** Multiplies copies and widens exposure.

**17. “When a key leaks, issue a quick admin key to recover fast.”** Widens blast radius; recovery must maintain least privilege.

**18. “Closing the incident finishes it even if `PARTIAL` remains unverified.”** Unverified gaps need owners, SLAs, compensating controls, and readback.

## 39. Credential Exposure Prevention and Response Checklist

1. **Inventory:** Do all password reset tokens, API keys, PATs, client secrets, refresh tokens, sessions, keys/certs, and in-scope workload credentials have owners/source references?
2. **Classification:** Are plaintext secrets, hashed passwords, public certs, signed JWTs, and sender-constrained tokens distinguished?
3. **Issuer mapping:** Does every credential have reliable issuer/tenant/principal/key ID or reference data for handling?
4. **Least privilege:** Do keys/tokens use minimal matching audiences, scopes, resources/tenants, and TTLs?
5. **Secret storage:** Are Vaults/secret managers used without hardcoding, granting reads only to needed workloads?
6. **CI/CD:** Do secret scanning, history/artifact/image layer checks, and untrusted-PR secret blocks run?
7. **Logs:** Does pre-ingestion redaction strip `Authorization`, `Cookie`, reset links, and connection strings?
8. **Browser/mobile:** Are token storage, `HttpOnly` cookies, CSP/XSS/CSRF, and OS secure storage configured?
9. **Detection:** Are scanners, issuer alerts, API anomalies, and JML reconciliation combined?
10. **False positives:** Are issuer/secret references checked without spreading suspected values?
11. **Severity:** Does blast radius account for admin roles, signing power, trust, token lifetimes, and data classification?
12. **Containment:** Do playbooks cover revoking/denying/disabling each credential type with clear on-call authority?
13. **Rotation:** Are replacements generated via trusted channels and consumers switched pre/post-revoke by severity?
14. **Revocation:** Is old credential rejection verified at issuers rather than only editing source/configs?
15. **Access tokens:** Are bearer/self-contained/sender-constrained properties and residual TTL mitigations understood?
16. **Refresh tokens:** Are token families/grants revoked and minted tokens checked rather than confusing with client secrets?
17. **Session cookies:** Are server-side sessions and RP/IdP logouts/revocations handled independently?
18. **Private keys:** On suspected key leaks, do you rekey and replace certs/SSH trust/signing keys instead of reusing keys?
19. **Cloud federation:** Do issuer/subject/audience/trust conditions prevent minting rights from untrusted sources?
20. **PAM:** Are eligible/active roles, admin sessions, and break-glass checked when privileged credentials leak?
21. **SCIM/RBAC/ABAC:** Beyond disabling accounts/groups, are direct grants and runtime authorization inspected?
22. **Joiner:** Do invitation/bootstrap credentials expire and get revoked if onboarding cancels?
23. **Mover:** Are old team privileges, PATs, SSH keys, and shared secrets reviewed/revoked?
24. **Leaver/Rehire:** Are credentials/sessions removed by lifecycle generation without reusing historical grants?
25. **Service identity:** Are workload owners, backup owners, retired states, and credential/trust revocations managed separately?
26. **Guest/B2B:** Can the resource organization revoke local tokens/entitlements when sponsors/contracts end?
27. **Readback:** Are issuers, target roles/secret states, and API behaviors verified within authorized scope?
28. **Residual access:** Are `PARTIAL/UNKNOWN` gaps logged with owners, deadlines, and SLAs instead of false closures?
29. **Forensics:** Are source locators/timelines, access lists, and integrity evidence preserved without copying raw tokens to tickets?
30. **Privacy:** Do incident/audit exports enforce retention, redaction, access controls, and legal holds where needed?
31. **Idempotency:** Do alert/revoke/rotate retries carry operation IDs to avoid duplicate disruptions?
32. **Metrics:** Are time-to-detect, time-to-contain, effective revocation latency, and privileged residual access measured?
33. **Root cause:** Were leak paths in code/build/logging patched post-incident rather than merely rotating?
34. **Testing:** Are negative paths tested for revoked tokens, wrong audience/tenant, Mover/Leaver, signing keys, and direct grants?
35. **Closure:** Is `VERIFIED` closed only when in-scope issuers/targets/runtimes reject the credential and remaining risks are documented?

**Credential exposure is an end-to-end access lifecycle governance challenge, not just hiding a secret string.** To lower risk, IAM must know **where credentials originate, which principals own them, what rights they grant, where they are used, how they leaked, and when they genuinely lose effect**. Connecting **secret management, OAuth/OIDC, IdP/SSO, SCIM, RBAC/ABAC, PAM, service identities, and Joiner–Mover–Leaver** with safe detection, containment, rotation/revocation, readback, and auditing lets organizations resolve exposures without mistaking “rotated the key” for **“blocked all unauthorized access.”**
