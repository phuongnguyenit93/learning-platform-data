# Secret Management: Secure Lifecycle Governance for Secrets

## 1. What Is Secret Management?

**Secret management** is the set of policies, processes, and technical measures for generating, storing, provisioning, using, monitoring, rotating, revoking, and destroying sensitive secrets needed by humans or systems to authenticate, sign, encrypt, or access resources.

A **secret** is an authentication value or material whose exposure or unauthorized use could allow an actor to bypass a trust boundary. Examples include:

- Passwords and credentials for application, database, or administrative accounts.
- API keys, access tokens, refresh tokens, and client secrets.
- Private keys for TLS, SSH, artifact signing, or workload authentication.
- Certificates paired with corresponding private keys.
- Encryption keys or material used to generate/unwrap data encryption keys.
- Recovery codes, webhook signing secrets, and inter-service shared secrets.
- Credentials used in CI/CD, automation, backups, and vendor integrations.

Secret management goes beyond dropping values into a vault. A secret management system must answer:

- Which secrets exist, which system do they belong to, and who owns them?
- Who or which workload is permitted to fetch a secret, and for what purpose?
- Where are secrets stored, transmitted, and used?
- Are they written into source code, logs, images, artifacts, tickets, or copies?
- Upon exposure or expiration, can they be revoked and replaced safely?
- What evidence proves these rules are enforced?

Within **SECURITY_SECURITY_ASSURANCE**, secret management is a control group assessed across **risk scenario → requirements → design → implementation → operations → evidence → findings → remediation and retesting**. An app reading a password from a vault proves only part of the flow; it does not prove least-privilege access, rotation, revocation, auditing, and incident handling are effective.

> **Principle:** Secrets are provisioned solely to verified identities, within required scope and duration; every use carries fitting traceability; when exposed or unneeded, the organization can revoke, replace, and verify outcomes.

### 1.1. Why Secret Management Matters

A single secret can unlock multiple systems. A database password can read entire customer datasets; a cloud access key can alter IAM policies; a leaked signing key can forge artifacts; a CI/CD token can deploy malicious code to production.

Risks come not only from external attackers:

- Developers accidentally committing configuration files containing credentials.
- CI jobs printing environment variables when builds fail.
- Logs or crash reports capturing `Authorization` headers.
- A shared service account used across multiple apps without an owner.
- Long-lived credentials never rotated when personnel change roles.
- Backups holding old secrets getting restored and reused.
- Support staff or automation holding overly broad vault read rights.
- A leaked secret nobody dares revoke because nobody knows how many services depend on it.

Sound secret management curbs **secret sprawl**, limits blast radius, improves incident response, and produces audit evidence.

### 1.2. How Do Secrets, Credentials, Keys, and Certificates Differ?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Secret** | Confidential value needing protection from disclosure/unauthorized use | API token, password, shared secret |
| **Credential** | Information proving identity or access rights; may combine secrets and metadata | Username/password, certificate identity, token |
| **Cryptographic key** | Cryptographic material used to encrypt, decrypt, sign, or verify | AES key, private key, HMAC key |
| **Certificate** | Digital document binding a public key to an identity/attributes under a trust model | TLS certificate |
| **Key management** | Governing lifecycle, usage policies, and protection of cryptographic keys | Generate, authorize, rotate, revoke, destroy keys |
| **Secret management** | Governing lifecycle of user and system secrets/credentials | Vaults, dynamic DB credentials, API tokens |

Concepts overlap: a private key is both a secret needing protection and a cryptographic key. A certificate generally contains a public key and metadata; **the accompanying private key is the secret material**. Secret management and key management must coordinate without treating every password as an encryption key or assuming every certificate holds a secret.

## 2. Secret Classification and Scoping

### 2.1. Common Secret Categories

| Category | Examples | Impact if Exposed |
| --- | --- | --- |
| **Human account secrets** | Passwords, recovery codes, MFA seeds | Personal/admin account takeover |
| **Application secrets** | DB passwords, client secrets, API keys | Access to app data or APIs |
| **Machine identity material** | Workload tokens, service certificates, private keys | Service impersonation, inter-service access |
| **Infrastructure secrets** | SSH keys, cloud credentials, Kubernetes Secrets | Infrastructure compromise or privilege escalation |
| **CI/CD secrets** | Deploy tokens, signing keys, registry credentials | Pipeline tampering, unauthorized artifact release |
| **Cryptographic material** | KEKs, DEKs, HMAC keys, signing private keys | Data decryption, signature/auth forgery |
| **Integration secrets** | Webhook secrets, partner API keys | Forged callbacks or partner API abuse |
| **Recovery/emergency secrets** | Break-glass credentials, backup keys | Bypassing controls when normal processes fail |

Classification must evaluate **privilege level, resources, lifespan, reusability, and dependency scope**, not merely data type. A token reading a test report differs vastly from one administering an entire cloud organization.

### 2.2. Secret Inventory

Every secret needs a governance record containing at least:

- **Secret ID/reference:** identifier revealing zero secret values.
- **Owner:** accountable business/technical team or individual.
- **Consumer:** using applications, jobs, environments, or workloads.
- **Purpose:** approved usage intent.
- **Scope:** actions, resources, tenants, environments, and rights.
- **Source/provisioning:** who/what mechanism creates the secret.
- **Storage location:** vault, KMS/HSM, platform secret store, or approved mechanism.
- **Lifecycle:** creation date, expiry, rotation policy, status, review date.
- **Dependencies:** services affected during rotation/revocation.
- **Evidence:** approvals, access logs, test runs, rotation/revocation records.
- **Classification:** sensitivity tier and protection mandates.

Never enter **plaintext secret values** into inventories, spreadsheets, tickets, or dashboards. Link via IDs and references.

### 2.3. Discovery and Secret Sprawl

Secrets can hide in:

- Source code, Git history, branches, pull requests, and issues.
- Config files, build outputs, packages, and container layers.
- CI/CD variables, pipeline logs, test reports, and artifacts.
- Cloud consoles, VM metadata, Kubernetes manifests, and Secret objects.
- Databases, caches, message queues, backups, crash dumps, and telemetry.
- Wikis, chat, email, tickets, clipboards, and developer laptops.
- Vendors or downstream systems.

A scanner flagging **a value looking like an API key** does not guarantee it is an active secret; conversely, zero findings does not prove zero secrets. Combine discovery, safe-workflow validation, inventories, owners, and tracking where values were used.

## 3. Threat Modeling and Control Objectives

### 3.1. Typical Threat Scenarios

| ID | Threat Scenario | Consequence | Control to Examine |
| --- | --- | --- | --- |
| **SEC-01** | Secret committed to public/private repository | Anyone reading repo can impersonate service | Secret scanning, revoke/rotate, history investigation |
| **SEC-02** | CI job prints secret to logs | Credentials exposed in logs/artifacts | Masking, log allowlists, isolated runners |
| **SEC-03** | Workload reads vault using overly broad role | One compromised service harvests multiple secrets | Workload identity, scoped authorization |
| **SEC-04** | Long-lived secret never rotated | Attacker retains persistent access | Expiry, rotation automation, stale credential reviews |
| **SEC-05** | Secret revoked yet caches/sessions stay valid | Unauthorized rights keep working | Revocation semantics, TTLs, session/token tests |
| **SEC-06** | One secret shared across multiple services | Hard to scope; rotating triggers outages | Per-workload identities, dependency inventory |
| **SEC-07** | Vault admin can read and delete audits | Insiders/attackers cover tracks | Separation of duties, immutable/remote audits |
| **SEC-08** | Secrets appear in backups or snapshots | Restores revive old secrets or expose copies | Backup encryption, access, retention, restore controls |
| **SEC-09** | Credentials inside container images | Anyone pulling image extracts secrets | Build-time secret exclusion, image scanning |
| **SEC-10** | Signing key exposed | Forged artifacts or tokens | HSM/KMS, signing policy, key revocation |
| **SEC-11** | Secret silently replaced in vault | Services use attacker-controlled endpoints/creds | Versioning, approvals, integrity and change audits |
| **SEC-12** | Emergency secrets used routinely | Unmonitored privileged pathway | Break-glass workflows, alerts, post-use reviews |

Threat modeling must clarify **attacker capabilities, trust boundaries, secret scopes, extraction paths, usage lifespans, and blast radius**. Not every event stems from malice; process and config errors produce identical outcomes.

### 3.2. Verifiable Security Objectives

Example objectives:

- **SM-OBJ-01:** Each workload accesses solely secrets approved for that workload.
- **SM-OBJ-02:** Secrets never appear in source, artifacts, images, or logs outside governed exceptions.
- **SM-OBJ-03:** Secrets have explicit owners, purposes, scopes, and lifecycles.
- **SM-OBJ-04:** Secrets carry lifespans or rotation/review cycles aligned to risk.
- **SM-OBJ-05:** Upon compromise, the organization can revoke/replace secrets and confirm old rights fail by design.
- **SM-OBJ-06:** Secret access and changes are audited without recording secret values.
- **SM-OBJ-07:** Provisioning and altering secrets enforce appropriate approvals/change controls.
- **SM-OBJ-08:** Secret management service failures never cause apps to fall back to weak or hard-coded credentials.
- **SM-OBJ-09:** Backup/restores and secondary environments never resurrect revoked secrets.
- **SM-OBJ-10:** Evidence proves these objectives hold within assessed scope and period.

Translate objectives into concrete acceptance criteria, tests, and evidence; never use "secrets are safely protected" as a standalone criterion.

## 4. Secret Management Architecture

### 4.1. Centralized Secret Store / Vault

A centralized **secret manager/vault** provides storage, access control, auditing, and lifecycle management. Organizations may use cloud services, self-managed platforms, or dedicated tools.

Typically needed capabilities:

- Encryption at rest and in transit.
- User/workload authentication.
- Authorization by secret path, namespace, project, environment, and action.
- Versioning, expiration, rotation, and revocation.
- Audit events for read/write/delete/policy changes.
- Recovery/availability management.
- APIs/SDKs and runtime secret injection.
- Separating vault admin, secret reading, and audit viewing rights.

**A vault does not automatically secure secrets** if all workloads share one admin token or vault policies let every app read every secret.

### 4.2. How Do KMS and HSM Differ from a Vault?

| Component | Primary Role | Example |
| --- | --- | --- |
| **Secret manager/vault** | Stores and provisions secrets/credentials per policy | DB passwords, API tokens, cert references |
| **KMS (Key Management Service)** | Manages cryptographic keys, usage policies, and crypto ops per service | Generate/unwrap data keys, encrypt/decrypt |
| **HSM (Hardware Security Module)** | Hardware protecting key material and running crypto ops inside a controlled boundary | Protecting private signing keys |
| **Certificate manager/PKI** | Issues, renews, revokes, and checks certificates | Service TLS certificates |
| **Identity provider** | Issues identities and tokens for users/workloads | OIDC/OAuth identities |

Components integrate: a vault may use KMS to encrypt stored data; KMS may use an HSM backend. However, **KMS is not a store for arbitrary passwords**, and HSMs do not replace application authorization flows.

### 4.3. Envelope Encryption and Secret Storage

A common pattern is **envelope encryption**:

1. Generate a **Data Encryption Key (DEK)** to encrypt data.
2. Use a KMS-managed **Key Encryption Key (KEK)** to protect the DEK.
3. Store ciphertext and wrapped DEK with required metadata.
4. On read, an authorized workload requests KMS to unwrap the DEK and decrypts in allowed scope.

This pattern reduces direct KEK usage in apps. Still govern **who can call decrypt/unwrap**, which data is decrypted, logging, and usage limits. Encryption alone does not guarantee authorized decryptors are appropriate.

### 4.4. Runtime Secret Provisioning Flow

~~~mermaid
flowchart TD
    A["Workload starts"] --> B["Verify workload identity"]
    B --> C["Authorization by service/environment"]
    C --> D{"Permitted to read secret?"}
    D -- "No" --> X["Deny + audit"]
    D -- "Yes" --> E["Secret manager / vault"]
    E --> F["Issue secret or dynamic credential"]
    F --> G["App uses in memory"]
    G --> H["Do not log / do not write to artifacts"]
    H --> I["Expiry / refresh / revoke"]
    I --> J["Audit and monitoring"]
~~~

Applications must **fail safely** when unable to retrieve secrets. Never silently fall back to default passwords, plaintext files, or hard-coded credentials just to keep services running.

## 5. Authentication and Authorization for Vault Access

### 5.1. Prefer Workload Identities

Where platforms support it, workloads should authenticate using verifiable mechanisms like workload identity federation, managed identities, service certificates, or equivalents. Avoid bootstrapping with a **long-lived master secret** baked into images.

A workload identity should bind to:

- Service/application ID.
- Environment, namespace, account, or workload attributes.
- Trust source/issuer and audience.
- Token issuance conditions.
- Specific secret read permissions.
- Lifespan, revocation, and rotation.
- Accountable owner.

If a workload token spans multiple environments, prove that design is intentional and tightly bounded.

### 5.2. Least Privilege for Secret Access

Example policy matrix:

| Principal | Secret Scope | Action | Expected Result |
| --- | --- | --- | --- |
| `orders-api-prod` | `prod/orders/db` | Read current credential | Allow |
| `orders-api-prod` | `prod/payments/signing-key` | Read | Deny |
| `orders-api-staging` | `prod/orders/db` | Read | Deny |
| `orders-api-prod` | `staging/orders/db` | Read | Deny absent explicit requirement |
| `platform-rotation-job` | `prod/orders/db` | Rotate per workflow | Controlled Allow |
| `developer-user` | `prod/orders/db` | Read raw value | Deny per baseline |
| `vault-auditor` | Audit metadata | Read logs | Allow without default secret read |

Restrict more than **read**. Actions like **create, update, delete, rotate, alter policies, unwrap, export, list metadata, and view audits** carry differing impacts and require separated permissions.

### 5.3. Separation of Duties in the Vault

Consider separating:

- Requesters/approvers of secret needs.
- Policy/role administrators.
- Secret-consuming workloads.
- Rotation executors.
- Audit and incident reviewers.
- Vault backup/recovery custodians.

A single admin able to read all secrets, edit policies, disable audits, and delete backups forms a **single point of compromise**. Smaller organizations may combine roles with compensating controls, approvals, and independent reviews aligned to risk.

### 5.4. Authentication Does Not Replace Authorization

A valid vault token proves only that a workload authenticated under one mechanism. The backend must still verify the **principal is authorized for the exact secret ID/path and action**. Never trust a client-supplied secret path unless bound to identity and policy.

## 6. Secret Lifecycle from Creation to Destruction

### Step 1. Creation and Registration

- Use a **CSPRNG** or approved cryptographic mechanism to generate fitting secrets.
- Never craft passwords/tokens from timestamps, unsuitable UUIDs, or predictable data.
- Attach secret ID, owner, purpose, scope, and lifecycle.
- Record usage locations and dependencies prior to release.
- Avoid printing values to consoles, logs, tickets, or chat.
- Deliver solely to the intended human/workload via approved channels.

Not every secret requires manual creation; dynamic credentials can be issued programmatically per policy and lifespan.

### Step 2. Storage and Protection

- Store inside an organization-approved vault or secret store.
- Encrypt at rest/in transit; govern keys and access rights.
- Restrict export/list/raw-read permissions.
- Never store secrets in source code, images, artifacts, or committed configs.
- Maintain fitting vault backup/restore and recovery, protecting backups at sensitive-data levels.
- Enforce access control, auditing, and metadata retention.

### Step 3. Provisioning and Usage

- Authenticate caller identity.
- Check authorization by secret, environment, purpose, and action.
- Deliver secrets just-in-time, narrowly scoped, with lifespans where feasible.
- Favor dynamic credentials or short-lived tokens over static long-lived secrets.
- Minimize secret residence in memory/processes and avoid disk writes.
- Never log secrets, tokens, or sensitive headers.
- Monitor for anomalous access.

### Step 4. Rotation

**Rotation** replaces old secrets with new values on schedule or upon events. A safe process requires:

1. Identifying consumers and dependencies.
2. Generating new credentials or versions.
3. Updating issuers under compatibility plans.
4. Transitioning workloads to new credentials.
5. Verifying live connectivity/functionality.
6. Revoking old credentials on schedule per rules.
7. Testing that old credentials genuinely fail.
8. Updating inventory, versions, and evidence.

For systems unable to support dual active credentials, plan maintenance windows or coordinated cutovers to prevent outages. Never rotate a shared password without knowing every dependent service.

### Step 5. Revocation

Revocation can stem from:

- Confirmed or suspected secret compromise.
- Workloads/staff no longer needing access.
- Expiration or replacement.
- Decommissioned vendors/integrations.
- Access privilege changes.
- Detection of anomalous secret usage.

**A succeeded revoke record does not prove every consumer lost access.** Test tokens, sessions, caches, replicas, credential copies, and indirect access paths by design.

### Step 6. Destruction and Copy Cleanup

When a secret is no longer needed:

- Delete/disable versions per policy and recovery needs.
- Destroy key material per key management procedures if applicable.
- Handle copies in backups, snapshots, and secondary systems per retention.
- Prevent restores from accidentally reactivating old credentials.
- Retain required audit metadata without retaining plaintext secrets.
- Confirm zero dependencies continue relying on it.

### 6.1. Rotation vs. Expiration vs. Revocation

| Concept | Meaning | Example |
| --- | --- | --- |
| **Rotation** | Replacing a secret with a new value | DB password v1 → v2 |
| **Expiration** | Secret stops being accepted past a set time | Token expires after 15 minutes |
| **Revocation** | Actively invalidating a secret/right prior to or at a required time | Revoking a leaked cert or API token |
| **Deletion/destruction** | Removing secrets or key material from stores per procedure | Destroying an unneeded old private key |
| **Renewal** | Extending or reissuing material per process | Issuing a new cert ahead of expiry |

Rotation does not always revoke the old secret immediately; some systems use overlap phases. **Overlaps must carry explicit timeframes, scopes, and exit criteria**, otherwise legacy secrets linger indefinitely.

## 7. Dynamic Secrets and Short-Lived Credentials

### 7.1. What Is a Dynamic Secret?

A **dynamic secret** is generated or provisioned on demand, typically with a bounded lifespan and narrow permissions, rather than sharing a static password across applications.

For example, when `orders-api` needs database access, the secret manager issues a credential featuring:

- A DB role limited to reading/writing required schemas.
- A 20-minute TTL or policy lifespan.
- A lease/reference for renewal or revocation.
- Audit events tied to workload identity.
- Handling rules when credentials expire.

Benefits include smaller exposure windows and less secret reuse. However, dynamic secrets demand solid **lease, renewal, revocation, connection pool, outage, and dependency** management.

### 7.2. Lease Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ISSUED: Valid identity + policy
    REQUESTED --> DENIED: Insufficient rights
    ISSUED --> ACTIVE: Consumer uses
    ACTIVE --> RENEWED: Renewal permitted
    ACTIVE --> EXPIRED: TTL elapsed
    ACTIVE --> REVOKED: Active revocation
    RENEWED --> ACTIVE
    EXPIRED --> [*]
    REVOKED --> [*]
    DENIED --> [*]
~~~

Verify:

- Does the lease bind accurately to principal and resource?
- Is TTL enforced at the target service or only in the vault?
- Upon revocation, does the database/token service actually invalidate credentials?
- Do connection pools retain previously authenticated sessions?
- Can renewals extend privileges indefinitely?
- If the vault becomes unreachable, how do consumers behave?
- Do audits log issuance, renewal, expiration, and revocation without logging secrets?

### 7.3. Short-Lived Does Not Automatically Mean Least Privilege

A 5-minute token holding full organization-admin rights still carries an enormous blast radius for those 5 minutes. Pair TTL with **narrow scopes, audience, issuer, subject, action, resource, and conditions**.

## 8. Secrets in CI/CD and the Software Supply Chain

### 8.1. Common Leakage Vectors

- Repositories, Git history, forks, and pull requests.
- CI variables, runner environments, and debug outputs.
- Build logs, test reports, artifacts, and package registries.
- Dockerfile `ARG`/`ENV`, image layers, and build caches.
- Deployment manifests, Helm values, and generated configs.
- Release signing, registry push, and deployment tokens.
- Chat/issues auto-populated with bot outputs.

### 8.2. Required Controls

- **Secret scanning** across commits, repos, and CI, with finding triage processes.
- **OIDC/workload federation** or equivalent identities to avoid static cloud keys where possible.
- Segregating credentials by **repo, workflow, branch, environment, and job**.
- Approvals for production deploys and signing actions.
- Never echoing environments or printing exceptions containing secrets.
- BuildKit/secret mounts or secure build-secret mechanisms; never bake secrets into image layers.
- Protected artifact signing keys with dedicated permissions and audits.
- Runner isolation; restrict who can read logs and artifacts.
- Upon leaks, **revoke/rotate first**, then clean history and copies per plan.

**Removing a secret from the latest commit does not erase it from Git history or forks.** Assume compromise, execute secret lifecycle response, and trace potential copies.

### 8.3. Secret Scanning and Finding Handling

A finding record must include:

- Repo/path/commit/reference—never copy raw secrets into tickets.
- Secret type and detector confidence.
- Owner/consumer and permissions held by the secret.
- Status as confirmed vs. false positive.
- Detection, revoke/rotate, and retest timestamps.
- Copies/logs/artifacts needing cleanup.
- Potential access scope during exposure.
- Reviewer and risk decision.

Never let bots post **raw secret values** into public chat or issues when alerting.

## 9. Secrets in Cloud, Containers, and Kubernetes

### 9.1. Cloud Workloads

Prefer platform-issued identities and short-lived tokens where applicable. Limit long-lived access keys in user data, startup scripts, images, or config files.

Check:

- Role trust policies and conditions.
- Resource scopes and decrypt/read rights.
- Metadata services and SSRF credential-theft vectors.
- Credentials inside snapshots, disks, backups, and support bundles.
- Audits of role assumptions, secret reads, and policy changes.
- Rotation and revocation upon account/workload compromise.

### 9.2. Kubernetes

Kubernetes Secret objects **do not guarantee strong encryption at rest** in all setups. Check:

- Encryption at rest for etcd storage per platform configuration.
- RBAC restricting `get`/`list`/`watch` on Secrets.
- Dedicated service accounts and workload identities per namespace/service.
- No secrets committed in manifests or baked into images.
- Limiting secret mounts strictly to needed containers.
- Node controls, `debug`/`exec`, privileged pods, and filesystem read access.
- Audits of API access and Secret/RoleBinding edits.
- Rotation, rollouts, and handling pods/connections holding old values.

Never confuse base64 encoding with encryption; base64 is merely data representation.

### 9.3. Container Images and Runtime

- Never bake secrets into images.
- Inspect image layers/history and build caches.
- Inject secrets at runtime through approved mechanisms.
- Mount strictly into containers that require them.
- Prevent cross-process file/metadata reading.
- Never print environment variables during debugging.
- Handle crash/core dumps per policy.
- Rebuild/redeploy on leaks and audit old images.

## 10. Java/Spring Boot: Secure Secret Manager Integration

### 10.1. Configurations Free of Secret Values

A Spring Boot application can accept a **reference** to a secret rather than hard-coding values:

~~~yaml
spring:
  application:
    name: orders-api
app:
  secrets:
    provider: approved-secret-manager
    database:
      secret-id: "prod/orders/database"
      refresh-before-expiry: "PT2M"
~~~

This configuration holds only the **secret ID/reference**, zero passwords. `approved-secret-manager` is an illustrative provider placeholder, not a specific product name. Authentication to read secrets must rely on workload identity or an approved mechanism.

### 10.2. Secret Provider Abstraction

~~~java
public interface SecretProvider {
    SecretValue get(String secretId);
}

public record SecretValue(
        String value,
        String version,
        Instant expiresAt) {
}
~~~

Do not let every business service invoke vault APIs with inconsistent policies. An abstraction standardizes error handling, metadata, versions, and audits—yet the interface alone provides zero security unless implementations and authorization are verified.

### 10.3. Service Fetching Secrets via Runtime Identity

~~~java
@Service
public class DatabaseCredentialService {
    private final SecretProvider secretProvider;

    public DatabaseCredentialService(SecretProvider secretProvider) {
        this.secretProvider = secretProvider;
    }

    public SecretValue currentCredential() {
        // Workload identity is verified by the platform.
        // Provider permits reading only orders-api secrets in this env.
        return secretProvider.get("prod/orders/database");
    }
}
~~~

Illustrative example. In live systems, secret IDs should originate from controlled configs while **authorization is enforced server-side by the vault**. Never trust callers passing arbitrary secret paths.

### 10.4. Never Log Secrets

~~~java
try {
    SecretValue credential = databaseCredentialService.currentCredential();
    connectUsing(credential.value());
    log.info("Database credential loaded; version={}", credential.version());
} catch (SecretAccessDeniedException ex) {
    log.error("Database credential access denied; correlationId={}",
            correlationId);
    throw ex;
}
~~~

Never log `credential.value()`, exceptions carrying raw responses, connection URLs embedding passwords, or full credential objects. Metadata like **secret version, correlation ID, and outcome** suffices for troubleshooting.

### 10.5. Dynamic Credentials and Connection Pools

When rotating secrets, connection pools may continue holding sessions authenticated with old credentials. Design for:

- Credential provider tracking versions and expiries.
- Pool opening fresh connections with new credentials.
- Controlled draining/recycling of stale connections.
- Avoiding dropping all connections simultaneously and triggering outages.
- Testing how existing sessions behave post-revocation.
- Retries/backoff and alerts when the secret manager is unavailable.
- Zero fallback to old or hard-coded passwords.

Database credential rotation requires coordinating **vault, database accounts, application pools, and deployments**. A cron job updating a vault value without updating the DB or pools is not a successful rotation.

## 11. Zero-Downtime Secret Rotation

### 11.1. Rotation with Overlap

For services supporting dual concurrent credentials, a strategy can follow:

1. Create a new credential with equivalent or narrower rights.
2. Publish the new version in the vault.
3. Have workloads transition to the new version.
4. Confirm all consumers use the new version.
5. Revoke the old credential.
6. Verify the old credential is rejected.
7. Close the rotation event and archive evidence.

~~~mermaid
sequenceDiagram
    participant O as Rotation Orchestrator
    participant V as Vault
    participant DB as Database
    participant A as Orders API
    O->>DB: Create new credential version
    DB-->>O: New credential ready
    O->>V: Store new version
    V-->>A: Issue new version per policy
    A->>DB: Connect with new credential
    DB-->>A: Connection succeeded
    A-->>O: Consumer confirms new version
    O->>DB: Revoke old credential
    O->>V: Mark old version revoked
    O->>DB: Verify old credential denied
    O->>V: Log outcome and close rotation
~~~

This diagram illustrates the flow; not every database supports two credentials or automated consumer verification. Where overlap isn't supported, schedule controlled maintenance windows or alternative cutover controls.

### 11.2. Rotation and Rollback

Rollback must never mean **re-enabling a compromised secret**. If a new version causes failures:

- Diagnose the cause and retain the old secret only if unrevoked and showing zero signs of compromise.
- If the old secret leaked, generate another new version and fix consumers.
- Temporarily pause dependent features rather than restoring dangerous credentials.
- Record decisions and approvers.
- Retest both normal operation and revocation state.

## 12. Handling Secret Compromise

When a secret leaks or shows signs of unauthorized use, treat it as a **security incident requiring assessment and response**, not merely deleting one line of code.

### 12.1. Response Workflow

1. **Triage:** identify secret type, privileges, owner, discovery point, and confidence.
2. **Containment:** revoke/disable or narrow privileges promptly per authority and risk.
3. **Rotate:** issue new secret, update consumers and dependencies.
4. **Scope investigation:** repositories, history, logs, artifacts, images, backups, CI runners, chat, endpoints, and vendors.
5. **Usage review:** inspect audits/API calls, timeframe, and potentially accessed resources.
6. **Credential cleanup:** remove stale copies and legacy configs per procedure.
7. **Recovery:** verify services use new secrets and stale sessions/tokens lost unauthorized rights.
8. **Root cause:** identify how the secret leaked and which controls failed to block/detect it.
9. **Retest:** re-check the leak path, verify old secret rejection, and inspect sibling paths.
10. **Lessons learned:** update inventories, policies, scanners, training, and monitoring.

### 12.2. Do Not Destroy Evidence During Response

Preserve appropriate **metadata and audit trails** for investigation: secret ID, version, timestamps, actors, sources, destinations, and actions. Avoid pasting raw secret values into tickets or chat. Store necessary artifacts inside access-restricted evidence vaults.

### 12.3. Classifying Findings

| Gap Type | Example | Remediation Direction |
| --- | --- | --- |
| **Discovery gap** | Secret undetected in image | Expand scanners/inventories |
| **Storage gap** | Plaintext secret in config | Move to approved store and revoke old copy |
| **Identity gap** | Workloads share common token | Issue distinct identities, scoped authz |
| **Scope gap** | Service reads another env's secret | Fix policies and negative tests |
| **Lifecycle gap** | Expired secret stays active | Automate expiry/rotation/revocation |
| **Logging gap** | Authorization header appears in traces | Redaction, log schemas, incident reviews |
| **Rotation gap** | Vault version changes yet consumer keeps old value | Rotation orchestration and connection checks |
| **Revocation gap** | Credential revoked yet sessions persist | Token/session/DB revocation design |
| **Audit gap** | Admin can erase secret-read traces | Separate duties, remote/immutable logging |
| **Evidence gap** | Cannot prove old secret is disabled | Direct testing and preserved results |

## 13. Assessing Secret Management Effectiveness

### 13.1. Design, Implementation, and Operating Effectiveness

| Assessment Layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Does architecture mitigate secret sprawl, misuse, long-lived access, and blast radius? | Threat models, data/secret flows, policies, identity design, rotation/revocation plans |
| **Implementation effectiveness** | Are vault, workload identities, IAM, injection, logging, and automation configured properly? | Config snapshots, code reviews, IaC, deployment records, integration tests |
| **Operating effectiveness** | Were secrets provisioned, used, rotated, revoked, reviewed, and incidents handled cleanly over the period? | Vault audits, rotation runs, revocation tests, access reviews, incident records |

Having a deployed secret manager **does not prove** all apps use it. A successful rotation job **does not prove** old credentials stopped working. Inspect **actual consumers, target permissions, and post-change behavior**.

### 13.2. Security Claims and Tests

| Security Claim | Test / Verification | Expected Result |
| --- | --- | --- |
| Only right workload reads secret | Identity A reads secret A/B; identity B attempts reading A | Scoped allow, out-of-scope deny |
| Secrets absent from source/artifacts | Repo/history/image/artifact scans | Zero unaddressed real secrets |
| Secrets absent from logs | Canary secret + inspect logs/traces/crash outputs | Zero raw value logged |
| Secrets have lifecycles/owners | Inventory sampling and owner reviews | Owners, purposes, expiry/rotation present |
| Rotation replaces credentials | Run rotation in test environment | Consumers adopt new version |
| Old credentials disabled | Attempt access with old credential | Rejected per policy |
| Revocation takes effect | Revoke token/credential, retry via session/API | No persistent unauthorized usage |
| Vault failure avoids weak fallbacks | Simulate timeout/unavailable | Never uses hard-coded/default secrets |
| Audits remain traceable | Read/write/policy-change tests | Actor, secret ID, action, time, outcome |
| Backups don't revive old secrets | Restore test checking revocation state | Old secrets stay blocked per policy |

### 13.3. Evidence Quality

Evidence should capture:

- Secret ID/reference, type, owner, consumer, and purpose.
- Policy/role version, environment, service/build.
- Test scenario, expected/actual results, timestamps, and reviewer.
- Rotation/revocation event IDs and old/new versions (never values).
- Audit metadata and integrity status.
- Population/scope, sampling methodology, and limitations.
- Findings, action owners, deadlines, retests, and residual risk decisions.

**Never store secret values in evidence** merely to prove a read or rotation occurred. A `secret_rotated=true` flag is insufficient without checking consumers and old credentials.

### 13.4. Conclusion Statuses

- **Effective in assessed scope:** sufficient evidence across criteria within scope/period.
- **Partially effective:** partial pass; remaining consumers, environments, or lifecycles uncovered.
- **Ineffective:** evidence shows control failure, e.g., old secret still works post-revocation.
- **Insufficient evidence:** lacks basis for conclusion.
- **Exception approved:** authorized exception and residual risk accepted; does not mean control passes.
- **Not applicable:** valid justification and approval confirming control does not apply.

Never translate "zero secret leaks in incident logs" into "zero secrets leaked"; detection coverage must also be evaluated.

## 14. KPIs/KRIs for Secret Management Programs

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Secret inventory coverage** | % of secrets/workloads with owners, purposes, scopes | Population denominator may be incomplete |
| **Vault adoption coverage** | % of in-scope apps using approved secret stores/identities | Does not prove permissions are narrow |
| **Long-lived credential exposure** | Count/scope of active long-lived credentials | One high-privilege credential outweighs many minor ones |
| **Rotation compliance** | Credentials rotated per policy | Does not prove consumers switched or old secret revoked |
| **Revocation verification rate** | Revocations verified via tests / sampled revocations | Must test sessions/caches/consumers |
| **Overprivileged access findings** | Principals reading secrets out of scope | Severity depends on rights and blast radius |
| **Secret scanning findings** | Findings by repo/image/log and remediation status | False positives/false negatives exist |
| **Time to revoke after compromise** | Elapsed time from confirmation to revocation | Must define detection/confirmation timestamps |
| **Rotation failure rate** | Failed rotations or un-updated consumers | Evaluate service impact and retry behavior |
| **Secrets in logs/artifacts** | Results of secret exposure scans | Zero findings never proves absolute absence |
| **Orphaned secret count** | Secrets lacking clear owners/consumers | Verify dependencies before deleting |
| **Audit coverage** | Access/change events with complete metadata | Logs may be incomplete or altered |
| **Exception age** | Overdue exceptions and residual risk | Exceptions are not compliant states |
| **Verified remediation time** | Time until passing retest | Does not stop at PR merge |

Example: an organization tracks 120 inventoried secrets, 96 with verified owners and consumers. **Inventory ownership coverage = 96/120 = 80%**. This does not mean 80% of secrets are secure; the 24 unowned secrets may hold the most critical admin credentials.

### 14.1. Never Game KPIs by Hiding Secrets

If teams target only lowering scanner finding counts, they may disable rules or mark false positives without investigating. Also track **coverage, confirmed exposures, revocation times, retests, and recurrence**, and audit rule modifications.

## 15. Governance, Exceptions, and Responsibilities

### 15.1. Exception Management

An exception may be needed when legacy systems lack vault support or partners allow only static credentials. Exceptions require:

- Secret ID/group, consumers, and environments.
- Technical/business justification.
- Permissions, scope, and lifespan.
- Risk assessment and compensating controls.
- Owner, approver, and expiration date.
- Transition/rotation plan.
- Monitoring evidence and revocation conditions.

Never grant indefinite exceptions simply for "legacy apps." Exceptions neither waive mandatory obligations nor convert a failing control into effective.

### 15.2. Illustrative RACI

*R = Responsible; A = Accountable; C = Consulted; I = Informed.*

| Activity | Secret/Vault Owner | Application Owner | Platform/SRE | Risk Owner | Assurance/Audit |
| --- | --- | --- | --- | --- | --- |
| Define secret policies and baselines | **A/R** | C | C | C | C |
| Register owners, consumers, and purposes | C | **A/R** | R | I | C |
| Configure workload identities and vault policies | **A** | C | R | I | C |
| Integrate runtime secrets into apps | C | **A** | R | I | C |
| Rotation and revocation | **A** | R | R | I | C |
| Respond to secret compromises | C | R | R | **A** | I |
| Independently assess evidence | C | C | C | I | **A/R** |
| Accept residual risk within authority | C | C | C | **A/R** | I |
| Retest and close findings | C | **A** | R | C | C |

Adjust the matrix to real org structures. Separate **reading secrets**, **altering policies**, **executing rotations**, and **viewing audits** when risk requires.

## 16. Sample Secret Management Assurance Record

The YAML below is a **hypothetical sample**, containing no live test outcomes:

~~~yaml
assessment_id: "SECRET-MGMT-DEMO-007"
control_id: "CTRL-SECRET-LIFECYCLE-01"
title: "Workload secret lifecycle assurance"
control_owner: "Platform Security Owner"
application_owner: "Orders API Owner"
risk_owner: "Orders Product Owner"
policy_ref: "POL-SECRET-MANAGEMENT"
standard_ref:
  id: "STD-WORKLOAD-CREDENTIALS"
  version: "demo-1.0"
scope:
  service: "orders-api"
  environment: "integration"
  build: "demo-build-not-verified"
  secret_refs:
    - "prod/orders/database"
    - "integration/orders/database"
security_claims:
  - "Only the intended workload can read its secret"
  - "Secret values do not appear in source, artifacts or logs"
  - "Rotation updates consumers and revokes old credentials"
  - "Compromised credentials can be revoked and verified"
evidence_plan:
  - "Workload identity and vault policy review"
  - "Cross-service negative access tests"
  - "Repository/image/log secret scan"
  - "Rotation and old-credential rejection test"
  - "Vault audit and backup restore review"
design_review: "PENDING"
implementation_review: "NOT_VERIFIED"
operating_review: "NOT_VERIFIED"
evidence_refs: []
assessment_conclusion: "INSUFFICIENT_EVIDENCE"
confidence: "LOW"
findings: []
next_action: "Execute scoped access and lifecycle tests"
exception:
  approved: false
  approver: null
~~~

Real records require timestamps, reviewers, test run IDs, policy versions, populations, production scope where applicable, specific results, findings, and risk decisions. **Never insert secret values into YAML or tickets.**

## 17. Common Pitfalls

### 17.1. Assuming Having a Vault Equals Security

Vaults may carry overbroad policies, shared bootstrap tokens, or admins able to read every secret.

**Remedy:** verify identities, authorization, separation of duties, audits, and each consumer.

### 17.2. Hard-Coding Secrets in Configs and Encrypting Only the Repo

Encrypting files doesn't solve decryption keys sitting beside the repo or developers accessing plaintext.

**Remedy:** use secret stores/runtime identities, restrict readers, and inspect artifacts/logs.

### 17.3. Rotating Without Revoking

Old credentials remain usable during prolonged overlap phases or get forgotten.

**Remedy:** enforce expiries, revocation deadlines, and tests verifying old credentials fail.

### 17.4. Sharing One Secret Across Multiple Services

Exposure hides blast radius; rotating triggers multi-service outages.

**Remedy:** separate identities/credentials per workload, purpose, and environment.

### 17.5. Putting Secrets in Container Images

Secrets persist in image layers/history even if deleted in subsequent layers.

**Remedy:** inject at runtime, inspect images/layers, and rotate leaked secrets.

### 17.6. Giving Developers Default Access to Production Secrets

Creates insider, laptop compromise, and uncontrolled copy risks.

**Remedy:** segregate dev/prod, approved break-glass, debug via synthetic data or time-bound access.

### 17.7. Logging Vault Responses for Debugging

Responses can embed raw tokens or secrets.

**Remedy:** log error codes, secret references, correlation IDs, and versions; redact responses.

### 17.8. Treating Secret Paths as Authorization

Hard-to-guess paths are not authorization.

**Remedy:** server-side policies enforcing principal, action, resource, and environment.

### 17.9. Rotating DB Passwords Without Checking Connection Pools

Pools keep using stale connections, or apps fail connecting post-revocation.

**Remedy:** test pool draining, credential swapping, revocation, and availability.

### 17.10. Treating Zero Secret-Scan Findings as Proof of Zero Leaks

Scanners can miss custom formats or new channels.

**Remedy:** verify coverage, false negatives, history, images, logs, and secondary systems.

### 17.11. Revoking Tokens While Ignoring Sessions and Caches

Stale permissions persist at downstream consumers.

**Remedy:** test from target resource perspectives, token/session TTLs, and cache invalidation.

### 17.12. Pasting Secrets into Tickets for Handover

Tickets have broad visibility and long retention.

**Remedy:** share secret references, never raw values; if exposed, treat as a compromise.

### 17.13. Using Emergency Credentials Routinely

Break-glass turns into an unmonitored administrative backdoor.

**Remedy:** restrict usage conditions, alert, review, and rotate after every use.

### 17.14. Closing Findings After Deleting Files from Git

Git history, forks, runner caches, artifacts, and logs may retain copies.

**Remedy:** revoke/rotate, hunt copies, and retest all affected paths.

## 18. Secret Management Design and Assessment Checklist

- [ ] Secret inventory tracks ID, owner, consumer, purpose, scope, and lifecycle.
- [ ] Human, workload, CI/CD, cloud, DB, signing, and emergency secrets are identified.
- [ ] Zero plaintext secrets stored in inventories, tickets, chat, or audit evidence.
- [ ] Secrets generated using suitable random/cryptographic mechanisms.
- [ ] Secrets stored in approved vaults/stores or under governed exceptions.
- [ ] Workload identities verified; avoid bootstrapping via long-lived master secrets.
- [ ] Vault authorization scoped by secret, action, environment, and workload.
- [ ] Reading, policy editing, rotating, revoking, and auditing separated by risk.
- [ ] Secrets absent from source, Git history, artifacts, images, build logs, and uncontrolled telemetry.
- [ ] Runtime injection scoped; zero fallbacks to hard-coded/default credentials.
- [ ] Rotation/expiry/revocation policies and dependency inventories exist.
- [ ] Rotation verifies consumers use new versions and old credentials are rejected.
- [ ] Tokens/sessions/caches/connection pools tested post-revocation.
- [ ] Dynamic credentials define explicit leases, renewals, expiries, and revocation.
- [ ] Backup/restores do not resurrect revoked secrets against policy.
- [ ] Audits log actor, secret reference, action, timestamp, outcome; zero secret values.
- [ ] Alerts active for anomalous access, policy changes, and break-glass usage.
- [ ] Compromise response covers contain, revoke, rotate, investigate, and retest.
- [ ] Secret scanning coverage and finding triage verified.
- [ ] Exceptions list owner, approver, risk, expiry, and compensating controls.
- [ ] Evidence binds policy version, build, environment, timestamp, and reviewer.
- [ ] Findings specify action owner, due date, closure criteria, and retest.
- [ ] Reassessment triggers exist for workload, vault, pipeline, vendor, or privilege changes.
- [ ] Conclusions explicitly report scope, confidence, unverified items, and residual risk.

Checklists aid execution; checking boxes does not replace testing live access rights, rotation, revocation, and operations.

## 19. Self-Check Questions

1. How do secrets differ from credentials, cryptographic keys, and certificates?
2. Why must a secret in Git history still be treated as exposed even after a new commit deletes the file?
3. What metadata belongs in a secret inventory, and why exclude secret values?
4. How does a vault differ functionally from KMS and HSM?
5. How does workload identity reduce the need to store long-lived bootstrap credentials?
6. Why is a short-lived token still dangerous if it carries overly broad privileges?
7. How do rotation, expiration, and revocation differ?
8. How do you prove old credentials are genuinely rejected after rotation?
9. How must dynamic secrets manage leases and connection pools?
10. Why is base64 in Kubernetes Secrets not encryption?
11. Through which paths can secrets leak outside source code?
12. How can secret scanners yield false positives and false negatives?
13. Upon secret exposure, why must revocation/rotation accompany investigation and copy checks?
14. Why do vault logs need metadata without recording secret values?
15. How do you segregate vault administrator, secret consumer, and auditor privileges?
16. If the vault goes unavailable, how should applications behave without falling back to weak credentials?
17. How can backup restores reintroduce old credentials?
18. In Spring Boot, why does reading a secret cleanly not prove secret access is properly restricted?
19. Which test proves a workload cannot read another service's secret?
20. What evidence is required before closing a finding about a secret leaked in CI logs?

## 20. Summary

**Secret management** governs **the complete lifecycle of secrets** from creation, inventory, storage, authorization, usage, rotation, and revocation through destruction and incident handling. Effective programs require **complete inventories, clear owners and purposes, workload identities, least privilege, properly scoped vaults/KMS/HSM, safe runtime injection, short-lived/dynamic credentials, protected audits, and compromise response workflows**. Having a vault, enabling encryption, or running a secret scanner does not prove secrets are controlled. In **SECURITY_SECURITY_ASSURANCE**, every conclusion must connect **risk → requirement → control → test/audit/evidence → finding → remediation → retest**, verifying both consumers and old credential rejection post-rotation/revocation while reporting exact scope and residual risk. As apps, pipelines, workloads, and vendors evolve, secret inventories and assurance must evolve continuously.
