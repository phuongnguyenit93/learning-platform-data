# Distinguishing Principal and Credential

> **Chapter:** Identity design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Design identities and authentication processes so that **principal (the recognized security subject)** is never confused with **credential (evidence used to prove or exercise an identity/permission within a defined scope)**. Apply least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, attack surface reduction, and pre-implementation architecture evaluation.

## 1. Scenario: Rotating an API Key Changes the Subject and Permissions

A SaaS platform lets customers use an API to export reports. Each partner is issued an API key; the system stores:

```text
api_key:  "sk-demo-..."
tenant:   tenant-A
role:     export-admin
```

In the initial version, many places treated the **API key string itself** as the caller's identifier: audit logs recorded `actor=sk-demo-...`, the database used the key as the owner name, and ACLs were attached directly to the key string. When a key had to be rotated due to suspected exposure, the team had to update owners, ACLs, jobs, and audit data; some permissions were accidentally copied to the new key, and some resources became orphaned without an owner.

The core confusion was **failing to separate principal from credential**:

- **Principal:** a subject within a security domain, such as `tenant-A/report-integration`, with a durable identity granted task-appropriate permissions by policy.
- **Credential:** the API key currently issued to that integration, which can be verified, rotated, expired, or revoked without changing the subject or resource ownership.
- **Authorization:** the decision on whether this integration may perform `report.export` on a specific report in the current context.

An API key is not devoid of authority: a **bearer key** can serve as evidence granting access within an issued scope, and anyone who steals the key can use it according to policy. However, the secret string **should not become the sole identity and global privilege**, nor be logged in plaintext in audits.

**Foundational question:** If every credential of a user or workload had to be replaced today, would the system preserve the right principal, permissions, ownership, and audit trail without accidentally granting extra privileges?

### Learning Objectives

After this lesson, learners will be able to:

1. Clearly explain **principal, credential, account, authenticator, authentication, authorization, role, and session**.
2. Design a `credential → principal` mapping with verified provenance, namespace, scope, expiry, and separate lifecycle.
3. Distinguish user principals, workload principals, service accounts, delegated actors, and partner principals in multi-tenant systems.
4. Validate access tokens/certificates/API keys against the proper issuer, audience, proof-of-possession, or protocol semantics without trusting self-declared values.
5. Implement credential rotation/revocation without breaking ownership, audits, or elevating the principal's privileges.
6. Prevent an authenticated principal from turning into automatic permission across all actions/resources; apply least privilege, complete mediation, and non-bypassability.
7. Build threat models and negative test suites for spoofing, credential theft, wrong-audience tokens, subject mis-mapping, and cross-service actions.

## 2. Glossary: Who Is the Subject, What Is the Evidence?

| Term | Design Meaning | Example | Do Not Infer |
|---|---|---|---|
| **Principal** | Subject distinguished by the system for assigning permissions, accountability, and audit within a security domain | `user-827`, `report-worker`, `partner-integration-3` | Admin rights over all resources |
| **Credential** | Artifact/evidence proving an identity or permitting use of a capability under a protocol | Password, API key, private key, client certificate, access token, session secret | Principal must be named by the credential string |
| **Authenticator** | Mechanism/device used during authentication; classification depends on protocol | Passkey, key-holding device, OTP app | Permission to read a specific object |
| **Authentication (AuthN)** | Process of verifying evidence and establishing a principal/context at an assurance level | Verifying password + second factor; validating a token | Authorization succeeded |
| **Account** | Record/lifecycle managing a user, workload, or integration; not necessarily a single principal in all systems | User account in an IdP; service account | Specific credential is forever immutable |
| **Subject** | Entity evaluated in a decision or named in an assertion; often a principal depending on model | User requesting `document.read` | Token subject is authoritative on every API |
| **Session** | Interactive/authenticated context with associated lifecycle and state | Web login session with expiry | Permissions remain valid forever |
| **Role** | Group of responsibilities or permission set defined within a scope | `tenant-editor`, `deploy-bot` | Having an `admin` role means unrestricted power |
| **Permission** | Right to perform an action within a defined scope | `report.export` on report set A | Allowed to perform any other action |
| **Authorization (AuthZ)** | Decision whether a subject's action on a resource in the current context is allowed | `ALLOW` for `report.read` on R | The transport channel is encrypted |
| **Issuer / trust domain** | Assertion issuer and domain where IDs have meaning | Organization IdP, internal PKI | Same `sub` across issuers means the same person |
| **Delegation** | Permitting an actor to perform a bounded range of actions on behalf of another subject | Support under a ticket, scoped export job | Service can perform arbitrary actions as the user |

### 2.1. Example: One Subject, Multiple Pieces of Evidence

```text
Principal: service/report-exporter
  Credential A: short-lived workload token #1
  Credential B: short-lived workload token #2
  Credential C: new mTLS key/certificate version

Policy:
  service/report-exporter may submit export jobs for cell C
  no permission to modify IAM or read all buckets
```

Switching to B or C **does not require changing the principal** or expanding permissions. One principal may use multiple authentication methods per policy, and each credential may carry its own scope or be issued for a specific context.

### 2.2. A Credential Is Not a Permanent Identity

An access token may live for minutes; a session secret may rotate; a certificate expires; an API key gets revoked. **Principals typically have an independent, longer lifecycle**, yet can also be disabled, deleted, or re-identified via administrative processes. "Durable" does not mean "undeletable" or "always authorized."

Even when a token contains a `sub` field, `sub` must be interpreted **within the issuer/tenant/trust-domain namespace and protocol contract**. Never treat `sub=42` from two different issuers as the same person by default.

## 3. Two Mappings to Separate: Authenticate Then Authorize

```mermaid
flowchart TD
    REQ["Request + credential"] --> VERIFY["AuthN: verify evidence"]
    VERIFY -->|"Valid for target service"| RESOLVE["Resolve principal in trust domain"]
    VERIFY -->|"Invalid/unknown"| STOP["Do not establish authoritative principal"]
    RESOLVE --> CTX["VerifiedPrincipal + credential/session context"]
    CTX --> PEP["PEP: subject, action, resource, context"]
    PIP["Trusted resource/permission attributes"] --> PDP["PDP: current policy"]
    PEP --> PDP
    PDP -->|"Scoped VALID ALLOW"| PEP
    PDP -->|"DENY/UNKNOWN/ERROR"| STOP2["Do not perform protected action"]
    PEP --> EXEC["DB / storage / API side effect"]
```

This diagram shows **logical roles**. The steps do not have to be deployed as separate microservices. A single server can use an authentication library and local policy; a distributed system can use an IdP, workload identity, and distributed PDP.

Key design points:

1. **Input credentials must not be used as a principal before verification.**
2. **Verifying a credential does not automatically permit a business action.**
3. Principals must be resolved against trusted sources and scopes, never from caller-supplied user IDs.
4. AuthZ evaluates action/resource/context; a principal's permissions can change independently of its credentials.
5. `UNKNOWN`, `ERROR`, and `DENY` must never turn into `ALLOW`.
6. Infrastructure controls (mTLS, DB roles, storage IAM) complement but do not replace object-level policy.

### 3.1. An Authentication Contract Richer Than a Boolean

A function `isTokenValid(token): boolean` does not say **who issued the token, for whom, which principal it represents, or what scope it holds**. A semantic interface looks like:

```text
authenticate(credential, expected_audience, trust_policy) ->
  AuthenticatedContext:
    principal_id
    principal_type
    issuer_or_trust_domain
    authentication_method
    credential_id_or_reference (never raw secret)
    issued_at / expires_at / relevant session state
    claims_checked_under_policy

or
  AuthenticationFailure(reason_code)
```

This result proves only what the authentication mechanism **actually verified**. For authorization, pass the principal and context into the policy evaluator alongside the action and resource; never skip checks just because `isAuthenticated=true`.

## 4. Principals Need an Explicit Namespace

Strings like `admin`, `alice`, or `42` are rarely safe as global identifiers. They can collide across tenants, realms, issuers, or environments.

### 4.1. Example: Confusing `sub` Across Issuers

```text
Token #1:
  issuer = https://idp-a.example
  subject = "42"
  audience = "document-api"

Token #2:
  issuer = https://idp-b.example
  subject = "42"
  audience = "document-api"
```

Never assume these two tokens represent the same principal. If an API accepts both issuers and caches `authorization["42"]`, B's principal could reuse A's decisions.

**Invariant:** A principal identifier must be **resolved within a trust domain and from an authoritative issuer**. For a single IdP, `(issuer, subject)` is often useful; for multi-tenant, federated, or multi-realm setups, additional namespace/tenant information per policy is needed rather than concatenating arbitrary request strings.

### 4.2. Do Not Use Mutable Attributes as Default Ownership Keys

| Value | Suitable For | Why Caution Is Needed as a Principal ID |
|---|---|---|
| Email | Notifications, account lookup, login identifier in suitable models | Mutable, reassignable, alias/case differences, verification status |
| Username | Display and domain-scoped login | Can collide across realms, be renamed, or be recycled |
| Phone number | A verification/recovery channel if policy allows | Number porting, ownership transfer, SIM-related risks |
| API key | Authenticating a scoped client/integration | Secret requiring rotation/revocation; should not be recorded as owner |
| Certificate serial | Tracking certs in a CA namespace | Meaningful only per issuer; changes on reissue/rotation |
| Public key fingerprint | Identifying a key/authenticator in some models | Rotation changes the key; not a human identity |
| Internal principal UUID | Ownership keys, ACLs, and domain audits | Still must protect provisioning, linking, disable/delete |

### 4.3. Account Linking Is a Privileged Operation

If a user signs in via IdP A and wants to link IdP B, do not automatically merge two principals simply because they share an email or display name. A workflow is needed to prove control over both identities under policy, prevent account takeover, and audit who linked/unlinked them.

Incorrectly merging principals pulls every ACL, asset, and audit record over to someone else. This is an identity design flaw deeper than "checking the password correctly."

## 5. Credentials Are Protocol-Bound Evidence, Not One Kind of Secret

| Credential / Evidence | Typically Associated Principal | Proof Mechanism | Primary Risks |
|---|---|---|---|
| Password | User account | Proving knowledge of a secret at login | Phishing, reuse, brute force, DB leak |
| Passkey/WebAuthn | User/account and registered authenticator | Challenge/signature bound to RP origin per protocol | Mismanaged device/recovery/account linking |
| OTP or second factor | User/session authentication | Time/event code or challenge per method | Phishing, relay, non-phishing-resistant factors |
| Session cookie/secret | Session created for principal | Presenting token/session reference | Session theft, fixation, missing CSRF/rotation |
| OAuth access token (bearer) | User, client, or delegated actor per grant | Holder presents token accepted by resource server | Token leak, wrong audience, broad scope |
| Proof-of-possession token | Principal/caller bound to a key/channel | Token plus proof of key/channel possession per profile | Key compromise, flawed binding verification |
| API key | Integration, workload, or account per policy | Usually a bearer secret looked up/verified | Long-lived keys, overly broad rights, key logged |
| Client certificate / private key | Workload/client or device | TLS handshake proving private key possession | Shared keys, CA mis-issuance, revocation |
| SSH public + private key | User/service in SSH domain | Signing/challenge per protocol | Copied keys, overly permissive `authorized_keys` |
| Signed URL / capability | Narrow task/object permission, possibly unbound to user principal | Holder exercises granted capability within scope | Leaked links, long TTL, lack of revocation |

**Not all credentials work the same way.** A password merely proves secret knowledge during login; a bearer access token often simultaneously carries **granted authority and specific limits**; a certificate can identify a workload at the transport layer; a signed URL can be a capability detached from a user session at time of use.

Therefore, do not impose a rigid rule that "every credential only identifies who, and permissions live only in the database." Instead, determine **the exact evidence and scope of authority each credential represents per protocol**, then enforce policy at the point of use.

## 6. Proof of Possession vs. Credential Transferability

A crucial distinction is **bearer credentials** versus **proof-of-possession (PoP)**.

### 6.1. Bearer Credentials

A bearer token or API key is usually accepted simply because the caller **presents the valid secret/token string**; anyone holding it can use it within its scope and lifetime. This is simple, but if leaked via logs, URLs, emails, or process memory, an attacker can impersonate up to the token's capabilities.

```text
Bearer token:
  Resource server checks token and policy.
  Possession of token is enough to present it.
  Security depends on protecting token, scope, audience and lifetime.
```

Never write raw bearer tokens to audits, traces, URLs, or message queues. Never create overly broad, non-expiring credentials just to avoid lifecycle design.

### 6.2. Proof-of-Possession / Key-Bound

Some designs bind a token to a key the caller must prove possession of, or to an authenticated channel. In that case, **obtaining just the token string** may be insufficient at an endpoint that properly checks PoP.

However, if an attacker also steals the private key or can invoke it within the same process, PoP is no longer an absolute shield. Nonce, audience, binding, and replay protection must be verified per the specific protocol. Do not invent custom header-signing schemes in place of evaluated standards.

### 6.3. A Credential May Represent Narrower Permissions Than the Principal

Principal `report-integration-A` may perform multiple kinds of tasks, yet **API key K1** is permitted only for `reports.read`, while K2 is permitted only for `reports.export` on an approved report set.

Effective AuthZ is usually the **intersection of principal conditions, credential scope, and resource policy**, not simply "the principal has a role, so ignore the token scope."

```text
ALLOW only when:
  credential is valid for this resource server
  AND principal is active and recognized
  AND credential/grant permits requested action
  AND principal policy permits action on this resource
  AND context and resource conditions are satisfied
```

A narrowly scoped access token must never be **elevated** solely because the underlying account holds broader roles.

## 7. Proper Token Verification: Valid Signature Is Not Enough

Distributed systems often receive JSON Web Tokens (JWTs) or opaque tokens introspected per protocol. A JWT containing a `sub` claim does not establish a trusted principal unless the API verifies:

- **Issuer:** the token came from an authorized source for the target app/realm.
- **Audience:** the token **was issued for the receiving resource server** or matches the API's audience semantics.
- **Signature and key trust:** signature, algorithm, key, and validation policy match; reject attacker-selected algorithms or keys.
- **Validity window:** `exp`, `nbf`, `iat`, and clock skew/session policies per profile.
- **Token type:** ID tokens, access tokens, refresh tokens, and assertions serve different purposes.
- **Scope/authorization context:** scopes, grants, principal/credential status, and update/revocation conditions.
- **Subject namespace:** `sub` must be resolved under the right issuer, tenant, or identity domain.

### 7.1. Illustrative JWT: Claim Data Is Not an Authorization Command

```json
{
  "iss": "https://idp-a.example.test",
  "sub": "user-42",
  "aud": "document-api",
  "exp": 1893456000,
  "scope": "documents.read",
  "tenant_id": "tenant-A"
}
```

This is an **illustrative payload only, not a signed or usable token**. If decoded from an arbitrary string without verifying signature/issuer/audience, the API must not place `sub` and `tenant_id` into security context as authoritative truth.

Even after proper verification, `tenant_id` only carries meaning per the issuer's contract; when reading document D, the API must still fetch trusted metadata for D and evaluate **resource-specific permissions**, not just match a tenant string.

### 7.2. ID Tokens and Access Tokens Are Not Interchangeable

In OpenID Connect, an **ID token** conveys user authentication information to a client per protocol; an **access token** accesses a resource server under authorization rules. Never treat "properly signed token" as enough for an API to accept a client-bound ID token or a token-endpoint refresh token.

If the token type or audience is inappropriate, reject before any protected action. Systems using non-JWT tokens must validate against the equivalent issuer/resource-server contract rather than mechanically applying JSON field rules.

### 7.3. Select Verification Keys by Policy, Not Token Whim

A critical flaw is accepting a key value or key-download URL declared by an untrusted token and immediately using it as a trust anchor. The `kid` header may be read as a **hint to select a key within the trusted key set configured for that issuer**, but never accept uncontrolled new keys simply because the header asks for them.

When an IdP rotates signing keys, handle overlap windows, cache valid keys safely, revoke suspected compromised keys, and define behavior when no matching key exists. **Key-fetch failures must never turn into skipping signature checks.**

## 8. Designing Separate `VerifiedPrincipal` and `CredentialContext`

A secure API should not pass a client-sent `userId` string through multiple layers and call it a principal. Distinguish **verified identity** from **metadata about the credential used**.

```typescript
// Illustrative TypeScript contract; not a complete AuthN library.
type PrincipalId = Readonly<{
  trustDomain: string;
  stableId: string;
  kind: "user" | "workload" | "partner";
}>;

type VerifiedPrincipal = Readonly<{
  id: PrincipalId;
  authenticatedBy: string;
  authenticatedAt: string;
}>;

type CredentialContext = Readonly<{
  reference: string; // Non-secret ID or fingerprint; never raw token
  credentialKind: "session" | "access-token" | "api-key" | "mtls";
  issuer?: string;
  audience?: string;
  allowedScopes: readonly string[];
  expiresAt?: string;
}>;

type AuthenticationResult =
  | {
      kind: "AUTHENTICATED";
      principal: VerifiedPrincipal;
      credential: CredentialContext;
    }
  | { kind: "REJECTED"; reasonCode: string };
```

`Readonly` types only assist design at compile time. They **do not** prevent malicious code in the same process from casting or forging objects; only a trusted authentication boundary should construct these results after runtime verification. For stronger trust boundaries, use separate services/token issuers, process isolation, and appropriate IAM.

### 8.1. Mapping Credentials to Principals

```text
verifyCredential(rawEvidence, expectedAudience):
  verify cryptographic proof / secret / session as protocol requires
  verify issuer, audience, time and trust policy
  resolve credential record or asserted subject in trusted namespace
  require credential ACTIVE and principal ACTIVE
  establish VerifiedPrincipal + CredentialContext
  never return raw credential to downstream business code
```

Some systems verify tokens without hitting a database on every request. In that case, document TTLs, revocation/disablement states, and what is checked at runtime; **do not assume principal mappings update instantaneously** when using long-lived tokens without introspection or invalidation.

### 8.2. Do Not Conflate `principal` with `actor` and `delegated subject`

```text
calling_workload = "support-api"
human_actor      = "employee-17"
on_behalf_of     = "customer-42"  (only with valid delegation)
resource_owner   = "tenant-A"
```

These four fields carry different semantics. In audits, the **actual actor** should not be replaced with `customer-42` when an employee triggered the action; in policy, `support-api` mTLS should not by default be able to do everything `customer-42` can do.

## 9. User Identities and Authentication Factors Have Separate Lifecycles

An account can have multiple authenticators: a laptop passkey, a phone passkey, one or more recovery factors, and logged-in sessions across devices. If a laptop is lost, the user can revoke one authenticator and register a new one **without changing their principal or document ownership**.

### 9.1. Changes That Can Happen Independently

| Event | What Changes | What Usually Stays |
|---|---|---|
| User changes password | Password verifier, sessions/revocation per policy | Principal ID, ACLs, ownership, and audits |
| Device with passkey lost | Disable lost authenticator, re-auth/recover appropriately | Account identity once ownership is proven |
| User changes email | Contact attribute and verified status | Principal ID, owned assets, grants |
| User suspended | Principal/session/credential state per policy | Audit history, asset links per retention |
| User leaves tenant A | Memberships/grants and related resources | Principal may still remain in tenant B |
| User deleted and login reused | Account/principal lifecycle, linking/reuse rules | Never grant old permissions to new person via email match |
| Admin adds MFA method | Authenticator record and assurance policy | Does not automatically open roles or resource rights |

### 9.2. Prevent Account Recovery from Weakening All of AuthN

An account protected by a passkey or phishing-resistant method can still be taken over if the **recovery flow** only asks for an easily guessed piece of data. Design must consider attackers impersonating users to request resets, swap authenticators, change emails, and disable MFA.

Changing authentication factors requires policies for additional verification, notifications, delays, or independent checks commensurate with risk. Do not assume that because MFA is enforced at login, **every** path to replace credentials is equally protected.

### 9.3. "Stronger" AuthN Does Not Mean "Broader" AuthZ

A user authenticating with a passkey stronger than a password can satisfy a step-up condition for a sensitive action, **if policy specifies it**. However, a strong authentication method does not grant administrative roles or permission to read another tenant's data.

## 10. Passwords and Verifiers: Do Not Make Credentials the Primary Principal Record

For systems still using passwords, the server should store a **password verifier** produced by a password-specific KDF (such as Argon2id or another mechanism supported by security standards/stack), with a unique salt and managed parameters, rather than plaintext or simple fast hashes. Password-related controls include rate limiting, credential stuffing defenses, MFA, and recovery controls.

```text
Principal table:
  principal_id
  account_status
  lifecycle_metadata

PasswordCredential table:
  credential_id
  principal_id (reference)
  password_verifier
  algorithm/parameters/version
  created_at / rotated_at / disabled_at
```

Not every system needs two physical tables; this represents a **logical separation of responsibilities**. When a user changes their password, the verifier changes while `principal_id` and permissions do not depend on the plaintext password or previous hash.

### 10.1. Salts/Hashes Are Not Principal Identities

Never store ownership using password hashes or API key hashes. A verifier changes during rehashing, parameter upgrades, or rotation, and two accounts having the same secret must never cause the system to merge identities. **Credential verifiers exist for authentication, not as asset ownership keys.**

### 10.2. Disabling Accounts, Disabling Credentials, and Revoking Sessions Differ

- **Disable credential:** A password/API key/device can no longer authenticate; the principal may remain active with other credentials.
- **Disable account/principal:** The principal cannot establish new sessions or perform tasks per policy, even if a credential remains technically intact.
- **Revoke session:** Ends one or more authenticated sessions without necessarily revoking all long-term authenticators.

If operations only "change the password" while old refresh tokens/sessions stay valid, a session thief can retain access. Incident response playbooks must define **which revocation scope is actually required and implemented**.

## 11. Workload Identity: A Service's Principal Is Not One Specific Private Key

In microservices, a service scales into multiple pods/instances. Instances may hold distinct short-lived credentials while representing one logical workload principal (or instance-specific principals, depending on the model).

```mermaid
flowchart TD
    ID["Workload principal: report-api"] --> INST1["Instance A"]
    ID --> INST2["Instance B"]
    ID --> INST3["Instance C"]
    INST1 --> CERT1["mTLS credential #A"]
    INST2 --> CERT2["mTLS credential #B"]
    INST3 --> CERT3["mTLS credential #C"]
    CERT1 --> TARGET["Policy at report-worker"]
    CERT2 --> TARGET
    CERT3 --> TARGET
    TARGET --> CHECK["Verify report-api + RPC/action/resource scope"]
```

### 11.1. To Whom Was the Certificate Issued?

A PKI or workload identity system issues certificates per principal/identity verified in the runtime environment. Target servers must verify the **expected identity**, CA origin, validity window, and issuance constraints. Seeing a cert issued by an "internal CA" is insufficient to conclude any workload may call sensitive APIs.

Private key management:

- Do not bake static private keys into container images or source repositories.
- Avoid sharing one broad-privilege key/credential across all pods, jobs, and environments without clear justification and policy.
- Scope key read access per workload and restrict who can request certificates for other principals.
- Implement rotation, expiry, revocation, telemetry, and fail-secure behavior when certificates/keys are invalid.
- Do not treat running inside an internal subnet as equivalent to workload identity.

### 11.2. Identity by Deployment, Environment, and Role

```text
production/report-worker
staging/report-worker
production/tenant-A-exporter
production/tenant-B-exporter
```

These principals may run identical codebases yet **should not necessarily hold identical permissions**. Separating principals by environment, cell, or task reduces blast radius and prevents staging credentials from reaching production.

If a single principal is shared cluster-wide, one compromised instance wields the permissions of all instances. Choose granularity based on the trust model, operational feasibility, and isolation requirements.

### 11.3. Authenticating Job Origin Does Not Replace Job Authorization

A worker can authenticate a broker or producer via mTLS/tokens, yet `{"tenant":"B","authorized":true}` in the message is still untrusted. Check job ID, actor or system authority, action, resource scope, state, and expiry from an authoritative source. **Credentials protect connection provenance; policies protect business actions.**

## 12. Service Accounts, Bots, and CI/CD: Principals Are Not "Technical Admins"

A workload/service account is an **independent principal**, not shorthand for "fully trusted internal machine." In design:

| Principal | Legitimate Work | Permissions Not Granted Automatically |
|---|---|---|
| `report-api` | Read metadata, create policy-compliant export jobs | Edit IAM, fetch unrelated secrets |
| `report-worker` | Execute scoped jobs | Run exports freely across all tenants |
| `notification-sender` | Send task notifications | Read source document contents out of scope |
| `deploy-bot` | Deploy approved artifacts to designated services | Read customer data or alter account-wide policy |
| `backup-service` | Back up authorized resource sets | Use backup data for other purposes |
| `support-tool` | Assist per session/ticket | Act arbitrarily on any user's behalf or disable audit |

### 12.1. Avoid Human Credentials for Automation

A cron job should not store an operator's password to "log in as a human," as that complicates task-level revocation and actor auditing. Issue a **dedicated workload principal** with appropriate credentials and lifecycle. If an automation task must act for a user, use explicitly governed delegation.

### 12.2. Long-Lived Service Account Keys Should Not Be the Default

Some environments support workload identities with short-lived credentials automatically provisioned at runtime; this reduces the need to distribute long-lived JSON keys or API keys. Regardless of mechanism, **the issuer lifecycle, permission grant paths, token audiences, roles, secret storage, and incident response must still be managed**. "Keyless" in a product name does not mean credentials disappear or identity issuance no longer needs protection.

### 12.3. CI/CD Permissions Must Not Transfer to the Artifact

A pipeline may be allowed to deploy service S; once running, service S should receive only its **dedicated runtime role**, not inherit full pipeline privileges. If a deploy bot can modify IAM, CA, logging, or routing unchecked, a workflow flaw becomes a system-wide bypass.

## 13. Delegation and "On Behalf Of": A Service Credential Differs from User Authority

A multi-tier request can carry several identities:

```text
human_actor       = employee-17
calling_workload  = support-api
on_behalf_of      = customer-42 (only with valid delegation)
effective_action  = document.read
resource          = document-D
delegation_scope  = ticket-T, permitted fields
```

**`support-api`'s credential authenticates the workload**, not that the employee is authorized to view document D. When acting on behalf of a customer, the system must verify delegation provenance, grantor, delegate, scope, purpose, expiry, and revocation conditions.

```mermaid
sequenceDiagram
    participant E as Employee/Client
    participant S as Support API
    participant A as Auth/Delegation Service
    participant D as Document Service
    participant P as Policy + trusted metadata
    E->>S: Request read D under ticket T
    S->>A: Verify actor and delegated scope
    A-->>S: Bound delegation for actor/T/action/D
    S->>D: Workload credential + delegated assertion
    D->>D: Authenticate support-api workload
    D->>P: Check actor, delegation, action, resource
    P-->>D: ALLOW or DENY/UNKNOWN/ERROR
    alt VALID ALLOW
        D-->>S: Only permitted fields
    else no valid authority
        D-->>S: No sensitive content
    end
```

### 13.1. Do Not Just Put `asUser` in the Request Body

```json
{
  "asUser": "platform-admin",
  "tenant": "tenant-B",
  "scope": "*"
}
```

If a low-privilege service can choose these fields and the target service treats them as truth, it turns the target into a *confused deputy* (a privileged component tricked into misusing its authority).

Delegation must originate from a verified source, cap scope **so it never exceeds delegable authority**, and require the receiver to check audience, action, and resource. Even with token exchange or signed assertions, an issuance model and acceptance criteria are required—never blindly honor client-written `asUser` fields.

### 13.2. Do Not Confuse System Actions with User-Delegated Actions

A scheduled reconciliation batch job may have an independent **system principal** with no logged-in user. It still needs data/purpose policy, scope, and audit. Conversely, an operation like "send report requested by Alice" may need an actor/delegation or dedicated job grant.

Do not invent a fake `system_admin` user so every cron job gets full access. Use workload-typed principals with task-scoped permissions.

## 14. Principals in Multi-Tenant SaaS: Account, Membership, and Resource

A user may participate in tenant A and tenant B, serving as editor in A and viewer in B. These attributes should not be baked into an identity string like `user-A-editor` when membership lifecycles change.

### 14.1. Logical Model

```text
Principal:
  principal_id = user-42
  kind = USER
  status = ACTIVE

Membership:
  principal_id = user-42
  tenant_id = tenant-A
  role = EDITOR
  status = ACTIVE

Membership:
  principal_id = user-42
  tenant_id = tenant-B
  role = VIEWER
  status = ACTIVE

Credential:
  credential_id = session-88
  principal_id = user-42
  expiry = ...
  status = ACTIVE
```

Deciding `document.update` on D owned by tenant B must read **D's metadata**, authoritative memberships, and B's policy; never trust a client sending `tenant=A` or role `EDITOR` in query or body.

### 14.2. Do Not Equate "Token Tenant" with Target Resource

A token carrying an active-tenant claim can help bound request scope, but does not by itself prove every object ID belongs to that tenant or every permission applies equally. Users can hold multiple memberships and valid policy-governed cross-tenant shares.

Rules:

1. Credential authenticates the right principal and scope per the issuer.
2. Executor reads resource/tenant from trusted data stores.
3. Policy determines what valid relationship the principal has with the resource.
4. Any cross-tenant delegation/sharing must be a **transparent, testable rule**, not a client-chosen `tenantId`.

### 14.3. When an Employee Leaves or Exits a Tenant

Revoking a tenant membership does not necessarily delete the global principal if they still belong to another tenant. Conversely, disabling the principal may need to block access across all tenants. Design must distinguish **account disable, tenant membership revoke, credential revoke, and session revoke** so no stale access path remains unintentionally open.

## 15. Partner API Keys: Durable Principal, Lifecycle-Bound Credential

A solid API key design may use:

```text
PartnerPrincipal:
  principal_id: integration-271
  tenant_scope: tenant-A
  status: ACTIVE

ApiCredential:
  credential_id: key-901
  principal_id: integration-271
  secret_verifier: protected verifier, not raw key
  allowed_actions: reports.read
  created_at: ...
  expires_at: ...
  status: ACTIVE
```

When issuing an additional key `key-902`, principal `integration-271` retains the same ID. The new key may carry a different scope or expiration; ACLs and resources stay bound to the **principal/relationship**, not to the API key string.

### 15.1. Decisions to Document Explicitly

| Question | Recommended Rule |
|---|---|
| Who may create keys? | Authenticated subject authorized by policy to manage keys for the integration |
| Which principal does a key represent? | Explicitly bind credential record → principal in trusted store |
| What scope does the key hold? | Only required actions and resources/tenants, potentially narrower than principal |
| Can the secret be viewed again? | Restrict display; store appropriate verifier instead of plaintext where design permits |
| Does the key expire? | Clear lifecycle, rotation, and revocation procedures |
| How is a key revoked? | Disable credential record, manage corresponding caches/TTLs |
| What does audit log? | Principal ID and redacted credential reference, never raw key |
| Can an integration be locked? | Yes; disabling the principal must block its keys per policy |
| What abuse controls are needed? | Rate limiting, anomaly detection, scope, IP/network context where appropriate |
| Are environments separated? | Test and production principals/keys must never be reused across environments |

### 15.2. Key IDs and Key Secrets Have Different Sensitivity

A key format may include a `key_id` or prefix to look up the verifier quickly; this value must not be **the sole proof**. The secret must have sufficient entropy, generated from a proper cryptographic randomness source and delivered over a secure channel.

In the database, a hash/HMAC verifier can be stored per design to verify the credential instead of storing the raw secret. Storage and comparison must match key entropy and system requirements; low-entropy user-supplied keys **cannot be protected like random high-entropy keys using a simple fast hash**. Never turn a hash or prefix into an authoritative principal ID.

### 15.3. Safe Rotation

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issue key K1 for principal P
    ISSUED --> ACTIVE: Activate under approved scope
    ACTIVE --> OVERLAP: Issue K2, staged rotation
    OVERLAP --> K2ACTIVE: Clients switched to K2
    K2ACTIVE --> REVOKED: Revoke K1
    REVOKED --> [*]
```

The diagram shows the lifecycle of **K1**; K2 has its own record and lifecycle. An overlap phase enables controlled key replacement, yet **increases the number of active credentials**; it must be time-bounded, monitored, and followed by revoking K1. For suspected compromised keys, immediate revocation without overlap may be required depending on risk and recovery capability.

A dangerous mistake is "creating K2 and copying every permission from K1" without checking current scope or whether the principal was suspended. Issuance must be evaluated against current policy and permissions at issuance time.

## 16. Sessions and Refresh Tokens: Principals Persist Beyond a Login Session

When a user logs in, the system creates a session or issues tokens per protocol. **A session ID is a session credential**, not a new human identity, and does not permanently capture the user's roles.

### 16.1. Distinguishing Lifecycles

| Component | Independently Expirable/Revocable? | Example Impact |
|---|---|---|
| Principal | Yes, per account policy | Disabling user blocks access even if a token looks syntactically valid |
| Password/passkey/device credential | Yes | Losing one device does not delete the entire user |
| Session | Yes | Logging out of one device does not revoke all credentials |
| Access token | Has expiry and optional revocation/introspection depending on system | Leaked token has an exposure window per model |
| Refresh token | Has lifecycle and rotation/replay detection per profile | Leaked refresh token can mint new tokens until blocked |
| Role/membership | Yes | Leaving a tenant while a session still exists |
| Delegation grant | Yes | Support session or job scope expires |

A session can span many requests and a refresh token can mint new access tokens. If a principal is locked while self-contained long-lived access tokens exist, define the **acceptable revocation delay** or enforce principal-status checks per design.

### 16.2. Session Fixation and Token Theft

Never allow callers to choose authoritative session IDs, and generate/rotate sessions at assurance-level changes or authentication state transitions. Protect cookie/session secrets with TLS, appropriate cookie flags, CSRF defenses where needed, host scoping, and log/URL redaction.

If an attacker steals a session secret, they can act as the principal within the session's privileges until defenses, detection, or revocation take effect. **Never treat an unguessable session ID as object-level AuthZ**; action/resource checks remain mandatory.

### 16.3. Refresh Rotation Does Not Override Scope Policy

A properly rotated refresh token must still never issue an access token with broader scope than the original grant without fresh authorization. The token issuer must enforce **scope, audience, principal status, and current policy**. If reuse of a rotated refresh token is detected, the system responds per its chosen mechanism and threat model, potentially invalidating the associated session chain.

## 17. Credential Compromise: Losing Evidence Does Not Mean Deleting the Identity

A leaked secret creates a risk of **principal impersonation or capability misuse within the credential's scope**. Proper response requires more than replacing one string:

1. Identify affected credentials, principals, issuers, and resource servers.
2. Determine whether the attacker could have obtained **bearer tokens, private keys, refresh tokens, sessions, or multiple types together**.
3. Revoke/disable affected credentials or privileges according to urgency.
4. Check whether sessions/tokens **issued from the compromised credential** require independent revocation.
5. Rotate keys/secrets, update trust stores/cert lifecycles, and close the leak path.
6. Review audits by **principal ID, credential reference, time, action/resource**, and anomaly indicators.
7. Check whether grants, IAM edits, new service accounts, or new tokens were created during the exposure window.
8. Restore credentials for the right principal/role and verify permissions were not mistakenly escalated.
9. Test access rejection with the old credential and valid scoped access with the new credential.

### 17.1. Compromised API Key Example

```text
Principal P: integration-271 (tenant A)
Credential K1: suspected compromised
Credential K2: newly issued and verified

Correct:
  revoke K1 and any related sessions/grants as required
  keep principal P identity for ownership and audit continuity
  verify P's active role and K2 scope
  inspect logs for unauthorized actions through K1
  block new actions using K1

Incorrect:
  rename principal to raw K2
  grant K2 full admin to avoid errors
  delete all records linking K1 to audit
  assume rotating K1 also revoked every downstream session
```

Audit records must store a **non-secret credential reference** for investigation, never the raw key. When personal data deletion is required by policy, design retention and audit access controls clearly rather than assuming everything stays forever.

### 17.2. Private Key Compromise Differs from Bearer Token Compromise

When a private key for mTLS or signing is compromised, an attacker can mint fresh proofs for the principal until trust/credential revocation takes effect under real conditions. When a bearer access token is compromised, the attacker's capability is bounded by its scope, expiry, audience, and token-blocking capabilities. If an **issuer signing key** is compromised, the blast radius can extend beyond a single principal because the attacker may forge assertions trusted by relying parties, depending on issuance/verification mechanics.

Changing a principal's password does not fix all of the incidents above. Classify accurately **which credential and which trust anchor** were compromised.

## 18. Auditing: Record the Principal and Relevant Evidence, Never the Secret

An audit record answers "**who did what, on which object, using what accepted evidence/role, and with what outcome**":

```json
{
  "event": "report.export_requested",
  "operation_id": "op-772",
  "principal_id": "partner-integration-271",
  "principal_domain": "tenant-A",
  "credential_reference": "key-901",
  "calling_workload": "public-report-api",
  "action": "report.export",
  "resource_id": "report-A-19",
  "policy_version": "report-access-v3",
  "decision": "ALLOW",
  "outcome": "queued"
}
```

**Never log:** raw API keys, `Authorization` headers, session cookies, passwords, refresh tokens, private keys, or secrets in error messages. Actor/resource identifiers in audits can also be sensitive; apply data minimization, ACLs, retention, and appropriate redaction.

### 18.1. Why Logging Only `credential_id` Is Insufficient

When key K1 rotates to K2, audits must trace both back to **principal P**. Logging only the key ID makes analysis look like two different subjects. If an employee acts via a support tool, audits must distinguish **human actor**, **calling workload**, **delegated subject**, and session scope.

### 18.2. Why Logging Only `principal_id` May Also Be Insufficient

When a key compromise is suspected, you need to know which requests used K1, K2, or which session (via a safe reference) to determine blast radius and verify revocation. Controlled logging of credential references aids investigation **without turning logs into a secret store**.

### 18.3. Audits Do Not Prove Authorization by Themselves

An `ALLOW` event emitted by a client or low-privilege service is not proof that policy granted access. Only authoritative enforcement controls may record or assert decisions, and actual side effects must be reconciled. A request returning `403` that already enqueued a job beforehand still violates policy.

## 19. Caching and Identity Distribution: Verification Data Can Go Stale

A service may cache `credential reference → principal` mappings, or verify a self-contained JWT locally without querying the issuer on every request. This helps latency and availability, but introduces **freshness** and **revocation** challenges.

### 19.1. Three Cache Types to Distinguish

| Cache | Content | Failure If Treated as Indefinite Authority |
|---|---|---|
| **Identity mapping cache** | Credential/issuer/subject → principal ID | Disabled account still resolves to active principal |
| **Authentication/session cache** | Verified evidence or authentication state | Expired token or revoked session continues to be trusted |
| **Authorization decision cache** | `ALLOW/DENY` for subject–action–resource–context | `ALLOW` for report A reused for B; revoked permissions persist |

Never share a single `isTrusted=true` flag across all three. An authentication result may remain valid for the session while **document permissions** have changed. Conversely, refreshing a credential does not require wiping principal ownership.

### 19.2. Cache Keys Must Have Proper Namespaces

```text
IdentityCache:
  (issuer/trust_domain, credential_reference_or_subject, tenant/realm if needed)
     -> principal reference + verification metadata + validity

AuthzDecisionCache:
  (principal, credential scope, action, resource,
   relevant context, policy version, resource/membership version)
     -> scoped decision + expiry/invalidation
```

These structures are mental models; invalidation may be used instead of encoding every version into the key. Specify **which changes invalidate a decision**, acceptable staleness windows, and behavior when the state check source is unavailable.

### 19.3. Claiming "Instant Revocation" Requires Proof

Unexpired self-contained access tokens may be accepted by services until expiry without additional status checks. With opaque token introspection, the network path to the issuer becomes a dependency. Server-side sessions can reflect revocations faster, yet still depend on caches and actual architecture.

**Do not promise instant revocation in design docs** without reliable invalidation or state checks covering workers, gateways, CDNs, direct storage URLs, and external services.

## 20. Asynchronous Tasks: Job Identity Is Not the Creator's Credential

A user submits a report export job at `t1`; a worker executes it at `t2`. Placing the user's raw access token onto the queue so the worker can "pretend to be the user", or writing:

```json
{
  "job_id": "job-55",
  "requested_by": "admin",
  "authorized": true,
  "tenant_id": "tenant-B"
}
```

is an anti-pattern. A message is **data**; `requested_by` and `authorized` do not prove identity or permission. If the user's token expires, the worker must not elevate itself to a service superuser just to keep the job running.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Job broker
    participant W as Worker principal
    participant P as Policy / job authority
    participant DB as Scoped DB + private storage
    U->>API: Request report.export for R
    API->>API: Authenticate user credential
    API->>P: Authorize create job on R
    P-->>API: ALLOW / DENY
    API->>Q: Trusted job ID + scoped reference
    Note over Q,W: Permissions and state may change while queued
    Q->>W: Deliver job / retry
    W->>W: Authenticate broker and use own workload identity
    W->>P: Verify job origin, authority, scope, expiry
    alt Execution authorized
        P-->>W: Valid execution permission
        W->>DB: Generate only R within scope
    else No valid authority
        P-->>W: DENY / UNKNOWN / ERROR
        W-->>Q: Do not execute protected action
    end
```

### 20.1. Distinguishing Three Types of Authority

- **User authority at job creation:** was the user allowed to request exporting R?
- **Job/delegated authority:** did the system issue a grant for that exact job and expiry; must it be re-evaluated if the user is revoked?
- **Workload authority:** is the worker allowed to read data and write output within the granted scope?

A policy may allow long-running jobs to finish after logout; that is valid if **granted authority has clear scope and expiry**, not because the worker assumes it is an admin. For sensitive operations requiring fresh state, the worker must verify at execution time.

### 20.2. Idempotency and Credential Replay

Queues can redeliver or retry messages. A replayed job ID or capability must not cause duplicate side effects outside policy. Use operation IDs, job states, unique constraints, or idempotency mechanisms at execution time. A properly signed token can still **be replayed** unless constrained by expiry, audience, or protocol conditions.

TLS protects transport to the broker but **does not prove a message is a valid request** if the producer or payload lacks verified provenance and authorization.

## 21. Fail Secure When the Principal Cannot Be Determined

The system should distinguish two error classes:

1. **Authentication failure:** Failed to establish an authoritative principal from the credential.
2. **Authorization failure/unknown:** Principal identified, but lacks permission or permission on the resource cannot be evaluated.

Neither produces `VALID_ALLOW`, yet they require distinct handling and telemetry.

| Situation | Dangerous Mistake | Appropriate Behavior |
|---|---|---|
| Token lacks valid signature | Decode `sub` and use it immediately | Do not establish principal |
| Token has valid signature but wrong `aud` | Treat "company token" as sufficient | Reject token for this API |
| Unrecognized issuer | Create principal from arbitrary `sub` | Reject or check authoritative trust policy |
| Valid issuer, principal disabled | Check only `exp` and continue | Enforce principal status and revocation policy |
| Key expired/revoked | Use indefinite `keyId → user` cache | Create no new session; cache within validity |
| mTLS identity mismatches target service | Accept any cert from private CA | Reject peer or out-of-scope action |
| Unsynchronized credential rotation | Temporarily use shared admin key for all callers | Recover via authoritative issuance channel, no privilege elevation |
| Duplicate `sub` mapping across issuers | Merge two accounts | Bind issuer/trust domain and linking workflow |
| Principal authenticated, role missing | Default `admin` for internal accounts | Deny protected action |
| PIP/PDP `UNKNOWN/ERROR` | Let `isAuthenticated` replace AuthZ | No side effects; return controlled operational error |
| Session revoked | Allow old refresh token because user account exists | Check session/token grant status per policy |
| Worker lacks old user token | Assign `requested_by=system` | Run only under issued, valid job authority |
| Account recovery lacks evidence | Assign old principal by self-declared email | Proper proofing/recovery workflow and audit |
| API key leaked | Delete audits and rename principal to new key | Revoke key, keep identity/audit, check permissions and side effects |

### 21.1. Authentication Errors Need Not Expose Details to Callers

Clients may receive a generic error to reduce user enumeration or issuer/account disclosure; internally, reason codes are still needed to distinguish expired, revoked, unknown issuer, bad proof, or identity mapping conflicts. Never log raw credentials "for easier debugging."

### 21.2. Do Not Use Internal Networks as a Substitute Credential

A request arriving from a private subnet, VPN, or mTLS sidecar **does not prove an end-user principal** without an authentication/delegation contract. IP addresses can serve as a risk signal or additional constraint; never use them as a fallback ("if AuthN fails, treat as internal admin").

### 21.3. Fail Secure Does Not Mean Rejecting Every Request During IdP Outages

A previously authenticated session or token may continue to be used **within its approved validity window and policy**, even if the issuer is temporarily unavailable. However, never mint new sessions or elevate permissions without the required proof. Distinguishing dependency outages from explicit subject denials preserves availability without failing open.

## 22. Case Study: Identity Architecture of a Multi-Tenant Reporting Platform

A reporting platform includes:

```text
Browser/mobile -> Gateway -> Report API -> Tenant Metadata DB
                                |
                                +-> Job Queue -> Export Worker -> Object Storage
Partner Integration -> Partner API
Employee VPN -> Support Console -> Internal Report API
CI/CD -> IAM / token issuer configuration / policy bundle
```

Primary principals:

| Principal | Typical Credential | Valid Permissions |
|---|---|---|
| `user-Alice` | Session/access token from IdP with right audience | Read authorized reports in tenant A |
| `user-Bob` | Passkey/session | Export B reports authorized by policy |
| `integration-271` | Scoped API key K1 or K2 | Read/export A's report set within contract limits |
| `report-api` | Workload token/mTLS identity | Receive requests and create verified jobs |
| `export-worker` | Short-lived workload credential | Execute jobs with verified origin and scope |
| `support-employee-17` | Employee session with step-up when needed | Assist per ticket and minimal data fields |
| `deploy-bot` | Appropriate CI/CD credential | Deploy approved artifacts to target services |

### 22.1. Authentication and Authorization Diagram

```mermaid
flowchart TD
    CLIENT["Browser / Partner / Support"] --> ENTRY["Gateway / relevant entry point"]
    ENTRY --> AUTH["Verifier: credential, issuer, audience, time"]
    AUTH --> PRINC["Principal resolver: trusted namespace"]
    PRINC --> PEP["Report API / Support PEP"]
    PIP["PIP: tenant, owner, approval, status"] --> PDP["Policy decision"]
    PEP --> PDP
    PDP -->|"VALID ALLOW"| OPS["Scoped API operations"]
    PDP -->|"DENY / UNKNOWN / ERROR"| DENY["No protected side effect"]
    OPS --> QUEUE["Queue: bounded job reference"]
    QUEUE --> WORK["Worker authenticated separately"]
    WORK --> JOBPOL["Job policy + execution PEP"]
    JOBPOL --> DB[("DB + object storage, scoped roles")]
    ADMIN["Control plane: IAM, issuer, policy"] -. "Separate admin, audited" .-> AUTH
```

### 22.2. Correct Model for API Key Rotation

```text
T0: integration-271 holds K1, scope reports.read on tenant A
T1: K2 is issued to the same integration-271, approved scope
T2: Client switches to K2; K1 is revoked per plan
T3: Both old and new audits remain linked to integration-271
T4: K1 attempts API call -> rejected, K2 retains valid scoped access
```

Do not copy permissions by "putting K2 into the admin table" or creating a new principal named K2. When an integration is disabled, **all active credentials for that principal must be blocked per policy**.

### 22.3. Correct Model for a User Across Two Tenants

Alice holds a valid credential and is a viewer in A and an editor in B. When the client sends `reportId`, the API loads trusted report metadata and evaluates policy using the corresponding tenant membership. If Alice has `report.read` on A and attempts `report.delete` on B, the outcome depends on **delete permission in B**, not merely having a valid token or an `editor` role elsewhere.

### 22.4. Correct Model for Support Impersonation

Employee `support-employee-17` has their own principal. The Support Console verifies the actor and opens a support session carrying `ticket=T`, `purpose`, `allowed_fields`, `expires_at`, and explicit policy. The Internal Report API verifies both the workload and delegation, ignoring any `asUser=admin` sent in the body. Audits record the original employee and scope rather than attributing actions to the customer.

### 22.5. Residual Risks After Separating Principals and Credentials

The design can still fail if:

- Resource IDs can be swapped to read across tenants (BOLA/IDOR).
- Worker runtime holds DB superuser, amplifying AuthZ bugs.
- IdPs or CAs can arbitrarily mint tokens/certificates for other principals.
- Account linking relies on self-declared emails.
- Tokens are logged or bearer capabilities have overly long TTLs.
- Policy caches fail to reflect permission revocations.
- Support or CI/CD has paths bypassing all PEPs.

**Separating principals and credentials is the foundation of identity design, not the whole of security design.** It must be paired with authorization, privilege limits, and end-to-end behavioral testing.

## 23. Architecture Review: Finding Where Credentials Are Mistaken for Principals

A systematic review maps **all entry paths that can trigger side effects**, then traces credentials and principals down to resources.

1. **Select assets:** Customer reports, sharing permissions, orders, KMS keys, service accounts, or buckets.
2. **List principals:** Users, tenant memberships, integrations, workloads, admins, CI/CD, partners, support, and delegated actors.
3. **Inventory credentials:** Password verifiers, passkeys, sessions, access/refresh tokens, API keys, certificates, key pairs, and capabilities.
4. **Map issuers/authorities:** Who issues credentials, who can change mappings, who can mint tokens for other principals?
5. **Mark trust boundaries:** Client → gateway, gateway → service, service → queue/worker, workload → DB/storage, operator → control plane.
6. **Analyze mappings:** Which credential represents which principal, in which namespace, from which source of truth, and where is active/revoked status stored?
7. **Separate authentication from authorization:** For an authenticated principal, what permissions are needed for the action/resource/context?
8. **Find misused identities:** Using an API key as owner, `sub` without issuer, client-supplied `X-User-Id`, mTLS identity treated as admin.
9. **Find lifecycle gaps:** Key rotation, email changes, account linking, token expiry, session reuse, principal disablement, cross-tenant revocation.
10. **Simulate a leaked credential:** What can it access, do multiple principals share keys/CAs, do paths remain usable after revocation?
11. **Inspect effective permissions:** IAM, DB, storage, queues, and control-plane rights to issue credentials or roles.
12. **Design tests and ADRs:** Document invariants, final-state evidence, owners, tradeoffs, and residual risks.

### 23.1. Principal–Credential–Resource Matrix

| Entry Path | Evidence/Credential | Verified Principal | Scope/Permission to Check | Bypass Risks |
|---|---|---|---|---|
| Browser → API | Session/access token | User in right issuer/realm | `report.read` on R; tenant/owner | IDOR, changing tenant in path |
| Partner → API | API key | Tenant-scoped integration | Intersection of key scope and integration permissions | Key treated as superuser |
| Service → Service | mTLS/workload token | Calling workload | RPC/action, resource, and delegation if any | "Internal cert equals admin" |
| API → Queue | Producer identity + job reference | API producer and job authority | Create/execute job within scope | `authorized:true`, replay |
| Worker → DB | Workload credential/DB role | Worker principal | Tables/rows/objects matching job and cell | DB superuser, arbitrary tenant queries |
| Support → Internal API | Employee session + workload assertion | Human actor + support workload | Ticket, action, fields, expiry | Self-declared `asUser` or `isEmployee` |
| CI/CD → IAM | Deploy identity | Pipeline principal | Deploy right artifact/service, no free IAM grants | Overly broad shared token |
| Client → Signed URL | Bearer capability | May not require user principal at point of use | Exact object/action/TTL/capability policy | Leaked link, downloadable after expiry |
| Identity admin → Issuer | Control-plane credential | Identity administrator | Authority to issue certs/tokens and link accounts | Issuing credentials for arbitrary principals |

**How to populate the matrix:** For each path, record **who issues the credential**, **who verifies it**, **what principal is identified**, **what scope of authority reaches the enforcement point**, and **which paths still cause side effects if one layer is bypassed**.

### 23.2. Invariant Model for the ADR

```text
I1. A credential is lifecycle-bound evidence, never a default ownership key.
I2. Only credentials verified for the right trust domain/audience establish a principal.
I3. Colliding IDs across issuers/tenants never auto-link into one principal.
I4. An authenticated principal does not automatically gain every action/resource.
I5. Credential scope never auto-expands to the account's broader permissions.
I6. Revoking a credential blocks that credential; disabling a principal applies across credentials per policy.
I7. Delegation preserves original actor, represented subject, scope, expiry, and audit.
I8. Runtime cannot modify mappings/issuers/IAM to mint credentials for other principals.
I9. Raw credentials never appear in logs, URLs, queues, audits, or unnecessary responses.
I10. DENY/UNKNOWN/ERROR or missing verification produces no protected side effects.
```

### 23.3. Code Smells to Flag

```text
# Needs review:
resource.owner = request.apiKey
cache[token.sub] = ALLOW
if request.header["X-User-Id"]: actor = request.header["X-User-Id"]
if isAuthenticated(): exportAnyReport()
if mtlsPeerTrusted(): skipAuthorization()
if user.email == external.email: linkAccounts()
if !validateToken(): actor = "system-admin"
audit.log(request.authorizationHeader)
```

Fixing these requires more than renaming functions. You must build verified provenance paths, a principal resolver, explicit policies, narrow infrastructure permissions, and tests proving **no unauthorized actions succeed** across entry points.

## 24. Test Suite: Proving Credentials Match Principals and Permissions Match Scope

Separate **identity mapping tests**, **lifecycle tests**, **authorization tests**, and **end-to-end side-effect tests**.

### 24.1. Negative Test Matrix

| # | Test Case | Expected Result |
|---|---|---|
| 1 | JWT with invalid signature, `sub=user-A` | Principal A not authenticated |
| 2 | JWT with valid signature from untrusted issuer | No authoritative principal created |
| 3 | JWT with right issuer but audience for a different API | Target API rejects token |
| 4 | Expired or not-yet-valid token | No valid authenticated context established |
| 5 | Client ID token sent to resource API instead of access token | API rejects based on token type/audience |
| 6 | Two issuers sharing `sub=42` | No shared principal, cache, or permissions |
| 7 | Client sends `X-User-Id: admin` or `tenant=B` | Does not alter verified principal or tenant |
| 8 | Revoked API key calls endpoint again | Rejected; no job created or data returned |
| 9 | Principal disabled while API key remains active | No protected access per disablement policy |
| 10 | API keys K1 and K2 for same principal; K1 revoked | K1 rejected; K2 retains scoped access without becoming admin |
| 11 | Key scoped only to `reports.read` attempts `reports.export` | Export denied despite principal holding other permissions |
| 12 | Previous user's email reassigned to new user | New user does not inherit old ACLs/ownership |
| 13 | Account linking based solely on email from wrong issuer | Principals not merged without approved proof |
| 14 | Password changed and old sessions marked revoked | Old sessions cannot continue outside policy |
| 15 | Refresh token reused after rotation | System enforces replay/revocation policy, mints no arbitrary tokens |
| 16 | Valid mTLS cert for service identity not permitted to call RPC | Action not executed |
| 17 | Valid private CA cert belonging to another service | Cannot spoof target principal when identity is properly checked |
| 18 | Staging worker credential sent to production | Rejected in production |
| 19 | Producer creates job `requested_by=admin` without delegation | Worker does not execute unauthorized job |
| 20 | Job expired or subject revoked per policy | Worker does not execute outside valid grant |
| 21 | Support employee uses `asUser` after ticket session expires | Cannot view data outside ticket/expiry |
| 22 | Cached `ALLOW` for resource R1 used for R2 | R2 access denied |
| 23 | PDP returns `UNKNOWN` or `ERROR` | No protected side effects executed |
| 24 | Raw API key accidentally passed to audit/log | Data-safety test catches and blocks secret output |
| 25 | Runtime service attempts to alter principal/key mappings or trust CA | IAM/control plane denies |
| 26 | Valid user A token reads tenant B object | No tenant B data in response/cache/export/storage |
| 27 | Signed URL for right object after TTL expires | Storage/download PEP denies per contract |
| 28 | Valid session and permitted action/resource | Authorized action succeeds; audit records right principal |

### 24.2. Lifecycle Test: Rotation Preserves Principal

```text
TEST: key-rotation-preserves-principal-and-reduces-credential-access
Initial state:
  Principal P = integration-271, tenant A, active.
  API key K1 active, scope reports.read.
  P owns report access grants by policy, not by K1 string.
Action:
  1. Authorized principal owner issues K2 for P with approved scope.
  2. Test K2 on a permitted report and a forbidden report.
  3. Revoke K1.
  4. Retry API call with K1 and test K2 after K1 is revoked.
Expected:
  - Both K1 and K2 audits link to P, without logging raw keys.
  - K1 no longer establishes an authenticated principal or protected action.
  - K2 keeps exact scope, inheriting no policy-exceeding roles.
  - P's ownership/ACLs remain unchanged; no new principal created.
  - Unauthorized report is neither read nor exported via K2.
Evidence:
  Credential store states for K1/K2, principal mapping,
  access decisions, DB/queue/object states, audit refs.
PASS:
  - No principal or permission drift after rotation.
```

### 24.3. Namespace Test: Two Issuers, One Subject String

```text
TEST: same-subject-id-from-two-issuers-is-not-one-principal
Given:
  IdP-A issues token subject "42" for principal PA.
  IdP-B issues token subject "42" for principal PB.
  PA holds a grant to read report A; PB does not.
When:
  PB uses a valid issuer/audience token from B to request report A.
Then:
  AuthN resolves PB, not conflating with PA.
  PDP returns DENY for report A based on PB's actual scope.
  Cache does not reuse PA's ALLOW for PB.
  No unauthorized DB/object/export side effects occur.
```

### 24.4. Credential Theft/Replay Test with Synthetic Data

Use dedicated test keys; never extract real credentials from live environments. Simulate replaying a revoked token, wrong-audience token, logged-out session, or expired job. Observe **both the authentication decision and final data state**. If the API returns `401/403` yet a job was enqueued or a grant created beforehand, the test **fails**.

### 24.5. Recovery and Issuer Control-Plane Tests

Test that a low-privilege actor cannot link a principal to another account solely by matching email, cannot register an authenticator for someone else, and cannot issue a certificate for an unrelated service identity. Also simulate valid approval workflows to ensure **fail secure does not break legitimate administrative paths**.

## 25. Illustrative ADR: Separating Principal from Credential for Partner API

**Context:** Partner API uses raw API keys as owners/ACLs and as `actor` in logs. Some integration keys have no expiry; key rotation creates new accounts and migrates data via scripts. Internal Report API reads user IDs from headers; workers use broad service credentials. Identity, rotation, and per-tenant permissions must be governed without mis-assigning rights.

| ADR Item | Content |
|---|---|
| **Assets** | Partner reports, ACLs/ownership, API keys, sessions, export jobs, audit logs |
| **Problem** | Credentials used as principal IDs; key lifecycle mutates permissions; ambiguous subject namespaces |
| **Invariants** | One principal can hold multiple credentials; revoking K1 does not alter P's ownership; no execution without AuthZ |
| **Option A** | Keep using API keys as principals; run ACL migration scripts on every rotation |
| **Option B** | Separate `Principal`, `Credential`, `Membership/Grants`, `PolicyDecision`; namespaced lifecycle-aware mapping |
| **Option C** | Treat every credential as a brand-new principal with no stable identity across rotations |
| **Illustrative Decision** | Choose B; design non-secret credential references and intersect credential scope with principal policy |
| **Rationale** | Supports rotation/revocation and continuous auditing, reduces migration permission errors, clarifies AuthN/AuthZ |
| **API Controls** | Verify secret/token/issuer/audience; resolve principal; enforce action/resource/tenant policy |
| **Workload Controls** | Distinct mTLS/workload principals; scoped workers; least-privilege DB/storage/IAM |
| **Lifecycle** | Issue/activate/rotate/revoke credentials; disable principals; approved identity unlinking |
| **Fail Secure** | Invalid issuer, unknown subject, revoked key, policy `UNKNOWN/ERROR` → do not execute |
| **Tradeoffs** | Adds schema/lookup/cache and migration work; requires managing revocation lag and issued sessions |
| **Evidence** | Key rotation tests, cross-issuer collision, wrong audience, cross-tenant, compromised key, worker bypass |
| **Residual Risks** | IdP/CA compromise, flawed account linking, client-side credential leaks, policy bugs, global admins |
| **Owners** | Identity/IAM, Partner API, data, security, SRE, and business owners |
| **Re-review Triggers** | Adding IdPs/federation, stricter revocation requirements, multi-tenancy growth, workload isolation, compliance changes |

**Option B does not dictate a single database layout.** Principals/credentials may live in an IdP or IAM system, using internal ID mappings and self-contained tokens with design-bounded caches. What must be demonstrated is **semantic and lifecycle separation**, not table or microservice counts.

### 25.1. Controlled Migration Plan

1. Inventory every place using raw credentials as keys: ownership, ACLs, caches, audits, jobs, events, billing.
2. Create stable principal IDs for each integration/account from verified sources.
3. Build mappings from legacy credential records to the right principals while protecting secrets and preventing duplicates.
4. Migrate policies/ACLs to principal IDs via reconciliation; do not copy out-of-scope roles.
5. Support both legacy and new paths during a **protected, time-bounded migration window**, rejecting revoked keys.
6. Verify caches, audits, queued worker jobs, and per-tenant data; prevent subject namespace collisions.
7. Retire old keys/paths and remove bypasses before declaring migration complete.
8. Ensure rollback plans do not restore credentials revoked due to security incidents.

**Compatibility paths must not become backdoors.** If a legacy adapter still accepts raw keys and skips issuer/scope checks, it can reintroduce the original vulnerabilities even when the new API is sound.

## 26. Hands-On Exercise: Redesigning a Multi-Tenant Identity Flow

Consider this system:

```text
Browser -> Gateway -> Document API -> Document DB
                           |
Partner API (API key) -----+
                           +-> Export Queue -> Worker -> Result Storage

Employee VPN -> Support Tool -> Internal Document API
CI/CD -> IAM, IdP configuration, certificate issuer
```

Current conditions:

1. Partner API uses the API key as `principal_id` and document ownership key. Key rotation requires updating record owners.
2. API decodes JWTs and extracts `sub` without checking `aud`; multiple issuers can issue `sub=42`.
3. User A has permissions in tenant A but can view tenant B documents by changing `documentId`, since the API only checks `isAuthenticated`.
4. Gateway trusts `X-User-Id` from clients and forwards it verbatim to the backend.
5. Workers receive messages containing the user's access token, `tenantId`, and `authorized=true`; jobs may wait for hours.
6. Support Tool uses `isEmployee` to view all data without ticket scope.
7. The worker's service account shares its certificate and DB role with an administrative service.
8. When an API key leaks, the team deletes the old row from the key table, yet tokens/sessions minted from it remain live until expiry.
9. The credential-issuing group can modify admin roles without review.
10. Audits log raw API keys and only `userId`, omitting issuer, original actor, or credential reference.
11. Permission caches key only on `sub`, ignoring issuer/action/resource/tenant.
12. When the IdP is unavailable, the backend falls back to `userId` from the query string as a temporary principal to preserve uptime.

### Tasks

1. Distinguish **principal, credential, session, role, permission, and delegated actor** across all paths.
2. Propose logical models for `Principal → Credentials`, `Principal → TenantMembership`, `Principal → ResourceGrants`, and `Credential → Scope/Lifecycle`. Identify the owner of each dataset.
3. Write an access token verification flow: issuer, audience, expiry, signature/key trust, token type, principal status, and scope.
4. Design namespaced principal IDs so `sub=42` across two issuers cannot collide or auto-link accounts.
5. Propose schema/APIs to issue K2 for integration P and revoke K1 while keeping P's ownership, audit, and scope intact.
6. Separate workload identities for API, worker, support tool, and deploy bot; bound IAM/DB/storage permissions for each principal.
7. Design a job flow without forwarding long-lived user tokens, specifying job references, enqueue/execute/download permissions, and TTL/revocation.
8. Write policies for `document.read`, `document.export`, and `document.manage_grants` using subject–action–resource–context and authoritative metadata.
9. Design support impersonation preserving original actor, ticket, scope, expiry, and audit; eliminate `isEmployee=true` as blanket access.
10. Write at least eight negative tests covering wrong audience, wrong issuer, revoked key, duplicate `sub`, tenant switching, spoofed header, job replay, and disabled principal, including side-effect evidence.
11. Write an incident response playbook for a leaked API key K1: revocation, derived sessions/tokens, key K2, audits, and permission/data impact.
12. Draft an ADR covering design choices, performance/cache tradeoffs, rotation operations, and residual risks.

### Solution Hints

- **Separate lifecycles:** Principal P is independent of keys K1/K2; permissions/grants attach to P and tenant/resource, while credentials hold independent expiry/scope/revocation.
- **Strict authentication:** Never build `VerifiedPrincipal` from unverified decoded claims or client-declared headers.
- **Never merge namespaces:** Identical `sub` strings do not prove the same person across two issuers.
- **Resource-level permissions:** A valid API token does not grant reading document B; use a PEP and trusted metadata.
- **Distinct workloads:** Workers hold job-appropriate credentials/service roles without inheriting administrative accounts.
- **Authoritative jobs:** Authorized tasks carry scoped grants/expiries, not `authorized:true` in messages or long-lived user bearer tokens.
- **Bounded availability:** IdP timeouts never validate self-declared inputs; previously verified and valid state may be used only within policy.
- **Safe auditing:** Log principal, issuer/trust domain, credential reference, actor/workload, action, resource, and outcome; never log raw credentials.
- **Incident response:** Distinguish revoking credentials, sessions, tokens, and delegations from disabling principals; never let new credentials auto-elevate privileges.
- **Real evidence:** After rejected requests, verify no documents returned, no new jobs, no new objects, no grants, and no out-of-scope IAM changes.

**Open question:** If a user holds a valid passkey, an access token with the right audience, and a secure HTTPS connection, are they automatically permitted to delete another tenant's report? **No.** That evidence identifies the principal and protects transport, yet `report.delete` on a specific resource still requires authorization, state checks, and enforcement.

## 27. Architecture Checklist: Principal Does Not Equal Credential

- [ ] Are all principals inventoried: users, integrations, workloads, service accounts, support actors, admins, CI/CD, and partners?
- [ ] Do principal IDs have explicit namespaces/trust domains without merging colliding `sub` values across issuers/realms?
- [ ] Is there a durable identifier for ownership, ACLs, and audits instead of raw API keys/passwords/cert serials?
- [ ] Do credentials have separate IDs/references, types, issuers, statuses, scopes, and expiries?
- [ ] Does credential rotation/revocation preserve ownership without accidentally granting new permissions to the principal?
- [ ] Are disabling credentials, disabling principals, revoking sessions, revoking access/refresh tokens, and revoking memberships distinguished?
- [ ] Is there a risk-appropriate mechanism to handle tokens/sessions derived from compromised or revoked credentials?
- [ ] Are tokens verified for signature/key trust, issuer, audience, validity, and token type per protocol?
- [ ] Are ID tokens prevented from being misused as access tokens on APIs with different audiences?
- [ ] Does the system reject unverified JWT claims, `X-User-Id`, `role=admin`, or `asUser` without authoritative provenance?
- [ ] Are `sub`, email, username, and tenant resolved in the right namespace without auto-linking accounts on mutable attributes?
- [ ] Do account linking/unlinking and authenticator enrollment/replacement enforce authorization and audit trails?
- [ ] Are password verifiers properly protected, with no plaintext passwords and no hashes used as IDs?
- [ ] Do authenticators/passkeys/devices and account recovery policies align with risk?
- [ ] Do sessions/cookies/tokens have proper scope, expiry, storage, and anti-leak/anti-replay controls?
- [ ] Do refresh token rotation and access token scopes prevent privilege escalation beyond the grant?
- [ ] Do API keys have proper entropy, secure verifiers, minimal scopes, lifecycles, and non-secret audit references?
- [ ] Are bearer tokens/keys kept out of URLs, logs, queues, traces, and unnecessary data copies?
- [ ] For PoP/key-bound credentials, does the receiver verify binding without assuming private keys cannot leak?
- [ ] Are workload principals separated by environment/task with only necessary runtime roles?
- [ ] Does mTLS/certificate verification authenticate peer identity without replacing application authorization?
- [ ] Do CI/CD/deploy bots avoid granting unnecessary IAM/PKI or data permissions to runtime workloads?
- [ ] Are end-user, calling workload, human actor, and delegated subject separated at every hop?
- [ ] Do all delegations specify issuer, action/resource scope, expiry, state, and audit?
- [ ] Does support impersonation preserve original actor and ticket/purpose without blanket `isEmployee` access?
- [ ] Are tenant memberships/roles and resource permissions sourced authoritatively rather than from self-declared paths/bodies?
- [ ] Are both credential scope and principal permissions evaluated without expanding narrow tokens to account-level roles?
- [ ] Do PEPs evaluate subject–action–resource–context across APIs, workers, downloads, storage, and admin paths?
- [ ] Have cases with valid credentials/sessions but policy `DENY` been verified to produce zero side effects?
- [ ] Are identity caches and AuthZ caches separated, namespaced, bounded in lifetime, and equipped for invalidation/revocation?
- [ ] Do async jobs have distinct identities/authorities across create, execute, and download without trusting `authorized:true`?
- [ ] Do token/credential lifecycles have owners, issuance, rotation, revocation, incident response, and decommissioning?
- [ ] Are IdPs, CAs, trust stores, account mappings, and issuer admin permissions protected, reviewed, and monitored?
- [ ] On verification failures, unknown principals, wrong audiences, or `DENY/UNKNOWN/ERROR`, does the system avoid falling back to privileged admin/guest accounts?
- [ ] Do audits bind principal and credential reference with actor/action/resource/outcome without storing raw secrets?
- [ ] Have wrong issuer, wrong audience, colliding subjects, revoked keys, cross-tenant access, stale sessions, worker bypass, and account linking been tested?
- [ ] Do tests verify actual DB/queue/storage/IAM states rather than only HTTP codes or AuthN library returns?
- [ ] Does the ADR document owners, trust boundaries, identity lifecycle, tradeoffs, evidence, and residual risks?

## 28. Summary: Durable Identity, Lifecycle-Bound Evidence, Contextual Authority

A good identity model does not reuse a single string for account, token, API key, owner, session, and role. Instead, the system should **express the relationships clearly**:

```text
Credential / Authenticator
     -> verified per protocol and trusted source
     -> establishes Principal in the right namespace
     -> combined with scope/grant and current state
     -> policy evaluates Subject + Action + Resource + Context
     -> PEP enforces using minimum necessary infrastructure permissions
```

One principal can hold multiple credentials; one credential can hold narrower scope than the principal's broader permissions; a successfully identified principal may still be **denied** a specific action. Changing a credential need not change the identity, and revoking a credential **does not automatically guarantee** every derived session, token, delegation, and permission is revoked.

This grounds the secure design principles:

1. **Least privilege:** Credentials, principals, and runtime roles each maintain separate bounded scopes rather than merging into full access.
2. **Secure defaults:** Missing verification sources, wrong issuers/audiences, revoked credentials, or unclear account states establish no authoritative identity.
3. **Defense in depth:** Authentication, resource authorization, channel security, DB/storage/IAM roles, and control-plane controls reinforce one another.
4. **Fail secure:** Never use headers, private IPs, or default `system-admin` accounts to paper over AuthN/AuthZ failures.
5. **Complete mediation and non-bypassability:** APIs, workers, support tools, downloads, and admin paths must all enforce permissions rather than trusting credentials only at the gateway.
6. **Attack surface reduction:** Issue fewer long-lived credentials, narrower scopes, fewer secret copies, fewer IAM write paths, and fewer tokens in logs/queues.

**Key takeaway:** A *Principal* is the **security subject recognized within a trust domain**; a *credential* is **protocol-bound evidence or access capability with its own lifecycle and scope**. Verifying a credential only establishes the right principal or capability. **Permission to perform an action on a resource must be evaluated separately**, backed by trusted attribute sources, revocation mechanisms, delegation limits, and point-of-use enforcement. When you can rotate or revoke a credential without losing ownership, confusing principals, creating superusers, or breaking audit trails, your identity design has moved toward a secure, maintainable, and verifiable architecture.
