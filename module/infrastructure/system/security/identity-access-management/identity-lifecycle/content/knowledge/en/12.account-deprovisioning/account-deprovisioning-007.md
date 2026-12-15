# Revoking API Credentials in Account Deprovisioning

A departed employee may be unable to log in via Single Sign-On (SSO) yet still call corporate APIs using a **personal access token (PAT)** created earlier. An automated task may also continue using a departed person's **API key** if that secret was copied into environment variables or a CI/CD system. Therefore, **locking the login account is not enough to declare that all API access paths have ended**.

In **Identity and Access Management (IAM)**, *revoking API credentials* is the process of invalidating credentials used for API access, verifying that target systems actually reject invalidated credentials, and preventing them from being reused. This lesson belongs to the **Account deprovisioning** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, connecting the **Joiner–Mover–Leaver (JML)** workflow with identity verification, account and permission management, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, and auditing to reduce residual access.

After this lesson, learners will be able to:

- Recognize types of API credentials and distinguish **revocation**, **disablement**, **secret rotation**, **expiration**, and **permission revocation**.
- Identify the exact subject, account, application, and workloads using a credential before deprovisioning.
- Design JML-aligned revocation flows handling personal PATs and service account credentials while preserving valid services.
- Explain revocation limitations for OAuth access tokens, self-contained JWTs, API keys, cached credentials, and integrations outside IdP/SCIM.
- Verify outcomes at target APIs, investigate cases where credentials remain active, and store audit evidence securely.

## 1. What Is an API Credential?

An **API credential** is proof presented by a system or caller to authenticate to an API. A credential can represent a **user**, **application**, **service account**, **service principal**, or **workload**. It may be transmitted as a secret value, a bearer access token, or a cryptographic mechanism such as a client certificate.

An API credential **does not automatically equal access permissions**: after authenticating identity, the server may still evaluate **scopes, roles, policies, attributes, and resources** to decide what is permitted. Nonetheless, in many designs, credentials carry or reference granted permissions, making leaving a credential active after its subject loses authority a significant risk.

### Common Credential Types

| Type | Usage | Key Points When Revoking |
| --- | --- | --- |
| **API key** | Key string for an app/project/account used to call APIs. | Providers may allow deleting, disabling, or rotating keys; verify whether the key is still accepted by the target system. |
| **Personal Access Token (PAT)** | User-created token to call APIs, Git, CLI, or automation tools. | May sit outside SSO sessions; must be inventoried by owner, scope, expiration, and usage locations. |
| **OAuth 2.0 access token** | Token for resource servers to authorize resource access during validity. | Immediate invalidation depends on token model and how resource servers verify. |
| **OAuth 2.0 refresh token** | Credential used to request new access tokens per granted authorization. | Revoke to block obtaining new tokens; already-issued access tokens may stay valid for some time. |
| **OAuth client secret** | Secret used by a confidential client to authenticate to an authorization server. | Rotate/revoke secret and evaluate issued grants and tokens; changing client secret does not automatically revoke all old access tokens. |
| **Cloud access keys** | Long-lived access key/secret or credentials of a cloud identity. | Disable or delete individual keys, review temporary sessions/credentials and related IAM permissions. |
| **mTLS certificates / signing keys** | Client authentication or cryptographic proof of key ownership. | Revoke/replace certificate or trust mapping, update target API verification; CRL/OCSP works only if the system actually checks it. |
| **Short-lived workload credentials** | Platform-issued tokens tied to workload identity, usually short-lived. | Revoke trust relationship / new token issuance rights and consider live tokens until expiration. |

SSO tokens, browser session cookies, SSH keys, and passwords **can create related access paths**, though not all are the same category of API credential. Deprovisioning inventories must cover the actual access paths the organization uses.

## 2. Distinguishing Easily Conflated Actions

| Action | Meaning | What Has Not Necessarily Happened |
| --- | --- | --- |
| **Revoke credential** | Make a credential or grant invalid per the issuing/verifying system's mechanism. | Does not guarantee every copy of a self-contained token is rejected immediately if resource servers check only signature and expiration. |
| **Disable account/principal** | Lock identity or account in IdP, cloud, or application. | May not disable independently issued PATs, API keys, or local sessions. |
| **Rotate credential** | Issue new credential, swap at consumers, and disable old credential on schedule. | Forgetting to destroy the old credential allows both credentials to work concurrently. |
| **Expire** | Credential becomes invalid automatically after its specified expiration time. | Waiting for expiration does not necessarily satisfy immediate Leaver locking requirements. |
| **Revoke entitlement** | Revoke roles, groups, scopes, policies, or permissions on target systems. | A credential may still authenticate successfully yet be denied specific permissions, or work on another system. |
| **Delete secret from vault/config** | Remove copy of secret where the app stores it. | Key/token at the provider may remain valid if not revoked at the source. |
| **Delete account** | Remove account and resources per provider behavior. | Can destroy audit records and business data; should not be assumed the best solution by default. |

**Rule:** revoking an access path is achieved when the **relevant credential can no longer provide unintended access at the target system**, backed by appropriate evidence of state and technical limitations. A ticket saying "revoke command sent" confirms only one step of the workflow.

## 3. Why Are API Credentials Easily Missed on Leaver?

API credentials are often created at various times and stored in many places:

- Employees use PATs to run scripts integrating CRM with spreadsheets.
- Developers create tokens for Git, issue trackers, and deployment tools.
- CI/CD jobs use API keys in environment variables or secret stores.
- Applications use OAuth grants or service principals to call third-party APIs.
- Operators create secondary keys during incident troubleshooting without registering them in the IAM catalog.
- API keys get copied into legacy apps, config files, backups, or technical notebooks.

**You cannot rely entirely on an IdP account table to find these credentials.** Some credentials are issued and verified directly by SaaS applications, cloud platforms, or API servers; those systems may have independent lifecycles and do not automatically sync every key/token via SCIM.

### Three Distinct Residual Forms

1. **Departed person's credential still valid:** personal PAT still accepted by API despite locked SSO account.
2. **Shared credential known to departed person:** key not tied directly to the Leaver, yet at risk of continued use by them; requires key replacement or trust adjustment.
3. **Service credential without valid owner:** a service principal continues performing legitimate functions, yet no one is accountable for reviewing permissions, storing secrets, and handling incidents.

These three cases require different handling. Deleting every service account a departed employee ever created can disrupt systems; keeping every key untouched out of fear of disruption leaves uncontrolled access behind.

## 4. Preparing a Credential Inventory and Ownership Links

Deprovisioning is reliable only when you know **which subject** a credential belongs to, **which system** issued it, **which workloads** still use it, and **what permissions** it holds.

### Required Fields in the Inventory

| Attribute | Meaning | Security Note |
| --- | --- | --- |
| `credentialId` / key ID | Reference identifier pointing to the credential. | Never store raw secrets in the inventory table. |
| `credentialType` | API key, PAT, refresh token, certificate, cloud access key... | Dictates the corresponding revocation method. |
| `issuer` / provider | System issuing or managing the credential. | Determines the API/console used to check status. |
| `subjectId` / principal ID | Human or machine identity represented by the credential. | Use stable, namespaced IDs; avoid linking purely by email. |
| `ownerSubjectId` / `ownerTeamId` | Person/team responsible for managing the credential. | May differ from the technical principal using the credential. |
| `applicationId`, `workloadId` | Application, pipeline, job, or service using it. | Supports impact assessment during rotate/revoke. |
| `environment`, `resource` | Target environment and API. | Distinguishes production from testing. |
| `scope`, `role`, or policy | Currently granted permission scope. | Read from authoritative source, do not guess from key name. |
| `issuedAt`, `expiresAt`, `lastUsedAt` | Lifecycle milestones and usage data. | `lastUsedAt` can lag or be incomplete; do not rely on it as sole evidence. |
| `status`, `lastVerifiedAt` | Provider status and latest verification time. | Distinguish `ACTIVE`, `REVOKE_REQUESTED`, `REVOKED_VERIFIED`. |
| `secretLocationRef` | Reference to secret store / registered config location. | Store only a protected reference path, never the key value. |
| `retentionClass`, `auditRef` | Metadata retention rules and evidence chain. | Do not retain revoked secrets merely for audit convenience. |

Example inventory record **containing no secret values**:

~~~json
{
  "credentialId": "pat-7841",
  "credentialType": "PERSONAL_ACCESS_TOKEN",
  "issuer": "source-control-platform",
  "subjectId": "person-1042",
  "ownerSubjectId": "person-1042",
  "applicationId": "release-automation",
  "environment": "production",
  "scopes": ["repository-read", "pipeline-trigger"],
  "issuedAt": "2026-08-15T08:30:00Z",
  "expiresAt": "2027-02-15T08:30:00Z",
  "status": "ACTIVE",
  "secretLocationRef": "vault-ref:team/release/pat",
  "auditRef": "IAM-CRED-502"
}
~~~

**Never put API keys, private keys, bearer tokens, or refresh tokens into logs, tickets, CSV files, or real illustrative examples.** When comparing credentials is necessary, prefer provider-assigned IDs or derived non-authenticating identifiers per approved security design.

### Inventory Data Sources

Inventories typically aggregate from **IdP/IGA**, SaaS API-key tables, cloud IAM management tools, **secrets managers**, CI/CD systems, API gateways, PAM tools, and application owners. If a provider cannot be inventoried, explicitly record the **coverage gap** and accountable handler; never conclude "no credentials exist" when the source cannot be inspected.

## 5. API Credential Revocation Flow in Account Deprovisioning

~~~mermaid
flowchart TD
    A["Authoritative Source<br/>HRIS / Contract / Workload Owner"] --> B["IAM/IGA ingests JML event"]
    B --> C["Verify subject and inventory<br/>credentials + permissions + targets"]
    C --> D{"Credential tied to<br/>human or service?"}
    D -->|Human| E["Revoke personal credentials<br/>and restrict access immediately per policy"]
    D -->|Service| F["Identify new owner<br/>assess secret replacement / trust shift"]
    F --> G["Deploy approved<br/>replacement credential"]
    G --> H["Revoke old credential"]
    E --> I["Verify at provider and<br/>API/resource server"]
    H --> I
    I --> J{"Verified<br/>no access remains?"}
    J -->|No| K["Alert / retry / mitigating controls<br/>exception with owner and deadline"]
    K --> I
    J -->|Yes| L["Save audit evidence<br/>reconcile and close task"]
~~~

### Step 1. Identify Event, Exact Identity, and Effective Time

For Leaver, the authoritative source may be **HRIS** for Employees or contract/sponsor systems for Contractors. The event needs subject/engagement ID, effective timestamp, change type, and priority level (e.g., urgent termination).

For Mover, changes in role, department, or responsibilities may render a credential unauthorized even while the subject remains employed. Do not wait until Leaver to review overly broad keys or personal credentials running workloads.

### Step 2. Locate All Credentials and Dependent Access Paths

Look up by stable user ID, principal ID, service account, application, and owner. Classify:

- Personal credentials requiring revocation.
- Shared credentials / ones known by the departed person requiring replacement or revocation per risk.
- Valid workload credentials needing a new owner and safe transition plan.
- Credentials with unknown owner or unknown application requiring isolation and evaluation before continuing to allow them.

Clarify impact on production jobs and downstream integrations; one credential may be used by multiple systems due to ad-hoc copying outside process.

### Step 3. Block Ability to Generate Ongoing Access

Depending on credential type, prioritize **disabling/revoking at the issuer**, revoking grants, locking principals, or updating trust/policy at resource servers. For credentials tied to a departing individual, policy typically requires terminating access capability at the Leaver effective time. If an old token can remain alive until expiration, evaluate corresponding mitigations: denylists, introspection, disabling the account at the resource server, changing policies, or shortening token lifetimes where supported.

### Step 4. Migrate Valid Workloads to Safe Credentials

For automated tasks that must keep running, migrate to a dedicated **workload identity** or service principal owned by an accountable team, with least-privilege scopes and short-lived credentials. If secret rotation is necessary, deploy the new key at consumers, verify functionality, and then revoke the old key.

**Do not extend a personal PAT past the Leaver date merely because a job uses it.** Establish a plan to migrate the workload to an authorized principal; if unable to finish within the required window, apply the approved exception process and mitigating controls rather than skipping revocation.

### Step 5. Verify at Issuing System and Target APIs

Check key/token status at the provider, revocation API output, grant status, and actual outcomes on in-scope APIs. For sensitive systems, confirm calls from the revoked credential are no longer **accepted**; monitor usage attempts of old keys and authorization errors.

A `200 OK` response from a revoke operation or `active=false` on an account is not always sufficient to conclude all resource servers and caches have stopped accepting the credential. Rely on the **specific verification mechanisms** of the target system.

### Step 6. Record Evidence, Manage Errors, and Reconcile

Each credential's outcome needs its own status: discovered, revocation requested, sent to provider, response received, verified invalid, or active exception. Tie every step to the JML event and log appropriately without recording secret values.

## 6. Revoking by API Credential Type

### 6.1. API Keys and Personal Access Tokens (PATs)

API keys/PATs may be issued directly inside SaaS or cloud applications. To revoke them, action is usually needed at **the specific provider owning the key**, not merely changing passwords or locking SSO.

Process:

1. List keys/PATs by owner/principal and application scope.
2. Verify key ID, permissions, environment, expiration, and usage locations.
3. Disable or revoke/delete the key via the provider's admin API/console per rules.
4. Check in the admin list that the key is invalidated, and verify target APIs or denial logs as appropriate.
5. Remove the key from secrets managers, pipelines, environment variables, and copies **after handling authority at the source**; assess backups/copy lifecycles.
6. If shared across multiple workloads, migrate each workload to its own credential before destroying it under an approved plan.

**Deleting a key string from configuration** deletes only one copy; it does not prove the provider disabled it. Conversely, **revoking a key at the provider** can cause errors in consuming apps; assess impact and monitor services in the execution plan.

### 6.2. OAuth 2.0 Refresh Tokens

Refresh tokens typically allow obtaining new access tokens without requiring the user to re-enter credentials. A departed employee with a valid refresh token can keep obtaining access tokens depending on authorization server behavior.

Appropriate steps:

- Revoke the refresh token or corresponding grant/session using provider-supported mechanisms; where needed, revoke all grants associated with the user/client.
- Verify through controlled checks whether new access tokens can be issued using the old grant; do not broadcast refresh tokens just to "test."
- Evaluate access tokens issued prior to refresh-token revocation, as they **may remain valid until expiration** or until resource servers receive the revocation signal.
- If the server uses *refresh token rotation*, handle the token family per provider mechanism rather than invalidating just one known copy.

RFC 7009 defines an OAuth 2.0 **token revocation endpoint**, yet which token types a provider supports, cascading effects on related tokens, and how quickly resource servers notice depend on implementation. Never assume "revoking refresh token" immediately invalidates all live access tokens.

### 6.3. OAuth 2.0 Access Tokens and JWTs

This case requires distinguishing architectures:

| How the Resource Server Verifies | Ability to Invalidate Access Token Before Expiration |
| --- | --- |
| **Opaque/reference token** checking state at authorization server or introspection endpoint. | Can stop permitting early if the checking source updates status and caches are handled properly. |
| **Self-contained JWT**, resource server checks only signature, `aud`, `iss`, `exp`, and scope. | May continue being accepted until `exp` if there is no revocation/denylist/updated-policy mechanism. |
| **JWT with denylist/token version or live permission lookup** at API. | Can block early if revocation data propagates to all relevant resource servers. |
| **Key/certificate-bound token** (sender-constrained). | Must check both token status and corresponding key/certificate or trust relationship per implementation. |

Design measures can include short-lived access tokens, revoking refresh tokens, checking current permissions at APIs, introspection, synchronized denylists, or bumping principal version/policy. There is no universal "JWT revoke command" effective across all systems.

When assessing an incident, clearly state the **window during which a token can still function** and implemented controls; do not claim immediate blocking if resource servers check only `exp`.

### 6.4. OAuth Client Secrets, Certificates, and Service Principals

A **client secret** or certificate usually authenticates an application, distinct from the access token the app uses to call APIs. When the custodian leaves or a secret is exposed:

1. Identify client/service principal, owner, workload, environment, and related tokens/grants.
2. Establish a replacement credential per policy, update consumers, and verify operation if the service must continue.
3. Disable the old secret/certificate at the provider; review whether client permissions and grants remain valid.
4. Assess already-issued tokens, session persistence, trust relationships, and access paths from old workloads.
5. Record transition timestamps and per-target status evidence; clean up old secrets remaining in configs, backups, or runners.

**Rotating a client secret does not necessarily revoke previously issued access tokens.** Evaluate both client authentication credentials and tokens used at resource servers.

### 6.5. Cloud Credentials and Workload Identity

Many cloud platforms allow issuing long-lived access keys, short-lived session tokens, or credentials from workload identity federation. Revocation must distinguish:

- **Long-lived keys**: disable/delete keys per provider features; remove from machines and secret stores.
- **Temporary sessions**: evaluate lifetime and provider-supported mechanisms to deny issued sessions/tokens.
- **Principal permissions**: update roles, policies, trust relationships, and assume/impersonate permissions.
- **Workload identity federation**: block issuing new credentials from untrusted sources while evaluating still-valid tokens.

For workloads, prefer short-lived credentials or machine identities tightly bound to runtime environments where supported; this reduces the risk of a years-old API key with an unknown owner.

## 7. API Credentials in Joiner–Mover–Leaver

Revocation stands out during Leaver, yet credential governance must start when a subject is first granted access.

| Phase | How to Handle API Credentials | Control Point |
| --- | --- | --- |
| **Joiner** | Issue credentials only after verification, with clear owner, scope, expiration, and purpose. | Avoid creating personal PATs as permanent credentials for production systems. |
| **Mover** | Review scopes, permissions, dependent apps, manager/owner, and credentials tied to old role. | Revoke/rotate no-longer-appropriate credentials rather than merely adding new rights. |
| **Leaver** | Revoke personal credentials; handle shared keys the Leaver knew; transfer service account owner and valid secrets. | Verify at provider and target APIs; uncover residual access outside SSO. |
| **Rehire** | Re-verify real person and new relationship; issue fresh credentials per policy. | Do not auto-restore PATs, keys, or grants from an ended employment period. |
| **Workload decommission** | Destroy trusts, tokens, keys, certificates, and permissions of retired services. | Check target apps and secret copies before closing. |

### Mover Events Can Require Revocation Even When the User Logs In Normally

For example, an engineer transfers off the production operations team while remaining an Employee. The IdP account can remain intact, whereas production-admin cloud API keys, deploy PATs, and observability access tokens need revocation or restriction. **`Employee = ACTIVE` status does not guarantee all old credentials remain permitted.**

### Revocation Timing and Consistency

For future-dated effective events, the workflow must schedule and **recheck current source data when due**. For urgent terminations, prioritize immediately restricting access paths per policy. Revocation tasks must tolerate duplicate events, late arrivals, partial failures, and unknown states. Prevent stale events from automatically restoring credentials after revocation.

## 8. How Do IdP, SSO, SCIM, and RBAC/ABAC Relate?

### IdP and SSO

The **IdP** manages authentication and can issue OAuth/OIDC tokens for applications. **SSO** centralizes login, yet many API credentials are managed **outside** the IdP (SaaS PATs, cloud keys, API gateway credentials). Locking SSO can stop issuing new tokens via certain flows, yet does not prove tokens, keys, and sessions already issued across all systems are invalidated.

### SCIM

**SCIM** primarily standardizes User and Group resource management. Setting `active=false` on a SCIM User may disable the application account as implemented by the provider, **but SCIM is not a universal protocol for listing or revoking every API key, OAuth grant, refresh token, certificate, or service principal**. Those objects typically require dedicated admin APIs, cloud integrations, secrets tools, or specialized procedures.

When designing offboarding, maintain a matrix of **application × credential type × revocation method × verification result** to know precisely which systems require more than SCIM operations.

### RBAC/ABAC and Least Privilege

**RBAC** decides permissions from roles, while **ABAC** can evaluate user attributes, resources, and context. Revoking roles/permissions can leave a credential able to authenticate yet unable to invoke sensitive APIs; that is a helpful layer of defense. However, if the credential is still accepted at another API or a policy/cache has not updated, risk remains.

Combine:

- Revoking credentials no longer needed.
- Revoking related groups, scopes, roles, or trusts.
- Applying least privilege to new credentials.
- Binding to workload, environment, and expiration whenever possible.
- Reviewing privileged rights and separation of duties for exception approvers.

## 9. Keeping Services Running Without Retaining a Leaver's Credentials

A common architectural flaw is using employee-issued PATs to run long-lived automation. When that person leaves, operations may want to delay revocation so systems "don't break."

**Scenario:** Minh's PAT triggers the production deployment pipeline. Minh resigns at 17:00, and the pipeline is scheduled for 18:00.

Appropriate approach:

1. Identify the pipeline, permissions/scopes, business owner, and environment using the PAT.
2. Create a dedicated workload identity / service principal owned by an accountable team with least privilege for deployment.
3. Store the new credential in a secrets manager or use workload identity federation / short-lived credentials where supported.
4. Test the pipeline in a controlled scope; update deployment/configuration, ensuring no references remain to Minh's PAT.
5. Revoke Minh's personal PAT at the provider **within the deadline required by Leaver policy**; verify access is gone.
6. Record new owner, change logs, job outcomes, and any unresolved exceptions.

If migration cannot finish before the revocation deadline, prioritize access controls and risk-based incident/exception procedures. **Never use service reliance on a personal key as a default excuse to keep that key active after the owner loses authority.**

### Choosing a Credential Replacement Strategy

| Strategy | When Appropriate | Safety Conditions |
| --- | --- | --- |
| **Immediate revoke** | Departed person's PAT, exposed key, invalid principal. | Impact known and service recoverable via permitted path; prioritize per policy. |
| **Create → migrate → revoke** | Valid workload must continue using a long-lived credential. | Short approved overlap, new secret distributed securely, old key destroyed on schedule. |
| **Migrate to workload identity / short-lived tokens** | Platform supports machine identities and session-issued credentials. | Trust tightly scoped to workload/environment, clear owner, appropriate token lifetime and scope. |
| **Revoke grant/rights and keep audit record** | Need to halt token issuance while retaining activity evidence. | Do not store raw secrets; reconcile live tokens and log retention. |

Do not create a new shared key and send it over email or tickets; that merely shifts risk to another secret.

## 10. Event Processing and State Flow

An illustrative Leaver message:

~~~json
{
  "eventId": "hr-evt-20261130-142",
  "eventType": "ENGAGEMENT_TERMINATED",
  "sourceSystem": "HRIS",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "recordVersion": 17,
  "reasonCode": "EMPLOYMENT_ENDED"
}
~~~

An orchestrator may process at pseudocode level:

~~~text
onTrustedLifecycleEvent(event):
    verifySourceAndSchema(event)
    if alreadyProcessed(event.eventId):
        return
    if eventIsStale(event):
        recordIgnoredEvent(event)
        return

    subject = resolveSubjectAndEngagement(event)
    credentials = listCredentialsAcrossRegisteredProviders(subject)
    for credential in credentials:
        classifyOwnershipAndRisk(credential)
        if credential.belongsToTerminatedPerson:
            enqueueRevocation(credential, event)
        else if credential.isSharedOrWorkloadDependency:
            enqueueOwnerTransferAndCredentialReplacement(credential, event)
        else:
            openReviewCase(credential, event)

onRevocationJob(job):
    current = reloadCredentialAndLifecycleState(job.credentialId)
    if current.isAlreadyRevoked:
        verifyAndRecord(job, current)
        return
    if not current.revocationStillAuthorized:
        holdAndEscalate(job)
        return

    result = callProviderRevocation(current.credentialId)
    recordProviderResponse(job, result)
    verifyIssuerAndEffectiveApiState(job)
    if verificationFailedOrUnknown(job):
        openTrackedException(job)
    else:
        markRevokedVerified(job)
~~~

**Pseudocode represents only the workflow**, not a specific API implementation. In practice, you need source message authentication, deduplication, worker least privilege, retries with backoff, rate-limit handling, secret protection, version control, and provider-specific verification methods.

### 10.1. Per-Credential States

| Suggested State | Meaning | What to Do Next? |
| --- | --- | --- |
| `DISCOVERED` | Credential discovered. | Link owner/principal, classify, and assess risk. |
| `REVOCATION_REQUIRED` | Basis for revocation exists. | Identify issuer and permitted revocation method. |
| `REQUESTED` | Task created or approved. | Dispatch to provider. |
| `SENT` | Revocation request sent. | Wait/check outcome at provider. |
| `ACKNOWLEDGED` | Provider responded per protocol. | Evaluate response semantics; may need extra check at target API. |
| `REVOKED_VERIFIED` | Verified credential can no longer gain unauthorized access within recorded scope and assumptions. | Save evidence, close task. |
| `FAILED` / `UNKNOWN` | Error or lacking reliable confirmation. | Retry/alert, apply extra restrictions, open owner-assigned exception. |
| `EXCEPTION_APPROVED` | Valid exception with clear reason/deadline limits. | Monitor continuously and close when exception conditions end. |

Transitioning from `SENT` to `REVOKED_VERIFIED` **is not an automatic state change based purely on HTTP success**. Understand what a response actually proves for each provider.

### 10.2. Handling Errors and Competing Events

- **Idempotency:** the same Leaver event must not cause duplicate key creation, re-issuance, or corrupt revoked state.
- **Stale events:** late-arriving old Mover/Joiner events must not reactivate a Leaver's credentials.
- **Partial failure:** one SaaS succeeds while a cloud API key stays active; maintain per-item state.
- **Rate limit/timeout:** timeout does not prove the command failed; inspect provider state before retrying.
- **Rehire:** a rehired person is a new verified relationship; issue new credentials per policy rather than restoring revoked tokens/PATs.
- **Emergency revoke:** signs of exposed keys or unauthorized access invoke incident-response priority instead of waiting for normal deprovisioning cycles.

## 11. Verifying Revocation: What Evidence Suffices?

Marking "revoked" must rely on **multiple types of evidence tailored to the provider**:

| Evidence | What Can Be Confirmed | Limitations |
| --- | --- | --- |
| **Admin API/console** | Key/token/grant disabled/revoked per issuing system. | Does not automatically prove resource servers are no longer using old caches. |
| **Resource server rejects credential** | A controlled request is denied by the target API. | Tests only a specific path, timestamp, and scope; does not represent all APIs. |
| **App / API gateway logs** | Calls using the credential stopped being accepted or show denials. | Absence of logs does not guarantee no access; logs may lag. |
| **Permission/principal reconciliation** | Scopes, roles, trusts, and account status match expected state. | Other credentials on the same principal may still access; inventory required. |
| **Workload credential switch verification** | Service switched to new principal/key and old key is revoked. | Must inspect secondary jobs, old hosts, and fallback configurations. |
| **Token validity bounds** | Maximum duration token can still be accepted by design. | Relies on assumptions about clocks, caches, verifiers, token TTL, and actual policy. |

**Do not copy raw credentials into tickets or test sending them to uncontrolled endpoints.** Negative testing, if needed, must be performed by authorized security workflows in appropriate environments/channels without exposing secrets. Often verification can use key IDs, issuer status, policies, and target API logs without handling the secret value.

### Assessing the Residual Access Window

We can distinguish:

- **Effective termination time:** when the authoritative source confirmed the subject lost rights.
- **Revocation requested at:** when IAM sent the request.
- **Issuer disabled at:** when the issuer recorded the credential/grant as invalid.
- **Target enforcement verified at:** when the target API was confirmed to reject access or permissions ended per described mechanism.
- **Potential residual access window:** period during which the credential might still be accepted due to caching, already-issued tokens, or un-updated target systems.

If the entire residual access window cannot be measured, **explicitly state observation limits** rather than reporting "0 seconds" or "all access removed."

## 12. Traceability and Auditing Without Exposing Credentials

For a revocation task, minimum information should include:

| Field | Example or Meaning |
| --- | --- |
| `eventId`, `traceId`, `requestId` | Links JML event and all operations at providers. |
| `subjectId`, `engagementId` | Affected person / work relationship. |
| `credentialId`, `credentialType`, `issuer` | Which credential, what type, issued by which system. |
| `ownerId`, `applicationId` | Accountable person/team and consuming application. |
| `action`, `reasonCode` | Revoked due to Leaver, Mover, expiration, exposed key, or decommission. |
| `effectiveAt`, `requestedAt`, `verifiedAt` | Business effective time, request time, and verification time at target system. |
| `providerResult`, `verificationMethod` | What the provider returned and how status was checked. |
| `policyId`, `policyVersion` | Control rule driving the action. |
| `exceptionId`, `evidenceRef` | References to errors, exceptions, approval evidence, and outcomes. |

Example audit record **containing no secrets**:

~~~json
{
  "eventType": "API_CREDENTIAL_REVOKE_VERIFIED",
  "eventId": "evt-20261130-0874",
  "traceId": "leaver-person-1042-20261130",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "credentialId": "pat-7841",
  "credentialType": "PERSONAL_ACCESS_TOKEN",
  "issuer": "source-control-platform",
  "applicationId": "release-automation",
  "action": "REVOKE",
  "reasonCode": "EMPLOYMENT_ENDED",
  "providerResult": "REVOKED",
  "verificationMethod": "ISSUER_STATUS_AND_API_POLICY",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "verifiedAt": "2026-11-30T10:02:19Z",
  "evidenceRef": "audit://IAM-CRED-502"
}
~~~

Field names and statuses here are only an **illustrative schema**. Real implementations must specify which verification was performed and which systems limit conclusions.

Logs must be protected against unauthorized alteration/deletion, access-controlled on a need-to-know basis, retained validly, and store only **metadata or design-safe fingerprints**. Credential revocation does not require keeping original credential values in audit records.

## 13. Practical Scenario: SSO Locked While API Continues Running

**Context:** Hai resigns at 17:00 on 30/11. Security sees the IdP account is disabled, yet from 17:20 an API key still successfully calls the reporting API. Upon inspection, this key was previously issued to Hai for test integration and copied into a script outside process.

| Timestamp (Vietnam time, hypothetical) | Evidence | Meaning |
| --- | --- | --- |
| **16:00** | HRIS sends Leaver event effective 17:00. | IAM has basis to schedule revocation. |
| **17:00** | IdP logs Hai's account disabled. | Central login path changed state. |
| **17:01** | IGA sends PAT revoke request to source-code system. | Confirms action only for inventoried PATs. |
| **17:20** | API gateway logs a valid request using Hai's key in the reporting tool. | A credential existed outside initial revocation scope. |
| **17:25** | API owner identifies key and consuming app, disables key at issuer. | Begins resolving the leftover access path. |
| **17:27** | Provider and API gateway confirm key rejected; prior logs reviewed. | Revocation evidence established for checked target API. |

**Handling and investigation steps:**

1. Associate the API key with `credentialId`, issuer, Hai's principal/owner, and potentially consuming systems; do not put raw keys into tickets.
2. Check offboarding steps to understand why the key was absent from inventory: unintegrated provider, different key owner, or missing inventory data.
3. Revoke the key at the provider and evaluate related APIs/tokens/permissions; prioritize restricting exploited access.
4. If that script performs legitimate ongoing work, migrate to an approved workload identity / service principal with least privilege.
5. Verify outcomes at target APIs, secondary credentials, and applications storing copies of the key; analyze activity logs during the potential unauthorized access window.
6. Add inventory controls, PAT/API-key review workflows, and alerts whenever a terminated subject's key is still accepted.

**Lesson:** success of the IdP disable step **does not prove** all API credentials were revoked; manage every issuer, principal, application, and actual evidence.

## 14. Quality Metrics for API Credential Revocation

| Metric | Suggested Measurement | Risk to Control |
| --- | --- | --- |
| **Rate of credentials with valid owner** | Active credentials with verified principal/owner and purpose ÷ total credentials in scope. | Orphaned keys with no accountable party. |
| **Rate of fully inventoried Leavers** | Leavers with credential lists from all mandatory providers ÷ total Leavers to process. | Missing PATs or keys outside IdP. |
| **Verified revocation rate** | Credentials needing revocation with appropriate issuer/target-API evidence ÷ total credentials needing revocation. | Commands sent successfully while access persists. |
| **Revocation latency** | From JML effective timestamp until verified credential has no remaining access per system capability. | Residual access window. |
| **Credentials remaining active after Leaver** | Number of keys/tokens of terminated principals still accepted by providers. | Unauthorized post-termination access. |
| **Rate of workloads migrated off personal PATs** | Valid jobs migrated to approved service credentials ÷ jobs still relying on user PATs. | Service outages or forced revocation delays. |
| **Overdue exceptions count** | Unconfirmed revoke/rotate tasks lacking owners or past processing deadline. | Unresolved residual access. |
| **Rate of keys with compliant expiration / least privilege** | Credentials meeting TTL, scope, and environment policy ÷ inspected credentials. | Long-lived or overly broad keys. |
| **Number of APIs accepting revoked credentials** | Verified successful auth events after revocation effective time. | Cache, propagation, policy-enforcement gaps. |

Operational thresholds must reflect system risk, business requirements, and provider features. Metrics must disclose **provider/API coverage scope**, because you cannot conclude "100% credentials revoked" without inventorying unintegrated platforms.

## 15. Implementation and Verification Checklist

1. Have you built an **inventory of API keys, PATs, OAuth tokens/grants, cloud access keys, certificates, and workload credentials** per provider?
2. Does every credential have a clear **principal, owner, application, environment, scope, expiration**, and revocation method?
3. Are personal keys requiring revocation distinguished from service keys needing new owner/rotation, while protecting valid services?
4. Do Leaver events from HRIS/contract systems trigger revocation for the exact subject at the exact time, including secondary accounts outside SSO?
5. Do Mover events review PATs/keys linked to old roles and privileged rights, avoiding privilege creep?
6. Are limitations of OAuth refresh-token revocation, self-contained access tokens/JWTs, and resource server caches properly understood?
7. Is SCIM `active=false` distinguished from provider-specific revocation of keys/tokens/grants?
8. Are issuer, API gateway/resource server, and actual permission status checked before marking `REVOKED_VERIFIED`?
9. When revocation APIs time out or partially fail, are there safe retries, alerts, owners, and remediation deadlines?
10. Are keys prevented from being copied into logs, tickets, emails, or source code, with copies managed in secrets managers/CI/CD?
11. Is a complete **audit trail** preserved from JML event through decision, revoke command, provider result, and verification evidence without raw secrets?
12. Are there mechanisms to detect credentials of departed personnel still accepted by APIs and to recheck after restores/backups?

**Key takeaway:** Revoking API credentials in **Account deprovisioning** means handling **all remaining valid API authentication paths** tied to a person, service, or work relationship that has lost authority. Identify the right issuer, principal, and owner; execute revoke/rotate/permission adjustments by credential type; verify impact at resource servers; handle live sessions/tokens; and store audit evidence securely. **Locking SSO, disabling accounts, or deleting secrets from config are only parts of the control chain**, and do not prove by themselves that all residual access has been eliminated.
