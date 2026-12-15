# Secret Usage Review: Evaluating Secret Usage Design with Evidence

A development team deploys a report-export service to production. The database password is retrieved from a secret manager, so during review the team concludes "secrets are already secure." However, the credential is shared between reporting and analytics; the CI pipeline has permission to read production secrets to run smoke tests; an exception logs the entire HTTP authorization header; the secret cache has no expiration; and after an operations engineer leaves the company, the service token continues working normally.

In this situation, **the secret was not necessarily stored improperly in the secret manager**. The weaknesses lie in **who receives the secret, for what purpose it is used, which trust boundaries it crosses, how long it lives, whether copies are created, and how its authority is invalidated**.

**Secret usage review** is a security design review activity evaluating **everything about how a secret or cryptographic capability is used in a system**—from business need, generation/issuance, distribution, storage, consumption, caching, logging, rotation, revocation, and recovery through auditing. Reviews do not stop at asking "is the password hardcoded?" but require an evidence-backed argument demonstrating **right identity, right purpose, right permissions, right environment, right lifetime, and no out-of-policy usage paths**.

Within the **Security design review** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this lesson places secret usage inside a security assurance program: building and evaluating evidence that the system meets security objectives—from threat modeling, security requirements, and controls to testing, findings, remediation, and continuous assurance.

> **Core principle:** Secret managers, KMS, or HSMs are important protective components, yet **they do not replace controlling which subjects may use a secret, decrypt/sign permissions, data scope, and where plaintext appears**. A credible review connects **secret purpose → trust boundary → access and usage policy → failure handling → verification → evidence → residual risk**.

## 1. Objectives and Outputs of a Review

A solid security design review must answer:

1. **What is the secret and what is it used for?** Is it a password, API token, signing key, mTLS private key, or temporary credential?
2. **Who creates and owns it?** Are owner, service, environment, approval, and lifecycle clear?
3. **Where does the secret appear?** Source, build, CI, deployment, runtime, memory, logs, backups, error handling, and support channels?
4. **Who can retrieve or use it?** Direct permissions, indirect permissions, inheritance, role assumptions, workload identities, admins, and break-glass?
5. **Must the secret ever cross the trust boundary?** Can managed signing/decryption operations, token federation, or secretless authentication replace sending raw secrets into the application?
6. **Are scope and lifetime defined?** Which tenant, service, environment, purpose, action, resource, and TTL bind the credential?
7. **What happens when missing, expired, compromised, or when the provider fails?** Are there hardcoded fallbacks or debug bypasses?
8. **Can it be rotated/revoked/retired and proven effective?** How are consumers, connection pools, cached tokens, sessions, and backups handled?
9. **What evidence supports this?** Design files, policy versions, runtime effective permissions, tests, audit logs, inventories, and findings?
10. **What limitations remain?** Legacy paths, shared credentials, provider constraints, inaccessible logs, or unexecuted tests?

### 1.1. Evaluable Deliverables

A review session should produce or update:

- **Secret usage inventory:** list of secret IDs/references, types, purposes, owners, consumers, and data classifications; **containing zero raw secret values**.
- **Secret data-flow diagram:** flows of issuance, retrieval, usage, caching, logging, backup, revocation, and trust boundaries.
- **Threat model:** attacker assumptions, CI/workload/KMS access capabilities, misuse paths, blast radius.
- **Usage policy:** identities, permissions, resources, environments, allowed operations, TTL, and denied behaviors.
- **Requirement/control mapping:** each risk paired with corresponding requirements/controls/tests.
- **Verification plan:** positive, negative, rotation, revocation, outage, and runtime checks.
- **Evidence package:** sourced references to configs, API policies, review records, test outputs, and audit events.
- **Findings and decisions:** severity, owner, deadline, remediation, exceptions, residual risks, and retests.
- **Scoped approval:** who accepts the design, which assumptions remain unproven, and when to reassess.

**Design review is not full runtime certification.** An accurate architecture diagram helps evaluate design effectiveness, yet implementation and operating effectiveness still require verification.

## 2. Distinguishing Secrets, Sensitive Data, and Cryptographic Capabilities

### 2.1. What Is a Secret?

A **secret** is a value whose disclosure or unauthorized use can grant access, spoof identity, execute sensitive cryptographic operations, or defeat protective controls. Examples:

| Category | Examples | Risk If Exposed or Misused |
|---|---|---|
| **Human credential** | Password, recovery code, MFA seed | Account takeover, unauthorized recovery |
| **Machine credential** | API key, OAuth client secret, DB password | Service impersonation, data read/write |
| **Access artifact** | Bearer access token, refresh token, session cookie | Session hijack, token replay |
| **Private key** | TLS/mTLS key, JWT signing key, code-signing key | Endpoint spoofing, forging tokens or artifacts |
| **Symmetric crypto key** | DEK, KEK, HMAC key | Ciphertext decryption, MAC forgery, wider blast radius |
| **Bootstrap secret** | Initial admin enrollment token, join token | Unauthorized device/workload registration |
| **Infrastructure credential** | Cloud access key, database account, Git deploy token | Lateral movement, control-plane compromise |
| **Webhook signing secret** | Shared key for event integrity | Payload spoofing, event-origin spoofing |
| **Certificate/credential bundle** | Keystore containing private key and password | Identity recovery or signing capability theft |
| **Emergency credential** | Break-glass token/credential | Privileged access bypassing standard flows |

A **public key, public certificate, key ID, or hash of a public file** is typically not a secret merely because its name contains "key" or "certificate." Conversely, an **access token sitting in logs** remains a secret even if it looks like a random string.

### 2.2. Secrets vs. PII / Confidential Business Data

Student records, financial reports, and personal data may need encryption and strong access controls, yet are not necessarily **credentials or cryptographic secrets**. Secret usage review focuses on values that **grant/represent authority** or perform cryptographic operations; data protection review evaluates broader data security. Both reviews intersect at logging, encryption, exports, and key custody.

### 2.3. Key Possession vs. Key Usage Authority

A **non-exportable** private key in KMS/HSM may never leave the module, yet a service authorized to sign arbitrary JWTs can still mint unauthorized tokens. Therefore distinguish:

- **Key material exposure:** can raw key bytes be extracted?
- **Operation misuse:** can callers invoke sign/decrypt/unwrap beyond policy?
- **Business authorization:** was the requested operation approved by delegation/business rules?
- **Attestation/validation scope:** what does module evidence support, and what are its limits?

**A secret whose bytes never leak can still be abused via APIs.** Reviews must inspect operation permissions.

## 3. Review Scope and Selecting Trust Boundaries

Do not merely grep for strings in code. Start from use cases and subjects.

A multi-tenant SaaS system may include:

- Browser/mobile users logging in via IdP.
- API gateway authenticating requests.
- Learning service calling databases via workload identity or credentials.
- Export worker reading object storage and calling an email provider.
- CI/CD deploying images and provisioning roles.
- Secret manager or KMS issuing short-lived credentials or performing cryptographic operations.
- Logging/SIEM receiving telemetry.
- Backup/DR copying data and storing encrypted metadata.
- Operators/incident teams using break-glass access.

### 3.1. Data-Flow Diagram: Where Do Secrets Appear?

~~~mermaid
flowchart LR
    DEV["Developer workstation"] -->|Commit / PR| REPO["Source repository"]
    REPO --> CI["CI pipeline"]
    CI -->|Build image / manifest| REG["Artifact registry"]
    REG --> DEP["Deployment control plane"]
    ID["Workload identity / IdP"] --> BROKER["Secret manager / credential broker"]
    DEP --> APP["Application runtime"]
    APP -->|Authenticate and request| BROKER
    BROKER -->|Short-lived credential, if needed| APP
    APP -->|Use scoped credential| DB[("Database / external API")]
    APP -->|Sign or decrypt operation| KMS["KMS / HSM"]
    APP --> LOG["Logs / traces / diagnostics"]
    APP --> CACHE["Process memory / cache"]
    BROKER --> AUD["Access audit"]
    KMS --> AUD
    APP --> AUD
    BK[("Backup / snapshots")] -. "May capture config, data or ciphertext" .-> APP
~~~

**Arrows do not imply raw secrets must be copied.** For example, a signing key can **reside solely inside an HSM**, while the application sends authorized signing requests. With workload federation, applications obtain short-lived tokens instead of long-lived passwords.

### 3.2. Trust Boundaries and Review Questions

| Boundary | Questions | Controls to Inspect |
|---|---|---|
| Developer → repository | Could secrets enter commits, PR descriptions, or test fixtures? | Secret scanning, reviews, history remediation |
| Repository → CI | Can CI read unnecessary production secrets? | OIDC federation, scoped environments, approvals |
| CI → artifact | Does the build bake keys into image layers or SBOM outputs? | Artifact inspection, scans, runtime injection |
| Control plane → workload | Who can edit service accounts, secret mounts, env vars, and deployments? | IAM/RBAC, admission controls, change management |
| Workload → manager | True caller identity, trusted channel, and secret paths? | Workload auth, mutual trust, policies |
| Manager → runtime | Are raw secrets truly needed? Any caching/logging? | Dynamic credentials, TTL, protected transit, data handling |
| Workload → downstream | Do credentials grant permissions strictly for the right API/DB/resource? | Resource/action scopes, audience, tenant |
| Workload → KMS/HSM | Are decrypt/sign/unwrap permissions broader than needed? | Operation-based grants, business policies |
| Runtime → logs/diagnostics | Could passwords/tokens/headers/stacks/heaps leak? | Redaction, schema allowlists, observability tests |
| Runtime → backups/DR | Are configs, key materials, or credentials captured? | Backup scope, retention, encryption/key access |
| Operations → production | Can support/debugging/break-glass view secrets? | PAM, approvals, auditable procedures |

### 3.3. Do Not Overlook "Side Paths"

Secret leaks frequently occur outside primary APIs: build artifacts, container image layers, support bundles, error-tracking attachments, chat messages, CI consoles, terminal histories, process arguments, crash dumps, telemetry SDKs, object exports, local caches, or tickets.

A secret scanner reporting **zero findings** does not prove those runtime paths are safe. Build an inventory by **producers, stores, transports, consumers, and sinks**.

## 4. Threat Modeling for Secret Usage

### 4.1. Assets, Actors, and Attacker Goals

Actors to consider:

- Internet attackers attempting to steal tokens via web vulnerabilities.
- Malicious/compromised insiders with repo, log, or production shell read access.
- Compromised CI runners or supply-chain dependencies.
- Compromised workloads reading process environments/memory.
- Compromised third-party integrations.
- Administrators with permissions to edit IAM/KMS policies.
- Attackers with read access to backups/snapshots/object storage.
- Valid token holders acting beyond business purpose.

Risk scenarios must detail **concrete access paths and impacts**, not merely label "credential leak."

### 4.2. Threat Scenarios via STRIDE

| Category | Scenario | Impact | Control Direction |
|---|---|---|---|
| **Spoofing** | Token copied from logs and used to spoof a service | Unauthorized access | Token scope/audience/TTL, redaction, sender-constraining where suited |
| **Tampering** | CI swaps secret reference to another environment's key | Wrong key used or out-of-scope decryption | Approved references, deployment policies, reviewers |
| **Repudiation** | Multiple workers share one credential | Cannot attribute action origin | Per-workload identities, audit correlation |
| **Information disclosure** | Secret appears in error events, heap dumps, debug endpoints | Credential/key exposure | Minimize secret copies, restricted diagnostics |
| **Denial of service** | KMS fails; app falls back to legacy key or stalls broadly | Loss of confidentiality or availability | HA/DR, fail-safe behavior, runbooks |
| **Elevation of privilege** | Service holds permission to alter its own IAM/KMS grants | Self-escalating privileges | SoD, restricted control plane, approvals |

### 4.3. A Verifiable Risk Scenario

**RISK-SECRET-01:** A developer authorized to view CI logs without production database access could obtain production credentials if builds print secret retrieval outputs to the console.

- **Threat boundary:** CI runner → CI logging service → developer group.
- **Asset:** production DB credential.
- **Precondition:** runner has access to the credential or an artifact containing it.
- **Impact:** production data read/modified outside policy.
- **Requirement:** routine CI builds must not receive production DB secrets; if deployment needs credentials, use runtime workload identity/dynamic secret injection; logs must redact per schema.
- **Test:** pass a synthetic secret canary through CI, inspect outputs/artifacts; test runner role cannot read production secrets.
- **Evidence:** CI IAM policies, runtime run records, negative access tests, redacted logs.
- **Residual risk:** privileged CI admins can still alter pipelines; requires pipeline governance and approvals.

## 5. Secret Lifecycle: Every Stage Is a Review Point

~~~mermaid
flowchart TD
    A["Business purpose / asset & risk"] --> B["Approve secret type and owner"]
    B --> C["Generate / issue / enroll"]
    C --> D["Store under protected custody"]
    D --> E["Distribute or allow cryptographic operation"]
    E --> F["Consume with least privilege"]
    F --> G["Observe usage without logging value"]
    G --> H{"Rotate / expire / incident / role change?"}
    H -- "No" --> F
    H -- "Yes" --> I["Rotate / replace or revoke"]
    I --> J["Invalidate consumers, sessions and caches"]
    J --> K["Retest effective access and availability"]
    K --> L["Retire / destroy or retain as authorized"]
    L --> M["Evidence, audit and reassessment"]
~~~

### 5.1. Generation/Issuance

- Are secrets generated using suitable randomness sources and approved tools?
- Do keys/algorithms comply with cryptographic policy?
- Are sample/default secrets ever shared across customers?
- Do credentials bind owner, environment, service identity, and purpose?
- Is initial distribution protected from email/chat/plaintext tickets?
- Do keys/credentials have clear expiration or revocation methods?
- Can long-lived secrets be replaced with workload identity or federation?

### 5.2. Storage/Custody

- Where do copies exist: source control, images, CI vars, secret managers, files, env vars, memory, backups, logs?
- Which copy is the source of truth?
- Who can read raw values versus who can only invoke operations?
- Are keys protecting the secret store managed separately from data and accounts?
- Are reads, issuances, rotations, revocations, and policy edits audited?
- Are encryption at rest/HA/replication/backups required for the secret store?

### 5.3. Distribution/Consumption

- Which channel delivers secrets? TLS, platform mounts, IPC, SDKs, sidecars, credential brokers?
- Does the app truly need the raw key/password?
- Does the secret enter a process with a wider trust boundary?
- Can it copy into child processes, argv, temp filesystems, or crash dumps?
- Do consumers handle expiry/revocation and rotation inside connection pools?
- Is any secret reused across multiple audiences/tenants/purposes?

### 5.4. Rotation/Revocation/Destruction

- Are triggers scheduled periodically and on compromise, vendor change, privilege change, or employee departure?
- Can consumers transition without exceeding acceptable downtime?
- Are old credentials genuinely rejected past the cutoff?
- Are active sessions/tokens/caches/signed URLs revoked or expired within targets?
- Are backups of secrets/keys still required to restore historical data?
- Is there evidence proving revocation took effect, beyond a "disabled" UI flag?

## 6. Secret Inventory: Recording Without Creating New Leaks

An inventory can track:

| Field | Purpose |
|---|---|
| **Secret reference** | Logical ID or safe path, never containing secret values |
| **Secret type** | API token, DB credential, private key, HMAC key, signing capability |
| **Business purpose** | Why it is needed; which actions are permitted |
| **Producer / issuer** | Source issuing, registering, or generating it |
| **Owner / custodian** | Person responsible for business use and key custody |
| **Environment** | Dev/test/staging/prod and regional/tenant boundaries |
| **Consumers** | Authorized workload/human identities |
| **Allowed operations** | Get value, sign, decrypt, unwrap, authenticate, rotate |
| **Scope & audience** | Resource, API, tenant, database/schema, token audience |
| **TTL/lifetime** | Expiry, rotation, grace/overlap policy |
| **Storage / transit** | Vault/KMS/HSM, mounts, caches, env, processes |
| **Recovery** | Backup/restore/DR requirements and owners |
| **Audit / monitoring** | Decision logs, anomalous usage, policy edits |
| **Exception / finding** | Temporary bypasses, residual risks, and deadlines |
| **Verification** | Test IDs, evidence references, dates/versions |

### 6.1. Never Put Raw Values in Spreadsheets or Tickets

If a review asks "send the password so security can verify," the review itself is creating dangerous copies. Substitute:

- Secret ID/alias and policy.
- Effective permission reports.
- Redacted metadata.
- Attestation or valid cryptographic operation outputs.
- Controlled negative tests.
- Audit events showing actor, time, keyRef, and outcome without secrets/plaintext.

A cryptography review must never turn assessors into unnecessary consumers of raw secrets.

### 6.2. Checking Inventory Completeness

Cross-check across independent sources:
- Cloud IAM, secret manager/KMS/HSM resource listings.
- Kubernetes Secrets and workload mounts/references.
- CI/CD variables, environments, service connections.
- Application configs and outbound dependencies.
- IdP/OAuth clients, API key portals.
- Source/container/image scans.
- Runtime traces, network access, KMS audits.
- Incident records, expired credentials, backup inventories.

An uninventoried secret can still be in active use. **Never report "100% inventory" without reconciling population across independent sources.**

## 7. Can Long-Lived Secrets Be Eliminated?

A key part of security design review is asking **"do we need to create a static credential at all?"**

### 7.1. Prefer Replacing Static Secrets Where Feasible

Examples:
- Use **workload identity federation** to obtain short-lived credentials rather than storing long-lived cloud access keys.
- Use managed-rotation service mesh/mTLS identities instead of shared passwords between microservices.
- Use managed database identities where supported by the platform.
- Call HSM/KMS signing APIs instead of exporting private signing keys into apps.
- Use OAuth tokens with proper audience/scope/expiry rather than one org-wide API key.
- Use scoped, time-limited temporary presigned resource access instead of long-lived storage credentials.

**Secretless** in practice usually means **applications do not hold long-lived static secrets**. It does not mean the system has zero keys, trust anchors, tokens, or credentials at any layer. Identity broker privileges, token minting, and key controls remain risks requiring review.

### 7.2. When Static Secrets Cannot Yet Be Eliminated

A vendor API may support only a long-lived API key. In that case:
- Separate keys by environment and purpose where the provider permits.
- Restrict scopes/audience/IP/origins if provider-supported and backed by real assurance.
- Provision keys strictly to the right workload, never shared across systems.
- Store in a managed secret store; never bake into images.
- Rotate with cutover, rollback, and audit plans.
- Monitor usage/anomalies and test revocation.
- Establish exceptions/risk acceptances if short-lived baselines cannot be met.

Never "hide" keys with base64, encoding, or obfuscation and claim protection. Encoding does not provide confidentiality.

## 8. Reviewing Secret Generation and Provisioning Sources

### 8.1. Randomness and Bootstrap

Secrets like signing keys, encryption keys, session keys, or random API tokens need generation sources meeting security requirements. Review:

- Key generation via approved modules/providers.
- SecureRandom/CSPRNG and platform constraints.
- Never using fixed seeds, usernames, timestamps, or unsuitable UUIDs as key entropy.
- Key sizes, algorithms, and modes per cryptographic standards.
- Certificate/key enrollment authentication/approvals.
- Bootstrap tokens tightly scoped in lifetime, single-use where appropriate, and never reused across tenants.
- Recovery/re-provisioning procedures when secrets are lost or compromised.

### 8.2. Self-Service Secret Creation

If developers can mint production tokens, check:
- Who can create, rotate, and revoke?
- Are owners/tickets and expirations mandatory?
- Can someone self-escalate scopes or mint admin-impersonating tokens?
- Does the issuer emit audits and alerts?
- Can credentials be created outside the inventory?
- Can consumers use keys immediately while locked or pending approval?

### 8.3. Third-Party Issuers

For third parties:
- Is the key delivery channel protected?
- Are test/sandbox and production keys separated?
- Do keys support granular scopes and expirations?
- Are rotation/revocation APIs, webhooks/alerts, and recovery flows available?
- Does the third party use shared administrator accounts?
- During provider incidents, are notification and effective revocation mechanisms present?

Never assume vendor capabilities solely from an "API Keys" UI page. Inspect integration docs, configurations, and negative tests during implementation checks.

## 9. Secret Manager, KMS, and HSM: Choosing the Right Capability

| Component | Typically Supports | Misconceptions to Avoid |
|---|---|---|
| **Secret manager** | Credential storage/delivery, versioning, rotation, IAM, auditing | Having a vault does not mean consumers use secrets within scope |
| **KMS** | Key lifecycle, policies, cryptographic ops, wrapping | Broad decrypt/sign rights still enable misuse |
| **HSM** | Hardware crypto boundaries, non-exportable keys per profile | Does not enforce business authorization on its own |
| **Workload identity broker** | Workload auth and short-lived credential issuance | Does not remove the need to check issuer/audience/TTL |
| **Certificate authority / PKI** | Issuing, renewing, revoking certificates | Valid certs do not prove endpoints are uncompromised |
| **Service mesh** | TLS identities, comm policies, rotation per implementation | mTLS does not replace resource-level authorization |
| **CI/CD secret store** | Holding credentials used in pipelines | CI is a privileged control plane; isolate environments and workflows |
| **Encrypted configuration** | Encrypting configs in repos/at rest | CI/runtime still need decryption keys and proper permissions |

### 9.1. Applying the Shared Responsibility Model

Managed services handle parts of encryption, HA, or key custody, yet organizations remain responsible for:
- Grants and IAM.
- Secret path naming and classification.
- Rotation schedules and operator workflows.
- Identity trust/issuance.
- Resource authorization.
- Audit access and incident response.
- Insecure copies created after secret retrieval.
- Backups/retention/DR within scope.

### 9.2. Secret Store Encryption Does Not Prevent Read-With-Permission

If a service holds permission to read a raw DB password, an attacker controlling that service can read the password via the secret store API. Attackers can also **invoke** signing/decrypt APIs despite non-exportable keys when operations lack business policies. Therefore, **least privilege and control-plane hardening** are needed at both providers and consumers.

## 10. Reviewing Permissions: Identity, Resource, Action, and Purpose

### 10.1. Effective Permissions Matter More Than Role Names

Reviews must inspect:
- Direct roles, nested groups, inherited policies.
- Cloud account/project/organization scope.
- Service account associations and impersonation.
- Kubernetes pod create/patch, exec, and secret mounts.
- CI runners, GitHub/GitLab environment/token permissions.
- KMS decrypt/sign/unwrap vs. key-admin/policy-change operations.
- Database roles and downstream grants.
- Break-glass and emergency accounts.
- Delegated tokens, cached credentials, and mTLS identities.
- Rights to change **who can read/use secrets**, not only direct reads.

An actor lacking direct key-read rights yet holding permission to patch a deployment with a key-authorized service account still holds an escalation path.

### 10.2. Separation of Duties

Example:
- App owner proposes key usage.
- Security/key custodian approves purpose and crypto constraints per policy.
- IAM/platform owner implements grants.
- Independent reviewer verifies effective permissions.
- Auditors read logs/evidence without raw keys.
- Break-glass access is monitored and reviewed post-use.

Do not force manual multi-signatures on every low-risk request. Apply separation of duties **proportionate to secret sensitivity and misuse impact**, with provable approvals.

### 10.3. Reviewing Operation Permissions, Not Just Key Retrieval

A crypto service may expose operations:
- encrypt, decrypt.
- sign, verify.
- wrap, unwrap.
- generate/import/rotate.
- disable/destroy.
- grant/revoke permissions.
- audit/configure logging.

Inspect **operation allowlists, key/purpose scopes, environments, caller identities, conditions, and approvals**. For instance, a signing service permitting an unauthorized workload to sign arbitrary JWT payloads creates a privilege escalation path.

## 11. Reviewing Secret Distribution, Injection, and Caching

### 11.1. Ways to Inject Secrets into Workloads

| Method | Pros | Risks / Questions to Review |
|---|---|---|
| **Environment variable** | Simple integration | Can leak via diagnostics, process inspection, crash dumps, logs, child processes; rotation harder depending on app |
| **Mounted file/volume** | Separate from CLI args and app configs | File permissions, mount scope, lifecycle, backups, token cleanup, watchers/rotation |
| **Runtime secret retrieval SDK** | Easy identity/TTL scoping | App handles raw values, memory/cache, retries/logging, and outages |
| **Sidecar/agent** | Brokers credentials or rotation | IPC/loopback boundaries, workload isolation, sidecar permissions |
| **Brokered session credential** | Reduces long-lived secrets | Token/session issuance, audience, replay, renewal/revocation |
| **KMS/HSM operation API** | Avoids exporting raw private keys | Operation misuse, IAM, availability, auditing |
| **CI pipeline injection** | Usable for signing/deploy | Runner trust risks, PR permissions, artifacts, and logs |

**No delivery channel is universally secure across all architectures.** Read-only mounted secret files remain readable by processes sharing mount rights; environment variables can still fit limited use cases if threat models and controls align.

### 11.2. Memory and Process Boundaries

Evaluate:
- How long do secrets remain plaintext in process memory?
- Are copies created in `String`, `StringBuilder`, JSON mappers, exceptions, caches, and HTTP headers?
- Are they placed in CLI arguments or process environments inherited by child processes?
- Are core dumps, heap dumps, profilers, debug endpoints, or support bundles enabled?
- Are environment-appropriate memory hygiene measures used?
- How long can a compromised process call decrypt/sign/secret manager APIs?
- Are TTLs and leases enforced server-side or merely checked in app variables?

In Java, **`String` is immutable and cannot be reliably zeroed from memory**. Using `char[]`/`byte[]` helps wipe one application copy, yet **does not guarantee wiping every copy inside the JVM, provider, HTTP library, or OS**. Reviews should prioritize **keeping raw secrets out of processes when unnecessary**, limiting lifetime and scope, avoiding logs, and using key handles/managed operations.

### 11.3. Caches Must Not Become Permanent Credentials

If consumers cache secrets:
- Does TTL align with rotation/revocation objectives?
- Are cache keys scoped by tenant, environment, purpose, and secret version?
- Can caches invalidate when providers rotate versions or signal compromise?
- Do connection pools hold stale credentials post-rotation?
- During provider outages, does it fall back to expired secrets?
- Can secrets leak into metrics, debug cache dumps, or persisted caches?
- Do circuit breakers/outage modes fail safely?

**A cache hit** does not mean the secret remains authorized. Particularly for sensitive operations, servers/providers must check revocation status at enforcement time per selected controls.

## 12. Reviewing Secret Exposure via Logs, Exceptions, Metrics, and Traces

### 12.1. Common Leakage Sources

- Request/response logging middleware recording Authorization, Cookie, X-API-Key.
- HTTP debugging printing full headers/bodies.
- Exceptions containing connection strings, JDBC URLs, or raw configs.
- Structured log serialization of config objects holding password fields.
- Trace spans capturing headers, query strings with tokens, or credentials.
- CI consoles printing environments, secret outputs, or command arguments.
- Metrics labels containing API keys, tokens, or user-scoped secrets.
- Error-reporting SaaS capturing heap/context and request bodies.
- Audit events recording raw secrets instead of keyRef/actor/outcome.
- Support tickets or runbooks instructing users to paste secrets while troubleshooting.

### 12.2. Logging Secret Usage Properly

An audit event should record:
- Request/correlation ID.
- Verified workload identity and environment.
- Secret **reference** or key ID, never the key/plaintext.
- Operation name (read, sign, decrypt, issue, rotate, revoke).
- Resource/purpose/scope.
- Decision and result code.
- Timestamp and policy version.
- Evidence source/trace ID sufficient for investigation.

Avoid logging:
- Raw tokens/passwords/private keys.
- Raw sensitive request payloads.
- Full HTTP authorization headers.
- Full signed messages when containing PII beyond audit requirements.
- Secrets in query parameters or exception chains.

### 12.3. Redaction Must Be Tested, Not Just "Masking Enabled"

Each logging/observability tool has different entry points. Masking a string in a CI UI **does not prove** secrets are absent from artifacts, raw log exports, traces, or transformed/encoded payloads. Reviews should use **synthetic secret canaries** to inspect scoped outputs—never test using live production credentials.

### 12.4. Secret Scanners and Their Limits

Secret scanning spots patterns/tokens, yet suffers from:
- False positives on test strings.
- False negatives on custom-formatted or transformed credentials.
- Git/commit history still retaining secrets removed from current code.
- Scanners not knowing whether credentials are active or scoped.
- Published tokens needing **revocation/rotation and exposure investigation**, not merely deleting the source line.

**Never conclude safety solely from a scanner count of 0 findings.**

## 13. Reviewing Secrets in CI/CD and the Software Supply Chain

Pipelines typically act as a **control plane** authorized to build, publish, and deploy. Pipeline secrets can carry broader impact than single runtime instance credentials.

### 13.1. Exposure Paths to Check

- Secrets stored directly in pipeline YAML, shell scripts, test fixtures, or Git history.
- Workflows triggered by untrusted pull requests granted secret-read permissions.
- Runners sharing workspaces/caches across jobs of differing trust levels.
- Build outputs printing environments or command lines containing tokens.
- Docker build ARGs or COPY baking credentials into image layers/history.
- CI artifacts, test reports, coverage outputs, SBOMs, or diagnostic archives holding secrets.
- Deployment jobs holding account-wide cloud admin rights to deploy one small service.
- Pipelines using employee personal access tokens instead of service/workload identities.
- Spoofable runner identities or overly broad federation trust across all branches/repositories.
- Disabled environment approvals or change authors self-approving.

### 13.2. CI Identity and Release Security

For CI workload federation/OIDC, reviews must verify:
- Trusted issuer and audience matching the credential-issuing service.
- Claims on repository, branch/tag, workflow/environment narrowly constrained per policy.
- Short-lived tokens with managed renewal/revocation.
- Untrusted-source PRs prohibited from assuming production roles.
- IAM roles restricted to exact artifact registries, deployment targets, and resources.
- No wildcard trust policies spanning out-of-scope repositories/projects.
- Auditing linking actions to commits, run IDs, reviewers, and environments.
- Separate identities/privileges for build jobs vs. deploy jobs when threat models require.

**OIDC federation reduces static cloud keys**, yet misconfigured trust policies let attackers exchange a CI claim for production access. Assurance requires checking **effective trust policies and negative tests**, not just an OIDC icon on a diagram.

### 13.3. Negative Tests for Pipelines

- Forked PRs cannot read deployment secrets.
- Unapproved branches cannot assume prod roles.
- Built images contain no keys in layers or metadata.
- Shell traces/debug outputs print no headers/tokens.
- Developers with pipeline log read rights cannot invoke production KMS decrypt.
- Pipelines can use artifact signing keys only for authorized actions, repos, and release workflows.
- CI credential revocation verified against running jobs or active tokens per policy.

## 14. Reviewing Secret Usage in Kubernetes, Containers, and Cloud

### 14.1. Kubernetes Secrets Are Not Final Assurance

A Kubernetes Secret object is managed by the control plane. It **does not automatically prove** that:
- Data is properly encrypted in etcd/backups per requirements.
- Other pods cannot read the Secret.
- Actors able to create pods/exec cannot abuse the service account or mount Secrets.
- Secrets stay out of process environment variables.
- Applications reload rotated secrets without restarting.
- Audits never log secrets or CRDs/controllers create uncontrolled copies.

**Base64-encoding** Secret data in manifests is not encryption; at-rest protection assessment must inspect actual cluster and provider configurations.

### 14.2. Pods and Runtime Service Accounts

Review these points:
- Does the workload have a dedicated service account and owner?
- Does the service account need Kubernetes API access? If not, consider disabling token automounting.
- Who can create/patch Deployments, Pods, ServiceAccounts, RoleBindings, and Secrets?
- Can pods mount secrets belonging to other workloads?
- Do admission policies block privileged/hostPath/unnecessary capabilities?
- Do secret volumes have proper permissions and stay out of images/persistent disks?
- Do network policies restrict connections to secret providers/metadata services per actual model?
- Do debug/exec/ephemeral container rights allow secret extraction?
- Do sidecars hold broader permissions than the main workload?
- Is CSI/provider rotation actually handled by consumers rather than merely updating files on disk?

### 14.3. Illustrative Manifest Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: export-worker
  namespace: learning-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: export-worker
  template:
    metadata:
      labels:
        app: export-worker
    spec:
      serviceAccountName: export-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: export-worker
          image: registry.example.invalid/export-worker@sha256:<approved-digest>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: SIGNING_KEY_REFERENCE
              value: "learning-export-signing/prod"
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
~~~

This is an **illustrative manifest**, insufficient for running production as-is. A key reference **is not a raw private key**; signing services, certificates, workload identities, and key-use grants must be provisioned per real architecture. Never copy container digest placeholders into live environments. If workloads must call the cluster API, token automounting may need enabling **with rationale and scoped permissions**, rather than applying a rigid blanket rule.

### 14.4. Cloud IAM and KMS Policies

Define permissions by:
- Account/project/region/environment.
- Workload roles and assumed-role chains.
- Key aliases/versions, encryption contexts, permitted operations.
- Resource policies and identity policies.
- Key administrators vs. key consumers.
- Cross-account grants and service-linked roles.
- Logging, revocation, emergency access.
- Ownership of instance profiles, compute metadata, and CI deployment roles.

An application unable to read raw key material yet authorized to decrypt any ciphertext in the account can still leak data. Even when KMS protects key material, **decrypt permission is a sensitive privilege**.

## 15. Reviewing Secret Usage in Java/Spring and Backend Apps

### 15.1. Anti-Pattern: Default Fallback Secrets

~~~java
// ANTI-PATTERN ILLUSTRATION: DO NOT USE IN PRODUCTION.
String dbPassword = System.getenv().getOrDefault(
        "DB_PASSWORD", "change-me");
~~~

If configuration is missing, the application falls back to a public or predictable value. For mandatory credentials, **missing/invalid values must cause sensitive components to refuse startup** or enter an approved degraded mode.

### 15.2. Anti-Pattern: Logging Raw Secrets

~~~java
// ANTI-PATTERN ILLUSTRATION: DO NOT USE IN PRODUCTION.
String apiKey = System.getenv("VENDOR_API_KEY");
logger.info("Connecting vendor with key={}", apiKey);
~~~

The hazard lies in log sinks. Even if log storage is encrypted, multiple teams may view logs, or logs may ship to SIEMs/third-party error reporters.

### 15.3. Anti-Pattern: Unnecessary Signing Key Export

~~~text
Application reads raw private signing key from a secret store.
    → Key remains in process memory.
    → A debug dump, compromised service or support tool may obtain it.
    → Every app replica has a usable copy.

Alternative review path:
Application authenticates as scoped workload identity.
    → Trusted signing gateway verifies intent and caller.
    → Managed KMS/HSM performs signing operation.
    → Application receives signature, not raw private key.
    → Operation and policy decisions are audited.
~~~

The alternative fits only if threat models, latency, availability, and KMS/HSM capabilities allow. **Key non-exportability does not stop signing API abuse**, so permitted signing contents/purposes must still be governed.

### 15.4. Framework Configuration and Debugging

In Spring/Java apps, check additionally:
- Configuration precedence across environments, application properties, remote configs, and secret providers.
- Whether Actuator/diagnostic endpoints expose configs.
- Whether bean logging/`toString` prints credentials or API keys.
- Whether HTTP client logging/interceptors log Authorization headers.
- Whether DataSource connection pools retain old credentials after rotation.
- Whether JWT/OAuth libraries cache or log tokens in exceptions/metrics.
- Whether secret lookups use the service's own identity rather than a shared admin token.
- Key provider/JCE/JCA selection per policy; never disable certificate validation to "fix" dev errors.
- How graceful shutdown and rotation update running instances.

### 15.5. Static Secret Strings in Source Are Not the Only Flaw

A code review might find zero hardcoded keys yet still encounter:
- Credentials read from client-controlled request parameters.
- Key aliases selected by users, causing cross-tenant decryption.
- Secret manager reads returning another environment's values.
- One token accepted across multiple API audiences.
- Signatures generated on payloads lacking business approval.
- Retries widening scope or forwarding credentials across redirects to other hosts.
- Error serialization dumping full configs.
- Legacy integrations keeping fallback credentials.

Hence, review by **data flows and actual permissions**, not pattern matching alone.

## 16. Reviewing Secrets in APIs, OAuth, Webhooks, and mTLS

### 16.1. Bearer Tokens and OAuth Credentials

- Do access tokens carry valid issuer, audience, scope, and expiry for the API/resource?
- Do refresh tokens enforce rotation, reuse detection, or appropriate controls?
- Is a client secret genuinely needed? Public clients must never be treated as confidential just by embedding a secret in the app.
- Are tokens placed in URLs/query parameters where logs/referrers/history record them?
- Can applications forward bearer tokens across redirects to external hosts?
- Are tokens managed per principal/session rather than shared across tenants?
- Is sender-constraining like DPoP/mTLS used where threat models and platforms support it?
- Are KMS/IdP admin rights separated from token issuers and consumers?

**Possessing a bearer token grants access**; TLS protects transit once established, without stopping token theft from endpoints/logs.

### 16.2. Webhook Secrets

A webhook receiver needs:
- Identified key/signing-secret origins scoped by provider/tenant.
- Signature/MAC validation over exact canonical payloads per policy.
- Timestamps/nonces/event IDs preventing replays where protocol supports.
- Rotation/overlap windows and auditing.
- No logging of raw signing secrets or excessive sensitive payloads.
- Never treating IP allowlists as complete substitutes for message signatures when threat models require authenticity.

A shared HMAC secret does not prove non-repudiation among parties holding the same key. If multiple tenants share a webhook secret, analyze blast radius and replay/cross-tenant mapping risks.

### 16.3. mTLS Private Keys

Public certificates are normally not secrets, yet **associated private keys** require control. Review:
- Are keys exportable, where stored, who can mount/use them?
- Are trust domains and service identities verified?
- Certificate issuance/renewal/revocation and key rotation.
- Dedicated per-workload credentials vs. shared across replicas/services?
- Does session identity grant overly broad access?
- mTLS secures the channel, yet applications still need resource authorization.

## 17. Reviewing Secret Usage for Databases, Caches, Message Brokers, and Vendor APIs

### 17.1. Database Credentials

A DB password often equates to full data read/write rights. Review:
- Runtime services use dedicated accounts, never superusers.
- DB privileges scoped by schema/table/operation and row/tenant context.
- Migration accounts separated from runtime accounts.
- Credentials never shared across staging/prod or tenants outside explicit decisions.
- Connection pools support credential rotation.
- Passwords absent from JDBC URLs, logs, and exceptions.
- DB audits correlate actions to services/workloads; application-level actor correlation may still be needed.
- With IAM DB auth, handle token expiry/renewal and connection reuse.
- How incident credential revocation impacts existing connections.

### 17.2. Caches and Message Brokers

- Cache credentials must not automatically access every keyspace.
- Queue producers/consumers scoped to exact topics and actions (publish/consume/admin).
- Message payloads exclude unnecessary secrets.
- DLQs and retry archives avoid retaining raw tokens/credentials.
- Consumer debug logs avoid printing sensitive payloads.
- Broker admins can inspect messages; apply SoD/auditing and proper retention.
- Retry paths must not forward credentials to unapproved endpoints when targets change.

### 17.3. Third-Party API Keys

- If providers offer only a global API key, can sub-accounts or purposes isolate access?
- Can redirects, proxies, or HTTP clients leak credentials to wrong hosts?
- Which rate quotas, scopes, IP restrictions, and callback allowlists are genuinely enforced by the vendor?
- On provider compromise, do runbooks cover rotation and log/usage assessment?
- Are keys shared across deployments/teams, widening blast radius?
- Do network egress and DNS/SSRF protections constrain where keys can be sent?

### 17.4. Secrets Must Not Appear in URLs

Credentials in URLs/queries can be captured by:
- Browser histories.
- Reverse proxy/access logs.
- Monitoring/tracing.
- Analytics and referrers.
- Error reports.
- Tickets/chats.

Prefer authorization headers or reviewed standard mechanisms while still protecting headers/logging/redirects. For signed URLs, examine TTL, scope, operations, single-use semantics where suited, and pre-expiry revocation.

## 18. Rotation, Revocation, and Decommissioning: Verifying Effective Authority

**Rotation** is planned replacement with a new secret/key; **revocation** terminates usability; **decommissioning** ends the credential/resource lifecycle. Never conflate these terms as one single operation.

### 18.1. Rotation Patterns

| Pattern | Mechanism | Caveats |
|---|---|---|
| **Atomic switch** | Swap secret and update consumers simultaneously | Across multiple replicas, downtime can occur |
| **Dual credential overlap** | Temporarily allow old/new credentials then retire old | Overlap window must be bounded, monitored, and controlled |
| **Short-lived lease** | Credentials auto-expire/renew | Dependency outages, connection pool/clock-skew handling |
| **Certificate renewal** | Issue new cert/key, switch clients, revoke old | Trust distribution and session termination |
| **Key versioning** | New writes use new key; old data decrypts under control | Never delete old keys before migration/retention confirmed |
| **Rewrap / re-encrypt** | Swap KEK or DEK for encrypted data | Rewrapping KEK does not change DEK/ciphertext itself |
| **Provider token rotation** | Create new token, update consumers, revoke old | Confirm key ID/audience/permissions and audit |

### 18.2. Revocation Must Be Verified from the Consumer's Side

A secret store showing **disabled** can be insufficient because:
- Consumers cached raw secrets.
- DB pools hold already-authenticated connections.
- Issued access tokens remain valid until expiry.
- Replicas/DR retain older secret versions.
- Another service holds a second credential with identical rights.
- Key is disabled while active signing sessions or signed URLs remain usable.
- Credentials leaked to attackers who already exercised access pre-revocation.

**Effective revocation** demands verifying recipients reject the secret, not just checking a metadata flag.

### 18.3. Compromise Scenarios

When a secret leaks:
1. Identify type, owner, scope, issuer, consumers, and grants.
2. Classify impact; invoke incident procedures as needed.
3. Restrict access and revoke/rotate via approved workflows.
4. Inspect logs/usage to assess unauthorized use.
5. Invalidate sessions/tokens/connections and purge copies in CI/logs/artifacts where feasible.
6. Review privileges and related escalation paths.
7. Remediate leak root cause: logging, pipelines, misconfigured IAM, or code paths.
8. Verify service recovery with fresh credentials.
9. Measure time to effective restriction and record residual risk.
10. Update security requirements, controls, and regression tests.

**Deleting a secret from Git HEAD does not remove it from history, clones, artifacts, or attacker possession.** Revoke/rotate first rather than focusing solely on cleaning repos.

## 19. Fail-Safe Behavior When Secret Providers Fail

| Event | Anti-Pattern | Behavior to Design and Test |
|---|---|---|
| Secret manager unavailable | Fall back to hardcoded password | Never use insecure fallbacks; queue/retry or halt sensitive actions |
| Signing key unavailable | Sign with default local key | Fail safely; follow DR policy if official backup key exists |
| KMS permission denied | Try another key alias or impersonate admin | Never escalate privileges; audit denials |
| Credential expired | Keep using stale version indefinitely | Renew within bounds or reject operation |
| Wrong environment ref | Auto-switch to production secret | Block mismatch and alert |
| Unknown secret version | Pick arbitrary version | Deny or review; controlled migration |
| Rotation in progress | Skip version checks and allow both forever | Bounded overlap window, metrics, and cutover tests |
| Audit pipeline error | Disable auditing permanently | Durable buffering or restrict actions requiring mandatory audit |
| TLS validation error | Disable certificate checks | Fail securely and repair trust configuration |
| Credential broker latency | Cache raw secrets indefinitely | Timeouts/bounded retries + risk-based cache/lease policy |

### 19.1. Availability Is Also a Security Objective

A design causing total failure during brief broker outages creates availability incidents and pressure to disable security controls. Reviews need:
- Secret provider HA/DR.
- Latency/error budgets and retry behavior.
- Token lease renewal ahead of expiry.
- Operations capable of safe degradation.
- Bounded caches and offline revocation handling.
- Break-glass and emergency operations with approvals/logging.
- Error handling keeping secrets out of stack traces.
- Outage and recovery drills.

**Fail closed does not always mean shutting down the entire app.** Identify which actions/resources can operate safely and how scope is restricted.

## 20. Java 17: Policy Review Before Calling Managed Signing Operations

Suppose an app needs to sign an approved export. Rather than loading raw private keys into the JVM, it submits digests to a managed signing service. **Before invoking** the signing service, verify workload identity, environment, tenant, signing key purpose, and approval. The signing service/KMS must also independently enforce IAM/key-use policies.

**This illustrative design is only one policy layer**, not a complete signing protocol, nor direct proof of cryptographic modules or token-theft immunity.

### 20.1. Fail-Safe Policy Using Trusted Metadata

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record VerifiedWorkload(
        String id,
        String environment,
        String tenantId,
        Set<String> allowedKeyRefs,
        boolean authenticated) {}

record ManagedSigningKey(
        String keyRef,
        String environment,
        String purpose,
        boolean enabled,
        Instant validUntil) {}

record ApprovedSigningIntent(
        String approvalId,
        String tenantId,
        String action,
        Instant validUntil,
        boolean independentlyApproved) {}

enum SecretUseDecision {
    ALLOW, DENY
}

final class SecretUsePolicy {
    private SecretUsePolicy() {}

    static SecretUseDecision evaluate(
            VerifiedWorkload workload,
            ManagedSigningKey key,
            ApprovedSigningIntent intent,
            Instant now) {

        if (workload == null || key == null
                || intent == null || now == null
                || workload.id() == null
                || workload.id().isBlank()
                || workload.environment() == null
                || workload.environment().isBlank()
                || workload.tenantId() == null
                || workload.tenantId().isBlank()
                || workload.allowedKeyRefs() == null
                || key.keyRef() == null
                || key.keyRef().isBlank()
                || key.environment() == null
                || key.environment().isBlank()
                || key.purpose() == null
                || key.purpose().isBlank()
                || key.validUntil() == null
                || intent.approvalId() == null
                || intent.approvalId().isBlank()
                || intent.tenantId() == null
                || intent.tenantId().isBlank()
                || intent.action() == null
                || intent.action().isBlank()
                || intent.validUntil() == null) {
            return SecretUseDecision.DENY;
        }

        // Subject authentication and authorized key use
        // must come from trusted IAM/IdP and provider policy.
        if (!workload.authenticated()
                || !key.enabled()
                || !workload.allowedKeyRefs().contains(key.keyRef())) {
            return SecretUseDecision.DENY;
        }

        // Cross-environment or cross-tenant use is forbidden.
        if (!Objects.equals(
                workload.environment(), key.environment())
                || !Objects.equals(
                workload.tenantId(), intent.tenantId())) {
            return SecretUseDecision.DENY;
        }

        // This key is authorized for one narrow signing purpose.
        if (!"EXPORT_SIGNING".equals(key.purpose())
                || !"SIGN_APPROVED_EXPORT".equals(intent.action())
                || !intent.independentlyApproved()) {
            return SecretUseDecision.DENY;
        }

        // Both key and approval must remain valid.
        if (!key.validUntil().isAfter(now)
                || !intent.validUntil().isAfter(now)) {
            return SecretUseDecision.DENY;
        }

        return SecretUseDecision.ALLOW;
    }
}
~~~

### 20.2. Mandatory Controls Outside This Snippet

- **VerifiedWorkload** is built from verified identity, never HTTP JSON bodies.
- **allowedKeyRefs** reflects verified effective IAM/authorization grants, not untrusted client claims.
- **ManagedSigningKey** originates from a signed/authoritative registry or KMS; key status can mutate between check and use.
- **ApprovedSigningIntent** must be verified via real approval/SoD workflows; a caller-set boolean is insufficient.
- **The digest/data being signed** must bind cleanly to the export, tenant, content version, approval, and requester; this snippet omits that binding.
- **KMS/HSM signing permissions** need independent enforcement at execution time, curbing TOCTOU, auditing, and signer key usage.
- **Failure/audit:** if the approval service or key provider is unavailable, never skip checks. Emit structured events with reference IDs and zero private keys/plaintext.
- **Replay:** an approval ID can be replayed unless workflows enforce single-use or bounds; the snippet does not stop replays alone.
- **Tenant boundary:** the signing gateway must also validate exact resource and tenant; string equality alone does not replace backend policy.
- **Revocation:** cached approvals and key states must honor revocation latency objectives.

A pure policy function helps reviewers define **allow and deny paths**. It is not a full production approval and signing system.

### 20.3. JUnit 5: Testing Secret Usage Authorization for Exact Purpose

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SecretUsePolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    private static VerifiedWorkload workload() {
        return new VerifiedWorkload(
                "export-worker", "prod", "tenant-A",
                Set.of("key/export-prod-v3"), true);
    }

    private static ManagedSigningKey key() {
        return new ManagedSigningKey(
                "key/export-prod-v3", "prod", "EXPORT_SIGNING",
                true, NOW.plusSeconds(300));
    }

    private static ApprovedSigningIntent approval() {
        return new ApprovedSigningIntent(
                "approval-42", "tenant-A", "SIGN_APPROVED_EXPORT",
                NOW.plusSeconds(180), true);
    }

    @Test
    void allowsIntendedSigningUseWithinValidity() {
        assertEquals(SecretUseDecision.ALLOW,
                SecretUsePolicy.evaluate(
                        workload(), key(), approval(), NOW));
    }

    @Test
    void deniesUnknownWorkloadOrMissingContext() {
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        null, key(), approval(), NOW));
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), null, approval(), NOW));
    }

    @Test
    void deniesUnauthorizedKeyReference() {
        var outsider = new VerifiedWorkload(
                "analytics-worker", "prod", "tenant-A",
                Set.of("key/analytics-prod"), true);
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        outsider, key(), approval(), NOW));
    }

    @Test
    void deniesCrossEnvironmentAccess() {
        var staging = new VerifiedWorkload(
                "export-worker", "staging", "tenant-A",
                Set.of("key/export-prod-v3"), true);
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        staging, key(), approval(), NOW));
    }

    @Test
    void deniesCrossTenantSigningIntent() {
        var wrongTenant = new ApprovedSigningIntent(
                "approval-42", "tenant-B", "SIGN_APPROVED_EXPORT",
                NOW.plusSeconds(180), true);
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), key(), wrongTenant, NOW));
    }

    @Test
    void deniesUnapprovedOrWrongPurposeUse() {
        var unapproved = new ApprovedSigningIntent(
                "approval-42", "tenant-A", "SIGN_APPROVED_EXPORT",
                NOW.plusSeconds(180), false);
        var wrongPurpose = new ManagedSigningKey(
                "key/export-prod-v3", "prod", "JWT_SIGNING",
                true, NOW.plusSeconds(300));

        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), key(), unapproved, NOW));
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), wrongPurpose, approval(), NOW));
    }

    @Test
    void deniesExpiredApprovalOrKey() {
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), key(), approval(),
                        NOW.plusSeconds(181)));
        var longerApproval = new ApprovedSigningIntent(
                "approval-42", "tenant-A", "SIGN_APPROVED_EXPORT",
                NOW.plusSeconds(600), true);
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), key(), longerApproval,
                        NOW.plusSeconds(301)));
    }

    @Test
    void deniesDisabledKeyEvenIfGrantAndApprovalAreValid() {
        var disabled = new ManagedSigningKey(
                "key/export-prod-v3", "prod", "EXPORT_SIGNING",
                false, NOW.plusSeconds(300));
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        workload(), disabled, approval(), NOW));
    }

    @Test
    void deniesAnonymousWorkload() {
        var unauthenticated = new VerifiedWorkload(
                "export-worker", "prod", "tenant-A",
                Set.of("key/export-prod-v3"), false);
        assertEquals(SecretUseDecision.DENY,
                SecretUsePolicy.evaluate(
                        unauthenticated, key(), approval(), NOW));
    }
}
~~~

**Key review takeaway:** passing unit tests prove only one layer's logic. Reviewers must still verify **wrong runtime key aliases, disabled/revoked keys, provider IAM policies, approval provenance, exception logs, and bypass paths** via integration/E2E tests. Never mark custody/approval requirements PASS merely because unit test fixtures passed valid objects.

## 21. Risk-Based Anti-Pattern Analysis

| Anti-Pattern | Cause / Risk | Suggested Review Decision |
|---|---|---|
| Hardcoded secrets in prod code/images | Credentials propagate across clones and artifacts | Open finding; revoke/rotate and eliminate distribution path |
| Long-lived cloud keys in CI when federation exists | Persistent keys and supply-chain blast radius | Evaluate replacing with workload federation; bound migration |
| Admin credentials used for runtime DB | Overprivileged access, lateral movement | Separate accounts/roles and run negative access tests |
| Unnecessarily exportable signing keys | Key material multiplies across process copies | Migrate to managed operations if feasible |
| Non-exportable key yet signs arbitrary payloads | Operation abuse can mint forged signatures | Signing intent policies, approval binding, tests |
| Secret manager reads spanning entire namespace | One compromised workload steals many secrets | Per-service paths, IAM, resource scopes, inventory |
| Credentials shared across tenants/environments | Widened blast radius, lost attribution | Segment by use case/risk |
| App logs raw credentials | Exfiltration via log viewers, third parties | Schema allowlists/redaction, incident handling |
| Static secrets lacking owners/expirations | Privilege creep, hard revocation | Lifecycle governance, rotation, owner assignment |
| Rotation leaving old credentials valid indefinitely | Compromise risk persists | Bounded overlaps, effective revocation tests |
| KMS outage falling back to sample keys | Fail-open, confidentiality/integrity loss | Halt sensitive operations, HA/DR design |
| Backups holding unmanaged keys/plaintext | Copies remain exposed after runtime fixes | Backup inventory, access, retention, purge/restore |
| Developers able to self-grant KMS IAM | Privilege escalation | SoD, policy reviews, restricted control plane |
| BYOD/endpoint logs capturing refresh tokens | Device theft/token replay | Endpoint/session controls, bounded offline storage |
| Relying solely on secret scanners | Misses runtime, configs, authorization, and misuse | Add DFD, effective permissions, negative tests |

Severity must depend on **actual exploitability, exposure/misuse impact, privilege scope, lifetime, compensating controls, and evidence**, not tool names or scanner-assigned "critical" tags alone.

## 22. Review Workflow: From Design to Release

### 22.1. Step 1 — Define the Business Operation

Example: export Tenant A exam results and sign the export file so recipients verify provenance. Identify data classification, issuers, operators, consumers, and threat scenarios.

### 22.2. Step 2 — Draw Secret-Specific Data Flows

Mark:
- Secret issuance and trust roots.
- Where raw secrets do or do not appear.
- When signing/decrypt operations execute.
- Copies in memory/caches/logs/CI/backups.
- Direct and indirect paths from actors to key usage.
- Credential rotation and revocation propagation.

### 22.3. Step 3 — Define Policies and Required Guarantees

For every secret:
- Owner, purpose, environment, tenant/resource scope.
- Verified provisioning/identity origin.
- Allowed/denied operations.
- TTL/rotation/revocation.
- Storage/transit/runtime trust boundaries.
- Monitoring/auditing.
- Fallback behavior and DR.
- Rationale for any exceptions.

### 22.4. Step 4 — Compute Effective Access

Do not read only the secret store policy. Build an access graph including:
- Human users, privileged accounts, vendor accounts.
- Runtime workload identities.
- CI runners and deployment roles.
- Kubernetes namespaces/service accounts/exec.
- KMS policies, secret manager grants.
- IAM role assumptions, group inheritance, and policy-edit rights.
- Downstream resource access.
- Audit/log/config readers.

A privilege unable to read a raw key directly yet able to alter signing policies can represent an equivalent attack path.

### 22.5. Step 5 — Propose Verification

- Positive and negative tests for caller/purpose/scope.
- Invalid/expired/rotated/revoked credentials.
- CI/repo/container/log secret leakage.
- Wrong environment/tenant.
- KMS outages, malformed responses, and timeouts.
- PEP/API/direct-path bypasses.
- Effective revocation across sessions/connection pools.
- Key or certificate backups/restores.
- Audit completeness and privacy constraints.

### 22.6. Step 6 — Record Decisions and Release Gates

Possible outcomes:
- **APPROVED:** design controls meet acceptance criteria with no blockers within reviewed scope.
- **APPROVED_WITH_CONDITIONS:** conditionally permitted; owners/expiries/compensating controls accepted by authority.
- **REWORK_REQUIRED:** missing requirements/controls or unacceptable risks.
- **INCONCLUSIVE:** insufficient evidence or missing access paths/permissions.
- **EXCEPTION_ACCEPTED:** risk owner approved a managed exception; **never means controls PASSED**.

Review decisions **do not replace** security testing or production runtime validation. When live releases diverge from design, reassess.

### 22.7. Step 7 — Remediation and Retests

Findings require:
- Criteria vs. condition.
- Asset/secret ID and scope.
- Reproduction evidence/steps in authorized environments.
- Risk/impact, root cause, exploitability.
- Owner, severity, due date, dependencies.
- Remediation plan, rollback/migration.
- Test/retest evidence and actual environment.
- Residual risk/closure approval.

Never close a finding merely because "the password moved to a vault" while IAM lets other workloads read it, logs retain copies, and old credentials stay active.

## 23. YAML Security Design Review Record Template

The record below is an **educational sample**. Placeholder evidence references are not real evidence, and the `INCONCLUSIVE` status intentionally reflects open gaps.

~~~yaml
review:
  id: "SDR-SECRET-007"
  module: "SECURITY_SECURITY_ASSURANCE"
  chapter: "Security design review"
  topic: "Review secret usage"
  version: "1.0"
  review_type: "architecture-and-change-review"
  status: "INCONCLUSIVE"
  reviewer: "<security-reviewer>"
  requested_by: "<service-owner>"
  review_at: "<ISO-8601>"
scope:
  service: "learning-export-worker"
  environment: "production"
  release: "<release-id>"
  tenant_scope: ["tenant-A", "tenant-B"]
  business_operations:
    - "export-exam-results"
    - "sign-export-artifact"
  access_paths:
    - "api"
    - "batch-worker"
    - "signing-gateway"
    - "ci-deploy"
secret_usages:
  - id: "SU-KEY-001"
    kind: "managed-asymmetric-signing-key"
    secret_reference: "keys/learning-export-signing/prod"
    purpose: "SIGN_APPROVED_EXPORT"
    owner: "<key-owner>"
    issuer: "<approved-kms-or-hsm>"
    exportable: false
    raw_material_in_workload: false
    allowed_operations: ["sign"]
    allowed_consumers: ["learning-export-worker"]
    workload_identity_ref: "<verified-workload-id>"
    environment: "production"
    scope:
      allowed_tenants: ["tenant-A", "tenant-B"]
      approval_required: true
      approval_id_source: "<trusted-approval-service>"
    lifecycle:
      key_version: "<approved-key-version>"
      expiry: "<date-or-policy-reference>"
      rotation_policy: "<policy-id>"
      revocation_procedure: "<procedure-id>"
    evidence_refs:
      - "<key-policy-and-status>"
      - "<signing-operation-negative-test>"
      - "<audit-event-sample>"
  - id: "SU-API-002"
    kind: "vendor-api-credential"
    secret_reference: "vendor/email/prod"
    purpose: "SEND_EXPORT_NOTIFICATION"
    owner: "<integration-owner>"
    issuer: "<approved-third-party>"
    allowed_consumers: ["notification-service"]
    delivery: "runtime-secret-broker"
    scope:
      vendor_account: "<approved-account>"
      allowed_api_actions: ["send-notification"]
      environment: "production"
    lifecycle:
      max_lifetime: "<approved-duration>"
      rotation_policy: "<policy-id>"
      revocation_procedure: "<procedure-id>"
    evidence_refs:
      - "<vendor-role-scope-evidence>"
      - "<log-leak-negative-test>"
controls:
  - id: "CTRL-SU-01"
    description: "No raw signing key leaves approved module"
    test_ids: ["TEST-SU-01", "TEST-SU-04", "TEST-SU-11"]
  - id: "CTRL-SU-02"
    description: "Workload identity and operation are scoped"
    test_ids: ["TEST-SU-02", "TEST-SU-03", "TEST-SU-15"]
  - id: "CTRL-SU-03"
    description: "No secrets in source, CI, logs or artifacts"
    test_ids: ["TEST-SU-06", "TEST-SU-07", "TEST-SU-08"]
  - id: "CTRL-SU-04"
    description: "Rotation and revocation effective"
    test_ids: ["TEST-SU-19", "TEST-SU-20"]
  - id: "CTRL-SU-05"
    description: "Fail-safe when manager is unavailable"
    test_ids: ["TEST-SU-22", "TEST-SU-23"]
threats:
  - id: "RISK-SU-01"
    scenario: "CI job leaks production credential"
    requirements: ["REQ-SU-01"]
    controls: ["CTRL-SU-03"]
  - id: "RISK-SU-02"
    scenario: "Compromised worker signs outside approved purpose"
    requirements: ["REQ-SU-02"]
    controls: ["CTRL-SU-01", "CTRL-SU-02"]
review_decision:
  design_effectiveness: "PENDING"
  implementation_effectiveness: "PENDING"
  operating_effectiveness: "NOT_ASSESSED"
  findings: ["<finding-id-or-none>"]
  limitations:
    - "Legacy pipeline role has not been tested"
    - "Key revocation has not been exercised end-to-end"
  exceptions:
    - "<approved-exception-reference-or-none>"
  residual_risk_owner: "<authorized-risk-owner>"
  release_gate: "REWORK_OR_EVIDENCE_REQUIRED"
reassessment_triggers:
  - "New secret consumer or secret scope"
  - "Change in CI trust, IAM, KMS/HSM or token issuance"
  - "Secret exposure, compromise or failed revoke"
  - "New environment, tenant, vendor or data export path"
~~~

**Never store raw secret values, private keys, tokens, passwords, or plaintext PII inside review artifacts.** When sharing evidence, reference protected repositories with clear permissions and retention; never paste credential-bearing outputs into shared documents.

## 24. Requirement-to-Control-to-Evidence Mapping

To make reviews verifiable, link every finding and requirement to a risk scenario.

| Risk ID | Requirement | Control | Test / Evidence |
|---|---|---|---|
| **RISK-SU-01:** secret in code/artifacts/CI | **REQ-SU-01:** pipelines and artifacts never leak out-of-scope prod secrets | **CTRL-SU-01:** federation, scanners, artifact isolation | CI role negative tests; image/layer/log scans |
| **RISK-SU-02:** signing operation abused | **REQ-SU-02:** sign only approved data with exact key/purpose | **CTRL-SU-02:** IAM, signing policies, SoD | Wrong-purpose/tenant/approval tests, KMS audits |
| **RISK-SU-03:** overly broad secret manager grants | **REQ-SU-03:** consumers access only exact secret/operation | **CTRL-SU-03:** per-workload access grants | Effective permission exports, denied reads |
| **RISK-SU-04:** secrets logged | **REQ-SU-04:** exclude raw credentials from logs/traces/metrics | **CTRL-SU-04:** schema redaction/minimization | Synthetic canary searches across sinks |
| **RISK-SU-05:** sessions/tokens replayed | **REQ-SU-05:** credentials enforce TTL, audience, and risk-based binding | **CTRL-SU-05:** session/token protection | Wrong audience, expired/replay tests |
| **RISK-SU-06:** shared credentials across environments | **REQ-SU-06:** secrets isolated across dev/test/prod | **CTRL-SU-06:** environment boundary policies | Staging cannot read prod tests |
| **RISK-SU-07:** stale secrets post-rotation | **REQ-SU-07:** bounded overlap, old credentials invalidated | **CTRL-SU-07:** rotation/revocation processes | Connection pool/old token retests |
| **RISK-SU-08:** runtime key exposure | **REQ-SU-08:** restrict raw keys; prefer managed operations | **CTRL-SU-08:** KMS/HSM custody and isolation | Key export denied; runtime data-flow reviews |
| **RISK-SU-09:** KMS outage causes fail-open | **REQ-SU-09:** never fall back to hardcoded/weak keys | **CTRL-SU-09:** fail-safe + DR | Provider timeout/fault injection |
| **RISK-SU-10:** uninventoried consumers | **REQ-SU-10:** every active secret has owner, purpose, consumers | **CTRL-SU-10:** inventory reconciliation | Manager/IAM/CI/runtime population cross-checks |
| **RISK-SU-11:** indirect rights unlock secrets | **REQ-SU-11:** control-plane grants create no unauthorized paths | **CTRL-SU-11:** RBAC/PAM/admission/SoD | Pod impersonation and role escalation tests |
| **RISK-SU-12:** backups hold unmanaged secrets | **REQ-SU-12:** copies enforce encryption, retention, access policies | **CTRL-SU-12:** backup governance | Snapshot/archive reviews, restore tests |
| **RISK-SU-13:** vendor credentials unrevocable | **REQ-SU-13:** credentials carry lifecycle and compensating controls | **CTRL-SU-13:** vendor token governance | Vendor revoke evidence, incident runbooks |
| **RISK-SU-14:** API key misused out of scope | **REQ-SU-14:** token/key scoped by caller, action, and resource | **CTRL-SU-14:** resource/purpose authorization | Unauthorized API/op negative tests |

These IDs were created by this lesson for illustration, **not external standard IDs**. One control can mitigate multiple risks, and one requirement can require multiple controls. Never report 100% mapping solely because every cell is filled; inspect **actual implementation and evidence**.

### 24.1. Signs of Insufficient Coverage

- Secret has IAM grants yet zero negative tests.
- Rotation policy exists yet no test confirms old credentials are rejected.
- Secret sits in KMS yet it is unclear whether apps can sign/decrypt arbitrary payloads.
- Missing evidence of environment isolation.
- CI/repositories/runners omitted from inventory.
- Only scanners checked while logs/traces/heap artifacts were skipped.
- Review inspects only staging configs while claiming for production.
- Consumer holds permission to administer secret grants while review lists only read permissions.
- Unknown whether legacy services still use pre-migration credentials.

## 25. Test Matrix: Secret Usage Review

**Testing should prove both legitimate flows work and out-of-policy uses are denied.** Simulating compromises, reading secrets, revoking credentials, and fault injections must occur strictly within authorized scope, preferring synthetic accounts/credentials.

| Test ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| **TEST-SU-01** | Authorized workload requests signing an approved artifact | Signs successfully per key/purpose/scope | Approved intent + signer audit |
| **TEST-SU-02** | Analytics workload invokes export signing key | DENY | KMS/IAM operation test |
| **TEST-SU-03** | Staging workload calls production key | DENY | Cross-environment negative |
| **TEST-SU-04** | Application attempts exporting raw private signing key | DENY per key policy | Non-exportability/API test |
| **TEST-SU-05** | Worker signs for unauthorized tenant | DENY | Cross-tenant signing test |
| **TEST-SU-06** | CI job from untrusted PR requests prod credentials | DENY | CI federation trust test |
| **TEST-SU-07** | Repo/image/CI artifacts contain synthetic secret canary | Absent outside approved sinks | Scanner/artifact inspection |
| **TEST-SU-08** | HTTP interceptor receives Authorization/Api-Key | Logs/traces contain no raw values | Observability regression |
| **TEST-SU-09** | Service account needing no Kubernetes API token | Token not auto-mounted per policy | Pod manifest/runtime review |
| **TEST-SU-10** | User with pod-patch rights tries mounting another workload's secret | Admission/RBAC blocks per policy | Kubernetes RBAC test |
| **TEST-SU-11** | Workload authorized to sign tries calling decrypt/unwrap out of purpose | DENY | Operation-level negative test |
| **TEST-SU-12** | Secret ref switched to key absent from allowlist | DENY | Policy validation |
| **TEST-SU-13** | Nonexistent approval ID or wrong actor | DENY | Workflow integration |
| **TEST-SU-14** | Expired approval | DENY | Expiry test |
| **TEST-SU-15** | Unauthenticated caller or missing IAM grant | DENY | Identity/grant negative |
| **TEST-SU-16** | Token carrying audience for another API | DENY | Token validation |
| **TEST-SU-17** | Service redirected to unapproved host | Credentials never forwarded | HTTP client negative |
| **TEST-SU-18** | Secret manager returns unknown/disabled version | No arbitrary fallback used | Retrieval failure test |
| **TEST-SU-19** | Rotate DB password with connection pools | New connections use new credential; old bounded per policy | Rotation exercise |
| **TEST-SU-20** | Old API key revoked | Provider/consumer stops accepting within latency objective | Effective revoke test |
| **TEST-SU-21** | Signing key disabled while cached decision persists | Signing operation DENIED per effective policy | Cache/revoke integration |
| **TEST-SU-22** | Secret manager timeout or outage | Fail-safe; no hardcoded/plaintext fallback | Fault injection |
| **TEST-SU-23** | KMS permission denied | Never assumes admin or tries alternate keys | Error-path test |
| **TEST-SU-24** | Backup/restore containing secrets or wrapped keys | Scope, encryption, and access meet policy | Restore test, backup inventory |
| **TEST-SU-25** | Vendor key compromised | New key minted, old revoked, consumers recovered per plan | Incident tabletop/controlled exercise |
| **TEST-SU-26** | Audit pipeline fails during sensitive operation | Behavior follows approved audit policy, never silently disabled | Reliability/fail-safe test |
| **TEST-SU-27** | Approver is also the signing intent requester | SoD policy blocks when independence required | Approval negative |
| **TEST-SU-28** | Principal can read secret via nested groups | Effective permissions discovered and reviewed | Entitlement graph |
| **TEST-SU-29** | KMS/IAM policy modified outside IaC | Drift detection and incident/approval workflow | Runtime vs. source diff |
| **TEST-SU-30** | Raw credential enters exception chain | Redacted, excluded from error-tracking | Exception path inspection |
| **TEST-SU-31** | Secret lease expires during long job | Job renews safely or fails; never uses expired credentials | Lease lifecycle test |
| **TEST-SU-32** | Tenant supplies another tenant's secret ref | DENY | Tenant/key scoping E2E |
| **TEST-SU-33** | Secret issued for old job yet user/vendor offboarded | No effective privilege remains | Offboarding negative |
| **TEST-SU-34** | Requester replays single-use signing approval | Replay rejected if single-use required | Idempotency/approval replay test |
| **TEST-SU-35** | Security exception expires while grant stays active | Alert/block or reapproval per policy | Exception expiry test |
| **TEST-SU-36** | Production starts missing mandatory secret | Fails safely, uses no default | Startup configuration test |

### 25.1. Proving Actual Results

Each test should capture:
- Test ID, requirement/control IDs.
- Scope, environment, release/build, secret reference **without raw values**.
- Test principal/workload, action, resource.
- Expected vs. actual results.
- Timestamp, policy/key version.
- Redacted logs, relevant event IDs, and reviewer.
- Remediation/defect ID if failed.
- Limitations if any path could not be tested.

Assessing "test passed" must check whether **the test traversed a production-equivalent enforcement point**. A mock secret manager returning DENY proves only the mock, not cloud IAM or KMS policies.

### 25.2. Safety Controls During Testing

- Never log into or harvest others' secrets outside authorized scope.
- Never copy raw production credentials to create test fixtures.
- Never execute destructive key deletion/credential revocation in production without approved runbooks.
- Use synthetic canaries/tokens restricted to test rights.
- When testing third-party APIs, use sandboxes/test tenants or team-owned test accounts.
- Ensure logs/evidence introduce no new leaks.
- For systems untestable directly, document gaps/alternative evidence and bounded assurance levels.

## 26. Claim – Argument – Evidence (CAE) for Secret Usage Review

A security assurance claim must state **service, secret type, environment, operation types, timeframe, and access paths**.

| Component | Report Export Application Example |
|---|---|
| **Risk** | Compromised worker or CI obtains export signing rights across tenants/purposes |
| **Claim** | For scoped release and environment, raw private export signing keys never leave the approved key boundary; only authorized export workers with valid approvals may invoke signing |
| **Argument** | Keys reside inside managed boundary; per-workload identities; operation grants scope keys/purposes; signing approvals verified; CI cannot read raw keys; audits capture keyRef/actor/decision |
| **Evidence – design** | DFD, threat model, ADR choosing managed signing, key lifecycle spec |
| **Evidence – implementation** | Key attributes, effective IAM/KMS policies, service identity configs, app policy code |
| **Evidence – tests** | Wrong workload, wrong environment, wrong purpose, invalid approval, disabled key, bypass attempts |
| **Evidence – operations** | Signing audit events, rotation/revoke samples, IAM drift reports, incidents/finding closures |
| **Assumptions** | IAM/IdP, approved signer service, and audit pipeline operate within linked controls |
| **Limitations** | Legacy CI deploy role remains untested; browser export API lacks full E2E paths |
| **Residual risk** | Compromised approved worker can invoke signing API within policy scope; detection and revocation latency |
| **Conclusion** | PASS/FAIL/INCONCLUSIVE **within scope**, never claiming "secrets cannot be abused" |

### 26.1. Design Effectiveness

Questions:
- Are secret types/purposes/issuers suited to risks?
- Can raw secrets be avoided?
- Are least privilege, SoD, fail-safe behavior, and lifecycles defined?
- Are trust boundaries clear with no bypasses?
- Can decisions be observed without exposing raw values?

Evidence: architecture/DFDs, risk scenarios, policies, review records.

### 26.2. Implementation Effectiveness

Questions:
- Do IAM/key policies enforce the design accurately?
- Are CI/containers/secret managers configured per environment?
- Does Java code avoid insecure fallbacks and unrestricted logging?
- Do signing/decrypt calls hit the right service with verified business context?
- Do negative integration tests prove denied operations?

Evidence: effective runtime policies, build/release configs, test traces.

### 26.3. Operating Effectiveness

Questions:
- During the period, did secret issuance/rotation/revocation/expiry occur properly?
- Were privileged accesses and exceptions reviewed?
- Were secret exposure incidents handled and retested?
- Is there unresolved runtime drift?
- Do logs and evidence maintain completeness/freshness?

Evidence: populations, audit logs, request samples, incident tickets, rotation/revocation records.

**An architecture diagram does not prove runtime. A unit test does not prove KMS IAM. A secret manager dashboard does not prove recipients stopped accepting revoked credentials.**

## 27. Sample Finding: CI Pipeline Authorized to Sign Out-of-Scope Artifacts

Suppose a learning-app build pipeline can call the production KMS signing key. Workflows run for both experimental and release branches; the trust policy lacks environment constraints, and reviewers checked only "key non-exportable." An unprotected branch can sign artifacts resembling official releases.

| Field | Description |
|---|---|
| **Finding ID** | FND-SU-007 |
| **Criteria** | REQ-SU-02: signing operations permitted only for approved workflows/releases, with valid identity, purpose, and approval |
| **Condition** | CI role holds broad sign grant; OIDC trust policy does not constrain protected branches/environments |
| **Evidence** | Effective IAM trust/key policies, CI claims, staged unauthorized-sign negative test |
| **Impact** | Malicious artifacts could be signed with a trusted key; downstream verifiers might accept them if release metadata controls are lacking |
| **Root cause to verify** | Design verified non-exportability while omitting review of signing operation permissions |
| **Immediate containment** | Restrict grant, temporarily disable unapproved pipeline paths, inspect signed artifact audits |
| **Owner** | CI/platform owner, key custodian, release security owner |
| **Remediation** | Separate build and release identities; constrain claims/branches/environments, key purposes, and approvals; enforce release signing policy |
| **Verification** | Protected release path signs legitimately; unapproved branches/runners DENIED; inspect policy/runtime post-deploy |
| **Residual risk** | CI admins able to alter release workflows retain future impact; requires SoD/PAM and auditing |
| **Closure** | Only after retest in target environment, exposure audit assessment, and owner sign-off |

**Never close a finding** by saying "moved key to HSM" if the key was already non-exportable and the defect lay in **signing operation permissions**.

### 27.1. Second Sample Finding: Secret Leaked via Logs

A service logs OAuth refresh tokens into trace attributes. Remediation steps:
- Identify still-valid tokens, scopes, and telemetry sinks.
- Revoke/rotate and invalidate sessions per policy.
- Strip raw headers/tokens from logging; add redaction tests.
- Handle log copies, retention, and third-party access per procedure.
- Search for similar sinks across apps, gateways, proxies, and error tracking.
- Assess incident/privacy impact with appropriate owners.
- Use synthetic secret canaries to prove the fix—never paste real tokens into reports.

Finding severity depends not just on credentials "being in logs"; weigh usage privileges, TTL, log viewers, export destinations, and misuse evidence.

## 28. Auditing Secret Usage: Population and Sampling

### 28.1. Population Must Include Both Secrets and Privileged Users

Auditors should reconcile:
- Secret manager/KMS/HSM inventories.
- IAM groups/roles/policies and inherited permissions.
- Users, service accounts, workload identities, CI runners.
- Applications, environments, tenants, vendors.
- Key-use events, token issuances, signing/decrypt operations.
- Git/code scanners and build artifacts.
- Container images, ConfigMaps, Kubernetes Secret references.
- Logs/traces/monitoring destinations.
- Rotation/revocation/offboarding/incident histories.
- Break-glass accounts and expired exceptions.
- Legacy services and shadow integrations.

Sampling solely from the secret manager inventory **can miss hardcoded credentials and vendor keys stored outside the manager**. Completeness checks require reconciling independent sources rather than relying on one list.

### 28.2. Sampling Example

Suppose 180 active secrets are inventoried; an auditor selects 24 secret usages aligned with assessment goals and finds 5 usages lacking evidence that old credentials were revoked post-rotation.

The supported conclusion is **5/24 selected usages lack revocation evidence**. Do not extrapolate to 20.8% of all 180 unless the sampling design supports statistical projection. Apply risk weighting: privileged signing keys, CI deploy credentials, production databases, cross-tenant keys, and third-party tokens typically outweigh benign test credentials.

### 28.3. Evidence Quality

| Attribute | Question |
|---|---|
| **Completeness** | Are all producers, consumers, access paths, copies, and credential types included? |
| **Relevance** | Does evidence support the exact secret, operation, and threat scenario? |
| **Provenance** | Which IAM/KMS/CI/runtime source, which actor/timestamp? |
| **Integrity** | Are logs/configs/review approvals protected against unauthorized edits/deletions? |
| **Freshness** | Matches current release, secret/key version, and assessment period? |
| **Repeatability** | Are steps, test accounts, and expected/actual outcomes reproducible? |
| **Independence** | Did the config author self-certify where an independent reviewer is needed? |
| **Confidentiality** | Does evidence keep raw secrets out of audit repositories? |
| **Traceability** | Can secret usage trace → requirement/control → test → risk/finding? |

### 28.4. Auditing Undocumented Access Paths

A design table says only `export-worker` can use the signing key. Audits should also check:
- Can CI deployment principals modify workloads to impersonate `export-worker`?
- Can Kubernetes admins exec in or mount tokens?
- Do KMS grants contain resource wildcards or principal impersonation?
- Does a support tool feature "sign on behalf"?
- Does a legacy app still call the same key?
- Do older key versions carry broader policies?
- Can emergency credentials bypass auditing?

This is the difference between **reviewing direct policies** and **reviewing effective secret-use capability**.

## 29. Metrics for Secret Usage Governance

| Metric | What It Measures | Limitations |
|---|---|---|
| **Secrets without owners** | Count of secrets lacking clear custodians/purposes | Low count does not prove scopes are sound |
| **Long-lived static credentials** | Secrets exceeding lifetime policies | Weigh vendor constraints and exceptions |
| **Shared credential count** | Credentials used across multiple workloads/tenants | Not all sharing is wrong; evaluate risk |
| **Excess read/sign/decrypt grants** | Principals holding operation rights beyond need | Requires an effective privilege graph |
| **CI secret exposure findings** | Leaks via pipelines, artifacts, logs | Scanner false negatives and runtime paths |
| **Rotation overdue** | Secrets past rotation triggers without replacement | Rotation alone does not prove revocation |
| **Effective revocation latency** | Time from revocation to downstream rejection | Must test caches, sessions, DB connections |
| **Secrets with no negative tests** | Usages lacking unauthorized-access evidence | Existing tests still need accuracy checks |
| **Unknown secret usage** | Runtime credentials missing from inventories | Population completeness affects denominator |
| **Expired exception still active** | Bypasses active past expiration | Track by severity/owner |
| **Key operations without purpose context** | Audits lacking business intent/approval refs | KMS logs alone lack business context |
| **Provider outage fail-open paths** | Paths with insecure fallbacks or untested outages | Do not count only historical outages |
| **Evidence freshness** | Does evidence reflect current release/policy? | Fresh evidence may still be incomplete |
| **Repeat secret leaks** | Findings recurring post-remediation | Helps uncover workflow root causes |
| **Secretless migration coverage** | Integrations eliminating static credentials appropriately | Secretless does not mean zero risk |

### 29.1. Example of Transparent Metrics

Among 100 secret usages within defined scope:
- 72 have owners, purposes, IAM scopes, and passing negative tests.
- 18 have control findings failing criteria.
- 10 lack sufficient evidence to conclude.

You can report: **Verified compliant = 72/100; known noncompliant = 18/100; inconclusive = 10/100** against **the specific criteria**.

Never report "72% of secrets are secure." A production signing key and a sandbox token carry vastly different risks; prioritize by severity/blast radius instead of hiding dangerous privileged gaps under an aggregate percentage.

## 30. Governance and Responsibilities

| Role | Responsibility |
|---|---|
| **Business/application owner** | Define purposes, consumers, data scopes, approvals, and business impacts |
| **Security architect/reviewer** | DFDs, trust boundaries, threat models, requirements, review decisions |
| **Secret manager/KMS/HSM owner** | Custody, key attributes, provider policies, lifecycles, availability |
| **IAM owner** | Workload/human identities, effective access, revocation, and SoD |
| **CI/CD owner** | Protected pipelines, federation, artifact controls, and release gates |
| **Platform/cloud/Kubernetes owner** | Runtime identities, deployment permissions, mounts, and network boundaries |
| **Application developer** | Safe consumption, avoiding raw-key copies where feasible, error/logging behavior |
| **Security testing/QA** | Positive/negative/fault-injection/rotation tests and regressions |
| **SOC/incident response** | Exposure triage, compromise assessment, revocation, monitoring |
| **Privacy/compliance** | Sensitive data in logs/evidence, retention, and obligations |
| **Risk owner/approver** | Exception/residual-risk decisions per authority |
| **Auditor/assessor** | Verify evidence, completeness, operating effectiveness, and closures |

### 30.1. Illustrative RACI for a Key-Use Grant Change

| Activity | App Owner | IAM/KMS Owner | Security Reviewer | Risk Owner |
|---|---|---|---|---|
| Propose purpose/operation | **R** | C | C | I |
| Evaluate trust boundaries/risks | C | C | **R** | I |
| Approve risky exception | C | C | C | **A** |
| Apply policy grant | I | **R** | C | I |
| Negative test | C | C | **R** | I |
| Confirm release gate | C | C | **R** | A per policy |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table does not replace formal RACI matrices; organizations must assign authority and prevent one individual from self-granting, self-verifying, and self-closing findings on sensitive privileges.

## 31. Continuous Secret-Usage Assurance in the SDLC

| Stage | Review Activity | Evidence |
|---|---|---|
| **Discovery** | Secret inventory, business purposes, and required identities | Asset/secret registry |
| **Threat modeling** | Data flows, trust boundaries, misuse paths | DFDs, risk scenarios |
| **Architecture** | Secretless options, KMS/HSM usage, permissions, and lifecycles | ADRs, key/secret hierarchies |
| **Requirements** | Normative access, scopes, TTL, failures, rotation, evidence | Approved requirement sets |
| **Development** | Safe APIs, no hardcoding/logging, narrow signing/decrypt intents | Code reviews, unit tests |
| **CI/CD** | Federation, protected workflows, secret scans, and artifact inspection | Pipeline configs, policy checks |
| **Deployment** | Runtime IAM, mounts, key references, no fallbacks | Effective config snapshots |
| **Operation** | Observe key usage, token issuance, anomalies, drift | Audit events, alerts, tickets |
| **Rotation/revoke** | Cutovers, old-secret rejection, restores | Rotation reports, effective tests |
| **Incident** | Containment, leak investigation, revocation, evidence | Incident timelines, remediation |
| **Decommission** | Remove grants/consumers, token invalidation, backup handling | Deprovisioning/retirement evidence |
| **Reassessment** | Policy, vendor, IAM, tenant, architecture, or threat changes | Updated threat/control mappings |

### 31.1. Mandatory Re-Review Triggers

- Adding workloads, pipelines, service accounts, vendors, or tenants.
- Changing secret purposes, resource/action scopes, or environment scopes.
- Reusing a credential for a second service.
- Changing KMS/HSM, secret managers, IAM trust policies, or certificate issuers.
- Changing injection methods (env → mount → sidecar) or secret caches.
- Adding logging/observability, crash dumping, or third-party monitoring.
- Changing DevSecOps build pipelines, artifact registries, or source access.
- Key compromise/leaks, suspicious signing/decrypt operations, or incidents.
- Rotation/revocation missing targets, or expired exceptions still active.
- Changing DR/backups, cross-region replication, or retention.
- Security advisories affecting libraries, credential formats, or vendors.
- Updates to policies, obligations, or risk appetite.

### 31.2. Closed-Loop Assurance

~~~mermaid
flowchart TD
    A["New secret or change event"] --> B["Update inventory, purpose and DFD"]
    B --> C["Threat and effective-permission review"]
    C --> D["Approve requirement, controls and exception"]
    D --> E["Deploy with CI/runtime gates"]
    E --> F["Positive, negative and lifecycle tests"]
    F --> G["Collect decision, usage and revoke evidence"]
    G --> H{"Assurance claim supported?"}
    H -- "Yes within scope" --> I["Continuous monitoring"]
    H -- "Fail / unknown" --> J["Finding, owner, incident or remediation"]
    J --> K["Fix, rotate/revoke if needed, retest"]
    K --> G
    I --> A
~~~

## 32. Common Misconceptions

| Misconception | Why It Is Wrong | Better Assessment Approach |
|---|---|---|
| "Password is in a vault, so we are done." | Consumers may still be overprivileged, log, or cache endlessly | Review full lifecycle and effective access |
| "Non-exportable KMS keys cannot be abused." | Callers can still invoke sign/decrypt too broadly | Operation, purpose, and business authorization |
| "No hardcoded strings means no secret leaks." | Runtime/CI/logs/traces/backups can hold values | DFDs and multi-sink tests |
| "Base64 in Kubernetes Secrets is encryption." | It is merely encoding | Review at-rest encryption + RBAC |
| "Environment variables are always unsafe." | Risk depends on OS/runtime/permissions | Threat models and scope; avoid absolutes |
| "Mounted files are completely secure." | Other processes or debuggers can read them | File permissions, mounts, lifecycles |
| "Masking secrets in CI UI eliminates leaks." | Artifacts/raw logs can retain values | Synthetic canaries and artifact inspection |
| "Zero secret-scanner findings means review PASS." | Misses runtime, grants, operation misuse | Effective permissions, negative integration tests |
| "Sharing API keys across releases is convenient." | Loses attribution, widens blast radius | Per-service/tenant/environment scoping |
| "Rotation is done because the new key works." | Old credentials may remain usable | Effective revoke tests and overlap expiry |
| "Deleting secret from source fixes compromise." | Git history/clones/artifacts/attackers keep copies | Revoke/rotate, incident handling, purge per policy |
| "Bearer tokens sent over TLS cannot be reused." | Tokens can be stolen at endpoints/logs | Scopes, TTL, audience, binding when needed |
| "Secretless means zero keys or tokens." | Brokers/IdPs still issue identities/credentials | Review trust issuers, grants, expirations |
| "Using an HSM means signing gateways validate payloads." | Hardware only executes cryptographic operations | Business approval binding, policies |
| "During KMS outages, turn off encryption briefly." | Breaks security objectives | Fail-safe/approved degraded modes |
| "Auditors need raw secrets to be certain." | Creates unnecessary copies/consumers | Metadata, policies, and negative tests |
| "Read-only roles cannot leak secrets." | Reading secrets enables impersonation | Evaluate resource sensitivity and blast radius |
| "One passing unit test proves IAM works." | Local mocks do not prove runtime effective grants | KMS/IAM integration and production evidence |
| "No unusual sign ops means zero abuse." | Logging/detection may be missing | Verify telemetry coverage and negative alert tests |
| "Approved exception = control PASS." | Exceptions confirm control gaps with accepted risk | Report status, expiration, and residual risk separately |
| "Only review secrets inside the secret manager." | Legacy/third-party/hardcoded secrets sit outside | Reconcile repos, CI, IAM, apps, runtime |
| "Encrypted backups mean secrets in backups need no review." | Key copies, credentials, and restore controls carry risk | Backup scope/retention/key custody |
| "Expiring secrets immediately terminate all sessions." | Caches, DB pools, and tokens have independent lifecycles | Verify effective access latency |

## 33. Comprehensive Scenario Exercise

A company operates a multi-tenant learning SaaS with:
- Learning API.
- Export worker.
- Analytics worker.
- CI/CD pipeline.
- Kubernetes cluster.
- Secret manager + KMS signing key.
- External email provider.
- Database and backup/DR.
- Logging/SIEM and support console.

Design review uncovers:

1. Export and analytics workers share a DB credential with read access to all tables.
2. CI runners can read production secrets even on experimental branches.
3. Private JWT signing keys are written to temp files and loaded into Java despite KMS offering a signing API.
4. A signing key is non-exportable, yet the signing gateway accepts arbitrary payloads without approval binding.
5. HTTP middleware logs Authorization headers into third-party traces.
6. DB connection pools fail to reload credentials after rotation.
7. Secret manager outages cause the export job to use a sample password from config.
8. A service account holds permission to create pods, attach other service accounts, and read namespace secrets.
9. Vendor API keys lack owners, expirations, or incident contacts.
10. Audit reports attach only secret manager screenshots and zero-finding scanner runs.

**Resolve the following:**

1. Build a secret usage inventory by producer, consumer, owner, type, purpose, and environment.
2. Draw a DFD illustrating secret stores, signing operations, CI, logs, memory, and indirect privilege paths.
3. Write at least eight risk scenarios identifying trust boundaries and blast radius.
4. Pinpoint where raw credentials can be replaced with workload federation or managed signing.
5. Write requirements with acceptance criteria for signing purpose, KMS IAM, CI trust, logging, rotation, and fail-safe behavior.
6. Design policies preventing `export-worker` from using analytics secrets, other tenants, or other environments.
7. Write negative tests for arbitrary payloads, wrong approvals, wrong key aliases, CI from untrusted branches, and Kubernetes pod impersonation.
8. Build a runbook to rotate DB/vendor credentials and verify old credentials, connection pools, tokens, and DR.
9. Construct **bounded** Claim–Argument–Evidence distinguishing design/implementation/operating levels.
10. Propose findings, severities, owners, deadlines, remediation, and deployment-linked retests.
11. Define population and sampling for a periodic secret usage audit.
12. Propose metrics covering long-lived credentials, excessive grants, revocation latency, and evidence freshness.

**Self-check guidance:** Moving JWT keys into KMS lowers raw-key exposure yet fails to stop arbitrary signing while KMS grants and business policies stay open. Fixing CI with OIDC federation still requires branch/environment constraints. Deleting logged headers is insufficient if tokens leaked: assess revocation/incidents. Credential rotation must flush old connections. A review backed only by vault screenshots must record **INCONCLUSIVE** for controls lacking runtime/negative test evidence.

## 34. Secret Usage Review Checklist

### 34.1. Initialization and Inventory

- [ ] Use cases, data/resource scopes, environments, and trust boundaries defined.
- [ ] Inventory covers human credentials, service tokens, API keys, crypto keys, private-key certificates, bootstrap, and emergency secrets.
- [ ] Every secret has an owner, purpose, issuer, consumers, and resource/action scope.
- [ ] Secret references recorded; **raw values excluded from review documents**.
- [ ] Inventory reconciled across manager/KMS, IAM, CI, repos, clusters, apps, and runtime.
- [ ] Evaluated replacing static secrets with workload federation/managed operations where appropriate.

### 34.2. Generation, Custody, and Distribution

- [ ] Generation/issuance follows crypto policy and identity approvals.
- [ ] No default/shared secrets or weak entropy used.
- [ ] Secret store/KMS/HSM has sources of truth, versioning, access policies, and audits.
- [ ] Key non-exportability, allowed operations, and trust boundaries understood properly.
- [ ] Runtime injection avoids images, shell history, CLI args, and out-of-policy plaintext artifacts.
- [ ] File mounts/env/sidecars/SDKs evaluated against realistic threat models.
- [ ] Memory/cache TTL, cleanup, permissions, and revocation handling examined.
- [ ] Backups/restores/DR containing keys/copies have clear access and retention rules.

### 34.3. Identity, Authorization, and Purpose

- [ ] Verified workload/user identities and dedicated service accounts where needed.
- [ ] IAM/KMS/secret manager grants scoped by service, action, key, tenant, and environment.
- [ ] Read rights separated from sign/decrypt/unwrap/grant/admin rights.
- [ ] No indirect privilege escalation via CI, pod creation, role assumption, or policy editing.
- [ ] Key-use operations carry business authorization/purpose binding where required.
- [ ] Signing services refuse signing arbitrary out-of-scope privileged payloads.
- [ ] OAuth/webhook/mTLS token audience, TTL, binding, and verification checked.
- [ ] SoD, break-glass, and admin overrides have owners/approvals/auditing.

### 34.4. Code, CI/CD, and Runtime Exposure

- [ ] No hardcoded secrets in source, tests, configs, images, or repository history.
- [ ] CI trust policies withhold prod secrets from untrusted PRs/branches.
- [ ] Pipeline build/deploy/signing roles scoped and effective permissions verified.
- [ ] Runtime omits credentials from errors, HTTP headers, request bodies, traces, and metrics.
- [ ] Diagnostics/heap dumps/support bundles carry controls and handling bounds.
- [ ] Synthetic secret canaries and scanner limitations understood clearly.
- [ ] No insecure fallbacks when secrets/keys/certificates are missing.
- [ ] Secret references/key aliases never taken directly from untrusted requests to cross tenants.
- [ ] All direct/legacy/third-party access paths included in scope.

### 34.5. Lifecycle, Verification, and Assurance

- [ ] Rotation triggers, expirations, overlap policies, and rollbacks defined.
- [ ] Consumer reloads/renewals/connection pools/long jobs tested during rotation.
- [ ] Effective revocation tests cover old credentials/tokens/sessions/caches.
- [ ] KMS/provider outages and permission denials fail safely per risk.
- [ ] Key destruction and backup copies evaluated for retention/recovery.
- [ ] Positive/negative/failure-path tests linked to requirement and evidence IDs.
- [ ] Evidence carries provenance, environment, release, version, timestamp, and expected/actual outcomes.
- [ ] Claims distinguish design, implementation, and operating effectiveness.
- [ ] Findings specify criteria, conditions, owners, root causes, severities, remediation, and retests.
- [ ] Exceptions have risk owners, scopes, approvals, compensating controls, and expirations.
- [ ] Metrics have complete denominators; PASS, FAIL, and UNKNOWN separated.
- [ ] Changes to workloads, tenants, keys, CI trust, KMS, logging, policies, or incidents trigger reassessment.

**Remember:** **Secret usage review** evaluates **the capability to access and exercise secrets**, not merely where a character string sits stored. Within **SECURITY_SECURITY_ASSURANCE**, reviews must prove right **purpose, identity, key/secret custody, operation permissions, trust boundaries, lifecycle, safe failure, and effective revocation** via the chain **risk → requirement → control → test → runtime evidence → finding/remediation → reassessment**. Only when each secret and its usage rights are verified in the **exact system, environment, release, and period** do reviewers hold grounds for a bounded assurance conclusion rather than claiming "uses a vault, therefore secure."
