# Credential Asset

A credential asset is data, a key, or a trust carrier used to prove identity, establish a session, sign messages, or authorize a principal to access a resource. Examples include passwords, API keys, access tokens, refresh tokens, SSH keys, TLS certificate private keys, client secrets, signing keys, and database login credentials.

A single credential might grant read access only to one API, or it might allow administering an entire cloud account, releasing software, or decrypting data. Therefore, credentials must be managed as assets with an owner, usage scope, lifecycle, sensitivity level, and incident response workflow. You cannot protect a credential merely by storing it in a secrets vault; teams must also know who owns the credential, where it is used, what permissions it grants, who can access it, and how to revoke it when no longer needed.

This lesson focuses on identifying and inventorying credential assets, assigning owners and custodians, assessing risk levels, linking credentials to identities and resources, storing and distributing them securely, managing their lifecycle, rotating, revoking, monitoring, and responding when credentials are exposed.

## 1. What is a credential asset?

A **credential** is evidence or an authentication carrier that a system uses to verify a principal or grant access. A **credential asset** is the credential together with the management attributes needed to control its creation, usage, protection, replacement, and revocation.

A credential can represent:

- A user logging into an application.
- A service calling another service's API.
- A workload accessing a database or data store.
- An administrator accessing a server or cloud control plane.
- A system signing artifacts, certificates, or messages.
- A vendor integrating with the organization's platform.

A credential can be a secret, such as a password or private key; it can also be a time-bound token, recovery code, certificate, or hardware factor. Some credentials are used directly, while others are used to issue further credentials. For example, a signing key may sign a token; that token is then used to access an API.

Distinguish these concepts:

| Concept | Meaning | Example |
|---|---|---|
| Identity | Principal recognized by the system | User, service account, workload |
| Credential | Evidence used to authenticate or establish access | Password, token, private key, passkey |
| Permission | Action the principal is allowed to perform | Read object, deploy workload, modify policy |
| Session | Access state established after authentication | Session cookie, session token |
| Credential asset | Managed object with owner, scope, location, lifecycle, and status | Reporting service API key, managed by the Data Platform team |

An authentication chain typically links multiple objects: an identity is verified using a credential, the system then issues a session or token, and the token is used to perform actions according to permissions. When managing assets, record this relationship to know which sessions, services, and resources a compromised credential can affect.

Do not treat every secret-looking string as a standalone credential. A public identifier, username, or certificate public key alone is typically insufficient to authenticate. However, certificate metadata, public keys, and key pairs can still be assets worth tracking because they verify identity, expiration, and trust relationships.

## 2. Types of credentials to inventory

Credentials appear across many system layers. Inventorying must cover human accounts, workloads, platforms, vendors, and issuance workflows.

| Category | Examples | Impact if exposed or abused |
|---|---|---|
| Passwords and recovery factors | Passwords, recovery codes, MFA seeds, backup codes | Account takeover or bypassing identity recovery |
| API keys and tokens | API keys, bearer tokens, personal access tokens | Calling APIs within the granted permission scope |
| OAuth/OIDC | Client secrets, refresh tokens, access tokens | Impersonating clients or maintaining persistent access |
| Database credentials | Database passwords, connection credentials | Reading, modifying, or deleting data |
| Infrastructure access keys | Cloud access keys, SSH private keys, RDP credentials | Cloud administration or server access |
| Workload credentials | Service account keys, workload tokens, managed identity bindings | Allowing services to call other resources |
| Certificates and private keys | TLS private keys, client certificates, certificate authority keys | Impersonating endpoints, establishing connections, or issuing certificates |
| Signing keys | Code-signing keys, artifact signing keys, JWT signing keys | Signing forged code, tokens, or messages |
| Integration secrets | Webhook signing secrets, SMTP credentials, vendor API keys | Spoofing events or accessing partner systems |
| Access sessions | Session cookies, refresh tokens, device tokens | Sustaining user or device sessions |

Key points to note:

- **Human credentials:** passwords and recovery factors tie to individual accounts; sharing them destroys accountability.
- **Machine credentials:** typically stored in configs, pipelines, environment variables, or secrets managers; require a workload owner and explicit permission scope.
- **Signing credentials:** signing private keys can produce content trusted by other systems. Signing rights sometimes carry greater impact than data read rights.
- **Vendor credentials:** may reside outside organization-managed infrastructure yet still grant access to internal data or services.
- **Short-lived credentials:** have short lifetimes yet can still be abused while valid. Do not skip monitoring tokens and sessions simply because they expire automatically.

## 3. Defining inventory scope

Start from the identities and assets requiring protection, then trace how they authenticate to one another. An application may hold credentials across its frontend, backend, workers, databases, cloud, CI/CD, monitoring systems, and integrations. Inventorying only repositories or only the secrets manager will miss many usage paths.

### 3.1. Identifying principals and systems

List:

- Users, administrators, contractors, and support accounts.
- Service accounts, workload identities, robot accounts, and background jobs.
- Applications, APIs, databases, clusters, servers, and data stores.
- Repositories, build runners, pipelines, registries, and artifact-signing systems.
- IdPs, MFA systems, PAMs, secrets managers, KMS, and HSMs.
- SaaS providers, API partners, and external services.
- Backup, recovery, release, and incident response workflows.

For each principal, identify which assets it needs credentials to access and for what purpose. For each asset, identify which credentials can open an access path to it.

### 3.2. Discovery sources

Combine multiple sources to find issued credentials and credentials that may exist:

| Source | Indicators to review |
|---|---|
| IdP and IAM | Accounts, keys, tokens, app registrations, service principals, and auth methods |
| Secrets manager | Active secrets, old versions, owners, policies, and rotation schedules |
| Cloud inventory | Access keys, roles, workload identities, certificates, and cross-account permissions |
| Repositories | Accidentally committed secrets, config files, commit history, and credential patterns |
| CI/CD | Pipeline variables, runner secrets, deploy keys, tokens, and build logs |
| Containers and artifacts | Secrets inside image layers, manifests, packages, or artifacts |
| Runtime and configs | Environment variables, config files, mounted secrets, and connection strings |
| Host systems | SSH keys, local accounts, scheduled tasks, and credentials stored in agents |
| Databases | Users, passwords, certificates, connection pools, and app permissions |
| SaaS and integrations | API keys, OAuth grants, webhook secrets, and vendor accounts |
| PKI and KMS | Certificates, private keys, key aliases, key usage, expiry, and usage permissions |
| Logs and detection systems | Signs of printed credentials, anomalous access, or usage after replacement |

When searching for credentials, avoid printing secret values to terminals, reports, or tickets. Discovery tools should return finding type, location, partially masked fingerprint, and remediation path. If a secret is found in a repository, do not copy it elsewhere to "verify" it; preserve minimal evidence and follow the credential exposure procedure.

Scan only systems, repositories, accounts, and environments the team is authorized to inspect. Searching for credentials in vendor or external systems requires appropriate scope and authorization.

### 3.3. Defining ownership boundaries

A credential may be created by one team, stored in a platform managed by another team, and consumed by a third team's workload. Therefore, distinguish these roles:

- **Business owner:** accountable for purpose, necessity, and acceptable risk level.
- **Technical owner:** accountable for the system or workload using the credential.
- **Custodian:** operates storage, issuance, rotation, and revocation of the credential.
- **Approver:** authorizes creating or expanding the credential per policy.
- **Consumer:** the human or workload actually consuming the credential.
- **Security contact:** monitors, advises on controls, and coordinates incident response.

One individual can hold multiple roles in small systems, yet responsibilities must be clearly documented. For high-privilege credentials, separate the requester, approver, and operator where conditions allow.

## 4. Building a credential asset registry

The registry is the source of truth showing which credentials exist, who is accountable, where they are used, and what to do when changes occur. The registry is not where secret values are stored. Actual values must reside in a protected storage system; the registry holds only metadata and references.

### 4.1. Recommended information fields

| Field | Purpose |
|---|---|
| Asset ID | Unique identifier containing no secret values |
| Name and type | Human-readable name, credential type |
| Principal | User, service account, client, or workload owning the identity |
| Owner | Team accountable for purpose and risk |
| Custodian | Team managing issuance, storage, and lifecycle |
| Consumer | Application, job, device, or service using it |
| Target | Target API, database, cloud account, or system |
| Environment | Development, staging, production, or other environment |
| Scope and permissions | API scopes, roles, resources, and allowed actions |
| Secret location | Reference to vault, KMS, HSM, or management system |
| Issuer | System or provider that issued the credential |
| Created / expiry | Creation date and expiration timestamp |
| Last used | Most recent usage if supported by data sources |
| Rotation policy | Cadence, conditions, and replacement procedure |
| Revocation method | How to invalidate the credential and related sessions |
| Dependencies | Other credentials or systems needed to use or replace it |
| Classification | Sensitivity level and impact if exposed |
| Status | Requested, active, suspended, revoked, expired, or retired |
| Evidence | Verification source and latest inspection timestamp |

Not every credential type has every field. If a platform does not provide last-used data, state "no data available" rather than inferring the credential is unused. If an owner cannot be determined, mark it as a gap needing resolution and set a deadline to locate an owner.

### 4.2. Secret-free record example

~~~yaml
asset_id: CRED-PROD-ORDER-API-01
name: Order service partner API credential
type: api_key
principal: workload/order-service
owner: team-commerce
custodian: team-platform
consumer:
  - order-service-production
target:
  - partner-order-api
environment: production
scope:
  - orders.read
  - orders.submit
secret_location: vault://production/commerce/order-partner-api
issuer: partner-credential-portal
created_at: "2026-10-01"
expires_at: "2026-12-01"
rotation_policy: rotate_on_expiry_or_exposure
revocation_method: partner-console-and-api
classification: restricted
status: active
last_verified: "2026-11-15"
~~~

This is illustrative data. The vault path is a hypothetical reference; never enter real tokens, passwords, or private keys into records. In live environments, use asset identifiers and references resolvable only under appropriate permissions.

### 4.3. Avoiding duplicates and stale records

A credential can appear across multiple systems: vault, CI/CD, workload configs, and asset registries. Use one consistent Asset ID to link those representations. Distinguish one credential from copies distributed to multiple consumers; each copy needs control, yet should not be mistaken for a distinct credential if sharing the same value and permissions.

When a credential is replaced, retain metadata on the prior version and revocation status for investigations, without retaining the old secret value in the registry. Records in `retired` status should state the reason, timestamp, and revocation evidence.

## 5. Assessing sensitivity and risk levels

Not every credential carries the same impact. An API key limited to reading test data may pose lower risk than an artifact-signing key or cloud admin account. Evaluate based on actual permissions and the paths the credential opens.

Evaluation factors:

1. **Privilege level:** does the credential grant user, admin, deployment, signing, or privilege-granting rights?
2. **Resource scope:** does it access one object, one tenant, one project, or the whole organization?
3. **Data sensitivity:** does target data include personal, financial, trade secret, or other secret info?
4. **Lateral blast radius:** can the credential create new credentials, alter trust policies, or access other systems?
5. **Lifetime:** how long does the credential live, and can tokens be renewed?
6. **Exposure level:** does the credential reside in a vault, runtime, repository, image, log, or user device?
7. **Detectability:** do logs, alerts, and telemetry exist to recognize anomalous usage?
8. **Revocability:** can it be invalidated immediately, or does it depend on a vendor or certificate cycle?
9. **Dependencies:** do multiple services share one credential?
10. **Recoverability:** can a replacement credential be issued without major disruption?

Credentials can be grouped to define minimum controls:

| Level | Characteristics | Suggested controls |
|---|---|---|
| Low | Narrow scope, test environment, non-sensitive data | Clear owner, controlled storage, expiration |
| Medium | Access to internal services or limited business data | Vault, least privilege, rotation, audit |
| High | Production, sensitive data, write access, or multi-resource access | Tightly controlled vault, JIT or short-lived credentials, approvals, and alerts |
| Very high | Broad admin, signing, privilege granting, root, CA keys, or critical encryption keys | HSM or equivalent protection where appropriate, dual control, independent monitoring, emergency procedures, and revocation drills |

This is an indicative classification; organizations should tailor it to their threat model and internal policies. A low-privilege credential used across hundreds of workloads can produce a large aggregate impact. Conversely, a high-privilege credential constrained by time, conditions, and resource bounds may have a smaller blast radius.

## 6. Modeling relationships between credentials and assets

To understand which access paths a credential opens, model relationships instead of keeping only a flat list.

A credential graph may include:

- **Principal:** user, service account, or workload.
- **Credential:** key, token, certificate, or password.
- **Consumer:** application, pipeline, device, or job using the credential.
- **Target:** API, database, cloud resource, or vendor.
- **Permission:** allowed action.
- **Trust relationship:** trust mechanism or identity federation.
- **Owner:** accountable team.
- **Storage:** storage location and distribution mechanism.

Example:

~~~mermaid
flowchart LR
    OWNER[Commerce Team] -->|Owns| PRINCIPAL[Workload identity: order-service]
    PRINCIPAL -->|Uses| CRED[API credential]
    CRED -->|Stored in| VAULT[Secret manager]
    VAULT -->|Issued to| APP[Order service production]
    APP -->|Calls with scope orders.read| API[Partner Order API]
    API -->|Returns data| APP
    CUST[Platform Team] -->|Manages vault and rotation| VAULT
    SEC[Security Team] -->|Monitors detections| LOG[Audit log]
    VAULT -->|Logs events| LOG
    API -->|Records usage| LOG
~~~

When a credential leaks, the graph shows which consumers need updating, which targets need log inspection, which owners must engage, and which credentials or sessions need revocation. When a service account is deleted, the graph locates dependent credentials and automations to avoid operational outages.

Distinguish direct permissions from indirect permissions. For example, a deploy token might only permit writing artifacts, yet a pipeline using that token holds production deployment rights. A credential's impact must be evaluated across the entire usage chain, not just its initial scope label.

## 7. Storing and protecting credentials

Credentials must be stored where access can be controlled, encrypted, logged, and lifecycle-managed. Choose mechanisms based on credential type, sensitivity, and platform capabilities.

### 7.1. Secret managers, KMS, and HSMs

- **Secret manager / vault:** stores secrets, controls which users or workloads can read them, manages versions, and supports rotation.
- **KMS:** manages cryptographic keys and performs encryption, decryption, or signing operations per policy.
- **HSM:** protects keys in dedicated hardware, suited for high-criticality keys or strict control requirements.
- **Certificate manager / PKI:** issues, renews, revokes, and tracks certificates.
- **PAM:** controls privileged credentials, access sessions, and checkout activities.

These tools do not replace identifying owners, permissions, and consumers. A well-encrypted vault that allows every workload to read every secret still poses severe risk.

### 7.2. Storage principles

- Do not commit secrets to source code, sample config files, or repositories.
- Do not embed secrets in container images, packages, artifacts, or frontend bundles.
- Do not store secrets in docs, tickets, chats, spreadsheets, or issue trackers.
- Do not write tokens, passwords, private keys, or auth headers into logs.
- Restrict secret read permissions by workload, environment, and purpose.
- Encrypt at rest and in transit; protect encryption keys independently from data.
- Monitor reading, modification, exporting, and deletion of secrets.
- Restrict downloading or copying secrets unless needed.
- Use short-lived credentials or workload identities where supported by the platform.
- Maintain backups and recovery procedures suitable for critical keys or secrets.

Environment variables can be convenient yet risk exposure via process dumps, debug endpoints, crash reports, or observability tools. If used, restrict process access permissions, avoid exposing configs in logs, and prefer secure platform secret-injection mechanisms.

### 7.3. Distribution to consumers

Only designated consumers should receive credentials. Prefer direct injection from the secrets manager or via workload identity; avoid sending secrets manually via email or chat.

When distributing:

1. Verify consumer identity.
2. Check owner, purpose, and scope.
3. Issue separate credentials per consumer whenever possible.
4. Record reference, timestamp, and issued version.
5. Minimize retention in memory or on disk beyond what is needed.
6. Have revocation and replacement mechanisms ready.
7. Verify the credential does not appear in logs, crash dumps, or artifacts.

Do not share a single API key across development, staging, and production. Separating credentials by environment reduces blast radius and allows revoking one environment without disrupting others.

## 8. Constraining credential permissions and scope

A credential should hold only the permissions needed for the consumer's task. Scope should be specified by:

- **Resources:** tenant, project, database, bucket, endpoint, or object.
- **Actions:** read, write, delete, deploy, sign, administer.
- **Conditions:** environment, access source, device, time, or network context.
- **Lifetime:** expiration time and renewal method.
- **Consumer count:** which workloads are permitted to use it.
- **Privilege creation capability:** can the credential grant more roles, issue tokens, or alter policies?

For example, a service that only sends order status updates to a partner should not use an API key with admin rights over the entire partner account. A pipeline deploying one workload into one project should not hold owner rights over the entire cloud organization.

If a vendor supports only broadly scoped API keys, consider a proxy or broker layer to restrict endpoints and actions, separate accounts by environment, bound lifetimes, and monitor closely. Clearly document vendor limitations and mitigation plans.

## 9. Credential lifecycle

Every credential needs clear states and workflows from request through retirement. The lifecycle does not end when a secret is created or when a user leaves the organization.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Issued
    Issued --> Active
    Active --> Rotating
    Rotating --> Active
    Active --> Suspended
    Suspended --> Active
    Active --> Revoked
    Rotating --> Revoked
    Active --> Expired
    Expired --> Revoked
    Revoked --> Retired
    Retired --> [*]
~~~

### 9.1. Request and approval

A credential request must state purpose, owner, consumer, target, scope, environment, lifetime, and revocation method. Approvers validate business need and proposed permissions. High-privilege or high-impact credentials require independent approval.

### 9.2. Issuance and activation

Credentials should be generated by an authoritative system or provider using algorithms and lengths suitable for the credential type. Avoid manually creating weak keys or reusing one value across systems.

After issuance:

- Store in an approved location.
- Distribute only to the designated consumer.
- Verify permissions and connectivity with minimal operations.
- Record metadata and expiration date.
- Check initial authentication logs.
- Never store the secret value in management records.

### 9.3. Usage and review

While active, check that the credential is still needed and has the right owner, consumer, and scope. Credentials without recent usage must be investigated before deletion; they might serve recovery, scheduled tasks, or infrequently used systems. Do not draw conclusions solely from a last-used field if data sources are incomplete.

### 9.4. Rotation

Rotation replaces an existing credential with a new one to limit how long a value could be abused. Rotate on schedule, upon personnel or owner changes, vendor changes, suspected exposure, or policy requirements.

Safe rotation workflow:

1. Identify all consumers and dependencies of the credential.
2. Create a new credential with equivalent or narrower scope.
3. Store the new credential in the secrets manager.
4. Update consumers according to plan and verify connectivity.
5. Monitor authentication errors and traffic still using the old credential.
6. Revoke the old credential once consumers have transitioned.
7. Verify the old credential is no longer accepted.
8. Update the asset registry, version, and completion evidence.

Some systems support two active credentials concurrently during transition. Limit overlap windows and do not leave old credentials active indefinitely. If a platform allows only one active credential, plan cutover carefully to prevent outages.

Do not apply one identical rotation schedule to every credential type. For short-lived tokens, re-issuance mechanics matter more than manual rotation. For CA keys or root signing keys, changes can have broad impact and require dedicated controls, backups, dual control, and transition plans.

### 9.5. Expiration, revocation, and retirement

Expiration is a time-based state; revocation is a deliberate invalidation action. Do not assume an expired credential automatically terminates all previously issued sessions or tokens.

When revoking, consider:

- Disabling the credential at the issuer or target system.
- Revoking refresh tokens and sessions if applicable.
- Deleting or disabling API keys, SSH keys, client secrets, and access keys.
- Updating trust policies and linked permissions.
- Revoking or replacing certificates via appropriate PKI mechanisms.
- Rotating signing keys and handling tokens signed by old keys according to verification design.
- Updating consumers to stop retrying the old credential.
- Checking logs to detect usage after the revocation timestamp.

When retiring, record timestamp, reason, owner confirmation, revocation results, and handled dependencies. Do not delete metadata records needed for investigations and audits.

## 10. Managing tokens, sessions, and certificates

Different credential types behave and revoke differently; understand each mechanism's limitations.

### 10.1. Access tokens and refresh tokens

Access tokens are usually short-lived and carry or reference access rights. Refresh tokens can issue new access tokens and therefore typically carry higher value. Protect refresh tokens as sensitive credentials, constrain audience and scope, and use rotation or reuse detection where supported by the platform.

When token compromise is suspected, identify issuer, client, subject, audience, scope, lifetime, related sessions, and revocation mechanisms. If a system uses self-verified JWTs without online revocation checks, tokens may remain accepted until expiration. Design short lifetimes, key rotation, denylists, or introspection mechanisms matching requirements.

### 10.2. Session cookies

A session cookie carries session access rights even without re-entering a password. Set appropriate protective attributes such as `Secure`, `HttpOnly`, and `SameSite`, bound lifetimes, regenerate sessions after authentication or privilege changes, and revoke upon logout or incident detection.

Never log cookies or transmit them in URLs. Avoid keeping a fixed session identifier before and after login, as this enables session fixation.

### 10.3. Certificates and private keys

Public certificates contain identity info and a public key; the corresponding private key is a secret requiring protection. Track subject/SAN, issuer, serial, key usage, deployment locations, expiration dates, and consuming systems.

An exposed TLS private key may enable endpoint impersonation under certain conditions or traffic decryption depending on protocol and configuration. Revoke or replace the certificate, replace the private key, update all endpoints, and verify client-side certificate validation.

For CA keys, software-signing keys, or root encryption keys, apply tighter controls: store in HSMs where appropriate, separate usage rights from administrative rights, log all signing or export operations, and maintain controlled backups and recovery workflows.

## 11. Responding to credential exposure

Treat an exposed credential as an incident that could enable unauthorized access. The goal is to block usage, determine scope, replace safely, and prevent recurrence.

### 11.1. Detection indicators

- A secret scanner finds a credential in a repository or artifact.
- A credential appears in logs, tickets, chats, or crash dumps.
- Logins or API calls occur from unusual sources.
- A credential is used outside expected hours, environments, or scopes.
- Multiple failed authentications or unusual token refreshes occur.
- A key is used after being replaced.
- A vendor notifies that credentials or tenants were affected.
- An account or workload creates new credentials without a valid request.

### 11.2. Response steps

1. **Confirm credential type and owner:** identify issuer, principal, consumer, target, and privilege level via metadata, avoiding copying secret values into reports.
2. **Scope containment:** identify environments, services, and resources potentially reachable.
3. **Block usage:** disable or revoke the credential; consider locking related sessions, refresh tokens, and permissions.
4. **Preserve evidence:** retain audit logs, detection timestamp, leak location, and related requests per response procedures.
5. **Assess blast radius:** trace how the credential was used, what data was accessed, and which permissions were altered.
6. **Issue replacement credential:** generate a new credential with least-privilege scope, store and distribute securely.
7. **Update consumers:** migrate workloads to the new credential; verify functionality and authentication errors.
8. **Verify revocation:** confirm the old credential and related sessions are no longer accepted.
9. **Remediate root cause:** remove the secret from the leak source; fix pipelines or access controls that enabled the incident.
10. **Review and report:** update the asset registry and document decisions, impact, and preventive measures.

Do not test an exposed credential to "see if it still works." Check via management APIs, issuer status, or approved procedures. Do not erase traces before preserving evidence. If a secret was committed to Git, deleting it from the current revision is not enough because values may remain in history, forks, caches, or clones; revoke the credential and handle history per appropriate procedures.

### 11.3. Post-incident inspection scope

Check not only direct target resources but also indirect permissions: whether the credential could create new keys, edit policies, read other secrets, deploy workloads, or access other tenants. Determine whether logs were altered and whether the credential was shared with other systems.

## 12. Credentials in CI/CD and the supply chain

CI/CD typically needs permissions to read repositories, fetch dependencies, push artifacts, and deploy. Using one long-lived, broadly scoped token across all pipelines means one compromised project or runner can affect many systems.

Secure design requires:

- Separating credentials by repository, project, environment, and task.
- Preferring OIDC or workload identity to exchange pipeline identity for short-lived tokens.
- Constraining tokens by audience, subject, branch, environment, and workflow where supported.
- Never granting production deployment rights to pipelines running from untrusted branches or sources.
- Separating permissions to edit workflows, approve releases, and deploy.
- Using isolated runners with restricted filesystem and network access.
- Never printing secrets into outputs, debug logs, or artifacts.
- Rotating and revoking tokens if a runner or repository is compromised.
- Monitoring token issuance, secret changes, and deployment privilege usage.

For external forks or pull requests, never expose production secrets to jobs that can execute untrusted code. Separate code verification steps from privileged deployment steps while verifying artifact provenance and integrity.

## 13. Vendor and integration credentials

Integration credentials are often generated in a vendor portal and stored on the organization's side. Both ends must be managed: where issued and where consumed.

For each integration, record:

- Vendor, tenant, and associated contract.
- Internal owner and vendor technical contact.
- Client ID or public identifiers needed for management.
- Secret or token reference in the vault.
- OAuth scopes, API permissions, webhooks, and IP allowlists if any.
- Data sent or received.
- Lifetime, rotation cadence, and revocation procedure.
- Notification process when credentials leak or vendor personnel change.
- How to verify old credentials are disabled on the vendor side.

Avoid sharing one credential across multiple integrations or tenants where separation is possible. Upon terminating a service, revoke OAuth grants, API keys, webhook secrets, user accounts, and all linked permissions; verify residual data and tokens per offboarding procedures.

## 14. Monitoring and periodic review

Credential management must be continuous as permissions, owners, workloads, and vendors change. Combine automated checks with reviews by accountable owners.

Events to monitor:

- New credentials created or granted additional scopes.
- Secrets read from unusual locations or principals.
- Credentials lacking an owner or expiration date.
- Long-lived keys with no recent usage.
- Credentials used from unexpected environments.
- A principal using credentials off-hours or from unusual devices.
- Secrets copied into repositories, images, logs, or artifacts.
- Failed rotations or old credentials remaining active.
- Application or vendor permission changes.
- Credentials used after personnel or workloads have been deactivated.

Management metrics:

| Metric | Meaning |
|---|---|
| Percentage of credentials with an owner | Measures accountability completeness |
| Percentage of credentials with scope and expiry | Measures metadata quality and permission control |
| Number of standing privileged credentials | Identifies high-risk surface |
| Number of overdue or unknown-status credentials | Detects governance debt |
| Time from leak detection to revocation | Measures response capability |
| Rotation success rate | Measures replacement process reliability |
| Number of secrets found in repos or artifacts | Measures leakage prevention effectiveness |
| Number of credentials lacking clear consumers | Detects orphaned assets |
| Percentage of credentials with usage logs | Measures investigative readiness |

Metrics must be interpreted in context. A credential without last-used data is not necessarily redundant; a high rotation rate does not mean permissions have been narrowed. The goal is reducing unnecessary credentials, constraining privileges, and improving detection and revocation.

## 15. Example: managing production deployment credentials

A team operates an order service. The pipeline needs to deploy containers to production. Previously, the team stored a long-lived cloud access key in a CI/CD secret shared across multiple repositories.

Risks of the legacy design:

- Multiple pipelines could read the same key.
- It was hard to tell which pipeline used the key.
- The key held deployment permissions across many resources.
- If a repository or runner were compromised, an actor could extract the key.
- Rotation required updating many consumers and risked outages.
- Deleting the secret from the CI/CD UI did not prove the key was disabled.

Improved design:

1. Each pipeline has its own workload identity.
2. The pipeline authenticates to the IdP via OIDC conditioned on repository, branch, and environment.
3. IAM grants deployment rights only to the designated workload and project.
4. Tokens are short-lived with a restricted audience.
5. Production deployments require independent approval.
6. Audit logs record principal, workflow, resource, and action.
7. The Platform team manages policies and issuance; the application team owns the consumer.
8. Revocation workflows can disable the trust relationship or role if a pipeline is compromised.

Diagram:

~~~mermaid
flowchart LR
    DEV[Developer] --> REPO[Repository]
    REPO -->|Approved workflow| CI[Isolated CI runner]
    CI -->|OIDC assertion| IDP[Identity provider]
    IDP -->|Short-lived token| IAM[Cloud IAM]
    IAM -->|Narrow deploy rights| DEPLOY[Deployment service]
    DEPLOY --> APP[Production workload]
    CI -->|Workflow log| LOG[Audit platform]
    IAM -->|Credential issuance log| LOG
    DEPLOY -->|Deployment event| LOG
    OWNER[Platform team] -->|Manages trust policy| IAM
    TEAM[Application team] -->|Owns workload| APP
~~~

In this model, OIDC assertions and short-lived tokens remain credentials requiring protection. Do not write tokens to logs or artifacts. If a runner is compromised, the team must revoke sessions or trust policies, inspect deployment events, identify released artifacts, and verify production workloads.

## 16. Credential asset management checklist

- [ ] Credentials for users, workloads, infrastructure, CI/CD, and vendors are inventoried.
- [ ] Each credential has a clear Asset ID and type.
- [ ] Owner, custodian, consumer, and target are assigned.
- [ ] Scope, permissions, environment, and sensitivity level are recorded.
- [ ] Secret values do not appear in the registry or ordinary documents.
- [ ] Secrets are stored in approved systems with access controls.
- [ ] Credentials are distributed only to necessary consumers.
- [ ] Short-lived credentials or workload identities are preferred where appropriate.
- [ ] Expiration dates, rotation policies, and revocation methods exist.
- [ ] Shared credentials or credentials with unknown owners are addressed.
- [ ] Related tokens, sessions, and credentials are considered during revocation.
- [ ] Logs capture issuance, reads, changes, usage, and revocation.
- [ ] Alerts exist for anomalous usage and secret exposure.
- [ ] CI/CD and external integrations use scope-separated credentials.
- [ ] Response and post-exposure inspection workflows are in place.
- [ ] The registry updates whenever owner, consumer, scope, or status changes.

## 17. Common mistakes

**Inventorying only the secrets manager.** Credentials can reside in CI/CD, repositories, images, servers, browsers, SaaS, or devices. Combine multiple discovery sources.

**Storing secret values in the CMDB or inventory tables.** The asset registry should reference where secrets live, not become a second secret store.

**Failing to identify an owner.** When a credential leaks or needs rotation, nobody knows who decides or who updates consumers. Attach owner and custodian at issuance.

**Using one credential across multiple services.** Sharing expands blast radius and complicates revocation. Separate credentials by consumer and environment.

**Granting broad scopes to avoid operational errors.** Overly broad permissions increase impact if leaked. Grant only the needed resources and actions.

**Assuming short-lived tokens need no monitoring.** Tokens can still be abused while valid and may mint new tokens if refresh rights are too broad.

**Deleting a secret from a repository without revoking it.** Git history, forks, caches, and clones can still retain old values. Revoke first, then handle copies and history per procedure.

**Rotating without knowing consumers.** An overlooked consumer may keep using the old credential or break when the key is revoked. Maintain dependency relationships before replacement.

**Treating expiration as complete revocation.** Already issued sessions or tokens may remain valid. Check revocation mechanisms at both the issuer and target systems.

**Neglecting vendor credentials.** API keys or OAuth grants may persist after a contract ends. Include revocation in offboarding workflows.

**Failing to inspect signing keys and certificates.** Signing keys, CA keys, and private keys can have widespread impact. Manage them separately according to criticality and recoverability.

## 18. Expected outputs

A high-quality credential asset management process should produce:

1. **Credential catalog:** Asset ID, type, status, environment, and verification source.
2. **Relationship map:** principal, credential, consumer, target, permission, and dependencies.
3. **Ownership matrix:** owner, custodian, approver, and security contact.
4. **Risk assessment:** privilege level, scope, lifetime, sensitivity, and revocability.
5. **Storage and distribution policy:** secrets manager, KMS/HSM, workload identity, and read permissions.
6. **Lifecycle workflow:** request, approval, issuance, usage, rotation, revocation, and retirement.
7. **Response plan:** detection, containment, evidence preservation, replacement, and verification.
8. **Monitoring plan:** logs, alerts, metrics, and review schedule.
9. **Exception list:** legacy, shared, unowned, or currently non-rotatable credentials, with accountable owners and remediation deadlines.

These outputs must stay updated alongside system changes. Whenever a new workload is created, a vendor is integrated, or a pipeline receives deployment permissions, related credentials must be registered before entering use. When personnel, consumers, or permissions change, owners must re-verify scope and status.

Managing credential assets means managing both the authentication value and the ability to use it. When the organization knows who owns a credential, where it is stored, what permissions it grants, which workloads consume it, and how to revoke it, teams can eliminate unnecessary credentials, limit blast radius, and handle leaks faster.
